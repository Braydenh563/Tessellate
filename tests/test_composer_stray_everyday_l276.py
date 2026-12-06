"""L-chat-276: a question whose only matching words are everyday words ("come", "room")
is answered as unfound, never with the nearest note quoted on that word.

Asked through `/chat/stream` with no model over the voice_1110 notebook at its fixed clock.
"""

from __future__ import annotations

import pytest

from tests.test_composer_route_688 import _ask
from tests.test_phrasing_real_1111 import _CITES, _fixed_now, notebook  # noqa: F401  (fixtures)


@pytest.mark.parametrize("question", ["what day does the bin lorry come", "which meeting room is booked for the board"])
def test_everyday_words_alone_do_not_quote_a_note(client, notebook, question):  # noqa: F811
    said = _ask(client, question, use_tools=False)["text"]
    assert not _CITES.search(said), said
    assert "**" not in said, said


def test_greetings_and_typos_are_not_missing_words():
    """"hey wat did i write abt the garden" asks only about the garden: the greeting and
    the typed-short words are no subject a note must hold (Tests 3.12 leg 1, 9 broad answers of 10)."""
    from tessellate.ai.composer_empty import _content_words

    assert _content_words("hey wat did i write abt the garden", ["garden"]) == [("garden", "garden")]
