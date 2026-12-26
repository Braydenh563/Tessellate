"""Source text: the sizes are measured in the running app (size138.js, 390x844 touch: 35 to 44 px at 65 %); this pins the rules.

L-whiteboard-138: under a finger a topic's buttons and its fold chevron keep
a 44 px hit area when the zoom draws them smaller, and the present bar's page
field is 44 px on a phone."""

from __future__ import annotations

from pathlib import Path

SHORT = "max(0px, var(--target-min) * var(--wb-inv-zoom) / clamp(calc(24 / 44 * var(--wb-inv-zoom)), 1.2, var(--wb-inv-zoom)) - var(--target-min))"
CSS = (Path(__file__).resolve().parents[1] / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")


def _block() -> str:
    start = CSS.index("/* **A finger's reach, whatever the zoom** (L-whiteboard-138)")
    return CSS[start:][: CSS[start:].index("/* **The controls follow the zoom, within bounds**")]


def test_the_reach_is_what_the_zoom_took_from_the_44px_floor():
    block = _block()
    assert "@media (pointer: coarse) {" in block
    assert SHORT in block
    for selector in (".wb-map-actions > button:not(#wb-map-actions-row)::after", ".wb-map-collapse::after"):
        assert selector in block


def test_the_reach_grows_away_from_the_topic_and_from_the_button_beside_it():
    block = _block()
    add = block[block.index(".wb-map-actions > button:not(#wb-map-actions-row).wb-map-add::after {") :][:400]
    ref = block[block.index(".wb-map-actions > button:not(#wb-map-actions-row).wb-map-ref::after {") :][:400]
    assert f"top: calc({SHORT} * -1);" in add and "bottom: 0;" in add
    assert f"bottom: calc({SHORT} * -1);" in ref and "top: 0;" in ref


def test_the_fold_chevrons_reach_stops_at_a_compact_maps_pitch():
    block = _block()
    assert f"top: calc(min({SHORT}, max(0px, 60px / clamp(" in block
