import { Link, useParams } from "react-router-dom";
import { api, useAsync } from "../api";
import { FindingsTable, Loading } from "../components/common";

export default function Compare() {
  const { base, head } = useParams();
  const b = Number(base);
  const h = Number(head);
  const diff = useAsync(() => api.compare(b, h), [b, h]);

  return (
    <>
      <h1>Scan #{b} → #{h}</h1>
      <Loading state={diff}>
        {(d) => (
          <>
            <div className="grid sev" style={{ gridTemplateColumns: "repeat(3, 1fr)" }}>
              <div className="card sev-tile"><div className="n" style={{ color: "var(--block)" }}>{d.new.length}</div><div className="muted">new</div></div>
              <div className="card sev-tile"><div className="n" style={{ color: "var(--pass)" }}>{d.fixed.length}</div><div className="muted">fixed</div></div>
              <div className="card sev-tile"><div className="n">{d.unchanged_count}</div><div className="muted">still open</div></div>
            </div>
            <h2>Fixed</h2>
            <FindingsTable findings={d.fixed} />
            <h2>New</h2>
            <FindingsTable findings={d.new} />
            <p className="muted"><Link to={`/scans/${h}`}>View scan #{h}</Link></p>
          </>
        )}
      </Loading>
    </>
  );
}
