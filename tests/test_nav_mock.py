"""NAV-összekötés végig a helyi NAV-álszerveren (esg.nav_mock) + hivatalos XSD-ellenőrzés.

- minden kérésünket a NAV hivatalos sémáival (tests/nav_xsd, a nav-gov-hu/Online-Invoice és
  nav-gov-hu/Common repóból) ellenőrizzük, az álszerver válaszait és számláit is;
- a hivatalos mintakérés (sample/API sample/queryTaxpayer.xml) aláírását visszaszámoljuk;
- az álszerver a NAV hibakódjaival utasítja el a hibás kéréseket;
- a demó NAV-lekérés ugyanazt az eredményt adja, mint a fiktív XML-export feltöltése.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import threading
from pathlib import Path

import pytest

from esg import nav, nav_api, nav_mock

ROOT = Path(__file__).resolve().parent.parent
XSD = ROOT / "tests" / "nav_xsd"
DEMO = nav_api.NavFiok(**nav_mock.DEMO_FIOK, env="mock")


@pytest.fixture(scope="module")
def sema():
    etree = pytest.importorskip("lxml.etree")
    w = f'''<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema" targetNamespace="urn:w">
<xs:import namespace="http://schemas.nav.gov.hu/NTCA/1.0/common" schemaLocation="{(XSD / 'common.xsd').as_uri()}"/>
<xs:import namespace="http://schemas.nav.gov.hu/OSA/3.0/base" schemaLocation="{(XSD / 'invoiceBase.xsd').as_uri()}"/>
<xs:import namespace="http://schemas.nav.gov.hu/OSA/3.0/data" schemaLocation="{(XSD / 'invoiceData.xsd').as_uri()}"/>
<xs:import namespace="http://schemas.nav.gov.hu/OSA/3.0/api" schemaLocation="{(XSD / 'invoiceApi.xsd').as_uri()}"/>
</xs:schema>'''
    s = etree.XMLSchema(etree.fromstring(w.encode()))

    def ellenoriz(adat: bytes, nev: str = ""):
        assert s.validate(etree.fromstring(adat)), f"{nev}: {[e.message for e in s.error_log][:3]}"
    return ellenoriz


@pytest.fixture
def naplo(monkeypatch, sema):
    """Minden álszerver-forgalmat sémára ellenőriz és naplóz."""
    eredeti = nav_mock.kezel
    forgalom = []

    def kezel(muvelet, torzs):
        sema(torzs, f"kérés {muvelet}")
        st, valasz = eredeti(muvelet, torzs)
        if st == 200:
            sema(valasz, f"válasz {muvelet}")
        forgalom.append((muvelet, st, torzs, valasz))
        return st, valasz
    monkeypatch.setattr(nav_mock, "kezel", kezel)
    return forgalom


def test_hivatalos_alairas_minta():
    """nav-gov-hu/Online-Invoice sample/API sample/queryTaxpayer.xml"""
    ido = dt.datetime(2019, 9, 11, 11, 11, 8, 579000)
    assert nav_api.keres_alairas("RID215118906689", ido, "ac-ac3a-7f661bff7d342N43CYX4U9FG") == (
        "C5ADE8A2231C509D2887E6C2C4406CC5F72CA25B070AD3E94FADFA3F91A8A3667AF882DEDC7D67E9086E3D34A95886E929ACD8C924CD1E8357C89BEF43BA9126")


def test_demo_szamlak_semaervenyesek(sema):
    for sz in nav_mock.SZAMLAK:
        sema(nav_mock.szamla_xml(sz), sz[1])


def test_teljes_lekeres_semaval(naplo):
    assert nav_api.kapcsolat_teszt(DEMO)["nev"].startswith("KOVÁSZOS")
    xml, ossz = nav_api.letoltes(DEMO, dt.date(2025, 1, 1), dt.date(2025, 12, 31), ("INBOUND", "OUTBOUND"))
    assert ossz["iranyok"] == {"INBOUND": 5, "OUTBOUND": 2}
    assert ossz["letoltve"] == 5 and ossz["kihagyott_storno"] == 2 and not ossz["hibak"]
    tet = {(t["szamlaszam"], t["tipus"], t["mennyiseg"]) for t in nav.nav_tetelek(xml)}
    assert tet == {("FIKT-DIZ-2025-0042", "gazolaj", 500.0), ("FIKT-PB-2025-0117", "lpg_kg", 69.0),
                   ("KMG-2025-0201005", "foldgaz", 29002.0)}
    muveletek = [m for m, *_ in naplo]
    assert muveletek.count("queryInvoiceDigest") >= 2 * 11  # 35 napos szeletek, két irány
    assert all(st == 200 for _, st, *_ in naplo)
    # egy oldal = 2 tétel → a lapozás is lefutott
    assert any(b"<page>2</page>" in t for m, _, t, _ in naplo if m == "queryInvoiceDigest")
    # kimenő lekérdezésben nem küldünk supplierTaxNumber-t (a NAV hibát adna rá)
    assert not any(b"OUTBOUND" in t and b"supplierTaxNumber" in t for m, _, t, _ in naplo if m == "queryInvoiceData")


def test_ugyanaz_mint_az_xml_export():
    xml, _ = nav_api.letoltes(DEMO, dt.date(2025, 1, 1), dt.date(2025, 12, 31), ("INBOUND",))
    elo = nav.osszesit(nav.nav_tetelek(xml))[0]
    fajl = nav.osszesit(nav.nav_tetelek(ROOT / "data" / "demo_nav" / "01_NAV_online_szamla_export_FIKTIV.xml"))[0]
    assert elo == pytest.approx(fajl)


@pytest.mark.parametrize("mezo,ertek,kod", [
    ("password", "rossz", "INVALID_SECURITY_USER"),
    ("login", "masikuser01", "INVALID_SECURITY_USER"),
    ("sign_key", "rossz-kulcs", "INVALID_REQUEST_SIGNATURE"),
    ("tax_number", "87654321", "INVALID_USER_RELATION"),
])
def test_hibas_belepes(mezo, ertek, kod):
    f = nav_api.NavFiok(**{**nav_mock.DEMO_FIOK, mezo: ertek}, env="mock")
    with pytest.raises(nav_api.NavHiba) as e:
        nav_api.kapcsolat_teszt(f)
    assert e.value.kod == kod


def test_alszerver_szabalyai():
    rid = nav_api.uj_request_id()
    most = dt.datetime.now(dt.timezone.utc)
    body = nav_api.keres_xml("queryTaxpayer", DEMO, "<taxNumber>12345678</taxNumber>", rid, most)
    assert nav_mock.kezel("queryTaxpayer", body)[0] == 200
    st, v = nav_mock.kezel("queryTaxpayer", body)  # ugyanaz a requestId még egyszer
    assert st == 400 and b"REQUEST_ID_NOT_UNIQUE" in v
    regi = nav_api.keres_xml("queryTaxpayer", DEMO, "<taxNumber>12345678</taxNumber>", None, most - dt.timedelta(days=2))
    assert b"INVALID_TIMESTAMP" in nav_mock.kezel("queryTaxpayer", regi)[1]
    tul = nav_api.keres_xml("queryInvoiceDigest", DEMO,
                            "<page>1</page><invoiceDirection>INBOUND</invoiceDirection><invoiceQueryParams>"
                            "<mandatoryQueryParams><invoiceIssueDate><dateFrom>2025-01-01</dateFrom>"
                            "<dateTo>2025-03-01</dateTo></invoiceIssueDate></mandatoryQueryParams></invoiceQueryParams>")
    assert b"BAD_QUERY_PARAM_RANGE_EXCEEDED" in nav_mock.kezel("queryInvoiceDigest", tul)[1]
    with pytest.raises(nav_api.NavHiba):
        nav_api.szamla_adat(DEMO, "KK-2025-0001", "INBOUND", "12345678")  # nem bejövő → nincs adat


def test_http_alszerver(monkeypatch):
    """Valódi HTTP-n át (urllib → http.server), ahogy a NAV-ot is hívjuk."""
    from http.server import ThreadingHTTPServer
    import esg.nav_mock as m
    import re as _re
    from http.server import BaseHTTPRequestHandler

    class K(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            mm = _re.match(r"^/invoiceService/v3/(\w+)$", self.path)
            st, body = m.kezel(mm.group(1), self.rfile.read(int(self.headers["Content-Length"])))
            self.send_response(st)
            self.send_header("Content-Type", "application/xml")
            self.end_headers()
            self.wfile.write(body)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), K)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        monkeypatch.setenv("NAV_MOCK_URL", f"http://127.0.0.1:{srv.server_port}/invoiceService/v3")
        assert nav_api.kapcsolat_teszt(DEMO)["ok"]
        _, ossz = nav_api.letoltes(DEMO, dt.date(2025, 11, 1), dt.date(2025, 11, 30), ("INBOUND",))
        assert ossz["letoltve"] == 1
        rossz = nav_api.NavFiok(**{**nav_mock.DEMO_FIOK, "password": "x"}, env="mock")
        with pytest.raises(nav_api.NavHiba) as e:
            nav_api.kapcsolat_teszt(rossz)  # HTTP 401 + GeneralErrorResponse
        assert e.value.kod == "INVALID_SECURITY_USER"
    finally:
        srv.shutdown()


def test_felulet_demo_nav(monkeypatch, tmp_path):
    monkeypatch.setenv("ESG_MUNKA", str(tmp_path))
    import app.config as config
    monkeypatch.setattr(config, "MUNKA", Path(tmp_path))
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    import json
    valaszok = json.loads((ROOT / "tests" / "valaszok" / "01.json").read_text(encoding="utf-8"))

    def uj_ceg():
        s = c.post("/api/ceg", data={"mintaceg": "01_Kovaszos_Kenyer_Kft"}).json()["sid"]
        r = c.post("/api/valaszok", json={"sid": s, "valaszok": valaszok})
        assert r.status_code == 200, r.text
        return s, r.json()
    sid, e0 = uj_ceg()
    elotte = {m["id"]: m.get("ertek") for m in e0["mezok"]}
    r = c.post("/api/nav/lekeres", data={"sid": sid, "tol": "2025-01-01", "ig": "2025-12-31",
                                          "irany": "INBOUND,OUTBOUND", "env": "mock"})
    assert r.status_code == 200, r.text
    e = r.json()
    assert e["nav_import"]["elo"] and e["nav_import"]["szamlak"] == 5 and e["nav_import"]["energia_tetelek"] == 3
    utana = {m["id"]: m.get("ertek") for m in e["mezok"]}
    assert utana != elotte  # a gázolaj és a PB-gáz bekerült a számításba
    # ugyanez fájlfeltöltéssel
    sid2, _ = uj_ceg()
    fajl = ROOT / "data" / "demo_nav" / "01_NAV_online_szamla_export_FIKTIV.xml"
    e2 = c.post("/api/nav", data={"sid": sid2}, files={"file": (fajl.name, fajl.read_bytes(), "application/xml")}).json()
    assert {m["id"]: m.get("ertek") for m in e2["mezok"]} == utana
