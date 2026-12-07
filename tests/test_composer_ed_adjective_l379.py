"""An "-ed" word opening a list of adjectives is not the writer's act (L-chat-379)."""

from tessellate.ai.composer_digest_sentences import _second_person


def test_an_adjective_list_is_not_said_as_you():
    said = _second_person("Refined, non-corny pickup and conversation starters.")
    assert not said.lower().startswith("you"), said


def test_a_list_of_acts_is_still_said_as_you():
    assert _second_person("Cleaned, cooked and slept.").startswith("you cleaned")
    assert _second_person("Baked bread, then iced the cake.").startswith("you baked")
    assert _second_person("Finished, then went home.").startswith("you finished")
