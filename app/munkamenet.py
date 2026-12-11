"""Munkamenetek: minden feltöltés a ./munka/<azonosító>/ mappába kerül, a gépen marad – TITKOSÍTVA.

Védelem:
- azonosító: 128 bites véletlen (secrets), szigorú formátum-ellenőrzés (nincs útvonal-bejárás);
- minden feltöltött fájl és az állapot AES-256-GCM-mel titkosítva (esg/titkositas.py), mappák 0700, fájlok 0600;
- feldolgozáskor egy privát (0700) ideiglenes mappába fejtjük vissza, amit a futás után azonnal törlünk;
- megőrzés: ESG_MEGORZES_ORA (alapból 24) óra után automatikus törlés; „Adataim végleges törlése” gomb.
"""
from __future__ import annotations

import contextlib
import copy
import json
import math
import os
import re
import secrets
import shutil
import tempfile
import time
import zipfile
from datetime import datetime
from pathlib import Path, PurePosixPath

from esg.titkositas import titkos_ir, titkos_olvas

from . import config

_SID = re.compile(r"\A[a-f0-9]{32}\Z")

# Feltöltési korlátok
MAX_FAJL_DB = int(os.environ.get("ESG_MAX_FAJL_DB", "2000"))
MAX_FAJL_MERET = 50 * 1024 * 1024          # egy fájl legfeljebb 50 MB
MAX_KIBONTOTT = 500 * 1024 * 1024          # ZIP kibontva összesen legfeljebb 500 MB (zip-bomba ellen)
MAX_TOMORITESI_ARANY = 200                 # gyanúsan jól tömörített nagy bejegyzés elutasítása
ENGEDETT_KITERJESZTES = {".pdf", ".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp", ".xlsx", ".xlsm",
                         ".json", ".xml", ".csv"}
_MAGIC = {
    ".pdf": (b"%PDF-",),
    ".xlsx": (b"PK\x03\x04",), ".xlsm": (b"PK\x03\x04",),
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",), ".jpeg": (b"\xff\xd8\xff",),
    ".tif": (b"II*\x00", b"MM\x00*"), ".tiff": (b"II*\x00", b"MM\x00*"),
    ".webp": (b"RIFF",),
}


class HibasKeres(ValueError):
    """Felhasználónak szóló (magyar) hibaüzenet."""


class HibasValaszok(HibasKeres):
    """Egy vagy több hiánypótló válasz érvénytelen; a `mezok` kérdésenként adja a javítás módját."""

    def __init__(self, mezok: dict[str, str]):
        self.mezok = mezok
        super().__init__(f"{len(mezok)} válasz javítandó: " + "; ".join(f"{k}: {v}" for k, v in mezok.items()))


def _privat_mappa(p: Path) -> Path:
    p.mkdir(parents=True, exist_ok=True)
    os.chmod(p, 0o700)
    return p


def ervenyes_sid(sid) -> bool:
    return isinstance(sid, str) and bool(_SID.match(sid))


def uj() -> str:
    _privat_mappa(config.MUNKA)
    sid = secrets.token_hex(16)  # 128 bit
    _privat_mappa(config.MUNKA / sid)
    _privat_mappa(config.MUNKA / sid / "ceg")
    allapot_ment(sid, {"letrehozva": datetime.now().isoformat(timespec="seconds"),
                       "valaszok": {}, "felulbiralasok": {}, "eredmeny": None,
                       "ai_hozzajarulas": None, "adatkezelesi_naplo": []})
    return sid


def mappa(sid: str) -> Path:
    if not ervenyes_sid(sid) or not (config.MUNKA / sid).is_dir():
        raise HibasKeres("Ismeretlen munkamenet – kérjük, töltse fel újra a dokumentumokat.")
    return config.MUNKA / sid


def allapot(sid: str) -> dict:
    return json.loads(titkos_olvas(mappa(sid) / "allapot.json", sid.encode()).decode("utf-8"))


def allapot_ment(sid: str, a: dict) -> None:
    if not ervenyes_sid(sid):
        raise HibasKeres("Ismeretlen munkamenet.")
    titkos_ir(config.MUNKA / sid / "allapot.json", json.dumps(a, ensure_ascii=False).encode("utf-8"), sid.encode())


def torol(sid: str) -> bool:
    """A munkamenet végleges törlése: fájlok, állapot, AI-gyorsítótár, napló."""
    p = mappa(sid)
    shutil.rmtree(p, ignore_errors=True)
    return not p.exists()


