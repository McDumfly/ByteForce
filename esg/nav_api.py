"""NAV Online Számla API v3.0 – csak olvasó kliens (élő összekötés).

A cég technikai felhasználójával lekéri a számlakivonatokat (queryInvoiceDigest), majd
számlánként a teljes számlaadatot (queryInvoiceData). Az eredményt egyetlen XML-be fűzi,
amit a meglévő `esg.nav.nav_tetelek` ugyanúgy feldolgoz, mint a kézzel letöltött exportot.

Csak olvasunk: számlát nem küldünk be, nem módosítunk.

Belépési adatok (a NAV-felületen létrehozott technikai felhasználó):
  NAV_LOGIN, NAV_PASSWORD, NAV_SIGN_KEY (XML aláírókulcs), NAV_EXCHANGE_KEY (XML cserekulcs),
  NAV_TAX_NUMBER (a cég adószámának első 8 jegye), NAV_ENV = test | prod (alap: test).
Ezek jöhetnek környezeti változóból, a projekt gyökerében lévő `.env.nav` fájlból, vagy közvetlenül
a felületről (ott nem mentjük el őket).
"""
from __future__ import annotations

import base64
import datetime as dt
import gzip
import hashlib
import os
import re
import secrets
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape

HOSTOK = {
    "test": "https://api-test.onlineszamla.nav.gov.hu/invoiceService/v3",
    "prod": "https://api.onlineszamla.nav.gov.hu/invoiceService/v3",
    "mock": "",  # helyi álszerver (esg.nav_mock); NAV_MOCK_URL-lel HTTP-n is
}
KESLELTETES = {"test": 1.0, "prod": 1.0, "mock": 0.0}  # a NAV kb. 1 kérés/mp/IP felett lassít
API_NS = "http://schemas.nav.gov.hu/OSA/3.0/api"
COMMON_NS = "http://schemas.nav.gov.hu/NTCA/1.0/common"
MAX_NAP = 35  # a queryInvoiceDigest egy kérésben legfeljebb 35 napot fogad el
SOFTWARE = {
    "softwareId": "HU92599378ESGS-001",  # [0-9A-Z\-]{18}
    "softwareName": "esgs ESG seged",
    "softwareOperation": "LOCAL_SOFTWARE",
    "softwareMainVersion": "1.0",
    "softwareDevName": "ByteForce",
    "softwareDevContact": "info@vapetlics.hu",
    "softwareDevCountryCode": "HU",
}
ROOT = Path(__file__).resolve().parent.parent


class NavHiba(Exception):
    """A NAV hibát adott vissza (errorCode + üzenet), vagy nem érhető el."""

    def __init__(self, uzenet: str, kod: str | None = None):
        super().__init__(uzenet)
        self.kod = kod


@dataclass
class NavFiok:
    login: str
    password: str
    sign_key: str
    tax_number: str
    exchange_key: str = ""
    env: str = "test"

    def __post_init__(self):
        self.tax_number = re.sub(r"\D", "", self.tax_number or "")[:8]
        self.env = (self.env or "test").strip().lower()
        if self.env not in HOSTOK:
            raise ValueError("NAV_ENV csak 'test', 'prod' vagy 'mock' lehet.")
        hiany = [n for n in ("login", "password", "sign_key") if not (getattr(self, n) or "").strip()]
        if hiany or len(self.tax_number) != 8:
            raise ValueError("Hiányos NAV-belépési adatok (login, jelszó, aláírókulcs, 8 jegyű adószám).")

    @classmethod
    def kornyezetbol(cls) -> "NavFiok | None":
        """Belépési adatok környezeti változóból vagy a `.env.nav` fájlból; None, ha nincs."""
        ertek = dict(os.environ)
        env_fajl = Path(os.environ.get("NAV_ENV_FILE") or ROOT / ".env.nav")
        if env_fajl.is_file():
            for sor in env_fajl.read_text(encoding="utf-8").splitlines():
                sor = sor.strip()
                if sor and not sor.startswith("#") and "=" in sor:
                    k, v = sor.split("=", 1)
                    ertek.setdefault(k.strip(), v.strip().strip('"').strip("'"))
        if not ertek.get("NAV_LOGIN"):
            return None
        return cls(login=ertek.get("NAV_LOGIN", ""), password=ertek.get("NAV_PASSWORD", ""),
                   sign_key=ertek.get("NAV_SIGN_KEY", ""), tax_number=ertek.get("NAV_TAX_NUMBER", ""),
                   exchange_key=ertek.get("NAV_EXCHANGE_KEY", ""), env=ertek.get("NAV_ENV", "test"))


