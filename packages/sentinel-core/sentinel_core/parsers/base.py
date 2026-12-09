from __future__ import annotations

from typing import Protocol

from ..models import Finding


class Parser(Protocol):
    name: str

    def parse(self, data: dict) -> list[Finding]: ...
