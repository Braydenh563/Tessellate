"""What a person moving a vault from Obsidian would expect of the leftovers: empty pages that exist stay, a page is named
by its file, the top of the vault stays unfiled, and a preview reads a link to a part, and a picture mid-sentence, as words."""

from __future__ import annotations

import io
import json
import zipfile

from tessellate.core.database import Category, Entry, EntryRevision, MediaUpload
from tessellate.entry import filing_background, manager_text

PNG = b"\x89PNG\r\n\x1a\n" + b"a beach" * 40

VAULT = {
    "v/Trips.md": b"Pack from [[Packing list#Clothes]] and ![[beach.png]].\nSee [[Ideas]].\n",
    "v/Packing list.md": b"## Clothes\n- hat\n",
    "v/Ideas.md": b"",
    "v/Untitled.md": b"",
    "v/Trips/Beach day.md": b"![[beach.png]]\n",
    "v/media/beach.png": PNG,
}


def _send(client, vault=VAULT, **query):
    parts = [("files", (name, data, "application/octet-stream")) for name, data in vault.items()]
    asked = "&".join(f"{k}={v}" for k, v in {"source": "obsidian", **query}.items())
    return client.post(f"/import/app?{asked}", files=parts)


def _notes(session) -> dict[str, Entry]:
    return {e.source_path.removeprefix("obsidian:v/"): e for e in session.query(Entry).filter(Entry.source_path.isnot(None))}


def test_an_empty_page_with_a_name_comes_in(client, session):
    answer = _send(client).json()
    notes = _notes(session)
    assert notes["Ideas.md"].content == "# Ideas"
    assert "Untitled.md" not in notes and any("Untitled.md: empty" in said for said in answer["skipped"])


def test_a_page_opening_with_a_section_heading_keeps_its_file_name(client, session):
    _send(client)
    assert _notes(session)["Packing list.md"].content == "# Packing list\n\n## Clothes\n- hat"


def test_the_top_of_a_vault_with_folders_is_left_unfiled(client, session):
    _send(client)
    top = _notes(session)["Trips.md"]
    assert top.filing_state != "pending"


def test_a_flat_vault_is_still_filed_by_its_words(client, session, monkeypatch):
    #: Held here: the filer works beside the request, and on a busy machine it had filed the note before this looked.
    queued: list[int] = []
    monkeypatch.setattr(filing_background, "_queue_filing", lambda entry: queued.append(entry.id))
    _send(client, {"v/Trips.md": b"Flights to book.\n"})
    note = _notes(session)["Trips.md"]
    assert note.filing_state == "pending" and queued == [note.id]


def test_the_preview_reads_a_part_link_and_a_picture_in_a_sentence(client):
    rows = {row["path"]: row for row in _send(client, dry_run=1).json()["notes"]}
    assert rows["v/Trips.md"]["snippet"].startswith("Pack from Packing list > Clothes and beach.")


def test_a_link_to_a_part_reads_as_note_then_part():
    assert manager_text.wiki_shown("Packing list#Clothes") == "Packing list > Clothes"
    assert manager_text.wiki_shown("Packing list#^a1") == "Packing list"
    assert manager_text.wiki_shown("C# notes") == "C# notes"
    assert manager_text.wiki_shown("Issue #12") == "Issue #12"
    assert manager_text.wiki_shown("A#B|shown") == "shown"


def test_undo_takes_back_all_the_import_made_and_nothing_else_and_redo_brings_it(client, session):
    mine = client.post("/entries", json={"content": "Mine, from before.", "category": "Kept"}).json()
    vault = VAULT | {"v/Trips/loose.csv": b"a,b\n1,2\n"}
    report = _send(client, vault).json()["report"]
    session.expire_all()
    before = {c.name for c in session.query(Category)}
    assert "Trips" in before and session.query(MediaUpload).count() == 1
    got = client.get(f"/import/reports/{report}")
    assert got.json()["undo"] == {"undone": False, "notes": 4, "kept": 0}

    done = client.post(f"/import/reports/{report}/undo").json()
    session.expire_all()
    assert len(done["notes"]) == 4 and session.query(MediaUpload).count() == 0
    assert {c.name for c in session.query(Category)} == before - {"Trips"}
    assert [e.id for e in session.query(Entry).filter(Entry.is_deleted.is_(False))] == [mine["id"]]
    got = client.post(f"/import/reports/{report}/undo")
    assert got.json()["already"] is True

    got = client.post(f"/import/reports/{report}/redo")
    assert {kind: n for kind, n in got.json().items() if n} == {"notes": 4, "media": 1}
    session.expire_all()
    beach = _notes(session)["Trips/Beach day.md"]
    assert not beach.is_deleted and session.get(Category, beach.category_id).name == "Trips"
    got = client.post(f"/import/reports/{report}/undo")
    assert got.json()["notes"], "and it can be undone again"


def test_a_report_that_is_not_there_cannot_be_undone(client):
    got = client.post("/import/reports/20260101-000000000000-obsidian/undo")
    assert got.status_code == 404


def test_the_preview_names_the_loose_files_and_the_ones_that_will_be_refused(client):
    seen = _send(client, VAULT | {"v/a.csv": b"a\n", "v/raw.heic": b"heic"}, dry_run=1).json()
    assert seen["loose"] == 1 and seen["loose_names"] == ["a.csv"] and seen["refused"] == ["raw.heic"]


