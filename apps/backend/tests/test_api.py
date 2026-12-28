from pathlib import Path


def H(key):
    return {"X-API-Key": key}


def test_admin_required_to_create_repo(client):
    assert client.post("/api/v1/repositories", json={"name": "x"}).status_code == 401
    r = client.post("/api/v1/repositories", json={"name": "x"}, headers={"X-Admin-Token": "wrong"})
    assert r.status_code == 401


def test_duplicate_repo_conflict(client, api_key):
    r = client.post("/api/v1/repositories", json={"name": "org/demo"}, headers={"X-Admin-Token": "test-admin"})
    assert r.status_code == 409


def test_upload_requires_valid_key(client, vulnerable_payload):
    assert client.post("/api/v1/scans", json=vulnerable_payload).status_code == 401
    assert client.post("/api/v1/scans", json=vulnerable_payload, headers=H("cs_bad")).status_code == 401


def test_upload_and_query(client, api_key, vulnerable_payload):
    r = client.post("/api/v1/scans", json=vulnerable_payload, headers=H(api_key))
    assert r.status_code == 201
    scan_id = r.json()["scan_id"]
    assert r.json()["decision"] == "BLOCK"

    scan = client.get(f"/api/v1/scans/{scan_id}").json()
    assert scan["decision"] == "BLOCK"
    assert scan["critical_count"] == vulnerable_payload["decision"]["counts"]["critical"]
    assert scan["high_count"] == vulnerable_payload["decision"]["counts"]["high"]

    all_f = client.get(f"/api/v1/scans/{scan_id}/findings").json()
    assert {f["category"] for f in all_f} == {"sast", "dependency", "secret", "container", "iac"}
    assert all_f[0]["severity"] == "critical"  # sorted by severity

    blocking = client.get(f"/api/v1/scans/{scan_id}/findings", params={"blocking": True}).json()
    assert blocking and all(f["is_blocking"] for f in blocking)
    secrets_only = client.get(f"/api/v1/scans/{scan_id}/findings", params={"category": "secret"}).json()
    assert len(secrets_only) == 1

    repos = client.get("/api/v1/repositories").json()
    assert repos[0]["latest_scan"]["id"] == scan_id
    hist = client.get(f"/api/v1/repositories/{repos[0]['id']}/scans").json()
    assert [s["id"] for s in hist] == [scan_id]


def test_workflow_status_is_separate_and_idempotent(client, api_key, vulnerable_payload):
    scan_payload = vulnerable_payload.copy()
    scan_payload["workflow_run_id"] = "12345"
    scan_payload["workflow_run_attempt"] = 2
    scan = client.post("/api/v1/scans", json=scan_payload, headers=H(api_key))
    assert scan.status_code == 201
    assert scan.json()["decision"] == "BLOCK"

    workflow_payload = {
        "workflow_run_id": "12345",
        "run_attempt": 2,
        "workflow_name": "security-pipeline",
        "event_name": "push",
        "branch": "main",
        "commit_sha": "aaa111",
        "run_url": "https://github.com/org/demo/actions/runs/12345",
        "started_at": "2026-12-10T10:00:00Z",
        "job_results": {
            "scan": "success",
            "evaluate": "failure",
            "app-tests": "success",
            "report": "success",
            "deploy": "skipped",
        },
    }
    uploaded = client.post(
        "/api/v1/workflow-runs", json=workflow_payload, headers=H(api_key)
    )
    assert uploaded.status_code == 200
    assert uploaded.json()["conclusion"] == "failure"
    assert uploaded.json()["job_results"]["evaluate"] == "failure"

    repo = client.get("/api/v1/repositories").json()[0]
    assert repo["latest_scan"]["workflow_run_attempt"] == 2
    assert repo["latest_workflow_run"]["workflow_run_id"] == "12345"

    workflow_payload["job_results"] = {
        "scan": "success",
        "evaluate": "success",
        "app-tests": "success",
        "report": "failure",
        "deploy": "success",
    }
    updated = client.post(
        "/api/v1/workflow-runs", json=workflow_payload, headers=H(api_key)
    )
    assert updated.status_code == 200
    assert updated.json()["id"] == uploaded.json()["id"]
    assert updated.json()["conclusion"] == "success"
    assert len(client.get(f"/api/v1/repositories/{repo['id']}/workflow-runs").json()) == 1


