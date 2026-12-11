import { Link, useParams } from "react-router-dom";
import { api, useAsync } from "../api";
import { Loading, when } from "../components/common";
import { RunHealthChart } from "../components/TestRunCharts";
import type { AnalyticsStatus, AnalyticsWindow, TestAnalytics } from "../types";

function testHistoryPath(repoId: number, testIdentity: string) {
  const query = new URLSearchParams({ test_identity: testIdentity });
  return `/repos/${repoId}/test-history?${query.toString()}`;
}

function SignalMethod({
  status,
  method,
  history,
}: {
  status: AnalyticsStatus;
  method: string;
  history: AnalyticsWindow;
}) {
  return (
    <div className="analytics-method">
      <span className={`analytics-status ${status}`}>
        {status === "ready" ? "History sufficient" : "Insufficient history"}
      </span>
      <p>{method}</p>
      <p className="muted">
        Window: latest {history.window_size} distinct runs; {history.observed_runs} observed;
        minimum {history.minimum_runs}
        {history.oldest_completed_at && history.newest_completed_at
          ? ` · ${when(history.oldest_completed_at)} – ${when(history.newest_completed_at)}`
          : ""}
      </p>
      {history.run_ids.length > 0 && (
        <details className="analytics-run-window">
          <summary>Runs included</summary>
          <p>{history.run_ids.join(", ")}</p>
        </details>
      )}
    </div>
  );
}

function InsufficientNotice({ children }: { children: string }) {
  return <p className="analytics-insufficient">{children}</p>;
}

