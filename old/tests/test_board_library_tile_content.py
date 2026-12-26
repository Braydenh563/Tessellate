"""Source text: the behaviour needs a laid-out browser; measured there, the source is pinned here.

L-whiteboard-1584: a library tile shows its thumbnail and its name (it was a hidden-text-only 87x10 box)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_tile_builds_thumbnail_and_visible_name():
    js = (ROOT / "frontend/js/whiteboard-library.js").read_text()
    body = js[js.index("function wbLibTile(entry)") : js.index("function wbLibGroup(")]
    assert "wbLibThumb(entry)" in body
    assert 'className = "wb-lib-name"' in body
    assert "tile.append(wbLibThumb(entry), name)" in body
