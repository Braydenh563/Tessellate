"""The Library's search says a small file's own size: a 225 byte picture read "0 KB" (w-importundo, 2026-12-27)."""

from __future__ import annotations

from pathlib import Path

from tessellate.api import library_found


def test_a_small_picture_has_a_size():
    assert library_found.human_size(225) == "225 B"
    assert "// 1024" not in Path(library_found.__file__).read_text(encoding="utf-8").split("def human_size")[1].split("\n\n\n", 1)[1]
