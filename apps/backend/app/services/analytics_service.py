from __future__ import annotations

import re
from collections import Counter, defaultdict
from statistics import median
from typing import Literal

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session, selectinload

from .. import schemas
from ..models import Repository, TestCaseResult, TestRun, utcnow

HISTORY_WINDOW_RUNS = 20
MINIMUM_HISTORY_RUNS = 5
MINIMUM_FLAKY_TRANSITIONS = 2
MINIMUM_RETRY_RUNS = 2
SLOWDOWN_BASELINE_RUNS = 10
MINIMUM_SLOWDOWN_BASELINE_RUNS = 5
SLOWDOWN_THRESHOLD_PERCENT = 25.0
MAX_RETURNED_CANDIDATES = 50
MAX_RETURNED_INSUFFICIENT_TESTS = 20
MAX_RETURNED_FAILURE_GROUPS = 20
MAX_FAILURE_EVIDENCE_PER_GROUP = 10

ANSI_ESCAPE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
UUID = re.compile(
    r"\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b",
    re.IGNORECASE,
)
HEX_VALUE = re.compile(r"\b0x[0-9a-f]+\b", re.IGNORECASE)
NUMBER = re.compile(r"\b\d+(?:\.\d+)?\b")
WORDS = re.compile(r"[a-z]+|<(?:uuid|hex|number)>")
COMMON_TERMS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "by",
    "error",
    "expected",
    "failed",
    "failure",
    "for",
    "from",
    "in",
    "is",
    "it",
    "of",
    "on",
    "or",
    "should",
    "test",
    "the",
    "to",
    "was",
    "with",
}


def _latest_test_runs(session: Session, repo_id: int) -> list[TestRun]:
    latest_attempts = (
        select(
            TestRun.run_id.label("run_id"),
            func.max(TestRun.run_attempt).label("run_attempt"),
        )
        .where(TestRun.repo_id == repo_id)
        .group_by(TestRun.run_id)
        .subquery()
    )
    statement = (
        select(TestRun)
        .join(
            latest_attempts,
            and_(
                TestRun.run_id == latest_attempts.c.run_id,
                TestRun.run_attempt == latest_attempts.c.run_attempt,
            ),
        )
        .where(TestRun.repo_id == repo_id)
        .options(selectinload(TestRun.tests))
        .order_by(TestRun.completed_at.desc(), TestRun.id.desc())
        .limit(HISTORY_WINDOW_RUNS)
    )
    return list(session.scalars(statement))


def _window(runs: list[TestRun]) -> schemas.AnalyticsWindowOut:
    chronological = sorted(runs, key=lambda run: (run.completed_at, run.id))
    enough_history = len(runs) >= MINIMUM_HISTORY_RUNS
    return schemas.AnalyticsWindowOut(
        window_size=HISTORY_WINDOW_RUNS,
        minimum_runs=MINIMUM_HISTORY_RUNS,
        observed_runs=len(runs),
        status="ready" if enough_history else "insufficient_history",
        run_ids=[run.run_id for run in chronological],
        oldest_completed_at=chronological[0].completed_at if chronological else None,
        newest_completed_at=chronological[-1].completed_at if chronological else None,
    )


def _outcome_evidence(
    observations: list[tuple[TestRun, TestCaseResult]],
) -> list[schemas.TestOutcomeEvidenceOut]:
    return [
        schemas.TestOutcomeEvidenceOut(
            run_id=run.run_id,
            run_attempt=run.run_attempt,
            completed_at=run.completed_at,
            status=_outcome_status(test_case.status),
            retry_count=test_case.retry_count,
        )
        for run, test_case in observations
    ]


def _outcome_status(
    status: str,
) -> Literal["passed", "failure", "error", "skipped"]:
    if status == "passed":
        return "passed"
    if status == "failure":
        return "failure"
    if status == "error":
        return "error"
    if status == "skipped":
        return "skipped"
    raise ValueError(f"unsupported stored test status: {status}")


def _slowdown_status(
    status: str,
) -> Literal["passed", "failure", "error"] | None:
    if status == "skipped":
        return None
    if status == "passed":
        return "passed"
    if status == "failure":
        return "failure"
    if status == "error":
        return "error"
    raise ValueError(f"unsupported stored test status: {status}")


