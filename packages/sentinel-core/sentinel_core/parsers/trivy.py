"""Parser for Trivy JSON (schema version 2).

One parser covers `trivy fs`, `trivy image` and `trivy config`. Each Result may
contain Vulnerabilities, Secrets and/or Misconfigurations. The category for
vulnerabilities depends on whether the report came from an image scan
(ArtifactType == "container_image") or a filesystem scan.
"""

from __future__ import annotations

from ..models import Category, Finding, make_fingerprint, severity_from_str


class TrivyParser:
    name = "trivy"

    def parse(self, data: dict) -> list[Finding]:
        artifact_type = (data.get("ArtifactType") or "").lower()
        is_image = artifact_type == "container_image"
        findings: list[Finding] = []

        for result in data.get("Results") or []:
            target = result.get("Target")
            result_class = (result.get("Class") or "").lower()

            for v in result.get("Vulnerabilities") or []:
                # Image: OS packages and language packages are all "container".
                category = Category.CONTAINER if is_image else Category.DEPENDENCY
                pkg = v.get("PkgName")
                installed = v.get("InstalledVersion")
                vuln_id = v.get("VulnerabilityID", "unknown")
                refs = v.get("References") or []
                findings.append(
                    Finding(
                        fingerprint=make_fingerprint(
                            "trivy", category.value, vuln_id, target, pkg, installed
                        ),
                        tool="trivy",
                        category=category,
                        severity=severity_from_str(v.get("Severity")),
                        rule_id=vuln_id,
                        title=v.get("Title") or f"{vuln_id} in {pkg}",
                        description=v.get("Description"),
                        file_path=target,
                        package=pkg,
                        installed_version=installed,
                        fixed_version=v.get("FixedVersion") or None,
                        references=refs[:5],
                    )
                )

            for s in result.get("Secrets") or []:
                rule_id = s.get("RuleID", "secret")
                line = s.get("StartLine")
                findings.append(
                    Finding(
                        fingerprint=make_fingerprint("trivy", "secret", rule_id, target, line),
                        tool="trivy",
                        category=Category.SECRET,
                        severity=severity_from_str(s.get("Severity")),
                        rule_id=rule_id,
                        title=s.get("Title") or rule_id,
                        description=s.get("Match"),  # Trivy redacts the secret value
                        file_path=target,
                        start_line=line,
                    )
                )

            for m in result.get("Misconfigurations") or []:
                rule_id = m.get("ID", "misconfig")
                cause = m.get("CauseMetadata") or {}
                line = cause.get("StartLine")
                refs = m.get("References") or []
                findings.append(
                    Finding(
                        fingerprint=make_fingerprint("trivy", "iac", rule_id, target, line),
                        tool="trivy",
                        category=Category.IAC,
                        severity=severity_from_str(m.get("Severity")),
                        rule_id=rule_id,
                        title=m.get("Title") or rule_id,
                        description=m.get("Description"),
                        file_path=target,
                        start_line=line,
                        remediation=m.get("Resolution"),
                        references=refs[:5],
                    )
                )

            _ = result_class  # reserved for future use

        return findings
