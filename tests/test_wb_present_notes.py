"""Source text: the panel, its keys and the fit are only seen in a running browser (measured by a Playwright run, numbers in CHANGELOG), so this pins the markup and the rules; the server half is a real request.

Speaker notes and the presenter view (L-general-727)."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRESENT = (ROOT / "frontend/js/whiteboard-present.js").read_text(encoding="utf-8")
JS = (ROOT / "frontend/js/whiteboard-present-notes.js").read_text(encoding="utf-8")
LIB = (ROOT / "frontend/js/whiteboard-library.js").read_text(encoding="utf-8")
HTML = (ROOT / "frontend/index.html").read_text(encoding="utf-8")
CSS = (ROOT / "frontend/css/library-lazy.css").read_text(encoding="utf-8")


def test_the_panel_and_its_button_exist_and_are_named():
    assert 'id="wb-present-notes-btn"' in HTML and 'aria-controls="wb-present-notes"' in HTML
    panel = HTML.split('id="wb-present-notes"')[1].split("</aside>")[0]
    for part in ("wb-present-next-title", "wb-present-timer", 'id="wb-present-notes-text"', 'aria-label="Speaker notes for this page"'):
        assert part in panel
    assert "style=" not in panel  # the CSP refuses inline style


def test_notes_live_on_the_frame_and_are_one_undo_step():
    assert "frame.data = { ...frame.data, notes: value || undefined }" in JS
    assert re.search(r'wbPushUndo\(\{ action: "move", kind: "object", id: frame\.id', JS.split("function notesSave")[1])
    assert "const MAX = 4000;" in JS and 'maxlength="4000"' in HTML


def test_n_toggles_it_and_the_text_box_keeps_its_own_keys():
    # The letters became a lookup (54559259, the complexity ratchet): `n` still toggles the notes, matched case-blind.
    assert "n: () => wbStartPresenting.notes.toggle()" in PRESENT and "letters[event.key.toLowerCase()]" in PRESENT
    assert 'event.target.id === "wb-present-notes-text") return wbStartPresenting.notes.key(event)' in PRESENT
    assert "function notesEnd() {\n    notesSave();" in JS  # ending saves what was typed
    assert 'prefs.set(KEY, open ? "1" : "0")' in JS
    assert "setInterval" not in JS  # a chain of timeouts: nothing wakes at rest


def test_the_frame_is_fitted_to_the_room_the_panel_leaves():
    assert "(rect.width - side - pad * 2) / w" in PRESENT and "(rect.width - side) / 2 - k * cx" in PRESENT


def test_the_page_menu_opens_it_and_the_sheet_places_it():
    assert "Speaker notes" in LIB and "wbPagePresent(id, true)" in LIB and "wbStartPresenting.notes.toggle(true, true)" in LIB
    assert re.search(r"\.wb-present-notes \{[^}]*right: var\(--space-4\);", CSS)


def test_the_server_keeps_a_frames_notes_and_bounds_them(ai_client):
    board = ai_client.post("/whiteboard/boards", json={"name": "Notes", "type": "board"}).json()
    body = {"kind": "frame", "data": {"content": "Intro", "notes": "Say hello\nthen the demo"}, "board_id": board["id"], "x": 0, "y": 0, "width": 240, "height": 140}
    made = ai_client.post("/whiteboard/objects", json=body)
    assert made.status_code in (200, 201), made.text
    assert made.json()["data"]["notes"] == "Say hello\nthen the demo"
    body["data"]["notes"] = "x" * 4001
    too_long = ai_client.post("/whiteboard/objects", json=body)
    assert too_long.status_code == 422
