from __future__ import annotations

from .models import Category, Finding

_SAST_ADVICE = {
    "sql-injection": "Use parameterized queries / prepared statements instead of building SQL with string concatenation or template literals.",
    "command-injection": "Avoid passing user input to a shell. Use execFile with an argument array and validate input.",
    "eval": "Remove eval/Function. Parse data with JSON.parse or use a safe alternative.",
}


def advice_for(f: Finding) -> str | None:
    if f.remediation:
        return f.remediation

    if f.category in (Category.DEPENDENCY, Category.CONTAINER):
        if f.fixed_version and f.package:
            return f"Upgrade {f.package} from {f.installed_version} to {f.fixed_version} or later."
        if f.category is Category.CONTAINER:
            return "No fixed version yet. Try a newer or slimmer base image (e.g. a distroless or -slim tag)."
        return "No fixed version published yet. Consider replacing the package or applying a documented mitigation."

    if f.category is Category.SECRET:
        return (
            "Remove the secret from the repository, rotate it immediately, and load it "
            "from an environment variable or a secret manager. Purge it from git history."
        )

    if f.category is Category.SAST:
        rid = f.rule_id.lower()
        for key, text in _SAST_ADVICE.items():
            if key in rid:
                return text
        return "Review the flagged code against the rule description and apply the secure pattern."

    return None


def add_remediation(f: Finding) -> Finding:
    return f.model_copy(update={"remediation": advice_for(f)})
