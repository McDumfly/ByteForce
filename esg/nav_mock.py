"""Helyi NAV Online Számla v3 álszerver (demóhoz és tesztekhez, valódi fiók nélkül).

A NAV-teszt-API viselkedését utánozza a csak olvasó műveletekre (queryTaxpayer,
queryInvoiceDigest, queryInvoiceData): ellenőrzi a jelszó-hash-t, a kérés-aláírást
(SHA3-512), az időbélyeget (±1 nap), a requestId egyediségét, a 35 napos időkorlátot,
lapoz (oldalanként `OLDALMERET` tétel), STORNO-t és gzip-tömörített számlát is ad,
és a hibákat a NAV-val azonos hibakódokkal (HTTP-státusszal) adja vissza.

A kiszolgált számlák FIKTÍVEK: a `data/demo_nav` export három energiaszámlája (a 01-es
Kovászos Kenyér Kft. mintacéghez), plusz egy nem energia jellegű bejövő és két kimenő
számla. A számlák a hivatalos invoiceData.xsd szerint érvényesek (lásd tests/test_nav_api.py).

Használat: NAV_ENV=mock és a DEMO_FIOK belépési adatai (a felületen „Demó NAV” választható),
vagy önálló HTTP-szerverként: `python -m esg.nav_mock --port 8765`.
"""
from __future__ import annotations

import base64
import datetime as dt
import gzip
import hashlib
import re
import threading
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

API_NS = "http://schemas.nav.gov.hu/OSA/3.0/api"
COMMON_NS = "http://schemas.nav.gov.hu/NTCA/1.0/common"
DATA_NS = "http://schemas.nav.gov.hu/OSA/3.0/data"
BASE_NS = "http://schemas.nav.gov.hu/OSA/3.0/base"

DEMO_FIOK = {"login": "demoesgs0000001", "password": "Demo-NAV-2025", "sign_key": "de-mo00-demoalairokulcs00000001",
             "tax_number": "12345678", "exchange_key": "DEMOCSEREKULCS01"}
DEMO_NEV = "KOVÁSZOS KENYÉR KFT. (FIKTÍV)"
OLDALMERET = 2  # a valódi NAV 100-at ad; kicsi, hogy a lapozás is ki legyen próbálva

# (irány, számlaszám, kelte, teljesítés, szállító adószám, szállító neve, vevő adószám, sorok, művelet, tömörített)
# sor: (leírás, mennyiség, egység, saját egység, egységár)
SZAMLAK = [
    ("INBOUND", "FIKT-DIZ-2025-0042", "2025-11-28", "2025-11-27", "11223344", "Minta Üzemanyag-nagykereskedő Kft. (fiktív)",
     "12345678", [("Gázolaj (diesel) telephelyi tartályba", 500, "LITER", None, 520),
                  ("AdBlue 10 l kanna", 4, "PIECE", None, 3500)], "CREATE", False),
    ("INBOUND", "FIKT-PB-2025-0117", "2025-06-12", "2025-06-12", "22334455", "Minta Gáztöltő Bt. (fiktív)",
     "12345678", [("PB-gáz palack 11,5 kg (targonca)", 6, "OWN", "palack", 9800),
                  ("Palackbetétdíj", 6, "PIECE", None, 0)], "CREATE", True),
    ("INBOUND", "KMG-2025-0201005", "2025-02-05", "2025-01-31", "33445566", "Minta Földgázkereskedő Zrt. (fiktív)",
     "12345678", [("Földgáz energiadíj", 29002, "KWH", None, 14),
                  ("Földgáz rendszerhasználati díj", 29002, "KWH", None, 4)], "CREATE", False),
    ("INBOUND", "FIKT-IRO-2025-0300", "2025-03-03", "2025-03-03", "44556677", "Minta Irodaszer Kft. (fiktív)",
     "12345678", [("Nyomtatópapír A4", 10, "PIECE", None, 2500)], "CREATE", False),
    ("INBOUND", "FIKT-IRO-2025-0300-S", "2025-03-05", "2025-03-05", "44556677", "Minta Irodaszer Kft. (fiktív)",
     "12345678", [("Nyomtatópapír A4 – sztornó", -10, "PIECE", None, 2500)], "STORNO", False),
    ("OUTBOUND", "KK-2025-0001", "2025-04-14", "2025-04-14", "12345678", DEMO_NEV,
     "55667788", [("Kovászos kenyér 1 kg", 120, "PIECE", None, 1200)], "CREATE", False),
    ("OUTBOUND", "KK-2025-0002", "2025-09-22", "2025-09-22", "12345678", DEMO_NEV,
     "55667788", [("Rozskenyér 750 g", 80, "PIECE", None, 1100)], "CREATE", False),
]

