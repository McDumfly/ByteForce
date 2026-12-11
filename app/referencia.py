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


def _keres(azonosito: str) -> tuple[tuple[dict, str] | None, dict[str, str] | None]:
    """Használható referencia, vagy az első hozzá tartozó fájl hibája."""
    if not azonosito or not config.REFERENCIA.is_dir():
        return None, None
    jelzes = None
    for ut in sorted(config.REFERENCIA.glob("*.json")):
        if not ut.name.startswith(f"{azonosito}_"):
            continue
        try:
            ref = json.loads(ut.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            hiba = "A fejlesztési referenciafájl nem olvasható érvényes JSON-ként."
        else:
            if not isinstance(ref, dict) or not isinstance(ref.get("ertekek"), dict):
                hiba = "A fejlesztési referencia szerkezete hibás."
            elif str(ref.get("ceg")) != azonosito:
                hiba = "A fejlesztési referencia cégazonosítója eltér a feldolgozott cégétől."
            elif ref.get("formatum") != config.FORMATUM:
                hiba = f"A fejlesztési referencia formátuma eltér a várt {config.FORMATUM} formátumtól."
            else:
                return (ref, ut.name), None
        if jelzes is None:
            jelzes = {"fajl": ut.name, "hiba": hiba}
    return None, jelzes


def betolt(azonosito: str) -> tuple[dict, str] | None:
    """A céghez tartozó használható referencia és fájlneve."""
    talalat, _ = _keres(azonosito)
    return talalat


def osszevet(eredmeny: dict) -> dict | None:
    """Mezőnkénti összevetés a (kézi módosításokkal együtt vett) eredmény és a referencia között."""
    if eredmeny.get("_demo"):  # a demó-eredmény maga a referencia, nincs mit összevetni
        return None
    azonosito = str((eredmeny.get("kimenet") or {}).get("ceg") or (eredmeny.get("ceg") or {}).get("azonosito") or "")
    talalat, jelzes = _keres(azonosito)
    if talalat is None:
        return jelzes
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
