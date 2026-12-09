from __future__ import annotations

from .models import SEVERITY_ORDER, Finding
from .remediation import add_remediation


def normalize(findings: list[Finding]) -> list[Finding]:
    """Deduplicate by fingerprint (keep the higher severity), add remediation, sort."""
    best: dict[str, Finding] = {}
    for f in findings:
        cur = best.get(f.fingerprint)
        if cur is None or SEVERITY_ORDER[f.severity] > SEVERITY_ORDER[cur.severity]:
            best[f.fingerprint] = f
    out = [add_remediation(f) for f in best.values()]
    out.sort(key=lambda f: (-SEVERITY_ORDER[f.severity], f.category.value, f.rule_id))
    return out
