from datetime import date

import pytest

from sentinel_core.models import Category, Finding, Severity, make_fingerprint
from sentinel_core.normalize import normalize
from sentinel_core.parsers import parse_reports
from sentinel_core.policy import Policy, evaluate, load_policy
from sentinel_core.policy.schema import Rule


def mk(sev, cat, rule="R1", fixed=None, pkg=None):
    return Finding(
        fingerprint=make_fingerprint(sev, cat, rule),
        tool="t",
        category=cat,
        severity=sev,
        rule_id=rule,
        title=rule,
        fixed_version=fixed,
        package=pkg,
    )


POLICY = Policy(
    block_on=[
        Rule(severity=Severity.CRITICAL),
        Rule(category=Category.SECRET),
        Rule(category=Category.DEPENDENCY, severity=Severity.HIGH, fix_available=True),
        Rule(category=Category.IAC, severity=Severity.HIGH),
    ],
    warn_on=[Rule(severity=Severity.HIGH), Rule(severity=Severity.MEDIUM)],
)


@pytest.mark.parametrize(
    "finding,expected",
    [
        (mk(Severity.CRITICAL, Category.CONTAINER), "BLOCK"),
        (mk(Severity.LOW, Category.SECRET), "BLOCK"),
        (mk(Severity.HIGH, Category.DEPENDENCY, fixed="1.2.3"), "BLOCK"),
        (mk(Severity.HIGH, Category.DEPENDENCY, fixed=None), "PASS"),  # no fix -> warn only
        (mk(Severity.HIGH, Category.IAC), "BLOCK"),
        (mk(Severity.HIGH, Category.SAST), "PASS"),
        (mk(Severity.MEDIUM, Category.CONTAINER), "PASS"),
    ],
)
def test_block_rules(finding, expected):
    assert evaluate([finding], POLICY).status == expected


def test_empty_is_pass():
    d = evaluate([], POLICY)
    assert d.status == "PASS"
    assert d.counts["critical"] == 0


def test_ignore_suppresses_finding():
    f = mk(Severity.CRITICAL, Category.DEPENDENCY, rule="CVE-1")
    p = POLICY.model_copy(update={"ignore": [Rule(rule_id="CVE-1", reason="accepted")]})
    assert evaluate([f], p).status == "PASS"


def test_expired_ignore_no_longer_suppresses():
    f = mk(Severity.CRITICAL, Category.DEPENDENCY, rule="CVE-1")
    p = POLICY.model_copy(
        update={"ignore": [Rule(rule_id="CVE-1", reason="old", expires=date(2026, 1, 1))]}
    )
    assert evaluate([f], p, today=date(2026, 6, 1)).status == "BLOCK"
    assert evaluate([f], p, today=date(2025, 12, 1)).status == "PASS"


def test_vulnerable_fixtures_block_with_every_category(fixtures_dir, default_policy_path):
    findings = normalize(parse_reports(fixtures_dir))
    cats = {f.category for f in findings}
    assert cats == set(Category)  # all five experiment categories are present
    decision = evaluate(findings, load_policy(default_policy_path))
    assert decision.status == "BLOCK"
    assert decision.blocking_fingerprints


def test_clean_fixture_passes(fixtures_dir, default_policy_path, tmp_path):
    (tmp_path / "trivy-fs.json").write_text((fixtures_dir / "trivy-fs-clean.json").read_text())
    findings = normalize(parse_reports(tmp_path))
    assert evaluate(findings, load_policy(default_policy_path)).status == "PASS"


def test_normalize_dedupes_and_adds_remediation():
    a = mk(Severity.LOW, Category.DEPENDENCY, rule="X", fixed="2.0", pkg="p")
    b = a.model_copy(update={"severity": Severity.HIGH})
    out = normalize([a, b])
    assert len(out) == 1
    assert out[0].severity is Severity.HIGH
    assert "Upgrade p" in out[0].remediation
