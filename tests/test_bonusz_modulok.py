"""Bónuszmodulok: fejlesztési javaslatok, VSME XLSX és xBRL-JSON."""
import io
import json
from pathlib import Path

import pytest
from openpyxl import load_workbook

from esg.javaslatok import TAMOGATAS_FIGYELMEZTETES, javaslatok, kibocsatasi_forrasok
from esg.vsme_export import CONCEPTS, vsme_xlsx, xbrl_json

ROOT = Path(__file__).resolve().parent.parent
CSOMAG = ROOT / "data" / "MKIK_ESG_versenyzoi_csomag"
MEZOK = json.loads((CSOMAG / "kimeneti_formatum" / "mezok.json").read_text(encoding="utf-8"))["mezok"]


def eredmeny(cid: str) -> dict:
    """Engine-szerű eredmény a fejlesztési referencia értékeiből (gyors, AI nélkül)."""
    ref = json.loads(next((CSOMAG / "fejlesztesi_referencia").glob(f"{cid}_*.json")).read_text(encoding="utf-8"))
    mappa = next((CSOMAG / "mintacegek").glob(f"{cid}_*"))
    adatok = json.loads((mappa / "00_cegadatok.json").read_text(encoding="utf-8"))
    mezok = [{**m, "ertek": ref["ertekek"].get(m["id"]), "keplet": "teszt", "forrasok": [{"dokumentum": "x.pdf", "reszlet": "y"}]}
             for m in MEZOK]
    return {"ceg": {"azonosito": cid, "cegnev": adatok["cegnev"], "adatok": adatok}, "mezok": mezok}


KULCSOK = {"id", "cim", "magyarazat", "becsult_megtakaritas_tco2e", "becsult_megtakaritas_szoveg", "keplet",
           "feltetelezesek", "tamogatas", "forras_mezok"}


@pytest.mark.parametrize("cid", ["01", "02", "03"])
def test_javaslatok(cid):
    e = eredmeny(cid)
    j = javaslatok(e)
    assert 3 <= len(j) <= 6
    for x in j:
        assert KULCSOK <= set(x)
        assert x["becsult_megtakaritas_tco2e"] >= 0
        assert x["feltetelezesek"] and x["tamogatas"]
    megt = [x["becsult_megtakaritas_tco2e"] for x in j]
    assert megt == sorted(megt, reverse=True)
    assert javaslatok(e) == j  # determinisztikus
    assert "pályázati kiírást" in TAMOGATAS_FIGYELMEZTETES


def test_kibocsatasi_forrasok_egyezik_scope12():
    e = eredmeny("03")
    g03 = next(m["ertek"] for m in e["mezok"] if m["id"] == "G03")
    assert sum(f["tco2e"] for f in kibocsatasi_forrasok(e)) == pytest.approx(g03, rel=0.01)


def test_javaslat_feltetelek():
    e = eredmeny("01")
    for m in e["mezok"]:
        if m["id"] == "P01":
            m["ertek"] = True
        if m["id"] in ("E05", "E06"):
            m["ertek"] = 0.0
    ids = {x["id"] for x in javaslatok(e)}
    assert "kornyezeti_szabalyzat" not in ids and "okovezetes" not in ids


def test_concepts_teljes():
    assert set(CONCEPTS) == {m["id"] for m in MEZOK}
    assert len(set(CONCEPTS.values())) == len(CONCEPTS)


def test_vsme_xlsx():
    wb = load_workbook(io.BytesIO(vsme_xlsx(eredmeny("02"))))
    assert wb.sheetnames[0] == "Leírás"
    for i in range(1, 12):
        assert f"B{i}" in wb.sheetnames
    b3 = [r for r in wb["B3"].iter_rows(values_only=True)]
    assert any(r[0] == "vsme:EnergyConsumptionTotal" for r in b3)
    assert "nem hivatalos" in str(wb["Leírás"]["A2"].value)


def test_xbrl_json():
    d = xbrl_json(eredmeny("01"))
    assert d["documentInfo"]["documentType"] == "https://xbrl.org/2021/xbrl-json"
    assert "nem hivatalos" in d["documentInfo"]["megjegyzes"]
    assert d["facts"]
    for f in d["facts"].values():
        assert f["dimensions"]["concept"].startswith("vsme:")
        assert f["dimensions"]["period"].startswith("2025-01-01")
        assert f["dimensions"]["entity"] == "scheme:99100071-2-03"
    assert d["facts"]["f-E08"]["dimensions"]["unit"] == "unit:MWh"
    json.dumps(d)
