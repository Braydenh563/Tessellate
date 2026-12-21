"""Runs the fast-check property tests of tests/js_props (L-general-558) under node's own runner.

The repo has no package.json for the app; this one folder holds the single dev dependency. A machine that has not run
`npm ci --prefix tests/js_props` skips; CI installs it in the test job.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

FOLDER = Path(__file__).resolve().parent / "js_props"


def test_the_js_properties_hold():
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    if not (FOLDER / "node_modules" / "fast-check").is_dir():
        if os.environ.get("CI"):
            pytest.fail("fast-check is not installed: the CI test job runs `npm ci --prefix tests/js_props`")
        pytest.skip("fast-check is not installed: run `npm ci --prefix tests/js_props`")
    run = subprocess.run(["node", "--test", "props.test.js"], cwd=FOLDER, capture_output=True, text=True, timeout=120)
    assert run.returncode == 0, run.stdout[-2000:] + run.stderr[-500:]
