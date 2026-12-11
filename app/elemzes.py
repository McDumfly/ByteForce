"""Vezetői elemzés: havi trend, intenzitásmutatók és flotta-elemzés.

A pontozott 54 mezőt nem érinti: a motor (`esg.engine`) által kiadott havi sorozatokból és
járművenkénti tankolásokból (`eredmeny["elemzes"]`) számol, AI nélkül, rögzített szabályokkal.
Minden feltevés (pl. 10% takarékos vezetés) a szövegben is szerepel.
"""
from __future__ import annotations

import json
import statistics
from functools import lru_cache

from . import config

HONAPOK = ["jan", "febr", "márc", "ápr", "máj", "jún", "júl", "aug", "szept", "okt", "nov", "dec"]
HONAP_NEV = ["január", "február", "március", "április", "május", "június", "július", "augusztus",
             "szeptember", "október", "november", "december"]
HONAPBAN = ["januárban", "februárban", "márciusban", "áprilisban", "májusban", "júniusban", "júliusban",
            "augusztusban", "szeptemberben", "októberben", "novemberben", "decemberben"]

# kulcs → (közérthető név, mértékegység)
SOROZATOK = {
    "villamos_kwh": ("Villamos energia (hálózatból)", "kWh"),
    "foldgaz_kwh": ("Földgáz", "kWh"),
    "tavho_kwh": ("Távhő", "kWh"),
    "gazolaj_l": ("Gázolaj (tankolások)", "liter"),
    "benzin_l": ("Benzin (tankolások)", "liter"),
    "viz_m3": ("Víz", "m³"),
    "ledolgozott_ora": ("Ledolgozott órák", "óra"),
}
UZEMANYAG_TENYEZO = {"gazolaj": "gazolaj", "benzin": "benzin", "lpg_l": "lpg_l"}
TAKAREKOS_VEZETES = 0.10  # feltevés: tréning + telematika jellemzően 5–15% üzemanyagot takarít meg


@lru_cache(maxsize=1)
def _tenyezok() -> dict:
    utak = [config.ROOT / "config" / "emisszios_tenyezok.json",
            config.CSOMAG / "tamogato_anyagok" / "emisszios_tenyezok_verseny_konvencio.json"]
    for p in utak:
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))["tenyezok"]
    return {}


def _hu(x: float, tizedes: int = 1) -> str:
    s = f"{x:,.{tizedes}f}".replace(",", " ").replace(".", ",")
    return s.rstrip("0").rstrip(",") if "," in s else s


def _sz(x: float) -> str:
    return f"{_hu(x, 0 if abs(x) >= 10 else 1)}%"


def _ertekek(e: dict) -> dict:
    return {m["id"]: m.get("ertek") for m in e.get("mezok", [])}


def _num(x) -> float | None:
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else None


# --------------------------------------------------------------------------
# 1. Havi trend
# --------------------------------------------------------------------------
def _sorozatok(havi: dict) -> list[dict]:
    ki = []
    for kulcs, (nev, egyseg) in SOROZATOK.items():
        xs = havi.get(kulcs)
        if not xs:
            continue
        ert = [float(x.get("ertek") or 0) for x in xs][:12]
        pozitiv = [v for v in ert if v > 0]
        med = statistics.median(pozitiv) if pozitiv else 0
        ki.append({
            "kulcs": kulcs, "nev": nev, "egyseg": egyseg, "ertekek": [round(v, 1) for v in ert],
            "potolt": [bool(x.get("potolt")) for x in xs][:12],
            # 0 egy egyébként folyamatos sorozatban = hiányzó/olvashatatlan bizonylat, nem valódi nulla
            "nincs_adat": [v == 0 and med > 0 for v in ert],
            "osszes": round(sum(ert), 1),
        })
    return ki


