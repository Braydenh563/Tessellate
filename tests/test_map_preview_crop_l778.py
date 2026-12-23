"""Source text: the crop is computed in browser script against a laid-out widget.

L778: a tall map in the dashboard widget is cropped to a readable window around its root.
"""

import json
import shutil
import subprocess

import pytest

from tests._app_js import app_js_text

needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _run(board, aspect):
    js = app_js_text()
    start = js.index("function mapPreviewCrop(")
    body = js[start : js.index("function mapPreviewDraw(", start)]
    code = f"{body}\nconsole.log(JSON.stringify(mapPreviewCrop({json.dumps(board)}, {aspect})));"
    return json.loads(subprocess.check_output(["node", "-e", code], text=True))


def _tall():
    items = [{"x": 0, "y": 0.5, "w": 0.1, "h": 0.02}] + [{"x": 0.6, "y": i / 24, "w": 0.2, "h": 0.02} for i in range(25)]
    edges = [{"x1": 0, "y1": 0.5, "x2": 0.6, "y2": i / 24} for i in range(25)]
    return {"preview_aspect": 0.25, "preview_items": items, "preview_edges": edges}


@needs_node
def test_tall_map_is_cropped_around_the_root():
    out = _run(_tall(), 0.6)
    assert out["preview_aspect"] == 0.6
    ys = [i["y"] for i in out["preview_items"]]
    assert min(ys) >= -1e-9 and max(ys) <= 1 + 1e-9
    assert any(i["x"] == 0 and abs(i["y"] - 0.5) < 1e-6 for i in out["preview_items"])
    assert 9 <= len(out["preview_items"]) < 26
    assert all(-1e-9 <= e["y2"] <= 1 + 1e-9 for e in out["preview_edges"])


@needs_node
def test_a_map_at_or_wider_than_the_window_is_untouched():
    board = {**_tall(), "preview_aspect": 0.8}
    assert _run(board, 0.6) == board


def test_the_dashboard_feature_asks_for_the_crop_and_skips_the_raster():
    js = app_js_text()
    assert 'mapPreview(board, { size: "card", crop: 0.6 })' in js
    assert "if (!cropped && window.mapRaster?.kept(board))" in js
