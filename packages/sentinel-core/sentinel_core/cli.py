"""`sentinel` CLI used inside CI.

  sentinel evaluate --policy policies/default.yaml --reports reports/   # exit 1 on BLOCK
  sentinel upload   --api URL --key KEY --reports reports/ --repo R --commit SHA
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from .models import ScanResult
from .normalize import normalize
from .parsers import parse_reports
from .policy import evaluate, load_policy


MAX_JUNIT_XML_CHARS = 5_000_000
XML_DECLARATION = re.compile(r"^\s*<\?xml\b.*?\?>", re.IGNORECASE | re.DOTALL)


def _build_result(args) -> ScanResult:
    findings = normalize(parse_reports(Path(args.reports)))
    policy = load_policy(args.policy)
    decision = evaluate(findings, policy)
    return ScanResult(
        repo=getattr(args, "repo", None),
        commit_sha=getattr(args, "commit", None),
        branch=getattr(args, "branch", None),
        workflow_run_id=getattr(args, "run_id", None),
        workflow_run_attempt=getattr(args, "run_attempt", None),
        findings=findings,
        decision=decision,
    )


def _print_summary(result: ScanResult, show_all: bool = False) -> None:
    d = result.decision
    assert d is not None
    bar = "=" * 60
    print(bar)
    print(f"CloudSentinel decision: {d.status}")
    print(bar)
    c = d.counts
    print(
        f"critical={c['critical']} high={c['high']} medium={c['medium']} "
        f"low={c['low']} info={c['info']}"
    )
    if d.reasons:
        print("\nReasons:")
        limit = len(d.reasons) if show_all else 25
        for r in d.reasons[:limit]:
            print(f"  - {r}")
        if len(d.reasons) > limit:
            print(f"  ... and {len(d.reasons) - limit} more (use --show-all)")


def cmd_evaluate(args) -> int:
    result = _build_result(args)
    _print_summary(result, args.show_all)
    if args.output:
        Path(args.output).write_text(result.model_dump_json(indent=2))
    return 1 if result.decision.status == "BLOCK" else 0


def cmd_summarize(args) -> int:
    result = _build_result(args)
    print(json.dumps(result.decision.model_dump(), indent=2))
    return 0


def cmd_upload(args) -> int:
    import httpx

    result = _build_result(args)
    url = args.api.rstrip("/") + "/api/v1/scans"
    try:
        resp = httpx.post(
            url,
            content=result.model_dump_json(),
            headers={"X-API-Key": args.key, "Content-Type": "application/json"},
            timeout=30,
        )
        resp.raise_for_status()
    except httpx.HTTPError as e:
        # Reporting must never mask the gate decision; the evaluate job owns the exit code.
        print(f"upload failed: {e}", file=sys.stderr)
        return 2
    print(f"uploaded scan: {resp.json()}")
    return 0


def cmd_upload_workflow(_args) -> int:
    import httpx

    def required_env(name: str) -> str:
        value = os.environ.get(name)
        if not value:
            raise ValueError(f"workflow upload missing required environment value: {name}")
        return value

    try:
        api_url = required_env("CS_API_URL").rstrip("/")
        api_key = required_env("CS_API_KEY")
        repository = required_env("CS_REPOSITORY")
        run_id = required_env("CS_RUN_ID")
        run_attempt = int(required_env("CS_RUN_ATTEMPT"))
        if run_attempt < 1:
            raise ValueError("CS_RUN_ATTEMPT must be a positive integer")
        workflow_name = required_env("CS_WORKFLOW_NAME")
        event_name = required_env("CS_EVENT_NAME")
        server_url = required_env("CS_SERVER_URL").rstrip("/")
        started_at = os.environ.get("CS_RUN_STARTED_AT") or datetime.now(
            timezone.utc
        ).isoformat()
        job_results = {
            name: required_env(f"CS_JOB_{name.upper().replace('-', '_')}")
            for name in ("scan", "evaluate", "app-tests", "deploy")
        }
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 2

    payload = {
        "workflow_run_id": run_id,
        "run_attempt": run_attempt,
        "workflow_name": workflow_name,
        "event_name": event_name,
        "branch": os.environ.get("CS_BRANCH") or None,
        "commit_sha": os.environ.get("CS_COMMIT_SHA") or None,
        "run_url": f"{server_url}/{repository}/actions/runs/{run_id}",
        "started_at": started_at,
        "job_results": job_results,
    }
    try:
        resp = httpx.post(
            api_url + "/api/v1/workflow-runs",
            json=payload,
            headers={
                "X-API-Key": api_key,
                "Content-Type": "application/json",
            },
            timeout=30,
        )
        resp.raise_for_status()
    except httpx.HTTPError as e:
        print(f"workflow status upload failed: {e}", file=sys.stderr)
        return 2
    print(f"uploaded workflow run {run_id} attempt {payload['run_attempt']}")
    return 0


def _parse_aware_timestamp(value: str, argument_name: str) -> str:
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{argument_name} must be an ISO 8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{argument_name} must include a timezone")
    return parsed.isoformat()


def _combine_junit_reports(report_paths: list[Path]) -> str:
    reports: list[str] = []
    for report_path in report_paths:
        try:
            report = report_path.read_text(encoding="utf-8")
        except OSError as exc:
            raise ValueError(f"could not read JUnit report {report_path}: {exc}") from exc
        if not report.strip():
            raise ValueError(f"JUnit report {report_path} must not be empty")
        normalized_report = report.upper()
        if "<!DOCTYPE" in normalized_report or "<!ENTITY" in normalized_report:
            raise ValueError(
                f"JUnit report {report_path} must not declare a document type or entities"
            )
        # Keep the reports opaque here. The API performs the authoritative XML validation;
        # this avoids parsing untrusted artifact contents on a self-hosted runner.
        reports.append(XML_DECLARATION.sub("", report, count=1).strip())

    combined = "<testsuites>\n" + "\n".join(reports) + "\n</testsuites>"
    if len(combined) > MAX_JUNIT_XML_CHARS:
        raise ValueError(
            "combined JUnit report exceeds the API's 5,000,000-character limit"
        )
    return combined


def cmd_upload_junit(args) -> int:
    import httpx

    try:
        api_key = args.key or os.environ.get("CS_API_KEY")
        if not api_key:
            raise ValueError("JUnit upload requires --key or CS_API_KEY")
        if args.run_attempt < 1:
            raise ValueError("--run-attempt must be a positive integer")
        started_at = _parse_aware_timestamp(args.started_at, "--started-at")
        completed_at = _parse_aware_timestamp(args.completed_at, "--completed-at")
        if datetime.fromisoformat(completed_at) < datetime.fromisoformat(started_at):
            raise ValueError("--completed-at must not precede --started-at")
        junit_xml = _combine_junit_reports(args.report)
    except ValueError as exc:
        print(f"JUnit upload failed: {exc}", file=sys.stderr)
        return 2

    payload = {
        "run_id": args.run_id,
        "run_attempt": args.run_attempt,
        "commit_sha": args.commit or None,
        "branch": args.branch or None,
        "started_at": started_at,
        "completed_at": completed_at,
        "junit_xml": junit_xml,
    }
    try:
        resp = httpx.post(
            args.api.rstrip("/") + "/api/v1/test-runs",
            json=payload,
            headers={"X-API-Key": api_key, "Content-Type": "application/json"},
            timeout=30,
        )
        resp.raise_for_status()
    except httpx.HTTPStatusError as exc:
        try:
            response_body = exc.response.json()
        except ValueError:
            response_body = None
        detail = (
            response_body.get("detail")
            if isinstance(response_body, dict)
            else None
        )
        if detail is None:
            detail = exc.response.text.strip()
        detail_text = str(detail)[:500]
        print(
            f"JUnit upload failed: HTTP {exc.response.status_code}: {detail_text}",
            file=sys.stderr,
        )
        return 2
    except httpx.HTTPError as exc:
        print(f"JUnit upload failed: {exc}", file=sys.stderr)
        return 2
    print(f"uploaded JUnit test run {args.run_id} attempt {args.run_attempt}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="sentinel")
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp, with_meta=False):
        sp.add_argument("--reports", required=True, help="directory with scanner *.json")
        sp.add_argument("--policy", default="policies/default.yaml")
        if with_meta:
            sp.add_argument("--repo")
            sp.add_argument("--commit")
            sp.add_argument("--branch")
            sp.add_argument("--run-id", dest="run_id")
            sp.add_argument("--run-attempt", dest="run_attempt", type=int)

    e = sub.add_parser("evaluate", help="apply policy; exit 1 if BLOCK")
    common(e, with_meta=True)
    e.add_argument("--output", help="write full normalized result JSON here")
    e.add_argument("--show-all", action="store_true", help="print every blocking reason")
    e.set_defaults(func=cmd_evaluate)

    s = sub.add_parser("summarize", help="print decision JSON")
    common(s)
    s.set_defaults(func=cmd_summarize)

    u = sub.add_parser("upload", help="send normalized result to the backend")
    common(u, with_meta=True)
    u.add_argument("--api", required=True)
    u.add_argument("--key", required=True)
    u.set_defaults(func=cmd_upload)

    w = sub.add_parser(
        "upload-workflow", help="send completed GitHub Actions job results to the backend"
    )
    w.set_defaults(func=cmd_upload_workflow)

    j = sub.add_parser(
        "upload-junit", help="send one or more JUnit XML reports to the backend"
    )
    j.add_argument("--api", required=True)
    j.add_argument(
        "--key",
        help="repository API key (defaults to the CS_API_KEY environment variable)",
    )
    j.add_argument(
        "--report",
        type=Path,
        action="append",
        required=True,
        help="JUnit XML report to include; repeat for multiple reports",
    )
    j.add_argument("--run-id", required=True)
    j.add_argument("--run-attempt", required=True, type=int)
    j.add_argument("--started-at", required=True)
    j.add_argument("--completed-at", required=True)
    j.add_argument("--commit")
    j.add_argument("--branch")
    j.set_defaults(func=cmd_upload_junit)

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
