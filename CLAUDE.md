# CLAUDE.md – ESG Partner (fenntarthatósági jelentés KKV-knak) (MKIK AI hackathon 2026)

Magyar nyelvű webes eszköz: KKV saját dokumentumaiból (PDF/szkennelt számlák, Excel)
félautomatikusan VSME-jelentést, beszállítói kérdőívet és MKIK-ESG-2026 JSON/CSV-t készít.
Elv: **az AI csak olvas, a kód számol** (`esg/engine.py`). Részletes leírás: `README.md`,
motor↔felület szerződés: `CONTRACT.md`.

## Mappatérkép (ez a gép: `~/vsc/Projektek/mkik/`)

Mindhárom `esg-kkv*` mappa **ugyanannak a git repónak** (`origin: McDumfly/esg-kkv`)
a worktree-je – ne `mv`-vel mozgasd őket, mert a `.git` fájlok abszolút útvonalat
tárolnak (ha elromlik: a worktree `.git` fájljába és a fő repo
`.git/worktrees/<név>/gitdir` fájljába kell visszaírni az új útvonalat).

- `esg-kkv/` – `main` ág (tiszta, követi `origin/main`-t)
- `esg-kkv-adatvedelem/` – adatvédelmi TMA (ez a worktree most az `adatvedelem-wip` ágon áll)
- `esg-kkv-bonusz/` – `bonusz-funkciok` ág (plusz egy nem commitolt `app/static/bonusz.js`)
- `esg-kkv-ui/` – `ui-redesign` ág: az új felület (index.html, app.css, app.js; varázsló, Teendők-sáv, animációk, WCAG 2.2 AA) a bonusz-wip és adatvedelem-wip ágakkal beolvasztva
- `mkik-kit/` – a hackathon-**sablon**, nem része ennek a repónak (nincs benne git)

## Ágak (`origin: https://github.com/McDumfly/esg-kkv.git`)

- `main` – stabil alap (OCR, tesztek, rejtett-cég szkript)
- `adatvedelem` – backend: titkosított munkamenetek, biztonságos feltöltés,
  biztonsági fejlécek, hozzájárulás- és törlés-végpontok
  (`POST /api/ai-hozzajarulas`, `POST /api/torles`, `GET /api/naplo`, `GET /api/meta`)
- **`adatvedelem-wip`** (ez az ág) – a félbehagyott frontend-réteg az `adatvedelem` tetején:
  adatvédelmi panel az `app/templates/index.html`-ben (helyi `tw.css`, AI-kapcsoló,
  adatkezelési napló, „Adataim végleges törlése” gomb), `app/static/adatvedelem.js`
  (a `/api/meta` és `/api/torles` végpontokat hívja), `tests/test_adatvedelem.py`
  (kitakarás, zip-slip, munkamenet-azonosító, titkosítás, fejlécek, külső URL-ek)
- `bonusz-funkciok` – jóváhagyás-lépés, bónusz-végpontok, PDF-kiegészítések (másik szál)

## Hol tart az `adatvedelem-wip`, mi a következő lépés

Kész: a panel megjelenik, a gombok élő végpontokat hívnak, a tesztfájl megvan.
Nincs kész / ellenőrizetlen: a `tests/test_adatvedelem.py` még nem volt zöldre futtatva,
a panel nincs végigkattintva böngészőben, `bonusz.js` átemelése nincs eldöntve.
Folytatás: `make test` (szükség lehet `tesseract` + magyar nyelvi csomagra),
böngészőben végigpróbálni a panelt (AI-kapcsoló, napló, törlés-gomb),
ha zöld → mehet `adatvedelem`-be (merge), majd `main`-be.

## Futtatás és ellenőrzés (ebben a mappában)

```bash
make run    # http://localhost:8000  (venv: .venv → ../esg-kkv/.venv szimlink!)
make test   # pytest
make check  # 3 mintacég vs fejlesztési referencia (időigényes)
```

Figyelem: `.env` éles kulcsokat tartalmazhat – soha ne commitold (lásd `.gitignore`),
és a `./munka/` alatti feltöltött cégadatok sem valók gitbe.
Mintacég-adatok: `data/MKIK_ESG_versenyzoi_csomag/` (fiktív versenyadatok).

## Csapat és kommunikáció (Olivér állandó szabályai)

- A tulajdonos: Vapetlics Olivér (12. A osztályos diák). Közös repó csapattárssal.
- Ha Olivér projektjeit kell felsorolni (bemutatkozás, pitch): a https://vapetlics.hu/en/
  oldal a hivatalos lista – csak az ott szereplő projekteket, leírásokat és állapotokat használd.
- Válasz e-mailt vagy üzenetvázlatot soha ne írj magadtól (elemzés, tanács kérésekor sem);
  csak akkor, ha Olivér kifejezetten kéri („írd meg a választ”).
- Soha ne küldj üzenetet senkinek magadtól; a „küldj valakinek valamit” azt jelenti,
  hogy Olivérnek írod meg, ő küldi el.
