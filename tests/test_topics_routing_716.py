"""L-chat-716 (INBOX 1908 g): "most common topics" was searched for as a word ("I did not catch what ... was
after", No matching records). A notebook-shape question is counted from the filing: categories and tags by
note count, the same figures as "most common categories" and the Dashboard's Top tags widget."""

from __future__ import annotations

import pytest

from tessellate.ai import notebook_stats
from tests._seed_stats_bars import seed

ASKS = ["most common topics", "what are my top topics", "most common themes", "biggest subjects", "Most common topics?"]


@pytest.fixture
def filed(session):
    seed(session)
    return session


@pytest.mark.parametrize("question", ASKS)
def test_a_topics_question_is_counted_from_the_filing(filed, question):
    assert notebook_stats.looks_like_a_question_about_the_notebook(question)
    got = notebook_stats.answer_chat(question, filed)
    assert got is not None and got.kind == "topics", question
    cats = [(f["label"], f["count"]) for f in got.facts if f["group"] == "category"]
    tags = [(f["label"], f["count"]) for f in got.facts if f["group"] == "tag"]
    assert cats[:2] == [("Courses & Study", 4), ("Hobbies", 2)]
    assert tags[0] == ("physics", 3)
    #: The same rows as the single-subject answers.
    assert cats == [(f["label"], f["count"]) for f in notebook_stats.answer_chat("most common categories", filed).facts]
    assert tags == [(f["label"], f["count"]) for f in notebook_stats.answer_chat("top tags", filed).facts]


@pytest.mark.parametrize("question", ["what are the most common topics in my notes", "most common topics this month", "what did I write about most"])
def test_a_topics_question_that_names_notes_or_a_span_keeps_its_own_reader(filed, question):
    got = notebook_stats.answer_chat(question, filed)
    assert got is None or got.kind != "topics"


def test_a_notebook_with_nothing_filed_says_so(session):
    got = notebook_stats.answer_chat("most common topics", session)
    assert got.kind == "topics" and got.facts == [] and "nothing filed" in got.text
