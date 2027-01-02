"""Source text: what is read here is the one list of scenes; everything it does is run in the real app (below).

The screensaver as one feature (L-general-3386; the owner, 2026-12-22: "more ways to be able to toggle and modify and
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
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from tests._browsers import browser_run


ROOT = Path(__file__).resolve().parents[1]
#: The one list of scenes, which every way in reads (JSON between its brackets).
_LIST = (ROOT / "frontend" / "js" / "screensaver-list.js").read_text(encoding="utf-8")
SCENES = {scene["id"]: scene for scene in json.loads(_LIST[_LIST.index("= [") + 2 : _LIST.rindex("]") + 1])}
PARTS = ("presses", "record", "waits", "quiet", "read1", "read2", "read3", "seen", "settings", "doors", "chat", "rest", "phone", "found")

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
        def run(part: str) -> tuple[str, subprocess.CompletedProcess]:
            return part, browser_run(script, capture_output=True, text=True, env={**node_env, "PART": part}, timeout=600)

        #: The first part sets the notebook up (its password); the rest share it, four browsers at a time: all of them at
        #: once on four cores made a preview miss its eight seconds.
        found = {}
        with ThreadPoolExecutor(4) as pool:
            for part, done in [run(PARTS[0]), *pool.map(run, PARTS[1:])]:
                if "Executable doesn't exist" in done.stderr or "Cannot find module" in done.stderr:
                    pytest.skip("needs playwright and its browser")
                assert done.returncode == 0, f"{part}: {done.stderr[-2000:]}"
                found[part] = json.loads(done.stdout.strip().splitlines()[-1])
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
    assert live["presses"]["lockFirst"] == [True, True], "locked, with the scene playing over the lock"


def test_it_lies_over_an_open_dialog_and_leaves_it_open(live):
    assert live["presses"]["overDialog"] == [True, True] and live["presses"]["dialogStays"] is True


def test_one_record_keeps_only_what_was_chosen(live):
    record = live["record"]
    assert record["usual"] == {"on": True, "scene": "home", "wait": 3, "where": "lock", "lock": False, "time": True, "logo": True, "dim": 10, "hour": "auto", "who": "current", "colours": "look", "moves": "usual",
                               "saver": True, "saverScene": "clock", "shuffle": False, "mix": "", "sky": "any", "year": "now", "face": "any", "size": "usual", "each": 5}
    assert json.loads(record["kept"]) == {"scene": "clock", "wait": 12}
    assert record["refused"] == record["kept"], "a value that does not fit changes nothing"
    assert record["backToUsual"] is None
    assert record["old"] == [["off", False, "home"], ["still", True, "still"], ["home", True, "home"]]


def test_each_scene_draws_and_none_shows_a_word_of_the_notebook(live):
    """Every scene of the one list, with the time and the app's mark in it (INBOX 1927), and neither when both are off."""
    scenes = live["record"]["scenes"]
    assert list(scenes) == list(SCENES)
    for name, scene in scenes.items():
        assert (scene["kind"], scene["time"], scene["logo"]) == (name, int(name != "faces"), 1), name  # a clock face is the time
        assert scene["canvas"] is (SCENES[name]["group"] != "saver" or name not in ("clock", "logo")), name
        assert "ebrafish" not in scene["text"] and "Marguerite" not in scene["text"], name
        assert scene["buddiesAfter"] == 0, "a figure lent to the scene goes with it"
    assert scenes["home"]["figures"] == scenes["lake"]["figures"] == 1
    assert live["record"]["bare"] == [0, 1], "the clock saver keeps its time; the mark goes"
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
    """[its scene, what runs in it, frames drawn in half a second, everything on the screen]"""
    assert live["quiet"]["reduced"] == {name: [name, "", 0, True] for name in SCENES}


