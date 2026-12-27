"""Leaving Notes for Ask while the Connections column's code still loads leaves no empty column.

The column was hidden, its grip came with the late code and kept a 310px third track, so Ask drew 846px wide in 1156.
"""

from __future__ import annotations

import pytest

from tests._live_server import run_node


@pytest.fixture(scope="module")
def left(tmp_path_factory: pytest.TempPathFactory):
    return run_node(tmp_path_factory.mktemp("rail-left"), "_notes_rail_left_live.js")


def test_ask_has_the_whole_page_when_the_column_comes_late(left) -> None:
    assert left["ask"]["grip"] is left["ask"]["column"] is False, left
    assert left["ask"]["spare"] < 40, left


def test_the_column_and_its_grip_come_back_with_the_notes(left) -> None:
    assert left["browse"]["grip"] is left["browse"]["column"] is True, left
