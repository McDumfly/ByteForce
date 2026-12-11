"""ESG Partner – fenntarthatósági jelentés KKV-knak: webes felület (FastAPI).

Indítás: uvicorn app.main:app --reload   (vagy: docker compose up --build)
"""
from __future__ import annotations

import json
import logging
import os
from datetime import datetime
from typing import Any

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from esg import llm

from . import benchmark, biztonsag, bonusz, config, dokumentumok, kimenet, motor, munkamenet, osszefoglalo, referencia
from .munkamenet import HibasKeres, HibasValaszok

log = logging.getLogger("esg.app")
app = FastAPI(title="ESG Partner", version="1.0")
app.mount("/static", StaticFiles(directory=config.APP_DIR / "static"), name="static")
sablonok = Jinja2Templates(directory=config.APP_DIR / "templates")
app.add_middleware(biztonsag.Biztonsag)


@app.on_event("startup")
def _takarito():
    biztonsag.takarito_inditasa(munkamenet.lejart_torlese)

MAX_FELTOLTES = 200 * 1024 * 1024  # 200 MiB összesen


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
        "megorzes_ora": float(os.environ.get("ESG_MEGORZES_ORA", "24")),
        "kerdoiv_sablon": config.kerdoiv_sablon_utvonal().name,
        "feltoltes_max_bajt": MAX_FELTOLTES,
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
    feltoltott_fajlok = files or []
    osszes = 0
    for f in feltoltott_fajlok:
        if f.size is None:
            while darab := await f.read(1024 * 1024):
                osszes += len(darab)
            await f.seek(0)
        else:
            osszes += f.size
    if osszes > MAX_FELTOLTES:
        meret = f"{osszes:,}".replace(",", " ")
        hatar = f"{MAX_FELTOLTES:,}".replace(",", " ")
        return JSONResponse({
            "hiba": f"A feltöltött fájlok összmérete {meret} bájt, a határ {hatar} bájt. "
                    "Válasszon kevesebb fájlt vagy kisebb ZIP-csomagot.",
            "meret_bajt": osszes,
            "feltoltes_max_bajt": MAX_FELTOLTES,
        }, status_code=413)
    sid = munkamenet.uj()
    if mintaceg:
        munkamenet.mintaceg_masol(sid, mintaceg)
    for i, f in enumerate(feltoltott_fajlok):
        tartalom = await f.read()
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
    # A kézi módosítások a motorba kerülnek: az alapértékek javítása után a számított mezők újraszámolódnak.
    valaszok = dict(a.get("valaszok") or {})
    fb = a.get("felulbiralasok") or {}
    if fb:
        valaszok["_felulbiralas"] = {k: {"ertek": v["ertek"], "indok": v.get("megjegyzes", ""), "ido": v.get("ido", "")}
                                     for k, v in fb.items()}
    # AI csak a felhasználó kifejezett hozzájárulásával; munkamenetenkénti (titkosított) gyorsítótár és napló
    ai = llm.AIKornyezet(cache_dir=munkamenet.ai_cache_mappa(sid))
    with munkamenet.feldolgozo_mappa(sid) as mappa:  # privát ideiglenes mappa, a futás után azonnal törlődik
        eredmeny = motor.futtat(str(mappa), valaszok, use_llm=bool(a.get("ai_hozzajarulas")), ai=ai)
    a["adatkezelesi_naplo"] = (a.get("adatkezelesi_naplo") or []) + ai.naplo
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
    bonusz.kiegeszit(e, a)
    e["kerdoiv"] = kimenet.kitoltott_kerdoiv(e)
    ref = referencia.osszevet(e)
    if ref and "hiba" in ref:
        e.update(referencia=None, referencia_hiba=ref)
    else:
        e.update(referencia=ref, referencia_hiba=None)
    e["feltoltes_figyelmeztetesek"] = a.get("figyelmeztetesek") or []
    e["osszefoglalo"] = osszefoglalo.keszit(e)
    e["ai_beallitas"] = config.ai_beallitas()
    e["ai_hozzajarulas"] = a.get("ai_hozzajarulas")
    e["adatkezelesi_naplo"] = a.get("adatkezelesi_naplo") or []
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
    a.pop("jovahagyas", None)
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
    a.pop("jovahagyas", None)  # megváltozott érték → újra jóvá kell hagyni
    munkamenet.allapot_ment(k.sid, a)
    return _futtat(k.sid)


class HozzajarulasKeres(BaseModel):
    sid: str
    engedely: bool


@app.post("/api/ai-hozzajarulas")
def ai_hozzajarulas(k: HozzajarulasKeres):
    """Az AI-kiolvasás engedélyezése / visszavonása – időbélyeggel rögzítve a munkamenetben."""
    a = munkamenet.allapot(k.sid)
    b = config.ai_beallitas()
    if k.engedely:
        if b["szolgaltato"] == "nincs":
            raise HibasKeres("Nincs beállított AI-szolgáltató (LLM_BASE_URL, LLM_MODEL) – csak helyi szövegfelismerés érhető el.")
        a["ai_hozzajarulas"] = {"ido": datetime.now().isoformat(timespec="seconds"), "host": b.get("host"),
                                "modell": b.get("modell"), "szolgaltato": b["szolgaltato"],
                                "mi": "csak a helyben ki nem olvasható szkennelt oldalak képe, a személyes/cégazonosító adatok kitakarásával"}
    else:
        a["ai_hozzajarulas"] = None
    a.setdefault("adatkezelesi_naplo", []).append({
        "ido": datetime.now().isoformat(timespec="seconds"), "host": b.get("host", ""), "modell": b.get("modell", ""),
        "dokumentum": "", "mi": "hozzájárulás megadva" if k.engedely else "hozzájárulás visszavonva",
        "bajt": 0, "sha256": [], "kuldve": False, "megjegyzes": ""})
    munkamenet.allapot_ment(k.sid, a)
    return {"ai_hozzajarulas": a["ai_hozzajarulas"], "adatkezelesi_naplo": a["adatkezelesi_naplo"]}


@app.get("/api/naplo")
def naplo(sid: str):
    a = munkamenet.allapot(sid)
    return {"ai_hozzajarulas": a.get("ai_hozzajarulas"), "adatkezelesi_naplo": a.get("adatkezelesi_naplo") or []}


class TorlesKeres(BaseModel):
    sid: str


@app.post("/api/torles")
def torles(k: TorlesKeres):
    """Adataim végleges törlése: feltöltött fájlok, állapot, AI-gyorsítótár, napló."""
    return {"torolve": munkamenet.torol(k.sid)}


@app.get("/api/eredmeny")
def eredmeny(sid: str):
    return _valasz(sid, munkamenet.allapot(sid))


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


@app.get("/api/export/kerdoiv")
def export_kerdoiv(sid: str, formatum: str = "pdf"):
    e = _kesz(sid)
    if formatum == "xlsx":
        return _letoltes(dokumentumok.kerdoiv_xlsx(e), _fajlnev(e, "kerdoiv.xlsx"),
                         "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    return _letoltes(dokumentumok.kerdoiv_pdf(e), _fajlnev(e, "kerdoiv.pdf"), "application/pdf")


# Jóváhagyás és bónuszfunkciók (külön modulban)
app.include_router(bonusz.router)
