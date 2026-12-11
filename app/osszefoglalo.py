"""„Mit jelent ez nekem?” – közérthető összefoglaló a kiszámolt értékekből.

Szabályalapú, nincs AI-hívás: minden mondat a motor (és a kézi felülbírálások) számaiból,
rögzített küszöbökkel és a kiadott emissziós tényezőkkel készül. Minden ponthoz tartozik a
felhasznált mezők listája, így a „Honnan jön?” logika itt is követhető.
"""
from __future__ import annotations

import json
from functools import lru_cache

from . import config

# Energiaforrás → (mező, tényező-kulcs, közérthető név, mit érdemes tenni)
FORRASOK = [
    ("E03", "foldgaz", "a földgázból (fűtés, technológia)",
     "a fűtés és a gázos berendezések korszerűsítése (hőszigetelés, hővisszanyerés, hőszivattyú vagy kondenzációs kazán)"),
    ("E01", "villamos_halozat", "a hálózatból vett áramból",
     "a saját napelem, a LED-világítás és a hatékonyabb gépek, illetve egy zöldáram-szerződés"),
    ("E05", "gazolaj", "a gázolajból (dízel járművek)",
     "a flotta üzemanyag-fogyasztása (takarékos vezetés, jobb útvonaltervezés, idővel elektromos vagy hibrid járművek)"),
    ("E06", "benzin", "a benzinből (benzines járművek)",
     "a flotta üzemanyag-fogyasztása (takarékos vezetés, kevesebb üresjárat, idővel elektromos vagy hibrid autók)"),
    ("E07", "lpg_kg", "a PB-gázból (pl. targoncák)",
     "a gázos targoncák elektromosra cserélése"),
    ("E04", "tavho", "a távhőből",
     "a hőfogadó szabályozása és az épület hőszigetelése"),
]

SZABALYZATOK = {
    "P01": "környezetvédelmi szabályzat", "P02": "ISO 14001 tanúsítás", "P03": "munkavédelmi szabályzat",
    "P04": "etikai kódex", "P05": "visszaélés-bejelentési rendszer", "P06": "beszállítói magatartási kódex",
}


@lru_cache(maxsize=1)
def _tenyezok() -> dict:
    """kg CO2e / kWh energiaforrásonként (a verseny konvenciója szerinti tényezőkből)."""
    utak = [config.ROOT / "config" / "emisszios_tenyezok.json",
            config.CSOMAG / "tamogato_anyagok" / "emisszios_tenyezok_verseny_konvencio.json"]
    for p in utak:
        if p.exists():
            t = json.loads(p.read_text(encoding="utf-8"))["tenyezok"]
            return {k: v["kgco2e"] / v["kwh"] for k, v in t.items() if v.get("kwh")}
    return {}


def _hu(x: float, tizedes: int = 1) -> str:
    s = f"{x:,.{tizedes}f}".replace(",", " ").replace(".", ",")
    return s.rstrip("0").rstrip(",") if "," in s else s


def _szazalek(x: float) -> str:
    return f"{_hu(x, 0 if x >= 10 else 1)}%"


