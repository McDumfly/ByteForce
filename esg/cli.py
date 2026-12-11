"""Parancssor: python -m esg.cli <ceg_mappa> [--answers valaszok.json] [--out kimenet.json] [--csv kimenet.csv] [--reszletes] [--ai]"""
from __future__ import annotations

import argparse
import json
import sys

from .engine import MEZOK, run


def to_csv(kimenet: dict) -> str:
    types = {m["id"]: m["tipus"] for m in MEZOK["mezok"]}
    lines = [f"#formatum;{kimenet['formatum']}", f"#ceg;{kimenet['ceg']}", "mezo;ertek"]
    for k, v in kimenet["ertekek"].items():
        if types.get(k) == "logikai":
            s = "igen" if v else "nem"
        else:
            s = repr(float(v)) if types.get(k) == "szam" else str(int(v))
            s = s.replace(".", ",")
        lines.append(f"{k};{s}")
    lines.append("#anomaliak;" + ",".join(kimenet["anomaliak"]))
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description="KKV ESG-jelentés: dokumentumok → MKIK-ESG-2026 kimenet")
    ap.add_argument("mappa")
    ap.add_argument("--answers", help="hiánypótló válaszok JSON-ban {kerdes_id: ertek}")
    ap.add_argument("--out", help="kimeneti JSON (alapból stdout)")
    ap.add_argument("--csv", help="kimeneti CSV")
    ap.add_argument("--reszletes", action="store_true", help="a teljes eredmény (források, kérdések) kiírása")
    ap.add_argument("--kerdez", action="store_true", help="a hiánypótló kérdéseket itt, a terminálban teszi fel (a válaszok a --answers fájlba mentődnek, ha megadta)")
    ap.add_argument("--ai", action="store_true", help="AI-kiolvasás engedélyezése a szkennelt dokumentumokhoz (kifejezett hozzájárulás; a kitakart oldalképek a beállított szolgáltatóhoz kerülnek)")
    a = ap.parse_args(argv)
    import os
    from . import llm
    answers = json.load(open(a.answers, encoding="utf-8")) if a.answers and os.path.exists(a.answers) else {}
    if a.ai and llm.konfiguralt():
        hol = "HELYI modell" if llm.helyi() else "KÜLSŐ szolgáltató"
        print(f"FIGYELEM: AI-kiolvasás engedélyezve ({hol}: {llm.host()}, modell: {os.environ.get('LLM_MODEL')}). "
              "Csak a helyben ki nem olvasható szkennelt oldalak képe kerül át, a személyes/cégazonosító adatok kitakarásával. "
              "Excel-, HR- és szöveges adat nem kerül át.", file=sys.stderr)
    elif a.ai:
        print("Az --ai meg van adva, de nincs beállított AI-szolgáltató (LLM_BASE_URL, LLM_MODEL) – csak helyi OCR.", file=sys.stderr)
    ai = llm.AIKornyezet()
    res = run(a.mappa, answers, use_llm=a.ai, ai=ai)
    if a.kerdez:
        for q in res["kerdesek"]:
            if q.get("valasz") is not None:
                continue
            hint = " (igen/nem)" if q["tipus"] == "igen_nem" else f" ({q.get('mertekegyseg') or 'szám'})"
            while True:
                v = input(f"{q['kerdes']}{hint}: ").strip().lower()
                if q["tipus"] == "igen_nem" and v in ("igen", "i", "nem", "n"):
                    answers[q["id"]] = v.startswith("i")
                    break
                if q["tipus"] != "igen_nem":
                    try:
                        answers[q["id"]] = float(v.replace(" ", "").replace(",", ".")) if q["tipus"] == "szam" else int(v.replace(" ", ""))
                        break
                    except ValueError:
                        pass
                print("  Kérem, igen/nem vagy számot adjon meg.")
        if a.answers:
            json.dump(answers, open(a.answers, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        res = run(a.mappa, answers, use_llm=a.ai, ai=ai)
    out = res if a.reszletes else res["kimenet"]
    s = json.dumps(out, ensure_ascii=False, indent=2)
    if a.out:
        open(a.out, "w", encoding="utf-8").write(s)
    else:
        print(s)
    if a.csv:
        open(a.csv, "w", encoding="utf-8").write(to_csv(res["kimenet"]))
    open_q = [q for q in res["kerdesek"] if q.get("valasz") is None]
    if open_q:
        print(f"\n{len(open_q)} megválaszolatlan kérdés:", file=sys.stderr)
        for q in open_q:
            print(f"  {q['id']}: {q['kerdes']}", file=sys.stderr)
    kuldott = [n for n in ai.naplo if n["kuldve"]]
    if kuldott:
        print(f"Adatkezelési napló: {len(kuldott)} külső hívás (" + ", ".join(sorted({n['dokumentum'] for n in kuldott})) + ")", file=sys.stderr)
    if res["anomaliak"]:
        print("Anomáliák: " + ", ".join(x["kod"] for x in res["anomaliak"]), file=sys.stderr)


if __name__ == "__main__":
    main()
