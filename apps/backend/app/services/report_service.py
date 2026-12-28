from __future__ import annotations

import math
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import schemas
from ..models import Repository, TestCaseResult, TestRun

RETRY_TAGS = {"flakyfailure", "flakyerror", "rerunfailure", "rerunerror"}
FAILURE_TAGS = {"failure", "error"}


class TestReportError(ValueError):
    pass


@dataclass(frozen=True)
class ParsedTestCase:
    suite_name: str
    classname: str
    name: str
    test_identity: str
    status: str
    quarantined: bool
    duration_seconds: float
    retry_count: int
    failure_type: str | None
    failure_message: str | None
    failure_details: str | None


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _parse_duration(value: str | None) -> float:
    if value is None:
        return 0.0
    try:
        duration = float(value)
    except ValueError as exc:
        raise TestReportError(f"invalid test duration: {value!r}") from exc
    if not math.isfinite(duration) or duration < 0:
        raise TestReportError("test duration must be a finite non-negative number")
    return duration


def parse_junit_report(xml_report: str) -> list[ParsedTestCase]:
    if not xml_report.strip():
        raise TestReportError("JUnit XML report must not be empty")
    normalized_xml = xml_report.upper()
    if "<!DOCTYPE" in normalized_xml or "<!ENTITY" in normalized_xml:
        raise TestReportError("JUnit XML must not declare a document type or entities")
    try:
        root = ET.fromstring(xml_report)
    except ET.ParseError as exc:
        raise TestReportError(f"malformed JUnit XML: {exc}") from exc
    if _local_name(root.tag) not in {"testsuite", "testsuites"}:
        raise TestReportError("JUnit XML root must be <testsuite> or <testsuites>")

    suites = [
        element
        for element in root.iter()
        if _local_name(element.tag) == "testsuite"
        or (
            _local_name(element.tag) == "testsuites"
            and any(_local_name(child.tag) == "testcase" for child in element)
        )
    ]
    identity_counts: Counter[str] = Counter()
    parsed: list[ParsedTestCase] = []
    for suite in suites:
        suite_name = suite.attrib.get("name", "").strip() or "unnamed"
        for testcase in suite:
            if _local_name(testcase.tag) != "testcase":
                continue
            name = testcase.attrib.get("name", "").strip()
            if not name:
                raise TestReportError("each JUnit testcase must have a non-empty name")
            classname = testcase.attrib.get("classname", "").strip() or suite_name
            base_identity = f"{suite_name}::{classname}::{name}"
            identity_counts[base_identity] += 1
            occurrence = identity_counts[base_identity]
            test_identity = (
                base_identity if occurrence == 1 else f"{base_identity}#{occurrence}"
            )
            children = [(child, _local_name(child.tag)) for child in testcase]
            failure_nodes = [node for node, tag in children if tag in FAILURE_TAGS]
            retry_nodes = [node for node, tag in children if tag in RETRY_TAGS]
            is_skipped = any(tag == "skipped" for _, tag in children)
            is_quarantined = any(
                _local_name(property_node.tag) == "property"
                and property_node.attrib.get("name") == "cloudsentinel.quarantined"
                and property_node.attrib.get("value", "").lower() == "true"
                for properties_node, tag in children
                if tag == "properties"
                for property_node in properties_node
            )
            if failure_nodes:
                status = (
                    "error"
                    if any(_local_name(node.tag) == "error" for node in failure_nodes)
                    else "failure"
                )
            elif is_skipped:
                status = "skipped"
            else:
                status = "passed"

            detail_nodes = failure_nodes or retry_nodes
            failure_type = (
                detail_nodes[0].attrib.get("type") or _local_name(detail_nodes[0].tag)
                if detail_nodes
                else None
            )
            failure_message = (
                detail_nodes[0].attrib.get("message")
                if detail_nodes
                else None
            )
            detail_texts = [
                text
                for node in detail_nodes
                if (text := "".join(node.itertext()).strip())
            ]
            failure_details = "\n\n".join(detail_texts) or None
            parsed.append(
                ParsedTestCase(
                    suite_name=suite_name,
                    classname=classname,
                    name=name,
                    test_identity=test_identity,
                    status=status,
                    quarantined=is_quarantined,
                    duration_seconds=_parse_duration(testcase.attrib.get("time")),
                    retry_count=len(retry_nodes),
                    failure_type=failure_type,
                    failure_message=failure_message,
                    failure_details=failure_details,
                )
            )
    if not parsed:
        raise TestReportError("JUnit XML report contains no testcases")
    return parsed


def ingest_test_run(
    session: Session, repo: Repository, report: schemas.TestRunCreate
) -> TestRun:
    test_cases = parse_junit_report(report.junit_xml)
    statuses = {test_case.status for test_case in test_cases}
    if statuses & {"failure", "error"}:
        run_status = "failed"
    elif statuses == {"skipped"}:
        run_status = "skipped"
    else:
        run_status = "passed"

    run = session.scalar(
        select(TestRun).where(
            TestRun.repo_id == repo.id,
            TestRun.run_id == report.run_id,
            TestRun.run_attempt == report.run_attempt,
        )
    )
    if run is None:
        run = TestRun(
            repo_id=repo.id,
            run_id=report.run_id,
            run_attempt=report.run_attempt,
        )
        session.add(run)
    else:
        run.tests.clear()
        session.flush()

    run.report_format = "junit"
    run.commit_sha = report.commit_sha
    run.branch = report.branch
    run.started_at = report.started_at
    run.completed_at = report.completed_at
    run.status = run_status
    run.test_count = len(test_cases)
    run.tests = [
        TestCaseResult(
            suite_name=test_case.suite_name,
            classname=test_case.classname,
            name=test_case.name,
            test_identity=test_case.test_identity,
            status=test_case.status,
            quarantined=test_case.quarantined,
            duration_seconds=test_case.duration_seconds,
            retry_count=test_case.retry_count,
            failure_type=test_case.failure_type,
            failure_message=test_case.failure_message,
            failure_details=test_case.failure_details,
        )
        for test_case in test_cases
    ]
    session.commit()
    session.refresh(run)
    return run
