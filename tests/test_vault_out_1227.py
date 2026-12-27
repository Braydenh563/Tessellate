"""The exported folder opens as a vault in any app that reads one: a note's file is called what the note is called, its
folder is its category, a `[[link]]` finds the file it names, and a board is also a canvas. Before, files were
`12-Kitchen-extension.md` under `ProjectsKitchen`, every link was dead and a board was this app's own JSON alone."""

from __future__ import annotations

import io
import json
import zipfile
from datetime import timedelta

from tessellate.core.database import Entry, MediaUpload, WhiteboardNode, WhiteboardObject, WhiteboardSketch
from tessellate.entry import app_import, manager, manager_wiki, vault_export, vault_import
from tessellate.entry.dir_import import parse_frontmatter


def _note(session, words, category="Projects/Kitchen", **kw):
    return manager.create_entry(session, words, category_name=category, **kw)


def _folder(client) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(client.get("/export/folder").content)) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def test_a_name_is_the_title_as_a_file_can_carry_it():
    names = vault_export.Names()
    assert names.give("# Kitchen extension: what's left?") == "Kitchen extension - what's left"
    assert names.give("kitchen extension - what's left") == "kitchen extension - what's left (2)", "no case apart: Windows and macOS"
    assert names.give("AC/DC [live] #1") == "AC-DC live 1"
    assert names.give("con") == "con note" and names.give("...") == "Untitled"
    assert names.give("Größe 東京 10:30") == "Größe 東京 10.30"
    assert len(names.give("word " * 60)) <= 80


def test_notes_are_called_by_their_titles_in_their_folders(client, session):
    _note(session, "# Kitchen extension\n\nThe builder is [[Hadley & Sons]].")
    _note(session, "# Hadley & Sons\n\nBuilder.")
    _note(session, "# Kitchen extension\n\nAnother one.", category="Reading")
    files = _folder(client)
    assert {"notes/Projects/Kitchen/Kitchen extension.md", "notes/Projects/Kitchen/Hadley & Sons.md", "notes/Reading/Kitchen extension (2).md"} <= set(files)


def test_a_link_names_the_file_and_shows_the_same_words(client, session):
    _note(session, "# Tiles: which ones?\n\nGrey.\n\n## Prices\n\n12 each.")
    _note(session, "# Index\n\nSee [[Tiles: which ones?]], [[Tiles: which ones?#Prices|the prices]], ![[Tiles: which ones?]] and [[Nobody]].\n\n```\n[[Tiles: which ones?]]\n```")
    text = _folder(client)["notes/Projects/Kitchen/Index.md"].decode()
    assert "See [[Tiles - which ones|Tiles: which ones?]], [[Tiles - which ones#Prices|the prices]], ![[Tiles - which ones]] and [[Nobody]]." in text
    assert "```\n[[Tiles: which ones?]]\n```" in text, "code is as written"


def test_a_name_with_a_hash_is_a_name_and_two_of_one_name_go_where_a_click_does(client, session):
    _note(session, "# C# notes\n\nx")
    _note(session, "# Paint\n\nx")
    _note(session, "# Paint\n\ny", category="Reading")
    _note(session, "# Index\n\n[[C# notes]] and [[Paint]]")
    files = _folder(client)
    text = files["notes/Projects/Kitchen/Index.md"].decode()
    picked = manager_wiki.find_by_wiki_name(session, "Paint")
    where = next(name for name, data in files.items() if name.startswith("notes/") and name.endswith(".json") and json.loads(data)["id"] == picked.id)
    named = where.rsplit("/", 1)[1].removesuffix(".json")
    assert "[[C notes|C# notes]]" in text
    assert ("[[Paint]]" if named == "Paint" else f"[[{named}|Paint]]") in text


def test_the_markdown_export_is_a_vault_too(client, session):
    _note(session, "# Tiles: which ones?\n\nGrey.")
    _note(session, "# Index\n\nSee [[Tiles: which ones?]].", category="Reading")
    with zipfile.ZipFile(io.BytesIO(client.get("/export/markdown").content)) as archive:
        files = {name: archive.read(name).decode() for name in archive.namelist()}
    assert "Projects/Kitchen/Tiles - which ones.md" in files
    assert "See [[Tiles - which ones|Tiles: which ones?]]." in files["Reading/Index.md"]


def test_a_binned_note_leaves_its_name_to_the_live_one(client, session):
    _note(session, "# Paint\n\nold").is_deleted = True
    _note(session, "# Paint\n\nnew")
    session.commit()
    files = _folder(client)
    assert b"new" in files["notes/Projects/Kitchen/Paint.md"] and b"old" in files["notes/_recycle-bin/Paint (2).md"]


