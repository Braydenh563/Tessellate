"""The screensaver's scenes as animated backgrounds, and what can be chosen for them (the owner, 2026-12-23: "integrate
new screensavers as animated backgrounds. make sure they are all optimised. add customisation options and manage options
in settings"). Measured in the running app by tests/_bg_art_places_live.js."""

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
QUIET = ("turning", "moon", "faces", "leaf", "windows", "year")
PLACES = ("home", "sky", "meadow", "pond")
LOOKS = [f"{','.join(ids)}:{mode}" for ids in (QUIET, PLACES) for mode in ("dark", "light")]
#: These read a clock, so each has the machine to itself: beside three other browsers the moon took twice as long.
TIMED = ("quiet", "apart")
TOGETHER = ("choices", "looks", *LOOKS)

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


@pytest.fixture(scope="module")
def live(tmp_path_factory: pytest.TempPathFactory) -> dict:
    data = tmp_path_factory.mktemp("places-data")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "TESSELLATE_NO_AUTO_INSTALL": "1", "TESSELLATE_DATA_DIR": str(data)}
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "tessellate.api.app:create_app", "--factory", "--port", str(port)], env=env, stdout=(data / "server.log").open("w"), stderr=subprocess.STDOUT)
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

        def run(part: str) -> subprocess.CompletedProcess:
            return browser_run(["node", str(ROOT / "tests" / "_bg_art_places_live.js")], capture_output=True, text=True, env={**node_env, "PART": part}, timeout=240)

        found: dict = {"errors": []}
        with ThreadPoolExecutor(3) as pool:
            parts = [*((part, run(part)) for part in TIMED), *zip(TOGETHER, pool.map(run, TOGETHER), strict=True)]
            for part, done in parts:
                if "Executable doesn't exist" in done.stderr or "Cannot find module" in done.stderr:
                    pytest.skip("needs playwright and its browser")
                assert done.returncode == 0, f"{part}: {done.stderr[-2000:]}"
                said = json.loads(done.stdout.strip().splitlines()[-1])
                found["errors"] += said.pop("errors")
                found.update(said)
        return found
    finally:
        server.terminate()
        server.wait(10)


def test_nothing_goes_wrong_on_the_page(live: dict) -> None:
    assert live["errors"] == []


@pytest.mark.parametrize("part", LOOKS)
def test_each_shows_and_the_words_over_it_stay_readable(live: dict, part: str) -> None:
    """At full intensity: quiet text keeps 4.5 to 1 over the brightest or darkest part of the picture."""
    assert [name for name, seen in live[part].items() if not seen] == []
    assert {name: seen for name, seen in live[part].items() if seen["contrast"] < 4.5 or seen["inked"] < 0.002} == {}


@pytest.mark.parametrize("part", LOOKS)
def test_each_is_as_strong_as_asked_and_clearly_there(live: dict, part: str) -> None:
    """The owner, 2026-12-23: "you can still barely see through clear glass". One bright dot had a whole place shown at a
    third of the Intensity asked for (L-general-5610): it is the bright end that is brought down, not the picture."""
    assert {name: seen["opacity"] for name, seen in live[part].items() if seen["opacity"] != 1} == {}
    assert {name: seen["spread"] for name, seen in live[part].items() if name in PLACES and seen["spread"] < 9} == {}


def test_looked_at_alone_it_is_as_it_was_painted(live: dict) -> None:
    seen = {**live[LOOKS[0]], **live[LOOKS[2]]}
    assert {name: one for name in ("home", "moon", "leaf", "windows") if (one := seen[name])["alone"] < one["top"] + 15} == {}


def test_quiet_text_is_stronger_over_any_of_them(live: dict) -> None:
    over, without = live["choices"]["words"]
    assert 0 < over["over"] < over["theme"] * 0.6, over
    assert without["worn"] == "" and without["over"] == without["theme"]


def test_a_press_on_a_card_waits_for_nothing(live: dict) -> None:
    """150 to 330 ms a press on the owner's computer, nearly all of it layout (L-general-5608)."""
    press = live["choices"]["press"]
    assert press["first"] == "true" and press["second"] == ["false", "true"]
    assert press["inPress"] == []
    assert press["made"] == ["dusk"] and press["up"] == "dusk"


def test_a_battery_saver_behind_the_page_costs_next_to_nothing(live: dict) -> None:
    """Ten minutes: once a minute for most, a window every few seconds, a leaf every half minute, and no frame loop."""
    seen = live["quiet"]
    assert set(seen) == set(QUIET)
    assert {k: v for k, v in seen.items() if v["frames"] or v["perSecond"] > 2 or v["runs"] > {"windows": 240, "leaf": 60}.get(k, 11)} == {}
    #: Not looked at, only the minute goes on; stopped, nothing is left waiting.
    assert {k: v for k, v in seen.items() if v["asleep"] > 11 or v["left"]} == {}


def test_the_last_flakes_lie_beside_each_other(live: dict) -> None:
    """Winter's snow lay in one heap, a flake over a flake."""
    near, many = live["quiet"]["leaf"]["beside"]
    assert many == 9 and near >= 0.97, (near, many)


def test_the_nebula_has_no_cracks_and_marble_follows_the_theme(live: dict) -> None:
    """The dark lanes were hard lines between flat cells, and Marbled paper was white in a dark room."""
    seen = live["looks"]
    assert {mode: one["river"] for mode, one in seen.items() if one["river"] > 12} == {}
    assert seen["dark"]["paper"] < 100 < 150 < seen["light"]["paper"], seen


