# CloudSentinel demo

## Before the demo

1. Start Docker Desktop and run `docker compose -f deploy/docker-compose.yml up --build -d`.
2. Open the dashboard at `http://localhost:8080` and API docs at `http://localhost:8000/docs`.
3. Ensure Semgrep, Trivy, Docker, and the `sentinel` CLI are installed.

## Vulnerable-to-secure flow

1. From the repository root, run `make scan-vuln`. A non-zero exit is expected: the policy engine returns `BLOCK`.
2. Show `reports/result.json` and confirm findings include `sast`, `dependency`, `secret`, `container`, and `iac`.
3. Run `make scan-secure`. It should return success with `PASS`; the current secure fixture has only low-severity IaC findings.
4. In GitHub Actions, dispatch `security-pipeline` with `vulnerable-app` to show the policy gate preventing deployment. Dispatch it with `secure-app` to permit deployment once the self-hosted runner and local Kubernetes context are configured.
5. Explain that findings are scanner output normalized by `sentinel-core`, then evaluated against `policies/default.yaml`; the backend and dashboard provide history and visibility.

Never deploy `vulnerable-app` outside an isolated local test cluster.
