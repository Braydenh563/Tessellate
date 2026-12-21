"""L-chat-953: the app works out a price against a stated limit and answers it, and drafting asks are writing, not lookup.

Real inference (Qwen2.5-1.5B on llama-server, 2026-12-21): "can I afford the corolla" over a $15,200 Corolla
and a $15,000 car budget was answered "exactly what you need. So, you can afford the Corolla"; "draft a text
to karen" came back as a letter from Atlas about the Japan trip. These tests hold the app's half, with no model.
"""

from __future__ import annotations

from datetime import datetime

from tessellate.ai import composer_extra, composer_limits, drafting, librarian
from tessellate.ai.composer_study import Ctx

CARS = [{"id": 7, "content": "Car hunt: the Corolla is $15,200 and the Mazda is $13,900. My car budget is $15,000."}]


def test_a_price_over_the_stated_limit_is_worked_out():
    rows = composer_limits.worked("can I afford the corolla", CARS)
    assert [r["line"] for r in rows] == ["The Corolla at $15,200 is $200 over your car budget of $15,000."]
    assert rows[0]["note_id"] == 7


def test_under_the_limit():
    assert composer_limits.worked("is the mazda within my budget", CARS)[0]["line"] == "The Mazda at $13,900 is $1,100 under your car budget of $15,000."


def test_a_name_of_two_words_is_priced_once_and_k_is_thousands():
    notes = [{"id": 1, "content": "Laptop budget: $1.5k max."}, {"id": 2, "content": "The Dell XPS costs $1,699 at JB."}]
    assert [r["line"] for r in composer_limits.worked("can I afford the dell xps", notes)] == ["The Dell XPS at $1,699 is $199 over your laptop budget of $1,500."]


def test_nothing_when_not_asked_or_nothing_to_compare():
    assert composer_limits.worked("what is the corolla", CARS) == []
    assert composer_limits.worked("can I afford a holiday", CARS) == []
    assert composer_limits.worked("can I afford the corolla", [{"id": 1, "content": "The Corolla is $15,200."}]) == []


def test_the_composer_answers_it_cited_model_or_none():
    reply = composer_extra.answer(Ctx(question="can I afford the corolla", notes=CARS, now=datetime(2026, 12, 21, 9, 0)))
    assert reply is not None and reply.text.startswith("The Corolla at $15,200 is $200 over your car budget of $15,000, from [")
    assert [c["note_id"] for c in reply.cites] == [7]


def test_a_drafting_ask_drops_the_notes_only_rule():
    assert drafting.asks_draft("draft a text to karen")
    assert drafting.asks_draft("can you write an email to the landlord")
    assert not drafting.asks_draft("what did I write about karen")
    brief = librarian.build_messages("draft a text to karen", CARS)[0]["content"]
    assert drafting.DRAFTING in brief and librarian.GROUNDING not in brief
    assert librarian.GROUNDING in librarian.build_messages("who is karen", CARS)[0]["content"]


def test_the_limit_is_the_priced_notes_own():
    notes = [{"id": 1, "content": "Japan trip budget is $4,500."}, *CARS]
    assert [r["line"] for r in composer_limits.worked("can I afford the corolla", notes)] == ["The Corolla at $15,200 is $200 over your car budget of $15,000."]
    two_limits_elsewhere = [{"id": 1, "content": "Trip budget is $4,500."}, {"id": 2, "content": "Gift budget is $90."}, {"id": 3, "content": "The Corolla is $15,200."}]
    assert composer_limits.worked("can I afford the corolla", two_limits_elsewhere) == []


def test_a_model_on_turn_gets_the_apps_sum(app_state, fake_embeddings):
    from tessellate.api import chat_extra
    from tessellate.core import deps
    from tessellate.entry import manager

    with deps.get_db().session() as s:
        manager.create_entry(s, "Japan trip: we fly out on 1 July 2027. Budget for the trip is $4,500.", "Travel", [])
        manager.create_entry(s, CARS[0]["content"], "Money", [])
        found = chat_extra.worked_events(s, "can I afford the corolla", datetime(2026, 12, 21, 9, 0))
    assert found[0]["delta"].startswith("The Corolla at $15,200 is $200 over your car budget of $15,000")
    assert [e["type"] for e in found[1:]] == ["grounding"]
    assert chat_extra.worked_events(None, "what is the corolla", datetime(2026, 12, 21, 9, 0)) is None


def test_a_draft_reads_only_the_notes_naming_its_recipient():
    notes = [{"id": 1, "content": "Japan trip: we fly out on 1 July 2027."}, {"id": 2, "content": "Karen is my sister."},
             {"id": 3, "content": "Call Karen about Christmas lunch, she is hosting."}]
    assert [n["id"] for n in drafting.draft_notes("draft a text to karen", notes)] == [2, 3]
    assert drafting.draft_notes("who is karen", notes) == notes
    assert drafting.draft_notes("draft a text to the landlord", notes) == []


def test_a_placeholder_sign_off_comes_off_a_real_one_stays():
    from tessellate.ai.answer_trim import trim_assistant_padding

    assert trim_assistant_padding("Hey Karen, hope the job is good.\n\nBest,  \n[Your Name]") == "Hey Karen, hope the job is good."
    assert trim_assistant_padding("Hi Karen, lunch plans? Cheers, [Your Name]") == "Hi Karen, lunch plans?"
    assert trim_assistant_padding("Hey Karen, you host.\nBest, \nYou") == "Hey Karen, you host."
    assert trim_assistant_padding("Thanks, see you.\n\nBest,\nSam") == "Thanks, see you.\n\nBest,\nSam"
