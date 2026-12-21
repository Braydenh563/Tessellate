"""Source text: the behaviour needs a laid-out browser; measured there, the source is pinned here.

L-mindmap-50: a topic's text breaks inside a word only when the word alone is too wide."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_map_text_does_not_break_anywhere():
    css = (ROOT / "frontend/css/07-whiteboard-misc.css").read_text()
    m = re.search(r"\n\.wb-map-text \{([^}]*?)\n\}", css, re.S)
    body = re.sub(r"/\*.*?\*/", "", m.group(1), flags=re.S)
    assert "overflow-wrap: break-word" in body and "word-break: normal" in body
