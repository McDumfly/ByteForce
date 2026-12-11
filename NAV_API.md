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
5. Tesztek: `pytest tests/test_nav_api.py` (álszerverrel); `NAV_LIVE=1 pytest tests/test_nav_api.py` a valódi NAV-teszt-API-t is hívja, `.env.nav`-val a saját fiókot is.

Az ESG-hez a **bejövő** (INBOUND) számlák kellenek (áram, gáz, üzemanyag). A tesztkörnyezetben csak az a számla bejövő, amit egy másik teszt-adózó állít ki rád vevőként.
