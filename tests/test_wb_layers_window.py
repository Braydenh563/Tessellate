"""Source text: the chunked build is timing in a browser; the source pins the chunk loop. The Layers tab builds its rows in chunks (L-whiteboard-97: 500 rows cost 110 to 154 ms per redraw)."""
from pathlib import Path

SRC = (Path(__file__).resolve().parents[1] / "frontend/js/whiteboard-library-layers.js").read_text()


def test_layers_build_a_window_and_keep_selected_rows():
    assert "WB_LAYERS_CHUNK = 80" in SRC
    assert "function wbLayersNeeded(rows, selected, activeKey)" in SRC
    assert "Math.max(wbLayersLimit, wbLayersNeeded(allRows, selected, activeKey))" in SRC


def test_layers_load_more_when_the_foot_is_scrolled_to():
    assert "new IntersectionObserver" in SRC
    assert "wbLayersLimit += WB_LAYERS_CHUNK * 2" in SRC
