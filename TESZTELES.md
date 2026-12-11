# Tesztelési útmutató – esgs (ESG segéd)

Kb. 20 perc alatt végig lehet menni rajta. Minden pontnál az áll, mit csinálj, és mit kell látnod.
Ha valami nem úgy működik, írd fel: melyik pont, mit csináltál, mit láttál (képernyőkép jól jön).

## 0. Indítás

```bash
make run            # http://localhost:8000
```

Ha már futott, a böngészőben frissíts (Cmd+Shift+R).
Az elejéről indulás: a böngészőkonzolban `localStorage.clear()`, aztán frissítés.

## 1. Első megnyitás – Kalauz

1. Nyisd meg a http://localhost:8000 címet. → Felugrik az 5 lépéses Kalauz.
2. Lapozz végig a „Tovább” gombbal, a végén „Kezdjük”. → Bezárul, és többet nem jön fel magától.
3. Jobb felül a **?** gomb újra megnyitja.
4. Fent végig látszik: „Ez az eszköz mesterséges intelligenciát használ, az eredmény nem szakértői tanácsadás.”

## 2. Mintacég, a teljes út

1. „Kipróbálná egy mintacéggel?” → **Kovászos Kenyér Kft.**
   → Megjelenik a feldolgozás 4 lépése, a lépések sorban kipipálódnak.
2. **Kérdések** – egyszerre egy kérdés látszik.
   - Igen/Nem gomb (vagy az **I** / **N** billentyű). → Magától jön a következő kérdés, a felső csík halad.
   - Számos kérdésnél írj be `abc`-t, és nyomj Entert. → Piros hiba: „„abc” nem szám…”, és nem lép tovább.
   - Egész számos kérdésnél (pl. korrupciós elítélések) írj `1,5`-öt. → „Ide egész számot írjon”.
   - „Mind egy listában” → minden kérdés egy oldalon.
   - Hagyj ki 1-2 kérdést, és nyomd meg a „Tovább az eredményhez” gombot. → Rákérdez, hogy biztosan továbblépsz-e.
3. **Ellenőrzés**
   - Fent a cégnév és „40 számla vevőjeként azonosítva”, alatta egy nagy százalék és egy zöld sáv.
   - **Teendők lista**: mindegyik sorra koppints rá.
     - „N kérdés vár válaszra” → visszavisz a kérdéshez.
     - „N dolgot nézzen meg” → a jelzésekhez ugrik.
     - „Jóváhagyás” → a 4. lépésre visz.
   - A lépéssávon piros pont jelzi, hol van még teendő.
   - Szűrők (Mind / Hiányzik / Nézze meg / Javított / Eltér a mintától): mindegyikre kattints.
   - **Nézze meg** jelzés (pl. „Egy időszak számlája hiányzik”) → megnyílik az érintett mutató (villanyszámla).
   - Bármelyik sorra kattintva oldalt kinyílik a „Honnan jön?” lap: érték, számítás, forrásdokumentumok.
     Esc, az X vagy a háttérre kattintás bezárja.
   - Egy **Hiányzik** sor (piros): a lapon ott rögtön megválaszolható. → „Pótolva”, a sor kiegészül, a százalék nő.
   - **Javítás kézzel**: írj be új értéket és egy indoklást. → Mentés után a sor „Kézzel javítva”, és az összesítők
     (pl. teljes energia, CO₂) újraszámolódnak. „Eredeti visszaállítása” → visszaáll az eredeti érték.
   - **Összevetés a mintával**: „X / 54 mező egyezik · pont / 30”. „Az eltérők megmutatása” → csak az eltérők látszanak.
     Egy eltérő sorban „Minta: …” áll, a lapon pedig a teendő.
   - **Mit jelent ez nekem?**: közérthető összefoglaló, minden pont alatt az „Alapja: …” mezőkkel.
   - **Az ágazatához képest** (internet kell, Eurostat): két kártya („Átlag alatt” zöld, „Átlag felett” piros), skálával.
   - **Így csökkenthetnek**: javaslatok, kattintásra a részletek és a feltételezések.
   - **Évről évre**: „Kitalált tavalyi év” → táblázat a változással.
     Cél hozzáadása (pl. −10% 2027-ig) → megjelenik a célok között.
   - **NAV Online Számla**: töltsd fel a `data/demo_nav/01_NAV_online_szamla_export_FIKTIV.xml` fájlt. → „N tétel beolvasva”.
