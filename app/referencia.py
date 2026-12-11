"""Összevetés a fejlesztési referenciával – csak megjelenítéshez.

A referenciaérték soha nem kerül át a cég adataiba vagy a kimenetbe: a felület
egymás mellett mutatja a számolt és a mintaértéket, a javítás a felhasználó dolga.
Összevetés csak akkor történik, ha a referencia ugyanahhoz a céghez és formátumhoz tartozik.
"""
from __future__ import annotations

import json
import math

from . import config, kimenet


def _ervenyes(ertek, tipus: str) -> bool:
    if tipus == "logikai":
        return type(ertek) is bool
    if tipus == "egesz":
        return type(ertek) is int or (type(ertek) is float and ertek.is_integer())
    return type(ertek) in (int, float) and math.isfinite(ertek)


def egyezik(mezo: dict, ertek, minta) -> bool:
    """Ugyanaz a szabály, mint a verseny ellenorzo.py-jában (a mező tizedesjegyei szerinti tűrés)."""
    tipus = mezo["tipus"]
    if not _ervenyes(ertek, tipus) or not _ervenyes(minta, tipus):
        return False
    if tipus == "logikai":
        return ertek is minta
    if tipus == "egesz":
        return int(ertek) == int(minta)
    return abs(float(ertek) - float(minta)) <= 0.5 * 10 ** -mezo["tizedes"] + 1e-9


def betolt(azonosito: str) -> tuple[dict, str] | None:
    """A céghez tartozó referencia és fájlneve, ha van és ugyanarra a cégre, formátumra szól."""
    if not azonosito or not config.REFERENCIA.is_dir():
        return None
    for ut in sorted(config.REFERENCIA.glob(f"{azonosito}_*.json")):
        try:
            ref = json.loads(ut.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if (isinstance(ref, dict) and ref.get("formatum") == config.FORMATUM
                and str(ref.get("ceg")) == azonosito and isinstance(ref.get("ertekek"), dict)):
            return ref, ut.name
    return None


def osszevet(eredmeny: dict) -> dict | None:
    """Mezőnkénti összevetés a (kézi módosításokkal együtt vett) eredmény és a referencia között."""
    if eredmeny.get("_demo"):  # a demó-eredmény maga a referencia, nincs mit összevetni
        return None
    azonosito = str((eredmeny.get("kimenet") or {}).get("ceg") or (eredmeny.get("ceg") or {}).get("azonosito") or "")
    talalat = betolt(azonosito)
    if talalat is None:
        return None
    ref, fajl = talalat
    sajat = kimenet.ertekek(eredmeny)
    mintak = ref["ertekek"]
    elteresek, jo_suly, ossz_suly = [], 0, 0
    for mezo in config.mezok():
        mid = mezo["id"]
        ossz_suly += mezo["suly"]
        if egyezik(mezo, sajat.get(mid), mintak.get(mid)):
            jo_suly += mezo["suly"]
            continue
        osszevetheto = _ervenyes(mintak.get(mid), mezo["tipus"])
        elteresek.append({
            "id": mid,
            "ertek": sajat.get(mid),
            "minta": mintak.get(mid) if osszevetheto else None,
            "osszevetheto": osszevetheto,
        })
    osszes = len(config.mezok())
    return {
        "fajl": fajl,
        "egyezik": osszes - len(elteresek),
        "osszes": osszes,
        "pont": round(30 * jo_suly / ossz_suly, 2) if ossz_suly else 0.0,
        "elteresek": elteresek,
    }