def _pass_fail_analytics(
    runs: list[TestRun], window: schemas.AnalyticsWindowOut
) -> schemas.PassFailAnalyticsOut:
    points = []
    total_passed = 0
    total_failed = 0
    total_skipped = 0
    for run in sorted(runs, key=lambda item: (item.completed_at, item.id)):
        passed = sum(test.status == "passed" for test in run.tests)
        failed = sum(test.status in {"failure", "error"} for test in run.tests)
        skipped = sum(test.status == "skipped" for test in run.tests)
        executed = passed + failed
        total_passed += passed
        total_failed += failed
        total_skipped += skipped
        points.append(
            schemas.TestRunTrendPointOut(
                run_id=run.run_id,
                run_attempt=run.run_attempt,
                completed_at=run.completed_at,
                passed_count=passed,
                failed_count=failed,
                skipped_count=skipped,
                total_count=len(run.tests),
                pass_rate_percent=(
                    round(passed / executed * 100, 2) if executed else None
                ),
            )
        )
    return schemas.PassFailAnalyticsOut(
        status=window.status,
        method=(
            "Count final testcase outcomes in each distinct run, using its highest "
            "attempt. Pass rate is passed / (passed + failed or errored); skipped "
            "tests are excluded."
        ),
        history_window=window,
        points=points,
        total_passed=total_passed,
        total_failed=total_failed,
        total_skipped=total_skipped,
    )


def _test_histories(
    runs: list[TestRun],
) -> dict[str, list[tuple[TestRun, TestCaseResult]]]:
    histories: dict[str, list[tuple[TestRun, TestCaseResult]]] = defaultdict(list)
    for run in sorted(runs, key=lambda item: (item.completed_at, item.id)):
        for test_case in run.tests:
            histories[test_case.test_identity].append((run, test_case))
    return histories


def _flaky_analytics(
    histories: dict[str, list[tuple[TestRun, TestCaseResult]]],
    window: schemas.AnalyticsWindowOut,
) -> schemas.FlakyAnalyticsOut:
    candidates: list[schemas.FlakyCandidateOut] = []
    insufficient_tests: list[schemas.InsufficientTestHistoryOut] = []
    assessed_test_count = 0
    for identity, observations in histories.items():
        first_case = observations[0][1]
        evidence = _outcome_evidence(observations)
        if len(observations) < MINIMUM_HISTORY_RUNS:
            insufficient_tests.append(
                schemas.InsufficientTestHistoryOut(
                    test_identity=identity,
                    suite_name=first_case.suite_name,
                    name=first_case.name,
                    observed_runs=len(observations),
                    minimum_runs=MINIMUM_HISTORY_RUNS,
                    evidence=evidence,
                )
            )
            continue

        assessed_test_count += 1
        outcomes = [
            "failed" if test.status in {"failure", "error"} else "passed"
            for _, test in observations
            if test.status != "skipped"
        ]
        transition_count = sum(
            previous != current
            for previous, current in zip(outcomes, outcomes[1:])
        )
        retry_run_count = sum(test.retry_count > 0 for _, test in observations)
        total_retry_count = sum(test.retry_count for _, test in observations)
        if (
            transition_count >= MINIMUM_FLAKY_TRANSITIONS
            or retry_run_count >= MINIMUM_RETRY_RUNS
        ):
            candidates.append(
                schemas.FlakyCandidateOut(
                    test_identity=identity,
                    suite_name=first_case.suite_name,
                    classname=first_case.classname,
                    name=first_case.name,
                    observed_runs=len(observations),
                    transition_count=transition_count,
                    retry_run_count=retry_run_count,
                    total_retry_count=total_retry_count,
                    evidence=evidence,
                )
            )
    candidates.sort(
        key=lambda item: (
            -item.transition_count,
            -item.retry_run_count,
            item.test_identity,
        )
    )
    insufficient_tests.sort(
        key=lambda item: (item.observed_runs, item.test_identity)
    )
    return schemas.FlakyAnalyticsOut(
        status=window.status,
        method=(
            "Evaluate each test identity over distinct runs, using only the highest "
            "attempt per run. Require 5 observations; flag at 2 or more passed/failed "
            "outcome transitions, or retries in 2 or more runs. Skips do not count "
            "as outcome transitions."
        ),
        history_window=window,
        candidate_count=len(candidates),
        candidates=candidates[:MAX_RETURNED_CANDIDATES],
        omitted_candidate_count=max(0, len(candidates) - MAX_RETURNED_CANDIDATES),
        assessed_test_count=assessed_test_count,
        insufficient_test_count=len(insufficient_tests),
        insufficient_tests=insufficient_tests[:MAX_RETURNED_INSUFFICIENT_TESTS],
    )


