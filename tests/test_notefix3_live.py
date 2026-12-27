"""Three rows driven in one server (tests/_notefix3_live.js).

- L-general-10302: Open beside narrows the list until the Connections column has no room; closing it used to leave the
  column away until the next press, which then moved the card under the pointer.
- L-general-8515: one dropped request left a code bundle unloadable until a reload.
- L-general-10303: a category name over the cap was cut without a word."""

from __future__ import annotations

import pytest

from tests._live_server import run_node


@pytest.fixture(scope="module")
def seen(tmp_path_factory: pytest.TempPathFactory) -> dict:
    return run_node(tmp_path_factory.mktemp("notefix3"), "_notefix3_live.js")


def test_the_column_comes_back_when_the_room_does(seen: dict) -> None:
    assert seen["beside"]["shown"] is False, seen
    assert seen["after"] == seen["before"], seen


def test_a_category_name_over_the_cap_is_said_not_cut(seen: dict) -> None:
    assert seen["fresh"]["open"] == 1 and "40 characters at most" in seen["fresh"]["said"], seen["fresh"]
    assert seen["asked"]["open"] == 1 and "40 characters at most" in seen["asked"]["said"], seen["asked"]
    assert seen["made"] == 0, seen


def test_a_dropped_bundle_request_is_asked_again_on_the_next_open(seen: dict) -> None:
    assert seen["drop"] == {"dropped": True, "then": "undefined", "again": "function"}, seen["drop"]


def test_a_long_group_name_is_said_in_sort_into_categories(seen: dict) -> None:
    assert seen["shelf"]["off"] is True and "40 characters at most" in seen["shelf"]["said"], seen["shelf"]


def test_a_name_is_counted_as_the_server_keeps_it(seen: dict) -> None:
    assert seen["counted"] == ["", ""], seen["counted"]
