from __future__ import annotations

import pytest


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "quarantine: run this known-flaky test outside the blocking CI lane",
    )


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo[object]):
    del call
    outcome = yield
    report = outcome.get_result()
    if item.get_closest_marker("quarantine") is not None:
        report.user_properties.append(("cloudsentinel.quarantined", "true"))