# --------------------------------------------------------------------------
# Kérés összeállítása
# --------------------------------------------------------------------------
def jelszo_hash(jelszo: str) -> str:
    return hashlib.sha512(jelszo.encode("utf-8")).hexdigest().upper()


def keres_alairas(request_id: str, ido: dt.datetime, sign_key: str) -> str:
    """Nem-manageInvoice kérések aláírása: SHA3-512(requestId + yyyyMMddHHmmss (UTC) + aláírókulcs)."""
    return hashlib.sha3_512((request_id + ido.strftime("%Y%m%d%H%M%S") + sign_key).encode("utf-8")).hexdigest().upper()


def uj_request_id() -> str:
    return "ESGS" + secrets.token_hex(12).upper()  # 28 karakter, [+a-zA-Z0-9_]{1,30}


def _fej(fiok: NavFiok, request_id: str, ido: dt.datetime) -> str:
    ts = ido.strftime("%Y-%m-%dT%H:%M:%S.") + f"{ido.microsecond // 1000:03d}Z"
    sw = "".join(f"<{k}>{escape(v)}</{k}>" for k, v in SOFTWARE.items())
    return (
        f"<common:header><common:requestId>{request_id}</common:requestId>"
        f"<common:timestamp>{ts}</common:timestamp><common:requestVersion>3.0</common:requestVersion>"
        f"<common:headerVersion>1.0</common:headerVersion></common:header>"
        f"<common:user><common:login>{escape(fiok.login)}</common:login>"
        f'<common:passwordHash cryptoType="SHA-512">{jelszo_hash(fiok.password)}</common:passwordHash>'
        f"<common:taxNumber>{fiok.tax_number}</common:taxNumber>"
        f'<common:requestSignature cryptoType="SHA3-512">{keres_alairas(request_id, ido, fiok.sign_key)}'
        f"</common:requestSignature></common:user><software>{sw}</software>"
    )


def keres_xml(muvelet: str, fiok: NavFiok, torzs: str, request_id: str | None = None,
              ido: dt.datetime | None = None) -> bytes:
    ido = ido or dt.datetime.now(dt.timezone.utc)
    request_id = request_id or uj_request_id()
    gyoker = muvelet[0].upper() + muvelet[1:] + "Request"
    return (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<{gyoker} xmlns="{API_NS}" xmlns:common="{COMMON_NS}">'
        f"{_fej(fiok, request_id, ido)}{torzs}</{gyoker}>"
    ).encode("utf-8")


def _local(tag) -> str:
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


_utolso_keres = 0.0


def _var(fiok: NavFiok) -> None:
    global _utolso_keres
    kell = KESLELTETES.get(fiok.env, 0.0) - (time.monotonic() - _utolso_keres)
    if kell > 0:
        time.sleep(kell)
    _utolso_keres = time.monotonic()


def _keres(fiok: NavFiok, muvelet: str, torzs: str, idokorlat: float = 30) -> ET.Element:
    body = keres_xml(muvelet, fiok, torzs)
    alap = HOSTOK[fiok.env] or os.environ.get("NAV_MOCK_URL", "").rstrip("/")
    if fiok.env == "mock" and not alap:
        from esg import nav_mock
        _, adat = nav_mock.kezel(muvelet, body)
        return _ertelmez(adat)
    _var(fiok)
    req = urllib.request.Request(f"{alap}/{muvelet}", body,
                                 {"Content-Type": "application/xml", "Accept": "application/xml"})
    try:
        with urllib.request.urlopen(req, timeout=idokorlat) as r:
            adat = r.read()
    except urllib.error.HTTPError as e:
        adat = e.read()
        if not adat:
            raise NavHiba(f"A NAV HTTP {e.code} hibát adott.") from e
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise NavHiba(f"A NAV-szerver nem érhető el: {e}") from e
    return _ertelmez(adat)


