from __future__ import annotations

import io
import os
import re
import shutil
import subprocess
import unicodedata
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import date, timedelta
from difflib import get_close_matches
from pathlib import Path
from statistics import median

import numpy as np
from openpyxl import load_workbook
from PIL import Image, ImageOps
from pypdf import PdfReader


NUMBER = r"[-−]?(?:\d{1,3}(?:[ \u00a0\u202f]\d{3})+|\d+)(?:[,.]\d+)?"
DATE = r"\d{4}[./-]\d{2}[./-]\d{2}\.?"
PERIOD = re.compile(rf"({DATE})[ \t]*[–—−-][ \t]*({DATE})")
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".tif", ".tiff"}
UTILITY_FIELDS = {"electricity": "E01", "gas": "E03", "heat": "E04", "water": "V01", "pb": "E07"}
FUEL_LABELS = {"gazolaj": "gazolaj", "benzin": "benzin", "lpg": "lpg_l", "autogaz": "lpg_l"}
NON_FUEL = ("adblue", "ablakmoso", "automosas", "automoso", "bolti", "parkolas")
SCOPE1_FIELDS = ("E03", "E05", "E06", "E07")
SCOPE2_FIELDS = ("E01", "E04")
ENERGY_FIELDS = tuple(f"E{index:02}" for index in range(1, 8))
SOURCE_FACTORS = "emisszios_tenyezok_verseny_konvencio.json"


@dataclass(frozen=True)
class Bill:
    path: str
    kind: str
    start: date
    end: date
    quantity: float
    number: str
    meter: str
    opening: float | None = None
    closing: float | None = None
    corrects: str | None = None
    renewable: bool = False
    flags: tuple[str, ...] = ()


def normalized(value: object) -> str:
    plain = unicodedata.normalize("NFKD", str(value).casefold())
    return "".join(char for char in plain if not unicodedata.combining(char))


def number(value: str) -> float:
    return float(re.sub(r"\s+", "", value).replace(",", ".").replace("−", "-"))


def as_date(value: str) -> date:
    parts = re.split(r"[./-]", value.strip().rstrip("."))
    return date(*(int(part) for part in parts))


def labeled(text: str, *labels: str) -> str:
    for label in labels:
        match = re.search(rf"^\s*{re.escape(label)}[ \t]*:?[ \t]*(?:\n[ \t]*)?([^\n]+)", text, re.M | re.I)
        if match:
            return match.group(1).strip()
    return ""


def measure(value: str, unit: str) -> float | None:
    match = re.search(rf"({NUMBER})[ \t]*{unit}(?![\w/])", value, re.I)
    return number(match.group(1)) if match else None


def utility_kind(path: str, text: str) -> str | None:
    name = normalized(path)
    header = normalized(text[:1800])
    if any(item in name for item in ("pb_gaz", "pb-gaz", "palack")) or "palackcsere" in header:
        return "pb"
    if "tavho" in name or "tavho" in header:
        return "heat"
    if "foldgaz" in name or "foldgaz" in header:
        return "gas"
    if "villamos" in name or "villamosenergia-szamla" in header:
        return "electricity"
    if "/viz/" in name or "viz_csatorna" in name or "vizfogyasztas" in header:
        return "water"
    return None