def test_the_settings_group_shows_the_scene_and_goes_back_with_undo(live):
    got = live["settings"]
    assert got["open"] is True, "the link opens the group it lands in"
    #: The owner asked for a live preview (L-general-4650), so it moves; what holds still is one nobody can see.
    assert got["moves"] == [True, False], "the preview runs in view and rests out of it"
    assert max(got["over"]) <= 0, "the preview covers its own words or buttons, at 2560, 390 or 1440"
    assert got["offered"][0] == got["offered"][1] == list(SCENES), "the grid is the one list"
    assert got["arrow"] == ["lake", "lake"], "an arrow key goes to the next scene and chooses it"
    assert json.loads(got["kept"]) == {"scene": "clock", "wait": 60, "on": False}
    rows = {name: len(SCENES[name]["own"]) for name in ("home", "clock", "sky")}
    assert got["seen"] == {"scene": "clock", "kind": "clock", "rows": rows["clock"], "waitOff": True}
    assert got["reset"] == [None, {"scene": "home", "kind": "home", "rows": rows["home"], "waitOff": False}]
    assert json.loads(got["undone"]) == json.loads(got["kept"])
    assert got["elsewhere"] == {"scene": "sky", "kind": "sky", "rows": rows["sky"], "waitOff": False}
    assert got["started"] is True


def test_every_door_starts_it(live: dict) -> None:
    """The shortcut, the palette, Find anything (first in both, by the names the owner used), the lock's menu, the lock
    screen and the phone's App menu."""
    got = live["doors"]
    assert all(got[way] for way in ("key", "palette", "finder", "menuStarts", "menuSettings", "lock", "phone")), got
    first = ["Start screensaver", "Screensaver settings"]
    assert {typed: rows for typed, rows in got["asked"].items() if rows != [first, first]} == {}
    assert got["menu"] == ["Lock now", first[0], "Start a scene", first[1]]
    assert got["menuScene"] is True and got["menuKept"] is None, "a scene started by name is not chosen"
    assert (got["lockKey"], got["twice"]) == ([True, ""], False)
    assert (got["menuFocus"], got["lockFocus"]) == ("lock-btn", "lock-screensaver")
    assert got["setup"] is False and got["lockFits"][0] is True


def test_chat_starts_it_and_changes_its_record(live: dict) -> None:
    """A start at once; a change after Confirm, in the one record; Undo puts back what it was."""
    got = live["chat"]
    assert got["starts"] and got["ended"] and got["named"], got
    assert got["asks"] == [True, 3, "home"] and got["wait"] == [True, 10, "home"]
    assert got["off"] == [False, 10, "home"] and got["undone"] == [True, 10, "home"]


def test_a_scene_left_on_all_night_stops_when_unseen_and_comes_back(live):
    """The scenes move all the time now (L-general-4650), so what keeps them from a night's work is that nothing is drawn
    while the window is hidden or once they are dimmed (`waits`), and that they outlive the graphics card's reset."""
    rest = live["rest"]
    assert rest["runs"] > 0 and rest["back"] > 0 and rest["hidden"] == rest["lost"] == 0, rest
    assert rest["drawn"] > 20 and rest["found"] > 20, "the picture is painted again after a lost context"
    assert rest["canvases"] == 0
    assert rest["errors"] == [], "a frame drawn before the pictures were painted again threw"


def test_without_webgl_every_scene_still_draws(live):
    """How many colours a small reading of the picture has; the watercolour begins as a blank sheet."""
    flat = live["rest"]["flat"]
    assert set(flat) == {name for name, scene in SCENES.items() if scene["group"] != "saver"}
    assert {name: seen for name, seen in flat.items() if seen < 5 and name != "wash"} == {}


def test_dimmed_the_time_is_low_and_still_read(live: dict) -> None:
    """The cover lay under the time: as bright as before in the dark (19 to 1), and in a light look dark ink on dark (1.7)."""
    dimmed = {k: v for n in "123" for k, v in live["read" + n]["dimmed"].items()}
    assert {name.split()[0] for name in dimmed} == set(SCENES)
    assert {k: v for k, v in dimmed.items() if v[0][0] < 3 or v[1][0] < 4.5 or max(v[0][1], v[1][1]) > 0.35} == {}


def _read(live: dict) -> dict:
    return {k: v for n in "123" for k, v in live["read" + n]["read"].items()}


def test_the_time_is_read_over_every_scene(live: dict) -> None:
    """Dark or light words by the picture under them, and a shade behind where neither would do (4.5 to 1)."""
    assert {k: v for k, v in _read(live).items() if v[0][0] < 4.5 or v[1][0] < 4.5} == {}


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