def test_the_stars_are_bright_and_mycelium_is_no_ball(live: dict) -> None:
    """In the dark the stars were dimmer than the dust behind them (23 to 41 bright dots in 100,000), and threads that all
    turned one way filled a patch of the page to the last dot (98 in 100)."""
    seen = live["looks"]
    assert seen["dark"]["bright"] > 60, seen
    assert max(one["full"] for one in seen.values()) < 0.5, seen


def test_a_place_is_drawn_in_a_thread_of_its_own(live: dict) -> None:
    """L-general-5704, 5705: built on the page it froze it for up to 3.5 s, and moving behind it Lake took 904 ms of
    every second of the page's own thread at 1440x900 without a graphics card."""
    seen = live["apart"]
    for name in ("lake", "pond"):
        one = seen[name]
        assert one["seen"] and one["moves"] and one["threads"] == 1 and one["drawn"], (name, one)
        assert one["load"] < 0.3, (name, one)
        assert one["canvases"] == 1, "a second canvas the window's size doubles what the card does for every frame"
    assert seen["blur"] == [True, True]  # it rests while the window is not looked at, and goes on after
    assert seen["sizes"] and all(told == [[1200, 800]] for told in seen["sizes"]), seen["sizes"]  # by thread
    assert seen["sizedThreads"] == 1  # and the one before it has gone
    assert seen["stopped"] == 0
    assert seen["without"] == [True, 0, 1]


def test_a_change_shows_each_once_before_any_again(live: dict) -> None:
    seen = live["choices"]
    assert set(seen["rounds"]) == {5} and seen["twice"] == 0 and seen["same"]
    dark, light, chosen = seen["hours"]  # by the theme, and at its edges by the real hour
    assert dark in ("dusk", "night") and light in ("dawn", "day") and chosen == "dusk"


def test_the_cards_stand_in_three_groups_lightest_first(live: dict) -> None:
    groups = dict(live["choices"]["groups"])
    assert list(groups) == ["From your colour", "Nearly still", "Places"]
    assert {name for name, _ in groups["Nearly still"]} == set(QUIET)
    assert set(PLACES) <= {name for name, _ in groups["Places"]}
    assert all([cost for _, cost in cards] == sorted(cost for _, cost in cards) for cards in groups.values())


def test_only_the_choices_a_style_has_are_shown(live: dict) -> None:
    rows = live["choices"]["rows"]
    assert rows["wander"] == ["bg-another"]
    assert rows["mycelium"] == []  # grown from the display name, the same each time
    assert rows["faces"] == ["bg-face", "bg-colours", "bg-another", "bg-as-screensaver"]
    assert rows["home"] == ["bg-hour", "bg-sky", "bg-year", "bg-colours", "bg-pace", "bg-another", "bg-as-screensaver"]


def test_the_choices_reach_the_picture(live: dict) -> None:
    seen = live["choices"]
    assert seen["another"] and seen["face"] == ["leaves", True]
    assert seen["mix"][0] == seen["mix"][1] == seen["mix"][2]
    #: The shuffle: on to the next now, and on and off from Find anything (owner, 2026-12-24).
    assert seen["next"] == ["Next background", True]
    on, off = seen["shuffle"]
    assert on[:2] == ["hour", True] and off == ["never", True, on[2]], "off, the one showing stays"
    assert seen["quarter"] == "quarter"


def test_shuffle_never_lands_on_the_one_already_up(live: dict) -> None:
    """The owner, 2026-12-25: "it shuffled to the same background??\""""
    for timer, (kept, shown) in zip(("never", "quarter"), live["choices"]["another_now"], strict=True):
        assert kept == timer and set(shown) == {"moon", "year", "faces"}
        assert all(one != after for one, after in zip(shown, shown[1:], strict=False)), shown


def test_one_background_fades_into_the_next(live: dict) -> None:
    """The owner, 2026-12-25: "lagged and didnt smoothly transition. transitions should hide lag.\""""
    fade = live["choices"]["fade"]
    assert fade["empty"] == 0 and fade["both"] >= 3 and fade["left"] == 1


def test_wander_does_not_darken_in_steps(live: dict) -> None:
    """The owner, 2026-12-25: "it just gets noticably darker ... it is sudden". A clear of the whole sheet took 9 in a hundred at once."""
    assert live["choices"]["step"] < 0.04


def test_the_choices_that_follow_reach_the_picture(live: dict) -> None:
    seen = live["choices"]
    assert set(seen["two"][0].split()) == {"moon", "year"} and seen["two"][1] in ("moon", "year")
    assert seen["kept"] == 1 and seen["marked"] == [True]
    assert seen["picked"] == [None, "moon"]  # a style picked by hand stays


def test_reset_and_undo_and_the_way_to_the_screensaver_and_back(live: dict) -> None:
    seen = live["choices"]
    assert seen["reset"] == [] and seen["off"]
    assert seen["undone"] == ["moon", "dots"], seen["notices"]
    assert seen["saver"] == "moon" and seen["behind"] == ["windows", "windows"]


def test_the_koi_use_the_whole_pond() -> None:
    """Two thirds of them stayed in the middle sixth of it (owner, 2026-12-24): an even share there is 17 in a hundred."""
    script = [shutil.which("node"), str(ROOT / "tests" / "_koi_spread.js"), str(ROOT / "frontend" / "js" / "screensaver-pond.js")]
    for pond in json.loads(browser_run(script, capture_output=True, text=True, check=True, timeout=120).stdout):
        columns = [sum(pond["grid"][i::6]) for i in range(6)]
        assert pond["middle"] < 0.36 and min(columns[0], columns[5]) > 4, pond
        #: Still at home, still slow to turn, and the time's corner still all but clear.
        assert pond["away"] < 0.03 and pond["jerk"] < 4 and pond["corner"] < 0.05, pond