4. **Letöltés**
   - Jóváhagyás előtt a PDF-ek mellett „tervezet” címke áll. Írd be a neved → „Jóváhagyom”. → Zöld pipa, a címkék eltűnnek.
   - Töltsd le mind a 7 fájlt (jelentés PDF, kérdőív PDF/Excel, JSON, CSV, VSME Excel, xBRL), és nyisd is meg őket.
     A PDF-ben jóváhagyás nélkül „NINCS JÓVÁHAGYVA – tervezet” áll.
   - „A kitöltött kérdőív” lenyitva: a hiányzó válaszok pirosak.
   - „Más kérdőívet kér a partnere?” → saját kérdőív-JSON feltöltése, majd „Vissza az alapra”.

## 3. Saját feltöltés

1. **Egy cég mappája**: „Mappa kiválasztása”, majd pl. `data/MKIK_ESG_versenyzoi_csomag/mintacegek/02_Precizfem_Kft`.
   → „N fájl megérkezett”, a cég ki van választva, a feldolgozás csak a „Feldolgozás indítása” gombra indul.
2. **Két cég egy ZIP-ben** (csomagold be a 01 és a 03 mappát egy ZIP-be) → „2 céget találtunk”.
   Amíg nem választasz, a gomb tiltva van.
3. **ZIP a ZIP-ben** → érthető hibaüzenet: „Csomagolja ki… A cégmappában legyen ott a 00_cegadatok.json.”
4. **Cégadatok nélkül** (a `00_cegadatok.json` nélkül) → figyelmeztetés, hogy mely mezők lesznek üresek.
   Az Ellenőrzésnél ez „Hiányos feltöltés” teendőként is ott van.
5. **Fogd és vidd**: húzz rá egy mappát a feltöltőmezőre. → A mező kiemelődik, elengedéskor indul a feltöltés.
6. Kamu fájl (pl. `.pdf`-re átnevezett szövegfájl) → kimarad, nem dolgozzuk fel.

## 4. Adatvédelem

1. Jobb felül a „Helyben” jelzés zöld. Rákattintva oldalt megnyílik az adatvédelmi lap.
2. AI-kapcsoló (csak ha a `.env`-ben be van állítva szolgáltató): bekapcsoláskor rákérdez.
   → A jelzés átvált „AI be”-re, a naplóba bekerül a hozzájárulás.
3. „Adataim végleges törlése” → megerősítés után minden törlődik, és az app az 1. lépéssel indul újra.

## 5. Ügyfelek (tanácsadói nézet)

1. A fejlécben az emberkés ikon → a gépen lévő cégek listája, készültséggel.
2. Megnyitás, „Új cég”, illetve törlés a „Törlés” lenyitásával.

## 6. Mobil és akadálymentesség

- Chrome/Safari fejlesztői eszközökben állítsd 390 px szélesre:
  - nem lehet oldalra görgetni;
  - a lapok alulról nyílnak;
  - a gombok elég nagyok.
- **Csak billentyűzettel** végig: Tab, Enter, Esc. A fókusz mindig látszik (kék keret).
- macOS-en Beállítások → Kisegítő lehetőségek → Mozgás csökkentése: az animációk elmaradnak, minden működik.

## 7. Automatikus ellenőrzés (main-re küldés előtt kötelező)

```bash
make test                                        # 92 teszt, mind zöld
PYTHONPATH=. .venv/bin/python tests/compare.py    # 01, 02, 03: 30.00/30
./rejtett_ceg.sh <a cég kicsomagolt mappája>      # kérdések a terminálban → kimenet_04.json, „Formátum: rendben.”
```

## Tudnivalók

- Az ágazati összevetéshez internet kell (Eurostat). Csak az ágazatkódot küldjük el, cégadatot nem.
- Az AI-kiolvasás csak akkor működik, ha a `.env`-ben van szolgáltató, és a felhasználó bekapcsolja.
- A munkamenetek 24 óra után maguktól törlődnek.
