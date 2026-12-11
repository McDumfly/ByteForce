"""Ágazati benchmark élő Eurostat-adatból (jelzőlámpás összevetés).

Az Eurostat nyilvános API-jától csak az ágazatkódot (NACE) és Magyarország kódját kérdezzük le –
cégadat nem hagyja el a gépet. Az összevetés a cég Scope 1 (közvetlen) kibocsátásával történik,
mert az Eurostat levegőkibocsátási számlái az ágazatok közvetlen kibocsátását tartalmazzák.

Adatkészletek:
  env_ac_ainah_r2  – ÜHG-kibocsátás ágazatonként (tonna CO2e)
  nama_10_a64_e    – foglalkoztatottak ágazatonként (ezer fő)
  sbs_ovw_act      – nettó árbevétel ágazatonként (millió EUR)
  ert_bil_eur_a    – EUR/HUF éves átlagárfolyam
"""
from __future__ import annotations

import json
import re
import time

import httpx

from . import config

API = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data"
GEO = "HU"
CACHE = config.MUNKA / ".benchmark_cache.json"
CACHE_IDO = 24 * 3600  # egy napig nem kérdezzük le újra ugyanazt

# TEÁOR/NACE ágazat (2 számjegy) → nemzetgazdasági ág betűje
_AGAK = [(1, 3, "A"), (5, 9, "B"), (10, 33, "C"), (35, 35, "D"), (36, 39, "E"), (41, 43, "F"), (45, 47, "G"),
         (49, 53, "H"), (55, 56, "I"), (58, 63, "J"), (64, 66, "K"), (68, 68, "L"), (69, 75, "M"), (77, 82, "N"),
         (84, 84, "O"), (85, 85, "P"), (86, 88, "Q"), (90, 93, "R"), (94, 96, "S")]

# Jelzőlámpa: a cég értéke az ágazati átlag hányada
ZOLD_HATAR, PIROS_HATAR = 0.8, 1.2


class BenchmarkHiba(Exception):
    pass


# --------------------------------------------------------------------------- Eurostat elérés
def _cache_olvas() -> dict:
    try:
        return json.loads(CACHE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _lekerdez(adatkeszlet: str, **szurok) -> dict:
    """JSON-stat lekérdezés, egynapos helyi gyorsítótárral."""
    params = [("format", "JSON"), ("lang", "EN")]
    for k, v in szurok.items():
        for x in (v if isinstance(v, (list, tuple)) else [v]):
            params.append((k, str(x)))
    kulcs = adatkeszlet + "?" + "&".join(f"{k}={v}" for k, v in params)
    cache = _cache_olvas()
    if kulcs in cache and time.time() - cache[kulcs]["ido"] < CACHE_IDO:
        return cache[kulcs]["adat"]
    try:
        r = httpx.get(f"{API}/{adatkeszlet}", params=params, timeout=30, headers={"User-Agent": "esg-asszisztens"})
        r.raise_for_status()
        adat = r.json()
    except (httpx.HTTPError, ValueError) as e:
        if kulcs in cache:  # inkább régebbi adat, mint semmi
            return cache[kulcs]["adat"]
        raise BenchmarkHiba(f"Az Eurostat most nem érhető el ({type(e).__name__}).") from e
    cache[kulcs] = {"ido": time.time(), "adat": adat}
    try:
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps(cache), encoding="utf-8")
    except OSError:
        pass
    return adat


