"""A topic asked about as a whole, answered across its notes (the owner, 2026-12-07).

"I feel like the composer response could have been better": "social skill
notes" in Ask, no model, over five notes filed in Social Connections. The
composer answered from one of them: the guide's first sentence with ", from
your note ..." tacked on, an "Also:" line glued with "; " after a quoted
question, every mark on note 1, and a follow-on "What does Social like?".

Measured cause: decision 64 says the notes about a topic are those filed
under it when two or more are, but the digest picked its members by the most
topic words a note holds, so the guide (two words) shut out the four notes
holding one. One member is no overview, so the answer fell to a single note's
fact shape. Through the real `/chat/stream`, no model, on a fixed clock.
"""

from __future__ import annotations

import json
import re

import pytest

from tessellate.ai import composer_turn_frame, composer_digest_lines
from tessellate.entry import manager
from tests._clock import SUITE_NOW, pin_clock

GUIDE = """# The Complete Social Skills Guide

This guide covers the full spectrum of initiating and sustaining genuine social connections.

Phase 1: The Opener (Ice Breakers)

Before diving into deeper conversation, use light-hearted ice breakers like "If you were a spice, which one would you be and why?" or "What's the most adventurous thing you've ever done?" These help ease tension and showcase your playful side.

Phase 2: The Conversation

Here are some refined, non-corny pickup and conversation starters. Start with genuine conversation and interest. Authentically compliment her style or intelligence to build immediate rapport. Keep it relaxed rather than over-the-top.

Phase 3: Follow-Up Questions

After making an initial connection, ask follow-up questions that reflect genuine interest."""

ICE = """# Ice Breakers:

- Before diving into deeper conversation, use light-hearted ice breakers like "If you were a spice, which one would you be and why?" or "What's the most adventurous thing you've ever done?" These help ease tension and showcase your playful side."""

STARTERS = """# Conversation starters

Here are some refined, non-corny pickup and conversation starters. Start with genuine conversation and interest. Authentically compliment her style or intelligence to build immediate rapport."""

FOLLOW = """# Follow- Up Questions:

After making an initial connection, ask follow-up questions that reflect genuine interest. Ask what they thought of it, not just whether they liked it."""

PERSONAL = "I had work today and a friend was sad so I stayed with her for a bit :("

JOKE = "# A joke\n\nWhy did the scarecrow win an award? He was outstanding in his field."

IT = "# IT subjects\n\nThe IT course covers networking, databases and systems analysis. Skills needed: troubleshooting and documentation."


@pytest.fixture(autouse=True)
def _scratch(tmp_path, monkeypatch):
    monkeypatch.setenv("TESSELLATE_DATA_DIR", str(tmp_path))
    pin_clock(monkeypatch, SUITE_NOW)


def _seed(session) -> dict[str, int]:
    ids = {}
    for key, body in (("guide", GUIDE), ("ice", ICE), ("starters", STARTERS), ("follow", FOLLOW), ("personal", PERSONAL)):
        ids[key] = manager.create_entry(session, body, category_name="Social Connections").id
    ids["joke"] = manager.create_entry(session, JOKE, category_name="Jokes").id
    ids["it"] = manager.create_entry(session, IT, category_name="Study").id
    session.commit()
    return ids


def _ask(client, question: str) -> dict:
    events: dict[str, list] = {}
    with client.stream("POST", "/chat/stream", json={"question": question}) as response:
        assert response.status_code == 200
        for line in response.iter_lines():
            if line.strip():
                event = json.loads(line)
                events.setdefault(event["type"], []).append(event)
    events["text"] = "".join(e["delta"] for e in events.get("answer", []))
    return events


def _marks(events: dict) -> list[int]:
    grounding = (events.get("grounding") or [{}])[0]
    return [s.get("note_id") for s in grounding.get("sentences", [])]


def test_a_topic_ask_says_what_every_note_filed_under_it_holds(client, session):
    """(a), (d): five notes filed in Social Connections are five notes about social skills."""
    ids = _seed(session)
    events = _ask(client, "social skill notes")
    text = events["text"]
    assert re.search(r"\bfive notes\b", text, re.I), text
    social = {ids[k] for k in ("guide", "ice", "starters", "follow", "personal")}
    cited = set(_marks(events))
    assert len(cited & social) >= 3, (cited, text)
    assert not cited & {ids["joke"], ids["it"]}, (cited, text)


