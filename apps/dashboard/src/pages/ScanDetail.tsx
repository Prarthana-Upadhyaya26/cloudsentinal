import { useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, useAsync } from "../api";
import { FindingsTable, Loading, SeverityTiles, shortSha, when } from "../components/common";

export default function ScanDetail() {
  const { scanId } = useParams();
  const id = Number(scanId);
  const scan = useAsync(() => api.scan(id), [id]);
  const findings = useAsync(() => api.findings(id), [id]);
  const [category, setCategory] = useState("");
  const [severity, setSeverity] = useState("");

  const filtered = useMemo(
    () =>
      (findings.data ?? []).filter(
        (f) => (!category || f.category === category) && (!severity || f.severity === severity),
      ),
    [findings.data, category, severity],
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
            {s.decision === "BLOCK" && s.reasons.length > 0 && (
              <>
                <h2>Why it was blocked</h2>
                <div className="card"><ul style={{ margin: 0, paddingLeft: 18 }}>{s.reasons.map((r, i) => <li key={i}>{r}</li>)}</ul></div>
              </>
            )}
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
          {["critical", "high", "medium", "low"].map((c) => <option key={c}>{c}</option>)}
        </select>
      </div>
      <Loading state={findings}>{() => <FindingsTable findings={filtered} />}</Loading>
    </>
  );
}
