from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field

from ..models import Category, Finding, Severity


class Rule(BaseModel):
    """A match condition. All specified fields must match (logical AND)."""

    severity: Severity | None = None
    category: Category | None = None
    rule_id: str | None = None
    fix_available: bool | None = None
    # Extra fields used only by `ignore` entries:
    reason: str | None = None
    expires: date | None = None

    def matches(self, f: Finding) -> bool:
        if self.severity is not None and f.severity != self.severity:
            return False
        if self.category is not None and f.category != self.category:
            return False
        if self.rule_id is not None and f.rule_id != self.rule_id:
            return False
        if self.fix_available is not None and f.fix_available != self.fix_available:
            return False
        return True


class Policy(BaseModel):
    version: int = 1
    block_on: list[Rule] = Field(default_factory=list)
    warn_on: list[Rule] = Field(default_factory=list)
    ignore: list[Rule] = Field(default_factory=list)

    def is_ignored(self, f: Finding, today: date | None = None) -> bool:
        today = today or date.today()
        for r in self.ignore:
            if r.expires is not None and r.expires < today:
                continue  # expired ignore: the finding counts again
            if r.matches(f):
                return True
        return False

    def matches_block(self, f: Finding) -> bool:
        return any(r.matches(f) for r in self.block_on)

    def matches_warn(self, f: Finding) -> bool:
        return any(r.matches(f) for r in self.warn_on)
