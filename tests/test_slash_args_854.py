"""Source text: part of this file reads the lazy bundle's names, because the popup is measured in a browser that may be missing. L-chat-854: once a slash command is chosen, the "/" popup becomes an argument helper: tappable chips and one line saying how
the command will be read (the owner, 2026-12-19: slash arguments want helper chips and a live preview).

The server half (`ai/slash_args.py`, `GET /chat/commands/args`) is asserted here; the popup is measured in the browser by
`tests/_slash_args_live.js`."""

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

from tessellate.ai import slash, slash_args
from tessellate.entry import manager
from tests._browsers import browser_run

ROOT = Path(__file__).resolve().parents[1]


def test_every_command_with_chips_is_a_real_command():
    names = {c["name"] for c in slash.catalogue()}
    assert set(slash_args.ARGS) <= names, set(slash_args.ARGS) - names


def test_the_route_names_chips_for_dates_numbers_and_week(client):
    args = client.get("/chat/commands/args").json()["args"]
    assert [c["value"] for c in args["made"]["chips"]][:3] == ["today", "yesterday", "this week"]
    assert "last week" in [c["value"] for c in args["made"]["chips"]]
    assert [c["value"] for c in args["recent"]["chips"]] == ["3", "5", "10", "20"]
    assert [c["value"] for c in args["oldest"]["chips"]] == ["3", "5", "10"]
    assert [c["value"] for c in args["due"]["chips"]] == ["week"]
    assert "find" not in args and "tags" not in args and "today" not in args  # nothing to choose: no chips


def test_count_chips_are_the_persons_own_tags_and_categories(client, session):
    manager.create_entry(session, "Golf after work", "Sport", ["golf", "outdoors"])
    manager.create_entry(session, "Golf lesson", "Sport", ["golf"])
    session.commit()
    chips = client.get("/chat/commands/args").json()["args"]["count"]["chips"]
    assert {"value": "golf", "hint": "tag"} in chips
    assert {"value": "Sport", "hint": "category"} in chips
    assert chips[0]["value"] == "golf"  # most used first


def test_every_reading_says_where_the_typed_words_go():
    for name, spec in slash_args.ARGS.items():
        assert "{arg}" in spec["reading"] and spec["empty"], name


NODE = shutil.which("node")


@pytest.fixture(scope="module")
def live(tmp_path_factory: pytest.TempPathFactory) -> dict:
    data = tmp_path_factory.mktemp("slashargs-data")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "TESSELLATE_NO_AUTO_INSTALL": "1", "TESSELLATE_DATA_DIR": str(data)}
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "tessellate.api.app:create_app", "--factory", "--port", str(port)],
        env=env, stdout=(data / "server.log").open("w"), stderr=subprocess.STDOUT,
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
        run = browser_run([NODE, str(ROOT / "tests" / "_slash_args_live.js")], capture_output=True, text=True, env=node_env, timeout=240)
        if "Executable doesn't exist" in run.stderr or "Cannot find module" in run.stderr:
            pytest.skip("needs playwright and its browser")
        assert run.returncode == 0, run.stderr[-2000:]
        return json.loads(run.stdout.strip().splitlines()[-1])
    finally:
        server.terminate()
        server.wait(timeout=20)


needs_node = pytest.mark.skipif(not NODE, reason="needs node")


@needs_node
def test_choosing_a_command_offers_its_chips_and_a_reading_line(live):
    made = live["made"]
    assert made["chips"] == ["today", "yesterday", "this week", "last week", "last month"]
    assert made["line"] == "Say a day or a span, like yesterday or last week."
    assert live["madeYesterday"]["input"] == "/made yesterday" and live["madeYesterday"]["line"] == "Notes made yesterday."
    assert live["madeYesterday"]["pressed"] == ["yesterday"]
    assert live["typedOn"] == "Notes made yesterday x."  # the line follows what is typed
    assert live["recent"]["chips"] == ["3", "5", "10", "20"] and live["due"]["chips"] == ["week"]
    assert "#golf" in live["count"]["hints"] and "Sport" in live["count"]["hints"]


@needs_node
def test_the_helper_never_covers_send_and_goes_when_the_box_is_cleared(live):
    for key in ("made", "recent", "due", "count"):
        assert live[key]["box"]["bottom"] <= live[key]["send"]["top"], key
        assert live[key]["overflow"] == 0, key
    assert live["clearedBox"] is None


@needs_node
def test_the_keyboard_picks_a_chip_and_escape_closes_the_helper(live):
    assert "slash-args-chip" in live["focusOnChip"]
    assert live["keyboardPick"] == "/made yesterday"
    assert live["afterEscape"] is None and live["focusAfterEscape"] == "chat-input"


@needs_node
def test_a_command_with_nothing_to_choose_shows_no_helper(live):
    assert live["find"] is None


def test_the_helper_is_a_lazy_bundle_the_chosen_command_asks_for():
    entries = (ROOT / "frontend" / "js" / "lazy-entries.js").read_text(encoding="utf-8")
    assert '"/css/slash-args-lazy.css", "/js/slash-args.js"' in entries
    editor = (ROOT / "frontend" / "js" / "editor.js").read_text(encoding="utf-8")
    assert 'ensureModule("slashArgs").then(() => ensureModule.slashArgs(boxId, name))' in editor


def test_the_guide_names_the_chips():
    from tessellate.ai import help_topics_more as topics

    body = next(t for t in topics.MORE_TOPICS if t["id"] == "slash-commands")["body"]
    assert "chips for its values" in body
