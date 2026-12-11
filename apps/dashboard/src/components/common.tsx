import type { ReactNode } from "react";
import type { Async } from "../api";
import type { Finding, Scan, WorkflowJobResult, WorkflowRun } from "../types";

export const DecisionBadge = ({ decision }: { decision: "PASS" | "BLOCK" }) => (
  <span className={`badge ${decision}`}>{decision}</span>
);

export function workflowOutcome(run: WorkflowRun, scan?: Scan | null) {
  if (
    run.job_results.evaluate === "failure" &&
    scan?.workflow_run_id === run.workflow_run_id &&
    scan.workflow_run_attempt === run.run_attempt &&
    scan.decision === "BLOCK"
  ) {
    return "BLOCKED";
  }
  if (run.conclusion === "failure") return "FAILED";
  if (run.conclusion === "cancelled") return "CANCELLED";
  return "PASS";
}

export function WorkflowOutcomeBadge({
  run,
  scan,
}: {
  run: WorkflowRun;
  scan?: Scan | null;
}) {
  const outcome = workflowOutcome(run, scan);
  const label = outcome === "BLOCKED" ? "Blocked by policy" : outcome;
  return <span className={`workflow-outcome ${outcome.toLowerCase()}`}>{label}</span>;
}

export function JobResultBadge({ result }: { result: WorkflowJobResult | undefined }) {
  if (!result) return <span className="muted">Not reported</span>;
  return <span className={`job-result ${result}`}>{result}</span>;
}

export const shortSha = (sha: string | null) => (sha ? sha.slice(0, 7) : "n/a");
export const when = (iso: string) => new Date(iso).toLocaleString();

export function Loading<T>({ state, children }: { state: Async<T>; children: (data: T) => ReactNode }) {
  if (state.error) return <p className="error">Could not load data: {state.error}</p>;
  if (state.loading && !state.data) return <p className="muted">Loading…</p>;
  if (!state.data) return null;
  return <>{children(state.data)}</>;
}

export function SeverityTiles({ scan }: { scan: Scan }) {
  const tiles: [string, number][] = [
    ["critical", scan.critical_count],
    ["high", scan.high_count],
    ["medium", scan.medium_count],
    ["low", scan.low_count],
  ];
  return (
    <div className="grid sev">
      {tiles.map(([sev, n]) => (
        <div className="card sev-tile" key={sev}>
          <div className={`n sev ${sev}`} style={{ fontSize: 28 }}>{n}</div>
          <div className="muted">{sev}</div>
        </div>
      ))}
    </div>
  );
}

export function FindingsTable({ findings }: { findings: Finding[] }) {
  if (findings.length === 0) return <p className="muted">No findings.</p>;
  return (
    <table>
      <thead>
        <tr><th>Severity</th><th>Finding</th><th>Location</th><th>Category</th></tr>
      </thead>
      <tbody>
        {findings.map((f) => (
          <tr key={f.id}>
            <td>
              <span className={`sev ${f.severity}`}>{f.severity}</span>
              {f.is_blocking && <div><span className="badge BLOCK">blocking</span></div>}
            </td>
            <td>
              <strong>{f.title}</strong>
              <div className="muted">
                <span className="tag">{f.tool}</span> <code>{f.rule_id}</code>
                {f.package && <> · {f.package} {f.installed_version}{f.fixed_version && <> → {f.fixed_version}</>}</>}
              </div>
              {f.remediation && <div className="fix">Fix: {f.remediation}</div>}
              <details className="finding-details">
                <summary>More details</summary>
                {f.description ? (
                  <p>{f.description}</p>
                ) : (
                  <p className="muted">The scanner did not provide an additional description.</p>
                )}
              </details>
            </td>
            <td><code>{f.file_path ?? "-"}{f.start_line ? `:${f.start_line}` : ""}</code></td>
            <td><span className="tag">{f.category}</span></td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
