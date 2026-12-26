"""A note's `---` properties block is never printed as its words (GRAPH_PLAN,
"After KG1 to KG9").

KG7 fixed the graph label, the link chip and the mentions line; a search
snippet, the Library's card preview, a reminder's note line, a document's card
and a contradiction's excerpt still quoted the raw opening, `--- status: open
---`, as if it were prose.
"""

from __future__ import annotations

import re
from datetime import timedelta

from tessellate.ai.study import note_title
from tessellate.core.database import utcnow
from tessellate.entry import manager_text
from tessellate.search import engine
from tests import _js_scope
import pytest
from tests._clock import SUITE_NOW, pin_clock
from tests._app_js import frontend_text, with_pieces


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    """Data here is built from SUITE_NOW, and the app reads the same pinned clock."""
    pin_clock(monkeypatch, SUITE_NOW)

NOTE = "---\nstatus: open\ntype: meeting\n---\n# Kiln plan\n\nFire on Thursday."
UNTITLED = "---\nstatus: open\n---\nFire the kiln on Thursday."


def _no_block(text: str) -> None:
    assert "status: open" not in text, text
    assert not text.startswith("---"), text


def test_remove_title_reads_past_the_block():
    out = manager_text.remove_title(NOTE)
    assert "# Kiln plan" not in out and "Fire on Thursday." in out


def test_the_library_card_preview_has_no_block(client):
    client.post("/entries", json={"content": NOTE})
    client.post("/entries", json={"content": UNTITLED})
    notes = [i for i in client.get("/library").json()["items"] if i["kind"] == "note"]
    assert len(notes) == 2
    for item in notes:
        _no_block(item["preview"])
        _no_block(item["title"])
    assert {i["preview"] for i in notes} == {"Fire on Thursday.", "Fire the kiln on Thursday."}


def test_the_binned_preview_has_no_block(client):
    made = client.post("/entries", json={"content": NOTE}).json()
    client.delete(f"/entries/{made['id']}")
    binned = [i for i in client.get("/library").json()["items"] if i["kind"] == "archived"]
    assert binned
    for item in binned:
        _no_block(item["preview"])


def test_a_search_snippet_has_no_block(client, session):
    client.post("/entries", json={"content": UNTITLED})
    hits = engine.search(session, "kiln", ctx=None)
    assert hits
    for hit in hits:
        _no_block(hit.snippet)
    assert hits[0].snippet == "Fire the kiln on Thursday."


def test_a_search_snippet_for_a_word_only_the_block_has(client, session):
    client.post("/entries", json={"content": UNTITLED})
    for hit in engine.search(session, "status", ctx=None):
        _no_block(hit.snippet)


def test_a_reminders_note_line_has_no_block(client):
    made = client.post("/entries", json={"content": UNTITLED}).json()
    due = (utcnow() + timedelta(days=1)).isoformat()
    row = client.post("/reminders", json={"text": "x", "due_at": due, "entry_id": made["id"]}).json()
    _no_block(row["entry_preview"])
    assert row["entry_preview"].startswith("Fire the kiln")


def test_a_documents_card_preview_has_no_block(client):
    client.post("/documents", json={"title": "Plan", "content": "---\nstatus: open\n---\n\nFire the kiln."})
    docs = [i for i in client.get("/library").json()["items"] if i["kind"] == "document"]
    assert docs
    _no_block(docs[0]["preview"])
    assert docs[0]["preview"].startswith("Fire the kiln")


def test_apply_title_puts_the_heading_after_the_block():
    out = manager_text.apply_title(UNTITLED, "Kiln day")
    assert out == "---\nstatus: open\n---\n# Kiln day\nFire the kiln on Thursday."
    assert manager_text.apply_title(NOTE, "Kiln day").startswith("---\nstatus: open\ntype: meeting\n---\n# Kiln day\n")
    assert manager_text.remove_title(out).endswith("---\nFire the kiln on Thursday.")


def test_a_search_hit_is_titled_by_the_line_after_the_block(client, session):
    client.post("/entries", json={"content": NOTE})
    hits = engine.search(session, "kiln", ctx=None)
    assert hits and hits[0].title == "Kiln plan"


def test_an_ask_card_has_no_block():
    from tessellate.ai import cards

    item = cards._note_item({"id": 3, "content": UNTITLED})
    assert item["label"].startswith("Fire the kiln")
    assert item["snippet"] == "Fire the kiln on Thursday."


