import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, useAsync } from "../api";
import {
  DecisionBadge,
  JobResultBadge,
  Loading,
  WorkflowOutcomeBadge,
  shortSha,
  when,
} from "../components/common";
import { TrendChart } from "../components/TrendChart";

export default function History() {
  const { repoId } = useParams();
  const id = Number(repoId);
  const scans = useAsync(() => api.repoScans(id), [id]);
  const workflows = useAsync(() => api.workflowRuns(id), [id]);
  const trends = useAsync(() => api.trends(id), [id]);
  const [base, setBase] = useState<number | "">("");
  const [head, setHead] = useState<number | "">("");
  const nav = useNavigate();

  return (
    <>
      <div className="history-heading">
        <h1>Scan history</h1>
        <Link to={`/repos/${id}/test-stability`} className="action-link">
          Test stability analytics →
        </Link>
      </div>
      <Loading state={trends}>{(t) => <TrendChart points={t} />}</Loading>
      <h2>Scans</h2>
      <Loading state={scans}>
        {(list) => (
          <>
            <div className="filters">
              <span className="muted">Compare</span>
              <select value={base} onChange={(e) => setBase(e.target.value ? Number(e.target.value) : "")}>
                <option value="">older scan…</option>
                {list.map((s) => <option key={s.id} value={s.id}>#{s.id} {shortSha(s.commit_sha)}</option>)}
              </select>
              <span className="muted">with</span>
              <select value={head} onChange={(e) => setHead(e.target.value ? Number(e.target.value) : "")}>
                <option value="">newer scan…</option>
                {list.map((s) => <option key={s.id} value={s.id}>#{s.id} {shortSha(s.commit_sha)}</option>)}
              </select>
              <button disabled={!base || !head} onClick={() => nav(`/compare/${base}/${head}`)}>Compare</button>
            </div>
            <table>
              <thead>
                <tr><th>Scan</th><th>Decision</th><th>Commit</th><th>Branch</th><th>C / H / M / L</th><th>When</th></tr>
              </thead>
              <tbody>
                {list.map((s) => (
                  <tr key={s.id}>
                    <td><Link to={`/scans/${s.id}`}>#{s.id}</Link></td>
                    <td><DecisionBadge decision={s.decision} /></td>
                    <td><code>{shortSha(s.commit_sha)}</code></td>
                    <td>{s.branch ?? "-"}</td>
                    <td>{s.critical_count} / {s.high_count} / {s.medium_count} / {s.low_count}</td>
                    <td className="muted">{when(s.started_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <h2>CI workflow history</h2>
            <Loading state={workflows}>
              {(runs) =>
                runs.length === 0 ? (
                  <p className="muted">
                    No workflow status has been uploaded yet. Configure CS_API_URL and CS_API_KEY for trusted push runs.
                  </p>
                ) : (
                  <div className="workflow-table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>Run</th>
                          <th>Outcome</th>
                          <th>Scan</th>
                          <th>Policy evaluation</th>
                          <th>Application tests</th>
                          <th>Deploy</th>
                          <th>Commit</th>
                          <th>Completed</th>
                        </tr>
                      </thead>
                      <tbody>
                        {runs.map((run) => {
                          const matchingScan = list.find(
                            (scan) =>
                              scan.workflow_run_id === run.workflow_run_id &&
                              scan.workflow_run_attempt === run.run_attempt,
                          );
                          return (
                            <tr key={run.id}>
                              <td>
                                <a href={run.run_url} target="_blank" rel="noopener noreferrer">
                                  {run.workflow_name} #{run.workflow_run_id} · attempt {run.run_attempt} ↗
                                </a>
                              </td>
                              <td><WorkflowOutcomeBadge run={run} scan={matchingScan} /></td>
                              <td><JobResultBadge result={run.job_results.scan} /></td>
                              <td>
                                {matchingScan?.decision === "BLOCK" &&
                                run.job_results.evaluate === "failure" ? (
                                  <DecisionBadge decision="BLOCK" />
                                ) : (
                                  <JobResultBadge result={run.job_results.evaluate} />
                                )}
                              </td>
                              <td><JobResultBadge result={run.job_results["app-tests"]} /></td>
                              <td><JobResultBadge result={run.job_results.deploy} /></td>
                              <td><code>{shortSha(run.commit_sha)}</code></td>
                              <td className="muted">{when(run.completed_at)}</td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                )
              }
            </Loading>
          </>
        )}
      </Loading>
    </>
  );
}
