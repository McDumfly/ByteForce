"""ESG-asszisztens KKV-knak – webes felület (FastAPI).

Indítás: uvicorn app.main:app --reload   (vagy: docker compose up --build)
"""
from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from . import agazat, benchmark, config, dokumentumok, elemzes, kimenet, motor, munkamenet, osszefoglalo, referencia
from . import sablonok as szabalyzat_sablonok
from .munkamenet import HibasKeres, HibasValaszok

log = logging.getLogger("esg.app")
app = FastAPI(title="ESG-asszisztens KKV-knak", version="1.0")
app.mount("/static", StaticFiles(directory=config.APP_DIR / "static"), name="static")
sablonok = Jinja2Templates(directory=config.APP_DIR / "templates")

MAX_FELTOLTES = 200 * 1024 * 1024  # 200 MB összesen


@app.exception_handler(HibasKeres)
async def _hibas_keres(_: Request, e: HibasKeres):
    return JSONResponse({"hiba": str(e)}, status_code=400)


@app.exception_handler(HibasValaszok)
async def _hibas_valaszok(_: Request, e: HibasValaszok):
    return JSONResponse({"hiba": str(e), "mezok": e.mezok}, status_code=400)


@app.exception_handler(Exception)
async def _varatlan(_: Request, e: Exception):
    log.exception("Váratlan hiba")
    return JSONResponse({"hiba": f"Váratlan hiba történt a feldolgozás közben ({type(e).__name__}: {e})."},
                        status_code=500)


# --------------------------------------------------------------------------
# Oldal és meta
# --------------------------------------------------------------------------
@app.get("/", response_class=HTMLResponse)
def oldal(request: Request):
    return sablonok.TemplateResponse(request, "index.html", {})


@app.get("/api/meta")
def meta():
    return {
        "mintacegek": munkamenet.mintacegek(),
        "temak": [{"elotag": e, "nev": n, "vsme": b} for e, n, b in kimenet.TEMAK],
        "fogalmak": kimenet.FOGALMAK,
        "ai": config.ai_beallitas(),
        "kerdoiv_sablon": config.kerdoiv_sablon_utvonal().name,
        "teaor_peldak": [{"kod": k, "nev": n} for k, n in agazat.PELDAK],
    }


# --------------------------------------------------------------------------
# 1. Feltöltés
# --------------------------------------------------------------------------
@app.post("/api/ceg")
async def ceg_feltoltes(
    files: list[UploadFile] | None = File(None),
    paths: list[str] | None = Form(None),
    mintaceg: str | None = Form(None),
):
    if not files and not mintaceg:
        raise HibasKeres("Nem érkezett fájl. Húzza ide a cég mappáját, vagy válasszon mintacéget.")
    sid = munkamenet.uj()
    if mintaceg:
        munkamenet.mintaceg_masol(sid, mintaceg)
    osszes = 0
    for i, f in enumerate(files or []):
        tartalom = await f.read()
        osszes += len(tartalom)
        if osszes > MAX_FELTOLTES:
            raise HibasKeres("A feltöltés túl nagy (legfeljebb 200 MB).")
        rel = paths[i] if paths and i < len(paths) and paths[i] else (f.filename or f"fajl_{i}")
        munkamenet.fajl_ment(sid, rel, tartalom)
    lista = munkamenet.fajl_lista(sid)
    if not lista:
        raise HibasKeres("A feltöltésben nem találtunk feldolgozható fájlt.")
    figyelmeztetesek = munkamenet.feltoltes_ellenoriz(sid)
    a = munkamenet.allapot(sid)
    a["figyelmeztetesek"] = figyelmeztetesek
    munkamenet.allapot_ment(sid, a)
    return {"sid": sid, "fajlok": lista, "ceg_mappa": munkamenet.ceg_mappa(sid).name,
            "osszes_fajl": sum(1 for p in (munkamenet.mappa(sid) / "ceg").rglob("*") if p.is_file()),
            "cegek": munkamenet.cegek(sid), "figyelmeztetesek": figyelmeztetesek}


# --------------------------------------------------------------------------
# 2–3. Feldolgozás, válaszok, felülbírálás
# --------------------------------------------------------------------------
class FeldolgozasKeres(BaseModel):
    sid: str
    valaszok: dict[str, Any] | None = None
    ceg: str | None = None  # a feltöltésben talált cég mappája (több cégnél kötelező)


