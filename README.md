# CloudSentinel

A DevSecOps gate: scan pushes to `main` and pull requests with Semgrep + Trivy, decide with a policy engine, block unsafe deployments, and deploy passing trusted builds to local Kubernetes (Docker Desktop).

## Status

| Milestone | State |
|---|---|
| 1. Security engine (`sentinel-core`, policies, pipeline, targets) | Implemented; 22 core tests pass; real vulnerable and secure scans verified |
| 2. FastAPI + PostgreSQL + React dashboard | Implemented; Alembic migrations, 8 backend tests, Docker Compose, PostgreSQL, API, and dashboard verified locally |
| 3. Kubernetes deployment + polish | Secure target deployed and health-checked on Docker Desktop Kubernetes; GitHub workflow deployment awaits a self-hosted runner |

The JSON fixtures in `packages/sentinel-core/tests/fixtures/` are hand-written to match Trivy/Semgrep schemas. Real scans are available through `make scan-vuln` and `make scan-secure`.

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
make scan-vuln      # needs semgrep, trivy, docker; non-zero is expected for BLOCK
make scan-secure    # expect PASS
```

## Run the platform locally

```bash
docker compose -f deploy/docker-compose.yml up --build -d  # Postgres + API :8000 + dashboard :8080
curl -X POST localhost:8000/api/v1/repositories -H "X-Admin-Token: dev-admin" \
     -H "Content-Type: application/json" -d '{"name":"you/cloudsentinel"}'   # returns api_key once
```

The API key is shown once. Keep it private; put it in the GitHub `CS_API_KEY` repository secret and set `CS_API_URL` to an address reachable from the self-hosted runner. For a runner on this machine, use `http://localhost:8000`.

The Compose backend applies Alembic migrations before starting. For a non-Docker backend, configure `CS_DATABASE_URL` to a reachable database, then run `make migrate` before starting Uvicorn from `apps/backend`.

Stop the local stack with `docker compose -f deploy/docker-compose.yml down`. Do not expose the development admin token or local database credentials publicly.

## Kubernetes deploy

The Helm chart deploys either test target to a local cluster using an image already built by the workflow:

```bash
helm lint deploy/helm/target-app
kubectl config use-context docker-desktop
docker build -t secure-app:local targets/secure-app
helm upgrade --install secure-app deploy/helm/target-app \
  -f deploy/helm/target-app/values/secure-app.yaml
```

For CI deployment:

1. Enable Kubernetes in Docker Desktop, then confirm `kubectl config get-contexts` lists `docker-desktop` and `kubectl cluster-info` succeeds.
2. Register a repository self-hosted Actions runner on this machine (Repo Settings -> Actions -> Runners). Ensure the runner process can access Docker and kubectl; the workflow installs Helm 4.3.3.
3. Optionally add the GitHub `CS_API_URL` variable and `CS_API_KEY` secret to enable scan uploads.
4. Push the changes to `main` or dispatch `security-pipeline` with `secure-app` to exercise deployment. `vulnerable-app` should be blocked before deployment. Self-hosted jobs are skipped for pull requests.

The vulnerable target's Helm values are intentionally insecure and must only be used in an isolated test cluster.

The production-oriented Azure deployment remains optional and has not been configured.

See [docs/test-report.md](docs/test-report.md) for verified results and [docs/demo-script.md](docs/demo-script.md) for a demo walkthrough.

## Pipeline

`scan` (Semgrep, Trivy fs/image/config) -> `evaluate` (policy gate, exit 1 = BLOCK) -> `deploy` (`needs: evaluate`, self-hosted runner, Helm to Docker Desktop Kubernetes).
`report` uploads results to the backend and never affects the gate.

## Self-hosted runner (for local Kubernetes deploy)

Repo Settings -> Actions -> Runners -> New self-hosted runner, on the machine running Docker Desktop with Kubernetes enabled. Add repository variable `CS_API_URL` and secret `CS_API_KEY` if you want CI reports uploaded to the local backend.

## Safety

`targets/vulnerable-app` is intentionally insecure and its credentials are fake. Never deploy it outside a local test cluster.
