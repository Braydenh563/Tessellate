"""Source text: placing a box is browser layout, so these read the source that guards the measuring.

A closed suggestion box is not measured or placed on each keystroke (L-general-157)."""

from __future__ import annotations

from pathlib import Path

from tests import _js_scope

ROOT = Path(__file__).resolve().parent.parent
JS = _js_scope.unwrapped((ROOT / "frontend" / "js" / "search-suggest.js").read_text(encoding="utf-8"))


def _body(name: str) -> str:
    return JS.split(f"function {name}(", 1)[1].split("\nfunction ", 1)[0]


def test_fill_places_only_when_there_is_something_to_show():
    body = _body("fillSearchSuggest")
    assert "if (items.length) placeSearchSuggest();" in body
    assert 'state.ghost.classList.add("hidden")' in body


def test_soon_placement_skips_an_empty_box():
    body = _body("placeSearchSuggestSoon")
    assert "if (!state.items?.length) return;" in body
    assert "searchSuggest === state && state.items?.length" in body
