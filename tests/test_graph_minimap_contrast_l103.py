"""Source text: the minimap paints from live theme tokens in a browser; the colour rule itself is run in node below and the wiring is kept as text (ratios measured in the running app).

L-graph-103: the minimap's dots were 1.4 to 2.1:1 on its panel and its
viewport frame 2.4:1 (light, zoomed in), because the map inside rested at 0.55
opacity and the pale category colours are under 3:1 on white even at full
strength. The map inside is full strength now, and a dot's colour is eased
toward the ink until it holds 3:1 (`gcTess.readable`, pure)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import with_pieces, shared_js

ROOT = Path(__file__).resolve().parents[1]
TESS = (ROOT / "frontend" / "js" / "graph-tessellate.js").read_text(encoding="utf-8")
NODE = shutil.which("node")
PALETTE = ["#8cd17d", "#af7aa1", "#e15759", "#9c755f", "#ff9da7", "#4e79a7", "#edc948", "#76b7b2", "#f28e2b"]


@pytest.mark.skipif(NODE is None, reason="node is not installed")
@pytest.mark.parametrize(("ground", "ink"), [("rgb(255,255,255)", "#1c1c1a"), ("rgb(30,30,28)", "#ecebe8")])
def test_every_category_colour_holds_three_to_one_and_a_clear_one_is_left_alone(ground: str, ink: str) -> None:
    script = "\n".join(
        [
            "globalThis.window = {};",
            shared_js(),
            TESS,
            f"const palette = {json.dumps(PALETTE)}, ground = {json.dumps(ground)}, ink = {json.dumps(ink)};",
            "const rgb = (c) => { const h = c.match(/^#(..)(..)(..)$/); return h ? h.slice(1).map((v) => parseInt(v, 16)) : c.match(/[\\d.]+/g).map(Number); };",
            "console.log(JSON.stringify(palette.map((c) => { const out = window.gcTess.readable(c, ground, ink); "
            + "return [c, out, window.gcTess.contrast(rgb(c), rgb(ground)), window.gcTess.contrast(rgb(out), rgb(ground))]; })));",
        ]
    )
    out = subprocess.run([NODE, "-e", script], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-400:]
    rows = json.loads(out.stdout)
    assert any(before < 3 for _, _, before, _ in rows) or ground != "rgb(255,255,255)", "the light panel has pale colours to fix"
    for colour, shown, before, after in rows:
        assert after >= 3, (colour, shown, after)
        if before >= 3:
            assert shown == colour, "a colour that already reads keeps its hue"


def test_the_minimap_paints_its_dots_through_it_and_reads_the_panel_once_per_theme() -> None:
    js = with_pieces("graph.js")
    fill = js[js.index("graphMinimapPaint.fill = ") : js.index("function graphMinimapPaint()")]
    assert "look.tokens !== tokens" in fill
    assert "gcTess.readable(colour, look.ground, look.ink)" in fill
    assert 'graphMinimapPaint.fill(svg.parentElement, node.colour) : "currentColor"' in js


def test_the_map_inside_rests_at_full_strength() -> None:
    css = (ROOT / "frontend" / "css" / "02-chat-graph.css").read_text(encoding="utf-8")
    rest = re.search(r"\n\.graph-minimap > :not\(#graph-minimap-svg\) \{([^}]*)\}", css)
    assert rest and "opacity: 0.55" in rest.group(1)
    assert not re.search(r"\n\.graph-minimap > \* \{", css)
