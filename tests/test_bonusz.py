"""Bónuszfunkciók: újraszámolás kézi módosítás után, jóváhagyás, javaslatok, előző év, célok,
tanácsadói nézet, VSME/xBRL export, NAV-import, saját kérdőívsablon (FastAPI TestClient)."""
from __future__ import annotations

import io
import json
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def k(tmp_path_factory):
    os.environ["ESG_MUNKA"] = str(tmp_path_factory.mktemp("munka_bonusz"))
    import app.config as config
    config.MUNKA = Path(os.environ["ESG_MUNKA"])
    from app.main import app
    return TestClient(app)


@pytest.fixture(scope="module")
def sid(k):
    r = k.post("/api/ceg", data={"mintaceg": "01_Kovaszos_Kenyer_Kft"})
    assert r.status_code == 200, r.text
    s = r.json()["sid"]
    v = json.loads((ROOT / "tests" / "valaszok" / "01.json").read_text(encoding="utf-8"))
    assert k.post("/api/valaszok", json={"sid": s, "valaszok": v}).status_code == 200
    return s


def _m(e, fid):
    return next(m for m in e["mezok"] if m["id"] == fid)


def test_kezi_modositas_ujraszamol(k, sid):
    e0 = k.get("/api/eredmeny", params={"sid": sid}).json()
    r = k.post("/api/felulbiralas", json={"sid": sid, "mezo": "E03", "ertek": "100", "megjegyzes": "mérőleolvasás"})
    assert r.status_code == 200, r.text
    e = r.json()
    assert _m(e, "E03")["ertek"] == 100.0 and _m(e, "E03")["kezi"]
    assert any(f["dokumentum"] == "kézzel módosítva" and "mérőleolvasás" in f["reszlet"] for f in _m(e, "E03")["forrasok"])
    assert _m(e, "E08")["ertek"] == pytest.approx(_m(e0, "E08")["ertek"] - _m(e0, "E03")["ertek"] + 100)
    assert _m(e, "G01")["ertek"] < _m(e0, "G01")["ertek"]
    assert _m(e, "G03")["ertek"] == pytest.approx(_m(e, "G01")["ertek"] + _m(e, "G02")["ertek"])
    # visszaállítás → eredeti érték
    e2 = k.post("/api/felulbiralas", json={"sid": sid, "mezo": "E03", "torles": True}).json()
    assert _m(e2, "G03")["ertek"] == pytest.approx(_m(e0, "G03")["ertek"])


def test_jovahagyas_es_pdf(k, sid):
    e = k.post("/api/jovahagyas", json={"sid": sid, "nev": "Teszt Elek"}).json()
    assert e["jovahagyas"]["nev"] == "Teszt Elek"
    assert k.get("/api/export/pdf", params={"sid": sid}).status_code == 200
    # módosítás után újra jóvá kell hagyni
    e = k.post("/api/felulbiralas", json={"sid": sid, "mezo": "V01", "ertek": "10", "megjegyzes": "x"}).json()
    assert e["jovahagyas"] is None
    k.post("/api/felulbiralas", json={"sid": sid, "mezo": "V01", "torles": True})


def test_javaslatok_az_eredmenyben(k, sid):
    e = k.get("/api/eredmeny", params={"sid": sid}).json()
    assert 3 <= len(e["javaslatok"]) <= 6
    assert "pályázati kiírást" in e["tamogatas_figyelmeztetes"]


def test_elozo_ev_es_celok(k, sid):
    e = k.post("/api/elozo_ev", data={"sid": sid, "demo": "1"}).json()
    assert e["elozo_ev"]["ev"] == 2024 and any(s["id"] == "G03" for s in e["elozo_ev"]["sorok"])
    e = k.post("/api/celok", json={"sid": sid, "celok": [{"mezo": "G03", "valtozas_szazalek": "-10", "bazis_ev": 2025, "cel_ev": 2027}]}).json()
    assert e["celok"][0]["cel_ertek"] == pytest.approx(_m(e, "G03")["ertek"] * 0.9)
    assert k.get("/api/export/pdf", params={"sid": sid}).status_code == 200
    r = k.post("/api/elozo_ev", data={"sid": sid}, files={"file": ("x.json", b"nem json", "application/json")})
    assert r.status_code == 400


def test_vsme_xlsx_es_xbrl(k, sid):
    r = k.get("/api/export/vsme_xlsx", params={"sid": sid})
    wb = load_workbook(io.BytesIO(r.content))
    assert {"B1", "B3", "B11"} <= set(wb.sheetnames)
    x = k.get("/api/export/xbrl", params={"sid": sid}).json()
    assert "documentInfo" in x and x["facts"]


def test_nav_import_es_kerdoiv_sablon(k, sid):
    e0 = k.get("/api/eredmeny", params={"sid": sid}).json()
    xml = (ROOT / "data" / "demo_nav" / "01_NAV_online_szamla_export_FIKTIV.xml").read_bytes()
    e = k.post("/api/nav", data={"sid": sid}, files={"file": ("nav.xml", xml, "application/xml")}).json()
    assert _m(e, "E05")["ertek"] > _m(e0, "E05")["ertek"]
    assert _m(e, "E03")["ertek"] == pytest.approx(_m(e0, "E03")["ertek"])  # duplikált számla kiszűrve
    assert any("NAV Online Számla" in f["dokumentum"] for f in _m(e, "E05")["forrasok"])
    sablon = {"kerdesek": [{"id": "X1", "kerdes": "Teljes energiafelhasználás?", "mezo": "E08", "mertekegyseg": "MWh"}]}
    e = k.post("/api/kerdoiv_sablon", data={"sid": sid}, files={"file": ("s.json", json.dumps(sablon).encode(), "application/json")}).json()
    assert [s["id"] for s in e["kerdoiv"]] == ["X1"] and e["kerdoiv"][0]["valasz"] != "nincs adat"
    assert k.get("/api/export/kerdoiv", params={"sid": sid, "formatum": "xlsx"}).status_code == 200


def test_ugyfelek(k, sid):
    lista = k.get("/api/ugyfelek").json()
    sor = next(u for u in lista if u["sid"] == sid)
    assert sor["cegnev"] and sor["keszultseg"] > 0
    uj = k.post("/api/ceg", data={"mintaceg": "02_Precizfem_Kft"}).json()["sid"]
    assert k.delete(f"/api/ugyfelek/{uj}").status_code == 200
    assert all(u["sid"] != uj for u in k.get("/api/ugyfelek").json())
