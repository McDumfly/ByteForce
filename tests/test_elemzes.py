"""Vezetői elemzés (app/elemzes.py): havi trend, intenzitás, flotta – a mintacégeken."""
from pathlib import Path

import pytest

from app import elemzes
from esg.engine import run

MINTA = Path(__file__).resolve().parents[1] / "data" / "MKIK_ESG_versenyzoi_csomag" / "mintacegek"


@pytest.fixture(scope="module")
def eredmenyek():
    return {d.name[:2]: run(str(d), {}, use_llm=False) for d in sorted(MINTA.iterdir()) if d.is_dir()}


def test_havi_sorozat_osszege_egyezik_a_mezovel(eredmenyek):
    for e in eredmenyek.values():
        havi = e["elemzes"]["havi"]
        e01 = next(m["ertek"] for m in e["mezok"] if m["id"] == "E01")
        assert sum(x["ertek"] for x in havi["villamos_kwh"]) / 1000 == pytest.approx(e01, rel=1e-3)
        assert len(havi["villamos_kwh"]) == 12


def test_potolt_honap_jelolve(eredmenyek):
    # a Kovászos Kenyér májusi villanyszámlája hiányzik, a mérőállásból pótolt
    maj = eredmenyek["01"]["elemzes"]["havi"]["villamos_kwh"][4]
    assert maj["potolt"] and maj["ertek"] > 0


def test_gaz_futes_es_technologia(eredmenyek):
    cimek = {k: [p["cim"] for p in elemzes.keszit(e)["havi"]["pontok"]] for k, e in eredmenyek.items()}
    assert any("technológia" in c for c in cimek["01"])  # pékség: a sütők viszik a gázt
    assert any("fűtés" in c for c in cimek["02"])


def test_intenzitas(eredmenyek):
    v = elemzes.keszit(eredmenyek["01"])
    nevek = {m["nev"]: m for m in v["intenzitas"]}
    assert "Kibocsátás árbevételre" in nevek
    g04 = next(m["ertek"] for m in eredmenyek["01"]["mezok"] if m["id"] == "G04")
    assert nevek["Kibocsátás árbevételre"]["ertek"] == pytest.approx(g04, rel=1e-3)


def test_flotta(eredmenyek):
    f = elemzes.keszit(eredmenyek["03"])["flotta"]
    assert "MNT-399" in f["kivul"]  # kártyás tankolás flottalistán kívüli rendszámra
    assert len(f["jarmuvek"]) == 15
    prio = [j["prioritas"] for j in f["jarmuvek"]]
    assert prio == sorted(prio, reverse=True)
    f2 = elemzes.keszit(eredmenyek["02"])["flotta"]
    assert any(p["cim"] == "Gázos targonca" for p in f2["pontok"])


def test_ures_eredmeny():
    assert elemzes.keszit({}) is None
