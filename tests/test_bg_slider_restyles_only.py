"""An Appearance slider restyles; it never regenerates the background (owner, 2026-12-01).

Every `input` of the corner, shadow, glass and intensity sliders ran `applyAppearance`, which re-applied the palette,
which rebuilt the art (11 rebuilds for an 11-step drag, 22 for Background intensity). The art is rebuilt only when what it
is drawn from changes (its style, seed, accent, light or dark, density or stillness). Skipped without node and a browser.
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
def counts(tmp_path_factory: pytest.TempPathFactory) -> dict:
    data = tmp_path_factory.mktemp("bgslider-data")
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
        run = browser_run(["node", str(ROOT / "tests" / "_bgslider_live.js")], capture_output=True, text=True, env=node_env, timeout=180)
        if "Executable doesn't exist" in run.stderr or "Cannot find module" in run.stderr:
            pytest.skip("needs playwright and its browser")
        assert run.returncode == 0, run.stderr[-2000:]
        return json.loads(run.stdout.strip().splitlines()[-1])
    finally:
        server.terminate()
        server.wait(timeout=20)


def test_dragging_any_appearance_slider_rebuilds_the_art_zero_times(counts: dict) -> None:
    assert all(n == 0 for n in counts["drag"].values()), counts["drag"]


def test_only_releasing_background_intensity_rebuilds_it_once_for_the_new_density(counts: dict) -> None:
    assert counts["release"]["bg-intensity"] == 1, counts["release"]
    assert all(n == 0 for key, n in counts["release"].items() if key != "bg-intensity"), counts["release"]


def test_a_slider_stores_its_number_once_on_release(counts: dict) -> None:
    """L-general-6459: a glass slider wrote the setting 21 times a second; now nothing until the thumb lets go."""
    assert counts["stored"] and all(got == [0, 1, True] for got in counts["stored"].values()), counts["stored"]
    assert counts["held"] == 0


def test_a_drag_draws_the_sample_and_the_page_waits_for_the_thumb(counts: dict) -> None:
    """L-general-6459: each step restyled the whole page (20 to 45 ms at best), so a drag ran at half its frames."""
    *steps, rested, released = counts["live"]
    assert [root for root, _ in steps] == ["4px"] * 3
    assert ["blur(9px)" in steps[0][1], "blur(15px)" in steps[1][1], "blur(21px)" in steps[2][1]] == [True] * 3
    assert rested[0] == "21px" and released == ["21px", ""]
