# CloudSentinel test report

Last verified: 2026-12-09

## Automated checks

| Check | Result |
|---|---|
| Core unit tests | 22 passed |
| Backend API tests | 8 passed against in-memory SQLite |
| Dashboard TypeScript/Vite production build | Passed |
| Docker Compose configuration | Passed |
| Docker Compose PostgreSQL + API + dashboard | Started; PostgreSQL healthy, API `/healthz` and `/docs` returned 200, dashboard returned 200 |
| Alembic migration from an empty SQLite database | Upgrade and `alembic check` passed |
| Alembic migration state in Compose PostgreSQL | Initial revision stamped; API restarted and existing scan data remained accessible |
| PostgreSQL scan ingestion/query | Passed with 1,500 vulnerable-target findings across all five categories |
| Docker Desktop Kubernetes deployment | Secure target rollout succeeded; `/health` and `/users?name=alice` returned expected responses |
| Vulnerable target real scans | BLOCK; findings in SAST, dependency, secret, container, and IaC categories |
| Secure target real scans | PASS; 0 critical/high/medium findings and 3 low IaC findings |
| Helm chart | Linted locally; live cluster rollout still requires a configured Kubernetes context |

The vulnerable scan produces many findings because the test image intentionally uses outdated packages. Its report is generated locally under the ignored `reports/` directory and is not committed.

## Scope and limitations

- Scanner success validates only the configured checks and policy; it is not proof that an application is completely secure.
- CI has not yet been run on GitHub.
- The Compose stack uses its development admin token and credentials; do not expose it beyond local development.
- The GitHub self-hosted-runner deployment workflow and Azure deployment have not yet been verified.
