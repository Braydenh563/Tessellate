"""The screensaver as one feature (L-general-3386; the owner, 2026-12-22: "more ways to be able to toggle and modify and
manage it").

One record and one way in (`screensaverDo`). Any key, press or touch ends it and does nothing else: before this, the key
that woke the lock screen was typed into the password box. It never covers work in hand, and says nothing of the
notebook. Measured in the real app by `tests/_screensaver_live.js` (skipped without node and a browser), whose waits run
on a made-up clock.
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

ROOT = Path(__file__).resolve().parents[1]
PARTS = ("presses", "record", "waits", "quiet", "seen", "settings", "doors", "chat", "rest")

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


@pytest.fixture(scope="module")
def live(tmp_path_factory: pytest.TempPathFactory) -> dict:
    data = tmp_path_factory.mktemp("screensaver-data")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "TESSELLATE_NO_AUTO_INSTALL": "1", "TESSELLATE_DATA_DIR": str(data)}
    log = (data / "server.log").open("w")
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "tessellate.api.app:create_app", "--factory", "--port", str(port)], env=env, stdout=log, stderr=subprocess.STDOUT)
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
        script = ["node", str(ROOT / "tests" / "_screensaver_live.js")]
        #: The first part sets the notebook up (its password); the rest share it and run side by side.
        found = {}
        for batch in (PARTS[:1], PARTS[1:]):
            runs = {part: subprocess.Popen(script, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env={**node_env, "PART": part}) for part in batch}
            for part, run in runs.items():
                out, err = run.communicate(timeout=180)
                if "Executable doesn't exist" in err or "Cannot find module" in err:
                    pytest.skip("needs playwright and its browser")
                assert run.returncode == 0, f"{part}: {err[-2000:]}"
                found[part] = json.loads(out.strip().splitlines()[-1])
        return found
    finally:
        server.terminate()
        server.wait(timeout=20)


@pytest.mark.parametrize("way", ["key", "held key", "escape", "press", "right press", "wheel"])
def test_the_first_press_ends_it_and_does_nothing_else(live, way):
    assert live["presses"]["ends"][way] == {"gone": True, "heard": [], "same": True}


def test_the_next_key_is_the_persons_again_and_a_tremor_of_the_mouse_is_no_move(live):
    assert "z" in live["presses"]["nextKeyTypes"]
    assert live["presses"]["moves"] == [True, False]


def test_the_waking_key_is_not_typed_into_the_password(live):
    assert live["presses"]["lockInert"] is True
    assert live["presses"]["lock"] == [False, "", "lock-password", False]
    assert live["presses"]["lockNext"] == "a"


def test_it_lies_over_an_open_dialog_and_leaves_it_open(live):
    assert live["presses"]["overDialog"] == [True, True] and live["presses"]["dialogStays"] is True


def test_one_record_keeps_only_what_was_chosen(live):
    record = live["record"]
    assert record["usual"] == {"on": True, "scene": "home", "wait": 3, "where": "lock", "lock": False, "time": True, "dim": 10, "hour": "auto", "who": "current", "colours": "look", "moves": "usual"}
    assert json.loads(record["kept"]) == {"scene": "clock", "wait": 12}
    assert record["refused"] == record["kept"], "a value that does not fit changes nothing"
    assert record["backToUsual"] is None
    assert record["old"] == [["off", False, "home"], ["still", True, "still"], ["home", True, "home"]]


def test_each_scene_draws_and_none_shows_a_word_of_the_notebook(live):
    scenes = live["record"]["scenes"]
    assert [scenes[name]["kind"] for name in ("home", "still", "sky", "clock")] == ["home", "still", "sky", "clock"]
    assert scenes["home"]["figures"] == scenes["still"]["figures"] == 1 and scenes["sky"]["canvas"] == [1440, 900]
    for name, scene in scenes.items():
        assert scene["time"] == 1 and "ebrafish" not in scene["text"] and "Marguerite" not in scene["text"], name
        assert scene["buddiesAfter"] == 0, "a figure lent to the scene goes with it"
    kept = json.loads(live["record"]["skyKept"])
    assert set(kept) == {"at", "hues", "stars"} and kept["stars"], "numbers only"
    assert not any(isinstance(v, str) for star in kept["stars"] for v in star)
    assert live["record"]["skyGone"] is None, "the shape of the notebook is not kept for a scene that is not chosen"


def test_the_open_app_is_covered_only_when_asked_and_never_over_work(live):
    waits = live["waits"]
    assert waits["openUnasked"] is False and waits["openAsked"] is True and waits["again"] is True
    #: [while it goes on, once it is over]
    assert waits["kept"] == {name: [False, True] for name in ("typing", "dialog", "timer", "presentation", "speech", "recording")}


def test_off_is_off_but_a_start_by_hand_works_and_dimmed_nothing_moves(live):
    waits = live["waits"]
    assert waits["off"] is False and waits["offByHand"] is True
    assert waits["beforeDim"][0] is False and waits["beforeDim"][1] > 0
    assert waits["afterDim"] == [True, 0]


def test_the_lock_screen_waits_its_three_minutes(live):
    assert [live["waits"]["lockEarly"], live["waits"]["lockLate"]] == [False, True]


def test_reduced_motion_draws_every_scene_still_and_a_phone_fits(live):
    assert live["quiet"]["reduced"] == {"home": ["still", 0, True], "sky": ["sky", 0, True], "clock": ["clock", 0, True]}


def test_the_settings_group_shows_the_scene_and_goes_back_with_undo(live):
    got = live["settings"]
    assert got["open"] is True, "the link opens the group it lands in"
    assert got["moving"] == 0, "the preview holds still"
    assert json.loads(got["kept"]) == {"scene": "clock", "wait": 60, "on": False}
    assert got["seen"] == {"scene": "clock", "kind": "clock", "rows": 0, "waitOff": True}
    assert got["reset"] == [None, {"scene": "home", "kind": "home", "rows": 4, "waitOff": False}]
    assert json.loads(got["undone"]) == json.loads(got["kept"])
    assert got["elsewhere"] == {"scene": "sky", "kind": "sky", "rows": 2, "waitOff": False}
    assert got["started"] is True


def test_every_door_starts_it(live: dict) -> None:
    """The shortcut, the palette, Find anything (first in both, by the names the owner used), the lock's menu, the lock
    screen and the phone's App menu."""
    got = live["doors"]
    assert all(got[way] for way in ("key", "palette", "finder", "menuStarts", "menuSettings", "lock", "phone")), got
    first = ["Start screensaver", "Screensaver settings"]
    assert {typed: rows for typed, rows in got["asked"].items() if rows != [first, first]} == {}
    assert got["menu"] == ["Lock now", *first]
    assert (got["lockKey"], got["twice"]) == ([True, ""], False)
    assert (got["menuFocus"], got["lockFocus"]) == ("lock-btn", "lock-screensaver")
    assert got["setup"] is False and got["lockFits"][0] is True


