"""An id written inside an HTML comment is prose, not an element, so CODEMAP does not list it (L-general-1008)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("codemap_l1008", ROOT / "scripts" / "codemap.py")
codemap = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(codemap)


def test_ids_in_html_comments_are_not_indexed(tmp_path):
    (tmp_path / "frontend").mkdir()
    (tmp_path / "frontend" / "index.html").write_text(
        '<!-- a <textarea id="ghost"> in prose\n   second line id="ghost2" -->\n<div id="real"></div>\n',
        encoding="utf-8",
    )
    found = codemap._frontend_ids(tmp_path)
    assert [(i, n) for i, _, n in found] == [("real", 3)]
