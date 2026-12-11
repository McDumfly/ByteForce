"""Ágazati besorolás a TEÁOR-kódból (app/agazat.py)."""
from app import agazat


def _e(teaor, **ertekek):
    return {"ceg": {"adatok": {"fo_tevekenyseg_teaor08": teaor}},
            "mezok": [{"id": k, "ertek": v, "megnevezes": k, "mertekegyseg": ""} for k, v in ertekek.items()]}


def test_teaor_kinyeres():
    assert agazat.teaor_kinyer("1071 – Kenyér; friss pékáru gyártása") == {
        "kod": "1071", "agazat": 10, "megnevezes": "Kenyér; friss pékáru gyártása"}
    assert agazat.teaor_kinyer("49.41 Közúti áruszállítás")["kod"] == "4941"
    assert agazat.teaor_kinyer("") is None


def test_besorolas_profilok():
    assert agazat.besorol(_e("1071 – Kenyér"))["profil"] == "elelmiszer"
    assert agazat.besorol(_e("2562 – Fémmegmunkálás"))["profil"] == "gyartas"
    g = agazat.besorol(_e("4941 – Közúti áruszállítás"))
    assert (g["ag"], g["profil"]) == ("H", "szallitas")
    assert agazat.besorol(_e("6201 – Számítógépes programozás"))["profil"] == "szolgaltatas"
    assert agazat.besorol(_e("3511 – Villamosenergia-termelés"))["profil"] == "altalanos"
    assert agazat.besorol({"ceg": {"adatok": {}}, "mezok": []}) is None


def test_ecovadis_minosites_az_auto_es_vegyipari_beszallitoknal():
    for teaor in ("2016 – Műanyag-alapanyag gyártása", "2932 – Közúti jármű alkatrészeinek gyártása", "4941 – Közúti áruszállítás"):
        g = agazat.besorol(_e(teaor))
        assert [m["nev"] for m in g["minositesek"]] == ["EcoVadis-minősítés"], teaor
    assert agazat.besorol(_e("2016 – Műanyag-alapanyag gyártása"))["profil"] == "gyartas"
    assert agazat.besorol(_e("1071 – Kenyér"))["minositesek"] == []


def test_vevoi_kerdesek_es_teendok_a_cég_adataibol():
    g = agazat.besorol(_e("1071 – Kenyér", E03=400.0, E01=0, H01=10.0, P01=False, P06=True, G03=120.0))
    kesz = {k["mezo"]: k["kesz"] for k in g["vevoi_kerdesek"]}
    assert kesz["P01"] is False and kesz["P06"] is True and kesz["G03"] is True
    cimek = [t["cim"] for t in g["teendok"]]
    assert "Hővisszanyerés a kemencéknél" in cimek          # van gázfogyasztás
    assert "Hűtőkapacitás átvizsgálása" not in cimek          # nincs áramfogyasztás
    assert "Környezetvédelmi szabályzat" in cimek             # hiányzik a szabályzat
