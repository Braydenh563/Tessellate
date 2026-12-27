"""A small Atlas mark in view moves while Avatar animation is Always, as the Guide says (L-general-12904).

The mark that starts its loops was set and taken off again in the same step for every face under 48 px, the size from which
a face also acts by itself. Measured in the running app, 1366 px, main thread: 42 ms a second for two such marks, 80 for
twelve, 226 for forty in one view (91 with the animation off).
"""

from __future__ import annotations

from tests._live_server import run_node


def test_a_small_mark_in_view_moves_and_one_out_of_view_does_not(tmp_path):
    seen = run_node(tmp_path, "_small_face_moves_live.js", timeout=120)
    smallest, small, large = seen["shown"]
    assert small and large, seen
    assert smallest == 0, "a chat bubble's corner mark stays still"
    assert seen["away"] == [0, 0, 0]
