"""Évről évre összehasonlítás és célok.

Az előző év MKIK-ESG-2026 JSON-ja (vagy a saját exportunk) beolvasása, összevetés az idei
értékekkel a kulcsmezőkön, és csökkentési/növelési célok kiértékelése.
"""
from __future__ import annotations

import json
import re

from .engine import MEZOK

KULCS_MEZOK = ["E01", "E03", "E05", "E08", "E11", "G01", "G02", "G03", "G04", "V01", "H01", "H07", "M01", "M10", "S01", "J02"]

# ahol a növekedés a jó irány; a többi kulcsmezőnél (energia, kibocsátás, hulladék, baleset,
# fluktuáció, bérszakadék, víz) a csökkenés a jó
NOVELES_JO = {"E09", "E11", "H04", "H07", "J03", "J04", "J05", "J06"}
SEMLEGES = {"M01", "M02", "M03", "M04", "M05", "M06", "M07", "M08", "T01", "T02", "S03"}

_META = {m["id"]: m for m in MEZOK["mezok"]}


def _ev(d: dict) -> int | None:
    for k in ("ev", "targyev", "év"):
        v = d.get(k)
        if isinstance(v, int) or (isinstance(v, str) and v.isdigit()):
            return int(v)
    m = re.search(r"(20\d\d)", str(d.get("_megjegyzes", "")))
    return int(m.group(1)) if m else None


def beolvas(data: bytes | str | dict) -> dict:
    """Előző évi MKIK-ESG-2026 JSON (vagy a saját exportunk) → {"ev", "ceg", "ertekek"}."""
    if isinstance(data, (bytes, bytearray)):
        try:
            data = data.decode("utf-8-sig")
        except UnicodeDecodeError as e:
            raise ValueError("Az előző évi fájl nem olvasható szövegként (UTF-8 JSON-t várunk).") from e
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except json.JSONDecodeError as e:
            raise ValueError("Az előző évi fájl nem érvényes JSON. Az MKIK-ESG-2026 JSON-exportot töltse fel.") from e
    if not isinstance(data, dict):
        raise ValueError("Az előző évi fájl szerkezete nem megfelelő (JSON-objektumot várunk).")
    ert = data.get("ertekek")
    if ert is None and isinstance(data.get("kimenet"), dict):  # a saját teljes eredményünk
        ert = data["kimenet"].get("ertekek")
        data = {**data, "ceg": data["kimenet"].get("ceg", data.get("ceg"))}
    if not isinstance(ert, dict) or not ert:
        raise ValueError("Az előző évi fájlban nincs „ertekek” rész. Az MKIK-ESG-2026 formátumú JSON-t töltse fel.")
    fmt = data.get("formatum")
    if fmt and fmt != "MKIK-ESG-2026":
        raise ValueError(f"Ismeretlen formátum: {fmt}. Az MKIK-ESG-2026 JSON-t töltse fel.")
    tiszta = {k: v for k, v in ert.items() if k in _META and (isinstance(v, (int, float, bool)) or v is None)}
    if not tiszta:
        raise ValueError("Az előző évi fájlban nem találtunk ismert mezőt (pl. E01, G03).")
    ceg = data.get("ceg")
    if isinstance(ceg, dict):
        ceg = ceg.get("azonosito") or ceg.get("cegnev") or ""
    return {"ev": _ev(data), "ceg": str(ceg or ""), "ertekek": tiszta, "megjegyzes": data.get("_megjegyzes", "")}


def _jo_irany(fid: str, valt: float | None) -> bool | None:
    if valt is None or valt == 0 or fid in SEMLEGES:
        return None
    return valt > 0 if fid in NOVELES_JO else valt < 0


def osszehasonlit(aktualis_ertekek: dict, elozo: dict, mezok: list[str] | None = None) -> list[dict]:
    """Kulcsmezők összevetése. `elozo` lehet a `beolvas` eredménye vagy közvetlenül egy értékszótár."""
    prev = elozo.get("ertekek", elozo) if isinstance(elozo, dict) else {}
    sorok = []
    for fid in mezok or KULCS_MEZOK:
        m = _META.get(fid)
        if not m:
            continue
        a, p = aktualis_ertekek.get(fid), prev.get(fid)
        if a is None and p is None:
            continue
        valt = None
        if isinstance(a, (int, float)) and isinstance(p, (int, float)) and not isinstance(a, bool) and p:
            valt = (a - p) / abs(p) * 100
        if valt is None or abs(valt) < 0.05:
            irany = "→"
        else:
            irany = "↑" if valt > 0 else "↓"
        sorok.append({"id": fid, "megnevezes": m["megnevezes"], "mertekegyseg": m["mertekegyseg"],
                      "ertek": a, "elozo": p, "valtozas_szazalek": valt, "irany": irany,
                      "jo_irany": _jo_irany(fid, valt)})
    return sorok


def _hu(x: float, d: int = 2) -> str:
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")


def cel_ertekel(cel: dict, aktualis_ertekek: dict, elozo_ertekek: dict | None = None) -> dict:
    """Cél, pl. {"mezo": "G03", "valtozas_szazalek": -10, "bazis_ev": 2025, "cel_ev": 2027}.

    A bázis az aktuális (tárgyévi) érték; ha a bázisév az előző év, akkor az előző évi érték.
    """
    fid = cel.get("mezo")
    if fid not in _META:
        raise ValueError("Ismeretlen mező a célban.")
    try:
        pct = float(cel.get("valtozas_szazalek"))
    except (TypeError, ValueError) as e:
        raise ValueError("A cél változását százalékban adja meg (pl. -10).") from e
    bazis_ev = int(cel.get("bazis_ev") or 2025)
    cel_ev = int(cel.get("cel_ev") or bazis_ev + 2)
    if cel_ev <= bazis_ev:
        raise ValueError("A célév legyen későbbi, mint a bázisév.")
    elozo = (elozo_ertekek or {}).get("ertekek", elozo_ertekek or {})
    bazis = elozo.get(fid) if bazis_ev < 2025 and elozo else aktualis_ertekek.get(fid)
    m = _META[fid]
    out = {"mezo": fid, "megnevezes": m["megnevezes"], "mertekegyseg": m["mertekegyseg"],
           "valtozas_szazalek": pct, "bazis_ev": bazis_ev, "cel_ev": cel_ev, "bazis_ertek": bazis, "cel_ertek": None,
           "eves_valtozas_szazalek": None, "jelenlegi": aktualis_ertekek.get(fid), "szoveg": ""}
    if not isinstance(bazis, (int, float)) or isinstance(bazis, bool):
        out["szoveg"] = f"{m['megnevezes']}: nincs bázisérték, a cél nem számítható."
        return out
    cel_ertek = bazis * (1 + pct / 100)
    evek = cel_ev - bazis_ev
    eves = ((1 + pct / 100) ** (1 / evek) - 1) * 100 if pct > -100 else -100.0
    out.update(cel_ertek=cel_ertek, eves_valtozas_szazalek=eves)
    ige = "csökkentése" if pct < 0 else "növelése"
    out["szoveg"] = (f"{m['megnevezes']} {ige} {_hu(abs(pct), 0)}%-kal {cel_ev}-ig: "
                     f"{_hu(bazis)} → {_hu(cel_ertek)} {m['mertekegyseg']} ({bazis_ev}-es bázis; "
                     f"évente kb. {_hu(eves, 1)}%).")
    return out
