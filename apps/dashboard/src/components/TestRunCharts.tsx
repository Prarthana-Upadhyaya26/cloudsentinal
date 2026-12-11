import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { TestHistoryObservation, TestRunTrendPoint } from "../types";

const HEALTH_COLORS = {
  passed: "#1a7f4b",
  failed: "#c0262d",
  skipped: "#718096",
};

export function RunHealthChart({ points }: { points: TestRunTrendPoint[] }) {
  if (points.length === 0) return null;
  const data = points.map((point) => ({
    ...point,
    label: `${point.run_id} · ${point.run_attempt}`,
  }));
  return (
    <div className="analytics-chart">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data}>
          <CartesianGrid strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey="label" angle={-20} textAnchor="end" height={56} />
          <YAxis allowDecimals={false} />
          <Tooltip />
          <Legend />
          <Bar dataKey="passed_count" name="Passed" fill={HEALTH_COLORS.passed} />
          <Bar dataKey="failed_count" name="Failed" fill={HEALTH_COLORS.failed} />
          <Bar dataKey="skipped_count" name="Skipped" fill={HEALTH_COLORS.skipped} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function TestDurationChart({
  observations,
  baselineMedian,
}: {
  observations: TestHistoryObservation[];
  baselineMedian: number | null;
}) {
  const data = observations.map((item) => ({
    ...item,
    label: `${item.run_id} · ${item.run_attempt}`,
  }));
  return (
    <div className="analytics-chart">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data}>
          <CartesianGrid strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey="label" angle={-20} textAnchor="end" height={56} />
          <YAxis unit="s" />
          <Tooltip />
          {baselineMedian !== null && (
            <ReferenceLine
              y={baselineMedian}
              stroke="#b7791f"
              strokeDasharray="4 4"
              label="Baseline median"
            />
          )}
          <Line
            type="monotone"
            dataKey="duration_seconds"
            name="Duration"
            stroke="#1f4fd8"
            strokeWidth={2}
            dot={{ r: 3 }}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
