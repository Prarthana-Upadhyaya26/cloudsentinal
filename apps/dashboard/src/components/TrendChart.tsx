import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { TrendPoint } from "../types";

// Severity colours match the CSS tokens' light-mode values.
const COLORS = { critical: "#a4161a", high: "#d9480f", medium: "#b7791f", low: "#2b6cb0" };

export function TrendChart({ points }: { points: TrendPoint[] }) {
  if (points.length === 0) return <p className="muted">No scans yet.</p>;
  const data = points.map((p) => ({ ...p, label: `#${p.scan_id}` }));
  return (
    <div className="card" style={{ height: 280 }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data}>
          <CartesianGrid strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey="label" />
          <YAxis allowDecimals={false} />
          <Tooltip />
          <Legend />
          {(Object.keys(COLORS) as (keyof typeof COLORS)[]).map((k) => (
            <Bar key={k} dataKey={k} stackId="s" fill={COLORS[k]} />
          ))}
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
