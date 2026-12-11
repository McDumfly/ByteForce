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

    if not enabled() or doc.ext not in (".jpg", ".jpeg", ".png"):
        return []
    import hashlib

    raw = doc.path.read_bytes()
    ck = CACHE / f"{hashlib.sha256(raw).hexdigest()[:24]}_{attempt}.json"
    b64 = base64.b64encode(raw).decode()
    prompt = ("Ez egy magyar üzemanyagkártya-kivonat szkennelt oldala. Add vissza CSAK JSON tömbként az összes tranzakciós sort: "
              '[{"datum":"2025.08.01.","rendszam":"ABC-123","termek":"Gázolaj","mennyiseg":12.34,"egysegar":601.2,"osszeg":7419}]. '
              "Tizedesvessző helyett pontot használj, semmit ne találj ki.")
    if attempt:
        prompt += (" FONTOS: az előző kiolvasásból kimaradt legalább egy sor. Haladj fentről lefelé soronként a lap legaljáig, "
                   "a kis mennyiségű (pl. 20–60 literes) és a halványabb sorokat is add vissza, egyet se hagyj ki.")
    try:
        mime = "image/png" if doc.ext == ".png" else "image/jpeg"
        if ck.exists():
            txt = ck.read_text(encoding="utf-8")
        else:
            txt = _chat([{"role": "user", "content": [{"type": "text", "text": prompt}, {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}]}])
        arr = json.loads(re.search(r"\[.*\]", txt, re.S).group(0))
        CACHE.mkdir(parents=True, exist_ok=True)
        ck.write_text(txt, encoding="utf-8")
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
