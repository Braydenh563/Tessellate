"""A person's own quote marks inside ours: the banner said a note's name as \u201c\u201cNever let\u2026, an opening mark where
a closing one belonged (the owner, 2026-12-22, of the Dashboard's hero)."""

from __future__ import annotations

import pytest

from tessellate.ai import composer_frame, greeting_fact, realise


@pytest.mark.parametrize(
    ("said", "held"),
    [
        ("plain words", "\u201cplain words\u201d"),
        ("\u201cNever let a good crisis go to waste\u201d", "\u201cNever let a good crisis go to waste\u201d"),
        ("\u201cNever let a good crisis go\u2026", "\u201cNever let a good crisis go\u2026\u201d"),
        ('Read "Deep Work" again', "\u201cRead \u2018Deep Work\u2019 again\u201d"),
        ("Read \u201cDeep Work\u201d again", "\u201cRead \u2018Deep Work\u2019 again\u201d"),
        ('Ask about ("tone")', "\u201cAsk about (\u2018tone\u2019)\u201d"),
        ("Read \u201cDeep Work by the\u2026", "\u201cRead Deep Work by the\u2026\u201d"),
        ("Don't lose the dog's lead", "\u201cDon't lose the dog's lead\u201d"),
    ],
)
def test_words_inside_our_marks_never_nest_a_double_mark(said, held):
    assert realise.in_quotes(said) == held


def test_a_note_that_opens_with_a_quote_is_named_with_one_pair():
    name = composer_frame.name_of({"content": "\u201cnever let a good crisis go to waste\u201d is what they said about the whole of that long year"})
    assert name.count("\u201c") == 1 and name.count("\u201d") == 1 and name[0] == "\u201c" and name[-1] == "\u201d"


def test_a_reminder_with_a_quoted_title_is_named_with_one_pair():
    assert greeting_fact._quoted('return "Deep Work" to the library') == "\u201cReturn \u2018Deep Work\u2019 to the library\u201d"  # noqa: SLF001
