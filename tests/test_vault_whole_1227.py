"""A vault comes in whole: every file of an Obsidian folder is a note, a file on a note, a file in the Library, a board,
or named in the report with its reason. Before, a note lost its file name, a linked .csv and every loose file were
dropped without a word, and a canvas was not read at all."""

from __future__ import annotations

import json

from tessellate.core.database_manager import DatabaseManager
from tessellate.core.database import Attachment, Entry, MediaUpload, WhiteboardNode, WhiteboardObject, WhiteboardSketch
from tessellate.entry import app_import, manager_wiki, vault_import
from tessellate.entry.dir_import import parse_frontmatter
from tessellate.search.plain_line import plain_line

PNG = b"\x89PNG\r\n\x1a\n" + b"a plan" * 40

CANVAS = {
    "nodes": [
        {"id": "g", "type": "group", "x": -40, "y": -40, "width": 900, "height": 500, "label": "Ground floor"},
        {"id": "n", "type": "file", "file": "Projects/Kitchen.md", "x": 0, "y": 0, "width": 300, "height": 200},
        {"id": "t", "type": "text", "text": "Ask **Tom** about the drain", "x": 400, "y": 0, "width": 250, "height": 120, "color": "3"},
        {"id": "p", "type": "file", "file": "plan.png", "x": 0, "y": 260, "width": 200, "height": 150},
        {"id": "l", "type": "link", "url": "https://example.com/tiles", "x": 400, "y": 260, "width": 250, "height": 80},
        {"id": "x", "type": "file", "file": "Gone.md", "x": 700, "y": 260, "width": 200, "height": 80},
    ],
    "edges": [
        {"id": "e", "fromNode": "n", "fromSide": "right", "toNode": "t", "toSide": "left", "label": "before Friday", "color": "#aa0000"},
        {"id": "dead", "fromNode": "n", "toNode": "nobody"},
    ],
}

VAULT = {
    "House/.obsidian/app.json": b"{}",
    "House/Projects/Kitchen.md": b"---\nstatus: open\n---\nThe wall comes down first. See [[Hadley & Sons]], [[quotes.csv]] and ![[plan.png]].\n",
    "House/Hadley & Sons.md": b"Builder. Works Monday to Thursday.\n",
    "House/Own heading.md": b"# Lighting, by room\n\nTask lights over the bench.\n",
    "House/Untitled.md": b"No name was given to this one.\n",
    "House/plan.png": PNG,
    "House/quotes.csv": b"who,price\nHadley,4100\n",
    "House/Receipts/skip hire.pdf": b"%PDF-1.4\n%%EOF\n",
    "House/Receipts/raw.heic": b"heic",
    "House/Floor.canvas": json.dumps(CANVAS).encode(),
    "House/broken.canvas": b"{not json",
}


def _send(client, vault=None, **query):
    parts = [("files", (name, data, "application/octet-stream")) for name, data in (vault or VAULT).items()]
    asked = "&".join(f"{k}={v}" for k, v in {"source": "obsidian", **query}.items())
    return client.post(f"/import/app?{asked}", files=parts)


def _by_file(session) -> dict[str, Entry]:
    return {e.source_path.removeprefix("obsidian:House/"): e for e in session.query(Entry).filter(Entry.source_path.isnot(None))}


def test_a_page_keeps_its_file_name_as_its_title(client, session):
    assert _send(client).status_code == 201
    notes = _by_file(session)
    assert notes["Hadley & Sons.md"].content == "# Hadley & Sons\n\nBuilder. Works Monday to Thursday."
    assert notes["Projects/Kitchen.md"].content.startswith("---\nstatus: open\n---\n# Kitchen\n\nThe wall")
    assert notes["Own heading.md"].content.startswith("# Lighting, by room\n"), "a page that names itself is left as written"
    assert notes["Untitled.md"].content == "No name was given to this one."


