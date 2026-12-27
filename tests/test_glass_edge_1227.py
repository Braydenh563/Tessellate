"""Source text: only that no rule draws a second line; the edge itself is read as pixels in the running app.

L-general-12851 (the owner, 2026-12-27: "there's this odd glow or border on glass panels"): a pane's edge is one
line, the same all the way round. By pixels, a dark Thick card had its border (85), a lit line inside it (111) fading
over 17px, and two dark ones (30) inside its foot; a pane that keeps its glass on `::before` had a crescent in each
corner, where the layer's outer radius met the inside of the border. Measured by tests/_glass_edge_live.js."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from tests._live_server import run_node


@pytest.fixture(scope="module")
def panes(tmp_path_factory: pytest.TempPathFactory) -> list[dict]:
    return run_node(tmp_path_factory.mktemp("glass-edge"), "_glass_edge_live.js")


def test_every_kind_was_seen_in_both_themes(panes: list[dict]) -> None:
    assert len({(p["kind"], p["mode"]) for p in panes}) == 8 and len(panes) > 100


def test_no_pane_draws_a_second_line_inside_its_border(panes: list[dict]) -> None:
    assert not {(p["where"], p["el"], p["kind"], p["mode"]) for p in panes if p["inset"]}


def test_a_layer_of_glass_is_its_panes_whole_box(panes: list[dict]) -> None:
    layers = {(p["where"], p["el"]): p["layer"] for p in panes if p["layer"]}
    assert len(layers) >= 4, layers
    assert all(layer == {"inset": "-1px", "line": True, "corner": True} for layer in layers.values()), layers


def test_the_light_on_a_pane_is_a_fall_and_not_a_band() -> None:
    """At full strength for 6px and gone by 17 it was the glow under the edge."""
    material = Path("frontend/css/glass-material-lazy.css").read_text(encoding="utf-8")
    falls = re.findall(r"--glass-face: (linear-gradient[^;]+);", material)
    assert falls and all(fall.endswith("transparent 6rem)") and "px" not in fall for fall in falls), falls


def test_the_grain_covers_the_whole_pane() -> None:
    material = Path("frontend/css/glass-material-lazy.css").read_text(encoding="utf-8")
    rule = material.split(":where(#status-bar):is(")[1].split("}")[0]
    assert "background-image: var(--glass-face);" in rule and "background-repeat: repeat;" in rule
