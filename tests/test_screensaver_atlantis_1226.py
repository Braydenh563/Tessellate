"""Atlantis, the drowned city of the screensaver (the owner, 2026-12-26: "Atlantis? other scenes??" and "procedurally
different too, not the same every time"), measured in the running app by tests/_screensaver_atlantis_live.js. What it
shares with the other scenes (depth, coming back to a place, the time read over it) is in tests/test_screensaver_*.py."""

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
PARTS = ("plan", "night", "still", "words", "phone")

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


@pytest.fixture(scope="module")
def live(tmp_path_factory: pytest.TempPathFactory) -> dict:
    data = tmp_path_factory.mktemp("atlantis-data")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "TESSELLATE_NO_AUTO_INSTALL": "1", "TESSELLATE_DATA_DIR": str(data)}
    command = [sys.executable, "-m", "uvicorn", "tessellate.api.app:create_app", "--factory", "--port", str(port)]
    log = (data / "server.log").open("w")
    server = subprocess.Popen(command, env=env, stdout=log, stderr=subprocess.STDOUT)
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
        script = ["node", str(ROOT / "tests" / "_screensaver_atlantis_live.js")]
        found: dict = {}
        #: One at a time: its script is timed.
        for part in PARTS:
            done = browser_run(script, capture_output=True, text=True, env={**node_env, "PART": part}, timeout=240)
            if "Executable doesn't exist" in done.stderr or "Cannot find module" in done.stderr:
                pytest.skip("needs playwright and its browser")
            assert done.returncode == 0, f"{part}: {done.stderr[-2000:]}"
            got = json.loads(done.stdout.strip().splitlines()[-1])
            assert got["errors"] == [], part
            found[part] = got[part]
        return found
    finally:
        server.terminate()
        server.wait(timeout=20)


def test_a_seed_is_a_city_and_another_is_another(live: dict) -> None:
    """The same seed gives the same picture to the point; another gives another plan of streets."""
    got = live["plan"]
    assert got["same"] == 0 and got["cities"][0] == got["cities"][1]
    assert min(got["others"]) > 0.3, got["others"]
    assert len(set(got["cities"])) > 1


def test_it_goes_on_and_costs_little(live: dict) -> None:
    """1.5 ms a frame is asked for, and 0.6 to 1.3 was measured on a busy machine; the bound leaves room for a slower one."""
    assert live["plan"]["moved"] > 0.3
    assert live["plan"]["ms"] < 3, live["plan"]["ms"]


def test_the_whale_the_falling_roof_and_the_city_as_it_was_are_seen(live: dict) -> None:
    """Each beside the same moment without it: what part of the picture is another colour."""
    got = live["plan"]["events"]
    assert got["whale"] > 0.08 and got["falls"] > 0.01 and got["ghost"] > 0.2, got


def test_by_night_the_light_comes_as_a_tide_and_goes_out(live: dict) -> None:
    lit = sorted(live["night"]["lit"])
    assert lit[-8] > 0.008 and lit[4] < lit[-8] / 2.5, lit


def test_with_reduced_motion_it_is_one_whole_picture(live: dict) -> None:
    """Nothing moves, and the still of a night has its windows lit: the tide stands half way over."""
    got = live["still"]
    assert got["quiet"] and got["stands"]
    assert got["gold"] > 0.008 and got["tones"] > 60, got


@pytest.mark.parametrize("part", ["words", "phone"])
@pytest.mark.parametrize("hour", ["dawn", "day", "dusk", "night"])
def test_the_time_and_the_date_read_at_every_hour(live: dict, part: str, hour: str) -> None:
    """Their ink against each point behind them, at three places of the street: it was read once a minute, and the shade
    behind it was half gone under the first letters of the date (3.1 to 1 at dusk)."""
    assert min(live[part][hour].values()) >= 4.5, live[part][hour]
