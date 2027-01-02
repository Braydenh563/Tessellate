"""A collapsed sidebar peeks to the width it has pinned open, whatever width the owner dragged it to (owner, 2026-12-05).

Reported on the owner's build: the Notes sidebar peeked at its 48px rail with the list clipped inside it, and the chat
sidebar peeked at its stored 425px while pinned open it is fitted to 24% of the window (346px at 1440). One source now:
`applySidebarWidth` writes the fitted width to `--saved-width`, and the one peek rule reads it for all four sidebars.
Measured under a real pointer at 1440 and 1920, with 425 stored. Skipped without node and a browser.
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


@pytest.fixture(scope="module", params=[1440, 1920])
def widths(tmp_path_factory: pytest.TempPathFactory, request: pytest.FixtureRequest) -> list:
    data = tmp_path_factory.mktemp("peek-data")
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
        node_env = {**env, "BASE": f"http://127.0.0.1:{port}", "SWEEPS": str(ROOT / "scratchpad" / "ui-sweeps"), "SCRATCH": str(data), "W": str(request.param)}
        node_env.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/opt/pw-browsers")
        node_env["NODE_PATH"] = os.pathsep.join(filter(None, [node_env.get("NODE_PATH", ""), "/opt/node22/lib/node_modules"]))
        run = browser_run(["node", str(ROOT / "tests" / "_sidebar_peek_live.js")], capture_output=True, text=True, env=node_env, timeout=180)
        if "Executable doesn't exist" in run.stderr or "Cannot find module" in run.stderr:
            pytest.skip("needs playwright and its browser")
        assert run.returncode == 0, run.stderr[-2000:]
        return json.loads(run.stdout.strip().splitlines()[-1])
    finally:
        server.terminate()
        server.wait(timeout=20)


def test_every_sidebar_peeks_to_its_pinned_width(widths: list) -> None:
    assert len(widths) == 4, json.dumps(widths)
    for row in widths:
        assert abs(row["peek"] - row["open"]) <= 1, json.dumps(widths)
        assert row["rail"] == 48, row


def test_the_peeked_sidebar_does_not_scroll_sideways(widths: list) -> None:
    assert all(row["scroll"] <= 1 for row in widths), json.dumps(widths)