def lejart_torlese(ora: float | None = None) -> int:
    """A megőrzési időnél (ESG_MEGORZES_ORA, alapból 24 óra) régebbi munkamenetek törlése."""
    ora = float(os.environ.get("ESG_MEGORZES_ORA", "24")) if ora is None else ora
    hatar = time.time() - ora * 3600
    db = 0
    if not config.MUNKA.is_dir():
        return 0
    for d in config.MUNKA.iterdir():
        if d.is_dir() and ervenyes_sid(d.name) and d.stat().st_mtime < hatar:
            shutil.rmtree(d, ignore_errors=True)
            db += 1
    return db


def biztonsagos_ut(rel: str) -> PurePosixPath | None:
    """Relatív útvonal ellenőrzése. Útvonal-bejárás / abszolút út → HibasKeres; rejtett fájl → None (kihagyjuk)."""
    if "\x00" in rel:
        raise HibasKeres("Érvénytelen fájlnév.")
    rel = rel.replace("\\", "/")
    if rel.startswith("/") or re.match(r"^[A-Za-z]:", rel):
        raise HibasKeres(f"Abszolút útvonal nem tölthető fel: {rel[:80]}")
    parts = [p for p in PurePosixPath(rel).parts if p not in ("", ".")]
    if any(p == ".." for p in parts):
        raise HibasKeres(f"Érvénytelen útvonal a feltöltésben (útvonal-bejárás): {rel[:80]}")
    if not parts:
        return None
    if any(p.startswith(".") or p == "__MACOSX" or p.startswith("~$") for p in parts):  # rejtett fájlok, macOS szemét
        return None
    return PurePosixPath(*parts)


def tartalom_ellenoriz(ut: PurePosixPath, tartalom: bytes) -> bool:
    """Engedett kiterjesztés + a tartalom eleje (magic bytes) egyezik-e a kiterjesztéssel."""
    ext = ut.suffix.lower()
    if ext not in ENGEDETT_KITERJESZTES:
        return False
    if len(tartalom) > MAX_FAJL_MERET:
        raise HibasKeres(f"Túl nagy fájl (legfeljebb 50 MB): {ut.name}")
    if ext in _MAGIC and not tartalom.startswith(_MAGIC[ext]):
        return False
    if ext == ".webp" and tartalom[8:12] != b"WEBP":
        return False
    return True


def _titkos_ment(sid: str, ut: PurePosixPath, tartalom: bytes) -> None:
    gyoker = mappa(sid) / "ceg"
    cel = gyoker / ut
    if not cel.resolve().is_relative_to(gyoker.resolve()):
        raise HibasKeres("Érvénytelen útvonal.")
    if sum(1 for p in gyoker.rglob("*") if p.is_file()) >= MAX_FAJL_DB:
        raise HibasKeres(f"Túl sok fájl (legfeljebb {MAX_FAJL_DB}).")
    for sz in reversed(cel.relative_to(gyoker).parents):
        _privat_mappa(gyoker / sz)
    titkos_ir(cel, tartalom, sid.encode())


def fajl_ment(sid: str, rel: str, tartalom: bytes) -> None:
    ut = biztonsagos_ut(rel)
    if ut is None:
        return
    if ut.suffix.lower() == ".zip":
        _zip_kibont(sid, tartalom, ut.parent)
        return
    if not tartalom_ellenoriz(ut, tartalom):
        return  # nem engedett típus vagy a tartalom nem egyezik a kiterjesztéssel → kihagyjuk
    _titkos_ment(sid, ut, tartalom)


