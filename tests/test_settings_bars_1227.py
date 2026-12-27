"""L-general-12850 (the owner, 2026-12-27: "there are a lot of issues with spacing and centring in the quick nav menu
bars in the settings pages"): every Settings page's row of section tabs is one line with even gaps, no tab stands under
an arrow or a button, the chosen tab is whole, and the list's search field stays. Measured in the running app by
tests/_settings_bars_live.js. Before: an arrow lay over the next tab on 13 of 18 pages at 1100px."""

from __future__ import annotations

import pytest

from tests._live_server import run_node


@pytest.fixture(scope="module")
def seen(tmp_path_factory: pytest.TempPathFactory) -> dict:
    return run_node(tmp_path_factory.mktemp("settings-bars"), "_settings_bars_live.js")


def rows(seen: dict) -> list[tuple[str, dict]]:
    return [(width, row) for width, found in seen["rows"].items() for row in found if row]


def test_no_tab_stands_under_an_arrow_or_a_button(seen: dict) -> None:
    found = rows(seen)
    assert len(found) > 40, "the pages were not measured"
    assert not [(w, r["name"], r["covered"], r["underTools"]) for w, r in found if r["covered"] or r["underTools"]]


def test_a_row_that_overflows_says_so_the_first_time_it_is_drawn(seen: dict) -> None:
    """The first page opened was judged before its sheet came: cut tabs, no fade, no arrow."""
    for width, row in [("first", seen["first"]), *rows(seen)]:
        assert row["over"] == row["faded"] and row["arrows"] == (2 if row["over"] else 0), (width, row)


def test_everything_on_the_row_shares_its_middle(seen: dict) -> None:
    assert not [(w, r["name"], r["off"]) for w, r in rows(seen) if r["off"] > 1]


def test_the_gaps_are_even(seen: dict) -> None:
    for width, row in rows(seen):
        for gaps in (row["inner"], row["toolGaps"]):
            assert not gaps or max(gaps) - min(gaps) <= 1, (width, row["name"], gaps)


def test_the_row_stands_at_one_height_on_every_page(seen: dict) -> None:
    """Its intro line stood above it on eight pages, so the row and its buttons were 32px apart from page to page."""
    tops = {round(row["top"]) for row in seen["rows"]["1100"] if row}
    assert len(tops) == 1, {r["name"]: r["top"] for r in seen["rows"]["1100"] if r}


def test_the_chosen_tab_is_whole_and_stays_so_when_the_window_narrows(seen: dict) -> None:
    assert all(pick["whole"] and pick["active"] for pick in seen["chosen"]), seen["chosen"]
    assert seen["narrowed"]


def test_the_search_field_stays_level_with_the_row_while_the_list_scrolls(seen: dict) -> None:
    search = seen["search"]
    assert search["scrolled"] > 100 and abs(search["rest"] - search["stuck"]) < 0.5, search
    assert abs(search["level"]) <= 1 and search["clear"] >= 0, search


def test_nothing_was_thrown_on_the_way(seen: dict) -> None:
    assert seen["errors"] == []


def test_the_arrows_walk_the_names_and_the_row_is_one_tab_stop(seen: dict) -> None:
    assert [key["at"] for key in seen["keys"]] == [1, 2, "last", "last but one", 0], [k["box"] for k in seen["keys"]]
    assert all(key["whole"] and key["stops"] == 1 for key in seen["keys"]), [k["box"] for k in seen["keys"]]
