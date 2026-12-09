from __future__ import annotations

import json
from pathlib import Path

from ..models import Finding
from .semgrep import SemgrepParser
from .trivy import TrivyParser


def detect_parser(data: dict):
    """Pick a parser from the report's shape."""
    if "results" in data and "version" in data and "Results" not in data:
        return SemgrepParser()
    if "Results" in data or "ArtifactType" in data or "SchemaVersion" in data:
        return TrivyParser()
    if "results" in data:
        return SemgrepParser()
    raise ValueError("Unrecognised scanner report format")


def parse_report(path: Path) -> list[Finding]:
    data = json.loads(Path(path).read_text())
    return detect_parser(data).parse(data)


def parse_reports(directory: Path) -> list[Finding]:
    """Parse every *.json report in a directory (non-recursive)."""
    findings: list[Finding] = []
    parsed_reports = 0
    for p in sorted(Path(directory).glob("*.json")):
        data = json.loads(p.read_text())
        try:
            parser = detect_parser(data)
        except ValueError:
            continue  # not a scanner report
        findings.extend(parser.parse(data))
        parsed_reports += 1
    if parsed_reports == 0:
        raise ValueError(f"No recognized scanner JSON reports found in {directory}")
    return findings


__all__ = ["SemgrepParser", "TrivyParser", "detect_parser", "parse_report", "parse_reports"]