def _zip_kibont(sid: str, tartalom: bytes, alap: PurePosixPath) -> None:
    import io
    try:
        zf = zipfile.ZipFile(io.BytesIO(tartalom))
    except zipfile.BadZipFile as e:
        raise HibasKeres("A ZIP-fájl sérült, nem lehet kibontani.") from e
    infok = [i for i in zf.infolist() if not i.is_dir()]
    if len(infok) > MAX_FAJL_DB:
        raise HibasKeres(f"A ZIP túl sok fájlt tartalmaz (legfeljebb {MAX_FAJL_DB}).")
    if sum(i.file_size for i in infok) > MAX_KIBONTOTT:
        raise HibasKeres("A ZIP kibontva túl nagy (legfeljebb 500 MB).")
    ellenorzott = []
    for info in infok:  # először MINDEN bejegyzést ellenőrzünk, csak utána bontunk ki
        if (info.external_attr >> 16) & 0o170000 == 0o120000:
            raise HibasKeres(f"A ZIP szimbolikus linket tartalmaz, ezt nem bontjuk ki: {info.filename[:80]}")
        if info.compress_size and info.file_size > 10 * 1024 * 1024 and info.file_size / info.compress_size > MAX_TOMORITESI_ARANY:
            raise HibasKeres("A ZIP gyanúsan tömörített (zip-bomba?), nem bontjuk ki.")
        if info.file_size > MAX_FAJL_MERET:
            raise HibasKeres(f"Túl nagy fájl a ZIP-ben (legfeljebb 50 MB): {info.filename[:80]}")
        ut = biztonsagos_ut(info.filename)
        if ut is not None:
            ellenorzott.append((info, ut))
    # Beágyazott ZIP-et nem bontunk ki (biztonság). Ha emiatt a cégadatok is hiányoznak, konkrét teendővel megállunk.
    belso = sorted(str(alap / ut) for _, ut in ellenorzott if ut.suffix.lower() == ".zip")
    if belso and not any(ut.suffix.lower() == ".json" and "cegadat" in ut.name.lower() for _, ut in ellenorzott):
        nevek = ", ".join(belso[:3]) + (f" és még {len(belso) - 3}" if len(belso) > 3 else "")
        raise HibasKeres(
            f"A feltöltött ZIP-ben egy másik ZIP van ({nevek}), ennek a tartalmát nem dolgozzuk fel. "
            f"Csomagolja ki, és a benne lévő cégmappát töltse fel (vagy azt csomagolja újra egyetlen ZIP-be). "
            f"A cégmappában legyen ott a {CEGADAT}.")
    osszes = 0
    for info, ut in ellenorzott:
        with zf.open(info) as f:
            adat = f.read(MAX_FAJL_MERET + 1)  # a valós méretet is korlátozzuk (hamis fejléc ellen)
        osszes += len(adat)
        if len(adat) > MAX_FAJL_MERET or osszes > MAX_KIBONTOTT:
            raise HibasKeres("A ZIP kibontva túl nagy.")
        if tartalom_ellenoriz(alap / ut, adat):
            _titkos_ment(sid, alap / ut, adat)


def mintaceg_masol(sid: str, nev: str) -> None:
    forras = config.MINTACEGEK / nev
    if "/" in nev or "\\" in nev or ".." in nev or not forras.is_dir():
        raise HibasKeres("Nincs ilyen mintacég.")
    # A tulajdonosi_valaszok.md-t szándékosan NEM másoljuk: azt a cégvezető mondja el a kérdésekre.
    for p in sorted(forras.rglob("*")):
        if p.is_file() and not p.is_symlink() and p.name != "tulajdonosi_valaszok.md" and not p.name.startswith("."):
            ut = PurePosixPath(nev, *p.relative_to(forras).parts)
            if ut.suffix.lower() in ENGEDETT_KITERJESZTES:
                _titkos_ment(sid, ut, p.read_bytes())


def cegek(sid: str) -> list[dict]:
    """A feltöltésben talált cégek: minden mappa, amelyben cégadat-JSON van (a motor „cegadat” szabálya szerint)."""
    gyoker = mappa(sid) / "ceg"
    mappak = sorted({p.parent for p in gyoker.rglob("*.json") if "cegadat" in p.name.lower()},
                    key=lambda p: p.relative_to(gyoker).as_posix())
    # egymásba ágyazott találatnál a külső mappa a cég (a belső csak almappa)
    mappak = [m for m in mappak if not any(m != k and k in m.parents for k in mappak)]
    out = []
    for m in mappak:
        nev = m.name
        for p in sorted(m.glob("*.json")):
            if "cegadat" in p.name.lower():
                try:
                    nev = json.loads(titkos_olvas(p, sid.encode()).decode("utf-8")).get("cegnev") or nev  # titkosított tároló
                except (OSError, ValueError, AttributeError):
                    pass
                break
        out.append({"mappa": m.relative_to(gyoker).as_posix() or ".", "cegnev": nev,
                    "fajlok": sum(1 for p in m.rglob("*") if p.is_file())})
    return out


def ceg_valaszt(sid: str, rel: str) -> None:
    """A feldolgozandó cég rögzítése. Másik cégre váltáskor a korábbi válaszok és javítások törlődnek."""
    if rel not in {c["mappa"] for c in cegek(sid)}:
        raise HibasKeres("A kiválasztott cég nem található a feltöltésben. Töltse fel újra a dokumentumokat.")
    a = allapot(sid)
    if a.get("ceg_mappa") != rel:
        a.update({"ceg_mappa": rel, "valaszok": {}, "felulbiralasok": {}, "eredmeny": None})
        allapot_ment(sid, a)


