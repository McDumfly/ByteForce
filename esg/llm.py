"""Opcionális nyelvi modell (OpenAI-kompatibilis API: helyi Ollama, EU-s vagy más szolgáltató).

Alapból KIKAPCSOLVA: minden a gépen marad (helyi OCR). Bekapcsolás környezeti változókkal:
  LLM_BASE_URL (pl. http://localhost:11434/v1 – Ollama), LLM_MODEL, LLM_API_KEY
A modell csak a helyi OCR-rel ki nem olvasható szkennelt sorokat olvassa ki; számolni soha nem számol.
"""
from __future__ import annotations

import base64
import json
import os
import re

from pathlib import Path

from .util import hu_date


def enabled() -> bool:
    return bool(os.environ.get("LLM_BASE_URL") and os.environ.get("LLM_MODEL"))


def status(used: bool = False) -> dict:
    base = os.environ.get("LLM_BASE_URL", "")
    if not enabled():
        return {"hasznalt": False, "szolgaltato": "nincs", "modell": "", "leiras": "AI-modell kikapcsolva – minden adat a gépen marad (helyi szövegfelismerés)."}
    local = any(h in base for h in ("localhost", "127.0.0.1", "ollama", "host.docker.internal"))
    return {
        "hasznalt": bool(used), "szolgaltato": "helyi" if local else "kulso", "modell": os.environ.get("LLM_MODEL", ""),
        "leiras": ("Helyi nyelvi modell – az adat nem hagyja el a gépet." if local
                   else f"Külső AI-szolgáltató ({base.split('/')[2] if '//' in base else base}) – a szkennelt dokumentum képe elhagyja a gépet."),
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
        if doc.ext in (".jpg", ".jpeg", ".png"):
            import hashlib

            raw = doc.path.read_bytes()
            ck = CACHE / f"{hashlib.sha256(raw).hexdigest()[:24]}_{attempt}.json"
            mime = "image/png" if doc.ext == ".png" else "image/jpeg"
            if ck.exists():
                txt = ck.read_text(encoding="utf-8")
            else:
                txt = _chat([{"role": "user", "content": [{"type": "text", "text": prompt}, {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{base64.b64encode(raw).decode()}"}}]}])
                CACHE.mkdir(parents=True, exist_ok=True)
                ck.write_text(txt, encoding="utf-8")
        else:  # szkennelt PDF vagy más képformátum: oldalanként képpé alakítva
            from .docs import doc_images

            imgs = doc_images(doc)
            if not imgs:
                return []
            txt = _cached_vision(b"".join(b for _, b in imgs) + bytes([attempt]), prompt, imgs, "uzemanyag") or ""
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


def _cached_vision(key_bytes: bytes, prompt: str, images: list[tuple[str, bytes]], tag: str) -> str | None:
    import hashlib

    ck = CACHE / f"{tag}_{hashlib.sha256(key_bytes + prompt.encode()).hexdigest()[:24]}.json"
    if ck.exists():
        return ck.read_text(encoding="utf-8")
    content = [{"type": "text", "text": prompt}] + [
        {"type": "image_url", "image_url": {"url": f"data:{m};base64,{base64.b64encode(b).decode()}"}} for m, b in images
    ]
    try:
        txt = _chat([{"role": "user", "content": content}])
    except Exception:
        return None
    CACHE.mkdir(parents=True, exist_ok=True)
    ck.write_text(txt, encoding="utf-8")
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
    txt = _cached_vision(b"".join(b for _, b in imgs), UTILITY_PROMPT, imgs, "kozmu")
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
