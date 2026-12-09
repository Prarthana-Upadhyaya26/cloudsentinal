from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"
POLICY = Path(__file__).resolve().parents[3] / "policies" / "default.yaml"


@pytest.fixture
def fixtures_dir() -> Path:
    return FIXTURES


@pytest.fixture
def default_policy_path() -> Path:
    return POLICY
