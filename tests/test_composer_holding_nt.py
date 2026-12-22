"""Lane NT (the owner, 2026-12-13, model off): "notes with a table" was answered "You have two notes about table.",
counting a document as a note, naming neither item as a link, opening a line on "It has four sections" with no
antecedent, and reading "table" as a topic. A structural ask ("notes with a table, checklist, picture, code,
link") is a content filter: the notes and documents that hold one, each linked, counted by kind, model or none
(CHAT_PLAN decision 75). Fixed clock."""

from __future__ import annotations

import datetime as dt
import re
from types import SimpleNamespace

import pytest

from tessellate.ai import composer_digest_members, composer_holding
from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import _chat

DOC = ("# Introduction\n\nThis document tests markdown rendering with a table.\n\n| Name | Value |\n| --- | --- |\n| a | 1 |\n\n"
       "## Adding More Content\n\nMore text.\n\n## Conclusion\n\nDone.\n\n## Checklist\n\n- [ ] one\n- [x] two\n")


@pytest.fixture(params=["none", "model"])
def chat(request, session, monkeypatch):
    pin_clock(monkeypatch, dt.datetime(2026, 12, 13, 10, 0))
    if request.param == "model":
        request.getfixturevalue("fake_ollama")
        request.getfixturevalue("fake_embeddings")
        client = request.getfixturevalue("ai_client")
    else:
        client = request.getfixturevalue("client")
    ids = {}
    for content in ("Test table note\n\n| Fruit | Count |\n| --- | --- |\n| apple | 3 |\n| pear | 2 |",
                    "Kitchen\n\nThe kitchen table needs a new coat of varnish this weekend.",
                    "Packing\n\n- [ ] passport\n- [x] charger",
                    "Reading\n\nGood article at https://example.com/post today.",
                    "Script\n\n```python\nprint('hi')\n```"):
        ids[content.split("\n", 1)[0]] = client.post("/entries", json={"content": content}).json()["id"]
    ids["doc"] = client.post("/documents", json={"title": "Test MD Rendering Document", "content": DOC}).json()["id"]
    return lambda q: _chat(client, q), ids


@pytest.mark.parametrize("asked", ["notes with a table", "which notes have tables", "show me notes that contain a table",
                                   "do I have any notes with a table?"])
def test_a_table_ask_lists_what_holds_one_each_linked_and_counted_by_kind(chat, asked):
    ask, ids = chat
    out = ask(asked)
    said = out["text"]
    assert said.startswith("One note and one document have a table in them:"), said
    assert f"[**Test table note**](#/notes/{ids['Test table note']})" in said, said
    assert f"[**Test MD Rendering Document**](#/docs/{ids['doc']})" in said, said
    assert "Kitchen" not in said and "about table" not in said, said


def test_its_chips_never_read_table_as_a_topic(chat):
    ask, _ = chat
    out = ask("notes with a table")
    chips = [c for g in out.get("grounding", []) for c in g.get("next") or []]
    assert not any(re.search(r"\btable\b", c, re.I) and "Test" not in c for c in chips), chips
    kinds = sorted(r.get("kind") for g in out.get("grounding", []) for r in g.get("sentences") or [])
    assert kinds == ["document", "note"], kinds


@pytest.mark.parametrize(("asked", "lead", "title"), [
    ("notes with a checklist", "One note and one document have a checklist in them:", "Packing"),
    ("notes with a link", "One note has a link in it:", "Reading"),
    ("notes with code", "One note has a code block in it:", "Script"),
])
def test_every_structure_reads_as_a_content_filter(chat, asked, lead, title):
    ask, ids = chat
    said = ask(asked)["text"]
    assert said.startswith(lead), said
    assert f"[**{title}**](#/notes/{ids[title]})" in said, said


def test_documents_named_are_the_only_kind_searched(chat):
    ask, ids = chat
    said = ask("documents with a table")["text"]
    assert said.startswith("One document has a table in it:"), said
    assert "Test table note" not in said and f"(#/docs/{ids['doc']})" in said, said


def test_none_holding_one_says_so(chat):
    ask, _ = chat
    said = ask("notes with images")["text"]
    assert said == "None of your notes or documents has a picture in it.", said


@pytest.mark.parametrize("text", ["| a | b |\n|---|:--:|\n| 1 | 2 |", "a | b\n--- | ---\n1 | 2", "<table><tr><td>1</td></tr></table>"])
def test_a_table_is_its_markdown_or_html(text):
    assert composer_holding.holds(text, "table")


@pytest.mark.parametrize("text", ["The kitchen table.", "A | B is a pipe.", "---\nfront matter\n---"])
def test_the_word_or_a_rule_is_no_table(text):
    assert not composer_holding.holds(text, "table")


@pytest.mark.parametrize("asked", ["notes about tables", "tell me about my kitchen table", "what is the latest on table",
                                   "the board with the arrows", "list my boards in a table", "which notes have links"])
def test_a_topic_ask_is_not_a_structure(asked):
    assert composer_holding.asked(asked) is None


#: A topic answer over a note and a document (the digest, not the structural reader): the doc's intro never names
#: the topic, its table's header does, so its gist is its sections.
TOPIC_DOC = ("# Introduction\n\nThis is a test of markdown rendering.\n\n| Table | Value |\n| --- | --- |\n| a | 1 |\n\n"
             "## Adding More Content\n\nMore text.\n\n## Conclusion\n\nDone.\n\n## Checklist\n\n- [ ] one\n- [x] two\n")


@pytest.fixture
def topic(request, session, monkeypatch):
    pin_clock(monkeypatch, dt.datetime(2026, 12, 13, 10, 0))
    from tessellate.core.database import Document
    from tessellate.entry import manager

    note = manager.create_entry(session, "Test table note\n\n| Fruit | Count |\n| --- | --- |\n| apple | 3 |\n| pear | 2 |")
    session.add(Document(title="Test MD Rendering Document", content=TOPIC_DOC, created_at=dt.datetime(2026, 12, 1, 9, 0)))
    session.commit()
    client = request.getfixturevalue("client")
    return _chat(client, "tell me about table")["text"], note.id, session.query(Document).one().id


def test_a_topic_count_names_each_kind(topic):
    said, _, _ = topic
    assert said.startswith("You have one note and one document about table."), said


def test_the_table_note_is_told_so_no_other_is_named(topic):
    """"apple 3" read as a date heading, so the note went untold and "The other is" named it; its rows are said now (L-chat-2420)."""
    said, _, _ = topic
    assert "Test table note lists two items: apple 3 and pear 2." in said and "The other is" not in said, said


def test_a_told_document_does_not_hide_the_note_with_its_number():
    """Note 1 and document 1 share a number: the told set is by kind, so the note is still untold."""
    note = SimpleNamespace(id=1, kind="note", note={"id": 1})
    assert composer_digest_members.untold([note], [{"kind": "document", "note_id": 1}]) == [note]


def test_no_line_opens_on_an_it_with_nothing_to_point_at(topic):
    said, _, doc = topic
    assert not any(line.startswith("It ") for line in said.split("\n")), said
    assert f"[**Test MD Rendering Document**](#/docs/{doc}) has four sections" in said, said
