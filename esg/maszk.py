"""Adattakarékosság: személyes és cégazonosító adatok kitakarása egy oldalképen, MIELŐTT az külső AI-hoz kerülne.

Működés: helyi tesseract (TSV-kimenet, szódobozokkal) → soronként összerakjuk a szöveget → ha a sor azonosítót
tartalmaz (vevő/ügyfél neve, címe, székhely, felhasználási hely, adószám, POD, mérő gyári száma, ügyfél- és
szerződésszám, bankszámla/IBAN, e-mail, telefon, kártyaszám), a sor teljes dobozát feketével kitakarjuk.
A rendszám NEM kerül kitakarásra (a flotta-egyeztetéshez szükséges), ahogy a mennyiségek, dátumok, egységárak sem.

Ha a helyi szövegfelismerés nem érhető el, a maszkolás nem garantálható → `None` (ilyenkor NEM küldünk semmit).
"""
from __future__ import annotations

import io
import re
import shutil
import subprocess
import tempfile
import unicodedata
from pathlib import Path


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


# Címke, amely után név/cím következik (a sor maradéka és – ha a sor csak a címke – a következő sor is takarandó)
_CIMKE = re.compile(r"\b(vevo|ugyfel|felhasznalasi hely|felhasznalo|cim|szekhely|telephely|szamlazasi cim|"
                    r"levelezesi cim|ertesitesi cim|kartyabirtokos|tulajdonos|nev)\b")
# Sor, amely azonosítót tartalmaz
_AZONOSITO = re.compile(
    r"(ado ?szam|adoazonosito|kozossegi ado|\bpod\b|merési pont|meresi pont|felhasznalasi hely azon|"
    r"mero ?gyari|gyari ?szam|merooora|ugyfel ?szam|ugyfelazonosito|ugyfel azonosito|vevokod|vevo ?azonosito|"
    r"szerzodes ?szam|szerzodes szama|szerzodesszam|folyoszamla|bankszamla|\biban\b|\bswift\b|\bbic\b|"
    r"e-?mail|@|telefon|\btel\.|\bmobil|kartyaszam|kartya szama|cegjegyzek|\bcg\.)"
)
_ADOSZAM = re.compile(r"\b\d{8}-\d-\d{2}\b")
_BANK = re.compile(r"\b\d{8}-\d{8}(-\d{8})?\b|\bhu\d{2}[ \d]{10,}")
_TELEFON = re.compile(r"(\+36|\b06)[ \-/]?\(?\d{1,2}\)?[ \-/]?\d{3}[ \-]?\d{3,4}")
_POD = re.compile(r"\bhu\d{3}\w{3,}")
_CIM = re.compile(r"\b\d{4}\s+[a-z\-]+,.*\b(utca|ut|u|ter|korut|krt|sor|koz|fasor|setany|liget|dulo|hrsz)(\.|\b)")
_CEGFORMA = re.compile(r"\b(kft|zrt|nyrt|bt|kkt|e\.v\.|egyeni vallalkozo)\b\.?")
_MENNYISEG = re.compile(r"\b(kwh|mwh|m3|m³|gj|mj|liter|ft/|l\b)")


def maszkolando_sor(szoveg: str) -> bool:
    n = _norm(szoveg)
    if _AZONOSITO.search(n) or _ADOSZAM.search(n) or _BANK.search(n) or _TELEFON.search(n) or _POD.search(n):
        return True
    if _CIM.search(n) or _CIMKE.search(n):
        return not _MENNYISEG.search(n) or bool(_CIMKE.match(n.strip()))
    if _CEGFORMA.search(n) and not _MENNYISEG.search(n):
        return True
    return False


def _tsv(kep_ut: Path) -> list[dict]:
    exe = shutil.which("tesseract")
    if not exe:
        raise RuntimeError("nincs tesseract")
    out = subprocess.run([exe, str(kep_ut), "-", "-l", "hun", "--psm", "3", "tsv"],
                         capture_output=True, text=True, timeout=180)
    if out.returncode != 0:
        raise RuntimeError("tesseract hiba")
    sorok = out.stdout.splitlines()
    fej = sorok[0].split("\t")
    szavak = []
    for s in sorok[1:]:
        r = dict(zip(fej, s.split("\t")))
        if r.get("level") == "5" and (r.get("text") or "").strip():
            szavak.append(r)
    return szavak


def maszk_dobozok(kep_ut: Path) -> list[tuple[int, int, int, int]]:
    """A kitakarandó téglalapok (x0, y0, x1, y1) a kép pixeleiben."""
    sorok: dict[tuple, list[dict]] = {}
    for w in _tsv(kep_ut):
        sorok.setdefault((int(w["block_num"]), int(w["par_num"]), int(w["line_num"])), []).append(w)
    kulcsok = sorted(sorok)
    sor_adat = []  # (doboz, szöveg, maszkolandó)
    elozo_cimke: tuple | None = None
    for k in kulcsok:
        ws = sorok[k]
        szoveg = " ".join(w["text"] for w in ws)
        csak_cimke = bool(_CIMKE.fullmatch(_norm(szoveg).strip(" :")))
        kovetkezo = elozo_cimke is not None and elozo_cimke[0] == k[0] and not _MENNYISEG.search(_norm(szoveg))
        doboz = (min(int(w["left"]) for w in ws), min(int(w["top"]) for w in ws),
                 max(int(w["left"]) + int(w["width"]) for w in ws), max(int(w["top"]) + int(w["height"]) for w in ws))
        sor_adat.append((doboz, szoveg, maszkolando_sor(szoveg) or kovetkezo))
        elozo_cimke = k if csak_cimke else None
    dobozok = [d for d, _, m in sor_adat if m]
    # Két hasábos elrendezés: a címke (bal oldal) és az értéke (jobb oldal) külön blokkba kerül –
    # a címkével egy magasságban lévő sorokat is kitakarjuk, ha nem mennyiséget tartalmaznak.
    for d, szoveg, m in sor_adat:
        if m:
            continue
        kozep = (d[1] + d[3]) / 2
        if any(t[1] <= kozep <= t[3] for t in dobozok[:]) and not _MENNYISEG.search(_norm(szoveg)):
            dobozok.append(d)
    return dobozok


def maszkol(kep: bytes) -> tuple[str, bytes] | None:
    """Oldalkép (PNG/JPEG/...) → (MIME, maszkolt PNG-bájtok). None, ha a maszkolás nem végezhető el."""
    from PIL import Image, ImageDraw

    try:
        img = Image.open(io.BytesIO(kep)).convert("RGB")
    except Exception:
        return None
    with tempfile.TemporaryDirectory(prefix="esg_maszk_") as td:
        p = Path(td) / "oldal.png"
        img.save(p, "PNG")
        try:
            dobozok = maszk_dobozok(p)
        except Exception:
            return None
    pad = max(4, img.width // 300)
    d = ImageDraw.Draw(img)
    for x0, y0, x1, y1 in dobozok:
        d.rectangle((x0 - pad, y0 - pad, x1 + pad, y1 + pad), fill=(0, 0, 0))
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return "image/png", buf.getvalue()
