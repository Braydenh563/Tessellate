"""A private space's words, changed while the server is dead, never reach the default space or rest under the vault's
key (L-general-6552, the security read of 2026-12-27). A real browser and a real server, killed and started again:
tests/_held_private_live.js.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path

import pytest
from tests._browsers import browser_run

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def measured(tmp_path_factory: pytest.TempPathFactory):
    if not shutil.which("node"):
        pytest.skip("needs node")
    data = tmp_path_factory.mktemp("held-private")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {
        **os.environ, "PYTHONPATH": str(ROOT / "src"), "TESSELLATE_NO_AUTO_INSTALL": "1", "TESSELLATE_DATA_DIR": str(data),
        "BASE": f"http://127.0.0.1:{port}", "PORT": str(port), "DATA": str(data), "ROOT": str(ROOT), "PYTHON": sys.executable,
        "SWEEPS": str(ROOT / "scratchpad" / "ui-sweeps"), "SCRATCH": str(data),
    }
    env.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/opt/pw-browsers")
    env["NODE_PATH"] = os.pathsep.join(filter(None, [env.get("NODE_PATH", ""), "/opt/node22/lib/node_modules"]))
    run = browser_run(["node", str(ROOT / "tests" / "_held_private_live.js")], capture_output=True, text=True, env=env, timeout=280)
    if "Executable doesn't exist" in run.stderr or "Cannot find module" in run.stderr:
        pytest.skip("needs playwright and its browser")
    assert run.returncode == 0, run.stderr[-3000:]
    return json.loads(run.stdout.strip().splitlines()[-1])


def test_nothing_private_rests_readable_in_the_browser(measured) -> None:
    assert measured["held"]["readable"] == [] and measured["shut"]["readable"] == [], measured


def test_each_held_change_is_sealed_under_its_own_space(measured) -> None:
    """Medium 3 and 4: the three private board changes and both notes under the private key, the plain box under the
    vault's, though every board change was made in All and the keys were first fetched with the private spaces shut."""
    assert measured["held"]["board"] == ["space", "space", "space", "vault"], measured["held"]
    assert measured["held"]["notes"] == ["space", "space"], measured["held"]


def test_with_the_private_spaces_shut_no_private_word_reaches_the_database_readable(measured) -> None:
    """High 1: a 404 read as deleted made a copy in the default space, in plain text."""
    assert measured["shutDatabase"] == [], measured


def test_with_the_private_spaces_shut_the_rest_is_sent_and_nothing_private_is_dropped(measured) -> None:
    """High 2 and medium 3: the plain change lands without a private unlock; the private ones wait."""
    assert measured["shutPlain"] == "plain box edited", measured
    assert measured["shut"]["board"] == ["space", "space", "space"], measured["shut"]
    assert measured["shut"]["notes"] == ["space", "space"], measured["shut"]


def test_the_private_unlock_sends_each_change_to_its_own_space(measured) -> None:
    assert measured["open"]["board"] == [] and measured["open"]["notes"] == [], measured["open"]
    assert "SECRET-default-edit" in measured["openDefault"], measured
    assert measured["openBoard"] == ["SECRET-board-edit", "SECRET-board-new"], measured
    assert {"SECRET-note-edit", "SECRET-note-new"} <= set(measured["openNotes"]), measured
    assert measured["openDatabase"] == [], measured


def test_the_run_threw_nothing(measured) -> None:
    assert measured["errors"] == [], measured["errors"]
