"""Közös segédfüggvények: magyar számformátum, dátumok, időszak-arányosítás."""
from __future__ import annotations

import re
from datetime import date

TARGYEV = 2025
EV_ELEJE = date(TARGYEV, 1, 1)
EV_VEGE = date(TARGYEV, 12, 31)

_SPACES = "    "


def num(s: str | float | int | None) -> float | None:
    """Magyar formátumú szám: '4 475', '34,27', '-8 092', '1.234,5' → float."""
    if s is None:
        return None
    if isinstance(s, (int, float)):
        return float(s)
    t = str(s).strip()
    for ch in _SPACES:
        t = t.replace(ch, "")
    t = t.replace("−", "-").replace("–", "-")
    if "," in t and "." in t:
        t = t.replace(".", "").replace(",", ".")
    elif "," in t:
        t = t.replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


# szám: opcionális előjel, ezres tagolás szóközzel, tizedesvessző
NUM_RE = r"[-−–]?\d{1,3}(?:[    ]\d{3})*(?:[.,]\d+)?|[-−–]?\d+(?:[.,]\d+)?"


def hu_date(s: str) -> date | None:
    m = re.search(r"(\d{4})\s*[.\-/]\s*(\d{1,2})\s*[.\-/]\s*(\d{1,2})", s)
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def any_date(v) -> date | None:
    if v is None or v == "":
        return None
    if isinstance(v, date):
        return v if not hasattr(v, "date") else v.date()
    return hu_date(str(v))


def period(text: str) -> tuple[date, date] | None:
    """'Elszámolási időszak 2025.03.01. – 2025.03.31.' → (kezdet, vég)."""
    m = re.search(
        r"(\d{4}\.\s*\d{1,2}\.\s*\d{1,2})\.?\s*[–\-−]\s*(\d{4}\.\s*\d{1,2}\.\s*\d{1,2})", text
    )
    if not m:
        return None
    a, b = hu_date(m.group(1)), hu_date(m.group(2))
    if a and b:
        return a, b
    return None


def year_share(start: date, end: date) -> float:
    """Az időszak hány része esik a tárgyévre (napok arányában, mindkét vég beleszámít)."""
    total = (end - start).days + 1
    if total <= 0:
        return 0.0
    s = max(start, EV_ELEJE)
    e = min(end, EV_VEGE)
    inside = (e - s).days + 1
    return max(0, inside) / total


def crosses_year(start: date, end: date) -> bool:
    return start < EV_ELEJE or end > EV_VEGE


def fmt_hu(x: float, dec: int = 3) -> str:
    s = f"{x:,.{dec}f}".replace(",", " ").replace(".", ",")
    return s