def _ertelmez(adat: bytes) -> ET.Element:
    try:
        root = ET.fromstring(adat)
    except ET.ParseError as e:
        raise NavHiba("A NAV válasza nem értelmezhető XML.") from e
    for el in root.iter():
        el.tag = _local(el.tag)
    fc = root.find(".//funcCode")
    if fc is None or (fc.text or "").strip() != "OK":
        kod = (root.findtext(".//errorCode") or "").strip() or None
        uzenet = (root.findtext(".//message") or "Ismeretlen NAV-hiba").strip()
        reszlet = [n.findtext("notificationText") or "" for n in root.iter("notification")]
        if reszlet:
            uzenet += " – " + "; ".join(x for x in reszlet if x)[:500]
        raise NavHiba(f"NAV: {uzenet}" + (f" ({kod})" if kod else ""), kod)
    return root


# --------------------------------------------------------------------------
# Műveletek
# --------------------------------------------------------------------------
def kapcsolat_teszt(fiok: NavFiok) -> dict:
    """queryTaxpayer a saját adószámra: igazolja, hogy a belépési adatok jók."""
    root = _keres(fiok, "queryTaxpayer", f"<taxNumber>{fiok.tax_number}</taxNumber>")
    return {
        "ok": True,
        "kornyezet": fiok.env,
        "adoszam": fiok.tax_number,
        "nev": (root.findtext(".//taxpayerName") or "").strip(),
        "ervenyes": (root.findtext(".//taxpayerValidity") or "").strip(),
    }


def _szakaszok(tol: dt.date, ig: dt.date) -> list[tuple[dt.date, dt.date]]:
    if ig < tol:
        raise ValueError("A záró dátum korábbi a kezdőnél.")
    out, k = [], tol
    while k <= ig:
        v = min(ig, k + dt.timedelta(days=MAX_NAP - 1))
        out.append((k, v))
        k = v + dt.timedelta(days=1)
    return out


def szamla_kivonatok(fiok: NavFiok, irany: str, tol: dt.date, ig: dt.date, max_oldal: int = 50) -> list[dict]:
    """queryInvoiceDigest: a megadott időszak számlái (irany: INBOUND = bejövő, OUTBOUND = kimenő)."""
    irany = irany.upper()
    if irany not in ("INBOUND", "OUTBOUND"):
        raise ValueError("irany: INBOUND vagy OUTBOUND")
    out: list[dict] = []
    latott: set[tuple] = set()
    for a, b in _szakaszok(tol, ig):
        oldal, osszes = 1, 1
        while oldal <= osszes and oldal <= max_oldal:
            torzs = (
                f"<page>{oldal}</page><invoiceDirection>{irany}</invoiceDirection>"
                f"<invoiceQueryParams><mandatoryQueryParams><invoiceIssueDate>"
                f"<dateFrom>{a.isoformat()}</dateFrom><dateTo>{b.isoformat()}</dateTo>"
                f"</invoiceIssueDate></mandatoryQueryParams></invoiceQueryParams>"
            )
            root = _keres(fiok, "queryInvoiceDigest", torzs)
            osszes = int(root.findtext(".//availablePage") or 0)
            for d in root.iter("invoiceDigest"):
                rec = {c.tag: (c.text or "").strip() for c in d}
                kulcs = (rec.get("invoiceNumber"), rec.get("supplierTaxNumber"), rec.get("batchIndex"))
                if kulcs not in latott:  # a NAV ugyanazt a számlát többször is listázhatja
                    latott.add(kulcs)
                    out.append(rec)
            oldal += 1
    return out


def szamla_adat(fiok: NavFiok, szamlaszam: str, irany: str, szallito_adoszam: str | None = None,
                batch_index: str | None = None) -> bytes:
    """queryInvoiceData: egy számla teljes adattartalma (InvoiceData XML, kitömörítve)."""
    torzs = f"<invoiceNumberQuery><invoiceNumber>{escape(szamlaszam)}</invoiceNumber>" \
            f"<invoiceDirection>{irany.upper()}</invoiceDirection>"
    if batch_index:
        torzs += f"<batchIndex>{escape(batch_index)}</batchIndex>"
    if szallito_adoszam and irany.upper() == "INBOUND":
        adosz = re.sub(r"\D", "", szallito_adoszam)[:8]
        torzs += f"<supplierTaxNumber>{adosz}</supplierTaxNumber>"
    torzs += "</invoiceNumberQuery>"
    root = _keres(fiok, "queryInvoiceData", torzs)
    b64 = (root.findtext(".//invoiceData") or "").strip()
    if not b64:
        raise NavHiba(f"A NAV nem adott adatot a(z) {szamlaszam} számlához.")
    nyers = base64.b64decode(b64)
    if (root.findtext(".//compressedContentIndicator") or "").strip().lower() == "true" or nyers[:2] == b"\x1f\x8b":
        nyers = gzip.decompress(nyers)
    return nyers


