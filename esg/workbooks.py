"""ESG calculations from company metadata and structured Excel records."""

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from io import BytesIO
from pathlib import PurePosixPath
import unicodedata
from zipfile import BadZipFile

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException


HEADERS = {
    "hulladék": (
        "Átadás dátuma", "Hulladékkód (HAK)", "Mennyiség", "Mértékegység", "Kezelési kód",
    ),
    "létszám": (
        "Törzsszám", "Nem", "Belépés dátuma", "Kilépés dátuma", "Munkaszerződés",
        "Heti munkaóra", "Havi bruttó alapbér (Ft)", "Képzési órák 2025",
        "Kollektív szerződés hatálya alá tartozik",
    ),
    "ledolgozott órák": ("Hónap", "Ledolgozott órák összesen (munkaidő-nyilvántartás)"),
    "munkabalesetek": ("Dátum", "Munkaképtelenség (nap)", "Halálos"),
}
MONTHS = (
    "január", "február", "március", "április", "május", "június",
    "július", "augusztus", "szeptember", "október", "november", "december",
)
RECYCLING_CODES = {f"R{number}" for number in range(2, 12)}


def _label(value):
    decomposed = unicodedata.normalize("NFKD", str(value or "").casefold())
    return " ".join(
        "".join(character for character in decomposed if not unicodedata.combining(character)).split()
    )


def _read_tables(files, warnings):
    tables = {}
    ambiguous = set()
    for path, content in sorted(files.items()):
        if PurePosixPath(path).suffix.lower() != ".xlsx":
            continue
        try:
            workbook = load_workbook(BytesIO(content), read_only=True, data_only=True, keep_links=False)
            try:
                for sheet in workbook:
                    rows = sheet.iter_rows(values_only=True)
                    for index, row in enumerate(rows, start=1):
                        if index > 20:
                            break
                        columns = {_label(value): column for column, value in enumerate(row) if value}
                        matches = [
                            (name, [_label(header) for header in headers])
                            for name, headers in HEADERS.items()
                            if all(_label(header) in columns for header in headers)
                        ]
                        if not matches:
                            continue
                        name, required_columns = matches[0]
                        if name in ambiguous or name in tables:
                            ambiguous.add(name)
                            tables.pop(name, None)
                            break
                        source = f"{path} / {sheet.title}"
                        records = []
                        for number, data in enumerate(rows, start=index + 1):
                            values = tuple(data[columns[header]] for header in required_columns)
                            if not any(value is not None for value in values):
                                continue
                            first = _label(values[0])
                            if first.startswith("fiktiv") or first in {"osszesen", "mindosszesen"}:
                                continue
                            records.append((number, values))
                        tables[name] = (source, records)
                        break
            finally:
                workbook.close()
        except (BadZipFile, InvalidFileException, KeyError, OSError, ValueError, IndexError):
            warnings.append(f"{path} – az Excel-fájlt nem sikerült beolvasni.")
    for name in HEADERS:
        if name in ambiguous:
            warnings.append(f"Több {name} táblázat található. Adj meg egy forrást ehhez a mutatóhoz.")
        elif name not in tables:
            warnings.append(f"Hiányzik a(z) {name} táblázat vagy a várt oszlopfejléc.")
    return tables


def _number(value):
    if isinstance(value, bool):
        raise ValueError("Szám helyett igen/nem érték szerepel.")
    try:
        cleaned = "".join(str(value).split()).replace(",", ".")
        number = Decimal(cleaned)
    except InvalidOperation as error:
        raise ValueError("Érvénytelen vagy hiányzó szám.") from error
    if not number.is_finite() or number < 0:
        raise ValueError("A számnak végesnek és nemnegatívnak kell lennie.")
    return number


def _integer(value):
    number = _number(value)
    if number != number.to_integral_value():
        raise ValueError("Egész szám szükséges.")
    return int(number)


