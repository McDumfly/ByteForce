"""A számolómotor: dokumentumok → 54 mező + anomáliák + források + hiánypótló kérdések.

Minden számítás a versenyzői csomag `modszertan.md`-je és a kiadott emissziós tényezők szerint, determinisztikus kóddal.
A nyelvi modell (ha be van kapcsolva) csak olyan szkennelt sorokat olvas ki, amelyeket a helyi OCR nem tudott.
"""
from __future__ import annotations

import contextvars
import hashlib
import json
import os
import re
import statistics
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from . import llm, nav
from .docs import IMG_EXT, Doc, _norm, load_docs
from .szken_ocr import fuel_scan_rows
from .invoices import Tetel, declared_count, parse_fuel, parse_pb, parse_utility, unparsed_fuel_row
from .sheets import col, rows_with_header
from .util import EV_ELEJE, EV_VEGE, TARGYEV, any_date, crosses_year, fmt_hu, num, year_share

ROOT = Path(__file__).resolve().parent.parent
CSOMAG = Path(os.environ.get("ESG_CSOMAG", ROOT / "data" / "MKIK_ESG_versenyzoi_csomag"))
CONFIG = ROOT / "config"


def _load_json(*cands: Path):
    for c in cands:
        if c.exists():
            return json.loads(c.read_text(encoding="utf-8"))
    raise FileNotFoundError(str(cands))


MEZOK = _load_json(CONFIG / "mezok.json", CSOMAG / "kimeneti_formatum" / "mezok.json")
TENY = _load_json(CONFIG / "emisszios_tenyezok.json", CSOMAG / "tamogato_anyagok" / "emisszios_tenyezok_verseny_konvencio.json")
F = TENY["tenyezok"]
ATV = TENY["atvaltasok"]
MINIMALBER = 290_800

ANOMALIA_LEIRAS = {
    "HIANYZO_SZAMLA": "Egy időszak számlája hiányzik.",
    "HELYESBITO_SZAMLA": "Helyesbítő számla érkezett – csak a helyesbített mennyiséget számoltuk, az eredetit nem.",
    "IDOSZAK_ATNYULIK": "A számla időszaka átnyúlik a tárgyéven – csak a 2025-re eső napokat számoltuk.",
    "KIUGRO_ERTEK": "Szokatlanul magas vagy alacsony havi érték – kérjük, nézze meg.",
    "SZKENNELT_DOKUMENTUM": "Csak képként elérhető dokumentum – helyi szövegfelismeréssel olvastuk ki.",
    "NEM_UZEMANYAG_TETEL": "Nem üzemanyag tétel (pl. AdBlue, autómosás) a kivonaton – kihagytuk.",
    "FLOTTA_VALTOZAS": "Év közben megszűnt vagy új jármű – a tankolásait beszámítottuk.",
    "MERTEKEGYSEG_MJ": "A gázt MJ-ban számlázták – átváltottuk kWh-ra (MJ / 3,6).",
    "MERTEKEGYSEG_GJ": "A távhőt GJ-ban számlázták – átváltottuk kWh-ra (× 277,78).",
    "MERTEKEGYSEG_TONNA": "Hulladéktétel tonnában – egységesen tonnában összesítettük.",
    "MERTEKEGYSEG_DARAB_KG": "PB-gázt palackban (darab) számlázták – darab × 11,5 kg-mal számoltunk.",
    "MINIMALBER_ALATT": "Van munkavállaló, akinek az alapbére a (munkaidővel arányos) minimálbér alatt van.",
    "EXCEL_DUPLIKALT": "Ugyanaz az Excel-tábla többször szerepel a feltöltésben – a másolatot kihagytuk, így semmit nem "
                       "számoltunk kétszer. Ha a másolat véletlenül került be, a következő feltöltésből hagyja ki.",
    "EXCEL_TOBB_TABLA": "Több azonos típusú, de eltérő tartalmú Excel-tábla van – alább látja, melyek ezek és hogyan "
                        "számoltunk velük. Ha csak az egyik a hivatalos, töltse fel újra nélküle, vagy javítsa az érintett "
                        "mutatót az Ellenőrzés lépésben.",
}
# a hivatalos kimenetbe csak a katalógusban szereplő anomáliakódok kerülhetnek (ellenorzo.py)
KATALOGUS_KODOK = {a["kod"] for a in MEZOK.get("anomalia_kodok", [])}

KERDESEK = [
    ("T03", ["T03"], "Van védett természeti terület (pl. Natura 2000) a telephelytől 1 km-en belül?", "igen_nem", None),
    ("P01", ["P01"], "Van írásos környezetvédelmi szabályzatuk vagy politikájuk?", "igen_nem", None),
    ("P02", ["P02"], "Van tanúsított környezetirányítási rendszerük (pl. ISO 14001)?", "igen_nem", None),
    ("P03", ["P03"], "Van írásos munkavédelmi szabályzatuk?", "igen_nem", None),
    ("P04", ["P04"], "Van etikai kódexük vagy korrupcióellenes szabályzatuk?", "igen_nem", None),
    ("P05", ["P05"], "Működtetnek visszaélés-bejelentési rendszert?", "igen_nem", None),
    ("P06", ["P06"], "Van beszállítói magatartási kódexük?", "igen_nem", None),
    ("C01", ["C01"], "Hány korrupció vagy vesztegetés miatti elítélés volt a cég ellen (ha nem volt, 0)?", "egesz", "db"),
    ("C02", ["C02"], "Mennyi bírságot szabtak ki korrupció vagy vesztegetés miatt (forintban, ha nem volt, 0)?", "szam", "Ft"),
]


class Ctx:
    def __init__(self):
        self.anom: dict[str, list[str]] = defaultdict(list)
        self.jelzesek: list[dict[str, str]] = []
        self.src: dict[str, list[dict]] = defaultdict(list)
        self.keplet: dict[str, str] = {}
        self.megj: dict[str, str] = {}
        self.kerdesek: list[dict] = []
        self.warn: dict[str, str] = {}

    def a(self, kod: str, doc: str = ""):
        if doc not in self.anom[kod]:
            self.anom[kod].append(doc)

    def s(self, field: str, doc: str, reszlet: str, ertek=None, egyseg: str = ""):
        self.src[field].append({"dokumentum": doc, "reszlet": reszlet, "ertek": ertek, "egyseg": egyseg})


# ------------------------------------------------------------------ azonos típusú Excel-táblák

# típus → (megnevezés a jelzésben, hogyan számolunk több, eltérő tartalmú táblával)
EXCEL_TABLAK = {
    "hr": ("Bérszámfejtési / létszám-összesítő", "a létszám- és béradatokat csak az elsőből ({elso}) vettük, "
                                                  "a ledolgozott órákat mindegyikből összeadtuk"),
    "baleset": ("Munkabaleseti nyilvántartás", "a baleseteket mindegyikből összeadtuk"),
    "hulladek": ("Hulladék-nyilvántartás", "a tételeket mindegyikből összeadtuk"),
    "flotta": ("Flottalista", "a járműveket rendszám szerint egyesítettük"),
    "napelem": ("Napelemes termelési tábla", "a termelést mindegyikből összeadtuk"),
}


def _excel_ujjlenyomat(path: Path) -> str | None:
    """A munkafüzet tartalmának (minden lap, minden nem üres sor) lenyomata; fájlnévtől, mentési időtől független."""
    try:
        import openpyxl

        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    except Exception:  # sérült vagy nem olvasható fájl: nem tekintjük másolatnak
        return None
    h = hashlib.sha256()
    try:
        for ws in wb.worksheets:
            for row in ws.iter_rows(values_only=True):
                ertekek = list(row)
                while ertekek and (ertekek[-1] is None or not str(ertekek[-1]).strip()):
                    ertekek.pop()  # a sor végi üres cellák a formázástól függnek, nem a tartalomtól
                if ertekek:
                    h.update(repr(ertekek).encode("utf-8") + b"\n")
            h.update(b"\x00lap")
    finally:
        wb.close()
    return h.hexdigest()


