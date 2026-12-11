# Motor ↔ felület szerződés

`esg/engine.py`:

```python
run(company_dir: str, answers: dict | None = None, use_llm: bool | None = None) -> dict
```

- `company_dir`: egy cég mappája (benne `00_cegadatok.json`, `szamlak/…`, `hr/…`, `flotta/…`, `hulladek/…`, `egyeb/…`). A `tulajdonosi_valaszok.md`-t a motor SOHA nem olvassa.
- `answers`: `{kerdes_id: ertek}` – a hiánypótló kérdésekre adott válaszok (bool / szám / szöveg).

Visszatérés:

```json
{
  "ceg": {"azonosito": "01", "cegnev": "...", "arbevetel_mft": 312.4, "adatok": {...00_cegadatok.json...}},
  "mezok": [
    {"id": "E01", "megnevezes": "...", "mertekegyseg": "MWh", "tipus": "szam", "tizedes": 3, "hivatkozas": "VSME B3",
     "ertek": 78.512,            // kerekítetlen, None ha még nincs (kérdés vár rá)
     "keplet": "Σ villamos számlák kWh (2025-re arányosítva) / 1000",
     "forrasok": [{"dokumentum": "szamlak/villamos_energia/2025-01_villamos_energia_szamla.pdf", "reszlet": "Elszámolt fogyasztás 6 120 kWh", "ertek": 6120, "egyseg": "kWh"}],
     "allapot": "ok" | "kerdes" | "figyelmeztetes",
     "megjegyzes": "..." }
  ],
  "anomaliak": [{"kod": "HELYESBITO_SZAMLA", "leiras": "egyszerű magyar mondat", "dokumentum": "..."}],
  "kerdesek": [{"id": "P01", "mezok": ["P01"], "kerdes": "Van írásos környezetvédelmi szabályzatuk?", "tipus": "igen_nem" | "szam" | "egesz", "mertekegyseg": "m²", "valasz": null}],
  "dokumentumok": [{"dokumentum": "...", "tipus": "villamos_energia", "feldolgozas": "pdf_szoveg" | "ocr" | "llm" | "excel", "szkennelt": false}],
  "kimenet": {"formatum": "MKIK-ESG-2026", "ceg": "01", "ertekek": {...54 mező, számok számként...}, "anomaliak": ["KOD", ...], "forrasok": {"E01": "..."}},
  "ai": {"hasznalt": false, "szolgaltato": "nincs" | "helyi" | "kulso", "modell": "..."}
}
```

CLI: `python -m esg.cli <ceg_mappa> [--answers valaszok.json] [--out kimenet.json]`
