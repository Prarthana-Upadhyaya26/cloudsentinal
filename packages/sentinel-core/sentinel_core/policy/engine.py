from __future__ import annotations

from datetime import date

from ..models import Decision, Finding, Severity
from .schema import Policy


def count_by_severity(findings: list[Finding]) -> dict[str, int]:
    counts = {s.value: 0 for s in Severity}
    for f in findings:
        counts[f.severity.value] += 1
    return counts


def evaluate(findings: list[Finding], policy: Policy, today: date | None = None) -> Decision:
    active = [f for f in findings if not policy.is_ignored(f, today)]
    blocking = [f for f in active if policy.matches_block(f)]
    warnings = [f for f in active if policy.matches_warn(f) and f not in blocking]

    reasons = [
        f"{f.severity.value.upper()} {f.category.value}: {f.rule_id}"
        + (f" ({f.package} {f.installed_version})" if f.package else "")
        + (f" in {f.file_path}" if f.file_path else "")
        for f in blocking
    ]
    return Decision(
        status="BLOCK" if blocking else "PASS",
        blocking_fingerprints=[f.fingerprint for f in blocking],
        counts=count_by_severity(active),
        policy_version=policy.version,
        reasons=reasons + ([f"{len(warnings)} warning(s)"] if warnings else []),
    )
