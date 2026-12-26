"""Source text: the live browser check is tests/_activity_runs_live.js (skipped without a browser), so this file also pins the markup. L-chat-860: the Activity panel's Agent runs tab, per run (the owner, 2026-10-12: "no way to delete or clear individual agent
runs and also no way to see the logs or background process or status of each process").

Every run has its own menu (Stop while it runs, Copy its details, Open its log, Remove this run), opens to a facts block even
when it has no steps, and the list has a filter (running, finished, failed) with Clear failed beside Clear finished. The
live half runs the real app (`tests/_activity_runs_live.js`); skipped without node and a browser.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

from tests._browsers import browser_run

ROOT = Path(__file__).resolve().parents[1]
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


@pytest.fixture(scope="module")
def live(tmp_path_factory: pytest.TempPathFactory) -> dict:
    data = tmp_path_factory.mktemp("activityruns-data")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "TESSELLATE_NO_AUTO_INSTALL": "1", "TESSELLATE_DATA_DIR": str(data)}
    log = (data / "server.log").open("w")
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "tessellate.api.app:create_app", "--factory", "--port", str(port)], env=env, stdout=log, stderr=subprocess.STDOUT)
    try:
        for _ in range(80):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=1)
                break
            except OSError:
                time.sleep(0.5)
        else:
            pytest.skip("the server did not come up")
        node_env = {**env, "BASE": f"http://127.0.0.1:{port}", "SWEEPS": str(ROOT / "scratchpad" / "ui-sweeps"), "SCRATCH": str(data)}
        node_env.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/opt/pw-browsers")
        node_env["NODE_PATH"] = os.pathsep.join(filter(None, [node_env.get("NODE_PATH", ""), "/opt/node22/lib/node_modules"]))
        run = browser_run(["node", str(ROOT / "tests" / "_activity_runs_live.js")], capture_output=True, text=True, env=node_env, timeout=180)
        if "Executable doesn't exist" in run.stderr or "Cannot find module" in run.stderr:
            pytest.skip("needs playwright and its browser")
        assert run.returncode == 0, run.stderr[-2000:]
        return json.loads(run.stdout.strip().splitlines()[-1])
    finally:
        server.terminate()
        server.wait(timeout=20)


@needs_node
def test_every_run_has_a_menu_and_opens_to_its_facts_even_with_no_steps(live):
    assert live["rows"] == 3
    assert live["kebabs"] == [True, True, True]
    assert live["opensWithoutSteps"] is True
    # Newest first since the panel's redesign (the owner, 2026-12-22), so the run still going leads.
    running, failed, done = live["facts"]
    for label in ("What it is", "Started by", "State", "Started", "Finished", "Took"):
        assert label in done
    assert "The vision model was not loaded" in failed, "a failed run says why"
    assert "Running for" in running


@needs_node
def test_a_runs_menu_stops_copies_opens_the_log_and_removes_only_when_it_can(live):
    assert live["runningMenu"] == ["Stop", "Copy its details", "Open its log", "Remove this run"]
    assert live["removeDisabledWhileRunning"] == "true"
    assert live["stopCalled"] is True
    assert live["doneMenu"] == ["Copy its details", "Open its log", "Remove this run"]
    assert live["afterRemove"] == 0
    assert live["kebabClearsState"] is True, "the menu button must not sit over the state pill"


@needs_node
def test_the_filter_and_clear_failed_sit_beside_clear_finished(live):
    assert live["filterFailed"] == [False, True, False]
    assert live["filterRunning"] == [True, False, False]
    assert live["filterFinished"] == [False, False, True]
    assert live["clearFailedShown"] is True
    assert live["afterClearFinished"] == ["Describing sketch"], "Clear finished leaves a failed run for Clear failed"
    assert live["afterClearFailed"] == []


def test_the_panel_help_and_the_guide_name_the_per_run_controls():
    html = (ROOT / "frontend" / "index.html").read_text()
    guide = (ROOT / "src" / "tessellate" / "ai" / "help_topics_more_front.py").read_text()
    assert "Clear failed" in html and "agent-runs-filter" in html
    assert "/js/activity-runs.js" in (ROOT / "frontend" / "js" / "lazy-entries.js").read_text()
    for text in ("its own menu", "filter", "Clear failed"):
        assert text.lower() in guide.lower(), text


@needs_node
def test_an_ended_run_is_back_after_a_reload_and_a_removed_one_is_not(live):
    """L-chat-1113: kept in `activity_runs`; Remove and the two Clears delete it there too."""
    assert live["afterReload"] == ["Kept across a reload|done|1. Find the notes: done"]
