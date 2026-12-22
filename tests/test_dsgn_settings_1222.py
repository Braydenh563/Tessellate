"""The 1222 design pass over Settings: one edge for every control, one arrangement, one way back."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "frontend" / "surfaces" / "settings.html").read_text(encoding="utf-8")
CSS = (ROOT / "frontend" / "css" / "settings-controls-lazy.css").read_text(encoding="utf-8")


def _js(name: str) -> str:
    return (ROOT / "frontend" / "js" / name).read_text(encoding="utf-8")


def test_every_switch_ends_its_row():
    """The switch stood at the row's start and the menus at its end: two edges in one group."""
    assert re.search(r"#settings-modal \.setting-check:not\(\.tool-picker > \*\) > input\[type=\"checkbox\"\] \{\s*grid-column: 4;", CSS)


def test_a_switch_is_the_row_not_a_control_in_a_help_head():
    """A switch in a `.help-head` was as wide as its words, so it could not end the row (the lint of the recipe)."""
    for head in re.findall(r'<div class="[^"]*help-head[^"]*">(.*?)</div>', HTML, re.S):
        assert 'class="setting-check"' not in head, head[:200]
