"""Source text: what renders needs a browser (measured in the running app).

L-world-class-963: an icon drawn by CSS `content` is not part of a control's
name. Settings' folds read as a private-use character before their titles. The
empty alt text (`content: "x" / ""`) says so; the plain line before it stays for
an engine without the syntax."""

from __future__ import annotations

import re
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"
GLYPH = re.compile(r'content:\s*(["\'])((?:\\[ef][0-9a-fA-F]{3}|[\ue000-\uf8ff]))\1\s*;')


def test_every_drawn_glyph_has_empty_alt_text():
    bare = []
    for path in sorted(CSS.rglob("*.css")):
        if "vendor" in path.parts or "phosphor" in path.name:
            continue
        text = path.read_text(encoding="utf-8")
        for m in GLYPH.finditer(text):
            after = text[m.end() :]
            # Empty, or a word said in the glyph's place: a favourite's star stands before the title in the new
            # design with no button beside it to say so (2026-12-27, `/ "Favourite, "`).
            if not re.match(r'(?:\s|/\*.*?\*/)*content:\s*(["\'])' + re.escape(m.group(2)) + r'\1\s*/\s*"(?:[A-Z][a-z]+, )?"', after, re.S):
                bare.append(f"{path.name}:{text[: m.start()].count(chr(10)) + 1}")
    assert not bare, f"a glyph read aloud: {bare}"
