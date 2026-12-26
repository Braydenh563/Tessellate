"""L-chat-685, 688: a gap is cut from inside one sentence, never a label before it, and a range is blanked whole."""

from __future__ import annotations

from tessellate.ai import study

NOTE = ("# Gym routine\n\nTraining Split:\nThe split follows this structure: Pull, Push, Legs, Rest.\n\n"
        "Schedule:\nGo to the gym 4-5 days a week.\n\nFrequency:\nTrain every other day, with one full rest day each week.")


def test_no_gap_is_a_label_and_no_sentence_carries_one():
    deck = [c for c in study.cards(NOTE, facts=True) if c.kind == "gap"]
    assert deck
    for card in deck:
        assert not card.a.endswith(":")
        assert not any(label in card.q for label in ("Schedule:", "Frequency:", "Training Split:"))


def test_a_range_is_one_answer():
    cards = [c for c in study.cards(NOTE, facts=True) if "gym" in c.q]
    assert cards and cards[0].a in ("4-5 days", "4-5") and "____ a week" in cards[0].q


def test_naming_the_subject_is_close_and_the_sentence_is_shown_whole_689():
    card = next(c for c in study.cards(NOTE, facts=True) if "gym" in c.q)
    assert study.grade("gym", card) == "close"
    assert study.grade("pizza", card) == "wrong"
    assert study.whole(card) == "Go to the gym 4-5 days a week."


def test_a_question_nobody_can_answer_is_never_asked_nor_retried_693():
    from tessellate.ai.study import Card, answerable

    assert not answerable(Card("Fill the gap: ____", "Frequency:", "gap"))
    assert not answerable(Card("Fill the gap: Train ____ and ____ often", "twice", "gap"))
    assert not answerable(Card("Fill the gap: Schedule: ____", "gym", "gap"))
    assert answerable(Card("Fill the gap: Go to the ____ 4-5 days a week.", "gym", "gap"))
    assert answerable(Card("What is a primary key?", "A column that identifies each row.", "pair"))
