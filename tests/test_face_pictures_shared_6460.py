"""L-general-6460: one part drawn the same way under two expressions is one picture to the browser, not two.

A companion that is not Atlas readies eleven faces while the page is idle. Each drawing numbered its gradients afresh and each
of its 23 pictures carried them all, so four faces loaded 94 pictures where 30 differ, and every face blocked the page 123 to
145 ms at 4x CPU (the owner's "next() 98-180 ms five frames running"). Atlas, the default, has none of it. In a real browser;
skipped without node and a Playwright browser."""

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

from tests._app_js import frontend_text
from tests._browsers import browser_run

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def faces(tmp_path_factory: pytest.TempPathFactory) -> dict:
    if not shutil.which("node"):
        pytest.skip("needs node")
    data = tmp_path_factory.mktemp("face-pictures")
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
        run_env = {**env, "BASE": f"http://127.0.0.1:{port}", "SWEEPS": str(ROOT / "scratchpad" / "ui-sweeps"), "SCRATCH": str(data)}
        run = browser_run(["node", str(ROOT / "tests" / "_face_pictures.js")], env=run_env, capture_output=True, text=True, timeout=120)
    finally:
        server.terminate()
        server.wait(timeout=20)
        log.close()
    if run.returncode and ("Cannot find module" in run.stderr or "Executable doesn't exist" in run.stderr):
        pytest.skip("needs a Playwright browser")
    assert run.returncode == 0, run.stderr[-2000:]
    return json.loads(run.stdout.strip().splitlines()[-1])


def test_the_parts_two_expressions_share_are_one_picture(faces: dict) -> None:
    assert min(faces["each"]) > 10, faces
    assert faces["different"] < sum(faces["each"]) / 2, faces


def test_a_picture_holds_the_gradients_it_uses_and_no_others(faces: dict) -> None:
    assert faces["coloured"] > 0, "a face is drawn with gradients"
    assert (faces["missing"], faces["unused"]) == (0, 0), faces


def test_a_face_made_ready_hands_back_no_copy_and_is_there_when_asked_for(faces: dict) -> None:
    assert faces["staged"] == [None, None]
    assert faces["same"] > 10


def test_the_idle_queue_draws_a_face_in_one_turn_and_cuts_it_in_the_next() -> None:
    """Source text: the idle queue's timing is a real browser's."""
    text = frontend_text("avatars.js")
    warm = text[text.index("function nameMarkBuddyPrewarm(") :][:1200]
    assert '[[expr, "draw"], [expr, "cut"]]' in warm
