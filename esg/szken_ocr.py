"""Szkennelt üzemanyagkártya-kivonat kiolvasása AI nélkül, helyi tesseracttal.

A kép kiegyenesítése után a táblázat jobb oldali négy oszlopát (termék, mennyiség, egységár, összeg)
három küszöbértékkel is beolvassuk, és soronként szavazással döntünk: a mennyiséget akkor fogadjuk el,
ha több olvasat és a mennyiség × egységár ≈ összeg ellenőrzés is alátámasztja. Bizonytalan sor esetén
hibát jelzünk, így a hívó a régi módszerre esik vissza, és nem kerül be csendben rossz szám.
"""
from __future__ import annotations

import io
import math
import re
import shutil
import subprocess
from collections import Counter, defaultdict
from dataclasses import dataclass
from difflib import get_close_matches
from pathlib import Path
from statistics import median

from PIL import Image, ImageOps

from .docs import _norm
from .invoices import product_kind


def _tesseract_tsv(image: Image.Image) -> str:
    exe = shutil.which("tesseract")
    if not exe:
        raise ValueError("nincs helyi tesseract")
    stream = io.BytesIO()
    image.save(stream, format="PNG")
    # Csak számokat és rövid terméknevet olvasunk; az angol modellel ellenőriztük a mintacégeken.
    out = subprocess.run([exe, "stdin", "stdout", "-l", "eng", "--psm", "6", "tsv"],
                         input=stream.getvalue(), capture_output=True, timeout=60, check=False)
    if out.returncode:
        raise ValueError("a helyi OCR nem tudta beolvasni a képet")
    return out.stdout.decode("utf-8", errors="replace")


def _deskew(image: Image.Image) -> Image.Image:
    """A szöveges sorok a helyes szögnél adják a legegyenetlenebb (legélesebb) sorprofilt."""
    width, height = image.size
    pixels = image.load()
    xs = range(int(width * 0.11), int(width * 0.88), 4)
    ys = range(int(height * 0.25), int(height * 0.58), 2)
    half = width / 2

    def score(angle: float) -> float:
        slope = math.tan(math.radians(angle))
        offsets = [(x, round((x - half) * slope)) for x in xs]
        total = 0.0
        for y in ys:
            dark = sum(1 for x, dy in offsets if 0 <= y + dy < height and pixels[x, y + dy] < 180)
            total += (dark / len(offsets)) ** 5
        return total

    angles = [i * 0.15 - 3 for i in range(41)]
    best = max(angles, key=score)
    return image.rotate(best, Image.Resampling.BICUBIC, fillcolor=255)


def _decimal(words: list[str], *, quantity: bool = False) -> float | None:
    raw = "".join(words).casefold().translate(str.maketrans("os$", "055"))
    explicit = re.search(r"(\d{1,4})[,.](\d{2})", raw)
    if explicit:
        return int(explicit[1]) + int(explicit[2]) / 100
    digits = re.sub(r"\D", "", raw)
    if quantity and len(digits) >= 5 and digits.endswith("1"):
        digits = digits[:-1]  # a mértékegység 'l' betűjét az OCR gyakran '1'-nek olvassa
    return int(digits) / 100 if 3 <= len(digits) <= 6 else None


_LABELS = {"gazolaj": "gazolaj", "benzin": "benzin", "adblue": "nem_uzemanyag", "ablakmoso": "nem_uzemanyag"}


def _product(parts: list[str]) -> str | None:
    simple = re.sub(r"[^a-z]", "", _norm("".join(parts)))
    if not simple:
        return None
    if any(simple.startswith(name) for name in ("gazolaj", "dizel", "diesel", "benzin", "lpg", "autogaz", "adblue", "ablakmoso")):
        return product_kind(simple)
    closest = get_close_matches(simple, _LABELS, n=1, cutoff=0.56)
    return _LABELS[closest[0]] if closest else None


@dataclass(frozen=True)
class _Row:
    center: float
    product: str | None
    quantity: float | None
    price: float | None
    gross: int | None


