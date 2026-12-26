"""Source text: the doors (menu, palette, slash) are wiring a test cannot press; the words are run in node.

Copy chat and Save chat (L-chat-3658): from the stored turns, with thinking and sources."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR, app_js_text

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")

MESSAGES = [
    {"role": "user", "content": "What is the code?", "at": "2026-12-26T10:00:00+00:00", "attachments": [{"name": "Gate note"}]},
    {
        "role": "assistant", "content": "```\n1234\n```\n| a |\n|---|", "at": "2026-12-26T10:00:05+00:00",
        "thinking": "Look.\nThen answer.", "stats": {"model": "tiny-7b"}, "stopped": True, "tools": [{"label": "Searched notes", "ok": True}],
    },
    {"role": "user", "content": "Again"},
    {"role": "assistant", "content": "No.", "by": {"composed": True}},
]

HARNESS = """
const vm = require("vm");
const fs = require("fs");
const given = JSON.parse(fs.readFileSync(0, "utf8"));
const scope = vm.createContext({ chatCopyDoor: {}, prefs: { get: () => null } });
vm.runInContext("var window = globalThis;", scope);
vm.runInContext(fs.readFileSync(given.names, "utf8"), scope);
vm.runInContext(fs.readFileSync(given.path, "utf8"), scope);
const run = scope.chatCopyDoor.open;
const rows = [{ label: "Gate note", snippet: "The code is 1234" }];
const sourcesOf = (m) => (m.content.startsWith("```") ? rows : []);
const base = { title: "Gate", assistant: "Atlas", sourcesOf, thinking: true, sources: true, format: "md" };
const memory = run.fromMemory([{ question: "q", answer: "a", kept: { thinking: "t", at: "2026-12-26T10:00:00Z" }, cards: [{ name: "f.pdf" }] }]);
console.log(JSON.stringify({
  md: run.text(given.messages, base),
  off: run.text(given.messages, { ...base, thinking: false, sources: false }),
  text: run.text(given.messages, { ...base, format: "text", isPrivate: true }),
  memory: run.text(memory, base),
}));
"""


@pytest.fixture(scope="module")
def out():
    given = {"path": str(JS_DIR / "chat-copy.js"), "names": str(JS_DIR / "names.js"), "messages": MESSAGES}
    done = subprocess.run(["node", "-e", HARNESS], input=json.dumps(given), capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_every_turn_in_order_with_who_thinking_tools_sources(out):
    md = out["md"]
    order = ["# Gate", "## You, 2026-12-", "What is the code?", "Attached: Gate note", "## Atlas (tiny-7b)", "> **Thinking**", "> Then answer.",
             "Tool: Searched notes", "```\n1234\n```\n| a |\n|---|", "Stopped before it finished", "**Sources**", '1. Gate note: "The code is 1234"',
             "Again", "## Atlas (without a model)", "No.", "Some answers have no thinking kept", "Some answers have no sources"]
    at = [md.index(part) for part in order]
    assert at == sorted(at)


def test_thinking_and_sources_are_each_a_choice(out):
    assert "Thinking" not in out["off"] and "Sources" not in out["off"] and "1234" in out["off"]


def test_plain_text_marks_blocks_without_markdown_and_says_private(out):
    text = out["text"]
    assert "##" not in text and "**" not in text and "Thinking:\n    Look." in text and "End of thinking." in text
    assert "From a private chat." in text and "(Stopped before it finished.)" in text


def test_a_private_chat_is_built_from_what_is_in_memory(out):
    memory = out["memory"]
    assert "> t" in memory and "Attached: f.pdf" in memory and "a" in memory


def test_every_door_opens_the_one_dialog_and_reads_the_stored_chat():
    js = app_js_text()
    assert 'chatCopyDoor("copy")' in js and 'chatCopyDoor("save")' in js
    copy = (JS_DIR / "chat-copy.js").read_text(encoding="utf-8")
    assert "/conversations/${chatConv.id}" in copy and "chat-messages" not in copy
    assert "saveFile(saveFile.picture.name(" in copy
    #: Typed /copy and /save never reach the model.
    assert "return chatCopyDoor(copyVerb)" in js


def test_the_slash_commands_and_the_guide_name_it(client):
    names = [c["name"] for c in client.get("/chat/commands").json()["commands"]]
    assert {"copy", "save"} <= set(names)
    from tessellate.ai import help_chat

    topic = next(t for t in help_chat.HELP_TOPICS if t["id"] == "copy-save-chat")
    assert "/copy" in topic["body"] and "Include thinking" in topic["body"]