def excel_tobbszoros(docs: list[Doc], ctx: Ctx) -> list[Doc]:
    """Azonos típusú Excel-táblák kezelése, mielőtt a mutatók összeadódnának.

    - Tartalmilag azonos másolat (pl. ugyanaz a fájl más néven vagy másik mappában): kihagyjuk, különben
      a hulladék, a balesetek és a ledolgozott órák kétszer számolódnának. Jelzés: EXCEL_DUPLIKALT.
    - Eltérő tartalmú, azonos típusú táblák: maradnak, de a jelzés felsorolja őket és megmondja,
      hogyan számoltunk velük (EXCEL_TOBB_TABLA).
    """
    excel = [d for d in docs if d.tipus in EXCEL_TABLAK and d.ext in (".xlsx", ".xlsm")]
    kihagy: set[int] = set()
    elso_ujj: dict[tuple[str, str], Doc] = {}
    # az eredetinek a másolatnak nem látszó, sekélyebb mappában lévő fájlt tartjuk meg
    masolat_jel = re.compile(r"\(\d+\)|m[aá]solat|copy|kopie|\bold\b|\bregi\b", re.I)
    for d in sorted(excel, key=lambda d: (bool(masolat_jel.search(_norm(Path(d.rel).stem))),
                                          len(Path(d.rel).parts), d.rel)):
        u = _excel_ujjlenyomat(d.path)
        if u is None:
            continue
        eredeti = elso_ujj.setdefault((d.tipus, u), d)
        if eredeti is not d:
            kihagy.add(id(d))
            d.feldolgozas = "kihagyva (másolat)"
            ctx.a("EXCEL_DUPLIKALT", f"{d.rel} ugyanaz, mint {eredeti.rel} – csak egyszer számoltuk")
    for tipus, (nev, mod) in EXCEL_TABLAK.items():
        maradt = [d.rel for d in excel if d.tipus == tipus and id(d) not in kihagy]
        if len(maradt) > 1:
            lista = ", ".join(maradt[:3]) + (f" és további {len(maradt) - 3}" if len(maradt) > 3 else "")
            ctx.a("EXCEL_TOBB_TABLA", f"{nev} {len(maradt)} fájlban: {lista} – {mod.format(elso=maradt[0])}")
    return [d for d in docs if id(d) not in kihagy]


# ------------------------------------------------------------------ energia: közművek


def _kwh(t: Tetel, ctx: Ctx) -> float:
    if t.egyseg == "kWh":
        return t.mennyiseg
    if t.egyseg == "MJ":
        ctx.a("MERTEKEGYSEG_MJ", t.doc)
        return t.mennyiseg / ATV["MJ_per_kWh"]
    if t.egyseg == "GJ":
        ctx.a("MERTEKEGYSEG_GJ", t.doc)
        return t.mennyiseg * ATV["kWh_per_GJ"]
    if t.egyseg == "m³" and "hoertek" in t.extra:
        return t.mennyiseg * t.extra["hoertek"] / ATV["MJ_per_kWh"]
    return t.mennyiseg


def _months_covered(items: list[Tetel]) -> set[int]:
    m = set()
    for t in items:
        if not t.kezdet or not t.veg:
            continue
        d = date(t.kezdet.year, t.kezdet.month, 1)
        while d <= t.veg:
            if d.year == TARGYEV:
                m.add(d.month)
            d = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    return m


def _plausible(items: list[Tetel]) -> bool:
    """A helyi OCR-rel kiolvasott közműtétel hihető-e: van időszak és mennyiség, és a mérőállás-különbség stimmel."""
    if not items:
        return False
    for t in items:
        if not t.kezdet or not t.veg or t.mennyiseg is None or t.mennyiseg <= 0 and not t.extra.get("helyesbito"):
            return False
        if t.nyito is not None and t.zaro is not None and t.egyseg in ("kWh", "m³") and t.tipus in ("villamos_energia", "viz"):
            if abs((t.zaro - t.nyito) - t.mennyiseg) > max(1.0, 0.002 * t.mennyiseg):
                return False
    return True


def utility(docs: list[Doc], tip: str, ctx: Ctx, field: str, answers: dict, egyseg_out="kWh") -> tuple[float, list[dict]]:
    """Egy közmű éves mennyisége (kWh vagy m³), helyesbítéssel, arányosítással, hiánypótlással. → (összeg, havi sorozat)"""
    items: list[Tetel] = []
    for d in docs:
        if d.tipus == tip and (d.ext == ".pdf" or d.szkennelt):
            if d.szkennelt:
                ctx.a("SZKENNELT_DOKUMENTUM", d.rel)
            got = parse_utility(d)
            if d.szkennelt and llm.enabled() and not _plausible(got):
                # automatikus OCR: a helyi tesseract eredménye nem áll össze → AI-kiolvasás, kódos ellenőrzéssel
                ai = llm.utility_from_image(d)
                if ai:
                    got = ai
                    d.feldolgozas = "ocr+ai"
            if d.szkennelt and not got:
                ctx.warn[field] = f"A szkennelt számlát nem sikerült kiolvasni: {d.rel} – adja meg kézzel, vagy kapcsolja be az AI-kiolvasást."
            items += got
    # helyesbítők: az eredeti számla mennyisége helyett a helyes
    corr = {t.helyesbitett: t for t in items if t.extra.get("helyesbito")}
    final: list[Tetel] = []
    for t in items:
        if t.extra.get("helyesbito"):
            continue
        if t.szamlaszam in corr:
            c = corr[t.szamlaszam]
            ctx.a("HELYESBITO_SZAMLA", c.doc)
            c.kezdet, c.veg = c.kezdet or t.kezdet, c.veg or t.veg
            c.nyito, c.zaro = t.nyito, c.zaro or t.zaro
            final.append(c)
            ctx.s(field, t.doc, f"Eredeti számla ({t.reszlet}) – a helyesbítő felülírja, nem adjuk össze")
        else:
            final.append(t)
    for sz, c in corr.items():
        if not any(t.szamlaszam == sz for t in items):
            final.append(c)  # helyesbítő, az eredeti nélkül
            ctx.a("HELYESBITO_SZAMLA", c.doc)

    total = 0.0
    series = []
    for t in sorted(final, key=lambda x: x.kezdet or EV_ELEJE):
        q = _kwh(t, ctx) if egyseg_out == "kWh" else t.mennyiseg
        share = 1.0
        if t.kezdet and t.veg:
            share = year_share(t.kezdet, t.veg)
            if crosses_year(t.kezdet, t.veg):
                ctx.a("IDOSZAK_ATNYULIK", t.doc)
        v = q * share
        total += v
        note = f"{t.reszlet}"
        if share != 1.0:
            note += f" × {share:.4f} (a 2025-re eső napok aránya)"
        if t.egyseg in ("MJ", "GJ") or "hoertek" in t.extra:
            note += f" → {fmt_hu(q, 1)} kWh"
        ctx.s(field, t.doc, note, round(v, 6), egyseg_out)
        series.append({"t": t, "v": v, "q": q})

    # hiányzó hónap(ok) – havi számlázásnál
    monthly = sum(1 for t in final if t.kezdet and t.veg and (t.veg - t.kezdet).days <= 35) >= 6
    quarterly = not monthly and len(final) >= 2
    if final:
        cov = _months_covered(final)
        missing = [m for m in range(1, 13) if m not in cov]
        if missing:
            ctx.a("HIANYZO_SZAMLA", f"{tip}: {', '.join(str(m) + '. hó' for m in missing)}")
            filled = _fill_missing(final, missing, ctx, field, tip, egyseg_out)
            if filled is not None:
                total += filled
            else:
                qid = f"HIANY_{tip}"
                val = answers.get(qid)
                ctx.kerdesek.append({
                    "id": qid, "mezok": [field],
                    "kerdes": f"Hiányzik a(z) {', '.join(str(m) + '.' for m in missing)} havi {tip.replace('_', ' ')} számla, és a mérőállásokból sem pótolható. Mennyi volt a fogyasztás ebben az időszakban ({egyseg_out})?",
                    "tipus": "szam", "mertekegyseg": egyseg_out, "valasz": val,
                })
                if val is not None:
                    total += float(val)
                    ctx.s(field, "tulajdonosi válasz", f"Hiányzó időszak fogyasztása (a cégvezető megadta): {val} {egyseg_out}", float(val), egyseg_out)
                else:
                    ctx.warn[field] = "Hiányzó számla – adja meg a fogyasztást a Kérdések lépésben."
    return total, series


