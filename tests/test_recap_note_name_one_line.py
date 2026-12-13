"""The recap names a one-line untitled note as the note peek does, by its first sentence, not six words that
run its body into the name (“Uni is done!! :D Just finished…”)."""

from __future__ import annotations

from tessellate.ai import activity

ONE_LINE = "Uni is done!! :D Just finished my last exam and I am so happy about it all."


def test_a_one_line_note_is_named_by_its_first_sentence():
    assert activity._note_name(ONE_LINE) == "Uni is done!!"


def test_the_recap_link_text_is_that_name():
    assert activity._link("note", 7, activity._note_name(ONE_LINE)) == "[**Uni is done!!**](#/notes/7)"


def test_a_note_with_more_lines_keeps_its_one_name():
    body = "Went running with Sam and then we got coffee\nWe talked about the trip."
    assert activity._note_name(body) == "“Went running with Sam and then…”"
