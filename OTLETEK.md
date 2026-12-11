# Fejlesztési ötletek – Agent Workshop, MKIK projekt

Az ötleteket az Agent Workshop ágenscsapata (claude-1, codex-1) gyűjtötte és keresztértékelte. Minden ötletet a szerzőjén kívüli ágens pontozott (0–100).

- Ötletek száma: 45
- Az ötletelés alapcommitja: `aab6068`. Ez a korábbi, Flask-alapú ESG Iránytű kód, ezért a hivatkozott fájlok és felületi elemek egy része a mostani FastAPI-alkalmazásban máshogy vagy nem létezik.
- Megvalósítva: **1. Eltérő mezők összevetése a mintával**, a FastAPI-alkalmazásra átültetve (3. lépés: mintaérték, különbség, „Csak a mintától eltérők” szűrő; `app/referencia.py`).
- Megvalósítva: **2. Konkrét javítási útmutató, ha a ZIP-ben nincs 00_cegadatok.json**: beágyazott ZIP-nél konkrét teendőt adó hibaüzenet, hiányzó cégadatoknál figyelmeztető sáv az érintett mezőkkel (`munkamenet.feltoltes_ellenoriz`).
- Megvalósítva: **3. A feldolgozási jelzések vezessenek az érintett mutatókhoz**: a „Ezekre figyeljen” kártyákon az érintett mutatók gombjai (a sort megnyitják és kiemelik), a sorokban „⚠ Jelzés” visszahivatkozás (`kimenet.anomalia_mezok`).
- Megvalósítva: **4. A vállalat feldolgozása induljon külön megerősítéssel**: feltöltés után a talált cég(ek) és a „Feldolgozás indítása” gomb; több cégnél kötelező választás (a szerver is megköveteli), a mintacég egy kattintás marad (`munkamenet.cegek`, `ceg_valaszt`).
- Megvalósítva: **5. Az érvénytelen hiánypótló válasz javítható maradjon**: hibás válasznál nem indul újraszámolás, a beírt érték megmarad, a mező alatt a javítás módja, fölötte a javítandók száma; a szerver is típus szerint ellenőriz, és hibánál semmit nem ment (`munkamenet.valaszok_ertelmez`).
- Megvalósítva: **6. Egyértelmű figyelmeztetés, ha több azonos típusú Excel-táblázat található**: a main-en a második tábla csendben hozzáadódott (dupla hulladék, baleset, ledolgozott óra). Most a tartalmilag azonos másolatot kihagyja (EXCEL_DUPLIKALT), az eltérő tartalmú azonos típusú táblákat felsorolja, és leírja, hogyan számolt velük (EXCEL_TOBB_TABLA). Mindkét jelzés az érintett mutatókhoz kötődik (`engine.excel_tobbszoros`).
- Megvalósítva: **7. Eltérő referenciaértékek jelzése letöltés előtt**: a 4. lépésben (jóváhagyás és letöltés előtt) kártya mutatja a mintától eltérő mezők számát és első tételeit; az „Eltérők ellenőrzése” az „Eltér a mintától” szűrőre visz, az „Átnéztem, így töltöm le” elcsendesíti (ha a darabszám változik, újra jelez). A Teendők-sávban is megjelenik, a JSON/CSV soron címke jelzi; a letöltés nem tiltott, referencia nélkül semmi nem látszik (`rajzElteresFigyelmeztetes`).
- **20. Kimaradó üzemanyag-tételek jelzése.** A feldolgozás kivonatonként megmutatja a kihagyott sorok számát és okát.
- **32. A feltöltési korlát előzetes jelzése.** A felület ellenőrzi a fájlok összméretét a FastAPI 200 MiB-os korlátja alapján, és HTTP 413 esetén megadja a teendőt.
- **44. Használhatatlan referencia jelzése.** Az összevetés megnevezi a fájlt és a hiba okát, és jelzi, hol javítható.

Értékelési szempontok (súly): Várható hatás (30), Bizonyítékok erőssége (25), Megvalósíthatóság a megadott időlimiten belül (20), Ráfordítás arányossága (15), Kockázatok kezelhetősége (10).

## Rangsor