function TestStabilityContent({ analytics }: { analytics: TestAnalytics }) {
  return (
    <>
      <div className="analytics-page-heading">
        <div>
          <h1>Test stability · {analytics.repository_name}</h1>
          <p className="muted">Calculated {when(analytics.generated_at)} from uploaded JUnit history.</p>
        </div>
        <Link to={`/repos/${analytics.repo_id}`}>Repository history →</Link>
      </div>

      <section className="card analytics-section">
        <h2>Pass/fail trends and failure counts</h2>
        <SignalMethod
          status={analytics.pass_fail.status}
          method={analytics.pass_fail.method}
          history={analytics.pass_fail.history_window}
        />
        <div className="analytics-totals">
          <span><strong>{analytics.pass_fail.total_passed}</strong> passed</span>
          <span><strong>{analytics.pass_fail.total_failed}</strong> failed</span>
          <span><strong>{analytics.pass_fail.total_skipped}</strong> skipped</span>
        </div>
        <RunHealthChart points={analytics.pass_fail.points} />
        {analytics.pass_fail.status === "insufficient_history" && (
          <InsufficientNotice>
            Run-level counts are shown, but the history is below the minimum for stability signals.
          </InsufficientNotice>
        )}
        {analytics.pass_fail.points.length === 0 ? (
          <p className="muted">No test runs have been uploaded for this repository.</p>
        ) : (
          <div className="analytics-table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Run</th><th>Completed</th><th>Passed</th><th>Failed</th>
                  <th>Skipped</th><th>Pass rate</th>
                </tr>
              </thead>
              <tbody>
                {analytics.pass_fail.points.map((point) => (
                  <tr key={`${point.run_id}-${point.run_attempt}`}>
                    <td>{point.run_id} · attempt {point.run_attempt}</td>
                    <td>{when(point.completed_at)}</td>
                    <td>{point.passed_count}</td>
                    <td>{point.failed_count}</td>
                    <td>{point.skipped_count}</td>
                    <td>
                      {point.pass_rate_percent === null
                        ? "n/a"
                        : `${point.pass_rate_percent.toFixed(1)}%`}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="card analytics-section">
        <h2>Flaky candidates</h2>
        <SignalMethod
          status={analytics.flaky.status}
          method={analytics.flaky.method}
          history={analytics.flaky.history_window}
        />
        {analytics.flaky.status === "insufficient_history" ? (
          <InsufficientNotice>
            Candidate classification is withheld until at least five distinct runs are available.
          </InsufficientNotice>
        ) : analytics.flaky.candidate_count === 0 ? (
          <p className="muted">
            No candidates met the rule among {analytics.flaky.assessed_test_count} tests with enough observations.
          </p>
        ) : (
          <div className="analytics-candidate-list">
            {analytics.flaky.candidates.map((candidate) => (
              <article className="analytics-candidate" key={candidate.test_identity}>
                <h3>
                  <Link to={testHistoryPath(analytics.repo_id, candidate.test_identity)}>
                    {candidate.name}
                  </Link>
                </h3>
                <p className="muted">{candidate.test_identity}</p>
                <p>
                  {candidate.observed_runs} observations · {candidate.transition_count} outcome
                  transitions · retries in {candidate.retry_run_count} runs
                  ({candidate.total_retry_count} total retries)
                </p>
                <details>
                  <summary>Outcome evidence</summary>
                  <ul>
                    {candidate.evidence.map((item) => (
                      <li key={`${item.run_id}-${item.run_attempt}`}>
                        {item.run_id} · attempt {item.run_attempt}: {item.status}
                        {item.retry_count > 0 ? ` · ${item.retry_count} retries` : ""}
                      </li>
                    ))}
                  </ul>
                </details>
              </article>
            ))}
          </div>
        )}
        {analytics.flaky.omitted_candidate_count > 0 && (
          <p className="muted">{analytics.flaky.omitted_candidate_count} more candidates omitted from this response.</p>
        )}
        {analytics.flaky.insufficient_test_count > 0 && (
          <details className="analytics-insufficient-list">
            <summary>
              {analytics.flaky.insufficient_test_count} tests have insufficient per-test history
            </summary>
            <ul>
              {analytics.flaky.insufficient_tests.map((test) => (
                <li key={test.test_identity}>
                  <Link to={testHistoryPath(analytics.repo_id, test.test_identity)}>
                    {test.test_identity}
                  </Link>
                  : {test.observed_runs}/{test.minimum_runs} observations
                </li>
              ))}
            </ul>
          </details>
        )}
      </section>

      <section className="card analytics-section">
        <h2>Slowdowns</h2>
        <SignalMethod
          status={analytics.slowdowns.status}
          method={analytics.slowdowns.method}
          history={analytics.slowdowns.history_window}
        />
        {analytics.slowdowns.status === "insufficient_history" ? (
          <InsufficientNotice>
            Slowdown classification is withheld until the repository has at least five distinct runs.
          </InsufficientNotice>
        ) : analytics.slowdowns.candidate_count === 0 ? (
          <p className="muted">
            No slowdowns met the rule among {analytics.slowdowns.assessed_test_count} tests with usable baselines.
          </p>
        ) : (
          <div className="analytics-candidate-list">
            {analytics.slowdowns.candidates.map((candidate) => (
              <article className="analytics-candidate" key={candidate.test_identity}>
                <h3>
                  <Link to={testHistoryPath(analytics.repo_id, candidate.test_identity)}>
                    {candidate.name}
                  </Link>
                </h3>
                <p className="muted">{candidate.test_identity}</p>
                <p>
                  Latest: {candidate.latest_duration_seconds.toFixed(3)}s
                  ({candidate.latest_status}) · baseline median:{" "}
                  {candidate.baseline_median_seconds.toFixed(3)}s ·{" "}
                  <strong>{candidate.slowdown_percent.toFixed(1)}% slower</strong>
                </p>
                <details>
                  <summary>Baseline evidence ({candidate.baseline_samples.length} passing runs)</summary>
                  <ul>
                    {candidate.baseline_samples.map((sample) => (
                      <li key={`${sample.run_id}-${sample.run_attempt}`}>
                        {sample.run_id} · attempt {sample.run_attempt}:{" "}
                        {sample.duration_seconds.toFixed(3)}s
                      </li>
                    ))}
                  </ul>
                </details>
              </article>
            ))}
          </div>
        )}
        {analytics.slowdowns.omitted_candidate_count > 0 && (
          <p className="muted">{analytics.slowdowns.omitted_candidate_count} more slowdowns omitted from this response.</p>
        )}
        {analytics.slowdowns.insufficient_test_count > 0 && (
          <details className="analytics-insufficient-list">
            <summary>
              {analytics.slowdowns.insufficient_test_count} tests lack a usable baseline
            </summary>
            <ul>
              {analytics.slowdowns.insufficient_tests.map((test) => (
                <li key={test.test_identity}>
                  <Link to={testHistoryPath(analytics.repo_id, test.test_identity)}>
                    {test.test_identity}
                  </Link>
                  : {test.successful_baseline_runs}/
                  {test.minimum_baseline_runs} passing baseline runs — {test.reason}
                </li>
              ))}
            </ul>
          </details>
        )}
      </section>

      <section className="card analytics-section">
        <h2>Repeated failure groups</h2>
        <SignalMethod
          status={analytics.failure_groups.status}
          method={analytics.failure_groups.method}
          history={analytics.failure_groups.history_window}
        />
        {analytics.failure_groups.status === "insufficient_history" ? (
          <InsufficientNotice>
            Repeated failure groups are withheld until at least five distinct runs are available.
          </InsufficientNotice>
        ) : analytics.failure_groups.group_count === 0 ? (
          <p className="muted">No normalized failure message appeared at least twice in this history window.</p>
        ) : (
          <div className="analytics-candidate-list">
            {analytics.failure_groups.groups.map((group) => (
              <article className="analytics-candidate" key={group.normalized_message}>
                <h3>{group.failure_count} matching failures</h3>
                <p className="analytics-common-terms">
                  {group.common_terms.map((term) => <span className="tag" key={term}>{term}</span>)}
                </p>
                <code className="analytics-normalized-message">{group.normalized_message}</code>
                <details>
                  <summary>Failure evidence ({group.evidence.length} shown)</summary>
                  <ul>
                    {group.evidence.map((item, index) => (
                      <li key={`${item.run_id}-${item.test_identity}-${index}`}>
                        {item.run_id} · attempt {item.run_attempt} ·{" "}
                        <Link to={testHistoryPath(analytics.repo_id, item.test_identity)}>
                          {item.test_identity}
                        </Link>
                        <br />
                        <span className="muted">{item.message}</span>
                      </li>
                    ))}
                  </ul>
                </details>
              </article>
            ))}
          </div>
        )}
        {analytics.failure_groups.ungrouped_failure_count > 0 && (
          <p className="muted">
            {analytics.failure_groups.ungrouped_failure_count} failure occurrences were not part of a repeated group.
          </p>
        )}
        {analytics.failure_groups.omitted_group_count > 0 && (
          <p className="muted">{analytics.failure_groups.omitted_group_count} more groups omitted from this response.</p>
        )}
      </section>
    </>
  );
}

export default function TestStability() {
  const { repoId } = useParams();
  const id = Number(repoId);
  const analytics = useAsync(() => api.testAnalytics(id), [id]);

  return (
    <Loading state={analytics}>
      {(data) => <TestStabilityContent analytics={data} />}
    </Loading>
  );
}
