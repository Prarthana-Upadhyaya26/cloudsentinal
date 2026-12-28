from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import schemas
from ..models import Repository, WorkflowRun, utcnow

GATE_JOBS = ("scan", "evaluate", "app-tests", "deploy")


def workflow_conclusion(job_results: dict[str, str]) -> str:
    gate_results = [job_results[job] for job in GATE_JOBS if job in job_results]
    if "failure" in gate_results:
        return "failure"
    if "cancelled" in gate_results:
        return "cancelled"
    return "success"


def ingest_workflow_run(
    session: Session, repo: Repository, result: schemas.WorkflowRunCreate
) -> WorkflowRun:
    run = session.scalar(
        select(WorkflowRun).where(
            WorkflowRun.repo_id == repo.id,
            WorkflowRun.workflow_run_id == result.workflow_run_id,
            WorkflowRun.run_attempt == result.run_attempt,
        )
    )
    if run is None:
        run = WorkflowRun(
            repo_id=repo.id,
            workflow_run_id=result.workflow_run_id,
            run_attempt=result.run_attempt,
        )
        session.add(run)

    run.workflow_name = result.workflow_name
    run.event_name = result.event_name
    run.branch = result.branch
    run.commit_sha = result.commit_sha
    run.run_url = str(result.run_url)
    run.job_results = result.job_results
    run.conclusion = workflow_conclusion(result.job_results)
    run.started_at = result.started_at
    run.completed_at = utcnow()
    session.commit()
    return run
