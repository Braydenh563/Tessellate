"""A mistyped line is read as a whole (L-chat-3247): the words around a slip settle what it was, and a line with no
slip in it is left as it is."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests._clock import cpu_now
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


def test_the_table_of_misspellings_holds_no_row_for_a_word_nobody_writes():
    """The table of common misspellings had "dyas" for "dryas" (a flower): "in 2 dyas" was "in 2 dryas"."""
    assert question_noise.repair("in 2 dyas") == "in 2 days"
    assert question_noise.repair("remind me in 3 dyas to pay rent") == "remind me in 3 days to pay rent"
    #: A word that is only misspelt that way is still read from the table.
    assert question_noise.repair("withold the rent") == "withhold the rent"


@pytest.mark.parametrize("name", "Theo Liam Connor Grayson Valentina Megan Jameson Ian Priya".split())
def test_a_first_name_nobody_told_it_is_never_respelt(name):
    """"ring theo tomorrow" was read as "ring them tomorrow", and "Connor" as "conn or"."""
    for line in ("ring {} tomorrow", "what did {} say about the trip", "remind me to email {} on friday"):
        for typed in (name, name.lower()):
            assert question_noise.repair(line.format(typed)) == line.format(typed)
    assert question_noise.repair("ring Jace tomorrow") == "ring Jace tomorrow"


@pytest.mark.parametrize("line", ["qzxv wplk", "fghj wrtp", "wplk qzxv brmft"])
def test_letters_beside_letters_are_read_as_nothing(line):
    assert question_noise.repair(line) == line


@pytest.mark.parametrize("line", ["we met the the supplier", "heyy", "no need to set a reminder"])
def test_a_word_typed_twice_and_a_hello_drawn_out_stand(line):
    """"the the" became "them the", and "heyy" was answered as a plain "hey"."""
    assert question_noise.put_right(line) == line
    assert question_noise.put_right("whatt did I write last week") == "what did I write last week"


def test_a_run_of_letters_longer_than_any_word_costs_nothing():
    a = cpu_now()
    question_noise.repair("a" * 10_000 + " or b which one")
    assert cpu_now() - a < 1.0


@pytest.mark.parametrize("name", "amy axel brody callum colton easton gabriella greyson jace kinsley maeve norah tegan xander".split())
def test_a_first_name_typed_in_lower_case_stands(name):
    """L-chat-3401: "greyson" was read as "greys on"."""
    for line in (f"call {name} tomorrow", f"what did {name} say"):
        assert _read(line) == line
