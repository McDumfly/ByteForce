"""Számlák és kivonatok értelmezése (determinisztikus szabályok, nem nyelvi modell).

Minden függvény `Tetel`-eket ad vissza: mennyiség + mértékegység + időszak + a forrásmondat.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from .docs import Doc, _norm
from .util import NUM_RE, hu_date, num, period


@dataclass
class Tetel:
    doc: str
    tipus: str  # villamos_energia, foldgaz, tavho, viz, gazolaj, benzin, lpg_l, lpg_kg, nem_uzemanyag
    mennyiseg: float
    egyseg: str  # kWh, m3, l, kg, GJ, MJ, db
    reszlet: str
    kezdet: date | None = None
    veg: date | None = None
    szamlaszam: str = ""
    helyesbitett: str = ""  # ha helyesbítő számla: az eredeti sorszáma
    nyito: float | None = None
    zaro: float | None = None
    rendszam: str = ""
    zold: bool = False
    extra: dict = field(default_factory=dict)


def _find(pattern: str, text: str, flags=re.I):
    m = re.search(pattern, text, flags)
    return m


def _line(text: str, key: str) -> str:
    for l in text.splitlines():
        if key.lower() in l.lower():
            return l.strip()
    return ""


def _sorszam(text: str) -> str:
    m = _find(r"Számla sorszáma\s+(\S+)", text)
    return m.group(1) if m else ""


def _meter(text: str) -> tuple[float | None, float | None]:
    a = _find(rf"Nyitó mérőállás\s+({NUM_RE})", text)
    b = _find(rf"Záró mérőállás\s+({NUM_RE})", text)
    return (num(a.group(1)) if a else None, num(b.group(1)) if b else None)


def _zold(text: str) -> bool:
    t = _norm(text)
    return ("szarmazasi garancia" in t or "zoldaram" in t or "megujulo forrasbol" in t) and "nem" not in t[
        max(0, t.find("szarmazasi") - 12) : t.find("szarmazasi")
    ]


def parse_utility(doc: Doc) -> list[Tetel]:
    """Villamos energia / földgáz / távhő / víz számla (helyesbítő számlát is kezel)."""
    t = doc.text
    per = period(_line(t, "időszak") or t)
    kezdet, veg = per if per else (None, None)
    szsz = _sorszam(t)
    helyesbitett = ""
    hm = _find(r"Helyesbített számla\s+(\S+)", t)
    is_corr = bool(hm) or "helyesbítő" in t.lower()[:400]
    if hm:
        helyesbitett = hm.group(1)
    nyito, zaro = _meter(t)
    tip = doc.tipus
    out: list[Tetel] = []

    def mk(q, unit, line, **kw):
        out.append(
            Tetel(doc.rel, tip, q, unit, line, kezdet, veg, szsz, helyesbitett, nyito, zaro, zold=_zold(t), **kw)
        )

    if is_corr:
        # "Helyes mennyiség 3 625 m³ / 34 508 kWh"
        m = _find(r"Helyes mennyiség\s+(.+)", t)
        if m:
            line = "Helyes mennyiség " + m.group(1).strip()
            parts = re.findall(rf"({NUM_RE})\s*(kWh|m³|m3|MJ|GJ)", m.group(1))
            pref = {"villamos_energia": ["kWh"], "foldgaz": ["kWh", "MJ", "m³", "m3"], "tavho": ["GJ", "kWh"], "viz": ["m³", "m3"]}
            for u in pref.get(tip, ["kWh"]):
                for v, uu in parts:
                    if uu == u:
                        mk(num(v), u.replace("m3", "m³"), line, extra={"helyesbito": True})
                        return out
        return out

    if tip == "villamos_energia":
        m = _find(rf"Elszámolt fogyasztás\s+({NUM_RE})\s*kWh", t) or _find(rf"Elszámolt (?:energia|mennyiség)\s+({NUM_RE})\s*kWh", t)
        if m:
            mk(num(m.group(1)), "kWh", m.group(0).strip())
        else:
            m = _find(rf"Elszámolt fogyasztás\s+({NUM_RE})\s*MWh", t)
            if m:
                mk(num(m.group(1)) * 1000, "kWh", m.group(0).strip())
    elif tip == "foldgaz":
        m = _find(rf"Elszámolt (?:energia|hőmennyiség|energiamennyiség)\s+({NUM_RE})\s*kWh", t)
        if m:
            mk(num(m.group(1)), "kWh", m.group(0).strip())
        else:
            m = _find(rf"Elszámolt (?:energia|hőmennyiség|energiamennyiség)\s+({NUM_RE})\s*MJ", t)
            if m:
                mk(num(m.group(1)), "MJ", m.group(0).strip())
            else:
                mm = _find(rf"(?:Elfogyasztott gázmennyiség|gázmennyiség)\s+({NUM_RE})\s*m(?:³|3)", t)
                hh = _find(rf"hőérték\s+({NUM_RE})\s*MJ", t)
                if mm and hh:
                    mk(num(mm.group(1)), "m³", mm.group(0).strip() + " · " + hh.group(0).strip(), extra={"hoertek": num(hh.group(1))})
    elif tip == "tavho":
        m = _find(rf"({NUM_RE})\s*GJ", _line(t, "Elszámolt") or t)
        if m:
            mk(num(m.group(1)), "GJ", (_line(t, "Elszámolt") or m.group(0)).strip())
        else:
            m = _find(rf"Elszámolt\s+\S*\s*({NUM_RE})\s*kWh", t)
            if m:
                mk(num(m.group(1)), "kWh", m.group(0).strip())
    elif tip == "viz":
        m = _find(rf"Vízfogyasztás\s+({NUM_RE})\s*m(?:³|3)", t) or _find(rf"Ivóvíz díj\s+({NUM_RE})\s*m(?:³|3)", t)
        if m:
            mk(num(m.group(1)), "m³", m.group(0).strip())
    return out


# ---------------- üzemanyag-kivonat ----------------

PLATE = r"[A-Z]{2,4}[-\s]?\d{2,4}|[A-Z]{2}\s?[A-Z]{2}[-\s]?\d{3}"


def product_kind(p: str) -> str:
    n = _norm(p)
    if "adbl" in n or "adb1" in n or "mos" in n or "ablak" in n or "folyadek" in n or "olaj " in n and "gaz" not in n:
        return "nem_uzemanyag"
    if "azolaj" in n or "diesel" in n or "dizel" in n:
        return "gazolaj"
    if "benzin" in n or "95" in n or "100" in n and "benz" in n:
        return "benzin"
    if "lpg" in n or "autogaz" in n:
        return "lpg_l"
    return "nem_uzemanyag"


_FUEL_DATE = r"\d{4}\.\d{2}\.\d{2}"
FUEL_LINE = re.compile(
    rf"^({_FUEL_DATE}\.?)\s+(.*?)\s+({PLATE})\s+(.+?)\s+({NUM_RE})\s*(l|L|liter|kg|db)\b\s+({NUM_RE})\s+({NUM_RE})\s*$"
)
_FUEL_PREFIX = re.compile(rf"^\(?({_FUEL_DATE})\.?\s+.*?\s+(?:{PLATE})\s+(.+)$")
_FUEL_PRODUCT = re.compile(r"\b(?:gazolaj|dizel|diesel|benzin|lpg|autogaz)\b")
_FUEL_QUANTITY = re.compile(rf"(?<!\S)(?:{NUM_RE})\s*(?:l|liter|kg)\b", re.I)


def unparsed_fuel_row(line: str) -> tuple[date, bool] | None:
    """Egy felismerhető sikertelen tankolási sor dátuma és a mennyiség olvashatósága."""
    match = _FUEL_PREFIX.match(line)
    if not match or (nap := hu_date(match[1])) is None:
        return None
    termek_es_adatok = _norm(match[2])
    if not _FUEL_PRODUCT.search(termek_es_adatok) or product_kind(termek_es_adatok) == "nem_uzemanyag":
        return None
    return nap, _FUEL_QUANTITY.search(match[2]) is not None


def parse_fuel_text(doc: Doc, text: str) -> tuple[list[Tetel], list[str]]:
    """Szöveges kivonat sorai. Visszaadja a tételeket és a fel nem dolgozott, tranzakciónak látszó sorokat."""
    items, bad = [], []
    for raw in text.splitlines():
        l = raw.strip()
        if not re.match(rf"^\(?{_FUEL_DATE}", l):
            continue
        m = FUEL_LINE.match(l)
        if not m:
            bad.append(l)
            continue
        d, kut, plate, prod, q, unit, ar, osszeg = m.groups()
        kind = product_kind(prod)
        items.append(
            Tetel(doc.rel, kind, num(q), "l" if unit.lower().startswith("l") else unit, l,
                  hu_date(d), hu_date(d), rendszam=plate.replace(" ", "-"), extra={"termek": prod, "osszeg": num(osszeg), "egysegar": num(ar)})
        )
    return items, bad


def _digits(s: str) -> str:
    return re.sub(r"\D", "", s)


def repair_ocr_fuel_line(doc: Doc, l: str) -> Tetel | None:
    """Szkennelt sor javítása ellenőrző összeggel: mennyiség × egységár ≈ összeg (bruttó).

    Az OCR gyakran elhagyja a tizedesvesszőt, vagy az 'l' betűt '1'-nek olvassa. A mennyiség és az
    egységár 2 tizedesjegyű, az összeg egész: azt a felbontást fogadjuk el, ahol a szorzat ±2 Ft-on belül egyezik.
    """
    dm = re.search(r"(\d{4})\.(\d{2})\.(\d{2})", l)
    pm = re.search(r"([A-Z]{2,4})[-\s]?(\d{2,4})", l.replace("MNT—", "MNT-"))
    if not pm:
        return None
    rest = l[pm.end():]
    kind = product_kind(rest)
    toks = re.findall(r"\d[\d.,]*\d|\d", rest)
    groups = [_digits(t) for t in toks if _digits(t)]
    if len(groups) < 3:
        return None
    qg, pg, ag = groups[-3], groups[-2], groups[-1]
    cands_q = {qg}
    if qg.endswith("1"):
        cands_q.add(qg[:-1])  # 'l' → '1'
    for qd in cands_q:
        if len(qd) < 3:
            continue
        q = int(qd) / 100
        for pdig in {pg, pg[:-1] if pg.endswith("1") else pg}:
            if not pdig:
                continue
            p = int(pdig) / 100
            a = int(ag)
            if abs(q * p - a) <= q * 0.006 + 1.0 and 150 <= p <= 1200 and 0.5 <= q <= 1500:
                d = date(int(dm.group(1)), int(dm.group(2)), int(dm.group(3))) if dm else None
                return Tetel(doc.rel, kind, q, "l", l, d, d, rendszam=f"{pm.group(1)}-{pm.group(2)}",
                             extra={"termek": rest.strip()[:40], "osszeg": a, "egysegar": p, "ocr_javitva": True})
    return None


def parse_fuel(doc: Doc) -> tuple[list[Tetel], list[str]]:
    items, bad = parse_fuel_text(doc, doc.text)
    still_bad = []
    for l in bad:
        t = repair_ocr_fuel_line(doc, l)
        if t:
            items.append(t)
        else:
            still_bad.append(l)
    return items, still_bad


def declared_count(text: str) -> int | None:
    m = _find(r"Tranzakciók száma\s+(\d+)", text)
    return int(m.group(1)) if m else None


def parse_pb(doc: Doc) -> list[Tetel]:
    """PB-gáz palack (db × kg) vagy LPG liter/kg."""
    t = doc.text
    per = period(_line(t, "időszak") or t)
    kezdet, veg = per if per else (None, None)
    out = []
    for l in t.splitlines():
        m = re.search(rf"palack\s*({NUM_RE})\s*kg.*?\s({NUM_RE})\s*db\b", l, re.I)
        if m:
            kg = num(m.group(1))
            db = num(m.group(2))
            out.append(Tetel(doc.rel, "lpg_kg", db * kg, "kg", l.strip(), kezdet, veg, _sorszam(t),
                             extra={"db": db, "kg_per_db": kg, "palack": True}))
            continue
        m = re.search(rf"(?:LPG|PB|autógáz|propán)[^\d]*?({NUM_RE})\s*(kg|l|liter)\b", l, re.I)
        if m and "díj" not in l.lower():
            q = num(m.group(1))
            u = m.group(2).lower()
            out.append(Tetel(doc.rel, "lpg_kg" if u == "kg" else "lpg_l", q, "kg" if u == "kg" else "l", l.strip(), kezdet, veg, _sorszam(t)))
    return out