def _slowdown_analytics(
    histories: dict[str, list[tuple[TestRun, TestCaseResult]]],
    window: schemas.AnalyticsWindowOut,
) -> schemas.SlowdownAnalyticsOut:
    candidates: list[schemas.SlowdownCandidateOut] = []
    insufficient_tests: list[schemas.InsufficientSlowdownHistoryOut] = []
    assessed_test_count = 0
    for identity, observations in histories.items():
        latest_run, latest_case = observations[-1]
        latest_status = _slowdown_status(latest_case.status)
        if latest_status is None:
            continue
        first_case = observations[0][1]
        previous_passes = [
            (run, test)
            for run, test in observations[:-1]
            if test.status == "passed"
        ]
        if len(previous_passes) < MINIMUM_SLOWDOWN_BASELINE_RUNS:
            insufficient_tests.append(
                schemas.InsufficientSlowdownHistoryOut(
                    test_identity=identity,
                    suite_name=first_case.suite_name,
                    name=first_case.name,
                    successful_baseline_runs=len(previous_passes),
                    minimum_baseline_runs=MINIMUM_SLOWDOWN_BASELINE_RUNS,
                    reason="Not enough earlier passing observations to establish the baseline.",
                )
            )
            continue

        baseline = previous_passes[-SLOWDOWN_BASELINE_RUNS:]
        baseline_median = float(median(test.duration_seconds for _, test in baseline))
        if baseline_median <= 0:
            insufficient_tests.append(
                schemas.InsufficientSlowdownHistoryOut(
                    test_identity=identity,
                    suite_name=first_case.suite_name,
                    name=first_case.name,
                    successful_baseline_runs=len(baseline),
                    minimum_baseline_runs=MINIMUM_SLOWDOWN_BASELINE_RUNS,
                    reason="The historical median duration is zero, so a percentage comparison is undefined.",
                )
            )
            continue

        assessed_test_count += 1
        slowdown_percent = (
            (latest_case.duration_seconds - baseline_median) / baseline_median * 100
        )
        if slowdown_percent >= SLOWDOWN_THRESHOLD_PERCENT:
            candidates.append(
                schemas.SlowdownCandidateOut(
                    test_identity=identity,
                    suite_name=latest_case.suite_name,
                    classname=latest_case.classname,
                    name=latest_case.name,
                    latest_run_id=latest_run.run_id,
                    latest_run_attempt=latest_run.run_attempt,
                    latest_completed_at=latest_run.completed_at,
                    latest_status=latest_status,
                    latest_duration_seconds=latest_case.duration_seconds,
                    baseline_median_seconds=round(baseline_median, 6),
                    slowdown_percent=round(slowdown_percent, 2),
                    baseline_samples=[
                        schemas.SlowdownBaselineSampleOut(
                            run_id=run.run_id,
                            run_attempt=run.run_attempt,
                            completed_at=run.completed_at,
                            duration_seconds=test.duration_seconds,
                        )
                        for run, test in baseline
                    ],
                )
            )
    candidates.sort(
        key=lambda item: (-item.slowdown_percent, item.test_identity)
    )
    insufficient_tests.sort(
        key=lambda item: (item.successful_baseline_runs, item.test_identity)
    )
    return schemas.SlowdownAnalyticsOut(
        status=window.status,
        method=(
            "Compare the latest non-skipped duration for each test with the median "
            "of up to 10 earlier passing observations from distinct runs. Require at "
            "least 5 baseline observations; flag increases of 25% or more."
        ),
        history_window=window,
        candidate_count=len(candidates),
        candidates=candidates[:MAX_RETURNED_CANDIDATES],
        omitted_candidate_count=max(0, len(candidates) - MAX_RETURNED_CANDIDATES),
        assessed_test_count=assessed_test_count,
        insufficient_test_count=len(insufficient_tests),
        insufficient_tests=insufficient_tests[:MAX_RETURNED_INSUFFICIENT_TESTS],
    )


