"""NAV Online Számla API kliens: álszerverrel (offline) és opcionálisan élőben.

Élő tesztek:
  NAV_LIVE=1 pytest tests/test_nav_api.py   → a valódi NAV-teszt-API-t hívja hamis adatokkal
                                               (INVALID_SECURITY_USER a várt válasz: a kérés
                                               formailag helyes, csak a belépés hamis)
  .env.nav kitöltve + NAV_LIVE=1             → valódi belépés + lekérdezés a saját fiókkal
"""
from __future__ import annotations

import base64
import datetime as dt
import gzip
import hashlib
import io
import os
import re
import urllib.error
import xml.etree.ElementTree as ET

import pytest

from esg import nav, nav_api

FIOK = nav_api.NavFiok(login="tesztlogin1", password="Jelszo123", sign_key="ab-cdef-1234567890ABCDEFGH",
                       tax_number="12345678-2-42", exchange_key="0123456789ABCDEF", env="test")

SZAMLA_XML = """<?xml version="1.0" encoding="UTF-8"?>
<InvoiceData xmlns="http://schemas.nav.gov.hu/OSA/3.0/data" xmlns:base="http://schemas.nav.gov.hu/OSA/3.0/base">
  <invoiceNumber>{szam}</invoiceNumber>
  <invoiceIssueDate>2025-03-10</invoiceIssueDate>
  <completenessIndicator>false</completenessIndicator>
  <invoiceMain><invoice>
    <invoiceHead>
      <supplierInfo><supplierTaxNumber><base:taxpayerId>11111111</base:taxpayerId></supplierTaxNumber>
        <supplierName>Áramszolgáltató Zrt.</supplierName></supplierInfo>
      <invoiceDetail><invoiceCategory>NORMAL</invoiceCategory><invoiceDeliveryDate>2025-03-01</invoiceDeliveryDate></invoiceDetail>
    </invoiceHead>
    <invoiceLines><mergedItemIndicator>false</mergedItemIndicator>
      <line><lineNumber>1</lineNumber><lineDescription>Villamos energia (zónaidő)</lineDescription>
        <quantity>1234.5</quantity><unitOfMeasure>KWH</unitOfMeasure></line>
      <line><lineNumber>2</lineNumber><lineDescription>Rendszerhasználati díj</lineDescription>
        <quantity>1234.5</quantity><unitOfMeasure>KWH</unitOfMeasure></line>
      <line><lineNumber>3</lineNumber><lineDescription>Gázolaj</lineDescription>
        <quantity>40</quantity><unitOfMeasure>LITER</unitOfMeasure></line>
    </invoiceLines>
  </invoice></invoiceMain>
</InvoiceData>"""


def _valasz(gyoker: str, belso: str, func: str = "OK") -> bytes:
    return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f'<ns2:{gyoker} xmlns="http://schemas.nav.gov.hu/NTCA/1.0/common" '
            f'xmlns:ns2="http://schemas.nav.gov.hu/OSA/3.0/api">'
            f"<header><requestId>X</requestId><timestamp>2025-01-01T00:00:00Z</timestamp>"
            f"<requestVersion>3.0</requestVersion><headerVersion>1.0</headerVersion></header>"
            f"<result><funcCode>{func}</funcCode></result>{belso}</ns2:{gyoker}>").encode()