class FelulbiralasKeres(BaseModel):
    sid: str
    mezo: str
    ertek: Any = None
    megjegyzes: str = ""
    torles: bool = False


def _futtat(sid: str) -> dict:
    a = munkamenet.allapot(sid)
    eredmeny = motor.futtat(str(munkamenet.ceg_mappa(sid)), a.get("valaszok") or {})
    a["eredmeny"] = eredmeny
    munkamenet.allapot_ment(sid, a)
    return _valasz(sid, a)


def _valasz(sid: str, a: dict) -> dict:
    e = munkamenet.alkalmaz(a.get("eredmeny"), a.get("felulbiralasok") or {})
    if e is None:
        raise HibasKeres("Még nem történt feldolgozás.")
    # a már megadott válaszok visszaírása a kérdésekbe (ha a motor nem tenné)
    for k in e.get("kerdesek", []):
        if k.get("valasz") is None and k["id"] in (a.get("valaszok") or {}):
            k["valasz"] = a["valaszok"][k["id"]]
    e["sid"] = sid
    kimenet.anomalia_mezok(e)
    e["kerdoiv"] = kimenet.kitoltott_kerdoiv(e)
    e["referencia"] = referencia.osszevet(e)
    e["feltoltes_figyelmeztetesek"] = a.get("figyelmeztetesek") or []
    # a felületen megadott/javított TEÁOR-kód felülírja a cégadatokét (minden ágazati tartalom ezt használja)
    ceg = e.setdefault("ceg", {})
    if a.get("teaor"):
        ceg["adatok"] = {**(ceg.get("adatok") or {}), "fo_tevekenyseg_teaor08": a["teaor"]}
        ceg["teaor_forras"] = "kezi"
    e["agazat"] = agazat.besorol(e)
    e["osszefoglalo"] = osszefoglalo.keszit(e)
    e["vezetoi"] = elemzes.keszit(e)
    e["sablonok"] = szabalyzat_sablonok.elerheto(e)
    e["ai_beallitas"] = config.ai_beallitas()
    return e


@app.post("/api/feldolgozas")
def feldolgozas(k: FeldolgozasKeres):
    if k.ceg:
        munkamenet.ceg_valaszt(k.sid, k.ceg)
    elif not munkamenet.allapot(k.sid).get("ceg_mappa"):
        talalt = munkamenet.cegek(k.sid)
        if len(talalt) > 1:
            raise HibasKeres(f"A feltöltésben {len(talalt)} cég van ({', '.join(c['cegnev'] for c in talalt)}). "
                             "Válassza ki, melyiket dolgozzuk fel, majd indítsa el a feldolgozást.")
    if k.valaszok is not None:
        a = munkamenet.allapot(k.sid)
        a["valaszok"] = {**(a.get("valaszok") or {}), **munkamenet.valaszok_ertelmez(a, k.valaszok)}
        munkamenet.allapot_ment(k.sid, a)
    return _futtat(k.sid)


@app.post("/api/valaszok")
def valaszok(k: FeldolgozasKeres):
    a = munkamenet.allapot(k.sid)
    tiszta = munkamenet.valaszok_ertelmez(a, k.valaszok or {})  # érvénytelennél semmi nem mentődik
    a["valaszok"] = {**(a.get("valaszok") or {}), **tiszta}
    munkamenet.allapot_ment(k.sid, a)
    return _futtat(k.sid)


@app.post("/api/felulbiralas")
def felulbiralas(k: FelulbiralasKeres):
    a = munkamenet.allapot(k.sid)
    fb = a.setdefault("felulbiralasok", {})
    if k.torles:
        fb.pop(k.mezo, None)
    else:
        mezo = config.mezo_map().get(k.mezo)
        if not mezo:
            raise HibasKeres("Ismeretlen mező.")
        if not k.megjegyzes.strip():
            raise HibasKeres("Kérjük, írja le röviden, miért módosítja az értéket (ez kerül a forrás mellé).")
        fb[k.mezo] = {"ertek": munkamenet.ertek_ertelmez(mezo, k.ertek), "megjegyzes": k.megjegyzes.strip(),
                      "ido": datetime.now().isoformat(timespec="minutes")}
    munkamenet.allapot_ment(k.sid, a)
    return _valasz(k.sid, a)


