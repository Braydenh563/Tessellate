"""The companion is calm by default (the owner, 2026-12-22, L-general-3388): left alone it rests, and touch or an event moves it.

In a browser, three minutes of an untouched page on a clock run by hand (`_companion_rest.js`). Before: about 2,400 layout
reads in 33 of 50 seconds; now one look a minute, Calm and Still. The desktop one on the engine's own fixed clock.
The browser half is skipped without node and a Playwright browser."""

from __future__ import annotations

import json
import os
import random
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

from tessellate.core import desk_companion as dc
from tessellate.core.overlay import engine as eng
from tests._app_js import frontend_text
from tests._browsers import browser_run

ROOT = Path(__file__).resolve().parents[1]
MINUTES = 3


@pytest.fixture(scope="module")
def rested(tmp_path_factory: pytest.TempPathFactory) -> dict:
    if not shutil.which("node"):
        pytest.skip("needs node")
    data = tmp_path_factory.mktemp("companion-rest")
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
        run_env = {**env, "BASE": f"http://127.0.0.1:{port}", "SWEEPS": str(ROOT / "scratchpad" / "ui-sweeps"), "SCRATCH": str(data), "MINUTES": str(MINUTES)}
        run = browser_run(["node", str(ROOT / "tests" / "_companion_rest.js")], env=run_env, capture_output=True, text=True, timeout=240)
    finally:
        server.terminate()
        server.wait(timeout=20)
        log.close()
    if run.returncode and ("Cannot find module" in run.stderr or "Executable doesn't exist" in run.stderr):
        pytest.skip("needs a Playwright browser")
    assert run.returncode == 0, run.stderr[-2000:]
    return json.loads(run.stdout.strip().splitlines()[-1])


@pytest.mark.parametrize("behaviour", ["default", "off"])
def test_a_resting_companion_looks_at_an_untouched_page_once_a_minute_at_most(rested: dict, behaviour: str) -> None:
    got = rested[behaviour]
    assert got["shown"], "the companion was there to be measured"
    #: By the gaps between looks, not their number: the page's clock runs on in real time between the steps, so a busy
    #: machine stretches the three minutes and fits a fourth look, still one a minute (L-general-8548). Reads that
    #: never pause count as a look each twelve seconds, which the gaps catch.
    at = [int(one.split("s ")[0]) for one in got["first"]]
    assert at and all(later - sooner >= 45 for sooner, later in zip(at, at[1:])), got


def test_calm_is_the_default_and_a_saved_choice_is_read_as_it_was_saved() -> None:
    js = frontend_text("avatars-acts.js") + frontend_text("avatars-mind.js")
    body = js[js.index("function nameMarkBuddyActions()") :][:200]
    assert 'prefs.get("avatar-buddy-actions", null) || "calm"' in body
    assert "fewer: nmb.visit ? 1 : 0.33" in js, "a saved Fewer still means what it meant"


def figure(level: str) -> tuple[eng.Engine, float]:
    e = eng.Engine((100, 120), [eng.Monitor((0, 0, 1920, 1040), 96)], rng=random.Random(7), home=(100, 920))
    e.roam = e.presence = True
    e.set_lively(level)
    t = 0.0
    while t < 120.0:
        t += max(0.016, (e.update(t).wake_ms or 1000) / 1000.0)
    return e, t


def places(e: eng.Engine, t: float, seconds: float) -> set[tuple[int, int]]:
    seen, end = set(), t + seconds
    while t < end:
        out = e.update(t)
        seen.add((round(out.x), round(out.y)))
        t += max(0.016, (out.wake_ms or 1000) / 1000.0)
    return seen


@pytest.mark.parametrize("level", ["calm", "still"])
def test_a_calm_or_still_desktop_companion_left_alone_stays_where_it_is_for_an_hour(level: str) -> None:
    e, t = figure(level)
    assert len(places(e, t, 3600.0)) == 1


def test_a_lively_one_does_not() -> None:
    e, t = figure("lively")
    assert len(places(e, t, 3600.0)) > 50


@pytest.mark.parametrize(("saved", "is_"), [({}, "calm"), ({"lively": "usual"}, "usual"), ({"lively": "lively"}, "lively"), ({"lively": "odd"}, "calm")])
def test_a_new_desktop_companion_is_calm_and_a_saved_choice_is_kept(monkeypatch: pytest.MonkeyPatch, saved: dict, is_: str) -> None:
    monkeypatch.setattr(dc, "_pref", lambda _name, default: saved.get("lively", default))
    assert dc._lively_pref() == is_


@pytest.mark.parametrize("level", ["calm", "still"])
def test_asked_to_a_resting_desktop_companion_still_moves(level: str) -> None:
    e, t = figure(level)
    assert e.command("wander", t)
    assert len(places(e, t, 60.0)) > 1