def _havi_megallapitasok(havi: dict, sor: list[dict], t: dict) -> list[dict]:
    pontok = []

    def pont(tipus, cim, szoveg, sorozat=None):
        pontok.append({"tipus": tipus, "cim": cim, "szoveg": szoveg, "sorozat": sorozat})

    by = {s["kulcs"]: s for s in sor}

    # földgáz: nyári alapterhelés = nem fűtés (technológia, melegvíz) → a többi a fűtés
    g = by.get("foldgaz_kwh")
    if g and g["osszes"] > 0:
        v = g["ertekek"]
        nyar = statistics.mean(v[5:8])
        tel = statistics.mean([v[0], v[1], v[11]])
        alap = min(nyar * 12, g["osszes"])
        futes = g["osszes"] - alap
        arany_futes = futes / g["osszes"] * 100
        kg = t.get("foldgaz", {}).get("kgco2e", 0)
        if arany_futes >= 40:
            pont("fo", "Földgáz: a fűtés viszi a nagyobb részt",
                 f"Télen havonta átlagosan {_hu(tel, 0)} kWh, nyáron {_hu(nyar, 0)} kWh gáz fogy. A különbség a fűtés: "
                 f"évente kb. {_hu(futes / 1000, 0)} MWh, a gáz {_sz(arany_futes)}-a ({_hu(futes * kg / 1000, 1)} t CO₂e). "
                 "Itt a hőszigetelés, a fűtésszabályozás (éjszakai/hétvégi csökkentés) és a hőszivattyú hoz a legtöbbet.",
                 "foldgaz_kwh")
        else:
            pont("fo", "Földgáz: a technológia viszi a nagyobb részt",
                 f"Nyáron is havonta {_hu(nyar, 0)} kWh gáz fogy, vagyis a gáz kb. {_sz(100 - arany_futes)}-a nem fűtés, hanem "
                 "technológia (sütő, kemence, melegvíz). Itt a hővisszanyerés, a sütők/égők beállítása és a szigetelt ajtók hoznak többet, "
                 "mint az épület hőszigetelése.", "foldgaz_kwh")

    # villamos energia ledolgozott órára: melyik hónapban volt a legrosszabb a hatékonyság?
    el, ora = by.get("villamos_kwh"), by.get("ledolgozott_ora")
    if el and ora and all(x > 0 for x in ora["ertekek"]):
        arany = [a / o for a, o in zip(el["ertekek"], ora["ertekek"])]
        atl = statistics.mean(arany)
        mx = max(range(12), key=lambda i: arany[i])
        if arany[mx] > atl * 1.08:
            pont("figyel", "Áram: amikor kevesebbet dolgoznak, akkor is fogy",
                 f"Egy ledolgozott órára átlagosan {_hu(atl, 2)} kWh áram jut, de {HONAPBAN[mx]} {_hu(arany[mx], 2)} kWh "
                 f"({_sz((arany[mx] / atl - 1) * 100)}-kal több). Ez gyakran a munkaidőn kívül is járó gépekre, világításra, "
                 "kompresszorra utal. Egy éjszakai/hétvégi mérés (alapterhelés) gyorsan megmutatja.", "villamos_kwh")
        else:
            pont("jo", "Áram: egyenletes hatékonyság",
                 f"Egy ledolgozott órára havonta közel azonos, átlagosan {_hu(atl, 2)} kWh áram jut – nincs gyanús hónap.",
                 "villamos_kwh")

    # hiányzó / pótolt hónapok
    for s in sor:
        hi = [HONAP_NEV[i] for i, x in enumerate(s["nincs_adat"]) if x]
        po = [HONAP_NEV[i] for i, x in enumerate(s["potolt"]) if x and not s["nincs_adat"][i]]
        if hi:
            pont("figyel", f"{s['nev']}: hiányzó hónap",
                 f"{', '.join(hi)}: nincs kiolvasott adat (hiányzó vagy olvashatatlan bizonylat). Az éves összeg ezért valószínűleg alacsonyabb a valósnál.",
                 s["kulcs"])
        elif po:
            pont("info", f"{s['nev']}: pótolt hónap",
                 f"{', '.join(po)}: nem volt számla, az érték a mérőállásokból vagy a cégvezető válaszából pótolva.", s["kulcs"])

    # napelem: mennyi megy ki a hálózatba?
    np = havi.get("napelem") or []
    termelt = sum(x.get("termelt") or 0 for x in np)
    betap = sum(x.get("betaplalt") or 0 for x in np)
    if termelt > 0:
        a = betap / termelt * 100
        csucs = max(range(len(np)), key=lambda i: np[i].get("betaplalt") or 0)
        szoveg = (f"A napelem {_hu(termelt / 1000, 1)} MWh-t termelt, ebből {_hu(betap / 1000, 1)} MWh ({_sz(a)}) a hálózatba ment, "
                  f"a legtöbb {HONAPBAN[csucs] if csucs < 12 else ''}. ")
        if a >= 15:
            szoveg += ("A betáplált áramot jellemzően olcsóbban veszi át a szolgáltató, mint amennyiért a cég vásárol. "
                       "Az energiaigényes műveletek (pl. töltés, kompresszor, hűtés) napközbenre időzítése vagy egy kisebb akkumulátor ezt helyben tarthatná.")
            pont("tipp", "Napelem: sok áram megy ki", szoveg)
        else:
            pont("jo", "Napelem: szinte minden helyben hasznosul", szoveg + "Ez jó arány.")
    return pontok


