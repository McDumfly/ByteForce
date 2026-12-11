"""Gépi kimenetek (MKIK-ESG-2026 JSON/CSV), kérdőív-megfeleltetés és magyar számformázás."""
from __future__ import annotations

import io
import re
from decimal import ROUND_HALF_UP, Decimal

from . import config

# Témák a felülethez és a jelentéshez (mezőazonosító-előtag szerint)
TEMAK = [
    ("E", "Energia", "B3"),
    ("G", "Kibocsátás", "B3"),
    ("T", "Telephely és természet", "B5"),
    ("V", "Víz", "B6"),
    ("H", "Hulladék", "B7"),
    ("M", "Munkavállalók", "B8"),
    ("S", "Munkavédelem", "B9"),
    ("J", "Bérek és képzés", "B10"),
    ("C", "Korrupció", "B11"),
    ("P", "Szabályzatok", "B2"),
]

# Rövid, közérthető magyarázatok (tooltip)
FOGALMAK = {
    "Scope 1": "Közvetlen kibocsátás: amit a cég maga éget el (földgáz, a saját autók üzemanyaga, PB-gáz).",
    "Scope 2": "Közvetett kibocsátás: a vásárolt villamos energia és távhő előállításakor keletkező CO₂.",
    "helyalapú": "Az országos átlagos áramtermelési szén-dioxid-tényezővel számolva.",
    "ÜHG": "Üvegházhatású gáz (pl. szén-dioxid). tCO2e = tonna szén-dioxid-egyenérték.",
    "tCO2e": "Tonna szén-dioxid-egyenérték: a különböző üvegházgázok hatása egy mértékegységben.",
    "R1": "Hulladék energetikai hasznosítása (elégetés energiatermeléssel).",
    "R2–R11": "Hulladék anyagában történő hasznosítása, újrahasznosítás.",
    "D kódok": "Ártalmatlanítás, pl. lerakás – a hulladék nem hasznosul.",
    "Fluktuáció": "Az év során kilépők aránya az átlagos létszámhoz képest.",
    "bérszakadék": "Mennyivel kisebb a nők átlagos órabére a férfiakénál, százalékban.",
    "Kollektív szerződés": "A munkáltató és a szakszervezet közötti megállapodás a munkafeltételekről.",
    "Natura 2000": "Az EU védett természeti területeinek hálózata.",
    "VSME": "Az EU önkéntes fenntarthatósági jelentési szabványa kis- és középvállalkozásoknak.",
    "MWh": "Megawattóra = 1000 kWh.",
}


def tema(mezo_id: str) -> str:
    for el, nev, _ in TEMAK:
        if mezo_id.startswith(el):
            return nev
    return "Egyéb"


# --------------------------------------------------------------------------
# Számformázás
# --------------------------------------------------------------------------
def kerekit(x: float, d: int) -> float:
    return float(Decimal(repr(float(x))).quantize(Decimal(1).scaleb(-d), rounding=ROUND_HALF_UP))


def hu_szam(x, tizedes: int | None = 0) -> str:
    """Magyar számformátum: 1 234,567 (szóköz ezres tagolás, tizedesvessző)."""
    if x is None:
        return "–"
    if isinstance(x, bool):
        return "igen" if x else "nem"
    d = tizedes or 0
    s = f"{kerekit(x, d):,.{d}f}"
    return s.replace(",", " ").replace(".", ",").replace(" ", " ")


def mezo_szoveg(m: dict) -> str:
    if m.get("ertek") is None:
        return "nincs adat"
    if m["tipus"] == "logikai":
        return "igen" if m["ertek"] else "nem"
    return hu_szam(m["ertek"], m.get("tizedes") or 0)


# --------------------------------------------------------------------------
# MKIK-ESG-2026
# --------------------------------------------------------------------------
def _tipusos(mezo: dict, v):
    if v is None:
        return None
    t = mezo["tipus"]
    if t == "logikai":
        return bool(v)
    if t == "egesz":
        return int(round(float(v)))
    return float(v)


def ertekek(eredmeny: dict) -> dict:
    """Mind az 54 mező a katalógus sorrendjében, típushelyesen. Hiányzó érték kimarad."""
    kimenet = (eredmeny.get("kimenet") or {}).get("ertekek") or {}
    mezok = {m["id"]: m for m in eredmeny.get("mezok", [])}
    out = {}
    for f in config.mezok():
        m = mezok.get(f["id"])
        v = m.get("ertek") if m else None
        if v is None:
            v = kimenet.get(f["id"])
        v = _tipusos(f, v)
        if v is not None:
            out[f["id"]] = v
    return out


def _ut(s: str) -> str:
    return str(s or "").replace("\\", "/").strip()


def anomalia_mezok(eredmeny: dict) -> None:
    """Minden jelzéshez az érintett mezők (`mezok`) a motor saját forráshivatkozásai alapján.

    1. A jelzésben szereplő dokumentum ugyanaz, amelyből a mező értéke számolódott.
    2. Ha a jelzés csak a dokumentumtípust nevezi meg (pl. „villamos_energia: 5. hó”), az ilyen
       mappában lévő forrásokra támaszkodó mezők. Ha egyik sem illik, a lista üres marad:
       ilyenkor a felület nem találgat.
    """
    doc_mezok: dict[str, list[str]] = {}
    mappa_mezok: dict[str, list[str]] = {}
    for m in eredmeny.get("mezok", []):
        for f in m.get("forrasok") or []:
            doc = _ut(f.get("dokumentum"))
            if "/" not in doc:  # „Hiánypótló kérdés”, „kézzel módosítva”, 00_cegadatok.json
                continue
            for cel, kulcs in ((doc_mezok, doc), (mappa_mezok, doc.rsplit("/", 2)[-2])):
                if m["id"] not in cel.setdefault(kulcs, []):
                    cel[kulcs].append(m["id"])
    sorrend = {f["id"]: i for i, f in enumerate(config.mezok())}
    for a in eredmeny.get("anomaliak", []):
        if not isinstance(a, dict):
            continue
        szoveg = _ut(a.get("dokumentum"))
        talalat = {mid for doc, ids in doc_mezok.items() if doc in szoveg for mid in ids}
        if not talalat and szoveg:
            szavak = set(re.split(r"[\s/:;,–()]+", szoveg))
            talalat = {mid for mappa, ids in mappa_mezok.items() if mappa in szavak for mid in ids}
        a["mezok"] = sorted(talalat, key=lambda mid: sorrend.get(mid, 999))