def test_app_test_failure_fails_workflow_even_when_deploy_is_skipped(client, api_key):
    payload = {
        "workflow_run_id": "app-test-failure",
        "run_attempt": 1,
        "workflow_name": "security-pipeline",
        "event_name": "push",
        "run_url": "https://github.com/org/demo/actions/runs/54321",
        "started_at": "2026-12-10T10:00:00Z",
        "job_results": {
            "scan": "success",
            "evaluate": "success",
            "app-tests": "failure",
            "deploy": "skipped",
        },
    }

    response = client.post(
        "/api/v1/workflow-runs",
        json=payload,
        headers=H(api_key),
    )

    assert response.status_code == 200
    assert response.json()["conclusion"] == "failure"
    assert response.json()["job_results"]["app-tests"] == "failure"


def test_workflow_status_requires_repository_key_and_gate_jobs(client, api_key):
    payload = {
        "workflow_run_id": "12345",
        "run_attempt": 1,
        "workflow_name": "security-pipeline",
        "event_name": "push",
        "run_url": "https://github.com/org/demo/actions/runs/12345",
        "started_at": "2026-12-10T10:00:00Z",
        "job_results": {"scan": "success", "evaluate": "success"},
    }
    assert client.post("/api/v1/workflow-runs", json=payload).status_code == 401
    assert (
        client.post("/api/v1/workflow-runs", json=payload, headers=H(api_key)).status_code
        == 422
    )


def _test_report_payload(run_id="ci-123", run_attempt=1):
    fixture = Path(__file__).parent / "fixtures" / "junit-report.xml"
    return {
        "run_id": run_id,
        "run_attempt": run_attempt,
        "commit_sha": "abc123",
        "branch": "main",
        "started_at": "2026-12-10T10:00:00Z",
        "completed_at": "2026-12-10T10:01:00Z",
        "junit_xml": fixture.read_text(),
    }


def test_junit_report_upload_returns_normalized_tests_and_history(client, api_key):
    response = client.post(
        "/api/v1/test-runs",
        json=_test_report_payload(),
        headers=H(api_key),
    )

    assert response.status_code == 200
    run = response.json()
    assert run["repo_id"] == 1
    assert run["run_id"] == "ci-123"
    assert run["run_attempt"] == 1
    assert run["commit_sha"] == "abc123"
    assert run["status"] == "failed"
    assert run["test_count"] == 3
    retry_test = next(test for test in run["tests"] if test["name"] == "test_recovers_after_retry")
    assert retry_test["suite_name"] == "unit-tests"
    assert retry_test["test_identity"] == "unit-tests::sample.MathTests::test_recovers_after_retry"
    assert retry_test["status"] == "passed"
    assert retry_test["retry_count"] == 1
    assert retry_test["failure_message"] == "temporary network issue"
    failed_test = next(test for test in run["tests"] if test["status"] == "failure")
    assert failed_test["duration_seconds"] == 0.008
    assert "response.status_code" in failed_test["failure_details"]

    repo_runs = client.get("/api/v1/repositories/1/test-runs")
    assert repo_runs.status_code == 200
    assert repo_runs.json()[0]["id"] == run["id"]
    detail = client.get(f"/api/v1/test-runs/{run['id']}")
    assert detail.status_code == 200
    assert len(detail.json()["tests"]) == 3


def test_node_native_junit_report_with_direct_testcases_is_ingested(client, api_key):
    payload = _test_report_payload(run_id="node-native")
    payload["junit_xml"] = (
        "<testsuites><testsuites>"
        '<testcase name="GET /health reports that the app is healthy" '
        'time="0.021873" classname="test" />'
        '<testcase name="GET /users returns the matching user" '
        'time="0.004463" classname="test" />'
        "</testsuites></testsuites>"
    )

    response = client.post(
        "/api/v1/test-runs",
        json=payload,
        headers=H(api_key),
    )

    assert response.status_code == 200
    run = response.json()
    assert run["test_count"] == 2
    assert {test["name"] for test in run["tests"]} == {
        "GET /health reports that the app is healthy",
        "GET /users returns the matching user",
    }


def test_junit_report_requires_repository_api_key(client):
    assert (
        client.post("/api/v1/test-runs", json=_test_report_payload()).status_code
        == 401
    )


