from __future__ import annotations

from ..models import FindingRow, Scan


def compare_scans(base: Scan, head: Scan) -> tuple[list[FindingRow], list[FindingRow], int]:
    """Return (new in head, fixed since base, unchanged count) using fingerprints."""
    base_by_fp = {f.fingerprint: f for f in base.findings}
    head_by_fp = {f.fingerprint: f for f in head.findings}
    new = [f for fp, f in head_by_fp.items() if fp not in base_by_fp]
    fixed = [f for fp, f in base_by_fp.items() if fp not in head_by_fp]
    unchanged = len(base_by_fp.keys() & head_by_fp.keys())
    return new, fixed, unchanged
