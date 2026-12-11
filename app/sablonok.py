"""Hiányzó szabályzatok – kitöltött, szerkeszthető sablonok (Word, .docx).

Ha a 2. lépésben a cég „Nem”-mel válaszol (vagy még nem válaszolt) a P01–P06 kérdésekre, a
cégadatokból (név, székhely, adószám, telephely, TEÁOR), a számlákból számolt értékekből
(kibocsátási források, hulladék, flotta, létszám) és az ágazati profilból előkészített TERVEZETET
készítünk. A kitöltendő részek [szögletes zárójelben], sárgával kiemelve szerepelnek.

Fontos: a sablon nem helyettesíti a szabályzat elfogadását. A kérdésre adott válasz csak az
ügyvezető általi elfogadás (aláírás, kihirdetés) után változtatható „Igen”-re. A munkavédelmi és a
visszaélés-bejelentési szabályzatot szakemberrel (munkavédelmi szakember, jogász) érdemes véglegesíteni.
"""
from __future__ import annotations

import io
import re
import zipfile
from datetime import date

from docx import Document
from docx.enum.text import WD_COLOR_INDEX
from docx.shared import Pt, RGBColor

from . import osszefoglalo

SABLONOK = {
    "P01": ("Környezetvédelmi szabályzat", "kornyezetvedelmi_szabalyzat"),
    "P02": ("ISO 14001 felkészülési munkalap", "iso14001_felkeszulesi_munkalap"),
    "P03": ("Munkavédelmi szabályzat – tervezet", "munkavedelmi_szabalyzat"),
    "P04": ("Etikai kódex és korrupcióellenes szabályzat", "etikai_kodex"),
    "P05": ("Visszaélés-bejelentési szabályzat", "visszaeles_bejelentesi_szabalyzat"),
    "P06": ("Beszállítói magatartási kódex", "beszallitoi_magatartasi_kodex"),
}


# --------------------------------------------------------------------------- adatok
def _ertek(e: dict) -> dict:
    return {m["id"]: m.get("ertek") for m in e.get("mezok", [])}


def _hu(x, tizedes: int = 1) -> str:
    if x is None:
        return "[nincs adat]"
    s = f"{float(x):,.{tizedes}f}".replace(",", " ").replace(".", ",")
    return s[:-2] if tizedes and s.endswith(",0") else s


def _ceg(e: dict) -> dict:
    c = e.get("ceg") or {}
    a = c.get("adatok") or {}
    ag = e.get("agazat") or {}
    telep = "; ".join(t.get("cim", "") for t in (a.get("telephelyek") or []) if t.get("cim")) or a.get("szekhely", "")
    return {
        "nev": c.get("cegnev") or "[cégnév]",
        "szekhely": a.get("szekhely") or "[székhely]",
        "adoszam": re.sub(r"\s*\(fiktív\)", "", a.get("adoszam") or "") or "[adószám]",
        "telephely": telep or "[telephely]",
        "tevekenyseg": a.get("fo_tevekenyseg_teaor08") or "[fő tevékenység, TEÁOR]",
        "agazat": ag.get("profil_nev", ""),
        "letszam": _ertek(e).get("M01"),
        "targyev": a.get("targyev", 2025),
    }


def kibocsatasi_forrasok(e: dict) -> list[tuple[float, str, str]]:
    """[(t CO2e, mező, közérthető név)] csökkenő sorrendben – ugyanazzal a számítással, mint az összefoglaló."""
    t = osszefoglalo._tenyezok()
    v = _ertek(e)
    ki = []
    for mid, kulcs, _, _ in osszefoglalo.FORRASOK:
        mwh = v.get(mid)
        if isinstance(mwh, (int, float)) and not isinstance(mwh, bool) and mwh > 0 and kulcs in t:
            ki.append((mwh * t[kulcs], mid, FORRAS_NEV[mid]))
    return sorted(ki, reverse=True)


FORRAS_NEV = {"E01": "hálózati villamos energia", "E03": "földgáz", "E04": "távhő",
              "E05": "gázolaj (járművek)", "E06": "benzin (járművek)", "E07": "PB-gáz"}


def elerheto(e: dict) -> list[dict]:
    """Mely szabályzatokhoz ajánlunk sablont: ahol a válasz „Nem” vagy még nincs válasz."""
    v = _ertek(e)
    ki = []
    for mid, (cim, fajl) in SABLONOK.items():
        if v.get(mid) is not True:
            ki.append({"mezo": mid, "cim": cim, "fajlnev": f"{fajl}.docx",
                       "allapot": "nem" if v.get(mid) is False else "nincs_valasz"})
    return ki


