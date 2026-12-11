# Motor ↔ felület szerződés

`esg/engine.py`:

```python
run(company_dir: str, answers: dict | None = None, use_llm: bool | None = None, ai: llm.AIKornyezet | None = None) -> dict
```

- `company_dir`: egy cég mappája (benne `00_cegadatok.json`, `szamlak/…`, `hr/…`, `flotta/…`, `hulladek/…`, `egyeb/…`). A `tulajdonosi_valaszok.md`-t a motor SOHA nem olvassa.
- `answers`: `{kerdes_id: ertek}` – a hiánypótló kérdésekre adott válaszok (bool / szám / szöveg).
- `use_llm`: a felhasználó kifejezett hozzájárulása az AI-kiolvasáshoz. **Alapból NEM** (`None` → csak ha `ESG_AI_ENGEDELY=1`). A `tests/compare.py` `use_llm=True`-val fut (a 03 szkennelt kivonata gyorsítótárból).
- `ai`: opcionális `esg.llm.AIKornyezet(cache_dir=..., naplo=[])` – munkamenetenkénti titkosított gyorsítótár; a futás után `ai.naplo` tartalmazza az adatkezelési napló bejegyzéseit.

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
  "ai": {"hasznalt": false, "szolgaltato": "nincs" | "helyi" | "kulso", "modell": "...", "host": "...", "leiras": "...", "naplo": [NAPLÓ-BEJEGYZÉS, ...]}
}
```

NAPLÓ-BEJEGYZÉS (tartalmat soha nem tartalmaz):

```json
{"ido": "2026-12-11T19:30:00", "host": "api.example.eu", "modell": "...", "helyi": false,
 "dokumentum": "szamlak/uzemanyag/..._SZKENNELT_1.oldal.jpg",
 "mi": "1 maszkolt oldalkép" | "semmi (gyorsítótárból)" | "hozzájárulás megadva" | "hozzájárulás visszavonva",
 "bajt": 123456, "sha256": ["16 hex jegy", ...], "kuldve": true, "megjegyzes": ""}
```

CLI: `python -m esg.cli <ceg_mappa> [--answers valaszok.json] [--out kimenet.json] [--ai]` – `--ai` nélkül nincs külső hívás.

## Webes API – adatvédelmi mezők és végpontok

- `GET /api/meta` → a korábbiak mellett: `ai: {hasznalt, szolgaltato: "nincs"|"helyi"|"kulso", modell, host}` (a BEÁLLÍTOTT szolgáltató, nem az engedélyt jelzi), `megorzes_ora: float`.
- `POST /api/ceg` → `{sid, fajlok, ceg_mappa}`; `sid` 32 hex jegy (128 bit). Útvonal-bejárás, abszolút út, szimlink a ZIP-ben, túl sok/túl nagy fájl → **400** `{"hiba": "..."}`. Nem engedett kiterjesztésű vagy a kiterjesztésnek nem megfelelő tartalmú fájlt csendben kihagy.
- Minden eredmény-válasz (`/api/feldolgozas`, `/api/valaszok`, `/api/felulbiralas`, `/api/eredmeny`) új mezői:
  `ai_hozzajarulas: null | {ido, host, modell, szolgaltato, mi}`, `adatkezelesi_naplo: [NAPLÓ-BEJEGYZÉS, ...]`.
- `POST /api/ai-hozzajarulas` body `{sid, engedely: bool}` → `{ai_hozzajarulas, adatkezelesi_naplo}`; nincs beállított szolgáltató és `engedely: true` → 400. A következő `/api/feldolgozas` már ennek megfelelően fut.
- `GET /api/naplo?sid=` → `{ai_hozzajarulas, adatkezelesi_naplo}`.
- `POST /api/torles` body `{sid}` → `{torolve: true}` – fájlok, állapot, AI-gyorsítótár, napló végleges törlése.
- Ismeretlen / formailag hibás `sid` → 400. `ESG_JELSZO` esetén minden kéréshez HTTP Basic jelszó kell (401).
- Minden válaszon biztonsági fejlécek (CSP `default-src 'self'`, külső forrás nem engedett – a frontend NEM tölthet be CDN-t); `/` és `/api/*`: `Cache-Control: no-store`.
