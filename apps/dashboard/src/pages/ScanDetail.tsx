import { useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, useAsync } from "../api";
import { FindingsTable, Loading, SeverityTiles, shortSha, when } from "../components/common";
import type { Finding, Scan } from "../types";

const SEVERITY_ORDER: Record<Finding["severity"], number> = {
  critical: 0,
  high: 1,
  medium: 2,
  low: 3,
  info: 4,
};

function recommendationFor(finding: Finding) {
  if (finding.remediation?.trim()) return finding.remediation;
  if (finding.category === "dependency" && finding.package && finding.fixed_version) {
    return `Upgrade ${finding.package} to ${finding.fixed_version}, then rerun the scan.`;
  }
  if (finding.category === "secret") {
    return "Revoke or rotate the exposed credential, remove it from tracked files, and store the replacement in a managed secret store.";
  }
  if (finding.category === "container") {
    return "Update the affected image or package to a patched version, rebuild the image, and rerun the scan.";
  }
  if (finding.category === "iac") {
    return "Apply the scanner's recommended hardening to the affected configuration, then rerun the scan.";
  }
  if (finding.category === "sast") {
    return "Update the affected code path to remove the insecure pattern, then rerun the scan.";
  }
  return "Review the scanner details and update the affected code or configuration, then rerun the scan.";
}

function ScanOutcome({ scan, findings }: { scan: Scan; findings: Finding[] }) {
  const blockers = findings
    .filter((finding) => finding.is_blocking)
    .sort(
      (a, b) =>
        SEVERITY_ORDER[a.severity] - SEVERITY_ORDER[b.severity] ||
        a.category.localeCompare(b.category) ||
        a.title.localeCompare(b.title),
    );
  const nonBlockingCount = findings.length - blockers.length;
  const topBlockers = blockers.slice(0, 5);

  return (
    <>
      <section className={`card scan-summary ${scan.decision}`}>
        <div>
          <strong>{scan.decision === "BLOCK" ? "What is blocking this scan" : "Scan outcome"}</strong>
          <p>
            {scan.decision === "BLOCK"
              ? blockers.length > 0
                ? `${blockers.length} finding${blockers.length === 1 ? "" : "s"} are marked as policy-blocking. Fix these first, then rerun the workflow.`
                : "The policy returned BLOCK, but no individual findings are marked as blocking. Review the policy reasons below and inspect the CI run."
              : findings.length > 0
                ? `No policy threshold was breached. ${findings.length} finding${findings.length === 1 ? "" : "s"} remain, and ${nonBlockingCount} do not currently block deployment.`
                : "No findings were reported and the scan passed policy."}
          </p>
          {scan.decision === "BLOCK" && nonBlockingCount > 0 && (
            <p className="muted">{nonBlockingCount} additional finding{nonBlockingCount === 1 ? "" : "s"} are not currently blocking.</p>
          )}
          {scan.workflow_run_id && (
            <p className="muted">GitHub Actions run ID: <code>{scan.workflow_run_id}</code></p>
          )}
        </div>
        <div className="scan-summary-counts">
          <span><strong>{blockers.length}</strong><span>blocking</span></span>
          <span><strong>{nonBlockingCount}</strong><span>non-blocking</span></span>
        </div>
      </section>

      {scan.decision === "BLOCK" && (
        <>
          <h2>Recommended unblock plan</h2>
          <p className="muted">
            Start with the highest-severity blocking findings. Fixes are based on the scanner's remediation data when available.
          </p>
          {topBlockers.length > 0 ? (
            <>
              <ol className="recommendations">
                {topBlockers.map((finding) => (
                  <li className="card recommendation" key={finding.id}>
                    <div className="recommendation-meta">
                      <span className={`sev ${finding.severity}`}>{finding.severity}</span>
                      <span className="tag">{finding.category} · {finding.tool}</span>
                      <code>{finding.rule_id}</code>
                    </div>
                    <h3>{finding.title}</h3>
                    {finding.description && <p className="finding-description">{finding.description}</p>}
                    <p className="muted">
                      Affected:{" "}
                      <code>
                        {finding.file_path ?? finding.package ?? "location not provided"}
                        {finding.start_line ? `:${finding.start_line}` : ""}
                      </code>
                      {finding.package && (
                        <> · {finding.package} {finding.installed_version ?? ""}
                          {finding.fixed_version && ` → ${finding.fixed_version}`}
                        </>
                      )}
                    </p>
                    <p className="fix"><strong>Recommended fix:</strong> {recommendationFor(finding)}</p>
                  </li>
                ))}
              </ol>
              {blockers.length > topBlockers.length && (
                <p className="muted">
                  Showing the top {topBlockers.length} of {blockers.length} blocking findings. Use “Blocking only” below to review the rest.
                </p>
              )}
            </>
          ) : (
            <div className="card">
              <p className="muted">
                No finding-level remediation is available for this policy decision. Use the policy reasons below and the CI run ID to investigate.
              </p>
            </div>
          )}
        </>
      )}

      {scan.reasons.length > 0 && (
        <>
          <h2>Policy reasons</h2>
          <details className="card policy-reasons">
            <summary>Show all {scan.reasons.length} policy reason{scan.reasons.length === 1 ? "" : "s"}</summary>
            <ul className="reason-list">{scan.reasons.map((reason, index) => <li key={index}>{reason}</li>)}</ul>
          </details>
        </>
      )}
    </>
  );
}

