import json

import pytest

from sentinel_core.models import Category, Severity
from sentinel_core.parsers import parse_report, parse_reports


def test_semgrep_parser(fixtures_dir):
    findings = parse_report(fixtures_dir / "semgrep-vulnerable.json")
    assert len(findings) == 1
    f = findings[0]
    assert f.category is Category.SAST
    assert f.severity is Severity.HIGH  # semgrep ERROR -> high
    assert f.file_path == "targets/vulnerable-app/src/server.js"
    assert f.start_line == 18


def test_trivy_fs_dependencies_and_secrets(fixtures_dir):
    findings = parse_report(fixtures_dir / "trivy-fs-vulnerable.json")
    cats = {f.category for f in findings}
    assert cats == {Category.DEPENDENCY, Category.SECRET}
    dep = next(f for f in findings if f.rule_id == "CVE-2021-23337")
    assert dep.package == "lodash"
    assert dep.fixed_version == "4.17.21"
    assert dep.fix_available


def test_trivy_image_is_container_category(fixtures_dir):
    findings = parse_report(fixtures_dir / "trivy-image-vulnerable.json")
    assert {f.category for f in findings} == {Category.CONTAINER}
    nofix = next(f for f in findings if f.rule_id == "CVE-2023-0002")
    assert not nofix.fix_available


def test_trivy_config_is_iac(fixtures_dir):
    findings = parse_report(fixtures_dir / "trivy-config-vulnerable.json")
    assert {f.category for f in findings} == {Category.IAC}
    priv = next(f for f in findings if f.rule_id == "KSV-0017")
    assert priv.remediation and "privileged" in priv.remediation


def test_clean_report_has_no_findings(fixtures_dir):
    assert parse_report(fixtures_dir / "trivy-fs-clean.json") == []


def test_fingerprint_is_stable(fixtures_dir):
    a = parse_report(fixtures_dir / "trivy-fs-vulnerable.json")
    b = parse_report(fixtures_dir / "trivy-fs-vulnerable.json")
    assert [f.fingerprint for f in a] == [f.fingerprint for f in b]
    assert len({f.fingerprint for f in a}) == len(a)


def test_raw_json_roundtrip(fixtures_dir):
    # sanity: fixtures are valid JSON
    for p in fixtures_dir.glob("*.json"):
        json.loads(p.read_text())


def test_parse_reports_rejects_empty_directory(tmp_path):
    with pytest.raises(ValueError, match="No recognized scanner JSON reports"):
        parse_reports(tmp_path)


def test_parse_reports_rejects_invalid_json(tmp_path):
    (tmp_path / "trivy-fs.json").write_text("{")
    with pytest.raises(json.JSONDecodeError):
        parse_reports(tmp_path)
