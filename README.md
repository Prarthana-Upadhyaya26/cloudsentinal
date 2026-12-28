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

## Test-result ingestion

JUnit XML reports can be uploaded separately from security scans and policy decisions. Authenticate `POST /api/v1/test-runs` with the repository's `X-API-Key`; include `run_id`, positive `run_attempt`, timezone-aware `started_at` and `completed_at`, optional `commit_sha` and `branch`, and the report as `junit_xml`:

```bash
curl -X POST http://localhost:8000/api/v1/test-runs \
  -H "X-API-Key: $CS_API_KEY" -H "Content-Type: application/json" \
  -d '{"run_id":"ci-123","run_attempt":1,"started_at":"2026-12-10T10:00:00Z","completed_at":"2026-12-10T10:01:00Z","junit_xml":"<testsuite name=\"unit\"><testcase classname=\"sample.Tests\" name=\"passes\" time=\"0.01\" /></testsuite>"}'
```

The API returns normalized test cases, and `GET /api/v1/repositories/{repo_id}/test-runs` lists runs while `GET /api/v1/test-runs/{id}` returns their test details.

Uploads are idempotent by repository, run ID, and run attempt: repeating an attempt updates its metadata and replaces its test cases. A later retry should use the same `run_id` with an incremented `run_attempt`. The parser records suite, class, test identity, final status, duration, and failure details; it recognizes JUnit `flakyFailure`, `flakyError`, `rerunFailure`, and `rerunError` markers as test retries. This ingestion path does not alter the security policy gate.

`platform-ci` now writes JUnit reports for the core and backend test jobs, stores them as short-lived artifacts, and uploads one combined report after both jobs finish. The upload is limited to trusted pushes to `main`, uses the same GitHub `CS_API_URL` repository variable and `CS_API_KEY` secret, and runs on a self-hosted runner so `http://localhost:8000` works when the backend runs on that machine. The report job is best-effort; a failed upload never turns a failed test job green. Do not upload each job separately with the same run ID and attempt: the later upload would replace the earlier test cases.

For a manual or another CI system, the CLI can combine reports in one request. `CS_API_KEY` avoids putting the secret on the command line:

```bash
CS_API_KEY=... sentinel upload-junit \
  --api https://cloudsentinel.example.com \
  --report reports/unit.xml --report reports/integration.xml \
  --run-id "$CI_RUN_ID" --run-attempt "$CI_RUN_ATTEMPT" \
  --started-at 2026-12-10T10:00:00Z --completed-at 2026-12-10T10:01:00Z \
  --commit "$CI_COMMIT_SHA" --branch "$CI_BRANCH"
```

The API limits the combined XML to 5 MB. If a GitHub-hosted uploader is preferred, `CS_API_URL` must be publicly reachable; `localhost` refers to that runner rather than your Mac.

`GET /api/v1/repositories/{repo_id}/test-analytics` calculates explainable baseline signals over the latest 20 distinct run IDs, using only the highest attempt for each ID. It requires five runs before classifying candidates. Flaky candidates need at least two pass/fail transitions or retries in at least two runs. Slowdowns compare the latest result to the median of up to 10 earlier passing observations, require at least five baseline samples, and flag increases of 25% or more. Failure groups match normalized error messages after replacing UUIDs, hexadecimal values, and numbers; a group requires two matching failures. Each signal response includes its method, history window, evidence, and an insufficient-history status where applicable. These are deterministic baseline heuristics, not predictions; seasonal or drift patterns from synthetic demo data are not treated as production rules.

The dashboard's **Test stability analytics** view presents the same run trends, candidates, baselines, normalized failure groups, and evidence for each signal.

### Reviewed pytest quarantine

The CI policy is review-first: analytics can flag a flaky candidate, but it never automatically removes a test from the blocking gate. A maintainer can add `@pytest.mark.quarantine` to a confirmed flaky pytest test. `platform-ci` then excludes marked tests from the blocking core/backend test steps and runs them in a separate non-blocking quarantine job. Both lanes still publish JUnit results; the quarantine marker is retained in the test-case record and shown in test-history drilldown. Unmarked tests continue to block CI on failure. A test remains quarantined until its marker is removed, so review the quarantine list regularly and move fixed tests back into the blocking lane.

The pytest marker and JUnit metadata plugin are provided by `sentinel-core`. CI loads it with `-p sentinel_core.pytest_quarantine`. The plugin writes `cloudsentinel.quarantined=true` into JUnit properties for marked cases. This workflow currently covers pytest; Robot Framework and other test runners need an equivalent way to emit that property before their results can be labeled in CloudSentinel.

```python
import pytest


@pytest.mark.quarantine
def test_known_intermittent_behavior():
    ...
```

### Express target tests

Run either target's Express smoke tests with Node 22 (from the repository root):

```bash
cd targets/secure-app # or targets/vulnerable-app
npm ci
npm test
npm run test:junit
```

The JUnit report is written to `reports/junit.xml`. On trusted pushes and manual workflow runs, the self-hosted report job uploads this report to the same CloudSentinel repository as the scan, using the GitHub workflow run ID and attempt. This upload is best-effort and does not affect either gate. Pull requests do not upload to the local backend.

These tests check normal `/health` and `/users` behavior; Semgrep and Trivy remain responsible for the separate security verdict. The vulnerable target's container runtime is unchanged. Test-history analytics require five distinct workflow run IDs; rerunning the same GitHub Actions run only increases its attempt and does not create another history observation. Six distinct runs are needed for five prior passing observations plus a latest run in the slowdown baseline.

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
3. Optionally add the GitHub `CS_API_URL` variable and `CS_API_KEY` secret to enable scan and workflow-status uploads.
4. Push the changes to `main` or dispatch `security-pipeline` with `secure-app` to exercise deployment. `vulnerable-app` should be blocked before deployment. Self-hosted jobs are skipped for pull requests.

The vulnerable target's Helm values are intentionally insecure and must only be used in an isolated test cluster.

The production-oriented Azure deployment remains optional and has not been configured.

See [docs/test-report.md](docs/test-report.md) for verified results and [docs/demo-script.md](docs/demo-script.md) for a demo walkthrough.

## Pipeline

`scan` (Semgrep, Trivy fs/image/config) and `app-tests` (Node 22 Express tests with a JUnit artifact) run independently. `evaluate` applies the security policy; `deploy` requires both `evaluate` and `app-tests` to succeed. A policy BLOCK remains a security decision, while a test failure remains a separate app-quality failure. `report` uploads scan results to the backend and never affects either gate. `report-status` separately records scan, evaluate, app-test, and deploy job outcomes after the workflow finishes. It is best-effort, uses the self-hosted runner only for trusted push/manual runs, and never changes the gate result.

## Self-hosted runner (for local Kubernetes deploy)

Repo Settings -> Actions -> Runners -> New self-hosted runner, on the machine running Docker Desktop with Kubernetes enabled. Add repository variable `CS_API_URL` and secret `CS_API_KEY` if you want scan results and trusted-run workflow statuses uploaded to the local backend. Pull requests do not run the self-hosted reporting jobs.

## Safety

`targets/vulnerable-app` is intentionally insecure and its credentials are fake. Never deploy it outside a local test cluster.
