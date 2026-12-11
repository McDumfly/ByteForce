"""NAV Online Számla import és évről évre összehasonlítás – egységtesztek."""
import json
from pathlib import Path

import pytest

from esg import elozo_ev, nav

ROOT = Path(__file__).resolve().parent.parent
NAV_DEMO = ROOT / "data" / "demo_nav" / "01_NAV_online_szamla_export_FIKTIV.xml"
ELOZO = ROOT / "data" / "demo_elozo_ev"
REF = ROOT / "data" / "MKIK_ESG_versenyzoi_csomag" / "fejlesztesi_referencia"


# ------------------------------------------------------------------ NAV
def test_nav_demo_tetelek():
    t = nav.nav_tetelek(NAV_DEMO)
    tip = {(x["tipus"], x["szamlaszam"]): x for x in t}
    assert ("gazolaj", "FIKT-DIZ-2025-0042") in tip
    assert tip[("gazolaj", "FIKT-DIZ-2025-0042")]["mennyiseg"] == 500.0
    assert tip[("lpg_kg", "FIKT-PB-2025-0107")]["mennyiseg"] == pytest.approx(69.0)
    assert tip[("gazolaj", "FIKT-DIZ-2025-0042")]["forras"] == "NAV Online Számla: FIKT-DIZ-2025-0042, 1. sor"
    # AdBlue, palackbetétdíj, rendszerhasználati díj nem energia
    assert not any("adblue" in x["leiras"].lower() for x in t)
    assert not any("betét" in x["leiras"].lower() for x in t)
    assert sum(1 for x in t if x["tipus"] == "foldgaz") == 1


def test_nav_duplikacio():
    t = nav.nav_tetelek(NAV_DEMO.read_bytes())
    ossz, tartott, dup = nav.osszesit(t, {"kmg-2025-0201005 "})
    assert ossz == {"gazolaj": 500.0, "lpg_kg": pytest.approx(69.0)}
    assert [d["szamlaszam"] for d in dup] == ["KMG-2025-0201005"]
    assert len(tartott) == 2


def test_nav_mertekegysegek_nevter_nelkul():
    xml = """<root><invoiceData><invoiceNumber>X1</invoiceNumber><invoiceIssueDate>2025-02-01</invoiceIssueDate>
    <line><lineNumber>1</lineNumber><lineDescription>Villamos energia</lineDescription><quantity>1,5</quantity><unitOfMeasure>OWN</unitOfMeasure><unitOfMeasureOwn>MWh</unitOfMeasureOwn></line>
    <line><lineNumber>2</lineNumber><lineDescription>Foldgaz</lineDescription><quantity>360</quantity><unitOfMeasure>OWN</unitOfMeasure><unitOfMeasureOwn>MJ</unitOfMeasureOwn></line>
    <line><lineNumber>3</lineNumber><lineDescription>Benzin ESZ-95</lineDescription><quantity>40</quantity><unitOfMeasure>LITER</unitOfMeasure></line>
    <line><lineNumber>4</lineNumber><lineDescription>Autómosás</lineDescription><quantity>1</quantity><unitOfMeasure>PIECE</unitOfMeasure></line>
    </invoiceData></root>""".encode("utf-8")
    t = {x["tipus"]: x for x in nav.nav_tetelek(xml)}
    assert t["villamos_energia"]["mennyiseg"] == 1500.0
    assert t["foldgaz"]["mennyiseg"] == pytest.approx(100.0)
    assert t["benzin"]["mennyiseg"] == 40.0
    assert len(t) == 3


def test_nav_hibas_xml():
    with pytest.raises(ValueError):
        nav.nav_tetelek(b"<nem xml")


def test_nav_fajlok(tmp_path):
    (tmp_path / "nav").mkdir()
    (tmp_path / "nav" / "a.xml").write_text("<x/>")
    (tmp_path / "b.xml").write_bytes(NAV_DEMO.read_bytes())
    (tmp_path / "c.xml").write_text("<egyeb/>")
    assert sorted(p.name for p in nav.nav_fajlok(tmp_path)) == ["a.xml", "b.xml"]


def test_mintaceg_mappaban_nincs_nav():
    for d in (ROOT / "data" / "MKIK_ESG_versenyzoi_csomag" / "mintacegek").iterdir():
        if d.is_dir():
            assert nav.nav_fajlok(d) == []


# ------------------------------------------------------------------ előző év
def test_elozo_ev_beolvas_demo():
    for p in sorted(ELOZO.glob("*_FIKTIV.json")):
        e = elozo_ev.beolvas(p.read_bytes())
        assert e["ev"] == 2024
        assert "FIKTÍV" in e["megjegyzes"]
        assert "G03" in e["ertekek"]
    assert len(list(ELOZO.glob("*_FIKTIV.json"))) == 3


def test_elozo_ev_osszehasonlit():
    akt = json.loads(next(REF.glob("01_*.json")).read_text(encoding="utf-8"))["ertekek"]
    elo = elozo_ev.beolvas(next(ELOZO.glob("01_*.json")).read_bytes())
    sorok = {s["id"]: s for s in elozo_ev.osszehasonlit(akt, elo)}
    g = sorok["G03"]
    assert g["valtozas_szazalek"] == pytest.approx((akt["G03"] / elo["ertekek"]["G03"] - 1) * 100)
    assert g["irany"] == "↓" and g["jo_irany"] is True
    assert sorok["H07"]["irany"] == "↑" and sorok["H07"]["jo_irany"] is True
    assert sorok["E11"]["valtozas_szazalek"] is None  # előző év 0 → nincs %
    assert set(sorok) <= set(elozo_ev.KULCS_MEZOK)


def test_cel_ertekel():
    c = elozo_ev.cel_ertekel({"mezo": "G03", "valtozas_szazalek": -10, "bazis_ev": 2025, "cel_ev": 2027}, {"G03": 200.0})
    assert c["bazis_ertek"] == 200.0
    assert c["cel_ertek"] == pytest.approx(180.0)
    assert c["eves_valtozas_szazalek"] == pytest.approx((0.9 ** 0.5 - 1) * 100)
    assert "2027" in c["szoveg"] and "csökkentése" in c["szoveg"]
    c2 = elozo_ev.cel_ertekel({"mezo": "G03", "valtozas_szazalek": -20, "bazis_ev": 2024, "cel_ev": 2027},
                              {"G03": 200.0}, {"ertekek": {"G03": 250.0}})
    assert c2["bazis_ertek"] == 250.0 and c2["cel_ertek"] == pytest.approx(200.0)
    with pytest.raises(ValueError):
        elozo_ev.cel_ertekel({"mezo": "XX", "valtozas_szazalek": -10}, {})


@pytest.mark.parametrize("rossz", [b"nem json", b"[1,2]", b'{"formatum":"MKIK-ESG-2026"}',
                                   b'{"formatum":"MAS","ertekek":{"G03":1}}', b'{"ertekek":{"ZZ":1}}'])
def test_elozo_ev_hibas(rossz):
    with pytest.raises(ValueError):
        elozo_ev.beolvas(rossz)
