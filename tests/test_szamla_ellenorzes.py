"""Számla-szélesetek: duplikált számla, átfedő időszak, ellentmondó helyesbítők, mérőnkénti pótlás."""
import shutil
from datetime import date
from pathlib import Path

from esg import engine
from esg.engine import Ctx, _atfedesek, _duplikatumok_ki, _fill_missing, _helyesbitok, _merok_szerint
from esg.invoices import Tetel

MINTA = Path(__file__).resolve().parent.parent / "data" / "MKIK_ESG_versenyzoi_csomag" / "mintacegek" / "01_Kovaszos_Kenyer_Kft"


def t(doc, q, k, v, sz="", mero="", **kw):
    extra = {"mero": mero, **kw.pop("extra", {})}
    return Tetel(doc, "villamos_energia", q, "kWh", f"{q} kWh", k, v, sz, extra=extra, **kw)


def test_duplikalt_szamla_sorszam_szerint():
    ctx = Ctx()
    a = t("a.pdf", 100, date(2025, 1, 1), date(2025, 1, 31), "SZ-1")
    b = t("masolat/a.pdf", 100, date(2025, 1, 1), date(2025, 1, 31), "SZ-1")
    c = t("b.pdf", 90, date(2025, 2, 1), date(2025, 2, 28), "SZ-2")
    marad = _duplikatumok_ki([a, b, c], ctx, "E01")
    assert [x.doc for x in marad] == ["a.pdf", "b.pdf"]
    assert ctx.anom["DUPLIKALT_SZAMLA"] == ["masolat/a.pdf"]


def test_duplikalt_sorszam_nelkul_azonos_idoszak_es_mennyiseg():
    ctx = Ctx()
    a = t("a.pdf", 100, date(2025, 1, 1), date(2025, 1, 31))
    b = t("a_masolat.pdf", 100, date(2025, 1, 1), date(2025, 1, 31))
    assert len(_duplikatumok_ki([a, b], ctx, "E01")) == 1


def test_atfedo_idoszak_jelzes_ugyanazon_meron():
    ctx = Ctx()
    a = t("jan.pdf", 100, date(2025, 1, 1), date(2025, 1, 31), "1", mero="M1")
    b = t("q1.pdf", 300, date(2025, 1, 1), date(2025, 3, 31), "2", mero="M1")
    _atfedesek(_merok_szerint([a, b]), ctx, "E01")
    assert set(ctx.anom["ATFEDO_IDOSZAK"]) == {"jan.pdf", "q1.pdf"}
    assert "E01" in ctx.warn


def test_nincs_atfedes_kulon_merokon_es_hatarnapon():
    ctx = Ctx()
    a = t("m1.pdf", 100, date(2025, 1, 1), date(2025, 1, 31), "1", mero="M1")
    b = t("m2.pdf", 100, date(2025, 1, 1), date(2025, 1, 31), "2", mero="M2")
    c = t("m1_feb.pdf", 100, date(2025, 1, 31), date(2025, 2, 28), "3", mero="M1")
    _atfedesek(_merok_szerint([a, b, c]), ctx, "E01")
    assert "ATFEDO_IDOSZAK" not in ctx.anom


def test_ellentmondo_helyesbitok():
    ctx = Ctx()
    h1 = t("h1.pdf", 110, None, None, "H-1", helyesbitett="SZ-1", extra={"helyesbito": True})
    h2 = t("h2.pdf", 120, None, None, "H-2", helyesbitett="SZ-1", extra={"helyesbito": True})
    corr = _helyesbitok([h1, h2], ctx, "E01")
    assert corr["SZ-1"].doc == "h2.pdf"
    assert set(ctx.anom["HELYESBITO_ELLENTMONDAS"]) == {"h1.pdf", "h2.pdf"}
    assert "h1.pdf" in ctx.warn["E01"]


def test_azonos_helyesbitok_nem_ellentmondasok():
    ctx = Ctx()
    h1 = t("h1.pdf", 110, None, None, "H-1", helyesbitett="SZ-1", extra={"helyesbito": True})
    h2 = t("h2.pdf", 110, None, None, "H-2", helyesbitett="SZ-1", extra={"helyesbito": True})
    _helyesbitok([h1, h2], ctx, "E01")
    assert "HELYESBITO_ELLENTMONDAS" not in ctx.anom


def test_potlas_merokent_nem_keveri_a_meroket():
    ctx = Ctx()
    # M1: jan + márc, a február hiányzik; M2 mérőállásai teljesen máshol tartanak
    m1 = [t("m1_jan.pdf", 100, date(2025, 1, 1), date(2025, 1, 31), "1", mero="M1", nyito=1000, zaro=1100),
          t("m1_mar.pdf", 100, date(2025, 3, 1), date(2025, 3, 31), "2", mero="M1", nyito=1180, zaro=1280)]
    m2 = [t("m2_jan.pdf", 50, date(2025, 1, 1), date(2025, 1, 31), "3", mero="M2", nyito=90000, zaro=90050)]
    csop = _merok_szerint(m1 + m2)
    assert set(csop) == {"M1", "M2"}
    assert _fill_missing(csop["M1"], [2], ctx, "E01", "villamos_energia", "kWh", "M1") == 80


def test_mero_nelkul_jelzi_a_feltevest():
    ctx = Ctx()
    xs = [t("jan.pdf", 100, date(2025, 1, 1), date(2025, 1, 31), "1", nyito=1000, zaro=1100),
          t("mar.pdf", 100, date(2025, 3, 1), date(2025, 3, 31), "2", nyito=1180, zaro=1280)]
    assert _fill_missing(xs, [2], ctx, "E01", "villamos_energia", "kWh", "") == 80
    assert "MERO_AZONOSITO_NELKUL" in ctx.anom


def test_duplikalt_pdf_a_csomagban_nem_noveli_az_erteket(tmp_path):
    ceg = tmp_path / "01_Kovaszos_Kenyer_Kft"
    shutil.copytree(MINTA, ceg)
    eredeti = engine.run(str(MINTA), {}, use_llm=False)
    szamla = next(p for p in (ceg / "szamlak").rglob("*villamos*.pdf"))
    (ceg / "szamlak" / "masolat").mkdir()
    shutil.copy(szamla, ceg / "szamlak" / "masolat" / szamla.name)
    uj = engine.run(str(ceg), {}, use_llm=False)
    ert = lambda e: next(m["ertek"] for m in e["mezok"] if m["id"] == "E01")
    assert ert(uj) == ert(eredeti)
    assert any(a["kod"] == "DUPLIKALT_SZAMLA" for a in uj["anomaliak"])
    assert "DUPLIKALT_SZAMLA" not in uj["kimenet"]["anomaliak"]  # a gépi kimenetbe csak katalóguskód kerül
