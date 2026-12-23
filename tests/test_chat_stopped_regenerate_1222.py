"""Stopping an answer asked again puts the old one back, in its own chat (chat hunt, 2026-12-22).

Regenerate from here, then Stop: the question stood with no answer under it. With another chat opened meanwhile the old
answer was put under that chat. A run's checkpoint also wrote an empty answer over the saved one.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

AFTER = (JS_DIR / "chat-turn-after.js").read_text(encoding="utf-8")


def _stage(name: str) -> str:
    return re.search(rf"^    ((?:async )?{name}\(t\) \{{.*?^    \}}),", AFTER, re.S | re.M).group(1)


def _run(body: str) -> object:
    script = f"""const drawn = [], said = [], wrote = [];
const $ = () => ({{ appendChild: (n) => drawn.push(n) }}), toast = (m) => said.push(m), savedPersona = () => null, loadConversationList = () => {{}};
const apiJson = async (path) => (wrote.push(path), {{}});
const chatQueue = {{ live: new Map() }}, streamChatEvents = {{ heldBody: () => ({{}}) }};
const stage = {{ {_stage("empty")}, {_stage("writeCheckpoint")} }};
(async () => {{ {body} }})();"""
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_old_answer_comes_back_only_where_it_belongs():
    got = _run(
        """const t = (here, stopped) => ({ opts: { replaceLast: true, restore: "old" }, bubble: { remove() {} }, viewing: () => here, stopped });
stage.empty(t(true, true)); const a = [drawn.splice(0), said.splice(0)];
stage.empty(t(false, true)); const b = [drawn.splice(0), said.splice(0)];
stage.empty(t(true, false)); console.log(JSON.stringify([a, b, [drawn, said.length]]));"""
    )
    assert got == [[["old"], []], [[], []], [["old"], 1]]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_saved_answer_is_not_written_over_by_an_empty_one():
    got = _run(
        """const t = (text) => ({ question: "q", opts: { replaceLast: true }, toolEvents: [], sentImages: [], sentDocuments: [], sentFiles: [], sentMediaFiles: [], sentAttachments: [], sentBoards: [],
  timeline: { text: () => text, thinkingText: () => "", serialise: () => [] }, convRef: { id: 3 }, viewing: () => true });
await stage.writeCheckpoint(t("")); const none = wrote.length; await stage.writeCheckpoint(t("new words"));
console.log(JSON.stringify([none, wrote]));"""
    )
    assert got == [0, ["/conversations/3/turns/last"]]


def test_regenerate_from_here_hands_the_answer_over_to_put_back():
    """Read from source: the wiring between files, which only a browser would run end to end."""
    edit = (JS_DIR / "chat-edit.js").read_text(encoding="utf-8")
    assert "restore: bubble" in edit.split("function regenerateFrom(")[1].split("\n}\n")[0]
