import io
from pathlib import Path
from zipfile import ZipFile

import pytest
from openpyxl import load_workbook

from esg.efrag_template import VERSION, fill_official_template


FIXTURE = Path(__file__).resolve().parents[1] / "config" / "efrag" / f"VS-Digital-Template-{VERSION}.xlsx"


def _result(metrics=None, metadata=None):
    return {
        "ceg": {"cegnev": "=Minta & <Vállalat> Kft.", "adatok": metadata or {}},
        "mezok": [{"id": name, "ertek": value} for name, value in (metrics or {}).items()],
        "kimenet": {"ertekek": {"E08": 0.0, "G01": 0.0, "C01": 0, "C02": 0, "J01": False}},
    }


def test_official_template_preserves_controls_formulas_and_structure():
    original = FIXTURE.read_bytes()
    result = fill_official_template(original, _result(
        {"M01": 18, "E08": 42.5, "G01": 12.5, "G02": 8.5, "V01": 21,
         "M05": 5, "M02": 4, "M03": 2, "S01": 1, "S03": 123, "J01": False, "C01": 1, "C02": 0},
        {"targyev": 2025, "merlegfoosszeg_mft": 20.25, "netto_arbevetel_mft": 312.4},
    ))
    with ZipFile(io.BytesIO(original)) as before, ZipFile(io.BytesIO(result)) as after:
        assert before.namelist() == after.namelist()
        assert {name for name in after.namelist() if before.read(name) != after.read(name)} == {
            "xl/workbook.xml", *(f"xl/worksheets/sheet{i}.xml" for i in range(4, 8))
        }
        assert b'fullCalcOnLoad="1"' in after.read("xl/workbook.xml")

    book = load_workbook(io.BytesIO(result), read_only=True)
    try:
        b1 = book["General Information"]
        assert b1["D3"].value == "=Minta & <Vállalat> Kft."
        assert b1["D3"].data_type == "s"
        assert b1["D5"].value == "HUF"
        assert [b1[c].value for c in ("D6", "D7", "D8", "D10", "D11", "D12")] == [2025, 1, 1, 2025, 12, 31]
        assert b1["D9"].data_type == "f"
        assert [b1[c].value for c in ("E278", "E279", "E280", "E281", "E282")] == [
            20_250_000, 312_400_000, 18, "At the end of the reporting period", "Headcount"
        ]
        assert b1["E4"].value is None

        env = book["Environmental Disclosures"]
        assert [env[c].value for c in ("G5", "D22", "D23", "D296")] == [42.5, 12.5, 8.5, 21]
        assert env["D25"].data_type == "f"
        social = book["Social Disclosures"]
        assert [social[c].value for c in ("D10", "D18", "D19", "D142")] == [5, 4, 2, "NO"]
        assert social["D133"].value is None  # Az MKIK és a VS baleset-meghatározása eltér.
        assert social["D135"].data_type == "f"
        governance = book["Governance Disclosures"]
        assert governance["H5"].value is True
        assert governance["H6"].value == 1
        assert governance["H7"].value is None  # Az EFRAG cellája szigorúan pozitív összeget vár.
    finally:
        book.close()


def test_official_template_keeps_unavailable_values_blank():
    result = fill_official_template(FIXTURE.read_bytes(), _result({"E08": 0.0, "G01": None, "G02": float("inf")}))
    book = load_workbook(io.BytesIO(result), read_only=True)
    try:
        env = book["Environmental Disclosures"]
        assert env["G5"].value == 0
        assert env["D22"].value is None
        assert env["D23"].value is None
        assert book["Social Disclosures"]["D142"].value is None
        assert book["Governance Disclosures"]["H6"].value is None
    finally:
        book.close()


def test_official_template_only_affirms_minimum_wage_without_collective_coverage():
    original = FIXTURE.read_bytes()
    for coverage, expected in ((None, None), (40.0, None), (0.0, "YES")):
        result = fill_official_template(original, _result({"J01": True, "J03": coverage}))
        book = load_workbook(io.BytesIO(result), read_only=True)
        try:
            assert book["Social Disclosures"]["D142"].value == expected
        finally:
            book.close()


def test_official_template_rejects_modified_package():
    with pytest.raises(ValueError, match=r"2\.0\.1"):
        fill_official_template(FIXTURE.read_bytes() + b"modified", _result())