# --------------------------------------------------------------------------
# 2. Intenzitásmutatók
# --------------------------------------------------------------------------
def _intenzitas(e: dict, havi: dict) -> list[dict]:
    v = _ertekek(e)
    g03, e08, m01, v01, h01, s03 = (_num(v.get(k)) for k in ("G03", "E08", "M01", "V01", "H01", "S03"))
    rev = _num((e.get("ceg") or {}).get("arbevetel_mft"))
    ki = []

    def mutato(nev, ertek, egyseg, magyarazat, mezok):
        if ertek is not None:
            ki.append({"nev": nev, "ertek": round(ertek, 3), "szoveg": _hu(ertek, 2 if ertek < 10 else 1),
                       "egyseg": egyseg, "magyarazat": magyarazat, "mezok": mezok})

    if g03 and rev:
        mutato("Kibocsátás árbevételre", g03 / rev, "t CO₂e / millió Ft",
               "Ezt kérik leggyakrabban a bankok és a nagy vevők; évről évre csökkennie kell.", ["G03"])
    if g03 and m01:
        mutato("Kibocsátás munkatársra", g03 / m01, "t CO₂e / fő", "A cég méretétől független összevetéshez.", ["G03", "M01"])
    if e08 and rev:
        mutato("Energiaigény árbevételre", e08 * 1000 / rev, "kWh / millió Ft",
               "Ha nő, az energia drágulása jobban érinti a cég nyereségét.", ["E08"])
    if e08 and s03:
        mutato("Energia ledolgozott órára", e08 * 1000 / s03, "kWh / óra",
               "Termelékenységi mutató: azonos munkához mennyi energia kell.", ["E08", "S03"])
    if v01 and m01:
        mutato("Vízfogyasztás munkatársra", v01 / m01, "m³ / fő / év", "Szivárgás vagy pazarló technológia esetén kiugrik.", ["V01", "M01"])
    if h01 and rev:
        mutato("Hulladék árbevételre", h01 * 1000 / rev, "kg / millió Ft", "Anyaghatékonyság: kevesebb selejt = kevesebb hulladék.", ["H01"])
    return ki


