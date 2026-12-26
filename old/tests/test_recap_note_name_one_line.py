"""The recap names a one-line untitled note as the note peek does, by its first sentence, not six words that
run its body into the name (“Uni is done!! :D Just finished…”)."""

from __future__ import annotations

import re
from datetime import date, datetime

from tessellate.ai import activity

ONE_LINE = "Uni is done!! :D Just finished my last exam and I am so happy about it all."


def test_a_one_line_note_is_named_by_its_first_sentence():
    assert activity._note_name(ONE_LINE) == "Uni is done!!"


def test_the_recap_link_text_is_that_name():
    assert activity._link("note", 7, activity._note_name(ONE_LINE)) == "[**Uni is done!!**](#/notes/7)"


def test_a_note_with_more_lines_keeps_its_one_name():
    body = "Went running with Sam and then we got coffee\nWe talked about the trip."
    assert activity._note_name(body) == "“Went running with Sam and then…”"


def test_a_note_told_beside_other_things_done_keeps_its_verb():
    """The owner, 2026-12-25: "made the reminder X and thoughts on the garden": the note had lost its "wrote"."""
    at = datetime(2026, 12, 24, 9)
    mixed = [(at, "made", "reminder", "“Water the plants”"), (at, "made", "note", "“Garden”")]
    told = activity._by_day(mixed, {"“Garden”": "thoughts on the garden."})[at.date()]
    assert told[1] == "wrote thoughts on the garden"
    alone = activity._by_day(mixed[1:], {"“Garden”": "thoughts on the garden."})[at.date()]
    assert alone == ["thoughts on the garden"]


def test_a_span_inside_one_month_is_said_in_one_order(monkeypatch):
    """"(18 to December 25)": half the span was put in the reader's order, half was not."""
    span = activity._span(date(2026, 12, 18), date(2026, 12, 25), date(2026, 12, 25))
    assert re.fullmatch(r"18 to 25 December|December 18 to (?:December )?25", span), span


def test_a_span_is_said_month_first_whole(monkeypatch):
    """"(19 to December 26)" for a month-first reader (2026-12-26): the last day had been turned round on its own already."""
    from tessellate.core import calendar_words

    monkeypatch.setattr(calendar_words, "reads_month_first", [lambda: True])
    assert activity._span(date(2026, 12, 19), date(2026, 12, 26), date(2026, 12, 26)) == "December 19 to 26"
    assert activity._span(date(2025, 12, 19), date(2025, 12, 26), date(2026, 12, 26)) == "December 19 to 26, 2025"