_lat_ids: set[str] = set()
_zar = threading.Lock()


class _Hiba(Exception):
    def __init__(self, http: int, kod: str, uzenet: str):
        self.http, self.kod, self.uzenet = http, kod, uzenet


# --------------------------------------------------------------------------
# Számla-XML (invoiceData.xsd szerint érvényes)
# --------------------------------------------------------------------------
def _cim() -> str:
    return ("<base:simpleAddress><base:countryCode>HU</base:countryCode><base:postalCode>1000</base:postalCode>"
            "<base:city>Budapest</base:city><base:additionalAddressDetail>Minta utca 1.</base:additionalAddressDetail>"
            "</base:simpleAddress>")


def szamla_xml(sz: tuple) -> bytes:
    irany, szam, kelt, telj, sz_ado, sz_nev, v_ado, sorok, muvelet, _ = sz
    v_nev = DEMO_NEV if v_ado == "12345678" else "Minta Pékáru Nagyker Kft. (fiktív)"
    sor_xml, netto_ossz = [], 0
    for i, (leiras, q, egys, sajat, ar) in enumerate(sorok, 1):
        netto = round(q * ar)
        netto_ossz += netto
        sajat_xml = f"<unitOfMeasureOwn>{escape(sajat)}</unitOfMeasureOwn>" if sajat else ""
        sor_xml.append(
            f"<line><lineNumber>{i}</lineNumber><lineExpressionIndicator>true</lineExpressionIndicator>"
            f"<lineDescription>{escape(leiras)}</lineDescription><quantity>{q}</quantity>"
            f"<unitOfMeasure>{egys}</unitOfMeasure>{sajat_xml}<unitPrice>{ar}</unitPrice><unitPriceHUF>{ar}</unitPriceHUF>"
            f"<lineAmountsNormal><lineNetAmountData><lineNetAmount>{netto}</lineNetAmount>"
            f"<lineNetAmountHUF>{netto}</lineNetAmountHUF></lineNetAmountData>"
            f"<lineVatRate><vatPercentage>0.27</vatPercentage></lineVatRate>"
            f"<lineVatData><lineVatAmount>{round(netto * 0.27)}</lineVatAmount>"
            f"<lineVatAmountHUF>{round(netto * 0.27)}</lineVatAmountHUF></lineVatData></lineAmountsNormal></line>")
    afa = round(netto_ossz * 0.27)
    ref = ""
    if muvelet == "STORNO":
        ref = (f"<invoiceReference><originalInvoiceNumber>{escape(szam[:-2])}</originalInvoiceNumber>"
               f"<modifyWithoutMaster>false</modifyWithoutMaster><modificationIndex>1</modificationIndex></invoiceReference>")
    xml = (
        f'<?xml version="1.0" encoding="UTF-8"?><InvoiceData xmlns="{DATA_NS}" xmlns:base="{BASE_NS}">'
        f"<invoiceNumber>{escape(szam)}</invoiceNumber><invoiceIssueDate>{kelt}</invoiceIssueDate>"
        f"<completenessIndicator>false</completenessIndicator><invoiceMain><invoice>{ref}<invoiceHead>"
        f"<supplierInfo><supplierTaxNumber><base:taxpayerId>{sz_ado}</base:taxpayerId><base:vatCode>2</base:vatCode>"
        f"</supplierTaxNumber><supplierName>{escape(sz_nev)}</supplierName><supplierAddress>{_cim()}</supplierAddress></supplierInfo>"
        f"<customerInfo><customerVatStatus>DOMESTIC</customerVatStatus><customerVatData><customerTaxNumber>"
        f"<base:taxpayerId>{v_ado}</base:taxpayerId><base:vatCode>2</base:vatCode></customerTaxNumber></customerVatData>"
        f"<customerName>{escape(v_nev)}</customerName><customerAddress>{_cim()}</customerAddress></customerInfo>"
        f"<invoiceDetail><invoiceCategory>NORMAL</invoiceCategory><invoiceDeliveryDate>{telj}</invoiceDeliveryDate>"
        f"<currencyCode>HUF</currencyCode><exchangeRate>1</exchangeRate><invoiceAppearance>PAPER</invoiceAppearance>"
        f"</invoiceDetail></invoiceHead><invoiceLines><mergedItemIndicator>false</mergedItemIndicator>{''.join(sor_xml)}"
        f"</invoiceLines><invoiceSummary><summaryNormal><summaryByVatRate><vatRate><vatPercentage>0.27</vatPercentage>"
        f"</vatRate><vatRateNetData><vatRateNetAmount>{netto_ossz}</vatRateNetAmount><vatRateNetAmountHUF>{netto_ossz}"
        f"</vatRateNetAmountHUF></vatRateNetData><vatRateVatData><vatRateVatAmount>{afa}</vatRateVatAmount>"
        f"<vatRateVatAmountHUF>{afa}</vatRateVatAmountHUF></vatRateVatData></summaryByVatRate>"
        f"<invoiceNetAmount>{netto_ossz}</invoiceNetAmount><invoiceNetAmountHUF>{netto_ossz}</invoiceNetAmountHUF>"
        f"<invoiceVatAmount>{afa}</invoiceVatAmount><invoiceVatAmountHUF>{afa}</invoiceVatAmountHUF></summaryNormal>"
        f"</invoiceSummary></invoice></invoiceMain></InvoiceData>")
    return xml.encode("utf-8")


