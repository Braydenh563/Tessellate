"""A price written with no currency sign is a price: "when is the car service", then "how much does it cost", said none of
the notes give one while the note reads "It costs 320" (L-chat-3402)."""

from __future__ import annotations

import importlib
import pytest

from tessellate.ai import composer_digest_cues as cues
from tests import _typo_lines as lines

importlib.import_module("tessellate.ai.composer")  # the digest is read through the composer


@pytest.fixture(scope="module")
def book(tmp_path_factory):  # noqa: ANN001, ANN201
    client, _session, close = lines.notebook(tmp_path_factory.mktemp("price"))
    yield client
    close()


@pytest.mark.parametrize("ask", ["how much does it cost", "what does it cost", "how much is it"])
def test_a_price_asked_as_a_follow_on_is_the_notes(book, ask: str) -> None:  # noqa: ANN001
    said = lines.ask(book, ask, "when is the car service")["text"]
    assert "320" in said and "give a price" not in said, said


@pytest.mark.parametrize(("line", "is_price"), [
    ("It costs 320.", True), ("I paid about 45 for it.", True), ("The price is 1,200.50", True),
    ("She pays 3 bills on Fridays.", False), ("It cost 2 weeks of work.", False), ("The car is booked for 27 November.", False),
])
def test_only_an_amount_after_a_price_word_counts(line: str, is_price: bool) -> None:
    assert bool(cues.BARE_PRICE.search(line)) is is_price
