"""Two windows of one browser on one notebook (the security read of 2026-12-27).

Measured before the fix: an edit of a reminder open as another window made its space private was in `localStorage` in
plain text after a reload; after Delete everything in one window, the other's waiting board changes were made in the
emptied notebook and an open reminder edit was written back. A real browser and server: tests/_two_windows_live.js.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import sys
from pathlib import Path

import pytest
from tests._browsers import browser_run

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def measured(tmp_path_factory: pytest.TempPathFactory):
    if not shutil.which("node"):
        pytest.skip("needs node")
    data = tmp_path_factory.mktemp("two-windows")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {
        **os.environ, "PYTHONPATH": str(ROOT / "src"), "TESSELLATE_NO_AUTO_INSTALL": "1", "TESSELLATE_DATA_DIR": str(data),
        "BASE": f"http://127.0.0.1:{port}", "PORT": str(port), "DATA": str(data), "ROOT": str(ROOT), "PYTHON": sys.executable,
        "SWEEPS": str(ROOT / "scratchpad" / "ui-sweeps"), "SCRATCH": str(data),
    }
    env.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/opt/pw-browsers")
    env["NODE_PATH"] = os.pathsep.join(filter(None, [env.get("NODE_PATH", ""), "/opt/node22/lib/node_modules"]))
    run = browser_run(["node", str(ROOT / "tests" / "_two_windows_live.js")], capture_output=True, text=True, env=env, timeout=280)
    if "Executable doesn't exist" in run.stderr or "Cannot find module" in run.stderr:
        pytest.skip("needs playwright and its browser")
    assert run.returncode == 0, run.stderr[-3000:]
    return json.loads(run.stdout.strip().splitlines()[-1])


def test_an_edit_open_as_another_window_makes_its_space_private_is_never_left_readable(measured) -> None:
    assert measured["typed"] == 1 and measured["told"], measured
    assert measured["madePrivateElsewhere"] == [] and measured["madePrivateElsewhereAfter"] == [], measured


def test_nor_as_the_same_window_makes_it_private(measured) -> None:
    assert measured["ordinaryKept"] == ["reminder-edits"], measured  # it was kept, readable, while the space was ordinary
    assert measured["madePrivateHere"] == [] and measured["madePrivateHereAfter"] == [], measured


def test_what_another_window_held_is_not_in_the_emptied_notebook(measured) -> None:
    assert measured["erase"] == 200 and measured["waiting"] == 2, measured
    assert measured["board"] == 0 and measured["rowsAfter"] == [0, 0], measured


def test_an_open_edit_goes_with_delete_everything_in_both_windows(measured) -> None:
    assert measured["heron"] == [[], []], measured


def test_no_error_was_thrown(measured) -> None:
    assert measured["errors"] == [], measured
