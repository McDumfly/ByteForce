import re

from .formatum import ANOMALIES, CATALOG, FIELD_BY_ID, QUESTIONNAIRE, _read_config


VSME = _read_config("vsme_alapmodul.json")
QUESTION_FIELD = {}
for _field in CATALOG["mezok"]:
    if _match := re.search(r"kérdőív (K\d+)", _field["hivatkozas"]):
        QUESTION_FIELD[_match.group(1)] = _field["id"]
K20_TEXT = next(item["kerdes"] for item in QUESTIONNAIRE["kerdesek"] if item["id"] == "K20")
SECTION_PREFIXES = {
    "B2": ("P",), "B3": ("E", "G"), "B5": ("T",), "B6": ("V",), "B7": ("H",),
    "B8": ("M",), "B9": ("S",), "B10": ("J",), "B11": ("C",),
}
SECTION_NOTES = {
    "B2": ["A szabályzatok nyilvánossága, a célok és a tervezett intézkedések tisztázandók."],
    "B3": ["A kibocsátásszámítás a versenyhez kiadott emissziós tényezőket használja."],
    "B4": ["A szennyezőanyagok jelentési köre és a tárgyévi mennyiségek tisztázandók."],
    "B6": ["A vízstressz és az ehhez kapcsolódó vízfogyasztás tisztázandó."],
    "B7": ["A körforgásos gyakorlatok és tervek külön bemutatást igényelnek."],
    "B8": ["A létszám országonkénti megoszlása tisztázandó."],
}


def has_current_year_conviction(values):
    return any(values.get(code, 0) > 0 for code in ("C01", "C02"))


def questionnaire_status(values, manual_k20):
    if has_current_year_conviction(values):
        return {"complete": True, "question": None, "answer": True}
    return {"complete": manual_k20 is not None, "question": K20_TEXT, "answer": manual_k20}


def reporting_metadata(metadata):
    locations = metadata.get("telephelyek")
    if not isinstance(locations, list):
        locations = []
    return {
        "legal_form": metadata.get("jogi_forma"),
        "industry": metadata.get("fo_tevekenyseg_teaor08"),
        "assets": metadata.get("merlegfoosszeg_mft"),
        "revenue": metadata.get("netto_arbevetel_mft"),
        "country": metadata.get("orszag"),
        "sites": [
            item.get("cim") for item in locations
            if isinstance(item, dict) and isinstance(item.get("cim"), str)
        ],
    }


def _localized(value, decimals=None, unit=""):
    if value is None or value == "":
        return "Tisztázandó"
    if type(value) is bool:
        return "Igen" if value else "Nem"
    if type(value) is int and not decimals:
        text = f"{value:,}".replace(",", " ")
    elif type(value) in (float, int):
        if decimals is None:
            decimals = 2 if type(value) is float else 0
        text = f"{value:,.{decimals}f}".replace(",", " ").replace(".", ",")
    else:
        text = str(value)
    if unit and unit != "–":
        return text + " " + unit.replace("CO2e", "CO₂e")
    return text


def _value_row(code, values, sources):
    field = FIELD_BY_ID[code]
    return {
        "code": code, "label": field["label"],
        "value": _localized(values[code], field["decimals"], field["unit"]),
        "source": sources.get(code, ""),
    }


def _profile_rows(profile, values, sources):
    base = [
        ("Választott modul", "Alapmodul", ""),
        ("Jogi forma", profile["legal_form"], ""),
        ("Főtevékenység és TEÁOR", profile["industry"], ""),
        ("Mérlegfőösszeg", profile["assets"], "millió Ft"),
        ("Nettó árbevétel", profile["revenue"], "millió Ft"),
        ("Működési ország", profile["country"], ""),
        ("Telephelyek", " · ".join(profile["sites"]), ""),
    ]
    rows = [
        {"label": label, "value": _localized(value, unit=unit),
         "source": "00_cegadatok.json" if index and value not in (None, "") else ""}
        for index, (label, value, unit) in enumerate(base)
    ]
    rows.extend(_value_row(code, values, sources) for code in ("M01", "P02"))
    return rows


def report_model(snapshot):
    document = snapshot["document"]
    values, sources = document["ertekek"], document["forrasok"]
    sections = []
    for code, section in VSME.items():
        if not code.startswith("B"):
            continue
        prefixes = SECTION_PREFIXES.get(code, ())
        rows = (_profile_rows(snapshot["metadata"], values, sources) if code == "B1" else [
            _value_row(field, values, sources) for field in FIELD_BY_ID if field.startswith(prefixes)
        ])
        sections.append({"code": code, "title": section["cim"], "rows": rows,
                         "notes": SECTION_NOTES.get(code, [])})

    return {
        "company": snapshot["company"], "sections": sections,
        "questions": _question_rows(values, sources, snapshot["k20"]),
        "anomalies": [{"code": code, "label": ANOMALIES[code]} for code in document["anomaliak"]],
    }


def _question_rows(values, sources, answer_k20):
    rows = []
    for item in QUESTIONNAIRE["kerdesek"]:
        code = item["id"]
        if code == "K20":
            answer = _localized(answer_k20)
            source = ("C01 és C02 alapján. A tárgyévi esemény az érintett három évbe esik."
                      if has_current_year_conviction(values) else "Ügyvezetői válasz a kérdőív űrlapján.")
        else:
            field_id = QUESTION_FIELD[code]
            field = FIELD_BY_ID[field_id]
            answer = _localized(values[field_id], field["decimals"], item.get("mertekegyseg", ""))
            reference = sources.get(field_id)
            source = f"{field_id} · {reference}" if reference else field_id
        rows.append({"id": code, "group": item["terulet"], "text": item["kerdes"],
                     "answer": answer, "source": source})
    return rows
