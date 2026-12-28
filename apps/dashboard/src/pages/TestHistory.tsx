import { Link, useParams, useSearchParams } from "react-router-dom";
import { api, useAsync } from "../api";
import { Loading, shortSha, when } from "../components/common";
import { TestDurationChart } from "../components/TestRunCharts";
import type { AnalyticsStatus, TestHistory as TestHistoryData } from "../types";

function signalLabel(status: AnalyticsStatus | "not_applicable", flagged: boolean | null) {
  if (status === "insufficient_history") return "Insufficient history";
  if (status === "not_applicable") return "Not applicable";
  if (flagged === null) return "Not evaluated";
  return flagged ? "Flagged" : "Not flagged";
}

function HistorySignal({
  title,
  status,
  flagged,
  explanation,
}: {
  title: string;
  status: AnalyticsStatus | "not_applicable";
  flagged: boolean | null;
  explanation: string;
}) {
  return (
    <article className="card test-history-signal">
      <div className="test-history-signal-heading">
        <h2>{title}</h2>
        <span className={`analytics-status ${status} ${flagged ? "flagged" : ""}`}>
          {signalLabel(status, flagged)}
        </span>
      </div>
      <p>{explanation}</p>
    </article>
  );
}

function TestHistoryContent({ history }: { history: TestHistoryData }) {
  return (
    <>
      <div className="analytics-page-heading">
        <div>
          <h1>{history.name}</h1>
          <p className="muted">{history.test_identity}</p>
          <p className="muted">
            {history.repository_name} · suite {history.suite_name} · class {history.classname}
          </p>
        </div>
        <div className="test-history-links">
          <Link to={`/repos/${history.repo_id}/test-stability`}>Test stability →</Link>
          <Link to={`/repos/${history.repo_id}`}>Repository history →</Link>
        </div>
      </div>

      <section className="card analytics-section">
        <h2>Recent test outcomes</h2>
        <p className="muted">
          Latest {history.history_window.window_size} distinct repository runs;{" "}
          {history.observations.length} contain this test out of{" "}
          {history.history_window.observed_runs} available. At least{" "}
          {history.history_window.minimum_runs} repository runs are required for classification.
          Latest attempt per run is used.
          {history.history_window.oldest_completed_at &&
            history.history_window.newest_completed_at &&
            ` Window: ${when(history.history_window.oldest_completed_at)} – ${when(history.history_window.newest_completed_at)}.`}
        </p>
        {history.observations.length > 0 ? (
          <>
            <TestDurationChart
              observations={history.observations}
              baselineMedian={history.slowdown.baseline_median_seconds}
            />
            <div className="analytics-table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Run</th><th>Completed</th><th>Commit</th><th>Status</th>
                    <th>Lane</th><th>Duration</th><th>Retries</th><th>Failure</th>
                  </tr>
                </thead>
                <tbody>
                  {history.observations.map((observation) => (
                    <tr key={`${observation.run_id}-${observation.run_attempt}`}>
                      <td>{observation.run_id} · attempt {observation.run_attempt}</td>
                      <td>{when(observation.completed_at)}</td>
                      <td><code>{shortSha(observation.commit_sha)}</code></td>
                      <td>
                        <span className={`test-result ${observation.status}`}>
                          {observation.status}
                        </span>
                      </td>
                      <td>
                        {observation.quarantined ? (
                          <span className="tag">Quarantined</span>
                        ) : (
                          <span className="muted">Blocking</span>
                        )}
                      </td>
                      <td>{observation.duration_seconds.toFixed(3)}s</td>
                      <td>{observation.retry_count}</td>
                      <td>
                        {observation.failure_message || observation.failure_details ? (
                          <details>
                            <summary>{observation.failure_message ?? "Failure details"}</summary>
                            {observation.failure_type && (
                              <p className="muted">{observation.failure_type}</p>
                            )}
                            {observation.failure_details && (
                              <pre className="test-failure-details">
                                {observation.failure_details}
                              </pre>
                            )}
                          </details>
                        ) : (
                          <span className="muted">—</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        ) : (
          <p className="muted">No observations are available in this history window.</p>
        )}
      </section>

      <section className="test-history-signals">
        <HistorySignal
          title="Flakiness"
          status={history.flaky.status}
          flagged={history.flaky.flagged}
          explanation={history.flaky.explanation}
        />
        <HistorySignal
          title="Duration baseline"
          status={history.slowdown.status}
          flagged={history.slowdown.flagged}
          explanation={history.slowdown.explanation}
        />
        <HistorySignal
          title="Repeated failure group"
          status={history.failure_groups.status}
          flagged={history.failure_groups.flagged}
          explanation={history.failure_groups.explanation}
        />
      </section>

      {history.slowdown.baseline_samples.length > 0 && (
        <section className="card analytics-section">
          <h2>Slowdown baseline evidence</h2>
          <p className="muted">
            Median: {history.slowdown.baseline_median_seconds?.toFixed(3)}s ·{" "}
            {history.slowdown.baseline_samples.length} earlier passing observations
          </p>
          <ul>
            {history.slowdown.baseline_samples.map((sample) => (
              <li key={`${sample.run_id}-${sample.run_attempt}`}>
                {sample.run_id} · attempt {sample.run_attempt}:{" "}
                {sample.duration_seconds.toFixed(3)}s
              </li>
            ))}
          </ul>
        </section>
      )}

      {history.failure_groups.groups.length > 0 && (
        <section className="card analytics-section">
          <h2>Matching repository failure groups</h2>
          {history.failure_groups.groups.map((group) => (
            <article className="analytics-candidate" key={group.normalized_message}>
              <h3>{group.failure_count} matching failures</h3>
              <p className="analytics-common-terms">
                {group.common_terms.map((term) => (
                  <span className="tag" key={term}>{term}</span>
                ))}
              </p>
              <code className="analytics-normalized-message">{group.normalized_message}</code>
              <ul>
                {group.evidence.map((item, index) => (
                  <li key={`${item.run_id}-${item.test_identity}-${index}`}>
                    {item.run_id} · {item.test_identity} · {item.message}
                  </li>
                ))}
              </ul>
            </article>
          ))}
        </section>
      )}
    </>
  );
}

export default function TestHistory() {
  const { repoId } = useParams();
  const [searchParams] = useSearchParams();
  const id = Number(repoId);
  const testIdentity = searchParams.get("test_identity") ?? "";
  const history = useAsync(
    () =>
      testIdentity
        ? api.testHistory(id, testIdentity)
        : Promise.reject(new Error("A test identity is required to load history.")),
    [id, testIdentity],
  );

  return (
    <Loading state={history}>
      {(data) => <TestHistoryContent history={data} />}
    </Loading>
  );
}
