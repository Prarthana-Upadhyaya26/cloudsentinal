import { useEffect, useState } from "react";
import type {
  Compare,
  Finding,
  Repository,
  Scan,
  TestAnalytics,
  TestHistory,
  TrendPoint,
  WorkflowRun,
} from "./types";

const BASE = (import.meta.env.VITE_API_URL as string | undefined) ?? "http://localhost:8000";

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE}/api/v1${path}`);
  if (!res.ok) throw new Error(`${res.status} ${res.statusText} for ${path}`);
  return res.json() as Promise<T>;
}

export const api = {
  repositories: () => get<Repository[]>("/repositories"),
  repoScans: (repoId: number) => get<Scan[]>(`/repositories/${repoId}/scans`),
  workflowRuns: (repoId: number) => get<WorkflowRun[]>(`/repositories/${repoId}/workflow-runs`),
  testAnalytics: (repoId: number) =>
    get<TestAnalytics>(`/repositories/${repoId}/test-analytics`),
  testHistory: (repoId: number, testIdentity: string) =>
    get<TestHistory>(
      `/repositories/${repoId}/test-history?test_identity=${encodeURIComponent(testIdentity)}`,
    ),
  scan: (id: number) => get<Scan>(`/scans/${id}`),
  findings: (id: number) => get<Finding[]>(`/scans/${id}/findings`),
  compare: (base: number, head: number) => get<Compare>(`/scans/${base}/compare/${head}`),
  trends: (repoId?: number) => get<TrendPoint[]>(`/stats/trends${repoId ? `?repo_id=${repoId}` : ""}`),
};

export interface Async<T> {
  data: T | null;
  error: string | null;
  loading: boolean;
}

/** Minimal data hook: refetches when `deps` change. */
export function useAsync<T>(fn: () => Promise<T>, deps: unknown[]): Async<T> {
  const [state, setState] = useState<Async<T>>({ data: null, error: null, loading: true });
  useEffect(() => {
    let cancelled = false;
    setState((s) => ({ ...s, loading: true, error: null }));
    fn()
      .then((data) => !cancelled && setState({ data, error: null, loading: false }))
      .catch((e: Error) => !cancelled && setState({ data: null, error: e.message, loading: false }));
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  return state;
}