def _fill_missing(final: list[Tetel], missing: list[int], ctx: Ctx, field: str, tip: str, egyseg_out: str):
    """Hiányzó hónap pótlása a szomszédos számlák mérőállásaiból (modszertan.md)."""
    added = 0.0
    for m in missing:
        start = date(TARGYEV, m, 1)
        prev = [t for t in final if t.veg and t.veg < start and t.zaro is not None]
        nxt = [t for t in final if t.kezdet and t.kezdet > start and t.nyito is not None]
        if not prev or not nxt:
            return None
        p = max(prev, key=lambda t: t.veg)
        n = min(nxt, key=lambda t: t.kezdet)
        diff = n.nyito - p.zaro
        if diff < 0:
            return None
        if tip == "foldgaz":
            # a mérő m³-ben mér: átváltás a szomszédos számlák kWh/m³ arányával
            ratios = [t.mennyiseg / (t.zaro - t.nyito) for t in (p, n) if t.egyseg == "kWh" and t.zaro and t.nyito and t.zaro > t.nyito]
            if not ratios:
                return None
            diff = diff * sum(ratios) / len(ratios)
        added += diff
        ctx.s(field, f"{p.doc} + {n.doc}",
              f"Hiányzó {m}. havi számla pótolva a mérőállásokból: {fmt_hu(n.nyito, 0)} (következő nyitó) − {fmt_hu(p.zaro, 0)} (előző záró) = {fmt_hu(diff, 0)} {egyseg_out}",
              diff, egyseg_out)
    return added


# ------------------------------------------------------------------ üzemanyag


def _fuel_scan_local(d: Doc, items: list[Tetel], bad: list[str], ctx: Ctx,
                     plates: set[str]) -> tuple[list[Tetel], list[str]]:
    """AI nélküli, szavazásos táblázat-OCR; ha bármely sora bizonytalan, a soronkénti OCR eredménye marad."""
    try:
        rows = fuel_scan_rows(d.path)
    except ValueError as e:
        ctx.s("E05", d.rel, f"Táblázatos helyi OCR nem volt egyértelmű ({e}); soronkénti OCR-t használtunk")
        return items, bad
    # a táblázat-OCR nem olvas rendszámot: a flottaellenőrzéshez a soronkénti OCR rendszámai maradnak
    plates.update(t.rendszam for t in items if t.rendszam and t.tipus != "nem_uzemanyag")
    dated = re.search(r"(20\d{2})[-_.](\d{2})", Path(d.rel).name)
    nap = date(int(dated[1]), int(dated[2]), 1) if dated and 1 <= int(dated[2]) <= 12 else None
    tetelek = [
        Tetel(d.rel, kind, q, "l", f"szkennelt sor: {kind} {fmt_hu(q, 2)} l", nap, nap,
              extra={"helyi_ocr_szavazas": True})
        for kind, q in rows
    ]
    return tetelek, []


def fuel(docs: list[Doc], ctx: Ctx, fleet_plates: set[str], use_llm: bool) -> dict:
    tot = defaultdict(float)
    plates = set()
    monthly = defaultdict(float)
    fdocs = [d for d in docs if d.tipus == "uzemanyag"]
    llm_rows = {}
    if use_llm:
        # szkennelt oldalak párhuzamosan a nyelvi modellhez (csak ha be van kapcsolva)
        from concurrent.futures import ThreadPoolExecutor
        scans = [d for d in fdocs if d.szkennelt]
        with ThreadPoolExecutor(4) as ex:
            ctx0 = contextvars.copy_context()  # az engedély és a napló a szálakban is érvényes
            for d, rows in zip(scans, ex.map(lambda d: ctx0.copy().run(llm.fuel_lines_from_image, d, ["*"]), scans)):
                llm_rows[d.rel] = rows
    key = lambda t: (round(t.extra.get("osszeg") or 0), round(t.mennyiseg, 2))
    parsed = {}
    for d in fdocs:
        items, bad = parse_fuel(d)
        lr = llm_rows.get(d.rel) or []
        if d.szkennelt and lr:
            # ha van AI-kiolvasás, azt használjuk (a kód ellenőrzi: mennyiség × egységár = összeg); a helyi OCR csak tartalék
            items, bad = lr, []
        elif d.szkennelt and d.ext in IMG_EXT:
            items, bad = _fuel_scan_local(d, items, bad, ctx, plates)
        parsed[d.rel] = (items, bad)
    # szkennelt kivonat: ha kevesebb tranzakciót olvastunk, mint amennyit a kivonat jelez, újrapróbálkozás (max 2×)
    if use_llm:
        groups = defaultdict(list)
        for d in fdocs:
            if d.szkennelt:
                groups[re.sub(r"_SZKENNELT.*|_\d+\.oldal.*", "", d.rel)].append(d)
        for g, gd in groups.items():
            decl = next((declared_count(d.text) for d in gd if declared_count(d.text)), None)
            for attempt in (1, 2):
                have = sum(len(parsed[d.rel][0]) for d in gd)
                if not decl or have >= decl:
                    break
                for d in gd:
                    if any(t.extra.get("helyi_ocr_szavazas") for t in parsed[d.rel][0]):
                        continue  # a helyi táblázat-OCR teljes oldalt ad; az AI-sorok mellé téve duplán számolnánk
                    extra = llm.fuel_lines_from_image(d, ["*"], attempt=attempt)
                    seen = {key(t) for t in parsed[d.rel][0]}
                    parsed[d.rel] = (parsed[d.rel][0] + [t for t in extra if key(t) not in seen], [])
            have = sum(len(parsed[d.rel][0]) for d in gd)
            if decl:
                ctx.s("E05", g, f"Szkennelt kivonat: a kivonat szerint {decl} tranzakció, kiolvasva {have}")
                if have != decl:
                    ctx.warn["E05"] = f"A szkennelt kivonatból {have} tranzakciót olvastunk ki a jelzett {decl} helyett – ellenőrizze."
    for d in fdocs:
        if d.szkennelt:
            ctx.a("SZKENNELT_DOKUMENTUM", d.rel)
        items, bad = parsed[d.rel]
        masik_ev = nem_olvashato = 0
        if bad:
            ctx.warn.setdefault("E05", f"{len(bad)} tranzakciós sort nem sikerült kiolvasni: {d.rel}")
            for b in bad:
                ctx.s("E05", d.rel, f"NEM OLVASHATÓ SOR (ellenőrizze): {b}")
                if ismert := unparsed_fuel_row(b):
                    nap, mennyiseg_olvashato = ismert
                    if nap.year != TARGYEV:
                        masik_ev += 1
                    elif not mennyiseg_olvashato:
                        nem_olvashato += 1
        per = defaultdict(float)
        darab = defaultdict(int)
        for t in items:
            if t.kezdet and t.kezdet.year != TARGYEV:
                if t.tipus != "nem_uzemanyag":
                    masik_ev += 1
                continue
            if t.tipus == "nem_uzemanyag":
                ctx.a("NEM_UZEMANYAG_TETEL", t.doc)
                continue
            if t.rendszam:
                plates.add(t.rendszam)
            tot[t.tipus] += t.mennyiseg
            per[t.tipus] += t.mennyiseg
            darab[t.tipus] += 1
            if t.kezdet:
                monthly[(t.tipus, t.kezdet.month)] += t.mennyiseg
        if masik_ev or nem_olvashato:
            okok = []
            if masik_ev:
                okok.append(f"{masik_ev} másik évre esik")
            if nem_olvashato:
                okok.append(f"{nem_olvashato} mennyisége nem olvasható")
            ctx.jelzesek.append({
                "kod": "UZEMANYAG_KIMARADT_TETEL",
                "dokumentum": d.rel,
                "leiras": f"{masik_ev + nem_olvashato} felismert üzemanyag-tétel kimaradt a számításból ({', '.join(okok)}). "
                          "Ellenőrizze a kivonatot. Ha tárgyévi tétel hiányzik, töltse fel a javított kivonatot, "
                          "majd indítsa újra a feldolgozást.",
            })
        # forrás: dokumentumonként összesítve
        for k, v in per.items():
            fld = {"gazolaj": "E05", "benzin": "E06", "lpg_l": "E07"}.get(k)
            if fld:
                ocr = " (szkennelt, helyi OCR + mennyiség×egységár=összeg ellenőrzés)" if d.szkennelt else ""
                ctx.s(fld, d.rel, f"{darab[k]} tankolás, összesen {fmt_hu(v, 2)} liter{ocr}", round(v, 4), "l")
        decl = declared_count(d.text)
        if decl and decl != len(items) and not d.szkennelt and not any(x.szkennelt for x in fdocs if x.rel != d.rel and x.rel.split("_SZKENNELT")[0] == d.rel.split("_SZKENNELT")[0]):
            ctx.warn.setdefault("E05", f"A kivonat {decl} tranzakciót jelez, {len(items)}-t olvastunk ki: {d.rel}")
    if fleet_plates:
        extra = sorted(p for p in plates if p not in fleet_plates)
        if extra:
            ctx.a("FLOTTA_VALTOZAS", "Kártyás tankolás a flottalistán nem szereplő járműre: " + ", ".join(extra))
    return {"liter": dict(tot), "monthly": dict(monthly)}


