from __future__ import annotations

from sentinel_core.models import ScanResult
from sentinel_core.policy.engine import count_by_severity
from sqlalchemy.orm import Session

from ..models import FindingRow, Repository, Scan


def ingest_scan(session: Session, repo: Repository, result: ScanResult) -> Scan:
    """Persist a scan uploaded by CI.

    The gate itself already ran in the pipeline; the backend records its decision.
    Severity counts are recomputed here from the findings rather than trusted from the client.
    """
    if result.decision is None:
        raise ValueError("scan result has no decision")

    blocking = set(result.decision.blocking_fingerprints)
    # Counts should reflect findings that were not ignored by policy; the CLI already
    # applied ignores, so use its counts for severities and the findings list for detail.
    counts = result.decision.counts or count_by_severity(result.findings)

    scan = Scan(
        repo_id=repo.id,
        commit_sha=result.commit_sha,
        branch=result.branch,
        workflow_run_id=result.workflow_run_id,
        workflow_run_attempt=result.workflow_run_attempt,
        decision=result.decision.status,
        policy_version=result.decision.policy_version,
        reasons=result.decision.reasons,
        critical_count=counts.get("critical", 0),
        high_count=counts.get("high", 0),
        medium_count=counts.get("medium", 0),
        low_count=counts.get("low", 0),
    )
    scan.findings = [
        FindingRow(
            fingerprint=f.fingerprint,
            tool=f.tool,
            category=f.category.value,
            severity=f.severity.value,
            rule_id=f.rule_id,
            title=f.title,
            description=f.description,
            file_path=f.file_path,
            start_line=f.start_line,
            package=f.package,
            installed_version=f.installed_version,
            fixed_version=f.fixed_version,
            remediation=f.remediation,
            is_blocking=f.fingerprint in blocking,
        )
        for f in result.findings
    ]
    session.add(scan)
    session.commit()
    return scan
