"""Source text: the drag itself needs a pointer and the tray, which the sweep drives; this pins the tag the rows carry (L-documents-176)."""

from __future__ import annotations

from pathlib import Path


def test_recent_rows_are_tagged_as_documents() -> None:
    text = (Path(__file__).resolve().parents[1] / "frontend/js/documents-surface.js").read_text()
    start = text.index('li.className = "doc-item"')
    assert "obj: `document:${doc.id}`" in text[start : start + 900]


def test_library_file_list_rows_are_tagged_as_documents() -> None:
    text = (Path(__file__).resolve().parents[1] / "frontend/js/library-docs-images.js").read_text()
    start = text.index('open.className = "doc-list-item"')
    assert "obj: `document:${doc.id}`" in text[start : start + 300]


def test_the_sweep_drives_all_three_drop_targets() -> None:
    text = (Path(__file__).resolve().parents[1] / "scratchpad/ui-sweeps/docdrag.js").read_text()
    for needle in ("tray holds", "note text", "board elements before/after", "'mmd'", "'py'"):
        assert needle in text
