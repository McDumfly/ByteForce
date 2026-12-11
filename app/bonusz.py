"""Jóváhagyás és bónuszfunkciók: javaslatok, előző év + célok, tanácsadói nézet, VSME/xBRL export,
NAV-import, munkamenetenkénti kérdőívsablon. Új végpontok egy külön routerben (a main.py csak beköti)."""
from __future__ import annotations

import json
from pathlib import PurePosixPath
import shutil
from datetime import datetime
from typing import Any

from fastapi import APIRouter, File, Form, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel

from esg import elozo_ev, javaslatok, vsme_export

from . import config, kimenet, munkamenet
from .munkamenet import HibasKeres

router = APIRouter()
MAX_KIS_FAJL = 5 * 1024 * 1024


def _main():
    from . import main  # késleltetett import (körkörös hivatkozás elkerülése)
    return main


# --------------------------------------------------------------------------
# Eredmény kiegészítése (a main._valasz hívja)
# --------------------------------------------------------------------------
def kiegeszit(e: dict, a: dict) -> dict:
    e["jovahagyas"] = a.get("jovahagyas")
    if a.get("kerdoiv_sablon"):
        e["_kerdoiv_sablon"] = a["kerdoiv_sablon"]
        e["kerdoiv_sablon_nev"] = a.get("kerdoiv_sablon_nev", "saját sablon")
    try:
        e["javaslatok"] = javaslatok.javaslatok(e)
    except Exception:  # a javaslat sosem akaszthatja meg a fő folyamatot
        e["javaslatok"] = []
    e["tamogatas_figyelmeztetes"] = javaslatok.TAMOGATAS_FIGYELMEZTETES
    akt = kimenet.ertekek(e)
    elozo = a.get("elozo_ev")
    e["elozo_ev"] = None
    if elozo:
        e["elozo_ev"] = {"ev": elozo.get("ev"), "megjegyzes": elozo.get("megjegyzes"), "ceg": elozo.get("ceg"),
                         "sorok": elozo_ev.osszehasonlit(akt, elozo)}
    celok = []
    for c in a.get("celok") or []:
        try:
            celok.append(elozo_ev.cel_ertekel(c, akt, (elozo or {}).get("ertekek")))
        except ValueError as ex:
            celok.append({**c, "szoveg": f"A cél nem értékelhető: {ex}"})
    e["celok"] = celok
    return e


# --------------------------------------------------------------------------
# Jóváhagyás
# --------------------------------------------------------------------------
class JovahagyasKeres(BaseModel):
    sid: str
    nev: str = ""
    visszavon: bool = False


@router.post("/api/jovahagyas")
def jovahagyas(k: JovahagyasKeres):
    a = munkamenet.allapot(k.sid)
    if a.get("eredmeny") is None:
        raise HibasKeres("Még nem történt feldolgozás.")
    if k.visszavon:
        a.pop("jovahagyas", None)
    else:
        if not k.nev.strip():
            raise HibasKeres("Kérjük, írja be a jóváhagyó nevét.")
        a["jovahagyas"] = {"nev": k.nev.strip()[:120], "ido": datetime.now().isoformat(timespec="minutes"),
                           "kezi_modositasok": len(a.get("felulbiralasok") or {})}
    munkamenet.allapot_ment(k.sid, a)
    return _main()._valasz(k.sid, a)


# --------------------------------------------------------------------------
# Előző év és célok
# --------------------------------------------------------------------------
@router.post("/api/elozo_ev")
async def elozo_ev_feltoltes(sid: str = Form(...), file: UploadFile | None = File(None), demo: str | None = Form(None)):
    a = munkamenet.allapot(sid)
    if demo:
        azon = ((a.get("eredmeny") or {}).get("ceg") or {}).get("azonosito", "")
        talalat = sorted((config.ROOT / "data" / "demo_elozo_ev").glob(f"{azon}_*.json"))
        if not talalat:
            raise HibasKeres("Ehhez a céghez nincs demó előző évi fájl (csak a három mintacéghez van).")
        tartalom = talalat[0].read_bytes()
    elif file is not None:
        tartalom = await file.read()
        if len(tartalom) > MAX_KIS_FAJL:
            raise HibasKeres("A fájl túl nagy.")
    else:
        raise HibasKeres("Válasszon egy előző évi JSON-fájlt.")
    try:
        a["elozo_ev"] = elozo_ev.beolvas(tartalom)
    except ValueError as ex:
        raise HibasKeres(str(ex)) from ex
    munkamenet.allapot_ment(sid, a)
    return _main()._valasz(sid, a)