# ------------------------------------------------------------------ fő függvény


def _cegadatok(base: Path) -> dict:
    for p in base.rglob("*.json"):
        if "cegadat" in p.name.lower():
            return json.loads(p.read_text(encoding="utf-8"))
    return {}


_VEVO_SOR = re.compile(r"^\s*(?:Vevő|Ügyfél|Vevő neve|Felhasználó)\s*:?\s+(.+?)\s*$", re.M)


def _cegnev_szamlakbol(docs) -> dict:
    """A számlák/kivonatok „Vevő” / „Ügyfél” sorából a leggyakoribb cégnév (a cím levágva)."""
    nevek: Counter = Counter()
    for d in docs:
        if not d.text or not d.rel.replace("\\", "/").lower().startswith("szamlak/"):
            continue
        m = _VEVO_SOR.search(d.text)
        if m:
            nev = re.split(r",\s*\d{4}\s", m.group(1))[0].strip(" ,;")
            if nev:
                nevek[nev] += 1
    if not nevek:
        return {}
    nev, db = nevek.most_common(1)[0]
    return {"cegnev": nev, "szamlak": db}


def _azonosito(base: Path, ceg: dict) -> str:
    m = re.match(r"(\d{2})", base.name)
    if m:
        return m.group(1)
    for c in MEZOK.get("cegek", []):
        if _norm(c["cegnev"]) == _norm(ceg.get("cegnev", "")):
            return c["azonosito"]
    return ceg.get("azonosito", "04")


def _bool(v):
    if isinstance(v, bool):
        return v
    if v is None:
        return None
    s = _norm(str(v)).strip()
    if s in ("igen", "true", "1", "i", "yes"):
        return True
    if s in ("nem", "false", "0", "n", "no"):
        return False
    return None


def kiugro(series: dict[str, list[tuple[str, float, str]]], ctx: Ctx):
    """Kiugró havi érték: a sorozat mediánjának 2,2-szerese fölött vagy 0,35-szöröse alatt (legalább 6 elemű sorozatnál)."""
    for name, vals in series.items():
        xs = [v for _, v, _ in vals if v > 0]
        if len(xs) < 6:
            continue
        med = statistics.median(xs)
        for label, v, doc in vals:
            if v > 2.2 * med or (v > 0 and v < 0.35 * med):
                ctx.a("KIUGRO_ERTEK", f"{name} – {label}: {fmt_hu(v, 0)} (medián {fmt_hu(med, 0)}) – {doc}")


def run(company_dir: str, answers: dict | None = None, use_llm: bool | None = None, ai: "llm.AIKornyezet | None" = None) -> dict:
    """use_llm: a felhasználó engedélyezte-e az AI-kiolvasást (alapból NEM; None → ESG_AI_ENGEDELY=1 környezeti változó).
    ai: opcionális AI-környezet (munkamenetenkénti gyorsítótár, adatkezelési napló)."""
    if use_llm is None:
        use_llm = os.environ.get("ESG_AI_ENGEDELY") == "1"
    k = ai or llm.AIKornyezet()
    k.engedely = bool(use_llm) and llm.konfiguralt()
    with llm.engedely(k):
        return _run(company_dir, answers, k.engedely)


