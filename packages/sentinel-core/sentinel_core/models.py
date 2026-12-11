from __future__ import annotations

import hashlib
from enum import Enum

from pydantic import BaseModel, Field


class Category(str, Enum):
    SAST = "sast"
    DEPENDENCY = "dependency"
    SECRET = "secret"
    CONTAINER = "container"
    IAC = "iac"


class Severity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


SEVERITY_ORDER = {
    Severity.CRITICAL: 4,
    Severity.HIGH: 3,
    Severity.MEDIUM: 2,
    Severity.LOW: 1,
    Severity.INFO: 0,
}


def severity_from_str(value: str | None) -> Severity:
    """Map scanner severity strings (CRITICAL, ERROR, WARNING, UNKNOWN...) to Severity."""
    if not value:
        return Severity.INFO
    v = value.strip().lower()
    mapping = {
        "critical": Severity.CRITICAL,
        "high": Severity.HIGH,
        "error": Severity.HIGH,  # semgrep ERROR
        "medium": Severity.MEDIUM,
        "moderate": Severity.MEDIUM,
        "warning": Severity.MEDIUM,  # semgrep WARNING
        "low": Severity.LOW,
        "info": Severity.INFO,
    }
    return mapping.get(v, Severity.INFO)


def make_fingerprint(*parts: object) -> str:
    raw = "|".join("" if p is None else str(p) for p in parts)
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


class Finding(BaseModel):
    fingerprint: str
    tool: str
    category: Category
    severity: Severity
    rule_id: str
    title: str
    description: str | None = None
    file_path: str | None = None
    start_line: int | None = None
    package: str | None = None
    installed_version: str | None = None
    fixed_version: str | None = None
    remediation: str | None = None
    references: list[str] = Field(default_factory=list)

    @property
    def fix_available(self) -> bool:
        return bool(self.fixed_version)


class Decision(BaseModel):
    status: str  # "PASS" | "BLOCK"
    blocking_fingerprints: list[str] = Field(default_factory=list)
    counts: dict[str, int] = Field(default_factory=dict)
    policy_version: int = 1
    reasons: list[str] = Field(default_factory=list)


class ScanResult(BaseModel):
    commit_sha: str | None = None
    branch: str | None = None
    repo: str | None = None
    workflow_run_id: str | None = None
    workflow_run_attempt: int | None = None
    findings: list[Finding] = Field(default_factory=list)
    decision: Decision | None = None
