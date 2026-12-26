"""L-general-5504: a goal, a reminder, a bookmark, a recording and a contact are attached in Chat and read. Fake transport."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests.test_attached_note_first_1222 import _ask, either  # noqa: F401
from tests._app_js import JS_DIR
from tessellate.core.database_models_more import Recording


def _made(client, session) -> dict[str, str]:  # noqa: ANN001
    goal = client.post("/goals", json={"title": "Run a half marathon", "target_date": "2027-04-18", "items": [{"text": "Run 10k", "done": True}, {"text": "Buy shoes"}]}).json()
    reminder = client.post("/reminders", json={"text": "Renew the passport", "due_at": "2031-05-04T09:30:00Z", "description": "Take two photos"}).json()
    bookmark = client.post("/bookmarks", json={"url": "https://example.com/kiln", "title": "Kiln guide", "note": "Fire at 1060 degrees"}).json()
    contact = client.post("/contacts", json={"name": "Marek Nowak", "details": [{"kind": "phone", "label": "", "value": "555 0142"}]}).json()
    row = Recording(title="Site call", filename="a.webm", state="saved", segments='[{"start": 0, "end": 1, "text": "The scaffolding comes down on Friday"}]')
    session.add(row)
    session.commit()
    recording = row.id
    return {"goal": f"goal:{goal['id']}", "reminder": f"reminder:{reminder['id']}", "bookmark": f"bookmark:{bookmark['id']}",
            "recording": f"recording:{recording}", "contact": f"contact:{contact.get('id') or contact['contact']['id']}"}


HOLDS = {
    "goal": ("how far is it", ["1 of 2 steps done", "[x] Run 10k", "[ ] Buy shoes", "18 April 2027"], "1 of 2 steps done"),
    "reminder": ("when is it due", ["Not done. Due 4 May 2031", "Take two photos"], "Due 4 May 2031"),
    "bookmark": ("summarise this", ["Kiln guide", "1060 degrees"], "1060 degrees"),
    "recording": ("when does the scaffolding come down", ["scaffolding comes down on Friday"], "Friday"),
    "contact": ("what is their number", ["Marek Nowak", "555 0142"], "555 0142"),
}


@pytest.mark.parametrize("kind", HOLDS)
def test_the_answer_reads_the_thing_attached(client, session, kind):
    from tessellate.api import chat_items

    refs = _made(client, session)
    question, words, answer = HOLDS[kind]
    [row] = chat_items.attached(session, [refs[kind], refs[kind]])
    assert row["attached"] and row["kind"] == kind and all(word in row["content"] for word in words), row["content"]
    said, _, _ = _ask(client, question, thing_refs=[refs[kind]])
    assert answer in said, said


def test_when_is_it_due_is_of_the_document_attached_not_the_fortnight(client):
    """The sibling: the agenda's reader answered with a document attached too."""
    doc = client.post("/documents", json={"title": "Passport", "content": "Renew the passport. Due 4 May 2031 at 09:30."}).json()["id"]
    assert "4 May 2031" in _ask(client, "when is it due", document_ids=[doc])[0]


def test_a_model_is_given_every_one(ai_client, session, fake_ollama):
    refs = _made(ai_client, session)
    _ask(ai_client, "sum these up", use_tools=False, thing_refs=[refs[k] for k in ("goal", "reminder", "recording", "contact")])
    sent = str(fake_ollama.chat_calls)
    for kind in ("goal", "reminder", "recording", "contact"):
        assert HOLDS[kind][1][0] in sent


def test_a_saved_message_draws_its_cards_and_drops_one_that_is_gone(client, session):
    refs = _made(client, session)
    chat = client.post("/conversations", json={"question": "and these?", "answer": "yes", "thing_refs": [refs["goal"], refs["contact"], "bookmark:9999"]}).json()
    first = client.get(f"/conversations/{chat['id']}").json()["messages"][0]
    assert [(c["kind"], c["name"]) for c in first["attachments"]] == [("goal", "Run a half marathon"), ("contact", "Marek Nowak")]
    client.delete(f"/goals/{refs['goal'].split(':')[1]}")
    first = client.get(f"/conversations/{chat['id']}").json()["messages"][0]
    assert [c["kind"] for c in first["attachments"]] == ["contact"]


def test_a_ref_of_no_such_kind_is_refused(client):
    refused = client.post("/chat/stream", json={"question": "hi", "thing_refs": ["password:1"]})
    assert refused.status_code == 422


def test_two_goals_attached_are_both_said(client, session):
    refs = _made(client, session)
    other = client.post("/goals", json={"title": "Read more", "items": [{"text": "Pick a book"}]}).json()["id"]
    said, _, _ = _ask(client, "how far are these", thing_refs=[refs["goal"], f"goal:{other}", refs["contact"]])
    assert "1 of 2 steps done" in said and "**Read more**: 0 of 1 steps done" in said


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_page_sends_and_resends_each_by_its_kind():
    """Maps by number and the rest as "goal:3", from what is held and again from a saved question's cards."""
    kit = (JS_DIR / "answer-kit.js").read_text(encoding="utf-8").split("streamChatEvents.heldBody = ")[1].split("\n  };\n")[0]
    edit = (JS_DIR / "chat-edit.js").read_text(encoding="utf-8").split("questionForBubble.carried = ")[1].split("\n};\n")[0]
    cards = '[{kind:"goal",id:3},{kind:"map",id:4},{kind:"document",id:5},{kind:"contact",id:6}]'
    script = f"const held = {kit}\n}};\nconst carried = {edit}\n}};\nconst c = carried({{attachments: {cards}}});\nconsole.log(JSON.stringify([held(c.boardIds), c.documentIds, held([])]));"
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    assert json.loads(done.stdout) == [{"board_ids": [4], "thing_refs": ["goal:3", "contact:6"]}, [5], {}]
