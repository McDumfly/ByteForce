"""Beállítások: elérési utak és környezeti változók egy helyen."""
from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
APP_DIR = Path(__file__).resolve().parent
CSOMAG = Path(os.environ.get("ESG_CSOMAG", ROOT / "data" / "MKIK_ESG_versenyzoi_csomag"))
MINTACEGEK = CSOMAG / "mintacegek"
MEZOK_JSON = CSOMAG / "kimeneti_formatum" / "mezok.json"
REFERENCIA = CSOMAG / "fejlesztesi_referencia"
VSME_JSON = CSOMAG / "tamogato_anyagok" / "vsme_alapmodul_adatpontok_egyszerusitett.json"
ALAP_KERDOIV = CSOMAG / "tamogato_anyagok" / "esg_kerdoiv_verseny_valtozat.json"
MUNKA = Path(os.environ.get("ESG_MUNKA", ROOT / "munka"))
FONTS = APP_DIR / "fonts"

FORMATUM = "MKIK-ESG-2026"


def kerdoiv_sablon_utvonal() -> Path:
    """A beszállítói kérdőív sablonja – a KERDOIV_SABLON környezeti változóval cserélhető."""
    return Path(os.environ.get("KERDOIV_SABLON") or ALAP_KERDOIV)


@lru_cache
def katalogus() -> dict:
    return json.loads(MEZOK_JSON.read_text(encoding="utf-8"))


def mezok() -> list[dict]:
    return katalogus()["mezok"]


def mezo_map() -> dict[str, dict]:
    return {m["id"]: m for m in mezok()}


def anomalia_jelentes() -> dict[str, str]:
    return {a["kod"]: a["jelentes"] for a in katalogus()["anomalia_kodok"]}


def kerdoiv_sablon() -> dict:
    return json.loads(kerdoiv_sablon_utvonal().read_text(encoding="utf-8"))


def vsme() -> dict:
    return json.loads(VSME_JSON.read_text(encoding="utf-8"))


def ai_beallitas() -> dict:
    """Az AI-beállítás a környezeti változókból (OpenAI-kompatibilis végpont).

    Ugyanazt a sémát adja, mint a motor eredményének `ai` mezője, hogy a felület
    feldolgozás előtt is meg tudja mutatni, hová mehetnek az adatok.
    """
    base = (os.environ.get("LLM_BASE_URL") or "").strip()
    modell = (os.environ.get("LLM_MODEL") or "").strip()
    if not base:
        return {"hasznalt": False, "szolgaltato": "nincs", "modell": ""}
    host = (urlparse(base).hostname or base).lower()
    helyi = host in ("localhost", "127.0.0.1", "::1", "ollama", "host.docker.internal") or host.endswith(".local") \
        or host.startswith("192.168.") or host.startswith("10.")
    return {"hasznalt": False, "szolgaltato": "helyi" if helyi else "kulso", "modell": modell, "host": host}
