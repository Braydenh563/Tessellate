"""The document editor's side panels are resizable in focus mode (INBOX 1408).

Measured in the real app by `scratchpad/ui-sweeps/docfocusresize.js`: the
sidebar's grip drawn 11px wide beside a 320px panel, a drag of +80 gives 400px,
-400 stops at the 170px floor, the width is the windowed sidebar's own, and the
suggestions panel's grip widens it from 320 to 400. What this holds is the
wiring those numbers depend on, so a later edit cannot quietly hide a grip.
"""

from __future__ import annotations

from pathlib import Path

from tests._app_js import documents_text
from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]


def _read(*parts: str) -> str:
    return (ROOT.joinpath(*parts)).read_text(encoding="utf-8")


def test_the_sidebar_grip_is_not_hidden_in_focus_mode() -> None:
    css = _read("frontend", "css", "library-lazy.css")  # moved with the Library bundle (L308)
    start = css.index(".doc-sidebar > .sidebar-collapse-toggle,")
    selectors = css[css.rfind("}", 0, start) + 1 : css.index("{", start)]
    assert "sidebar-resize" not in selectors, "the grip must stay drawn in focus mode"


def test_the_sidebar_width_is_the_one_the_windowed_grip_sets() -> None:
    js = frontend_text("sheets-selects.js")
    assert '--doc-focus-sidebar-w' in js and 'aside.id === "doc-sidebar"' in js


def test_the_suggestions_grip_is_placed_in_focus_mode_and_hidden_on_a_phone() -> None:
    css = _read("frontend", "css", "library-lazy.css")
    assert "#tab-documents.doc-focus .doc-prose-resize.sidebar-resize {\n  position: fixed;" in css
    assert "#tab-documents.doc-focus .doc-prose-resize {\n  display: none;" not in css
    js = documents_text()
    assert "applyDocProseDock();" in js.split('tab.classList.toggle("doc-focus", on);')[1][:300]


def test_the_grip_stays_in_the_page_and_focus_only_shows_it_l310() -> None:
    # L-documents-310: inserting and removing the grip under `.doc-main` on each focus toggle was a child-list change, which
    # invalidated the sibling rules of the whole subtree (about 2,800 elements restyled, 11 to 16 ms). It stays beside the panel and only
    # its `hidden` class changes.
    js = documents_text()
    body = js[js.index("function applyDocProseDock") : js.index("function toggleDocProseDock")]
    assert "handle.remove()" not in body
    assert 'handle.classList.toggle("hidden", !focus)' in body


def test_focus_mode_declares_no_custom_property_under_its_class_l310() -> None:
    # L-documents-310: `#tab-documents.doc-focus { --x: ... }` changed an inherited property on the tab with the class, and every one of
    # its ~2,800 descendants was restyled on each toggle; and a `.doc-sidebar > *` rule under the class made the invalidation whole-subtree.
    css = _read("frontend", "css", "07-whiteboard-misc.css")
    for name in ("--doc-focus-prose-w:", "--doc-focus-panel-top:", "--doc-focus-sidebar-w:"):
        at = css.index(name)
        assert css[css.rfind("\n", 0, css.rfind("{", 0, at)) + 1 : css.rfind("{", 0, at)].strip() == "#tab-documents", name
    assert "#tab-documents.doc-focus.doc-focus-sidebar .doc-sidebar > *" not in css
    assert css.count("#tab-documents .doc-sidebar.doc-sbf > *") == 1
    js = frontend_text("documents-focus.js")
    assert 'classList.toggle("doc-sbf"' in js and js.count("syncDocSidebarFocus()") == 3
