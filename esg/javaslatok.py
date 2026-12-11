"""Fejlesztési javaslatok és kapcsolódó támogatási kategóriák – determinisztikus kód, nyelvi modell nélkül.

A becsült megtakarítások egyszerű, kiírt feltételezéseken alapulnak (nem szakértői energetikai audit).
Konkrét pályázatot, összeget vagy határidőt szándékosan NEM nevezünk meg, csak általános kategóriákat.
"""
from __future__ import annotations

from .engine import F

TAMOGATAS_FIGYELMEZTETES = ("A támogatási lehetőségek csak általános kategóriák – ellenőrizze az aktuális "
                            "pályázati kiírást (feltételek, összegek, határidők).")

# Feltételezések (kiírva a javaslatoknál)
OKOVEZETES_MEGTAKARITAS = 0.05      # üzemanyag −5% ökovezetési képzéssel
HOSZIVATTYU_ARANY = 0.70            # a gázos hőigény 70%-át váltja ki
HOSZIVATTYU_COP = 3.0               # éves átlagos teljesítménytényező
NAPELEM_LEFEDETTSEG = 0.30          # a hálózati áram 30%-át fedezi
NAPELEM_FAJLAGOS = 1150             # kWh / kWp / év (Magyarország, tájolástól függ)
LED_MEGTAKARITAS = 0.10             # a villamosenergia-fogyasztás −10%-a (világítás korszerűsítése)
CEL_UJRAHASZNOSITAS = 50.0          # % cél újrahasznosítási arány

_TAM_ENERGIA = "energiahatékonysági és megújulóenergia-célú pályázatok, kedvezményes (zöld) hitelek, energetikai tanácsadás"
_TAM_KEPZES = "képzési, humánerőforrás-fejlesztési támogatások; flottakezelői és üzemanyagkártya-szolgáltatói programok"
_TAM_HULLADEK = "körforgásos gazdasági és hulladékgazdálkodási célú pályázatok, kamarai/szakmai tanácsadás"
_TAM_SZABALYZAT = "vállalatirányítási/ESG-tanácsadási programok, kamarai mintadokumentumok és képzések"


def _hu(x: float, d: int = 2) -> str:
    s = f"{x:,.{d}f}"
    return s.replace(",", " ").replace(".", ",")


def _ertekek(eredmeny: dict) -> dict:
    v = {m["id"]: m.get("ertek") for m in eredmeny.get("mezok", [])}
    for k, x in ((eredmeny.get("kimenet") or {}).get("ertekek") or {}).items():
        v.setdefault(k, x)
    return v


def _n(v) -> float:
    try:
        return float(v) if v is not None and not isinstance(v, bool) else 0.0
    except (TypeError, ValueError):
        return 0.0


def kibocsatasi_forrasok(eredmeny: dict) -> list[dict]:
    """A fő kibocsátási források tCO2e szerint csökkenő sorrendben (csak a nem nulla tételek)."""
    v = _ertekek(eredmeny)
    out = []
    for mezo, nev, kulcs in (("E05", "Gázolaj (saját járművek)", "gazolaj"), ("E06", "Benzin (saját járművek)", "benzin"),
                             ("E03", "Földgáz (fűtés, technológia)", "foldgaz"), ("E01", "Hálózati villamos energia", "villamos_halozat"),
                             ("E07", "PB/LPG-gáz", "lpg_kg"), ("E04", "Távhő", "tavho")):
        kwh = _n(v.get(mezo)) * 1000
        if kwh <= 0:
            continue
        mennyiseg = kwh / F[kulcs]["kwh"]  # liter / kg / kWh
        t = mennyiseg * F[kulcs]["kgco2e"] / 1000
        out.append({"mezo": mezo, "nev": nev, "kulcs": kulcs, "kwh": kwh, "mennyiseg": mennyiseg, "tco2e": round(t, 3)})
    return sorted(out, key=lambda x: -x["tco2e"])


def _j(id_, cim, magyarazat, t, keplet, felt, tam, mezok) -> dict:
    t = round(max(t, 0.0), 2)
    return {"id": id_, "cim": cim, "magyarazat": magyarazat, "becsult_megtakaritas_tco2e": t,
            "becsult_megtakaritas_szoveg": f"≈ {_hu(t)} tCO2e/év" if t > 0 else "nem számszerűsíthető (kockázatcsökkentés, megfelelés)",
            "keplet": keplet, "feltetelezesek": felt, "tamogatas": tam, "forras_mezok": mezok}