class CelKeres(BaseModel):
    sid: str
    celok: list[dict[str, Any]] = []


@router.post("/api/celok")
def celok(k: CelKeres):
    a = munkamenet.allapot(k.sid)
    tiszta = []
    for c in k.celok[:10]:
        try:
            tiszta.append({"mezo": str(c["mezo"]), "valtozas_szazalek": float(str(c["valtozas_szazalek"]).replace(",", ".")),
                           "bazis_ev": int(c.get("bazis_ev") or 2025), "cel_ev": int(c.get("cel_ev") or 2027)})
        except (KeyError, ValueError) as ex:
            raise HibasKeres("Hibás cél: adjon meg mezőt, százalékot és évet.") from ex
    a["celok"] = tiszta
    munkamenet.allapot_ment(k.sid, a)
    return _main()._valasz(k.sid, a)


# --------------------------------------------------------------------------
# Tanácsadói nézet – a gépen tárolt munkamenetek (csak helyben)
# --------------------------------------------------------------------------
@router.get("/api/ugyfelek")
def ugyfelek():
    out = []
    for d in sorted(config.MUNKA.iterdir()) if config.MUNKA.is_dir() else []:
        if not munkamenet._SID.match(d.name) or not (d / "allapot.json").exists():
            continue
        try:
            a = munkamenet.allapot(d.name)  # titkosított állapotfájl
        except Exception:
            continue
        e = a.get("eredmeny") or {}
        mezok = e.get("mezok") or []
        kerdesek = e.get("kerdesek") or []
        out.append({
            "sid": d.name, "cegnev": (e.get("ceg") or {}).get("cegnev") or "(még nincs feldolgozva)",
            "datum": a.get("letrehozva", ""),
            "keszultseg": round(100 * sum(1 for m in mezok if m.get("ertek") is not None) / len(mezok)) if mezok else 0,
            "nyitott_kerdesek": sum(1 for q in kerdesek if q.get("valasz") is None and q["id"] not in (a.get("valaszok") or {})),
            "anomaliak": len(e.get("anomaliak") or []),
            "jovahagyva": (a.get("jovahagyas") or {}).get("ido"),
        })
    return sorted(out, key=lambda x: x["datum"], reverse=True)


@router.delete("/api/ugyfelek/{sid}")
def ugyfel_torles(sid: str):
    return {"ok": munkamenet.torol(sid)}


