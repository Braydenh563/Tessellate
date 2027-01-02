"""One DOM target-size lint over every surface (L-chat-561).

Measured on a589380 at 1440 on a mouse: `#sidebar-resize` was 11x801 on Notes, Ask and Documents, the Notes rail's
handle 11x803, the Web panel's 11x801, and `#web-query` 291x20 inside a 36 high well. The handle's hit area now comes
from a 24px pseudo-element (its 2px line is unchanged) and the input stretches to the well.
`tests/_target_size_live.js` visits every tab at 1440 and at 390 touch plus the Web panel with results, and lists each
visible control whose hit box (its own box, or the run of points through its centre that still reach it) is under 24px.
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
def survey(tmp_path_factory: pytest.TempPathFactory):
    data = tmp_path_factory.mktemp("target-size-data")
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
        run = browser_run(["node", str(ROOT / "tests" / "_target_size_live.js")], capture_output=True, text=True, env=node_env, timeout=300)
        if "Executable doesn't exist" in run.stderr or "Cannot find module" in run.stderr:
            pytest.skip("needs playwright and its browser")
        assert run.returncode == 0, run.stderr[-2000:]
        yield json.loads(run.stdout.strip().splitlines()[-1])
    finally:
        server.terminate()
        server.wait(timeout=10)


def test_no_visible_control_has_a_hit_box_under_24px(survey) -> None:
    for key, rows in survey.items():
        if not key.endswith("titles"):
            assert rows == [], (key, rows)


def test_web_result_titles_are_separate_targets(survey) -> None:
    for width in (1440, 390):
        row = survey[f"{width} titles"]
        assert row["count"] >= 2 and row["overlapping"] == 0, (width, row)
