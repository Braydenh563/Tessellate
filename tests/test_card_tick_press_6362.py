"""A press on a note card's box is never lost to the list being drawn again (L-general-6362): a draw under a held
key or mouse button, or an open row menu, replaced the box before its click, two cards' saves met each other, and Undo said it was done
while the card still showed the tick. Measured in the running app by tests/_card_tick_press_live.js."""

from __future__ import annotations

import pytest

from tests._live_server import run_node


@pytest.fixture(scope="module")
def seen(tmp_path_factory: pytest.TempPathFactory) -> dict:
    return run_node(tmp_path_factory.mktemp("card-tick"), "_card_tick_press_live.js")


@pytest.mark.parametrize("way", ["key", "mouse"])
def test_a_draw_waits_for_the_press_it_would_have_eaten(seen: dict, way: str) -> None:
    got = seen[way]
    assert got["drawnWhileHeld"] is False and got["drawnAfter"] is True, got
    assert got["ticked"] == [False, True, False], got


def test_a_tick_on_the_redrawn_card_waits_for_the_one_still_saving(seen: dict) -> None:
    assert seen["across"]["ticked"] == [True, True, False], seen["across"]
    assert not any("changed" in said.lower() for said in seen["across"]["said"]), seen["across"]


def test_undo_is_done_when_the_card_shows_it(seen: dict) -> None:
    assert seen["undo"] == {"shown": [False, False, False], "stored": [False, False, False]}, seen["undo"]


def test_a_draw_waits_for_a_row_menu_to_close(seen: dict) -> None:
    """A save landing just after Make private took the menu being read (deepflows, 2 of 14 runs at 1440)."""
    assert seen["menu"] == {"keptWhileOpen": True, "drawnOnceClosed": True}, seen["menu"]

def test_a_note_new_at_the_top_is_built_with_the_draw(seen: dict) -> None:
    assert seen["newTop"] is True


def test_the_tidy_offer_never_pushes_the_rows_being_read(seen: dict) -> None:
    assert seen["offer"] == {"movedBy": 0, "underHand": 0, "onReturn": 1}, seen["offer"]


def test_a_card_that_fits_is_drawn_once(seen: dict) -> None:
    """A press on "Show more" was lost: the card read its whole note a second later, dropped the button and shrank."""
    got = seen["drawnOnce"]
    assert got["first"] == got["later"] and got["first"][1] is False, got


def test_a_phone_chip_line_is_drawn_once(seen: dict) -> None:
    got = seen["phone"]
    assert got["offers"] and got["first"] == got["later"], got


def test_a_tapped_note_link_draws_its_note_at_once(seen: dict) -> None:
    """L-general-10301: the draw waited for the next press, so it landed under the Back that followed."""
    assert seen["tap"] == {"shown": True, "peek": False}, seen["tap"]