def _exported(client) -> dict[str, bytes]:
    answer = client.get("/export/folder")
    assert answer.status_code == 200
    with zipfile.ZipFile(io.BytesIO(answer.content)) as archive:
        return {f"out/{name}": archive.read(name) for name in archive.namelist()}


def test_an_exported_folder_picked_as_a_vault_is_known_and_an_added_page_comes_in(client, session):
    client.post("/entries", json={"content": "# Garden\n\nPlant the beans.", "category": "Home"})
    folder = _exported(client) | {"out/Added later.md": b"Water on Friday.\n"}
    rows = _send(client, folder, dry_run=1).json()["notes"]
    assert [row["already"] for row in rows if row["title"] == "Garden"] == [True]
    got = _send(client, folder)
    assert got.json()["imported"] == 1
    assert session.query(Entry).count() == 2
    got = _send(client, folder)
    assert got.json()["imported"] == 0  # the added page is known the second time


def test_a_page_edited_outside_updates_its_note_keeps_the_old_words_and_undoes(client, session):
    note = client.post("/entries", json={"content": "# Garden\n\nPlant the beans.", "category": "Home"}).json()
    folder = _exported(client)
    page = next(name for name in folder if name.endswith("/Garden.md"))
    folder[page] = folder[page].replace(b"the beans", b"the peas")
    done = _send(client, folder, source="memorymap").json()
    assert done["imported"] == 0 and done["updated"] == 1
    session.expire_all()
    assert session.query(Entry).count() == 1 and "peas" in session.get(Entry, note["id"]).content
    assert any("beans" in r.content for r in session.query(EntryRevision))

    client.post(f"/import/reports/{done['report']}/undo")
    session.expire_all()
    assert "beans" in session.get(Entry, note["id"]).content
    client.post(f"/import/reports/{done['report']}/redo")
    session.expire_all()
    assert "peas" in session.get(Entry, note["id"]).content


def test_undo_leaves_a_note_edited_since_the_import_alone_and_says_which(client, session):
    note = client.post("/entries", json={"content": "# Garden\n\nPlant the beans.", "category": "Home"}).json()
    folder = _exported(client)
    page = next(name for name in folder if name.endswith("/Garden.md"))
    folder[page] = folder[page].replace(b"the beans", b"the peas")
    report = _send(client, folder, source="memorymap").json()["report"]
    got = client.put(f"/entries/{note['id']}", json={"content": "# Garden\n\nPlant the peas, twelve rows."})
    assert got.status_code == 200, got.text
    done = client.post(f"/import/reports/{report}/undo").json()
    session.expire_all()
    assert "twelve rows" in session.get(Entry, note["id"]).content
    assert done["kept"] == 1 and done["updated"] == []


def test_with_the_switch_off_an_edited_page_comes_in_beside(client, session):
    client.post("/entries", json={"content": "# Garden\n\nPlant the beans.", "category": "Home"})
    folder = _exported(client)
    page = next(name for name in folder if name.endswith("/Garden.md"))
    folder[page] = folder[page].replace(b"the beans", b"the peas")
    got = _send(client, folder, source="memorymap", update=0)
    assert got.json()["imported"] == 1


def test_the_folder_is_known_when_it_was_sent_in_parts(client, session):
    """The page sends a folder to a staged batch, where its files wait on disk."""
    client.post("/entries", json={"content": "# Garden\n\nPlant the beans.", "category": "Home"})
    folder = _exported(client)
    batch = client.post("/import/app/batches").json()["batch"]
    client.post(f"/import/app/batches/{batch}?source=obsidian", files=[("files", (name, data)) for name, data in folder.items()])
    seen = client.post(f"/import/app?source=obsidian&dry_run=1&batch={batch}").json()
    assert seen["source"] == "memorymap" and [row["already"] for row in seen["notes"]] == [True]


def test_the_preview_counts_what_is_already_here_past_its_rows(client, session):
    """A re-import of 2,001 notes said "1,001 notes will be imported" with every one here."""
    from tessellate.entry import app_import

    files = [(f"v/{i}.md", f"Note {i}".encode()) for i in range(3)]
    from tessellate.entry import dir_import

    notes = app_import.read("obsidian", files, parse_frontmatter=dir_import.parse_frontmatter).notes
    app_import.write(session, "obsidian", notes)
    assert app_import.preview(session, "obsidian", notes, limit=1)["more_here"] == 2


def test_a_canvas_group_and_line_keep_their_colours_out_again(client):
    """L-whiteboard-10200."""
    canvas = {"nodes": [{"id": "g", "type": "group", "label": "G", "x": 0, "y": 0, "width": 400, "height": 300, "color": "5"},
                        {"id": "a", "type": "text", "text": "A", "x": 20, "y": 40, "width": 100, "height": 60},
                        {"id": "b", "type": "text", "text": "B", "x": 200, "y": 40, "width": 100, "height": 60}],
              "edges": [{"id": "e", "fromNode": "a", "toNode": "b", "color": "4"}, {"id": "f", "fromNode": "b", "toNode": "a"}]}
    _send(client, {"v/Board.canvas": json.dumps(canvas).encode()})
    out = next(json.loads(data) for name, data in _exported(client).items() if name.endswith(".canvas"))
    assert [n.get("color") for n in out["nodes"] if n["type"] == "group"] == ["5"]
    assert sorted(e.get("color", "") for e in out["edges"]) == ["", "4"]
