"""Topics from Chat (lane Q, the owner 2026-12-13: "idk about topics but maybe
I can interface with them more directly?"). The composer reads the graph's own
topics: every topic, how many, a search, one topic's notes, each a link; a
how-to stays the Guide's. Fixed topics, no clock."""

from __future__ import annotations

import pytest

from tessellate.ai import composer_topics


def _topic(tid, ids, name, terms=()):
    return {"id": tid, "size": len(ids), "name": name, "terms": [{"term": t} for t in terms], "ids": ids, "core_id": ids[0]}


TOPICS = [
    _topic(0, [1, 2, 3, 4, 5], "#glaze", ("glaze", "cone 6", "celadon")),
    _topic(1, [6, 7, 8], "Kiln", ("kiln", "firing")),
    _topic(2, [9, 10, 11], "Garden", ("tomatoes", "compost")),
]
TITLES = {1: "Celadon tests", 2: "Glaze recipes", 3: "Cone 6 notes", 4: "Shino trial", 5: "Ash glaze", 6: "Kiln log", 7: "Firing schedule",
          8: "Kiln wash", 9: "Tomato beds", 10: "Compost", 11: "Seed list"}


def _say(q, topics=TOPICS):
    return composer_topics.answer(q, topics, TITLES)


@pytest.mark.parametrize("q", [
    "topics?", "topics", "my topics", "what topics do I have", "what topics do i have?", "list my topics", "show me my topics",
    "can I search the different topics I have?", "what are my topics", "which topics are there", "what topics are there",
    "show the topics on the graph", "how do I see my topics", "all my topics",
])
def test_the_list_names_every_topic_as_a_link_with_its_count(q):
    said = _say(q)
    assert said and said.startswith("You have three topics"), (q, said)
    assert "- [#glaze](#/graph/topic/1) (five notes): cone 6, celadon" in said
    assert "- [Kiln](#/graph/topic/6) (three notes): firing" in said
    assert "“notes in the glaze topic”" in said


def test_how_many():
    assert _say("how many topics do I have?") == "You have three topics. The largest is [#glaze](#/graph/topic/1) with five notes."


@pytest.mark.parametrize("q", ["notes in the glaze topic", "notes in topic glaze", "what's in the Glaze topic", "show me the glaze topic",
                               "which notes are in the glaze topic", "open the glaze topic", "show the notes in the celadon topic"])
def test_one_topics_notes_are_links(q):
    said = _say(q)
    assert said and said.startswith("The topic [#glaze](#/graph/topic/1) holds five notes:"), (q, said)
    assert "- [Celadon tests](#/notes/1)" in said and "- [Ash glaze](#/notes/5)" in said


def test_a_private_note_is_counted_not_named():
    titles = {k: v for k, v in TITLES.items() if k != 2}
    said = composer_topics.answer("notes in the glaze topic", TOPICS, titles)
    assert "Glaze recipes" not in said and "One private note in it is not listed." in said


@pytest.mark.parametrize("q", ["search my topics for compost", "which topic is compost in", "find compost in my topics", "is there a topic about compost", "any topic on compost"])
def test_a_search_finds_the_topic_by_its_words(q):
    said = _say(q)
    assert said == "“compost” is in one topic:\n\n- [Garden](#/graph/topic/9) (three notes): tomatoes, compost", (q, said)


def test_a_search_finds_the_topic_holding_a_note_by_its_title():
    said = _say("which topic is the seed list in")
    assert "[Garden](#/graph/topic/9)" in said and "holds [Seed list](#/notes/11)" in said, said


def test_a_search_that_finds_nothing_says_so_and_offers_the_notes():
    said = _say("search my topics for violin")
    assert said.startswith("No topic is about “violin”") and "“what do I know about violin”" in said


def test_no_topics_says_what_a_topic_is():
    assert _say("topics?", []).startswith("You have no topics yet.")
    assert _say("how many topics", []).startswith("You have no topics yet.")


def test_more_than_twelve_are_counted():
    many = [_topic(i, [i * 10 + 1, i * 10 + 2, i * 10 + 3], f"T{i}") for i in range(15)]
    assert "And three more topics" in composer_topics.answer("topics", many, {})


@pytest.mark.parametrize("q", [
    "how do I merge topics", "how do topics work", "what is a topic", "what are topics", "rename a topic", "how do I rename the glaze topic",
    "what did I write about glaze", "glaze", "show my notes", "what goals do I have", "remove topic", "why are these topics",
])
def test_a_how_to_or_another_ask_is_not_read(q):
    assert composer_topics.answer(q, TOPICS, TITLES) is None, q


# --- through Chat, model off, and the model's facts (decision 75 parity) ----------------

from tessellate.api import chat_extra  # noqa: E402
from tests.test_composer_route_688 import _ask  # noqa: E402


