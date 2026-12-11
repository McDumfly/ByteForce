"""Dokumentumok beolvasása: PDF-szöveg (pdfplumber), kép/szkennelt PDF (helyi OCR: tesseract), Excel (openpyxl).

Minden dokumentumból egy `Doc` lesz: relatív útvonal, típus (mappa + tartalom alapján), szöveg, és hogy szkennelt-e.
"""
from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

PDF_EXT = {".pdf"}
IMG_EXT = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp", ".bmp"}
XLS_EXT = {".xlsx", ".xlsm"}

TIPUSOK = [
    ("villamos_energia", ["villamos", "villany", "aram"]),
    ("foldgaz", ["foldgaz", "gaz_szamla", "foldgáz"]),
    ("tavho", ["tavho", "távhő", "hoszolg", "távfűtés", "tavfutes"]),
    ("viz", ["viz", "víz", "csatorna"]),
    ("pb_gaz", ["pb_gaz", "pb-gaz", "palack", "lpg", "targonca"]),
    ("uzemanyag", ["uzemanyag", "üzemanyag", "tankol", "kartya"]),
    ("hulladek", ["hulladek", "hulladék"]),
    ("flotta", ["flotta", "jarmu", "gepjarmu"]),
    ("baleset", ["baleset"]),
    ("hr", ["berszamfejt", "letszam", "hr", "munkavallal", "bér"]),
    ("napelem", ["napelem", "pv", "termeles"]),
]


@dataclass
class Doc:
    path: Path
    rel: str
    tipus: str
    ext: str
    text: str = ""
    szkennelt: bool = False
    feldolgozas: str = ""
    pages: list[str] = field(default_factory=list)


def _norm(s: str) -> str:
    import unicodedata

    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def classify(rel: str, text: str = "") -> str:
    r = _norm(rel)
    for tip, keys in TIPUSOK:
        if any(_norm(k) in r for k in keys):
            # 'hr' mappán belül a baleseti nyilvántartás külön típus
            if tip == "hr" and "baleset" in r:
                return "baleset"
            return tip
    t = _norm(text[:1500])
    if "villamosenergia" in t or "villamos energia" in t:
        return "villamos_energia"
    if "foldgaz" in t:
        return "foldgaz"
    if "tavho" in t or "hodij" in t:
        return "tavho"
    if "vizfogyasztas" in t or "viz- es csatorna" in t:
        return "viz"
    if "uzemanyagkartya" in t or "tranzakcio" in t:
        return "uzemanyag"
    if "pb-gaz" in t or "palack" in t:
        return "pb_gaz"
    return "egyeb"


def pdf_text(path: Path) -> list[str]:
    import pdfplumber

    with pdfplumber.open(str(path)) as pdf:
        return [(pg.extract_text() or "") for pg in pdf.pages]


def ocr_image(path: Path) -> str:
    """Helyi OCR (tesseract, magyar). Nem küld adatot sehova."""
    exe = shutil.which("tesseract")
    if not exe:
        return ""
    try:
        out = subprocess.run(
            [exe, str(path), "-", "-l", "hun", "--psm", "6"],
            capture_output=True, text=True, timeout=120,
        )
        return out.stdout
    except Exception:
        return ""


def ocr_pdf(path: Path) -> list[str]:
    """Szkennelt PDF: oldalak képpé (pdfplumber), majd tesseract."""
    import tempfile

    import pdfplumber

    pages = []
    with pdfplumber.open(str(path)) as pdf, tempfile.TemporaryDirectory() as td:
        for i, pg in enumerate(pdf.pages):
            img = pg.to_image(resolution=300)
            p = Path(td) / f"p{i}.png"
            img.save(str(p))
            pages.append(ocr_image(p))
    return pages


def doc_images(doc: "Doc", dpi: int = 200) -> list[tuple[str, bytes]]:
    """A dokumentum oldalai képként (MIME, bájtok) – az AI-kiolvasáshoz. Kép: maga a fájl; PDF: oldalanként renderelve."""
    ext = doc.ext
    if ext in IMG_EXT:
        mime = "image/png" if ext == ".png" else "image/jpeg"
        if ext in (".tif", ".tiff", ".webp", ".bmp"):
            from io import BytesIO

            from PIL import Image

            buf = BytesIO()
            Image.open(doc.path).convert("RGB").save(buf, "JPEG", quality=92)
            return [("image/jpeg", buf.getvalue())]
        return [(mime, doc.path.read_bytes())]
    if ext in PDF_EXT:
        import tempfile

        import pdfplumber

        out = []
        with pdfplumber.open(str(doc.path)) as pdf, tempfile.TemporaryDirectory() as td:
            for i, pg in enumerate(pdf.pages[:6]):
                p = Path(td) / f"p{i}.png"
                pg.to_image(resolution=dpi).save(str(p))
                out.append(("image/png", p.read_bytes()))
        return out
    return []


def load_docs(company_dir: str | os.PathLike) -> list[Doc]:
    base = Path(company_dir)
    docs: list[Doc] = []
    for p in sorted(base.rglob("*")):
        if not p.is_file() or p.name.startswith((".", "~$")):
            continue
        rel = str(p.relative_to(base))
        low = p.name.lower()
        if low == "tulajdonosi_valaszok.md":  # szabály: az eszköz ezt NEM olvashatja
            continue
        ext = p.suffix.lower()
        if ext in PDF_EXT:
            pages = pdf_text(p)
            text = "\n".join(pages)
            d = Doc(p, rel, "", ext, text=text, pages=pages, feldolgozas="pdf_szoveg")
            if len(text.strip()) < 40:  # nincs szövegréteg → szkennelt
                d.pages = ocr_pdf(p)
                d.text = "\n".join(d.pages)
                d.szkennelt = True
                d.feldolgozas = "ocr"
        elif ext in IMG_EXT:
            t = ocr_image(p)
            d = Doc(p, rel, "", ext, text=t, pages=[t], szkennelt=True, feldolgozas="ocr")
        elif ext in XLS_EXT:
            d = Doc(p, rel, "", ext, feldolgozas="excel")
        elif ext == ".json":
            d = Doc(p, rel, "cegadatok" if "cegadat" in low else "json", ext, feldolgozas="json")
        else:
            continue
        if not d.tipus:
            d.tipus = classify(rel, d.text)
        docs.append(d)
    return docs