# --------------------------------------------------------------------------
# Kérések kiszolgálása
# --------------------------------------------------------------------------
def _ns(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


_SW: dict[str, str] = {}  # a kérés software-blokkja; a NAV a válaszban visszaküldi


def _software() -> str:
    if not _SW:
        return ""
    return "<ns2:software>" + "".join(f"<ns2:{k}>{escape(v)}</ns2:{k}>" for k, v in _SW.items()) + "</ns2:software>"


def _valasz(gyoker: str, belso: str, rid: str = "", func: str = "OK", hiba: str = "", uzenet: str = "") -> bytes:
    most = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    eredm = f"<funcCode>{func}</funcCode>"
    if hiba:
        eredm += f"<errorCode>{hiba}</errorCode><message>{escape(uzenet)}</message>"
    return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><ns2:{gyoker} xmlns="{COMMON_NS}" '
            f'xmlns:ns2="{API_NS}" xmlns:ns3="{BASE_NS}"><header><requestId>{escape(rid)}</requestId><timestamp>{most}</timestamp>'
            f"<requestVersion>3.0</requestVersion><headerVersion>1.0</headerVersion></header>"
            f"<result>{eredm}</result>{_software()}{belso}</ns2:{gyoker}>").encode("utf-8")


def _hitelesit(root: ET.Element) -> str:
    c = {"c": COMMON_NS}
    rid = root.findtext("c:header/c:requestId", namespaces=c) or ""
    ts = root.findtext("c:header/c:timestamp", namespaces=c) or ""
    if root.findtext("c:header/c:requestVersion", namespaces=c) != "3.0":
        raise _Hiba(400, "INVALID_REQUEST_VERSION", "Érvénytelen kérésverzió!")
    login = root.findtext("c:user/c:login", namespaces=c) or ""
    pwh = root.findtext("c:user/c:passwordHash", namespaces=c) or ""
    if login != DEMO_FIOK["login"] or pwh != hashlib.sha512(DEMO_FIOK["password"].encode()).hexdigest().upper():
        raise _Hiba(401, "INVALID_SECURITY_USER", "Helytelen autentikációs kód!")
    if root.findtext("c:user/c:taxNumber", namespaces=c) != DEMO_FIOK["tax_number"]:
        raise _Hiba(403, "INVALID_USER_RELATION", "A felhasználó nem jogosult az adózó nevében eljárni!")
    try:
        ido = dt.datetime.strptime(ts[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=dt.timezone.utc)
    except ValueError:
        raise _Hiba(400, "INVALID_TIMESTAMP", "Érvénytelen időbélyeg!")
    if abs((dt.datetime.now(dt.timezone.utc) - ido).total_seconds()) > 86400:
        raise _Hiba(400, "INVALID_TIMESTAMP", "Az időbélyeg kívül esik a ±1 napos tűréshatáron!")
    vart = hashlib.sha3_512((rid + ido.strftime("%Y%m%d%H%M%S") + DEMO_FIOK["sign_key"]).encode()).hexdigest().upper()
    with _zar:
        if rid in _lat_ids:
            raise _Hiba(400, "REQUEST_ID_NOT_UNIQUE", "A kérésazonosító nem egyedi!")
        _lat_ids.add(rid)
    if root.findtext("c:user/c:requestSignature", namespaces=c) != vart:
        raise _Hiba(400, "INVALID_REQUEST_SIGNATURE", "Helytelen kérésaláírás!")
    return rid


def _sajat(sz: tuple, irany: str) -> bool:
    return sz[0] == irany


def kezel(muvelet: str, torzs: bytes) -> tuple[int, bytes]:
    """Egy NAV-API kérés kiszolgálása → (HTTP-státusz, válasz-XML)."""
    gyoker = muvelet[0].upper() + muvelet[1:] + "Response"
    rid = ""
    try:
        try:
            root = ET.fromstring(torzs)
        except ET.ParseError:
            raise _Hiba(400, "INVALID_REQUEST", "Érvénytelen kérés!")
        if _ns(root.tag) != muvelet[0].upper() + muvelet[1:] + "Request":
            raise _Hiba(400, "INVALID_REQUEST", "Érvénytelen kérés!")
        a = {"a": API_NS}
        sw = root.find("a:software", a)
        _SW.clear()
        if sw is not None:
            _SW.update({_ns(c.tag): (c.text or "") for c in sw})
        rid = _hitelesit(root)
        if muvelet == "queryTaxpayer":
            ado = root.findtext("a:taxNumber", namespaces=a)
            if ado != DEMO_FIOK["tax_number"]:
                return 200, _valasz(gyoker, "<ns2:taxpayerValidity>false</ns2:taxpayerValidity>", rid)
            return 200, _valasz(gyoker, f"<ns2:infoDate>2025-01-01T00:00:00Z</ns2:infoDate>"
                                        f"<ns2:taxpayerValidity>true</ns2:taxpayerValidity><ns2:taxpayerData>"
                                        f"<ns2:taxpayerName>{escape(DEMO_NEV)}</ns2:taxpayerName><ns2:taxNumberDetail>"
                                        f"<ns3:taxpayerId>{DEMO_FIOK['tax_number']}</ns3:taxpayerId><ns3:vatCode>2</ns3:vatCode>"
                                        f"</ns2:taxNumberDetail><ns2:incorporation>ORGANIZATION</ns2:incorporation>"
                                        f"</ns2:taxpayerData>", rid)
        if muvelet == "queryInvoiceDigest":
            oldal = int(root.findtext("a:page", namespaces=a) or 1)
            irany = root.findtext("a:invoiceDirection", namespaces=a)
            tol = root.findtext(".//a:invoiceIssueDate/a:dateFrom", namespaces=a)
            ig = root.findtext(".//a:invoiceIssueDate/a:dateTo", namespaces=a)
            if irany not in ("INBOUND", "OUTBOUND") or not tol or not ig:
                raise _Hiba(400, "INVALID_REQUEST", "Érvénytelen kérés!")
            d_tol, d_ig = dt.date.fromisoformat(tol), dt.date.fromisoformat(ig)
            if (d_ig - d_tol).days > 34 or d_ig < d_tol:
                raise _Hiba(400, "BAD_QUERY_PARAM_RANGE_EXCEEDED", "A lekérdezési intervallum túl nagy!")
            talalat = [s for s in SZAMLAK if _sajat(s, irany) and d_tol <= dt.date.fromisoformat(s[2]) <= d_ig]
            osszes = (len(talalat) + OLDALMERET - 1) // OLDALMERET
            resz = talalat[(oldal - 1) * OLDALMERET: oldal * OLDALMERET]
            elemek = "".join(
                f"<ns2:invoiceDigest><ns2:invoiceNumber>{escape(s[1])}</ns2:invoiceNumber>"
                f"<ns2:invoiceOperation>{s[8]}</ns2:invoiceOperation><ns2:invoiceCategory>NORMAL</ns2:invoiceCategory>"
                f"<ns2:invoiceIssueDate>{s[2]}</ns2:invoiceIssueDate><ns2:supplierTaxNumber>{s[4]}</ns2:supplierTaxNumber>"
                f"<ns2:supplierName>{escape(s[5])}</ns2:supplierName><ns2:customerTaxNumber>{s[6]}</ns2:customerTaxNumber>"
                f"{'<ns2:originalInvoiceNumber>' + escape(s[1][:-2]) + '</ns2:originalInvoiceNumber>' if s[8] == 'STORNO' else ''}"
                f"<ns2:insDate>{s[2]}T10:00:00.000Z</ns2:insDate><ns2:completenessIndicator>false</ns2:completenessIndicator>"
                f"</ns2:invoiceDigest>" for s in resz)
            return 200, _valasz(gyoker, f"<ns2:invoiceDigestResult><ns2:currentPage>{oldal}</ns2:currentPage>"
                                        f"<ns2:availablePage>{osszes}</ns2:availablePage>{elemek}</ns2:invoiceDigestResult>", rid)
        if muvelet == "queryInvoiceData":
            q = root.find("a:invoiceNumberQuery", a)
            if q is None:
                raise _Hiba(400, "INVALID_REQUEST", "Érvénytelen kérés!")
            szam = q.findtext("a:invoiceNumber", namespaces=a)
            irany = q.findtext("a:invoiceDirection", namespaces=a)
            szall = q.findtext("a:supplierTaxNumber", namespaces=a)
            if szall and irany != "INBOUND":
                raise _Hiba(400, "INVALID_REQUEST", "A supplierTaxNumber csak vevő oldali lekérdezésben adható meg!")
            talalat = [s for s in SZAMLAK if s[1] == szam and _sajat(s, irany) and (not szall or s[4] == szall)]
            if not talalat:
                return 200, _valasz(gyoker, "", rid)
            s = talalat[0]
            adat = szamla_xml(s)
            if s[9]:
                adat = gzip.compress(adat)
            return 200, _valasz(gyoker, f"<ns2:invoiceDataResult><ns2:invoiceData>{base64.b64encode(adat).decode()}"
                                        f"</ns2:invoiceData><ns2:auditData><ns2:insdate>{s[2]}T10:00:00.000Z</ns2:insdate>"
                                        f"<ns2:insCusUser>{DEMO_FIOK['login']}</ns2:insCusUser><ns2:source>MGM</ns2:source>"
                                        f"<ns2:transactionId>MOCK{abs(hash(s[1])) % 10**10}</ns2:transactionId>"
                                        f"<ns2:index>1</ns2:index><ns2:originalRequestVersion>3.0</ns2:originalRequestVersion>"
                                        f"</ns2:auditData><ns2:compressedContentIndicator>{str(s[9]).lower()}"
                                        f"</ns2:compressedContentIndicator></ns2:invoiceDataResult>", rid)
        raise _Hiba(404, "OPERATION_NOT_FOUND", f"Ismeretlen művelet: {muvelet}")
    except _Hiba as h:
        return h.http, _valasz("GeneralErrorResponse", "", rid, "ERROR", h.kod, h.uzenet)


def _szerver(port: int) -> None:
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class K(BaseHTTPRequestHandler):
        def do_POST(self):
            m = re.match(r"^/invoiceService/v3/(\w+)$", self.path)
            hossz = int(self.headers.get("Content-Length") or 0)
            st, body = kezel(m.group(1), self.rfile.read(hossz)) if m else (404, b"")
            self.send_response(st)
            self.send_header("Content-Type", "application/xml;charset=UTF-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    print(f"NAV álszerver: http://127.0.0.1:{port}/invoiceService/v3  (NAV_ENV=mock, NAV_MOCK_URL)")
    ThreadingHTTPServer(("127.0.0.1", port), K).serve_forever()


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=8765)
    _szerver(p.parse_args().port)
