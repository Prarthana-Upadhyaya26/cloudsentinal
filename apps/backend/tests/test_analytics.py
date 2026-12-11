from __future__ import annotations

from datetime import datetime, timedelta, timezone


def _report(run_id: str, attempt: int, completed: datetime, xml: str) -> dict:
    return {
        "run_id": run_id,
        "run_attempt": attempt,
        "commit_sha": f"{run_id}-commit",
        "branch": "main",
        "started_at": (completed - timedelta(minutes=2)).isoformat(),
        "completed_at": completed.isoformat(),
        "junit_xml": xml,
    }


def _case(name: str, duration: str, result: str = "") -> str:
    return (
        f'<testcase classname="analytics.Checks" name="{name}" time="{duration}">'
        f"{result}</testcase>"
    )


def _run_xml(index: int) -> str:
    flaky_result = (
        f'<failure message="Connection timed out after {120 + index} ms">'
        "upstream did not respond</failure>"
        if index in {1, 3}
        else ""
    )
    retry_result = (
        '<flakyFailure message="transient response" />' if index in {0, 4} else ""
    )
    return (
        '<testsuite name="checks">'
        + _case("unstable", "0.5", flaky_result)
        + _case("retried", "0.4", retry_result)
        + _case("slow", ["1.0", "1.1", "0.9", "1.0", "1.0", "2.0"][index])
        + _case("steady", "0.2")
        + "</testsuite>"
    )


def _upload(client, api_key: str, report: dict):
    return client.post(
        "/api/v1/test-runs",
        json=report,
        headers={"X-API-Key": api_key},
    )


def test_analytics_exposes_evidence_methods_and_history_window(client, api_key):
    start = datetime(2026, 12, 1, tzinfo=timezone.utc)
    for index in range(6):
        report = _report(
            f"run-{index}",
            1,
            start + timedelta(days=index),
            _run_xml(index),
        )
        response = _upload(client, api_key, report)
        assert response.status_code == 200

    rerun = _report(
        "run-5",
        2,
        start + timedelta(days=5, minutes=5),
        _run_xml(5),
    )
    assert _upload(client, api_key, rerun).status_code == 200

    analytics = client.get("/api/v1/repositories/1/test-analytics")
    assert analytics.status_code == 200
    result = analytics.json()

    trend = result["pass_fail"]
    assert trend["status"] == "ready"
    assert "highest attempt" in trend["method"]
    assert trend["history_window"]["observed_runs"] == 6
    assert len(trend["history_window"]["run_ids"]) == 6
    assert trend["points"][-1]["run_attempt"] == 2
    assert trend["points"][-1]["failed_count"] == 0
    assert trend["total_failed"] == 2

    flaky = result["flaky"]
    assert flaky["status"] == "ready"
    assert "2 or more passed/failed outcome transitions" in flaky["method"]
    unstable = next(
        candidate
        for candidate in flaky["candidates"]
        if candidate["name"] == "unstable"
    )
    assert unstable["transition_count"] >= 2
    assert len(unstable["evidence"]) == 6
    retried = next(
        candidate
        for candidate in flaky["candidates"]
        if candidate["name"] == "retried"
    )
    assert retried["retry_run_count"] == 2

    slowdowns = result["slowdowns"]
    slow_candidate = next(
        candidate
        for candidate in slowdowns["candidates"]
        if candidate["name"] == "slow"
    )
    assert slowdowns["history_window"]["window_size"] == 20
    assert "median of up to 10 earlier passing observations" in slowdowns["method"]
    assert slow_candidate["baseline_median_seconds"] == 1.0
    assert slow_candidate["slowdown_percent"] == 100.0
    assert len(slow_candidate["baseline_samples"]) == 5

    groups = result["failure_groups"]
    assert groups["status"] == "ready"
    group = next(
        item
        for item in groups["groups"]
        if item["normalized_message"] == "connection timed out after <number> ms"
    )
    assert group["failure_count"] == 2
    assert "connection" in group["common_terms"]
    assert len(group["evidence"]) == 2

    test_history = client.get(
        "/api/v1/repositories/1/test-history",
        params={"test_identity": unstable["test_identity"]},
    )
    assert test_history.status_code == 200
    details = test_history.json()
    assert details["flaky"]["flagged"] is True
    assert "4 pass/fail transitions" in details["flaky"]["explanation"]
    assert details["failure_groups"]["flagged"] is True
    assert len(details["observations"]) == 6
    assert details["observations"][1]["failure_details"] == "upstream did not respond"

    slow_history = client.get(
        "/api/v1/repositories/1/test-history",
        params={
            "test_identity": slow_candidate["test_identity"],
        },
    )
    assert slow_history.status_code == 200
    assert slow_history.json()["slowdown"]["flagged"] is True
    assert len(slow_history.json()["slowdown"]["baseline_samples"]) == 5


def test_test_history_returns_not_found_for_unknown_identity(client, api_key):
    response = client.get(
        "/api/v1/repositories/1/test-history",
        params={"test_identity": "missing::test"},
    )
    assert response.status_code == 404


def test_analytics_reports_insufficient_history_without_candidates(client, api_key):
    start = datetime(2026, 12, 1, tzinfo=timezone.utc)
    for index in range(2):
        xml = (
            '<testsuite name="checks">'
            + _case("new-test", "1.0")
            + "</testsuite>"
        )
        response = _upload(
            client,
            api_key,
            _report(f"short-run-{index}", 1, start + timedelta(days=index), xml),
        )
        assert response.status_code == 200

    response = client.get("/api/v1/repositories/1/test-analytics")
    assert response.status_code == 200
    result = response.json()

    assert result["pass_fail"]["status"] == "insufficient_history"
    assert result["pass_fail"]["history_window"]["observed_runs"] == 2
    assert result["flaky"]["status"] == "insufficient_history"
    assert result["flaky"]["candidate_count"] == 0
    assert result["flaky"]["insufficient_tests"][0]["observed_runs"] == 2
    assert result["slowdowns"]["status"] == "insufficient_history"
    assert result["slowdowns"]["candidate_count"] == 0
    assert result["failure_groups"]["status"] == "insufficient_history"
    assert result["failure_groups"]["groups"] == []

    details = client.get(
        "/api/v1/repositories/1/test-history",
        params={"test_identity": "checks::analytics.Checks::new-test"},
    ).json()
    assert details["flaky"]["flagged"] is None
    assert details["slowdown"]["flagged"] is None
    assert details["failure_groups"]["flagged"] is None
