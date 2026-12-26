"""Emoji search finds an emoji by the names people use (INBOX 904 B82).

The picker read only the Unicode name, so "pray" and "high five" found nothing
for the folded hands (🙏). A tile's search text is its name, its CLDR keywords,
its GitHub shortcodes, the everyday words `scripts/build_emoji_data.py` adds
(`EXTRA_WORDS`) and its group, all from the vendored table
(L-ui-modernisation-1375). Run in node over that table (`_icon_picker_node`).
"""

import importlib.util
import json
import shutil
from pathlib import Path

import pytest
from tests import _icon_picker_node as node

ROOT = Path(__file__).resolve().parents[1]

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def test_the_folded_hands_are_found_by_everyday_words() -> None:
    hay = node.hay("folded hands")
    for word in ("pray", "high", "five", "please", "thanks", "namaste"):
        assert word in hay.split(), word


def test_the_name_group_keywords_and_shortcode_are_searched() -> None:
    hay = node.hay("grinning face")
    assert "grinning face" in hay and "smileys" in hay
    assert "happy" in hay.split() and "grinning" in hay
    #: A shortcode's underscores read as spaces, so ":thumbsup:" and "thumbs up" both find it.
    assert "thumbsup" in node.hay("thumbs up").split()
    assert "face with monocle" in node.hay("face with monocle")


def test_every_everyday_word_names_an_emoji_in_the_table() -> None:
    spec = importlib.util.spec_from_file_location("build_emoji_data", ROOT / "scripts" / "build_emoji_data.py")
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    data = json.loads((ROOT / "frontend" / "vendor" / "emoji" / "emoji.json").read_text(encoding="utf-8"))
    names = {row[1] for group in data["groups"] for row in group["items"]}
    keys = list(build.EXTRA_WORDS) + list(build.EXTRA_CODES)
    assert len(keys) >= 30 and not [k for k in keys if k not in names], [k for k in keys if k not in names]
