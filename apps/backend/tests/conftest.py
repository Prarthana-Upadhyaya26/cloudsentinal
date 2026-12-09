import os

# Must be set before the app is imported (settings are read at import time).
os.environ["CS_DATABASE_URL"] = "sqlite://"
os.environ["CS_ADMIN_TOKEN"] = "test-admin"

from pathlib import Path  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sentinel_core.models import ScanResult  # noqa: E402
from sentinel_core.normalize import normalize  # noqa: E402
from sentinel_core.parsers import parse_reports  # noqa: E402
from sentinel_core.policy import evaluate, load_policy  # noqa: E402

from app import db  # noqa: E402
from app.main import app  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[3]
FIXTURES = REPO_ROOT / "packages/sentinel-core/tests/fixtures"
POLICY = REPO_ROOT / "policies/default.yaml"


@pytest.fixture
def client():
    db.Base.metadata.drop_all(db.engine)
    db.init_db()
    with TestClient(app) as c:
        yield c


@pytest.fixture
def api_key(client):
    r = client.post("/api/v1/repositories", json={"name": "org/demo"}, headers={"X-Admin-Token": "test-admin"})
    assert r.status_code == 201
    return r.json()["api_key"]


def make_result(reports_dir: Path, commit: str) -> dict:
    findings = normalize(parse_reports(reports_dir))
    decision = evaluate(findings, load_policy(POLICY))
    result = ScanResult(repo="org/demo", commit_sha=commit, branch="main", findings=findings, decision=decision)
    return result.model_dump(mode="json")


@pytest.fixture
def vulnerable_payload():
    return make_result(FIXTURES, "aaa111")


@pytest.fixture
def clean_payload(tmp_path):
    (tmp_path / "trivy-fs.json").write_text((FIXTURES / "trivy-fs-clean.json").read_text())
    return make_result(tmp_path, "bbb222")
