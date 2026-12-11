#!/usr/bin/env bash
# A rejtett cég (04) feldolgozása a beadási ablakban (21:50–22:00), egy paranccsal:
#   ./rejtett_ceg.sh <a 04-es cég kicsomagolt mappája>
# Felteszi a hiánypótló kérdéseket a terminálban, elkészíti a kimenet_04.json / .csv fájlt,
# és lefuttatja rajta a verseny formátum-ellenőrzőjét. Ezt kell feltölteni a csapatfelületre.
set -euo pipefail
DIR="${1:?Add meg a cég mappáját}"
cd "$(dirname "$0")"
PY=.venv/bin/python; [ -x "$PY" ] || PY=python3
echo "FIGYELEM: a szkennelt dokumentumokhoz AI-kiolvasást engedélyezünk (--ai). Csak a kitakart oldalképek kerülnek át" >&2
echo "         a .env-ben beállított szolgáltatóhoz; Excel/HR/szöveg nem. Kikapcsolás: ESG_AI=0 ./rejtett_ceg.sh <mappa>" >&2
AI=--ai; [ "${ESG_AI:-1}" = "0" ] && AI=""
$PY -m esg.cli "$DIR" $AI --kerdez --answers valaszok_04.json --out kimenet_04.json --csv kimenet_04.csv
echo; echo "== Formátum-ellenőrzés (ellenorzo.py):"
(cd data/MKIK_ESG_versenyzoi_csomag/kimeneti_formatum && ../../../$PY ellenorzo.py ../../../kimenet_04.json) || true
$PY -m esg.cli "$DIR" $AI --answers valaszok_04.json --reszletes --out reszletes_04.json 2>/dev/null
echo; echo "Kész: kimenet_04.json (feltöltendő), kimenet_04.csv, reszletes_04.json (források)."