def ceg_mappa(sid: str) -> Path:
    """A cég gyökérmappája: a kiválasztott cég, különben ahol a 00_cegadatok.json van, különben a feltöltés gyökere."""
    gyoker = mappa(sid) / "ceg"
    valasztott = allapot(sid).get("ceg_mappa")
    if valasztott and (gyoker / valasztott).is_dir():
        return gyoker / valasztott
    return _ceg_gyoker(gyoker)


def _ceg_gyoker(gyoker: Path) -> Path:
    talalat = sorted(gyoker.rglob("00_cegadatok.json"), key=lambda p: len(p.parts))
    if talalat:
        return talalat[0].parent
    # Egyetlen felső szintű mappa esetén azt használjuk
    elemek = [p for p in gyoker.iterdir()]
    if len(elemek) == 1 and elemek[0].is_dir():
        return elemek[0]
    return gyoker


CEGADAT = "00_cegadatok.json"
# A cégadatok nélkül nem számolható vagy kérdésként bekért mezők (a motor _cegadatok szerint).
CEGADAT_MEZOK = ("G04", "T01", "T02")


def feltoltes_ellenoriz(sid: str) -> list[str]:
    """Feltöltés után: beágyazott ZIP-nél konkrét teendővel megáll, hiányzó cégadatoknál figyelmeztet.

    A motor minden „cegadat” nevű JSON-t elfogad, ezért csak akkor szólunk, ha ilyen egyáltalán nincs.
    """
    gyoker = mappa(sid) / "ceg"
    if any("cegadat" in p.name.lower() for p in gyoker.rglob("*.json")):
        return []
    zipek = sorted(p.relative_to(gyoker).as_posix() for p in gyoker.rglob("*")
                   if p.is_file() and p.suffix.lower() == ".zip")
    if zipek:
        nevek = ", ".join(zipek[:3]) + (f" és még {len(zipek) - 3}" if len(zipek) > 3 else "")
        raise HibasKeres(
            f"A feltöltött ZIP-ben egy másik ZIP van ({nevek}), ennek a tartalmát nem dolgozzuk fel. "
            f"Csomagolja ki, és a benne lévő cégmappát töltse fel (vagy azt csomagolja újra egyetlen ZIP-be). "
            f"A cégmappában legyen ott a {CEGADAT}.")
    mappak = sorted(p.name for p in ceg_mappa(sid).iterdir() if p.is_dir())
    talalt = (f"A feltöltésben ezeket a mappákat találtuk: {', '.join(mappak[:3])}"
              f"{f' és még {len(mappak) - 3}' if len(mappak) > 3 else ''}."
              if mappak else "A feltöltésben nincs almappa, csak különálló fájlok.")
    mezok = config.mezo_map()
    erintett = ", ".join(f"{m} {mezok[m]['megnevezes']}" for m in CEGADAT_MEZOK if m in mezok)
    return [
        f"Nem találtuk a {CEGADAT} fájlt. {talalt} Enélkül hiányzik a cégnév, a nettó árbevétel és a telephely "
        f"területe, ezért ezek a mezők üresek vagy hibásak lehetnek: {erintett}. Ha megvan a fájl, tegye a cég "
        f"mappájába (a szamlak, hr, flotta mappák mellé), és töltse fel újra a teljes mappát."
    ]