class AlNav:
    """A NAV v3 API viselkedését utánzó álszerver (urlopen helyett)."""

    def __init__(self):
        self.keresek: list[tuple[str, ET.Element]] = []

    def __call__(self, req, timeout=None):
        muvelet = req.full_url.rsplit("/", 1)[-1]
        root = ET.fromstring(req.data)
        self.keresek.append((muvelet, root))
        ns = {"a": nav_api.API_NS, "c": nav_api.COMMON_NS}
        # aláírás-ellenőrzés, ahogy a NAV csinálja
        rid = root.findtext("c:header/c:requestId", namespaces=ns)
        ts = root.findtext("c:header/c:timestamp", namespaces=ns)
        ido = dt.datetime.strptime(ts[:19], "%Y-%m-%dT%H:%M:%S")
        vart = hashlib.sha3_512((rid + ido.strftime("%Y%m%d%H%M%S") + FIOK.sign_key).encode()).hexdigest().upper()
        assert root.findtext("c:user/c:requestSignature", namespaces=ns) == vart
        assert root.findtext("c:user/c:passwordHash", namespaces=ns) == hashlib.sha512(b"Jelszo123").hexdigest().upper()
        assert root.findtext("c:user/c:taxNumber", namespaces=ns) == "12345678"
        assert re.fullmatch(r"[0-9A-Z\-]{18}", root.findtext("a:software/a:softwareId", namespaces=ns))
        assert re.fullmatch(r"[+a-zA-Z0-9_]{1,30}", rid)
        if muvelet == "queryTaxpayer":
            return io.BytesIO(_valasz("QueryTaxpayerResponse",
                                      "<ns2:taxpayerValidity>true</ns2:taxpayerValidity>"
                                      "<ns2:taxpayerData><ns2:taxpayerName>TESZT KFT</ns2:taxpayerName></ns2:taxpayerData>"))
        if muvelet == "queryInvoiceDigest":
            tol = root.findtext(".//a:dateFrom", namespaces=ns)
            ig = root.findtext(".//a:dateTo", namespaces=ns)
            napok = (dt.date.fromisoformat(ig) - dt.date.fromisoformat(tol)).days + 1
            assert napok <= 35
            oldal = int(root.findtext("a:page", namespaces=ns))
            if tol != "2025-03-01":
                return io.BytesIO(_valasz("QueryInvoiceDigestResponse",
                                          "<ns2:invoiceDigestResult><ns2:currentPage>1</ns2:currentPage>"
                                          "<ns2:availablePage>0</ns2:availablePage></ns2:invoiceDigestResult>"))
            dig = {1: [("SZ-1", "CREATE"), ("SZ-STORNO", "STORNO")], 2: [("SZ-2", "CREATE")]}[oldal]
            elemek = "".join(
                f"<ns2:invoiceDigest><ns2:invoiceNumber>{n}</ns2:invoiceNumber>"
                f"<ns2:invoiceOperation>{op}</ns2:invoiceOperation>"
                f"<ns2:supplierTaxNumber>11111111</ns2:supplierTaxNumber></ns2:invoiceDigest>" for n, op in dig)
            return io.BytesIO(_valasz("QueryInvoiceDigestResponse",
                                      f"<ns2:invoiceDigestResult><ns2:currentPage>{oldal}</ns2:currentPage>"
                                      f"<ns2:availablePage>2</ns2:availablePage>{elemek}</ns2:invoiceDigestResult>"))
        if muvelet == "queryInvoiceData":
            szam = root.findtext(".//a:invoiceNumber", namespaces=ns)
            assert root.findtext(".//a:supplierTaxNumber", namespaces=ns) == "11111111"
            nyers = SZAMLA_XML.format(szam=szam).encode()
            tomor = szam == "SZ-2"
            if tomor:
                nyers = gzip.compress(nyers)
            return io.BytesIO(_valasz("QueryInvoiceDataResponse",
                                      f"<ns2:invoiceDataResult><ns2:invoiceData>{base64.b64encode(nyers).decode()}"
                                      f"</ns2:invoiceData><ns2:compressedContentIndicator>{str(tomor).lower()}"
                                      f"</ns2:compressedContentIndicator></ns2:invoiceDataResult>"))
        raise AssertionError(muvelet)


@pytest.fixture
def alnav(monkeypatch):
    s = AlNav()
    monkeypatch.setattr(nav_api.urllib.request, "urlopen", s)
    monkeypatch.setitem(nav_api.KESLELTETES, "test", 0.0)
    return s


def test_alairas_es_jelszo():
    ido = dt.datetime(2025, 1, 2, 3, 4, 5)
    vart = hashlib.sha3_512(b"REQ1" + b"20250102030405" + b"kulcs").hexdigest().upper()
    assert nav_api.keres_alairas("REQ1", ido, "kulcs") == vart
    assert nav_api.jelszo_hash("a") == hashlib.sha512(b"a").hexdigest().upper()


def test_hianyos_fiok():
    with pytest.raises(ValueError):
        nav_api.NavFiok(login="", password="x", sign_key="y", tax_number="12345678")
    with pytest.raises(ValueError):
        nav_api.NavFiok(login="a", password="x", sign_key="y", tax_number="1234")


def test_szakaszok_35_nap():
    sz = nav_api._szakaszok(dt.date(2025, 1, 1), dt.date(2025, 12, 31))
    assert sz[0][0] == dt.date(2025, 1, 1) and sz[-1][1] == dt.date(2025, 12, 31)
    assert all((b - a).days + 1 <= 35 for a, b in sz)
    assert all(sz[i][1] + dt.timedelta(days=1) == sz[i + 1][0] for i in range(len(sz) - 1))


def test_kapcsolat(alnav):
    r = nav_api.kapcsolat_teszt(FIOK)
    assert r["ok"] and r["nev"] == "TESZT KFT" and r["adoszam"] == "12345678"


