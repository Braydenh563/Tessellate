"""L-chat-64, `inflect`'s first use: `realise.count_noun` counted "two boxs", "three matchs" and said "a hour"; the
plural and the article of a plain word now come from `inflect`, and a word it should not touch (a unit, a capital) keeps
the old rule."""

from __future__ import annotations

import pytest

from tessellate.ai import realise


@pytest.mark.parametrize(
    ("n", "noun", "said"),
    [(2, "box", "two boxes"), (3, "match", "three matches"), (2, "wish", "two wishes"), (2, "analysis", "two analyses"),
     (2, "category", "two categories"), (5, "note", "five notes"), (2, "person", "two people"), (2, "day", "two days"), (3, "key", "three keys")],
)
def test_the_plural_of_a_plain_word(n, noun, said):
    assert realise.count_noun(n, noun) == said


@pytest.mark.parametrize(("noun", "said"), [("hour", "an hour"), ("note", "a note"), ("umbrella", "an umbrella"), ("day", "a day"), ("user", "a user"), ("hour", "an hour")])
def test_the_article_follows_the_sound(noun, said):
    assert realise.count_noun(1, noun, article=True) == said


def test_a_unit_or_a_name_keeps_the_old_rule():
    assert realise.count_noun(2, "km") == "two kms" and realise.count_noun(1, "km") == "one km"
    assert realise.count_noun(2, "MP") == "two MPs"


#: L-chat-381 (owner 2026-12-07, library utilisation): the digest's own a/an and plural helpers picked by the first
#: letter and added "s", so a section kind or a list head said "activitys", "a hour long call" and "an user story".
#: They now go through `realise`, and a phrase of plain lower-case words reaches `inflect` whole.
@pytest.mark.parametrize(
    ("noun", "said"),
    [("case study", "case studies"), ("activity", "activities"), ("psych lecture", "psych lectures"), ("phase", "phases"), ("box", "boxes"), ("km", "kms")],
)
def test_a_phrase_is_pluralised_whole(noun, said):
    assert realise.plural_of(noun) == said


@pytest.mark.parametrize(
    ("head", "said"),
    [("hour long call", "an hour long call"), ("user story", "a user story"), ("honest review", "an honest review"), ("warm up", "a warm up"), ("apple", "an apple"), ("one on one", "a one on one")],
)
def test_a_phrase_takes_the_article_of_its_sound(head, said):
    assert realise.with_article(head) == said


def test_the_digest_says_kinds_and_heads_through_realise():
    from tessellate.ai import composer_digest, composer_digest_gist, composer_threads

    assert composer_digest_gist._parts_said(["the Opener", "the Close"], "activity") == "it's in two activities: the Opener and the Close"
    assert composer_threads.with_article("hour long call") == "an hour long call"
    assert composer_threads.with_article("key points") == "key points"
    assert composer_digest._without_new("bought a new hour glass") == "bought an hour glass"
    assert composer_digest._without_new("got an new user manual") == "got a user manual"