def _ertekek(adat: dict) -> dict[tuple[str, str], float]:
    """JSON-stat → {(nace, év): érték}. A többi dimenzió a szűrés miatt egyelemű."""
    ids, meret = adat["id"], adat["size"]
    lepes = [1] * len(ids)
    for i in range(len(ids) - 2, -1, -1):
        lepes[i] = lepes[i + 1] * meret[i + 1]
    index = {d: {v: k for k, v in adat["dimension"][d]["category"]["index"].items()} for d in ids}
    ki = {}
    for poz, ertek in (adat.get("value") or {}).items():
        poz = int(poz)
        koord = {}
        for i, d in enumerate(ids):
            koord[d] = index[d][(poz // lepes[i]) % meret[i]]
        if ertek is not None:
            ki[(koord.get("nace_r2", ""), koord.get("time", ""))] = float(ertek)
    return ki


# --------------------------------------------------------------------------- ágazat megfeleltetés
def _agazat(teaor: str) -> tuple[str, int] | None:
    m = re.match(r"\s*(\d{2})", teaor or "")
    if not m:
        return None
    div = int(m.group(1))
    for tol, ig, betu in _AGAK:
        if tol <= div <= ig:
            return betu, div
    return None


def _a64_kod(betu: str, div: int, kodok: list[str]) -> tuple[str, list[int]]:
    """A legszűkebb Eurostat-ágazatkód (pl. C10-C12, C25, H49), amely tartalmazza az ágazatot."""
    for kod in kodok:
        m = re.fullmatch(rf"{betu}(\d{{2}})A?(?:[-_]{betu}?(\d{{2}}))?", kod)
        if m:
            tol = int(m.group(1))
            ig = int(m.group(2) or tol)
            if tol <= div <= ig:
                return kod, list(range(tol, ig + 1))
    return betu, []


# --------------------------------------------------------------------------- összevetés
def _lampa(arany: float) -> tuple[str, str]:
    if arany <= ZOLD_HATAR:
        return "zold", "az ágazati átlag alatt"
    if arany <= PIROS_HATAR:
        return "sarga", "az ágazati átlag körül"
    return "piros", "az ágazati átlag felett"


def _hu(x: float, tizedes: int = 1) -> str:
    return f"{x:,.{tizedes}f}".replace(",", " ").replace(".", ",")


def keszit(e: dict) -> dict:
    ceg = e.get("ceg") or {}
    teaor = (ceg.get("adatok") or {}).get("fo_tevekenyseg_teaor08", "")
    ag = _agazat(teaor)
    if not ag:
        raise BenchmarkHiba("A cégadatokban nincs fő tevékenység (TEÁOR-kód), ezért nem tudjuk, melyik ágazathoz hasonlítsunk.")
    betu, div = ag
    ertek = {m["id"]: m.get("ertek") for m in e.get("mezok", [])}
    g01, m01, arbev = ertek.get("G01"), ertek.get("M01"), ceg.get("arbevetel_mft")

    # elérhető ágazatkódok, majd a cég ágazata
    lista = _lekerdez("env_ac_ainah_r2", geo=GEO, airpol="GHG", unit="T", lastTimePeriod=1)
    kodok = list(lista["dimension"]["nace_r2"]["category"]["index"])
    kod, divok = _a64_kod(betu, div, kodok)
    nev = lista["dimension"]["nace_r2"]["category"].get("label", {}).get(kod, kod)

    kib = _ertekek(_lekerdez("env_ac_ainah_r2", geo=GEO, airpol="GHG", unit="T", nace_r2=kod, lastTimePeriod=3))
    fogl = _ertekek(_lekerdez("nama_10_a64_e", geo=GEO, na_item="EMP_DC", unit="THS_PER", nace_r2=kod, lastTimePeriod=3))

    mutatok = []
    # 1) Scope 1 egy főre
    evek = sorted({t for (_, t) in kib} & {t for (_, t) in fogl}, reverse=True)
    if evek and g01 and m01:
        ev = evek[0]
        agazati = kib[(kod, ev)] / (fogl[(kod, ev)] * 1000)
        sajat = float(g01) / float(m01)
        lampa, szoveg = _lampa(sajat / agazati)
        mutatok.append({"id": "fore", "nev": "Közvetlen kibocsátás egy munkatársra", "egyseg": "t CO₂e / fő",
                        "ceg": round(sajat, 2), "agazat": round(agazati, 2), "ev": ev, "arany": round(sajat / agazati, 2),
                        "lampa": lampa, "szoveg": f"{_hu(sajat)} t/fő, ami {szoveg} ({_hu(agazati)} t/fő, {ev})",
                        "forras": f"Eurostat env_ac_ainah_r2 ÷ nama_10_a64_e, {kod}, HU"})

    # 2) Scope 1 egymillió Ft árbevételre (az ágazat divízióinak árbevétele összegezve)
    if g01 and arbev and divok:
        szbs = _ertekek(_lekerdez("sbs_ovw_act", geo=GEO, indic_sbs="NETTUR_MEUR",
                                  nace_r2=[f"{betu}{d:02d}" for d in divok], lastTimePeriod=3))
        arf = _ertekek(_lekerdez("ert_bil_eur_a", currency="HUF", statinfo="AVG", lastTimePeriod=4))
        arf_ev = {t: v for (_, t), v in arf.items()}
        for ev in sorted({t for (_, t) in szbs}, reverse=True):
            meur = [szbs.get((f"{betu}{d:02d}", ev)) for d in divok]
            if None in meur or (kod, ev) not in kib or ev not in arf_ev:
                continue  # hiányos (pl. bizalmas) adat: korábbi évvel próbáljuk
            agazati = kib[(kod, ev)] / (sum(meur) * arf_ev[ev])  # t / millió Ft
            sajat = float(g01) / float(arbev)
            lampa, szoveg = _lampa(sajat / agazati)
            mutatok.append({"id": "arbevetel", "nev": "Közvetlen kibocsátás 1 millió Ft árbevételre", "egyseg": "t CO₂e / millió Ft",
                            "ceg": round(sajat, 3), "agazat": round(agazati, 3), "ev": ev, "arany": round(sajat / agazati, 2),
                            "lampa": lampa, "szoveg": f"{_hu(sajat, 2)} t/millió Ft, ami {szoveg} ({_hu(agazati, 2)} t/millió Ft, {ev})",
                            "forras": f"Eurostat env_ac_ainah_r2 ÷ sbs_ovw_act × ert_bil_eur_a, {kod}, HU"})
            break

    if not mutatok:
        raise BenchmarkHiba("Ehhez az ágazathoz most nincs elég Eurostat-adat az összevetéshez.")
    return {
        "agazat": {"kod": kod, "nev": nev, "teaor": teaor},
        "mutatok": mutatok,
        "megjegyzes": ("Élő Eurostat-adat a magyar ágazati átlagról (a nagyvállalatokkal együtt). Az összevetés a cég közvetlen, "
                       "Scope 1 kibocsátásával történik, mert az Eurostat is ezt méri. Tájékoztató jellegű. "
                       "Az Eurostatnak csak az ágazatkódot küldjük el, cégadatot nem."),
        "hatarok": {"zold": ZOLD_HATAR, "piros": PIROS_HATAR},
    }
