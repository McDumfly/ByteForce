PY ?= .venv/bin/python

.PHONY: run test check venv docker

venv:
	python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

run:
	$(PY) -m uvicorn app.main:app --reload --port 8000

test:
	$(PY) -m pytest -q

# A három mintacég kimenetének összevetése a fejlesztési referenciával (a verseny ellenorzo.py-jával)
check:
	@for c in 01_Kovaszos_Kenyer_Kft 02_Precizfem_Kft 03_Tiszaut_Trans_Kft; do \
	  id=$${c%%_*}; echo "== $$c"; \
	  $(PY) -m esg.cli data/MKIK_ESG_versenyzoi_csomag/mintacegek/$$c --answers tests/valaszok/$$id.json --out /tmp/esg_$$id.json >/dev/null && \
	  (cd data/MKIK_ESG_versenyzoi_csomag/kimeneti_formatum && $(abspath $(PY)) ellenorzo.py /tmp/esg_$$id.json ../fejlesztesi_referencia/$${c}_referencia.json); \
	done

docker:
	docker compose up --build