def _run(company_dir: str, answers: dict | None, use_llm: bool) -> dict:
    base = Path(company_dir)
    answers = {k: v for k, v in (answers or {}).items() if v is not None and v != ""}
    osszes_doc = load_docs(base)
    ceg = _cegadatok(base)
    ctx = Ctx()
    docs = excel_tobbszoros(osszes_doc, ctx)
    V: dict[str, float | int | bool | None] = {}

    # ---- flotta
    fleet = set()
    for d in docs:
        if d.tipus == "flotta" and d.ext in (".xlsx", ".xlsm"):
            r = rows_with_header(d.path, ["rendsz"])
            if r:
                _, heads, rows, _ = r
                for row in rows:
                    p = col(row, "rendsz")
                    if p:
                        fleet.add(str(p).strip())
                    st = " ".join(str(v) for v in row.values() if v is not None)
                    if re.search(r"eladva|eladás|selejt|megszűn|forgalomból|új beszerzés|beszerezve 2025|2025-\d\d-\d\d", st, re.I) and col(row, "eladva", "kivon", "megszun", "eladas", "megjegyz"):
                        ctx.a("FLOTTA_VALTOZAS", f"{d.rel}: {p}")

    # ---- villamos energia, földgáz, távhő, víz
    el, el_ser = utility(docs, "villamos_energia", ctx, "E01", answers)
    gas, gas_ser = utility(docs, "foldgaz", ctx, "E03", answers)
    dh, dh_ser = utility(docs, "tavho", ctx, "E04", answers)
    water, _ = utility(docs, "viz", ctx, "V01", answers, egyseg_out="m³")
    zold_kwh = sum(s["v"] for s in el_ser if s["t"].zold)

    # ---- napelem
    solar_self = 0.0
    solar_ser = []
    for d in docs:
        if d.tipus == "napelem" and d.ext in (".xlsx", ".xlsm"):
            r = rows_with_header(d.path, ["helyben"]) or rows_with_header(d.path, ["termel"])
            if not r:
                continue
            _, heads, rows, first = r
            for i, row in enumerate(rows):
                h = col(row, "helyben")
                if h is None:
                    prod, fed = num(col(row, "megtermelt", "termelt")), num(col(row, "betáplált", "betaplalt"))
                    h = (prod or 0) - (fed or 0) if prod is not None else None
                h = num(h)
                if h is None:
                    continue
                solar_self += h
                solar_ser.append((str(col(row, "hónap", "honap") or i + 1), h, d.rel))
                fed = num(col(row, "betáplált", "betaplalt"))
                if fed is not None:
                    solar_ser_fed = solar_ser  # noqa
            ctx.s("E02", d.rel, f"Helyben felhasznált napelemes termelés, {len(solar_ser)} hónap összesen {fmt_hu(solar_self, 0)} kWh (a hálózatba betáplált nem számít)", solar_self, "kWh")
            # kiugró betáplálás / termelés
            r2 = rows_with_header(d.path, ["betáplált"]) or rows_with_header(d.path, ["betaplalt"])
            if r2:
                ser = [(str(col(rr, "hónap", "honap")), num(col(rr, "betáplált", "betaplalt")) or 0, d.rel) for rr in r2[2]]
                kiugro({"napelem betáplálás": ser}, ctx)

    # ---- üzemanyag és PB
    fu = fuel(docs, ctx, fleet, use_llm)
    lit = fu["liter"]
    lpg_kg = 0.0
    lpg_l = lit.get("lpg_l", 0.0)
    for d in docs:
        if d.tipus == "pb_gaz":
            if d.szkennelt:
                ctx.a("SZKENNELT_DOKUMENTUM", d.rel)
            for t in parse_pb(d):
                share = year_share(t.kezdet, t.veg) if t.kezdet and t.veg else 1.0
                if t.kezdet and t.veg and crosses_year(t.kezdet, t.veg):
                    ctx.a("IDOSZAK_ATNYULIK", t.doc)
                if t.extra.get("palack"):
                    ctx.a("MERTEKEGYSEG_DARAB_KG", t.doc)
                if t.tipus == "lpg_kg":
                    lpg_kg += t.mennyiseg * share
                    det = f"{fmt_hu(t.extra['db'], 0)} palack × {fmt_hu(t.extra['kg_per_db'], 1)} kg = {fmt_hu(t.mennyiseg, 1)} kg" if t.extra.get("palack") else f"{fmt_hu(t.mennyiseg, 1)} kg"
                    ctx.s("E07", t.doc, f"{t.reszlet} → {det}", t.mennyiseg * share, "kg")
                else:
                    lpg_l += t.mennyiseg * share
                    ctx.s("E07", t.doc, t.reszlet, t.mennyiseg * share, "l")

    # ---- NAV Online Számla export (opcionális, csak ha van ilyen XML a cég mappájában)
    navf = nav.nav_fajlok(base)
    if navf:
        pdf_szamlak = {t["t"].szamlaszam for t in el_ser + gas_ser + dh_ser if t["t"].szamlaszam}
        for d in docs:
            if d.tipus == "pb_gaz":
                pdf_szamlak |= {t.szamlaszam for t in parse_pb(d) if t.szamlaszam}
        tetelek = []
        for p in navf:
            try:
                tetelek += nav.nav_tetelek(p)
            except ValueError as e:
                ctx.warn["E08"] = f"A NAV-export nem olvasható ({p.name}): {e}"
        _, kept, dup = nav.osszesit(tetelek, pdf_szamlak)
        mezo = {"gazolaj": "E05", "benzin": "E06", "lpg_kg": "E07", "lpg_l": "E07", "foldgaz": "E03", "villamos_energia": "E01"}
        for t in dup:
            ctx.s(mezo.get(t["tipus"], "E08"), t["forras"], f"{t['leiras']} – már szerepel a PDF-számlák között (azonos számlaszám), nem számoltuk újra")
        for t in kept:
            q = float(t["mennyiseg"])
            if t["tipus"] in ("gazolaj", "benzin"):
                lit[t["tipus"]] = lit.get(t["tipus"], 0.0) + q
            elif t["tipus"] == "lpg_kg":
                lpg_kg += q
            elif t["tipus"] == "lpg_l":
                lpg_l += q
            elif t["tipus"] == "foldgaz":
                gas += q
            elif t["tipus"] == "villamos_energia":
                el += q
            ctx.s(mezo[t["tipus"]], t["forras"], f"{t['leiras']}: {fmt_hu(q, 2)} {t['egyseg']}" + (f" ({t['atvaltas']})" if t.get("atvaltas") else ""), q, t["egyseg"])

    # ---- kiugró havi értékek (közművek)
    def ser(xs):
        return [(f"{s['t'].kezdet:%Y-%m}" if s["t"].kezdet else "?", s["v"], s["t"].doc) for s in xs if s["t"].kezdet and (s["t"].veg - s["t"].kezdet).days <= 35]
    kiugro({"villamos energia": ser(el_ser)}, ctx)
    fm = defaultdict(list)
    for (k, m), v in fu["monthly"].items():
        fm[k].append((f"2025-{m:02d}", v, "üzemanyag-kivonatok"))
    kiugro({f"üzemanyag ({k})": v for k, v in fm.items()}, ctx)

    # ---- energia mezők (MWh)
    diesel_kwh = lit.get("gazolaj", 0.0) * F["gazolaj"]["kwh"]
    petrol_kwh = lit.get("benzin", 0.0) * F["benzin"]["kwh"]
    lpg_kwh = lpg_kg * F["lpg_kg"]["kwh"] + lpg_l * F["lpg_l"]["kwh"]
    V["E01"] = el / 1000
    V["E02"] = solar_self / 1000
    V["E03"] = gas / 1000
    V["E04"] = dh / 1000
    V["E05"] = diesel_kwh / 1000
    V["E06"] = petrol_kwh / 1000
    V["E07"] = lpg_kwh / 1000
    Q = {"el": el, "zold": zold_kwh, "solar": solar_self, "gas": gas, "dh": dh, "gazolaj": lit.get("gazolaj", 0.0),
         "benzin": lit.get("benzin", 0.0), "lpg_kg": lpg_kg, "lpg_l": lpg_l}
    ctx.keplet.update({
        "E01": "Σ villamosenergia-számlák kWh (átnyúló időszaknál a 2025-re eső napok arányában, helyesbítővel, hiányzó hónap mérőállásból) ÷ 1000",
        "E02": "Σ napelemes termelés helyben felhasznált része (kWh) ÷ 1000",
        "E03": "Σ földgázszámlák elszámolt energiája kWh-ban (MJ ÷ 3,6; m³ × hőérték ÷ 3,6) ÷ 1000",
        "E04": "Σ távhő GJ × 277,78 kWh/GJ ÷ 1000",
        "E05": f"Σ gázolaj liter × {F['gazolaj']['kwh']} kWh/l ÷ 1000 (AdBlue, mosás stb. nélkül)",
        "E06": f"Σ benzin liter × {F['benzin']['kwh']} kWh/l ÷ 1000",
        "E07": f"PB/LPG: kg × {F['lpg_kg']['kwh']} kWh/kg (palack = 11,5 kg) + liter × {F['lpg_l']['kwh']} kWh/l, ÷ 1000",
        "E08": "E01 + E02 + E03 + E04 + E05 + E06 + E07",
        "E09": "saját napelemes felhasználás + származási garanciával igazolt zöldáram",
        "E10": "E08 − E09",
        "E11": "E09 ÷ E08 × 100",
    })
    for k, l in (("E05", "gazolaj"), ("E06", "benzin")):
        if lit.get(l):
            ctx.s(k, "összesen", f"{fmt_hu(lit[l], 2)} liter × {F[l]['kwh']} kWh/l = {fmt_hu(lit[l] * F[l]['kwh'], 1)} kWh", lit[l], "l")
    for k in ("E08", "E10", "E11"):
        ctx.s(k, "számított", ctx.keplet[k])
    if zold_kwh:
        ctx.s("E09", "villamosenergia-számlák", f"Származási garanciával igazolt zöldáram: {fmt_hu(zold_kwh, 0)} kWh", zold_kwh, "kWh")
    if solar_self:
        ctx.s("E09", "napelem", f"Saját napelemes felhasználás: {fmt_hu(solar_self, 0)} kWh", solar_self, "kWh")

    # ---- kibocsátás (tCO2e)
    rev = num(ceg.get("netto_arbevetel_mft"))
    ctx.keplet.update({
        "G01": f"(földgáz kWh × {F['foldgaz']['kgco2e']} + gázolaj l × {F['gazolaj']['kgco2e']} + benzin l × {F['benzin']['kgco2e']} + PB kg × {F['lpg_kg']['kgco2e']} + LPG l × {F['lpg_l']['kgco2e']}) ÷ 1000",
        "G02": f"(hálózati villamos kWh × {F['villamos_halozat']['kgco2e']} + távhő kWh × {F['tavho']['kgco2e']}) ÷ 1000 – helyalapú, a zöldáram nem csökkenti",
        "G03": "G01 + G02",
        "G04": "G03 ÷ nettó árbevétel (millió Ft)",
    })
    ctx.s("G01", "emissziós tényezők", f"földgáz {fmt_hu(gas, 0)} kWh, gázolaj {fmt_hu(lit.get('gazolaj', 0), 2)} l, benzin {fmt_hu(lit.get('benzin', 0), 2)} l, PB {fmt_hu(lpg_kg, 1)} kg")
    ctx.s("G02", "emissziós tényezők", f"hálózati villamos energia {fmt_hu(el, 1)} kWh, távhő {fmt_hu(dh, 1)} kWh")
    ctx.s("G03", "számított", "G01 + G02")
    if rev:
        ctx.s("G04", "00_cegadatok.json", f"Nettó árbevétel: {fmt_hu(rev, 1)} millió Ft", rev, "millió Ft")
    else:
        ctx.warn["G04"] = "Nincs nettó árbevétel a cégadatokban."

    # ---- telephely
    tel = ceg.get("telephelyek") or []
    t01 = sum(num(t.get("osszterulet_m2")) or 0 for t in tel) if tel else None
    t02 = sum(num(t.get("burkolt_beepitett_terulet_m2")) or 0 for t in tel) if tel else None
    for fid, val, lab in (("T01", t01, "összterület"), ("T02", t02, "beépített/burkolt terület")):
        if val:
            V[fid] = int(round(val))
            ctx.s(fid, "00_cegadatok.json", f"Telephely(ek) {lab}: {fmt_hu(val, 0)} m²", val, "m²")
        else:
            a = answers.get(fid)
            ctx.kerdesek.append({"id": fid, "mezok": [fid], "kerdes": f"Mekkora a telephely(ek) {lab}e négyzetméterben?", "tipus": "egesz", "mertekegyseg": "m²", "valasz": a})
            V[fid] = int(num(a)) if a is not None else None
            if a is not None:
                ctx.s(fid, "tulajdonosi válasz", f"A cégvezető megadta: {a} m²", a, "m²")
    ctx.keplet["T01"] = "a telephelyek összterülete (cégadatok)"
    ctx.keplet["T02"] = "a telephelyek beépített/burkolt területe (cégadatok)"
    ctx.keplet["V01"] = "Σ víziközmű-számlák vízfogyasztása (m³), átnyúló időszaknál napok arányában"
    V["V01"] = int(round(water)) if water is not None else None
    # V01 egész mező; a pontos érték kerekítése

    # ---- hulladék
    waste(docs, ctx, V)
    # ---- munkaerő
    workforce(docs, ctx, V)
    accidents(docs, ctx, V)

    # ---- kérdések (amit dokumentumból nem lehet tudni)
    for qid, flds, q, tip, unit in KERDESEK:
        a = answers.get(qid)
        ctx.kerdesek.append({"id": qid, "mezok": flds, "kerdes": q, "tipus": tip, "mertekegyseg": unit, "valasz": a})
        if tip == "igen_nem":
            V[qid] = _bool(a)
        elif tip == "egesz":
            V[qid] = int(num(a)) if a is not None else None
        else:
            V[qid] = num(a) if a is not None else None
        if a is not None:
            ctx.s(qid, "tulajdonosi válasz", f"{q} → {('igen' if V[qid] else 'nem') if tip == 'igen_nem' else a}")
        ctx.keplet[qid] = "a cégvezető válasza a hiánypótló kérdésre"

    # ---- kézi felülbírálások: először az ALAPértékek, utána a származtatott mezők újraszámolása (derive)
    Q.update({"rev": rev, "m_nyito": V.pop("_m_nyito", None), "orak": V.pop("_orak", None)})
    fb = {k: v for k, v in (answers.get("_felulbiralas") or {}).items() if isinstance(v, dict) and "ertek" in v}
    eredeti = derive(dict(V), dict(Q))
    for k, v in fb.items():
        if k not in SZARMAZTATOTT:
            _felulbiral_alap(V, Q, k, v["ertek"])
    V = derive(V, Q)
    for k, v in fb.items():
        if k in SZARMAZTATOTT:  # származtatott mező kézi felülírása: megengedett, de jelöljük
            V[k] = v["ertek"]
    kezi = {}
    for k, v in fb.items():
        if not any(m["id"] == k for m in MEZOK["mezok"]):
            continue
        jel = " (számított mező – a képlet helyett kézi érték)" if k in SZARMAZTATOTT else ""
        ctx.s(k, "kézzel módosítva", f"kézzel módosítva – {v.get('indok', '')}{jel} (eredeti érték: {_sz(eredeti.get(k))}"
              + (f"; {v['ido']}" if v.get("ido") else "") + ")", v["ertek"])
        kezi[k] = {"eredeti_ertek": eredeti.get(k), "indok": v.get("indok", ""), "szarmaztatott": k in SZARMAZTATOTT}
    if fb:
        for k in SZARMAZTATOTT:
            if k not in fb and V.get(k) != eredeti.get(k):
                ctx.s(k, "újraszámolva", f"A kézi módosítás után újraszámolva ({ctx.keplet.get(k, '')}); korábbi érték: {_sz(eredeti.get(k))}")

    return _result(base, ceg, osszes_doc, V, ctx, use_llm, kezi)  # a kihagyott másolatok is látszanak a dokumentumlistában


