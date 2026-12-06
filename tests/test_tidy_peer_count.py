"""Source text: the cost is in how the loop is written, which a result cannot show, so this reads the source.

`_rows_auto_tags` counts peers per tag once, not by scanning every peer per tag (L-general-158)."""

from __future__ import annotations

from pathlib import Path

SRC = (Path(__file__).resolve().parent.parent / "src" / "tessellate" / "entry" / "tidy.py").read_text(encoding="utf-8")
BODY = SRC.split("def _rows_auto_tags(", 1)[1].split("\ndef ", 1)[0]


def test_no_scan_of_every_peer_per_tag():
    assert "for p in peers" not in BODY
    assert "tag_counts" in BODY and "folded" in BODY
