"""Webes biztonság: biztonsági fejlécek, opcionális jelszó (ESG_JELSZO), lejárt munkamenetek időszakos törlése."""
from __future__ import annotations

import base64
import os
import secrets
import threading

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
       "font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; "
       "frame-ancestors 'none'")

FEJLECEK = {
    "Content-Security-Policy": CSP,
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=(), usb=(), interest-cohort=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
}


class Biztonsag(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        jelszo = os.environ.get("ESG_JELSZO")
        if jelszo and not _jelszo_ok(request.headers.get("authorization", ""), jelszo):
            return Response("Bejelentkezés szükséges.", status_code=401,
                            headers={"WWW-Authenticate": 'Basic realm="ESG-asszisztens", charset="UTF-8"', **FEJLECEK})
        valasz = await call_next(request)
        for k, v in FEJLECEK.items():
            valasz.headers.setdefault(k, v)
        if request.url.path.startswith("/api/") or request.url.path == "/":
            valasz.headers["Cache-Control"] = "no-store"
            valasz.headers["Pragma"] = "no-cache"
        return valasz


def _jelszo_ok(fejlec: str, jelszo: str) -> bool:
    if not fejlec.lower().startswith("basic "):
        return False
    try:
        _, _, pw = base64.b64decode(fejlec[6:]).decode("utf-8").partition(":")
    except Exception:
        return False
    return secrets.compare_digest(pw.encode(), jelszo.encode())


def takarito_inditasa(torles, idokoz_mp: int = 1800) -> None:
    """Indításkor és utána félóránként törli a megőrzési időnél régebbi munkameneteket."""
    def ciklus():
        while True:
            try:
                torles()
            except Exception:
                pass
            ev.wait(idokoz_mp)

    ev = threading.Event()
    threading.Thread(target=ciklus, name="esg-takarito", daemon=True).start()
