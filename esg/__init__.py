"""esgs (ESG segéd) – a KKV ESG-jelentés számolómotorja."""
import os
from pathlib import Path


def _load_dotenv():
    """Egyszerű .env-betöltés (a már beállított környezeti változókat nem írja felül)."""
    p = Path(os.environ.get("ESG_ENV_FILE", Path(__file__).resolve().parent.parent / ".env"))
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()
