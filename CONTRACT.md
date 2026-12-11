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

## Kézi felülbírálás a motorban (újraszámolással)

`answers["_felulbiralas"] = {mezo_id: {"ertek": <szám|bool>, "indok": "szöveg", "ido": "2026-12-11T10:00"}}`

- Az **alapmezők** felülírása a származtatott mezők számítása ELŐTT történik (`derive(V, Q)`), így
  `E08–E11, G01–G04, H03, H07, M04, M10, S04` a javított értékekből számolódik újra
  (`esg.engine.SZARMAZTATOTT`). Energia-mezőnél a mögöttes mennyiség (kWh / liter / kg) is igazodik.
- Származtatott mező is felülírható – ekkor a képlet helyett a kézi érték marad (`szarmaztatott_kezi: true`).
- Felülírt mező a `mezok[]`-ben: `"kezi": true, "allapot": "kezi", "eredeti_ertek": <motor értéke>,
  "szarmaztatott_kezi": bool, "megjegyzes": "Kézzel módosítva: <indok>"`, és a `forrasok` végén
  `{"dokumentum": "kézzel módosítva", "reszlet": "kézzel módosítva – <indok> (eredeti érték: …; <idő>)"}`.
- Ha egy származtatott mező emiatt változott: forrás `{"dokumentum": "újraszámolva", "reszlet": "A kézi módosítás után újraszámolva (<képlet>); korábbi érték: …"}`.
- NAV Online Számla XML a cégmappában (`nav/*.xml` vagy `invoiceData`-t tartalmazó XML) → további energiaforrás,
  forrás: `"dokumentum": "NAV Online Számla: <számlaszám>, <sor>. sor"`. PDF-számlával azonos számlaszám kimarad.

# Webes API (felület ↔ szerver)

Minden válasz, amely „**eredmény**”-t ad vissza, a `run()` kimenete, kiegészítve:

```json
{
  "sid": "32 hex",
  "kerdoiv": [{"id","terulet","kerdes","tipus","mertekegyseg","valasz","mezok":[],"forras","kezi"}],
  "ai_beallitas": {...},
  "jovahagyas": null | {"nev": "Kovács Anna", "ido": "2026-12-11T10:00", "kezi_modositasok": 1},
  "javaslatok": [{"id","cim","magyarazat","becsult_megtakaritas_tco2e": 1.41,"becsult_megtakaritas_szoveg": "≈ 1,41 tCO2e/év",
                  "keplet","feltetelezesek": ["..."],"tamogatas": "általános kategória","forras_mezok": ["E05"]}],
  "tamogatas_figyelmeztetes": "… ellenőrizze az aktuális pályázati kiírást …",
  "elozo_ev": null | {"ev": 2024, "megjegyzes": "FIKTÍV előző év – demó …", "ceg": "01",
                      "sorok": [{"id","megnevezes","mertekegyseg","ertek","elozo","valtozas_szazalek": -7.4 | null,
                                 "irany": "↑"|"↓"|"→","jo_irany": true|false|null}]},
  "celok": [{"mezo": "G03","valtozas_szazalek": -10,"bazis_ev": 2025,"cel_ev": 2027,"bazis_ertek","cel_ertek",
             "eves_valtozas_szazalek","jelenlegi","szoveg": "Scope 1 + 2 összesen csökkentése 10%-kal 2027-ig: …"}],
  "kerdoiv_sablon_nev": "csak ha saját sablon van feltöltve"
}
```

| Végpont | Kérés | Válasz |
|---|---|---|
| `POST /api/ceg` | multipart: `files[]`, `paths[]` vagy `mintaceg` | `{"sid","fajlok":[],"ceg_mappa"}` |
| `POST /api/feldolgozas`, `POST /api/valaszok` | JSON `{"sid","valaszok":{id: érték}}` | eredmény (a válasz visszavonja a jóváhagyást) |
| `POST /api/felulbiralas` | JSON `{"sid","mezo","ertek","megjegyzes"}` (megjegyzés kötelező) vagy `{"sid","mezo","torles":true}` | eredmény – a motor **újrafut**, a származtatott mezők újraszámolódnak; a jóváhagyás törlődik |
| `GET /api/eredmeny?sid=` | – | eredmény |
| `POST /api/jovahagyas` | JSON `{"sid","nev"}` (név kötelező) vagy `{"sid","visszavon":true}` | eredmény (`jovahagyas` kitöltve / null) |
| `POST /api/elozo_ev` | multipart: `sid` + `file` (MKIK-ESG-2026 JSON vagy saját export) **vagy** `sid` + `demo=1` (a `data/demo_elozo_ev/` fiktív fájlja a cég azonosítója szerint) | eredmény (`elozo_ev` kitöltve); hibás fájl → 400 `{"hiba"}` |
| `POST /api/celok` | JSON `{"sid","celok":[{"mezo":"G03","valtozas_szazalek":-10,"bazis_ev":2025,"cel_ev":2027}]}` – a teljes listát küldje (üres lista = törlés), max. 10 | eredmény (`celok`) |
| `GET /api/ugyfelek` | – | `[{"sid","cegnev","datum","keszultseg": 0–100,"nyitott_kerdesek","anomaliak","jovahagyva": idő \| null}]` (csak a helyi `munka/` mappa) |
| `DELETE /api/ugyfelek/{sid}` | – | `{"ok": true}` – a munkamenet és a feltöltött fájlok törlése |
| `POST /api/nav` | multipart: `sid` + `file` (NAV Online Számla XML) | eredmény + `"nav_import": {"fajl","energia_tetelek"}`; nem NAV XML → 400 |
| `POST /api/kerdoiv_sablon` | multipart: `sid` + `file` (JSON `{"kerdesek":[{"id","kerdes","mezo"?,"mertekegyseg"?,"terulet"?,"tipus"?}]}`) **vagy** `sid` + `torles=1` | eredmény (`kerdoiv` az új sablonnal, `kerdoiv_sablon_nev`) |
| `GET /api/export/pdf?sid=` | – | VSME PDF: „Jóváhagyva: <idő> – <név>” vagy „NINCS JÓVÁHAGYVA – tervezet” (a láblécben is); B2-ben javaslatok; előző év + célok oldal |
| `GET /api/export/kerdoiv?sid=&formatum=pdf\|xlsx` | – | kérdőív (munkamenet saját sablonjával, ha van) |
| `GET /api/export/json`, `/api/export/csv` | `?sid=` | MKIK-ESG-2026 |
| `GET /api/export/vsme_xlsx?sid=` | – | XLSX: „Leírás” + B1–B11 munkalap (adatpont, MKIK mező, megnevezés, érték, egység, forrás) – egyszerűsített, nem hivatalos taxonómia |
| `GET /api/export/vsme_efrag?sid=` | – | Hivatalos EFRAG VS Digital Template 2.0.1 XLSX, helyben előkitöltve a megfeleltethető mezőkkel |
| `GET /api/export/xbrl?sid=` | – | xBRL-JSON (OIM-stílus): `documentInfo` + `facts{"f-E08": {"value","decimals","dimensions":{"concept":"vsme:…","entity":"scheme:<adószám>","period":"2025-01-01T00:00:00/2026-01-01T00:00:00","unit"}}}` |

Hiba esetén mindig: HTTP 400/500 + `{"hiba": "közérthető magyar mondat"}`.
