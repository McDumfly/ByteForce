"""NAV Online Számla XML-export beolvasása: beszerzési számlák energiasorai.

A NAV Online Számla rendszerből letöltött XML (egy vagy több <invoiceData> / <invoice> blokk)
soraiból kikeressük a felismerhető energiatételeket (gázolaj, benzin, földgáz, villamos energia,
PB-gáz), egységesítjük a mértékegységet, és forráshivatkozást adunk hozzájuk
(„NAV Online Számla: <számlaszám>, <sor>. sor”).

Feltételezések (a forrásnál is megjelennek):
- földgáz m³-ben: 34 MJ/m³ fűtőértékkel (÷ 3,6 → kWh), ha a számla nem ad hőértéket;
- földgáz MJ-ban: ÷ 3,6; GJ-ban: × 277,78;
- villamos energia MWh-ban: × 1000;
- PB-gáz palackban (db): 11,5 kg/palack.
Az AdBlue, autómosás, kenőanyag stb. sorokat kihagyjuk.
"""
from __future__ import annotations

import re
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

GAZ_MJ_PER_M3 = 34.0
MJ_PER_KWH = 3.6
KWH_PER_GJ = 277.78
PB_KG_PER_PALACK = 11.5

KIZART = ("adblue", "ad blue", "moso", "mosas", "kenoanyag", "olaj 5w", "motorolaj", "ablakmoso", "matrica",
          "autopalya", "parkol", "kave", "etel", "palackbetet", "betetdij", "szallitasi dij", "rendszerhasznalat")


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", (s or "").lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def _strip_ns(root: ET.Element) -> ET.Element:
    for el in root.iter():
        el.tag = _local(el.tag)
    return root


def _txt(el: ET.Element | None, *nevek: str) -> str | None:
    if el is None:
        return None
    for n in nevek:
        f = el.find(f".//{n}")
        if f is not None and (f.text or "").strip():
            return f.text.strip()
    return None


def _szam(s: str | None) -> float | None:
    if s is None:
        return None
    s = s.strip().replace(" ", "").replace(" ", "")
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def szamlaszam_norm(s: str) -> str:
    return re.sub(r"\s+", "", str(s or "")).upper()


def _tipus(leiras: str) -> str | None:
    l = _norm(leiras)
    if any(k in l for k in KIZART):
        return None
    if re.search(r"gazolaj|diesel|dizel", l):
        return "gazolaj"
    if re.search(r"benzin|esz-?95|\b95\b|\b98\b|eurosuper", l):
        return "benzin"
    if re.search(r"\bpb\b|pb-gaz|propan|butan|\blpg\b|autogaz", l):
        return "pb"
    if "foldgaz" in l:
        return "foldgaz"
    if re.search(r"villamos ?energia|\baram\b|aramdij", l):
        return "villamos_energia"
    return None


def _egyseg(line: ET.Element) -> str:
    sajat = _txt(line, "unitOfMeasureOwn")
    alap = _txt(line, "unitOfMeasure") or ""
    u = _norm(sajat or alap)
    if alap.upper() == "OWN" and sajat:
        u = _norm(sajat)
    return {"liter": "l", "litre": "l", "l": "l", "kilogram": "kg", "kg": "kg", "kwh": "kwh", "mwh": "mwh",
            "cubic_meter": "m3", "m3": "m3", "m³": "m3", "piece": "db", "db": "db", "palack": "db", "mj": "mj",
            "gj": "gj", "ton": "t"}.get(u, u)


