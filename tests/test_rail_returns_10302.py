"""Open beside narrows the list until the Connections column has no room; closing it used to leave the column away
until the next press, which then moved the card under the pointer (L-general-10302)."""

from __future__ import annotations

from tests._live_server import run_node


def test_the_column_comes_back_when_the_room_does(tmp_path) -> None:  # noqa: ANN001
    seen = run_node(tmp_path, "_rail_returns_live.js")
    assert seen["beside"]["shown"] is False, seen
    assert seen["after"] == seen["before"], seen
