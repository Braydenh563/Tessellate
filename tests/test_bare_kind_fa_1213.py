"""A bare noun naming an app thing answers about that thing (the owner, 2026-12-13).

The owner typed "files" in Ask and got their "test-checklist" note quoted,
because it says "file dialogue". A one-word message naming a kind the Library
holds ("files", "images", "recordings", "code files") lists that kind with
its links and says what else the Library holds, with counts, as "my files"
does; never a weakly matching note. The same reader with a model or none
(CHAT_PLAN decision 75). Fixed clock.
"""

from __future__ import annotations

import pytest

from tests.test_composer_every_kind_lane_p import chat  # noqa: F401  # the fixture


@pytest.mark.parametrize(("question", "link"), [
    ("files", "[**garden-list.txt**](#/library/file/"),
    ("Files?", "[**garden-list.txt**](#/library/file/"),
    ("the files", "[**garden-list.txt**](#/library/file/"),
    ("images", "[**garden.png**](#/library/image/"),
    ("photos", "[**garden.png**](#/library/image/"),
    ("code files", "[**garden.py**](#/docs/3)"),
    ("diagrams", "[**Garden flow**](#/docs/2)"),
])
def test_a_bare_kind_lists_that_kind(chat, question, link):  # noqa: F811
    said = chat(question)
    assert link in said, said
    assert said.startswith("You have"), said  # the listing leads, never a quoted note


@pytest.mark.parametrize("question", ["files", "images"])
def test_a_bare_kind_says_what_else_the_library_holds_with_counts(chat, question):  # noqa: F811
    said = chat(question)
    assert "one note" in said and "three documents" in said and "one board" in said, said
    assert "Your library also holds" in said, said


def test_no_recordings_said_bare(chat):  # noqa: F811
    said = chat("recordings")
    assert "You have no recordings yet." in said, said
    assert "Not sure what you mean" not in said, said


@pytest.mark.parametrize("question", ["files about tomatoes", "my files are a mess"])
def test_a_kind_with_more_words_is_not_the_bare_listing(chat, question):  # noqa: F811
    assert "Your library also holds" not in chat(question)
