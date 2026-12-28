from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    field_validator,
    model_validator,
)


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
    workflow_run_attempt: int | None
    started_at: datetime
    decision: str
    policy_version: int
    reasons: list[str]
    critical_count: int
    high_count: int
    medium_count: int
    low_count: int


WorkflowJobResult = Literal["success", "failure", "cancelled", "skipped"]


class WorkflowRunCreate(BaseModel):
    workflow_run_id: str = Field(min_length=1, max_length=64)
    run_attempt: int = Field(ge=1)
    workflow_name: str = Field(min_length=1, max_length=255)
    event_name: str = Field(min_length=1, max_length=64)
    branch: str | None = Field(default=None, max_length=255)
    commit_sha: str | None = Field(default=None, max_length=64)
    run_url: HttpUrl
    started_at: datetime
    job_results: dict[str, WorkflowJobResult]

    @model_validator(mode="after")
    def require_pipeline_jobs(self) -> WorkflowRunCreate:
        required = {"scan", "evaluate", "deploy"}
        missing = required - self.job_results.keys()
        if missing:
            raise ValueError(f"missing job results: {', '.join(sorted(missing))}")
        return self


class WorkflowRunOut(ORM):
    id: int
    repo_id: int
    workflow_run_id: str
    run_attempt: int
    workflow_name: str
    event_name: str
    branch: str | None
    commit_sha: str | None
    run_url: str
    job_results: dict[str, WorkflowJobResult]
    conclusion: Literal["success", "failure", "cancelled"]
    started_at: datetime
    completed_at: datetime


class RepositoryOut(ORM):
    id: int
    name: str
    created_at: datetime
    latest_scan: ScanOut | None = None
    latest_workflow_run: WorkflowRunOut | None = None


class TestRunCreate(BaseModel):
    run_id: str = Field(min_length=1, max_length=128)
    run_attempt: int = Field(ge=1, le=2_147_483_647)
    commit_sha: str | None = Field(default=None, max_length=64)
    branch: str | None = Field(default=None, max_length=255)
    started_at: datetime
    completed_at: datetime
    junit_xml: str = Field(min_length=1, max_length=5_000_000)

    @field_validator("run_id")
    @classmethod
    def run_id_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("run_id must not be blank")
        return value.strip()

    @model_validator(mode="after")
    def validate_timestamps(self) -> TestRunCreate:
        if self.started_at.utcoffset() is None or self.completed_at.utcoffset() is None:
            raise ValueError("started_at and completed_at must include a timezone")
        if self.completed_at < self.started_at:
            raise ValueError("completed_at must not precede started_at")
        return self


class TestCaseResultOut(ORM):
    id: int
    suite_name: str
    classname: str
    name: str
    test_identity: str
    status: Literal["passed", "failure", "error", "skipped"]
    quarantined: bool
    duration_seconds: float
    retry_count: int
    failure_type: str | None
    failure_message: str | None
    failure_details: str | None


class TestRunSummaryOut(ORM):
    id: int
    repo_id: int
    run_id: str
    run_attempt: int
    report_format: Literal["junit"]
    commit_sha: str | None
    branch: str | None
    started_at: datetime
    completed_at: datetime
    status: Literal["passed", "failed", "skipped"]
    test_count: int


class TestRunOut(TestRunSummaryOut):
    tests: list[TestCaseResultOut]


AnalyticsStatus = Literal["ready", "insufficient_history"]


class AnalyticsWindowOut(BaseModel):
    window_size: int
    minimum_runs: int
    observed_runs: int
    status: AnalyticsStatus
    run_ids: list[str]
    oldest_completed_at: datetime | None
    newest_completed_at: datetime | None


class TestRunTrendPointOut(BaseModel):
    run_id: str
    run_attempt: int
    completed_at: datetime
    passed_count: int
    failed_count: int
    skipped_count: int
    total_count: int
    pass_rate_percent: float | None


class PassFailAnalyticsOut(BaseModel):
    status: AnalyticsStatus
    method: str
    history_window: AnalyticsWindowOut
    points: list[TestRunTrendPointOut]
    total_passed: int
    total_failed: int
    total_skipped: int


class TestOutcomeEvidenceOut(BaseModel):
    run_id: str
    run_attempt: int
    completed_at: datetime
    status: Literal["passed", "failure", "error", "skipped"]
    retry_count: int


