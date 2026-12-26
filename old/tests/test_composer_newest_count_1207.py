"""A count said in a newest-notes question is the count listed (the owner, 2026-12-07: "the last 7 notes" gave five)."""

from tests.test_composer_688 import NOTES, ask

NEWEST = sorted(NOTES, key=lambda n: n["created_at"], reverse=True)


def test_the_count_asked_is_the_count_listed():
    result = ask("what were the last 7 notes I wrote", NEWEST, recent=True)
    assert result["text"].startswith("Your seven newest notes"), result["text"][:60]
    assert result["text"].count("\n- ") == 7


def test_no_count_still_lists_five():
    assert ask("what did I write recently", NEWEST, recent=True)["text"].startswith("Your five newest notes")
