"""Source text: the redraw needs a page, so its function is run as it stands in the file with the page stood in for.

An answer hidden while private things are locked, as the open chat draws it (L-general-8440).
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PASSWORD = "correct horse"
WORDS = "The spare key hangs behind the blue gate under the third ivy pot."


def test_a_hidden_answer_says_it_is_shut_and_an_open_one_does_not(client):
    client.headers["X-Auth-Token"] = client.post("/auth/setup", json={"password": PASSWORD}).json()["token"]
    space = client.post("/spaces", json={"name": "Shed", "is_private": True}).json()["id"]
    client.post("/private-spaces/unlock", json={"secret": PASSWORD})
    note = client.post("/entries", json={"content": WORDS}).json()["id"]
    chat = client.post("/conversations", json={"question": "where is it", "answer": WORDS, "raw_results": [{"id": note}]}).json()["id"]
    moved = client.post(f"/spaces/{space}/move-notes", json={"ids": [note]})
    assert moved.status_code == 200

    def reply():
        return client.get(f"/conversations/{chat}").json()["messages"][1]

    opened = reply()
    assert opened["content"] == WORDS and "shut" not in opened
    client.post("/private-spaces/lock")
    hidden = reply()
    assert hidden["shut"] is True and "blue gate" not in json.dumps(hidden)


DRIVER = """
const log = [];
const row = (role, text, own) => ({ role, text, dataset: own ? { private: "1" } : {}, hiddenAt: null,
  classList: { add: () => log.push("hid " + text) }, replaceWith(next) { rows[rows.indexOf(this)] = rows.pop(), log.push("swapped " + text); next.at = 1; } });
let rows = [row("user", "q1"), row("assistant", "ordinary"), row("user", "q2"), row("assistant", "secret words", true)];
const box = { querySelectorAll: (sel) => (sel.includes("private") ? rows.filter((r) => r.dataset.private) : [...rows]), get lastElementChild() { return rows[rows.length - 1]; } };
const title = {};
const $ = (id) => (id === "chat-title" ? title : box);
let chatConv = { id: 5, turns: [{ answer: "ordinary" }, { answer: "line" }] };
const loadConversationList = () => {}, lazyScript = () => Promise.resolve(), stampChatTimes = () => {};
const apiJson = async () => (log.push("read"), { title: "Chat with a private answer", messages: [
  { role: "user", content: "q1" }, { role: "assistant", content: "ordinary" }, { role: "user", content: "q2" }, { role: "assistant", content: "hidden line", shut: true }] });
function replaySavedAssistantMessage(message, question) { rows.push(row("assistant", message.content)); chatConv.turns.push({ question, answer: message.content }); }
AGAIN
replaySavedAssistantMessage.again({ type: "private-spaces-closed" }).then(() => console.log(JSON.stringify({ log, rows: rows.map((r) => r.text), turns: chatConv.turns, title: title.textContent })));
"""


def test_a_lock_hides_the_answer_on_screen_before_anything_is_read_and_leaves_the_rest():
    """Source text: the function is run as it stands in the file, with the page stood in for."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    js = (ROOT / "frontend/js/chat-list.js").read_text(encoding="utf-8")
    again = re.search(r"^replaySavedAssistantMessage\.again = .*?^\};", js, re.S | re.M).group(0)
    ran = subprocess.run([node, "-e", DRIVER.replace("AGAIN", again)], capture_output=True, text=True, timeout=30)
    assert ran.returncode == 0, ran.stderr
    out = json.loads(ran.stdout)
    assert out["log"][:2] == ["hid secret words", "read"]
    assert out["rows"] == ["q1", "ordinary", "q2", "hidden line"]
    assert out["turns"] == [{"answer": "ordinary"}, {"question": "q2", "answer": "hidden line"}]
    assert out["title"] == "Chat with a private answer"


def test_a_hidden_answer_of_the_ask_box_says_it_is_shut_too(client):
    client.headers["X-Auth-Token"] = client.post("/auth/setup", json={"password": PASSWORD}).json()["token"]
    space = client.post("/spaces", json={"name": "Shed", "is_private": True}).json()["id"]
    client.post("/private-spaces/unlock", json={"secret": PASSWORD})
    note = client.post("/entries", json={"content": WORDS}).json()["id"]
    with client.stream("POST", "/chat/stream", json={"question": "what do my notes say about the blue gate?", "notes_only": True}) as asked:
        said = asked.read().decode()
    assert "blue gate" in said
    turn = client.get("/ask-history").json()["turns"][0]["id"]
    plain = client.get(f"/ask-history/{turn}").json()
    assert (plain["private"], plain["shut"]) == (False, False)
    moved = client.post(f"/spaces/{space}/move-notes", json={"ids": [note]})
    assert moved.status_code == 200
    opened = client.get(f"/ask-history/{turn}").json()
    assert (opened["private"], opened["shut"]) == (True, False)
    client.post("/private-spaces/lock")
    hidden = client.get(f"/ask-history/{turn}").json()
    assert (hidden["private"], hidden["shut"]) == (True, True) and "ivy pot" not in json.dumps(hidden)
    js = (ROOT / "frontend/js/ask-history.js").read_text(encoding="utf-8")
    assert "if (turn.shut) answerBox.append(smallButton(" in js and "addEventListener(moved, askHistoryLockMoved)" in js