def test_chat_starts_it_and_changes_its_record(live: dict) -> None:
    """A start at once; a change after Confirm, in the one record; Undo puts back what it was."""
    got = live["chat"]
    assert got["starts"] and got["ended"], got
    assert got["asks"] == [True, 3, "home"] and got["wait"] == [True, 10, "home"]
    assert got["off"] == [False, 10, "home"] and got["undone"] == [True, 10, "home"]


def test_the_companion_home_is_at_rest_between_two_things(live):
    """It may run all night: the large view's own beat (an act every few seconds) kept a core half busy."""
    rest = live["rest"]
    assert rest["acts"] and rest["rests"] and not rest["acting"]
    assert rest["writes"] < 300, rest
    assert rest["shedAfter"] is False


def test_dimmed_the_time_is_low_and_still_read(live: dict) -> None:
    """The cover lay under the time: as bright as before in the dark (19 to 1), and in a light look dark ink on dark (1.7)."""
    dimmed = live["seen"]["dimmed"]
    assert len(dimmed) == 12
    assert {k: v for k, v in dimmed.items() if v[0][0] < 3 or v[1][0] < 4.5 or max(v[0][1], v[1][1]) > 0.35} == {}


def test_a_reader_is_told_what_covers_the_page(live: dict) -> None:
    got = live["seen"]
    assert got["layer"] == ["dialog", "true", "Screensaver", True]
    assert got["wait"] == [None, "Wait", ["idle minutes", "From 1 to 60 minutes without a key or a press."]]


def test_the_group_says_what_is_off_and_keeps_the_focus(live: dict) -> None:
    """The wait greyed when it does nothing, no date of four pixels in the preview, the shortcut by its keys, and the
    focus kept when Reset switches itself off."""
    got = live["seen"]
    assert (float(got["off"]), got["date"], got["help"], got["focus"]) == (0.5, False, True, "screensaver-start")


def test_a_wait_out_of_range_says_the_range(live: dict) -> None:
    """0 went back to the usual three minutes and 999 became 60, without a word; an empty box keeps what was set."""
    assert live["seen"]["waits"] == [["0", "1", True], ["999", "60", True], ["", "60", True]]
