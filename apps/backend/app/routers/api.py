from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sentinel_core.models import ScanResult
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .. import schemas
from ..deps import get_db, require_admin, require_repo
from ..models import (
    ApiKey,
    Deployment,
    FindingRow,
    Repository,
    Scan,
    TestRun,
    WorkflowRun,
)
from ..security import generate_api_key, hash_key
from ..services.diff_service import compare_scans
from ..services.ingest_service import ingest_scan
from ..services.test_analytics_service import (
    TestHistoryNotFoundError,
    build_test_analytics,
    build_test_history,
)
from ..services.test_report_service import TestReportError, ingest_test_run
from ..services.workflow_service import ingest_workflow_run

router = APIRouter(prefix="/api/v1")

SEVERITY_RANK = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}


def _scan_or_404(session: Session, scan_id: int) -> Scan:
    scan = session.get(Scan, scan_id)
    if scan is None:
        raise HTTPException(404, "scan not found")
    return scan


# --- admin: repositories + keys ------------------------------------------------
@router.post(
    "/repositories",
    response_model=schemas.RepositoryCreated,
    status_code=201,
    dependencies=[Depends(require_admin)],
)
def create_repository(body: schemas.RepositoryCreate, session: Session = Depends(get_db)):
    if session.scalar(select(Repository).where(Repository.name == body.name)):
        raise HTTPException(409, "repository already exists")
    repo = Repository(name=body.name)
    key = generate_api_key()
    repo.api_keys.append(ApiKey(key_hash=hash_key(key)))
    session.add(repo)
    session.commit()
    return schemas.RepositoryCreated(id=repo.id, name=repo.name, api_key=key)


# --- ingest (CI, API key) -------------------------------------------------------
@router.post("/scans", status_code=201)
def upload_scan(
    result: ScanResult,
    repo: Repository = Depends(require_repo),
    session: Session = Depends(get_db),
):
    try:
        scan = ingest_scan(session, repo, result)
    except ValueError as e:
        raise HTTPException(422, str(e))
    return {"scan_id": scan.id, "decision": scan.decision}


@router.post("/workflow-runs", response_model=schemas.WorkflowRunOut)
def upload_workflow_run(
    body: schemas.WorkflowRunCreate,
    repo: Repository = Depends(require_repo),
    session: Session = Depends(get_db),
):
    return ingest_workflow_run(session, repo, body)


@router.post("/test-runs", response_model=schemas.TestRunOut)
def upload_test_run(
    body: schemas.TestRunCreate,
    repo: Repository = Depends(require_repo),
    session: Session = Depends(get_db),
):
    try:
        return ingest_test_run(session, repo, body)
    except TestReportError as e:
        raise HTTPException(422, str(e)) from e


@router.post("/deployments", response_model=schemas.DeploymentOut, status_code=201)
def report_deployment(
    body: schemas.DeploymentCreate,
    repo: Repository = Depends(require_repo),
    session: Session = Depends(get_db),
):
    scan = _scan_or_404(session, body.scan_id)
    if scan.repo_id != repo.id:
        raise HTTPException(403, "scan belongs to another repository")
    dep = Deployment(
        scan_id=scan.id, environment=body.environment, status=body.status, url=body.url
    )
    session.add(dep)
    session.commit()
    return dep


# --- read API (dashboard) ------------------------------------------------------
@router.get("/repositories", response_model=list[schemas.RepositoryOut])
def list_repositories(session: Session = Depends(get_db)):
    out = []
    for repo in session.scalars(select(Repository).order_by(Repository.name)):
        latest = session.scalar(
            select(Scan).where(Scan.repo_id == repo.id).order_by(Scan.started_at.desc(), Scan.id.desc())
        )
        latest_workflow_run = session.scalar(
            select(WorkflowRun)
            .where(WorkflowRun.repo_id == repo.id)
            .order_by(WorkflowRun.started_at.desc(), WorkflowRun.run_attempt.desc(), WorkflowRun.id.desc())
        )
        out.append(
            schemas.RepositoryOut(
                id=repo.id,
                name=repo.name,
                created_at=repo.created_at,
                latest_scan=schemas.ScanOut.model_validate(latest) if latest else None,
                latest_workflow_run=(
                    schemas.WorkflowRunOut.model_validate(latest_workflow_run)
                    if latest_workflow_run
                    else None
                ),
            )
        )
    return out


@router.get(
    "/repositories/{repo_id}/workflow-runs",
    response_model=list[schemas.WorkflowRunOut],
)
def repo_workflow_runs(
    repo_id: int, limit: int = Query(50, le=200), session: Session = Depends(get_db)
):
    if session.get(Repository, repo_id) is None:
        raise HTTPException(404, "repository not found")
    return session.scalars(
        select(WorkflowRun)
        .where(WorkflowRun.repo_id == repo_id)
        .order_by(
            WorkflowRun.started_at.desc(),
            WorkflowRun.run_attempt.desc(),
            WorkflowRun.id.desc(),
        )
        .limit(limit)
    ).all()


