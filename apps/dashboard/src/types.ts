export type Severity = "critical" | "high" | "medium" | "low" | "info";

export interface Scan {
  id: number;
  repo_id: number;
  commit_sha: string | null;
  branch: string | null;
  workflow_run_id: string | null;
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
