"""L-general-3170 (owner, 2026-12-22): a private note's words are masked on
board cards and in every way out of a board, unlocked or not. The browser half
(cards, pictures, PDF, outline, find, the two editors) was measured against a
served build; these hold the rules."""

from __future__ import annotations

import io
import json
import shutil
import subprocess
import zipfile

import pytest
from sqlalchemy import select

from tessellate.api import wb_preview
from tessellate.core import vault
from tessellate.core.database_models_more import AuditLog, WhiteboardObject
from tests._app_js import frontend_text

SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"></svg>'
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _fn(source: str, head: str) -> str:
    start = source.index(head)
    close = "\n}\n" if head.startswith("function ") else "\n  }\n"
    return source[start : source.index(close, start) + len(close)]


@pytest.fixture()
def open_vault(session):
    vault.close()
    vault.create(session, "test-passphrase")
    session.commit()
    yield
    vault.close()


def _private(client, text="Zebrasecret plan\n\nthe zebraword"):
    note = client.post("/entries", json={"content": text}).json()
    sealed = client.post(f"/entries/{note['id']}/privacy", json={"private": True})
    assert sealed.status_code == 200
    return note["id"]


@needs_node
def test_a_board_reads_a_private_note_as_private_note_only():
    board = frontend_text("whiteboard.js")
    script = _fn(board, "function wbBoardNote(") + _fn(board, "function wbBoardNotes(") + """
const allEntries = [{id: 1, is_private: true, content: "zebraword", preview: "zebraword", attachments: [{filename: "zebra.pdf"}], tags: ["zebra"], thumb_attachment_id: 9},
  {id: 2, content: "public"}];
console.log(JSON.stringify([...wbBoardNotes().values()]));"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    assert "zebra" not in out
    assert json.loads(out) == [{"id": 1, "is_private": True, "content": "Private note", "title": "Private note"}, {"id": 2, "content": "public"}]


@pytest.mark.parametrize(
    ("file", "head", "reads"),
    [
        ("whiteboard.js", "function renderWhiteboard()", "const entriesById = wbBoardNotes();"),
        ("whiteboard-export.js", "const drawNode = ", "exportEntriesById.get("),
        ("whiteboard-export.js", "function wbBuildExportSvg(", "const exportEntriesById = wbBoardNotes();"),
        ("whiteboard-interchange.js", "function wbCardTitleForExport(", "wbBoardNote("),
        ("whiteboard-search.js", "function wbBoardSearchRun(", "const byId = wbBoardNotes();"),
    ],
)
def test_every_drawing_of_a_card_reads_the_masked_note(file, head, reads):
    source = frontend_text(file)
    assert reads in source[source.index(head) :]


def test_the_board_opens_no_editor_on_a_private_note():
    edit = _fn(frontend_text("whiteboard-tree.js"), "function wbEditNodeText(")
    assert edit.index("is_private") < edit.index("const original")
    peek = frontend_text("whiteboard-map-notes.js")
    load = peek[peek.index("wbMapOpenNote.load =") : peek.index("box.value = String(entry.content")]
    assert "entry.is_private" in load


def test_a_private_note_is_not_extracted_labelled_or_drawn_into_a_document():
    arrange = frontend_text("whiteboard-arrange.js")
    extract = arrange[arrange.index("function wbExtractNotes(") : arrange.index("openExtractPreview(text")]
    assert "is_private" in extract
    assert "is_private" in _fn(frontend_text("whiteboard-map-dialogs.js"), "function wbMapLabel(")
    picture = frontend_text("documents-board.js")
    assert "is_private" in picture[picture.index("const noteTitles") : picture.index("function picture(")]
    assert "noteTitles()" in picture and "objectWords(o, titles)" in picture


def test_a_card_is_rebuilt_when_its_note_turns_private():
    board = frontend_text("whiteboard.js")
    body = board[board.index("function renderWhiteboard()") :]
    assert body.index("wbDropStaleCards(entriesById)") < body.index('selectAll(".wb-card.node-card")')


def test_the_board_folder_leaves_a_private_notes_words_out(client, open_vault):
    hidden = _private(client)
    shown = client.post("/entries", json={"content": "Launch checklist"}).json()["id"]
    r = client.post(
        "/export/board-folder",
        data={"name": "b", "ids": f"{hidden},{shown}"},
        files={"svg": ("board.svg", SVG.encode(), "image/svg+xml")},
    )
    assert r.status_code == 200, r.text
    archive = zipfile.ZipFile(io.BytesIO(r.content))
    text = " ".join(archive.namelist()) + " ".join(archive.read(n).decode() for n in archive.namelist())
    assert "Launch checklist" in text and "zebra" not in text.lower()


def test_a_binned_private_note_on_a_map_is_still_private_note(client, open_vault):
    hidden = _private(client)
    board = client.post("/whiteboard/boards", json={"name": "m", "type": "map"}).json()["id"]
    # The snapshot a topic keeps from before the note was made private.
    client.post(f"/whiteboard/boards/{board}/nodes", json={"kind": "note", "ref_id": hidden, "text": "Zebrasecret plan"})
    client.delete(f"/entries/{hidden}")
    for fmt in ("markdown", "opml", "freemind", "text", "mermaid"):
        out = client.get(f"/whiteboard/boards/{board}/export", params={"format": fmt}).text
        assert "Zebrasecret" not in out, fmt


def test_a_map_nodes_saved_title_never_outlives_the_notes_privacy(client, session, open_vault):
    """A note node saves the note's title as `data.content`; clipboard, find, history
    and the thumbnail all read that copy (review of 5dd37f9b)."""
    note = client.post("/entries", json={"content": "Zebrasecret plan\n\nwords"}).json()
    board = client.post("/whiteboard/boards", json={"name": "m", "type": "map"}).json()["id"]
    body = {"kind": "note", "ref_id": note["id"], "text": "Zebrasecret plan"}
    early = client.post(f"/whiteboard/boards/{board}/nodes", json=body)
    assert early.status_code == 201, early.text
    fp = wb_preview._thumb_fp(session, (*wb_preview._preview_fingerprint(session, board), "calm", False))
    sealed = client.post(f"/entries/{note['id']}/privacy", json={"private": True})
    assert sealed.status_code == 200
    late = client.post(f"/whiteboard/boards/{board}/nodes", json=body)
    assert late.status_code == 201, late.text
    session.expire_all()
    for obj in session.scalars(select(WhiteboardObject)):
        assert "Zebrasecret" not in obj.data
    for row in session.scalars(select(AuditLog).where(AuditLog.entity_type == "whiteboard_object")):
        assert "Zebrasecret" not in json.dumps(row.payload)
    assert wb_preview._thumb_fp(session, (*wb_preview._preview_fingerprint(session, board), "calm", False)) != fp


def test_an_open_map_forgets_a_title_when_its_note_turns_private():
    """The browser holds the saved title and a cached label until it is told."""
    board = frontend_text("whiteboard.js")
    assert 'appState.subscribe("notes", renderWhiteboard.parts.wbForgetPrivate)' in board
    label = _fn(frontend_text("whiteboard-map-dialogs.js"), "function wbMapLabel(")
    assert label.index("is_private") < label.index("labels?.get")