def test_a_title_property_is_the_title_once(client, session):
    _send(client, {"v/kx.md": b"---\ntitle: Kitchen extension\nstatus: open\n---\nThe wall.\n",
                   "v/ky.md": b"---\ntitle: Kitchen too\n---\n# Kitchen too\n\nThe wall.\n"})
    kept = {e.source_path[-5:]: e.content for e in session.query(Entry)}
    assert kept["kx.md"] == "---\nstatus: open\n---\n# Kitchen extension\n\nThe wall."
    assert kept["ky.md"] == "# Kitchen too\n\nThe wall."


def test_a_linked_table_comes_with_its_note(client, session):
    _send(client)
    kitchen = _by_file(session)["Projects/Kitchen.md"]
    held = {a.filename for a in session.query(Attachment).filter(Attachment.entry_id == kitchen.id)}
    assert held == {"plan.png", "quotes.csv"}


def test_a_file_no_note_points_at_goes_to_the_library_and_once(client, session):
    body = _send(client).json()
    assert [m.original_name for m in session.query(MediaUpload).filter(MediaUpload.board_only.is_(False))] == ["skip hire.pdf"]
    assert body["library"] == 1 and len(body["media"]) == 1
    again = _send(client).json()
    assert again["library"] == 0 and again["imported"] == 0
    assert session.query(MediaUpload).count() == 2, "the receipt, and the plan the canvas shows"


def test_loose_files_stay_when_asked_to_and_the_report_says_so(client, session):
    body = _send(client, loose=0).json()
    assert body["library"] == 0
    assert any("skip hire.pdf" in line and "no note points at it" in line for line in body["skipped"])


def test_every_file_is_accounted_for(client, session):
    body = _send(client).json()
    notes = _by_file(session)
    left = " ".join(body["skipped"])
    assert "raw.heic" in left and "HEIC" in left
    assert "broken.canvas" in left
    seen = {n.split("/", 1)[1] for n in VAULT if "/." not in n}
    landed = set(notes) | {"plan.png", "quotes.csv", "Receipts/skip hire.pdf", "Receipts/raw.heic", "broken.canvas"}
    assert seen == landed
    assert body["counts"]["library"] == 1 and body["counts"]["boards"] == 1 and body["counts"]["attached"] == 2


def test_the_preview_says_what_is_loose_and_what_is_a_board(client, session):
    seen = _send(client, dry_run=1).json()
    #: The count is of what will be filed (L-general-10205); what the Library refuses is named apart, not counted in.
    assert seen["loose"] == 1 and seen["refused"] == ["raw.heic"] and seen["boards"] == 1
    assert session.query(Entry).count() == 0 and session.query(MediaUpload).count() == 0


def test_a_canvas_becomes_a_board_with_its_notes_words_pictures_and_lines(client, session):
    body = _send(client).json()
    notes = _by_file(session)
    board = notes["Floor.canvas"]
    assert board.is_board and board.content == "# Floor" and board.id in body["ids"]
    card = session.query(WhiteboardNode).filter(WhiteboardNode.board_id == board.id).one()
    assert (card.entry_id, card.x, card.width) == (notes["Projects/Kitchen.md"].id, 0, 300)
    shapes = session.query(WhiteboardObject).filter(WhiteboardObject.board_id == board.id).all()
    kinds = sorted(s.kind for s in shapes)
    assert kinds == ["frame", "image", "text", "text", "text"]
    words = {json.loads(s.data).get("content") for s in shapes if s.kind == "text"}
    assert "Ask **Tom** about the drain" in words and "https://example.com/tiles" in words and "[[Gone]]" in words
    line = json.loads(session.query(WhiteboardSketch).filter(WhiteboardSketch.board_id == board.id).one().data)
    text = next(s for s in shapes if "drain" in s.data)
    assert (line["sourceId"], line["targetKind"], line["targetId"]) == (card.id, "object", text.id)
    assert line["label"] == "before Friday" and line["endCap"] == "arrow"
    assert client.get(f"/whiteboard/?board_id={board.id}").status_code == 200


def test_a_canvas_comes_in_once(client, session):
    _send(client)
    _send(client)
    assert session.query(Entry).filter(Entry.is_board.is_(True)).count() == 1


