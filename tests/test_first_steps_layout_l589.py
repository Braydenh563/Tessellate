"""L-general-589, 590, 591 (owner, 2026-12-14), measured on a fresh data dir's first-run Dashboard.

* 589: Quick capture is as tall as its own content, not the steps card beside it.
* 590: the steps card stays at the top of its row when folded (it dropped to the middle).
* 591: the name field has room for a name (it was a 50px field showing "Your fi"; a row since 2026-12-22, no placeholder).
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
def measured(tmp_path_factory: pytest.TempPathFactory):
    data = tmp_path_factory.mktemp("first-steps-data")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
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
        run = browser_run(["node", str(ROOT / "tests" / "_first_steps_layout.js")], capture_output=True, text=True, env=node_env, timeout=240)
        if "Executable doesn't exist" in run.stderr or "Cannot find module" in run.stderr:
            pytest.skip("needs playwright and its browser")
        assert run.returncode == 0, run.stderr[-2000:]
        yield json.loads(run.stdout.strip().splitlines()[-1])
    finally:
        server.terminate()
        server.wait(timeout=10)


@pytest.mark.parametrize("width", ["1440", "1000"])
def test_capture_is_its_own_height_and_steps_stay_on_top(measured, width) -> None:
    open_, fold = measured[width]["open"], measured[width]["fold"]
    assert open_["cap"]["height"] < open_["steps"]["height"] - 20, open_
    assert abs(fold["stepsTop"] - fold["capTop"]) <= 1, fold


@pytest.mark.parametrize("width", ["1440", "1000"])
def test_the_name_field_has_room_for_a_name(measured, width) -> None:
    assert measured[width]["open"]["field"] >= 120, measured[width]["open"]
