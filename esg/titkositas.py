"""Titkosítás nyugalmi állapotban (AES-256-GCM) – feltöltött fájlok, munkamenet-állapot, AI-gyorsítótár.

Kulcs: az ESG_KULCS környezeti változó (32 bájt base64-ben vagy hexben), különben egy automatikusan
létrehozott kulcsfájl (alapból ./kulcs/esg.kulcs, 0600-as jogosultsággal, a munka-mappán KÍVÜL;
az ESG_KULCS_FAJL változóval áthelyezhető). A kulcs soha nem kerül a gitbe és a Docker-képbe.
"""
from __future__ import annotations

import base64
import os
import secrets
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FEJ = b"ESGENC1"  # titkosított fájl jelölője


def kulcs_fajl() -> Path:
    return Path(os.environ.get("ESG_KULCS_FAJL") or ROOT / "kulcs" / "esg.kulcs")


@lru_cache
def kulcs() -> bytes:
    env = (os.environ.get("ESG_KULCS") or "").strip()
    if env:
        try:
            k = bytes.fromhex(env) if len(env) == 64 else base64.b64decode(env)
        except Exception as e:
            raise RuntimeError("Az ESG_KULCS értéke nem érvényes (32 bájt hexben vagy base64-ben).") from e
        if len(k) != 32:
            raise RuntimeError("Az ESG_KULCS 32 bájtos (256 bites) kulcs legyen.")
        return k
    f = kulcs_fajl()
    if f.exists():
        k = f.read_bytes()
        if len(k) == 32:
            return k
        raise RuntimeError(f"Sérült kulcsfájl: {f}")
    f.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(f.parent, 0o700)
    k = secrets.token_bytes(32)
    fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as h:
        h.write(k)
    return k


def titkosit(adat: bytes, kontextus: bytes = b"") -> bytes:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    nonce = secrets.token_bytes(12)
    return FEJ + nonce + AESGCM(kulcs()).encrypt(nonce, adat, kontextus)


def visszafejt(adat: bytes, kontextus: bytes = b"") -> bytes:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    if not adat.startswith(FEJ):
        raise ValueError("nem titkosított adat")
    n = len(FEJ)
    return AESGCM(kulcs()).decrypt(adat[n:n + 12], adat[n + 12:], kontextus)


def titkos_ir(ut: Path, adat: bytes, kontextus: bytes = b"") -> None:
    ut.parent.mkdir(parents=True, exist_ok=True)
    tmp = ut.with_name(ut.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as h:
        h.write(titkosit(adat, kontextus))
    os.replace(tmp, ut)


def titkos_olvas(ut: Path, kontextus: bytes = b"") -> bytes:
    nyers = ut.read_bytes()
    if not nyers.startswith(FEJ):  # régi, titkosítatlan fájl (pl. korábbi gyorsítótár) – olvasható marad
        return nyers
    return visszafejt(nyers, kontextus)
