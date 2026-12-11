# ESG-asszisztens KKV-knak

Magyar nyelvű webes eszköz, amely egy kis- vagy középvállalkozás saját dokumentumaiból
(PDF- és szkennelt számlák, Excel-táblák) **félautomatikusan** elkészíti

- a **VSME alapmodul** szerinti fenntarthatósági jelentést (PDF),
- a kitöltött **beszállítói ESG-kérdőívet** (PDF és Excel),
- a gépi **MKIK-ESG-2026** kimenetet (JSON és CSV).

**Minden szám visszakövethető:** a felületen és a jelentésben minden érték mellett ott a számítás
módja és a forrásdokumentum pontos részlete (pl. „Elszámolt fogyasztás 6 694 kWh” a
`2025-01_villamos_energia_szamla.pdf`-ből).

> ⚠ Az eszköz mesterséges intelligenciát használ, az eredmény **nem szakértői tanácsadás**.
> Közzététel vagy továbbküldés előtt a cég felelőse ellenőrizze.

MKIK AI hackaton 2026 – minden mintaadat fiktív.

## Indítás egy paranccsal

```bash
docker compose up --build
```

Ezután nyissa meg: **http://localhost:8000**

A „Mintacég betöltése” gombbal egy kattintással kipróbálható a három mintacég bármelyike.

## Használat – 4 lépés

1. **Dokumentumok feltöltése** – húzza rá a cég mappáját (vagy egy ZIP-et, vagy fájlokat) a feltöltő
   mezőre, vagy válasszon mintacéget. A mappaszerkezet megmarad (`szamlak/…`, `hr/…`, `flotta/…`).
2. **Kérdések** – amit a dokumentumokból nem lehet kiolvasni (pl. van-e írásos környezetvédelmi
   szabályzat), azt egyszerű igen/nem vagy szám kérdésekkel kérdezzük meg.
3. **Ellenőrzés** – témánként (Energia, Kibocsátás, Víz, Hulladék, Munkavállalók, …) minden érték,
   mértékegység és állapot. A **„Honnan jön?”** gomb megmutatja a képletet és a forrásdokumentumok
   listáját a pontos szövegrészlettel. A gyanús tételek (hiányzó vagy helyesbítő számla, szokatlan
   mértékegység, kiugró érték, szkennelt dokumentum …) sárga kártyán, közérthető mondatban jelennek meg.
   Bármely érték kézzel javítható – kötelező indoklással; a forrásnál „kézzel módosítva” jelölés látszik.
4. **Letöltés** – PDF-jelentés, kérdőív (PDF/XLSX), gépi formátum (JSON/CSV).

## Adatvédelem és AI

- **Alapbeállításban nincs AI-hívás: minden adat a gépen marad.** A szöveges PDF-eket a
  `pdfplumber`, a szkennelt képeket a helyben futó `tesseract` (magyar nyelvi csomag) olvassa.
- A feltöltött fájlok a `./munka/<munkamenet>/` mappába kerülnek; adatbázis, felhő nincs.
- Opcionálisan bekapcsolható egy OpenAI-kompatibilis modell a nehezen olvasható szkennelt
  dokumentumokhoz (`.env`, lásd `.env.example`):

  | Változó | Jelentés |
  |---|---|
  | `LLM_BASE_URL` | pl. `http://ollama:11434/v1` (helyi Ollama) vagy EU-s szolgáltató végpontja |
  | `LLM_MODEL` | a modell neve |
  | `LLM_API_KEY` | API-kulcs (külső szolgáltatónál) |
  | `KERDOIV_SABLON` | saját beszállítói kérdőív JSON-sablon (alapból a versenyváltozat). A kérdések a `mezok.json` „kérdőív Kxx” hivatkozásai alapján kapnak értéket; egy kérdéshez `"mezo": "E08"` kulccsal közvetlenül is megadható a mező |

- A felület jobb felső sarkában **mindig látszik, hová mehetnek az adatok**:
  - zöld: *AI kikapcsolva – minden a gépen marad*
  - kék: *Helyi modell* (pl. Ollama a `docker-compose.yml`-ben – megjegyzésben előkészítve)
  - piros: *Külső AI-szolgáltató: <név> – a szkennelt dokumentum képe elhagyja a gépet*
- A `tulajdonosi_valaszok.md` fájlt az eszköz soha nem olvassa (mintacég betöltésekor át sem másolja);
  ezeket az információkat a 2. lépés kérdései kérik be.

## Futtatás Docker nélkül

