"""Every kind of object can be taken to the other main features (INBOX 393:
"there needs to be more integration between all the main features").

Source-level: each object menu names the shared door, so a menu rebuilt
without it fails here rather than quietly losing the route.
"""

from __future__ import annotations

from pathlib import Path
from tests._js_scope import unwrapped
from tests._app_js import app_js_text, frontend_text, with_pieces

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"
APP = app_js_text()
LIBRARY = frontend_text("library.js")
ACTIONS = (Path(__file__).resolve().parents[1] / "frontend/js/documents-actions.js").read_text(encoding="utf-8")
#: The board code and the Boards & maps gallery split out of it (INBOX 1772).
BOARDS = "".join(frontend_text(n) for n in ("whiteboard.js", "boards-gallery.js"))


def _block(source: str, start: str, end: str) -> str:
    i = source.index(start)
    return source[i : source.index(end, i)]


def test_a_note_card_reaches_the_graph_and_the_chat():
    # The menu is grouped by task (audit 1031 N20): Ask sits in the first
    # group, the graph in the last, both before the Add rows.
    menu = _block(APP, "function fillEntryMenu(menu, entry) {", "const addItems = [")
    assert "showNoteInGraph(entry.id)" in menu
    assert "...askAtlasRow(entry)" in menu and "run: () => askAtlasAboutNote(entry)" in APP


def test_library_notes_and_documents_reach_the_chat():
    document = ACTIONS  # one list for a document, wherever it is met
    note = _block(LIBRARY, 'if (item.kind === "note") {', "makeMenuItem(\"ph:archive Archive\", \"Keep it, but out of the way, not the bin\"")
    assert 'askAtlasAboutThing("document"' in document
    assert 'askAtlasAboutThing("note"' in note
    assert "showNoteInGraph(item.id)" in note


def test_a_library_document_reaches_the_graph():
    """WORLD_CLASS_PLAN 1.3: the graph draws a document as `document:<id>`
    while its Documents switch is on, so the door turns the switch on and
    looks for that node, not the bare id a note has."""
    document = ACTIONS  # one list for a document, wherever it is met
    assert "showNoteInGraph(doc.id, { document: true })" in document
    assert "ph:graph Show in graph" in document
    #: The finding half moved to graph.js (2026-10-10, the boot budget).
    graph = with_pieces("graph.js")
    assert "return graphShowNote(id, options);" in _block(APP, "async function showNoteInGraph(", "\n}")
    door = _block(graph, "async function graphShowNote(", "focusGraphNode(node);")
    assert "document:" in door
    assert '$("graph-documents")' in door


def test_a_board_or_map_card_reaches_the_graph():
    """WORLD_CLASS_PLAN 1.3: a board is an Entry, so it is a bare-id node, but
    it is drawn only while the Maps switch is on; the door turns it on."""
    assert "showNoteInGraph(board.id, { maps: true })" in BOARDS
    assert "ph:graph Show in graph" in BOARDS
    graph = with_pieces("graph.js")
    door = _block(graph, "async function graphShowNote(", "focusGraphNode(node);")
    assert '$("graph-maps")' in door


def test_a_document_links_to_a_note_and_a_file_sets_a_reminder():
    document = ACTIONS  # one list for a document, wherever it is met
    assert "ph:link Link to" in document
    assert "/documents/${doc.id}/notes" in document
    file_menu = _block(LIBRARY, 'if (item.kind === "file" || item.kind === "image") {', "return [];\n}")
    assert "remindAbout({ title: item.title })" in file_menu


def test_a_board_or_map_card_reaches_the_chat():
    assert "askAtlasAboutThing(board.type === \"map\" ? \"map\" : \"board\", board.title, board.id)" in BOARDS


def test_a_file_and_a_reminder_reach_the_chat():
    """The ledger's "left: files, reminders" (OPEN.md, INBOX 393). A reminder
    already had the row; a file card's menu held Download and Delete only."""
    file_menu = _block(LIBRARY, 'if (item.kind === "file" || item.kind === "image") {', "return [];\n}")
    assert 'askAtlasAboutThing("file", item.title, ' in file_menu
    assert 'askAtlasAboutThing("reminder", reminder.text, reminder.private)' in APP


def test_the_shared_row_says_the_same_thing_everywhere():
    """One door, one face: the same words and the same glyph on every object's
    menu. The reminder's wore a sparkle where every other wore the chat bubble,
    which reads as a different feature."""
    for source in (APP, LIBRARY, BOARDS):
        for line in source.splitlines():
            if "Ask Atlas about this" in line and ("label" in line or "makeMenuItem(" in line):
                assert "ph:chat-circle Ask Atlas about this" in line, line.strip()


def test_duplicate_sits_with_the_notes_own_actions_not_under_add():
    """Audit 1028 S12: Duplicate lived in the Add flyout, beside "Make a mind
    map" and "Accept the filing", where nobody looks for a copy."""
    menus = unwrapped((Path(__file__).resolve().parents[1] / "frontend" / "js" / "entry-menu.js").read_text(encoding="utf-8"))
    top = menus.index("const topLevel = [")
    add = menus.index("const addItems = [")
    duplicate = menus.index('label: "ph:copy Duplicate"')
    assert top < duplicate < add


def test_board_failures_are_said_on_screen_not_in_the_console():
    """Audit 1028 B22: a failed drawing save, board fetch or connection was a
    `console.error` and nothing else. The remaining `console.warn` lines are
    diagnostics for menus refused at the window's corner, not failures."""
    board = BOARDS
    assert "console.error(" not in board and "console.log(" not in board
    for what in ("save that drawing", "open that board", "connect those"):
        assert f'voiceLine("failed", "{what}"' in board, what
