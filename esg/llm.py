"""Opcionális nyelvi modell (OpenAI-kompatibilis API: helyi Ollama, EU-s vagy más szolgáltató).

Alapból KIKAPCSOLVA: minden a gépen marad (helyi OCR). Két feltétel kell a használatához:
  1. beállítás környezeti változókkal: LLM_BASE_URL (pl. http://localhost:11434/v1 – Ollama), LLM_MODEL, LLM_API_KEY;
  2. a felhasználó kifejezett hozzájárulása (webes kapcsoló / CLI --ai) – lásd `engedely()`.
A modell csak a helyi OCR-rel ki nem olvasható szkennelt oldalakat kapja meg, KÉPKÉNT, a személyes és
cégazonosító adatokat kitakarva (esg/maszk.py). Szöveget, Excelt, HR-adatot soha nem küldünk.
Minden külső hívás bekerül az adatkezelési naplóba (idő, szolgáltató, modell, dokumentum, méret, ujjlenyomat – tartalom nem).
Számolni a modell soha nem számol.
"""
from __future__ import annotations

import base64
import contextlib
import contextvars
import hashlib
import json
import os
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from .util import hu_date


def konfiguralt() -> bool:
    """Be van-e állítva AI-szolgáltató (ez még NEM jelent engedélyt a használatára)."""
    return bool(os.environ.get("LLM_BASE_URL") and os.environ.get("LLM_MODEL"))


@dataclass
class AIKornyezet:
    """Egy feldolgozás AI-környezete: engedély, gyorsítótár-mappa (munkamenetenként), adatkezelési napló."""
    engedely: bool = False
    cache_dir: Path | None = None       # None → a globális (titkosított) gyorsítótár
    olvas_globalis: bool = True         # a globális gyorsítótár olvasható-e (csak a hash-kulcs alapján)
    naplo: list = field(default_factory=list)


_AI: contextvars.ContextVar[AIKornyezet | None] = contextvars.ContextVar("esg_ai", default=None)


def kornyezet() -> AIKornyezet:
    return _AI.get() or AIKornyezet()


@contextlib.contextmanager
def engedely(k: AIKornyezet):
    tok = _AI.set(k)
    try:
        yield k
    finally:
        _AI.reset(tok)


def enabled() -> bool:
    """Használható-e most az AI: be van állítva ÉS a felhasználó engedélyezte."""
    return konfiguralt() and kornyezet().engedely


def host() -> str:
    base = (os.environ.get("LLM_BASE_URL") or "").strip()
    return (urlparse(base).hostname or base).lower()


def helyi() -> bool:
    h = host()
    return h in ("localhost", "127.0.0.1", "::1", "ollama", "host.docker.internal") or h.endswith(".local")


def status(used: bool = False) -> dict:
    k = kornyezet()
    if not enabled():
        return {"hasznalt": False, "szolgaltato": "nincs", "modell": "", "naplo": list(k.naplo),
                "leiras": "AI-kiolvasás kikapcsolva – minden adat a gépen marad (helyi szövegfelismerés)."}
    local = helyi()
    return {
        "hasznalt": bool(used), "szolgaltato": "helyi" if local else "kulso", "modell": os.environ.get("LLM_MODEL", ""),
        "host": host(), "naplo": list(k.naplo),
        "leiras": ("Helyi nyelvi modell – az adat nem hagyja el a gépet." if local
                   else f"Külső AI-szolgáltató ({host()}) – a szkennelt dokumentum kitakart oldalképe elhagyja a gépet."),
    }


def _chat(messages, max_tokens=16000):
    import httpx

    r = httpx.post(
        os.environ["LLM_BASE_URL"].rstrip("/") + "/chat/completions",
        headers={"Authorization": f"Bearer {os.environ.get('LLM_API_KEY', 'none')}"},
        json={"model": os.environ["LLM_MODEL"], "messages": messages, "max_completion_tokens": max_tokens, "temperature": 0},
        timeout=240,
    )
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"] or ""


CACHE = Path(os.environ.get("LLM_CACHE", Path(__file__).resolve().parent.parent / "munka" / ".ai_cache"))


def _cache_olvas(nev: str) -> str | None:
    from .titkositas import titkos_olvas

    k = kornyezet()
    helyek = ([k.cache_dir] if k.cache_dir else []) + ([CACHE] if (k.olvas_globalis or not k.cache_dir) else [])
    for d in helyek:
        p = d / nev
        if p.exists():
            try:
                return titkos_olvas(p).decode("utf-8")
            except Exception:
                continue
    return None


