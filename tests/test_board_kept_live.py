"""Board changes made while the server is dead outlive the browser too (L-whiteboard-10100): both killed for real
(SIGKILL), both started again on what they had written. tests/_board_kept_live.js drives it.

Before, the changes waited in the tab's own storage: a closed window or a crash lost every one.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import sys
from pathlib import Path

import pytest
from tests._browsers import browser_run

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def measured(tmp_path_factory: pytest.TempPathFactory):
    if not shutil.which("node"):
        pytest.skip("needs node")
    data, profile = tmp_path_factory.mktemp("board-kept"), tmp_path_factory.mktemp("board-kept-profile")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {
        **os.environ, "PYTHONPATH": str(ROOT / "src"), "TESSELLATE_NO_AUTO_INSTALL": "1", "TESSELLATE_DATA_DIR": str(data),
        "BASE": f"http://127.0.0.1:{port}", "PORT": str(port), "DATA": str(data), "ROOT": str(ROOT), "PYTHON": sys.executable,
        "SWEEPS": str(ROOT / "scratchpad" / "ui-sweeps"), "SCRATCH": str(data), "PROFILE": str(profile),
    }
    env.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/opt/pw-browsers")
    env["NODE_PATH"] = os.pathsep.join(filter(None, [env.get("NODE_PATH", ""), "/opt/node22/lib/node_modules"]))
    run = browser_run(["node", str(ROOT / "tests" / "_board_kept_live.js")], capture_output=True, text=True, env=env, timeout=280)
    if "Executable doesn't exist" in run.stderr or "Cannot find module" in run.stderr:
        pytest.skip("needs playwright and its browser")
    assert run.returncode == 0, run.stderr[-3000:]
    return json.loads(run.stdout.strip().splitlines()[-1])


def test_everything_is_on_the_disk_sealed_under_its_own_space_before_the_crash(measured) -> None:
    assert measured["kept"]["rows"].count("space") == 1 and measured["kept"]["rows"].count("vault") == len(measured["kept"]["rows"]) - 1, measured
    assert measured["kept"]["pictures"] == 1 and measured["kept"]["unsafe"] is False, measured
    assert any("Kept on this device until it's back" in text for text in measured["said"]), measured["said"]


def test_not_a_word_of_it_is_readable_in_the_browsers_files_or_the_database(measured) -> None:
    """The profile as the kill left it, every file read as bytes."""
    assert measured["onDisk"] == [] and measured["inDatabase"] == [], measured


def test_the_next_window_sends_each_once_to_its_board_whatever_page_it_opens_on(measured) -> None:
    assert ["text", "move me", 555] in measured["board"], measured["board"]
    texts = [row[1] for row in measured["board"] if row[0] == "text"]
    assert sorted(texts) == sorted(set(texts)) and {"ospreyzq first, typed on", "ospreyzq second"} <= set(texts), measured["board"]
    assert [row[1] for row in measured["board"] if row[0] == "image"] == [True] and measured["picture"] == 200, measured
    assert measured["links"] == [["ospreyzq first, typed on", "ospreyzq second"]], measured["links"]


def test_a_topic_made_while_the_server_was_gone_is_on_its_map(measured) -> None:
    assert measured["map"] == [["Trunk", False], ["ospreyzq topic", True]] and measured.get("mapError") is None, measured


def test_a_private_boards_change_waits_for_its_unlock_and_goes_nowhere_else(measured) -> None:
    assert measured["shut"]["rows"] == ["space"] and measured["boardsWithSecret"] == 0, measured
    assert measured["secret"] == ["SECRETZQ plan"] and measured["opened"]["rows"] == [], measured


def test_a_private_notes_unsaved_edit_is_sealed_here_and_handed_over(measured) -> None:
    """Each under the lock of the space its note is in; before 6aa0e677 both took the stricter one, seen from All."""
    shed, plain = measured["draftIds"]
    assert sorted(measured["draftHere"]) == sorted([[f"note:{shed}", "space"], [f"note:{plain}", "vault"]]), measured
    assert measured["draft"] == ["SECRETZQ shed", "SECRETZQ edit", 0], measured


def test_nothing_is_left_to_send_twice(measured) -> None:
    assert measured["again"]["rows"] == [] and measured["again"]["pictures"] == 0, measured["again"]
    assert measured["again"]["board"] == len(measured["board"]), measured


def test_the_run_threw_nothing(measured) -> None:
    assert measured["errors"] == [], measured["errors"]