# --------------------------------------------------------------------------- Word-segédek
class _Doc:
    def __init__(self, e: dict, cim: str):
        self.e, self.c = e, _ceg(e)
        self.d = Document()
        st = self.d.styles["Normal"]
        st.font.name, st.font.size = "Calibri", Pt(11)
        h = self.d.add_heading(cim, level=0)
        h.runs[0].font.color.rgb = RGBColor(0x06, 0x5F, 0x46)
        p = self.d.add_paragraph()
        r = p.add_run("TERVEZET – az ESG-asszisztens által a cég adataiból előkészített sablon. "
                      "Elfogadás előtt nézze át, a [szögletes zárójeles], sárgával kiemelt részeket töltse ki, "
                      "és szükség esetén kérje szakember véleményét.")
        r.bold, r.font.color.rgb = True, RGBColor(0xB4, 0x23, 0x18)
        t = self.d.add_table(rows=0, cols=2)
        t.style = "Light Grid Accent 1"
        for k, v in (("Cég neve", self.c["nev"]), ("Székhely", self.c["szekhely"]), ("Adószám", self.c["adoszam"]),
                     ("Telephely(ek)", self.c["telephely"]), ("Fő tevékenység", self.c["tevekenyseg"]),
                     ("Létszám", f"{self.c['letszam']} fő" if self.c["letszam"] else "[létszám]"),
                     ("Hatálybalépés", "[ÉÉÉÉ.HH.NN.]"), ("Verzió", "1.0")):
            sor = t.add_row().cells
            sor[0].text = k
            self._kitolt(sor[1].paragraphs[0], str(v))
        self.d.add_paragraph()

    def _kitolt(self, p, szoveg: str):
        """A [..] részeket sárga kiemeléssel írja ki."""
        for darab in re.split(r"(\[[^\]]*\])", szoveg):
            if not darab:
                continue
            r = p.add_run(darab)
            if darab.startswith("["):
                r.font.highlight_color = WD_COLOR_INDEX.YELLOW
        return p

    def fejezet(self, cim: str):
        self.d.add_heading(cim, level=1)

    def bek(self, szoveg: str):
        self._kitolt(self.d.add_paragraph(), szoveg)

    def pontok(self, lista):
        for s in lista:
            self._kitolt(self.d.add_paragraph(style="List Bullet"), s)

    def alairas(self):
        self.d.add_paragraph()
        self.bek(f"{self.c['szekhely'].split(',')[0].split(' ', 1)[-1] if ',' in self.c['szekhely'] else '[hely]'}, "
                 f"[ÉÉÉÉ.HH.NN.]")
        self.d.add_paragraph()
        self.bek("……………………………………………\n[ügyvezető neve]\nügyvezető, " + self.c["nev"])
        p = self.d.add_paragraph()
        r = p.add_run(f"Készült az ESG-asszisztenssel, {date.today().isoformat()}. A sablon tájékoztató jellegű, "
                      "nem jogi vagy szakértői tanácsadás.")
        r.italic, r.font.size, r.font.color.rgb = True, Pt(8), RGBColor(0x64, 0x74, 0x8B)

    def bajtok(self) -> bytes:
        b = io.BytesIO()
        self.d.save(b)
        return b.getvalue()


