"""Ledger L-ui-modernisation-477: the dashboard re-places its cards when the grid's width changes the column count.

The sizing ran for a card's height, never for the grid's width, and the cards' own placements (`grid-column: 4 / span 1`,
a row start) made implicit tracks: resizing 1440 to 390 kept four columns with the widgets 28px wide, 2560 to 1440 kept
five (80px), 1440 to 1024 left widgets at x 1016. Reloading at the same width was right. Measured with
`getBoundingClientRect` on the 11 widgets, live and after reload, 1440 -> 390 -> 768 -> 1440 -> 2560 -> 1440 -> 1024:
columns 1, 2, 4, 5, 4, 3 and the narrowest widget 364, 368, 344, 347, 344 and 325px (28 to 80px before), each equal to
the reload's. The saved `columns` are only read, never written, by this.
"""

from __future__ import annotations

from tests._app_js import frontend_text


def test_the_grid_is_a_watched_box_of_the_sizing_job() -> None:
    js = frontend_text("dashboard.js")
    watch = js[js.index("function watchDashWidgets(") :]
    watch = watch[: watch.index("\n}\n")]
    assert '[...grid.querySelectorAll(".dash-widget"), grid]' in watch and "observeSize(card, dashSizeJob)" in watch
    assert "new ResizeObserver(" not in watch


def test_a_new_width_lets_go_of_the_placements_before_the_columns_are_counted() -> None:
    read = frontend_text("dashboard.js")
    read = read[read.index("sizeDashWidgets.read = ") :]
    read = read[: read.index("\n};\n")]
    assert read.index("sizeDashWidgets.letGo(grid, [") < read.index("getComputedStyle(grid)")
    helper = frontend_text("dashboard.js")
    helper = helper[helper.index("sizeDashWidgets.letGo = ") :][:600]
    assert 'card.style.gridArea = ""' in helper and "grid.clientWidth !== sizeDashWidgets.width" in helper


def test_a_report_of_the_grids_height_alone_asks_for_no_sizing() -> None:
    js = frontend_text("dashboard.js")
    job = js[js.index("dashSizeJob.read = ") : js.index("dashSizeJob.write = ")]
    assert "sizeDashWidgets.held(entries, grid)" in job
    helper = frontend_text("dashboard.js")
    assert "entry.target === grid" in helper[helper.index("sizeDashWidgets.held = ") :][:200]


def test_the_saved_layout_is_not_written_by_the_width_follow() -> None:
    helper = frontend_text("dashboard.js")
    helper = helper[helper.index("sizeDashWidgets.letGo = ") :][:600]
    assert "pins" not in helper and "setPreference" not in helper and "saveDashLayout" not in helper


def test_the_sizing_and_what_it_calls_are_one_file() -> None:
    """The grid's sizing could run between the two files: "sizeDashWidgets.letGo is not a function" at 390."""
    from tests._app_js import frontend_text

    source = frontend_text("dashboard.js")
    assert source.index("sizeDashWidgets.letGo =") < source.index("sizeDashWidgets.read =")