def utility_bill(path: str, text: str, kind: str, conversions: dict) -> Bill:
    flags = []
    period = PERIOD.search(labeled(text, "Elszámolási időszak", "Teljesítési időszak", "Szolgáltatási időszak"))
    if not period:
        period = PERIOD.search(text)
    if not period:
        raise ValueError("Az elszámolási időszak nem olvasható.")
    start, end = (as_date(item) for item in period.groups())
    if end < start:
        raise ValueError("Az elszámolási időszak sorrendje hibás.")

    original_number = labeled(text, "Helyesbített számla", "Helyesbített számla sorszáma")
    if original_number:
        flags.append("HELYESBITO_SZAMLA")

    unit = {"water": r"m[³3]", "electricity": "kWh"}.get(kind, r"m[³3]")
    opening = measure(labeled(text, "Nyitó mérőállás"), unit)
    closing = measure(labeled(text, "Záró mérőállás"), unit)

    if kind == "electricity":
        balance = labeled(text, "Helyes mennyiség") if original_number else ""
        balance = balance or labeled(text, "Elszámolt fogyasztás", "Elszámolt energiamennyiség", "Vételezett villamos energia")
        quantity = measure(balance, "kWh")
    elif kind == "gas":
        balance = labeled(text, "Helyes mennyiség") if original_number else ""
        balance = balance or labeled(text, "Elszámolt energia", "Elszámolt hőmennyiség", "Elszámolt energiamennyiség")
        quantity = measure(balance, "kWh")
        if quantity is None:
            megajoules = measure(balance, "MJ")
            if megajoules is not None:
                quantity = megajoules / conversions["MJ_per_kWh"]
                flags.append("MERTEKEGYSEG_MJ")
            else:
                volume = measure(balance or labeled(text, "Elfogyasztott gázmennyiség", "Gázfogyasztás"), r"m[³3]")
                heat_value = measure(labeled(text, "Elszámolási hőérték", "Fűtőérték", "Hőérték"), r"MJ\s*/\s*m[³3]")
                if volume is not None and heat_value is not None:
                    quantity = volume * heat_value / conversions["MJ_per_kWh"]
    elif kind == "heat":
        balance = labeled(text, "Helyes mennyiség") if original_number else ""
        balance = balance or labeled(text, "Elszámolt hőmennyiség", "Elszámolt energia", "Elszámolt hőenergia", "Hőfelhasználás")
        gigajoules = measure(balance, "GJ")
        quantity = measure(balance, "kWh")
        if gigajoules is not None and quantity is None:
            quantity = gigajoules * conversions["kWh_per_GJ"]
            flags.append("MERTEKEGYSEG_GJ")
    elif kind == "water":
        balance = labeled(text, "Helyes mennyiség") if original_number else ""
        quantity = measure(balance or labeled(text, "Vízfogyasztás", "Elszámolt vízfogyasztás", "Elszámolt fogyasztás"), r"m[³3]")
    else:
        cylinders = re.findall(rf"(?im)^[^\n]*(?:palack|töltetcsere)[^\n]*\n[ \t]*({NUMBER})[ \t]*db\b", text)
        quantity = sum(map(number, cylinders)) * conversions["kg_per_PB_palack_11_5"] if cylinders else None
        if cylinders:
            flags.append("MERTEKEGYSEG_DARAB_KG")

    if quantity is None or quantity < 0:
        raise ValueError("A számlán elszámolt mennyiség nem olvasható.")
    meter = labeled(text, "POD azonosító", "Mérő gyári száma", "Felhasználási hely")
    renewable = bool(re.search(r"származási garancia.{0,50}(?:igazolt|megújuló|zöld)|(?:100\s*%\s*megújuló|zöldáram.{0,35}származási garancia)", text, re.I | re.S))

    return Bill(
        path, kind, start, end, quantity, labeled(text, "Számla sorszáma", "Számlaszám"),
        meter, opening, closing, original_number or None, renewable, tuple(flags),
    )


def apply_corrections(bills: list[Bill], warnings: list[str]) -> list[Bill]:
    originals = [bill for bill in bills if not bill.corrects]
    by_number = {bill.number: bill for bill in originals if bill.number}
    corrected: dict[tuple[str, date, date], Bill] = {}
    for bill in bills:
        if not bill.corrects:
            continue
        original = by_number.get(bill.corrects)
        if not original:
            candidates = [
                candidate for candidate in originals
                if candidate.kind == bill.kind and candidate.start == bill.start and candidate.end == bill.end
                and (not bill.meter or not candidate.meter or candidate.meter == bill.meter)
            ]
            if len(candidates) == 1:
                original = candidates[0]
        if original:
            originals.remove(original)
            by_number.pop(original.number, None)
            bill = replace(bill, meter=original.meter, renewable=original.renewable or bill.renewable)
        else:
            warnings.append(f"{bill.path} – A helyesbítés eredeti számlája nem azonosítható.")
        key = (bill.meter, bill.start, bill.end)
        if key in corrected:
            warnings.append(f"{bill.path} – Több helyesbítés tartozik ugyanahhoz az időszakhoz. Ellenőrzés szükséges.")
        corrected[key] = bill
    return originals + list(corrected.values())


