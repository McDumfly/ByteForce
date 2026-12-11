import io

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook


@pytest.fixture
def kliens(monkeypatch):
    from app import main
    from app.munkamenet import HibasKeres

    def ellenorzott(sid):
        if sid != "pelda":
            raise HibasKeres("Még nem történt feldolgozás.")
        return {"ceg": {"azonosito": "01", "cegnev": "Árvíztűrő Kft.", "adatok": {"targyev": 2025}},
                "mezok": [{"id": "E08", "ertek": 57.125}]}

    monkeypatch.setattr(main, "_kesz", ellenorzott)
    monkeypatch.delenv("ESG_JELSZO", raising=False)
    return TestClient(main.app)


def test_efrag_exporthoz_feldolgozas_kell(kliens):
    response = kliens.get("/api/export/vsme_efrag", params={"sid": "nincs"})
    assert response.status_code == 400
    assert "feldolgozás" in response.json()["hiba"]


def test_hivatalos_sablon_api_letoltes(kliens):
    response = kliens.get("/api/export/vsme_efrag", params={"sid": "pelda"})
    assert response.status_code == 200, response.text
    assert response.headers["Content-Disposition"] == 'attachment; filename="ESG_01_EFRAG-VS-2.0.1.xlsx"'
    assert response.headers["Cache-Control"] == "no-store"
    workbook = load_workbook(io.BytesIO(response.content), read_only=True)
    try:
        assert workbook["General Information"]["D3"].value == "Árvíztűrő Kft."
        assert workbook["Environmental Disclosures"]["G5"].value == 57.125
    finally:
        workbook.close()


def test_hivatalos_xbrl_kulon_jelzi_a_hianyzo_konvertert(kliens, monkeypatch):
    monkeypatch.delenv("EFRAG_CONVERTER", raising=False)
    response = kliens.get("/api/export/vsme_efrag_xbrl", params={"sid": "pelda"})
    assert response.status_code == 503
    assert "konverter" in response.json()["hiba"]


def test_a_konverter_altal_elutasitott_xbrl_nem_toltheto_le(kliens, monkeypatch):
    from esg import efrag_xbrl
    import subprocess

    def sikertelen_konverzio(*args, **kwargs):
        source, target = args[0][3:5]
        from pathlib import Path
        assert Path(source).read_bytes().startswith(b"PK")
        Path(target).write_bytes(b"<html>not validated</html>")
        return subprocess.CompletedProcess(args[0], 0,
                                          'EFRAG_RESULT={"valid":false,"errors":["Missing identifier"]}', "")

    from pathlib import Path
    monkeypatch.setenv("EFRAG_CONVERTER", str(Path(__file__)))
    monkeypatch.setenv("EFRAG_TAXONOMY", str(Path(__file__).parent))
    monkeypatch.setattr(efrag_xbrl.subprocess, "run", sikertelen_konverzio)
    response = kliens.get("/api/export/vsme_efrag_xbrl", params={"sid": "pelda"})
    assert response.status_code == 422
    assert response.json()["hiba"] == "Missing identifier"
