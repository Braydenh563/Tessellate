"""Changing text size (or zoom) in one press in Settings says so, with an Undo that puts it back."""

from tests._live_server import run_node


def test_a_look_kept_on_this_device_has_the_same_undo(tmp_path):
    out = run_node(tmp_path, "_textsize_undo_live.js")
    assert out["text"]["changed"][1] > out["text"]["before"][1], out
    assert out["text"]["after"] == out["text"]["before"], out
    assert out["zoom"]["zoom"] in (None, "100"), out