def _observations(tsv: str, width: int) -> list[_Row]:
    by_line = defaultdict(list)
    for line in tsv.splitlines()[1:]:
        parts = line.split("\t", 11)
        if len(parts) != 12 or parts[0] != "5" or not parts[11].strip():
            continue
        _, page, block, paragraph, line_no, _, left, top, _, height, _, word = parts
        by_line[page, block, paragraph, line_no].append((int(left) / width, int(top) + int(height) / 2, word))
    result = []
    for row in by_line.values():
        columns: list[list[str]] = [[], [], [], []]
        for x, _, word in row:
            # A határok a kivonat négy jobb oldali oszlopa közötti üres sávba esnek.
            columns[next((i for i, edge in enumerate((0.37, 0.55, 0.735)) if x < edge), 3)].append(word)
        label, quantity, unit_price, total = columns
        product = _product(label)
        liters = _decimal(quantity, quantity=True)
        price = _decimal(unit_price)
        gross = re.sub(r"\D", "", "".join(total).casefold().translate(str.maketrans("os$", "055")))
        if product is None and (liters is None or price is None or not gross):
            continue
        result.append(_Row(median(y for _, y, _ in row), product, liters, price, int(gross) if gross else None))
    return result


def _one_digit_off(a: float, b: float) -> bool:
    left, right = f"{a:.2f}", f"{b:.2f}"
    return len(left) == len(right) and sum(x != y for x, y in zip(left, right)) <= 1


def _confirmed_quantity(readings: list[_Row]) -> float | None:
    quantities = Counter(r.quantity for r in readings if r.quantity and r.quantity < 2500)
    prices = Counter(r.price for r in readings if r.price and r.price < 5000)
    totals = Counter(r.gross for r in readings if r.gross and r.gross < 5_000_000)
    if not quantities:
        return None

    def arithmetic_votes(value: float) -> int:
        # az egységár fillérre, az összeg forintra kerekített
        tolerance = 0.5 + 0.005 * value + 1e-6
        return max((2 * (pc + tc) for p, pc in prices.items() for g, tc in totals.items()
                    if abs(p * value - g) <= tolerance), default=0)

    # Az összeg/egységár hányados csak egy kiolvasott mennyiség egyjegyű OCR-hibáját javíthatja;
    # egy félreolvasott összegből így nem lesz új, a lapon nem szereplő mennyiség.
    possible = set(quantities)
    for p in prices:
        for g in totals:
            derived = round(g / p, 2)
            if 0 < derived < 2500 and any(_one_digit_off(derived, q) for q in quantities):
                possible.add(derived)

    def rank(value: float) -> tuple[int, int]:
        return 3 * quantities[value] + arithmetic_votes(value), quantities[value]

    top = sorted(possible, key=rank, reverse=True)
    if rank(top[0])[0] < 6 or (len(top) > 1 and rank(top[0]) == rank(top[1])):
        return None
    return top[0]


def fuel_scan_rows(path: Path) -> list[tuple[str, float]]:
    """(termékfajta, liter) párok egy szkennelt kivonatoldalról; ValueError, ha bármely sor bizonytalan."""
    with Image.open(path) as opened:
        if opened.width * opened.height > 25_000_000:
            raise ValueError("a kép túl nagy az OCR-feldolgozáshoz")
        image = ImageOps.autocontrast(ImageOps.exif_transpose(opened).convert("L"))
    image.thumbnail((1200, 1200), Image.Resampling.LANCZOS)
    corrected = _deskew(image)
    width, height = corrected.size
    table = corrected.crop((int(width * 0.46), int(height * 0.07), int(width * 0.94), int(height * 0.925)))
    table = table.resize((table.width * 3, table.height * 3), Image.Resampling.LANCZOS)

    readings = []
    for variant, threshold in enumerate((125, 138, 150)):
        binary = table.point([0 if level <= threshold else 255 for level in range(256)])
        readings.extend((row, variant) for row in _observations(_tesseract_tsv(binary), table.width))

    groups: list[list[tuple[_Row, int]]] = []
    for row, variant in sorted(readings, key=lambda r: r[0].center):
        if groups and row.center - groups[-1][-1][0].center < table.width * 0.012 and all(variant != v for _, v in groups[-1]):
            groups[-1].append((row, variant))
        else:
            groups.append([(row, variant)])

    rows, unclear = [], 0
    for group in groups:
        observations = [row for row, _ in group]
        if len(observations) < 2:
            unclear += int(any(r.product and r.quantity is not None for r in observations))
            continue
        labels = Counter(r.product for r in observations if r.product)
        if not labels:
            unclear += 1
            continue
        product = labels.most_common(1)[0][0]
        quantity = 0.0 if product == "nem_uzemanyag" else _confirmed_quantity(observations)
        if quantity is None:
            unclear += 1
            continue
        rows.append((product, quantity))
    if len(rows) < 3 or unclear:
        raise ValueError(f"{len(rows)} olvasható és {unclear} bizonytalan sor")
    return rows
