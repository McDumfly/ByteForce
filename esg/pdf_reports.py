"""Printable Hungarian exports from the verified dashboard data."""

import io
import os
from itertools import groupby
from pathlib import Path
from threading import Lock
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import LongTable, PageBreak, Paragraph, SimpleDocTemplate, Spacer, TableStyle


_PAGE_WIDTH, _PAGE_HEIGHT = A4
_MARGIN = 41
_FRAME_PADDING = 6
_TEXT_WIDTH = _PAGE_WIDTH - 2 * (_MARGIN + _FRAME_PADDING)
_INK = colors.HexColor("#18342f")
_MUTED = colors.HexColor("#435e56")
_ACCENT = colors.HexColor("#145a47")
_BORDER = colors.HexColor("#b8cfc6")
_TINT = colors.HexColor("#eaf3ef")
_STRIPE = colors.HexColor("#f5f8f6")

_REGULAR_FONT = "IranytuText"
_BOLD_FONT = "IranytuTextBold"
_FONT_LOCK = Lock()

_GROUP_LABELS = {
    "E": "Környezet",
    "S": "Társadalom",
    "G": "Vállalatirányítás",
}


def _register_fonts():
    with _FONT_LOCK:
        if _REGULAR_FONT in pdfmetrics.getRegisteredFontNames():
            return

        windows_fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        font_paths = (
            (Path("/usr/share/fonts/truetype/dejavu"), "DejaVuSans.ttf", "DejaVuSans-Bold.ttf"),
            (windows_fonts, "segoeui.ttf", "segoeuib.ttf"),
            (windows_fonts, "tahoma.ttf", "tahomabd.ttf"),
            (Path("/System/Library/Fonts/Supplemental"), "Tahoma.ttf", "Tahoma Bold.ttf"),
        )
        for directory, regular, bold in font_paths:
            if (directory / regular).is_file() and (directory / bold).is_file():
                pdfmetrics.registerFont(TTFont(_BOLD_FONT, str(directory / bold)))
                pdfmetrics.registerFont(TTFont(_REGULAR_FONT, str(directory / regular)))
                return

        raise RuntimeError("A PDF-exporthoz DejaVu Sans, Segoe UI vagy Tahoma betűkészlet szükséges.")


def _styles():
    body = ParagraphStyle(
        "Body", fontName=_REGULAR_FONT, fontSize=9.6, leading=13.7,
        textColor=_INK, splitLongWords=True,
    )
    bold = ParagraphStyle("Bold", parent=body, fontName=_BOLD_FONT)
    return {
        "body": body,
        "bold": bold,
        "header": ParagraphStyle("Header", parent=bold, fontSize=9, leading=12, textColor=_ACCENT),
        "section": ParagraphStyle("Section", parent=bold, fontSize=13.5, leading=17,
                                  textColor=_ACCENT, spaceBefore=13, spaceAfter=6, keepWithNext=True),
        "question_section": ParagraphStyle("QuestionSection", parent=bold, fontSize=12.5, leading=15,
                                           textColor=_ACCENT, spaceBefore=10, spaceAfter=5, keepWithNext=True),
        "title": ParagraphStyle("Title", parent=bold, fontSize=27, leading=31,
                                textColor=_INK, spaceAfter=8, keepWithNext=True),
        "company": ParagraphStyle("Company", parent=bold, fontSize=14, leading=18,
                                  spaceAfter=5, keepWithNext=True),
        "note": ParagraphStyle("Note", parent=body, textColor=_MUTED, spaceBefore=4, spaceAfter=4),
        "source_title": ParagraphStyle("SourceTitle", parent=bold, fontSize=9, leading=12.2,
                                       spaceBefore=8, keepWithNext=True),
        "source": ParagraphStyle("Source", parent=body, fontSize=8.7, leading=12,
                                 textColor=_MUTED, spaceAfter=3),
    }


def _paragraph(value, style):
    text = "".join(char for char in str(value) if char in "\n\t" or ord(char) >= 32)
    return Paragraph(escape(text).replace("\n", "<br/>"), style)


def _coded_label(code, label):
    return f"{code}  {label}" if code else label


def _table(headers, rows, styles, fractions=(0.68, 0.32), row_padding=5):
    formatted = [[_paragraph(header, styles["header"]) for header in headers]]
    for label, value in rows:
        formatted.append([_paragraph(label, styles["body"]), _paragraph(value, styles["bold"])])

    table = LongTable(
        formatted, colWidths=[_TEXT_WIDTH * part for part in fractions],
        repeatRows=1, splitInRow=1, hAlign="LEFT",
    )
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), _TINT),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, _STRIPE]),
        ("LINEBELOW", (0, 0), (-1, 0), 0.60, _BORDER),
        ("LINEBELOW", (0, -1), (-1, -1), 0.45, _BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), row_padding),
        ("BOTTOMPADDING", (0, 0), (-1, -1), row_padding),
    ]))
    return table


