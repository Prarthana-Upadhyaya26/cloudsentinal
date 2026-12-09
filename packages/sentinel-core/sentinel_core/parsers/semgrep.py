from __future__ import annotations

from ..models import Category, Finding, make_fingerprint, severity_from_str


class SemgrepParser:
    """Parses `semgrep --json` output."""

    name = "semgrep"

    def parse(self, data: dict) -> list[Finding]:
        findings: list[Finding] = []
        for r in data.get("results", []):
            extra = r.get("extra", {})
            meta = extra.get("metadata", {}) or {}
            path = r.get("path")
            line = (r.get("start") or {}).get("line")
            rule_id = r.get("check_id", "unknown")

            # Semgrep severity is ERROR/WARNING/INFO; metadata.impact can refine it.
            sev_raw = extra.get("severity")
            refs = meta.get("references") or []
            if isinstance(refs, str):
                refs = [refs]

            findings.append(
                Finding(
                    fingerprint=make_fingerprint("semgrep", rule_id, path, line),
                    tool="semgrep",
                    category=Category.SAST,
                    severity=severity_from_str(sev_raw),
                    rule_id=rule_id,
                    title=rule_id.split(".")[-1].replace("-", " "),
                    description=extra.get("message"),
                    file_path=path,
                    start_line=line,
                    references=list(refs),
                )
            )
        return findings