def active_quantity(bill: Bill, year: int) -> float:
    start = max(bill.start, date(year, 1, 1))
    end = min(bill.end, date(year, 12, 31))
    covered = max(0, (end - start).days + 1)
    return bill.quantity * covered / ((bill.end - bill.start).days + 1)


def sum_utilities(bills: list[Bill], year: int, flags: set[str], warnings: list[str]):
    quantities: defaultdict[str, float] = defaultdict(float)
    sources: defaultdict[str, list[str]] = defaultdict(list)
    by_meter: defaultdict[tuple[str, str], list[Bill]] = defaultdict(list)
    renewable = 0.0
    for bill in apply_corrections(bills, warnings):
        if bill.end.year < year or bill.start.year > year:
            continue
        flags.update(bill.flags)
        if bill.start.year != year or bill.end.year != year:
            flags.add("IDOSZAK_ATNYULIK")
        apportioned = active_quantity(bill, year)
        quantities[bill.kind] += apportioned
        sources[bill.kind].append(bill.path)
        if bill.kind == "electricity" and bill.renewable:
            renewable += apportioned
            sources["renewable"].append(bill.path)
        if bill.kind != "pb":
            by_meter[bill.kind, bill.meter].append(bill)

    for (kind, _), group in by_meter.items():
        group.sort(key=lambda bill: bill.start)
        typical = median(bill.quantity / ((bill.end - bill.start).days + 1) for bill in group)
        for bill in group:
            adjusted = bill.quantity / ((bill.end - bill.start).days + 1)
            if kind in {"electricity", "heat", "water"} and len(group) >= 4 and typical > 0 and adjusted > typical * 3:
                flags.add("KIUGRO_ERTEK")
                warnings.append(f"{bill.path} – A napi elszámolt mennyiség meghaladja a tipikus érték háromszorosát.")
        for previous, following in zip(group, group[1:]):
            if following.start <= previous.end + timedelta(days=1):
                continue
            flags.add("HIANYZO_SZAMLA")
            start = previous.end + timedelta(days=1)
            end = following.start - timedelta(days=1)
            if (kind in {"electricity", "water"} and previous.closing is not None
                    and following.opening is not None and following.opening >= previous.closing):
                gap = replace(previous, start=start, end=end, quantity=following.opening - previous.closing)
                recovered = active_quantity(gap, year)
                quantities[kind] += recovered
                if kind == "electricity" and previous.renewable and following.renewable:
                    renewable += recovered
                sources[kind].append(f"{start.isoformat()}–{end.isoformat()} pótlása: {following.path} nyitóállása mínusz {previous.path} záróállása")
            else:
                warnings.append(f"{start.isoformat()}–{end.isoformat()} – Hiányzó számla, a mennyiség kézi ellenőrzést igényel.")

    return quantities, sources, renewable


def excel_rows(content: bytes):
    workbook = load_workbook(io.BytesIO(content), data_only=True, read_only=True)
    try:
        for sheet in workbook:
            yield from sheet.iter_rows(values_only=True)
    finally:
        workbook.close()