def _cover(title, company, styles):
    period = f"{company['year']}. évi adatok  ·  Cégazonosító {company['id']}"
    return [
        _paragraph(title, styles["title"]),
        _paragraph(company["name"], styles["company"]),
        _paragraph(period, styles["note"]),
        Spacer(1, 6),
    ]


def _source_appendix(source_groups, styles):
    if not any(entries for _, entries in source_groups):
        return []

    content = [
        PageBreak(),
        _paragraph("Forrásjegyzék", styles["section"]),
        _paragraph("Az adatok azonosítói visszakereshetők a táblázatokban.", styles["note"]),
    ]
    for group_title, entries in source_groups:
        if not entries:
            continue
        content.append(_paragraph(group_title, styles["section"]))
        for label, source in entries:
            content.append(_paragraph(label, styles["source_title"]))
            content.append(_paragraph(source, styles["source"]))
    return content


def _page_frame(document_label):
    def draw(canvas, _document):
        canvas.saveState()
        left = _MARGIN + _FRAME_PADDING
        right = _PAGE_WIDTH - left
        canvas.setStrokeColor(_BORDER)
        canvas.setLineWidth(0.65)
        canvas.line(left, _PAGE_HEIGHT - 53, right, _PAGE_HEIGHT - 53)
        canvas.line(left, 42, right, 42)

        canvas.setFillColor(_ACCENT)
        canvas.setFont(_BOLD_FONT, 9.5)
        canvas.drawString(left, _PAGE_HEIGHT - 38, "ESG Iránytű")
        canvas.setFillColor(_MUTED)
        canvas.setFont(_REGULAR_FONT, 8.5)
        canvas.drawRightString(right, _PAGE_HEIGHT - 38, document_label)
        canvas.drawString(left, 26, "MKIK AI hackaton · Versenyváltozat")
        canvas.drawRightString(right, 26, f"{canvas.getPageNumber()}. oldal")
        canvas.restoreState()

    return draw


def _pdf(title, company, story):
    output = io.BytesIO()
    document = SimpleDocTemplate(
        output, pagesize=A4, topMargin=65, bottomMargin=51,
        leftMargin=_MARGIN, rightMargin=_MARGIN,
        title=f"{title} - {company['name']}", author="ESG Iránytű",
        subject=f"{company['year']}. évi adatok",
    )
    frame = _page_frame(title)
    document.build(story, onFirstPage=frame, onLaterPages=frame)
    return output.getvalue()


def render_vsme(model: dict) -> bytes:
    """Render the competition VSME basic-module report as an A4 PDF."""
    _register_fonts()
    styles = _styles()
    title = "VSME-jelentés"
    company = model["company"]
    content = _cover(title, company, styles)
    content.append(_paragraph("Alapmodul a versenycsomag munkaváltozata alapján.", styles["note"]))
    source_groups = []

    for section in model["sections"]:
        heading = _coded_label(section["code"], section["title"])
        content.append(_paragraph(heading, styles["section"]))
        rows = []
        section_sources = []
        for row in section["rows"]:
            label = _coded_label(row.get("code"), row["label"])
            rows.append((label, row["value"]))
            if row.get("source"):
                section_sources.append((label, row["source"]))
        if rows:
            content.append(_table(("Adatpont", "Jelentett érték"), rows, styles))
        content.extend(_paragraph(note, styles["note"]) for note in section.get("notes", []))
        source_groups.append((heading, section_sources))

    if anomalies := model.get("anomalies"):
        content.append(_paragraph("Adatellenőrzési jelzések", styles["section"]))
        content.append(_table(
            ("Kód", "Jelzés"), [(item["code"], item["label"]) for item in anomalies],
            styles, fractions=(0.43, 0.57),
        ))

    content.extend(_source_appendix(source_groups, styles))
    return _pdf(title, company, content)


def render_questionnaire(model: dict) -> bytes:
    """Render the completed competition supplier questionnaire as an A4 PDF."""
    _register_fonts()
    styles = _styles()
    title = "Beszállítói ESG-kérdőív"
    company = model["company"]
    content = _cover(title, company, styles)
    source_groups = []

    for area, questions in groupby(model["questions"], key=lambda item: item["group"]):
        heading = _GROUP_LABELS.get(area, area)
        content.append(_paragraph(heading, styles["question_section"]))
        rows = []
        entries = []
        for question in questions:
            label = _coded_label(question["id"], question["text"])
            rows.append((label, question["answer"]))
            if question.get("source"):
                entries.append((question["id"], question["source"]))
        content.append(_table(("Kérdés", "Válasz"), rows, styles, fractions=(0.76, 0.24), row_padding=3))
        source_groups.append((heading, entries))

    content.extend(_source_appendix(source_groups, styles))
    return _pdf(title, company, content)
