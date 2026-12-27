"""The screensaver changes scene as it runs, and the background can be seen without the interface (the owner, 2026-12-23:
"an I want a way to view my backgrounds without all the ui, and does the screensaver rotate or alternate or change everyt
now and then or on a alterable interval??"). Measured in the running app by tests/_background_view_live.js."""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from tessellate.ai import screensaver_asks
from tests._browsers import browser_run

ROOT = Path(__file__).resolve().parents[1]
node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


@pytest.fixture(scope="module")
def live(tmp_path_factory: pytest.TempPathFactory) -> dict:
    data = tmp_path_factory.mktemp("view-data")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "TESSELLATE_NO_AUTO_INSTALL": "1", "TESSELLATE_DATA_DIR": str(data)}
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "tessellate.api.app:create_app", "--factory", "--port", str(port)], env=env, stdout=(data / "server.log").open("w"), stderr=subprocess.STDOUT)

    def run(part: str) -> dict:
        got = browser_run(["node", str(ROOT / "tests/_background_view_live.js")], env={**env, "BASE": f"http://127.0.0.1:{port}", "SWEEPS": str(ROOT / "scratchpad/ui-sweeps"), "PART": part}, capture_output=True, text=True, timeout=240)
        if "Executable doesn't exist" in got.stderr or "Cannot find module" in got.stderr:
            pytest.skip("needs playwright and its browser")
        assert got.returncode == 0, f"{part}: {got.stderr[-1500:]}"
        return json.loads(got.stdout.strip().splitlines()[-1])
    try:
        for _ in range(80):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=1)
                break
            except OSError:
                time.sleep(0.5)
        run("first")
        with ThreadPoolExecutor(2) as pool:
            return dict(zip(("turns", "view"), pool.map(run, ("turns", "view")), strict=True))
    finally:
        server.terminate()
        server.wait(10)


@node
def test_a_shuffle_goes_on_to_another_scene_while_it_runs(live):
    got = live["turns"]
    assert got["usual"] == 5, "one change is seen before it dims at ten minutes"
    seen = got["seen"]
    assert all(a != b for a, b in zip(seen, seen[1:], strict=False)), f"the same scene twice running, or no change: {seen}"
    assert set(seen) <= {"moon", "faces", "wash", "year"}, seen
    assert got["left"] == [1, 1, True], "the scene left behind left something"
    assert got["ended"] == ["", ""], "it came back after it was ended"


@node
def test_it_changes_only_where_it_should(live):
    got = live["turns"]
    assert got["never"], "0 is only at each start"
    assert got["unshuffled"] == "moon" and got["named"] == "leaf", "a scene chosen or asked for by name stays"
    assert got["one"] == ["moon", "moon"], "one ticked is that one"
    assert got["dimmed"], "dimmed, nothing changes any more"
    assert got["battery"] == "year", "on battery, the battery saver comes first"


@node
def test_the_background_is_seen_alone_at_full_strength(live):
    got = live["view"]
    assert got["up"], "Alt+Shift+W shows it"
    assert got["others"] == [0, 0], "[seen, not inert] besides the background"
    assert set(got["strength"]) == {"1"}
    role, name, hint, back = got["says"]
    assert (role, name, got["focused"]) == ("dialog", "Background", True) and "go back" in hint
    assert back == "rgba(0, 0, 0, 0)"
    assert got["mouseStays"], "looking is not leaving: the pointer may move"
    assert got["button"] == [True, 0], "the button in Settings"
    assert got["room"] <= 0, "the style cards run out of their box, over the buttons under them"
    assert got["kept"], "it goes on while nobody touches the app"


@node
def test_everything_comes_back_as_it_was(live):
    got = live["view"]
    assert got["start"] == ["probe-box", 3, 6, "half a thought", 130, True], "the page really is scrolled, the caret in its box"
    assert got["back"] == [False, True, True], f"{got.get('changed')} [still up, focus, caret, scroll and dialog the same, the toast said meanwhile is seen now]"
    assert got["toastGoes"], "and it leaves after its usual time"
    assert got["ends"] == {name: [True, False, 0] for name in ("key", "press", "back")}
    assert got["settingsStays"] == "bg-view"


@node
def test_a_page_colour_with_nothing_animated_is_shown_too(live):
    assert live["view"]["pageOwn"] == [True, 0, 0]


def test_a_background_that_is_off_is_offered_not_shown_empty(live):
    assert live["view"]["off"] == [False, True] and live["view"]["turnedOn"] == [True, True]


@pytest.mark.parametrize(("said", "patch"), [
    ("change the screensaver every 10 minutes", {"shuffle": True, "each": 10}),
    ("change the screensaver scene every five minutes", {"shuffle": True, "each": 5}),
    ("shuffle the screensaver every 2 minutes", {"shuffle": True, "each": 2}),
    ("make the screensaver change every half an hour", {"shuffle": True, "each": 30}),
    ("rotate the screensavers every hour", {"shuffle": True, "each": 60}),
    ("make the screensaver wait ten minutes", {"wait": 10}),
])
def test_it_can_be_said(said, patch):
    assert screensaver_asks.read(said) == {"intent": "set_setting", "setting": "screensaver", "value": patch}
    assert screensaver_asks.fits(patch) and screensaver_asks.label(patch) != screensaver_asks.label(patch, past=True)


def test_the_interval_has_its_bounds():
    assert screensaver_asks.fits({"each": 0}) and screensaver_asks.fits({"each": 120})
    assert not screensaver_asks.fits({"each": 121}) and not screensaver_asks.fits({"each": True})
    assert "10 minutes" in screensaver_asks.label({"shuffle": True, "each": 10})
