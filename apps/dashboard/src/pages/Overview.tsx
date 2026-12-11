import { Link } from "react-router-dom";
import { api, useAsync } from "../api";
import {
  DecisionBadge,
  JobResultBadge,
  Loading,
  WorkflowOutcomeBadge,
  shortSha,
  when,
  workflowOutcome,
} from "../components/common";
import { TrendChart } from "../components/TrendChart";

const WORKFLOW_STAGES = [
  ["scan", "Scan"],
  ["evaluate", "Policy evaluation"],
  ["deploy", "Deployment"],
] as const;

export default function Overview() {
  const repos = useAsync(api.repositories, []);
  const trends = useAsync(() => api.trends(), []);

  return (
    <>
      <h1>Repositories</h1>
      <Loading state={repos}>
        {(list) => {
          const workflowPriority = (repo: (typeof list)[number]) => {
            const outcome = repo.latest_workflow_run
              ? workflowOutcome(repo.latest_workflow_run, repo.latest_scan)
              : null;
            if (outcome === "BLOCKED" || repo.latest_scan?.decision === "BLOCK") return 0;
            if (outcome === "FAILED") return 1;
            if (outcome === "CANCELLED") return 2;
            return 3;
          };
          const ordered = [...list].sort(
            (a, b) => workflowPriority(a) - workflowPriority(b),
          );
          const blockedCount = list.filter((repo) => repo.latest_scan?.decision === "BLOCK").length;
          const failedWorkflowCount = list.filter(
            (repo) =>
              repo.latest_workflow_run &&
              workflowOutcome(repo.latest_workflow_run, repo.latest_scan) === "FAILED",
          ).length;
          const scannedCount = list.filter((repo) => repo.latest_scan !== null).length;

          return (
            <>
              <p className="muted overview-status">
                {list.length === 0
                  ? "No repositories have been added yet."
                  : blockedCount > 0 || failedWorkflowCount > 0
                    ? `${blockedCount} latest scan${blockedCount === 1 ? "" : "s"} blocked by policy; ${failedWorkflowCount} latest workflow${failedWorkflowCount === 1 ? "" : "s"} failed outside a known policy block.`
                    : scannedCount > 0
                      ? `All ${scannedCount} repositories with scans currently pass policy.`
                      : `${list.length} repositories added; none have been scanned yet.`}
              </p>
              {list.length === 0 ? (
                <p className="muted">Create a repository with POST /api/v1/repositories to get started.</p>
              ) : (
                <div className="grid repos">
                  {ordered.map((repo) => {
                    const workflowRun = repo.latest_workflow_run;
                    return (
                      <article
                        key={repo.id}
                        className={`card repo-card${repo.latest_scan ? ` ${repo.latest_scan.decision}` : ""}`}
                      >
                        <div className="repo-card-header">
                          <Link to={`/repos/${repo.id}`} className="repo-name">
                            {repo.name}
                          </Link>
                          {repo.latest_scan && (
                            <DecisionBadge decision={repo.latest_scan.decision} />
                          )}
                        </div>
                        {workflowRun && (
                          <section className="workflow-summary">
                            <div className="workflow-summary-header">
                              <strong>Latest CI workflow</strong>
                              <WorkflowOutcomeBadge run={workflowRun} scan={repo.latest_scan} />
                            </div>
                            <p className="muted">
                              {workflowRun.workflow_name} · attempt {workflowRun.run_attempt} ·{" "}
                              {when(workflowRun.completed_at)}
                            </p>
                            <div className="workflow-stages">
                              {WORKFLOW_STAGES.map(([key, label]) => (
                                <span className="workflow-stage" key={key}>
                                  {label}:{" "}
                                  <JobResultBadge result={workflowRun.job_results[key]} />
                                </span>
                              ))}
                            </div>
                            <a
                              href={workflowRun.run_url}
                              target="_blank"
                              rel="noopener noreferrer"
                            >
                              Workflow details ↗
                            </a>
                          </section>
                        )}
                        {repo.latest_scan ? (
                          <>
                            <div className="repo-scan-meta">
                              <span>Scan #{repo.latest_scan.id}</span>
                              <span>
                                {repo.latest_scan.branch ?? "no branch"} ·{" "}
                                {shortSha(repo.latest_scan.commit_sha)}
                              </span>
                              <span>{when(repo.latest_scan.started_at)}</span>
                            </div>
                            <p className="repo-summary">
                              {repo.latest_scan.decision === "BLOCK"
                                ? "This scan did not meet policy. Review the scan details to see what must change before deployment."
                                : "No policy threshold was breached. Review any remaining findings if you want to improve the baseline."}
                            </p>
                            <div className="repo-severity">
                              <span><b>{repo.latest_scan.critical_count}</b> critical</span>
                              <span><b>{repo.latest_scan.high_count}</b> high</span>
                              <span><b>{repo.latest_scan.medium_count}</b> medium</span>
                              <span><b>{repo.latest_scan.low_count}</b> low</span>
                            </div>
                            <div className="repo-actions">
                              <Link to={`/scans/${repo.latest_scan.id}`} className="action-link">
                                {repo.latest_scan.decision === "BLOCK"
                                  ? "Review blocked scan →"
                                  : "View scan details →"}
                              </Link>
                              {!workflowRun &&
                                repo.latest_scan.workflow_run_id &&
                                repo.name.includes("/") && (
                                  <a
                                    href={`https://github.com/${repo.name}/actions/runs/${repo.latest_scan.workflow_run_id}`}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                  >
                                    Workflow logs ↗
                                  </a>
                                )}
                            </div>
                          </>
                        ) : (
                          <p className="muted">
                            No scans yet. Run the security workflow to see the first policy result.
                          </p>
                        )}
                      </article>
                    );
                  })}
                </div>
              )}
            </>
          );
        }}
      </Loading>
      <h2>Findings per scan</h2>
      <Loading state={trends}>{(t) => <TrendChart points={t} />}</Loading>
    </>
  );
}
