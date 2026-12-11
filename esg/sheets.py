"""Excel-táblák (HR, munkabaleset, hulladék, flotta, napelem) beolvasása fejléc-felismeréssel."""
from __future__ import annotations

from pathlib import Path

from .docs import _norm


def rows_with_header(path: Path, must: list[str]):
    """Az első olyan munkalap+fejlécsor, amelyben minden `must` kulcsszó szerepel. → (lapnév, fejlécek, sorok dictként)."""
    import openpyxl

    wb = openpyxl.load_workbook(str(path), data_only=True)
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        for i, r in enumerate(rows[:30]):
            heads = [_norm(str(c)) if c is not None else "" for c in r]
            if all(any(_norm(k) in h for h in heads) for k in must):
                out = []
                for rr in rows[i + 1:]:
                    if rr is None or all(c is None or str(c).strip() == "" for c in rr):
                        continue
                    if any(isinstance(c, str) and "FIKTÍV" in c for c in rr) and sum(c is not None for c in rr) <= 1:
                        continue
                    out.append({heads[j]: rr[j] for j in range(min(len(heads), len(rr))) if heads[j]})
                return ws.title, heads, out, i + 2  # adatsor kezdő sorszáma (1-alapú)
    return None


def col(row: dict, *keys: str):
    for k in keys:
        kk = _norm(k)
        for h, v in row.items():
            if kk in h:
                return v
    return None


def all_sheets(path: Path):
    import openpyxl

    wb = openpyxl.load_workbook(str(path), data_only=True)
    return {ws.title: list(ws.iter_rows(values_only=True)) for ws in wb.worksheets}