def test_on_a_phone_the_companion_stays_in_view_and_a_night_sky_stays_dark(live: dict) -> None:
    """The view followed a walk as late as on a wide screen, so on a phone it went off the edge; and one star behind the
    time put a pale fog over the night, the shade chosen by the brightest point and not by the picture."""
    got = {k: v for k, v in live["phone"].items() if k != "crossed"}
    assert {k: v for k, v in got.items() if v["from"] < 0.2 or v["to"] > 0.8} == {}
    assert {k: v["ink"] for k, v in got.items() if k != "paper"} == dict.fromkeys(["home", "lake", "night", "sky", "deep", "tiles"], "light")


def test_nothing_stands_behind_the_time_or_in_the_fire(live: dict) -> None:
    """On a phone the moon rose behind the date, the single line ran through the hours, and by night the companion began
    in the middle of the campfire. `first`: how far from the nearest fire it begins."""
    got = live["phone"]
    assert {k: (v["moon"], v["left"]) for k, v in got.items() if k in ("lake", "night", "tiles") and v["moon"] > v["left"]} == {}
    assert 150 < got["night"]["first"] < 9999
    assert got["crossed"] == [0, True]


def test_no_frame_is_drawn_from_pictures_that_are_not_back_yet(live: dict) -> None:
    """When a lost context came back the scene went on drawing while its pictures were painted again one by one."""
    assert live["rest"]["errors"] == []
    assert live["rest"]["both"] in (None, [0, 0, True]), "frames with one context back, while pictures are remade, and after"


def test_a_start_leaves_nothing_behind(live: dict) -> None:
    """Every figure a scene had drawn stayed in memory by its waker (atlas-morph.js): 988 nodes and 33 listeners a start."""
    nodes, listeners = live["rest"]["left"]
    assert (nodes < 40, listeners < 3) == (True, True), (nodes, listeners)


def test_the_companion_is_never_cut_by_its_own_way_in(live: dict) -> None:
    """Started just after an unlock, its climb out from behind the window's bar played in the scene and cut the figure
    to a rectangle; that way in is owed for when it goes back."""
    assert live["found"]["clips"] == [["none 1"], ["none 1"]]
    assert live["found"]["home"] == [False, False, False]


def test_no_drawing_runs_out_of_its_picture(live: dict) -> None:
    """The oak's crown, the plant's leaves and the branch's shadow had straight cut sides."""
    assert {name: part for name, part in live["found"]["edges"].items() if part > 0.01} == {}
    assert len(live["found"]["edges"]) == 24


def test_back_ends_it_and_leaves_the_page_where_it_was(live: dict) -> None:
    assert live["found"]["back"] == [["#/notes", True], ["#/notes", False], ["#/library", False]]


def test_a_start_that_shows_another_scene_is_said(live: dict) -> None:
    """With the shuffle on, or on battery, the scene chosen in the grid is not the one a start shows."""
    plain, shuffled, unplugged = live["found"]["says"]
    assert "a start" not in plain
    assert shuffled.endswith(" Shuffle is on, so what you see is one of the 2 ticked below.")
    assert unplugged.endswith(" On battery now, so a start shows One line.")


def test_a_scene_out_of_a_background_uses_the_backgrounds_own_drawing() -> None:
    """The rain, the pond, the pen and the marbled paper: one builder each, fetched before the scene that runs it. (Dusk hills and the meadow
    were two more until 2026-12-23: a picture the size of the view cannot go on, so they are roads of their own now.)"""
    js = ROOT / "frontend" / "js"
    grown = [scene for scene in SCENES.values() if "from" in scene]
    assert {scene["id"] for scene in grown} == {"rain", "pond", "pen", "marble"}
    used = "".join((js / f"screensaver-{name}.js").read_text(encoding="utf-8") for name in ("nature", "pond"))
    #: The file the list names, as a scene in a thread of its own is sent that one and no other.
    drawn = {"rain": "rain", "pond": "ripples", "pen": "wander", "marble": "marble"}
    for scene in grown:
        name, builders = drawn[scene["id"]], (js / f"{scene['builder']}.js").read_text(encoding="utf-8")
        assert f'art(kit, "{name}"' in used
        assert f"BG_ART_BUILDERS.{name} =" in builders or f"{name}(p, ctx)" in builders, name
    assert all(scene["from"] == "bgArt" and scene["files"][0] == "art" for scene in grown)
