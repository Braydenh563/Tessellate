"""A tool's own scan reads words by meaning once the words as typed find nothing (L-chat-464)."""

from __future__ import annotations

from tessellate.ai import loose_match


def _first(query: str, texts: list[str]) -> list[str]:
    """What the scan keeps: the texts the first test that holds any keeps."""
    for test in loose_match.tests(query):
        if kept := [t for t in texts if test(t)]:
            return kept
    return []


def test_a_plural_finds_its_singular_before_any_related_word():
    texts = ["receipt.jpg a till receipt from the hardware store", "tax-return-2025.xlsx"]
    assert _first("taxes", texts) == ["tax-return-2025.xlsx"]


def test_a_related_word_finds_what_no_typed_word_does():
    assert _first("new users registering", ["Signup flow flowchart", "Deploy pipeline build test ship"]) == ["Signup flow flowchart"]
    assert _first("purchase slip", ["a till receipt from the hardware store", "a sunset over a temple"]) == ["a till receipt from the hardware store"]


def test_request_words_are_not_searched_and_a_bare_word_adds_nothing():
    assert loose_match.things("the arrows for the launch", related=False) == [
        ["arrows", "arrow"], ["launch"],
    ]
    assert loose_match.tests("the") == []


def test_any_word_counts_only_through_a_related_word():
    """"budget nothing" holds a typed word but not every one: the scan still finds nothing."""
    assert _first("budget nothing", ["Budget review on Friday"]) == []
