"""A possessive in a value question stays one: "Jo's lessons" was read and said back as "jo is lessons"."""

from __future__ import annotations

from tessellate.ai import composer_slot_words


def test_only_a_question_word_or_pronoun_opens_to_is():
    assert composer_slot_words.tokens("what's the price") == ["what", "is", "the", "price"]
    assert composer_slot_words.tokens("when is Jo’s party") == ["when", "is", "jo's", "party"]


def test_the_thing_is_said_with_its_owner_and_without_the_asking_verb():
    note = "Jo's swimming lessons are on Mondays. The cat's vaccinations are due soon."
    assert composer_slot_words.thing("jo's swimming lessons", note) == "Jo's swimming lessons"
    assert composer_slot_words.thing("the cat's vaccinations due", note) == "the cat's vaccinations"