# ------------------------------------------------------------------ származtatott mezők

SZARMAZTATOTT = ("E08", "E09", "E10", "E11", "G01", "G02", "G03", "G04", "H03", "H07", "M04", "M10", "S04")


def _sz(v) -> str:
    if v is None:
        return "nincs"
    if isinstance(v, bool):
        return "igen" if v else "nem"
    return fmt_hu(v, 3) if isinstance(v, float) else str(v)


def _felulbiral_alap(V: dict, Q: dict, k: str, ertek) -> None:
    """Kézi alapérték beírása; az energia-mezőknél a mögöttes mennyiséget (kWh, liter, kg) is igazítjuk."""
    V[k] = ertek
    if ertek is None or isinstance(ertek, bool):
        return
    x = float(ertek)
    if k == "E01":
        Q["el"] = x * 1000
    elif k == "E02":
        Q["solar"] = x * 1000
    elif k == "E03":
        Q["gas"] = x * 1000
    elif k == "E04":
        Q["dh"] = x * 1000
    elif k == "E05":
        Q["gazolaj"] = x * 1000 / F["gazolaj"]["kwh"]
    elif k == "E06":
        Q["benzin"] = x * 1000 / F["benzin"]["kwh"]
    elif k == "E07":
        regi = (Q["lpg_kg"] * F["lpg_kg"]["kwh"] + Q["lpg_l"] * F["lpg_l"]["kwh"]) / 1000
        if regi > 0:
            Q["lpg_kg"] *= x / regi
            Q["lpg_l"] *= x / regi
        else:
            Q["lpg_kg"], Q["lpg_l"] = x * 1000 / F["lpg_kg"]["kwh"], 0.0
    elif k == "S03":
        Q["orak"] = x


def derive(V: dict, Q: dict) -> dict:
    """A származtatott mezők kiszámítása az alapértékekből (V) és a mögöttes mennyiségekből (Q).

    Kézi módosítás után is ez fut, így az összegek, arányok és kibocsátások mindig a javított értékekből jönnek.
    """
    V["E08"] = sum(V.get(k) or 0.0 for k in ("E01", "E02", "E03", "E04", "E05", "E06", "E07"))
    V["E09"] = (Q["solar"] + Q["zold"]) / 1000
    V["E10"] = V["E08"] - V["E09"]
    V["E11"] = (V["E09"] / V["E08"] * 100) if V["E08"] else 0.0
    s1 = (Q["gas"] * F["foldgaz"]["kgco2e"] + Q["gazolaj"] * F["gazolaj"]["kgco2e"] + Q["benzin"] * F["benzin"]["kgco2e"]
          + Q["lpg_kg"] * F["lpg_kg"]["kgco2e"] + Q["lpg_l"] * F["lpg_l"]["kgco2e"]) / 1000
    s2 = (Q["el"] * F["villamos_halozat"]["kgco2e"] + Q["dh"] * F["tavho"]["kgco2e"]) / 1000
    V["G01"], V["G02"], V["G03"] = s1, s2, s1 + s2
    V["G04"] = (s1 + s2) / Q["rev"] if Q.get("rev") else 0.0
    if V.get("H01") is not None:
        tot = V["H01"] or 0.0
        V["H03"] = tot - (V.get("H02") or 0.0)
        V["H07"] = (V.get("H04") or 0.0) / tot * 100 if tot else 0.0
    if V.get("M01") is not None and Q.get("m_nyito") is not None:
        ye = V["M01"]
        V["M04"] = (V.get("M03") or 0) / ye * 100 if ye else 0.0
        avg = (Q["m_nyito"] + ye) / 2
        V["M10"] = (V.get("M09") or 0) / avg * 100 if avg else 0.0
    if V.get("S01") is not None:
        h = Q.get("orak") or 0.0
        V["S04"] = V["S01"] / h * 1_000_000 if h else 0.0
    return V


