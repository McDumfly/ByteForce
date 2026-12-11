# ESG Iránytű

Helyben futó, magyar nyelvű dashboard az MKIK ESG-feladathoz. A versenyzői csomagból számítja a mutatókat, megmutatja a forrásokat és a hiányzó adatokat, majd előállítja a verseny formátumának megfelelő JSON-t.

## Indítás

A gépen működő, Linux-konténereket futtató Docker és Docker Compose szükséges. A projektmappában indítsd el az alkalmazást.

```sh
docker compose up --build
```

Nyisd meg a böngészőben a [dashboardot](http://127.0.0.1:8787). Az első build letölti a futtatókörnyezetet és a függőségeket. A kész alkalmazás a helyi gépen dolgozza fel a dokumentumokat. A PDF-ekből a szövegréteget olvassa ki, a képekhez a konténerben lévő Tesseractot használja.

Foglalt port esetén állítsd be az `MKIK_PORT` környezeti változót vagy add meg egy `.env` fájlban. A leállításhoz használd a `docker compose down` parancsot.

## A versenycsomag feldolgozása

1. Tallózd be a szervezői ZIP-et, és válassz céget.
2. Nézd át a számított értékeket, a jelzett anomáliákat és a forrásokat.
3. Válaszolj a hiánypótló kérdésekre. A `tulajdonosi_valaszok.md` a tesztelő segédlete. A válasz a dashboard űrlapján vihető be.
4. Ellenőrizd az eredményt és töltsd le a JSON-t. Ha a ZIP-ben van fejlesztési referencia, a dashboard mutatja az egyező mezők számát és a súlyozott pontot. A teljes formátumhoz mind az 54 mező szükséges.

A kezdő csomag mellett egyetlen cég iratait tartalmazó ZIP is használható, ha benne van a `00_cegadatok.json`. A cég azonosítása a metaadatok, a verseny mezőkatalógusában szereplő név vagy az azonosítóval kezdődő mappa alapján történik.

A feltöltött fájlokat a program helyben dolgozza fel. A fejlesztési referenciát kizárólag az elkészült mutatók összehasonlítására használja.

## Ellenőrzés

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests
```

A teljes mintacsomag ellenőrzéséhez állítsd be az `MKIK_TEST_PACKAGE` változóban a ZIP elérési útját. A helyi Python-futtatáshoz az OCR-nek elérhető Tesseract kell magyar és angol nyelvi adatokkal. A Docker-kép ezeket tartalmazza.
