"""Összevetés a fejlesztési referenciával (ugyanazzal a szabállyal, mint az ellenorzo.py)."""
import json, sys
from pathlib import Path
from esg.engine import run, MEZOK
C = Path("data/MKIK_ESG_versenyzoi_csomag")
CEGEK = {"01": "01_Kovaszos_Kenyer_Kft", "02": "02_Precizfem_Kft", "03": "03_Tiszaut_Trans_Kft"}
def ok(m, v, r):
    if m["tipus"] == "szam":
        return abs(v - r) <= 0.5 * 10 ** (-m["tizedes"]) + 1e-12
    return v == r
def check(cid):
    res = run(C / "mintacegek" / CEGEK[cid], json.load(open(f"tests/valaszok/{cid}.json")), use_llm=True)  # a 03 szkennelt kivonatához AI kell (gyorsítótárból)
    ref = json.load(open(C / "fejlesztesi_referencia" / f"{CEGEK[cid]}_referencia.json"))
    got = res["kimenet"]["ertekek"]; w = tot = 0; bad = []
    for m in MEZOK["mezok"]:
        tot += m["suly"]
        if ok(m, got[m["id"]], ref["ertekek"][m["id"]]): w += m["suly"]
        else: bad.append(f"{m['id']}: {got[m['id']]} ≠ {ref['ertekek'][m['id']]}")
    an_got, an_ref = set(res["kimenet"]["anomaliak"]), set(ref["anomaliak"])
    return 30 * w / tot, bad, sorted(an_got - an_ref), sorted(an_ref - an_got), res
if __name__ == "__main__":
    for cid in (sys.argv[1:] or CEGEK):
        p, bad, extra, miss, res = check(cid)
        print(f"== {cid}: {p:.2f}/30  hibás: {len(bad)}  anomália +{extra} -{miss}")
        for b in bad: print("   ", b)