def _failure_message(test_case: TestCaseResult) -> str:
    message = test_case.failure_message
    if not message and test_case.failure_details:
        message = next(
            (line.strip() for line in test_case.failure_details.splitlines() if line.strip()),
            None,
        )
    return message or test_case.failure_type or "unknown failure"


def _normalize_failure_message(message: str) -> str:
    normalized = ANSI_ESCAPE.sub(" ", message)
    normalized = UUID.sub(" <uuid> ", normalized)
    normalized = HEX_VALUE.sub(" <hex> ", normalized)
    normalized = NUMBER.sub(" <number> ", normalized)
    return " ".join(WORDS.findall(normalized.lower())) or "unknown failure"


def _failure_groups_analytics(
    runs: list[TestRun], window: schemas.AnalyticsWindowOut
) -> schemas.FailureGroupsAnalyticsOut:
    groups: dict[str, list[schemas.FailureEvidenceOut]] = defaultdict(list)
    total_failures = 0
    for run in runs:
        for test_case in run.tests:
            if test_case.status not in {"failure", "error"}:
                continue
            total_failures += 1
            if window.status != "ready":
                continue
            message = _failure_message(test_case)
            normalized_message = _normalize_failure_message(message)
            groups[normalized_message].append(
                schemas.FailureEvidenceOut(
                    run_id=run.run_id,
                    run_attempt=run.run_attempt,
                    completed_at=run.completed_at,
                    test_identity=test_case.test_identity,
                    suite_name=test_case.suite_name,
                    failure_type=test_case.failure_type,
                    message=message,
                )
            )

    repeated = [
        (normalized_message, evidence)
        for normalized_message, evidence in groups.items()
        if len(evidence) >= 2
    ]
    repeated.sort(key=lambda item: (-len(item[1]), item[0]))
    returned_groups = [
        _failure_group_out(normalized_message, evidence)
        for normalized_message, evidence in repeated[:MAX_RETURNED_FAILURE_GROUPS]
    ]
    grouped_failure_count = sum(len(evidence) for _, evidence in repeated)
    return schemas.FailureGroupsAnalyticsOut(
        status=window.status,
        method=(
            "Use the failure message (or first non-empty detail line), lowercase it, "
            "replace UUIDs, hexadecimal values, and numbers with placeholders, then "
            "collapse to alphabetic terms. Groups require at least 2 matching "
            "normalized messages; common terms are shown as evidence."
        ),
        history_window=window,
        group_count=len(repeated),
        groups=returned_groups,
        omitted_group_count=max(0, len(repeated) - MAX_RETURNED_FAILURE_GROUPS),
        ungrouped_failure_count=total_failures - grouped_failure_count,
    )


def _failure_group_out(
    normalized_message: str, evidence: list[schemas.FailureEvidenceOut]
) -> schemas.FailureGroupOut:
    common_terms = [
        term
        for term, _ in Counter(WORDS.findall(normalized_message)).most_common()
        if term not in COMMON_TERMS and not term.startswith("<")
    ][:5]
    return schemas.FailureGroupOut(
        normalized_message=normalized_message,
        common_terms=common_terms,
        failure_count=len(evidence),
        evidence=sorted(
            evidence, key=lambda item: item.completed_at, reverse=True
        )[:MAX_FAILURE_EVIDENCE_PER_GROUP],
    )


class TestHistoryNotFoundError(LookupError):
    pass