@app.get("/api/eredmeny")
def eredmeny(sid: str):
    return _valasz(sid, munkamenet.allapot(sid))


class TeaorKeres(BaseModel):
    sid: str
    teaor: str = ""


@app.post("/api/teaor")
def teaor_mentes(k: TeaorKeres):
    """A cég fő tevékenysége (TEÁOR) a felületről; üresen: vissza a cégadatokban szereplőre."""
    a = munkamenet.allapot(k.sid)
    if k.teaor.strip():
        try:
            a["teaor"] = agazat.normalizal(k.teaor)
        except agazat.ErvenytelenTeaor as e:
            raise HibasKeres(str(e)) from None
    else:
        a.pop("teaor", None)
    munkamenet.allapot_ment(k.sid, a)
    return _valasz(k.sid, a)


@app.get("/api/benchmark")
def benchmark_lekeres(sid: str):
    """Ágazati összevetés élő Eurostat-adatból (csak az ágazatkód megy ki, cégadat nem)."""
    try:
        return benchmark.keszit(_valasz(sid, munkamenet.allapot(sid)))
    except benchmark.BenchmarkHiba as e:
        return JSONResponse({"hiba": str(e)}, status_code=503)


# --------------------------------------------------------------------------
# 4. Letöltések
# --------------------------------------------------------------------------
def _kesz(sid: str) -> dict:
    return _valasz(sid, munkamenet.allapot(sid))


def _fajlnev(e: dict, utotag: str) -> str:
    c = (e.get("kimenet") or {}).get("ceg") or e.get("ceg", {}).get("azonosito") or "ceg"
    return f"ESG_{c}_{utotag}"


def _letoltes(tartalom: bytes, nev: str, tipus: str) -> Response:
    return Response(tartalom, media_type=tipus, headers={"Content-Disposition": f'attachment; filename="{nev}"'})


@app.get("/api/export/json")
def export_json(sid: str):
    e = _kesz(sid)
    adat = json.dumps(kimenet.mkik_json(e), ensure_ascii=False, indent=2).encode("utf-8")
    return _letoltes(adat, _fajlnev(e, "MKIK-ESG-2026.json"), "application/json")


@app.get("/api/export/csv")
def export_csv(sid: str):
    e = _kesz(sid)
    return _letoltes(kimenet.mkik_csv(e).encode("utf-8"), _fajlnev(e, "MKIK-ESG-2026.csv"), "text/csv; charset=utf-8")


@app.get("/api/export/pdf")
def export_pdf(sid: str):
    e = _kesz(sid)
    return _letoltes(dokumentumok.vsme_pdf(e), _fajlnev(e, "VSME_jelentes.pdf"), "application/pdf")


DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@app.get("/api/sablon")
def sablon_letoltes(sid: str, mezo: str):
    """Hiányzó szabályzat kitöltött, szerkeszthető sablonja (Word)."""
    e = _kesz(sid)
    if mezo not in szabalyzat_sablonok.SABLONOK:
        raise HibasKeres("Ehhez a mezőhöz nincs sablon.")
    tartalom, nev = szabalyzat_sablonok.docx(e, mezo)
    return _letoltes(tartalom, _fajlnev(e, nev), DOCX)


@app.get("/api/sablonok")
def sablonok_zip(sid: str):
    """Az összes hiányzó szabályzat sablonja egy ZIP-ben."""
    e = _kesz(sid)
    if not szabalyzat_sablonok.elerheto(e):
        raise HibasKeres("Minden szabályzat megvan, nincs hiányzó sablon.")
    return _letoltes(szabalyzat_sablonok.osszes_zip(e), _fajlnev(e, "szabalyzat_sablonok.zip"), "application/zip")


@app.get("/api/export/kerdoiv")
def export_kerdoiv(sid: str, formatum: str = "pdf"):
    e = _kesz(sid)
    if formatum == "xlsx":
        return _letoltes(dokumentumok.kerdoiv_xlsx(e), _fajlnev(e, "kerdoiv.xlsx"),
                         "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    return _letoltes(dokumentumok.kerdoiv_pdf(e), _fajlnev(e, "kerdoiv.pdf"), "application/pdf")