def solar_use(content: bytes) -> tuple[float, bool]:
    total = 0.0
    rates = []
    index = None
    for row in excel_rows(content):
        header = [normalized(value) for value in row]
        if any("helyben felhasznalt" in value for value in header):
            index = next(i for i, value in enumerate(header) if "helyben felhasznalt" in value)
            production = next((i for i, value in enumerate(header) if "megtermelt" in value), None)
            continue
        if index is None or len(row) <= index or not isinstance(row[index], (int, float)):
            continue
        total += row[index]
        if production is not None and isinstance(row[production], (int, float)) and row[production] > 0:
            rates.append(row[index] / row[production])
    if index is None:
        raise ValueError("A helyben felhasznált energia oszlopa hiányzik.")
    outlier = len(rates) >= 4 and median(rates) - min(rates) > 0.25
    return total, outlier


def fleet_plates(content: bytes) -> set[str]:
    plates = set()
    index = None
    for row in excel_rows(content):
        header = [normalized(value) for value in row]
        if any(value.startswith("rendszam") for value in header):
            index = next(i for i, value in enumerate(header) if value.startswith("rendszam"))
            continue
        if index is not None and len(row) > index and re.fullmatch(r"[A-Z0-9]{2,9}[- ]?[A-Z0-9]{2,8}", str(row[index])):
            plates.add(str(row[index]).replace(" ", "").upper())
    return plates


def fuel_product(value: str) -> str | None:
    label = normalized(value).strip()
    if any(non_fuel in label for non_fuel in NON_FUEL):
        return "other"
    return next((kind for name, kind in FUEL_LABELS.items() if label.startswith(name)), None)


def fuel_pdf_rows(text: str) -> list[tuple[int, str, str, float]]:
    lines = [line.strip() for line in text.splitlines()]
    result = []
    for idx, line in enumerate(lines):
        if not re.fullmatch(DATE, line) or idx + 4 >= len(lines):
            continue
        plate, product, amount = lines[idx + 2:idx + 5]
        kind = fuel_product(product)
        amount = 0.0 if kind == "other" else measure(amount, r"(?:liter|l)")
        if kind and amount is not None:
            result.append((as_date(line).year, plate, kind, amount))
    return result


def tesseract_cmd() -> str:
    configured = os.environ.get("TESSERACT_CMD")
    command = configured or shutil.which("tesseract")
    if command:
        return command
    standard_windows = Path("C:/Program Files/Tesseract-OCR/tesseract.exe")
    if standard_windows.is_file():
        return str(standard_windows)
    raise ValueError("A helyi Tesseract OCR nem érhető el.")


def ocr_image(image: Image.Image, *, psm: int = 6, language: str = "hun+eng", extra: tuple[str, ...] = ()) -> str:
    stream = io.BytesIO()
    image.save(stream, format="PNG")
    command = [tesseract_cmd(), "stdin", "stdout", "-l", language, "--psm", str(psm), *extra]
    completed = subprocess.run(command, input=stream.getvalue(), capture_output=True, timeout=60, check=False,
                               env={**os.environ, "OMP_THREAD_LIMIT": os.environ.get("OMP_THREAD_LIMIT", "1")})
    if completed.returncode:
        raise ValueError("A helyi OCR nem tudta beolvasni a fájlt.")
    return completed.stdout.decode("utf-8", errors="replace")


def scan_image(content: bytes) -> Image.Image:
    with Image.open(io.BytesIO(content)) as opened:
        if opened.width * opened.height > 25_000_000:
            raise ValueError("A kép túl nagy az OCR-feldolgozáshoz.")
        return ImageOps.autocontrast(ImageOps.exif_transpose(opened).convert("L"))


def deskew_table(image: Image.Image) -> Image.Image:
    width, height = image.size
    pixels = np.asarray(image)
    xs = np.arange(int(width * 0.11), int(width * 0.88), 4)
    ys = np.arange(int(height * 0.25), int(height * 0.58), 2)
    positions = xs - width / 2

    def score(angle):
        offset = np.rint(positions * np.tan(np.deg2rad(angle))).astype(int)
        samples = pixels[ys[:, None] + offset[None, :], xs]
        return np.sum(np.mean(samples < 180, axis=1) ** 5)

    angle = max(np.arange(-3, 3.01, 0.15), key=score)
    return image.rotate(float(angle), Image.Resampling.BICUBIC, fillcolor=255)