# ------------------------------------------------------------------ hulladék, HR, baleset


def waste(docs: list[Doc], ctx: Ctx, V: dict):
    tot = haz = rec = r1 = disp = 0.0
    n = 0
    files = []
    for d in docs:
        if d.tipus != "hulladek" or d.ext not in (".xlsx", ".xlsm"):
            continue
        r = rows_with_header(d.path, ["mennyis"])
        if not r:
            continue
        _, heads, rows, first = r
        files.append(d.rel)
        for row in rows:
            q = num(col(row, "mennyis"))
            if q is None:
                continue
            dt = any_date(col(row, "dátum", "datum", "átadás"))
            if dt and dt.year != TARGYEV:
                continue
            u = _norm(str(col(row, "mértékegys", "mertekegys", "egység") or "kg"))
            if u.startswith("t"):
                ctx.a("MERTEKEGYSEG_TONNA", d.rel)
                t = q
            elif u.startswith("g") and not u.startswith("kg"):
                t = q / 1_000_000
            else:
                t = q / 1000
            code = str(col(row, "hulladékkód", "hulladekkod", "hak", "kód") or "")
            vesz = "*" in code or _norm(str(col(row, "veszélyes", "veszelyes") or "")) == "igen"
            kez = str(col(row, "kezelési kód", "kezelesi kod", "kezelés kód") or "").strip().upper().replace(" ", "")
            tot += t
            n += 1
            if vesz:
                haz += t
            m = re.match(r"([RD])(\d+)", kez)
            if m:
                k, i = m.group(1), int(m.group(2))
                if k == "R" and i == 1:
                    r1 += t
                elif k == "R" and 2 <= i <= 11:
                    rec += t
                elif k == "D":
                    disp += t
    V["H01"], V["H02"], V["H03"] = tot, haz, tot - haz
    V["H04"], V["H05"], V["H06"] = rec, r1, disp
    V["H07"] = rec / tot * 100 if tot else 0.0
    for f in files:
        ctx.s("H01", f, f"{n} átadási tétel, összesen {fmt_hu(tot, 3)} t (kg ÷ 1000)", tot, "t")
        ctx.s("H02", f, f"Csillaggal (*) jelölt hulladékkódok: {fmt_hu(haz, 3)} t", haz, "t")
        ctx.s("H03", f, "H01 − H02", tot - haz, "t")
        ctx.s("H04", f, f"R2–R11 kezelési kód: {fmt_hu(rec, 3)} t", rec, "t")
        ctx.s("H05", f, f"R1 kezelési kód: {fmt_hu(r1, 3)} t", r1, "t")
        ctx.s("H06", f, f"D kezelési kódok: {fmt_hu(disp, 3)} t", disp, "t")
        ctx.s("H07", f, "H04 ÷ H01 × 100")
    ctx.keplet.update({"H01": "Σ átadott hulladék (t)", "H02": "Σ veszélyes (*-os kód)", "H03": "H01 − H02", "H04": "Σ R2–R11", "H05": "Σ R1", "H06": "Σ D-kódok", "H07": "H04 ÷ H01 × 100"})


def _emp_rows(docs):
    for d in docs:
        if d.tipus in ("hr",) and d.ext in (".xlsx", ".xlsm"):
            r = rows_with_header(d.path, ["nem", "belép"])
            if r:
                return d, r
    return None, None


def workforce(docs: list[Doc], ctx: Ctx, V: dict):
    d, r = _emp_rows(docs)
    if not r:
        for k in ("M01", "M02", "M03", "M04", "M05", "M06", "M07", "M08", "M09", "M10", "J01", "J02", "J03", "J04", "J05", "J06"):
            V[k] = None
            ctx.warn[k] = "Nincs bérszámfejtési/létszám-összesítő."
        return
    _, heads, rows, first = r
    emps = []
    for row in rows:
        nem = _norm(str(col(row, "nem") or ""))
        if nem not in ("no", "ferfi", "n", "f", "nő", "férfi"):
            if not nem:
                continue
        be = any_date(col(row, "belép", "belep"))
        ki = any_date(col(row, "kilép", "kilep"))
        emps.append({
            "id": col(row, "törzs", "torzs", "azonos"), "no": nem.startswith("n"),
            "be": be, "ki": ki, "szerz": _norm(str(col(row, "szerződés", "szerzodes") or "")),
            "ora": num(col(row, "heti")) or 40.0, "ber": num(col(row, "alapbér", "alapber", "bér")) or 0.0,
            "kepz": num(col(row, "képzés", "kepzes")) or 0.0, "kollektiv": _bool(col(row, "kollektív", "kollektiv")),
        })
    def active(e, day):
        return (e["be"] is None or e["be"] <= day) and (e["ki"] is None or e["ki"] >= day)
    # az év végén munkaviszonyban: a kilépés napja még munkaviszony, ha 12.31.
    ye = [e for e in emps if (e["be"] is None or e["be"] <= EV_VEGE) and (e["ki"] is None or e["ki"] > EV_VEGE or e["ki"] == EV_VEGE and False)]
    ye = [e for e in emps if (e["be"] is None or e["be"] <= EV_VEGE) and (e["ki"] is None or e["ki"] > EV_VEGE)]
    opening = [e for e in emps if (e["be"] is None or e["be"] <= EV_ELEJE) and (e["ki"] is None or e["ki"] >= EV_ELEJE)]
    leavers = [e for e in emps if e["ki"] and EV_ELEJE <= e["ki"] <= EV_VEGE]
    men = [e for e in ye if not e["no"]]
    women = [e for e in ye if e["no"]]
    V["M01"], V["M02"], V["M03"] = len(ye), len(men), len(women)
    V["M04"] = len(women) / len(ye) * 100 if ye else 0.0
    V["M05"] = sum(1 for e in ye if "hatarozatlan" in e["szerz"])
    V["M06"] = sum(1 for e in ye if "hatarozott" in e["szerz"] and "hatarozatlan" not in e["szerz"])
    V["M07"] = sum(1 for e in ye if e["ora"] >= 40)
    V["M08"] = sum(1 for e in ye if e["ora"] < 40)
    V["M09"] = len(leavers)
    avg = (len(opening) + len(ye)) / 2
    V["M10"] = len(leavers) / avg * 100 if avg else 0.0
    V["_m_nyito"] = len(opening)
    below = [e for e in ye if e["ber"] < MINIMALBER * e["ora"] / 40 - 1e-9]
    V["J01"] = not below
    if below:
        ctx.a("MINIMALBER_ALATT", f"{d.rel}: " + ", ".join(str(e["id"]) for e in below))
    def hourly(e):
        return e["ber"] / (e["ora"] * 52 / 12)
    mh = statistics.mean(hourly(e) for e in men) if men else 0
    wh = statistics.mean(hourly(e) for e in women) if women else 0
    V["J02"] = (mh - wh) / mh * 100 if mh and women else 0.0
    V["J03"] = sum(1 for e in ye if e["kollektiv"]) / len(ye) * 100 if ye else 0.0
    V["J04"] = statistics.mean(e["kepz"] for e in men) if men else 0.0
    V["J05"] = statistics.mean(e["kepz"] for e in women) if women else 0.0
    V["J06"] = statistics.mean(e["kepz"] for e in ye) if ye else 0.0
    src = d.rel
    ctx.s("M01", src, f"{len(emps)} sorból {len(ye)} fő áll munkaviszonyban 2025.12.31-én (kilépés nélkül vagy később lép ki)", len(ye), "fő")
    ctx.s("M02", src, f"Férfi, év végén: {len(men)} fő", len(men), "fő")
    ctx.s("M03", src, f"Nő, év végén: {len(women)} fő", len(women), "fő")
    ctx.s("M09", src, "Kilépők 2025-ben: " + ", ".join(f"{e['id']} ({e['ki']:%Y.%m.%d.})" for e in leavers), len(leavers), "fő")
    ctx.s("M10", src, f"{len(leavers)} ÷ (({len(opening)} nyitó + {len(ye)} záró) ÷ 2) × 100", V["M10"], "%")
    ctx.s("J01", src, f"Minimálbér {fmt_hu(MINIMALBER, 0)} Ft × heti óra/40; alatta: {len(below)} fő", None)
    ctx.s("J02", src, f"Férfi átlagos órabér {fmt_hu(mh, 1)} Ft, női {fmt_hu(wh, 1)} Ft (órabér = alapbér ÷ (heti óra × 52 ÷ 12))")
    ctx.s("J03", src, f"Kollektív szerződés hatálya alatt: {sum(1 for e in ye if e['kollektiv'])} / {len(ye)} fő")
    for k, lab in (("J04", "férfiak"), ("J05", "nők"), ("J06", "összes")):
        ctx.s(k, src, f"Képzési órák átlaga ({lab}), év végi állomány", V[k], "óra/fő")
    for k in ("M04", "M05", "M06", "M07", "M08"):
        ctx.s(k, src, "év végi állomány alapján (munkaszerződés típusa, heti munkaóra)")
    ctx.keplet.update({
        "M01": "munkaviszonyban 2025.12.31-én", "M02": "férfiak (év vége)", "M03": "nők (év vége)", "M04": "M03 ÷ M01 × 100",
        "M05": "határozatlan idejű szerződés (év vége)", "M06": "határozott idejű szerződés (év vége)",
        "M07": "teljes munkaidő (heti ≥ 40 óra)", "M08": "részmunkaidő (heti < 40 óra)", "M09": "2025-ben kilépők",
        "M10": "kilépők ÷ ((01.01-i + 12.31-i létszám) ÷ 2) × 100", "J01": "minden alapbér ≥ 290 800 Ft × heti óra ÷ 40",
        "J02": "(férfi átl. órabér − női átl. órabér) ÷ férfi átl. órabér × 100", "J03": "kollektív szerződés hatálya alatt ÷ M01 × 100",
        "J04": "férfiak képzési óráinak átlaga", "J05": "nők képzési óráinak átlaga", "J06": "mindenki képzési óráinak átlaga",
    })


