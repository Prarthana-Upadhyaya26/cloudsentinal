import httpx

from sentinel_core.cli import main


def _set_workflow_environment(monkeypatch):
    values = {
        "CS_API_URL": "http://localhost:8000",
        "CS_API_KEY": "cs_private_test_key",
        "CS_REPOSITORY": "org/demo",
        "CS_RUN_ID": "12345",
        "CS_RUN_ATTEMPT": "2",
        "CS_WORKFLOW_NAME": "security-pipeline",
        "CS_EVENT_NAME": "push",
        "CS_BRANCH": "main",
        "CS_COMMIT_SHA": "abc123",
        "CS_SERVER_URL": "https://github.com",
        "CS_RUN_STARTED_AT": "2026-12-10T10:00:00Z",
        "CS_JOB_SCAN": "success",
        "CS_JOB_EVALUATE": "failure",
        "CS_JOB_APP_TESTS": "success",
        "CS_JOB_DEPLOY": "skipped",
    }
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    return values


def test_upload_workflow_posts_status_without_printing_key(monkeypatch, capsys):
    values = _set_workflow_environment(monkeypatch)
    request_data = {}

    def fake_post(url, *, json, headers, timeout):
        request_data.update(
            url=url, payload=json, headers=headers, timeout=timeout
        )
        return httpx.Response(
            200,
            json={"workflow_run_id": "12345"},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx, "post", fake_post)

    assert main(["upload-workflow"]) == 0

    assert request_data["url"] == "http://localhost:8000/api/v1/workflow-runs"
    assert request_data["headers"]["X-API-Key"] == values["CS_API_KEY"]
    assert request_data["payload"]["run_attempt"] == 2
    assert request_data["payload"]["job_results"] == {
        "scan": "success",
        "evaluate": "failure",
        "app-tests": "success",
        "deploy": "skipped",
    }
    assert values["CS_API_KEY"] not in capsys.readouterr().out


def test_upload_workflow_requires_configuration(monkeypatch, capsys):
    monkeypatch.delenv("CS_API_URL", raising=False)

    assert main(["upload-workflow"]) == 2
    assert "CS_API_URL" in capsys.readouterr().err


def test_upload_workflow_uses_report_time_when_start_time_is_unavailable(
    monkeypatch, capsys
):
    values = _set_workflow_environment(monkeypatch)
    monkeypatch.delenv("CS_RUN_STARTED_AT")
    request_data = {}

    def fake_post(url, *, json, headers, timeout):
        request_data.update(payload=json)
        return httpx.Response(
            200,
            json={"workflow_run_id": "12345"},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx, "post", fake_post)

    assert main(["upload-workflow"]) == 0
    assert request_data["payload"]["started_at"]
    assert values["CS_API_KEY"] not in capsys.readouterr().out


def test_upload_junit_combines_reports_and_uses_api_key_environment(
    monkeypatch, capsys, tmp_path
):
    first_report = tmp_path / "core.xml"
    first_report.write_text(
        '<?xml version="1.0"?><testsuite name="core"><testcase name="passes" /></testsuite>'
    )
    second_report = tmp_path / "backend.xml"
    second_report.write_text(
        '<testsuites><testsuite name="backend"><testcase name="also passes" /></testsuite></testsuites>'
    )
    monkeypatch.setenv("CS_API_KEY", "cs_private_test_key")
    request_data = {}

    def fake_post(url, *, json, headers, timeout):
        request_data.update(url=url, payload=json, headers=headers, timeout=timeout)
        return httpx.Response(
            200,
            json={"run_id": "12345"},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx, "post", fake_post)

    assert (
        main(
            [
                "upload-junit",
                "--api",
                "http://localhost:8000/",
                "--report",
                str(first_report),
                "--report",
                str(second_report),
                "--run-id",
                "12345",
                "--run-attempt",
                "2",
                "--started-at",
                "2026-12-10T10:00:00Z",
                "--completed-at",
                "2026-12-10T10:01:00Z",
                "--commit",
                "abc123",
                "--branch",
                "main",
            ]
        )
        == 0
    )

    assert request_data["url"] == "http://localhost:8000/api/v1/test-runs"
    assert request_data["headers"]["X-API-Key"] == "cs_private_test_key"
    assert request_data["payload"] == {
        "run_id": "12345",
        "run_attempt": 2,
        "commit_sha": "abc123",
        "branch": "main",
        "started_at": "2026-12-10T10:00:00+00:00",
        "completed_at": "2026-12-10T10:01:00+00:00",
        "junit_xml": '<testsuites>\n<testsuite name="core"><testcase name="passes" /></testsuite>\n<testsuites><testsuite name="backend"><testcase name="also passes" /></testsuite></testsuites>\n</testsuites>',
    }
    output = capsys.readouterr()
    assert "cs_private_test_key" not in output.out
    assert "cs_private_test_key" not in output.err


def test_upload_junit_rejects_timestamp_without_timezone(monkeypatch, capsys, tmp_path):
    report = tmp_path / "report.xml"
    report.write_text('<testsuite name="unit"><testcase name="passes" /></testsuite>')
    monkeypatch.setenv("CS_API_KEY", "cs_private_test_key")

    assert (
        main(
            [
                "upload-junit",
                "--api",
                "http://localhost:8000",
                "--report",
                str(report),
                "--run-id",
                "12345",
                "--run-attempt",
                "1",
                "--started-at",
                "2026-12-10T10:00:00",
                "--completed-at",
                "2026-12-10T10:01:00Z",
            ]
        )
        == 2
    )
    assert "--started-at must include a timezone" in capsys.readouterr().err


def test_upload_junit_shows_api_validation_detail(monkeypatch, capsys, tmp_path):
    report = tmp_path / "report.xml"
    report.write_text('<testsuite name="unit"><testcase name="passes" /></testsuite>')
    monkeypatch.setenv("CS_API_KEY", "cs_private_test_key")

    def fake_post(url, *, json, headers, timeout):
        return httpx.Response(
            422,
            json={"detail": "JUnit XML report contains no testcases"},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx, "post", fake_post)

    assert (
        main(
            [
                "upload-junit",
                "--api",
                "http://localhost:8000",
                "--report",
                str(report),
                "--run-id",
                "12345",
                "--run-attempt",
                "1",
                "--started-at",
                "2026-12-10T10:00:00Z",
                "--completed-at",
                "2026-12-10T10:01:00Z",
            ]
        )
        == 2
    )
    output = capsys.readouterr()
    assert "HTTP 422: JUnit XML report contains no testcases" in output.err
    assert "cs_private_test_key" not in output.out + output.err
