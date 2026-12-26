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
    #: A past form after has, have or had (L-chat-3403).
    ("i has went to the shop.", "I have gone to the shop."),
    ("I had went home.", "I had gone home."),
    ("She has already came back.", "She has already come back."),
    ("I've did the forms.", "I've done the forms."),
    ("We should have took the train.", "We should have taken the train."),
    ("Have you ever saw it?", "Have you ever seen it?"),
    ("The team has wrote the plan, and they has sent it.", "The team has written the plan, and they have sent it."),
    ("They hadn't ate.", "They hadn't eaten."),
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
        "The car I had broke down.",
        "What I had went well.",
        "The lunch we had came with a drink.",
        "One of you has the key.",
        "I have rose bushes and I have got a saw.",
        "I have saw blades in the shed.",
        "I went, she came and we took the train.",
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


@pytest.mark.parametrize(
    "typed, made",
    [("I buyed milk.", "I bought milk."), ("She goed home and thinked about it.", "She went home and thought about it."),
     ("We catched the bus.", "We caught the bus."), ("He teached the class.", "He taught the class."),
     ("They runned and swimmed.", "They ran and swam."), ("I bringed it.", "I brought it."), ("She telled me.", "She told me."),
     ("I have buyed it.", "I have bought it."), ("It has breaked.", "It has broken."), ("We had taked the car.", "We had taken the car."),
     ("I has went to the shop yesterday.", "I went to the shop yesterday."), ("We have saw it last week.", "We saw it last week."),
     ("She has ate two days ago.", "She ate two days ago."), ("I have went there since last week.", "I have gone there since last week."),
     ("I has went. Yesterday was long.", "I have gone. Yesterday was long.")],
)
def test_a_regularised_verb_and_a_finished_time_are_put_right(typed, made):
    """L-chat-3665: "buyed" stayed, and "has went ... yesterday" became "have gone ... yesterday"."""
    assert proofread.proofread(typed)[0] == made


@pytest.mark.parametrize(
    "line",
    ["The seed singed and the ringed bird waked.", "The leaded window was hanged.", "He putted on the green and felt teared up.",
     "She lighted the lamp."],
)
def test_a_real_word_that_looks_regularised_stays(line):
    assert proofread.proofread(line)[0] == line