@router.get(
    "/repositories/{repo_id}/test-runs",
    response_model=list[schemas.TestRunSummaryOut],
)
def repo_test_runs(
    repo_id: int, limit: int = Query(50, le=200), session: Session = Depends(get_db)
):
    if session.get(Repository, repo_id) is None:
        raise HTTPException(404, "repository not found")
    return session.scalars(
        select(TestRun)
        .where(TestRun.repo_id == repo_id)
        .order_by(TestRun.completed_at.desc(), TestRun.id.desc())
        .limit(limit)
    ).all()


@router.get(
    "/repositories/{repo_id}/test-analytics",
    response_model=schemas.TestAnalyticsOut,
)
def repo_test_analytics(repo_id: int, session: Session = Depends(get_db)):
    repo = session.get(Repository, repo_id)
    if repo is None:
        raise HTTPException(404, "repository not found")
    return build_test_analytics(session, repo)


@router.get(
    "/repositories/{repo_id}/test-history",
    response_model=schemas.TestHistoryOut,
)
def repo_test_history(
    repo_id: int,
    test_identity: str = Query(min_length=1),
    session: Session = Depends(get_db),
):
    repo = session.get(Repository, repo_id)
    if repo is None:
        raise HTTPException(404, "repository not found")
    try:
        return build_test_history(session, repo, test_identity)
    except TestHistoryNotFoundError as e:
        raise HTTPException(404, str(e)) from e


@router.get("/test-runs/{test_run_id}", response_model=schemas.TestRunOut)
def get_test_run(test_run_id: int, session: Session = Depends(get_db)):
    test_run = session.scalar(
        select(TestRun)
        .options(selectinload(TestRun.tests))
        .where(TestRun.id == test_run_id)
    )
    if test_run is None:
        raise HTTPException(404, "test run not found")
    return test_run


@router.get("/repositories/{repo_id}/scans", response_model=list[schemas.ScanOut])
def repo_scans(repo_id: int, limit: int = Query(50, le=200), session: Session = Depends(get_db)):
    if session.get(Repository, repo_id) is None:
        raise HTTPException(404, "repository not found")
    return session.scalars(
        select(Scan)
        .where(Scan.repo_id == repo_id)
        .order_by(Scan.started_at.desc(), Scan.id.desc())
        .limit(limit)
    ).all()


@router.get("/scans/{scan_id}", response_model=schemas.ScanOut)
def get_scan(scan_id: int, session: Session = Depends(get_db)):
    return _scan_or_404(session, scan_id)


@router.get("/scans/{scan_id}/findings", response_model=list[schemas.FindingOut])
def scan_findings(
    scan_id: int,
    severity: str | None = None,
    category: str | None = None,
    blocking: bool | None = None,
    session: Session = Depends(get_db),
):
    _scan_or_404(session, scan_id)
    q = select(FindingRow).where(FindingRow.scan_id == scan_id)
    if severity:
        q = q.where(FindingRow.severity == severity)
    if category:
        q = q.where(FindingRow.category == category)
    if blocking is not None:
        q = q.where(FindingRow.is_blocking == blocking)
    rows = session.scalars(q).all()
    return sorted(rows, key=lambda f: (SEVERITY_RANK.get(f.severity, 9), f.category, f.rule_id))


@router.get("/scans/{base_id}/compare/{head_id}", response_model=schemas.CompareOut)
def compare(base_id: int, head_id: int, session: Session = Depends(get_db)):
    base, head = _scan_or_404(session, base_id), _scan_or_404(session, head_id)
    new, fixed, unchanged = compare_scans(base, head)
    return schemas.CompareOut(
        base_scan_id=base.id,
        head_scan_id=head.id,
        new=new,
        fixed=fixed,
        unchanged_count=unchanged,
    )


@router.get("/stats/trends", response_model=list[schemas.TrendPoint])
def trends(repo_id: int | None = None, limit: int = Query(30, le=200), session: Session = Depends(get_db)):
    q = select(Scan).order_by(Scan.started_at.desc(), Scan.id.desc()).limit(limit)
    if repo_id is not None:
        q = q.where(Scan.repo_id == repo_id)
    scans = list(session.scalars(q))[::-1]  # oldest first for charts
    return [
        schemas.TrendPoint(
            scan_id=s.id,
            started_at=s.started_at,
            decision=s.decision,
            critical=s.critical_count,
            high=s.high_count,
            medium=s.medium_count,
            low=s.low_count,
        )
        for s in scans
    ]


@router.get("/scans/{scan_id}/deployments", response_model=list[schemas.DeploymentOut])
def scan_deployments(scan_id: int, session: Session = Depends(get_db)):
    return _scan_or_404(session, scan_id).deployments
