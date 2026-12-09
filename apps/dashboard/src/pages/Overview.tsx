import { Link } from "react-router-dom";
import { api, useAsync } from "../api";
import { DecisionBadge, Loading, shortSha, when } from "../components/common";
import { TrendChart } from "../components/TrendChart";

export default function Overview() {
  const repos = useAsync(api.repositories, []);
  const trends = useAsync(() => api.trends(), []);

  return (
    <>
      <h1>Repositories</h1>
      <Loading state={repos}>
        {(list) =>
          list.length === 0 ? (
            <p className="muted">No repositories yet. Create one with POST /api/v1/repositories.</p>
          ) : (
            <div className="grid repos">
              {list.map((r) => (
                <Link key={r.id} to={`/repos/${r.id}`} className="card" style={{ color: "inherit" }}>
                  <strong>{r.name}</strong>
                  {r.latest_scan ? (
                    <>
                      <div style={{ margin: "8px 0" }}><DecisionBadge decision={r.latest_scan.decision} /></div>
                      <div className="muted">
                        {r.latest_scan.critical_count} critical · {r.latest_scan.high_count} high ·{" "}
                        {r.latest_scan.medium_count} medium
                      </div>
                      <div className="muted">
                        {shortSha(r.latest_scan.commit_sha)} · {when(r.latest_scan.started_at)}
                      </div>
                    </>
                  ) : (
                    <p className="muted">No scans yet</p>
                  )}
                </Link>
              ))}
            </div>
          )
        }
      </Loading>
      <h2>Findings per scan</h2>
      <Loading state={trends}>{(t) => <TrendChart points={t} />}</Loading>
    </>
  );
}
