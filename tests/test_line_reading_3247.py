"""A mistyped line is read as a whole (L-chat-3247): the words around a slip settle what it was, and a line with no
slip in it is left as it is."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tessellate.ai import line_reading, question_noise

CLEAN = json.loads((Path(__file__).parent / "fixtures" / "clean_lines_3247.json").read_text(encoding="utf-8"))


def _read(line: str, known=frozenset()) -> str:  # noqa: ANN001
    return question_noise.repair(question_noise.tidy(line), known=known)


@pytest.mark.parametrize(
    ("typed", "meant"),
    [
        ("whats on thare", "what is on there"),
        ("btu why", "but why"),
        ("whaty is due", "what is due"),
        ("sketck a cat", "sketch a cat"),
        ("lates notes", "latest notes"),
        ("the flaot valve", "the float valve"),
        ("what did i do last weak", "what did i do last week"),
        ("nots from yesterday", "notes from yesterday"),
        ("remind me to cal mum", "remind me to call mum"),
    ],
)
def test_the_owners_lines_of_the_day_are_understood(typed, meant):
    assert _read(typed) == meant


@pytest.mark.parametrize(
    ("typed", "meant"),
    [
        ("how may notes do I have", "how many notes do I have"),
        ("ho many notes do I have", "how many notes do I have"),
        ("were is the stats exam", "where is the stats exam"),
        ("what is thewifi password", "what is the wifi password"),
        ("how do Ipin a note", "how do I pin a note"),
        ("who do I change the theme", "how do I change the theme"),
        ("show me what is due thisweek", "show me what is due this week"),
    ],
)
def test_the_words_around_a_slip_settle_it(typed, meant):
    assert _read(typed) == meant


@pytest.mark.parametrize("line", ["who do I call about the lease", "who do I send the card to", "hat stand"])
def test_a_real_word_that_fits_stands(line):
    assert _read(line) == line


@pytest.mark.parametrize("kind", ["asked", "rare"])
def test_no_clean_line_is_changed(kind):
    """The false repairs over lines with no slip in them: questions and acts, and lines with rare words and names."""
    changed = {line: read for line in CLEAN[kind] if (read := _read(line)) != line}
    assert not changed


def test_a_word_of_the_notebook_is_never_changed():
    assert _read("what is thare", frozenset({"thare"})) == "what is thare"
    assert _read("notes on the flaot", frozenset({"flaot"})) == "notes on the flaot"


def test_a_close_second_reading_is_offered():
    unsure: list[dict] = []
    question_noise.repair("what is the tiem", unsure)
    assert [(u["typed"], u["chosen"], u["alternative"]) for u in unsure] == [("tiem", "time", "item")]


def test_code_capitals_and_figures_stand():
    line = "run parse_line on NASA iPhone 3pm v2.1 camelCase"
    assert line_reading.read(line.split(" ")) == []
