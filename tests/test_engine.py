"""A motor egységtesztjei: mintacégek a referenciával + szintetikus buktatók (MJ, GJ, LPG, átnyúló időszak)."""
import json
from pathlib import Path

import pytest

from esg.docs import Doc
from esg.invoices import parse_fuel_text, parse_pb, parse_utility, repair_ocr_fuel_line
from esg.util import num, year_share
from datetime import date

ROOT = Path(__file__).resolve().parent.parent


def doc(text, tipus, rel="x.pdf"):
    return Doc(Path(rel), rel, tipus, ".pdf", text=text, pages=[text])


def test_num_hu():
    assert num("4 475") == 4475
    assert num("34,27") == 34.27
    assert num("−8 092") == -8092
    assert num("1.234,5") == 1234.5


def test_year_share():
    assert year_share(date(2024, 12, 1), date(2025, 1, 31)) == pytest.approx(31 / 62)
    assert year_share(date(2025, 3, 1), date(2025, 3, 31)) == 1


def test_gas_mj():
    t = parse_utility(doc("Földgázszámla\nSzámla sorszáma A-1\nElszámolási időszak 2025.02.01. – 2025.02.28.\nElszámolt energia 360 000 MJ\n", "foldgaz"))
    assert t[0].egyseg == "MJ" and t[0].mennyiseg == 360000


def test_gas_m3_hoertek():
    t = parse_utility(doc("Elszámolási időszak 2025.02.01. – 2025.02.28.\nElfogyasztott gázmennyiség 1 000 m³\nElszámolási hőérték 34,2 MJ/m³\n", "foldgaz"))
    assert t[0].egyseg == "m³" and t[0].extra["hoertek"] == 34.2


def test_district_heat_gj():
    t = parse_utility(doc("Távhőszámla\nElszámolási időszak 2025.01.01. – 2025.01.31.\nElszámolt hőmennyiség 42,5 GJ\n", "tavho"))
    assert t[0].egyseg == "GJ" and t[0].mennyiseg == 42.5


def test_correction_invoice():
    t = parse_utility(doc("Helyesbítő számla (földgáz)\nHelyesbített számla KMG-1\nElszámolási időszak 2025.03.01. – 2025.03.31.\nHelyes mennyiség 3 625 m³ / 34 508 kWh\n", "foldgaz"))
    assert t[0].mennyiseg == 34508 and t[0].helyesbitett == "KMG-1"


def test_fuel_lines_and_non_fuel():
    txt = ("2025.01.01. Cegléd, Pesti út MNT-101 Gázolaj 43,47 l 621,48 27 016\n"
           "2025.01.09. Győr, Fehérvári út MNT-201 Autómosó – prémium 1,00 db 4 990,00 4 990\n"
           "2025.01.08. M3 Füzesabony pihenő MNT-104 Benzin 95 32,59 l 589,01 19 196\n")
    items, bad = parse_fuel_text(doc(txt, "uzemanyag"), txt)
    kinds = [i.tipus for i in items]
    assert kinds == ["gazolaj", "nem_uzemanyag", "benzin"] and not bad


def test_fuel_excluded_rows_are_reported_per_statement(tmp_path, monkeypatch):
    from esg import engine

    gazolaj = doc(
        "2025.01.01. Cegléd MNT-101 Gázolaj 43,47 l 621,48 27 016\n"
        "2024.12.31. Cegléd MNT-101 Gázolaj ? l 621,48 27 016\n"
        "2025.01.02. Cegléd MNT-101 Gázolaj ? l 621,48 27 016\n"
        "2025.01.03. Cegléd MNT-101 AdBlue ? l 621,48 27 016\n"
        "2025.01.04. Cegléd MNT-101 Gázolaj 40,0 l ?? ??\n"
        "2025.01.05. Elszámolási időszak\n",
        "uzemanyag", "szamlak/uzemanyag/gazolaj.pdf",
    )
    benzin = doc(
        "2025.01.08. M3 Füzesabony MNT-104 Benzin 95 32,59 l 589,01 19 196\n"
        "2026.01.08. M3 Füzesabony MNT-104 Benzin 95 32,59 l 589,01 19 196\n",
        "uzemanyag", "szamlak/uzemanyag/benzin.pdf",
    )
    monkeypatch.setattr(engine, "load_docs", lambda _base: [gazolaj, benzin])

    eredmeny = engine.run(str(tmp_path), use_llm=False)

    kod = "UZEMANYAG_KIMARADT_TETEL"
    jelzesek = [a for a in eredmeny["anomaliak"] if a["kod"] == kod]
    assert len(jelzesek) == 2
    leirasok = {a["dokumentum"]: a["leiras"] for a in jelzesek}
    assert "1 másik évre esik" in leirasok[gazolaj.rel]
    assert "1 mennyisége nem olvasható" in leirasok[gazolaj.rel]
    assert "1 másik évre esik" in leirasok[benzin.rel]
    assert "nem olvasható" not in leirasok[benzin.rel]
    assert kod not in eredmeny["kimenet"]["anomaliak"]

    ertekek = eredmeny["kimenet"]["ertekek"]
    assert ertekek["E05"] == pytest.approx(43.47 * engine.F["gazolaj"]["kwh"] / 1000)
    assert ertekek["E06"] == pytest.approx(32.59 * engine.F["benzin"]["kwh"] / 1000)
    assert ertekek["G01"] == pytest.approx(
        (43.47 * engine.F["gazolaj"]["kgco2e"] + 32.59 * engine.F["benzin"]["kgco2e"]) / 1000
    )
    mezok = {m["id"]: m for m in eredmeny["mezok"]}
    for mezo, forras, liter in (("E05", gazolaj.rel, 43.47), ("E06", benzin.rel, 32.59)):
        osszegzes, = [f for f in mezok[mezo]["forrasok"] if f["dokumentum"] == forras and f["egyseg"] == "l"]
        assert osszegzes["ertek"] == pytest.approx(liter)
        assert osszegzes["reszlet"].startswith("1 tankolás,")


def test_ocr_repair_checksum():
    t = repair_ocr_fuel_line(doc("", "uzemanyag"), "2025.08.02. (Győr, Fehérvári út MNT-302 Gázolaj 339841 61408 — (208691.")
    assert t and t.mennyiseg == pytest.approx(339.84)


def test_pb_palack():
    t = parse_pb(doc("Teljesítési időszak 2025.01.01. – 2025.03.31.\nTargoncagáz palack 11,5 kg (töltetcsere) 23 db 9 850,00 Ft/db 226 550\n", "pb_gaz"))
    assert t[0].mennyiseg == pytest.approx(23 * 11.5) and t[0].extra["palack"]


@pytest.mark.parametrize("cid", ["01", "02"])
def test_sample_companies_match_reference(cid):
    from tests.compare import check
    p, bad, extra, miss, _ = check(cid)
    assert p == pytest.approx(30.0), bad
    assert not extra and not miss


def test_ocr_plausibility_check():
    from esg.engine import _plausible
    from esg.invoices import Tetel
    ok = Tetel("x", "villamos_energia", 100.0, "kWh", "", date(2025, 1, 1), date(2025, 1, 31), nyito=1000, zaro=1100)
    bad = Tetel("x", "villamos_energia", 1000.0, "kWh", "", date(2025, 1, 1), date(2025, 1, 31), nyito=1000, zaro=1100)
    assert _plausible([ok]) and not _plausible([bad]) and not _plausible([])
