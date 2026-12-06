.PHONY: up up-dual down seed seed-dual check-standards lint dbt-deps dbt-build dbt-docs parity break-test-duplicate break-test-collation break-test-restore

PYTHON ?= python3
DBT ?= dbt
DBT_DIR = dbt_project

up:
	docker compose up -d postgres

up-dual:
	docker compose --profile dual-engine up -d

down:
	docker compose --profile dual-engine --profile bi down -v

seed:
	$(PYTHON) scripts/seed_both_engines.py --postgres-only

seed-dual:
	$(PYTHON) scripts/seed_both_engines.py --with-tsql

check-standards:
	$(PYTHON) scripts/check_layer_standards.py

lint:
	sqlfluff lint $(DBT_DIR)/models

dbt-deps:
	cd $(DBT_DIR) && $(DBT) deps --profiles-dir .

dbt-build:
	cd $(DBT_DIR) && $(DBT) build --profiles-dir .

dbt-docs:
	cd $(DBT_DIR) && $(DBT) docs generate --profiles-dir . && $(DBT) docs serve --profiles-dir . --port 8085

parity:
	$(PYTHON) scripts/run_parity_comparison.py

break-test-duplicate:
	$(PYTHON) scripts/break_data_test.py --scenario duplicate_subscription
	@echo "Now run 'make dbt-build' to watch the grain & reconciliation tests FAIL!"

break-test-collation:
	$(PYTHON) scripts/break_data_test.py --scenario unmapped_account
	@echo "Now run 'make dbt-build' to watch referential integrity tests FAIL!"

break-test-restore:
	$(PYTHON) scripts/seed_both_engines.py --postgres-only
	@echo "Clean raw data restored. Run 'make dbt-build' to verify green status."
