from __future__ import annotations

from pathlib import Path

import yaml

from .schema import Policy


def load_policy(path: str | Path) -> Policy:
    data = yaml.safe_load(Path(path).read_text()) or {}
    return Policy.model_validate(data)