# --------------------------------------------------------------------------
# 3. Flotta
# --------------------------------------------------------------------------
def _flotta(e: dict, el: dict, t: dict) -> dict | None:
    lista = el.get("flotta") or []
    jarm = el.get("jarmuvek") or {}
    if not lista and not jarm:
        return None
    targyev = 2025
    sorok = []
    flottaban = {f["rendszam"] for f in lista}
    for f in lista:
        j = jarm.get(f["rendszam"]) or {}
        uz = (f.get("uzemanyag") or "").lower()
        tip = j.get("tipus") or ("gazolaj" if "gázolaj" in uz or "dízel" in uz else "benzin" if "benzin" in uz else None)
        liter = j.get("liter") or 0.0
        kg = (t.get(UZEMANYAG_TENYEZO.get(tip or ""), {}) or {}).get("kgco2e", 0)
        sorok.append({**f, "kor": (targyev - f["gyartasi_ev"]) if f.get("gyartasi_ev") else None,
                      "liter": round(liter, 1), "ft": round(j.get("ft") or 0), "tankolas": j.get("tankolas", 0),
                      "co2_t": round(liter * kg / 1000, 2), "kartyas": bool(j),
                      "ft_per_l": round((j.get("ft") or 0) / liter, 1) if liter else None})
    ossz_co2 = sum(s["co2_t"] for s in sorok) or 0
    ossz_l = sum(s["liter"] for s in sorok)
    ossz_ft = sum(s["ft"] for s in sorok)
    for s in sorok:
        s["co2_arany"] = round(s["co2_t"] / ossz_co2 * 100, 1) if ossz_co2 else 0
        # cserelista-pontszám: kibocsátás × életkor (idősebb, többet fogyasztó jármű előre)
        s["prioritas"] = round(s["co2_t"] * (1 + (s["kor"] or 0) / 10), 2)
    sorok.sort(key=lambda s: -s["prioritas"])

    pontok = []

    def pont(tipus, cim, szoveg):
        pontok.append({"tipus": tipus, "cim": cim, "szoveg": szoveg})

    if ossz_l:
        pont("fo", "Flotta: honnan jön az üzemanyag-kibocsátás?",
             f"A kártyás tankolások szerint a flotta {_hu(ossz_l, 0)} liter üzemanyagot használt {_hu(ossz_ft / 1e6, 1)} millió Ft-ért "
             f"({_hu(ossz_co2, 1)} t CO₂e). Takarékos vezetési tréninggel és telematikával (feltevés: {int(TAKAREKOS_VEZETES * 100)}% megtakarítás) "
             f"évente kb. {_hu(ossz_l * TAKAREKOS_VEZETES, 0)} liter, {_hu(ossz_ft * TAKAREKOS_VEZETES / 1e6, 2)} millió Ft és "
             f"{_hu(ossz_co2 * TAKAREKOS_VEZETES, 1)} t CO₂e takarítható meg – beruházás nélkül.")
    elso = [s for s in sorok if s["kartyas"]][:3]
    if elso:
        pont("tipp", "Melyik járművet cserélje először?",
             "A kibocsátás és az életkor alapján: " + "; ".join(
                 f"{s['rendszam']} ({s['tipus']}, {s['gyartasi_ev'] or '?'}, {_hu(s['co2_t'], 1)} t CO₂e, a flotta {_sz(s['co2_arany'])}-a"
                 + (", lízing – a szerződés lejártakor érdemes váltani" if "lízing" in (s["tulajdon"] or "").lower() else "") + ")"
                 for s in elso) + ".")
    regi = [s for s in sorok if (s["kor"] or 0) >= 7]
    if regi:
        pont("figyel", "Idős járművek",
             f"{len(regi)} jármű 7 évesnél idősebb ({', '.join(s['rendszam'] for s in regi)}). Ezeknél a fogyasztás és a karbantartás is "
             "jellemzően magasabb; a csereütemezésnél érdemes előre venni őket.")
    pb = [s for s in sorok if "pb" in (s["uzemanyag"] or "").lower() or "targonca" in (s["tipus"] or "").lower()]
    e07 = _num(_ertekek(e).get("E07"))
    if pb and e07:
        kg = t.get("lpg_kg", {})
        co2 = e07 * 1000 / kg["kwh"] * kg["kgco2e"] / 1000 if kg.get("kwh") else 0
        pont("tipp", "Gázos targonca",
             f"{', '.join(s['rendszam'] for s in pb)}: a PB-gáz {_hu(e07, 1)} MWh energiát és kb. {_hu(co2, 1)} t CO₂e-t jelent. "
             "Egy elektromos targonca csarnokban a levegőminőséget is javítja, és a saját napelem áramáról is tölthető.")
    lizing = [s for s in sorok if "lízing" in (s["tulajdon"] or "").lower()]
    if lizing:
        pont("info", "Lízingelt járművek",
             f"{len(lizing)} jármű lízingelt ({', '.join(s['rendszam'] for s in lizing[:6])}{'…' if len(lizing) > 6 else ''}). "
             "A lízing lejárata a legolcsóbb pont az alacsony kibocsátású járműre váltásra – érdemes a lejáratokat a cserelistával összefésülni.")
    kivul = sorted(p for p in jarm if p not in flottaban)
    if kivul:
        l = sum(jarm[p]["liter"] for p in kivul)
        pont("figyel", "Tankolás a flottalistán kívüli rendszámra",
             f"{', '.join(kivul)}: {_hu(l, 0)} liter a céges kártyán, de a jármű nincs a flottalistán. Ellenőrizze (eladott, bérelt vagy helyettesítő jármű?).")
    nincs = [s["rendszam"] for s in sorok if not s["kartyas"] and "pb" not in (s["uzemanyag"] or "").lower()]
    if nincs:
        pont("info", "Kártyás tankolás nélkül", f"{', '.join(nincs)}: nincs kártyás tankolás – nem használták, vagy máshogy tankoltak.")
    return {"jarmuvek": sorok, "osszes": {"liter": round(ossz_l, 1), "ft": round(ossz_ft), "co2_t": round(ossz_co2, 2)},
            "kivul": kivul, "pontok": pontok}


def keszit(e: dict) -> dict | None:
    el = e.get("elemzes") or {}
    havi = el.get("havi") or {}
    t = _tenyezok()
    sor = _sorozatok(havi)
    ki = {
        "havi": {"honapok": HONAPOK, "sorozatok": sor, "pontok": _havi_megallapitasok(havi, sor, t)} if sor else None,
        "intenzitas": _intenzitas(e, havi),
        "flotta": _flotta(e, el, t),
        "megjegyzes": "A számlák, tankolások és nyilvántartások havi adataiból, AI nélkül. A megtakarítási becslések feltevései a szövegben szerepelnek.",
    }
    return ki if (ki["havi"] or ki["intenzitas"] or ki["flotta"]) else None