# --------------------------------------------------------------------------- dokumentumok
def _p01(e):
    D = _Doc(e, "Környezetvédelmi szabályzat")
    c, v = D.c, _ertek(e)
    forr = kibocsatasi_forrasok(e)
    ossz = sum(f[0] for f in forr)
    D.fejezet("1. Célja és hatálya")
    D.bek(f"A {c['nev']} (a továbbiakban: Társaság) elkötelezett a tevékenységéből ({c['tevekenyseg']}) eredő "
          "környezeti terhelés csökkentése, a jogszabályok betartása és a folyamatos fejlődés mellett. "
          f"A szabályzat a Társaság minden telephelyére ({c['telephely']}) és munkavállalójára kiterjed.")
    D.fejezet("2. Jelentős környezeti szempontjaink")
    D.bek(f"A {c['targyev']}. évi adatok (számlák, nyilvántartások) alapján:")
    pontok = []
    if ossz:
        pontok.append(f"Üvegházhatású gáz-kibocsátás (Scope 1+2): {_hu(v.get('G03') or ossz)} t CO₂e. "
                      "Fő források: " + ", ".join(f"{n} ({_hu(t / ossz * 100, 0)}%)" for t, _, n in forr[:3]) + ".")
    if v.get("E08"):
        pontok.append(f"Teljes energiafelhasználás: {_hu(v.get('E08'))} MWh, ebből megújuló: {_hu(v.get('E11'))}%.")
    if v.get("H01"):
        pontok.append(f"Keletkezett hulladék: {_hu(v.get('H01'), 2)} t, ebből veszélyes: {_hu(v.get('H02'), 2)} t; "
                      f"újrahasznosítási arány: {_hu(v.get('H07'))}%.")
    if v.get("V01"):
        pontok.append(f"Vízfelhasználás: {_hu(v.get('V01'), 0)} m³.")
    D.pontok(pontok or ["[A jelentős környezeti szempontok felsorolása]"])
    D.fejezet("3. Vállalásaink")
    vall = []
    if forr:
        vall.append(f"A legnagyobb kibocsátási forrás ({forr[0][2]}) csökkentése [10]%-kal [ÉÉÉÉ]-ig, "
                    f"ami kb. {_hu(forr[0][0] * 0.1)} t CO₂e megtakarítás évente.")
    if v.get("H07") is not None:
        vall.append(f"Az újrahasznosítási arány emelése a jelenlegi {_hu(v.get('H07'))}%-ról [cél]%-ra.")
    if (v.get("E11") or 0) < 1:
        vall.append("Saját megújuló energiaforrás (pl. napelem) lehetőségének megvizsgálása [ÉÉÉÉ]-ig.")
    vall += [f"{t['cim']} – megvalósítás [ÉÉÉÉ]-ig, felelős: [név]."
             for t in ((e.get("agazat") or {}).get("teendok") or []) if not t["mezo"].startswith("P")][:2]
    vall += ["A környezetvédelmi jogszabályok és hatósági előírások maradéktalan betartása.",
             "A munkavállalók évenkénti tájékoztatása e szabályzatról."]
    D.pontok(vall)
    D.fejezet("4. Felelősség és felülvizsgálat")
    D.pontok(["A szabályzat végrehajtásáért az ügyvezető felel; a környezetvédelmi feladatok felelőse: [név, beosztás].",
              "Az energia-, víz- és hulladékadatokat a Társaság évente összesíti (ESG-asszisztens), és a vállalások "
              "teljesülését az ügyvezető évente értékeli.",
              "A szabályzatot a Társaság évente, illetve jelentős változás esetén felülvizsgálja."])
    D.alairas()
    return D.bajtok()


def _p02(e):
    D = _Doc(e, "ISO 14001 felkészülési munkalap")
    c, v = D.c, _ertek(e)
    D.bek("Ez a munkalap NEM tanúsítvány. Az ISO 14001 szerinti környezetirányítási rendszer bevezetésének első "
          "lépéseit segíti: összegyűjti, ami a cég adataiból már ismert, és felsorolja a teendőket. A tanúsítást "
          "akkreditált tanúsító szervezet végzi.")
    D.fejezet("1. A rendszer hatóköre")
    D.bek(f"{c['nev']} – {c['tevekenyseg']} – telephely(ek): {c['telephely']}.")
    D.fejezet("2. Kezdeti környezeti átvilágítás – a már ismert adatok")
    forr = kibocsatasi_forrasok(e)
    D.pontok([f"{n}: {_hu(t)} t CO₂e/év" for t, _, n in forr] +
             [f"Hulladék: {_hu(v.get('H01'), 2)} t/év, veszélyes: {_hu(v.get('H02'), 2)} t/év",
              f"Víz: {_hu(v.get('V01'), 0)} m³/év",
              "Védett terület közelsége (1 km): " + {True: "igen", False: "nem"}.get(v.get("T03"), "[ellenőrizendő]")])
    D.fejezet("3. Teendők a tanúsításig")
    D.pontok(["Környezeti politika elfogadása (lásd: Környezetvédelmi szabályzat sablon).",
              "A vonatkozó környezetvédelmi jogszabályok és engedélyek nyilvántartása: [felelős].",
              "Környezeti szempontok és kockázatok értékelése (a 2. pont alapján).",
              "Mérhető célok és cselekvési terv (felelős, határidő).",
              "Felelősségi körök, oktatás, dokumentált eljárások (hulladék, vegyi anyagok, vészhelyzet).",
              "Belső audit és vezetőségi átvizsgálás.",
              "Tanúsító szervezet kiválasztása, ajánlatkérés: [ÉÉÉÉ.HH.]."])
    D.alairas()
    return D.bajtok()


