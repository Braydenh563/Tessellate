"""Source text: the page's twin of the count runs only in a browser; the server's is asserted by behaviour.

One word count for a note everywhere (L-chat-7403): the words of its body, so its title line, list marks and ticked
boxes are not counted, and a title-only note has none. Cards, graph, timeline, editor and answers read the same rule."""

from __future__ import annotations

import datetime
import pytest
from tessellate.ai import commands

from tessellate.core import note_words
from tessellate.core.database import Entry
from tessellate.core.database_models_more import Document
from tests._app_js import app_js_text

CASES = {"# Ladder safety": 0, "# Tax things\n\n": 0, "# Shop\n\n- [x] milk\n- [ ] bread rolls": 3, "plain words here - and there": 5, "# Steps\n\n1. one\n2) two": 2}


@pytest.fixture()
def notes(session):
    made = [Entry(content=text) for text in CASES]
    session.add_all(made)
    session.commit()
    return made


@pytest.mark.parametrize("text,words", CASES.items())
def test_the_count(text, words):
    assert note_words.count(text) == words


def test_the_list_the_graph_the_timeline_and_statistics_agree(client, notes):
    by_id = {n.id: CASES[n.content] for n in notes}
    for row in client.get("/entries", params={"preview": 300}).json():
        assert row["word_count"] == by_id[row["id"]], row["content"]
    assert {n["id"]: n["words"] for n in client.get("/graph").json()["nodes"] if n["id"] in by_id} == by_id
    timeline = client.get("/timeline", params={"scale": "month"}).json()
    rows = [r for r in timeline["rows"] if r["kind"] == "note"]
    assert rows and all(r["words"] == by_id[r["id"]] for r in rows)
    said = client.post("/statistics/ask", json={"question": "how many words are in all my notes"}).json()["text"]
    assert said.startswith(f"{sum(by_id.values())} words")


def test_a_documents_words_are_the_librarys_count_in_answers_too(client, session):
    session.add(Document(title="Plan", content="## Head\n\n- one [two](http://x.test/a) three", file_type="md"))
    session.commit()
    listed = client.get("/documents").json()
    assert (listed[0] if isinstance(listed, list) else listed["documents"][0])["words"] == 4
    assert "4 words" in client.post("/statistics/ask", json={"question": "how many words are in my documents"}).json()["text"]


def test_the_page_counts_a_note_by_the_same_rule():
    js = app_js_text()
    assert "function wordCount(text, ofNote)" in js
    assert "wordCount(stripFrontmatter(`${titleInput.value}" not in js, "the editor counted the title as words"


@pytest.mark.parametrize("asked", ["add up the words in my notes", "add together the words in my notes"])
def test_adding_up_is_a_sum_not_a_note_to_make(asked):
    now = datetime.datetime(2026, 10, 14, 15, 0)
    assert (commands.read_typed(asked, now) or {}).get("intent") != "new_note"


def test_adding_words_to_my_notes_is_still_a_note():
    now = datetime.datetime(2026, 10, 14, 15, 0)
    assert commands.read_typed("add milk and eggs to my notes", now) == {"intent": "new_note", "content": "Milk and eggs"}