def _day(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    cleaned = str(value).strip().rstrip(".").replace(".", "-").replace(" ", "")
    return date.fromisoformat(cleaned)


def _yes_no(value):
    label = _label(value)
    if label in {"igen", "true", "1"}:
        return True
    if label in {"nem", "false", "0"}:
        return False
    raise ValueError("Igen vagy nem érték szükséges.")


def _collect(result, values, source):
    for key, (value, formula) in values.items():
        result["ertekek"][key] = float(value) if isinstance(value, Decimal) else value
        result["forrasok"][key] = f"{source} – {formula}"


def _areas(company, result):
    locations = company.get("telephelyek")
    if not isinstance(locations, list) or not locations:
        result["figyelmeztetesek"].append("A telephelyi adatok nem szerepelnek a cégadatokban.")
        return
    for code, key in (("T01", "osszterulet_m2"), ("T02", "burkolt_beepitett_terulet_m2")):
        try:
            total = sum(_integer(location[key]) for location in locations)
        except (KeyError, TypeError, ValueError):
            result["figyelmeztetesek"].append(f"00_cegadatok.json – hiányos vagy hibás mező: {key}.")
            continue
        _collect(result, {code: (total, f"telephelyek {key} mezőinek összege")}, "00_cegadatok.json")


def _waste(table, year, result):
    source, records = table
    total = dangerous = recycling = energy = disposal = Decimal(0)
    for row, (occurred, hazard_code, quantity, unit, treatment) in records:
        try:
            if _day(occurred).year != year:
                continue
            if not hazard_code:
                raise ValueError("Hiányzik a hulladékkód.")
            tonnes = _number(quantity)
            unit = _label(unit)
            if unit == "kg":
                tonnes /= 1000
            elif unit in {"t", "tonna"}:
                result["anomaliak"].append("MERTEKEGYSEG_TONNA")
            else:
                raise ValueError("Ismeretlen hulladékmértékegység.")
            code = str(treatment or "").strip().upper()
            if code not in RECYCLING_CODES and code != "R1" and not (
                code.startswith("D") and code[1:].isdigit()
            ):
                raise ValueError("Ismeretlen kezelési kód.")
            total += tonnes
            if "*" in str(hazard_code):
                dangerous += tonnes
            if code in RECYCLING_CODES:
                recycling += tonnes
            elif code == "R1":
                energy += tonnes
            else:
                disposal += tonnes
        except ValueError as error:
            result["figyelmeztetesek"].append(f"{source}, {row}. sor – {error}")
            return
    _collect(
        result,
        {
            "H01": (total, "tárgyévi tételek összege tonnában, kg / 1 000"),
            "H02": (dangerous, "csillaggal jelölt HAK-kódok mennyisége tonnában"),
            "H03": (total - dangerous, "összes hulladék mínusz veszélyes hulladék"),
            "H04": (recycling, "R2–R11 kezelési kódok mennyisége tonnában"),
            "H05": (energy, "R1 kezelési kód mennyisége tonnában"),
            "H06": (disposal, "D kezelési kódok mennyisége tonnában"),
            "H07": (recycling * 100 / total if total else 0, "R2–R11 tömeg / összes tömeg × 100"),
        },
        source,
    )


def _workforce(table, year, result):
    source, records = table
    january = date(year, 1, 1)
    december = date(year, 12, 31)
    opening = departures = 0
    closing = []
    for row, (_, gender, contracted, terminated, contract, hours, salary, training, covered) in records:
        try:
            start = _day(contracted)
            end = _day(terminated) if terminated else None
            if end and end < start:
                raise ValueError("A kilépés dátuma megelőzi a belépést.")
            opening += start <= january and (end is None or end >= january)
            departures += end is not None and end.year == year
            if start > december or (end and end < december):
                continue
            gender, contract = _label(gender), _label(contract)
            weekly_hours = _number(hours)
            if gender not in {"ferfi", "no"} or contract not in {"hatarozatlan", "hatarozott"}:
                raise ValueError("Ismeretlen nem vagy munkaszerződés-típus.")
            if weekly_hours <= 0:
                raise ValueError("A heti munkaóra értékének pozitívnak kell lennie.")
            closing.append((gender, contract, weekly_hours, _number(salary), _number(training), _yes_no(covered)))
        except ValueError as error:
            result["figyelmeztetesek"].append(f"{source}, {row}. sor – {error}")
            return

    men = [person for person in closing if person[0] == "ferfi"]
    women = [person for person in closing if person[0] == "no"]
    headcount = len(closing)
    employed_indefinitely = sum(person[1] == "hatarozatlan" for person in closing)
    full_time = sum(person[2] >= 40 for person in closing)
    below_minimum = any(salary < Decimal(290800) * hours / 40 for _, _, hours, salary, _, _ in closing)
    if below_minimum:
        result["anomaliak"].append("MINIMALBER_ALATT")
    wages = {
        gender: sum((person[3] / (person[2] * 52 / 12) for person in people), Decimal(0)) / len(people)
        if people else Decimal(0)
        for gender, people in (("férfi", men), ("nő", women))
    }
    _collect(
        result,
        {
            "M01": (headcount, "december 31-én munkaviszonyban állók száma"),
            "M02": (len(men), "év végi férfi munkavállalók száma"),
            "M03": (len(women), "év végi női munkavállalók száma"),
            "M04": (Decimal(len(women) * 100) / headcount if headcount else 0, "év végi női létszám / év végi létszám × 100"),
            "M05": (employed_indefinitely, "határozatlan idejű szerződések december 31-én"),
            "M06": (headcount - employed_indefinitely, "határozott idejű szerződések december 31-én"),
            "M07": (full_time, "legalább heti 40 órát dolgozók száma december 31-én"),
            "M08": (headcount - full_time, "heti 40 óránál kevesebbet dolgozók száma december 31-én"),
            "M09": (departures, "tárgyévben rögzített kilépések száma"),
            "M10": (Decimal(departures * 200) / (opening + headcount) if opening + headcount else 0,
                    "kilépők / nyitó és záró létszám átlaga × 100"),
            "J01": (not below_minimum, "minden év végi alapbér eléri-e a 290 800 Ft × heti munkaóra / 40 összeget"),
            "J02": ((wages["férfi"] - wages["nő"]) * 100 / wages["férfi"] if wages["férfi"] and women else 0,
                    "(férfi átlagórabér − női átlagórabér) / férfi átlagórabér × 100, órabér: havi alapbér / (heti óra × 52 / 12)"),
            "J03": (Decimal(sum(person[5] for person in closing) * 100) / headcount if headcount else 0,
                    "kollektív szerződéssel lefedett év végi létszám / teljes év végi létszám × 100"),
            "J04": (sum((person[4] for person in men), Decimal(0)) / len(men) if men else 0,
                    "év végi férfi munkavállalók képzési óráinak átlaga"),
            "J05": (sum((person[4] for person in women), Decimal(0)) / len(women) if women else 0,
                    "év végi női munkavállalók képzési óráinak átlaga"),
            "J06": (sum((person[4] for person in closing), Decimal(0)) / headcount if headcount else 0,
                    "az év végi létszám képzési óráinak átlaga"),
        },
        source,
    )


def _hours(table, result):
    source, records = table
    monthly = {}
    known_months = {_label(month) for month in MONTHS}
    for row, (month, hours) in records:
        month = _label(month)
        try:
            if month in monthly or month not in known_months:
                raise ValueError("Ismétlődő vagy ismeretlen hónap.")
            monthly[month] = _integer(hours)
        except ValueError as error:
            result["figyelmeztetesek"].append(f"{source}, {row}. sor – {error}")
            return
    missing = [month for month in MONTHS if _label(month) not in monthly]
    if missing:
        result["figyelmeztetesek"].append(f"{source} – hiányzik: {', '.join(missing)}.")
        return
    _collect(result, {"S03": (sum(monthly.values()), "a tizenkét havi ledolgozott óraszám összege")}, source)


def _accidents(table, year, result):
    source, records = table
    accidents = fatal = 0
    for row, (occurred, unable_to_work, death) in records:
        try:
            if _day(occurred).year != year:
                continue
            accidents += _integer(unable_to_work) >= 1
            fatal += _yes_no(death)
        except ValueError as error:
            result["figyelmeztetesek"].append(f"{source}, {row}. sor – {error}")
            return
    _collect(
        result,
        {
            "S01": (accidents, "legalább egy nap munkaképtelenséggel járó tárgyévi események száma"),
            "S02": (fatal, "halálosként jelölt tárgyévi események száma"),
        },
        source,
    )


def compute_workbook_metrics(files: dict[str, bytes], company: dict) -> dict:
    """Return indicators, source text, anomaly codes, and warnings for one company."""
    result = {"ertekek": {}, "forrasok": {}, "anomaliak": [], "figyelmeztetesek": []}
    year = int(company.get("targyev", 2025))
    _areas(company, result)
    tables = _read_tables(files, result["figyelmeztetesek"])
    if "hulladék" in tables:
        _waste(tables["hulladék"], year, result)
    if "létszám" in tables:
        _workforce(tables["létszám"], year, result)
    if "ledolgozott órák" in tables:
        _hours(tables["ledolgozott órák"], result)
    if "munkabalesetek" in tables:
        _accidents(tables["munkabalesetek"], year, result)
    values = result["ertekek"]
    if "S01" in values and "S03" in values:
        accidents, hours = values["S01"], values["S03"]
        if hours:
            _collect(
                result,
                {"S04": (Decimal(accidents * 1000000) / hours, "S01 / S03 × 1 000 000")},
                f"{tables['munkabalesetek'][0]} és {tables['ledolgozott órák'][0]}",
            )
        elif not accidents:
            _collect(result, {"S04": (0, "a nyilvántartásban nincs ledolgozott óra és baleset")}, tables["ledolgozott órák"][0])
        else:
            result["figyelmeztetesek"].append("A baleseti ráta nem számítható nulla ledolgozott órából.")
    result["anomaliak"] = list(dict.fromkeys(result["anomaliak"]))
    return result
