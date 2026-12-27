"""What was typed or asked in a private space stays there (the security read of 2026-12-27).

Measured before the fix, a question asked in a private space with the server dead, then a switch to the default space, a
restart and the app's own unlock: thirty boxes of the default space held the private words, the chat box among them. A
real browser and a real server, killed and started again: tests/_private_words_leave_live.js.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import socket
import sys
from pathlib import Path

import pytest
from tests._app_js import JS_DIR
from tests._browsers import browser_run

ROOT = Path(__file__).resolve().parents[1]
#: Kept nowhere: the quick capture bar closes with the words handed to a note.
PASSING = {"capture-bar-input"}


@pytest.fixture(scope="module")
def measured(tmp_path_factory: pytest.TempPathFactory):
    if not shutil.which("node"):
        pytest.skip("needs node")
    data = tmp_path_factory.mktemp("private-leave")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    boxes = re.search(r"const TYPED_IDS = \[(.*?)\]", (JS_DIR / "vault-unlock.js").read_text(encoding="utf-8"), re.S)
    env = {
        **os.environ, "PYTHONPATH": str(ROOT / "src"), "TESSELLATE_NO_AUTO_INSTALL": "1", "TESSELLATE_DATA_DIR": str(data),
        "BASE": f"http://127.0.0.1:{port}", "PORT": str(port), "DATA": str(data), "ROOT": str(ROOT), "PYTHON": sys.executable,
        "SWEEPS": str(ROOT / "scratchpad" / "ui-sweeps"), "SCRATCH": str(data), "IDS": ",".join(re.findall(r'"([\w-]+)"', boxes[1])),
    }
    env.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/opt/pw-browsers")
    env["NODE_PATH"] = os.pathsep.join(filter(None, [env.get("NODE_PATH", ""), "/opt/node22/lib/node_modules"]))
    run = browser_run(["node", str(ROOT / "tests" / "_private_words_leave_live.js")], capture_output=True, text=True, env=env, timeout=280)
    if "Executable doesn't exist" in run.stderr or "Cannot find module" in run.stderr:
        pytest.skip("needs playwright and its browser")
    assert run.returncode == 0, run.stderr[-3000:]
    return json.loads(run.stdout.strip().splitlines()[-1])


def test_no_box_of_the_next_space_holds_a_private_word(measured) -> None:
    assert len(measured["typed"]) > 25, measured["typed"]  # the boxes were there to be typed in
    assert measured["left"] == [], measured


def test_nothing_private_rests_readable_in_the_browser(measured) -> None:
    assert measured["readable"] == [] and measured["readableAfter"] == [], measured


def test_the_apps_own_unlock_brings_none_of_it_into_an_ordinary_space(measured) -> None:
    assert measured["space"] == "default" and measured["unlocked"] == [], measured


def test_all_of_it_is_back_in_the_private_space(measured) -> None:
    """The question that got no answer too, beside what was being typed."""
    assert set(measured["typed"]) - PASSING <= set(measured["back"]), measured
    assert measured["chat"] == "SECRETZQ chat-input\nSECRETZQ asked", measured
