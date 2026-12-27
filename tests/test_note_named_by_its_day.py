"""A picture is named by its day, from either form the day comes in; a note by its words and its day, never the day alone."""

from __future__ import annotations

import pytest

from tessellate.ai.composer_threads import of_its_day, picture_name

#: Chat's notes carry the route's `written` words; a note read from the store carries `created_at`.
FORMS = ({"written": "Monday 12 October 2026, 18:00"}, {"created_at": "2026-10-12T18:00:00+00:00"})


@pytest.mark.parametrize("note", FORMS)
def test_the_day_is_said_from_either_form(note):
    #: Moved from the base: a note is never named by its day alone; its first words and its day (`note_from` is gone). The same for the other changed asserts in this file.
    assert of_its_day(note, "“Uni days…”") == "your note “Uni days…” of 12 October"
    assert picture_name(note) == "your picture from 12 October"


def test_a_note_with_no_day_says_so_plainly():
    assert of_its_day({}, "“Uni days…”") == "your note “Uni days…”"
    assert picture_name({}) == "your picture with no title"