def test_a_note_whose_name_is_a_folder_of_notes_is_not_its_attachment(client, session):
    _note(session, "# Kitchen", category="Projects")
    _note(session, "# Lights", category="Projects/Kitchen")
    files = _folder(client)
    assert "notes/Projects/Kitchen (2).md" in files and "notes/Projects/Kitchen/Lights.md" in files


def _board(session):
    note = _note(session, "# Tiles: which ones?\n\nGrey.")
    board = Entry(content="# Decide first", is_board=True)
    session.add(board)
    session.flush()
    card = WhiteboardNode(board_id=board.id, entry_id=note.id, x=0, y=0, width=300, height=200)
    words = WhiteboardObject(board_id=board.id, kind="text", x=400, y=10, width=200, height=80, data=json.dumps({"content": "Ask Tom", "bg": "#f2c037"}))
    page = WhiteboardObject(board_id=board.id, kind="text", x=400, y=200, width=200, height=80, data=json.dumps({"content": "https://example.org/a"}))
    frame = WhiteboardObject(board_id=board.id, kind="frame", x=-20, y=-20, width=700, height=300, data=json.dumps({"content": "This week"}))
    table = WhiteboardObject(board_id=board.id, kind="table", x=0, y=400, width=200, height=80, data=json.dumps({"cells": [["a", "b"], ["1", "2"]]}))
    session.add_all([card, words, page, frame, table])
    session.flush()
    session.add(WhiteboardSketch(board_id=board.id, data=json.dumps({
        "type": "link-straight", "sourceId": card.id, "sourceKind": "node", "targetId": words.id, "targetKind": "object", "endCap": "arrow",
        "label": "first", "sourceAnchor": {"x": 1, "y": 0.5}, "targetAnchor": {"x": 0, "y": 0.5}})))
    session.commit()
    return board


def test_a_board_is_a_canvas_too(client, session):
    _board(session)
    files = _folder(client)
    drawn = json.loads(files["boards/Decide first.canvas"])
    by_type = {}
    for node in drawn["nodes"]:
        by_type.setdefault(node["type"], []).append(node)
    assert by_type["file"][0]["file"] == "notes/Projects/Kitchen/Tiles - which ones.md"
    assert by_type["group"][0]["label"] == "This week"
    assert {n["text"] for n in by_type["text"]} == {"Ask Tom", "| a | b |\n| --- | --- |\n| 1 | 2 |"}
    assert by_type["link"][0]["url"] == "https://example.org/a"
    ends = {n["id"]: n for n in drawn["nodes"]}
    edge = drawn["edges"][0]
    assert (ends[edge["fromNode"]]["type"], ends[edge["toNode"]]["text"], edge["label"], edge["fromSide"], edge["toSide"]) == ("file", "Ask Tom", "first", "right", "left")
    assert len(vault_import.canvas("Decide first.canvas", files["boards/Decide first.canvas"])["shapes"]) == 5, "our own reader reads it"


def test_a_private_note_keeps_its_name_to_itself():
    names = vault_export.Names()
    assert [vault_export.note_name(names, "# Bank codes", private=True) for _ in range(2)] == ["Private note", "Private note (2)"]


def test_the_folder_comes_back_whole(client, session):
    _board(session)
    _note(session, "# Index\n\nSee [[Tiles: which ones?]].")
    files = [(f"Export/{name}", data) for name, data in _folder(client).items()]
    read = app_import.read("memorymap", files, parse_frontmatter)
    assert read.skipped == []
    assert {note.body for note in read.notes} >= {"# Index\n\nSee [[Tiles: which ones?]].", "# Tiles: which ones?\n\nGrey."}, "the note's own words"


def test_an_export_from_before_reads_as_it_did():
    record = {"id": 7, "content": "# Old\n\nWords.", "category": "Reading", "attachments": [], "sealed": False}
    files = [("notes/Reading/7-Old.md", b"# Old\n\nWords."), ("notes/Reading/7-Old.json", json.dumps(record).encode())]
    read = app_import.read("memorymap", files, parse_frontmatter)
    assert [note.body for note in read.notes] == ["# Old\n\nWords."] and read.skipped == []


def test_it_reads_as_a_vault_with_each_file_once(client, session):
    for title, data in (("One", b"\x89PNG 1"), ("Two", b"\x89PNG 2")):
        note = _note(session, f"# {title}\n\n![[plan.png]] and [[plan.png|the plan]]")
        session.commit()
        client.post(f"/entries/{note.id}/files", files={"file": ("plan.png", data, "image/png")}).raise_for_status()
    files = _folder(client)
    assert "![[Two/plan.png]] and [[Two/plan.png|the plan]]" in files["notes/Projects/Kitchen/Two.md"].decode(), "each its own plan"
    read = app_import.read("obsidian", [(f"Export/{name}", data) for name, data in files.items()], parse_frontmatter)
    two = next(note for note in read.notes if note.title == "Two")
    assert "memorymap" not in two.body and list(two.files.values()) == [b"\x89PNG 2"]


