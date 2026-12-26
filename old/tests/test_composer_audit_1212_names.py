"""Composer audit 2026-12-12 row 12 (L-chat-481): title-less and title-only
notes were named six ways, often as the grammatical subject of "has":
"“New deadlift PR today: 110kg. Felt…” has 110kg.", "Your Kyoto: Fushimi
Inari at sunrise, Arashiyama… note has Kyoto: ...", "From your Jonas note:
climbs at ...", "[Ice Breakers:]" (colon kept), "[Standup notes Raj is
blocked on the API keys.]" (title glued to body), and "which notes have no
title" listed To-do and Standup notes, which have one.

The name stays the owner's one name (HANDOVER, 2026-11-10: a title, else the
first line cut at about six words in quotes); what changes is that a clipped
quote is never a sentence's subject, a title loses its trailing colon and is
never glued to its body. Every answer sentence below is read aloud in the
assertions. Fixed clock."""

from __future__ import annotations

import re

from tests._clock import pin_clock
from tests._seed_composer_1212 import NOW, seed
from tests.test_chat_quiz_route_l283 import _chat

#: A clipped quote (it ends on its closing mark, often after "…") as the subject of "has".
_QUOTE_HAS = re.compile(r"[”…]\s+(?:also\s+)?has\b")


def test_a_clipped_quote_is_never_the_subject_of_has(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    seed(session)
    said = _chat(client, "what did I write about deadlifts")["text"]
    assert not _QUOTE_HAS.search(said), said
    #: Read aloud: "You noted gym maxes: squat 80kg, bench 60kg and deadlift 110kg."
    assert "You noted gym maxes: squat 80kg, bench 60kg and deadlift 110kg." in said, said
    assert "You noted a new deadlift PR today: 110kg." in said, said


def test_a_label_is_not_named_twice_as_a_note(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    seed(session)
    said = _chat(client, "what do I know about Kyoto")["text"]
    assert "Arashiyama… note" not in said and not _QUOTE_HAS.search(said), said
    #: The note's own line, whole: "Kyoto: Fushimi Inari at sunrise, Arashiyama bamboo grove, tea ceremony in Gion."
    assert "Kyoto: Fushimi Inari at sunrise, Arashiyama bamboo grove, tea ceremony in Gion." in said, said


def test_a_note_about_a_person_says_what_the_person_does(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    seed(session)
    for question in ("what is Jonas up to", "what do I know about Jonas"):
        said = _chat(client, question)["text"]
        assert "your Jonas note" not in said.lower(), (question, said)
        #: Read aloud: "Jonas climbs at the Northside gym on Thursdays, works in logistics and is moving to Berlin in June."
        assert said.startswith("Jonas climbs at the Northside gym on Thursdays, works in logistics and is moving to Berlin in June."), (question, said)


def test_a_first_line_title_is_a_title(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    seed(session)
    said = _chat(client, "which notes have no title")["text"]
    assert "Standup notes" not in said and "Todo" not in said, said
    #: 36 notes; the headed ones, "Standup notes", "To-do" and the "Ice Breakers:" list have titles.
    assert said.startswith("24 notes out of 36 have no title."), said


def test_a_title_keeps_no_trailing_colon(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    seed(session)
    said = _chat(client, "list my social notes")["text"]
    assert "[Ice Breakers](" in said and "Ice Breakers:]" not in said, said