def ocr_decimal(words: list[str], *, quantity: bool = False) -> float | None:
    raw = "".join(words).casefold().translate(str.maketrans("os$", "055"))
    explicit = re.search(r"(\d{1,4})[,.](\d{2})", raw)
    if explicit:
        return int(explicit[1]) + int(explicit[2]) / 100
    digits = re.sub(r"\D", "", raw)
    if quantity and len(digits) >= 5 and digits.endswith("1"):
        digits = digits[:-1]
    return int(digits) / 100 if 3 <= len(digits) <= 6 else None


def scanned_product(parts: list[str]) -> str | None:
    simple = re.sub(r"[^a-z]", "", normalized("".join(parts)))
    direct = fuel_product(simple)
    if direct:
        return direct
    labels = {"gazolaj": "gazolaj", "benzin": "benzin", "adblue": "other", "ablakmoso": "other"}
    closest = get_close_matches(simple, labels, n=1, cutoff=0.56)
    return labels[closest[0]] if closest else None


@dataclass(frozen=True)
class ScannedRow:
    center: float
    product: str | None
    quantity: float | None
    price: float | None
    gross: int | None


def scan_observations(tsv: str, width: int) -> list[ScannedRow]:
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
            # These cutoffs lie in the whitespace between the statement's four right-hand columns.
            column = next((index for index, edge in enumerate((0.37, 0.55, 0.735)) if x < edge), 3)
            columns[column].append(word)
        label, quantity, unit_price, total = columns
        product = scanned_product(label)
        liters = ocr_decimal(quantity, quantity=True)
        price = ocr_decimal(unit_price)
        gross = re.sub(r"\D", "", "".join(total).casefold().translate(str.maketrans("os$", "055")))
        if product is None and (liters is None or price is None or not gross):
            continue
        result.append(ScannedRow(median(y for _, y, _ in row), product, liters, price, int(gross) if gross else None))
    return result


def confirmed_quantity(readings: list[ScannedRow]) -> float | None:
    quantities = Counter(row.quantity for row in readings if row.quantity and row.quantity < 2500)
    prices = Counter(row.price for row in readings if row.price and row.price < 5000)
    totals = Counter(row.gross for row in readings if row.gross and row.gross < 5_000_000)
    if not quantities:
        return None

    # The source rounds displayed unit prices to cents and totals to whole forints.
    def arithmetic_votes(value):
        difference = 0.5 + 0.005 * value + 1e-6
        return max((
            2 * (price_count + total_count)
            for price, price_count in prices.items()
            for gross, total_count in totals.items()
            if abs(price * value - gross) <= difference
        ), default=0)

    possible = set(quantities)
    for price in prices:
        for gross in totals:
            if 0 < gross / price < 2500:
                possible.add(round(gross / price, 2))

    def rank(value):
        return 3 * quantities[value] + arithmetic_votes(value), quantities[value]

    top = sorted(possible, key=rank, reverse=True)
    if rank(top[0])[0] < 6 or (len(top) > 1 and rank(top[0]) == rank(top[1])):
        return None
    return top[0]


def reviewed_scan_rows(
    readings: list[tuple[ScannedRow, int]], width: int, year: int,
) -> tuple[list[tuple[int, str, str, float]], int]:
    groups = []
    for row, variant in sorted(readings, key=lambda reading: reading[0].center):
        if groups and row.center - groups[-1][-1][0].center < width * 0.012 and all(variant != v for _, v in groups[-1]):
            groups[-1].append((row, variant))
        else:
            groups.append([(row, variant)])

    rows = []
    unclear = 0
    for group in groups:
        observations = [row for row, _ in group]
        if len(observations) < 2:
            unclear += int(any(row.product and row.quantity is not None for row in observations))
            continue
        labels = Counter(row.product for row in observations if row.product)
        if not labels:
            unclear += 1
            continue
        product, _ = labels.most_common(1)[0]
        quantity = 0.0 if product == "other" else confirmed_quantity(observations)
        if quantity is None:
            unclear += 1
            continue
        rows.append((year, "", product, quantity))
    return rows, unclear