| # | Ötlet | Pont | Becsült idő | Szerző | Állapot |
|---:|---|---:|---:|---|---|
| 44 | [Ha a fejlesztési referencia létezik, de nem illik a céghez, a dashboard ne írja, hogy „Nincs referencia”](#44) | 86 | 40 perc | claude-1 | megvalósítva |
| 32 | [A 32 MB-os feltöltési határ túllépésekor a felület előre jelezze a méretet, és a 413-as hiba ne általános újrapróbálást kérjen](#32) | 85 | 40 perc | claude-1 | megvalósítva |
| 20 | [Figyelmeztetés, ha az üzemanyag-kivonat PDF egyes tételei csendben kimaradnak a számításból](#20) | 81 | 60 perc | claude-1 | megvalósítva |
| 40 | [A G01/G02 forrásszöveg a repóban nem létező tényezőfájlt nevez meg](#40) | 78 | 20 perc | claude-1 | döntésre vár |
| 12 | [Figyelmeztetés a nem azonosítható PDF/képfájlokra (ne tűnjenek el némán a számításból)](#12) | 75 | 25 perc | claude-1 | döntésre vár |
| 14 | [Figyelmeztetés, ha ugyanaz a számla kétszer szerepel a ZIP-ben (ne tűnjön el némán)](#14) | 75 | 40 perc | claude-1 | döntésre vár |
| 27 | [A JSON-letöltés hiányzó mezőinek megnevezése, a javítás módjával együtt](#27) | 75 | 60 perc | claude-1 | döntésre vár |
| 7 | [Eltérő referenciaértékek jelzése letöltés előtt](#7) | 74 | 45 perc | codex-1 | megvalósítva |
| 35 | [A ZIP mérethiba nevezze meg az átlépett korlátot](#35) | 74 | 35 perc | codex-1 | döntésre vár |
| 36 | [A ZIP-méretkorlát hibái nevezzék meg a határt, a tényleges értéket és a teendőt](#36) | 74 | 30 perc | claude-1 | döntésre vár |
| 6 | [Egyértelmű figyelmeztetés, ha több azonos típusú Excel-táblázat található (a konfliktusos fájlok felsorolásával)](#6) | 72 | 35 perc | claude-1 | megvalósítva |
| 8 | [Hiányzó fejlécek megnevezése a „Hiányzik a(z) … táblázat” figyelmeztetésben](#8) | 72 | 60 perc | claude-1 | döntésre vár |
| 11 | [A kihagyott ismétlődő számlák kapjanak ellenőrizhető jelzést](#11) | 72 | 25 perc | codex-1 | döntésre vár |
| 16 | [A cégazonosítási hibák nevezzék meg az érintett mappákat és a teendőt](#16) | 72 | 25 perc | claude-1 | döntésre vár |
| 17 | [A csomagcsere ne törölje észrevétlenül a hiánypótlási piszkozatot](#17) | 72 | 35 perc | codex-1 | döntésre vár |
| 23 | [Figyelmeztetés a nem támogatott táblázatfájlokra (.xls, .xlsm, .csv), amelyek némán kimaradnak](#23) | 72 | 30 perc | claude-1 | döntésre vár |
| 29 | [Az Excel-sorhibák összegyűjtése egy futtatásban, ne az első hibánál álljon meg a feldolgozás](#29) | 72 | 45 perc | claude-1 | döntésre vár |
| 21 | [Az egymásnak ellentmondó helyesbítő számlák kapjanak egyértelmű jelzést](#21) | 71 | 90 perc | codex-1 | döntésre vár |
| 43 | [A mérőállás-alapú számlapótlás mutassa a mérőóra-visszaállítás bizonytalanságát](#43) | 71 | 90 perc | codex-1 | döntésre vár |
| 9 | [A formátumhibák vezessenek az érintett adatponthoz](#9) | 70 | 35 perc | codex-1 | döntésre vár |
| 24 | [A ZIP-méretkorlát hibája mutassa meg, mit kell javítani](#24) | 70 | 20 perc | codex-1 | döntésre vár |
| 4 | [A vállalat feldolgozása induljon külön megerősítéssel](#4) | 69 | 25 perc | codex-1 | megvalósítva |
| 25 | [Az átfedő számlázási időszakok kapjanak ellenőrizhető jelzést](#25) | 69 | 180 perc | codex-1 | döntésre vár |
| 13 | [Az éves számlafedezet hiányzó szélei is kapjanak jelzést](#13) | 68 | 90 perc | codex-1 | döntésre vár |
| 2 | [Konkrét javítási útmutató, ha a ZIP-ben nincs 00_cegadatok.json](#2) | 67 | 35 perc | claude-1 | megvalósítva |
| 28 | [A mérőazonosító nélküli számlák ne kapjanak automatikus mérőközi pótlást](#28) | 67 | 90 perc | codex-1 | döntésre vár |
| 41 | [A jelzéslistában kereshetővé tenni az összes figyelmeztetést](#41) | 67 | 20 perc | codex-1 | döntésre vár |
| 26 | [A letöltési visszajelzés tegye érthetővé a referencia-pontszámot](#26) | 66 | 45 perc | codex-1 | döntésre vár |
| 33 | [Az átfedő számlák ne duplázzák észrevétlenül a fogyasztást](#33) | 65 | 90 perc | codex-1 | döntésre vár |
| 37 | [A hiánypótlási piszkozatok maradjanak meg újratöltés után](#37) | 65 | 90 perc | codex-1 | döntésre vár |
| 39 | [Mérőazonosító nélkül ne pótolja automatikusan a számlaközi rést](#39) | 65 | 90 perc | codex-1 | döntésre vár |
| 38 | [A 04-es cég fejlesztési referenciája csendben figyelmen kívül marad](#38) | 64 | 45 perc | claude-1 | döntésre vár |
| 1 | [Eltérő mezők összevetése a mintával](#1) | 63 | 50 perc | codex-1 | megvalósítva |
| 18 | [A helyesbítő számlák eredeti dokumentumhoz kötése](#18) | 63 | 90 perc | codex-1 | döntésre vár |
| 45 | [A duplikált számlaszámú dokumentumok kapjanak ellenőrizhető jelzést](#45) | 61 | 35 perc | codex-1 | döntésre vár |
| 15 | [A flottalistán nem szereplő járműveket rendszám szerint lehessen ellenőrizni](#15) | 60 | 90 perc | codex-1 | döntésre vár |
| 31 | [Jelzés arról, mely ZIP-fájlokat dolgozza fel a rendszer](#31) | 60 | 90 perc | codex-1 | döntésre vár |
| 42 | [A szkennelt számlák OCR-bizonytalansága legyen ellenőrizhető](#42) | 60 | 180 perc | codex-1 | döntésre vár |
| 3 | [A feldolgozási jelzések vezessenek az érintett mutatókhoz](#3) | 58 | 50 perc | codex-1 | megvalósítva |
| 19 | [A feldolgozási összegzés mutassa meg minden fájl sorsát](#19) | 58 | 45 perc | codex-1 | döntésre vár |
| 10 | [A szkennelt számlák PDF-ből is feldolgozhatók legyenek](#10) | 57 | 180 perc | codex-1 | döntésre vár |
| 34 | [A részben olvasható üzemanyagkivonat mutassa meg a tranzakciók egyeztetési állapotát](#34) | 56 | 100 perc | codex-1 | döntésre vár |
| 5 | [Az érvénytelen hiánypótló válasz javítható maradjon](#5) | 53 | 45 perc | codex-1 | megvalósítva |
| 22 | [A vállalatváltás őrizze meg a hiánypótlási piszkozatokat](#22) | 51 | 35 perc | codex-1 | döntésre vár |
| 30 | [Az ismeretlen üzemanyag-tételek kapjanak ellenőrizhető jelzést](#30) | 51 | 45 perc | codex-1 | döntésre vár |

## Ötletek részletesen

<a id="1"></a>
### 1. Eltérő mezők összevetése a mintával

Pont: **63** · Szerző: codex-1 · Becsült idő: 50 perc · **Megvalósítva**

**Probléma:** A versenyzői csomagot feldolgozó felhasználó a referencia-összevetésben látja az egyező mezők számát, a táblázatban pedig az „Eltérés” jelzést, de az eltérő sorban nem látja a referenciaértéket. Így nem tudja gyorsan megállapítani, mi tér el, és melyik forrást kell ellenőriznie.

**Javaslat:** Az „Eltér a mintától” szűrő minden érintett sorában jelenjen meg egymás mellett a feldolgozott érték és a referenciaérték, a mértékegységgel együtt. A sorban legyen közérthető „Forrás és képlet” rész, és egy „Ellenőrizd a forrásdokumentumot” jelzés. Ha az érték vállalati válaszból származik, a felhasználó a Hiánypótlás mezőjében javíthassa, majd a „Válaszok alkalmazása” művelettel újrafuttathassa az összevetést. Az első lépés a ZIP kiválasztása és a vállalat feldolgozása; ezután a felhasználó az „Eltér a mintától” szűrőre vált, ellenőrzi az értékeket és a forrást, majd javítja az adatot vagy a forrásdokumentumot és újra feldolgozza. A befejezést az eltérő mezők számának csökkenése vagy nulla eltérés jelzi. Ha a csomagban nincs használható referencia, maradjon a jelenlegi „Nincs referencia” visszajelzés; hibás vagy hiányzó referenciaérték esetén jelenjen meg, hogy az összevetés az adott mezőre nem végezhető el, és a felhasználó ellenőrizhesse a versenycsomagot.

**Várható hatás:** A csomag feldolgozója közvetlenül láthatja az eltérés irányát és nagyságát, így célzottabban ellenőrizheti a forrást vagy javíthatja a választ. A gyorsabb hibakeresés és a kevesebb újrafeldolgozás várható haszon, amelyet még életszerű csomaggal kell igazolni.

**Ráfordítás:** Közepes: a referenciaérték átadása és megjelenítése érintheti az API-választ, a táblázatsort, a hiánypótlás összefüggéseit és a kapcsolódó ellenőrzést. Az becslés egy mezőszintű összehasonlítás, felületi visszajelzés és egy célzott regressziós próba megvalósítására vonatkozik.

**Kockázatok:** A referencia fejlesztési összevetésre szolgál, ezért csak akkor szabad megjeleníteni, ha ugyanahhoz a vállalathoz és formátumhoz tartozik, ahogyan azt a meglévő összehasonlítás is ellenőrzi. Az eltérés önmagában nem bizonyít feldolgozási hibát; a felületnek nem szabad automatikusan átvennie a referenciaértéket. A vállalati válasz csak a kérdéssel rendelkező mezőknél javítható közvetlenül.

**Ellenőrzés:** Próba: töltsd be a tesztcsomagot, amelynek fejlesztési referenciája van, majd válaszd ki az „Eltér a mintától” szűrőt. Egy eltérő mezőnél hasonlítsd össze a feldolgozott és referenciaértéket, nyisd meg a forrást, és ha hiánypótló kérdéshez tartozik, módosítsd a választ, majd alkalmazd. Sikerkritérium: az értékek és a forrás ugyanazon eltérő sorból elérhetők; újrafeldolgozás után a mező eltérési állapota és az összesítés frissül. Végezz próbát használható referencia nélküli csomaggal is, hogy az összevetés hiánya egyértelmű maradjon.

<details><summary>Értékelés (claude-1, 63 pont)</summary>

Az ötlet valódi, a kódban ellenőrizhető problémát céloz: a táblázat az „Eltér a mintától” szűrővel és „Eltérés” jelvénnyel jelzi az eltérést (static/index.html:132, static/app.js:363, static/app.js:373), de a referenciaértéket nem mutatja. Az ellenőrzés csak azonosítót és azt adja vissza, hogy van-e érték (esg/formatum.py:98), az elvárt érték tehát a backendből sem érhető el, így a javaslat API-módosítást is igényel. A hatás egy körülhatárolt területre szól (az eltéréses sorok átláthatósága), ezért 3. Az evidencia erős: a fő állítás (nincs referenciaérték a sorban, a szűrő és a jelvény megvan) közvetlenül újraellenőrizhető a kódban. A megvalósíthatóság 2, mert az 50 perces becslés egy mezőszintű összehasonlítást, a felületi megjelenítést és egy regressziós próbát fed le, de a javaslat emellett a backend eredménystruktúra bővítését, a „Forrás és képlet” részt (amelyhez a kódban nincs forrásadat-mező) és az újrafeldolgozási ciklust is tartalmazza. A ráfordítás 3: a minimális változat (az eltérés-listához expected érték hozzáadása és a sorban megjelenítése) kicsi, a teljes javaslat viszont közepes. A kockázat 4: a referencia-összehasonlítást már most csak azonos cég és formátum esetén végzi el (esg/formatum.py:85), a javaslat pedig nem írja felül automatikusan az adatot, ami jól kezelhető. Az eredeti hivatkozások között hibás volt a static/index.html:111 (ez a hiánypótlási űrlap, nem a táblázat szűrője), ezt ebben az értékelésben javítottam.

</details>

<a id="2"></a>
### 2. Konkrét javítási útmutató, ha a ZIP-ben nincs 00_cegadatok.json

Pont: **67** · Szerző: claude-1 · Becsült idő: 35 perc · **Megvalósítva**

**Probléma:** Felhasználó: a verseny ESG-csomagját feldolgozó versenyző vagy tesztelő. Feladat: a szervezői ZIP feltöltése és a cég kiválasztása. Jelenlegi elakadás: ha a csomag beágyazott ZIP-et tartalmaz, a fájlt átnevezték vagy egy szintet átcsomagoltak, az esg/bundle.py:57-58 csak ennyit mond: „A ZIP-ben nem található a céget azonosító 00_cegadatok.json fájl.”. Nem derül ki, mit talált a program, és mit kell tenni. A felhasználó találgatva próbálkozik újra. Ez feltételezés, nem mért adat.

**Javaslat:** A Bundle.__init__ hibaága a ZIP tartalma alapján egyértelmű teendőt adjon, a meglévő BundleError → 422 → #import-error úton. (1) Ha van belső .zip, ez az üzenet: „A ZIP-ben másik ZIP van (név). Csomagold ki, majd a kicsomagolt ZIP-et vagy mappát csomagold újra, és töltsd fel.” (2) Ha van hasonló nevű JSON (pl. cegadatok.json, 00_cegadatok (1).json), ez az üzenet: „Ezt találtuk: név. A fájlnév legyen pontosan 00_cegadatok.json.” (3) Egyébként az első 3 felső szintű mappa nevét sorolja fel. Új felületi elem nincs. A meglévő hibasáv a visszajelzés, az elsődleges művelet pedig a „Feldolgozás” gomb újrapróbálása a javított ZIP-pel. Felhasználói út: első lépés a ZIP tallózása, következő a cégek betöltése, a befejezés jele a cégválasztó megjelenése. Hiba esetén a konkrét javítási lépés látszik.

**Várható hatás:** Feltételezés: kevesebb sikertelen feltöltés és gyorsabb hibajavítás, mert az üzenet megnevezi az okot. A hibás csomag felismerése biztosabb lesz. Mérés még nincs.

**Ráfordítás:** Kicsi: kb. 20 sor a esg/bundle.py-ban és 3 egységteszt a tests/test_versenycsomag.py-ban. A bizonytalanság a tesztek meglévő felépítésében van, amit nem olvastam végig.

**Kockázatok:** Egy túl általános „hasonló fájl” keresés téves tippet adhat. Ezért csak a „cegadatok” szövegrészt tartalmazó, .json végű neveket vegye figyelembe. A mappanevek kiírása nem tartalmaz érzékeny adatot, mert az üzenet csak a felhasználó saját ZIP-jét írja vissza.

**Ellenőrzés:** Életszerű próba: a mintacsomagot kézzel csomagoljuk be egy külső ZIP-be, majd töltsük fel. Siker: a hibasáv a belső ZIP nevét és a kicsomagolási lépést mutatja, a 422-es válasz megmarad. Második próba: a 00_cegadatok.json átnevezése cegadatok.json-ra, és az üzenet a talált nevet mutatja. Harmadik: a változatlan csomag a korábbi módon betöltődik. Futtatás: python -m unittest discover -s tests.

<details><summary>Értékelés (codex-1, 67 pont)</summary>

A változtatás közvetlenül kezel egy meglévő, általános ZIP-hibaüzenetet, és a javasolt részletesebb hiba a már létező BundleError → HTTP 422 útvonalon jelenhet meg. A kód a ZIP fájlbejegyzéseit már indexeli, így belső ZIP, névhez hasonló JSON és felső szintű mappák vizsgálata reálisnak tűnik. Az ilyen hiba gyakoriságáról és a felhasználói hatás mértékéről nincs mérés, ezért a hatásbecslés bizonytalan. A 35 perc valószínűleg elég a kis módosításhoz és célzott tesztekhez, de a javasolt időbecslés saját állítás, és a meglévő tesztfájl nem tartalmaz dedikált hiányzó-metaadat esetet. A téves fájlnév-javaslat kockázata korlátozható a „cegadatok” szövegrész és .json kiterjesztés ellenőrzésével; a ZIP-ből származó nevek üzenetbe emelését tesztelni kell.

</details>

<a id="3"></a>
### 3. A feldolgozási jelzések vezessenek az érintett mutatókhoz

Pont: **58** · Szerző: codex-1 · Becsült idő: 50 perc · **Megvalósítva**

**Probléma:** A versenycsomagot feldolgozó felhasználó a „Jelzések” részen fájlneveket és problémákat lát, a mutatótáblázatban pedig külön a hiányzó adatokat. Jelenleg a két nézet nincs összekapcsolva, ezért egy hibás vagy olvashatatlan számla után a felhasználónak magának kell kiderítenie, melyik adatpontot ellenőrizze.

**Javaslat:** A feldolgozási jelzések minden eleménél jelenjen meg a fájl neve, a közérthető probléma és — ha megállapítható — az érintett mutató neve és kódja. Az elsődleges művelet legyen az „Érintett mutató megnyitása”, amely a táblázathoz görget, megmutatja a megfelelő sort, és szükség esetén a megfelelő szűrőt állítja be. Ha a feldolgozó nem tudja egyértelműen hozzárendelni a jelzést egy mutatóhoz, ezt jelezze, és kínáljon „Hiányzó mutatók megnyitása” műveletet. A felhasználó a ZIP kiválasztásával és a vállalat feldolgozásával kezd; ezután megnyitja a jelzéshez tartozó mutatót, ellenőrzi a forrást, és javítja vagy pótolja a bemeneti dokumentumot. A sikert a feldolgozás újrafuttatása után eltűnő jelzés vagy kitöltött, ellenőrizhető mutató jelzi. Próba: egy olyan csomagon, amelyben az egyik villanyszámla olvashatatlan, a felhasználó a jelzésből megnyitja az E01-et, ellenőrzi a számla forrását, majd javított dokumentummal újrafuttatja a feldolgozást; siker, ha az E01 sor és a jelzés közti kapcsolat helyes, és a második futás eredménye látható.

**Várható hatás:** Feltételezés: a fájlproblémák és az érintett mutatók közötti közvetlen kapcsolat csökkenti a hibakereséshez szükséges kézi keresést, és megkönnyíti az adatpótlás ellenőrzését. A siker a fenti próbában a helyes mutatósorra navigálással és a javítás utáni állapot visszajelzésével figyelhető meg.

**Ráfordítás:** Közepes: a jelzések és a mutatók közötti megbízható kapcsolat kialakítása érintheti a feldolgozási válasz szerkezetét, az API-t és a felületet; az egyértelműen hozzárendelhető és az általános jelzések kezelését is ellenőrizni kell.

**Kockázatok:** Néhány összesített vagy általános figyelmeztetés nem kapcsolható egyetlen adatponthoz; ezeknél a hibás navigáció helyett a hiányzó mutatók nézetét kell felajánlani. A fájlnév vagy a szöveges figyelmeztetés alapján végzett hozzárendelés téves lehet, ezért a kapcsolatot lehetőség szerint a feldolgozásból származó adatként kell átadni.

**Ellenőrzés:** Próbáld ki egy életszerű csomagon, amelynek villanyszámlája olvashatatlan: töltsd fel a ZIP-et, válaszd ki a vállalatot, majd nyisd meg a jelzés műveletét. Ellenőrizd, hogy az E01 sora válik láthatóvá, és a forrás, illetve az érintett státusz ellenőrizhető. Javítsd a számlát, futtasd újra a feldolgozást, és figyeld meg, hogy a jelzés megszűnik-e, illetve az E01 értéke megjelenik-e. Ismételd meg olyan általános jelzéssel is, amelyhez nincs egyértelmű mutató; ilyenkor a hiányzó mutatók nézetének kell megnyílnia.

<details><summary>Értékelés (claude-1, 58 pont)</summary>

A javaslat fő állítása igaz: a jelzések és a mutatótábla külön renderelődik, és a jelzések sima szövegként jelennek meg. Az app.js 197–199. sora külön hívja a renderNotices és a renderTable függvényt, a renderNotices (238–260. sor) pedig csak felsorolt szövegeket ír ki, navigációs elem nélkül. Az esg/invoices.py 569–570. sora a figyelmeztetést fájlnévvel és hibaszöveggel együtt, szabad szövegként állítja elő, mutatóazonosító nélkül. Ez azt jelenti, hogy a megbízható hozzárendelés nem a felületen, hanem a feldolgozó válaszának strukturálásával oldható meg, ami backend-, API- és frontend-változtatást is igényel. Az 50 perces időkeret ezt a teljes láncot (hozzárendelési logika, szűrőállítás, görgetés, újrafuttatási próba) valószínűleg nem fedi le tartalékkal. A hatás (a hibakeresési idő csökkenése) csak feltételezés, nincs mérés. A hozzárendelési hiba kockázata a javaslatban már szerepel, és van rá kezelési mód (hiányzó mutatók nézete), de az ellenőrzése nem triviális.

</details>

<a id="4"></a>
### 4. A vállalat feldolgozása induljon külön megerősítéssel

Pont: **69** · Szerző: codex-1 · Becsült idő: 25 perc · **Megvalósítva**

**Probléma:** A versenycsomagot feldolgozó felhasználó ZIP kiválasztása után automatikusan elindítja az első vállalat feldolgozását; a vállalatválasztás módosítása is azonnal új feldolgozást indít. Több céget tartalmazó csomagnál így a felhasználó még a cégnév ellenőrzése előtt elindíthatja az időigényes OCR-feldolgozást.

**Javaslat:** ZIP kiválasztása után jelenjen meg a benne talált vállalatok listája és egy közérthető állapotjelzés, például „3 vállalat található”. A felhasználó válasszon vállalatot, majd a „Vállalat feldolgozása” gombbal indítsa el a feldolgozást; a választás önmagában ne indítsa el. Feldolgozás közben maradjon látható a kiválasztott vállalat neve és a jelenlegi „feldolgozása…” állapotjelzés. Ha nincs feldolgozható vállalat, vagy a feldolgozás hibát jelez, a meglévő hibaüzenet mutassa a következő lépést. Próba: egy három vállalatot tartalmazó ZIP kiválasztása után ellenőrizd, hogy még nem indul feldolgozás; válaszd ki a második vállalatot, indítsd el a gombbal, és figyeld meg, hogy a folyamatjelzés annak nevét mutatja. Sikerkritérium, hogy csak a gomb megnyomása indítja el a kiválasztott vállalat feldolgozását, és a hibaüzenet után újraindítható.

**Várható hatás:** A felhasználó ellenőrizheti a céget a feldolgozás előtt, és elkerülheti a nem kívánt OCR-futtatásokat. A megtakarított idő és a téves indítások csökkenése feltételezés, amelyet a többvállalatos próbával lehet ellenőrizni.

**Ráfordítás:** Kis felületi és eseménykezelési módosítás: a ZIP-betöltés utáni automatikus feldolgozás és a vállalatválasztásra kötött automatikus indítás megszüntetése, a gomb feliratának pontosítása, valamint a betöltési és hibajelzések útjának ellenőrzése. A meglévő feldolgozógomb újrahasználható. A becslés egyetlen kliensoldali folyamatra vonatkozik; a teljes regressziós ellenőrzés ideje attól függ, elérhető-e többvállalatos próba-ZIP.

**Kockázatok:** A külön indítás egy kattintással többet igényel az egyvállalatos csomagoknál. A vállalatválasztás után a feldolgozógomb aktív állapotát és a feldolgozási hiba utáni újrapróbálást helyesen kell kezelni.

**Ellenőrzés:** Próbáld ki egy háromvállalatos ZIP-pel: fájlválasztás után ellenőrizd, hogy nem indul kérés; válaszd ki a második céget, majd indítsd a feldolgozást. Figyeld meg, hogy kizárólag ekkor indul a kérés, a státusz a kiválasztott céget nevezi meg, és hiba után újraindítható. Ellenőrizd egy egyvállalatos csomaggal is, hogy az új indítási lépés egyértelmű.

<details><summary>Értékelés (claude-1, 69 pont)</summary>

A javaslat fő állítása, hogy a ZIP-betöltés és a vállalatválasztás automatikusan indítja a feldolgozást, a kódban ellenőrizhető: a loadArchive a sikeres vállalatlista-betöltés után meghívja a processCompany függvényt (static/app.js:152), a company-select change eseménye pedig szintén processCompany-t hív (static/app.js:439). A feldolgozógomb és a vállalatválasztó már létezik (static/index.html:44 és :48), a processCompany pedig a gomb submit eseményéből (static/app.js:437) is elérhető, így a külön indítás a meglévő elemekkel megvalósítható. A bejegyzés eredeti 111-es sora (static/app.js:111) a hibaüzenet kinyerését végzi, nem az automatikus indítást, tehát a hivatkozást javítani kell. A hatásra vonatkozó állítások (megtakarított OCR-idő, kevesebb téves indítás) nincsenek a repóban igazolva, csak feltételezések; az OCR-feldolgozás időigényessége a kliensoldali kódból nem látszik. A megvalósítás kicsi és a hibakezelés már kezeli az újrapróbálást (setBusy, showError), ezért a kivitelezés és az egyvállalatos ellenőrzés belefér a 25 percbe; a többvállalatos regressziós próba azonban függ attól, van-e elérhető próba-ZIP.

</details>

<a id="5"></a>
### 5. Az érvénytelen hiánypótló válasz javítható maradjon

Pont: **53** · Szerző: codex-1 · Becsült idő: 45 perc · **Megvalósítva**

**Probléma:** A versenycsomag feldolgozója hiányzó adatot próbál megadni a Hiánypótlás űrlapon. Ha például tört értéket ír egy egész számot váró mezőbe, az alkalmazás nem veszi fel az értéket a piszkozatba, de az „Alkalmazás” beküldése így is újrafuttatja a csomagot; az érvénytelen beírás eltűnhet, és nem világos, miért maradt hiányos az adat.

**Javaslat:** A válaszok alkalmazása előtt ellenőrizd az összes hiánypótló mezőt. Érvénytelen értéknél ne induljon újrafeldolgozás; a hibás mező maradjon szerkeszthető, kapjon közérthető, mezőhöz kötött hibaüzenetet, az űrlap pedig jelezze, hány válasz javítandó. Érvényesítéskor csak a helyes válaszok kerüljenek piszkozatba. A felhasználó a ZIP kiválasztása és a vállalat feldolgozása után megad egy hiányzó választ, majd az „Alkalmazás” művelettel frissíti az eredményt. Hiba esetén javítja a megjelölt mezőt, majd újra alkalmazza a válaszokat; siker esetén frissül az adatpont, és a hiányzó mezők száma ennek megfelelően csökken.

**Várható hatás:** Feltételezés: a mezőnél megjelenő hiba és a beküldés megállítása csökkenti a sikertelen hiánypótlási próbákat, és segít megőrizni a felhasználó beírását.

**Ráfordítás:** Szűk felületi módosítás: beküldés előtti mezőellenőrzés, mezőhöz kötött hibaüzenet, az érvénytelen beírás megőrzése és visszajelzés. A jelenlegi válaszkezelési logikát és az űrlap stílusait is össze kell hangolni vele.

**Kockázatok:** A böngésző natív űrlapellenőrzése és az alkalmazás saját hibaüzenetei eltérően viselkedhetnek, ezért a felhasználónak egyértelműen kell látnia, melyik mezőt javítsa. Beírt, de érvénytelen érték ne kerüljön a feldolgozási kérésbe.

**Ellenőrzés:** Próba: feldolgozz egy olyan csomagot, amelynél egy egész számot váró hiánypótló mező üres. Írj be tört értéket, majd válaszd a „Válaszok alkalmazása” műveletet. Sikerkritérium: a feldolgozás nem indul újra, a beírt érték megmarad, és a mező mellett megjelenik a javítás módja. Ezután adj meg egész számot és alkalmazd újra; a feldolgozás induljon el, az eredmény frissüljön, és a mező hibaüzenete tűnjön el.

<details><summary>Értékelés (claude-1, 53 pont)</summary>

A getDraftAnswers() valóban kihagyja az üres vagy böngésző szerint érvénytelen mezőket (static/app.js:299-306), ezt a bizonyíték pontosan leírja. A fő állítás viszont, hogy az „Alkalmazás” beküldése érvénytelen beírással is újrafuttatja a csomagot, a kódban nem igazolódik: az űrlap nem használ novalidate attribútumot (static/index.html:110), a gomb type="submit" (static/index.html:112), ezért a böngésző natív ellenőrzése érvénytelen number mezőnél (pl. tört érték egész mezőben, step="1") megakadályozza a submit eseményt. Így a submit kezelő (static/app.js:441-445) nem fut le, a feldolgozás nem indul újra, és a beírt érték sem tűnik el. A valódi hiány a gyenge visszajelzés: csak a böngésző buborékja jelzi a hibát, nincs mezőhöz kötött, a státuszsorban összesített hibaszám, és a hasPendingAnswers() (static/app.js:319-321) csak az export gombot tiltja, nem magyaráz. A javaslat tehát létező, kisebb hiányosságot old meg, nem a leírt hibát. A 45 perces keret elég egy szűk változtatásra, de a böngészős ellenőrzés és a natív/egyedi üzenetek összehangolása szorosan kötött. A hatás körülhatárolt, a kockázatok kezelhetők.

</details>

<a id="6"></a>
### 6. Egyértelmű figyelmeztetés, ha több azonos típusú Excel-táblázat található (a konfliktusos fájlok felsorolásával)

Pont: **72** · Szerző: claude-1 · Becsült idő: 35 perc · **Megvalósítva**

**Probléma:** Felhasználó: a versenyző vagy tesztelő, aki a cég ESG-mutatóit számoltatja a szervezői ZIP-ből. Feladat: a hulladék, létszám, ledolgozott órák és munkabalesetek táblázatokból a mutatók kiszámítása. Elakadás: ha ugyanolyan fejlécű táblázat két helyen szerepel (például két munkafüzetben vagy lapon), az esg/workbooks.py:63-66 kiveszi a táblázatot a feldolgozásból, és a :85 sor csak ennyit üzen: „Több X táblázat található. Adj meg egy forrást ehhez a mutatóhoz.” A felhasználó nem látja, melyik fájlok ütköznek, és azt sem, hol adhat meg „forrást”. A felületen nem találtam ilyen mezőt (a repóban a „forrást” szöveg csak ebben a sorban szerepel). A mutató emiatt hiányzik, és a felhasználó találgat. A hiány és a találgatás gyakorisága feltételezés, nem mért adat.

**Javaslat:** A _read_tables az ütköző táblázatok forrásait (fájl / lap, a :67 sorban már képzett source érték) gyűjtse listába, és a figyelmeztetés ezt mondja: „Több hulladék táblázat található: A.xlsx / Lap1; B.xlsx / Lap2. Hagyd a ZIP-ben csak a hivatalos fájlt, vagy a hiányzó mutatót add meg a hiánypótló kérdésnél, majd indítsd újra a feldolgozást.” Az ambiguous halmaz helyett név → források szótár kell, a figyelmeztetés ugyanabban a figyelmeztetéslistában jelenik meg. Új felületi elem nincs, a meglévő figyelmeztetéslista a visszajelzés, az elsődleges művelet a „Feldolgozás” újraindítása a javított ZIP-pel. Felhasználói út: első lépés a ZIP feltöltése és a cég kiválasztása, következő a feldolgozás, a befejezés jele az eredménynézet, ahol a konkrét ütközés neve és a teendő látszik. Ha a hiánypótló kérdés az adott mutatóra nincs (ezt az implementáció elején a QUESTIONS tartalmán kell ellenőrizni), a szöveg csak a fájl eltávolítását javasolja.

**Várható hatás:** Biztosabb feldolgozás: a felhasználó egy próbából tudja, melyik két fájl ütközik és mit kell tennie, ezért nem kell kézzel átnéznie a csomagot. Várhatóan gyorsabb a javítás (feltételezés, nem mért). Az eredményszámítás változatlan.

**Ráfordítás:** Kicsi: kb. 20 sor módosítás az esg/workbooks.py-ban és 1-2 teszt a tests/test_versenycsomag.py-ban. Bizonytalanság: a hiánypótló kérdések köre mutatónként eltérhet, ezért a javítási szöveget ehhez kell igazítani.

**Kockázatok:** Ha egy meglévő teszt vagy a frontend a régi figyelmeztetés pontos szövegére támaszkodik, azt frissíteni kell. Hosszú fájlnévlista zsúfolttá teheti a sort, ezért a lista legfeljebb 3 elemig menjen, utána „+N további”. A forrásnevek a ZIP-ből jönnek, ezért a megjelenítés maradjon szöveges (ne HTML).

**Ellenőrzés:** Életszerű próba: a 01 cég csomagjába másolj egy második, azonos fejlécű munkabalesetek.xlsx fájlt, töltsd fel, válaszd ki a céget, és indítsd a feldolgozást. Sikerkritérium: a figyelmeztetéslistában mindkét fájl neve és a teendő szerepel, az S01 hiányzik, a többi mutató változatlanul számolódik. A duplikált fájl törlése után a figyelmeztetés eltűnik, és az S01 megjelenik. Futtatás: python -m pytest tests/test_versenycsomag.py, várhatóan legfeljebb 1-2 perc.

<details><summary>Értékelés (codex-1, 72 pont)</summary>

A javaslat egy jól körülhatárolt feldolgozási problémát kezel: az ütköző táblázatok neve jelenleg nem kerül be a figyelmeztetésbe, noha a fájl/lap forrása már előáll. A figyelmeztetések az eredményben is megjelennek, ezért a felhasználó által látott tájékoztatás javítható új felületi elem nélkül. Az 35 perces keret valószínűleg elég a források megőrzésére, az üzenet módosítására és a célzott ellenőrzésre. A hatás egyetlen adatfeldolgozási esetre korlátozódik, és a hiánypótló kérdésre vonatkozó teendő csak a QUESTIONS ellenőrzése után állítható biztosan.

</details>

<a id="7"></a>
### 7. Eltérő referenciaértékek jelzése letöltés előtt

Pont: **74** · Szerző: codex-1 · Becsült idő: 45 perc · **Megvalósítva**

**Probléma:** A versenycsomagot feldolgozó felhasználó a hiánytalan és formailag érvényes JSON-t közvetlenül letöltheti akkor is, ha a referencia-összevetés eltérést jelez. A letöltési gombnál jelenleg nincs visszajelzés az eltérésekről, ezért a felhasználó könnyen ellenőrizetlen eredményt adhat le.

**Javaslat:** Ha van referencia és az összevetés eltérést jelez, a „JSON letöltése” gomb mellett jelenjen meg az eltérések száma és az „Ellenőrizd az eltéréseket” elsődleges művelet. Ez az „Eltér a mintától” szűrőre állítva a táblázathoz görgessen. A felhasználó ezután ellenőrizheti az értékeket és a forrásokat, szükség esetén javíthatja a hiánypótló válaszokat, majd újra feldolgozhatja a csomagot; a letöltés továbbra is elérhető marad, de az eltérések számát és a mégis letöltésre szolgáló „Letöltés eltérések mellett” műveletet egyértelműen jelezze. Első lépésként a felhasználó ZIP-et választ és feldolgozza a céget; a befejezést az eltérések ellenőrzése és a letöltött JSON jelzi. Ha nincs referencia, ne jelenjen meg eltérésre utaló felületi elem; ha a javítás után is van eltérés, az újraszámolt darabszám maradjon látható. Próba: dolgozz fel olyan mintacsomagot, amelyben a referencia-összevetés legalább egy eltérést talál. Sikerkritérium, hogy a letöltés előtt látható az eltérések száma, az ellenőrző művelet az eltérő sorokra szűr, és ellenőrzés után a felhasználó egyértelmű visszajelzéssel letöltheti a JSON-t.

**Várható hatás:** Feltételezés: az eltérések letöltés előtti kiemelése csökkenti a figyelmetlen leadások esélyét, és az ellenőrző művelet lerövidíti az eltérő mezők megkeresését. A jelzés a felhasználóra bízza, hogy az eltérés szándékos-e; nem akadályozza a letöltést.

**Ráfordítás:** Közepes: a meglévő összevetési adatokból kell eltérésszámot megjeleníteni, az ellenőrző műveletet a táblázatszűrőhöz kapcsolni, és az eltérés melletti letöltés visszajelzését kialakítani. A felület és az exportfolyamat ellenőrzése némi bizonytalanságot ad, mert a jelenlegi tesztek és böngészős próba részletei nem ismertek.

**Kockázatok:** A figyelmeztetés plusz lépésnek tűnhet akkor is, ha a felhasználó tudatosan fogadja el az eltérést. Az eltérésszám csak elérhető referencia esetén értelmezhető; a felületnek különbséget kell tennie az eltérés hiánya és a referencia hiánya között.

**Ellenőrzés:** Teszteld érvényes és hiánytalan, de legalább egy referenciaeltérést tartalmazó csomaggal: ellenőrizd, hogy a darabszám megjelenik, az ellenőrző művelet az eltérő mezőkre szűr, és az eltérés melletti letöltés működik. Ismételd meg eltérés nélküli, illetve referencia nélküli csomaggal, és ellenőrizd, hogy egyik esetben sem jelenik meg félrevezető figyelmeztetés.

<details><summary>Értékelés (claude-1, 74 pont)</summary>

A javaslat fő állításait a repó megerősíti. A letöltés gomb engedélyezése a static/app.js 335. sorában csak a függő válaszoktól, az érvénytelen formátumtól és a hiányos kitöltéstől függ, az eltérés nem szerepel a feltételek között. A renderTable (static/app.js 351. sor) már kezeli az eltérés szerinti szűrést a verification.mismatches adatokból, a szűrőopció a static/index.html 132. sorában látható. A backend az összevetést csak referencia esetén végzi el (app.py 100. sor), így a „nincs referencia” eset már most is különálló (verification null). A hatás egy körülhatárolt felületi terület (letöltési visszajelzés), ezért közepes. A kivitelezés a meglévő adatokra épül, így 45 percben valószínűleg belefér, de a böngészős ellenőrzés nem része a repó automatizált teszteinek (a tests/test_versenycsomag.py csak a backendet fedi le), ezért a verifikáció kézi. A kockázat alacsony: a letöltés nem tiltódik, a változás visszavonható.

</details>

<a id="8"></a>
### 8. Hiányzó fejlécek megnevezése a „Hiányzik a(z) … táblázat” figyelmeztetésben

Pont: **72** · Szerző: claude-1 · Becsült idő: 60 perc

**Probléma:** Felhasználó: a versenyző vagy tesztelő, aki a cég Excel-táblázataiból (hulladék, létszám, ledolgozott órák, munkabalesetek) számoltatja a mutatókat. Feladat: a táblázat megtalálása és a mutatók kiszámítása a szervezői ZIP-ből. Jelenlegi elakadás: ha egy táblázat fejlécsora nem egyezik a várt oszlopnevekkel (például a „Képzési órák 2025” oszlop 2026-ra van átírva, vagy a „Havi bruttó alapbér (Ft)” „(Ft)” nélkül szerepel), az esg/workbooks.py:86-87 csak ezt írja ki: „Hiányzik a(z) létszám táblázat vagy a várt oszlopfejléc.” A sor nem mondja meg, melyik fejléc hiányzik, és melyik fájlban/lapon találta a program a legközelebbi táblázatot. A felhasználó a teljes fejlécsort végignézve találgat. Az, hogy ez gyakori hiba, feltételezés, nem mért adat. A figyelmeztetés a static/app.js:244 listában jelenik meg, így a felületen már most is látható.

**Javaslat:** A _read_tables a fejlécsor-keresés során (workbooks.py:51-59, első 20 sor) táblázatnevenként nyilvántartja azt a fájl/lap/sor jelöltet, amelyen a legtöbb fejléc egyezett, és a hiányzó fejléceket (a HEADERS-beli eredeti szöveggel). A 86-87. sor ezt használja, ha nincs teljes találat: „Hiányzik a(z) létszám táblázat. Legközelebbi találat: A.xlsx / Lap1, hiányzó fejlécek: Képzési órák 2025.” Ha nincs legalább egy egyező fejléc, marad a jelenlegi szöveg. Ez a meglévő figyelmeztetéslistában jelenik meg, nincs új felületi elem. Elsődleges művelet: a fejléc javítása az Excelben, majd a meglévő „Feldolgozás” gomb (static/index.html:48) újranyomása a javított ZIP-pel. Felhasználói út: első lépés a ZIP tallózása és a cég kiválasztása, következő a feldolgozás, a befejezés jele az eredménynézet figyelmeztetéslistája. Hiba esetén a figyelmeztetés megnevezi a hiányzó fejlécet, a lépés pedig a fejlécsor javítása. Várható haszon (feltételezés): gyorsabb hibaelhárítás, kevesebb találgatás a fejlécek miatt.

**Várható hatás:** Feltételezés: a versenyző a hiányzó fejléc nevét a figyelmeztetésből közvetlenül látja, ezért a javítás kevesebb próbálkozást igényel. Az érintett mutatók (például M01–M10, J01–J06, S01–S04) a teljes táblázat hiányában nem számolódnak, ezért a pontos üzenet a hiánypótlási határidő előtti kiesés elkerülését segíti. A tényleges gyakoriságot és az időmegtakarítást nem mértem.

**Ráfordítás:** Közepes. A workbooks.py egyetlen függvénye (_read_tables) módosul, plusz egy új tesztet kell írni a tests/test_versenycsomag.py-ba, openpyxl-lel generált, a mintacsomagtól független xlsx-fájllal. A mintacsomag-teszt (MKIK_TEST_PACKAGE) nem szükséges az alap ellenőrzéshez. Ha a legjobb jelölt kiválasztása részletesebb szabályt igényel, az a becslés felső határa.

**Kockázatok:** Több, hasonló fejlécű jelölt esetén a „legközelebbi találat” félrevezető lehet. Ezt úgy kezelem, hogy csak akkor adom meg a jelöltet, ha a fejlécek legalább fele egyezik. A módosítás nem érinti a találati logikát (az ambiguous és tables ágak változatlanok), ezért a mutatók számítása nem változik. Regressziós kockázat csekély, de a meglévő teszt nem fedi le a figyelmeztetés szövegét, ezért új tesztet kell írni.

**Ellenőrzés:** Próba: készíts egy minimális xlsx-et az openpyxl-lel a létszám táblázat minden fejlécével, de a „Képzési órák 2025” oszlopot „Képzési órák 2026” névre állítva, és futtasd a compute_workbook_metrics-et ezzel a fájllal. Sikerkritérium: a figyelmeztetések között szerepel a „Képzési órák 2025” hiányzó fejléc és a fájl/lap neve, a létszám-mutatók (M01–M10, J01–J06) nem jelennek meg az értékek között. Második eset: egy fájl, amelyben nincs egyetlen egyező fejléc sem, a régi szöveget kell kapni. A tesztek a python -m unittest discover -s tests paranccsal futnak; az alap teszt néhány másodperc alatt lefut.

<details><summary>Értékelés (codex-1, 72 pont)</summary>

Az ötlet egy jól körülhatárolt hibakeresési akadályt kezel: a jelenlegi kód a kötelező fejlécek pontos egyezését keresi, de sikertelenség esetén csak általános figyelmeztetést ad. A legjobb részleges egyezés és a hiányzó fejlécek megnevezése érdemben segítheti a javítást, de a gyakoriság és az időmegtakarítás nincs mérve, ezért a hatás közepes. A meglévő feldolgozási ciklusba illeszkedik, és a megadott időben valószínűleg megvalósítható; a több hasonló jelölt miatt a „legközelebbi” találat félrevezető lehet, ezért a küszöb és a tesztesetek fontosak.

</details>

<a id="9"></a>
### 9. A formátumhibák vezessenek az érintett adatponthoz

Pont: **70** · Szerző: codex-1 · Becsült idő: 35 perc

**Probléma:** A versenycsomagot feldolgozó felhasználó a „Kimenet ellenőrzése” részen szöveges formátumhibákat lát, például „E08: a várt típus szám”. A hiba nem navigál az érintett mezőhöz, ezért a felhasználónak a hosszú táblázatban kell megkeresnie, hol ellenőrizze az adatot.

**Javaslat:** A mezőkódot tartalmazó formátumhibák jelenjenek meg kattintható „Érintett adatpont megnyitása” művelettel. Aktiválásakor a táblázat állítsa be a mezőkód szerinti keresést, válassza a „Minden állapot” szűrőt, görgessen a megfelelő sorhoz, és tegye azt rövid időre vizuálisan kiemeltté. Az ismeretlen mezőkódot vagy általános formátumhibát tartalmazó hibák maradjanak olvasható szövegek, ne kapjanak használhatatlan hivatkozást. A felhasználó ZIP kiválasztásával és a vállalat feldolgozásával kezd; ezután a hiba mellett megnyitja az érintett adatpontot, ellenőrzi a forrást, és javított csomaggal vagy hiánypótló válasszal újrafuttatja a feldolgozást. A kész állapotot az jelzi, ha a formátumhiba eltűnik és a kimenet letölthetővé válik. Próba: egy hibás típusú E08 értéket tartalmazó mintacsomag feldolgozásakor válaszd ki az E08 hibaműveletét. Siker, ha a táblázat az E08 sort mutatja, a forrás ellenőrizhető, és javítás után az E08-hoz tartozó hiba eltűnik.

**Várható hatás:** A feltételezés szerint gyorsabbá teszi a hibás kimenet javítását: a felhasználónak nem kell kézzel egyeztetnie a hibaüzenet kódját a teljes táblázattal.

**Ráfordítás:** Korlátozott felületi módosítás az ellenőrzési listában és a táblázat állapotkezelésében; a hibaszövegből megbízható kódkinyerést kell kezelni, és egy életszerű hibás csomaggal végig kell próbálni az útvonalat. Az időbecslés a megvalósítást és a várható ellenőrzést is tartalmazza; a sor kiemelésének megjelenítése némi bizonytalanságot ad hozzá.

**Kockázatok:** A hibaszöveg formátumának vagy a kódjának változása megtörheti a navigációt. Csak a mezőazonosítót biztonságosan felismerő hibák kapjanak műveletet; a többi hiba maradjon megjelenítve.

**Ellenőrzés:** Futtass egy mintacsomagot, amelyben az E08 értéke hibás típusú. Ellenőrizd, hogy a formátumhibán lévő művelet a táblázathoz görget, E08-ra keres, kikapcsolja az esetleg kizáró szűrőt, és láthatóan kiemeli a sort. Javított bemenettel futtasd újra a feldolgozást; siker, ha a hiba eltűnik és a kimenet letölthetővé válik. Általános vagy ismeretlen kódú hibánál ellenőrizd, hogy a szöveg továbbra is látható, de nem kínál hibás navigációt.

<details><summary>Értékelés (claude-1, 70 pont)</summary>

A két hivatkozott bizonyíték a snapshotban ellenőrizhető: a static/app.js 216–217. sora a validation.errors listaelemeit szövegként rendereli, az esg/formatum.py 55–68. sora pedig a mezőkódot szövegprefixként tartalmazó hibaüzeneteket állítja elő (pl. „{code}: a várt típus …”). Az E08 valóban mezőazonosító az esg/config/mezok.json 91. sorában, a táblázat szűrője és keresése (static/app.js 351–364, static/index.html 130) pedig a jelenlegi állapotot megerősíti, így a „Minden állapot” szűrő és a mezőkódra keresés alapja létezik. A javaslat ugyanakkor a táblázat kiemelését, görgetését és a keresőmező állapotának visszaállítását új kódként igényli, mert a metricRow nem ad sorazonosítót. Az eredmény szűk, de valós javulás egy körülhatárolt hibakezelési útvonalon, ezért a hatás közepes. A 35 perc a szövegből kódot kinyerő, biztonságos megoldás, a tesztelés és a kiemelés együtt szoros.

</details>

<a id="10"></a>
### 10. A szkennelt számlák PDF-ből is feldolgozhatók legyenek

Pont: **57** · Szerző: codex-1 · Becsült idő: 180 perc

**Probléma:** A versenycsomagot feldolgozó felhasználó egy képként mentett, szkennelt PDF-számlánál jelenleg azt az üzenetet kapja, hogy exportálja az oldalakat képként. Emiatt a PDF-et külön át kell alakítania és újra be kell csomagolnia, holott az alkalmazás már képes képfájlok OCR-feldolgozására.

**Javaslat:** Az alkalmazás ismerje fel a szövegréteg nélküli PDF-oldalakat, alakítsa azokat képpé, majd a meglévő OCR-folyamattal olvassa be őket. A feldolgozás maradjon a helyi gépen; korlátozza az oldalak számát és felbontását, és sikertelen OCR esetén a fájlnév mellett közölje, melyik oldal olvasása nem sikerült, valamint kérje a felhasználótól jobb minőségű vagy képfájlként feltöltött dokumentumot. A felhasználó a ZIP kiválasztásával és a vállalat feldolgozásával kezd; a jelzéseknél ellenőrzi a számlát és a létrejött mutatót, majd szükség esetén jobb szkennelt változattal újrafuttatja a csomagot. Példapróba: tölts fel egy szövegréteg nélküli villanyszámla-PDF-et tartalmazó csomagot. Sikerkritérium, hogy a feldolgozás a PDF oldalait OCR-ezi, az E01 érték forrásaként a PDF-et mutatja, hibás vagy olvashatatlan oldal esetén pedig javítható, fájlhoz kötött jelzést ad.

**Várható hatás:** A felhasználónak nem kell külön képekre bontania a szkennelt számlát, és az ilyen dokumentumokból származó energiaadatok is bekerülhetnek a feldolgozásba. A kevesebb kézi átalakítás várható előny; ezt a valós versenycsomagokkal kell megerősíteni.

**Ráfordítás:** Közepes vagy nagy munka: PDF-oldalak képpé alakításához függőség vagy helyi eszköz kell, amit a Docker- és helyi futtatási útvonalakon is be kell állítani. Az OCR-oldalankénti hibakezelést és a lassú vagy túl nagy PDF-ek korlátozását is meg kell oldani.

**Kockázatok:** A többoldalas vagy nagy felbontású PDF-ek növelhetik a feldolgozási időt és memóriahasználatot. Az OCR hibás értéket olvashat ki, ezért az eredményt a forrás megjelenítésével és a meglévő validációval kell ellenőrizhetővé tenni. A különböző rendszereken eltérhet a PDF-renderelő telepítése.

**Ellenőrzés:** Automatizált próba: szövegréteg nélküli PDF villanyszámlával ellenőrizd az OCR-rel kinyert E01 értéket, a forrásmegjelölést és az OCR-hiba fájlhoz kötését; futtasd a meglévő teszteket is. Kézi próba: teljesítsd a leírt ZIP-es folyamatot valódi vagy életszerű szkennelt számlával, majd egy szándékosan olvashatatlan oldallal.

<details><summary>Értékelés (claude-1, 57 pont)</summary>

A kódban ellenőrizhető a fő állítás: az esg/invoices.py 521–528. sorában a szövegréteg nélküli PDF (kevesebb mint 50 karakter kinyert szöveg) esetén a rendszer hibát ad, amely képként való exportálást kér, miközben a képfájlokra már van OCR-útvonal (533–540. sor). A Dockerfile 7. sora csak a tesseract csomagokat telepíti, PDF-renderelő nincs benne, és a requirements.txt-ben sem találtam pdf2image, pypdfium vagy PyMuPDF jellegű csomagot. Ez tehát bizonyítja, hogy a renderelés jelenleg nem része a folyamatnak. A szkennelt számlák gyakoriságáról szóló állítás viszont csak feltételezés, a versenycsomagok ismerete nélkül nem igazolt. A hatás egy körülhatárolt területen mérhető: a kézi átalakítás kiváltása. A 180 perc reális, de szűk: renderelő függőség kiválasztása, Docker és helyi telepítés, oldal- és felbontáskorlátok, oldalankénti hibakezelés és tesztek együtt feszíthetik az időkeretet. A fő kockázat (eltérő renderelő telepítés, lassú vagy memóriaigényes PDF-ek, téves OCR) kezelhető a limitekkel és a forrás-megjelöléssel.

</details>

<a id="11"></a>
### 11. A kihagyott ismétlődő számlák kapjanak ellenőrizhető jelzést

Pont: **72** · Szerző: codex-1 · Becsült idő: 25 perc

**Probléma:** A versenycsomagot feldolgozó felhasználó azonos számlaszámú dokumentumoknál nem látja, hogy az alkalmazás az egyiket kihagyta. Ha a két fájl tartalma eltér, a kimaradó számla módosíthatja a számított mutatót, miközben nincs jelzés a forrás ellenőrzésére.

**Javaslat:** Ha egy újabb feldolgozható számla számlaszáma már szerepel az adott cég dokumentumai között, az alkalmazás hagyja ki a második példányt a számításból, és adjon fájlnévhez kötött jelzést: „Ismétlődő számlaszám: ezt a fájlt kihagytuk. Ellenőrizd, hogy azonos-e a korábban feldolgozott számlával.” A jelzés mellett jelenjen meg a korábbi fájl neve is, ha ismert. A ZIP kiválasztása és a vállalat feldolgozása után a felhasználó ellenőrzi a jelzést, összeveti a két fájlt, és ha az egyik nem duplikátum, javított ZIP-pel újrafuttatja a feldolgozást. Sikert a jelzés eltűnése és az ellenőrzött számlákból újraszámolt mutató jelzi. Ha a számlaszám hiányzik, a meglévő feldolgozás maradjon érvényben, mert nincs megbízható alap az ismétlődés megállapításához.

**Várható hatás:** Biztonságosabbá teheti a számlákból számolt energia- és kibocsátási mutatókat azzal, hogy a felhasználó észreveszi a csendben kihagyott dokumentumokat. A hibás vagy eltérő tartalmú ismétlődések előfordulása és az ebből eredő haszon feltételezés, amelyet példacsomaggal kell ellenőrizni.

**Ráfordítás:** Korlátozott változtatás az ismétlődést felismerő számlafeldolgozási ágon, a korábbi fájlnév megőrzésével és egy figyelmeztetéssel; a felületen a már megjelenített feldolgozási jelzésekhez nem kell új kezelőfelület. Az ellenőrzési munka fő bizonytalansága, hogy a számlaszám-ütközés valódi duplikátumot és eltérő tartalmú dokumentumot is jelenthet.

**Kockázatok:** A számlaszámok nem feltétlenül egyediek szolgáltatónként, ezért két külön szolgáltató azonos számlaszáma téves jelzést eredményezhet, és az elsőként feldolgozott fájl kiválasztása befolyásolhatja a számítást. A figyelmeztetésnek ezért mindkét fájlt meg kell neveznie, és nem állíthatja biztosan, hogy az egyik hibás.

**Ellenőrzés:** Próba: dolgozz fel olyan mintacsomagot, amely egy cégnél két eltérő tartalmú villanyszámlát tartalmaz azonos számlaszámmal. Sikerkritérium, hogy a második fájl kihagyása látható, mindkét fájlnév ellenőrizhető, a számítás nem adja össze kétszer ugyanazt a számlaszámot, és az egyik fájl eltávolítása vagy javítása után újrafuttatva frissül a mutató és megszűnik a figyelmeztetés.

<details><summary>Értékelés (claude-1, 72 pont)</summary>

A kódban a számlafeldolgozás `seen_invoices` halmazzal követi a már feldolgozott számlaszámokat (esg/invoices.py:493). Ha egy újabb számla száma már szerepel benne, a 547. sor feltétele nem engedi a `bills` listához adni, és a 549–550. sor sem tesz mást. Az ág nem ad figyelmeztetést, tehát az ismétlődés valóban csendben marad ki, ahogy az ötlet állítja. A javaslat kis, körülhatárolt változtatás, mert a `warnings` lista már létezik és a feldolgozási jelzések is ezen futnak. Az értékelés közvetlenül ellenőrizhető a kódsorokkal. A mutatóra gyakorolt hatás, és az, hogy a valódi duplikátumok vagy eltérő tartalmú számlák aránya mekkora, nincs mérve, ezért a hatás közepes (3). A kockázat kezelhető, mert a figyelmeztetés nem állítja biztosan, hogy az egyik fájl hibás, de két különböző szolgáltató azonos számlaszáma téves jelzést adhat, és a sorrendtől függő kiválasztás (sorted(files.items())) befolyásolhatja az eredményt. Ezt csak mintacsomaggal lehet ellenőrizni, ezért a kockázat 3.

</details>

<a id="12"></a>
### 12. Figyelmeztetés a nem azonosítható PDF/képfájlokra (ne tűnjenek el némán a számításból)

Pont: **75** · Szerző: claude-1 · Becsült idő: 25 perc

**Probléma:** Felhasználó: a versenyző vagy tesztelő, aki a szervezői ZIP-ből számoltatja az energia- és kibocsátási mutatókat. Feladat: az összes számla és üzemanyag-kivonat beszámítása az E01–E11, G01–G04 és V01 mezőkbe. Jelenlegi elakadás: az esg/invoices.py:496-553 ciklusában, ha egy PDF vagy kép sem a számlatípus-felismerésre (utility_kind, :78-91), sem az üzemanyag-kivonat feltételre (:519, :530) nem illeszkedik, akkor sem a `if kind`, sem az `elif card` ág nem fut le. A fájl hiba és figyelmeztetés nélkül kimarad. Például egy „szamla_2025_03.pdf”, amelynek fejlécében nincs a várt kulcsszó, csendben hiányzik az összegből. A mutató kisebb lesz, a felület semmit nem jelez. Ez a hiba gyakorisága feltételezés, nem mért adat.

**Javaslat:** A compute_invoice_metrics-ben az `if kind … elif card …` blokk után egy `else` ág (kb. 3 sor) a fájlt a warnings listába teszi: „{filename} – A dokumentum típusa nem azonosítható (nem villamos, földgáz, távhő, víz, PB-gáz számla vagy üzemanyag-kivonat), ezért nem került a számításba. Ha számla, nevezd át a fájlt a típus nevével (pl. villamos_2025_03.pdf), és töltsd fel újra.” A szöveg csak figyelmeztetés, az értékeket nem változtatja. Új felületi elem nincs: a meglévő figyelmeztetéslista (static/app.js) a látható visszajelzés. Elsődleges művelet: a fájl átnevezése, majd a meglévő „Feldolgozás” gomb újranyomása. Felhasználói út: első lépés a ZIP tallózása és a cég kiválasztása, következő a Feldolgozás, a befejezés jele az eredménynézet. A figyelmeztetéslistában a kimaradt fájl neve és a javítási lépés látszik. Ha a fájl valóban nem számla (pl. szabályzat), a figyelmeztetés tájékoztató jellegű, és az `unavailable` halmazt nem érinti.

**Várható hatás:** Biztosabb feldolgozás: a kimaradó fájl eddig nem látszott, most a felhasználó egy pillantással látja, mi maradt ki, és kevesebbet találgat. A haszon feltételezés: gyorsabb hibaelhárítás, kevesebb észrevétlenül alulszámolt mutató.

**Ráfordítás:** Kb. 3 sor kód az invoices.py-ban és 1–2 új teszt a tests/test_versenycsomag.py-ban. Bizonytalanság: ellenőrizni kell, hogy a meglévő tesztcsomagok nem tartalmaznak-e szándékosan figyelmen kívül hagyott PDF-et, mert az új figyelmeztetés a várt listákat érintheti. Becslés: kb. 25 perc a teszt futásával együtt.

**Kockázatok:** Zaj: ha a cégmappa szándékosan tartalmaz nem számla jellegű PDF-et (pl. szabályzat), felesleges figyelmeztetés jelenhet meg; ezt a tájékoztató szöveg enyhíti. Meglévő tesztek várt figyelmeztetéslistája módosulhat. A felismerés kulcsszavainak bővítése nem része az ötletnek.

**Ellenőrzés:** Életszerű próba: tesztcsomagban egy cég mappájába „szamla_2025_03.pdf” kerül, amelynek szövege (≥50 karakter) nem tartalmazza a felismerési kulcsszavakat, mellette a többi szabályos számla. Jelenleg nincs figyelmeztetés, és az érték alulszámolt. A javítás után a figyelmeztetések közt szerepel a fájl neve és az átnevezési útmutató, az értékek és az `unavailable` változatlanok. Sikerkritérium: egy új pytest ellenőrzi a figyelmeztetés meglétét, a teljes meglévő tesztcsomag (`python -I -m pytest`) pedig zölden lefut, vagy a módosult várt listák indokoltan frissülnek.

<details><summary>Értékelés (codex-1, 75 pont)</summary>

Az ötlet egy jól körülhatárolt, valós hibát kezel: a feldolgozás végén csak felismert számla- és üzemanyag-kivonatfájlok kapnak további kezelést, az ismeretlen típusú dokumentum pedig figyelmeztetés nélkül kimaradhat. Egy figyelmeztető ág olcsó változtatás, és a felület már megjeleníti a figyelmeztetéseket. A hatás közvetlen, de szűk: nem javítja a felismerést vagy az alulszámítást, csak láthatóvá teszi a kimaradást. A zajkockázat valós, mivel a cégmappában szándékosan is lehetnek nem számla jellegű PDF-ek vagy képek.

</details>

<a id="13"></a>
### 13. Az éves számlafedezet hiányzó szélei is kapjanak jelzést

Pont: **68** · Szerző: codex-1 · Becsült idő: 90 perc

**Probléma:** A versenycsomagot feldolgozó felhasználó a közüzemi számlákból számított éves értékeket ellenőrzi, de a jelenlegi feldolgozás csak két egymást követő számla közötti rést keresi. Ha az első számla későn kezdődik, az utolsó korán ér véget, vagy csak egyetlen számla van, a lefedetlen év eleje vagy vége nem feltétlenül kap jelzést, ezért a felhasználó hiányos éves adatot hihet teljesnek.

**Javaslat:** A feldolgozás vizsgálja meg az egyes mérőórák számlafedezetét a naptári év teljes időszakához képest. Jelezze a mérőórához és a közüzemi típushoz kötve a számla nélküli év elejét, végét és a teljesen hiányzó éves fedezetet; a meglévő köztesrés-jelzéseket is tartsa meg. A jelzés mondja meg az érintett dátumtartományt, és közölje, hogy a mennyiség kézi ellenőrzést igényel. A felhasználó ZIP kiválasztásával és a vállalat feldolgozásával kezd, majd átnézi a „Jelzések” részt és ellenőrzi a megnevezett számlafedezeti időszakot; hiányzó számlát pótolhat a csomagban, vagy ellenőrzött adatot adhat meg a Hiánypótlás felületén, majd újra alkalmazhatja a válaszokat. A feldolgozás újrafuttatása után a jelzés eltűnése vagy a továbbra is hiányzó időszak egyértelmű, dátumos jelzése mutatja az eredményt. Próba: dolgozz fel egy 2025-ös csomagot, amely egy mérőhöz csak március–november közötti számlákat tartalmaz. Sikerkritérium, hogy a január–februári és decemberi fedezetlenség megjelenik dátumos jelzésként; teljes éves számlafedezetnél ezek a jelzések nem jelennek meg.

**Várható hatás:** Feltételezés: az éves fedezeti szélek jelzése segíthet a felhasználónak észrevenni a hiányos számlasort, mielőtt elfogadja az éves mutatót. A jelzés a számlák ellenőrzését célzottabbá teheti.

**Ráfordítás:** Korlátozott módosítás az éves időszak számlafedezetének vizsgálatához, a mérőnkénti állapot és a felhasználói jelzés átvezetésével; az év eleji, év végi, teljesen hiányzó és meglévő köztes réseket külön kell kezelni. A próba időigénye a meglévő tesztfuttatási környezettől függ.

**Kockázatok:** A számla időszaka önmagában nem feltétlenül igazolja a folyamatos éves fogyasztást; eltérő számlázási rend vagy mérőazonosítás téves hiányjelzést okozhat. Az éves időszakot átfedő számláknál a már meglévő időarányosítás szabályait kell követni.

**Ellenőrzés:** Valódi vagy tesztadatként összeállított, egy mérőhöz tartozó 2025-ös csomagon ellenőrizd a március–novemberi számlák esetét: jelenjen meg a január 1.–február 28. és a december 1.–31. közötti hiány dátummal és közüzemi típussal. Egész éves, egymást lefedő számlasor feldolgozásakor ne jelenjen meg szélső hiányra vonatkozó jelzés; teljesen hiányzó éves számlasornál a felhasználó kapjon egyértelmű jelzést.

<details><summary>Értékelés (claude-1, 68 pont)</summary>

A javaslat fő állítása, hogy a jelenlegi logika csak két egymást követő számla közötti rést vizsgál, a kódban igazolható: az esg/invoices.py 223–226. sorában a párokra futó ciklus az egyetlen hiányzószámla-ellenőrzés, és nincs külön vizsgálat az év elejére vagy végére. A 201–202. sor a tárgyévet nem érintő számlákat egyszerűen kihagyja, így a Mart–november közötti számlasor nem kap jelzést. A jelzés formátuma (dátumtartomány + „kézi ellenőrzést igényel”) a 238. sorban már létezik, ezért a bővítés ugyanebbe a mintába illeszthető. A felhasználói haszon és a „Hiánypótlás” munkafolyamat hatása azonban feltételezés: a felület csak a kérdéses mezők válaszait kezeli (static/app.js 262–272. sor), a számlapótlást a szerveroldal végezné, amely a csomagban nem szerepelt. Az egész éves hiányzó fedezet (teljesen hiányzó mérő) a jelenlegi függvényből nem észlelhető, mert a függvény csak a csomagban szereplő mérőket látja; ehhez külön mérőlista vagy a cégadatok forrása kellene. A szerkesztési költség kicsi, a kockázat (téves hiányjelzés új vagy megszűnt mérőnél) ellenőrzéssel kezelhető.

</details>

<a id="14"></a>
### 14. Figyelmeztetés, ha ugyanaz a számla kétszer szerepel a ZIP-ben (ne tűnjön el némán)

Pont: **75** · Szerző: claude-1 · Becsült idő: 40 perc

**Probléma:** Felhasználó: a versenyző vagy tesztelő, aki a szervezői ZIP-ből számoltatja az energia-mutatókat (E01–E04). Feladat: minden villamos-, gáz-, távhő- és víznémű számla beszámítása egyszer. Jelenlegi elakadás: ha ugyanaz a számla két fájlban van (például „villamos_2025_03.pdf” és „villamos_2025_03 (2).pdf”), az esg/invoices.py:547-550 a másodikat csendben kihagyja. A `seen_invoices` halmaz csak a számlaszámot tárolja, és az ág nem ad figyelmeztetést. A felhasználó nem tudja, hogy a mutató egyszer számolt-e, és melyik példányt vette figyelembe. Ez a gyakoriság feltételezés, nem mért adat. A tesztek között nincs ilyen eset (tests/test_versenycsomag.py:58-140).

**Javaslat:** A `seen_invoices` halmaz helyett szótár kell: számlaszám → először feldolgozott fájlnév. Ismétlődő számlaszámnál a számítás változatlan marad (a második példány továbbra sem kerül be), de a `warnings` listába bekerül: „{filename} – Ez a számla ({szám}) már szerepel itt: {első fájl}. A másolatot nem számoltuk újra. Ha a két fájl valójában különböző számla, ellenőrizd a számlaszámot.” Felületi elem nincs: a meglévő figyelmeztetéslista (static/app.js) a látható visszajelzés. Elsődleges művelet: a felesleges másolat törlése a ZIP-ből, majd a meglévő „Feldolgozás” gomb újranyomása. Felhasználói út: első lépés a ZIP tallózása és a cég kiválasztása, következő a Feldolgozás, a befejezés jele az eredménynézet figyelmeztetéslistája, ahol a kihagyott fájl neve és a teendő látszik. Ha a másolatot nem töröli, a figyelmeztetés marad, a mutató pedig nem változik.

**Várható hatás:** Várható haszon (feltételezés, nem mért adat): a csendes kihagyás láthatóvá válik, így a felhasználó egyszerűen ellenőrizheti, hogy a mutató egyszer számolt-e. A számítás nem változik.

**Ráfordítás:** Kicsi: kb. 6 sor változás az invoices.py-ban (a halmaz szótárrá alakítása és egy figyelmeztetés). Egy teszt is kell, amely a mintacsomagból egy villamos számlát duplázva ellenőrzi a figyelmeztetést és az érték változatlanságát. Nagyobb munka nincs.

**Kockázatok:** Két különböző számla azonos számlaszámmal: a figyelmeztetés téves lehet, a kihagyás pedig továbbra is a régi viselkedést követi. Ezért a szöveg ellenőrzést kér, és a számítási logika nem változik. A figyelmeztetéslista hosszabb lehet nagy csomagoknál.

**Ellenőrzés:** Nem futtattam (read-only feladat). Tervezett próba: a mintacsomag (MKIK_TEST_PACKAGE) egyik villamos számlájának másolata új néven a ZIP-be. Elvárt eredmény: (1) a figyelmeztetéslistában megjelenik a másolat neve és az eredeti neve; (2) az E01 érték egyezik a másolat nélküli futtatással. Sikerkritérium: mindkét feltétel teljesül.

<details><summary>Értékelés (codex-1, 75 pont)</summary>

A javaslat egy jól körülhatárolt, felhasználó számára láthatatlan hibát tesz észrevehetővé, miközben megtartja a jelenlegi számítási viselkedést. A kódrészlet alátámasztja, hogy az ismétlődő, nem üres számlaszámú számlát kihagyja, de nem igazolja az állítás minden részletét: például a figyelmeztetéslista megjelenítését nem vizsgáltam. A 40 perc várhatóan elegendő a kis kódmódosításhoz és célzott teszthez. A téves duplikáció kockázata megmarad, ezért indokolt a figyelmeztetésben ellenőrzést kérni.

</details>

<a id="15"></a>
### 15. A flottalistán nem szereplő járműveket rendszám szerint lehessen ellenőrizni

Pont: **60** · Szerző: codex-1 · Becsült idő: 90 perc

**Probléma:** A versenycsomagot feldolgozó felhasználó az üzemanyagkivonat feldolgozása után csak azt látja, hány olyan jármű szerepel a kivonatban, amely nincs benne az év végi flottalistában. A konkrét rendszámok és a hozzájuk tartozó forrásfájlok nélkül nehéz megállapítania, hogy adateltérésről, évközi járműcseréről vagy téves tranzakcióról van-e szó.

**Javaslat:** A „Jármű nincs az év végi flottalistán” jelzés sorolja fel az érintett rendszámokat, és mindegyik mellett mutassa meg a tranzakciót tartalmazó fájl nevét, ha ismert. Az elsődleges művelet legyen az „Ellenőrzésre megnyitás”, amely a rendszámot és a fájl nevét tartalmazó részleteket jeleníti meg a jelzésben. Ha egy tételhez nincs rendszám vagy nem rendelhető hozzá forrásfájl, ezt külön, közérthetően jelezze. A felhasználó a ZIP kiválasztása és a vállalat feldolgozása után megnyitja a jelzést, összeveti az érintett rendszámokat a flottalistával és az üzemanyagkivonattal, majd szükség esetén korrigált dokumentumokkal újrafuttatja a feldolgozást. Próba: dolgozz fel olyan mintacsomagot, amelynek üzemanyagkivonata legalább egy, az év végi flottalistáról hiányzó rendszámhoz tartalmaz tranzakciót. Siker, ha a jelzés felsorolja a rendszámot és a forrásfájlt, az ellenőrzés után pedig a frissített csomag helyes járműlistájánál eltűnik az adott rendszámra vonatkozó jelzés.

**Várható hatás:** A felhasználó közvetlenül ellenőrizheti az érintett járműveket és a hozzájuk tartozó forrásokat, így a jelenlegi összesített eltérésből gyorsabban juthat el a hiba okáig. Az ellenőrzési idő rövidülése feltételezés, amelyet a mintacsomagon végzett próbával lehet felmérni.

**Ráfordítás:** Közepes: a feldolgozás eredményéhez rendszám–forrásfájl társítását kell átadni ja a felületnek, a csoportos jelzést bővíteni, és lefedni az azonosítatlan rendszám esetét. A becslés egy kisebb API- és felületi módosítást, valamint célzott automatizált teszteket tartalmaz; a meglévő feldolgozási tesztek futási idejének bizonytalansága miatt a becslés változhat.

**Kockázatok:** A járműazonosítás a kivonat OCR- vagy PDF-olvasási minőségétől függhet, és egy jármű rendszáma év közben változhat. Ezért a jelzés ellenőrzési támpont legyen, ne állítsa önmagában, hogy a tranzakció hibás; rendszám nélküli tételeknél ne jelenítsen meg kitalált azonosítót.

**Ellenőrzés:** Futtass célzott tesztet olyan bemenettel, amelyben az üzemanyagkivonat egy ismert rendszámhoz tartalmaz tranzakciót, a flottalista pedig nem tartalmazza ezt a rendszámot. Ellenőrizd, hogy a figyelmeztetés tartalmazza a rendszámot és a forrásfájl nevét, az azonosítatlan tétel külön jelzést kap, majd a flottalista javítása és az újrafeldolgozás után a figyelmeztetés a friss eredményhez igazodik.

<details><summary>Értékelés (claude-1, 60 pont)</summary>

A javaslat fő kiindulópontja igazolt: az esg/invoices.py 578. sora valóban csak azt írja ki, hány olyan jármű van a kivonatban, amely nincs a flottalistán (len(changed)), a rendszámokat nem sorolja fel. A 567–568. sor szerint a plate_sources szótár rendszámonként csak egy fájlnevet tárol, így a forrásfájl-lista megjelenítéséhez az adatszerkezetet is bővíteni kell. A rendszám nélküli tételek a 567. sor miatt kimaradnak az ellenőrzésből, ezért külön jelzésük nem létezik jelenleg; ez a javaslat egyik célja, és a kód alapján ez reális hiány. Az ellenőrzési idő csökkenése viszont még feltételezés, felhasználói próbával nem igazolt. A 90 perces becslés kis API-, felületi és tesztmódosítást feltételez; a teljes tesztfutás ideje ismeretlen, ezért a megvalósíthatóság közepes. A kockázatok (OCR-minőség, év közbeni rendszámváltozás) a javaslatban megnevezettek és ellenőrizhetők, de nem nulla a maradék kockázat.

</details>

<a id="16"></a>
### 16. A cégazonosítási hibák nevezzék meg az érintett mappákat és a teendőt

Pont: **72** · Szerző: claude-1 · Becsült idő: 25 perc

**Probléma:** Felhasználó: a szervezői ZIP-et feltöltő versenyző vagy tesztelő. Feladat: a csomag betöltése és a cég kiválasztása. Elakadás: az esg/bundle.py:52 csak ennyit mond: „A csomagban több 02 azonosítójú cég található.” Az üzenet nem nevezi meg, melyik két mappa (00_cegadatok.json) ütközik, és mit kell tenni. A :35 sor hibája („Nem található versenyazonosító ehhez a céghez: X.”) nem mondja meg, melyik mappában van a fájl, és mit lehet javítani (azonosito mező, pontos cégnév vagy a 01_–04_ mappaelőtag). A felhasználó a ZIP-et találgatva nézi át. Ez feltételezés, nem mért adat. A tesztekben (tests/test_versenycsomag.py) nincs ilyen hibaeset.

**Javaslat:** A Bundle.__init__ a companies szótárban az első mappa útját is tárolja (az eredeti path.parent már megvan), és az ütközésnél kiírja mindkettőt: „A 02 azonosítójú cég kétszer szerepel: mintacegek/02_a és mintacegek/02_b. Hagyd meg csak az egyiket, vagy javítsd az azonosito mezőt a 00_cegadatok.json fájlban, majd töltsd fel újra.” A _company_id hibájába kerüljön be a path.parent mappanév és a javítási lehetőség: „(mappa: X). Add meg az azonosito mezőt (01–04), írd a hivatalos cégnevet, vagy a mappa neve kezdődjön 01_–04_ előtaggal.” A művelet a meglévő BundleError → 422 → #import-error útvonalon fut, új felületi elem nincs. Felhasználói út: első lépés a ZIP tallózása, következő a „Cégek betöltése”, a befejezés jele a cégválasztó megjelenése. Hiba esetén a hibasáv megnevezi a mappákat és a javítást, a „Cégek betöltése” gomb újranyomása a javított ZIP-pel az elsődleges művelet.

**Várható hatás:** Gyorsabb és biztosabb hibaelhárítás a csomag betöltésekor: a felhasználó pontosan tudja, melyik mappát vagy mezőt javítsa, és nem kell találgatnia. Mértékét nem mértük, ez feltételezés.

**Ráfordítás:** Kis módosítás: kb. 10 sor az esg/bundle.py-ban és 2 új teszt. A teszt-ZIP-eket a meglévő tesztek mintájára lehet építeni. Bizonytalanság: a pontos ütközési forgatókönyvek és az üzenetek szövege. Becslés: kb. 25 perc a tesztfuttatással együtt.

**Kockázatok:** Az útvonal bekerül a hibaüzenetbe, de ez csak a felhasználó saját ZIP-jének belső útvonala. Ha egy meglévő teszt a régi szöveget ellenőrzi, frissíteni kell. Az azonosítási logika nem változik, csak az üzenetek.

**Ellenőrzés:** Próba: két ZIP. (1) „mintacegek/02_a/00_cegadatok.json” és „mintacegek/02_b/00_cegadatok.json”, mindkettőben „azonosito”: 2. A feltöltés után a hibasáv mindkét mappát megnevezi. (2) Egy ismeretlen nevű, azonosító és 0X_ előtag nélküli mappa: a hibasáv a mappanevet és a javítási lehetőséget mutatja. Sikerkritérium: unittesztben a BundleError szövege tartalmazza mindkét mappanevet, illetve a mappanevet, és a normál mintacsomag továbbra is hibátlanul betöltődik. Futtatás: python -m unittest tests.test_versenycsomag.

<details><summary>Értékelés (codex-1, 72 pont)</summary>

A javaslat egy jól körülhatárolt betöltési hibánál közvetlenül használható útmutatást adhat. A kód megerősíti, hogy az ütközésnél csak az azonosító, a sikertelen azonosításnál pedig csak a cégnév kerül az üzenetbe; az első mappa útvonala már elérhető. A megadott tesztfájlban nincs ilyen hibaeset, ezért a felhasználói hatás és a tervezett tesztelés egyelőre nem igazolt. A kis terjedelmű módosítás várhatóan belefér a 25 percbe, de a tesztfuttatás ideje és az esetleges szövegfüggő tesztek nem ellenőrzöttek.

</details>

<a id="17"></a>
### 17. A csomagcsere ne törölje észrevétlenül a hiánypótlási piszkozatot

Pont: **72** · Szerző: codex-1 · Becsült idő: 35 perc

**Probléma:** A versenycsomagot feldolgozó felhasználó kitölthet Hiánypótlás-mezőket, majd új ZIP-et választhat. A csomag betöltésekor az alkalmazás törli a piszkozatokat, így a még nem alkalmazott válaszok elvesznek, és nincs lehetőségük visszaállítani őket.

**Javaslat:** Ha a felhasználó olyan ZIP-et választ, miközben van még nem alkalmazott hiánypótlási válasza, jelenjen meg egy párbeszédablak a „Függő válaszok” címmel. Mutassa meg a piszkozatok számát, és kínáljon két egyértelmű műveletet: „Vissza a jelenlegi csomaghoz” és „Csomagcsere válaszok törlésével”. A csere előtt ne ürüljenek ki a piszkozatok; csak a felhasználó megerősítése után. Ha nincs függő válasz, a csomagcsere folytatódjon közvetlenül. A felhasználó ZIP kiválasztásával és a vállalat feldolgozásával kezd, kitölt egy hiánypótlási választ, majd új ZIP-et választ. A siker jele, hogy a figyelmeztetés mutatja a függő válaszok számát, a visszalépés megtartja az aktuális csomagot, és a megerősített csere csak ezután törli a válaszokat. Életszerű próba: tölts ki két hiánypótló mezőt, majd válassz másik ZIP-et; a visszalépés után ellenőrizd, hogy mindkét válasz megmaradt. Ezután ismételd meg a cserét megerősítéssel, és ellenőrizd, hogy az új csomag nem kapja meg a régi válaszokat.

**Várható hatás:** Feltételezés: megelőzi a hiánypótlás véletlen elvesztését, és csökkenti a válaszok újbóli begépelését, különösen több mező kitöltésekor.

**Ráfordítás:** Alacsony-közepes: a ZIP-választás előtti függőválasz-ellenőrzés és a megerősítő párbeszédablak beépítése, majd annak ellenőrzése egy- és többválaszos, valamint üres piszkozat esetén. Nem igényel szerveroldali változtatást.

**Kockázatok:** A böngésző fájlválasztója már a párbeszédablak előtt megváltoztathatja a kiválasztott fájlt. A felületnek külön kell tárolnia a jelenlegi ZIP-et, és visszalépéskor vissza kell állítania a fájlválasztó megjelenítését. Az alkalmazott válaszokat a piszkozatoktól pontosan kell megkülönböztetni, nehogy a megerősítés nélkülözhetetlen választ töröljön vagy régi értéket vigyen át az új csomagba.

**Ellenőrzés:** Próbáld ki üres, egy függő válaszos és két függő válaszos állapotban a csomagcserét. Függő válasz esetén a visszalépés után a korábbi ZIP, vállalat és kitöltött mezők maradjanak meg; a megerősítés után az új ZIP betöltésekor ne legyenek jelen a régi válaszok. Üres piszkozatnál ne jelenjen meg megerősítő párbeszédablak.

<details><summary>Értékelés (claude-1, 72 pont)</summary>

A javaslat fő állítása a kódban ellenőrizhető. A static/app.js 126–130. sorában a loadArchive a új fájl beállítása után azonnal törli a state.drafts és state.appliedAnswers térképeket, így a be nem küldött piszkozatok valóban elvesznek csomagcserénél. A 310–312. sor az updateDraft-ban menti a válaszokat a state.drafts térképbe, a 440. sor pedig az űrlap input eseményéhez köti ezt. A 430–433. sor a fájlválasztó change eseményéből közvetlenül a loadArchive-ot hívja, tehát nincs köztes megerősítési pont. A hasPendingAnswers függvény (316–322. sor) már létezik, és a függő válaszok felismerése erre épülhet, így a megvalósítás nem kezdődik nulláról. A hatás (a felhasználók gyakorlati fennakadása, az újra begépelés csökkenése) viszont csak feltételezés, nincs mérés vagy felhasználói visszajelzés mögötte. A hatás ezért körülhatárolt, a ráfordítás pedig kicsi.

</details>

<a id="18"></a>
### 18. A helyesbítő számlák eredeti dokumentumhoz kötése

Pont: **63** · Szerző: codex-1 · Becsült idő: 90 perc

**Probléma:** A versenycsomagot feldolgozó felhasználó közüzemi számlákból számít éves mutatókat, de ha egy helyesbítő számlán szereplő eredeti számlaszám nem található a feldolgozott számlák között, a rendszer csak általános jelzést ad. Így nem derül ki könnyen, melyik fájlt vagy időszakot kell ellenőriznie.

**Javaslat:** Amikor a helyesbítő számla eredeti számlaszáma alapján nem található egyezés, a jelzés mutassa meg a helyesbítő fájl nevét, a megadott eredeti számlaszámot és az elszámolási időszakot. Ha az időszak és a mérő alapján pontosan egy lehetséges eredeti számla található, a rendszer jelenítse meg annak fájlnevét is, és tegye egyértelművé, hogy a kapcsolat csak javaslat, amíg a felhasználó nem ellenőrzi. A felhasználó ZIP kiválasztásával és vállalat feldolgozásával kezd; a jelzésből összeveti a számlákat, majd a csomagban pótolja az eredeti számlát vagy ellenőrzi a helyesbítést, és újrafuttatja a feldolgozást. Ha nincs számlaszám vagy több lehetséges eredeti van, a jelzés közölje, hogy a kapcsolat nem állapítható meg, és kérjen kézi ellenőrzést. Példapróba: dolgozz fel olyan csomagot, amely egy helyesbítő számlát tartalmaz, de az eredeti dokumentumot nem. Sikerkritérium, hogy a jelzés megadja a fájlnevet, számlaszámot és időszakot, a javított csomag újrafeldolgozásakor pedig eltűnik a megoldott jelzés.

**Várható hatás:** A felhasználó gyorsabban azonosíthatja a hiányzó vagy félreazonosított eredeti számlát; a feldolgozás ellenőrizhetősége javulhat. A várható időmegtakarítás feltételezés, amelyet a példapróbával lehet felmérni.

**Ráfordítás:** Korlátozott változtatás a számlafeldolgozás jelzéseiben és a felületi megjelenítésben. Bizonytalan, hogy a jelzés jelenlegi adatmodellje tartalmazza-e az összes szükséges számlarészletet; ennek ellenőrzése és egy életszerű csomaggal végzett próba része a becslésnek.

**Kockázatok:** A fájlnév vagy időszak alapján javasolt eredeti kapcsolat félrevezető lehet, ezért automatikus számla-összevonás helyett csak ellenőrzésre szolgáló jelzésként jelenjen meg. Több lehetséges eredetinél ne sugalljon biztos egyezést.

**Ellenőrzés:** Próba: készíts életszerű, legalább két közüzemi számlát tartalmazó csomagot, amelyben az egyik helyesbítő számla eredeti számlaszáma nem található meg. Ellenőrizd, hogy a feldolgozás jelzi a helyesbítő fájlt, az eredeti számlaszámot és az időszakot; ha egy lehetséges eredetit talál, azt csak ellenőrzendő javaslatként mutatja. Pótold az eredeti számlát a csomagban, futtasd újra a feldolgozást, és figyeld meg, hogy a megoldott jelzés eltűnik.

<details><summary>Értékelés (claude-1, 63 pont)</summary>

Az ötlet egy körülhatárolt problémát céloz: a helyesbítő számla eredeti számlájának hiánya esetén a jelzés nem mutatja meg a számlaszámot és az időszakot. A kódban ezt a jelzést az `apply_corrections` függvény adja (esg/invoices.py:180), és csak a fájlnevet tartalmazza. A `Bill` adatmodell már tartalmazza a szükséges mezőket (path, corrects, start, end, meter), ezért a szöveg bővítése kis változtatás. Az evidence-hivatkozások viszont részben hibásak: a 132. sor a hőszolgáltatási ág elszámolt mennyiség olvasása, nem az eredeti számla keresése; a 95. sor csak a `flags` inicializálása. Az elszámolási időszak és a helyesbített számlaszám kiolvasása valójában a 96–105. sorban van, így az állítás igaz, de a hivatkozás pontatlan. A javaslat ezen túl nem említi, hogy a kód már most csendben összekapcsol egy helyesbítést, ha pontosan egy jelölt eredeti számla van (168–178. sor), ezért a "csak javaslat" elv ebben az esetben nincs érvényesítve. A tervezett változtatás ezért nemcsak szöveget, hanem a meglévő összekapcsolási logikát is érintené, ami a becslésnél nincs figyelembe véve.

</details>

<a id="19"></a>
### 19. A feldolgozási összegzés mutassa meg minden fájl sorsát

Pont: **58** · Szerző: codex-1 · Becsült idő: 45 perc

**Probléma:** A versenycsomagot feldolgozó felhasználó a „Jelzések” részen látja az ismert problémákat, de nem kap teljes fájllistát, amelyből kiderülne, hogy a ZIP minden releváns dokumentuma feldolgozásra került-e. Egy kihagyott vagy fel nem ismert fájl így észrevétlenül hiányozhat a mutatókból.

**Javaslat:** A ZIP feldolgozása után jelenjen meg egy „Fájlok feldolgozási összegzése” rész, amely fájlonként megmutatja a nevet, a felismert dokumentumtípust és az állapotot: „Feldolgozva”, „Nem támogatott fájltípus” vagy „Nem sikerült feldolgozni”. A sikertelen és nem támogatott fájloknál rövid, közérthető ok és elsődleges „Ellenőrizd a fájlt” útmutatás jelenjen meg. A felhasználó a ZIP kiválasztásával és a vállalat feldolgozásával kezd, majd az összegzésben ellenőrzi a fájlokat, és szükség esetén javított dokumentummal vagy támogatott formátumú fájllal újrafuttatja a csomagot. Ha a fájl tartalma nem azonosítható, az állapot ezt mondja ki, és kérje a fájl ellenőrzését. Próba: dolgozz fel olyan csomagot, amely egy olvasható villanyszámlát, egy nem támogatott szövegfájlt és egy sérült PDF-et tartalmaz. Sikerkritérium, hogy mindhárom fájl neve megjelenik, az olvasható számla „Feldolgozva” állapotú, a másik kettő pedig javítható okot és következő lépést mutat.

**Várható hatás:** A csomag feldolgozója könnyebben észreveszi a feldolgozásból kimaradt dokumentumokat, így a mutatók teljességét egyszerűbben ellenőrizheti. A várható haszon feltételezés: a fájlonkénti állapot csökkenti a hiányos bemenetből eredő, nehezen felismerhető hibákat.

**Ráfordítás:** Közepes: a fájlbeolvasási útvonalakon egységes feldolgozási eredményt kell rögzíteni, majd a felületen fájlonként megjeleníteni; a nem azonosítható dokumentumok besorolása bizonytalan lehet.

**Kockázatok:** A fájl kiterjesztése önmagában nem bizonyítja, hogy az adott dokumentum ténylegesen fel lett dolgozva; az állapotokat a feldolgozó tényleges eredményéhez kell kötni. Sok fájlt tartalmazó ZIP esetén az összegzés hosszú lehet, ezért összecsukható listaként érdemes megjeleníteni.

**Ellenőrzés:** Próba: egy olvasható villanyszámlát, egy nem támogatott szövegfájlt és egy sérült PDF-et tartalmazó ZIP feldolgozása. Ellenőrizd, hogy mindhárom fájl szerepel névvel és helyes állapottal; a sikertelen vagy nem támogatott fájloknál látszik az ok és a javítás következő lépése. Javított PDF-fel futtasd újra a feldolgozást, és ellenőrizd, hogy az állapot frissül.

<details><summary>Értékelés (claude-1, 58 pont)</summary>

A hivatkozott helyek ellenőrizve: az esg/invoices.py 570. sorában a hibaág fájlnévhez kötött figyelmeztetést ír, de csak kivételnél, sikeres fájlokhoz nincs fájlonkénti állapotrögzítés. A static/app.js 238. sorában a renderNotices csak a figyelmeztetéseket és anomáliákat listázza, külön fájllistát nem. A javaslat állítása tehát alátámasztott: nincs teljes fájlonkénti összegzés. Új tény, amely a javaslatban nem szerepel: az esg/invoices.py 515–516. sorában a nem PDF és nem képfájl (pl. .txt) egyszerűen kihagyásra kerül (continue), figyelmeztetés nélkül. Ezért a „Nem támogatott fájltípus” állapot nem pusztán megjelenítési kérdés, hanem a feldolgozói logikát is módosítani kell. A 45 perces időkeret ezt, valamint a sikeres fájlok rögzítését a táblázat, a szkennelt képek, az Excel-ágak és az üzemanyag-kivonat útvonalain nehezen fedi le. A Feldolgozva állapot a kiterjesztés helyett a tényleges eredményhez kötése kezelhető kockázat, de a teszteléshez szükséges próbacsomag (olvasható számla, sérült PDF) ebben a snapshotban nem ellenőriztem. A hatás egy körülhatárolt területen (a csomagfeldolgozó áttekinthetősége) mérhető javulás, nem a fejlesztési cél egészét fedi le.

</details>

<a id="20"></a>
### 20. Figyelmeztetés, ha az üzemanyag-kivonat PDF egyes tételei csendben kimaradnak a számításból

Pont: **81** · Szerző: claude-1 · Becsült idő: 60 perc · **Megvalósítva**

A FastAPI felülete kivonatonként jelzi a tárgyéven kívüli és a kiolvashatatlan mennyiségű, felismerhető tankolásokat. A jelzés megnevezi a dokumentumot, a kimaradt tételek számát és a teendőt.

**Probléma:** Felhasználó: a versenyző vagy tesztelő, aki a szervezői ZIP üzemanyag-kivonatából számolja a G01–G04 és E05–E07 mezőket. Feladat: minden üzemanyag-tétel beszámítása a tárgyévre. Jelenlegi elakadás: az esg/invoices.py:558–560 ciklusában a más évre eső sorok (row_year != year) hiba és jelzés nélkül kimaradnak. Ugyanez történik az esg/invoices.py:301–302 sorban: ha a literszám nem olvasható, a fuel_pdf_rows a sort eldobja. A „Tranzakciók száma” ellenőrzés (:555–557) csak akkor fut, ha a PDF tartalmaz ilyen címkét. Ilyenkor a mennyiség kisebb lesz, és a felület semmit nem jelez. Ez a gyakoriság feltételezés, nem mért adat. A duplikátum-kihagyás (:547–548) és az ismeretlen fájltípus kihagyása (:515–516) más, már javasolt ötletek tárgya; ez a fuel-sor szintű eldobás külön eset.

**Javaslat:** A PDF-kivonat feldolgozásában (compute_invoice_metrics, az `elif card` ág) számolja meg a kihagyott sorokat, két okra bontva: (a) más évre esik, (b) a dátum felismerhető, de a literszám nem olvasható (fuel_pdf_rows-ban a :302 feltétel hamis). A fuel_pdf_rows adjon vissza összesítést, vagy a hívó számolja meg a dátumsorokat és a visszakapott sorokat. Ha van kihagyott sor, a warnings listába kerüljön egy sor: „{filename} – {n} üzemanyag-tétel nem került a számításba: {a} másik évre esik, {b} mennyisége nem olvasható. Ellenőrizd a kivonatot, és a hiányzó tételeket pótold a ZIP-ben.” A számított értékek nem változnak. Az ismeretlen termékű sorok (kind is None) a jelenlegi viselkedésen maradnak, mert ezek nem üzemanyag-tételek. Felhasználói út: első lépés a ZIP tallózása és a cég kiválasztása (ekkor indul a feldolgozás), következő a „Feldolgozás” gomb, a befejezés jele az eredményben a „Jelzések” kártya. Hiba esetén a figyelmeztetés megnevezi a fájlt, a kihagyott tételek számát és okát; a javítási lépés a kivonat ellenőrzése, majd a „Feldolgozás” gomb újranyomása a javított ZIP-pel. Új felületi elem nincs, a meglévő figyelmeztetéslista (static/app.js:244) a látható visszajelzés.

**Várható hatás:** Feltételezés, nem mért adat: a fuel-kivonatok egy részénél a versenyző megtudja, mely tételek maradtak ki és miért, ahelyett hogy a G-mutatók csendes alulbecslésére derülne fény. Gyorsabb hibakeresés, kevesebb találgatás. A mutatók értéke nem változik.

**Ráfordítás:** Kicsi: a fuel_pdf_rows függvény és a compute_invoice_metrics PDF-ága módosul, plusz egy egységteszt. Nincs felületi változtatás. Bizonytalanság: a két kihagyási ok szétválasztása a fuel_pdf_rows visszatérési alakjának átírását igényelhet, ha más hívó is használja (ezt a munka elején kell ellenőrizni).

**Kockázatok:** A figyelmeztetés többször is megjelenhet, ha ugyanaz a fájl több ellenőrzésen megy át; az app.py:98 dict.fromkeys már deduplikálja a listát. A valódi nem-üzemanyag tételek (other) nem számítanak hibának, ezeket ki kell zárni a számlálásból. A számlált sorok száma eltérhet a PDF tényleges tételszámától, ezért a szöveg ne állítsa pontosnak.

**Ellenőrzés:** Egységteszt a fuel_pdf_rows-ra és a compute_invoice_metrics-re szintetikus PDF-szöveggel (nincs OCR, gyors futás). Példa: három tétel, a dátum a :297 mintának megfelel (például „2025.12.30”, „2026.01.05”), a termék „Gázolaj”, a mennyiség „40,0 liter” vagy olvashatatlan „40 db”. Sikerkritérium: (1) a 2025-ös és az olvashatatlan mennyiségű tétel kimarad, (2) a warnings pontosan egy, a két okot megnevező sort tartalmaz, (3) az érvényes 2026-os tétel literszáma változatlanul bekerül a G-mezőbe, (4) a meglévő tests/test_versenycsomag.py tesztek lefutnak.

<details><summary>Értékelés (codex-1, 81 pont)</summary>

A javaslat egy konkrét, felhasználó számára láthatatlan adatvesztést jelezne, miközben változatlanul hagyja a számítási eredményeket. A kódban ellenőrizhető, hogy a felismert dátumú sor csak olvasható mennyiséggel kerül a `fuel_pdf_rows` eredményébe, a más tárgyévi sorok pedig jelzés nélkül kimaradnak. A meglévő `warnings` lista megjelenik a Jelzések kártyán. A 60 perces keretben a parser és a feldolgozási ág módosítása, valamint szintetikus tesztek valószínűleg elvégezhetők. Külön figyelmet igényel, hogy az olvashatatlan mennyiségű sort a parser jelenleg nem adja vissza, ezért az ok szerinti számláláshoz a dátum- és termékfelismerést is meg kell őrizni; az év és a mennyiség hibája ugyanazon a soron is előfordulhat.

</details>

<a id="21"></a>
### 21. Az egymásnak ellentmondó helyesbítő számlák kapjanak egyértelmű jelzést

Pont: **71** · Szerző: codex-1 · Becsült idő: 90 perc

**Probléma:** A versenycsomagot feldolgozó felhasználó több, azonos mérőhöz és időszakhoz tartozó helyesbítő számlánál csak egy általános figyelmeztetést kap. A feldolgozás az egyik dokumentumot használja, de nem derül ki, melyik fájlok versengenek, illetve melyik érték került a számításba; így az éves mutató ellenőrizetlen maradhat.

**Javaslat:** Ha egy mérőhöz és időszakhoz több helyesbítő számla tartozik, a jelzés sorolja fel az érintett fájlneveket és az eredeti számlaszámokat, ha rendelkezésre állnak. Jelezze közérthetően, hogy a feldolgozás nem tudja biztonságosan eldönteni, melyik helyesbítés érvényes, ezért az érintett mennyiséget ellenőrizni kell. Az elsődleges művelet legyen az „Érintett számlák ellenőrzése”; a fájlok listája és a jelenleg számításba vett helyesbítés legyen látható. A ZIP kiválasztása és a vállalat feldolgozása után a felhasználó megnyitja a jelzést, összeveti a felsorolt számlákat, majd a hibás vagy elavult dokumentumot javított csomaggal cseréli le, és újrafuttatja a feldolgozást. Ha az eredeti számla vagy valamelyik számlaadat hiányzik, a jelzés ezt nevezze meg, és kérjen kézi dokumentumellenőrzést. Példapróba: dolgozz fel olyan csomagot, amely egy mérőhöz és időszakhoz két helyesbítő számlát tartalmaz. Siker, ha a jelzés mindkét fájlt azonosítja, megmutatja, melyik került számításba, a csomag javítása és újrafeldolgozása után pedig az ellentmondásra figyelmeztető jelzés eltűnik.

**Várható hatás:** A csomagfeldolgozó gyorsabban megtalálhatja az egymásnak ellentmondó forrásokat, és kisebb eséllyel ad le olyan éves mutatót, amelynél nem a kívánt helyesbítő számla érvényesült. A hibák gyorsabb javítása és a pontosabb eredmény várható haszon, amelyet még felhasználói próbával kell igazolni.

**Ráfordítás:** Közepes: a helyesbítő számlák feldolgozásakor az érintett fájlok és számlaszámok összegyűjtése, majd a figyelmeztetés részletesebbé tétele szükséges; a felhasználói felület meglévő jelzéslistáját is ellenőrizni kell.

**Kockázatok:** A számlák összekapcsolása hiányos vagy hibás számlaszámok mellett bizonytalan lehet; a rendszer ne válasszon automatikusan érvényes helyesbítést. A jelenlegi feldolgozás egy helyesbítést választ ki, ezért a változtatásnál világosan jelezni kell, ha az eredmény ellenőrzést igényel.

**Ellenőrzés:** Próba: egy olyan versenycsomag feldolgozása, amelyben azonos mérőre és időszakra két helyesbítő számla érkezik. Ellenőrizd, hogy a figyelmeztetés felsorolja mindkét fájlt, megmutatja az eredeti számlaszámokat, ha vannak, és közli, melyik számla befolyásolta az eredményt. Egy helyesbítés eltávolítása vagy cseréje és a csomag újrafeldolgozása után ellenőrizd, hogy az ellentmondás megszűnését a jelzés is tükrözi.

<details><summary>Értékelés (claude-1, 71 pont)</summary>

A javaslat fő állítását a kód közvetlenül alátámasztja: az esg/invoices.py 181–184. sorában a `corrected` szótár kulcsa (mérő, kezdő dátum, záró dátum) ütközésekor a rendszer csak a jelenlegi fájl elérési útját írja a figyelmeztetésbe, a korábbi helyesbítést pedig csendben felülírja. A figyelmeztetés tehát nem sorolja fel a versengő fájlokat, és az eredeti számlaszámokat sem. A static/app.js 244. sora a figyelmeztetéseket és rendellenességeket egy listába egyesíti, és csak szöveges jelzésként jeleníti meg, így a kért részletezés a meglévő adatfolyamba jól illeszkedik. A hatás egy körülhatárolt terület (a helyesbítés-ütközések jelzése), ezért közepes, nem nagy. A megvalósítás az ütközési ágban a korábbi elérési út és számlaszám tárolásával, valamint egy kéthelyesbítéses próbacsomaggal kivitelezhető az időkereten belül. A fő kockázat a hiányos mérőazonosító miatti téves ütközés (üres mérőkulcs), amely ellenőrizhető tesztesetekkel kezelhető. A javaslat szerinti „Érintett számlák ellenőrzése” gomb és a fájllista-nézet viszont a vizsgált kódban nem létezik, ezért ezek a ráfordítást jelentősen növelik.

</details>

<a id="22"></a>
### 22. A vállalatváltás őrizze meg a hiánypótlási piszkozatokat

Pont: **51** · Szerző: codex-1 · Becsült idő: 35 perc

**Probléma:** A versenycsomagot feldolgozó felhasználó kitölthet hiánypótlási mezőket, majd másik vállalatot választhat. A piszkozatokat a felület vállalatonként tárolja, de a mezők csak az éppen megjelenített vállalathoz vannak kirajzolva; a váltás közbeni mentés és visszatöltés ezért ellenőrzendő pont, és ha a gépelés még nincs elmentve, a válasz elveszhet. A felhasználónak ez megakasztja a többvállalatos ZIP feldolgozását.

**Javaslat:** A ZIP kiválasztása után válassza ki a vállalatot, majd töltse ki a „Hiánypótlás” mezőket. Vállalatváltáskor mentse el az aktuális mezők értékeit a kiválasztott vállalat piszkozataként, majd töltse vissza a másik vállalathoz tartozó válaszokat; az „Alkalmazás” gomb maradjon az elsődleges művelet a válaszok feldolgozási eredménybe írásához. A felületen jelenjen meg a „Piszkozat mentve” visszajelzés, és vállalat visszaváltásakor egyértelműen látszódjanak a megőrzött értékek. Életszerű próba: egy kétvállalatos ZIP feldolgozása után írjon választ az első cég egyik hiányzó mezőjébe, váltson át a másodikra, majd vissza. Ha az első cég válasza megmarad, alkalmazás után pedig az adatpont frissül, a váltási út sikeres; üres vagy érvénytelen mezőnél maradjon látható a mező a javításhoz.

**Várható hatás:** Feltételezés: több vállalatot tartalmazó csomagoknál csökkenti a válaszok újbóli begépelését és az adatvesztésből eredő feldolgozási hibákat, mert a felhasználó cégenként haladhat.

**Ráfordítás:** A vállalatspecifikus piszkozatok mentési és visszatöltési eseményeit, az állapot-visszajelzést és a váltási eseteket kell ellenőrizni; a meglévő state.drafts szerkezet várhatóan újrahasználható. Az időbecslés egy kliensoldali módosításra és célzott tesztelésre vonatkozik; a pontos ráfordítás a vállalatválasztó események jelenlegi viselkedésétől függ.

**Kockázatok:** A piszkozat és az alkalmazott válasz összekeverése azt okozhatja, hogy az új vállalat hibás adatot kap. A tárolást a vállalat azonosítójához kell kötni, és váltáskor a piszkozatot kell visszatölteni az alkalmazott válaszok módosítása nélkül.

**Ellenőrzés:** Tesztelje egy kétvállalatos csomaggal: dolgozza fel az első vállalatot, írjon be egy választ, váltson a másodikra, majd térjen vissza. Ellenőrizze, hogy az első vállalat válasza megmaradt, a másodiké nem szennyeződött vele, és a „Válaszok alkalmazása” után csak az első cég adatpontja frissült. Ismételje meg üres és érvénytelen mezővel is; az érték javítható maradjon.

<details><summary>Értékelés (claude-1, 51 pont)</summary>

A fő állítás, hogy a vállalatváltás elveszítheti a hiánypótlási piszkozatot, a kódban nem igazolódik. Az answers-form input eseményre az updateDraft (static/app.js:440, 310-312) már minden változáskor elmenti az értékeket a state.drafts Map-be a jelenlegi vállalat azonosítója alatt, a vállalatváltás pedig a company-select change eseményre (static/app.js:439) a processCompany-n keresztül visszaolvassa a másik vállalat piszkozatát (static/app.js:161). A javaslat "mentés váltáskor" lépése tehát nagyrészt meglévő viselkedés. Valódi hiányosság van viszont: a getDraftAnswers (static/app.js:302) érvénytelen vagy validáció-hibás értékeket kihagy a piszkozatból, így azok váltás után csendben eltűnnek. Ezt a javaslat helyesen említi, de a fő indoklás (teljes adatvesztés) nem állja meg. A „Piszkozat mentve” visszajelzés a kódban nem létezik, ezt a javaslat új elemként írja le. A becsült 35 perc a meglévő mechanizmus miatt inkább a érvénytelen értékek megőrzésére és a visszajelzésre szűkíthető, ami kisebb hatású. A megvalósítás kliensoldali, visszaállítása egyszerű, a kockázat (rossz vállalati adat) a vállalatazonosító-kulcs miatt jól kezelhető.

</details>

<a id="23"></a>
### 23. Figyelmeztetés a nem támogatott táblázatfájlokra (.xls, .xlsm, .csv), amelyek némán kimaradnak

Pont: **72** · Szerző: claude-1 · Becsült idő: 30 perc

**Probléma:** Felhasználó: a szervezői ZIP-ből ESG-mutatókat számoltató versenyző vagy tesztelő. Feladat: a hulladék, létszám, ledolgozott órák és munkabalesetek táblázatok beolvasása. Elakadás: az esg/bundle.py:13 és :102 csak a .json, .xlsx, .pdf és képkiterjesztéseket engedi át a cég dokumentumai közé. Ha a táblázat .xls, .xlsm vagy .csv, a fájl hiba és jelzés nélkül kimarad. Az esg/workbooks.py:44 is csak .xlsx-et néz. A felhasználó csak annyit lát, hogy „Hiányzik a(z) létszám táblázat vagy a várt oszlopfejléc” (workbooks.py:87). Ez félrevezető, mert a táblázat ott van a ZIP-ben, csak a formátuma nem támogatott. A gyakoriság feltételezés, nem mért adat.

**Javaslat:** A cég dokumentumainak gyűjtésénél (bundle.py:100-103) a program számolja meg a cég mappájában lévő, de nem támogatott kiterjesztésű táblázatfájlokat (.xls, .xlsm, .xlsb, .csv, .ods). A fájlok nevét adja át a feldolgozásnak a warnings listához. A figyelmeztetés szövege: „{fájlnév} – Ez a táblázatformátum nem támogatott, ezért nem került a számításba. Mentsd el .xlsx formátumban (Excel: Fájl → Mentés másként → Excel-munkafüzet), és töltsd fel újra a ZIP-et.” A számítás nem változik. Új felületi elem nincs. A meglévő figyelmeztetéslista (static/app.js:244) a látható visszajelzés. Elsődleges művelet: a fájl mentése .xlsx-ként, majd a meglévő „Feldolgozás” gomb újranyomása. Felhasználói út: első lépés a ZIP tallózása és a cég kiválasztása, következő a Feldolgozás, a befejezés jele az eredménynézet. Ott a figyelmeztetés megnevezi a kimaradt fájlt és a javítási lépést. Életszerű próba: egy teszt-ZIP-ben a „letszam.xls” fájl szerepel .xlsx táblázatok nélkül. Sikerkritérium: a figyelmeztetések között megjelenik a „letszam.xls – Ez a táblázatformátum nem támogatott…” sor, az eredmény többi része változatlan.

**Várható hatás:** Biztosabb feldolgozás és gyorsabb hibaelhárítás: a felhasználó azonnal látja, hogy a formátum a gond, nem a fejléc. Feltételezés: ez kevesebb felesleges fejléckeresést jelent. Nem mért adat.

**Ráfordítás:** Kis módosítás: kb. 10-15 sor a bundle.py-ban és egy teszt. Bizonytalanság: a warnings lista átadásának módját az elején ellenőrizni kell.

**Kockázatok:** A cég mappájában más célú CSV vagy XLS fájl is lehet (például a tamogato_anyagok mappában). Ezért csak azokat a fájlokat szabad jelezni, amelyeket a bundle.py:105 kizárási szabálya nem zár ki. Különben téves figyelmeztetés jelenhet meg. A figyelmeztetés csak tájékoztató, a számítást nem változtatja.

**Ellenőrzés:** Új teszt a tests/test_versenycsomag.py segédfüggvényével: ZIP-et épít egy cég mappájával, benne a „letszam.xls” fájllal, majd feldolgoztatja. Elvárás: a figyelmeztetések tartalmazzák a fájlnevet és az .xlsx-mentési útmutatót. Ellenpróba: a tamogato_anyagok alatti .csv nem ad figyelmeztetést. A meglévő tesztek változatlanul zöldek maradnak.

<details><summary>Értékelés (codex-1, 72 pont)</summary>

A javaslat egy jól körülhatárolt, félrevezető hibaüzenetet kezel: a ZIP-ből a jelenlegi kiterjesztésszűrés kihagyja az .xls, .xlsm és .csv fájlokat, a táblázatfeldolgozó pedig csak .xlsx-et olvas, majd hiányzó táblázatot jelez. A fájlneves figyelmeztetés várhatóan megkönnyíti a hibakeresést, de az előfordulási gyakoriság és a felhasználói haszon mértéke nincs igazolva. A módosítás kis terjedelműnek látszik, és a meglévő figyelmeztetési felület felhasználható; a 30 perc valószínűleg elég, ha a figyelmeztetések átadása egyszerű. Kockázat, hogy a gyűjtés támogató vagy más célú fájlokat is jelezhet, ezért meg kell tartani a kizárási szabályokat és célzott tesztet kell írni.

</details>

<a id="24"></a>
### 24. A ZIP-méretkorlát hibája mutassa meg, mit kell javítani

Pont: **70** · Szerző: codex-1 · Becsült idő: 20 perc

**Probléma:** A versenycsomagot feldolgozó felhasználó túl nagy vagy túl sok fájlt tartalmazó ZIP kiválasztásakor csak az „A ZIP-ben túl sok vagy túl nagy fájl található” hibaüzenetet kapja. Nem derül ki, hogy a fájlszám, a teljes kicsomagolt méret vagy egyetlen fájl korlátja okozta-e a hibát, ezért nehéz megállapítania, hogyan tegye feldolgozhatóvá a csomagot.

**Javaslat:** A ZIP ellenőrzése különítse el a fájlszám-, teljes kicsomagolt méret- és egyedi fájlméretkorlátot. A hibajelzés közérthetően nevezze meg, melyik korlát lépett életbe, és ahol kiszámítható, mutassa meg a mért adatot és a megengedett értéket. Egyetlen túl nagy fájlnál jelenjen meg annak neve is. Az elsődleges művelet legyen a „Másik ZIP kiválasztása”; a hiba mellett szerepeljen rövid útmutatás a csomag kisebb részekre bontásához vagy a túl nagy fájl javításához. A felhasználó ZIP kiválasztásával kezd; korlátátlépés esetén a pontos jelzés alapján javítja vagy lecseréli a csomagot, majd újra kiválasztja. Sikert az jelzi, ha a feldolgozható csomag cégei megjelennek a listában. Életszerű próba: válassz olyan ZIP-et, amelyben egy fájl meghaladja a fájlméretkorlátot; ellenőrizd, hogy a jelzés megnevezi a fájlt és a vonatkozó korlátot, majd válassz kisebb fájlt tartalmazó ZIP-et. Ha az új ZIP ellenőrzése sikerül és megjelenik a vállalatlista, a próba eredményes.

**Várható hatás:** A feltételezés szerint a pontosabb hibaüzenet csökkenti a sikertelen próbálkozások számát, és gyorsabbá teszi a hibás csomag javítását. A haszon valószínűleg főként korlátot átlépő csomagoknál jelentkezik.

**Ráfordítás:** Kis terjedelmű változtatás: a ZIP-ellenőrzés hibaágainak szétválasztása, a felhasználói üzenetek kialakítása és a fájlnév biztonságos megjelenítése. A meglévő API-válasz és felületi hibamegjelenítés felhasználható; a próbához különböző méretkorlátokat átlépő tesztcsomagok szükségesek.

**Kockázatok:** A ZIP fejlécében szereplő méretadatok önmagukban nem garantálják, hogy a fájl sikeresen kicsomagolható; a jelzés ezért csak a már ellenőrzött korláttúllépést nevezze meg, és ne állítsa, hogy a fájl tartalma feldolgozható.

**Ellenőrzés:** Próbálj ki három csomagot: a fájlszámkorlátot átlépőt, a teljes kicsomagolt méretkorlátot átlépőt, valamint egyetlen túl nagy fájlt tartalmazót. Ellenőrizd, hogy mindegyik a megfelelő korlátot mutatja, az egyedi fájlhibánál megjelenik a fájlnév, és egy határértékeken belüli csomagnál megjelenik a vállalatlista.

<details><summary>Értékelés (claude-1, 70 pont)</summary>

A javaslat egy jól körülhatárolt hibaútra vonatkozik, és a fő állítást a kód közvetlenül alátámasztja. Az esg/bundle.py 63–64. sorában a fájlszám-korlát (MAX_ENTRIES) és az összesített kicsomagolt méret-korlát (MAX_EXPANDED_BYTES) közös hibaüzenetet ad, így a felhasználó nem láthatja, melyik korlát lépett életbe. Az egyedi fájlméret-ellenőrzés (73–74. sor) már megnevezi a fájlt, de a megengedett értéket nem mutatja, tehát a javaslat ezen része részben új. A static/app.js 147. sorában a szerver hibaüzenete változtatás nélkül jelenik meg a hibasávban (textContent), ezért a szöveg szerveroldali módosítása a felületen is megjelenik. A hatás korlátozott: csak a korlátot átlépő csomagoknál javul a helyzet, a sikerarány javulása pedig feltételezés. A megvalósítás 20 percben szűk: a backend szétválasztása kicsi, de a három tesztcsomag elkészítése és a felületi szöveg igazítása már nehezebben fér bele. A kockázatok (a fejléc méretadatainak megbízhatatlansága, a fájlnév biztonságos megjelenítése) kezelhetők, a fájlnév textContent-en keresztül már ma is biztonságosan jelenik meg.

</details>

<a id="25"></a>
### 25. Az átfedő számlázási időszakok kapjanak ellenőrizhető jelzést

Pont: **69** · Szerző: codex-1 · Becsült idő: 180 perc

**Probléma:** A versenycsomagot feldolgozó felhasználó egy mérő több számlájából ellenőrzi az éves mennyiséget. A feldolgozás a számlák tárgyévi mennyiségét összeadja, de az egymást átfedő időszakokra nem ad jelzést; emiatt ugyanaz a fogyasztási időszak többször is beleszámíthat az eredménybe, amit a felhasználó nehezen vesz észre.

**Javaslat:** A ZIP kiválasztása és a vállalat feldolgozása után vizsgálja meg a rendszer a mérőnként és közüzemi típusonként rendezett számlák időszakait. Ha két számla időszaka átfed, a „Jelzések” rész mutassa meg a mérőt, a közüzemi típust, az átfedő dátumtartományt és mindkét forrásfájl nevét. A jelzés mondja ki, hogy az érintett mennyiség ellenőrzést igényel, és ne módosítsa automatikusan a számítást. A felhasználó a jelzés alapján összeveti a számlákat, szükség esetén javított dokumentummal újrafuttatja a csomagot; hibás vagy hiányzó dátum esetén a feldolgozás adjon fájlhoz kötött jelzést arról, hogy az időszak nem ellenőrizhető. Életszerű próba: dolgozz fel egy csomagot, amelyben ugyanahhoz az elektromos mérőhöz két számla például március 1–31. és március 25.–április 30. közötti időszakra szól. Siker, ha a jelzés megnevezi mindkét fájlt és a március 25–31. átfedést; egymást követő, átfedés nélküli számláknál nem jelenik meg ilyen jelzés.

**Várható hatás:** A felhasználó még a jelentett éves érték ellenőrzésekor felismerheti a potenciális kettős beszámítást, és célzottan ellenőrizheti az érintett számlákat. A haszon várható, de valós csomagokon kipróbálandó.

**Ráfordítás:** Közepes: a számlák páronkénti átfedésvizsgálatát és a forrásadatokkal ellátott jelzést kell megvalósítani, majd lefedni a határeseteket (azonos kezdőnap, egynapos érintkezés, több átfedő számla, külön mérők). Az alkalmazás és a tesztek futtatási ideje a becslést módosíthatja.

**Kockázatok:** A számlák közötti átfedés lehet jogos helyesbítés vagy eltérő elszámolási bontás is; ezért a jelzés vizsgálatot kérjen, ne állítsa automatikusan, hogy az egyik számla hibás. Hiányos vagy nem megbízható mérőazonosító esetén a párosítás bizonytalan lehet.

**Ellenőrzés:** Automatizált próbákkal ellenőrizd, hogy az azonos mérőhöz tartozó valódi átfedés jelzést és helyes dátumtartományt ad, a külön mérők számlái nem váltanak ki jelzést, az egymást követő időszakok nem minősülnek átfedésnek, és a hiányos dátumadat kezelése egyértelmű. Ezután futtasd le az életszerű mintacsomag próbáját, és ellenőrizd a „Jelzések” felületen a fájlneveket.

<details><summary>Értékelés (claude-1, 69 pont)</summary>

Az ötlet fő állítása a kódban igazolható: a sum_utilities szomszédos-pár ciklusában (esg/invoices.py:223–225) az átfedő eset (a következő számla kezdete nem nagyobb, mint az előző záródátuma plusz egy nap) csendben kihagyásra kerül, miközben a hiányzó számla ágon (226–238) jelzés készül. A Jelzések felület is létezik (static/index.html:98, static/app.js:238–257), így az új figyelmeztetés meglévő helyre illeszthető. A tényleges kettős beszámítás gyakorisága és a 180 perces becslés nincs valós csomaggal alátámasztva. A tests/ könyvtárban a HIANYZO és átfedés kulcsszavakra nincs találat, ezért a jelenlegi ágat a meglévő tesztek nem védik. A hatás szűk területen mérhető (éves érték ellenőrzése), ezért közepes. A ráfordítás arányos: egy elágazás és néhány teszt, de a párosítás logikáját óvatosan kell megírni.

</details>

<a id="26"></a>
### 26. A letöltési visszajelzés tegye érthetővé a referencia-pontszámot

Pont: **66** · Szerző: codex-1 · Becsült idő: 45 perc

**Probléma:** A versenycsomagot feldolgozó felhasználó a referencia-összevetésben látja az egyező mezők számát és a súlyozott pontot, de a letöltéskor létrejövő JSON neve csak a cégazonosítót tartalmazza. A letöltött fájl átadásakor vagy későbbi visszakeresésekor ezért nem látszik, melyik feldolgozási eredményhez és összevetéshez tartozik.

**Javaslat:** A referencia-összevetés lezárulta után a felület adjon egy „Eredmény letöltése” visszajelzést, amely közvetlenül a JSON letöltése mellett megmutatja a cég nevét, az időszakot, az egyező mezők számát és a súlyozott pontot. A letöltött fájl neve maradjon a jelenlegi formátumú; a visszajelzés a JSON-hoz tartozó kísérőösszegzés legyen, és ne kerüljön a verseny formátumába. A felhasználó ZIP kiválasztásával és a vállalat feldolgozásával kezd, ellenőrzi a referencia-összevetést, majd a „JSON letöltése” műveletet választja; a látható cégnév és pontszám jelzi, melyik eredményt mentette. Ha nincs referencia vagy a pontszám nem számítható ki, jelenjen meg a cég és az időszak, a pontadat helyén pedig egyértelmű „Nincs referencia-összevetés” vagy „Pontszám nem érhető el” visszajelzés. Példapróba: dolgozz fel referenciaadatot tartalmazó csomagot, és töltsd le a JSON-t; sikerkritérium, hogy a letöltést közvetlenül kísérő összegzés egyező mezőszáma és súlyozott pontja megegyezik az összevetési panel értékeivel, referencia nélküli csomagnál pedig nem mutat félrevezető pontot.

**Várható hatás:** Feltételezés: a letöltési pontban megjelenő, a cégnévhez és időszakhoz kötött összegzés csökkenti a több feldolgozási eredmény közötti tévesztést, és könnyebbé teszi az eredmény továbbadását. A referenciaértékek nem változnak, és a versenynek letöltött JSON formátuma érintetlen marad.

**Ráfordítás:** A feladat az eredmény-összegző felület és az összevetési állapotok kezelésére korlátozódik; a letöltött JSON szerkezetét nem kell módosítani. A meglévő összevetési és letöltési útvonalak áttekintése, fejlesztése és életszerű ellenőrzése mérsékelt munkát igényel.

**Kockázatok:** A pontszámot és egyező mezőszámot ugyanabból az aktuális vállalati eredményből kell megjeleníteni, amelyből a JSON letöltődik, különben elavult összegzés jelenhet meg vállalatváltás után. A felületnek külön kell kezelnie a referencia nélküli és a nem számítható pontszámú állapotot.

**Ellenőrzés:** Referenciaadatot tartalmazó ZIP kiválasztása és vállalat feldolgozása után ellenőrizd a referencia-összevetés mezőszámát és pontját, majd kattints a „JSON letöltése” gombra. Sikerkritérium, hogy az összegzés ugyanazokat az értékeket és a megfelelő céget, időszakot mutatja. Ismételd meg referencia nélküli csomaggal; siker, ha a felület ezt világosan jelzi, és nem mutat pontszámot.

<details><summary>Értékelés (claude-1, 66 pont)</summary>

A javaslat a letöltési műveletnél a cégnév, időszak, egyező mezőszám és súlyozott pont összegzését kérné. Az ellenőrzött kódban a referencia-összevetés eredménye már megjelenik a felületen (static/app.js:220-229: „X / Y egyezik · Z / 30 pont”, illetve „Nincs referencia”), és a JSON-fájlnév is csak a cégazonosítót használja (static/app.js:422). A hiányosság tehát valós: a letöltött fájl nem visz magával összegzést, a fájlnév pedig nem jelzi az összevetési eredményt. A hatás viszont szűk, és a „több eredmény közötti tévesztés csökkenése” csak feltételezés. A megvalósítás kicsi, a fő kockázat (elavult összegzés cégváltás után) ugyanabból az állapotból kezelhető.

</details>

<a id="27"></a>
### 27. A JSON-letöltés hiányzó mezőinek megnevezése, a javítás módjával együtt

Pont: **75** · Szerző: claude-1 · Becsült idő: 60 perc

**Probléma:** Felhasználó: a versenyző vagy tesztelő, aki a szervezői ZIP-ből készíti el a cég ESG-JSON-ját. Feladat: a „JSON letöltése” gomb használata, amikor a formátum minden mezőt kitölt. Jelenlegi elakadás: a static/app.js:340-341 sorában a tiltás szövege csak ennyi: „A letöltéshez töltse ki a hiányzó mezőket.” A gomb az export-gate miatt (static/app.js:335, feltétel: validation.complete) akkor is tiltva marad, ha a hiányzó mező a felületen nem tölthető ki. Az answers-panel csak a kilenc kérdéses mezőt kezeli (esg/formatum.py:23-32, static/app.js:264-271), a számítással kapott mezőket (például G04, E02, E09–E11, S04) nem. Az esg/invoices.py:609-613 szerint a G04 akkor hiányzik, ha a 00_cegadatok.json nem tartalmaz pozitív netto_arbevetel_mft értéket; a szöveg ezt csak a Jelzések listában mondja, a letöltés-gomb mellett nem. A hiányzó azonosítók a szerveren már rendelkezésre állnak (esg/formatum.py:70-72, validation.missing, app.py:99), de a felület nem használja. A felhasználó ezért nem tudja, melyik mező hiányzik, és azt sem, hogy a hiányt a felületen vagy a ZIP javításával lehet-e pótolni. Hogy ez gyakran okoz találgatást, feltételezés, nem mért adat.

**Javaslat:** A static/app.js updateExport függvényében (324-345. sor) a validation.missing listát kell megjeleníteni az export-note elemben. A szöveg: „Hiányzó mezők (N): G04, E02 …” (az első öt azonosító, a többi „+ X további”). Minden azonosítóhoz tartozik teendő: ha a mezőnek van kérdése (a fields listában van question), a szöveg a Hiánypótlás panelre irányít („Válaszolja meg a Hiánypótlás panelen”), egyébként a Jelzések kártyára („A ZIP javítása után a Jelzések kártyán látható teendőt kövesse, majd nyomja meg a Feldolgozás gombot”). Elsődleges művelet a meglévő „Válaszok alkalmazása” gomb, illetve a „Feldolgozás” gomb újranyomása a javított ZIP-pel. Felhasználói út: első lépés a ZIP tallózása és a cég kiválasztása, következő a Feldolgozás, a befejezés jele a „JSON letöltése” gomb aktív állapota. Ha a hiányzó mezőnek nincs kérdése, a szöveg akkor is megnevezi a mezőt, így a felhasználó nem marad találgatásra. Új felületi elem nincs: a meglévő export-note (static/index.html:70) és a Jelzések kártya a visszajelzés. A szerveroldali logika nem változik.

**Várható hatás:** Feltételezés, nem mért adat: a hiányzó mezők megnevezése csökkenti a találgatást és a felesleges újrafeldolgozást a letöltés előtt. A szerver már most visszaadja a hiányzó azonosítókat, így a változtatás kis kockázatú megjelenítési munka.

**Ráfordítás:** Kicsi, csak frontend: az updateExport és az export-note szövegének bővítése, a kérdéses mezők azonosítása a fields listából. A szerveroldal és a tesztek nem változnak. Bizonytalanság: a hosszú hiánylista megjelenítése, ezért az első öt azonosító és a „további” jelzés javasolt.

**Kockázatok:** A hiánylista hosszú lehet (54 mezőből akár sok hiányzik), ezért rövidítés kell. A „Jelzések” kártyára mutató szöveg csak akkor pontos, ha a hiányzó mezőhöz tartozik figyelmeztetés; ezt az implementáció elején ellenőrizni kell (esg/invoices.py:613 csak a G04-et fedi le).

**Ellenőrzés:** Életszerű próba: egy teszt-ZIP 00_cegadatok.json fájljából hiányzik a netto_arbevetel_mft mező, a többi forrás teljes. Feldolgozás után az export-note szövegében meg kell jelennie: „Hiányzó mezők (…): G04 …”, a Jelzések listában pedig a „A kibocsátási intenzitáshoz pozitív nettó árbevétel szükséges.” sornak. Sikerkritérium: a letöltés gomb tiltott marad, a note a G04-et és a javítási lépést nevezi meg. Második lépés: pozitív netto_arbevetel_mft értékkel a ZIP újratöltése után a note eltűnik, és ha más hiány nincs, a gomb aktív. A tesztelés kézi; a szerver tesztjei (tests/test_versenycsomag.py) nem változnak.

<details><summary>Értékelés (codex-1, 75 pont)</summary>

A változtatás közvetlenül kezeli a letöltés előtti bizonytalanságot: a validáció már visszaadja a hiányzó mezők azonosítóit, miközben a jelenlegi exportüzenet általános. A felület kérdéses mezők alapján külön kezeli a hiánypótlást, de az azonosító önmagában nem feltétlenül mondja meg, hogyan javítható egy számított vagy a ZIP-ben hiányzó érték. A 60 perces, frontend-only megvalósítás valószínűleg belefér; a kézi próba ellenőrzi a G04 esetet, de nem igazolja az összes hiánytípushoz adott útmutatást.

</details>

<a id="28"></a>
### 28. A mérőazonosító nélküli számlák ne kapjanak automatikus mérőközi pótlást

Pont: **67** · Szerző: codex-1 · Becsült idő: 90 perc

**Probléma:** A versenycsomagot feldolgozó felhasználó több, mérőazonosító nélküli közüzemi számla alapján ellenőrzi az éves mennyiséget. A rendszer az ilyen számlákat közös csoportba teszi, és a szomszédos időszakok közötti rést a nyitó és záró mérőállás különbségéből automatikusan pótolhatja. Ha a számlák valójában külön mérőkhöz tartoznak, ez a pótlás tévesen növeli a mutatót, miközben a felhasználó nem kap erről külön jelzést.

**Javaslat:** A ZIP feldolgozásakor a rendszer ne kapcsoljon össze nyitó és záró mérőállást, ha az érintett számlákon nincs azonosítható mérőazonosító. A „Jelzések” részben jelenjen meg a két fájl neve, a dátumtartomány és a „Mérőazonosító hiányzik; a számlaközti mennyiség nem pótolható biztonságosan” üzenet. Az elsődleges művelet legyen az „Érintett számlák ellenőrzése”; a felhasználó ezután pótolhatja vagy ellenőrizheti a dokumentumokat, és újrafuttathatja a feldolgozást. Ha a mérőazonosítók rendelkezésre állnak és egyeznek, maradjon érvényben a jelenlegi mérőállás-alapú pótlás. Próba: dolgozz fel egy csomagot két, azonos közműtípusú, egymást követő időszakú számlával, amelyek mérőazonosítója hiányzik, de a nyitó és záró mérőállás különbsége pozitív. Sikerkritérium, hogy a feldolgozás ne adja hozzá automatikusan ezt a különbséget, a jelzés megnevezze mindkét fájlt és a hiányzó mérőazonosítót, az azonos mérőazonosítójú párnál pedig a pótlás továbbra is működjön.

**Várható hatás:** A mutató nem kap olyan automatikus mennyiséget, amelyet a rendszer nem tud biztonságosan egy mérőhöz kötni; a felhasználó célzottan ellenőrizheti a forrásokat. A feldolgozás pontosságára gyakorolt hatás várható, de a valódi csomagokon mérendő.

**Ráfordítás:** Közepes: a számlacsoportosításnál és a rés pótlásánál kell a mérőazonosító feltételét kezelni, majd mindkét esethez életszerű próbaadatot és felületi jelzést ellenőrizni.

**Kockázatok:** A mérőazonosító hiánya lehet a dokumentumformátum sajátossága, nem feltétlenül külön mérő jele; ezért a rendszer csak a bizonytalan automatikus pótlást állítsa le, és ne módosítsa a számlákból közvetlenül olvasható értékeket. A felhasználó több ellenőrzési jelzést láthat olyan esetben is, amikor a számlák egy mérőhöz tartoznak.

**Ellenőrzés:** Próbáld ki egy két, egymást követő időszakra szóló, mérőazonosító nélküli számlával, amelyek mérőállás-különbsége pozitív; ellenőrizd a jelzés tartalmát és azt, hogy a különbség nem kerül az éves mennyiségbe. Ismételd meg a próbát azonos, jelen lévő mérőazonosítóval: a mérőállás-alapú pótlásnak meg kell maradnia.

<details><summary>Értékelés (claude-1, 67 pont)</summary>

A kódban ellenőriztem a fő állítást: a sum_utilities a számlákat (kind, bill.meter) kulcs szerint csoportosítja (esg/invoices.py:213), a hiányzó mérőazonosító pedig a labeled() miatt üres stringet ad (esg/invoices.py:65-70), így ezek közös csoportba kerülnek. A 229-233. sorban a nyitó/záró állás különbsége a mérőazonosító ellenőrzése nélkül pótolja a rést, ha mindkét szomszédos számlán van nyitó/záró állás. Ez tehát a leírt viselkedést igazolja. A hatás körülhatárolt: csak a mérőazonosító nélküli, azonos típusú számlapárokat érinti. A gyakoriságot valódi csomagokon kell mérni. A 90 perces keret a logikai javításra elég lehet, de a felületi jelzés és a műveleti gomb bizonytalanabbá teszi a megvalósíthatóságot. A kockázat kezelhető, mert az azonos mérőazonosítós pótlás érintetlen marad, és a változás visszaállítható.

</details>

<a id="29"></a>
### 29. Az Excel-sorhibák összegyűjtése egy futtatásban, ne az első hibánál álljon meg a feldolgozás

Pont: **72** · Szerző: claude-1 · Becsült idő: 45 perc

**Probléma:** Felhasználó: a versenyző vagy tesztelő, aki a cég Excel-táblázataiból (hulladék, létszám, ledolgozott órák, munkabalesetek) számoltatja az ESG-mutatókat. Feladat: a hibás sorok megtalálása és javítása, majd a mutatók újraszámítása. Jelenlegi elakadás: az esg/workbooks.py minden táblázatfeldolgozó függvénye az első hibás sornál kilép. A _waste (181–182. sor) és a _workforce (222–223. sor) hibaága hozzáad egy figyelmeztetést, majd return-öl, így a H01–H07 vagy M01–M10 mutatók nem kerülnek ki (a _collect a ciklus után fut). Ugyanez igaz a _hours (279–280. sor) és az _accidents (298–299. sor) függvényre. A felhasználó egy sort javít, újrafeldolgoz, és csak akkor látja a következő hibát, ha az is van. Az, hogy ez sok körös javítást okoz, feltételezés, nem mért adat. A tesztekben (tests/test_versenycsomag.py) nincs több hibás sort tartalmazó eset.

**Javaslat:** A négy táblázatfüggvényben a return helyett gyűjtsék a hibás sorokat egy listába (táblázatonként legfeljebb öt sor, a többinél „+ N további hibás sor”). A ciklus végén, ha van hiba, a mutató kimarad a számításból (a jelenlegi viselkedés megmarad), de a figyelmeztetéslistába egy sor kerül minden hibás sorral együtt. Példaszöveg: „hulladék táblázat – A.xlsx / Hulladék, 12. sor: Ismeretlen kezelési kód; 18. sor: Ismeretlen mértékegység. A mutatók a javítás után számolhatók.” Az értékek nem változnak, csak a hibaüzenet lesz teljesebb. Felületi elem nincs: a meglévő figyelmeztetéslista (static/app.js:244) a látható visszajelzés. Elsődleges művelet: a listában megnevezett sorok javítása az Excelben, majd a meglévő „Feldolgozás” gomb újranyomása a javított ZIP-pel. Felhasználói út: első lépés a ZIP tallózása és a cég kiválasztása, következő a „Feldolgozás”, a befejezés jele az eredmény „Jelzések” kártyája. Hiba esetén a figyelmeztetés minden hibás sort megnevez a táblázat és a sorszám szerint.

**Várható hatás:** Feltételezett haszon: kevesebb újrafeldolgozási kör táblázatonként, mert a versenyző egy futtatásban látja az összes hibás sort, nem csak az elsőt. A mutatók viselkedése nem változik, így a kockázat alacsony. A nyereség gyakoriságáról nincs mért adat; csak akkor jelentős, ha egy táblázatban több hibás sor is van.

**Ráfordítás:** Kicsi–közepes: négy függvény ciklusának átírása gyűjtő listára, egy közös segédfüggvény a sorszöveghez és a limithez, valamint egy új teszt. Elsődleges fájl: esg/workbooks.py; teszt: tests/test_versenycsomag.py.

**Kockázatok:** A figyelmeztetések száma nőhet, ezért kell a limit (öt sor táblázatonként) és a „+ N további” szöveg. A ciklusoknál ügyelni kell, hogy a hibás sorok ne kerüljenek az összegbe, és a mutató ettől függetlenül ne jelenjen meg. Erre külön teszt kell, hogy a meglévő viselkedés ne változzon.

**Ellenőrzés:** Életszerű próba: egy teszt-ZIP hulladék táblázatában két hibás sor van (12. sorban ismeretlen kezelési kód, 18. sorban ismeretlen mértékegység), a többi sor helyes. Futtatás a compute_workbook_metrics függvénnyel egy cégadattal. Sikerkritérium: a figyelmeztetések között egyetlen sor megnevezi mindkét hibás sort (12. és 18. sor), a H01–H07 mutatók hiányoznak, ahogy most, és a hibamentes táblázatok eredménye változatlan. A meglévő tesztek (tests/test_versenycsomag.py) futtatása után a régi eredmények ugyanúgy jönnek ki.

<details><summary>Értékelés (codex-1, 72 pont)</summary>

A változtatás egy jól körülhatárolt problémát kezel: mind a négy táblázatfeldolgozó az első hibás sornál figyelmeztetést ad, majd visszatér, ezért a felhasználó egy futásban nem látja a későbbi hibákat. A hibátlan táblázatok mutatói ettől függetlenül számolódnak; a hibás táblázat mutatói jelenleg kimaradnak. A meglévő figyelmeztetéslista megjeleníti az üzeneteket. A haszon valószínű, de a több hibás sort tartalmazó táblázatok gyakorisága és az újrafeldolgozási körök csökkenése nincs mérve. A négy ciklus módosítása és az új teszt 45 percbe valószínűleg belefér, bár a soronkénti hibalimit és a mutatók kihagyásának megőrzése külön figyelmet igényel.

</details>

<a id="30"></a>
### 30. Az ismeretlen üzemanyag-tételek kapjanak ellenőrizhető jelzést

Pont: **51** · Szerző: codex-1 · Becsült idő: 45 perc

**Probléma:** A versenycsomagot feldolgozó felhasználó az üzemanyagkivonatból számítja a járművek fogyasztását. A jelenlegi feldolgozás csak a felismert üzemanyagokat és az ismert nem üzemanyag tételeket kezeli; az ismeretlen termékű tranzakciók kimaradhatnak a számításból anélkül, hogy a felhasználó értesülne róla.

**Javaslat:** Az üzemanyagkivonat feldolgozásakor azonosítsa azokat a tranzakciósorokat, amelyek dátuma és mennyisége olvasható, de a termékük nem sorolható a támogatott üzemanyagok vagy az ismert nem üzemanyag tételek közé. A „Jelzések” részben jelenjen meg a fájlnév, a dátum, a felismert termékmegnevezés, valamint a „Nem besorolt tétel; ellenőrizd az üzemanyagkivonatot” üzenet. Az elsődleges művelet legyen az „Érintett kivonat ellenőrzése”; a feldolgozás ne számítsa bele a tételt egyik mutatóba sem, és ne tekintse sikeresen besoroltnak. Ha a terméknév vagy a mennyiség nem olvasható, ezt külön, fájlhoz kötött jelzés közölje. A felhasználó ZIP kiválasztásával és a vállalat feldolgozásával kezd, majd ellenőrzi a megnevezett kivonatot, szükség esetén javított dokumentummal újrafuttatja a csomagot. Életszerű próba: egy kivonatban legyen gázolaj-, parkolási és ismeretlen „bioüzemanyag” tétel. Sikerkritérium, hogy a gázolaj beleszámít a megfelelő mutatóba, a parkolás nem üzemanyagként marad kezelve, az ismeretlen tétel pedig fájlnévvel és termékmegnevezéssel ellenőrizhető jelzést ad; javított kivonat után az új eredmény frissüljön.

**Várható hatás:** A felhasználó észreveheti azokat az olvasható tranzakciókat, amelyek egy új vagy nem várt termékmegnevezés miatt egyébként kimaradnának az üzemanyag-mutatókból. A gyorsabb ellenőrzés és a számítás teljességének javulása várható haszon, amelyet a javasolt próbával lehet ellenőrizni.

**Ráfordítás:** Közepes: a PDF- és képkivonatok sorfelismerési útjainak áttekintése, a termékbesorolás eredményének megőrzése és érthető figyelmeztetés hozzáadása szükséges. A próbaadatok és az OCR-függőség miatt a megvalósítás és ellenőrzés ideje változhat.

**Kockázatok:** A sorfelismerés OCR-hibája tévesen ismeretlen terméket jelezhet. A jelzésnek külön kell választania a valóban ismeretlen terméknevet az olvashatatlan termék- vagy mennyiségmezőtől, és nem szabad a már kezelt, nem üzemanyag tételeket ismét figyelmeztetnie.

**Ellenőrzés:** Futtass egy életszerű kivonatot ismert gázolajjal, ismert parkolási tétellel és ismeretlen termékkel. Ellenőrizd, hogy az ismert tételek kezelése változatlan, az ismeretlen sor nem növeli egyik üzemanyag-mutatót sem, és a jelzés megadja a forrásfájlt és a termék nevét. Ezután dolgozd fel a kivonat javított változatát, és ellenőrizd, hogy a jelzés, illetve az érintett mutató az új eredménynek megfelelően frissül.

<details><summary>Értékelés (claude-1, 51 pont)</summary>

A javaslat egy valós, de szűk hiányosságra irányul. A snapshotban ellenőriztem a hivatkozott sorokat: a fuel_product (esg/invoices.py:286-290) csak a gazolaj, benzin, lpg és autogaz aliasokat ismeri, és más terméket None-ra old fel. A fuel_pdf_rows (293-304) a kind None sorokat csendben eldobja, mert a feltétel csak a kind és amount értékére szűr (302. sor). A parkolás és az adblue a NON_FUEL listán van (28. sor), tehát "other" besorolást kap, amely már most NEM_UZEMANYAG_TETEL jelzést ad (561-562. sor), a mennyiség pedig 0. Ez a rész a kérés szerint már működik. Az ismeretlen termék csendes kimaradása azonban nem általános: ha a PDF tartalmazza a "Tranzakciók száma" mezőt, a 555-557. sor eltérést talál és ValueError-t dob, ezért a kártya összes üzemanyag-mutatója nem számolódik, és a fájlnév szerepel a figyelmeztetésben. A szkennelt útvonal (fuel_scan_rows, 477-478) is hibát dob, ha van bizonytalan sor. Tehát a csendes kimaradás főként a számlálómező nélküli PDF-ekre korlátozódik. A javaslat értéke ezért alacsonyabb, mint a leírás állítja. A megvalósítás is nagyobb ráfordítást igényel, mint a 45 perc, mert a fuel_pdf_rows visszatérési típusa nem őrzi meg a termék nevét, így a jelzéshez a típust és a fájlhoz kötött adatot is bővíteni kell.

</details>

<a id="31"></a>
### 31. Jelzés arról, mely ZIP-fájlokat dolgozza fel a rendszer

Pont: **60** · Szerző: codex-1 · Becsült idő: 90 perc

**Probléma:** A versenycsomagot feldolgozó felhasználó a ZIP kiválasztása után cégeket lát, de nem kap visszajelzést arról, hogy a csomagban lévő, feldolgozható kiterjesztésű fájlok közül melyek kerülnek be a kiválasztott cég feldolgozásába. A ZIP-ellenőrzés megtalálja a fájlokat és a cégmappát, a feldolgozás viszont csendben kihagyja a támogatott kiterjesztésű fájlokat, ha azok a cégmappán kívül vannak, vagy egy kizárt almappában találhatók.

**Javaslat:** A ZIP feltöltése és a vállalat kiválasztása után a dashboard mutasson rövid „Feldolgozásba bevont fájlok” összegzést: a kiválasztott céghez talált feldolgozható fájlok számát, valamint a kihagyott, de támogatott kiterjesztésű fájlok számát és okát (például „a cég mappáján kívül” vagy „támogató anyagok mappában”). Legyen egyértelmű elsődleges művelet a „Fájlok ellenőrzése”; ez nyissa meg az érintett fájlnevek listáját. A feldolgozás továbbra is csak a jelenlegi szabályok szerint bevont fájlokat használja. Ha nincs bevont dokumentum, az összegzés kérje a felhasználótól, hogy ellenőrizze a ZIP mappaszerkezetét vagy válasszon megfelelő csomagot. Az első lépés a ZIP kiválasztása, majd a vállalat kiválasztása; ezt követően a felhasználó áttekinti az összegzést, szükség esetén javított ZIP-et választ és újrafuttatja. Sikerkritérium: egy tesztcsomagnál látszik, mely dokumentumok kerülnek feldolgozásba, mely támogatott fájlok maradnak ki és miért, a javított ZIP után pedig a megváltozott összegzés ellenőrizhető.

**Várható hatás:** Feltételezés: a fájlok bevonásának átláthatósága csökkenti a hiányos eredmények okának felderítésére fordított időt, és segít észrevenni a rossz helyen lévő dokumentumokat. A hatás attól függ, milyen gyakran tartalmaznak a csomagok félrevezető elrendezésű fájlokat.

**Ráfordítás:** Közepes: a ZIP-fájlok besorolását a meglévő indexelési és cégmappa-szabályokból lehet levezetni, de az API válaszát és a feltöltés utáni felületet is bővíteni kell, valamint biztonságosan kell kezelni a hosszú fájlneveket és listákat.

**Kockázatok:** A fájlbesorolás csak azt tudja megmutatni, hogy a fájl bekerül-e a feldolgozásba; tartalmi felismerést vagy helyességet nem igazol. A kihagyási okokat a jelenlegi mappaszabályokhoz kell igazítani, és nem szabad nem releváns ZIP-bejegyzéseket dokumentumként feltüntetni.

**Ellenőrzés:** Életszerű próba: készíts olyan ZIP-et, amely a kiválasztott cég mappájában tartalmaz egy PDF-számlát, a cégmappán kívül egy másik PDF-et, továbbá egy PDF-et a „tamogato_anyagok” almappában. Töltsd fel, válaszd ki a céget és nyisd meg a „Fájlok ellenőrzése” műveletet. Siker, ha az első PDF feldolgozásra jelöltként, a másik kettő pedig fájlnévvel és helyes kihagyási okkal jelenik meg; egy javított ZIP-feltöltés után a bevont fájlok száma és listája frissül.

<details><summary>Értékelés (claude-1, 60 pont)</summary>

A javaslat fő állítása részben igaz: a `Bundle.read_company` a `esg/bundle.py` 96–110. soraiban a cégmappán kívüli fájlokat és a `tamogato_anyagok`, `fejlesztesi_referencia`, `kimeneti_formatum` almappákban lévőket csendben kihagyja (`continue`), és nem gyűjt róluk semmilyen listát vagy okot. Ez tehát közvetlenül ellenőrizhető. A bizonyítékok azonban pontatlanok: a megadott `esg/bundle.py:75` a titkosított ZIP-bejegyzések ellenőrzése (`flag_bits & 1`), nem a `read_company`. A `static/app.js:103` a `submitFile` fetch-hívása, nem a feltöltés utáni megjelenítés. A felület valójában mutat visszajelzést: a `renderNotices` (238–260. sor) jelzéseket ír ki, a `renderTable` pedig mezőnként „Forrás és képlet” részt tartalmaz (388–410. sor). Ezért a „nem mutat összegzést” állítás csak részben igaz, a „fájllista nincs” állítás viszont igaz. A javasolt „kihagyott fájlok száma és oka” funkcióhoz új adatfolyam kell, mert a jelenlegi kód nem rögzíti a kihagyott bejegyzéseket. Ez 90 percen belül szűk, de kivitelezhető. A kockázatok (tartalmi helyesség nem igazolható, a kihagyási okok a mappaszabályokhoz kötöttek) megfelelően azonosítottak és tesztelhetők.

</details>

<a id="32"></a>
### 32. A 32 MB-os feltöltési határ túllépésekor a felület előre jelezze a méretet, és a 413-as hiba ne általános újrapróbálást kérjen

Pont: **85** · Szerző: claude-1 · Becsült idő: 40 perc

**Probléma:** Felhasználó: a versenyző vagy tesztelő, aki a szervezői ZIP-et tallózza be a dashboardon. Feladat: a csomag feltöltése és a cég kiválasztása. Jelenlegi elakadás: a szerver 32 MB-ban korlátozza a teljes kérést (app.py:17 MAX_CONTENT_LENGTH, Dockerfile:20 waitress --max-request-body-size=33554432). A static/app.js loadArchive (126–135. sor) a fájl méretét nem ellenőrzi, a teljes ZIP feltöltődik, és csak a válasz után derül ki a hiba. A submitFile (97–115. sor) a nem JSON-válaszra (például a waitress saját, szöveges 413-as válaszára) az általános „A feldolgozás nem sikerült. Próbálja újra.” üzenetet mutatja (app.js:109–112). Így az app.py:113–116-ban megírt, méretet megnevező üzenet a felhasználóhoz valószínűleg nem jut el, és az „újrapróbálja” szöveg félrevezető, mert ugyanaz a ZIP mindig elbukik. Az, hogy ez gyakori elakadás, feltételezés, nem mért adat.

**Javaslat:** Két kis változtatás a static/app.js-ben, szerveroldali módosítás nélkül. (1) A loadArchive elején, a submitFile hívása előtt, ha a file.size nagyobb a 32 MB-os határnál (33554432 bájt; a multipart-fejlécek miatt a küszöb legyen kb. 64 KB-tal alacsonyabb), a hibasáv ezt mondja: „A kiválasztott ZIP {méret} MB, a feltöltés legfeljebb 32 MB lehet. Tallózzon kisebb csomagot, vagy törölje a számításhoz nem szükséges mappákat (például a tamogato_anyagok mappát).” A fájl ekkor nem töltődik fel, a „ZIP kiválasztása” gomb marad az elsődleges művelet. A tamogato_anyagok mappa elhagyása biztonságos, mert a read_company (esg/bundle.py:105–108) a számításból kizárja. (2) A submitFile-ban, a response.ok ellenőrzése előtt, ha response.status === 413, ugyanez a szöveg jelenjen meg, ne az általános. Felhasználói út: első lépés a ZIP tallózása, következő a méretellenőrzés vagy a feltöltés, a befejezés jele a cégválasztó megjelenése. Hiba esetén a hibasáv megnevezi a méretet és a javítási lépést. Új felületi elem nincs.

**Várható hatás:** Feltételezés: a túl nagy ZIP miatti elakadás a felhasználónak hosszú feltöltést és értelmetlen újrapróbálást jelent; az előre jelzett méret ezt megszünteti. A mért hatás a repóból nem derül ki. A javaslat a feltöltés előtt fut, így a hálózati forgalom és a várakozás is csökken.

**Ráfordítás:** Kicsi (S): két függvény (loadArchive, submitFile) néhány sora és egy hibaszöveg. Kézi ellenőrzést igényel, mert a repóban nincs JavaScript-teszt.

**Kockázatok:** A küszöb szűk: a multipart-fejlécek miatt a határ közelében lévő ZIP a kliensoldali ellenőrzést átengedheti, ezért a 413-as ág (2) szükséges marad. A waitress 413-as viselkedését a konfigurációból következtetem, futtatással nem ellenőriztem; ha a Flask-kezelő valójában lefut, a (2) lépés kevésbé érvényesül, de az (1) változatlanul hasznos. A határ emelése nem javasolt, mert az más, memóriát és feldolgozási időt érintő döntés.

**Ellenőrzés:** Életszerű próba: egy 33 MB-os, tömörítetlen ZIP (véletlen adatot tartalmazó fájl becsomagolva) tallózása. Elvárt: a felület nem tölt fel, a hibasáv megnevezi a 32 MB-os határt és a tamogato_anyagok-tanácsot. Kontroll: a teljes mintacsomag (MKIK_TEST_PACKAGE) változatlanul betöltődik és a cégválasztó megjelenik. Sikerkritérium: a 33 MB-os próbánál nincs POST /api/companies kérés a hálózati naplóban; a mintacsomagnál a cégválasztó megjelenik. A Python-tesztek (python -m unittest discover -s tests) változatlanul futnak.

<details><summary>Értékelés (codex-1, 85 pont)</summary>

A javasolt kliensoldali méretellenőrzés megelőzheti a nagy ZIP-ek feltöltésére fordított időt, a 413-as ág pedig érthető hibát adhat. A gyakoriság és a tényleges felhasználói hatás nincs mérve, ezért a várható hatás nem kaphat maximális pontot. A megvalósítás szűk terjedelműnek és a 40 perces keretbe jól illeszkedőnek tűnik. Kockázat, hogy a méretküszöb és a multipart kérés korlátja eltérhet; a javasolt szerveroldali 413-kezelés ezt részben lefedi. A tamogato_anyagok elhagyására vonatkozó tanácsot érdemes egyértelműen az adott csomagra korlátozni: az ellenőrzött kód szerint a számítás nem olvassa be ezt a mappát, de a javaslat nem vizsgálja, van-e más felhasználói oka a megőrzésére.

</details>

<a id="33"></a>
### 33. Az átfedő számlák ne duplázzák észrevétlenül a fogyasztást

Pont: **65** · Szerző: codex-1 · Becsült idő: 90 perc

**Probléma:** A versenycsomagot feldolgozó felhasználó egy mérő több közüzemi számlájából ellenőrzi az éves mennyiséget. A feldolgozás jelzi a számlák közötti réseket, de az átfedő időszakokra nem ad figyelmeztetést, miközben mindkét számla tárgyévi mennyisége bekerül az összegbe. Így ugyanaz a fogyasztási időszak kétszer számíthat, és a felhasználó nehezen veszi észre az eltérést.

**Javaslat:** A ZIP kiválasztása és a vállalat feldolgozása után vizsgálja meg a rendszer a mérőnként és közüzemi típusonként rendezett számlák dátumtartományait. Ha két számla átfed, a „Jelzések” rész mutassa meg a közműtípust, a mérőt, az átfedő dátumokat és mindkét fájl nevét, továbbá jelezze, hogy az érintett mennyiséget ellenőrizni kell. Az elsődleges művelet legyen az „Érintett számlák ellenőrzése”. A rendszer ne módosítsa automatikusan az összeget; hibás vagy hiányzó dátumnál közölje, hogy az átfedés nem ellenőrizhető. A felhasználó a jelzés alapján összevetheti a számlákat, korrigálhatja a csomagot, és újrafuttathatja a feldolgozást.

**Várható hatás:** A felhasználó hamarabb észreveheti a duplán beszámított fogyasztást; feltételezésként ez csökkenti a hibás éves mutató leadásának kockázatát. Jelenlegi kód csak a számlák közti rést vizsgálja, az átfedést kifejezetten átugorja.

**Ráfordítás:** Közepes: a számlacsoportok már mérő és típus szerint készülnek, de az átfedés szabályait, fájlhoz kötött jelzéseket, a felületi megjelenítést és célzott tesztet kell kialakítani. Az összetettség bizonytalansága az egymásba ágyazott vagy többes átfedések kezelésében van.

**Kockázatok:** A számlák átfedő dátuma önmagában nem bizonyít duplikált fogyasztást, például helyesbítés vagy eltérő elszámolási időszak esetén. Ezért a jelzés csak ellenőrzésre kérjen, ne módosítsa automatikusan az értéket; a helyesbítések meglévő kezelése mellett is ellenőrizni kell a duplikált jelzéseket.

**Ellenőrzés:** Próba: dolgozz fel olyan mintacsomagot, amelyben azonos mérőhöz két villanyszámla tartozik, az egyik március 1–31., a másik március 25.–április 30. közötti időszakkal. Siker, ha a jelzés megnevezi mindkét forrásfájlt és a március 25–31. közös tartományt, az összeget pedig nem módosítja. Egymást követő, átfedés nélküli számláknál ne jelenjen meg átfedésjelzés.

<details><summary>Értékelés (claude-1, 65 pont)</summary>

A javaslat fő állítását a kód közvetlenül alátámasztja: az esg/invoices.py 223–225. sorában a páros vizsgálat az átfedő párokat (following.start <= previous.end + 1) csendben kihagyja, figyelmeztetés nélkül. A sum_utilities függvény (206–208. sor) minden számla mennyiségét változtatás nélkül összeadja, így az átfedő időszak valóban kétszer számítható be. Ez a hatás mérhető, de szűk: egy körülhatárolt területen (figyelmeztetés az átfedésről) javít, az éves összeget nem korrigálja. A megvalósítás a 90 perces keretben elvégezhető, ha az átfedésjelzés a backendben készül el és a felületi rész később következik; a „Jelzések” részben és az „Érintett számlák ellenőrzése” gombban szereplő UI-részt nem vizsgáltam. A tesztbizonyíték gyenge: a tests/test_versenycsomag.py nem tartalmaz átfedéstesztet, és a valós csomagos tesztek MKIK_TEST_PACKAGE környezeti változó nélkül kihagyásra kerülnek, ezért a javasolt ellenőrzéshez új tesztet kell írni. A kockázatot a figyelmeztetés-jellegű kezelés (nem módosítja az összeget) és a hibás dátumok jelzése csökkenti, a maradék kockázat az ellenőrzött teszttel kezelhető."

</details>

<a id="34"></a>
### 34. A részben olvasható üzemanyagkivonat mutassa meg a tranzakciók egyeztetési állapotát

Pont: **56** · Szerző: codex-1 · Becsült idő: 100 perc

**Probléma:** A versenycsomagot feldolgozó felhasználó egy PDF üzemanyagkivonat feldolgozásakor hibaüzenetet kap, ha a dokumentum tranzakciószám-összesítője nem egyezik az olvasható sorok számával. A rendszer ilyenkor az összes üzemanyagmutatót elérhetetlenné teszi, így a felhasználó nem látja, melyik adat hiányzik, és nem tudja gyorsan eldönteni, hogy újra kell-e szkennelnie vagy javítania a dokumentumot.

**Javaslat:** Ha a PDF-ben szerepel „Tranzakciók száma” összesítő, de az érték eltér az olvasható tranzakciósorok számától, a feldolgozás jelenítse meg a fájl nevét, a várt és felismert darabszámot, valamint a „Kivonat ellenőrzése” elsődleges műveletet. Az érintett kivonatból ne számítson részleges, teljesként feltüntetett üzemanyagértéket; jelezze, hogy az érintett mutatók a kivonat javításáig nem ellenőrizhetők. A felhasználó ZIP kiválasztásával és a vállalat feldolgozásával kezd, majd a jelzés alapján ellenőrzi a megnevezett PDF-et, jobb minőségű vagy javított kivonattal cseréli, és újrafuttatja a csomagot. Ha az összesítő hiányzik, maradjon a jelenlegi feldolgozás; ha nem olvasható egyetlen sor sem, közölje külön, hogy a tranzakciós táblázat nem olvasható.

**Várható hatás:** A felhasználó azonnal látja, miért nem használhatók az üzemanyagmutatók, és konkrét darabszám alapján ellenőrizheti a kivonatot. Feltételezés, hogy ez gyorsítja a javítást és csökkenti a hiányos tranzakciósorokból eredő hibás eredmény kockázatát.

**Ráfordítás:** Kis-közepes módosítás: a meglévő PDF összesítő-ellenőrzés hibaüzenetének strukturált megjelenítése és a jelzés felületi megnevezése; a pontos megvalósítás a kivonatformátumok változatosságától függ.

**Kockázatok:** A tranzakciószám mező kivonatformátumonként változhat, ezért a felismert összesítő hiánya nem bizonyítja, hogy a táblázat teljes. A részleges eredményt továbbra is vissza kell tartani, hogy ne tűnjön teljes feldolgozásnak.

**Ellenőrzés:** Próba: dolgozz fel egy PDF üzemanyagkivonatot, amelynek összesítője 12 tranzakciót jelez, miközben 11 sor olvasható. Sikerkritérium, hogy a jelzés megadja a fájl nevét és a 12/11 darabszámot, az üzemanyagmutatók nem jelennek meg ellenőrzött részértékként, és javított PDF-fel újrafuttatva az eltérésjelzés megszűnik.

<details><summary>Értékelés (claude-1, 56 pont)</summary>

A probléma valós: az esg/invoices.py 555–557. sorában a „Tranzakciók száma” összesítő és az olvasható sorok száma eltéréskor ValueError keletkezik, a 569–574. sorokban pedig az üzemanyag-mutatók (E05, E06, E07) elérhetetlenné válnak. A bemeneti 532. sor hibás hivatkozás: ott a képes (szkennelt) ág kezdődik, az ellenőrzés nincs ott. A static/app.js 211. sora szintén hibás: a koefficiens-folyam (coverage-progress) része, a jelzések listázása a 244–253. sorokban van. A javasolt javítás kisebb részét valósítaná meg újra: a hibaüzenet már tartalmazza a fájlnevet (570. sor prefixe) és a 12/11-szerű darabszámot, a „nem olvasható” eset (552–553. sor) pedig már külön üzenetet kap. A „részleges érték ne legyen teljesként jelölve” elv nagyrészt már érvényesül az E05–E07 elérhetetlenné tételével. Az újdonság tehát a strukturált, célzott megjelenítés, ami egy szűk területen hasznos, de nem a fejlesztési cél jelentős részét teljesíti. A PDF-összesítő formátumainak változatossága miatt a tesztelés bizonytalan, és ez az 100 perces becslést is bizonytalanná teszi. A hivatkozások a kért módon pontosítva lettek.

</details>

<a id="35"></a>
### 35. A ZIP mérethiba nevezze meg az átlépett korlátot

Pont: **74** · Szerző: codex-1 · Becsült idő: 35 perc

**Probléma:** A versenycsomagot feldolgozó felhasználó ZIP kiválasztásakor általános „túl sok vagy túl nagy fájl” hibát kap, ha a csomag fájlszám- vagy teljes kicsomagolt méretkorlátja lép életbe. Nem tudja, melyik tulajdonságot kell javítania, ezért próbálgatással kell új csomagot készítenie.

**Javaslat:** A ZIP ellenőrzése különítse el a fájlszám- és a teljes kicsomagolt méretkorlát hibáját. A hibaüzenet nevezze meg az átlépett korlátot, és mutassa meg a mért, illetve megengedett értéket. A hiba mellett jelenjen meg a „Másik ZIP kiválasztása” elsődleges művelet. A felhasználó először kiválasztja a ZIP-et; ha az ellenőrzés elutasítja, a pontos hiba alapján javítja vagy kisebb részekre bontja a csomagot, majd újra kiválasztja. Sikert az jelzi, ha az új csomag ellenőrzése sikerül, és megjelenik a vállalatlista. Életszerű próba: válassz olyan ZIP-et, amely a fájlszámkorlátot meghaladja, majd egy ennél kevesebb fájlt tartalmazó csomagot. Siker, ha az első hiba a fájlszámkorlátot és a mért/megengedett darabszámot mutatja, a második csomag pedig feldolgozható.

**Várható hatás:** A felhasználó célzottan tudja javítani az elutasított ZIP-et, ami csökkentheti a sikertelen próbálkozásokat. A gyorsabb javításra vonatkozó haszon feltételezés, kipróbálással ellenőrizhető.

**Ráfordítás:** Kis terjedelmű változtatás: az esg/bundle.py ellenőrzésekhez kötött hibaüzenetek és szükség esetén a kiválasztás utáni felületi visszajelzés módosítása. A becslés egy határérték-próba és egy sikeres csomagfeldolgozási próba futtatását is tartalmazza.

**Kockázatok:** A megengedett értékek felhasználói megjelenítése eltérhet a tényleges belső korlátoktól, ha később módosulnak; az üzeneteket ezért ugyanazokból a konstansokból kell előállítani. A böngésző feltöltési korlátja külön hibát adhat, ezt ez az ötlet nem fedi le.

**Ellenőrzés:** Próbálj ki egy fájlszámkorlátot meghaladó ZIP-et és egy érvényes, kisebb ZIP-et. Ellenőrizd, hogy az első hiba megnevezi a fájlszámkorlátot és közli a mért és engedélyezett darabszámot, a második pedig vállalatlistát ad.

<details><summary>Értékelés (claude-1, 74 pont)</summary>

Az esg/bundle.py 64. sorában a fájlszám- és a teljes kicsomagolt méretkorlát ugyanazt az általános hibaüzenetet kapja („A ZIP-ben túl sok vagy túl nagy fájl található.”), amely nem nevezi meg a korlátot és nem mutatja a mért és a megengedett értéket. Ezt közvetlenül ellenőriztem. A 73–74. sor már fájlnévvel jelez egyedi hibát, így a javasolt részletesebb üzenetnek van kódbeli előzménye. A felület a szerver `error` mezőjét jeleníti meg (static/app.js 109–113. sor), tehát a pontosabb szerveroldali üzenet eljut a felhasználóhoz. A bizonyíték erős, a hatás viszont egy körülhatárolt hibaüzenet-javítás, nem a fejlesztési cél jelentős része. A megvalósítás kicsi, a kockázat kezelhető: a megengedett értékeket a meglévő MAX_ENTRIES és MAX_EXPANDED_BYTES konstansokból lehet előállítani.

</details>

<a id="36"></a>
### 36. A ZIP-méretkorlát hibái nevezzék meg a határt, a tényleges értéket és a teendőt

Pont: **74** · Szerző: claude-1 · Becsült idő: 30 perc

**Probléma:** Felhasználó: a szervezői ZIP-et feltöltő versenyző vagy tesztelő. Feladat: a csomag betöltése és a cég kiválasztása. Elakadás: az esg/bundle.py:63-64 csak ennyit mond: „A ZIP-ben túl sok vagy túl nagy fájl található.” Ebből nem derül ki, melyik korlát sérült (2500 fájl, 160 MB kicsomagolt méret; bundle.py:10-12), mekkora a csomag tényleges értéke, és mit lehet törölni. A :74 sor a túl nagy fájl nevét megadja, de nem mondja meg a 32 MB-os határt és a fájl méretét. A :72 sor ismétlődő fájlnál csak a fájlnevet (path.name) írja ki, a mappát nem, így azonos nevű fájloknál a felhasználó nem találja a duplikátumot. A felhasználó találgatva próbálkozik újra. A gyakoriság feltételezés, nem mért adat. A tesztekben nincs ilyen hibaeset.

**Javaslat:** A Bundle._index három hibaüzenetét kell pontosítani, a meglévő BundleError → 422 → hibasáv úton, új felületi elem nélkül. (1) A :64-et két ágra kell bontani: „A ZIP {n} fájlt tartalmaz, a határ 2500. Töröld a számításhoz nem szükséges mappákat (pl. tamogato_anyagok, fejlesztesi_referencia), és csomagold újra.” illetve „A ZIP kicsomagolva {x} MB, a határ 160 MB. Töröld a nagy, nem szükséges fájlokat (pl. tamogato_anyagok), és csomagold újra.” (2) A :74 üzenet a teljes elérési utat, a fájl méretét és a 32 MB-os határt írja ki: „mappa/fájl.pdf (41 MB) meghaladja a 32 MB-os határt. Tömörítsd vagy cseréld le kisebb fájlra.” (3) A :72 üzenet a teljes útvonalat (str(path)) írja ki a csak fájlnév helyett. A korlátok és a számítás nem változnak, csak a szöveg. Felhasználói út: első lépés a ZIP tallózása, következő a „Cégek betöltése”, a befejezés jele a cégválasztó megjelenése. Hiba esetén a hibasáv (#import-error) megnevezi a korlátot, az értéket és a törlendő elemeket; az elsődleges művelet a ZIP javítása és a „Cégek betöltése” újrapróbálása. Várható haszon (feltételezés): kevesebb találgatás és gyorsabb hibaelhárítás.

**Várható hatás:** Biztosabb és gyorsabb csomagbetöltés: a felhasználó az első hibaüzenetből tudja, mit töröljön vagy javítson. A haszon mértéke feltételezés, nem mért adat.

**Ráfordítás:** Kicsi: egy függvény (esg/bundle.py _index, kb. 10 sor) és 3 új teszt a tests/test_versenycsomag.py-ban. A méretkorlátos teszthez a MAX_* konstansokat monkeypatch-elni lehet, ez az egyetlen bizonytalanság. A teljes tesztfuttatás várhatóan rövid.

**Kockázatok:** Nagyon kicsi: csak üzenetszöveg változik. Ha meglévő teszt a pontos régi szövegre illeszt, azt frissíteni kell. Az útvonal kiírása a feltöltő saját ZIP-jének tartalmát mutatja, adatvédelmi kockázat nincs.

**Ellenőrzés:** Életszerű próba 1: a MAX_ENTRIES-t 3-ra állított tesztben egy 5 fájlos ZIP feltöltése. Sikerkritérium: a 422-es hibasáv szövege „A ZIP 5 fájlt tartalmaz, a határ…”. Próba 2: a MAX_DOCUMENT_BYTES-ot kis értékre állítva egy „02_ceg/szamla.pdf” feltöltése. Sikerkritérium: az üzenet a teljes útvonalat, a méretet és a határt tartalmazza. Próba 3: két azonos útvonalú bejegyzéssel készült ZIP esetén az üzenet a teljes útvonalat mutatja. Futtatás: pytest tests/test_versenycsomag.py, a korábbi tesztek zöldek maradnak.

<details><summary>Értékelés (codex-1, 74 pont)</summary>

A javaslat közvetlenül kezeli a három azonosított hibaüzenetet, és a korlátok ténylegesen rögzítettek a kódban: 2500 bejegyzés, 160 MiB összes kicsomagolt méret, 32 MiB fájlonként. Az üzenetek általánossága és a csak fájlnevet kiíró hibák is ellenőrizhetők. A felhasználói elakadás gyakorisága és a várható időmegtakarítás azonban nincs mérve, ezért a hatás pontszáma közepes. A módosítás kis felületű, 30 perc alatt valószínűleg elvégezhető és tesztelhető. Figyelni kell arra, hogy a fájlméretek MB-ra kerekítése ne tegye félrevezetővé a határérték közeli eseteket.

</details>

<a id="37"></a>
### 37. A hiánypótlási piszkozatok maradjanak meg újratöltés után

Pont: **65** · Szerző: codex-1 · Becsült idő: 90 perc

**Probléma:** A versenycsomagot feldolgozó felhasználó kitöltheti a hiánypótlási mezőket, de az alkalmazás ezeket csak memóriában tartja. Egy véletlen oldalfrissítés vagy bezárás után elvesznek, ezért újra be kell írnia a válaszokat, vagy észrevétlenül hiányos eredményt dolgozhat fel.

**Javaslat:** A felület mentse a még nem alkalmazott hiánypótlási válaszokat a böngésző helyi tárhelyére, a betöltött csomaghoz és céghez kötve. Visszatéréskor jelenjen meg a „Mentett piszkozat visszaállítása” művelet a válaszok számával; elfogadás után töltse vissza a mezőket, elutasításkor törölje a piszkozatot. A „Válaszok alkalmazása” után törölje az adott cég mentett piszkozatát, és mutassa a „Piszkozat törölve” visszajelzést. A ZIP kiválasztása indítja a folyamatot, a cég feldolgozása után kitölthetők a hiányzó adatok, majd egy oldalfrissítés után visszaállíthatók és alkalmazhatók. Ha a tárhely nem érhető el vagy a mentett adat hibás, jelezze, hogy a piszkozat nem állítható vissza, és engedje a mezők újbóli kitöltését. Életszerű próba: írj be két hiánypótlási választ, frissítsd az oldalt, majd válaszd a visszaállítást. Siker, ha mindkét érték megjelenik, alkalmazás után az adatpontok frissülnek, és újabb frissítéskor a régi piszkozat már nem ajánlható fel.

**Várható hatás:** Feltételezés: a helyi mentés csökkenti a válaszok újrabeírását és a véletlen adatvesztésből eredő hibákat; haszna főleg hosszabb hiánypótlásnál várható.

**Ráfordítás:** Közepes: a mentés, visszaállítás, érvénytelen adatok kezelése és a céghez/csomaghoz kötés módosítást igényel a felületen; az ellenőrzéshez több böngésző-állapotot kell végigpróbálni.

**Kockázatok:** A böngésző helyi tárhelyén a hiánypótlási adatok a munkameneten túl is megmaradhatnak. Csak az adott csomag és cég piszkozatát ajánlja fel, és alkalmazáskor vagy elutasításkor törölje; ne írja a válaszokat a letöltött JSON-ba a felhasználó alkalmazása előtt.

**Ellenőrzés:** Próbáld ki két kitöltött hiánypótlási mezővel: frissítsd az oldalt, állítsd vissza a mentést, majd alkalmazd a válaszokat. Ellenőrizd, hogy a visszaállítás mindkét értéket betölti, az eredmény frissül, és az alkalmazott piszkozat a következő frissítéskor nem jelenik meg újra. Ismételd meg hibás vagy nem elérhető helyi tárhellyel, és ellenőrizd, hogy a felület érthető hibajelzést ad és lehetővé teszi az újbóli kitöltést.

<details><summary>Értékelés (claude-1, 65 pont)</summary>

A javasolt probléma a kódban igazolható: a `state.drafts` és az `state.appliedAnswers` csak memóriabeli `Map` objektumok (static/app.js:17-18), a `loadArchive` pedig új ZIP betöltésekor törli őket (static/app.js:128-129). Az eredeti bizonyítékok sorszámai hibásak voltak: a 16. sor a `busy` mező, a 126. sor a `loadArchive` függvény kezdete. A helyes hivatkozások a 17. és a 128. sor. A „böngészőfrissítés után elvesznek” állítás a Map-tárolásból következik, de nem futtattam böngészőben. A hiánypótlást végző felhasználók kényelmi és hibázási kockázatára vonatkozó állítás továbbra is feltételezés. Hatás: a változás egy körülhatárolt területen, a hiánypótlási válaszok megőrzésében mérhetően javít. Megvalósíthatóság: 90 percben a localStorage mentés, visszaállítás és törlés belefér, de a csomag–cég kötés, a hibás tárhely kezelése és a böngészős ellenőrzés szűk. Kockázat: a helyi tárolt cégadat a munkameneten túl is megmarad, ezért a törlés és a csomagazonosítás kulcskérdés.

</details>

<a id="38"></a>
### 38. A 04-es cég fejlesztési referenciája csendben figyelmen kívül marad

Pont: **64** · Szerző: claude-1 · Becsült idő: 45 perc

**Probléma:** Felhasználó: a versenyző vagy tesztelő, aki a szervezői ZIP-ből dolgoz fel egy cég ESG-adatait, és a dashboardon ellenőrzi az egyező mezők számát. Feladat: a fejlesztési referenciával való összevetés megjelenítése. Jelenlegi elakadás: a katalógus (esg/config/mezok.json:21) tartalmazza a 04-es céget, de az esg/bundle.py:55 csak a 01–03 kódú referenciafájlokat fogadja el, ezért a fejlesztesi_referencia/04_ceg_referencia.json fájl nem töltődik be. A dashboard ilyenkor a „Nincs referencia” szöveget mutatja (static/app.js:221), és nem jelzi, hogy a meglévő fájl kimaradt. A tests/test_versenycsomag.py:48 és :81–83 csak olyan esetet néz, ahol a 04-es cég nincs a csomagban. Hogy a 04-es cégnek valóban van-e referenciája a valódi csomagokban, feltételezés, nem mért adat.

**Javaslat:** A referenciafájl-minta a katalógus kódjaiból legyen képezve (bundle.py:55, a 0[1-3] helyett a COMPANIES kulcsai, például 0[1-4]), így a 04-es referencia is betöltődik. Első lépés: a versenyző feltölti a ZIP-et és kiválasztja a 04-es céget. Következő művelet: a Feldolgozás gomb. Befejezés jele: a dashboard egyezés sora „X / 54 egyezik” szöveget mutat a „Nincs referencia” helyett. Hiba esetén a meglévő BundleError, 422, hibasáv útvonal marad. Új felületi elem nincs. Teszt: a tests/test_versenycsomag.py fixture-mintájára egy ZIP, amely a 04-es cég 00_cegadatok.json és referenciafájlja mellett van; a listázásnál has_reference igaz, a process válaszában verification nem null. Sikerkritérium: az új teszt zöld, a meglévő tesztek zöldek maradnak.

**Várható hatás:** Feltételezett haszon: a referenciával rendelkező 04-es cégnél a dashboard megmutatja az egyezés számát és pontját, és nem mutat tévesen „Nincs referencia” állapotot. A mérték nem igazolt.

**Ráfordítás:** Kicsi: egy regex-sor és egy új egységteszt. Bizonytalanság: ha a 04-es cég szándékosan nincs a mintacégek között, a döntést a projekt gazdájának kell meghoznia a változtatás előtt.

**Kockázatok:** Ha a 04-es cégnek nem szabad referenciát kapnia, új verification-érték jelenik meg, ami félrevezető lehet. Ezt előre rögzíteni kell.

**Ellenőrzés:** Új unittest a tests/test_versenycsomag.py fájlban, a meglévő fixture-mintára; a teljes mintacsomag (MKIK_TEST_PACKAGE) nélkül gyorsan lefut. Ezt a próbát nem futtattam le, mert a feladat csak olvasási jogot ad.

<details><summary>Értékelés (codex-1, 64 pont)</summary>

A hiba közvetlenül látható: a referenciafájlok felismerése csak a 01–03 azonosítókat fogadja el, miközben a katalógusban szerepel a 04-es cég. A várható haszon azonban bizonytalan, mert a 04-es cég rejtettként van megjelölve, a tesztek pedig három mintacéggel számolnak, és külön ellenőrzik, hogy referenciafájl önmagában nem tesz elérhetővé egy céget. A regex és egy célzott teszt módosítása várhatóan belefér 45 percbe; előbb tisztázni kell, hogy a 04-es cégnek szándékosan nincs feldolgozható referenciája.

</details>

<a id="39"></a>
### 39. Mérőazonosító nélkül ne pótolja automatikusan a számlaközi rést

Pont: **65** · Szerző: codex-1 · Becsült idő: 90 perc

**Probléma:** A versenycsomagot feldolgozó felhasználó egy mérő több közüzemi számlájából ellenőrzi az éves mennyiséget. Ha a számlák mérőazonosítója hiányzik, a rendszer közös csoportba rendezheti őket, és a köztük lévő rést a mérőállások különbségéből pótolhatja. Eltérő mérők esetén ez téves mennyiséget adhat az eredményhez, miközben a jelzés nem nevezi meg ezt a bizonytalanságot.

**Javaslat:** A ZIP feldolgozásakor a rendszer csak akkor pótolja mérőállás-különbségből a számlák közötti rést, ha mindkét számlán van egyező, azonosítható mérőazonosító. Ha ez hiányzik vagy nem egyezik, a pótlás maradjon ki, és a „Jelzések” rész közölje: „Mérőazonosító hiányzik vagy eltér; a számlaközi mennyiség nem pótolható biztonságosan.” A jelzés mutassa meg a két fájl nevét és a dátumtartományt; elsődleges művelete legyen az „Érintett számlák ellenőrzése”. A felhasználó ZIP kiválasztásával és a vállalat feldolgozásával kezd, majd ellenőrzi a megnevezett számlákat, és javított csomaggal újrafuttatja a feldolgozást. A siker jele, hogy a bizonytalan pótlás nem növeli a mennyiséget, az ellenőrzött azonosítóval rendelkező párnál pedig a jelenlegi pótlás továbbra is működik.

**Várható hatás:** Feltételezés: mérőazonosító nélküli számláknál a kitalált mérőállás-pótlás kihagyása és a célzott jelzés csökkenti a hibás éves mutató kockázatát, és megkönnyíti a felhasználónak az ellenőrzendő dokumentumok megtalálását.

**Ráfordítás:** Közepes: a számlacsoportosítás és pótlási feltételek áttekintése, a jelzéshez szükséges fájlnevek és időszak hozzáadása, valamint API- és felületi ellenőrzés szükséges. A becslés kis, célzott változtatásra épül; a számlafeldolgozás regressziós ellenőrzésének terjedelme bizonytalan.

**Kockázatok:** A forrásokban a mérőazonosító hiánya egyes esetekben szabályos lehet; ilyen számláknál a pótlás kimaradása alacsonyabb eredményt adhat. A jelzés nem változtathatja meg az azonosítóval rendelkező, egyező mérők jelenlegi viselkedését, és az átfedő időszakokat külön kell kezelnie.

**Ellenőrzés:** Próba: készíts olyan életszerű csomagot, amelyben azonos közműtípusú, egymást követő számlák mérőazonosítója hiányzik, de a nyitó és záró állás különbsége pozitív. Dolgozd fel a ZIP-et, és ellenőrizd, hogy a mennyiség nem tartalmazza a pótlást, a jelzés pedig megadja mindkét fájlt és a dátumtartományt. Ezután ismételd meg egyező, kitöltött mérőazonosítókkal: a pótlás maradjon érvényben, és ne jelenjen meg a bizonytalanságra vonatkozó jelzés.

<details><summary>Értékelés (claude-1, 65 pont)</summary>

A javaslat fő állítása a kódban ellenőrizhető: a számlákat mérő szerinti kulccsal csoportosítják (esg/invoices.py:213), és a számlaközi rés pótlása a mérőazonosító egyezése nélkül fut, csak a közműtípust és a nyitó/záró állásokat nézi (esg/invoices.py:229-230). A pótlás a mennyiséghez adódik (233. sor), a sikertelen eset pedig már most figyelmeztetést ad (238. sor). A javítás tehát egy szűk, körülhatárolt logikai feltételt érint, ezért a hatás mérhető, de nem a teljes fejlesztési célt fedi le. A megvalósíthatóság közepes: a feltétel módosítása kicsi, de a „Érintett számlák ellenőrzése” felületi művelet és a regressziós ellenőrzés túlnyúlhat a 90 perces keretet, és a projektben nem láttam dedikált tesztet erre a részre.

</details>

<a id="40"></a>
### 40. A G01/G02 forrásszöveg a repóban nem létező tényezőfájlt nevez meg

Pont: **78** · Szerző: claude-1 · Becsült idő: 20 perc

**Probléma:** Felhasználó: a versenyző vagy tesztelő, aki a szervezői ZIP-ből számolt Scope 1 és Scope 2 mutatókat (G01, G02) ellenőrzi, és a jelentésbe a forrást is átveszi. Feladat: a G01 és G02 érték forrásának megértése. Jelenlegi elakadás: az esg/invoices.py:32 a SOURCE_FACTORS konstansban az „emisszios_tenyezok_verseny_konvencio.json” nevet adja meg, és az esg/invoices.py:630–631 sorai ezt a nevet írják a G01 és G02 forrásszövegébe. A repóban ilyen nevű fájl nincs; a tényezőtáblát az esg/formatum.py:14 az esg/config/emisszios_tenyezok.json fájlból tölti be, és az esg/invoices.py:484 ezt használja a számításhoz. A static/app.js:376 metricRow sora ezért a G01/G02 mellett egy nem létező fájlnevet mutat. Ha a felhasználó ezt átmásolja a jelentésbe, hibás hivatkozás kerül a dokumentumba. A számított értékek nem hibásak, mert az esg/invoices.py:593 és :596 a tényezőszótárból dolgozik; a hiba csak a megjelenített forrásszövegben van. A tesztek (tests/test_versenycsomag.py:150–151) csak azt ellenőrzik, hogy a forrásszöveg nem üres, a fájlnévre nem néznek rá. A gyakoriság és a hivatkozás-hiba üzleti következménye feltételezés, nem mért adat.

**Javaslat:** A változtatás szövegszintű, a számítás nem változik. (a) Az esg/invoices.py:32 konstansban a fájlnevet a tényleges fájlra kell cserélni, például „esg/config/emisszios_tenyezok.json”-ra, így a G01 és G02 forrásszövege a használt fájlt nevezi meg. (b) Opcionálisan, ugyanebben a körben: az esg/invoices.py:625 E07 formulaszövege a 6,9 és 12,8 számokat fixen tartalmazza, az E05 és E06 sorok (:623–624) viszont a tényezőtáblából olvassák ki. Az E07 sort ugyanúgy a factor["lpg_l"]["kwh"] és factor["lpg_kg"]["kwh"] értékekből kell felépíteni, így a szöveg a konfigurációt követi. (c) Egy teszt a tests/test_versenycsomag.py fájlban: ha a forrásszövegben .json nevű fájl szerepel, az létezzen az esg/config mappában, és a G01 forrás ne tartalmazza a „verseny_konvencio” részt. Felhasználói út: első lépés a ZIP tallózása és a cég kiválasztása, következő a „Feldolgozás” gomb, a befejezés jele az eredménytábla G01 sora, amelynek forrásmezőjében már a használt tényezőfájl neve látszik. Hiányzó adat esetén (nincs tüzelőanyag-tétel) a G01 sor nem jelenik meg, így nincs teendő. Új felületi elem nincs; a meglévő metricRow sor a látható visszajelzés.

**Várható hatás:** Feltételezés: a versenyzők a forrásmezőt átveszik a jelentésbe, ezért a helyes fájlnév csökkenti a hivatkozási hibák számát és a visszakeresés idejét. Az értékek nem változnak, a mutatók kiszámítása érintetlen. A változtatás a fájlnév és az E07-szöveg miatt pontosabbá teszi a forrásmegjelenítést, és a szöveg is a konfiguráció egyetlen forrásából dolgozik.

**Ráfordítás:** Kicsi. Egy konstans cseréje, az opcionális E07 szöveg átírása, és egy új tesztesetet kell írni. A munka 1–2 fájlt érint (esg/invoices.py, tests/test_versenycsomag.py). A tesztfuttatás a meglévő tesztekkel együtt rövid, a kézi ellenőrzés egy minta ZIP-pel kb. 5–10 perc.

**Kockázatok:** Bizonytalanság: a _megjegyzes szerint a tényezőtábla a hackathon közös konvenciója, így a „verseny_konvencio” név egy hivatalos dokumentumra is utalhatott. A repóban ilyen fájl nincs, ezért a helyes név megerősítését a koordinátor vagy a szervezők végezzék el. Ha a névnek külső jelentése van, a szöveg átírása félreérthető lehet. Az E07 szöveg átírása csak akkor kockázatmentes, ha a factor kulcsok (lpg_l, lpg_kg) a config fájlban maradnak.

**Ellenőrzés:** Próba: egy minta ZIP tüzelőanyag-kivonattal (benzin vagy LPG sorok) és egy cég 00_cegadatok.json fájljával feldolgozása a „Feldolgozás” gombbal. Sikerkritérium: a G01 és G02 forrásmezőben a fájlnév „emisszios_tenyezok.json”, és a „verseny_konvencio” szöveg nincs benne; a G01 értéke a változtatás előtt és után azonos. Automata: a tests/test_versenycsomag.py új tesztje zöld, a meglévő tesztek (különösen :150–151) zöldek maradnak; futtatás: python -m unittest tests.test_versenycsomag. Ebben a read-only körben sem a tesztet, sem a feldolgozást nem futtattam.

<details><summary>Értékelés (codex-1, 78 pont)</summary>

A hiba és a javasolt javítás jól körülhatárolt: a G01/G02 forrásszöveg olyan fájlnevet mutat, amely nem szerepel az esg/config mappában, miközben az alkalmazás az emisszios_tenyezok.json táblát tölti be. A javítás kis ráfordítású, és 20 percbe az ellenőrzéssel együtt is várhatóan belefér. Hatása főként a forráshivatkozás pontosságára korlátozódik; az értékek nem változnak. A „verseny_konvencio” név esetleges külső jelentése miatt a javaslat által is jelzett szervezői megerősítés indokolt. Az E07 szöveg és a teszt kiegészítése hasznos, de az alapvető hiba javításához nem szükséges.

</details>

<a id="41"></a>
### 41. A jelzéslistában kereshetővé tenni az összes figyelmeztetést

Pont: **67** · Szerző: codex-1 · Becsült idő: 20 perc

**Probléma:** A versenycsomagot feldolgozó felhasználó a vállalat feldolgozása után a Jelzések részen legfeljebb négy jelzést lát; a többi egy összecsukható listába kerül. Sok jelzés esetén könnyű nem észrevenni egy fontos dokumentumhibát, és a felület nem kínál keresést a jelzések között.

**Javaslat:** A Jelzések részen jelenjen meg a jelzések teljes száma és egy „Keresés a jelzésekben” mező, amely a teljes listában szűr a fájlnévre és a jelzés szövegére. A találati szám frissüljön gépelés közben; nulla találatnál jelenjen meg a „Nincs ilyen jelzés. Módosítsd a keresést.” visszajelzés, a kereső törlése pedig állítsa vissza a teljes listát. A ZIP kiválasztása és a vállalat feldolgozása után a felhasználó beírhat egy ismert forrásfájl-nevet, megnyithatja az ahhoz tartozó jelzést, majd a dokumentum ellenőrzésével vagy javításával lezárhatja a feladatot. Életszerű próba: dolgozz fel legalább öt jelzést adó dokumentumot tartalmazó csomagot, és keress rá egy, az első négyen kívüli fájlnévre. Sikerkritérium, hogy a megfelelő jelzés megjelenik, a találati szám helyes, egy nem létező név pedig érthető üresállapotot ad.

**Várható hatás:** Segíthet gyorsabban megtalálni egy adott dokumentum jelzéseit, és csökkentheti annak esélyét, hogy a listában hátrébb lévő figyelmeztetés ellenőrzés nélkül marad. A haszon feltételezés; függ a jelzések számától és attól, hogy a felhasználó ismeri-e a fájl nevét vagy a keresett kifejezést.

**Ráfordítás:** Kis felületi és kliensoldali változtatás: a teljes jelzéslista keresőmezővel való szűrése és találatszám/üresállapot megjelenítése. A keresés pontos működése és a billentyűzetes használat ellenőrzése némi bizonytalanságot jelent; a becslés a megvalósítást és célzott ellenőrzést is tartalmazza.

**Kockázatok:** A fájlnevek mellett meg kell őrizni a meglévő anomália-megnevezéseket és figyelmeztetésszövegeket kereshető tartalomként. Hosszú listánál a teljes lista megjelenítése növelheti a felület magasságát; a szűrés ne tüntesse el vagy módosítsa a jelzések tartalmát.

**Ellenőrzés:** Futtass egy feldolgozást olyan csomaggal, amely legalább öt különböző jelzést ad. Ellenőrizd, hogy a kereső mindegyik jelzés szövegére és fájlnevére találatot ad, a találati szám követi a szűrést, a nem létező kifejezés üresállapotot mutat, a keresés törlése pedig visszaállítja a teljes listát.

<details><summary>Értékelés (claude-1, 67 pont)</summary>

A javaslat egy körülhatárolt hiányt old meg. A snapshotban ellenőrizve: a renderNotices (static/app.js:238) a jelzéseket listázza, és a notices.slice(0, 4) (static/app.js:253) után csak a továbbiakat teszi összecsukható részbe. A Jelzések blokkban (static/index.html:98) nincs keresőmező; a type="search" mező (static/index.html:125) a mezőtáblázathoz (field-search, renderTable) tartozik, a jelzésekhez nem. Ez a hiány tényleg fennáll. A meglévő szűrési minta (searchable() és a renderTable) újrahasznosítható, ezért a megvalósítás kicsi. Gyengébb pont: a javaslat azt állítja, hogy a jelzések teljes számát is meg kell jeleníteni, de a notices-count elem már most is a teljes listaszámot írja ki (static/app.js:246), tehát ez a rész nem új. A „felhasználók hátrébb lévő jelzéseket nem veszik észre” állítás nincs bizonyítva, ez feltételezés. Az is kérdéses, hogy a jelzések szövegében szerepel-e fájlnév; ha nem, a fájlnév szerinti keresés nem működik a javasolt módon.

</details>

<a id="42"></a>
### 42. A szkennelt számlák OCR-bizonytalansága legyen ellenőrizhető

Pont: **60** · Szerző: codex-1 · Becsült idő: 180 perc

**Probléma:** A versenycsomagot feldolgozó felhasználó szkennelt számláknál OCR-rel kinyert adatokból kap eredményt. A feldolgozás jelzi, hogy szkennelt dokumentumról van szó, de nem mutatja meg, mely kinyert adatokat érdemes ellenőrizni; egy félreolvasott szám így észrevétlenül módosíthatja a mutatót.

**Javaslat:** A ZIP kiválasztása és a vállalat feldolgozása után a rendszer a szkennelt számláknál mutasson fájlnévhez kötött „OCR-rel kiolvasott számlaadatok” összegzést, legalább a számlázási időszakkal és a mennyiséggel. Ha az OCR bizonytalan vagy az adat nem olvasható, a felület nevezze meg az érintett adatot, és az elsődleges művelet legyen a „Számla ellenőrzése”; a felhasználó az eredeti fájl megnyitása után javított, jobb minőségű dokumentummal újrafuttathatja a csomagot. Életszerű próba: dolgozz fel egy szkennelt közüzemi számlát olvasható mennyiséggel, majd egy olyat, amelynek mennyisége elmosódott. Siker, ha az elsőnél a kinyert mennyiség és időszak ellenőrizhető, a másodiknál pedig a rendszer megnevezi a bizonytalan adatot és a fájlt; a javított dokumentum újrafeldolgozásakor az eredmény frissül.

**Várható hatás:** Feltételezés: a fájlhoz és konkrét kinyert adathoz kötött ellenőrzési jelzés csökkenti a hibás OCR-értékek észrevétlen elfogadásának esélyét, és gyorsítja a problémás számla megtalálását.

**Ráfordítás:** Közepes: a kinyert mezők ellenőrizhetőségének és az OCR-bizonytalanság jelzésének kialakítása, valamint a felületi összegzés és a két próbaeset várhatóan néhány órás munka. Az OCR-megbízhatóság mérése és a meglévő parserekhez kötése miatt a becslés változhat.

**Kockázatok:** A OCR-megbízhatóság nem feltétlenül érhető el nykyinen feldolgozóeszközökből közvetlenül; ha csak egy heurisztikus jelzés készül, a felhasználó túl sok biztos adatot is ellenőrizhet, vagy a tényleges félreolvasás elkerülheti a figyelmét. A jelzésnek ezért nem szabad bizonyosságot sugallnia.

**Ellenőrzés:** Próba: dolgozz fel két szkennelt, közüzemi számlát tartalmazó ZIP-et, egy olvasható és egy szándékosan elmosódott mennyiséggel. Ellenőrizd, hogy mindkét esetnél megjelenik a fájlnév és a kinyert időszak/mennyiség, a bizonytalan mennyiségnél pedig látható az ellenőrzési jelzés és a „Számla ellenőrzése” művelet. Javított fájl újrafeldolgozásakor ellenőrizd, hogy az eredmény az új értéket tükrözi.

<details><summary>Értékelés (claude-1, 60 pont)</summary>

A kódban ellenőrizve: a szkennelt képek és a kép-PDF-ek SZKENNELT_DOKUMENTUM jelzőt kapnak (esg/invoices.py:525, 533), a közüzemi számla-képek szövegét pedig egyszerű Tesseract-hívás adja (esg/invoices.py:540), tsv-kimenet és bizonytalansági adat nélkül. Ezért a javasolt, mezőnkénti OCR-jelzés hiánya a közüzemi számlák útvonalán valóban fennáll. Az ötlet állítása azonban pontatlan: az üzemanyagkártya-kivonat útvonalán már van bizonytalanság-számlálás, amely hibát dob, ha a tételek ellenőrzésre szorulnak (esg/invoices.py:478, tsv-alapú olvasással az 450. sorban). A meglévő figyelmeztetések (esg/invoices.py:503, 511, 514) fájlnévvel kezdődnek, így a fájlnévhez kötött üzenet mintája már létezik. A hatás egy szűk területre korlátozódik (szkennelt közüzemi számlák), a 180 perces keret reálisnak tűnik a figyelmeztetések bővítésére, de a tesseract-konfidencia közüzemi számlákra történő bekötése és a elmosódott tesztdokumentum előállítása nem ellenőrzött. A felületi szöveg (static/app.js:33) csak a flag címkéjét tartalmazza; a „Számla ellenőrzése” művelet és az összegzés megléte nem ellenőrzött.

</details>

<a id="43"></a>
### 43. A mérőállás-alapú számlapótlás mutassa a mérőóra-visszaállítás bizonytalanságát

Pont: **71** · Szerző: codex-1 · Becsült idő: 90 perc

**Probléma:** A versenycsomagot feldolgozó felhasználó közüzemi számlák közötti hiányt ellenőriz. Ha az előző számla záró mérőállása nagyobb a következő nyitóállásánál, a jelenlegi kód nem pótolja a hiányzó időszak mennyiségét, és csak általános, kézi ellenőrzést kérő jelzést ad. Nem derül ki, hogy ez mérőcsere, mérő-visszaállítás vagy hibás adat miatt történt-e, így a felhasználó nehezen tudja, mit ellenőrizzen.

**Javaslat:** A ZIP kiválasztása és a vállalat feldolgozása után, ha egy hiányos számlaköz két végén elérhető mérőállás van, de a következő nyitóállás kisebb az előző záróállásánál, a „Jelzések” rész külön nevezze meg mindkét számlafájlt, a mérőállásokat és a hiányzó dátumtartományt. A jelzés mondja ki, hogy a rendszer nem becsülte meg a fogyasztást, mert mérőcsere, visszaállítás vagy adateltérés is lehetséges. Az elsődleges művelet legyen az „Érintett számlák ellenőrzése”; a felhasználó ellenőrizheti a számlákat, majd javított dokumentumokkal újrafuttathatja a csomagot. Ha valamelyik mérőállás hiányzik, maradjon a jelenlegi általános jelzés. Életszerű próba: dolgozz fel azonos közműhöz tartozó két számlát hézaggal, ahol az első záróállása 12 400, a második nyitóállása pedig 300. Sikerkritérium, hogy a dátumos jelzés mindkét fájlt és az állásokat megmutatja, és a hiányzó mennyiség nem kerül be a számításba; olyan esetben, ahol a következő nyitóállás nagyobb vagy egyenlő, a jelenlegi pótlás változatlanul működik.

**Várható hatás:** A felhasználó gyorsabban felismeri, miért maradt ki a hiányzó időszak becslése, és mérőcsere vagy hibás adat esetén ellenőrizhető, hogy az éves mennyiség hiányos lehet. A felhasználói haszon várható, de valós csomagokkal még igazolandó.

**Ráfordítás:** Közepes: a számlaköz-feldolgozásban külön feltétel és célzott figyelmeztetés, valamint annak ellenőrzése szükséges, hogy az eset ne kapjon általános, kevésbé informatív jelzést. A próba a negatív mérőállás-különbséget és a jelenlegi, nem csökkenő állású pótlást is ellenőrzi.

**Kockázatok:** A csökkenő állás önmagában nem bizonyít mérőcserét vagy adatminőségi hibát. A jelzés ezért csak lehetséges okokat nevezzen meg, és ne módosítsa automatikusan a számítást. Figyelni kell arra, hogy egy számlaköz ne adjon egymásnak ellentmondó általános és részletes jelzéseket.

**Ellenőrzés:** Próba egy 2025-ös csomaggal, amelyben azonos mérőhöz két számla tartozik, köztük rés van, és a későbbi nyitóállás kisebb az előző záróállásánál: ellenőrizd a fájlneveket, mindkét állást, a dátumtartományt és hogy a hiányzó időszak mennyisége nem növeli az eredményt. Kontrollként futtass azonos felépítésű csomagot nem csökkenő állásokkal; ennél a meglévő pótlásnak továbbra is működnie kell.

<details><summary>Értékelés (claude-1, 71 pont)</summary>

Az ötlet fő állítása a snapshotban ellenőrizhető. Az esg/invoices.py 229–238. sorában a pótlás csak akkor történik meg, ha a következő nyitóállás nem kisebb az előző záróállásnál; egyébként csak dátumtartományt tartalmazó általános figyelmeztetés keletkezik. A 238. sor szövegében nincs fájlnév és mérőállás, így a javaslat valós hiányosságot céloz. Az app.py:98 a figyelmeztetéseket strингként, szerkezet nélkül adja vissza, a static/index.html:98 pedig létező „Jelzések” részt tartalmaz. A „Érintett számlák ellenőrzése” gomb a snapshotban nem található, tehát új UI-elem lenne. A tests/test_versenycsomag.py-ban nincs a hiányzó számlaközre vonatkozó teszt, így a meglévő viselkedés regressziós védelem nélkül van. A hatás szűk: a számítás nem változik, csak a jelzés lesz informatívabb. A 90 perc a backend szövegre és egy tesztre elég lehet, a fájlnevek és mérőállások strukturált átadása és a gomb viszont a szerződés bővítését és UI-munkát igényel, ami az időkeretet megfeszítheti.

</details>

<a id="44"></a>
### 44. Ha a fejlesztési referencia létezik, de nem illik a céghez, a dashboard ne írja, hogy „Nincs referencia”

Pont: **86** · Szerző: claude-1 · Becsült idő: 40 perc

**Probléma:** Felhasználó: a versenyző vagy tesztelő, aki a dashboardon ellenőrzi a cég adatait a fejlesztési referenciával (egyező mezők száma, súlyozott pont). Feladat: az egyezés-összevetés eredményének megértése. Jelenlegi elakadás: a referenciafájl jelen van és a cégválasztóban „has_reference” igaz (esg/bundle.py:93), de az esg/formatum.py:85–87 szerint a compare_reference None-t ad vissza, ha a referencia „formatum” vagy „ceg” mezője nem egyezik. Az app.py:100 ilyenkor a verification értéket None-ra állítja, és a static/app.js:220–221 az egyetlen szöveget mutatja: „Nincs referencia”. A felhasználó ezért azt hiszi, hogy a ZIP-ben nincs referencia, pedig van, csak rossz cégé vagy rossz formátumú. Nincs hibaüzenet, nincs javítási lépés. Hogy ez gyakori eset, feltételezés, nem mért adat.

**Javaslat:** Két lépés, új felületi elem nélkül. (1) Az esg/formatum.py compare_reference függvényben a None-ág helyett adjon vissza hibaobjektumot: {"hiba": "A referenciafájl ehhez a céghez nem illeszkedik (cégazonosító vagy formátum eltér). Töltsd fel a cég saját referenciafájlját, majd nyomd meg a Feldolgozás gombot."}. A numerikus mezők (matching, total, points) ilyenkor ne szerepeljenek. (2) Az app.js renderValidation (220–223. sor) ezt a hibát jelenítse meg a verification-status elemben, a „Nincs referencia” szöveg csak akkor maradjon, ha a referenciafájl tényleg nincs (verification === null). Elsődleges művelet változatlan: a „Feldolgozás” gomb újranyomása a javított ZIP-pel. Felhasználói út: első lépés a ZIP tallózása és a cég kiválasztása, következő a Feldolgozás, a befejezés jele az eredmény „Érvényesítés” kártyája, ahol most már a konkrét ok látszik a „Nincs referencia” helyett. A számítás és a pontszám nem változik.

**Várható hatás:** Feltételezés: a felhasználó kevesebbet találgat, mert a hiányzó egyezésnél a valódi okot látja, nem a hamis „nincs referencia” szöveget. Biztosabb: a „has_reference” és a dashboard közötti ellentmondás megszűnik. A pontszám és a mezőszámítás érintetlen marad.

**Ráfordítás:** Kicsi. Két fájl (formatum.py, app.js) és a tests/test_versenycsomag.py érintett. Bizonytalanság: a compare_reference visszatérési típusának használata más helyen (app.py:100, esetleg a teszt) a megvalósításkor derül ki.

**Kockázatok:** A compare_reference None-ról hibaobjektumra váltása törheti a meglévő hívókat, ha valahol None-ra ellenőriznek. Ezt a tesztek és az app.py:100 átnézésével kell ellenőrizni. A szöveg nem a referencia tartalmát minősíti, csak az illeszkedést jelzi.

**Ellenőrzés:** Életszerű próba: egy teszt-ZIP, amelyben a fejlesztesi_referencia/01_ceg_referencia.json „ceg” mezője „02” (másik cég), a 00_cegadatok.json pedig 01. A Feldolgozás után az /api/process válaszában a verification mező nem None, és tartalmazza a hiba szöveget. Sikerkritérium: a dashboard „Érvényesítés” sora a „nem illeszkedik” szöveget mutatja „Nincs referencia” helyett; ha a ZIP-ben nincs referenciafájl, a régi szöveg marad. A tests/test_versenycsomag.py meglévő tesztjei zöldek maradnak.

<details><summary>Értékelés (codex-1, 86 pont)</summary>

A hiba jól körülhatárolt: a `compare_reference` `None`-t ad, ha eltér a formátum vagy a cégazonosító, az API pedig ezt adja vissza `verification` értékként. A felület minden hamis értéket „Nincs referencia” szövegre fordít. Ez közvetlenül alátámasztja a javasolt javítás célját. A két érintett réteg módosítása 40 percbe valószínűleg belefér; a visszatérési forma változása miatt azonban ellenőrizni kell a hívókat és a teszteket. A hibaüzenet megszünteti a has_reference állapot és az eredmény közti félreértést, de a gyakoriság és a felhasználói hatás nincs mérve.

</details>

<a id="45"></a>
### 45. A duplikált számlaszámú dokumentumok kapjanak ellenőrizhető jelzést

Pont: **61** · Szerző: codex-1 · Becsült idő: 35 perc

**Probléma:** A versenycsomagot feldolgozó felhasználó egy vállalat közüzemi számláiból számítja az éves mutatókat. Ha két olvasható számlán ugyanaz a számlaszám szerepel, a feldolgozás csak az egyiket veszi figyelembe, de nem jelzi, hogy mely fájlokat tekintette duplikátumnak. Eltérő időszak vagy mennyiség esetén így egy fontos adateltérés észrevétlen maradhat.

**Javaslat:** A ZIP kiválasztása és a vállalat feldolgozása után, ha két olvasható közüzemi számlának azonos a számlaszáma, a „Jelzések” rész írja ki a számlaszámot és mindkét fájl nevét. Ha a két dokumentum időszaka vagy mennyisége is eltér, a jelzés nevezze meg az eltérést, és kérje az érintett számlák ellenőrzését. Az elsődleges művelet legyen az „Érintett számlák ellenőrzése”. A rendszer ne számolja össze automatikusan a dokumentumokat; jelezze, melyik fájl került be a számításba, és tegye ellenőrizhetővé a másik kihagyását is. Ha a számlaszám hiányzik, maradjon a jelenlegi feldolgozás, és ne jelenítsen meg duplikációs jelzést. A felhasználó a ZIP kiválasztásával és a cég feldolgozásával kezd, majd összeveti a jelzésben felsorolt számlákat, szükség esetén javított dokumentummal újrafuttatja a csomagot. Életszerű próba: legyen a csomagban két azonos számlaszámú, azonos időszakú és mennyiségű PDF, valamint két azonos számlaszámú, de eltérő mennyiségű PDF. Siker, ha mindkét fájlpár jelzést ad, a másodiknál az eltérő mennyiség is látszik, és az eredmény nem adja össze tévesen a két példányt.

**Várható hatás:** Segíthet észrevenni, ha az azonos számlaszám mögött eltérő dokumentumtartalom van, és a felhasználó ellenőrizheti, melyik fájl járult hozzá a számításhoz. A várható előny feltételezés: a fájlnevek és az eltérés megmutatása csökkenti a csendes adatvesztésből eredő hibás mutatók kockázatát.

**Ráfordítás:** Közepes: a feldolgozásnál a számlaszámhoz tartozó fájlokat és alapadatokat kell nyilvántartani, a jelzéshez közérthető eltérésleírást adni, majd a meglévő jelzésmegjelenítést és célzott teszteket bővíteni. Az OCR-es számlák és az egyező tartalmú duplikátumok kezelése növelheti a részletek tisztázására fordított időt.

**Kockázatok:** A számlaszámok különböző formázása hamis különbséget vagy téves egyezést eredményezhet; a normalizálásnak óvatosnak kell lennie. Azonos számlaszámú másolatok gyakoriak lehetnek, ezért a jelzés ne állítsa automatikusan, hogy valamelyik dokumentum hibás, és ne változtassa meg észrevétlenül a számítás szabályát.

**Ellenőrzés:** Készíts célzott tesztet két azonos számlaszámú, azonos tartalmú dokumentummal, majd egy eltérő időszakú vagy mennyiségű dokumentumpárral. Ellenőrizd, hogy a jelzés mindkét fájl nevét és az eltérést mutatja, csak egy dokumentum kerül a számításba, a jelzés pedig hiányzó számlaszám esetén nem jelenik meg. A végfelületi próba során töltsd fel a csomagot, dolgozd fel a vállalatot, majd a jelzés alapján ellenőrizd a fájlokat.

<details><summary>Értékelés (claude-1, 61 pont)</summary>

A kódban a duplikált számlaszám csendben kimarad: a esg/invoices.py 547–550. során a seen_invoices halmaz alapján a már látott számlaszámú számla nem kerül a bills listába, és erről nincs figyelmeztetés (a fájlban a duplikáció szóra nincs találat). A static/app.js 244. sorában a renderNotices az anomáliák és a warnings listát egyesíti, így a warnings-ba írt üzenet a Jelzések részben meg is jelenne, tehát a javasolt megjelenítési út létezik. A bizonyíték erőssége a csendes kihagyást és a megjelenítési útvonalat igazolja. Az eltérő időszak vagy mennyiség észlelése viszont nincs bizonyítva: a jelenlegi kód ezeket a mezőket a duplikált számlánál nem hasonlítja össze. A javaslat a „Érintett számlák ellenőrzése” művelettel, két fájl nevének kiírásával és az eltérés összevetésével a 35 perces keretet meghaladja, a minimális változat (a figyelmeztetés hozzáadása a 547–550. sorok köré) viszont belefér. A javaslat a hiányzó számlaszám esetét és az automatikus hibásnak minősítés tilalmát is rögzíti, ami csökkenti a kockázatot.

</details>
