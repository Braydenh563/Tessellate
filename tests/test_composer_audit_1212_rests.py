"""The rests of the composer audit 2026-12-12 rows 478, 480 and 489 (LEDGER
L-chat-624, 625, 626): the week listed in detail leaked markdown ("## Actions.")
and doubled its stops ("day.."); a sentence after a labelled one took the label
("**Newton's second law:** Momentum ..."); a bare "new chat" was not routed;
"what are my runs" said one run of two. Each answer is read aloud in its
assertion. Fixed clock."""

from __future__ import annotations

import pytest

from tests import _seed_composer_1212 as base
from tests import _seed_composer_1212_routers as routers
from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import _chat


@pytest.fixture
def ask(client, session, monkeypatch):
    pin_clock(monkeypatch, base.NOW)
    base.seed(session)
    return lambda q: _chat(client, q)["text"]


@pytest.mark.parametrize("question", ["what did I do this week in detail", "what did I write this week"])
def test_a_week_listing_says_no_markdown_and_one_stop(ask, question):
    said = ask(question)
    #: Read aloud: "Wed 9 Dec: Project sync: Launch moves to 15 January. ..." with no "## Decisions".
    assert "Launch moves to 15 January" in said, said
    assert "##" not in said and "- Launch" not in said and "Decisions." not in said, said
    assert ".)." not in said and ".…" not in said and "…." not in said and ".." not in said.replace("...", ""), said


def test_a_sentence_after_a_labelled_one_is_not_under_the_label(client, session, monkeypatch):
    pin_clock(monkeypatch, routers.NOW)
    routers.seed(session)
    said = _chat(client, "try physics")["text"]
    #: Read aloud: "From your Physics revision note: force equals mass times acceleration. Momentum is conserved in a closed system."
    assert "Momentum is conserved in a closed system." in said, said
    assert "**Newton's second law:** Momentum" not in said, said


@pytest.mark.parametrize("question", ["new chat", "a new chat", "fresh conversation"])
def test_a_bare_new_chat_is_the_chat_tool(ask, question):
    said = ask(question)
    #: Chat opens it (`place_acts`), where it used to say which key does.
    assert said == "Starting a new chat. This one stays in your chats.", said
    assert "one of the app's own tools" not in said, said


def test_my_runs_are_each_run(ask):
    said = ask("what are my runs")
    #: Read aloud: "You have two notes about runs. You ran 5km in 29:10. ... You ran 5km in 27:40 along the river."
    assert "29:10" in said and "27:40" in said, said
