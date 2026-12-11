import shutil
from pathlib import Path

import pytest

from esg.szken_ocr import _Row, _confirmed_quantity, _one_digit_off, fuel_scan_rows

CSOMAG = Path(__file__).resolve().parent.parent / "data/MKIK_ESG_versenyzoi_csomag"


def _row(quantity, price, gross):
    return _Row(0.0, "gazolaj", quantity, price, gross)


def test_one_digit_off():
    assert _one_digit_off(318.65, 313.65)
    assert not _one_digit_off(480.63, 318.65)
    assert not _one_digit_off(31.86, 318.65)


def test_misread_total_does_not_invent_quantity():
    # valós OCR-olvasatok: az összeg 196 714 helyett kétszer 296 714
    readings = [_row(313.65, 17.34, 296714), _row(318.65, 617.34, 296714), _row(318.65, 617.34, 296724)]
    assert _confirmed_quantity(readings) == 318.65


def test_arithmetic_repairs_single_digit_misread():
    readings = [_row(328.65, 617.34, 196714), _row(313.65, 17.34, 196714), _row(318.65, 627.34, 196714)]
    assert _confirmed_quantity(readings) == 318.65


@pytest.mark.skipif(not shutil.which("tesseract"), reason="nincs tesseract")
def test_scanned_statement_diesel_total():
    mappa = CSOMAG / "mintacegek/03_Tiszaut_Trans_Kft/szamlak/uzemanyag"
    oldalak = sorted(mappa.glob("*SZKENNELT*"))
    if not oldalak:
        pytest.skip("nincs mintacsomag")
    liter = sum(q for p in oldalak for kind, q in fuel_scan_rows(p) if kind == "gazolaj")
    assert liter == pytest.approx(27892.66, abs=0.01)
