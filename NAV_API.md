# NAV Online Számla – élő lekérdezés (csak olvasás)

1. Elsődleges felhasználóként (KAÜ / Ügyfélkapu+) a NAV Felhasználókezelőben (éles: onlineszamla.nav.gov.hu → Felhasználók, teszt: uam-test.nav.gov.hu) hozz létre **technikai felhasználót**, adj neki számla-lekérdezési jogot, és generáld az XML aláírókulcsot és cserekulcsot.
2. A projekt gyökerében hozd létre a `.env.nav` fájlt (gitignore-olt):
   ```
   NAV_LOGIN=...
   NAV_PASSWORD=...
   NAV_SIGN_KEY=...
   NAV_EXCHANGE_KEY=...
   NAV_TAX_NUMBER=12345678
   NAV_ENV=prod        # vagy test
   ```
3. Próba: `.venv/bin/python -m esg.nav_api --csak-teszt`, majd `.venv/bin/python -m esg.nav_api --tol 2025-01-01 --ig 2025-12-31 --irany INBOUND`
4. Felületen: Eredmények → NAV Online Számla → „Lekérés a NAV-ból” (ha nincs `.env.nav`, az adatok ott is megadhatók, nem mentjük el őket).
5. Tesztek: `pytest tests/test_nav_api.py tests/test_nav_mock.py` (offline); `NAV_LIVE=1 pytest tests/test_nav_api.py` a valódi NAV-teszt-API-t is hívja, `.env.nav`-val a saját fiókot is.

## Demó NAV (valódi fiók nélkül)

Az `esg/nav_mock.py` helyi NAV-álszerver: ugyanazokat a hibakódokat adja, mint a NAV (INVALID_SECURITY_USER, INVALID_REQUEST_SIGNATURE, REQUEST_ID_NOT_UNIQUE, INVALID_TIMESTAMP, BAD_QUERY_PARAM_RANGE_EXCEEDED…), lapoz, STORNO-t és gzip-es számlát is ad. A számlái fiktívek (a `data/demo_nav` export három energiaszámlája a 01-es mintacéghez + egy irodaszer-, egy sztornó- és két kimenő számla).
- Felületen: „Kipróbálás demó NAV-fiókkal” gomb, vagy a Technikai felhasználónál „Demó NAV”.
- Parancssorból: `NAV_ENV=mock NAV_LOGIN=demoesgs0000001 NAV_PASSWORD=Demo-NAV-2025 NAV_SIGN_KEY=de-mo00-demoalairokulcs00000001 NAV_TAX_NUMBER=12345678 .venv/bin/python -m esg.nav_api --tol 2025-01-01 --ig 2025-12-31`
- Önálló HTTP-szerverként: `python -m esg.nav_mock --port 8765`, és `NAV_MOCK_URL=http://127.0.0.1:8765/invoiceService/v3`.

A `tests/test_nav_mock.py` minden kérésünket, az álszerver minden válaszát és számláját a NAV hivatalos XSD-ivel ellenőrzi (`tests/nav_xsd/`, forrás: github.com/nav-gov-hu/Online-Invoice és nav-gov-hu/Common), a hivatalos mintakérés aláírását visszaszámolja, és megnézi, hogy a demó NAV-lekérés ugyanazt az eredményt adja, mint az XML-export feltöltése. Az XSD-tesztekhez `lxml` kell (`pip install lxml`), enélkül kimaradnak.

## Tudnivalók a valódi NAV-hoz
- Lekérdezés legfeljebb 35 napos szeletekben (a kliens magától szeletel), oldalanként max. 100 tétel.
- A NAV kb. 1 kérés/mp/IP felett lassít, ezért a kliens éles/teszt módban kérésenként 1 mp-et vár: 100 számla ≈ 2 perc.
- A tesztkörnyezet (onlineszamla-test / uam-test.nav.gov.hu) külön regisztráció, az éles kulcsok ott nem működnek. Ott előfordul, hogy a képviseleti jog nem látszik („egy adózónál sem rendelkezik élő képviseleti joggal”); ezt a NAV GitHub-issue-ban javítja.

Az ESG-hez a **bejövő** (INBOUND) számlák kellenek (áram, gáz, üzemanyag). A tesztkörnyezetben csak az a számla bejövő, amit egy másik teszt-adózó állít ki rád vevőként.
