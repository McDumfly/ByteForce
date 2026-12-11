# ESG Partner – fenntarthatósági jelentés KKV-knak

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
   Bármely érték kézzel javítható – kötelező indoklással; a forrásnál „kézzel módosítva – indok” jelölés látszik.
   A javítás után **minden számított érték újraszámolódik** (pl. földgáz javítása → összes energia, Scope 1,
   összes kibocsátás, kibocsátás-intenzitás); a számított mezők is felülírhatók, ezt külön jelöljük.
4. **Jóváhagyás és letöltés** – a „Jóváhagyom az értékeket” gombbal a felelős jóváhagyja a számokat
   (név és időpont a munkamenetben marad). A PDF-en „Jóváhagyva: <idő>” vagy „NINCS JÓVÁHAGYVA – tervezet”
   felirat áll; bármilyen későbbi módosítás visszavonja a jóváhagyást. Letölthető: PDF-jelentés,
   kérdőív (PDF/XLSX), gépi formátum (JSON/CSV), VSME-sablon (XLSX) és xBRL-JSON.

## Bónuszfunkciók

| Funkció | Hol? | Mit csinál |
|---|---|---|
| **Fejlesztési javaslatok és kapcsolódó támogatások** | 3. lépés alja, PDF B2 („Jövőbeli kezdeményezések”) | A legnagyobb kibocsátási forrásokból 3–6 konkrét javaslat (ökovezetés −5% üzemanyag, hőszivattyú, tetőnapelem a fogyasztásból méretezve, LED, szelektív gyűjtés, környezetvédelmi szabályzat, visszaélés-bejelentési rendszer 50 fő felett). A becsült megtakarítást kód számolja, a képlet és a feltételezések látszanak. A támogatások csak általános kategóriák – konkrét pályázatnevet, összeget, határidőt nem írunk; ellenőrizze az aktuális pályázati kiírást. (`esg/javaslatok.py`) |
| **Évről évre összehasonlítás, célok** | 3. lépés | Előző évi MKIK-ESG-2026 JSON (vagy saját korábbi export) feltöltése → táblázat: érték, előző év, változás %, nyíl (zöld/piros, ha jó/rossz irányba ment). Célok (pl. Scope 1+2 −10% 2027-ig) a munkamenetben, a PDF-ben is. Demó: `data/demo_elozo_ev/` (**FIKTÍV előző év – demó**), a „FIKTÍV előző év betöltése” gombbal. (`esg/elozo_ev.py`) |
| **Tanácsadói nézet** | fejléc, „Tanácsadói nézet” gomb | Az ezen a gépen feldolgozott összes cég: cégnév, dátum, készültség %, nyitott kérdések, észrevételek száma, jóváhagyva-e; megnyitás és törlés. Csak helyben (`munka/` mappa). |
| **EFRAG VSME digitális sablon / xBRL** | 4. lépés | XLSX: munkalap B1–B11-enként (adatpont-azonosító, megnevezés, érték, egység, forrás). xBRL-JSON (OIM-stílus): `documentInfo` + `facts`, `vsme:*` fogalmak, időszak 2025-01-01–2025-12-31, entitás = adószám. **Egyszerűsített, nem hivatalos taxonómia.** (`esg/vsme_export.py`) |
| **Hivatalos EFRAG Excel-sablon előkitöltése** | 4. lépés | Az app letölthetővé teszi az előkitöltött [EFRAG VS Digital Template 2.0.1](https://xbrl.efrag.org/downloads/vs/VS-Digital-Template-2.0.1.xlsx) fájlt. A megfeleltethető mezők helyben töltődnek ki a feldolgozott adatokból. A fennmaradó mezők Excelben ellenőrizhetők és egészíthetők ki. A csomagolt munkafüzet megőrzi az EFRAG MIT-licencét. |
| **Hivatalos EFRAG Inline XBRL** | 4. lépés | Az `EFRAG_CONVERTER` a [telepített EFRAG-konverter](https://github.com/EFRAG-EU/Digital-Template-to-XBRL-Converter) `scripts/parse-and-ixbrl.py` fájlja. Az `EFRAG_TAXONOMY` a [hivatalos taxonómiacsomag](https://www.efrag.org/en/vs-digital-template-and-xbrl-taxonomy) helyi ZIP-fájlja. Az opcionális `EFRAG_PYTHON` a konverter függőségeit tartalmazó Python elérési útja. A konvertálás és az ellenőrzés helyben, hálózat nélkül fut. Hiányzó kötelező adat esetén a felület jelzi a hibát. |
| **NAV Online Számla import** | 3. lépés | NAV Online Számla XML-export (invoiceData / line: lineDescription, quantity, unitOfMeasure). A felismert energiatételek (gázolaj, benzin, földgáz, villamos energia, PB) bekerülnek a számításba, forrás: „NAV Online Számla: számlaszám, sor”. A PDF-számlákkal azonos számlaszámú tételeket kiszűrjük (nincs dupla számolás). Fiktív minta: `data/demo_nav/` (01-es céghez). NAV-fájl nélkül az eredmény változatlan. (`esg/nav.py`) |
| **Saját kérdőívsablon munkamenetenként** | 4. lépés | JSON feltöltése: `{"kerdesek": [{"id": "K1", "kerdes": "…", "mezo": "E08", "mertekegyseg": "MWh", "terulet": "…"}]}`. A `mezo` az 54 MKIK-mező egyike; ha hiányzik, a `mezok.json` „kérdőív Kxx” hivatkozása alapján párosítunk. Globálisan továbbra is a `KERDOIV_SABLON` környezeti változóval cserélhető. |

Az új végpontok: `POST /api/jovahagyas`, `POST /api/elozo_ev`, `POST /api/celok`, `GET /api/ugyfelek`,
`DELETE /api/ugyfelek/{sid}`, `GET /api/export/vsme_xlsx`, `GET /api/export/vsme_efrag`, `GET /api/export/vsme_efrag_xbrl`, `GET /api/export/xbrl`, `POST /api/nav`,
`POST /api/kerdoiv_sablon` (`app/bonusz.py`). Tesztek: `tests/test_bonusz*.py`.

## Adatvédelem és biztonság

Részletes, GDPR-szempontú leírás: [ADATVEDELEM.md](ADATVEDELEM.md).

**Fenyegetési modell (röviden)**

- *Adat harmadik félhez kerül* (AI-szolgáltató): alapból **nincs AI-hívás**; csak kifejezett, munkamenetenként
  rögzített hozzájárulással (webes kapcsoló / CLI `--ai`), és akkor is csak a helyben ki nem olvasható szkennelt
  oldalak **kitakart képe** megy ki – szöveg, Excel, HR-adat soha.
- *Ellopott lemez / mentés / másik felhasználó a gépen*: feltöltött fájlok, állapot és AI-gyorsítótár
  **AES-256-GCM-mel titkosítva**, mappák 0700, fájlok 0600; a kulcs a munka-mappán kívül.
- *Rosszindulatú feltöltés*: útvonal-bejárás, abszolút út, szimlink, zip-slip, zip-bomba elutasítva; kiterjesztés-lista és tartalom-ellenőrzés (magic bytes).
- *Hálózati támadó / böngésző*: alapból csak `127.0.0.1`-en figyel, szigorú CSP külső forrás nélkül, biztonsági fejlécek, `no-store`, opcionális jelszó.
- *Túl hosszú tárolás*: automatikus törlés a megőrzési idő után, „Adataim végleges törlése” gomb.

| Mit | Hogyan védjük |
|---|---|
| AI-hívás | alapból ki; hozzájárulás időbélyeggel; `esg/maszk.py` kitakarja a vevő/ügyfél nevét, címét, székhelyet, felhasználási helyet, adószámot, POD-ot, mérő gyári számát, ügyfél-/szerződésszámot, bankszámlát/IBAN-t, e-mailt, telefont (a rendszám marad, mert a flotta-egyeztetéshez kell); ha a kitakarás nem sikerül, **nem küldünk semmit** |
| Adatkezelési napló | minden külső hívás: idő, szolgáltató, modell, dokumentum neve, „maszkolt oldalkép”, bájtméret, SHA-256 ujjlenyomat – tartalom soha; látszik a felületen és a PDF-jelentésben |
| Tárolás | `esg/titkositas.py` (AES-256-GCM); kulcs: `ESG_KULCS` vagy automatikusan `./kulcs/esg.kulcs` (0600, git- és docker-ignore); feldolgozás privát ideiglenes mappában, ami a futás után azonnal törlődik |
| AI-gyorsítótár | munkamenetenként, titkosítva, a munkamenettel együtt törlődik (CLI: `munka/.ai_cache`, titkosítva) |
| Megőrzés | `ESG_MEGORZES_ORA` (alapból 24 óra), indításkor és félóránként takarít; `/api/torles` |
| Munkamenet-azonosító | 128 bites véletlen, szigorú regex (`^[a-f0-9]{32}$`) |
| Feltöltés | max. 2000 fájl, 50 MB/fájl, ZIP kibontva max. 500 MB; engedett: pdf, jpg/jpeg/png/tif/tiff/webp, xlsx/xlsm, json, xml, csv |
| Web | `app/biztonsag.py`: CSP `default-src 'self'`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `X-Frame-Options: DENY`, `Permissions-Policy`, `Cache-Control: no-store` (API, letöltések); `ESG_JELSZO` → HTTP Basic jelszó; Docker: `127.0.0.1:8000` |

**AI-beállítás** (`.env`):

| Változó | Jelentés |
|---|---|
| `LLM_BASE_URL` | pl. `http://ollama:11434/v1` (helyi Ollama) vagy EU-s szolgáltató végpontja |
| `LLM_MODEL` | a modell neve |
| `LLM_API_KEY` | API-kulcs (külső szolgáltatónál) |
| `ESG_KULCS` | 32 bájtos titkosítási kulcs (hex/base64); ha nincs, automatikusan generálódik |
| `ESG_MEGORZES_ORA` | megőrzési idő órában (alapból 24) |
| `ESG_JELSZO` | ha meg van adva, a felület jelszót kér |
| `KERDOIV_SABLON` | saját beszállítói kérdőív JSON-sablon (alapból a versenyváltozat) |

Parancssorban az AI csak `--ai` kapcsolóval használható (figyelmeztetést ír ki); a `rejtett_ceg.sh` ezt
használja (kikapcsolás: `ESG_AI=0 ./rejtett_ceg.sh <mappa>`). A `tulajdonosi_valaszok.md` fájlt az eszköz soha nem olvassa.
Az eszköz mesterséges intelligenciát használ, az eredmény nem szakértői tanácsadás – ez a felületen és minden exportban szerepel.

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

`make check` újra lefuttatja (a verseny saját `ellenorzo.py`-jával). A 03-as cég szkennelt üzemanyag-kivonata
**AI nélkül is** 30/30: az `esg/szken_ocr.py` kiegyenesíti a képet, a táblázatot három küszöbértékkel is beolvassa
a helyi tesseracttal, és soronként szavaztat – egy mennyiséget csak akkor fogad el, ha több olvasat és a
mennyiség × egységár = összeg ellenőrzés is alátámasztja. Ha bármely sor bizonytalan, a soronkénti OCR-re esik vissza
és jelez. Ha az AI be van kapcsolva, annak kiolvasását használja (azt is a kód ellenőrzi), és a tranzakciók számát
összeveti a kivonaton jelzettel – ha eltér, újra kiolvastatja, végül figyelmeztet.

**Elv: az AI csak olvas, a kód számol.** Minden számítás a `modszertan.md` és a kiadott emissziós tényezők szerint,
determinisztikus Python-kóddal (`esg/engine.py`); a nyelvi modell soha nem számol, és a szkennelt képekhez is csak opcionális.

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
