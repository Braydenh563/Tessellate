"""A card that was answered stops asking, on the Ask page too, and a typed undo
stays in the thread (2026-12-22 audits a1, b1, c1)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tessellate.ai import composer_replies
from tests._app_js import frontend_text
from tests.test_act_card_reopen import _acts, _parked, _press, _put, _turn

needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

LABELS = ("Move the note “Boiler. Confirm the date” to the bin", "Remind you on Monday at 9am: Confirm the flight", "Rename “A” to “B”")


def _node(script: str):
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr[-1500:]
    return json.loads(done.stdout)


def _settle_source() -> str:
    source = frontend_text("answer-kit.js")
    return source[source.index("const ASKS_CONFIRM"):source.index("//: The turn is saved: what waited goes out")]


HARNESS = """
const NodeFilter = { SHOW_TEXT: 4 };
const document = { createTreeWalker: (root) => { let i = -1; return { nextNode() { i += 1; return i < root.nodes.length; }, get currentNode() { return root.nodes[i]; } }; } };
const chatConv = { id: 1, turns: [] }, sent = [];
const apiJson = (url) => { sent.push(url); return Promise.resolve(); }, toast = () => {};
function chatHistoryToSend() {}
"""


@needs_node
def test_every_way_of_asking_goes_and_what_was_asked_stays():
    lines = [(t.format(label=label), label) for voice in composer_replies.CONFIRM.values() for t in voice for label in LABELS]
    lines += [(f"You already have {label}. Add another? Confirm below and I'll add it.", label) for label in LABELS]
    left = _node(HARNESS + _settle_source() + f"""
process.stdout.write(JSON.stringify({json.dumps([line for line, _ in lines])}.map((data) => {{ const node = {{ data }}; askSettled({{ nodes: [node] }}); return node.data; }})));""")
    for (line, label), said in zip(lines, left, strict=True):
        assert label in said, line
        rest = said.replace(label, "")
        assert "Confirm" not in rest and "Cancel" not in rest and "Add another" not in rest, said


@needs_node
def test_a_card_on_the_ask_page_settles_with_no_thread_to_save_to():
    said = _node(HARNESS + _settle_source() + """
const answer = { nodes: [{ data: "Ready. Pin the note. Confirm or Cancel below." }] };
const card = { closest: (sel) => (sel.includes("#chat-results") ? answer : null) };
chatHistoryToSend.settle(card, { act_slot: 0, label: "Pin the note" }, "cancelled");
chatHistoryToSend.settle(card, { act_slot: 0, label: "Pin the note" }, "done", { made: { note_ids: [1] } });
process.stdout.write(JSON.stringify([answer.nodes[0].data, sent]));""")
    assert said == ["Ready. Pin the note.", []]


def _typed(undo: bool, conv: int | None, fails: bool = False) -> dict:
    source = frontend_text("chat-undo.js")
    body = re.search(r"^async function chatHistoryTyped\(.*?^\}\n", source, re.S | re.M).group(0)
    body += re.search(r"^function chatPut\(.*?^\}\n", source, re.S | re.M).group(0)
    return _node(f"""
const action = {{ label: "Pin the note “Boiler”" }};
const undoStack = {'[action]' if undo else '[]'}, redoStack = {'[]' if undo else '[action]'};
const chatConv = {{ id: {json.dumps(conv)}, turns: [] }}, sent = [], toasts = [], opened = [];
const surfaceHistory = () => null, toast = (t) => toasts.push(t);
const move = (from, to) => async () => {{ if (!{json.dumps(fails)}) to.push(from.pop()); }};
const performUndo = move(undoStack, redoStack), performRedo = move(redoStack, undoStack);
const apiJson = async (url, o) => sent.push([url, JSON.parse(o.body)]), openConversation = async (id) => opened.push(id);
const document = {{ getElementById: () => null }};
{body}
chatHistoryTyped({json.dumps(undo)}, {json.dumps("undo that" if undo else "redo")}).then(() => process.stdout.write(JSON.stringify({{ sent, toasts, opened }})));
""")


@needs_node
def test_a_typed_undo_stays_in_the_thread_and_says_what_was_taken_back():
    said = _typed(True, 4)
    assert said["sent"] == [["/conversations/4/turns", {"question": "undo that", "answer": "Taken back: pin the note “Boiler”."}]]
    assert said["opened"] == [4]
    assert _typed(False, 4)["sent"][0][1]["answer"] == "Done again: pin the note “Boiler”."


@needs_node
def test_an_undo_that_failed_or_has_no_chat_claims_nothing():
    assert _typed(True, 4, fails=True)["sent"] == []
    assert _typed(True, None)["sent"] == []


def test_a_redone_card_reads_done_and_offers_no_stale_undo(client):
    key = _parked()
    cid = _turn(client, consent_id=key, label="Pin the dentist note")
    _press(client, key)
    said = {"consent_id": key, "label": "Pin the dentist note"}
    for outcome in ("done", "undone", "done"):
        assert _put(client, cid, outcome=outcome, **said).status_code == 200
    card = _acts(client, cid)[0]
    assert card["state"] == "done" and not card.get("undo")
    assert _put(client, cid, outcome="cancelled", **said).status_code == 409


@needs_node
def test_an_answer_with_a_card_is_not_offered_a_second_reminder():
    source = frontend_text("chat-turn.js")
    offer = source[source.index("async function offerReminder"):source.index("//: The turn is saved") if "//: The turn is saved" in source else None]
    offer = offer[:offer.index("found = read?.suggestion")]
    asked = _node("const asked = []; const apiJson = async (url) => { asked.push(url); return {}; };\n" + offer + """} catch {} }
const bubble = (card) => ({ querySelector: (sel) => (sel === ".tool-confirm" && card ? {} : null) });
(async () => { await offerReminder(bubble(true), "schedule lunch on Thursday at 1pm"); await offerReminder(bubble(false), "I need to ring Sam tomorrow");
process.stdout.write(JSON.stringify(asked)); })();""")
    assert asked == ["/reminders/suggest"]
