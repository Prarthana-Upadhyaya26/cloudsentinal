#!/usr/bin/env bash
# Usage: scripts/scan.sh vulnerable-app|secure-app
# Runs Semgrep + Trivy (fs, image, config) on a target and evaluates the policy.
set -euo pipefail
cd "$(dirname "$0")/.."

T="${1:?usage: scripts/scan.sh vulnerable-app|secure-app}"
[ -d "targets/$T" ] || { echo "no such target: targets/$T"; exit 64; }

for tool in semgrep trivy docker; do
  command -v "$tool" >/dev/null || { echo "missing tool: $tool (see README)"; exit 127; }
done
docker info >/dev/null 2>&1 || { echo "Docker is not running. Start Docker Desktop."; exit 127; }

PY="${PYTHON:-python3}"
rm -rf reports && mkdir reports

echo "== Semgrep =="
semgrep scan --config policies/semgrep/ --metrics=off --json -o reports/semgrep.json "targets/$T"

echo "== Trivy fs (dependencies + secrets) =="
trivy fs --scanners vuln,secret --format json -o reports/trivy-fs.json "targets/$T"

echo "== Docker build + Trivy image =="
docker build -t "$T:scan" "targets/$T" && trivy image --format json -o reports/trivy-image.json "$T:scan"

echo "== Trivy config (Dockerfile + Kubernetes) =="
trivy config --format json -o reports/trivy-config.json "targets/$T"

for report in semgrep.json trivy-fs.json trivy-image.json trivy-config.json; do
  [ -s "reports/$report" ] || { echo "missing or empty scanner report: reports/$report"; exit 1; }
done

echo "== CloudSentinel policy decision =="
"$PY" -m sentinel_core.cli evaluate --policy policies/default.yaml --reports reports --output reports/result.json --show-all
