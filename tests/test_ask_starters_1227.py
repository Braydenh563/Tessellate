"""Source text: only where a rule of the stylesheet or the page's markup is the fact; the rest asks the app.

Ask's own page: what to try and what was asked before, as one piece (L-general-12852).

The owner, 2026-12-27, with a picture of nine outlined boxes in two alignments, "yeah" and "what up" among them: "also I
dont like this in the ask tab". Three of each now, real questions only, and nothing in both.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]


def _asked(client, *questions):
    from tessellate.core import deps
    from tessellate.api.chat_recent import ASK_SURFACE
    from tessellate.core.database_models_more import AuditLog

    session = next(iter(client.app.dependency_overrides.get(deps.get_session, deps.get_session)()))
    for question in questions:
        session.add(AuditLog(action="queried", entity_type=ASK_SURFACE, detail=question))
    session.commit()


@pytest.mark.parametrize("said", [
    "yeah", "what up", "thanks", "hi", "ok", "asdf", "lol",  # small talk
    "why?", "go on", "and tomorrow", "tell me more", "which one", "really?", "what about friday", "and next week?", "what about january", "and 3 November",  # leans on the turn before
    "remind me to call Sam on Friday",  # done once already
])
def test_a_turn_that_is_no_question_by_itself_is_never_offered_again(said):
    from tessellate.ai.ask_again import worth_asking_again

    assert not worth_asking_again(said)


@pytest.mark.parametrize("asked", [
    "jokes", "recipes", "wifi password", "where is the spare key?", "What do I need to do this week?", "What have I saved recently?",
    "Summarise my notes.", "what did Sam say about the boiler", "What are my most common topics?", "and what did Sam say about the boiler?",
])
def test_a_real_question_is_kept(asked):
    from tessellate.ai.ask_again import worth_asking_again

    assert worth_asking_again(asked)


@pytest.mark.parametrize("one, other", [
    ("jokes", "What have I saved about jokes?"), ("what jokes have I saved", "What have I saved about jokes?"),
    ("What do I need to do this week?", "What's due this week?"), ("Kitchen plan", "What is the latest on Kitchen plan?"),
])
def test_two_wordings_of_one_question_are_one(one, other):
    from tessellate.ai.ask_again import meaning_of

    assert meaning_of(one) == meaning_of(other) != frozenset()


def test_two_questions_are_not_taken_for_one():
    from tessellate.ai.ask_again import meaning_of

    assert meaning_of("What did I save this week?") != meaning_of("What's due this week?")
    assert meaning_of("spare key") != meaning_of("car key")


def test_the_row_holds_questions_and_small_talk_does_not_use_up_its_places(client):
    _asked(client, "wifi password", "where is the spare key?", "yeah", "why", "what up", "thanks", "ok", "lol")
    assert client.get("/chat/recent").json() == ["where is the spare key?", "wifi password"]


def test_a_question_mark_does_not_make_a_second_question(client):
    _asked(client, "where is the spare key", "Where is the spare key?")
    assert client.get("/chat/recent").json() == ["Where is the spare key?"]


def test_what_was_asked_in_other_words_is_not_suggested(client):
    for text, category in (("a joke", "Jokes"), ("another", "Jokes"), ("milk", "Shopping")):
        client.post("/entries", json={"content": text, "category": category})
    assert any("jokes" in p for p in client.get("/chat/suggestions").json())
    _asked(client, "what jokes have I saved")
    assert not any("saved about jokes" in p for p in client.get("/chat/suggestions").json())


def test_three_suggestions_ask_three_different_things(client):
    for category in ("Jokes", "Jokes", "Shopping", "Travel", "Work"):
        client.post("/entries", json={"content": f"a note on {category}", "category": category})
    picks = client.get("/chat/suggestions?limit=3").json()
    assert len(picks) == 3 and sum(p.startswith("What have I saved about") for p in picks) == 1, picks
    assert len(client.get("/chat/suggestions").json()) == 4  # Chat's cards


def test_one_question_in_other_words_takes_one_place_the_latest(client):
    _asked(client, "where is the spare key?", "shopping list, where did I put it?", "where did I put the spare key", "where is my shopping list")
    assert client.get("/chat/recent").json() == ["where is my shopping list", "where did I put the spare key"]
    _asked(client, "who has the spare key?")  # another question about the same thing keeps its own place
    assert client.get("/chat/recent").json()[0] == "who has the spare key?" and len(client.get("/chat/recent").json()) == 3


def test_a_first_question_does_not_say_what_else(client):
    for n in range(2):
        client.post("/entries", json={"content": f"note {n}", "tags": ["boat"], "category": "Jokes"})
    picks = client.get("/chat/suggestions").json()
    assert "What do my notes say about boat?" in picks and not any("else" in p for p in picks), picks


def test_the_two_lists_are_drawn_by_one_function_with_one_count():
    js = frontend_text("ask-starters.js")
    assert js.count("askStarters.shown") >= 2 and "askStarters(box," in js
    assert "chip(" not in js


def test_the_page_puts_them_away_by_itself_when_an_answer_shows():
    css = (ROOT / "frontend/css/ask-starters-lazy.css").read_text(encoding="utf-8")
    assert "#chat-results:not(.hidden) ~ .ask-starters" in css
    for name in ("ask-compose.js", "ask-history.js"):
        assert '$("suggested-questions").classList.add("hidden")' not in frontend_text(name)
