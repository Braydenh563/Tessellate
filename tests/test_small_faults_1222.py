"""Small faults a new person met, most on a phone (rows L-ui-modernisation-3002 to 3243 and neighbours, 2026-12-22)."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRONT = ROOT / "frontend"


def read(rel: str) -> str:
    return (FRONT / rel).read_text(encoding="utf-8")


def test_a_note_box_says_and_keeps_the_way_out_of_tab():
    """L-ui-modernisation-3002: Escape then Tab left a note box only within 2 s, and nothing said it."""
    keys = read("js/documents-wiring.js")
    keymap = keys[keys.index("function noteSurfaceKeymap") :]
    assert 'key: "Escape", run: docCmKeymap.arm' in keymap
    assert "docTakeTabEscape()) return false" in keymap
    assert "docCmHands.disarm(CM)" in keys
    assert "capture-tab-hint" in read("surfaces/notes.html")
    assert '"Esc then Tab"' in read("js/shortcut-fixed.js")
