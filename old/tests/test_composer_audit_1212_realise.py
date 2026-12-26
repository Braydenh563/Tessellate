"""Composer audit 2026-12-12 row 9 (L-chat-478): templates that took a raw
clause cut it into a broken sentence. A sentence is now quoted whole or built
from typed slots, and the realiser's check (`composer_realise_check`) finds
the faults the audit quoted, so a broken line falls back to the note's own
words. Read aloud in each assertion. Fixed clock."""

from __future__ import annotations

import pytest

from tessellate.ai import composer_realise_check as check
from tests._clock import pin_clock
from tests._seed_composer_1212_realise import NOW, seed
from tests.test_chat_quiz_route_l283 import _chat

#: The audit's sentences, as it quoted them.
BROKEN = [
    "Wednesday 9 December, you need to send the Q4 report draft to Dana by, from your note Standup notes.",
    "I found no amounts spent on will Japan in your notes.",
    "Your Exam timetable note has a cloud computing: 24 November, 9am and Hall B.",
    "You wrote that what if voice memos were summarised each week into one note.",
    "You fall to the level of your systems.\".",
    "Your notes do not say a temperature for about lasagne.",
    "On 14 August, you mentioned that what your notes leave out is the rest of your double degree, however.",
]

WHOLE = [
    "Dana asked for a plan by 20 December.",
    "You noted that if it rains, the match moves.",
    "It took about two hours.",
    "Booked for 18 December at 10:30. Costs $220.",
    "Lena: update the roadmap.",
    "Something to look forward to...",
    "Cloud computing is the delivery of computing services over the internet: servers, storage and databases.",
]


@pytest.mark.parametrize("sentence", BROKEN)
def test_the_check_finds_each_audit_fault(sentence):
    assert check.faults(sentence), sentence


@pytest.mark.parametrize("sentence", WHOLE)
def test_the_check_passes_whole_sentences(sentence):
    assert check.faults(sentence) == [], sentence


def test_a_broken_line_falls_back_to_the_note_words():
    source = "What if voice memos were summarised each week into one note?"
    result = {"text": "You wrote that what if voice memos were summarised each week into one note.", "grounding": [{"note_id": 5, "source": source, "sentence": "x"}]}
    #: Read aloud: "Your note says “What if voice memos were summarised each week into one note?”"
    assert check.mend(result)["text"] == f"Your note says “{source}”", result


def test_a_list_line_is_left_alone():
    result = {"text": "- [\"We do not rise](#/notes/6)", "grounding": [{"note_id": 6, "source": "We do not rise to the level of our goals.", "sentence": "x"}]}
    assert check.mend(result)["text"] == "- [\"We do not rise](#/notes/6)"


def _ask(client, session, monkeypatch, question):
    pin_clock(monkeypatch, NOW)
    seed(session)
    return _chat(client, question)["text"]


def test_a_quote_has_no_doubled_stop_or_stray_mark(client, session, monkeypatch):
    said = _ask(client, session, monkeypatch, "tell me a quote")
    #: Read aloud: "Your note says “We do not rise to the level of our goals. You fall to the level of your systems”."
    assert "You fall to the level of your systems" in said and check.faults(said) == [], said


def test_a_missing_temperature_names_the_dish_not_the_doing(client, session, monkeypatch):
    said = _ask(client, session, monkeypatch, "what temperature do I bake the lasagne at")
    #: Read aloud: "Your notes do not say a temperature for lasagne. The nearest is Lasagne: Bake for 40 minutes."
    assert "a temperature for lasagne." in said, said


def test_a_label_clause_is_not_what_was_bought(client, session, monkeypatch):
    said = _ask(client, session, monkeypatch, "what did I spend on groceries")
    #: Read aloud: "You paid $84 on groceries, going by “Prices: you spent $84 on groceries…”"
    assert said.startswith("You paid $84 on groceries"), said
    assert "for Prices" not in said, said
