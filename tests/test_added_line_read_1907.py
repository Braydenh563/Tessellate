"""A short line added to the end of a note is part of what the note says (L-chat-1907)."""

from __future__ import annotations

import pytest

from tessellate.ai import wiring

wiring.register()

from tessellate.ai import composer_read  # noqa: E402

BODY = "Milk, eggs, oats, coffee beans and spinach."


def _texts(content: str) -> list[str]:
    return [s.text for s in composer_read.read_note({"id": 1, "content": content}, 0).sentences]


@pytest.mark.parametrize("added", [["Bread"], ["Rye bread"], ["Bread", "Jam"]])
def test_lines_added_at_the_end_are_read(added):
    assert _texts("\n\n".join(["# Groceries", BODY, *added])) == [BODY, *added]


def test_a_short_line_with_more_under_it_is_still_a_heading():
    assert "Ideas" not in _texts(f"# Trip\n\n{BODY}\n\nIdeas\n\nWalk the coast path from the harbour.")


def test_a_fragment_sentence_is_still_no_claim():
    assert _texts(f"# Trip\n\n{BODY} Booked.") == [BODY]
