"""Two chat-dock reports, measured in a browser (owner, desktop).

1. The Thinking fold's chevron moved a little when the fold opened: the open panel's 1px border and wider
   summary padding shifted the summary box. Now the panel is a ring and the padding is the closed one.
2. The model picker, with Hugging Face and Ollama groups, ran off the window once a group was opened: the
   popup was placed for its collapsed height. It is now re-placed on every height change and capped to the
   room, the list scrolls and the search field stays at the top.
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
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def measured(tmp_path_factory: pytest.TempPathFactory):
    data = tmp_path_factory.mktemp("dock-data")
    port = _free_port()
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "TESSELLATE_NO_AUTO_INSTALL": "1", "TESSELLATE_DATA_DIR": str(data)}
    log = (data / "server.log").open("w")
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "tessellate.api.app:create_app", "--factory", "--port", str(port)],
        env=env, stdout=log, stderr=log, cwd=ROOT,
    )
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
        run = browser_run(["node", str(ROOT / "tests" / "_chat_dock_live.js")], capture_output=True, text=True, env=node_env, timeout=240)
        if "Executable doesn't exist" in run.stderr or "Cannot find module" in run.stderr:
            pytest.skip("needs playwright and its browser")
        assert run.returncode == 0, run.stderr[-2000:]
        yield json.loads(run.stdout.strip().splitlines()[-1])
    finally:
        server.terminate()
        server.wait(timeout=10)


def test_the_thinking_chevron_does_not_move_when_the_fold_opens(measured) -> None:
    closed, opened = measured["chevron"]["closed"], measured["chevron"]["open"]
    assert abs(closed["x"] - opened["x"]) <= 0.5 and abs(closed["y"] - opened["y"]) <= 0.5, measured["chevron"]
    assert closed["w"] == closed["h"], "a square box, so the turn is about its centre"


@pytest.mark.parametrize("height", ["600", "768", "1080"])
def test_the_model_popup_stays_in_the_window_and_scrolls(measured, height) -> None:
    m = measured["menus"][height]
    for state in ("before", "after"):
        box = m[state]
        assert box["top"] >= 0 and box["left"] >= 0, (state, m)
        assert box["bottom"] <= m["vh"] and box["right"] <= m["vw"], (state, m)
    assert m["lastInMenu"], "the last option is reachable by scrolling"
    assert m["searchOffset"] <= 8, "the search field stays at the top while the list scrolls"
    if height == "600":
        assert m["scrollable"], "the short window needs the list to scroll inside the popup"
