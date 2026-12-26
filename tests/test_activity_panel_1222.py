"""Source text: the last test reads the two sheets for a second scroller or a card, which a live page shows only in the
state that has one; everything else here is measured live.

The Activity panel's redesign (the owner, 2026-12-22: "the activity panel needs an improved redesign and it keeps
changing in height").

One height whatever a tab holds; the head and the tabs stand still and only the list scrolls; nothing that arrives, ends
or loads moves the row under the pointer; three tabs that fit from 320px; a run said in two lines with its name once, by
day, newest first, with repeated upkeep folded. Measured in the real app by `tests/_activity_panel_live.js` (skipped
without node and a browser), whose runs are made up there so every state can be had. Measured before, at 1440x900: 242px
with nothing running, 516 with three jobs, 804 on History, with the tabs 33px wider than their strip.
"""

from __future__ import annotations

import json
import os
import re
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
#: Width, height and the root font share (150% is the browser's own text size).
SIZES = {"desktop": (1440, 900, ""), "narrow": (320, 640, ""), "large text": (390, 844, "150")}

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


@pytest.fixture(scope="module")
def live(tmp_path_factory: pytest.TempPathFactory) -> dict:
    data = tmp_path_factory.mktemp("activitypanel-data")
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
        found = {}
        for name, (width, height, text) in SIZES.items():
            sized = {**node_env, "WIDTH": str(width), "HEIGHT": str(height), "TEXT": text}
            run = browser_run(["node", str(ROOT / "tests" / "_activity_panel_live.js")], capture_output=True, text=True, env=sized, timeout=180)
            if "Executable doesn't exist" in run.stderr or "Cannot find module" in run.stderr:
                pytest.skip("needs playwright and its browser")
            assert run.returncode == 0, f"{name}: {run.stderr[-2000:]}"
            found[name] = json.loads(run.stdout.strip().splitlines()[-1])
        return found
    finally:
        server.terminate()
        server.wait(timeout=20)


@pytest.mark.parametrize("size", SIZES)
def test_the_panel_has_one_height_and_its_head_and_tabs_stand_still(live, size):
    assert len(live[size]["heights"]) == 11
    assert len(set(live[size]["heights"].values())) == 1, live[size]["heights"]
    assert len(set(live[size]["heads"].values())) == 1, live[size]["heads"]
    assert live[size]["inWindow"] is True
    assert live[size]["scrolls"] == ["activity-history-scroll"], "only the list scrolls"


@pytest.mark.parametrize("size", SIZES)
def test_the_three_tabs_fit_their_strip_and_a_zero_is_not_drawn(live, size):
    assert live[size]["tabsInside"] is True
    assert live[size]["zeroBadges"] == [0, 0]
    assert live[size]["emptySays"] == "Nothing running right now."


@pytest.mark.parametrize("size", ["desktop"])  # a touch screen has no pointer to rest on a row
def test_nothing_moves_under_the_pointer_while_runs_end_and_arrive(live, size):
    before, after = live[size]["underPointer"]
    assert before == after == [before[0], "Filing a note: Live 2", 3]
    assert "Done in 2.4 s" in live[size]["endedInPlace"], "the run that ended says so where it is"
    assert live[size]["afterLeaving"] == ["j8", "j9", "j2", "j3", "j1"], "what waited is drawn once the pointer leaves"


def test_a_running_row_says_what_it_is_doing_with_stop(live):
    first, counting, waiting = live["desktop"]["running"]
    assert first[0].startswith("Working · ") and first[2] is False, "no bar that guesses"
    assert counting[0].startswith("Working · 40% · ") and counting[2] is True
    assert waiting[0].startswith("Waiting · ")
    assert [row[1] for row in (first, counting, waiting)] == ["Stop"] * 3


def test_a_row_is_two_lines_with_its_name_once_and_upkeep_is_one_line(live):
    asked, upkeep, failed, private, plain = live["desktop"]["rows"]
    assert asked["name"] == 'Answering "what is a mouse"' and asked["acts"] == ["Open what is a mouse"]
    assert upkeep["name"] == "Kept search up to date, 4 times" and upkeep["acts"] == []
    assert private["name"] == "Filing a note: A private note" and private["acts"] == [], "a locked note does not open"
    assert plain["name"] == "Filing a note: Note 1500" and plain["facts"].count("Note") == 0
    assert plain["facts"].endswith("Done in 2.4 s · Filed in Errands, by meaning")
    assert max(row["height"] for row in (asked, upkeep, private, plain)) <= 62, live["desktop"]["rows"]
    assert "Failed after 2.4 s · The filing model did not answer" in failed["facts"]
    assert failed["acts"] == ["Open Note 3", "Try again"] and failed["height"] <= 96, "its reason takes up to three lines"
    days = live["desktop"]["days"]
    assert days and len(days) == len(set(days)), "each day heads its runs once"


def test_opening_a_row_gives_the_reason_once_and_more_runs_load_below(live):
    assert live["desktop"]["openedSays"] == "You asked for it."
    assert live["desktop"]["shownAtFirst"] == 60 and live["desktop"]["shownAfterMore"] == 84


def test_history_filters_to_what_was_asked_for_the_apps_own_and_failed(live):
    assert live["desktop"]["yours"] == ['Answering "what is a mouse"']
    assert live["desktop"]["failed"] == ["Filing a note: Note 3"]
    assert live["desktop"]["app"][0] == "Kept search up to date, 4 times"


def test_agent_runs_are_newest_first_under_their_day(live):
    assert live["desktop"]["agentOrder"] == ["Today", "Skill 9", "Skill 8"]


@pytest.mark.parametrize("size", SIZES)
def test_a_rows_arrow_opens_the_note_it_worked_on(live, size):
    assert live[size]["opened"] == 3


def test_an_open_row_keeps_the_keyboard_and_a_job_with_no_record_is_not_called_done(live):
    desktop = live["desktop"]
    assert desktop["keepsFocus"] == ["Show the log", "Show the log"]
    assert desktop["vanished"] == [["Ended", ""], ["No longer waiting", ""]]


def test_no_second_scroller_or_card_comes_back_in_the_sheets():
    """The recipe's lint (DESIGN.md, a panel of live rows): the height is the panel's alone, and a row is not a card."""
    css = "".join((ROOT / "frontend" / "css" / name).read_text(encoding="utf-8") for name in ("popup-anatomy-lazy.css", "agent-runs-lazy.css"))
    assert re.search(r"\.agent-monitor[^{}]*\{[^}]*(?<![\w-])height: min\(", css), "one height, from the window"
    for selector, body in re.findall(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", re.sub(r"/\*.*?\*/", "", css, flags=re.S)):
        if re.search(r"\.(activity-rows?|monitor-runs)\b(?!-)", selector):
            assert "max-height" not in body and "overflow-y" not in body, selector
            assert not re.search(r"(?<![\w-])(border|box-shadow): (?!0|none)", body), selector
    page = (ROOT / "frontend" / "surfaces" / "agent-monitor.html").read_text(encoding="utf-8")
    assert "pop-card" not in page
