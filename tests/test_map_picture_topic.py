"""Source text: the drawn box is only measurable in a browser.

A picture topic on a calm map is 16:9 and 160 wide with its title under it (L-mindmap-6402).
These pin the pair that draws it and the server's thumbnail box for it."""

from pathlib import Path

from tessellate.api import wb_preview
from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]


def test_the_client_draws_a_picture_topic_160_wide_and_16_by_9():
    link = frontend_text("whiteboard-map-link.js")
    assert "!d.data.sized && wbMapLevelLooks.calm()) return \"calc(162px + var(--space-2) * 2)\"" in link
    css = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    rule = css.split('.wb-map-node[data-look="calm"] .wb-map-node-picture {')[1].split("}")[0]
    assert "aspect-ratio: 16 / 9" in rule and "max-height: none" in rule


def test_the_thumbnail_draws_the_same_box():
    rows = [(0, 0, "node", "Lake", "#000", 220, 220, "rect")]
    out = wb_preview._calm_rows(rows, [1], {1: None}, {1: {"image": "/media/a.png"}}, {}, {})
    assert out[0][5:7] == (175, 135)
