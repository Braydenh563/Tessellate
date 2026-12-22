"""What the no-model proofreader and the formal pass leave alone and put right
(the blind test of Improve writing, 2026-12-22: words inside quotes were
changed, a doubled word was called fine, "definitely" went out as a filler).
"""

from __future__ import annotations

import pytest

from tessellate.ai import composer_edit, composer_tidy, proofread

PUT_RIGHT = [
    ("We met in order to to talk about the the budget of $20.", "We met in order to talk about the budget of $20."),
    ("The the lid is loose.", "The lid is loose."),
    ("I have a oppinion on it.", "I have an opinion on it."),
    ("It was an hoping sort of day.", "It was an hoping sort of day."),
    ("We could of gone earlier.", "We could have gone earlier."),
    ("We could of met.", "We could have met."),
    ("They shouldn't of been there.", "They shouldn't have been there."),
    ("We dont know, and it isnt here.", "We don't know, and it isn't here."),
    ("Im sure thats fine.", "I'm sure that's fine."),
    ("I cant go.", "I can't go."),
]


@pytest.mark.parametrize(("typed", "read"), PUT_RIGHT)
def test_proofreading_puts_it_right(typed, read):
    assert proofread.proofread(typed)[0] == read


@pytest.mark.parametrize(
    "kept",
    [
        'She said "we dont have teh time" on Monday.',
        "She said “we dont have teh the time. ok” on Monday.",
        "Run `teh the the. ok` first.",
        "She had had enough, and that that was so is plain.",
        "It was very very cold.",
        "We could of course go by train.",
        "The band The The played.",
        "Its colour is odd, and the well is ill placed.",
    ],
)
def test_proofreading_leaves_it_alone(kept):
    assert proofread.proofread(kept)[0] == kept


def test_it_says_every_kind_of_change_and_how_many():
    text = "I recieve teh letter adn a definately odd thing occured in the the hall."
    said = proofread.said(proofread.proofread(text)[1], text)
    assert "put right 5 spellings" in said and "and 1 more" in said and "took out 1 doubled word" in said, said


@pytest.mark.parametrize(
    ("typed", "made"),
    [
        ('She said "we dont have the time" and left.', 'She said "we dont have the time" and left.'),
        ("She is definitely right.", "She is definitely right."),
        ("She had had enough.", "She had had enough."),
        ("That is not very good, and it isn't quite done.", "That is not very good, and it is not quite done."),
        ("We don't really know.", "We do not really know."),
    ],
)
def test_the_formal_pass_keeps_quotes_and_meaning(typed, made):
    assert composer_tidy.formally(typed) == made
    assert composer_edit.improved_by_rule(typed, "more formal")["improved"] == made


def test_make_concise_says_where_spelling_is_mended():
    assert "Proofread" in composer_edit.improved_by_rule("Come in order to eat.")["said"]