def _cache_ir(nev: str, txt: str) -> None:
    from .titkositas import titkos_ir

    d = kornyezet().cache_dir or CACHE
    d.mkdir(parents=True, exist_ok=True)
    os.chmod(d, 0o700)
    titkos_ir(d / nev, txt.encode("utf-8"))


def _naplo(dokumentum: str, kuldott: list[bytes], kuldve: bool, megjegyzes: str = "") -> None:
    """Adatkezelési napló – soha nem tartalmaz tartalmat, csak méretet és ujjlenyomatot."""
    kornyezet().naplo.append({
        "ido": datetime.now().isoformat(timespec="seconds"),
        "host": host(), "modell": os.environ.get("LLM_MODEL", ""),
        "helyi": helyi(), "dokumentum": dokumentum,
        "mi": f"{len(kuldott)} maszkolt oldalkép" if kuldve else "semmi (gyorsítótárból)",
        "bajt": sum(len(b) for b in kuldott) if kuldve else 0,
        "sha256": [hashlib.sha256(b).hexdigest()[:16] for b in kuldott] if kuldve else [],
        "kuldve": kuldve, "megjegyzes": megjegyzes,
    })


def _maszkolt(images: list[tuple[str, bytes]]) -> list[tuple[str, bytes]] | None:
    """Minden oldalkép kitakarása; ha egy is nem sikerül, semmit nem küldünk (biztonságos leállás)."""
    from .maszk import maszkol

    out = []
    for _, b in images:
        m = maszkol(b)
        if m is None:
            return None
        out.append(m)
    return out


def fuel_lines_from_image(doc, bad_lines: list[str], attempt: int = 0):
    """Szkennelt üzemanyag-kivonat sorai képből, JSON-ban; a kód ellenőrzi: mennyiség × egységár ≈ összeg."""
    from .invoices import Tetel, product_kind

    if not enabled():
        return []
    prompt = ("Ez egy magyar üzemanyagkártya-kivonat szkennelt oldala. Add vissza CSAK JSON tömbként az összes tranzakciós sort: "
              '[{"datum":"2025.08.01.","rendszam":"ABC-123","termek":"Gázolaj","mennyiseg":12.34,"egysegar":601.2,"osszeg":7419}]. '
              "Tizedesvessző helyett pontot használj, semmit ne találj ki.")
    if attempt:
        prompt += (" FONTOS: az előző kiolvasásból kimaradt legalább egy sor. Haladj fentről lefelé soronként a lap legaljáig, "
                   "a kis mennyiségű (pl. 20–60 literes) és a halványabb sorokat is add vissza, egyet se hagyj ki.")
    try:
        from .docs import doc_images  # noqa: F811

        imgs = doc_images(doc)
        if not imgs:
            return []
        if doc.ext in (".jpg", ".jpeg", ".png"):
            # a gyorsítótár kulcsa az EREDETI kép ujjlenyomata (a kép maga nem kerül tárolásra)
            ck = f"{hashlib.sha256(imgs[0][1]).hexdigest()[:24]}_{attempt}.json"
            txt = _vision(ck, prompt, imgs, doc.rel) or ""
        else:  # szkennelt PDF vagy más képformátum: oldalanként képpé alakítva
            txt = _cached_vision(b"".join(b for _, b in imgs) + bytes([attempt]), prompt, imgs, "uzemanyag", doc.rel) or ""
        arr = json.loads(re.search(r"\[.*\]", txt, re.S).group(0))
    except Exception:
        return []
    out = []
    for x in arr:
        try:
            q, p, a = float(x["mennyiseg"]), float(x["egysegar"]), float(x["osszeg"])
        except Exception:
            continue
        if abs(q * p - a) > q * 0.006 + 1.0:  # egységár 2 tizedesre kerekítve + összeg forintra
            continue  # a kód nem fogadja el, ha nem stimmel az ellenőrző szorzat
        d = hu_date(str(x.get("datum", "")))
        out.append(Tetel(doc.rel, product_kind(str(x.get("termek", ""))), q, "l", f"AI-val kiolvasott sor: {x}", d, d,
                         rendszam=str(x.get("rendszam", "")), extra={"llm": True, "osszeg": a, "egysegar": p}))
    return out


