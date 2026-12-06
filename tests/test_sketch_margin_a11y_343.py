"""Source text: roles and names are markup a screen reader reads, which pytest has none of.

L-ui-modernisation-343: sketch canvases are named or hidden; the margin reader is a landmark with plain titles."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_sketch_layers_named_or_hidden():
    src = frontend_text("sketch-pad.js")
    for sel in ("sp-paper", "sp-preview"):
        line = next(x for x in src.splitlines() if f"sp-layer {sel}" in x)
        assert '"aria-hidden": "true"' in line
    ink = next(x for x in src.splitlines() if "sp-layer sp-ink" in x)
    assert 'role: "img"' in ink and "aria-label" in ink


def test_margin_reader_landmark_and_plain_text():
    """Margin reader landmark and plain text: read as source text because the behaviour needs a real browser or model, so the wiring is what a test can see."""
    from pathlib import Path

    html = (Path(__file__).resolve().parents[1] / "frontend" / "index.html").read_text()
    assert 'id="doc-margin" class="doc-margin hidden" role="complementary" aria-label="Margin reader"' in html
    assert "replace(/^\\s{0,3}#{1,6}\\s+/gm" in frontend_text("margin-reader.js")
