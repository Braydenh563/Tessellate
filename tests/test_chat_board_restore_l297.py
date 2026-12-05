"""Put a removed whiteboard item back with no model (L-chat-297): the sentence reads the log of what
Chat took off, finds the item by its words and runs the agent's restore_board_item, with Undo."""

from __future__ import annotations

import pytest

from tessellate.ai import board_acts
from tests.test_board_acts_1114 import _fixed_now, _run, _sketches  # noqa: F401  (autouse clock)
from tests.test_parity_acts_1110 import card_of, confirm, stream, undo


@pytest.mark.parametrize("text, name, kind", [
    ("put the Launch shape back on the whiteboard", "Launch", "shape"),
    ("put the Q4 plan sticky back on the board", "Q4 plan", "text"),
    ("bring the Boiler service card back to the whiteboard", "Boiler service", "card"),
    ("please put the Launch frame back onto my whiteboard", "Launch", "frame"),
])
def test_the_reader_finds_the_item_to_bring_back(text, name, kind):
    assert board_acts.read(text) == {"intent": "board_restore", "name": name, "kind": kind}


def test_a_removed_shape_comes_back_after_confirm_and_goes_again_on_undo(client, session):
    _run(client, "draw a rectangle that says Launch on the whiteboard")
    _run(client, "take the Launch shape off the whiteboard")
    assert not _sketches(session)
    card = card_of(stream(client, "put the Launch shape back on the whiteboard"))
    assert card["steps"][0]["name"] == "restore_board_item"
    assert not _sketches(session), "nothing comes back before Confirm"
    done = confirm(client, card)
    assert any('"label": "Launch"' in d for d in _sketches(session))
    assert done["undo"][0]["name"] == "delete_board_item"
    undo(client, done)
    assert not _sketches(session)


def test_an_item_already_on_the_board_is_said_not_doubled(client, session):
    _run(client, "draw a rectangle that says Launch on the whiteboard")
    _run(client, "take the Launch shape off the whiteboard")
    confirm(client, card_of(stream(client, "put the Launch shape back on the whiteboard")))
    out = stream(client, "put the Launch shape back on the whiteboard")
    assert not out.get("act") and "already on the whiteboard" in out["text"]
    assert len(_sketches(session)) == 1


def test_nothing_removed_by_that_name_is_said(client):
    out = stream(client, "put the Zebra shape back on the whiteboard")
    assert not out.get("act") and "no removed shape called" in out["text"] and "Zebra" in out["text"]
