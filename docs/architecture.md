# CloudSentinel architecture

## Data flow

```text
Git push
  -> GitHub Actions scans source, dependencies/secrets, image, and IaC
  -> sentinel-core normalizes Semgrep/Trivy JSON and evaluates policies
  -> a BLOCK fails the evaluate job; only PASS can reach deployment
  -> report job uploads scan data to FastAPI (best-effort, outside the gate)
  -> PostgreSQL stores repositories, scan decisions, findings, and deployments
  -> React dashboard reads the API for status, findings, history, and comparisons
```

The policy gate is deliberately independent of the API, so backend availability cannot make an unsafe deployment pass. Scanner output is also uploaded when the gate blocks.

## Components

- `packages/sentinel-core`: scanner adapters, normalized `Finding`/`ScanResult` models, stable fingerprints, policy evaluation, and `sentinel evaluate|upload`.
- `.github/workflows/security-pipeline.yml`: scan, evaluate, optional report, and gated local deployment.
- `apps/backend`: authenticated scan ingestion and read APIs for repositories, findings, scan comparisons, trends, and deployment records.
- `apps/dashboard`: React views for overview, scan detail, history, and comparisons.
- `targets/secure-app` and `targets/vulnerable-app`: controlled fixtures for PASS/BLOCK experiments.
- `deploy/docker-compose.yml`: local PostgreSQL, API, and dashboard. Alembic migrations are applied before the API starts.
- `deploy/helm/target-app`: local Kubernetes chart for either target image.

## Persistent data model

`repositories` own API keys and scans. A scan stores commit/workflow metadata, the policy decision and severity counts. Findings belong to a scan and include their scanner category, severity, fingerprint, location/package, remediation, and blocking status. Deployment records reference the scan they followed. API keys are stored as SHA-256 hashes, not plaintext.

## API

- `POST /api/v1/scans`: ingest a normalized scan result using a repository API key.
- `GET /api/v1/repositories` and `/api/v1/repositories/{id}/scans`: repository overview/history.
- `GET /api/v1/scans/{id}` and `/api/v1/scans/{id}/findings`: scan and findings detail.
- `GET /api/v1/scans/{base}/compare/{head}`: new/fixed/unchanged finding comparison.
- `GET /api/v1/stats/trends`: scan decisions and finding counts for dashboard charts.
- `POST /api/v1/deployments` and `GET /api/v1/scans/{id}/deployments`: deployment records.

The repository-creation endpoint is admin-token protected. The Compose admin token and database credentials are development-only.