# --------------------------------------------------------------------------
# VSME digitális sablon (XLSX) és xBRL-JSON
# --------------------------------------------------------------------------
@router.get("/api/export/vsme_xlsx")
def export_vsme_xlsx(sid: str):
    m = _main()
    e = m._kesz(sid)
    return m._letoltes(vsme_export.vsme_xlsx(e), m._fajlnev(e, "VSME_digitalis_sablon_egyszerusitett.xlsx"),
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@router.get("/api/export/vsme_efrag")
def export_vsme_efrag(sid: str):
    m = _main()
    eredmeny = m._kesz(sid)
    kitoltott = _efrag_workbook(eredmeny)
    return m._letoltes(kitoltott, m._fajlnev(eredmeny, "EFRAG-VS-2.0.1.xlsx"),
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def _efrag_workbook(eredmeny: dict) -> bytes:
    from esg.efrag_template import fill_official_template

    sablon = config.ROOT / "config" / "efrag" / "VS-Digital-Template-2.0.1.xlsx"
    try:
        return fill_official_template(sablon.read_bytes(), eredmeny)
    except OSError as exc:
        raise HibasKeres("A helyi EFRAG Excel-sablon jelenleg nem érhető el.") from exc
    except ValueError as exc:
        raise HibasKeres(str(exc)) from exc


@router.get("/api/export/vsme_efrag_xbrl")
def export_vsme_efrag_xbrl(sid: str):
    from fastapi.responses import JSONResponse
    from esg.efrag_xbrl import EfragUnavailable, EfragValidationError, export_validated

    m = _main()
    eredmeny = m._kesz(sid)
    try:
        adat = export_validated(_efrag_workbook(eredmeny))
    except EfragUnavailable as exc:
        return JSONResponse({"hiba": str(exc)}, status_code=503)
    except EfragValidationError as exc:
        return JSONResponse({"hiba": str(exc)}, status_code=422)
    return m._letoltes(adat, m._fajlnev(eredmeny, "EFRAG-inline-xbrl.html"), "text/html")


@router.get("/api/export/xbrl")
def export_xbrl(sid: str):
    m = _main()
    e = m._kesz(sid)
    adat = json.dumps(vsme_export.xbrl_json(e), ensure_ascii=False, indent=2).encode("utf-8")
    return m._letoltes(adat, m._fajlnev(e, "VSME_xbrl_egyszerusitett.json"), "application/json")


# --------------------------------------------------------------------------
# NAV Online Számla export és saját kérdőívsablon feltöltése
# --------------------------------------------------------------------------
@router.post("/api/nav")
async def nav_feltoltes(sid: str = Form(...), file: UploadFile = File(...)):
    tartalom = await file.read()
    if len(tartalom) > MAX_KIS_FAJL:
        raise HibasKeres("A fájl túl nagy.")
    from esg import nav
    try:
        tetelek = nav.nav_tetelek(tartalom)
    except ValueError as ex:
        raise HibasKeres(f"Nem NAV Online Számla XML: {ex}") from ex
    return _nav_ment(sid, file.filename or "nav_export.xml", tartalom, len(tetelek))


def _nav_ment(sid: str, fajlnev: str, tartalom: bytes, db: int, extra: dict | None = None) -> dict:
    nev = munkamenet.biztonsagos_ut(fajlnev)
    cel = PurePosixPath("nav") / (nev.name if nev else "nav_export.xml")
    if cel.suffix.lower() != ".xml":
        cel = cel.with_suffix(".xml")
    # titkosítva a cég gyökérmappájába (a feldolgozás ideiglenesen visszafejti)
    rel = munkamenet.ceg_mappa(sid).relative_to(munkamenet.mappa(sid) / "ceg")
    munkamenet._titkos_ment(sid, PurePosixPath(rel.as_posix()) / cel, tartalom)
    a = munkamenet.allapot(sid)
    a.pop("jovahagyas", None)
    munkamenet.allapot_ment(sid, a)
    e = _main()._futtat(sid)
    e["nav_import"] = {"fajl": cel.name, "energia_tetelek": db, **(extra or {})}
    return e


@router.get("/api/nav/beallitas")
def nav_beallitas():
    """Van-e a szerveren előre beállított NAV technikai felhasználó (.env.nav / környezeti változó)."""
    from esg import nav_api
    try:
        f = nav_api.NavFiok.kornyezetbol()
    except ValueError:
        f = None
    return {"beallitva": bool(f), "kornyezet": f.env if f else None}


@router.post("/api/nav/lekeres")
async def nav_lekeres(sid: str = Form(...), tol: str = Form(...), ig: str = Form(...),
                      irany: str = Form("INBOUND"), login: str | None = Form(None),
                      password: str | None = Form(None), sign_key: str | None = Form(None),
                      tax_number: str | None = Form(None), env: str | None = Form(None)):
    """Élő NAV Online Számla lekérdezés (csak olvasás). A belépési adatokat nem mentjük el."""
    import asyncio
    from datetime import date

    from esg import nav, nav_api
    try:
        if (env or "") == "mock" and not login:
            from esg import nav_mock
            fiok = nav_api.NavFiok(**nav_mock.DEMO_FIOK, env="mock")
        elif login:
            fiok = nav_api.NavFiok(login=login, password=password or "", sign_key=sign_key or "",
                                   tax_number=tax_number or "", env=env or "test")
        else:
            fiok = nav_api.NavFiok.kornyezetbol()
        if not fiok:
            raise HibasKeres("Adja meg a NAV technikai felhasználó adatait.")
        d_tol, d_ig = date.fromisoformat(tol), date.fromisoformat(ig)
        if (d_ig - d_tol).days > 400:
            raise HibasKeres("Legfeljebb kb. egy évet kérjen le egyszerre.")
        iranyok = tuple(x for x in (i.strip().upper() for i in irany.split(",")) if x in ("INBOUND", "OUTBOUND"))
        xml, ossz = await asyncio.to_thread(nav_api.letoltes, fiok, d_tol, d_ig, iranyok or ("INBOUND",))
    except nav_api.NavHiba as ex:
        raise HibasKeres(str(ex)) from ex
    except ValueError as ex:
        raise HibasKeres(str(ex)) from ex
    tetelek = nav.nav_tetelek(xml)
    return _nav_ment(sid, f"nav_api_{tol}_{ig}.xml", xml, len(tetelek),
                     {"elo": True, "szamlak": ossz["letoltve"], "hibak": ossz["hibak"][:10],
                      "kornyezet": ossz["kornyezet"]})


@router.post("/api/kerdoiv_sablon")
async def kerdoiv_sablon(sid: str = Form(...), file: UploadFile | None = File(None), torles: str | None = Form(None)):
    a = munkamenet.allapot(sid)
    if torles:
        a.pop("kerdoiv_sablon", None)
        a.pop("kerdoiv_sablon_nev", None)
    else:
        if file is None:
            raise HibasKeres("Válasszon egy kérdőív-JSON-fájlt.")
        try:
            s = json.loads((await file.read()).decode("utf-8"))
        except Exception as ex:
            raise HibasKeres("A kérdőívsablon nem érvényes JSON.") from ex
        kerd = s.get("kerdesek") if isinstance(s, dict) else None
        if not isinstance(kerd, list) or not kerd or not all(isinstance(q, dict) and q.get("id") and q.get("kerdes") for q in kerd):
            raise HibasKeres("A sablonban kell egy „kerdesek” lista, minden elemen „id” és „kerdes” mezővel.")
        a["kerdoiv_sablon"] = {"kerdesek": [{k: q.get(k) for k in ("id", "terulet", "kerdes", "tipus", "mertekegyseg", "mezo") if q.get(k) is not None}
                                            for q in kerd[:500]]}
        a["kerdoiv_sablon_nev"] = (file.filename or "saját sablon")[:120]
    munkamenet.allapot_ment(sid, a)
    return _main()._valasz(sid, a)


# --------------------------------------------------------------------------
# PDF-kiegészítések (a dokumentumok.vsme_pdf hívja)
# --------------------------------------------------------------------------
def pdf_jovahagyas(pdf, e: dict) -> None:
    j = e.get("jovahagyas")
    if j:
        pdf.doboz(f"Jóváhagyva: {j['ido'].replace('T', ' ')} – {j.get('nev', '')}", (210, 240, 215))
    else:
        pdf.doboz("NINCS JÓVÁHAGYVA – tervezet. Az értékeket a cég felelőse még nem hagyta jóvá.", (255, 210, 210))
        pdf.labjegyzet += "  ·  NINCS JÓVÁHAGYVA – tervezet"


def pdf_javaslatok(pdf, e: dict) -> None:
    js = e.get("javaslatok") or []
    if not js:
        return
    pdf.szoveg("Jövőbeli kezdeményezések – fejlesztési javaslatok (kóddal becsült megtakarítás)", 10, stilus="B")
    for j in js:
        if pdf.will_page_break(20):
            pdf.add_page()
        pdf.szoveg(f"• {j['cim']} – {j['becsult_megtakaritas_szoveg']}", 9, stilus="B")
        pdf.szoveg(j["magyarazat"], 8.5)
        pdf.szoveg(f"Számítás: {j['keplet']}", 7.5, (90, 90, 90))
        if j.get("feltetelezesek"):
            pdf.szoveg("Feltételezések: " + "; ".join(j["feltetelezesek"]), 7.5, (90, 90, 90))
        pdf.szoveg(f"Kapcsolódó támogatási lehetőség: {j['tamogatas']}", 7.5, (90, 90, 90))
    pdf.szoveg(e.get("tamogatas_figyelmeztetes") or javaslatok.TAMOGATAS_FIGYELMEZTETES, 7.5, (150, 90, 0))
    pdf.ln(2)


def pdf_osszehasonlitas(pdf, e: dict) -> None:
    ev = e.get("elozo_ev")
    celok = e.get("celok") or []
    if not ev and not celok:
        return
    pdf.add_page()
    if ev:
        pdf.cim(f"Évről évre: {ev.get('ev') or 'előző év'} → 2025", 13)
        if ev.get("megjegyzes"):
            pdf.szoveg(ev["megjegyzes"], 8, (150, 90, 0))
        pdf.set_font("DejaVu", "", 8)
        with pdf.table(col_widths=(70, 30, 30, 25, 13), text_align="LEFT", line_height=4.8) as t:
            r = t.row()
            for h in ("Mutató", "Előző év", "2025", "Változás", ""):
                r.cell(h)
            for s in ev["sorok"]:
                r = t.row()
                r.cell(f"{s['id']} {s['megnevezes']} ({s['mertekegyseg']})")
                r.cell(kimenet.hu_szam(s["elozo"], 2) if s["elozo"] is not None else "–")
                r.cell(kimenet.hu_szam(s["ertek"], 2) if s["ertek"] is not None else "–")
                r.cell("–" if s["valtozas_szazalek"] is None else f"{kimenet.hu_szam(s['valtozas_szazalek'], 1)} %")
                r.cell(s["irany"])
        pdf.ln(3)
    if celok:
        pdf.cim("Kitűzött célok", 12)
        for c in celok:
            pdf.szoveg(f"• {c.get('szoveg', '')}", 9)
