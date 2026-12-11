"""Letölthető dokumentumok: VSME-jelentés (PDF), kitöltött kérdőív (PDF, XLSX)."""
from __future__ import annotations

import io
from datetime import date

from fpdf import FPDF
from fpdf.enums import XPos, YPos
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from . import bonusz, config
from .kimenet import TEMAK, kitoltott_kerdoiv, mezo_szoveg

NYILATKOZAT = ("Ez a dokumentum mesterséges intelligenciát is használó eszközzel, a feltöltött dokumentumokból "
               "félautomatikusan készült. Az eredmény nem szakértői tanácsadás; közzététel előtt a cég felelőse "
               "ellenőrizze. Minden érték mellett feltüntettük a forrásdokumentumot és a számítás módját.")

AI_SZOVEG = {
    "nincs": "AI kikapcsolva – minden adat a gépen maradt.",
    "helyi": "Helyi AI-modell – az adatok nem hagyták el a szervezetet.",
    "kulso": "Külső AI-szolgáltató – a szkennelt dokumentumok képe a szolgáltatóhoz került.",
}

SZURKE = (90, 90, 90)


class _PDF(FPDF):
    labjegyzet = ""

    def __init__(self):
        super().__init__(format="A4")
        self.add_font("DejaVu", "", str(config.FONTS / "DejaVuSans.ttf"))
        self.add_font("DejaVu", "B", str(config.FONTS / "DejaVuSans-Bold.ttf"))
        self.set_auto_page_break(True, margin=18)
        self.set_margins(16, 16, 16)

    def footer(self):
        self.set_y(-13)
        self.set_font("DejaVu", "", 7)
        self.set_text_color(*SZURKE)
        self.cell(0, 5, f"{self.labjegyzet}  ·  AI-val támogatott, nem szakértői tanácsadás  ·  {self.page_no()}. oldal",
                  align="C")
        self.set_text_color(0, 0, 0)

    # segédek
    def cim(self, s, meret=16):
        self.set_font("DejaVu", "B", meret)
        self.multi_cell(0, meret * 0.55, s, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(1)

    def szoveg(self, s, meret=9.5, szin=(0, 0, 0), stilus=""):
        self.set_font("DejaVu", stilus, meret)
        self.set_text_color(*szin)
        self.multi_cell(0, meret * 0.5, s, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_text_color(0, 0, 0)

    def doboz(self, s, kitoltes=(255, 243, 205)):
        self.set_fill_color(*kitoltes)
        self.set_font("DejaVu", "", 8.5)
        self.multi_cell(0, 4.6, s, fill=True, border=0, padding=2, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(2)


def _ai_sor(eredmeny: dict) -> str:
    ai = eredmeny.get("ai") or {}
    s = AI_SZOVEG.get(ai.get("szolgaltato", "nincs"), "")
    if ai.get("modell"):
        s += f" Modell: {ai['modell']}."
    # Adatkezelési napló (tartalom nélkül): mi került harmadik félhez
    naplo = [n for n in (eredmeny.get("adatkezelesi_naplo") or []) if n.get("kuldve")]
    if naplo:
        s += f" Adatkezelési napló – {len(naplo)} külső AI-hívás: " + "; ".join(
            f"{n['ido']} {n['host']} ({n['modell']}) – {n['dokumentum']}: {n['mi']}, {n['bajt']} bájt, sha256 {','.join(n['sha256'])}"
            for n in naplo[:30]) + "."
    else:
        s += " Adatkezelési napló: harmadik félhez nem került adat."
    return s


def _forrasok(pdf: _PDF, m: dict, max_db: int = 14):
    if m.get("keplet"):
        pdf.szoveg(f"Számítás: {m['keplet']}", 8, SZURKE)
    forr = m.get("forrasok") or []
    for f in forr[:max_db]:
        reszlet = f" – „{f['reszlet']}”" if f.get("reszlet") else ""
        pdf.szoveg(f"   • {f.get('dokumentum', '')}{reszlet}", 7.5, SZURKE)
    if len(forr) > max_db:
        pdf.szoveg(f"   … és további {len(forr) - max_db} forrásdokumentum (teljes lista a gépi JSON-kimenetben).", 7.5, SZURKE)
    if m.get("megjegyzes"):
        pdf.szoveg(f"Megjegyzés: {m['megjegyzes']}", 8, (150, 90, 0))


def _mezo_blokk(pdf: _PDF, m: dict):
    if pdf.will_page_break(14):
        pdf.add_page()
    jel = {"kezi": " [kézzel módosítva]", "figyelmeztetes": " [ellenőrizendő]", "kerdes": " [hiányzó adat]"}.get(m.get("allapot"), "")
    egys = "" if m["tipus"] == "logikai" or m.get("ertek") is None else f" {m['mertekegyseg']}"
    pdf.set_font("DejaVu", "B", 9.5)
    pdf.multi_cell(0, 5, f"{m['id']}  {m['megnevezes']}:  {mezo_szoveg(m)}{egys}{jel}",
                   new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    _forrasok(pdf, m)
    pdf.ln(1.5)


def vsme_pdf(eredmeny: dict) -> bytes:
    ceg = eredmeny.get("ceg") or {}
    adat = ceg.get("adatok") or {}
    vsme = config.vsme()
    mezok = eredmeny.get("mezok", [])
    pdf = _PDF()
    pdf.labjegyzet = f"{ceg.get('cegnev', '')} – VSME alapmodul, {adat.get('targyev', 2025)}"
    pdf.add_page()
    pdf.cim(f"Fenntarthatósági jelentés – VSME alapmodul", 18)
    pdf.szoveg(f"{ceg.get('cegnev', '')}  ·  tárgyév: {adat.get('targyev', 2025)}  ·  készült: {date.today().isoformat()}", 10, SZURKE)
    pdf.ln(3)
    pdf.doboz(NYILATKOZAT + " " + _ai_sor(eredmeny))
    bonusz.pdf_jovahagyas(pdf, eredmeny)
    if eredmeny.get("_demo"):
        pdf.doboz("DEMÓ: ez a jelentés a fejlesztési referenciaadatokból készült, nem a számítási motorral.", (255, 210, 210))

    # B1
    pdf.cim("B1 – Az összeállítás alapja", 13)
    telep = adat.get("telephelyek") or []
    b1 = [
        ("Választott modul", "alapmodul (Basic Module)"),
        ("Jogi forma", adat.get("jogi_forma", "–")),
        ("TEÁOR / NACE", adat.get("fo_tevekenyseg_teaor08", "–")),
        ("Székhely", adat.get("szekhely", "–")),
        ("Nettó árbevétel", f"{adat.get('netto_arbevetel_mft', '–')} millió Ft".replace(".", ",")),
        ("Mérlegfőösszeg", f"{adat.get('merlegfoosszeg_mft', '–')} millió Ft".replace(".", ",")),
        ("Létszám (év végén)", next((mezo_szoveg(m) + " fő" for m in mezok if m["id"] == "M01"), "–")),
        ("Működési ország", adat.get("orszag", "–")),
        ("Telephelyek", "; ".join(f"{t.get('cim', '')} ({t.get('tipus', '')})" for t in telep) or "–"),
    ]
    pdf.set_font("DejaVu", "", 9.5)
    with pdf.table(col_widths=(45, 133), text_align="LEFT", line_height=5.5, first_row_as_headings=False) as t:
        for k, v in b1:
            r = t.row(); r.cell(k); r.cell(str(v))
    pdf.szoveg("Forrás: 00_cegadatok.json", 8, SZURKE)
    pdf.ln(3)

    # Témák B-szakaszonként
    szakasz_sorrend = ["B2", "B3", "B4", "B5", "B6", "B7", "B8", "B9", "B10", "B11"]
    for b in szakasz_sorrend:
        cim = vsme.get(b, {}).get("cim", "")
        elotagok = [el for el, _, bb in TEMAK if bb == b]
        sajat = [m for m in mezok if any(m["id"].startswith(el) for el in elotagok)]
        if pdf.will_page_break(30):
            pdf.add_page()
        pdf.cim(f"{b} – {cim}", 13)
        if b == "B4":
            pdf.szoveg("A rendelkezésre álló dokumentumok alapján a vállalkozást jogszabály nem kötelezi "
                       "légszennyezőanyag-kibocsátás jelentésére, ezért ez a pont nem releváns.", 9, SZURKE)
            pdf.ln(3)
            continue
        if b == "B3":
            pdf.szoveg("Scope 1: a cég saját tüzelése és járművei. Scope 2: a vásárolt áram és távhő termelésekor "
                       "keletkező kibocsátás (helyalapú, országos tényezővel).", 8.5, SZURKE)
            pdf.ln(1)
        for m in sajat:
            _mezo_blokk(pdf, m)
        if b == "B2":
            bonusz.pdf_javaslatok(pdf, eredmeny)
        pdf.ln(2)

    bonusz.pdf_osszehasonlitas(pdf, eredmeny)

    # Anomáliák
    pdf.add_page()
    pdf.cim("Észrevételek a dokumentumokban", 13)
    an = eredmeny.get("anomaliak") or []
    if not an:
        pdf.szoveg("Nem találtunk szokatlan tételt.")
    for a in an:
        dok = f"  ({a['dokumentum']})" if a.get("dokumentum") else ""
        pdf.doboz(f"[{a.get('kod', '')}] {a.get('leiras', '')}{dok}")
    pdf.ln(2)
    pdf.cim("Feldolgozott dokumentumok", 13)
    for d in eredmeny.get("dokumentumok") or []:
        mod = {"pdf_szoveg": "PDF szöveg", "ocr": "szkennelt – OCR", "llm": "AI-modell", "excel": "Excel", "kihagyva (másolat)": "Excel – másolat, kihagyva"}.get(d.get("feldolgozas"), d.get("feldolgozas", ""))
        pdf.szoveg(f"• {d.get('dokumentum')}  ({mod})", 8, SZURKE)
    pdf.ln(3)
    pdf.cim("Fontos tudnivaló", 12)
    pdf.szoveg(NYILATKOZAT + " " + _ai_sor(eredmeny), 9)
    return bytes(pdf.output())


def kerdoiv_pdf(eredmeny: dict) -> bytes:
    ceg = eredmeny.get("ceg") or {}
    sorok = kitoltott_kerdoiv(eredmeny)
    pdf = _PDF()
    pdf.labjegyzet = f"{ceg.get('cegnev', '')} – beszállítói ESG-kérdőív"
    pdf.add_page()
    pdf.cim("Beszállítói ESG-kérdőív – kitöltve", 17)
    pdf.szoveg(f"{ceg.get('cegnev', '')}  ·  készült: {date.today().isoformat()}  ·  sablon: {config.kerdoiv_sablon_utvonal().name}", 9.5, SZURKE)
    pdf.ln(2)
    pdf.doboz(NYILATKOZAT + " " + _ai_sor(eredmeny))
    terulet_nev = {"E": "Környezet", "S": "Társadalom", "G": "Vállalatirányítás"}
    elozo = None
    for s in sorok:
        if s["terulet"] != elozo:
            elozo = s["terulet"]
            pdf.ln(2)
            pdf.cim(f"{terulet_nev.get(elozo, elozo)} ({elozo})", 12)
        if pdf.will_page_break(14):
            pdf.add_page()
        pdf.set_font("DejaVu", "B", 9.5)
        pdf.multi_cell(0, 5, f"{s['id']}. {s['kerdes']}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        egys = f" {s['mertekegyseg']}" if s["mertekegyseg"] and s["valasz"] not in ("nincs adat", "igen", "nem") else ""
        pdf.set_font("DejaVu", "", 10)
        pdf.set_text_color(0, 70, 140)
        pdf.multi_cell(0, 5.5, f"Válasz: {s['valasz']}{egys}" + ("  [kézzel módosítva]" if s["kezi"] else ""),
                       new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_text_color(0, 0, 0)
        if s["forras"]:
            pdf.szoveg(f"Forrás: {s['forras']}", 7.5, SZURKE)
        pdf.ln(1.5)
    return bytes(pdf.output())


def kerdoiv_xlsx(eredmeny: dict) -> bytes:
    sorok = kitoltott_kerdoiv(eredmeny)
    wb = Workbook()
    ws = wb.active
    ws.title = "Kérdőív"
    ceg = eredmeny.get("ceg") or {}
    ws.append([f"Beszállítói ESG-kérdőív – {ceg.get('cegnev', '')}"])
    ws["A1"].font = Font(bold=True, size=14)
    ws.append([NYILATKOZAT])
    ws.append([])
    fejlec = ["Kód", "Terület", "Kérdés", "Válasz", "Mértékegység", "Mező", "Forrás / számítás", "Kézzel módosítva"]
    ws.append(fejlec)
    for c in ws[4]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F5F8B")
    mezok = {m["id"]: m for m in eredmeny.get("mezok", [])}
    for s in sorok:
        valasz = s["valasz"]
        # számként írjuk, ha szám (Excelben számolható maradjon)
        if len(s["mezok"]) == 1 and mezok.get(s["mezok"][0], {}).get("tipus") in ("szam", "egesz"):
            m = mezok[s["mezok"][0]]
            if m.get("ertek") is not None:
                from .kimenet import kerekit
                valasz = kerekit(m["ertek"], m.get("tizedes") or 0)
        ws.append([s["id"], s["terulet"], s["kerdes"], valasz, s["mertekegyseg"], ", ".join(s["mezok"]),
                   s["forras"], "igen" if s["kezi"] else ""])
    for col, w in zip("ABCDEFGH", (7, 8, 60, 14, 12, 10, 60, 10)):
        ws.column_dimensions[col].width = w
    for row in ws.iter_rows(min_row=5):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
