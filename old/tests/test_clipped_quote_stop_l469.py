"""L-chat-469 (the owner, 2026-12-12): the dashboard's line under the
greeting read Your last note was “I've actually done legs the past…”. with a
stop after a clipped quote. The sentence is closed in one place
(`realise.mend_stops`), so a clip's "…" ends it there for every frame."""

from __future__ import annotations

from datetime import date

import pytest

from tessellate.ai import composer_compose, composer_voice, realise

TODAY = date(2026, 12, 12)
LEGS = ("I've actually done legs the past three sessions in a row and my knees are starting to complain about it, "
        "so next week is upper body only")


@pytest.mark.parametrize("seed", range(6))
def test_the_line_under_the_greeting_ends_a_clipped_quote_once(seed):
    notes = [{"id": 1, "content": LEGS, "category": "Gym", "created_at": "2026-11-11T09:00:00"}]
    said = composer_voice.today_line(notes, today=TODAY, seed=seed)
    text = said["text"] if said else ""
    assert "…" in text, text
    assert "…”." not in text and "…." not in text, text


@pytest.mark.parametrize("said, mended", [
    ("Your last note was “I've actually done legs the past…”.", "Your last note was “I've actually done legs the past…”"),
    ("You left off with [Leg day plan…](#/notes/3).", "You left off with [Leg day plan…](#/notes/3)"),
    ("Your last note was “Leg day”.", "Your last note was “Leg day”."),
    ("Your last note was “Leg day?”.", "Your last note was “Leg day?”"),
    ("I waited... and then left.", "I waited... and then left."),
])
def test_a_clipped_quote_ends_the_sentence_and_a_whole_one_keeps_its_stop(said, mended):
    assert realise.mend_stops(said) == mended


def test_every_last_note_frame_is_closed_the_same_way():
    for voice in ("natural", "terse", "formal", "playful"):
        mood = composer_compose.mood_of("hi", voice=voice, seed="l469", intent="greeting")
        assert "…”." not in composer_compose.frame("w_last", mood, last="“I've actually done legs the past…”")
        assert composer_compose.frame("w_last", mood, last="“Leg day”").endswith("”.")
