"""Source checks for the docs batch of 2026-12-21 (L-documents-1350 to 1357)."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _t(p):
    return (ROOT / "frontend" / p).read_text()


def test_phone_card_returns_to_column_one_1350():
    css = re.sub(r"\s+", "", _t("css/04-chat-dock-appearance.css"))
    assert "@media(max-width:819.98px){.doc-layout>:not(#doc-sidebar){grid-column:1" in css


def test_empty_read_page_offers_edit_1351():
    js = _t("js/documents-preview.js")
    assert "doc-read-empty" in js and "Nothing written yet." in js


def test_insert_keeps_the_selection_and_esc_takes_the_slash_back_1352_1356():
    js = _t("js/editor-boot.js")
    i = js.index("function editorOpenMenuByShortcut")
    assert "surface.selectionEnd" in js[i : i + 2500]
    assert "takeBack" in js and "takeBack" in _t("js/editor-selection-bar.js")


def test_keep_case_and_heading_rows_1354():
    js = _t("js/documents-cm-load.js")
    assert "keep-case" in js and "docFindReplaceNext" in js
    assert 'data-md="h1"' in _t("index.html")
