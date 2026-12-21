"""Source text: widths and names are measured in Chromium (doc2124.js); this pins the wiring. Docs polish (L-documents-2124): slash names unique, the findings chip keeps its touch width,
Edit and Read carry names, a focused finding row says its reason in full. Source checks; the
chip width (37.5px before, 44px after at 390, coarse pointer) and the slash names were
measured in Chromium with scratchpad/ui-sweeps/doc2124.js."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EDITOR = (ROOT / "frontend" / "js" / "editor.js").read_text(encoding="utf-8")
CSS = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
HTML = (ROOT / "frontend" / "surfaces" / "documents.html").read_text(encoding="utf-8")


def test_slash_rows_do_not_repeat_a_name():
    assert 'label: kind === "quote" ? "Quote callout" : meta.label' in EDITOR
    assert 'id: "columns-selection", group: "Structure", icon: "ph:columns-plus-right", label: "Wrap in columns"' in EDITOR


def test_findings_chip_keeps_a_touch_width():
    assert "@media (pointer: coarse) {\n  #doc-prose {\n    min-width: 44px;" in CSS


def test_edit_and_read_have_names():
    assert 'aria-label="Edit the document"' in HTML and 'aria-label="Reading view"' in HTML


def test_a_focused_finding_says_its_reason_in_full():
    assert ".doc-prose-jump:focus-visible .doc-finding-why {" in CSS
