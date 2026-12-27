"""Ctrl+F answers on every tab, also after a board has been opened (owner, 2026-12-05: "ctrl f could work on every page but now it cant").

`openGlobalFind` handed the chord to the board's own search whenever the board's views lacked `.hidden`, which they do
while their tab is hidden: after one board was opened, Notes, Chat, the Dashboard and the rest opened nothing. Each tab
now opens what it owns: the page bar, the board's search, the editor's panel, or Settings' own search. Skipped without node and a browser.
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


@pytest.fixture(scope="module")
def surfaces(tmp_path_factory: pytest.TempPathFactory) -> dict:
    data = tmp_path_factory.mktemp("findtabs-data")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "TESSELLATE_NO_AUTO_INSTALL": "1", "TESSELLATE_DATA_DIR": str(data)}
    log = (data / "server.log").open("w")
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "tessellate.api.app:create_app", "--factory", "--port", str(port)], env=env, stdout=log, stderr=log, cwd=ROOT)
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
        run = browser_run(["node", str(ROOT / "tests" / "_find_every_tab_live.js")], capture_output=True, text=True, env=node_env, timeout=180)
        if "Executable doesn't exist" in run.stderr or "Cannot find module" in run.stderr:
            pytest.skip("needs playwright and its browser")
        assert run.returncode == 0, run.stderr[-2000:]
        return json.loads(run.stdout.strip().splitlines()[-1])
    finally:
        server.terminate()
        server.wait(timeout=20)


def test_the_page_bar_opens_on_every_tab_a_board_does_not_own(surfaces: dict) -> None:
    for tab in ("dashboard", "notes", "chat", "graph", "timeline", "reminders", "notes again"):
        assert surfaces[tab] == "global", (tab, surfaces)
    #: The Library comes back on the board sub-view it was left on, and there the board's search is the right one.
    assert surfaces["library"] in ("global", "board"), surfaces


def test_an_open_board_and_mind_map_keep_their_own_search(surfaces: dict) -> None:
    assert surfaces["board"] == "board" and surfaces["mind map"] == "board", surfaces


def test_documents_and_settings_open_their_own_find(surfaces: dict) -> None:
    assert surfaces["documents"] in ("document", "global"), surfaces
    assert surfaces["settings"] == "settings", surfaces
