export type Severity = "critical" | "high" | "medium" | "low" | "info";
export type WorkflowJobResult = "success" | "failure" | "cancelled" | "skipped";

export interface WorkflowRun {
  id: number;
  repo_id: number;
  workflow_run_id: string;
  run_attempt: number;
  workflow_name: string;
  event_name: string;
  branch: string | null;
  commit_sha: string | null;
  run_url: string;
  job_results: Record<string, WorkflowJobResult>;
  conclusion: "success" | "failure" | "cancelled";
  started_at: string;
  completed_at: string;
}

export interface Scan {
  id: number;
  repo_id: number;
  commit_sha: string | null;
  branch: string | null;
  workflow_run_id: string | null;
  workflow_run_attempt: number | null;
  started_at: string;
  decision: "PASS" | "BLOCK";
  policy_version: number;
  reasons: string[];
  critical_count: number;
  high_count: number;
  medium_count: number;
  low_count: number;
}

export interface Repository {
  id: number;
  name: string;
  created_at: string;
  latest_scan: Scan | null;
  latest_workflow_run: WorkflowRun | null;
}

export interface Finding {
  id: number;
  fingerprint: string;
  tool: string;
  category: string;
  severity: Severity;
  rule_id: string;
  title: string;
  description: string | null;
  file_path: string | null;
  start_line: number | null;
  package: string | null;
  installed_version: string | null;
  fixed_version: string | null;
  remediation: string | null;
  is_blocking: boolean;
}

export interface Compare {
  base_scan_id: number;
  head_scan_id: number;
  new: Finding[];
  fixed: Finding[];
  unchanged_count: number;
}

export interface TrendPoint {
  scan_id: number;
  started_at: string;
  decision: "PASS" | "BLOCK";
  critical: number;
  high: number;
  medium: number;
  low: number;
}

export type AnalyticsStatus = "ready" | "insufficient_history";

export interface AnalyticsWindow {
  window_size: number;
  minimum_runs: number;
  observed_runs: number;
  status: AnalyticsStatus;
  run_ids: string[];
  oldest_completed_at: string | null;
  newest_completed_at: string | null;
}

export interface TestRunTrendPoint {
  run_id: string;
  run_attempt: number;
  completed_at: string;
  passed_count: number;
  failed_count: number;
  skipped_count: number;
  total_count: number;
  pass_rate_percent: number | null;
}

export interface TestOutcomeEvidence {
  run_id: string;
  run_attempt: number;
  completed_at: string;
  status: "passed" | "failure" | "error" | "skipped";
  retry_count: number;
}

export interface FlakyCandidate {
  test_identity: string;
  suite_name: string;
  classname: string;
  name: string;
  observed_runs: number;
  transition_count: number;
  retry_run_count: number;
  total_retry_count: number;
  evidence: TestOutcomeEvidence[];
}

export interface InsufficientTestHistory {
  test_identity: string;
  suite_name: string;
  name: string;
  observed_runs: number;
  minimum_runs: number;
  evidence: TestOutcomeEvidence[];
}

export interface SlowdownBaselineSample {
  run_id: string;
  run_attempt: number;
  completed_at: string;
  duration_seconds: number;
}

export interface SlowdownCandidate {
  test_identity: string;
  suite_name: string;
  classname: string;
  name: string;
  latest_run_id: string;
  latest_run_attempt: number;
  latest_completed_at: string;
  latest_status: "passed" | "failure" | "error";
  latest_duration_seconds: number;
  baseline_median_seconds: number;
  slowdown_percent: number;
  baseline_samples: SlowdownBaselineSample[];
}

export interface InsufficientSlowdownHistory {
  test_identity: string;
  suite_name: string;
  name: string;
  successful_baseline_runs: number;
  minimum_baseline_runs: number;
  reason: string;
}

export interface FailureEvidence {
  run_id: string;
  run_attempt: number;
  completed_at: string;
  test_identity: string;
  suite_name: string;
  failure_type: string | null;
  message: string;
}

export interface FailureGroup {
  normalized_message: string;
  common_terms: string[];
  failure_count: number;
  evidence: FailureEvidence[];
}

export interface TestHistoryObservation {
  run_id: string;
  run_attempt: number;
  commit_sha: string | null;
  branch: string | null;
  completed_at: string;
  status: "passed" | "failure" | "error" | "skipped";
  quarantined: boolean;
  duration_seconds: number;
  retry_count: number;
  failure_type: string | null;
  failure_message: string | null;
  failure_details: string | null;
}

export interface TestHistory {
  repo_id: number;
  repository_name: string;
  test_identity: string;
  suite_name: string;
  classname: string;
  name: string;
  history_window: AnalyticsWindow;
  observations: TestHistoryObservation[];
  flaky: {
    status: AnalyticsStatus;
    flagged: boolean | null;
    explanation: string;
    observed_runs: number;
    transition_count: number;
    retry_run_count: number;
    total_retry_count: number;
    evidence: TestOutcomeEvidence[];
  };
  slowdown: {
    status: AnalyticsStatus | "not_applicable";
    flagged: boolean | null;
    explanation: string;
    latest_duration_seconds: number | null;
    baseline_median_seconds: number | null;
    slowdown_percent: number | null;
    baseline_samples: SlowdownBaselineSample[];
  };
  failure_groups: {
    status: AnalyticsStatus;
    flagged: boolean | null;
    explanation: string;
    groups: FailureGroup[];
  };
}

export interface TestAnalytics {
  repo_id: number;
  repository_name: string;
  generated_at: string;
  pass_fail: {
    status: AnalyticsStatus;
    method: string;
    history_window: AnalyticsWindow;
    points: TestRunTrendPoint[];
    total_passed: number;
    total_failed: number;
    total_skipped: number;
  };
  flaky: {
    status: AnalyticsStatus;
    method: string;
    history_window: AnalyticsWindow;
    candidate_count: number;
    candidates: FlakyCandidate[];
    omitted_candidate_count: number;
    assessed_test_count: number;
    insufficient_test_count: number;
    insufficient_tests: InsufficientTestHistory[];
  };
  slowdowns: {
    status: AnalyticsStatus;
    method: string;
    history_window: AnalyticsWindow;
    candidate_count: number;
    candidates: SlowdownCandidate[];
    omitted_candidate_count: number;
    assessed_test_count: number;
    insufficient_test_count: number;
    insufficient_tests: InsufficientSlowdownHistory[];
  };
  failure_groups: {
    status: AnalyticsStatus;
    method: string;
    history_window: AnalyticsWindow;
    group_count: number;
    groups: FailureGroup[];
    omitted_group_count: number;
    ungrouped_failure_count: number;
  };
}