def letoltes(fiok: NavFiok, tol: dt.date, ig: dt.date, iranyok: tuple[str, ...] = ("INBOUND",),
             max_szamla: int = 300) -> tuple[bytes, dict]:
    """Kivonat + teljes adat minden számlára → (egyesített XML, összefoglaló).

    Az egyesített XML gyökere <NavApiExport>, benne számlánként egy <InvoiceData>; ezt az
    `esg.nav.nav_tetelek` közvetlenül feldolgozza.
    """
    gyoker = ET.Element("NavApiExport", {"forras": f"NAV Online Számla API ({fiok.env})",
                                         "idoszak": f"{tol.isoformat()}–{ig.isoformat()}"})
    osszeg = {"kornyezet": fiok.env, "idoszak": [tol.isoformat(), ig.isoformat()], "iranyok": {},
              "letoltve": 0, "hibak": []}
    for irany in iranyok:
        kiv = szamla_kivonatok(fiok, irany, tol, ig)
        osszeg["iranyok"][irany] = len(kiv)
        # sztornó: maga a sztornószámla és az általa érvénytelenített eredeti számla is kimarad
        storno = {(d.get("originalInvoiceNumber"), d.get("supplierTaxNumber")) for d in kiv
                  if d.get("invoiceOperation") == "STORNO"}
        for d in kiv:
            if osszeg["letoltve"] >= max_szamla:
                osszeg["hibak"].append(f"Csak az első {max_szamla} számlát kértük le.")
                break
            if d.get("invoiceOperation") == "STORNO" or (d.get("invoiceNumber"), d.get("supplierTaxNumber")) in storno:
                osszeg["kihagyott_storno"] = osszeg.get("kihagyott_storno", 0) + 1
                continue
            try:
                xml = szamla_adat(fiok, d.get("invoiceNumber", ""), irany, d.get("supplierTaxNumber"),
                                  d.get("batchIndex"))
                el = ET.fromstring(xml)
            except (NavHiba, ET.ParseError, OSError, ValueError) as e:
                osszeg["hibak"].append(f"{d.get('invoiceNumber')}: {e}")
                continue
            el.set("iranyNAV", irany)
            gyoker.append(el)
            osszeg["letoltve"] += 1
    return ET.tostring(gyoker, encoding="utf-8", xml_declaration=True), osszeg


def _main(argv: list[str] | None = None) -> int:
    import argparse
    import json

    from esg import nav

    p = argparse.ArgumentParser(description="NAV Online Számla élő lekérdezés (csak olvasás)")
    p.add_argument("--tol", default=(dt.date.today() - dt.timedelta(days=365)).isoformat())
    p.add_argument("--ig", default=dt.date.today().isoformat())
    p.add_argument("--irany", default="INBOUND,OUTBOUND")
    p.add_argument("--csak-teszt", action="store_true", help="csak a belépést ellenőrzi")
    p.add_argument("--ki", help="az egyesített XML mentési helye")
    a = p.parse_args(argv)
    fiok = NavFiok.kornyezetbol()
    if not fiok:
        print("Nincs NAV_LOGIN (környezeti változó vagy .env.nav).")
        return 2
    print(json.dumps(kapcsolat_teszt(fiok), ensure_ascii=False))
    if a.csak_teszt:
        return 0
    xml, ossz = letoltes(fiok, dt.date.fromisoformat(a.tol), dt.date.fromisoformat(a.ig),
                         tuple(x.strip().upper() for x in a.irany.split(",") if x.strip()))
    print(json.dumps(ossz, ensure_ascii=False))
    tet = nav.nav_tetelek(xml)
    print(f"Energiatételek: {len(tet)}")
    for t in tet[:20]:
        print(f"  {t['forras']}: {t['tipus']} {t['mennyiseg']} {t['egyseg']}")
    if a.ki:
        Path(a.ki).write_bytes(xml)
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
