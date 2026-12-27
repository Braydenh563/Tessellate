"""Every reset in Settings asks what to keep (L-ui-modernisation-6553; owner, 2026-12-23 to 26).

Before: only the "Reset appearance" link asked; the header "Reset N changes" button and every other page reset
with no choice. Measured in a browser, at 1440 and at 390 wide by touch in dark.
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


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def measured(tmp_path_factory: pytest.TempPathFactory):
    data = tmp_path_factory.mktemp("reset-data")
    port = _free_port()
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "TESSELLATE_NO_AUTO_INSTALL": "1", "TESSELLATE_DATA_DIR": str(data)}
    log = (data / "server.log").open("w")
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "tessellate.api.app:create_app", "--factory", "--port", str(port)],
        env=env, stdout=log, stderr=log, cwd=ROOT,
    )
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
        run = browser_run(["node", str(ROOT / "tests" / "_reset_ask_live.js")], capture_output=True, text=True, env=node_env, timeout=240)
        if "Executable doesn't exist" in run.stderr or "Cannot find module" in run.stderr:
            pytest.skip("needs playwright and its browser")
        assert run.returncode == 0, run.stderr[-2000:]
        yield json.loads(run.stdout.strip().splitlines()[-1])
    finally:
        server.terminate()
        server.wait(timeout=10)


def test_a_page_with_two_changes_asks_and_names_each_with_what_it_goes_back_to(measured) -> None:
    assert measured["header"] == "Reset 2 changes"
    dialog = measured["general"]["dialog"]
    assert dialog and dialog["title"] == "Reset changed settings"
    assert [row[0] for row in dialog["rows"]] == ["First day of the week", "Mute notifications except reminders"]
    assert dialog["rows"][1][1] == "Back to off"
    assert dialog["focus"], "focus moves into the dialog"


def test_escape_closes_it_changes_nothing_and_gives_focus_back(measured) -> None:
    escaped = measured["escaped"]
    assert not escaped["open"] and escaped["week"]
    assert "settings-reset-section" in escaped["focus"]


def test_an_unticked_setting_is_kept(measured) -> None:
    kept = measured["kept"]
    assert kept["week"] == kept["changed"]["week"] and kept["mute"] == kept["before"]["mute"]


def test_one_changed_setting_goes_straight_back_with_undo(measured) -> None:
    one = measured["one"]
    assert one["header"] == "Reset 1 change" and one["dialog"] is None and "Undo" in one["toast"]


def test_appearance_header_and_link_ask_the_same_question(measured) -> None:
    assert measured["appearance"]["dialog"] == measured["link"]["dialog"]
    names = [row[0] for row in measured["link"]["dialog"]["rows"]]
    assert names == ["Colour", "Text & layout", "Glass"], measured["link"]["dialog"]["rows"]
    assert measured["appearanceHeader"] == f"Reset {sum(int(row[1].split()[0]) for row in measured['link']['dialog']['rows'])} changes"
    after = measured["after"]
    assert after["header"] is None and after["accent"] is None and after["focus"], after


def test_a_sections_own_reset_asks_about_that_section_alone(measured) -> None:
    dialog = measured["background"]["dialog"]
    assert dialog and [row[0] for row in dialog["rows"]] == ["Movement", "Intensity"]
    assert measured["backgroundFocus"] == "ghost icon-only"


def test_the_screensaver_and_shortcut_buttons_ask_too(measured) -> None:
    for name, rows in (("screensaver", ["Time and logo", "Dimming and battery"]), ("shortcuts", ["Open the command palette", "Jump to search"])):
        dialog = measured[name]["dialog"]
        assert dialog and [row[0].split(" (")[0] for row in dialog["rows"]] == rows, (name, measured[name])
    stored, toast = measured["shortcutsAfter"]
    assert stored is None and "Undo" in toast


def test_the_popped_out_panel_asks_too(measured) -> None:
    popped = measured["popped"]
    assert popped["dialog"] and popped["onTop"], popped
    assert [row[0] for row in popped["dialog"]["rows"]] == ["Text & layout", "Glass"]


def test_clearing_manual_changes_asks_first(measured) -> None:
    assert measured["overrides"]["dialog"], measured["overrides"]
    assert measured["overridesKept"] is True


def test_clear_my_changes_and_reset_theme_say_what_goes_and_can_be_undone(measured) -> None:
    """The first asked to "Reset themes", which it keeps, and neither gave a way back."""
    dialog = measured["overrides"]["dialog"]
    assert dialog["title"] == "Clear my changes" and dialog["rows"] == [["Colour", "2 changes"]]
    was = ["default", "#aa3355", "#f4efe6"]
    assert measured["cleared"] == {"gone": ["accent-custom", "page-bg"], "back": was}
    assert measured["themeOnly"] == {"gone": ["themePreset"], "back": was}


def test_a_whole_reset_leaves_nothing_changed(measured) -> None:
    """A radius stored at the look's own value counted as no change, was left out, and was one once the look had gone."""
    whole = measured["wholeReset"]
    assert [name for name, _ in whole["rows"]] == ["Themes", "Colour"], whole
    assert whole["left"] == [False, []], whole


def test_the_tab_orders_reset_can_be_undone(measured) -> None:
    assert measured["tabs"] == {"offered": True, "reset": True, "back": True}, measured["tabs"]


def test_on_a_phone_the_dialog_fits_and_each_row_is_a_touch_target(measured) -> None:
    dialog = measured["phone"]["dialog"]
    card = dialog["card"]
    assert card["left"] >= 0 and card["right"] <= dialog["vw"] and card["bottom"] <= dialog["vh"], dialog
    assert min(dialog["heights"]) >= 44, dialog
