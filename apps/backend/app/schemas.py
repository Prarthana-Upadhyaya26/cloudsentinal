from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class FindingOut(ORM):
    id: int
    fingerprint: str
    tool: str
    category: str
    severity: str
    rule_id: str
    title: str
    description: str | None
    file_path: str | None
    start_line: int | None
    package: str | None
    installed_version: str | None
    fixed_version: str | None
    remediation: str | None
    is_blocking: bool


class DeploymentOut(ORM):
    id: int
    scan_id: int
    environment: str
    status: str
    deployed_at: datetime
    url: str | None


class ScanOut(ORM):
    id: int
    repo_id: int
    commit_sha: str | None
    branch: str | None
    workflow_run_id: str | None
    started_at: datetime
    decision: str
    policy_version: int
    reasons: list[str]
    critical_count: int
    high_count: int
    medium_count: int
    low_count: int


class RepositoryOut(ORM):
    id: int
    name: str
    created_at: datetime
    latest_scan: ScanOut | None = None


class RepositoryCreate(BaseModel):
    name: str


class RepositoryCreated(ORM):
    id: int
    name: str
    api_key: str  # shown once


class DeploymentCreate(BaseModel):
    scan_id: int
    environment: str = "local-k8s"
    status: str
    url: str | None = None


class CompareOut(BaseModel):
    base_scan_id: int
    head_scan_id: int
    new: list[FindingOut]
    fixed: list[FindingOut]
    unchanged_count: int


class TrendPoint(BaseModel):
    scan_id: int
    started_at: datetime
    decision: str
    critical: int
    high: int
    medium: int
    low: int