def build_test_history(
    session: Session, repo: Repository, test_identity: str
) -> schemas.TestHistoryOut:
    runs = _latest_test_runs(session, repo.id)
    window = _window(runs)
    histories = _test_histories(sorted(runs, key=lambda run: (run.completed_at, run.id)))
    observations = histories.get(test_identity)
    if not observations:
        raise TestHistoryNotFoundError(
            f"test identity {test_identity!r} was not found in the recent history"
        )

    first_case = observations[0][1]
    flaky_evidence = _outcome_evidence(observations)
    outcome_states = [
        "failed" if test.status in {"failure", "error"} else "passed"
        for _, test in observations
        if test.status != "skipped"
    ]
    transition_count = sum(
        previous != current
        for previous, current in zip(outcome_states, outcome_states[1:])
    )
    retry_run_count = sum(test.retry_count > 0 for _, test in observations)
    total_retry_count = sum(test.retry_count for _, test in observations)
    enough_test_history = len(observations) >= MINIMUM_HISTORY_RUNS
    flaky_ready = window.status == "ready" and enough_test_history
    flaky_flagged = (
        transition_count >= MINIMUM_FLAKY_TRANSITIONS
        or retry_run_count >= MINIMUM_RETRY_RUNS
    ) if flaky_ready else None
    if not flaky_ready:
        flaky_explanation = (
            f"Insufficient history: {len(observations)} observations for this test; "
            f"at least {MINIMUM_HISTORY_RUNS} across distinct runs are required."
        )
    elif flaky_flagged:
        flaky_explanation = (
            f"Flagged from {transition_count} pass/fail transitions and retries in "
            f"{retry_run_count} runs (threshold: at least {MINIMUM_FLAKY_TRANSITIONS} "
            f"transitions or retries in {MINIMUM_RETRY_RUNS} runs)."
        )
    else:
        flaky_explanation = (
            f"Not flagged: {transition_count} pass/fail transitions and retries in "
            f"{retry_run_count} runs; thresholds are at least "
            f"{MINIMUM_FLAKY_TRANSITIONS} transitions or retries in "
            f"{MINIMUM_RETRY_RUNS} runs."
        )

    latest_case = observations[-1][1]
    latest_status = _slowdown_status(latest_case.status)
    previous_passes = [
        (run, test)
        for run, test in observations[:-1]
        if test.status == "passed"
    ]
    baseline_samples: list[schemas.SlowdownBaselineSampleOut] = []
    baseline_median: float | None = None
    slowdown_percent: float | None = None
    if latest_status is None:
        slowdown_status = "not_applicable"
        slowdown_flagged = None
        slowdown_explanation = "The latest observation was skipped and has no duration to compare."
    elif window.status != "ready" or len(previous_passes) < MINIMUM_SLOWDOWN_BASELINE_RUNS:
        slowdown_status = "insufficient_history"
        slowdown_flagged = None
        slowdown_explanation = (
            f"Insufficient baseline: {len(previous_passes)} earlier passing observations; "
            f"at least {MINIMUM_SLOWDOWN_BASELINE_RUNS} are required."
        )
    else:
        baseline = previous_passes[-SLOWDOWN_BASELINE_RUNS:]
        baseline_median = float(median(test.duration_seconds for _, test in baseline))
        baseline_samples = [
            schemas.SlowdownBaselineSampleOut(
                run_id=run.run_id,
                run_attempt=run.run_attempt,
                completed_at=run.completed_at,
                duration_seconds=test.duration_seconds,
            )
            for run, test in baseline
        ]
        if baseline_median <= 0:
            slowdown_status = "insufficient_history"
            slowdown_flagged = None
            slowdown_explanation = (
                "The historical median duration is zero, so a percentage comparison is undefined."
            )
        else:
            slowdown_status = "ready"
            slowdown_percent = (
                (latest_case.duration_seconds - baseline_median) / baseline_median * 100
            )
            slowdown_flagged = slowdown_percent >= SLOWDOWN_THRESHOLD_PERCENT
            slowdown_explanation = (
                f"{'Flagged' if slowdown_flagged else 'Not flagged'}: latest duration "
                f"{latest_case.duration_seconds:.3f}s versus a {baseline_median:.3f}s "
                f"median across {len(baseline)} earlier passing runs "
                f"({slowdown_percent:.1f}% change; threshold: "
                f"{SLOWDOWN_THRESHOLD_PERCENT:.0f}% slower)."
            )

    target_failure_messages = {
        _normalize_failure_message(_failure_message(test))
        for _, test in observations
        if test.status in {"failure", "error"}
    }
    failure_groups: dict[str, list[schemas.FailureEvidenceOut]] = defaultdict(list)
    if window.status == "ready" and target_failure_messages:
        for run in runs:
            for test_case in run.tests:
                if test_case.status not in {"failure", "error"}:
                    continue
                message = _failure_message(test_case)
                normalized = _normalize_failure_message(message)
                if normalized not in target_failure_messages:
                    continue
                failure_groups[normalized].append(
                    schemas.FailureEvidenceOut(
                        run_id=run.run_id,
                        run_attempt=run.run_attempt,
                        completed_at=run.completed_at,
                        test_identity=test_case.test_identity,
                        suite_name=test_case.suite_name,
                        failure_type=test_case.failure_type,
                        message=message,
                    )
                )
    repeated_groups = [
        _failure_group_out(normalized, evidence)
        for normalized, evidence in failure_groups.items()
        if len(evidence) >= 2
    ]
    repeated_groups.sort(key=lambda group: (-group.failure_count, group.normalized_message))
    if window.status != "ready":
        failure_status = "insufficient_history"
        failure_flagged = None
        failure_explanation = (
            f"Insufficient history: at least {MINIMUM_HISTORY_RUNS} distinct runs are "
            "required before repeated failure groups are classified."
        )
    elif not target_failure_messages:
        failure_status = "ready"
        failure_flagged = False
        failure_explanation = "No failure or error outcomes for this test were observed in the history window."
    elif repeated_groups:
        failure_status = "ready"
        failure_flagged = True
        failure_explanation = (
            f"{len(repeated_groups)} normalized failure group(s) recur at least twice "
            "in this repository's history window."
        )
    else:
        failure_status = "ready"
        failure_flagged = False
        failure_explanation = (
            "The observed failures did not share a normalized error message with another "
            "failure in this repository's history window."
        )

    return schemas.TestHistoryOut(
        repo_id=repo.id,
        repository_name=repo.name,
        test_identity=test_identity,
        suite_name=first_case.suite_name,
        classname=first_case.classname,
        name=first_case.name,
        history_window=window,
        observations=[
            schemas.TestHistoryObservationOut(
                run_id=run.run_id,
                run_attempt=run.run_attempt,
                commit_sha=run.commit_sha,
                branch=run.branch,
                completed_at=run.completed_at,
                status=_outcome_status(test.status),
                quarantined=test.quarantined,
                duration_seconds=test.duration_seconds,
                retry_count=test.retry_count,
                failure_type=test.failure_type,
                failure_message=test.failure_message,
                failure_details=test.failure_details,
            )
            for run, test in observations
        ],
        flaky=schemas.TestHistoryFlakyOut(
            status="ready" if flaky_ready else "insufficient_history",
            flagged=flaky_flagged,
            explanation=flaky_explanation,
            observed_runs=len(observations),
            transition_count=transition_count,
            retry_run_count=retry_run_count,
            total_retry_count=total_retry_count,
            evidence=flaky_evidence,
        ),
        slowdown=schemas.TestHistorySlowdownOut(
            status=slowdown_status,
            flagged=slowdown_flagged,
            explanation=slowdown_explanation,
            latest_duration_seconds=(
                latest_case.duration_seconds if latest_status is not None else None
            ),
            baseline_median_seconds=(
                round(baseline_median, 6) if baseline_median is not None else None
            ),
            slowdown_percent=(
                round(slowdown_percent, 2) if slowdown_percent is not None else None
            ),
            baseline_samples=baseline_samples,
        ),
        failure_groups=schemas.TestHistoryFailureGroupsOut(
            status=failure_status,
            flagged=failure_flagged,
            explanation=failure_explanation,
            groups=repeated_groups,
        ),
    )


def build_test_analytics(
    session: Session, repo: Repository
) -> schemas.TestAnalyticsOut:
    runs = _latest_test_runs(session, repo.id)
    chronological_runs = sorted(runs, key=lambda run: (run.completed_at, run.id))
    history_window = _window(runs)
    histories = _test_histories(chronological_runs)
    return schemas.TestAnalyticsOut(
        repo_id=repo.id,
        repository_name=repo.name,
        generated_at=utcnow(),
        pass_fail=_pass_fail_analytics(chronological_runs, history_window),
        flaky=_flaky_analytics(histories, history_window),
        slowdowns=_slowdown_analytics(histories, history_window),
        failure_groups=_failure_groups_analytics(chronological_runs, history_window),
    )
