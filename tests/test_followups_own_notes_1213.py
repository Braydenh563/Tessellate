"""The owner, 2026-12-13, on Notes, Ask with no model, "what can u do?": "doesnt suggest a follow up or provide a
button to ask the suggested question". The server sent the chips (an "ask" offer); the Ask box dropped them because
a composed turn's own next questions arrived as `[]`, which `given || askOfferAsks` read as an answer. Now: a
greeting or capability answer offers questions about the notebook's own subjects, never the generic trio, and a
quoted "Try ..." in the answer is a button that asks it (`AnswerKit.askableQuotes`)."""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

import pytest

from tessellate.ai import ask_chips, composer_chips
from tessellate.entry import manager
from tests._clock import pin_clock
from tests._browsers import browser_run

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 13, 9, 0)


@pytest.fixture
def tagged(session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    for text, tags in (("Lecture on agents for week 5", ["uni"]), ("Exam timetable: databases on 12 January", ["uni"]), ("Starter fed with rye flour", ["baking"])):
        manager.create_entry(session, text, tags=tags)
    session.commit()


def _turn(client, question, **body):
    with client.stream("POST", "/chat/stream", json={"question": question, **body}) as response:
        events = [json.loads(line) for line in response.iter_lines() if line.strip()]
    text = "".join(e.get("delta", "") for e in events if e.get("type") == "answer")
    offers = [e["offer"] for e in events if e.get("type") == "offer"]
    chips = [a for o in offers for a in [*(o.get("asks") or []), *(x for also in o.get("also") or [] for x in also.get("asks") or [])]]
    return text, chips


@pytest.mark.parametrize("notes_only", [False, True])
def test_the_capability_answer_suggests_the_notebooks_own_subject(client, tagged, notes_only):
    text, chips = _turn(client, "what can u do?", notes_only=notes_only)
    assert ask_chips.lift(text) == ["What have I saved about uni?"], text
    assert chips[:2] == ["What have I saved about uni?", "What have I saved about baking?"], chips
    assert not [c for c in chips if c.lower() in composer_chips.GENERIC], chips


def test_a_first_hello_offers_the_notebooks_subjects(client, tagged):
    _text, chips = _turn(client, "hi")
    assert chips == ["What have I saved about uni?", "What have I saved about baking?"], chips


def test_a_first_thanks_stays_chip_free(client, tagged):
    assert _turn(client, "thanks")[1] == []


def test_an_empty_notebook_keeps_the_sample_line_and_no_borrowed_subject(client):
    text, chips = _turn(client, "what can you do")
    assert "Try" in text or "Say" in text
    assert not any("about uni" in c and "uni" not in text for c in chips), chips


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def drawn(tmp_path_factory: pytest.TempPathFactory):
    if not shutil.which("node"):
        pytest.skip("needs node")
    data = tmp_path_factory.mktemp("askfollow-data")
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
        run = browser_run(["node", str(ROOT / "tests" / "_ask_followups_live.js")], capture_output=True, text=True, env=node_env, timeout=240)
        if "Executable doesn't exist" in run.stderr or "Cannot find module" in run.stderr:
            pytest.skip("needs playwright and its browser")
        assert run.returncode == 0, run.stderr[-2000:]
        yield json.loads(run.stdout.strip().splitlines()[-1])
    finally:
        server.terminate()
        server.wait(timeout=10)


def test_the_ask_box_draws_the_offered_chips_keyboard_reachable(drawn):
    chips = drawn["what can u do?"]["chips"]
    assert [c["text"] for c in chips][:2] == ["What have I saved about uni?", "What have I saved about baking?"], chips
    #: "hi" follows the answer the inline button asked: that note's own chip, then a subject not asked yet.
    hello = [c["text"] for c in drawn["hi"]["chips"]]
    assert len(hello) >= 2 and "What have I saved about baking?" in hello, hello
    assert not [c for c in hello if c.lower() in composer_chips.GENERIC], hello
    assert all(c["tab"] == 0 for c in [*chips, *drawn["hi"]["chips"]]), chips


def test_the_quoted_try_is_a_button_that_asks_it(drawn):
    assert drawn["what can u do?"]["inline"] == ['"what have I saved about uni?"'], drawn["what can u do?"]
    asked, answer = drawn["clicked"]
    assert asked == "What have I saved about uni?" and "uni" in answer.lower(), drawn["clicked"]