def fuel_scan_rows(image: Image.Image, year: int) -> list[tuple[int, str, str, float]]:
    image.thumbnail((1200, 1200), Image.Resampling.LANCZOS)
    corrected = deskew_table(image)
    width, height = corrected.size
    # The card statement has four columns to the right of the registration column.
    table = corrected.crop((int(width * 0.46), int(height * 0.07), int(width * 0.94), int(height * 0.925)))
    table = table.resize((table.width * 3, table.height * 3), Image.Resampling.LANCZOS)

    def read_variant(threshold):
        binary = table.point([0 if level <= threshold else 255 for level in range(256)])
        words = ocr_image(binary, extra=("tsv",))
        return scan_observations(words, table.width)

    with ThreadPoolExecutor(max_workers=3) as executor:
        readings = [
            (row, variant)
            for variant, output in enumerate(executor.map(read_variant, (125, 138, 150)))
            for row in output
        ]
    rows, unclear = reviewed_scan_rows(readings, table.width, year)
    for variant, threshold in enumerate((157, 131, 117, 144), 3):
        if len(rows) >= 3 and not unclear:
            return rows
        readings.extend((row, variant) for row in read_variant(threshold))
        rows, unclear = reviewed_scan_rows(readings, table.width, year)
    if len(rows) >= 3 and not unclear:
        return rows
    raise ValueError(f"A szkennelt kivonat tételei ellenőrzésre szorulnak ({len(rows)} olvasható sor, {unclear} bizonytalan).")