def test_junit_quarantine_property_is_persisted_and_returned_in_history(
    client, api_key
):
    payload = _test_report_payload()
    payload["junit_xml"] = (
        '<testsuite name="unit">'
        '<testcase classname="sample.Tests" name="flaky" time="0.5">'
        '<properties><property name="cloudsentinel.quarantined" value="true" />'
        "</properties>"
        '<failure message="temporary outage" type="AssertionError">retry later</failure>'
        "</testcase>"
        "</testsuite>"
    )
    response = client.post(
        "/api/v1/test-runs",
        json=payload,
        headers=H(api_key),
    )

    assert response.status_code == 200
    test_case = response.json()["tests"][0]
    assert test_case["quarantined"] is True
    history = client.get(
        "/api/v1/repositories/1/test-history",
        params={"test_identity": "unit::sample.Tests::flaky"},
    )
    assert history.status_code == 200
    assert history.json()["observations"][0]["quarantined"] is True


def test_junit_report_rejects_malformed_and_empty_reports(client, api_key):
    payload = _test_report_payload()
    payload["junit_xml"] = "<testsuites><testsuite>"
    malformed = client.post("/api/v1/test-runs", json=payload, headers=H(api_key))
    assert malformed.status_code == 422
    assert "malformed JUnit XML" in malformed.json()["detail"]

    payload["junit_xml"] = "  \n"
    empty = client.post("/api/v1/test-runs", json=payload, headers=H(api_key))
    assert empty.status_code == 422
    assert "must not be empty" in empty.json()["detail"]

    payload["junit_xml"] = '<testsuite name="empty" tests="0" />'
    no_cases = client.post("/api/v1/test-runs", json=payload, headers=H(api_key))
    assert no_cases.status_code == 422
    assert "contains no testcases" in no_cases.json()["detail"]


def test_junit_upload_is_idempotent_and_run_attempts_are_distinct(client, api_key):
    payload = _test_report_payload()
    first = client.post("/api/v1/test-runs", json=payload, headers=H(api_key))
    repeated = client.post("/api/v1/test-runs", json=payload, headers=H(api_key))
    assert first.status_code == repeated.status_code == 200
    assert first.json()["id"] == repeated.json()["id"]
    assert repeated.json()["test_count"] == 3

    retry_payload = _test_report_payload(run_attempt=2)
    retried = client.post("/api/v1/test-runs", json=retry_payload, headers=H(api_key))
    assert retried.status_code == 200
    assert retried.json()["id"] != first.json()["id"]
    assert retried.json()["run_attempt"] == 2
    assert len(client.get("/api/v1/repositories/1/test-runs").json()) == 2


def test_block_then_fix_compare(client, api_key, vulnerable_payload, clean_payload):
    a = client.post("/api/v1/scans", json=vulnerable_payload, headers=H(api_key)).json()["scan_id"]
    b = client.post("/api/v1/scans", json=clean_payload, headers=H(api_key)).json()
    assert b["decision"] == "PASS"

    diff = client.get(f"/api/v1/scans/{a}/compare/{b['scan_id']}").json()
    assert len(diff["fixed"]) == len(vulnerable_payload["findings"])
    assert diff["new"] == [] and diff["unchanged_count"] == 0

    trend = client.get("/api/v1/stats/trends").json()
    assert [t["decision"] for t in trend] == ["BLOCK", "PASS"]  # oldest first


def test_deployment_flow(client, api_key, clean_payload):
    sid = client.post("/api/v1/scans", json=clean_payload, headers=H(api_key)).json()["scan_id"]
    r = client.post(
        "/api/v1/deployments",
        json={"scan_id": sid, "status": "success", "url": "http://localhost:8080"},
        headers=H(api_key),
    )
    assert r.status_code == 201
    assert client.get(f"/api/v1/scans/{sid}/deployments").json()[0]["status"] == "success"


def test_deployment_for_other_repos_scan_rejected(client, api_key, clean_payload):
    sid = client.post("/api/v1/scans", json=clean_payload, headers=H(api_key)).json()["scan_id"]
    other = client.post(
        "/api/v1/repositories", json={"name": "org/other"}, headers={"X-Admin-Token": "test-admin"}
    ).json()["api_key"]
    r = client.post("/api/v1/deployments", json={"scan_id": sid, "status": "success"}, headers=H(other))
    assert r.status_code == 403


def test_not_found(client):
    assert client.get("/api/v1/scans/999").status_code == 404
    assert client.get("/api/v1/scans/1/findings").status_code == 404
