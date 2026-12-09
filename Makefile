PYTHON ?= python3

.PHONY: install test test-core test-backend migrate scan-vuln scan-secure

install:
	$(PYTHON) -m pip install -e "packages/sentinel-core[dev]" -e "apps/backend[dev]"

test:
	$(MAKE) test-core
	$(MAKE) test-backend

test-core:
	$(PYTHON) -m pytest packages/sentinel-core -q

test-backend:
	$(PYTHON) -m pytest apps/backend -q

migrate:
	cd apps/backend && alembic upgrade head

# Real scans. Need semgrep, trivy and a running Docker. Non-zero from scan-vuln is expected.
scan-vuln:
	@./scripts/scan.sh vulnerable-app

scan-secure:
	@./scripts/scan.sh secure-app