@contextlib.contextmanager
def feldolgozo_mappa(sid: str):
    """A titkosított fájlok visszafejtése egy privát (0700) ideiglenes mappába a feldolgozás idejére; utána azonnal törlés."""
    gyoker = mappa(sid) / "ceg"
    td = Path(tempfile.mkdtemp(prefix="esg_"))  # mkdtemp: 0700
    try:
        for p in gyoker.rglob("*"):
            if p.is_file() and not p.is_symlink():
                cel = td / p.relative_to(gyoker)
                cel.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                fd = os.open(cel, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(fd, "wb") as h:
                    h.write(titkos_olvas(p, sid.encode()))
        valasztott = allapot(sid).get("ceg_mappa")  # több cég esetén a kiválasztott
        yield td / valasztott if valasztott and (td / valasztott).is_dir() else _ceg_gyoker(td)
    finally:
        shutil.rmtree(td, ignore_errors=True)


def ai_cache_mappa(sid: str) -> Path:
    return mappa(sid) / "ai_cache"


def fajl_lista(sid: str) -> list[str]:
    g = ceg_mappa(sid)
    return sorted(p.relative_to(g).as_posix() for p in g.rglob("*") if p.is_file())


def mintacegek() -> list[dict]:
    out = []
    for d in sorted(config.MINTACEGEK.iterdir()) if config.MINTACEGEK.is_dir() else []:
        if not d.is_dir():
            continue
        nev = d.name
        try:
            nev = json.loads((d / "00_cegadatok.json").read_text(encoding="utf-8"))["cegnev"]
        except Exception:
            pass
        out.append({"mappa": d.name, "cegnev": nev})
    return out


# --------------------------------------------------------------------------
# Kézi felülbírálás
# --------------------------------------------------------------------------
def ertek_ertelmez(mezo: dict, nyers) -> object:
    """Felhasználói bevitel → a mező típusának megfelelő érték (magyar formátum is jó)."""
    tipus = mezo["tipus"]
    if tipus == "logikai":
        if isinstance(nyers, bool):
            return nyers
        s = str(nyers).strip().lower()
        if s in ("igen", "true", "1", "i", "van"):
            return True
        if s in ("nem", "false", "0", "n", "nincs"):
            return False
        raise HibasKeres("Igen vagy nem választ adjon meg.")
    if isinstance(nyers, (int, float)) and not isinstance(nyers, bool):
        szam = float(nyers)
    else:
        s = str(nyers).strip().replace(" ", "").replace(" ", "").replace(",", ".")
        try:
            szam = float(s)
        except ValueError as e:
            raise HibasKeres(f"„{nyers}” nem szám. Példa: {'12' if tipus == 'egesz' else '12,5'}") from e
    if not math.isfinite(szam):
        raise HibasKeres(f"„{nyers}” nem szám. Példa: {'12' if tipus == 'egesz' else '12,5'}")
    if szam < 0:
        raise HibasKeres("Az érték nem lehet negatív.")
    if tipus == "egesz":
        if not float(szam).is_integer():
            raise HibasKeres("Ide egész számot írjon.")
        return int(szam)
    return szam


_KERDES_TIPUS = {"igen_nem": "logikai", "egesz": "egesz", "szam": "szam"}


def valaszok_ertelmez(a: dict, nyers: dict) -> dict:
    """A hiánypótló válaszok ellenőrzése a kérdés típusa szerint (igen/nem, nemnegatív egész vagy szám).

    Az üres válasz kimarad (nincs megválaszolva). Ha bármelyik érvénytelen, egyik sem kerül mentésre:
    a HibasValaszok kérdésenként megmondja, mit kell javítani.
    """
    tipusok = {k["id"]: _KERDES_TIPUS.get(k.get("tipus"))
               for k in ((a.get("eredmeny") or {}).get("kerdesek") or [])}
    mezok = config.mezo_map()
    out, hibak = {}, {}
    for kid, v in (nyers or {}).items():
        if v is None or (isinstance(v, str) and not v.strip()):
            continue
        tipus = tipusok.get(kid) or (mezok.get(kid) or {}).get("tipus")
        if not tipus:
            hibak[kid] = "Ehhez az azonosítóhoz nem tartozik kérdés."
            continue
        try:
            out[kid] = ertek_ertelmez({"tipus": tipus}, v)
        except HibasKeres as e:
            hibak[kid] = str(e)
    if hibak:
        raise HibasValaszok(hibak)
    return out


def alkalmaz(eredmeny: dict | None, felulbiralasok: dict) -> dict | None:
    """A kézi módosításokat ráteszi a motor eredményére (a motor kimenetét nem írja felül a lemezen)."""
    if eredmeny is None:
        return None
    e = copy.deepcopy(eredmeny)
    for m in e.get("mezok", []):
        fb = felulbiralasok.get(m["id"])
        if not fb or m.get("kezi"):  # a motor már alkalmazta (és újraszámolta a származtatott mezőket)
            continue
        m["eredeti_ertek"] = m.get("ertek")
        m["ertek"] = fb["ertek"]
        m["kezi"] = True
        m["allapot"] = "kezi"
        m["megjegyzes"] = f"Kézzel módosítva: {fb['megjegyzes']}"
        m["forrasok"] = list(m.get("forrasok") or []) + [{
            "dokumentum": "kézzel módosítva",
            "reszlet": f"{fb['megjegyzes']} (eredeti érték: {_szoveg(m['eredeti_ertek'])}; {fb.get('ido', '')})",
            "ertek": fb["ertek"], "egyseg": m.get("mertekegyseg"),
        }]
        e.setdefault("kimenet", {}).setdefault("ertekek", {})[m["id"]] = fb["ertek"]
    return e


def _szoveg(v) -> str:
    if v is None:
        return "nincs"
    if isinstance(v, bool):
        return "igen" if v else "nem"
    return str(v)
