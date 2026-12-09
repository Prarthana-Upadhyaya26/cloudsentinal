"""`sentinel` CLI used inside CI.

  sentinel evaluate --policy policies/default.yaml --reports reports/   # exit 1 on BLOCK
  sentinel upload   --api URL --key KEY --reports reports/ --repo R --commit SHA
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .models import ScanResult
from .normalize import normalize
from .parsers import parse_reports
from .policy import evaluate, load_policy


def _build_result(args) -> ScanResult:
    findings = normalize(parse_reports(Path(args.reports)))
    policy = load_policy(args.policy)
    decision = evaluate(findings, policy)
    return ScanResult(
        repo=getattr(args, "repo", None),
        commit_sha=getattr(args, "commit", None),
        branch=getattr(args, "branch", None),
        workflow_run_id=getattr(args, "run_id", None),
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

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