def test_the_answer_does_not_open_on_a_pasted_sentence(client, session):
    """(b): "This guide covers ..., from your note The Complete Social Skills Guide." was the lead."""
    _seed(session)
    text = _ask(client, "social skill notes")["text"]
    first = text.strip().splitlines()[0]
    assert ", from your note" not in first, text
    assert not first.startswith("This guide covers"), text
    assert "After making an initial connection." not in text, text


def test_two_sentences_after_a_quoted_question_are_two_sentences():
    """(c): '... ever done?"; These help ease tension' was a "; " run."""
    joined = composer_digest_lines._join([  # noqa: SLF001
        'use ice breakers like "If you were a spice, which one would you be and why?" or "What\'s the most adventurous thing you\'ve ever done?"',
        "These help ease tension and showcase your playful side.",
    ])
    assert '?"; ' not in joined, joined
    assert 'ever done?" These help ease tension' in joined, joined


def test_advice_after_a_gerund_clause_is_not_split_into_a_fragment():
    """"After making an initial connection, ask questions that reflect ..." was said as
    "After making an initial connection." with the advice cut off as a to-do."""
    body = "After making an initial connection, ask follow-up questions that reflect genuine interest"
    assert composer_digest_lines._action_of(body) == ("", body)  # noqa: SLF001
    assert composer_digest_lines._action_of("After lunch, call mum")[0] == "call mum"  # noqa: SLF001


def test_these_and_those_start_a_sentence():
    """(c): "These are ..." is a whole sentence, joined by a stop, never a ";"."""
    assert composer_digest_lines._a_sentence("These are the ones that help ease tension.")  # noqa: SLF001
    assert composer_digest_lines._a_sentence("Those were the best ones.")  # noqa: SLF001
    assert composer_digest_lines._join(["Pick a light opener", "These are the ones that work"]) == "Pick a light opener. These are the ones that work"  # noqa: SLF001


def test_a_title_word_the_question_typed_in_lower_case_is_no_person():
    """(e): "What does Social like?": the guide's title is title case and its body says "her"."""
    lead = {"content": GUIDE, "title": "The Complete Social Skills Guide"}
    assert composer_turn_frame._person("social skill notes", lead) == ""  # noqa: SLF001


def test_a_name_the_note_writes_as_a_name_is_still_the_person():
    """The rule (e) narrows: Anna is named mid-sentence and the question asks after her."""
    lead = {"content": "# Anna\n\nBirthday on 3 May. She likes tulips and I asked Anna about the party.", "title": "Anna"}
    assert composer_turn_frame._person("what does anna like", lead) == "Anna"  # noqa: SLF001


def test_no_follow_on_treats_the_category_as_a_person(client, session):
    """(e), through the route: no chip or next question asks what "Social" likes."""
    _seed(session)
    events = _ask(client, "social skill notes")
    frame = (events.get("frame") or [{}])[0].get("frame") or {}
    assert frame.get("person", "") == "", frame
    grounding = (events.get("grounding") or [{}])[0]
    said = json.dumps([grounding.get("next"), events.get("chips"), events.get("followups")])
    assert "Social like" not in said, said


def test_notes_filed_under_the_topic_rank_above_a_note_that_only_shares_a_word(session):
    """(f): an IT note holding "skills" ranked third above the Social Connections notes.
    For a topic ask the pool's notes filed under the topic come first."""
    from tessellate.api import chat_pool
    from tessellate.repo import notes as notes_repo

    ids = _seed(session)
    it = notes_repo.find(session, ids["it"])
    guide = notes_repo.find(session, ids["guide"])
    pool = chat_pool._widened(session, "social skill notes", [guide, it])  # noqa: SLF001
    order = [e.id for e in pool]
    social = [ids[k] for k in ("guide", "ice", "starters", "follow", "personal")]
    assert set(social) <= set(order), order
    assert max(order.index(i) for i in social) < order.index(ids["it"]), order
