# CloudSentinel

A DevSecOps gate: scan on every push (Semgrep + Trivy), decide with a policy engine, block unsafe deployments, and deploy passing builds to local Kubernetes (Docker Desktop).

## Status

| Milestone | State |
|---|---|
| 1. Security engine (`sentinel-core`, policies, pipeline, targets) | Scaffolded, unit-tested on hand-written fixtures |
| 2. FastAPI + PostgreSQL + React dashboard | Built: 8 backend tests pass, dashboard builds, CLI upload verified against a running API (SQLite) |
| 3. Helm + polish | Not started |

> The JSON fixtures in `packages/sentinel-core/tests/fixtures/` are hand-written to match Trivy/Semgrep schemas. Replace them with real scanner output (`make scan-vuln`) and re-run the tests.

## Layout

```
packages/sentinel-core/   parsers, Finding model, policy engine, `sentinel` CLI
policies/                 default.yaml, strict.yaml, semgrep/ custom rules
targets/secure-app        expected PASS
targets/vulnerable-app    expected BLOCK (one planted flaw per category)
.github/workflows/        security-pipeline, platform-ci, experiments
```

## Quick start

```bash
make install && make test
make scan-vuln      # needs semgrep, trivy, docker; expect BLOCK (exit 1)
make scan-secure    # expect PASS
```

## Run the platform locally

```bash
docker compose -f deploy/docker-compose.yml up --build      # Postgres + API :8000 + dashboard :8080
curl -X POST localhost:8000/api/v1/repositories -H "X-Admin-Token: dev-admin" \
     -H "Content-Type: application/json" -d '{"name":"you/cloudsentinel"}'   # returns api_key once
```

Put the key in the `CS_API_KEY` repo secret and `http://localhost:8000` in the `CS_API_URL` variable.
Dev without Docker: `cd apps/dashboard && npm i && npm run dev` (API at `VITE_API_URL`, default `localhost:8000`).
Tests: `pytest apps/backend`. The compose stack itself has not been run yet; only the backend (SQLite) and dashboard build were verified.

## Pipeline

`scan` (Semgrep, Trivy fs/image/config) -> `evaluate` (policy gate, exit 1 = BLOCK) -> `deploy` (`needs: evaluate`, self-hosted runner, `kubectl apply` to `docker-desktop`).
`report` uploads results to the backend (milestone 2) and never affects the gate.

## Self-hosted runner (for local Kubernetes deploy)

Repo Settings -> Actions -> Runners -> New self-hosted runner, on the machine running Docker Desktop with Kubernetes enabled. Add repo variable `CS_API_URL` and secret `CS_API_KEY` once the backend exists.

## Safety

`targets/vulnerable-app` is intentionally insecure and its credentials are fake. Never deploy it outside a local test cluster.