def _p03(e):
    D = _Doc(e, "Munkavédelmi szabályzat – tervezet")
    c, v = D.c, _ertek(e)
    D.bek("A munkavédelmi szabályzat tartalmát a munkavédelemről szóló törvény és a kockázatértékelés határozza meg; "
          "elkészítéséhez és véglegesítéséhez munkavédelmi szakember bevonása szükséges. Ez a tervezet a vázat és a "
          "cég ismert adatait tartalmazza.")
    D.fejezet("1. Hatály")
    D.bek(f"A szabályzat a {c['nev']} valamennyi munkavállalójára ({c['letszam'] or '[létszám]'} fő), telephelyére és "
          "a területén munkát végző külső személyekre kiterjed.")
    D.fejezet("2. Felelősök")
    D.pontok(["Munkáltatói jogkör gyakorlója: [ügyvezető neve].",
              "Munkavédelmi szakember: [név, elérhetőség].", "Munkavédelmi képviselő (ha van): [név].",
              "Elsősegélynyújtók: [nevek]."])
    D.fejezet("3. Kockázatok és intézkedések")
    kock = ["Kockázatértékelés elkészítése és évenkénti felülvizsgálata: [felelős, határidő]."]
    if v.get("E05") or v.get("E06"):
        kock.append("Közúti járművezetés: járművek műszaki állapota, pihenőidők, vezetéstechnikai oktatás.")
    if (e.get("agazat") or {}).get("profil") in ("gyartas", "elelmiszer"):
        kock.append("Gépek, berendezések: biztonsági berendezések, karbantartás, kezelői oktatás, egyéni védőeszközök.")
    if v.get("H02"):
        kock.append("Veszélyes anyagok: biztonsági adatlapok, tárolás, egyéni védőeszközök.")
    if v.get("S01"):
        kock.append(f"A {c['targyev']}. évben {v.get('S01')} munkabaleset történt: a kivizsgálások alapján megelőző "
                    "intézkedések: [intézkedések].")
    D.pontok(kock)
    D.fejezet("4. Oktatás, balesetek, ellenőrzés")
    D.pontok(["Munkavédelmi oktatás belépéskor és évente; az oktatás dokumentálása.",
              "Munkabaleset esetén azonnali bejelentés, kivizsgálás és nyilvántartás.",
              "Munkahelyi bejárás [gyakoriság] alkalommal évente."])
    D.alairas()
    return D.bajtok()


def _p04(e):
    D = _Doc(e, "Etikai kódex és korrupcióellenes szabályzat")
    c = D.c
    D.fejezet("1. Alapelveink")
    D.pontok([f"A {c['nev']} tisztességesen, átláthatóan és a jogszabályokat betartva végzi tevékenységét.",
              "Tiszteletben tartjuk munkavállalóink, partnereink emberi méltóságát; a hátrányos megkülönböztetést, "
              "a zaklatást nem tűrjük.", "Védjük a ránk bízott üzleti és személyes adatokat."])
    D.fejezet("2. Korrupció és vesztegetés tilalma")
    D.pontok(["Tilos bármilyen jogtalan előnyt kínálni, ígérni, adni vagy elfogadni – közvetlenül vagy közvetítőn keresztül.",
              "Ajándék, vendéglátás csak alkalmi, csekély értékű (legfeljebb [összeg] Ft) és átlátható lehet; "
              "minden ennél nagyobb értékűt a vezetőnek be kell jelenteni.",
              "Összeférhetetlenség (pl. rokoni, üzleti érdekeltség egy partnerben) esetén a munkavállaló bejelentést tesz.",
              "Pénzügyi nyilvántartásaink pontosak és teljesek; készpénzes kifizetés csak [szabály] szerint."])
    D.fejezet("3. Bejelentés és következmények")
    D.pontok(["A kódex megsértését bárki bejelentheti: [bejelentési csatorna, pl. e-mail-cím]. A jóhiszemű bejelentőt "
              "hátrány nem érheti.", "A kódex megsértése munkajogi következményekkel jár."])
    D.fejezet("4. Megismerés")
    D.bek("A kódexet minden munkavállaló a belépéskor megismeri és aláírásával igazolja; a Társaság évente tájékoztatást tart.")
    D.alairas()
    return D.bajtok()


