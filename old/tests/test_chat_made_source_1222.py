"""A map or document made from a chat is not what the next answer quotes (audit 1222 A1). Fake transport."""

from __future__ import annotations

import json

import pytest

from tessellate.ai import chat_record

HARBOR = "Harbor project\nLaunch target is 14 March 2027. Harbor is the redesign of the client portal."
ASKED = "when is the Harbor launch?"


@pytest.fixture(params=["model", "none"])
def either(request, app_state):
    return request.getfixturevalue("ai_client" if request.param == "model" else "client")


def _ask(client, question, **fields):
    events = [json.loads(line) for line in client.post("/chat/stream", json={"question": question, **fields}).text.splitlines() if line.strip()]
    rows = next(e for e in events if e["type"] == "meta")["raw_results"]
    return "".join(e.get("delta") or "" for e in events if e["type"] == "answer"), [r.get("kind") or "note" for r in rows]


def _keep(client, kind, name="Atlas"):
    text = (
        f"**You:** {ASKED}\n\n**{name}:** Launch target is 14 March 2027, from your Harbor project note.\n\n"
        f"**You:** how much is the Lisbon apartment?\n\n**{name}:** 940 euro, from your Lisbon trip note."
    )
    if kind == "document":
        return client.post("/documents", json={"title": f"{ASKED}: chat", "content": f"# {ASKED}\n\n{text}\n"}).json()["id"]
    return client.post("/whiteboard/maps/from-text", json={"name": ASKED, "text": text}).json()["id"]


@pytest.mark.parametrize("kind", ["document", "map"])
@pytest.mark.parametrize("name", ["Atlas", "Study coach"])
@pytest.mark.parametrize("question", [ASKED, "what is the harbor launch?"])
def test_the_note_is_still_the_source(either, kind, name, question):
    either.post("/entries", json={"content": HARBOR})
    before = _ask(either, question)
    _keep(either, kind, name)
    assert _ask(either, question) == before
    assert before[1] == ["note"]


@pytest.mark.parametrize("kind", ["document", "map"])
def test_it_is_read_when_it_is_attached(client, kind):
    client.post("/entries", json={"content": HARBOR})
    field = "document_ids" if kind == "document" else "board_ids"
    assert "Lisbon apartment" in _ask(client, "how much is the apartment?", **{field: [_keep(client, kind)]})[0]


@pytest.mark.parametrize("question, kept", [("what is on my Harbor launch map", 1), ("open the Harbor launch chat", 1), (ASKED, 0)])
def test_it_is_read_when_it_is_asked_for(question, kept):
    made = {"content": "# Q\n\n- You: hi\n- Atlas: hello"}
    assert len(chat_record.notes_over_chats(question, [made], [{"content": HARBOR}], lambda text: "Harbor" in text)) == kept


@pytest.mark.parametrize("kind", ["document", "map"])
def test_it_is_still_a_source_when_nothing_else_holds_it(client, kind):
    client.post("/entries", json={"content": "Garden\nPlant beans."})
    _keep(client, kind)
    assert kind in _ask(client, ASKED)[1]


@pytest.mark.parametrize(
    "text, made",
    [
        ("# Q\n\n**You:** hi\n\n**Atlas:** hello", True),
        ("# Q\n\n- You: hi\n- Atlas: hello", True),
        ("# Q\n\n- You: hi\n- Dr. O'Neil: hello", True),
        ("# Interview\n\nMe: hi\nPriya: hello", False),
        ("# You: a plan\n\nBudget: 40", False),
        ("Thank you: the list\n\nJon: card", False),
        ("- You: bring the tent", False),
        ("", False),
    ],
)
def test_what_reads_as_a_chat(text, made):
    assert chat_record.holds_a_chat(text) is made
