"""The background leans from the mouse, what is near more than what is far, and is level for a finger, for reduced motion
and with its switch off (the owner, 2026-12-26: "more depth"). Measured in the running app by tests/_bg_lean_live.js."""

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
def seen(tmp_path_factory: pytest.TempPathFactory) -> dict:
    data = tmp_path_factory.mktemp("lean-data")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "TESSELLATE_NO_AUTO_INSTALL": "1", "TESSELLATE_DATA_DIR": str(data)}
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "tessellate.api.app:create_app", "--factory", "--port", str(port)],
                              env=env, stdout=(data / "server.log").open("w"), stderr=subprocess.STDOUT)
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

        done = browser_run(["node", str(ROOT / "tests" / "_bg_lean_live.js")], capture_output=True, text=True, env=node_env, timeout=240)
    finally:
        server.terminate()
        server.wait(timeout=10)
    if "Executable doesn't exist" in done.stderr or "Cannot find module" in done.stderr:
        pytest.skip("needs playwright and its browser")
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(next(line for line in done.stdout.splitlines() if line.startswith("JSON:"))[5:])


def test_the_near_hills_slide_and_the_far_ones_stand(seen: dict) -> None:
    assert seen["right"]["near"] < -10, seen["right"]  # away from a mouse at the right
    assert abs(seen["right"]["far"]) < 4, seen["right"]


def test_the_switch_and_reduced_motion_bring_it_level(seen: dict) -> None:
    assert seen["off"] == "off"
    assert abs(seen["level"]) < 0.02
    assert seen["calm"] == [True, False]


def test_a_scene_leans_by_its_camera_and_not_for_a_finger(seen: dict) -> None:
    scene = seen["scene"]
    assert scene["right"] > 25 and scene["left"] < -25, scene
    assert scene["touch"] < -25, scene  # the finger at the other side changed nothing
    assert abs(scene["level"]) < 2, scene  # the switch alone levels it: it had waited for the mouse to move


def test_a_long_pause_keeps_the_sheet_in_view_and_not_both(seen: dict) -> None:
    """Contour lines froze as two maps, one over the other."""
    kept, *shown = seen["frozen"]
    assert len(shown) == 1 and shown[0] > 1000, seen["frozen"]
    assert kept == shown[0], seen["frozen"]
