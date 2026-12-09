import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, useAsync } from "../api";
import { DecisionBadge, Loading, shortSha, when } from "../components/common";
import { TrendChart } from "../components/TrendChart";

export default function History() {
  const { repoId } = useParams();
  const id = Number(repoId);
  const scans = useAsync(() => api.repoScans(id), [id]);
  const trends = useAsync(() => api.trends(id), [id]);
  const [base, setBase] = useState<number | "">("");
  const [head, setHead] = useState<number | "">("");
  const nav = useNavigate();

  return (
    <>
      <h1>Scan history</h1>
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
          </>
        )}
      </Loading>
    </>
  );
}