def test_letoltes_es_energiatetelek(alnav):
    xml, ossz = nav_api.letoltes(FIOK, dt.date(2025, 3, 1), dt.date(2025, 3, 20), ("INBOUND",))
    assert ossz["iranyok"]["INBOUND"] == 3 and ossz["letoltve"] == 2 and not ossz["hibak"]
    tet = nav.nav_tetelek(xml)
    tipusok = sorted((t["szamlaszam"], t["tipus"], t["mennyiseg"]) for t in tet)
    assert tipusok == [("SZ-1", "gazolaj", 40.0), ("SZ-1", "villamos_energia", 1234.5),
                       ("SZ-2", "gazolaj", 40.0), ("SZ-2", "villamos_energia", 1234.5)]
    assert all(t["szallito"] == "Áramszolgáltató Zrt." for t in tet)
    # a STORNO-t nem kérjük le, a lapozás végigmegy
    adat = [r for m, r in alnav.keresek if m == "queryInvoiceData"]
    assert len(adat) == 2


def test_hosszu_idoszak_tobb_keres(alnav):
    nav_api.letoltes(FIOK, dt.date(2025, 1, 1), dt.date(2025, 12, 31), ("INBOUND", "OUTBOUND"))
    dig = [r for m, r in alnav.keresek if m == "queryInvoiceDigest"]
    assert len(dig) >= 2 * 11


def test_nav_hiba(monkeypatch):
    def hibas(req, timeout=None):
        body = (b'<?xml version="1.0"?><ns2:GeneralErrorResponse xmlns="http://schemas.nav.gov.hu/NTCA/1.0/common" '
                b'xmlns:ns2="http://schemas.nav.gov.hu/OSA/3.0/api"><result><funcCode>ERROR</funcCode>'
                b"<errorCode>INVALID_SECURITY_USER</errorCode><message>Helytelen autentikacios kod!</message>"
                b"</result></ns2:GeneralErrorResponse>")
        raise urllib.error.HTTPError(req.full_url, 401, "x", {}, io.BytesIO(body))
    monkeypatch.setattr(nav_api.urllib.request, "urlopen", hibas)
    with pytest.raises(nav_api.NavHiba) as e:
        nav_api.kapcsolat_teszt(FIOK)
    assert e.value.kod == "INVALID_SECURITY_USER"


def test_api_vegpont(alnav, monkeypatch, tmp_path):
    from pathlib import Path
    monkeypatch.setenv("ESG_MUNKA", str(tmp_path))
    import app.config as config
    monkeypatch.setattr(config, "MUNKA", Path(tmp_path))
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    r = c.post("/api/ceg", data={"mintaceg": "01_Kovaszos_Kenyer_Kft"})
    assert r.status_code == 200, r.text
    sid = r.json()["sid"]
    hibas = c.post("/api/nav/lekeres", data={"sid": sid, "tol": "2025-03-01", "ig": "2025-03-20",
                                              "login": "x", "password": "", "sign_key": "", "tax_number": "1"})
    assert hibas.status_code == 400
    r = c.post("/api/nav/lekeres", data={"sid": sid, "login": FIOK.login, "password": FIOK.password,
                                          "sign_key": FIOK.sign_key, "tax_number": "12345678", "env": "test",
                                          "tol": "2025-03-01", "ig": "2025-03-20", "irany": "INBOUND"})
    assert r.status_code == 200, r.text
    assert r.json()["nav_import"]["energia_tetelek"] == 4


@pytest.mark.skipif(os.environ.get("NAV_LIVE") != "1", reason="élő NAV-teszt: NAV_LIVE=1")
def test_elo_nav_teszt_api_formailag_helyes():
    """A valódi NAV-teszt-API-n: hamis belépéssel az INVALID_SECURITY_USER a jó válasz
    (sémahiba INVALID_REQUEST lenne)."""
    with pytest.raises(nav_api.NavHiba) as e:
        nav_api.kapcsolat_teszt(FIOK)
    assert e.value.kod == "INVALID_SECURITY_USER", str(e.value)
    with pytest.raises(nav_api.NavHiba) as e:
        nav_api.szamla_kivonatok(FIOK, "INBOUND", dt.date(2025, 3, 1), dt.date(2025, 3, 2))
    assert e.value.kod == "INVALID_SECURITY_USER", str(e.value)
    with pytest.raises(nav_api.NavHiba) as e:
        nav_api.szamla_adat(FIOK, "SZ-1", "INBOUND", "11111111")
    assert e.value.kod == "INVALID_SECURITY_USER", str(e.value)


@pytest.mark.skipif(os.environ.get("NAV_LIVE") != "1" or nav_api.NavFiok.kornyezetbol() is None,
                    reason="valódi fiók: NAV_LIVE=1 + .env.nav")
def test_elo_sajat_fiok():
    fiok = nav_api.NavFiok.kornyezetbol()
    assert nav_api.kapcsolat_teszt(fiok)["ok"]
    ig = dt.date.today()
    xml, ossz = nav_api.letoltes(fiok, ig - dt.timedelta(days=90), ig, ("INBOUND", "OUTBOUND"), max_szamla=20)
    assert not ossz["hibak"], ossz["hibak"]
    nav.nav_tetelek(xml)  # értelmezhető