Python 3.12+ és (szkennelt dokumentumokhoz) `tesseract` + magyar nyelvi csomag szükséges.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
make run            # http://localhost:8000
```

## Parancssor (pl. a rejtett cég kimenetéhez)

```bash
python -m esg.cli <ceg_mappa> --answers valaszok.json --out kimenet.json
```

A `valaszok.json` a hiánypótló kérdésekre adott válaszok (`{"P01": false, "T03": false, "C01": 0, …}`).
Formátum-ellenőrzés:
`python3 data/MKIK_ESG_versenyzoi_csomag/kimeneti_formatum/ellenorzo.py kimenet.json`

Egy paranccsal, a kérdéseket a terminálban feltéve (a rejtett cég beadásához):

```bash
./rejtett_ceg.sh <a cég kicsomagolt mappája>   # → kimenet_04.json, kimenet_04.csv, reszletes_04.json
```

## Eredmény a mintacégeken

| Cég | Automatikus pont | Anomáliák |
|---|---|---|
| 01 Kovászos Kenyér Kft. | 30,0 / 30 (54/54) | 2/2 |
| 02 Precízfém Kft. | 30,0 / 30 (54/54) | 4/4 |
| 03 Tiszaút Trans Kft. | 30,0 / 30 (54/54) | 4/4 |

`make check` újra lefuttatja (a verseny saját `ellenorzo.py`-jával). A 03-as cég szkennelt üzemanyag-kivonatához
AI-modell kell (a helyi OCR-rel 22,5/30); minden AI-val kiolvasott sort a kód ellenőriz (mennyiség × egységár = összeg),
és a tranzakciók számát összeveti a kivonaton jelzettel – ha eltér, újra kiolvastatja, végül figyelmeztet.

**Elv: az AI csak olvas, a kód számol.** Minden számítás a `modszertan.md` és a kiadott emissziós tényezők szerint,
determinisztikus Python-kóddal (`esg/engine.py`); a nyelvi modell soha nem számol, és csak a szkennelt képekhez kell.

## Felépítés

```
esg/                  számítási motor (a modszertan.md szerint) – dokumentumolvasás, számítás, anomáliák
  engine.py           run(ceg_mappa, valaszok) → eredmény (CONTRACT.md)
  cli.py              parancssori felület
app/                  webes felület (FastAPI + Jinja2 + vanilla JS, Tailwind)
  main.py             végpontok: /api/ceg, /api/feldolgozas, /api/valaszok, /api/felulbiralas, /api/export/…
  motor.py            híd a motor felé (ha a motor nem érhető el: jól jelölt DEMÓ-eredmény)
  munkamenet.py       feltöltés (mappa, ZIP – zip-slip védelemmel), kézi felülbírálások
  kimenet.py          MKIK-ESG-2026 JSON/CSV, kérdőív-megfeleltetés (mezok.json „kérdőív Kxx” hivatkozásai)
  dokumentumok.py     VSME-jelentés és kérdőív PDF-ben (fpdf2 + beágyazott DejaVu betű), XLSX (openpyxl)
  templates/, static/ egyoldalas felület
tests/                pytest – felület, exportok (a verseny ellenorzo.py-jával validálva)
```

A motor és a felület közötti szerződés: [`CONTRACT.md`](CONTRACT.md). A számítás kizárólag a motorban
történik; a felület csak megjeleníti, a kézi módosításokat külön rétegként rárakja, és exportál.

| Végpont | Mit csinál |
|---|---|
| `GET /` | a felület |
| `POST /api/ceg` | feltöltés (`files` + `paths`, ZIP is) vagy `mintaceg` → `sid` |
| `POST /api/feldolgozas` | `{sid}` → motor futtatása, teljes eredmény |
| `POST /api/valaszok` | `{sid, valaszok}` → válaszok mentése, újraszámolás |
| `POST /api/felulbiralas` | `{sid, mezo, ertek, megjegyzes}` (indoklás kötelező) / `{sid, mezo, torles: true}` |
| `GET /api/export/json`, `/csv` | MKIK-ESG-2026 (mind az 54 mező, típushelyesen) |
| `GET /api/export/pdf` | VSME alapmodul jelentés (B1–B11) forrásokkal, anomáliákkal, nyilatkozattal |
| `GET /api/export/kerdoiv?formatum=pdf\|xlsx` | kitöltött beszállítói kérdőív |

## Tesztek

```bash
make test     # pytest: oldal, feltöltés (mappa/ZIP), 54 mező, JSON/CSV validálás az ellenorzo.py-jal, PDF/XLSX
make check    # a három mintacég összevetése a fejlesztési referenciával
```

## Licenc

MIT – lásd [LICENSE](LICENSE). A beágyazott DejaVu betűtípusok licence: `app/fonts/LICENSE-DejaVu.txt`.
