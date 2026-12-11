"""Adatvédelmi és biztonsági tesztek: kitakarás, zip-slip, munkamenet-azonosító, titkosítás, fejlécek, külső URL-ek."""
import io
import re
import shutil
import subprocess
import zipfile
from pathlib import Path, PurePosixPath

import pytest

from tests.test_app import CEGEK, CSOMAG, kliens  # noqa: F401  (közös fixture)

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.skipif(not shutil.which("tesseract"), reason="nincs tesseract")
def test_maszkolas_szamlan(tmp_path):
    import pdfplumber

    from esg.maszk import maszkol

    pdf = CSOMAG / "mintacegek" / CEGEK["01"] / "szamlak/villamos_energia/2025-01_villamos_energia_szamla.pdf"
    buf = io.BytesIO()
    with pdfplumber.open(str(pdf)) as d:
        d.pages[0].to_image(resolution=200).original.save(buf, "PNG")
    mime, kep = maszkol(buf.getvalue())
    assert mime == "image/png"
    p = tmp_path / "m.png"
    p.write_bytes(kep)
    szoveg = subprocess.run(["tesseract", str(p), "-", "-l", "hun"], capture_output=True, text=True).stdout
    sima = re.sub(r"\s", "", szoveg)
    assert "Kovászos" not in szoveg and "Kenyér Kft" not in szoveg
    assert "99100071" not in sima                  # vevő adószáma
    assert "S3724953954" not in sima              # POD
    assert "89918134" not in sima                  # mérő gyári száma
    assert "Sütőház" not in szoveg                 # cím
    assert "kWh" in szoveg and "6694" in sima      # a mennyiség megmarad


def test_zip_slip_elutasitva(kliens):  # noqa: F811
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("ceg/00_cegadatok.json", "{}")
        z.writestr("../../gonosz.json", "{}")
    r = kliens.post("/api/ceg", files=[("files", ("ceg.zip", buf.getvalue(), "application/zip"))])
    assert r.status_code == 400 and "útvonal" in r.json()["hiba"]


def test_zip_szimlink_elutasitva(kliens):  # noqa: F811
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        i = zipfile.ZipInfo("ceg/link.pdf")
        i.external_attr = (0o120777 << 16)
        z.writestr(i, "/etc/passwd")
    r = kliens.post("/api/ceg", files=[("files", ("ceg.zip", buf.getvalue(), "application/zip"))])
    assert r.status_code == 400


def test_utvonalak():
    from app.munkamenet import HibasKeres, biztonsagos_ut, tartalom_ellenoriz

    for rossz in ("../a.pdf", "/etc/passwd", "a/../../b.pdf", "C:\\x.pdf", "a\\..\\..\\b.pdf"):
        with pytest.raises(HibasKeres):
            biztonsagos_ut(rossz)
    assert biztonsagos_ut(".DS_Store") is None
    assert biztonsagos_ut("szamlak/a.pdf") == PurePosixPath("szamlak/a.pdf")
    assert not tartalom_ellenoriz(PurePosixPath("a.pdf"), b"MZ\x90\x00 nem pdf")
    assert not tartalom_ellenoriz(PurePosixPath("a.exe"), b"MZ")
    assert tartalom_ellenoriz(PurePosixPath("a.pdf"), b"%PDF-1.7 ...")


def test_munkamenet_azonosito(kliens):  # noqa: F811
    from app.munkamenet import HibasKeres, ervenyes_sid, mappa

    for rossz in ("../../etc", "nincs", "A" * 32, "0" * 31, "0" * 32 + "\n", None):
        assert not ervenyes_sid(rossz)
        with pytest.raises(HibasKeres):
            mappa(rossz)
    assert kliens.get("/api/eredmeny?sid=..%2F..%2Fetc").status_code == 400


def test_titkositas_oda_vissza(tmp_path):
    from esg.titkositas import FEJ, titkos_ir, titkos_olvas, titkosit, visszafejt

    adat = "Kovászos Kenyér Kft. – 6 694 kWh".encode()
    t = titkosit(adat, b"x")
    assert t.startswith(FEJ) and adat not in t
    assert visszafejt(t, b"x") == adat
    with pytest.raises(Exception):
        visszafejt(t, b"masik-kontextus")
    p = tmp_path / "f.bin"
    titkos_ir(p, adat)
    assert adat not in p.read_bytes() and titkos_olvas(p) == adat
    assert (p.stat().st_mode & 0o777) == 0o600


def test_feltoltes_titkositva_es_torles(kliens):  # noqa: F811
    from app import munkamenet

    sid = kliens.post("/api/ceg", data={"mintaceg": CEGEK["01"]}).json()["sid"]
    assert len(sid) == 32
    d = munkamenet.mappa(sid)
    assert (d.stat().st_mode & 0o777) == 0o700
    j = next(d.rglob("00_cegadatok.json")).read_bytes()
    assert j.startswith(b"ESGENC1") and b"cegnev" not in j
    assert kliens.post("/api/torles", json={"sid": sid}).json()["torolve"] is True
    assert not d.exists()


def test_biztonsagi_fejlecek(kliens):  # noqa: F811
    r = kliens.get("/")
    h = r.headers
    assert "default-src 'self'" in h["content-security-policy"]
    assert h["x-content-type-options"] == "nosniff"
    assert h["referrer-policy"] == "no-referrer"
    assert h["x-frame-options"] == "DENY"
    assert "camera=()" in h["permissions-policy"]
    assert kliens.get("/api/meta").headers["cache-control"] == "no-store"


def test_nincs_kulso_url(kliens):  # noqa: F811
    html = kliens.get("/").text
    assert not re.search(r"(src|href)=[\"']?(https?:)?//", html)
    for f in (ROOT / "app" / "static").iterdir():
        if f.suffix in (".js", ".css"):
            assert not re.search(r"https?://", f.read_text(encoding="utf-8")), f.name


def test_ai_alapbol_ki(monkeypatch):
    from esg import llm
    from esg.engine import run

    monkeypatch.setenv("LLM_BASE_URL", "https://pelda.invalid/v1")
    monkeypatch.setenv("LLM_MODEL", "x")
    monkeypatch.delenv("ESG_AI_ENGEDELY", raising=False)
    assert not llm.enabled()
    hivas = []
    monkeypatch.setattr(llm, "_chat", lambda *a, **k: hivas.append(1) or "")
    r = run(CSOMAG / "mintacegek" / CEGEK["01"], {})
    assert r["ai"]["szolgaltato"] == "nincs" and not hivas
