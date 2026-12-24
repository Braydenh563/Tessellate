"""The viewer's details panel and ⋯ (redesigned 2026-12-22): what the server
says of one file, and what the panel and the menu do with it."""

from __future__ import annotations

import re
from pathlib import Path

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]
VIEW = frontend_text("lightbox-view.js")
PNG = b"\x89PNG\r\n\x1a\n"


def test_an_uploads_meta_says_where_it_is_used_only_when_asked(client):
    """A scan of every note, so a viewer whose panel is closed does not pay for it."""
    up = client.post("/media/upload", files={"file": ("shot.png", PNG, "image/png")}).json()
    stored = up["url"].rsplit("/", 1)[-1]
    note = client.post("/entries", json={"content": f"The receipt\n\n![shot]({up['url']})"}).json()

    assert client.get(f"/media/meta/{stored}").json()["used_by"] == []
    used = client.get(f"/media/meta/{stored}?usage=true").json()["used_by"]
    assert [(u["kind"], u["id"]) for u in used] == [("note", note["id"])]


def test_an_attached_file_has_its_facts_by_id(client):
    """A note's own file is no upload, so the panel had nothing to show for it but its name."""
    note = client.post("/entries", json={"content": "Budget"}).json()
    client.post(f"/entries/{note['id']}/files", files={"file": ("plan.csv", b"item,cost\nrent,1", "text/csv")})
    row = client.get("/files/1/meta").json()
    assert row["original_name"] == "plan.csv" and row["size_bytes"] == 16
    assert [(u["kind"], u["id"]) for u in row["used_by"]] == [("note", note["id"])]
    assert client.get("/files/999/meta").status_code == 404


def test_the_facts_are_labelled_and_the_name_is_not_said_twice():
    """The panel's first line was "1600 x 900 · Added 12/22/2026 · sunrise.jpg", the bar's own name again at its end."""
    rows = VIEW[VIEW.index("function factRows(") :][:1800]
    for label in ('"Dimensions"', '"Size"', '"Added"', '"Used in"', '"Mark"', '"Pages"'):
        assert f"add({label}" in rows, label
    assert 'if (lb.nameCut()) add("Name"' in rows


def test_deleting_from_the_viewer_moves_on_through_the_files():
    """The row's own menu was a local array called `items`, so the delete spliced a menu row and tested the menu's length:
    the viewer stayed on the picture that had just gone."""
    remove = VIEW[VIEW.index("const remove = async () => {") :][:1100]
    assert "lb.items.splice(at, 1)" in remove and "if (!lb.items.length) lb.close();" in remove
    assert not re.search(r"(?<!lb\.)\bitems\.(splice|length)", remove)


def test_every_file_has_a_menu_and_no_row_that_would_do_nothing():
    """A .py or a zip had no ⋯ at all, and Copy image was offered on both."""
    rows = VIEW[VIEW.index("function fileRows(") :][:1200]
    assert "if (picture) rows.push(" in rows and "if (lb.shownText()) rows.push(" in rows
    assert "rows.push(lb.openTabRow)" in rows
    assert "/entries" not in rows


def test_a_recording_plays_and_stops_with_the_file():
    """A video opened on "can't be previewed here"; one left playing behind the next file would be worse."""
    assert re.search(r'document\.createElement\(video \? "video" : "audio"\)', VIEW)
    drop = VIEW[VIEW.index("lb.dropPlayer = () => {") :][:200]
    assert "old?.pause();" in drop and "old?.remove();" in drop
    assert "lb.dropPlayer();" in VIEW[VIEW.index("function resetFile(") :][:200]
    assert "lb.dropPlayer" in VIEW[VIEW.index("lb.close = ") :][:900], "closing the viewer must not leave a sound playing"


def test_an_answer_for_a_file_paged_away_from_is_dropped():
    """Paging fast, the first picture's late decode drew over the second."""
    shown = VIEW[VIEW.index("async function showPicture(") :][:900]
    assert shown.index("if (showing !== lb.showing) return false;") < shown.index('lb.img.classList.toggle("hidden", !ok)')
    assert "if (!found || showing !== lb.showing) return;" in VIEW and "const showing = (lb.showing = {});" in VIEW
