"""Source text: the sheet is drawn by a lazy module behind a menu, measured by
a browser probe; the API half is behaviour.

L-ui-modernisation-1378: a note type chooses an icon from the one picker
(emoji or Phosphor, stored as the document icon's `ph:` shape), shows it in the
Note types sheet, and the API holds the longest Phosphor name."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JS = (ROOT / "frontend/js/note-properties.js").read_text(encoding="utf-8")


def test_the_longest_phosphor_name_fits_and_clears(client):
    css = (ROOT / "frontend/vendor/phosphor/style.css").read_text(encoding="utf-8")
    longest = max(re.findall(r"\.ph-([a-z0-9-]+):before", css), key=len)
    made = client.post("/note-types", json={"name": "Trip", "icon": f"ph:{longest}"})
    assert made.status_code == 201, made.text
    tid = made.json()["id"]
    changed = client.patch(f"/note-types/{tid}", json={"icon": "🧳"})
    assert changed.status_code == 200
    listed = client.get("/note-types").json()
    assert next(t for t in listed if t["id"] == tid)["icon"] == "🧳"
    cleared = client.patch(f"/note-types/{tid}", json={"icon": None})
    assert cleared.status_code == 200
    listed = client.get("/note-types").json()
    assert next(t for t in listed if t["id"] == tid)["icon"] is None


def test_the_sheet_picks_shows_and_clears_the_icon():
    assert 'pickIconOrEmoji({' in JS and 'modes: ["emoji", "icon"]' in JS
    assert '`ph:${value}`' in JS, "an icon is stored in the document icon's shape"
    assert "row.appendChild(noteTypeIconEl(t.icon))" in JS
    assert '"ph:smiley Icon…"' in JS and '"ph:x-circle No icon"' in JS
    #: The name becomes a class only when it has the closed shape.
    assert "/^ph:([a-z0-9-]+)$/" in JS
    assert re.search(r"pushRequestUndo\([^;]*\{ icon: before \}, \{ icon \}, noteTypesSheetRepaint\)", JS), "Undo puts the old icon back"