class FlakyCandidateOut(BaseModel):
    test_identity: str
    suite_name: str
    classname: str
    name: str
    observed_runs: int
    transition_count: int
    retry_run_count: int
    total_retry_count: int
    evidence: list[TestOutcomeEvidenceOut]


class InsufficientTestHistoryOut(BaseModel):
    test_identity: str
    suite_name: str
    name: str
    observed_runs: int
    minimum_runs: int
    evidence: list[TestOutcomeEvidenceOut]


class FlakyAnalyticsOut(BaseModel):
    status: AnalyticsStatus
    method: str
    history_window: AnalyticsWindowOut
    candidate_count: int
    candidates: list[FlakyCandidateOut]
    omitted_candidate_count: int
    assessed_test_count: int
    insufficient_test_count: int
    insufficient_tests: list[InsufficientTestHistoryOut]


class SlowdownBaselineSampleOut(BaseModel):
    run_id: str
    run_attempt: int
    completed_at: datetime
    duration_seconds: float


class SlowdownCandidateOut(BaseModel):
    test_identity: str
    suite_name: str
    classname: str
    name: str
    latest_run_id: str
    latest_run_attempt: int
    latest_completed_at: datetime
    latest_status: Literal["passed", "failure", "error"]
    latest_duration_seconds: float
    baseline_median_seconds: float
    slowdown_percent: float
    baseline_samples: list[SlowdownBaselineSampleOut]


class InsufficientSlowdownHistoryOut(BaseModel):
    test_identity: str
    suite_name: str
    name: str
    successful_baseline_runs: int
    minimum_baseline_runs: int
    reason: str


class SlowdownAnalyticsOut(BaseModel):
    status: AnalyticsStatus
    method: str
    history_window: AnalyticsWindowOut
    candidate_count: int
    candidates: list[SlowdownCandidateOut]
    omitted_candidate_count: int
    assessed_test_count: int
    insufficient_test_count: int
    insufficient_tests: list[InsufficientSlowdownHistoryOut]


class FailureEvidenceOut(BaseModel):
    run_id: str
    run_attempt: int
    completed_at: datetime
    test_identity: str
    suite_name: str
    failure_type: str | None
    message: str


class FailureGroupOut(BaseModel):
    normalized_message: str
    common_terms: list[str]
    failure_count: int
    evidence: list[FailureEvidenceOut]


class FailureGroupsAnalyticsOut(BaseModel):
    status: AnalyticsStatus
    method: str
    history_window: AnalyticsWindowOut
    group_count: int
    groups: list[FailureGroupOut]
    omitted_group_count: int
    ungrouped_failure_count: int


class TestAnalyticsOut(BaseModel):
    repo_id: int
    repository_name: str
    generated_at: datetime
    pass_fail: PassFailAnalyticsOut
    flaky: FlakyAnalyticsOut
    slowdowns: SlowdownAnalyticsOut
    failure_groups: FailureGroupsAnalyticsOut


class TestHistoryObservationOut(BaseModel):
    run_id: str
    run_attempt: int
    commit_sha: str | None
    branch: str | None
    completed_at: datetime
    status: Literal["passed", "failure", "error", "skipped"]
    quarantined: bool
    duration_seconds: float
    retry_count: int
    failure_type: str | None
    failure_message: str | None
    failure_details: str | None


class TestHistoryFlakyOut(BaseModel):
    status: AnalyticsStatus
    flagged: bool | None
    explanation: str
    observed_runs: int
    transition_count: int
    retry_run_count: int
    total_retry_count: int
    evidence: list[TestOutcomeEvidenceOut]


class TestHistorySlowdownOut(BaseModel):
    status: Literal["ready", "insufficient_history", "not_applicable"]
    flagged: bool | None
    explanation: str
    latest_duration_seconds: float | None
    baseline_median_seconds: float | None
    slowdown_percent: float | None
    baseline_samples: list[SlowdownBaselineSampleOut]


class TestHistoryFailureGroupsOut(BaseModel):
    status: AnalyticsStatus
    flagged: bool | None
    explanation: str
    groups: list[FailureGroupOut]


class TestHistoryOut(BaseModel):
    repo_id: int
    repository_name: str
    test_identity: str
    suite_name: str
    classname: str
    name: str
    history_window: AnalyticsWindowOut
    observations: list[TestHistoryObservationOut]
    flaky: TestHistoryFlakyOut
    slowdown: TestHistorySlowdownOut
    failure_groups: TestHistoryFailureGroupsOut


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