def _edit(files: dict[str, bytes], name: str, was: str, now: str) -> list[tuple[str, bytes]]:
    assert was in files[name].decode()
    return [(f"Export/{n}", data.replace(was.encode(), now.encode()) if n == name else data) for n, data in files.items()]


def test_a_copy_edited_in_another_app_comes_back_with_the_edit(client, session):
    """The sidecar won, always: an afternoon's writing in Obsidian was read past without a word."""
    _note(session, "# Tiles: which ones?\n\nGrey.")
    _note(session, "---\nstatus: open\n---\n# Index\n\nSee [[Tiles: which ones?]].", tags=["home"])
    session.commit()
    files = _folder(client)
    index = "notes/Projects/Kitchen/Index.md"
    read = app_import.read("memorymap", _edit(files, index, "?]].", "?]] and [[Tiles - which ones#Prices]]. Oak."), parse_frontmatter)
    note = next(n for n in read.notes if "# Index" in n.body)
    assert note.body == "---\nstatus: open\n---\n# Index\n\nSee [[Tiles: which ones?]] and [[Tiles: which ones?#Prices]]. Oak."
    assert note.tags == ["home"] and note.category == "Projects/Kitchen" and note.record["id"], "all else is as it was"
    crlf = app_import.read("memorymap", _edit(files, index, "\n", "\r\n"), parse_frontmatter)
    assert next(n for n in crlf.notes if "# Index" in n.body).body == "---\nstatus: open\n---\n# Index\n\nSee [[Tiles: which ones?]]."


def test_a_document_edited_in_another_app_comes_back_with_the_edit(client, session):
    client.post("/documents", json={"title": "Plan", "content": "One line."}).raise_for_status()
    files = _folder(client)
    read = app_import.read("memorymap", _edit(files, "documents/Plan.md", "One", "Another"), parse_frontmatter)
    assert [d["content"] for d in read.extra["documents"]] == ["Another line."]


def test_the_folder_as_a_vault_files_none_of_its_own_bookkeeping(client, session):
    _board(session)
    files = [(f"Export/{name}", data) for name, data in _folder(client).items()]
    read = app_import.read("obsidian", [*files, ("Export/notes/mine.json", b"{}")], parse_frontmatter)
    assert [name for name, _ in read.extra["loose"]] == ["Export/notes/mine.json"], "a file of your own is still yours"


def test_the_two_ways_back_through_the_app_say_the_same(client, session):
    """The route hands over files that wait on disk, which a list of bytes in a test is not."""
    board = _board(session)
    shown, alone = (client.post("/media/upload", files={"file": (name, b"\x89PNG\r\n\x1a\n" + name.encode() * 40, "image/png")}).json() for name in ("plan.png", "sink.png"))
    session.add(WhiteboardObject(board_id=board.id, kind="image", x=0, y=600, width=90, height=90, data=json.dumps({"url": shown["url"]})))
    session.commit()
    files = [("files", (f"Export/{name}", data, "application/octet-stream")) for name, data in _folder(client).items()]
    session.query(MediaUpload).delete()  # as in another notebook
    session.commit()
    #: L-general-10203: From Obsidian knows this notebook's own folder, so its notes are not made again.
    vault_way = client.post("/import/app?source=obsidian", files=files).json()
    assert (vault_way["source"], vault_way["imported"], vault_way["already"]) == ("memorymap", 0, 2)
    names = {row.original_name for row in session.query(MediaUpload)}
    assert names == {"plan.png", "sink.png"}, "a file of the folder's `media` is called what it was, not what it is stored by"
    for entry in session.query(Entry):
        entry.created_at -= timedelta(days=9)
    session.commit()
    own_way = client.post("/import/app?source=memorymap", files=files).json()
    assert (own_way["imported"], len(own_way["boards"]), len(own_way["ids"])) == (2, 1, 2)


def test_the_preview_says_which_pages_are_here_and_which_were_changed(client, session):
    """It said "7 notes will be imported" of a folder whose notes were all here but the one that was edited."""
    _note(session, "# Oak\n\nOne.")
    _note(session, "# Elm\n\nTwo.")
    session.commit()
    files = _edit(_folder(client), "notes/Projects/Kitchen/Elm.md", "Two", "Three")
    sent = [("files", (name, data, "application/octet-stream")) for name, data in files]
    rows = client.post("/import/app?source=memorymap&dry_run=1", files=sent).json()["notes"]
    assert {row["title"]: (row["already"], row["edited"]) for row in rows} == {"Oak": (True, False), "Elm": (False, True)}