def test_the_frontends_raw_content_clips_read_past_the_block():
    """The places that cut `entry.content` for a label read it through
    `stripFrontmatter` first (it is one function, shell-reminders.js)."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "frontend" / "js"
    # The palette is not here since INBOX 666: it lists commands and places
    # only, so it shows no note content to clip (the line below still holds
    # it to that).
    #: The re-evaluate card moved from lightbox.js to entry-card.js (unslop 15, boot bytes).
    #: `noteNamePlain` reads through `stripFrontmatter` itself, so graph files may name a note through it (L-general-7352).
    assert "stripFrontmatter(" in frontend_text("chat-attach.js").split("function noteNamePlain")[1][:200]
    assert "noteNamePlain" in with_pieces("graph.js")
    for name in ("categories-panel", "entry-card", "notes-list"):
        text = frontend_text(f"{name}.js")
        # `noteNamePlain` (chat-attach.js) is the one name-of-a-note helper, and reads through `stripFrontmatter` itself.
        assert "stripFrontmatter(" in text or "noteNamePlain(" in text, name
    assert re.search(r"function noteNamePlain\([^)]*\) \{\n[^\n]*stripFrontmatter\(", (root / "chat-attach.js").read_text(encoding="utf-8"))
    assert "entry.content.slice(0, 60)" not in with_pieces("graph.js")
    assert "e.content.slice(0, 55)" not in _js_scope.unwrapped((root / "app-palette.js").read_text(encoding="utf-8"))


def test_a_contradictions_excerpt_has_no_block():
    from tessellate.ai import tensions

    _no_block(tensions._excerpt(UNTITLED))


def test_the_unfinished_widgets_titles_read_past_the_block(client):
    client.post("/entries", json={"content": "---\nstatus: open\n---\n# Kiln plan\n\n- [ ] glaze"})
    client.post("/entries", json={"content": "---\nstatus: open\n---\n- [ ] fire the kiln"})
    rows = client.get("/statistics/widgets").json()["all"]["unfinished"]["rows"]
    for row in rows:
        _no_block(row["title"])
    assert {row["title"] for row in rows} == {"Kiln plan", "fire the kiln"}


def test_the_dashboards_note_widgets_read_past_the_block():
    """Recently added, the random note and the unfinished-checklists title each
    cut a note's raw text; with a `---` block first they showed `---` and the
    fields as the note's words (found by `scratchpad/ui-sweeps/deepflows.js`,
    which opened the dashboard on a notebook with properties)."""
    from pathlib import Path

    text = frontend_text("dashboard.js") + frontend_text("dashboard-focus.js")
    #: A private note shows "Private note" instead (L-general-464, 7caf620f5); every other note is still stripped first.
    #: The row is drawn in dashboard-cards.js, its blocks (checklist, picture, link) shown as themselves.
    assert "const raw = entry.is_private ? \"Private note\" : previewBlocks(wikiLinks.words(stripFrontmatter(entry.content || \"\")))" in frontend_text("dashboard-cards.js")
    #: L-ui-modernisation-67 unwraps `[[links]]` between the strip and the cut; the strip still comes first.
    assert "truncateMarkdownSafe(wikiLinks.words(stripFrontmatter(note.content))" in text
    #: The unfinished-checklists title is now made by the server (038cb4a25: the widget reads `/statistics/widgets`),
    #: so the next test asks the route; here, that the row shows that name and cuts no text of its own.
    activity = frontend_text("dashboard-activity.js")
    widget = activity.split("async function renderUnfinishedWidget(", 1)[1].split("\n}\n", 1)[0]
    assert "(await dashFigures()).all.unfinished?.rows" in widget and "title: title.slice(0, 70)" in widget
    assert "content" not in widget
    helper = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "chat-attach.js").read_text(encoding="utf-8")
    assert "stripFrontmatter(String(content ?? \"\"))" in helper


def test_a_picture_written_into_a_note_is_not_its_name():
    """The Unfinished widget's rows are named by the server now, which named a picture's markup "!Fern|360|left"."""
    assert note_title("![Fern|360|left](/media/q.jpg)\n- [ ] water it") == "water it"
    assert note_title("![a](/files/3) Shopping\n- [ ] milk") == "Shopping"
    assert note_title("![Fern|360|left](/media/q.jpg)") == "Fern"