def keszit(e: dict) -> dict:
    ertek = {m["id"]: m.get("ertek") for m in e.get("mezok", [])}

    def v(mid: str) -> float | None:
        x = ertek.get(mid)
        return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else None

    pontok: list[dict] = []

    def pont(tipus: str, cim: str, szoveg: str, mezok: list[str]):
        pontok.append({"tipus": tipus, "cim": cim, "szoveg": szoveg, "mezok": mezok})

    # 1. Honnan jön a kibocsátás, és mi éri a legtöbbet?
    t = _tenyezok()
    agazati = (e.get("agazat") or {}).get("energia_teendok") or {}  # app/agazat.py: ágazatra szabott teendő
    reszek = []
    for mid, kulcs, nev, teendo in FORRASOK:
        teendo = agazati.get(mid, teendo)
        mwh = v(mid)
        if mwh and kulcs in t:
            reszek.append((mwh * t[kulcs], mid, nev, teendo))  # MWh × kg/kWh = t CO2e
    ossz = sum(r[0] for r in reszek)
    g03 = v("G03")
    if ossz > 0:
        reszek.sort(reverse=True)
        fo_t, fo_id, fo_nev, fo_teendo = reszek[0]
        arany = fo_t / ossz * 100
        szoveg = (f"A cég {_hu(g03 or ossz)} tonna CO₂e kibocsátásának {_szazalek(arany)}-a {fo_nev} jön. "
                  f"Ezért itt lehet a legtöbbet nyerni: {fo_teendo}. ")
        if len(reszek) > 1:
            m_t, _, m_nev, _ = reszek[1]
            szoveg += f"A második legnagyobb tétel {m_nev} származik ({_szazalek(m_t / ossz * 100)}). "
        szoveg += f"Ha a legnagyobb tételt 10%-kal csökkentené, az évente kb. {_hu(fo_t * 0.1)} tonna CO₂e-t takarítana meg."
        pont("fo", "Honnan jön a kibocsátás?", szoveg, ["G03", fo_id] + [r[1] for r in reszek[1:2]])

    # 2. Mekkora ez a cég méretéhez képest?
    m01 = v("M01")
    g04 = v("G04")
    if g03 and (g04 or m01):
        reszl = []
        if g04:
            reszl.append(f"1 millió Ft árbevételre {_hu(g04, 2)} tonna CO₂e jut")
        if m01:
            reszl.append(f"egy munkatársra {_hu(g03 / m01)} tonna")
        pont("info", "Mekkora ez a cég méretéhez képest?",
             "Arányosítva: " + ", ".join(reszl) + ". Ezek a számok jövőre, illetve más cégekkel összevetve lesznek igazán beszédesek.",
             ["G03", "G04", "M01"])

    # 3. Megújuló energia
    e11 = v("E11")
    if e11 is not None:
        if e11 < 1:
            pont("tipp", "Megújuló energia",
                 "A cég jelenleg nem használ saját megújuló energiát. Egy tetőre szerelt napelem csökkentené a villanyszámlát és a kibocsátást is.",
                 ["E11", "E01"])
        else:
            pont("jo", "Megújuló energia",
                 f"Az energia {_szazalek(e11)}-a megújuló forrásból származik. Ez jó alap, erre a beszállítói kérdőívekben is lehet hivatkozni.",
                 ["E11", "E02"])

    # 4. Hulladék
    h07, h02 = v("H07"), v("H02")
    if h07 is not None and v("H01"):
        if h07 >= 60:
            pont("jo", "Hulladék", f"A hulladék {_szazalek(h07)}-a újrahasznosításra kerül, ez jó arány.", ["H07"])
        else:
            pont("tipp", "Hulladék",
                 f"A hulladéknak csak {_szazalek(h07)}-a kerül újrahasznosításra. A szelektív gyűjtés bővítése és a hulladékkezelővel kötött szerződés átnézése gyorsan javíthat ezen.",
                 ["H07", "H01"])
        if h02:
            pont("info", "Veszélyes hulladék",
                 f"{_hu(h02, 2)} tonna veszélyes hulladék keletkezett. Ennek szabályos átadását a nagy vevők gyakran ellenőrzik.",
                 ["H02"])

    # 5. Munkavállalók
    m10, s01, j02, m04 = v("M10"), v("S01"), v("J02"), v("M04")
    if m10 is not None and m10 >= 15:
        pont("figyel", "Fluktuáció",
             f"Tavaly a munkatársak {_szazalek(m10)}-a lépett ki. Ez magas, érdemes megkérdezni a távozókat, mi volt az oka.",
             ["M10", "M09", "M01"])
    if s01:
        pont("figyel", "Munkabiztonság",
             f"{int(s01)} munkabaleset történt ({_hu(v('S04') or 0)} eset egymillió ledolgozott órára). Minden baleset után érdemes a megelőzésre is intézkedést hozni.",
             ["S01", "S04"])
    elif s01 == 0 and v("S03"):
        pont("jo", "Munkabiztonság", "Nem volt munkabaleset a tárgyévben.", ["S01"])
    if j02 is not None and abs(j02) >= 5:
        kinek = "a nők" if j02 > 0 else "a férfiak"
        pont("figyel", "Bérek",
             f"{kinek.capitalize()} átlagosan {_szazalek(abs(j02))}-kal kevesebbet keresnek. Érdemes megnézni, mi az oka (munkakör, munkaidő, beosztás).",
             ["J02"])
    if m04 is not None and m01:
        pont("info", "Munkatársak", f"{int(m01)} fős a csapat, ebből {_szazalek(m04)} nő.", ["M01", "M04"])

    # 6. Szabályzatok: mi hiányzik a beszállítói kérdőívekhez?
    hianyzik = [nev for mid, nev in SZABALYZATOK.items() if ertek.get(mid) is False]
    megvan = [nev for mid, nev in SZABALYZATOK.items() if ertek.get(mid) is True]
    if hianyzik:
        pont("tipp", "Szabályzatok",
             f"{len(SZABALYZATOK)} szabályzatból {len(hianyzik)} hiányzik ({', '.join(hianyzik)}). A nagy vevők beszállítói kérdőívei ezeket gyakran kérik, ezért ezek a leggyorsabb, olcsó javítások.",
             list(SZABALYZATOK))
    elif len(megvan) == len(SZABALYZATOK):
        pont("jo", "Szabályzatok", "Mind a hat szabályzat megvan. Ez beszállítóként erős pozíciót ad.", list(SZABALYZATOK))

    # 7. Ellenőrzendők
    an = e.get("anomaliak") or []
    if an:
        pont("figyel", "Mielőtt továbbküldi",
             f"{len(an)} dolgot érdemes ellenőrizni (lent sárgával jelölve), például: "
             f"{(an[0].get('leiras') or '').rstrip(' .')}.", [])

    sorrend = {"fo": 0, "figyel": 1, "tipp": 2, "jo": 3, "info": 4}
    pontok.sort(key=lambda p: sorrend.get(p["tipus"], 9))
    return {"cim": "Mit jelent ez nekem?", "pontok": pontok,
            "megjegyzes": "Szabályalapú összefoglaló a kiszámolt értékekből, AI nélkül. Tájékoztató jellegű, nem szakértői tanácsadás."}
