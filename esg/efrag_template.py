"""Előkitöltés az EFRAG eredeti, üres VS Digital Template 2.0.1 munkafüzetéhez."""
from __future__ import annotations

import hashlib
import io
import math
import re
from xml.sax.saxutils import escape
from zipfile import ZipFile


VERSION = "2.0.1"
TEMPLATE_URL = f"https://xbrl.efrag.org/downloads/vs/VS-Digital-Template-{VERSION}.xlsx"
_ORIGINAL_SHA256 = "e1669a63baeb9219e7ec66e42382ac61c0ff903e8b61cdb212b812be5f896443"
_GENERAL = "xl/worksheets/sheet4.xml"
_ENVIRONMENT = "xl/worksheets/sheet5.xml"
_SOCIAL = "xl/worksheets/sheet6.xml"
_GOVERNANCE = "xl/worksheets/sheet7.xml"
_WORKBOOK = "xl/workbook.xml"

# A rögzített verzió ellenőrzött beviteli cellái. A számított mezők az Excel eredeti képleteit használják.
_NUMERIC_FIELDS = {
    _GENERAL: {"E280": "M01"},
    _ENVIRONMENT: {"G5": "E08", "D22": "G01", "D23": "G02", "D296": "V01"},
    _SOCIAL: {"D10": "M05", "D18": "M02", "D19": "M03"},
}
_INVALID_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def _number(value: object) -> int | float | None:
    if type(value) is int or (type(value) is float and math.isfinite(value)):
        return value
    return None


def _input_values(eredmeny: dict) -> dict[str, dict[str, object]]:
    # A pontozott JSON helykitöltő nulláit nem vesszük át az üres EFRAG-mezőkbe.
    metrics = {m["id"]: m.get("ertek") for m in eredmeny.get("mezok", [])}
    values = {
        sheet: {cell: _number(metrics.get(field)) for cell, field in mapping.items()}
        for sheet, mapping in _NUMERIC_FIELDS.items()
    }

    company = eredmeny.get("ceg") or {}
    metadata = company.get("adatok") or {}
    general = values[_GENERAL]
    general["D3"] = company.get("cegnev") or metadata.get("cegnev")

    year = metadata.get("targyev")
    if type(year) is int and 1900 <= year <= 9999:
        general.update({"D6": year, "D7": 1, "D8": 1, "D10": year, "D11": 12, "D12": 31})

    for cell, field in (("E278", "merlegfoosszeg_mft"), ("E279", "netto_arbevetel_mft")):
        amount = _number(metadata.get(field))
        if amount is not None:
            general[cell] = amount * 1_000_000
            general["D5"] = "HUF"
    if general["E280"] is not None:
        general["E281"] = "At the end of the reporting period"
        general["E282"] = "Headcount"

    minimum_wage = metrics.get("J01")
    if minimum_wage is False:
        values[_SOCIAL]["D142"] = "NO"
    elif minimum_wage is True and _number(metrics.get("J03")) == 0:
        # A kollektív szerződés bérküszöbe külön adat.
        values[_SOCIAL]["D142"] = "YES"

    convictions = _number(metrics.get("C01"))
    fines = _number(metrics.get("C02"))
    governance = {}
    if convictions is not None and convictions > 0 and int(convictions) == convictions:
        governance["H6"] = int(convictions)
    if fines is not None and fines > 0:
        governance["H7"] = fines
        general["D5"] = "HUF"
    if governance:
        # A részletes értékeket az eredeti igen/nem jelölőnégyzet teszi alkalmazhatóvá.
        values[_GOVERNANCE] = {"H5": True, **governance}

    return {
        sheet: {cell: value for cell, value in cells.items() if value is not None and value != ""}
        for sheet, cells in values.items()
    }


def _serialized_value(value: object) -> tuple[bytes, bytes]:
    if isinstance(value, bool):
        return b' t="b"', b"<v>1</v>" if value else b"<v>0</v>"
    if _number(value) is not None:
        return b"", f"<v>{value}</v>".encode("ascii")
    if isinstance(value, str):
        text = escape(_INVALID_XML.sub("", value))
        return b' t="inlineStr"', f'<is><t xml:space="preserve">{text}</t></is>'.encode("utf-8")
    raise ValueError("A sablonhoz tartozó adat típusa érvénytelen.")


def _write_cell(xml: bytes, cell: str, value: object) -> bytes:
    prefix = b'<c r="' + cell.encode("ascii") + b'"'
    attributes = rb'(?P<attributes>(?: [\w:.-]+="[^"]*")*)'
    closing = rb'></c>|/>'
    if isinstance(value, bool):
        # A hivatalos jelölőnégyzet meglévő logikai cellájának az értéke cserélhető.
        blank = re.compile(prefix + attributes + rb'><v>0</v></c>')
    else:
        blank = re.compile(prefix + attributes + rb'(?:' + closing + rb')')

    kind, body = _serialized_value(value)

    def replacement(match: re.Match[bytes]) -> bytes:
        props = match["attributes"]
        if isinstance(value, bool):
            props = props.removesuffix(b' t="b"')
        return prefix + props + kind + b">" + body + b"</c>"

    result, count = blank.subn(replacement, xml)
    if count != 1:
        raise ValueError(f"A sablon {cell} cellája nem a várt beviteli mező.")
    return result


def fill_official_template(template: bytes, eredmeny: dict) -> bytes:
    """Ellenőrzött bemeneti cellák kitöltése az eredeti Excel-munkafüzeten."""
    if hashlib.sha256(template).hexdigest() != _ORIGINAL_SHA256:
        raise ValueError(f"A helyi EFRAG Excel-sablon eltér a támogatott {VERSION} verziótól.")

    values = _input_values(eredmeny)
    result = io.BytesIO()
    # Az XML célzott szerkesztése megtartja az összetett Excel-vezérlőelemeket és bővítményeket.
    with ZipFile(io.BytesIO(template)) as source, ZipFile(result, "w") as target:
        target.comment = source.comment
        for entry in source.infolist():
            contents = source.read(entry)
            for cell, value in values.get(entry.filename, {}).items():
                contents = _write_cell(contents, cell, value)
            if entry.filename == _WORKBOOK:
                # Az eredeti képletek meglévő gyorsítótárazott értékei megnyitáskor frissülnek.
                contents = contents.replace(b'<calcPr calcId="191028"/>',
                                            b'<calcPr calcId="191028" fullCalcOnLoad="1"/>')
            target.writestr(entry, contents)
    return result.getvalue()
