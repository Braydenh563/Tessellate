"""The answer reads and cites every kind of record, not only notes.

The owner, 2026-12-13: "make sure the ai and composer can properly reference
and see the new matching records as well even if they arent notes and properly
use them in a good way."

Before (measured, "glacier survey" over a note, a document, a board and a
recording): the model's prompt never held the recording; the agent's prompt
called the document "(note id 1)", the id of a different note; a model's [n]
for the document or the board grounded to nothing; and the composer said
"You wrote “...”" for the document's words and "Your Glacier survey wall note
has (empty: no nodes yet)" for the board. Fake transport, fixed clock."""

from __future__ import annotations

import datetime as dt
import json
import re

import pytest

from tests._clock import pin_clock
from tests.test_ask_owner_1213 import _ask
from tests.test_records_all_kinds_1213 import _seed_item

NOW = dt.datetime(2026, 12, 13, 10, 0)


def _chat(client, question: str) -> dict:
    """A Chat turn (the agent), its events by type."""
    events: dict[str, list] = {}
    with client.stream("POST", "/chat/stream", json={"question": question, "history": []}) as response:
        assert response.status_code == 200
        for line in response.iter_lines():
            if line.strip():
                event = json.loads(line)
                events.setdefault(event["type"], []).append(event)
    events["text"] = "".join(e.get("delta", "") for e in events.get("answer", []))
    return events


def _seed(client, session) -> dict:
    ids = {"note": client.post("/entries", json={"content": "Glacier walk with the survey team was cold."}).json()["id"]}
    client.post("/entries", json={"content": "Met Sam for coffee and talked about the garden."})
    ids["doc"] = client.post("/documents", json={"title": "Glacier survey report", "content": "The glacier survey measured the moraine retreat of forty metres."}).json()["id"]
    ids["board"] = client.post("/whiteboard/boards", json={"name": "Glacier survey wall", "type": "board"}).json()["id"]
    made = client.post("/whiteboard/objects", json={"kind": "text", "board_id": ids["board"], "x": 0, "y": 0, "z": 0, "width": 160, "height": 100,
                                                     "data": {"content": "Stake line photos due Friday", "sticky": True}})
    assert made.status_code in (200, 201), made.text
    ids["recording"] = _seed_item(session, "recording", ids["note"])
    return ids


def _numbers(prompt: str, titles: list[str]) -> dict[str, int]:
    """Each title's number in the prompt's numbered list."""
    found, current = {}, None
    for line in prompt.splitlines():
        if at := re.match(r"(\d+)\.", line):
            current = int(at.group(1))
        for title in titles:
            if title in line and title not in found and current is not None:
                found[title] = current
    return found


def _cited(out: dict) -> set[tuple]:
    return {(r.get("kind") or "note", r["note_id"], r.get("kind_source")) for g in out.get("grounding", []) for r in g["sentences"]}


TITLES = ["Glacier walk", "Glacier survey report", "Glacier survey wall", "Glacier survey call"]


@pytest.fixture
def model(ai_client, fake_ollama, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    return ai_client, fake_ollama, _seed(ai_client, session)


def _asked(fake) -> str:
    """The prompt text that carried the question, with tools (the agent) or without (the librarian)."""
    rounds = [*fake.tool_rounds, *fake.chat_calls]
    return next(m["content"] for msgs in reversed(rounds) for m in msgs if m["role"] == "user" and "glacier survey" in m["content"].lower())


@pytest.mark.parametrize("tools", [True, False])
def test_the_model_reads_each_kind_by_its_kind_and_title(model, tools):
    client, fake, _ids = model
    fake.supports_tools = tools
    _ask(client, "glacier survey")
    prompt = _asked(fake)
    for said in ("[Document]", "Glacier survey report", "forty metres", "[Board]", "Glacier survey wall", "Stake line photos",
                 "[Recording]", "Glacier survey call", "the moraine is moving"):
        assert said in prompt, (said, prompt)
    #: Fenced as what it is: a recording is not "note".
    assert "<<<data recording" in prompt and "<<<data document" in prompt and "<<<data board" in prompt, prompt


def test_a_model_citation_of_a_document_a_board_and_a_recording_opens_each(model):
    client, fake, ids = model
    _ask(client, "glacier survey")
    n = _numbers(_asked(fake), TITLES)
    fake.librarian_reply = (f"The survey measured forty metres of moraine retreat [{n['Glacier survey report']}]. "
                            f"Stake line photos are due Friday [{n['Glacier survey wall']}]. "
                            f"On the call you heard the moraine is moving [{n['Glacier survey call']}].")
    cited = _cited(_ask(client, "glacier survey"))
    assert ("document", ids["doc"], None) in cited, cited
    assert ("board", ids["board"], None) in cited, cited
    assert ("recording", ids["recording"], "recordings") in cited, cited
    #: Document 1 and recording 1 are never note 1.
    assert ("note", ids["note"], None) not in cited, cited


def test_the_agent_names_a_document_by_its_own_id_and_kind(model):
    client, fake, ids = model
    _chat(client, "glacier survey")
    prompt = _asked(fake)
    assert f"(note id {ids['doc']}) [Document]" not in prompt, prompt
    assert f"(document id {ids['doc']})" in prompt, prompt
    assert "[Recording]" in prompt and "Glacier survey call" in prompt, prompt


def test_a_chat_citation_of_a_document_and_a_board_opens_each(model):
    client, fake, ids = model
    _chat(client, "glacier survey")
    n = _numbers(_asked(fake), TITLES)
    fake.librarian_reply = (f"The survey measured forty metres of moraine retreat [{n['Glacier survey report']}]. "
                            f"Stake line photos are due Friday [{n['Glacier survey wall']}].")
    cited = _cited(_chat(client, "glacier survey"))
    assert {("document", ids["doc"], None), ("board", ids["board"], None)} <= cited, cited


def test_the_composer_names_each_record_by_its_kind(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    ids = _seed(client, session)
    out = _ask(client, "what do I know about glacier survey")
    text = out["text"]
    #: Each named by its kind, its name a link that opens it.
    assert f"Your document [**Glacier survey report**](#/docs/{ids['doc']})" in text, text
    assert f"Your board [**Glacier survey wall**](#/library/board/{ids['board']})" in text, text
    assert f"Your recording [**Glacier survey call**](#/library/recording/{ids['recording']})" in text, text
    assert "Glacier survey wall note" not in text and "(empty" not in text, text
    #: "You wrote" is for the person's own notes, never a document's words.
    assert "You wrote “The glacier survey" not in text, text
    cited = _cited(out)
    for want in (("note", ids["note"], None), ("document", ids["doc"], None), ("board", ids["board"], None),
                 ("recording", ids["recording"], "recordings")):
        assert want in cited, (want, cited)


def test_an_empty_board_is_said_as_empty_not_quoted(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    client.post("/entries", json={"content": "Ridge hike was windy."})
    client.post("/whiteboard/boards", json={"name": "Ridge hike plan", "type": "board"})
    text = _ask(client, "what do I know about ridge hike")["text"]
    assert "(empty" not in text and "Ridge hike plan note" not in text, text


def test_a_cited_recording_is_never_read_as_the_note_of_its_number():
    """The closing line and the related row read cited notes by id: recording 1 is not note 1."""
    from tessellate.api.chat_cited import _cited_ids

    rows = [{"note_id": 1, "kind": "recording", "kind_source": "recordings"}, {"note_id": 2, "kind": "note"}, {"note_id": 3, "kind": "document"}]
    assert _cited_ids({"grounding": rows}) == [("entry", 2), ("document", 3)]