def compute_invoice_metrics(files: dict[str, bytes], company: dict, factors: dict) -> dict:
    year = int(company.get("targyev", 2025))
    conversions = factors["atvaltasok"]
    factor = factors["tenyezok"]
    flags: set[str] = set()
    warnings: list[str] = []
    bills: list[Bill] = []
    fuel: defaultdict[str, float] = defaultdict(float)
    fuel_sources: defaultdict[str, list[str]] = defaultdict(list)
    plates: set[str] = set()
    plate_sources: dict[str, str] = {}
    unavailable: set[str] = set()
    seen_invoices: set[str] = set()
    solar = 0.0
    solar_sources = []
    for filename, content in sorted(files.items()):
        name = normalized(filename)
        suffix = Path(filename).suffix.lower()
        if suffix == ".xlsx" and "flotta" in name:
            try:
                plates.update(fleet_plates(content))
            except Exception:
                warnings.append(f"{filename} – A flottanyilvántartás olvasása sikertelen.")
        if suffix == ".xlsx" and ("napelem" in name or "napelemes" in name):
            try:
                generated, outlier = solar_use(content)
                solar += generated
                solar_sources.append(filename)
                if outlier:
                    flags.add("KIUGRO_ERTEK")
                    warnings.append(f"{filename} – Egy havi helyben felhasznált részarány a többi hónaphoz képest alacsony.")
            except Exception:
                unavailable.add("E02")
                warnings.append(f"{filename} – A helyben felhasznált napelemes energia nem olvasható.")
        if suffix != ".pdf" and suffix not in IMAGE_SUFFIXES:
            continue
        text = ""
        kind = utility_kind(filename, text)
        card = not kind and ("uzemanyag" in name or "kivonat" in name)
        try:
            if suffix == ".pdf":
                document = PdfReader(io.BytesIO(content))
                text_parts = []
                scan_pages = []
                for page in document.pages:
                    page_text = page.extract_text() or ""
                    if len(page_text.strip()) >= 50:
                        text_parts.append(page_text)
                    else:
                        flags.add("SZKENNELT_DOKUMENTUM")
                        scans = [element.image for element in page.images]
                        if not scans:
                            raise ValueError("A kép-PDF oldalát külön képként töltse fel az OCR-feldolgozáshoz.")
                        full_page = max(scans, key=lambda scan: scan.width * scan.height)
                        if full_page.width * full_page.height > 25_000_000:
                            raise ValueError("A kép-PDF oldala túl nagy az OCR-feldolgozáshoz.")
                        scan_pages.append(ImageOps.autocontrast(ImageOps.exif_transpose(full_page).convert("L")))
                text = "\n".join(text_parts)
                if scan_pages and not card:
                    text = "\n".join([text, *(ocr_image(scan) for scan in scan_pages)])
                kind = kind or utility_kind(filename, text)
                card = not kind and (card or "uzemanyagkartya" in normalized(text[:1500]))
                rows = fuel_pdf_rows(text) if card else []
                dated_file = re.search(r"(20\d{2})[-_.]\d{2}", name)
                scan_year = int(dated_file[1]) if dated_file else year
                if card:
                    for scan in scan_pages:
                        rows.extend(fuel_scan_rows(scan, scan_year))
            else:
                flags.add("SZKENNELT_DOKUMENTUM")
                image = scan_image(content)
                dated_file = re.search(r"(20\d{2})[-_.]\d{2}", name)
                scan_year = int(dated_file[1]) if dated_file else year
                if card:
                    rows = fuel_scan_rows(image, scan_year)
                else:
                    text = ocr_image(image)
                    kind = kind or utility_kind(filename, text)
                    card = not kind and "uzemanyagkartya" in normalized(text[:1500])
                    rows = fuel_scan_rows(image, scan_year) if card else []

            if kind:
                bill = utility_bill(filename, text, kind, conversions)
                if not bill.number or bill.number not in seen_invoices:
                    bills.append(bill)
                    if bill.number:
                        seen_invoices.add(bill.number)
            elif card:
                if not rows:
                    raise ValueError("Az üzemanyag-tranzakciók táblázata nem olvasható.")
                if suffix == ".pdf":
                    expected = labeled(text, "Tranzakciók száma")
                    if expected.isdigit() and int(expected) != len(rows):
                        raise ValueError(f"{expected} tranzakcióból {len(rows)} olvasható.")
                for row_year, plate, product, quantity in rows:
                    if row_year != year:
                        continue
                    if product == "other":
                        flags.add("NEM_UZEMANYAG_TETEL")
                    else:
                        fuel[product] += quantity
                        if filename not in fuel_sources[product]:
                            fuel_sources[product].append(filename)
                        if plate:
                            plate_sources[plate] = filename
        except Exception as error:
            warnings.append(f"{filename} – {error if isinstance(error, ValueError) else 'A dokumentum nem volt olvasható.'}")
            if kind:
                unavailable.add(UTILITY_FIELDS[kind])
            elif card:
                unavailable.update(("E05", "E06", "E07"))

    if plates and (changed := set(plate_sources) - plates):
        flags.add("FLOTTA_VALTOZAS")
        warnings.append(f"Az üzemanyagkivonatban {len(changed)} olyan jármű van, amely az év végi flottalistában nem szerepel.")

    utilities, utility_sources, renewable_grid = sum_utilities(bills, year, flags, warnings)
    quantities = {
        "villamos_halozat": utilities["electricity"],
        "napelem_sajat": solar,
        "foldgaz": utilities["gas"],
        "tavho": utilities["heat"],
        "gazolaj": fuel["gazolaj"],
        "benzin": fuel["benzin"],
        "lpg_l": fuel["lpg_l"],
        "lpg_kg": utilities["pb"],
    }

    def to_mwh(name):
        return quantities[name] * factor[name]["kwh"] / 1000

    def tonnes(names):
        return sum(quantities[name] * factor[name]["kgco2e"] for name in names) / 1000

    energy = [to_mwh(name) for name in quantities]
    total = sum(energy)
    renewable = (solar + renewable_grid) / 1000
    scope1 = tonnes(("foldgaz", "gazolaj", "benzin", "lpg_l", "lpg_kg"))
    scope2 = tonnes(("villamos_halozat", "tavho"))
    values = dict(zip(ENERGY_FIELDS, energy[:6] + [sum(energy[6:])]))
    values.update(
        E08=total, E09=renewable, E10=total - renewable, E11=100 * renewable / total if total else 0.0,
        G01=scope1, G02=scope2, G03=scope1 + scope2,
        V01=round(utilities["water"]),
    )
    revenue = company.get("netto_arbevetel_mft")
    if isinstance(revenue, (int, float)) and revenue > 0:
        values["G04"] = (scope1 + scope2) / revenue
    else:
        warnings.append("A kibocsátási intenzitáshoz pozitív nettó árbevétel szükséges.")

    def source(paths, formula):
        return f"{'; '.join(paths) if paths else 'A feltöltött csomagban ilyen forrás nem található'}. Számítás: {formula}."

    sources = {
        "E01": source(utility_sources["electricity"], "az elszámolt hálózati kWh összege / 1000"),
        "E02": source(solar_sources, "a helyben felhasznált napelemes kWh összege / 1000"),
        "E03": source(utility_sources["gas"], "az elszámolt kWh összege / 1000; MJ esetén előbb osztás 3,6-tal"),
        "E04": source(utility_sources["heat"], "elszámolt kWh / 1000; GJ esetén előbb szorzás 277,78-cal"),
        "E05": source(fuel_sources["gazolaj"], f"gázolajliter × {factor['gazolaj']['kwh']} kWh/l / 1000"),
        "E06": source(fuel_sources["benzin"], f"benzinliter × {factor['benzin']['kwh']} kWh/l / 1000"),
        "E07": source(utility_sources["pb"] + fuel_sources["lpg_l"], "LPG-liter × 6,9 kWh/l + PB-kilogramm × 12,8 kWh/kg, majd / 1000"),
        "E08": source(list(ENERGY_FIELDS), "E01–E07 összege"),
        "E09": source(["E02", *utility_sources["renewable"]], "helyben használt napelem + a garanciával igazolt hálózati energia"),
        "E10": source(["E08", "E09"], "teljes energia − megújuló energia"),
        "E11": source(["E08", "E09"], "100 × megújuló energia / teljes energia"),
        "G01": source([*SCOPE1_FIELDS, SOURCE_FACTORS], "földgáz, gázolaj, benzin és LPG/PB mennyiség × forrásonkénti kgCO₂e-tényező, majd / 1000"),
        "G02": source([*SCOPE2_FIELDS, SOURCE_FACTORS], "hálózati villamos energia és távhő kWh × helyalapú kgCO₂e-tényező, majd / 1000"),
        "G03": source(["G01", "G02"], "Scope 1 + Scope 2"),
        "G04": source(["G03", "00_cegadatok.json"], "G03 / nettó árbevétel (millió Ft)"),
        "V01": source(utility_sources["water"], "a vízfogyasztás összege m³-ben"),
    }
    if unavailable.intersection(ENERGY_FIELDS):
        unavailable.update(("E08", "E10", "E11"))
    if unavailable.intersection(("E01", "E02")):
        unavailable.add("E09")
    if unavailable.intersection(SCOPE1_FIELDS):
        unavailable.update(("G01", "G03", "G04"))
    if unavailable.intersection(SCOPE2_FIELDS):
        unavailable.update(("G02", "G03", "G04"))
    return {
        "ertekek": {key: value for key, value in values.items() if key not in unavailable},
        "forrasok": {key: value for key, value in sources.items() if key in values and key not in unavailable},
        "anomaliak": sorted(flags),
        "figyelmeztetesek": warnings,
    }

