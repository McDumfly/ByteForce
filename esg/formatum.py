import json
import math
import re
from pathlib import Path


CONFIG = Path(__file__).with_name("config")


def _read_config(filename):
    return json.loads((CONFIG / filename).read_text(encoding="utf-8-sig"))


CATALOG = _read_config("mezok.json")
FACTORS = _read_config("emisszios_tenyezok.json")
QUESTIONNAIRE = _read_config("kerdoiv.json")
FORMAT = CATALOG["formatum"]
COMPANIES = {company["azonosito"]: company["cegnev"] for company in CATALOG["cegek"]}
ANOMALIES = {
    item["kod"]: item["jelentes"] for item in CATALOG["anomalia_kodok"]
}

_QUESTION_TEXT = {item["id"]: item["kerdes"] for item in QUESTIONNAIRE["kerdesek"]}
QUESTIONS = {
    "T03": _QUESTION_TEXT["K11"],
    "C01": "Hány korrupció vagy vesztegetés miatti elítélés volt a tárgyévben?",
    "C02": "Mennyi volt a korrupció vagy vesztegetés miatt kiszabott bírság összesen, forintban?",
    "P01": _QUESTION_TEXT["K01"],
    "P02": _QUESTION_TEXT["K02"],
    "P03": _QUESTION_TEXT["K16"],
    "P04": _QUESTION_TEXT["K19"],
    "P05": _QUESTION_TEXT["K21"],
    "P06": _QUESTION_TEXT["K22"],
}

FIELDS = [{
    "id": item["id"],
    "label": item["megnevezes"],
    "unit": item["mertekegyseg"],
    "type": item["tipus"],
    "decimals": item["tizedes"],
    "weight": item["suly"],
    "question": QUESTIONS.get(item["id"]),
} for item in CATALOG["mezok"]]
FIELD_BY_ID = {item["id"]: item for item in FIELDS}

# The catalog's "kérdőív Kxx" references link each questionnaire item to the field that answers it.
_QUESTIONNAIRE_FIELDS = {
    match[1]: item["id"]
    for item in CATALOG["mezok"]
    if (match := re.search(r"kérdőív (K\d+)", item.get("hivatkozas", "")))
}
_CORRUPTION_QUESTION = "K20"


def fill_questionnaire(values):
    answers = []
    for question in QUESTIONNAIRE["kerdesek"]:
        code = _QUESTIONNAIRE_FIELDS.get(question["id"])
        note = None
        if code is not None:
            fields, answer = [code], values.get(code)
        elif question["id"] == _CORRUPTION_QUESTION:
            fields = ["C01", "C02"]
            convictions, fines = values.get("C01"), values.get("C02")
            answer = None if convictions is None or fines is None else convictions > 0 or fines > 0
            note = "A tárgyévi C01 és C02 adat alapján; az előző két évet a vezetőnek kell megerősítenie."
        else:
            fields, answer = [], None
        answers.append({
            "id": question["id"], "terulet": question["terulet"], "kerdes": question["kerdes"],
            "tipus": question["tipus"], "mertekegyseg": question.get("mertekegyseg"),
            "valasz": answer, "mezok": fields, "megjegyzes": note,
        })
    return answers


def value_has_type(value, field_type):
    if field_type == "logikai":
        return type(value) is bool
    if field_type == "egesz":
        return type(value) is int
    return type(value) is int or (type(value) is float and math.isfinite(value))


def validate_document(document):
    values = document["ertekek"]
    errors = []
    if document["formatum"] != FORMAT or document["ceg"] not in COMPANIES:
        errors.append("Érvénytelen versenyformátum vagy cégazonosító.")
    for code, value in values.items():
        field = FIELD_BY_ID.get(code)
        if field is None:
            errors.append(f"{code}: ismeretlen mező.")
        elif not value_has_type(value, field["type"]):
            errors.append(f"{code}: a várt típus {field['type']}.")
    for code in document["anomaliak"]:
        if code not in ANOMALIES:
            errors.append(f"{code}: ismeretlen anomáliakód.")

    missing = [field["id"] for field in FIELDS if field["id"] not in values]
    return {"valid": not errors, "complete": not missing and not errors,
            "missing": missing, "errors": errors}


def values_match(actual, expected, field):
    if not value_has_type(actual, field["type"]) or not value_has_type(expected, field["type"]):
        return False
    if field["type"] == "szam":
        tolerance = 0.5 * 10 ** -field["decimals"] + 1e-9
        return abs(actual - expected) <= tolerance
    return actual == expected


def compare_reference(document, reference):
    if (reference.get("formatum") != FORMAT or reference.get("ceg") != document["ceg"]
            or not isinstance(reference.get("ertekek"), dict)):
        return None

    expected = reference["ertekek"]
    actual = document["ertekek"]
    mismatches = []
    earned = 0
    for field in FIELDS:
        code = field["id"]
        if values_match(actual.get(code), expected.get(code), field):
            earned += field["weight"]
        else:
            mismatches.append({"id": code, "has_value": code in actual})
    max_weight = sum(field["weight"] for field in FIELDS)
    return {
        "matching": len(FIELDS) - len(mismatches),
        "total": len(FIELDS),
        "points": round(30 * earned / max_weight, 2),
        "mismatches": mismatches,
    }


