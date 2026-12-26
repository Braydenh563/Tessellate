"""The extras audit's browser findings (L-world-class-935 to 948), measured in the real app.

One server per module; each test runs one scenario of `tests/_lane_c_live.js` and reads its JSON.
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
def scenario(tmp_path_factory: pytest.TempPathFactory):
    data = tmp_path_factory.mktemp("lane-c-data")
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

        def run(name: str, **extra: str) -> dict:
            got = browser_run(
                ["node", str(ROOT / "tests" / "_lane_c_live.js")], capture_output=True, text=True,
                env={**node_env, "SCENARIO": name, **extra}, timeout=240,
            )
            if "Executable doesn't exist" in got.stderr or "Cannot find module" in got.stderr:
                pytest.skip("needs playwright and its browser")
            assert got.returncode == 0, got.stderr[-2000:]
            out = json.loads(got.stdout.strip().splitlines()[-1])
            assert "error" not in out, out["error"]
            return out

        yield run
    finally:
        server.terminate()
        server.wait(timeout=10)


def test_the_recovery_offer_holds_its_close_while_the_key_is_made(scenario) -> None:
    """L-world-class-939: Escape, Skip and the X were taken mid-request; the key was stored unseen."""
    got = scenario("recoveryHold", RECOVERY_ASK="1")
    assert got["posted"] == 1, got
    assert got["afterEscape"] and got["afterSkip"], f"the dialog closed while the key was being made: {got}"
    assert got["shown"]["open"] and got["shown"]["key"] > 10, f"the key made was not shown: {got}"
    assert not any("later in Settings" in t for t in got["shown"]["toasts"]), got
    assert got["closedAfter"], "once settled, the dialog closes as before"


def test_one_voice_take_is_one_recording(scenario) -> None:
    """L-world-class-940: the enhanced copy and its original were both listed until a transcript was saved."""
    got = scenario("oneTakeOneRow")
    assert got["state"] == "saved", got
    assert got["after"] - got["before"] == 1, f"one take left {got['after'] - got['before']} recordings: {got}"


def test_first_run_answers_are_not_announced_as_settings(scenario) -> None:
    """L-world-class-941: 'Update choice made: off to on | Undo' and the semantic one were toasts."""
    got = scenario("flagsQuiet", UPDATE_ASK="1", SEMANTIC_ASK="1")
    said = got["toasts"] + got["history"]
    assert not any("choice made" in line.lower() for line in said), f"a first-run flag was announced: {got}"


def test_tour_keys_read_no_geometry_in_the_handler(scenario) -> None:
    """L-world-class-945: Next ran the whole step (navigation, measuring) inside keydown; the walk is a frame later."""
    got = scenario("tourKeys")
    assert "error" not in got, got
    for press in got["presses"]:
        assert press["reads"] == 0, f"geometry read inside the {press['key']} handler: {got}"
    steps = [p["now"] - p["was"] for p in got["presses"]]
    assert steps == [1, 1, -1, 1, 0], f"the keys did not move the tour a step each: {got}"
    assert got["end"]["index"] == 2 and got["end"]["busy"] != "true", got


def test_closing_the_tour_returns_to_where_it_started(scenario) -> None:
    """L-world-class-944: a tour opened on Dashboard and left nine steps on stayed on Chat."""
    got = scenario("tourReturns")
    assert "error" not in got, got
    for run in (got["basics"], got["notes"]):
        assert run["during"] != run["before"], f"the walk never moved, so it proves nothing: {got}"
        assert run["after"] == run["before"], f"the tour did not hand the page back: {got}"


def test_focus_has_somewhere_to_go_after_stop_delete_and_undo(scenario) -> None:
    """L-world-class-935: after Stop, Delete and its Undo document.activeElement was BODY (WCAG 2.4.3)."""
    got = scenario("focusAfterActs")
    assert "error" not in got, got
    for act in ("whileSaving", "afterStop", "afterDelete", "afterUndo"):
        assert got[act] != "BODY", f"focus fell to the page after {act}: {got}"
    assert got["afterStop"].startswith("BUTTON#meeting-"), got
    assert "|" in got["afterDelete"] and not got["afterDelete"].endswith("|"), f"Delete should hand focus to a row: {got}"
    assert "|" in got["afterUndo"] and not got["afterUndo"].endswith("|"), f"Undo from the toast should hand focus to a row: {got}"


def test_trim_keeps_the_true_end_and_offers_no_empty_trim(scenario) -> None:
    """L-world-class-947: End stopped up to 99 ms short, Save was offered unchanged, and the error style stuck."""
    got = scenario("trimSheet")
    assert "error" not in got or isinstance(got.get("error"), bool), got
    assert got["duration"] == 4950, got
    assert got["opened"]["save"] is True, f"nothing trimmed yet, Save should wait: {got}"
    assert got["opened"]["endShown"][1] == got["endAtEnd"]["endShown"][1], f"End should show the true end: {got}"
    assert got["startMoved"]["save"] is False, f"one whole step in from the start is a trim: {got}"
    assert got["bad"]["error"] is True, f"an end before the start is an error: {got}"
    assert got["good"]["error"] is False and got["good"]["save"] is False, f"a valid choice clears the error: {got}"
    assert got["posted"] and got["posted"][0]["end_ms"] == 4950, f"the far right keeps the true end: {got}"
    assert got["failed"]["error"] is True, got
    assert got["after"]["error"] is False, f"rewriting the status clears its error style: {got}"


def test_a_blank_required_name_says_why_on_the_page(scenario) -> None:
    """L-world-class-948: Rename with the name cleared kept the dialog open and said nothing visible."""
    got = scenario("promptBlank")
    assert "error" not in got, got
    assert got["blank"]["open"] and got["blank"]["lines"], f"a refused blank name must say why on the page: {got}"
    assert got["blank"]["described"], f"the line is the field's description, so a screen reader hears it: {got}"
    assert not got["typing"]["lines"], f"the line goes once a name is typed: {got}"
    assert got["answered"] == "Interview", got


def test_targets_are_announced_and_big_enough_on_a_phone(scenario) -> None:
    """L-world-class-936: the tour's title and text are read out as it moves on; on a phone the chips
    under a Statistics chart are targets (audit 1031 Z5) at 44 px; a .linklike is 24 px high.

    The chips wait behind "Show each" on a page of charts, and the marks take a tap again, which goes to
    the mark nearest it (2026-12-22, "phone chart taps"), so a mark no longer refuses the pointer."""
    got = scenario("targets", VIEW="phone")
    assert got["live"] == [True, True], got
    assert got["chips"] and min(got["chips"]) >= 44 and got["marks"] == ["auto"], got
    assert got["each"] and min(got["each"]) >= 24, got
    assert got["links"] and all(link["h"] >= 24 for link in got["links"]), got["links"]


def test_a_dense_chart_mark_is_a_44px_target_on_a_tablet(scenario) -> None:
    """L-world-class-936: on a touch screen wider than a phone the marks are the targets; a 31-day chart's
    marks sit closer than 44 px, so each hit area is 44 wide and a press goes to the nearest mark."""
    got = scenario("targets", VIEW="tablet")
    assert got["slot"] < 44 and min(got["widths"]) >= 44, got
    assert got["nearTip"] == got["labels"][3], got


def test_the_recordings_list_draws_no_wave_and_its_page_lays_out_once(scenario) -> None:
    """L-world-class-946: a redraw of five recordings forced the layout once per row. The rows hold no waveform now:
    the chosen recording's page draws the one there is, measured before it is painted."""
    got = scenario("recordingsLayout")
    assert got.get("rows", 0) >= 5 and len(got["painted"]) == 1 and all(got["painted"]), got
    assert got["writes"] >= 1 and got["forced"] <= 1, got


def test_library_activity_is_one_column_not_css_columns(scenario) -> None:
    """L-world-class-958: where the Library deals one column (Activity) the grid is one column read top to
    bottom; the old `column-width` fallback laid its rows down two or more CSS columns at 1440."""
    got = scenario("libraryActivity")
    assert got.get("cards", 0) >= 4 and len(got["lefts"]) == 1, got
    assert got["columnWidth"] == "auto", got


def test_a_document_of_long_links_measures_in_one_go_and_leaves_no_empty_page(scenario) -> None:
    """L-documents-3255: "Measure loop restarted more than 5 times" on 6 of 8 jumps, and up to 1,231 px left empty."""
    got = scenario("longLinks")
    assert got["errors"] == [], got
    for doc in got["docs"]:
        assert doc["live"] > 0, f"the links were not drawn as Live draws them: {doc}"
        assert doc["warnings"] == [], doc
        assert doc["gaps"] == [0] * 8, doc
