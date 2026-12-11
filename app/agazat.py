"""Ágazati besorolás a TEÁOR-kódból, és ágazatra szabott tartalom a cégvezetőnek.

A cégadatok `fo_tevekenyseg_teaor08` mezőjéből (pl. „1071 – Kenyér; friss pékáru gyártása”) kivesszük
a TEÁOR-kódot, ebből a nemzetgazdasági ágat (TEÁOR'08 / NACE Rev. 2 szerint), majd a
`config/agazati_profilok.json` megfelelő profilját. A profil adja meg:
  - mely mutatók számítanak a legtöbbet az ágazatban (fókusz),
  - mit kérdeznek jellemzően a vevők és a bankok (a cég adataiból kipipálva),
  - ágazatspecifikus teendőket (a „Mit jelent ez nekem?” is ezeket használja).
Szabályalapú, nincs AI- és nincs hálózati hívás.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache

from . import config

PROFIL_FAJL = config.ROOT / "config" / "agazati_profilok.json"

# TEÁOR'08 nemzetgazdasági ágak (2 jegyű ágazat → ág)
AGAK = [
    (1, 3, "A", "Mezőgazdaság, erdőgazdálkodás, halászat"),
    (5, 9, "B", "Bányászat, kőfejtés"),
    (10, 33, "C", "Feldolgozóipar"),
    (35, 35, "D", "Villamosenergia-, gáz-, gőzellátás, légkondicionálás"),
    (36, 39, "E", "Vízellátás, szennyvízkezelés, hulladékgazdálkodás"),
    (41, 43, "F", "Építőipar"),
    (45, 47, "G", "Kereskedelem, gépjárműjavítás"),
    (49, 53, "H", "Szállítás, raktározás"),
    (55, 56, "I", "Szálláshely-szolgáltatás, vendéglátás"),
    (58, 63, "J", "Információ, kommunikáció"),
    (64, 66, "K", "Pénzügyi, biztosítási tevékenység"),
    (68, 68, "L", "Ingatlanügyletek"),
    (69, 75, "M", "Szakmai, tudományos, műszaki tevékenység"),
    (77, 82, "N", "Adminisztratív és szolgáltatást támogató tevékenység"),
    (84, 84, "O", "Közigazgatás, védelem"),
    (85, 85, "P", "Oktatás"),
    (86, 88, "Q", "Humán-egészségügyi, szociális ellátás"),
    (90, 93, "R", "Művészet, szórakoztatás, szabadidő"),
    (94, 96, "S", "Egyéb szolgáltatás"),
]


# Gyakori KKV-tevékenységek (TEÁOR'08) – javaslatlista a felületen; bármely más kód is megadható
PELDAK = [
    ("0111", "Gabonaféle, hüvelyes növény, olajos mag termesztése"),
    ("1013", "Hús-, baromfihús-készítmény gyártása"),
    ("1071", "Kenyér; friss pékáru gyártása"),
    ("1105", "Sörgyártás"),
    ("2229", "Egyéb műanyag termék gyártása"),
    ("2511", "Fémszerkezet gyártása"),
    ("2562", "Fémmegmunkálás"),
    ("2829", "M.n.s. egyéb általános rendeltetésű gép gyártása"),
    ("4120", "Lakó- és nem lakó épület építése"),
    ("4321", "Villanyszerelés"),
    ("4520", "Gépjárműjavítás, -karbantartás"),
    ("4690", "Vegyes termékköri nagykereskedelem"),
    ("4711", "Élelmiszer jellegű bolti vegyes kiskereskedelem"),
    ("4941", "Közúti áruszállítás"),
    ("5210", "Raktározás, tárolás"),
    ("5510", "Szállodai szolgáltatás"),
    ("5610", "Éttermi, mozgó vendéglátás"),
    ("6201", "Számítógépes programozás"),
    ("6920", "Számviteli, könyvvizsgálói, adószakértői tevékenység"),
    ("7112", "Mérnöki tevékenység, műszaki tanácsadás"),
]


class ErvenytelenTeaor(ValueError):
    pass


def normalizal(szoveg: str) -> str:
    """Felhasználói bevitel → „1071 – Kenyér; friss pékáru gyártása”. Hibás kódnál ErvenytelenTeaor."""
    t = teaor_kinyer(szoveg)
    if not t or not re.fullmatch(r"\d{2}(\d{2})?", t["kod"]):
        raise ErvenytelenTeaor("Adja meg a TEÁOR-kódot 4 (vagy 2) számjeggyel, pl. „1071” vagy „1071 – Kenyér; friss pékáru gyártása”.")
    if not any(tol <= t["agazat"] <= ig for tol, ig, _, _ in AGAK):
        raise ErvenytelenTeaor(f"A(z) {t['kod']} nem érvényes TEÁOR-ágazat (az első két számjegy {t['agazat']:02d}).")
    nev = t["megnevezes"] or dict(PELDAK).get(t["kod"], "")
    return f"{t['kod']} – {nev}" if nev else t["kod"]


@lru_cache(maxsize=1)
def profilok() -> list[dict]:
    return json.loads(PROFIL_FAJL.read_text(encoding="utf-8"))["profilok"]


def teaor_kinyer(szoveg: str) -> dict | None:
    """„1071 – Kenyér; friss pékáru gyártása” → {'kod': '1071', 'agazat': 10, 'megnevezes': 'Kenyér; …'}"""
    m = re.match(r"\s*(\d{2})\.?(\d{0,2})\s*[–\-:]?\s*(.*)", szoveg or "")
    if not m:
        return None
    return {"kod": m.group(1) + m.group(2), "agazat": int(m.group(1)), "megnevezes": m.group(3).strip()}


def _illeszkedik(profil: dict, ag: str, agazat: int) -> bool:
    for minta in profil.get("teaor", []):
        if "-" in minta:
            tol, ig = (int(x) for x in minta.split("-"))
            if tol <= agazat <= ig:
                return True
        elif minta.isdigit() and int(minta) == agazat:
            return True
        elif minta == ag:
            return True
    return False


def _ertekek(e: dict) -> tuple[dict, dict]:
    mezok = {m["id"]: m for m in e.get("mezok", [])}
    return mezok, {k: m.get("ertek") for k, m in mezok.items()}


def _hu(x) -> str:
    if isinstance(x, bool) or x is None:
        return {True: "igen", False: "nem", None: "nincs adat"}[x]
    if isinstance(x, float):
        s = f"{x:,.1f}".replace(",", " ").replace(".", ",")
        return s[:-2] if s.endswith(",0") else s
    return f"{x:,}".replace(",", " ")


def besorol(e: dict) -> dict | None:
    """Besorolás + a cégvezetőnek szóló ágazati tartalom. None, ha nincs TEÁOR-kód."""
    adatok = (e.get("ceg") or {}).get("adatok") or {}
    t = teaor_kinyer(adatok.get("fo_tevekenyseg_teaor08", ""))
    if not t:
        return None
    ag = next(((betu, nev) for tol, ig, betu, nev in AGAK if tol <= t["agazat"] <= ig), ("?", "Ismeretlen ág"))
    profil = next((p for p in profilok() if _illeszkedik(p, ag[0], t["agazat"])), profilok()[-1])
    mezok, ertek = _ertekek(e)

    # 1. Ami az ágazatban a legtöbbet számít – a cég saját értékével
    fokusz = []
    for f in profil.get("fokusz", []):
        m = mezok.get(f["mezo"])
        if not m:
            continue
        fokusz.append({"mezo": f["mezo"], "nev": m.get("megnevezes", f["mezo"]), "miert": f["miert"],
                       "ertek": _hu(m.get("ertek")), "egyseg": m.get("mertekegyseg") or "", "allapot": m.get("allapot")})

    # 2. Mit kérdeznek a vevők és a bankok – kipipálva a cég adataiból
    kerdesek = []
    for k in profil.get("vevoi_kerdesek", []):
        v = ertek.get(k["mezo"])
        if isinstance(v, bool):
            kesz = v
        else:
            kesz = v is not None  # számadat: megvan-e
        kerdesek.append({"kerdes": k["kerdes"], "mezo": k["mezo"], "kesz": kesz,
                         "valasz": _hu(v) + (f" {mezok[k['mezo']].get('mertekegyseg')}" if not isinstance(v, bool) and v is not None and mezok.get(k["mezo"], {}).get("mertekegyseg") not in (None, "–") else "")})

    # 3. Ágazatspecifikus teendők – csak ami a cégnél releváns (van fogyasztás, vagy hiányzik a szabályzat)
    teendok = []
    for l in profil.get("lepesek", []):
        v = ertek.get(l["mezo"])
        if (isinstance(v, bool) and v is False) or (not isinstance(v, bool) and isinstance(v, (int, float)) and v > 0):
            teendok.append({"cim": l["cim"], "szoveg": l["szoveg"], "mezo": l["mezo"]})

    return {
        "teaor": t["kod"], "tevekenyseg": t["megnevezes"], "ag": ag[0], "ag_nev": ag[1],
        "teaor_szoveg": adatok.get("fo_tevekenyseg_teaor08", ""),
        "forras": (e.get("ceg") or {}).get("teaor_forras", "cegadatok"),
        "profil": profil["id"], "profil_nev": profil["nev"], "bevezeto": profil.get("bevezeto", ""),
        "fokusz": fokusz, "vevoi_kerdesek": kerdesek, "teendok": teendok[:4],
        "kesz_db": sum(1 for k in kerdesek if k["kesz"]),
        "energia_teendok": profil.get("energia_teendok", {}),
        "minositesek": profil.get("minositesek", []),  # pl. EcoVadis: vevők által kért külső minősítés
        "megjegyzes": "A besorolás a cégadatokban megadott fő tevékenység TEÁOR-kódján alapul. Az ágazati profilok "
                      "a config/agazati_profilok.json fájlban szerkeszthetők. Tájékoztató jellegű, nem szakértői tanácsadás.",
    }
