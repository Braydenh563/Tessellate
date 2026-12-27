"""Audit lane A9: the records readers (boards L-chat-636, reminders L-chat-630, money L-chat-628, runs
L-chat-629) took commands and other answer shapes. Measured on 9627963d: the anything eval failed 15 questions,
"make a mind map called Garden layout" listed the mind maps, "what boards do I have and how many" said "Four
boards." with no names, "which boards and maps did I edit between ..." read the made date.

The causes, each tested here: the records reader ran before the act layer and before the kinds reader; the
part splitter cut an edit-history question the history reader answers whole; a period always read the made date;
a stats table rode under an answer another reader wrote; a note's own title word said another way ("cellular" of
Cell respiration) was read as a part of the note asked for (L-chat-637)."""

from __future__ import annotations

import datetime as dt
from types import SimpleNamespace

import pytest

from tessellate.ai import composer, toolwords, composer_records, composer_sources
from tessellate.ai.composer_digest_sentences import asked_part
from tessellate.ai.composer_long import asked_parts
from tests._rows_1227 import add_boards, answered
from tests.test_chat_quiz_route_l283 import _chat

NOW = dt.datetime(2026, 12, 13, 10, 0)


@pytest.mark.parametrize("question", ["make a mind map called Garden layout", "set a reminder to pay rent on the 1st of every month",
                                      "mark the passport reminder done", "add a board called Packing"])
def test_an_imperative_is_never_the_records_readers(session, question):
    from tessellate.api import chat_extra

    assert chat_extra.record_events(session, question, now=NOW) is None


def test_how_many_boards_names_them_and_leaves_the_mind_maps_out(client):
    for name, kind in (("Roadmap", "board"), ("Kitchen", "board"), ("Trip ideas", "map")):
        client.post("/whiteboard/boards", json={"name": name, "type": kind})
    said = _chat(client, "what boards do I have and how many")["text"]
    assert "Roadmap" in said and "Kitchen" in said and "Three" not in said, said


@pytest.mark.parametrize("question", ["how many times and when did I edit the Harbor roadmap board",
                                      "how many times did I edit the Harbor launch plan and what did I add",
                                      "when did I make the Harbor roadmap board and when did I last change it"])
def test_an_edit_history_is_one_ask(question):
    assert asked_parts(question) == [question]


def test_two_asks_still_part():
    assert len(asked_parts("what are my notebook statistics and can you show me the last 12 notes I wrote")) == 2


BOARDS = [
    {"id": 1, "title": "Roadmap", "kind": "board", "created_at": dt.datetime(2026, 11, 6), "updated_at": dt.datetime(2026, 11, 13), "items": 3},
    {"id": 2, "title": "Trip", "kind": "map", "created_at": dt.datetime(2026, 11, 10), "updated_at": dt.datetime(2026, 11, 11), "items": 0},
    {"id": 3, "title": "Kitchen", "kind": "board", "created_at": dt.datetime(2026, 11, 9), "updated_at": dt.datetime(2026, 11, 20), "items": 1},
]


@pytest.fixture
def say(session):
    add_boards(session, BOARDS)
    return lambda question: answered(session, question, NOW)


def test_edited_between_reads_the_edited_date_newest_edit_first(say):
    said = say("which boards and maps did I edit between 8 November and 14 November")
    assert "Roadmap" in said and "Trip" in said and "Kitchen" not in said, said
    assert said.index("Roadmap") < said.index("Trip"), said


def test_made_between_still_reads_the_made_date(say):
    said = say("which boards did I make between 8 November and 14 November")
    assert "Kitchen" in said and "Trip" in said and "Roadmap" not in said, said


@pytest.mark.parametrize(("text", "doing"), [("did I edit", "edited"), ("what did I make", "made"), ("what did I do", "all"), ("my boards", None)])
def test_the_doing_is_the_verb_not_the_auxiliary(text, doing):
    assert toolwords.doing(text) == doing


def test_a_title_word_said_another_way_keeps_the_whole_note():
    stem = composer._stem
    facts = [SimpleNamespace(sentence=SimpleNamespace(words=[stem(w) for w in text.split()]))
             for text in ("cellular respiration turns glucose", "glycolysis happens in the cytoplasm", "the krebs cycle")]
    about = {stem("cell"), stem("respiration")}
    assert asked_part(facts, about, {stem("cellular"), stem("respiration")}) == facts
    assert asked_part(facts, about, {stem("krebs"), stem("respiration")}) == facts[2:]


def test_a_stats_table_never_rides_under_an_early_answer(session):
    from tessellate.api import chat_layout

    stats = {"kind": "words", "facts": [{"id": n, "label": f"Note {n}", "count": n} for n in range(1, 6)]}
    assert chat_layout.layout_for(session, {"stats": stats}, "Five notes.") is not None
    assert chat_layout.layout_for(session, {"stats": stats, "early_events": [{"type": "answer"}]}, "Three notes.") is None


@pytest.mark.parametrize("question", ["show every decision I made", "list each board I have"])
def test_every_row_of_the_kind_is_a_list_not_a_grouping(session, question):
    if "board" in question:
        add_boards(session, BOARDS)
        said = answered(session, question, NOW)
        assert " by " not in said and all(board["title"] in said for board in BOARDS), said
    else:
        assert composer_records.parse(question, NOW.date(), composer_sources.SOURCES).group == ""


def test_a_grouping_by_a_column_still_groups(say):
    said = say("my boards by kind")
    assert "whiteboard (2)" in said and "mind map (1)" in said, said