def anomalia_kodok(eredmeny: dict) -> list[str]:
    ervenyes = set(config.anomalia_jelentes())
    kodok = []
    for a in eredmeny.get("anomaliak", []):
        k = a.get("kod") if isinstance(a, dict) else a
        if k in ervenyes and k not in kodok:
            kodok.append(k)
    return kodok


def forras_szoveg(m: dict) -> str:
    docs = []
    for f in m.get("forrasok") or []:
        r = f"{f.get('dokumentum', '')} – {f.get('reszlet', '')}".strip(" –")
        docs.append(r)
    s = "; ".join(docs[:6]) + (f"; … (+{len(docs) - 6})" if len(docs) > 6 else "")
    if m.get("keplet"):
        s = f"{m['keplet']} | {s}" if s else m["keplet"]
    return s


def mkik_json(eredmeny: dict) -> dict:
    ceg = str((eredmeny.get("kimenet") or {}).get("ceg") or eredmeny.get("ceg", {}).get("azonosito") or "")
    return {
        "formatum": config.FORMATUM,
        "ceg": ceg,
        "ertekek": ertekek(eredmeny),
        "anomaliak": anomalia_kodok(eredmeny),
        "forrasok": {m["id"]: forras_szoveg(m) for m in eredmeny.get("mezok", []) if forras_szoveg(m)},
    }


def _csv_szam(v) -> str:
    if isinstance(v, bool):
        return "igen" if v else "nem"
    if isinstance(v, int):
        return str(v)
    return repr(float(v)).replace(".", ",")


def mkik_csv(eredmeny: dict) -> str:
    d = mkik_json(eredmeny)
    buf = io.StringIO()
    buf.write(f"#formatum;{config.FORMATUM}\n#ceg;{d['ceg']}\n")
    buf.write("mezo;ertek;megnevezes;mertekegyseg;tizedes\n")
    for f in config.mezok():
        v = d["ertekek"].get(f["id"])
        tiz = "" if f["tipus"] == "logikai" else str(f.get("tizedes", 0))
        nev = f["megnevezes"].replace(";", ",")
        buf.write(f"{f['id']};{'' if v is None else _csv_szam(v)};{nev};{f['mertekegyseg']};{tiz}\n")
    buf.write(f"#anomaliak;{','.join(d['anomaliak'])}\n")
    return buf.getvalue()


# --------------------------------------------------------------------------
# Beszállítói kérdőív
# --------------------------------------------------------------------------
# Kérdések, amelyekhez nincs egyetlen mező, hanem több mezőből következnek
_SZARMAZTATOTT = {
    "K20": (("C01", "C02"), "C01 > 0 vagy C02 > 0 → igen",
            lambda v: None if v.get("C01") is None and v.get("C02") is None else bool((v.get("C01") or 0) > 0 or (v.get("C02") or 0) > 0)),
}


def kerdes_mezo_terkep() -> dict[str, str]:
    """'kérdőív Kxx' hivatkozás a mezok.json-ban → mező."""
    t = {}
    for f in config.mezok():
        for k in re.findall(r"kérdőív\s+(K\d+)", f.get("hivatkozas", "")):
            t[k] = f["id"]
    return t


def kitoltott_kerdoiv(eredmeny: dict) -> list[dict]:
    sablon = eredmeny.get("_kerdoiv_sablon") or config.kerdoiv_sablon()  # munkamenetenként feltölthető
    terkep = kerdes_mezo_terkep()
    mezok = {m["id"]: m for m in eredmeny.get("mezok", [])}
    ert = ertekek(eredmeny)
    sorok = []
    for q in sablon.get("kerdesek", []):
        qid = q["id"]
        mid = q.get("mezo") or terkep.get(qid)
        valasz, forras, mezo_ids = None, "", []
        if mid and mid in mezok:
            m = mezok[mid]
            mezo_ids = [mid]
            valasz = mezo_szoveg(m) if m.get("ertek") is not None else None
            forras = f"{mid} – {m.get('keplet') or ''}"
        elif qid in _SZARMAZTATOTT:
            ids, leiras, fn = _SZARMAZTATOTT[qid]
            mezo_ids = list(ids)
            b = fn(ert)
            valasz = None if b is None else ("igen" if b else "nem")
            forras = f"{', '.join(ids)} – {leiras}"
        sorok.append({
            "id": qid, "terulet": q.get("terulet", ""), "kerdes": q.get("kerdes", ""),
            "tipus": q.get("tipus", ""), "mertekegyseg": q.get("mertekegyseg", ""),
            "valasz": valasz if valasz is not None else "nincs adat",
            "mezok": mezo_ids, "forras": forras,
            "kezi": any(mezok.get(i, {}).get("kezi") for i in mezo_ids),
        })
    return sorok
