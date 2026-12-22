"""A note with no name of its own is named by its day, from either form the day comes in."""

from __future__ import annotations

import pytest

from tessellate.ai.composer_threads import note_from, picture_name

#: Chat's notes carry the route's `written` words; a note read from the store carries `created_at`.
FORMS = ({"written": "Monday 12 October 2026, 18:00"}, {"created_at": "2026-10-12T18:00:00+00:00"})


@pytest.mark.parametrize("note", FORMS)
def test_the_day_is_said_from_either_form(note):
    assert note_from(note) == "your note from 12 October"
    assert picture_name(note) == "your picture from 12 October"


def test_a_note_with_no_day_says_so_plainly():
    assert note_from({}) == "a note of yours"
    assert picture_name({}) == "your picture with no title"
