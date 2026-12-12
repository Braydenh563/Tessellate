"""Composer audit 2026-12-12 row 5 (L-chat-474), in part: "Booked for 18
December at 10:30" says when the thing is, not that the writer booked it;
it was said back as "You booked for 18 December at 10:30"."""

from __future__ import annotations

import pytest

from tessellate.ai.composer_digest_sentences import _second_person


@pytest.mark.parametrize("line", ["Booked for 18 December at 10:30", "Scheduled for Friday at 3pm", "Moved to Thursday", "Booked in for 3 March"])
def test_a_thing_set_for_a_day_is_not_the_writers_act(line):
    assert not _second_person(line).lower().startswith("you "), _second_person(line)


@pytest.mark.parametrize(("line", "said"), [("Booked flights to Lisbon", "you booked flights to Lisbon"), ("Baked banana bread", "you baked banana bread")])
def test_a_diary_line_is_still_the_writers(line, said):
    assert _second_person(line) == said
