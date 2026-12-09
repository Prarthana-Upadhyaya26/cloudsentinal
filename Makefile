.PHONY: install test scan-vuln scan-secure demo-block

install:
	pip3 install -e "packages/sentinel-core[dev]"

test:
	pytest packages/sentinel-core -q

# Local scan of a target (needs semgrep and trivy installed): make scan-vuln / scan-secure
scan-%:
	@t=$$([ "$*" = "vuln" ] && echo vulnerable-app || echo secure-app); \
	rm -rf reports && mkdir reports; \
	semgrep scan --config policies/semgrep/ --json -o reports/semgrep.json targets/$$t || true; \
	trivy fs --scanners vuln,secret --format json -o reports/trivy-fs.json targets/$$t; \
	docker build -t $$t:scan targets/$$t && trivy image --format json -o reports/trivy-image.json $$t:scan; \
	trivy config --format json -o reports/trivy-config.json targets/$$t; \
	sentinel evaluate --policy policies/default.yaml --reports reports
PYTHON ?= python3

.PHONY: install test scan-vuln scan-secure

install:
	$(PYTHON) -m pip3 install -e "packages/sentinel-core[dev]"

test:
	$(PYTHON) -m pytest packages/sentinel-core -q

# Real scans. Need semgrep, trivy and a running Docker. Exit code 1 = BLOCK.
scan-vuln:
	@./scripts/scan.sh vulnerable-app

scan-secure:
	@./scripts/scan.sh secure-app