def accidents(docs: list[Doc], ctx: Ctx, V: dict):
    hours = 0.0
    hsrc = ""
    for d in docs:
        if d.tipus == "hr" and d.ext in (".xlsx", ".xlsm"):
            r = rows_with_header(d.path, ["ledolgoz"])
            if r:
                _, heads, rows, _ = r
                for row in rows:
                    h = num(col(row, "ledolgoz"))
                    if h is not None:
                        hours += h
                hsrc = d.rel
    n = fatal = 0
    bsrc = ""
    lines = []
    for d in docs:
        if d.tipus == "baleset" and d.ext in (".xlsx", ".xlsm"):
            r = rows_with_header(d.path, ["munkaképtelen"]) or rows_with_header(d.path, ["munkakeptelen"]) or rows_with_header(d.path, ["dátum"])
            if not r:
                continue
            bsrc = d.rel
            for row in r[2]:
                days = num(col(row, "munkaképtelen", "munkakeptelen", "nap"))
                desc = str(col(row, "leírás", "leiras") or "")
                if "elsősegély" in desc.lower() and not days:
                    lines.append(f"Nem baleset (csak elsősegély): {desc}")
                    continue
                dt = any_date(col(row, "dátum", "datum"))
                if dt and dt.year != TARGYEV:
                    continue
                if days is not None and days >= 1:
                    n += 1
                    if _bool(col(row, "halálos", "halalos")):
                        fatal += 1
                    lines.append(f"Baleset {dt}: {desc} ({int(days)} nap)")
                elif days is None and _bool(col(row, "halálos", "halalos")):
                    n += 1
                    fatal += 1
    V["S01"], V["S02"], V["S03"] = n, fatal, int(round(hours))
    V["S04"] = n / hours * 1_000_000 if hours else 0.0
    V["_orak"] = hours
    for l in lines:
        ctx.s("S01", bsrc, l)
    ctx.s("S03", hsrc, f"Havi ledolgozott órák összege: {fmt_hu(hours, 0)} óra", hours, "óra")
    ctx.s("S04", "számított", f"{n} ÷ {fmt_hu(hours, 0)} × 1 000 000")
    ctx.keplet.update({"S01": "legalább 1 nap munkaképtelenséggel járó esetek (az elsősegély nem baleset)", "S02": "halálos balesetek", "S03": "Σ havi ledolgozott órák", "S04": "S01 ÷ S03 × 1 000 000"})


# ------------------------------------------------------------------ eredmény összeállítása


def _result(base: Path, ceg: dict, docs: list[Doc], V: dict, ctx: Ctx, use_llm: bool, kezi: dict | None = None) -> dict:
    kezi = kezi or {}
    azon = _azonosito(base, ceg)
    mezok = []
    ertekek = {}
    forrasok = {}
    for m in MEZOK["mezok"]:
        fid = m["id"]
        v = V.get(fid)
        allapot = "ok"
        if v is None:
            allapot = "kerdes"
        if fid in ctx.warn:
            allapot = "figyelmeztetes"
        if m["tipus"] == "szam":
            out = float(v) if v is not None else 0.0
        elif m["tipus"] == "egesz":
            out = int(round(v)) if v is not None else 0
        else:
            out = bool(v) if v is not None else False
        ertekek[fid] = out
        srcs = ctx.src.get(fid, [])
        forrasok[fid] = " | ".join(f"{s['dokumentum']}: {s['reszlet']}" for s in srcs)[:1500] or ctx.keplet.get(fid, "")
        mezok.append({**{k: m[k] for k in ("id", "megnevezes", "mertekegyseg", "tipus", "tizedes", "hivatkozas") if k in m},
                      "ertek": v, "keplet": ctx.keplet.get(fid, ""), "forrasok": srcs, "allapot": allapot,
                      "megjegyzes": ctx.warn.get(fid, "")})
        if fid in kezi:
            mezok[-1].update({"kezi": True, "allapot": "kezi", "eredeti_ertek": kezi[fid]["eredeti_ertek"],
                              "szarmaztatott_kezi": kezi[fid]["szarmaztatott"],
                              "megjegyzes": f"Kézzel módosítva: {kezi[fid]['indok']}"})
    anomaliak = [{"kod": k, "leiras": ANOMALIA_LEIRAS.get(k, k), "dokumentum": "; ".join(x for x in v if x)} for k, v in ctx.anom.items()]
    szamlakbol = _cegnev_szamlakbol(docs)
    return {
        "ceg": {"azonosito": azon, "cegnev": ceg.get("cegnev") or szamlakbol.get("cegnev") or base.name,
                "szamlak_szerint": szamlakbol, "arbevetel_mft": num(ceg.get("netto_arbevetel_mft")), "adatok": ceg},
        "mezok": mezok,
        "anomaliak": anomaliak + ctx.jelzesek,
        "kerdesek": ctx.kerdesek,
        "dokumentumok": [{"dokumentum": d.rel, "tipus": d.tipus, "feldolgozas": d.feldolgozas, "szkennelt": d.szkennelt} for d in docs],
        "kimenet": {"formatum": "MKIK-ESG-2026", "ceg": azon, "ertekek": ertekek, "anomaliak": sorted(k for k in ctx.anom if k in KATALOGUS_KODOK), "forrasok": forrasok},
        "ai": llm.status(used=use_llm),
    }
