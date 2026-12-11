"""Híd a számítási motor (`esg.engine.run`) felé.

Ha a valódi motor importálható, azt használjuk. Ha még nincs (párhuzamos
fejlesztés), egy JÓL JELÖLT DEMÓ-eredményt adunk vissza a fejlesztési
referenciából, hogy a felület addig is kipróbálható legyen. A demó eredményben
`"_demo": true` szerepel, és a felület ezt külön jelzi.
"""
from __future__ import annotations

import importlib
import json
import os
from pathlib import Path

from . import config


def _valodi_motor():
    if os.environ.get("ESG_DEMO_MOTOR") == "1":
        return None
    try:
        mod = importlib.import_module("esg.engine")
    except ModuleNotFoundError as e:
        if e.name in ("esg", "esg.engine"):
            return None
        raise
    return getattr(mod, "run", None)


def futtat(ceg_mappa: str, valaszok: dict | None = None, use_llm: bool = False, ai=None) -> dict:
    run = _valodi_motor()
    if run is None:
        return demo_eredmeny(ceg_mappa, valaszok or {})
    return run(ceg_mappa, valaszok or {}, use_llm=use_llm, ai=ai)


# --------------------------------------------------------------------------
# DEMÓ-MOTOR – csak amíg az esg.engine nem érhető el. NEM számol semmit!
# --------------------------------------------------------------------------
_DEMO_KERDESEK = [
    ("P01", "igen_nem", "Van írásos környezetvédelmi szabályzatuk vagy politikájuk?", None),
    ("P02", "igen_nem", "Van tanúsított környezetirányítási rendszerük (pl. ISO 14001)?", None),
    ("P03", "igen_nem", "Van írásos munkavédelmi szabályzatuk?", None),
    ("P04", "igen_nem", "Van etikai kódexük vagy korrupcióellenes szabályzatuk?", None),
    ("P05", "igen_nem", "Működtetnek visszaélés-bejelentési rendszert?", None),
    ("P06", "igen_nem", "Van beszállítói magatartási kódexük?", None),
    ("T03", "igen_nem", "A telephely 1 km-en belül van védett természeti területtől (pl. Natura 2000)?", None),
    ("C01", "egesz", "Hány korrupció vagy vesztegetés miatti elítélés volt 2025-ben?", "db"),
    ("C02", "egesz", "Mennyi korrupció vagy vesztegetés miatti bírságot fizettek 2025-ben?", "Ft"),
]


def _referencia(ceg_mappa: Path, azonosito: str) -> dict:
    talalat = sorted(config.REFERENCIA.glob(f"{azonosito}_*.json")) or sorted(config.REFERENCIA.glob("01_*.json"))
    return json.loads(talalat[0].read_text(encoding="utf-8"))


def demo_eredmeny(ceg_mappa: str, valaszok: dict) -> dict:
    mappa = Path(ceg_mappa)
    adatok = {}
    if (mappa / "00_cegadatok.json").exists():
        adatok = json.loads((mappa / "00_cegadatok.json").read_text(encoding="utf-8"))
    azonosito = "01"
    for c in config.katalogus()["cegek"]:
        if c["cegnev"] == adatok.get("cegnev"):
            azonosito = c["azonosito"]
    ref = _referencia(mappa, azonosito)
    kerdes_mezok = {k[0] for k in _DEMO_KERDESEK}
    dokumentumok = [
        {"dokumentum": str(p.relative_to(mappa)), "tipus": p.parent.name,
         "feldolgozas": "excel" if p.suffix == ".xlsx" else "pdf_szoveg", "szkennelt": False}
        for p in sorted(mappa.rglob("*")) if p.is_file() and p.name != "tulajdonosi_valaszok.md"
    ]
    elso_dok = {d["tipus"]: d["dokumentum"] for d in dokumentumok}
    mezok = []
    for m in config.mezok():
        mid = m["id"]
        ertek = ref["ertekek"].get(mid)
        allapot, keplet, forrasok = "ok", "DEMÓ: referenciaérték (a számítási motor még nincs bekötve)", []
        if mid in kerdes_mezok:
            if mid in valaszok and valaszok[mid] is not None:
                ertek = valaszok[mid]
                keplet = "A cégvezető válasza a hiánypótló kérdésre"
                forrasok = [{"dokumentum": "Hiánypótló kérdés", "reszlet": f"Válasz: {valaszok[mid]}", "ertek": valaszok[mid], "egyseg": m["mertekegyseg"]}]
            else:
                ertek, allapot = None, "kerdes"
        elif mid.startswith("E01"):
            forrasok = [{"dokumentum": elso_dok.get("villamos_energia", "-"), "reszlet": "DEMÓ forrásrészlet", "ertek": None, "egyseg": "kWh"}]
        mezok.append({**{k: m.get(k) for k in ("id", "megnevezes", "mertekegyseg", "tipus", "tizedes", "hivatkozas")},
                      "ertek": ertek, "keplet": keplet, "forrasok": forrasok, "allapot": allapot, "megjegyzes": ""})
    jel = config.anomalia_jelentes()
    anomaliak = [{"kod": k, "leiras": jel.get(k, k), "dokumentum": ""} for k in ref.get("anomaliak", [])]
    kerdesek = [{"id": i, "mezok": [i], "kerdes": q, "tipus": t, "mertekegyseg": u, "valasz": valaszok.get(i)}
                for i, t, q, u in _DEMO_KERDESEK]
    return {
        "_demo": True,
        "ceg": {"azonosito": azonosito, "cegnev": adatok.get("cegnev", "Ismeretlen cég"),
                "arbevetel_mft": adatok.get("netto_arbevetel_mft"), "adatok": adatok},
        "mezok": mezok,
        "anomaliak": anomaliak,
        "kerdesek": kerdesek,
        "dokumentumok": dokumentumok,
        "kimenet": {"formatum": config.FORMATUM, "ceg": azonosito,
                    "ertekek": {m["id"]: m["ertek"] for m in mezok if m["ertek"] is not None},
                    "anomaliak": [a["kod"] for a in anomaliak], "forrasok": {}},
        "ai": {"hasznalt": False, "szolgaltato": "nincs", "modell": ""},
    }
