"""Characterisation of routes_board_library.transform_path (complexity seed L-world-class-916): every SVG command
maps, scales or leaves alone as the board's grammar says, and malformed input stops where it breaks."""

from __future__ import annotations

import pytest

from tessellate.api.routes_board_library import transform_path as tp


@pytest.mark.parametrize(
    "d, args, want",
    [
        ("", (), ""),
        (None, (), ""),
        ("M 1 2", (2, 3, 10, 20), "M 12 26"),
        ("m 1 2", (2, 3, 10, 20), "m 2 6"),
        ("M 0 0 L 1 1 2 2", (1, 1, 5, 5), "M 5 5 L 6 6 7 7"),
        ("M 0 0 1 1 2 2", (1, 1, 5, 5), "M 5 5 6 6 7 7"),
        ("m 0 0 1 1", (2, 2, 5, 5), "m 0 0 2 2"),
        ("H 3 V 4", (2, 3, 1, 1), "H 7 V 13"),
        ("h 3 v 4", (2, 3, 1, 1), "h 6 v 12"),
        ("M 0 0 Q 1 2 3 4 T 5 6", (1, 1, 1, 1), "M 1 1 Q 2 3 4 5 T 6 7"),
        ("S 1 2 3 4", (2, 2, 0, 0), "S 2 4 6 8"),
        ("A 5 5 0 1 0 10 10", (2, 3, 1, 1), "A 10 15 0 1 0 21 31"),
        ("a -5 5 30 0 1 10 10", (2, 3, 1, 1), "a 10 15 30 0 1 20 30"),
        ("M 0 0 L 1.234 2.5", (1, 1, 0, 0), "M 0 0 L 1.23 2.5"),
        ("M -0.001 0.001", (1, 1, 0, 0), "M 0 0"),
        ("M 0 0 z", (1, 1, 5, 5), "M 5 5 z"),
        ("M 0 0 L 1 1 L 2", (1, 1, 0, 0), "M 0 0 L 1 1 L"),
        ("1 2 M 0 0", (1, 1, 0, 0), ""),
    ],
)
def test_each_command_maps_as_the_grammar_says(d, args, want):
    assert tp(d, *args) == want


def test_the_defaults_leave_a_path_as_it_was():
    assert tp("M 0 0 L 10 20 Z") == "M 0 0 L 10 20 Z"