def _cached_vision(key_bytes: bytes, prompt: str, images: list[tuple[str, bytes]], tag: str, dokumentum: str = "") -> str | None:
    ck = f"{tag}_{hashlib.sha256(key_bytes + prompt.encode()).hexdigest()[:24]}.json"
    return _vision(ck, prompt, images, dokumentum)


def _vision(ck: str, prompt: str, images: list[tuple[str, bytes]], dokumentum: str) -> str | None:
    if not enabled():
        return None
    txt = _cache_olvas(ck)
    if txt is not None:
        _naplo(dokumentum, [], False)
        return txt
    maszkolt = _maszkolt(images)
    if maszkolt is None:
        _naplo(dokumentum, [], False, "a kitakarás nem sikerült – nem küldtünk semmit")
        return None
    content = [{"type": "text", "text": prompt}] + [
        {"type": "image_url", "image_url": {"url": f"data:{m};base64,{base64.b64encode(b).decode()}"}} for m, b in maszkolt
    ]
    _naplo(dokumentum, [b for _, b in maszkolt], True)
    try:
        txt = _chat([{"role": "user", "content": content}])
    except Exception:
        return None
    _cache_ir(ck, txt)
    return txt


UTILITY_PROMPT = (
    "Ez egy magyar közműszámla (villamos energia, földgáz, távhő vagy víz) szkennelt képe. Olvasd ki pontosan, és add vissza CSAK egy JSON objektumot: "
    '{"tipus":"villamos_energia|foldgaz|tavho|viz","szamlaszam":"...","helyesbito":false,"helyesbitett_szamla":null,'
    '"kezdet":"2025.01.01.","veg":"2025.01.31.","nyito_meroallas":null,"zaro_meroallas":null,'
    '"mennyiseg":0,"egyseg":"kWh|MJ|GJ|m3","hoertek_mj_per_m3":null}. '
    "A mennyiseg az elszámolt mennyiség (helyesbítő számlánál a HELYES mennyiség, nem a különbözet); földgáznál, ha van kWh, azt add meg. "
    "Tizedesvessző helyett pontot használj, ezres elválasztó nélkül. Amit nem látsz, az legyen null; semmit ne találj ki."
)


def utility_from_image(doc):
    """Szkennelt közműszámla kiolvasása AI-val; a kód ellenőrzi (mérőállás-különbség ≈ mennyiség, ha mindkettő megvan)."""
    from .docs import doc_images
    from .invoices import Tetel
    from .util import hu_date

    if not enabled():
        return []
    imgs = doc_images(doc)
    if not imgs:
        return []
    txt = _cached_vision(b"".join(b for _, b in imgs), UTILITY_PROMPT, imgs, "kozmu", doc.rel)
    if not txt:
        return []
    try:
        x = json.loads(re.search(r"\{.*\}", txt, re.S).group(0))
        q = float(x["mennyiseg"])
    except Exception:
        return []
    unit = {"m3": "m³", "m³": "m³"}.get(str(x.get("egyseg")), str(x.get("egyseg") or "kWh"))
    ny, za = x.get("nyito_meroallas"), x.get("zaro_meroallas")
    ny = float(ny) if ny not in (None, "") else None
    za = float(za) if za not in (None, "") else None
    # ellenőrzés: ahol a mérő ugyanabban az egységben mér, mint a számla, a különbségnek egyeznie kell
    if ny is not None and za is not None and unit in ("kWh", "m³") and doc.tipus in ("villamos_energia", "viz") and not x.get("helyesbito"):
        if abs((za - ny) - q) > max(1.0, 0.002 * q):
            return []
    extra = {"ai": True}
    if x.get("helyesbito"):
        extra["helyesbito"] = True
    if unit == "m³" and doc.tipus == "foldgaz" and x.get("hoertek_mj_per_m3"):
        extra["hoertek"] = float(x["hoertek_mj_per_m3"])
    t = Tetel(doc.rel, doc.tipus, q, unit, f"AI-val kiolvasott szkennelt számla: {q:g} {unit}",
              hu_date(str(x.get("kezdet") or "")), hu_date(str(x.get("veg") or "")), str(x.get("szamlaszam") or ""),
              str(x.get("helyesbitett_szamla") or "") if x.get("helyesbito") else "", ny, za, extra=extra)
    return [t]