def test_an_excluded_board_stays_out(client, session):
    seen = _send(client, dry_run=1).json()
    key = next(row["key"] for row in seen["notes"] if row.get("board"))
    parts = [("files", (name, data, "application/octet-stream")) for name, data in VAULT.items()]
    client.post("/import/app?source=obsidian", files=parts, data={"exclude": json.dumps([key])})
    assert session.query(Entry).filter(Entry.is_board.is_(True)).count() == 0


def test_dropped_files_are_never_filed_as_loose(client, session):
    _send(client, {"a.md": b"one\n", "b.pdf": b"%PDF-1.4\n"}, dropped=1)
    assert session.query(MediaUpload).count() == 0


def test_a_canvas_with_hostile_numbers_or_shapes_is_read_or_left_never_a_crash():
    for data in (b"[]", b'{"nodes": 3}', b'{"nodes": [{"id": "a", "type": "text", "x": "NaN", "y": null, "width": 1e999, "height": -4, "text": 7}]}'):
        got = vault_import.canvas("a.canvas", data)
        for shape in (got or {}).get("shapes", []):
            assert all(abs(shape[k]) < 1e7 for k in ("x", "y", "width", "height"))


def test_reading_keeps_a_file_waiting_on_disk_out_of_memory():
    read = app_import.read("obsidian", [("v/a.md", b"one"), ("v/b.pdf", b"%PDF")], parse_frontmatter)
    assert [name for name, _ in read.extra["loose"]] == ["v/b.pdf"]


def test_links_find_a_file_by_its_folder_and_a_canvas_by_its_name(client, session):
    _send(client, {"V/A/Notes.md": b"First.", "V/B/Notes.md": b"Second.", "V/Plan.canvas": b"{}"})
    second = session.query(Entry).filter(Entry.source_path == "obsidian:V/B/Notes.md").one()
    assert manager_wiki.find_by_wiki_name(session, "B/Notes").id == second.id
    assert manager_wiki.find_by_wiki_name(session, "Plan.canvas").is_board


def test_previews_leave_out_a_blocks_mark(client, session):
    assert plain_line("The drain runs here. ^drain\nx ^2") == "The drain runs here. x ^2"
    assert plain_line("See ![[Site visit#^drain]] and [[Site visit#^drain|the drain]]") == "See Site visit and the drain"


def test_an_imported_picture_is_a_picture(client, session):
    """It was kept with no type: a file card in its note, never read or captioned."""
    _send(client)
    kitchen = _by_file(session)["Projects/Kitchen.md"]
    out = {a["filename"]: a["is_image"] for a in client.get(f"/entries/{kitchen.id}").json()["attachments"]}
    assert out == {"plan.png": True, "quotes.csv": False}


def test_pictures_imported_before_are_pictures_at_the_next_start(tmp_path):
    first = DatabaseManager(tmp_path / "n.db")
    with first.session() as session:
        session.add(Entry(id=1, content="x"))
        session.flush()
        for name in ("a.png", "b.nobodyknows"):
            session.add(Attachment(entry_id=1, filename=name, stored_name=name, mime="application/octet-stream"))
        session.commit()
    first.engine.dispose()
    again = DatabaseManager(tmp_path / "n.db")
    with again.session() as session:
        assert {a.stored_name: a.mime for a in session.query(Attachment)} == {"a.png": "image/png", "b.nobodyknows": "application/octet-stream"}
    again.engine.dispose()


def test_a_canvas_a_note_names_is_a_board_and_not_a_file_on_it(client, session):
    _send(client, {"V/Plan.canvas": b"{}", "V/Index.md": b"See [[Plan.canvas]]."})
    assert session.query(Attachment).count() == 0


def test_a_heading_and_the_line_under_it_name_no_place():
    """"# Site visit" above "Met Tom Hadley" was read as a visit to "Met Tom Hadley", and tagged the note with it."""
    assert app_import.people_and_places("# Site visit\n\nMet Tom Hadley at the house.")["places"] == []
    assert app_import.people_and_places("# Who to call\n\nOrder Tiles soon.")["people"] == []
    assert app_import.people_and_places("We met in Lisbon.")["places"] == ["Lisbon"]
