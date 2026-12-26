"""Source text: what the panel does needs a laid-out page, so it was measured (below); held here are its callers and rules.

A note or a document read beside the page (L-general-4801, L-ui-modernisation-3104).

An answer's source used to open the Notes list, and Back came back to the end of the chat; two notes could be read
together only in two windows. Measured on a running app: at 1440 the page is 952 wide beside a 480 panel, at 1024
648 beside 368, at 390 the panel is the page; the cited words are in view and Back leaves the address and tab alone.
"""

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"


def _read(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "name", ["answer-kit.js", "answer-sources.js", "answer-cite.js", "answer-tools.js", "citation-peek.js", "reply-kit.js", "reply-layout.js", "reply-items.js"]
)
def test_a_source_in_an_answer_is_read_beside_it(name):
    text = _read(name)
    assert 'openBeside("note"' in text, f"{name} leaves the answer to show its source"
    assert "openNoteAtPassage(" not in text


def test_a_cited_document_is_read_beside_it_too():
    assert 'openBeside("document"' in _read("answer-tools.js")
    assert "...citedDocumentDoor(source.address)" in _read("citation-peek.js")


@pytest.mark.parametrize(("name", "kind"), [("entry-menu.js", "note"), ("library-render.js", "note"), ("documents-actions.js", "document")])
def test_every_note_and_document_menu_has_open_beside(name, kind):
    line = next(line for line in _read(name).splitlines() if "ph:columns Open beside" in line)
    assert f'openBeside("{kind}"' in line


def test_the_panel_never_moves_the_page_under_it():
    text = _read("beside.js")
    assert "modal: false" in text and "returnFocus: opener" in text and 'dataset.panelHome = "right"' in text
    assert "switchTab(" not in text and "location.hash" not in text
    assert "panel.dataset.panelHome" in _read("panel-movable.js")


def test_the_cited_words_are_scrolled_to_not_the_block_round_them():
    """The note was one text node 1,400px tall, so centring its element left the words 300px below the panel."""
    marked = _read("reveal-targets.js").split("async function markNotePassage(")[1].split("\n  }\n")[0]
    assert "reader.scrollTop += range.getBoundingClientRect().top" in marked


def test_a_note_that_changes_or_goes_is_followed():
    assert "window.openBeside?.sync?.()" in _read("phone-shell.js").split("function closeNotePageIfGone(")[1][:400]


def test_the_panel_is_a_window_and_not_a_phone_page():
    """The owner, 2026-12-25: no curved corners, and dragged off the edge it filled the window (1000 by 555; now 416 by 492)."""
    css = (ROOT / "frontend" / "css" / "beside-lazy.css").read_text(encoding="utf-8")
    rule = css.split("@media (min-width: 600px) {\n  .sheet-modeless > .sheet-card.beside-card {")[1].split("}")[0]
    assert "border-radius: var(--radius-lg)" in rule and "width: min(26rem" in rule and "height: min(34rem" in rule


def test_the_composer_beside_it_keeps_one_row_by_its_own_width():
    """Beside the panel the message box is 414px in a 1000px window: the window's own rules left Plan and the gear on a second line."""
    css = (ROOT / "frontend" / "css" / "09-editor.css").read_text(encoding="utf-8")
    block = css.split("@container chat-dock (width < 30rem) {")[1].split("\n}\n")[0]
    assert ".chat-dock .chat-tool-group {\n    flex-wrap: nowrap;" in block