def _linked(client, word, n=4):
    notes = [client.post("/entries", json={"content": f"{word} note {i}", "tags": [word]}).json() for i in range(n)]
    for i, a in enumerate(notes):
        for b in notes[i + 1:]:
            client.post(f"/entries/{a['id']}/links", json={"target_id": b["id"]})
    return [n["id"] for n in notes]


@pytest.fixture
def notebook(client):
    return {"glazing": _linked(client, "glazing"), "garden": _linked(client, "garden", 3)}


@pytest.mark.parametrize("said", ["topics?", "can I search the different topics I have?", "what topics do I have", "list my topics"])
def test_chat_lists_the_real_topics_with_no_model(client, notebook, said):
    text = _ask(client, said, use_tools=False)["text"]
    assert "stumped" not in text and "Merge with" not in text, text
    assert "You have two topics" in text, text
    assert f"(#/graph/topic/{notebook['glazing'][0]})" in text and "(four notes)" in text, text


def test_chat_lists_one_topics_notes_and_searches(client, notebook):
    names = [t["name"] for t in client.get("/graph/structure?topics=1").json()["topics"]]
    text = _ask(client, f"notes in the {names[0].lstrip('#')} topic", use_tools=False)["text"]
    assert "holds four notes" in text and f"(#/notes/{notebook['glazing'][0]})" in text, text
    assert "is in one topic" in _ask(client, "which topic is garden note 2 in", use_tools=False)["text"]
    assert _ask(client, "how many topics do I have", use_tools=False)["text"].startswith("You have two topics.")


def test_a_how_to_still_gets_the_guide(client, notebook):
    text = _ask(client, "how do I merge topics", use_tools=False)["text"]
    assert "You have two topics" not in text and "Merge with" in text, text


def test_with_a_model_the_same_answer_is_facts(session, client, notebook):
    events = chat_extra.facts_events(session, "what topics do I have", now=__import__("datetime").datetime(2026, 12, 13, 9, 0))
    assert events and events[0]["delta"].startswith("You have two topics"), events


# --- rename and merge, each a card that waits for Confirm, with Undo ------------------

from datetime import datetime  # noqa: E402

from tessellate.ai import acts, topic_acts  # noqa: E402

ACT_NOW = datetime(2026, 12, 13, 9, 0)


@pytest.mark.parametrize(("said", "parsed"), [
    ("rename the glaze topic to Pottery", {"intent": "topic_rename", "name": "glaze", "title": "Pottery"}),
    ("rename topic “glazing” to Pottery", {"intent": "topic_rename", "name": "glazing", "title": "Pottery"}),
    ("call the garden topic Allotment", {"intent": "topic_rename", "name": "garden", "title": "Allotment"}),
    ("merge the glaze and kiln topics", {"intent": "topic_merge", "name": "glaze", "other": "kiln"}),
    ("merge the glaze topic with the kiln topic", {"intent": "topic_merge", "name": "glaze", "other": "kiln"}),
    ("merge topics glaze and kiln", {"intent": "topic_merge", "name": "glaze", "other": "kiln"}),
])
def test_the_reader_takes_the_topic_acts(said, parsed):
    assert topic_acts.read(said) == parsed
    assert acts.parse(said, ACT_NOW)["intent"] == parsed["intent"]


@pytest.mark.parametrize("said", ["how do I merge topics", "rename the Kitchen board to Home", "merge category Work into Job", "rename my note to Pottery"])
def test_other_sentences_are_not_topic_acts(said):
    assert topic_acts.read(said) is None


def _names(client):
    return sorted(t["name"] for t in client.get("/graph/structure?topics=1").json()["topics"])


def _run(session, sentence):
    planned = acts.preview(session, acts.parse(sentence, ACT_NOW))
    assert "card" in planned, planned
    done = acts.run(session, planned["card"]["steps"])
    session.commit()
    return planned, done


def test_rename_waits_for_confirm_then_renames_and_undo_puts_it_back(session, client, notebook):
    before = _names(client)
    planned = acts.preview(session, acts.parse("rename the glazing topic to Pottery", ACT_NOW))
    assert "Pottery" in planned["line"] and _names(client) == before, "nothing is written before Confirm"
    _, done = _run(session, "rename the glazing topic to Pottery")
    assert "Pottery" in _names(client)
    acts.run(session, done["undo"])
    assert _names(client) == before


def test_merge_joins_two_topics_and_undo_splits_them(session, client, notebook):
    _, done = _run(session, "merge the glazing and garden topics")
    assert len(_names(client)) == 1
    acts.run(session, done["undo"])
    assert len(_names(client)) == 2


def test_an_unknown_topic_is_refused_with_how_to_see_the_names(session, notebook):
    planned = acts.preview(session, acts.parse("rename the violin topic to Music", ACT_NOW))
    assert "card" not in planned and "No topic is called “violin”" in planned["line"]