def javaslatok(eredmeny: dict) -> list[dict]:
    """3–6 konkrét javaslat a számított értékekből, becsült megtakarítás szerint rendezve."""
    v = _ertekek(eredmeny)
    forr = {f["mezo"]: f for f in kibocsatasi_forrasok(eredmeny)}
    grid = F["villamos_halozat"]["kgco2e"]
    out: list[dict] = []

    # 1. Ökovezetés (gázolaj + benzin)
    uz = [forr[k] for k in ("E05", "E06") if k in forr]
    if uz:
        t = sum(f["tco2e"] for f in uz) * OKOVEZETES_MEGTAKARITAS
        liter = sum(f["mennyiseg"] for f in uz)
        out.append(_j("okovezetes", "Ökovezetési képzés és tankolásfigyelés a flottának",
                      "A sofőrök takarékos vezetési technikát tanulnak (egyenletes tempó, kevesebb üresjárat), "
                      "a tankolásokat havonta átnézik. Ez kevés pénzből gyorsan csökkenti az üzemanyag-fogyasztást.",
                      t, f"{_hu(liter, 0)} liter × {int(OKOVEZETES_MEGTAKARITAS * 100)}% × emissziós tényező = {_hu(t)} tCO2e/év "
                         f"(≈ {_hu(liter * OKOVEZETES_MEGTAKARITAS, 0)} liter kevesebb üzemanyag)",
                      [f"{int(OKOVEZETES_MEGTAKARITAS * 100)}% üzemanyag-megtakarítás képzés után (szakirodalmi tipikus érték 5–10%)",
                       f"gázolaj {F['gazolaj']['kgco2e']} kgCO2e/l, benzin {F['benzin']['kgco2e']} kgCO2e/l"],
                      _TAM_KEPZES, [f["mezo"] for f in uz]))

    # 2. Hőszivattyú a földgáz helyett
    if "E03" in forr:
        g = forr["E03"]
        hoigeny = g["kwh"] * HOSZIVATTYU_ARANY
        aram = hoigeny / HOSZIVATTYU_COP
        t = (hoigeny * F["foldgaz"]["kgco2e"] - aram * grid) / 1000
        out.append(_j("hoszivattyu", "A gázfűtés részleges kiváltása hőszivattyúval",
                      "A hőszivattyú a környezet hőjét hasznosítja, 1 kWh árammal kb. 3 kWh hőt ad. "
                      "Ha a fűtés nagy részét átveszi, a földgáz-felhasználás és a kibocsátás jelentősen csökken.",
                      t, f"({_hu(hoigeny, 0)} kWh gáz × {F['foldgaz']['kgco2e']} − {_hu(hoigeny, 0)} kWh ÷ {HOSZIVATTYU_COP:g} × {grid}) ÷ 1000 = {_hu(t)} tCO2e/év",
                      [f"a gázfogyasztás {int(HOSZIVATTYU_ARANY * 100)}%-a fűtés, és ezt a hőszivattyú kiváltja",
                       f"éves átlagos COP = {HOSZIVATTYU_COP:g}", f"a többlet áram hálózati, {grid} kgCO2e/kWh",
                       "technológiai (pl. sütőkemence) gázfelhasználásnál a kiváltható arány kisebb lehet"],
                      _TAM_ENERGIA, ["E03", "E01"]))

    # 3. Tetőnapelem a hálózati áram egy részére
    if "E01" in forr:
        e = forr["E01"]
        fedezett = e["kwh"] * NAPELEM_LEFEDETTSEG
        kwp = fedezett / NAPELEM_FAJLAGOS
        t = fedezett * grid / 1000
        out.append(_j("napelem", f"Tetőnapelem kb. {_hu(kwp, 0)} kWp teljesítménnyel",
                      "A tetőre szerelt napelem a nappali áramfogyasztás egy részét saját termelésből fedezi, "
                      "így kevesebb áramot kell a hálózatból venni.",
                      t, f"{_hu(e['kwh'], 0)} kWh × {int(NAPELEM_LEFEDETTSEG * 100)}% = {_hu(fedezett, 0)} kWh; "
                         f"{_hu(fedezett, 0)} ÷ {NAPELEM_FAJLAGOS} kWh/kWp = {_hu(kwp, 1)} kWp; {_hu(fedezett, 0)} kWh × {grid} ÷ 1000 = {_hu(t)} tCO2e/év",
                      [f"a hálózati áram {int(NAPELEM_LEFEDETTSEG * 100)}%-át helyben felhasznált napenergia váltja ki",
                       f"{NAPELEM_FAJLAGOS} kWh/kWp/év fajlagos termelés", "elegendő, megfelelő tájolású tetőfelület"],
                      _TAM_ENERGIA, ["E01"]))

    # 4. LED-es világítás
    if "E01" in forr:
        e = forr["E01"]
        t = e["kwh"] * LED_MEGTAKARITAS * grid / 1000
        out.append(_j("led", "Világítás korszerűsítése LED-re, mozgásérzékelőkkel",
                      "A régi fénycsöves világítás cseréje gyorsan megtérül és az áramszámlán azonnal látszik.",
                      t, f"{_hu(e['kwh'], 0)} kWh × {int(LED_MEGTAKARITAS * 100)}% × {grid} ÷ 1000 = {_hu(t)} tCO2e/év",
                      [f"a villamosenergia-fogyasztás {int(LED_MEGTAKARITAS * 100)}%-a takarítható meg (ha még nem LED a világítás)"],
                      _TAM_ENERGIA, ["E01"]))

    # 5. Szelektív gyűjtés
    h01, h07 = _n(v.get("H01")), _n(v.get("H07"))
    if h01 > 0 and h07 < CEL_UJRAHASZNOSITAS:
        tobblet = h01 * (CEL_UJRAHASZNOSITAS - h07) / 100
        out.append(_j("szelektiv", "Szelektív hulladékgyűjtés bevezetése vagy bővítése",
                      f"Az újrahasznosítási arány most {_hu(h07, 1)}%. Külön gyűjtőkkel (papír, műanyag, fém, szerves) "
                      f"és megfelelő átvevővel a hulladék nagyobb része újrahasznosítható.",
                      0.0, f"cél {CEL_UJRAHASZNOSITAS:g}%: ({CEL_UJRAHASZNOSITAS:g} − {_hu(h07, 1)}) ÷ 100 × {_hu(h01, 3)} t = "
                           f"{_hu(tobblet, 3)} t-val több hulladék újrahasznosítása évente",
                      [f"célérték: {CEL_UJRAHASZNOSITAS:g}% újrahasznosítási arány", "a hulladék mennyisége változatlan"],
                      _TAM_HULLADEK, ["H01", "H04", "H07"]))

    # 6. Környezetvédelmi szabályzat
    if v.get("P01") is not True:
        out.append(_j("kornyezeti_szabalyzat", "Írásos környezetvédelmi szabályzat (politika) elfogadása",
                      "Egy 1–2 oldalas dokumentum rögzíti a cég környezeti céljait (pl. energia, hulladék) és a felelősöket. "
                      "A nagy vevők beszállítói kérdőívei gyakran rákérdeznek.",
                      0.0, "nem számszerűsíthető – megfelelési és üzleti előny", ["a P01 válasz jelenleg nem „igen”"],
                      _TAM_SZABALYZAT, ["P01"]))

    # 7. Visszaélés-bejelentési rendszer (≥ 50 fő)
    if v.get("P05") is not True and _n(v.get("M01")) >= 50:
        out.append(_j("visszaeles", "Visszaélés-bejelentési rendszer kialakítása",
                      "50 fő feletti létszámnál jogszabály írhatja elő belső visszaélés-bejelentési csatorna működtetését – "
                      "ellenőrizze jogásszal az Önökre vonatkozó kötelezettséget.",
                      0.0, f"létszám {int(_n(v.get('M01')))} fő ≥ 50 és a P05 válasz nem „igen”",
                      ["a kötelezettség pontos feltételeit a hatályos jogszabály határozza meg"],
                      _TAM_SZABALYZAT, ["M01", "P05"]))

    # Rendezés: becsült megtakarítás szerint, azonos (0) értéknél eredeti sorrend; legfeljebb 6
    out = sorted(out, key=lambda j: -j["becsult_megtakaritas_tco2e"])
    if len(out) > 6:
        # a nem számszerűsíthető (megfelelési) javaslatokból is maradjon legalább egy, ha van
        szam = [j for j in out if j["becsult_megtakaritas_tco2e"] > 0][:5]
        egyeb = [j for j in out if j["becsult_megtakaritas_tco2e"] <= 0]
        out = (szam + egyeb)[:6]
    return out
