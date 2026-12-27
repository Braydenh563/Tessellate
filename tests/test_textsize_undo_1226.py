"""Changing text size, or another look no theme holds, in one press in Settings says so, with an Undo that puts it back."""

from tests._live_server import run_node


def test_a_look_no_theme_holds_has_the_same_undo(tmp_path):
    out = run_node(tmp_path, "_textsize_undo_live.js")
    text = out["text"]
    assert text["changed"]["px"] > text["before"]["px"], text
    assert text["after"]["px"] == text["before"]["px"] and text["after"]["fontsize"] == text["before"]["fontsize"], text
    assert out["zoom"]["after"]["zoom"] in (None, "100"), out["zoom"]
    #: The looks that are not a theme's, or stay on this device, each change and come back.
    for name, key in (("border", "border-style"), ("contrast", "contrast"), ("perf", "perf")):
        seen = out[name]
        assert seen["changed"][key] != seen["before"][key], seen
        assert seen["after"][key] == seen["before"][key], seen
    assert out["contrast"]["changed"]["highContrast"] and not out["contrast"]["after"]["highContrast"], out["contrast"]
    motion = out["motion"]
    assert motion["changed"]["motion"] == "off" and motion["changed"]["bg-motion"] == "still", motion
    assert motion["after"]["motion"] != "off" and motion["after"]["bg-motion"] != "still", motion