def _atvalt(tip: str, q: float, u: str) -> tuple[str, float, str, str]:
    """→ (motor-típus, mennyiség, egység, megjegyzés)"""
    if tip in ("gazolaj", "benzin"):
        return tip, q, "l", ""
    if tip == "pb":
        if u == "kg":
            return "lpg_kg", q, "kg", ""
        if u == "t":
            return "lpg_kg", q * 1000, "kg", "t × 1000"
        if u == "db":
            return "lpg_kg", q * PB_KG_PER_PALACK, "kg", f"{q:g} palack × {PB_KG_PER_PALACK:g} kg".replace(".", ",")
        return "lpg_l", q, "l", ""
    if tip == "foldgaz":
        if u == "mj":
            return "foldgaz", q / MJ_PER_KWH, "kWh", "MJ ÷ 3,6"
        if u == "gj":
            return "foldgaz", q * KWH_PER_GJ, "kWh", "GJ × 277,78"
        if u == "m3":
            return "foldgaz", q * GAZ_MJ_PER_M3 / MJ_PER_KWH, "kWh", f"m³ × {GAZ_MJ_PER_M3:g} MJ/m³ (feltételezett fűtőérték) ÷ 3,6"
        return "foldgaz", q, "kWh", ""
    if tip == "villamos_energia":
        if u == "mwh":
            return tip, q * 1000, "kWh", "MWh × 1000"
        return tip, q, "kWh", ""
    return tip, q, u, ""


def _szamlak(root: ET.Element) -> list[ET.Element]:
    blokk = [e for e in root.iter() if e.tag in ("invoiceData", "InvoiceData")]
    if not blokk:
        blokk = [e for e in root.iter() if e.tag == "invoice"]
    if not blokk and root.find(".//invoiceNumber") is not None:
        blokk = [root]
    return blokk


def nav_tetelek(forras: bytes | str | Path) -> list[dict]:
    """NAV Online Számla XML → felismert energiasorok listája."""
    if isinstance(forras, (bytes, bytearray)):
        adat = bytes(forras)
    else:
        adat = Path(forras).read_bytes()
    try:
        root = _strip_ns(ET.fromstring(adat))
    except ET.ParseError as e:
        raise ValueError(f"A NAV Online Számla fájl nem érvényes XML: {e}") from e
    out: list[dict] = []
    for inv in _szamlak(root):
        szsz = _txt(inv, "invoiceNumber") or ""
        datum = _txt(inv, "invoiceDeliveryDate", "invoiceIssueDate")
        szallito = _txt(inv, "supplierName") or ""
        for i, line in enumerate(inv.iter("line"), 1):
            leiras = _txt(line, "lineDescription") or ""
            tip = _tipus(leiras)
            q = _szam(_txt(line, "quantity"))
            if not tip or q is None:
                continue
            sor = _txt(line, "lineNumber") or str(i)
            mtip, menny, egys, megj = _atvalt(tip, q, _egyseg(line))
            out.append({
                "tipus": mtip, "mennyiseg": round(menny, 6), "egyseg": egys,
                "szamlaszam": szsz, "sor": sor, "leiras": leiras, "datum": datum,
                "szallito": szallito, "atvaltas": megj,
                "forras": f"NAV Online Számla: {szsz}, {sor}. sor",
            })
    return out


def nav_fajlok(company_dir: str | Path) -> list[Path]:
    """A cégmappában lévő NAV Online Számla XML-exportok."""
    base = Path(company_dir)
    out = []
    for p in sorted(base.rglob("*.xml")):
        if not p.is_file() or p.name.startswith("."):
            continue
        if any(_norm(x) == "nav" for x in p.relative_to(base).parts[:-1]):
            out.append(p)
            continue
        try:
            fej = p.read_bytes()[:20000].decode("utf-8", "ignore").lower()
        except OSError:
            continue
        if "invoicedata" in fej or "onlineszamla" in fej:
            out.append(p)
    return out


def osszesit(tetelek: list[dict], kizart_szamlaszamok: set[str] | None = None) -> tuple[dict, list[dict], list[dict]]:
    """Duplikáció-szűrés (a PDF-ként is meglévő számlák kimaradnak) és összegzés típusonként.

    → ({tipus: mennyiség}, megtartott tételek, kihagyott duplikátumok)
    """
    kiz = {szamlaszam_norm(s) for s in (kizart_szamlaszamok or set()) if s}
    ossz: dict[str, float] = {}
    tartott, duplikalt = [], []
    for t in tetelek:
        if szamlaszam_norm(t["szamlaszam"]) in kiz:
            duplikalt.append(t)
            continue
        tartott.append(t)
        ossz[t["tipus"]] = ossz.get(t["tipus"], 0.0) + t["mennyiseg"]
    return ossz, tartott, duplikalt
