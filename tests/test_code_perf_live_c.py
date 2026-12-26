"""A large code file in the real app at 4x CPU (L-documents-213, L-documents-227).

One server per module; each test runs the `bigCodeFile` scenario of `tests/_lane_c_live.js`
(8,500 lines, about 456,000 characters, throttled through CDP) and reads its JSON. Measured
2026-12-12 on this machine, three runs each: before the fix the pause after typing held a 205 to
223 ms long task; after, 96 to 122 ms. Keys (50 to 110 ms) and scrolling (CodeMirror's own
measure and style pass, 100 to 167 ms a step) did not move measurably and are not bounded here;
the bracket scan a key no longer redoes is pinned in tests/test_code_vscode.py.

L-timeline-21 (2026-12-12, three runs each): the symbol walk and the small lint no longer build a
node object for every node (docCodeSymbols 40 to 62 ms at 4x, now 23 to 25; the lint walk 15 to
16, now 10 to 12), and a one-line code edit with no declaration, bracket or indent change keeps
the outline. The pause's longest task went from 105 to 141 ms to 97 to 104. Per extension, a
wheel step's median (107 to 112 ms with everything on): without syntax highlighting 78 to 80,
without the language 64 to 67, without all of our code tools 90 to 102, without the bracket
colours 98 to 111, any one other extension within noise; `contain` on the scroller or content
and dropping the 322 rules in Chrome's universal bucket (85 to 96) did not cut it either. What is
left is CodeMirror's redraw of the token spans and its synchronous measure (upstream).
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
def scenario(tmp_path_factory: pytest.TempPathFactory):
    data = tmp_path_factory.mktemp("lane-c-data")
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

        def run(name: str, **extra: str) -> dict:
            got = browser_run(
                ["node", str(ROOT / "tests" / "_lane_c_live.js")], capture_output=True, text=True,
                env={**node_env, "SCENARIO": name, **extra}, timeout=240,
            )
            if "Executable doesn't exist" in got.stderr or "Cannot find module" in got.stderr:
                pytest.skip("needs playwright and its browser")
            assert got.returncode == 0, got.stderr[-2000:]
            out = json.loads(got.stdout.strip().splitlines()[-1])
            assert "error" not in out, out["error"]
            return out

        yield run
    finally:
        server.terminate()
        server.wait(timeout=10)


@pytest.fixture(scope="module")
def big(scenario) -> dict:
    return scenario("bigCodeFile")


def test_the_pause_after_typing_does_not_hold_the_lint_in_one_task(big) -> None:
    """L-documents-213: the lint ran the indent-mix scan over every line and the tree pass in one
    task (223 ms at 4x); the scan now stops at a file with no wrong indent, and the lint yields
    between its passes. L-timeline-21: the symbol and lint walks read a node's name before
    building it (97 to 104 ms measured)."""
    assert big["chars"] > 400_000 and big["rate"] == 4, big
    assert max(big["after"] or [0]) < 140, f"the pause after typing held one long task: {big['after']}"


def test_the_measure_loop_settles_and_is_watched(big) -> None:
    """L-documents-227: no "Measure loop restarted" warning, and the view's measure is watched so
    a loop that does restart is a lag log row naming its plugins."""
    assert big["warnings"] == [], big["warnings"]
    assert big["measure"]["watched"], big["measure"]
    assert big["measure"]["rows"] == [], big["measure"]
