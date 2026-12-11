"""Munkamenetek: minden feltöltés a ./munka/<azonosító>/ mappába kerül, a gépen marad."""
from __future__ import annotations

import copy
import json
import math
import re
import shutil
import uuid
import zipfile
from datetime import datetime
from pathlib import Path, PurePosixPath

from . import config

_SID = re.compile(r"^[a-f0-9]{32}$")


class HibasKeres(ValueError):
    """Felhasználónak szóló (magyar) hibaüzenet."""


class HibasValaszok(HibasKeres):
    """Egy vagy több hiánypótló válasz érvénytelen; a `mezok` kérdésenként adja a javítás módját."""

    def __init__(self, mezok: dict[str, str]):
        self.mezok = mezok
        super().__init__(f"{len(mezok)} válasz javítandó: " + "; ".join(f"{k}: {v}" for k, v in mezok.items()))


def uj() -> str:
    sid = uuid.uuid4().hex
    (config.MUNKA / sid / "ceg").mkdir(parents=True, exist_ok=True)
    allapot_ment(sid, {"letrehozva": datetime.now().isoformat(timespec="seconds"),
                       "valaszok": {}, "felulbiralasok": {}, "eredmeny": None})
    return sid


def mappa(sid: str) -> Path:
    if not sid or not _SID.match(sid) or not (config.MUNKA / sid).is_dir():
        raise HibasKeres("Ismeretlen munkamenet – kérjük, töltse fel újra a dokumentumokat.")
    return config.MUNKA / sid


def allapot(sid: str) -> dict:
    return json.loads((mappa(sid) / "allapot.json").read_text(encoding="utf-8"))


def allapot_ment(sid: str, a: dict) -> None:
    p = config.MUNKA / sid / "allapot.json"
    p.write_text(json.dumps(a, ensure_ascii=False, indent=1), encoding="utf-8")


def biztonsagos_ut(rel: str) -> PurePosixPath | None:
    """Relatív útvonal tisztítása (nincs '..', nincs abszolút út)."""
    rel = rel.replace("\\", "/")
    parts = [p for p in PurePosixPath(rel).parts if p not in ("", ".", "/")]
    if not parts or any(p == ".." for p in parts) or parts[0].endswith(":"):
        return None
    if any(p.startswith(".") or p == "__MACOSX" for p in parts):  # rejtett fájlok, macOS szemét
        return None
    return PurePosixPath(*parts)


def fajl_ment(sid: str, rel: str, tartalom: bytes) -> None:
    ut = biztonsagos_ut(rel)
    if ut is None:
        return
    cel = mappa(sid) / "ceg" / ut
    if ut.suffix.lower() == ".zip":
        _zip_kibont(sid, tartalom, ut.parent)
        return
    cel.parent.mkdir(parents=True, exist_ok=True)
    cel.write_bytes(tartalom)


def _zip_kibont(sid: str, tartalom: bytes, alap: PurePosixPath) -> None:
    import io
    try:
        zf = zipfile.ZipFile(io.BytesIO(tartalom))
    except zipfile.BadZipFile as e:
        raise HibasKeres("A ZIP-fájl sérült, nem lehet kibontani.") from e
    for info in zf.infolist():
        if info.is_dir():
            continue
        ut = biztonsagos_ut(info.filename)
        if ut is None:
            continue
        cel = mappa(sid) / "ceg" / alap / ut
        cel.parent.mkdir(parents=True, exist_ok=True)
        cel.write_bytes(zf.read(info))


def mintaceg_masol(sid: str, nev: str) -> None:
    forras = config.MINTACEGEK / nev
    if "/" in nev or ".." in nev or not forras.is_dir():
        raise HibasKeres("Nincs ilyen mintacég.")
    cel = mappa(sid) / "ceg" / nev
    # A tulajdonosi_valaszok.md-t szándékosan NEM másoljuk: azt a cégvezető mondja el a kérdésekre.
    shutil.copytree(forras, cel, dirs_exist_ok=True, ignore=shutil.ignore_patterns("tulajdonosi_valaszok.md", ".*"))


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
                    nev = json.loads(p.read_text(encoding="utf-8")).get("cegnev") or nev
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
        if not fb:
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
