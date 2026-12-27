"""The Notes rail's connections do not move after they are drawn.

At 2560 wide the note's own text (`#notes-rail-text`, over the connections) was drawn about 120 ms after them, so
they jumped down by its height (149 to 701 px). Now both land in one frame.
"""

from __future__ import annotations

import pytest

from tests._live_server import run_node


@pytest.fixture(scope="module")
def draws(tmp_path_factory: pytest.TempPathFactory):
    return run_node(tmp_path_factory.mktemp("rail-late"), "_notes_rail_late_live.js")


def test_each_notes_connections_are_drawn_at_one_place(draws) -> None:
    assert sum(bool(draw) for draw in draws) >= 4, draws  # something was drawn to judge
    for draw in draws:
        keys = [seen.split("|")[0] for seen in draw]
        assert len(keys) == len(set(keys)), f"a note's connections moved after they were drawn: {draws}"
    assert len({seen.split("|")[1] for draw in draws for seen in draw}) > 1, f"no note's text was shown: {draws}"