def _p05(e):
    D = _Doc(e, "Visszaélés-bejelentési szabályzat")
    c = D.c
    letszam = c["letszam"] or 0
    D.bek("A belső visszaélés-bejelentési rendszer működtetését a panaszokról, a közérdekű bejelentésekről, valamint a "
          "visszaélések bejelentésével összefüggő szabályokról szóló törvény szabályozza; legalább 50 munkavállalót "
          "foglalkoztató munkáltatónál kötelező. "
          + (f"A Társaság létszáma {letszam} fő, ezért a rendszer működtetése kötelező." if letszam >= 50 else
             f"A Társaság létszáma {letszam or '[létszám]'} fő; a rendszer önkéntesen is működtethető, és a vevői "
             "kérdőívekben előnyt jelent.")
          + " A végleges szabályzatot érdemes jogásszal átnézetni.")
    D.fejezet("1. Mit lehet bejelenteni?")
    D.bek("Jogellenes vagy feltételezetten jogellenes cselekményt, mulasztást, illetve egyéb visszaélést, amely a "
          "Társaság működésével összefügg (pl. korrupció, csalás, munkavédelmi vagy környezetvédelmi szabálysértés).")
    D.fejezet("2. Bejelentési csatornák")
    D.pontok(["E-mail: [bejelentes@ceg.hu]", "Postai úton: " + c["szekhely"] + ", „Bizalmas – visszaélés-bejelentés” jelzéssel",
              "Szóban / személyesen: [kivizsgáló neve, időpont-egyeztetés módja]"])
    D.fejezet("3. Kivizsgálás")
    D.pontok(["A bejelentés kivizsgálására kijelölt, pártatlan személy: [név, beosztás] (vagy külső bejelentővédelmi ügyvéd).",
              "A bejelentés beérkezését 7 napon belül visszaigazoljuk; a kivizsgálás legfeljebb 30 nap, indokolt esetben "
              "meghosszabbítható, a bejelentőt az eredményről tájékoztatjuk. [határidőket jogásszal ellenőrizni]",
              "A bejelentő személyazonosságát bizalmasan kezeljük; a jóhiszemű bejelentőt hátrány nem érheti.",
              "A bejelentésekről nyilvántartást vezetünk, a személyes adatokat az adatvédelmi szabályok szerint kezeljük."])
    D.alairas()
    return D.bajtok()


def _p06(e):
    D = _Doc(e, "Beszállítói magatartási kódex")
    c = D.c
    forr = kibocsatasi_forrasok(e)
    D.bek(f"A {c['nev']} elvárja beszállítóitól és alvállalkozóitól, hogy tevékenységüket az alábbi elvek szerint végezzék. "
          "A kódex elfogadása a szerződéskötés feltétele [vagy: előnyt jelent a beszállító kiválasztásakor].")
    D.fejezet("1. Jogszerűség és üzleti etika")
    D.pontok(["A vonatkozó jogszabályok betartása; a korrupció, vesztegetés és a kartell tilalma.",
              "Összeférhetetlenség bejelentése; pontos számlázás és nyilvántartás."])
    D.fejezet("2. Munkavállalók és emberi jogok")
    D.pontok(["A gyermekmunka és a kényszermunka tilalma; a minimálbér és a munkaidő-szabályok betartása.",
              "Biztonságos munkakörülmények; hátrányos megkülönböztetés és zaklatás tilalma."])
    D.fejezet("3. Környezetvédelem")
    pontok = ["A környezetvédelmi előírások betartása; a hulladék szabályos kezelése.",
              "Kérésre az energiafelhasználás és a kibocsátás adatainak megadása (pl. VSME-adatok)."]
    if forr and forr[0][1] in ("E05", "E06"):
        pontok.append("Szállítási partnereinktől elvárjuk a korszerű, alacsony fogyasztású járművek és a takarékos "
                      "útvonaltervezés alkalmazását.")
    D.pontok(pontok)
    D.fejezet("4. Ellenőrzés és bejelentés")
    D.pontok(["A Társaság kérdőívvel vagy helyszíni látogatással ellenőrizheti a kódex betartását.",
              "A kódex megsértését a [bejelentési csatorna] címen lehet jelezni."])
    D.fejezet("5. Beszállítói nyilatkozat")
    D.bek("Alulírott [beszállító neve] képviseletében kijelentem, hogy a kódexet megismertem és betartom.\n\n"
          "Dátum: [ÉÉÉÉ.HH.NN.]      Aláírás: ……………………………")
    D.alairas()
    return D.bajtok()


_KESZITO = {"P01": _p01, "P02": _p02, "P03": _p03, "P04": _p04, "P05": _p05, "P06": _p06}


def docx(e: dict, mezo: str) -> tuple[bytes, str]:
    if mezo not in _KESZITO:
        raise KeyError(mezo)
    return _KESZITO[mezo](e), SABLONOK[mezo][1] + ".docx"


def osszes_zip(e: dict) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for s in elerheto(e):
            tartalom, nev = docx(e, s["mezo"])
            z.writestr(nev, tartalom)
    return b.getvalue()
