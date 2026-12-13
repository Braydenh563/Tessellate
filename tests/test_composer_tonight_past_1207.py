"""A note that says what happened "tonight" in a past verb is not read later as a plan (the owner, 2026-12-07)."""

from tessellate.ai.composer_digest_sentences import _was_going


def test_an_irregular_past_is_not_made_a_plan():
    assert _was_going("I thought the movie I saw was good") == "I thought the movie I saw was good"
    assert _was_going("you went to the gym") == "you went to the gym"


def test_a_plain_present_is_still_a_plan():
    assert _was_going("I start the first one") == "I was going to start the first one"
