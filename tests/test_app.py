"""A webes felület tesztjei (FastAPI TestClient).

Futtatás: make test   (vagy: python -m pytest -q)
A kimeneteket a verseny saját ellenorzo.py-jával is ellenőrizzük.
"""
from __future__ import annotations

import importlib.util
import io
import json
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent.parent
CSOMAG = ROOT / "data" / "MKIK_ESG_versenyzoi_csomag"
CEGEK = {"01": "01_Kovaszos_Kenyer_Kft", "02": "02_Precizfem_Kft", "03": "03_Tiszaut_Trans_Kft"}


@pytest.fixture(scope="session")
def ellenorzo():
    spec = importlib.util.spec_from_file_location("ellenorzo", CSOMAG / "kimeneti_formatum" / "ellenorzo.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="session")
def kliens(tmp_path_factory):
    import os
    os.environ["ESG_MUNKA"] = str(tmp_path_factory.mktemp("munka"))
    import app.config as config
    config.MUNKA = Path(os.environ["ESG_MUNKA"])
    from app.main import app
    return TestClient(app)


def _valaszok(cid: str, kerdesek: list[dict]) -> dict:
    """A tulajdonos válaszai (tests/valaszok), ha vannak; különben semleges alapérték."""
    p = ROOT / "tests" / "valaszok" / f"{cid}.json"
    alap = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    return {k["id"]: alap.get(k["id"], False if k["tipus"] == "igen_nem" else 0) for k in kerdesek}


@pytest.fixture(scope="session")
def kesz_ceg(kliens):
    """Mintacég 01 betöltve, feldolgozva, kérdések megválaszolva."""
    r = kliens.post("/api/ceg", data={"mintaceg": CEGEK["01"]})
    assert r.status_code == 200, r.text
    sid = r.json()["sid"]
    e = kliens.post("/api/feldolgozas", json={"sid": sid}).json()
    e = kliens.post("/api/valaszok", json={"sid": sid, "valaszok": _valaszok("01", e["kerdesek"])}).json()
    return sid, e


def test_oldal_betolt(kliens):
    r = kliens.get("/")
    assert r.status_code == 200
    assert "mesterséges intelligenciát használ" in r.text
    assert "nem szakértői tanácsadás" in r.text


def test_meta(kliens):
    m = kliens.get("/api/meta").json()
    assert [c["mappa"] for c in m["mintacegek"]] == list(CEGEK.values())
    assert m["ai"]["szolgaltato"] in ("nincs", "helyi", "kulso")


def test_tulajdonosi_valaszok_nem_kerul_at(kliens):
    sid = kliens.post("/api/ceg", data={"mintaceg": CEGEK["02"]}).json()["sid"]
    from app import munkamenet
    assert not list(munkamenet.mappa(sid).rglob("tulajdonosi_valaszok.md"))


def test_feldolgozas_54_mezo(kesz_ceg):
    _, e = kesz_ceg
    assert len(e["mezok"]) == 54
    assert all(m["ertek"] is not None for m in e["mezok"])
    for kulcs in ("ceg", "anomaliak", "kerdesek", "dokumentumok", "kimenet", "ai", "kerdoiv"):
        assert kulcs in e


def test_export_json_formatum(kliens, kesz_ceg, ellenorzo, tmp_path):
    sid, _ = kesz_ceg
    r = kliens.get(f"/api/export/json?sid={sid}")
    assert r.status_code == 200
    d = r.json()
    assert len(d["ertekek"]) == 54
    hibak, figy = ellenorzo.validate(d)
    assert hibak == [] and figy == []
    assert isinstance(d["ertekek"]["T03"], bool)
    assert isinstance(d["ertekek"]["M01"], int)


def test_export_csv_formatum(kliens, kesz_ceg, ellenorzo, tmp_path):
    sid, _ = kesz_ceg
    r = kliens.get(f"/api/export/csv?sid={sid}")
    assert r.status_code == 200
    p = tmp_path / "ki.csv"
    p.write_bytes(r.content)
    d, perr = ellenorzo.load(str(p))
    hibak, figy = ellenorzo.validate(d)
    assert perr == [] and hibak == [] and figy == []
    assert len(d["ertekek"]) == 54
    assert ";igen;" in r.text or ";nem;" in r.text


def test_csv_json_egyezik(kliens, kesz_ceg, ellenorzo, tmp_path):
    sid, _ = kesz_ceg
    j = kliens.get(f"/api/export/json?sid={sid}").json()
    p = tmp_path / "ki.csv"
    p.write_bytes(kliens.get(f"/api/export/csv?sid={sid}").content)
    c, _ = ellenorzo.load(str(p))
    for k, v in j["ertekek"].items():
        assert c["ertekek"][k] == pytest.approx(v), k


def test_pdf_es_kerdoiv(kliens, kesz_ceg):
    sid, _ = kesz_ceg
    pdf = kliens.get(f"/api/export/pdf?sid={sid}")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    import pdfplumber
    szoveg = "\n".join(p.extract_text() or "" for p in pdfplumber.open(io.BytesIO(pdf.content)).pages)
    for b in ("B1", "B2", "B3", "B6", "B7", "B8", "B9", "B10", "B11"):
        assert f"{b} –" in szoveg
    assert "nem szakértői tanácsadás" in szoveg
    k = kliens.get(f"/api/export/kerdoiv?sid={sid}&formatum=pdf")
    assert k.status_code == 200 and k.content.startswith(b"%PDF")
    x = kliens.get(f"/api/export/kerdoiv?sid={sid}&formatum=xlsx")
    ws = load_workbook(io.BytesIO(x.content)).active
    kodok = [row[0] for row in ws.iter_rows(min_row=5, values_only=True)]
    assert kodok == [f"K{i:02d}" for i in range(1, 23)]


def test_kerdoiv_terkep():
    from app.kimenet import kerdes_mezo_terkep
    t = kerdes_mezo_terkep()
    assert t["K03"] == "E08" and t["K05"] == "G01" and t["K12"] == "M01" and t["K22"] == "P06"


def test_felulbiralas_megjegyzes_kotelezo(kliens, kesz_ceg):
    sid, _ = kesz_ceg
    r = kliens.post("/api/felulbiralas", json={"sid": sid, "mezo": "V01", "ertek": "740", "megjegyzes": ""})
    assert r.status_code == 400


def test_felulbiralas_es_visszaallitas(kliens, ellenorzo):
    sid = kliens.post("/api/ceg", data={"mintaceg": CEGEK["01"]}).json()["sid"]
    kliens.post("/api/feldolgozas", json={"sid": sid})
    e = kliens.post("/api/felulbiralas", json={"sid": sid, "mezo": "V01", "ertek": "1 234", "megjegyzes": "vízóra leolvasás"}).json()
    v01 = next(m for m in e["mezok"] if m["id"] == "V01")
    assert v01["ertek"] == 1234 and v01["allapot"] == "kezi"
    assert v01["forrasok"][-1]["dokumentum"] == "kézzel módosítva"
    assert kliens.get(f"/api/export/json?sid={sid}").json()["ertekek"]["V01"] == 1234
    e = kliens.post("/api/felulbiralas", json={"sid": sid, "mezo": "V01", "torles": True}).json()
    assert next(m for m in e["mezok"] if m["id"] == "V01").get("allapot") != "kezi"


def test_zip_feltoltes(kliens):
    forras = CSOMAG / "mintacegek" / CEGEK["01"]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for p in forras.rglob("*"):
            if p.is_file():
                z.write(p, f"{CEGEK['01']}/{p.relative_to(forras)}")
    r = kliens.post("/api/ceg", files=[("files", ("ceg.zip", buf.getvalue(), "application/zip"))])
    assert r.status_code == 200, r.text
    assert "00_cegadatok.json" in r.json()["fajlok"]
    assert not any(".." in f for f in r.json()["fajlok"])


def test_mappa_feltoltes_relativ_utakkal(kliens):
    forras = CSOMAG / "mintacegek" / CEGEK["01"]
    fajlok = [p for p in forras.rglob("*") if p.is_file()][:5] + [forras / "00_cegadatok.json"]
    files = [("files", (p.name, p.read_bytes())) for p in fajlok]
    paths = [("paths", f"ceg/{p.relative_to(forras)}") for p in fajlok]
    r = kliens.post("/api/ceg", files=files, data={"paths": [p[1] for p in paths]})
    assert r.status_code == 200, r.text
    assert any("/" in f for f in r.json()["fajlok"])


def test_feltoltes_maximalis_osszmerete(kliens, monkeypatch):
    from app import config, main

    monkeypatch.setattr(main, "MAX_FELTOLTES", 10)
    assert kliens.get("/api/meta").json()["feltoltes_max_bajt"] == 10
    # érvényes PDF-fejléc kell: a feltöltés a tartalom elejét is ellenőrzi (adatvédelmi ág)
    files = [("files", ("a.pdf", b"%PDF-")), ("files", ("b.pdf", b"%PDF-"))]
    assert kliens.post("/api/ceg", files=files).status_code == 200

    korabbi_munkamenetek = set(config.MUNKA.iterdir())
    files.append(("files", ("c.pdf", b"9")))
    valasz = kliens.post("/api/ceg", files=files)
    assert valasz.status_code == 413
    assert valasz.json()["meret_bajt"] == 11
    assert valasz.json()["feltoltes_max_bajt"] == 10
    assert "Válasszon kevesebb fájlt vagy kisebb ZIP-csomagot." in valasz.json()["hiba"]
    assert set(config.MUNKA.iterdir()) == korabbi_munkamenetek


def test_ismeretlen_munkamenet(kliens):
    assert kliens.get("/api/export/json?sid=nincs").status_code == 400


def test_demo_motor_tartalek():
    """Ha a motor nem érhető el, a felület jól jelölt demó-eredménnyel működik tovább."""
    from app.motor import demo_eredmeny
    e = demo_eredmeny(str(CSOMAG / "mintacegek" / CEGEK["01"]), {})
    assert e["_demo"] is True and len(e["mezok"]) == 54


def test_referencia_osszevetes_mintaceggel(kesz_ceg):
    _, e = kesz_ceg
    ref = e["referencia"]
    assert ref["fajl"] == f"{CEGEK['01']}_referencia.json"
    assert (ref["egyezik"], ref["osszes"], ref["pont"], ref["elteresek"]) == (54, 54, 30.0, [])


def test_referencia_elteres_mintaertekkel_de_nem_veszi_at(kliens):
    sid = kliens.post("/api/ceg", data={"mintaceg": CEGEK["01"]}).json()["sid"]
    kliens.post("/api/feldolgozas", json={"sid": sid})
    e = kliens.post("/api/felulbiralas", json={"sid": sid, "mezo": "V01", "ertek": "740", "megjegyzes": "próba"}).json()
    elteres = {x["id"]: x for x in e["referencia"]["elteresek"]}
    assert elteres["V01"] == {"id": "V01", "ertek": 740, "minta": 733, "osszevetheto": True}
    # megválaszolatlan kérdésnél az export alapértéke számít, a minta mellette látszik
    assert elteres["P03"] == {"id": "P03", "ertek": False, "minta": True, "osszevetheto": True}
    assert kliens.get(f"/api/export/json?sid={sid}").json()["ertekek"]["V01"] == 740


def test_elteres_jelzes_letoltes_elott_de_nem_tilt(kliens):
    """A letöltési lépés a jóváhagyás és a fájlok előtt jelzi a mintától eltérő mezőket; a letöltés közben elérhető marad."""
    html = kliens.get("/").text
    lepes4 = html[html.index('id="lepes-4"'):]
    assert lepes4.index('id="elteres-figyelmeztetes"') < lepes4.index('id="jovahagyas"') < lepes4.index('id="letoltes-gep"')
    js = (Path(__file__).resolve().parents[1] / "app" / "static" / "app.js").read_text(encoding="utf-8")
    assert "function rajzElteresFigyelmeztetes" in js and 'szuroBeallit("elteres")' in js
    sid = kliens.post("/api/ceg", data={"mintaceg": CEGEK["01"]}).json()["sid"]
    e = kliens.post("/api/feldolgozas", json={"sid": sid}).json()
    assert e["referencia"]["elteresek"]  # megválaszolatlan kérdés miatt eltér
    r = kliens.get(f"/api/export/json?sid={sid}")
    assert r.status_code == 200 and r.json()["ertekek"]


def test_referencia_csak_azonos_cegre_es_formatumra(tmp_path, monkeypatch):
    from app import config, referencia
    (tmp_path / "04_Masik_referencia.json").write_text(
        json.dumps({"formatum": "MKIK-ESG-2026", "ceg": "05", "ertekek": {}}), encoding="utf-8")
    (tmp_path / "06_Rossz_referencia.json").write_text(
        json.dumps({"formatum": "MAS", "ceg": "06", "ertekek": {}}), encoding="utf-8")
    monkeypatch.setattr(config, "REFERENCIA", tmp_path)
    assert referencia.betolt("04") is None
    assert referencia.betolt("06") is None
    assert referencia.betolt("07") is None


@pytest.mark.parametrize(("tartalom", "ok"), [
    (None, None),
    ('{"ceg":"02","formatum":"MKIK-ESG-2026","ertekek":{}}', "cégazonosítója eltér"),
    ('{"ceg":"01","formatum":"MAS","ertekek":{}}', "formátuma eltér"),
    ('{"ceg":', "nem olvasható érvényes JSON-ként"),
    ('{"ceg":"01","formatum":"MKIK-ESG-2026"}', "szerkezete hibás"),
])
def test_api_megkulonbozteti_a_hianyzo_es_a_hibas_referenciat(kliens, kesz_ceg, tmp_path, monkeypatch, tartalom, ok):
    from app import config

    fajlnev = "01_Hibas_referencia.json"
    if tartalom is not None:
        (tmp_path / fajlnev).write_text(tartalom, encoding="utf-8")
    monkeypatch.setattr(config, "REFERENCIA", tmp_path)
    sid, eredeti = kesz_ceg
    r = kliens.get("/api/eredmeny", params={"sid": sid})
    assert r.status_code == 200
    valasz = r.json()
    assert valasz["kimenet"] == eredeti["kimenet"]
    assert valasz["referencia"] is None
    jelzes = valasz["referencia_hiba"]
    if ok is None:
        assert jelzes is None
    else:
        assert set(jelzes) == {"fajl", "hiba"}
        assert jelzes["fajl"] == fajlnev
        assert ok in jelzes["hiba"]


def test_a_kesobbi_ervenyes_referencia_hasznalhato(kliens, kesz_ceg, tmp_path, monkeypatch):
    from app import config

    fajlnev = f"{CEGEK['01']}_referencia.json"
    (tmp_path / "01_A_hibas.json").write_text("{", encoding="utf-8")
    (tmp_path / fajlnev).write_bytes((config.REFERENCIA / fajlnev).read_bytes())
    monkeypatch.setattr(config, "REFERENCIA", tmp_path)
    sid, eredeti = kesz_ceg
    r = kliens.get("/api/eredmeny", params={"sid": sid})
    assert r.status_code == 200
    assert r.json()["referencia"] == eredeti["referencia"]
    assert r.json()["referencia_hiba"] is None


def test_referencia_ervenytelen_mintaertek():
    from app import config, referencia
    mezo = config.mezo_map()["E01"]
    assert referencia.egyezik(mezo, 78.5124, 78.512)
    assert not referencia.egyezik(mezo, 78.5126, 78.512)
    assert not referencia.egyezik(mezo, 78.512, "78.512")


def test_demo_eredmenynel_nincs_referencia_osszevetes():
    from app.motor import demo_eredmeny
    from app.referencia import osszevet
    assert osszevet(demo_eredmeny(str(CSOMAG / "mintacegek" / CEGEK["01"]), {})) is None


def _ceg_zip(atnevez: str | None = None, kihagy: bool = False) -> bytes:
    forras = CSOMAG / "mintacegek" / CEGEK["01"]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for p in forras.rglob("*"):
            if not p.is_file() or p.name == "tulajdonosi_valaszok.md":
                continue
            rel = p.relative_to(forras)
            if p.name == "00_cegadatok.json":
                if kihagy:
                    continue
                rel = rel.with_name(atnevez or p.name)
            z.write(p, f"{CEGEK['01']}/{rel.as_posix()}")
    return buf.getvalue()


def test_beagyazott_zip_konkret_teendovel(kliens):
    kulso = io.BytesIO()
    with zipfile.ZipFile(kulso, "w") as z:
        z.writestr("csomag/ceg.zip", _ceg_zip())
    r = kliens.post("/api/ceg", files=[("files", ("kulso.zip", kulso.getvalue(), "application/zip"))])
    assert r.status_code == 400
    hiba = r.json()["hiba"]
    assert "csomag/ceg.zip" in hiba and "Csomagolja ki" in hiba and "00_cegadatok.json" in hiba


def test_hianyzo_cegadatok_figyelmeztet(kliens):
    r = kliens.post("/api/ceg", files=[("files", ("ceg.zip", _ceg_zip(kihagy=True), "application/zip"))])
    assert r.status_code == 200, r.text
    figy = r.json()["figyelmeztetesek"]
    assert len(figy) == 1 and "00_cegadatok.json" in figy[0]
    assert "szamlak" in figy[0] and "G04" in figy[0] and "T01" in figy[0]
    e = kliens.post("/api/feldolgozas", json={"sid": r.json()["sid"]}).json()
    assert e["feltoltes_figyelmeztetesek"] == figy


def test_atnevezett_cegadatok_es_mintaceg_nem_figyelmeztet(kliens):
    r = kliens.post("/api/ceg", files=[("files", ("ceg.zip", _ceg_zip(atnevez="cegadatok (1).json"), "application/zip"))])
    assert r.status_code == 200 and r.json()["figyelmeztetesek"] == []
    r = kliens.post("/api/ceg", data={"mintaceg": CEGEK["02"]})
    assert r.json()["figyelmeztetesek"] == []


def test_jelzesek_mutatohoz_kotese_mintaceggel(kesz_ceg):
    _, e = kesz_ceg
    mezok = {a["kod"]: a["mezok"] for a in e["anomaliak"]}
    assert mezok["HELYESBITO_SZAMLA"] == ["E03"]  # a helyesbítő földgázszámla a földgáz forrása
    assert mezok["HIANYZO_SZAMLA"] == ["E01"]     # „villamos_energia: 5. hó” → a villamos számlák mappája


def test_jelzes_hozzarendeles_dokumentum_mappa_es_ismeretlen():
    from app.kimenet import anomalia_mezok
    e = {
        "mezok": [
            {"id": "E01", "forrasok": [{"dokumentum": "szamlak\\villamos_energia\\2025-01.pdf"}]},
            {"id": "E05", "forrasok": [{"dokumentum": "szamlak/uzemanyag/2025-01.pdf"}]},
            {"id": "E06", "forrasok": [{"dokumentum": "szamlak/uzemanyag/2025-01.pdf"},
                                       {"dokumentum": "kézzel módosítva"}]},
            {"id": "P01", "forrasok": [{"dokumentum": "Hiánypótló kérdés"}]},
        ],
        "anomaliak": [
            {"kod": "IDOSZAK_ATNYULIK", "dokumentum": "szamlak/villamos_energia/2025-01.pdf"},
            {"kod": "SZKENNELT_DOKUMENTUM", "dokumentum": "szamlak\\uzemanyag\\2025-08_SZKENNELT.jpg"},
            {"kod": "FLOTTA_VALTOZAS", "dokumentum": "Kártyás tankolás a flottalistán nem szereplő járműre: MNT-399"},
            {"kod": "HIANYZO_SZAMLA", "dokumentum": ""},
        ],
    }
    anomalia_mezok(e)
    assert [a["mezok"] for a in e["anomaliak"]] == [["E01"], ["E05", "E06"], [], []]


def _tobb_ceges_zip() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for cid in ("01", "02"):
            forras = CSOMAG / "mintacegek" / CEGEK[cid]
            for p in forras.rglob("*"):
                if p.is_file() and p.name != "tulajdonosi_valaszok.md":
                    z.write(p, f"csomag/mintacegek/{CEGEK[cid]}/{p.relative_to(forras).as_posix()}")
    return buf.getvalue()


def test_tobb_ceg_valasztas_nelkul_nem_indul(kliens):
    r = kliens.post("/api/ceg", files=[("files", ("csomag.zip", _tobb_ceges_zip(), "application/zip"))])
    assert r.status_code == 200, r.text
    cegek = r.json()["cegek"]
    assert [c["cegnev"] for c in cegek] == ["Kovászos Kenyér Kft.", "Precízfém Kft."]
    assert cegek[1]["mappa"] == f"csomag/mintacegek/{CEGEK['02']}" and cegek[1]["fajlok"] > 10
    assert r.json()["osszes_fajl"] == sum(c["fajlok"] for c in cegek)
    sid = r.json()["sid"]
    hiba = kliens.post("/api/feldolgozas", json={"sid": sid})
    assert hiba.status_code == 400 and "2 cég" in hiba.json()["hiba"]
    e = kliens.post("/api/feldolgozas", json={"sid": sid, "ceg": cegek[1]["mappa"]}).json()
    assert e["ceg"]["cegnev"] == "Precízfém Kft." and e["kimenet"]["ceg"] == "02"
    # a választás megmarad (pl. válaszoknál, újratöltéskor)
    assert kliens.get(f"/api/eredmeny?sid={sid}").json()["ceg"]["cegnev"] == "Precízfém Kft."


def test_ceg_valasztas_ellenoriz_es_valtaskor_torol(kliens):
    r = kliens.post("/api/ceg", files=[("files", ("csomag.zip", _tobb_ceges_zip(), "application/zip"))]).json()
    sid, cegek = r["sid"], r["cegek"]
    assert kliens.post("/api/feldolgozas", json={"sid": sid, "ceg": "../masik"}).status_code == 400
    kliens.post("/api/feldolgozas", json={"sid": sid, "ceg": cegek[0]["mappa"], "valaszok": {"P01": True}})
    from app import munkamenet
    assert munkamenet.allapot(sid)["valaszok"] == {"P01": True}
    kliens.post("/api/feldolgozas", json={"sid": sid, "ceg": cegek[1]["mappa"]})
    assert munkamenet.allapot(sid)["valaszok"] == {}


def test_egy_ceg_es_mintaceg_valasztas_nelkul_indul(kliens):
    r = kliens.post("/api/ceg", files=[("files", ("ceg.zip", _ceg_zip(), "application/zip"))]).json()
    assert len(r["cegek"]) == 1 and r["cegek"][0]["cegnev"] == "Kovászos Kenyér Kft."
    assert kliens.post("/api/feldolgozas", json={"sid": r["sid"]}).status_code == 200


def test_ervenytelen_valasz_mezonkenti_hibaval_es_nem_mentodik(kliens):
    sid = kliens.post("/api/ceg", data={"mintaceg": CEGEK["01"]}).json()["sid"]
    kliens.post("/api/feldolgozas", json={"sid": sid})
    kliens.post("/api/valaszok", json={"sid": sid, "valaszok": {"T03": False}})
    r = kliens.post("/api/valaszok", json={"sid": sid, "valaszok": {
        "C01": 1.5, "C02": -5, "P01": "talán", "P02": "nan", "P03": True}})
    assert r.status_code == 400
    mezok = r.json()["mezok"]
    assert set(mezok) == {"C01", "C02", "P01", "P02"}
    assert "egész" in mezok["C01"] and "negatív" in mezok["C02"]
    assert "4 válasz javítandó" in r.json()["hiba"]
    from app import munkamenet
    assert munkamenet.allapot(sid)["valaszok"] == {"T03": False}  # a jó P03 sem mentődött félig
    r = kliens.post("/api/feldolgozas", json={"sid": sid, "valaszok": {"C02": "inf"}})
    assert r.status_code == 400 and "C02" in r.json()["mezok"]


def test_valasz_magyar_formatumban_es_ures_kimarad(kliens):
    sid = kliens.post("/api/ceg", data={"mintaceg": CEGEK["01"]}).json()["sid"]
    kliens.post("/api/feldolgozas", json={"sid": sid})
    e = kliens.post("/api/valaszok", json={"sid": sid, "valaszok": {
        "C01": "2", "C02": "1 234,5", "P01": "igen", "P02": "", "T03": None}}).json()
    from app import munkamenet
    assert munkamenet.allapot(sid)["valaszok"] == {"C01": 2, "C02": 1234.5, "P01": True}
    assert e["kimenet"]["ertekek"]["C01"] == 2


def _excel_tobbszoros_zip(eltero: bool = False) -> bytes:
    """A 01-es cég csomagja, benne a hulladék- és a balesettábla másolatával (eltérő tartalommal is)."""
    import openpyxl

    forras = CSOMAG / "mintacegek" / CEGEK["01"]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for p in forras.rglob("*"):
            if p.is_file() and p.name != "tulajdonosi_valaszok.md":
                z.write(p, f"ceg/{p.relative_to(forras).as_posix()}")
        z.write(forras / "hr" / "munkabaleseti_nyilvantartas_2025.xlsx", "ceg/regi/munkabaleseti_nyilvantartas_masolat.xlsx")
        hull = forras / "hulladek" / "hulladekatadasi_igazolasok_2025.xlsx"
        if eltero:
            wb = openpyxl.load_workbook(hull)
            ws = wb.active
            sor = [c.value for c in next(r for r in ws.iter_rows(min_row=2) if any(isinstance(c.value, (int, float)) for c in r))]
            ws.append(sor)  # egy tétellel több: tartalmilag eltérő tábla
            tmp = io.BytesIO(); wb.save(tmp)
            z.writestr("ceg/hulladek/hulladek_kiegeszites.xlsx", tmp.getvalue())
        else:
            z.write(hull, "ceg/hulladek/hulladek_2025 (1).xlsx")
    return buf.getvalue()


def _excel_futtat(kliens, adat: bytes) -> dict:
    sid = kliens.post("/api/ceg", files=[("files", ("ceg.zip", adat, "application/zip"))]).json()["sid"]
    return kliens.post("/api/feldolgozas", json={"sid": sid}).json() | {"sid": sid}


def test_azonos_excel_masolat_nem_szamolodik_ketszer(kliens):
    e = _excel_futtat(kliens, _excel_tobbszoros_zip())
    ref = json.loads((CSOMAG / "fejlesztesi_referencia" / f"{CEGEK['01']}_referencia.json").read_text(encoding="utf-8"))
    for k in ("H01", "H04", "S01", "S03"):
        assert e["kimenet"]["ertekek"][k] == pytest.approx(ref["ertekek"][k], abs=0.01), k
    an = next(a for a in e["anomaliak"] if a["kod"] == "EXCEL_DUPLIKALT")
    dok = an["dokumentum"].replace("\\", "/")
    assert "regi/munkabaleseti_nyilvantartas_masolat.xlsx ugyanaz, mint hr/munkabaleseti_nyilvantartas_2025.xlsx" in dok
    assert "hulladek/hulladek_2025 (1).xlsx" in dok
    assert {"H01", "S01"} <= set(an["mezok"])
    kihagyott = {d["dokumentum"].replace("\\", "/") for d in e["dokumentumok"] if d["feldolgozas"] == "kihagyva (másolat)"}
    assert kihagyott == {"regi/munkabaleseti_nyilvantartas_masolat.xlsx", "hulladek/hulladek_2025 (1).xlsx"}
    # a hivatalos kimenetbe nem kerül ismeretlen anomáliakód
    assert "EXCEL_DUPLIKALT" not in e["kimenet"]["anomaliak"]
    assert "EXCEL_DUPLIKALT" not in kliens.get(f"/api/export/json?sid={e['sid']}").json()["anomaliak"]


def test_eltero_azonos_tipusu_excel_tablak_felsorolva(kliens):
    e = _excel_futtat(kliens, _excel_tobbszoros_zip(eltero=True))
    an = next(a for a in e["anomaliak"] if a["kod"] == "EXCEL_TOBB_TABLA")
    dok = an["dokumentum"].replace("\\", "/")
    assert dok.startswith("Hulladék-nyilvántartás 2 fájlban:")
    assert "hulladek/hulladek_kiegeszites.xlsx" in dok and "hulladek/hulladekatadasi_igazolasok_2025.xlsx" in dok
    assert "összeadtuk" in dok and "H01" in an["mezok"]


def test_mintacegeknel_nincs_excel_jelzes(kliens):
    for cid in ("01", "02", "03"):
        sid = kliens.post("/api/ceg", data={"mintaceg": CEGEK[cid]}).json()["sid"]
        e = kliens.post("/api/feldolgozas", json={"sid": sid}).json()
        assert not [a for a in e["anomaliak"] if a["kod"].startswith("EXCEL_")], cid