export default function ScanDetail() {
  const { scanId } = useParams();
  const id = Number(scanId);
  const scan = useAsync(() => api.scan(id), [id]);
  const findings = useAsync(() => api.findings(id), [id]);
  const [category, setCategory] = useState("");
  const [severity, setSeverity] = useState("");
  const [blockingOnly, setBlockingOnly] = useState(false);

  const filtered = useMemo(
    () =>
      (findings.data ?? []).filter(
        (f) =>
          (!category || f.category === category) &&
          (!severity || f.severity === severity) &&
          (!blockingOnly || f.is_blocking),
      ),
    [findings.data, category, severity, blockingOnly],
  );

  return (
    <>
      <Loading state={scan}>
        {(s) => (
          <>
            <div className={`banner ${s.decision}`}>
              <span className="big">{s.decision === "BLOCK" ? "Deployment BLOCKED" : "PASS"}</span>
              <span>
                {s.decision === "BLOCK"
                  ? "Policy-violating findings were detected."
                  : "No findings breached the deployment policy."}
              </span>
            </div>
            <p className="muted">
              Scan #{s.id} · commit <code>{shortSha(s.commit_sha)}</code> · {s.branch ?? "no branch"} ·{" "}
              {when(s.started_at)} · policy v{s.policy_version} ·{" "}
              <Link to={`/repos/${s.repo_id}`}>history</Link>
            </p>
            <SeverityTiles scan={s} />
            <Loading state={findings}>
              {(items) => <ScanOutcome scan={s} findings={items} />}
            </Loading>
          </>
        )}
      </Loading>

      <h2>Findings</h2>
      <div className="filters">
        <select value={category} onChange={(e) => setCategory(e.target.value)}>
          <option value="">All categories</option>
          {["sast", "dependency", "secret", "container", "iac"].map((c) => <option key={c}>{c}</option>)}
        </select>
        <select value={severity} onChange={(e) => setSeverity(e.target.value)}>
          <option value="">All severities</option>
          {["critical", "high", "medium", "low", "info"].map((c) => <option key={c}>{c}</option>)}
        </select>
        <label className="blocking-filter">
          <input type="checkbox" checked={blockingOnly} onChange={(event) => setBlockingOnly(event.target.checked)} />
          Blocking only <span className="muted">({findings.data?.filter((finding) => finding.is_blocking).length ?? "…"})</span>
        </label>
      </div>
      <Loading state={findings}>{() => <FindingsTable findings={filtered} />}</Loading>
    </>
  );
}
