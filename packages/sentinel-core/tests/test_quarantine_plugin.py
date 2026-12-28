from __future__ import annotations

import subprocess
import sys
import xml.etree.ElementTree as ET


def test_quarantine_marker_is_written_to_junit_properties(tmp_path):
    test_file = tmp_path / "test_quarantined_sample.py"
    test_file.write_text(
        "import pytest\n"
        "@pytest.mark.quarantine\n"
        "def test_flaky_sample():\n"
        "    assert True\n"
    )
    junit_file = tmp_path / "quarantine.xml"

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "sentinel_core.pytest_quarantine",
            "-m",
            "quarantine",
            f"--junitxml={junit_file}",
            str(test_file),
        ],
        capture_output=True,
        check=False,
        text=True,
    )

    assert result.returncode == 0, result.stdout + result.stderr
    root = ET.parse(junit_file).getroot()
    property_node = root.find(
        ".//testcase/properties/property[@name='cloudsentinel.quarantined']"
    )
    assert property_node is not None
    assert property_node.attrib["value"] == "true"
