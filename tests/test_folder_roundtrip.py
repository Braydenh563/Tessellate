"""Export then import into an empty notebook, equal on every field
(WORLD_CLASS_PLAN 25b, the gate of Brief 48 step 2).

The comparison is `export_folder.snapshot` before and after: every record
the export writes, with the ids the import made mapped back to the old
ones. `first_difference` names the first field that differs, so a failure
says where rather than "not equal"."""

from __future__ import annotations

import io
import json
import time
import zipfile

import pytest

from tessellate.api.routes_settings_transfer import _parse_frontmatter
from tessellate.core import deps
from tessellate.core.database import Entry
from tessellate.entry import app_import, export_folder
from tests.fixtures import notebook500
from tests._clock import SUITE_NOW, pin_clock


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    """Data here is built from SUITE_NOW, and the app reads the same pinned clock."""
    pin_clock(monkeypatch, SUITE_NOW)


def first_difference(a: object, b: object, path: str = "") -> str | None:
    """The path of the first value that differs, or None when equal."""
    if isinstance(a, dict) and isinstance(b, dict):
        for key in sorted(set(a) | set(b), key=str):
            if key not in a or key not in b:
                return f"{path}/{key}: only in {'before' if key in a else 'after'}"
            found = first_difference(a[key], b[key], f"{path}/{key}")
            if found:
                return found
        return None
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return f"{path}: {len(a)} items before, {len(b)} after"
        for i, (x, y) in enumerate(zip(a, b)):
            found = first_difference(x, y, f"{path}[{i}]")
            if found:
                return found
        return None
    return None if a == b else f"{path}: {a!r} before, {b!r} after"


def _back(snap: dict, idmap: dict) -> dict:
    """The after-snapshot in the before-snapshot's ids."""
    old = {new: was for was, new in idmap.items()}

    def note(record: dict) -> dict:
        record = dict(record, id=old.get(record["id"], record["id"]))
        record["parent_id"] = old.get(record["parent_id"], record["parent_id"])
        record["links"] = [dict(link, target_entry_id=old.get(link["target_entry_id"])) for link in record["links"]]
        if "canvas" in record:
            canvas = record["canvas"]
            record["canvas"] = dict(canvas, nodes=[dict(n, entry_id=old.get(n["entry_id"])) for n in canvas["nodes"]])
        return record

    documents = {}
    for record in snap["documents"].values():
        documents[record["title"]] = dict(record, id=None, notes=[old.get(n) for n in record["notes"]])
    return {
        "notes": {old[k]: note(v) for k, v in snap["notes"].items() if k in old},
        "boards": {old[k]: note(v) for k, v in snap["boards"].items() if k in old},
        "documents": documents,
    }


def _binned_stamp_aside(snap: dict) -> dict:
    """A binned row's `deleted_at` is the import's own time, not the export's
    (Brief 101b: the bin clock restarts, or the startup sweep purges the row
    just imported), so both sides compare "binned", not the instant."""
    for group in ("notes", "boards"):
        for record in snap[group].values():
            if record.get("deleted_at"):
                record["deleted_at"] = "binned"
    return snap


def _by_title(snap: dict) -> dict:
    return dict(_file_ids_aside(snap), documents={r["title"]: dict(r, id=None) for r in snap["documents"].values()})


def _file_ids_aside(snap: dict) -> dict:
    """A file's number is new here, as a document's is."""
    def bare(rows: dict) -> dict:
        return {k: dict(v, attachments=[dict(a, id=None) for a in v["attachments"]]) for k, v in rows.items()}

    return dict(snap, notes=bare(snap["notes"]), boards=bare(snap["boards"]))


def _bin_date_aside(snap: dict) -> dict:
    """A binned note past the bin's days gets a fresh period on import (a
    separate test pins that), so its date is the one field not compared."""
    return dict(snap, notes={k: dict(v, deleted_at=None) if v.get("is_deleted") else v for k, v in snap["notes"].items()})


@pytest.fixture()
def exported(client, tmp_path):
    """The fixture notebook's snapshot and its folder zip, then a fresh,
    empty notebook open in its place."""
    session = deps.get_db().session()
    notebook500.build(session, deps.get_config().uploads_dir)
    before = export_folder.snapshot(session, deps.get_config().uploads_dir)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        export_folder.export(session, deps.get_config().uploads_dir, archive)
    session.close()
    deps.reset_app_state()
    deps.init_app_state(data_dir=tmp_path / "empty")
    yield before, buffer.getvalue()


def _import(data: bytes):
    session = deps.get_db().session()
    result = app_import.read("memorymap", [("tessellate-notebook.zip", data)], parse_frontmatter=_parse_frontmatter)
    written = export_folder.write(session, result, deps.get_config().uploads_dir)
    return session, result, written


def test_the_500_note_notebook_comes_back_equal_on_every_field(exported):
    before, data = exported
    t0 = time.process_time()
    session, result, written = _import(data)
    took = time.process_time() - t0
    after = export_folder.snapshot(session, deps.get_config().uploads_dir)
    session.close()
    print(f"\nimport of {len(result.notes)} notes and boards: {took:.2f} s; skipped {len(result.skipped)}")
    assert result.skipped == []
    assert written["said"] == []
    assert written["imported"] == 503 and written["already"] == 0
    diff = first_difference(_binned_stamp_aside(_by_title(before)), _binned_stamp_aside(_file_ids_aside(_back(after, written["idmap"]))))
    assert diff is None, diff


def test_a_second_import_of_the_same_folder_makes_nothing(exported):
    _, data = exported
    session, _, first = _import(data)
    session.close()
    session, _, second = _import(data)
    session.close()
    assert first["imported"] == 503
    assert (second["imported"], second["already"], second["documents"]) == (0, 503, 0)


def test_the_sidecar_wins_over_the_front_matter(exported):
    _, data = exported
    source = zipfile.ZipFile(io.BytesIO(data))
    manifest = json.loads(source.read("index.json"))
    row = manifest["notes"][1]
    edited = io.BytesIO()
    with zipfile.ZipFile(edited, "w") as archive:
        for name in source.namelist():
            body = source.read(name)
            if name == row["md"]:
                body = body.replace(b"category: ", b"category: Changed by hand ", 1)
            archive.writestr(name, body)
    session, _, written = _import(edited.getvalue())
    sidecar = json.loads(source.read(row["sidecar"]))
    entry_id = written["idmap"][sidecar["id"]]
    after = export_folder.snapshot(session, deps.get_config().uploads_dir)
    session.close()
    assert after["notes"][entry_id]["category"] == sidecar["category"]


def test_a_sidecars_groups_and_extra_categories_come_back(exported):
    """L-world-class-692: the export writes `groups` and `also_in`; the import restores them."""
    from tessellate.repo import memberships

    _, data = exported
    source = zipfile.ZipFile(io.BytesIO(data))
    row = json.loads(source.read("index.json"))["notes"][3]
    edited = io.BytesIO()
    with zipfile.ZipFile(edited, "w") as archive:
        for name in source.namelist():
            body = source.read(name)
            if name == row["sidecar"]:
                body = json.dumps({**json.loads(body), "also_in": ["Ideas"], "groups": ["Trip plan"]}).encode()
            archive.writestr(name, body)
    session, _, written = _import(edited.getvalue())
    entry = session.get(Entry, written["idmap"][json.loads(source.read(row["sidecar"]))["id"]])
    assert memberships.for_one(session, entry) == (["Ideas"], ["Trip plan"])
    session.close()


def test_a_note_with_no_sidecar_reads_its_front_matter(exported):
    _, data = exported
    source = zipfile.ZipFile(io.BytesIO(data))
    row = json.loads(source.read("index.json"))["notes"][7]
    trimmed = io.BytesIO()
    with zipfile.ZipFile(trimmed, "w") as archive:
        for name in source.namelist():
            if name != row["sidecar"]:
                archive.writestr(name, source.read(name))
    session, result, written = _import(trimmed.getvalue())
    session.close()
    note = next(n for n in result.notes if n.path == row["md"][:-3])
    assert note.record["category"] == "Travel" and note.record["pinned"] is True
    assert export_folder.ATTACHMENTS_MARK not in note.body


def test_the_route_takes_a_memorymap_folder(exported):
    from fastapi.testclient import TestClient

    from tessellate.api.app import create_app

    _, data = exported
    client = TestClient(create_app())
    reply = client.post("/import/app?source=memorymap", files=[("files", ("tessellate-notebook.zip", data, "application/zip"))])
    assert reply.status_code == 201, reply.text
    body = reply.json()
    assert body["imported"] == 503 and body["skipped"] == []


def test_a_connector_and_a_map_reference_come_back_joined_to_their_items(client, tmp_path):
    """OPEN row 812: ids inside a board's data were copied, not remapped, so a
    connector came back joined to whatever had its old numbers and a map's
    note node pointed at another note. The export also writes each end by
    place; the import turns it into the new ids."""
    from tessellate.core.database import Entry, WhiteboardNode, WhiteboardObject, WhiteboardSketch
    from tessellate.entry import manager

    session = deps.get_db().session()
    note = manager.create_entry(session, "Joined note")
    board = manager.create_entry(session, "Linked board")
    board.is_board = True
    session.flush()
    card = WhiteboardNode(board_id=board.id, entry_id=note.id, x=0.0, y=0.0)
    box = WhiteboardObject(board_id=board.id, kind="text", data=json.dumps({"content": "Box"}))
    ref = WhiteboardObject(board_id=board.id, kind="note", data=json.dumps({"ref_id": note.id}))
    session.add_all([card, box, ref])
    session.flush()
    session.add(WhiteboardSketch(board_id=board.id, data=json.dumps({
        "type": "link-straight", "sourceId": card.id, "targetId": box.id, "targetKind": "object", "endCap": "arrow"})))
    session.commit()
    note_id, card_id, box_id = note.id, card.id, box.id
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        export_folder.export(session, deps.get_config().uploads_dir, archive)
    session.close()
    deps.reset_app_state()
    deps.init_app_state(data_dir=tmp_path / "empty")
    # The notebook it lands in already has rows, so every new id differs
    # from the old one and a copied id would point at the wrong item.
    session = deps.get_db().session()
    other = manager.create_entry(session, "Already here")
    other.is_board = True
    for i in range(3):
        manager.create_entry(session, f"earlier {i}")
    session.flush()
    session.add_all([WhiteboardNode(board_id=other.id, entry_id=other.id, x=0.0, y=0.0) for _ in range(3)])
    session.add_all([WhiteboardObject(board_id=other.id, kind="text", data="{}") for _ in range(3)])
    session.add_all([WhiteboardSketch(board_id=other.id, data="{}") for _ in range(3)])
    session.commit()
    session.close()
    session, _, written = _import(buffer.getvalue())
    assert written["said"] == [], written["said"]
    new_board = session.query(Entry).filter(Entry.content.like("Linked board%")).one()
    new_note = session.query(Entry).filter(Entry.content.like("Joined note%")).one()
    new_card = session.query(WhiteboardNode).filter_by(board_id=new_board.id).one()
    objects = {o.kind: o for o in session.query(WhiteboardObject).filter_by(board_id=new_board.id)}
    link = json.loads(session.query(WhiteboardSketch).filter_by(board_id=new_board.id).one().data)
    assert (link["sourceId"], link["targetId"]) == (new_card.id, objects["text"].id), link
    assert link["targetKind"] == "object" and link["endCap"] == "arrow"
    assert json.loads(objects["note"].data)["ref_id"] == new_note.id
    assert new_note.id != note_id and new_card.id != card_id and objects["text"].id != box_id
    session.close()


def test_a_maps_cards_open_the_same_document_file_and_link(client, tmp_path):
    """L-general-6200: these came in with their old numbers, so a card opened whatever had that number here."""
    from tessellate.core.database import Attachment, Bookmark, Document, Entry, WhiteboardObject
    from tessellate.entry import manager

    session = deps.get_db().session()
    uploads = deps.get_config().uploads_dir
    uploads.mkdir(parents=True, exist_ok=True)
    (uploads / "plan.txt").write_text("the plan", encoding="utf-8")
    note, board = manager.create_entry(session, "Note with a file"), manager.create_entry(session, "Map of things")
    board.is_board = True
    paper, link = Document(title="Paper", content="words"), Bookmark(url="https://example.org/a", title="A")
    held = Attachment(entry_id=note.id, filename="plan.txt", stored_name="plan.txt", size=8)
    session.add_all([paper, link, held])
    session.flush()
    olds = {"document": paper.id, "link": link.id, "file": held.id}
    session.add_all([WhiteboardObject(board_id=board.id, kind=k, data=json.dumps({"ref_id": i, "content": k})) for k, i in olds.items()])
    session.add(WhiteboardObject(board_id=board.id, kind="document", data=json.dumps({"ref_id": 9999, "content": "gone"})))
    session.commit()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        export_folder.export(session, uploads, archive)
    session.close()
    deps.reset_app_state()
    deps.init_app_state(data_dir=tmp_path / "empty")
    session = deps.get_db().session()
    first = manager.create_entry(session, "Already here")
    session.add_all([Document(title="Mine", content="x"), Bookmark(url="https://example.org/mine", title="Mine"),
                     Attachment(entry_id=first.id, filename="mine.txt", stored_name="mine.txt", size=1)])
    session.commit()
    session.close()
    session, _, written = _import(buffer.getvalue())
    new_board = session.query(Entry).filter(Entry.content.like("Map of things%")).one()
    cards = {}
    for row in session.query(WhiteboardObject).filter_by(board_id=new_board.id):
        data = json.loads(row.data)
        cards[data["content"]] = data.get("ref_id")
    assert session.get(Document, cards["document"]).title == "Paper"
    assert session.get(Bookmark, cards["link"]).url == "https://example.org/a"
    assert session.get(Attachment, cards["file"]).filename == "plan.txt"
    assert cards["gone"] is None and any("9999" in line for line in written["said"]), written["said"]
    assert all(cards[k] != olds[k] for k in olds)
    session.close()


def test_a_note_binned_long_ago_comes_in_with_a_fresh_bin_period(exported):
    """It used to keep its old date, so the next start purged what the import
    had just made. A note still inside the bin's days keeps its own date."""
    from datetime import timedelta, timezone

    from sqlalchemy import select

    from tessellate.core.database import Entry

    before, data = exported
    session, _, written = _import(data)
    try:
        binned = list(session.scalars(select(Entry).where(Entry.is_deleted.is_(True))))
        assert len(binned) == len([r for r in before["notes"].values() if r["is_deleted"]]) > 0
        floor = SUITE_NOW - timedelta(minutes=5)
        for entry in binned:
            stamp = entry.deleted_at if entry.deleted_at.tzinfo else entry.deleted_at.replace(tzinfo=timezone.utc)
            assert stamp > floor, (entry.id, entry.deleted_at)
        from tessellate.entry import manager_purge

        assert manager_purge.purge_expired_deleted(session, 30) == 0  # the start-up purge keeps them
    finally:
        session.close()


def test_an_import_commits_in_batches_not_per_note(exported, monkeypatch):
    """One commit per note was most of a 5,000-note import's time (45.9 s)."""
    from sqlalchemy.orm import Session

    _, data = exported
    commits = []
    real = Session.commit
    monkeypatch.setattr(Session, "commit", lambda self: (commits.append(1), real(self))[1])
    session, _, written = _import(data)
    session.close()
    assert written["imported"] == 503
    assert len(commits) < 60, f"{len(commits)} commits for 503 notes"


def test_notes_come_back_in_the_spaces_they_were_exported_from(client, tmp_path):
    """L979: the folder export dropped `workspace_id`, so three spaces became
    one and every note landed in the open space. The sidecar names the space
    and the import finds or makes it by name; a note from the default space
    stays in the open one."""
    from tessellate.core.database import Entry, Space
    from tessellate.entry import manager

    session = deps.get_db().session()
    session.add_all([Space(id="garden", name="Garden", icon="ph-plant"), Space(id="trips", name="Trips", icon="ph-airplane")])
    session.commit()
    for text, space in [("plain one", "default"), ("garden one", "garden"), ("garden two", "garden"), ("trip one", "trips")]:
        manager.create_entry(session, text).workspace_id = space
    session.commit()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        export_folder.export(session, deps.get_config().uploads_dir, archive)
    session.close()
    deps.reset_app_state()
    deps.init_app_state(data_dir=tmp_path / "empty")

    session, result, written = _import(buffer.getvalue())
    where = {e.content: e.workspace_id for e in session.query(Entry)}
    names = {s.id: (s.name, s.icon) for s in session.query(Space)}
    session.close()
    assert written["imported"] == 4 and result.skipped == []
    assert names[where["garden one"]] == ("Garden", "ph-plant") == names[where["garden two"]]
    assert names[where["trip one"]] == ("Trips", "ph-airplane")
    assert where["plain one"] == "default"


def test_a_private_space_is_matched_by_privacy_and_skipped_while_locked(client, monkeypatch):
    """Review of PR 255: a note from a private "Work" never lands in an open
    "Work", and an existing private space is not used while the vault is locked."""
    from tessellate.core import vault
    from tessellate.core.database import Space

    session = deps.get_db().session()
    session.add_all([Space(id="t255-open", name="Desk 255"), Space(id="t255-priv", name="Desk 255", is_private=True)])
    session.flush()
    monkeypatch.setattr(vault, "key", lambda: None)
    assert export_folder.space_for(session, {"name": "Desk 255", "is_private": True}, {}) is None
    assert export_folder.space_for(session, {"name": "Desk 255"}, {}) == "t255-open"
    monkeypatch.setattr(vault, "key", lambda: b"k" * 32)
    assert export_folder.space_for(session, {"name": "Desk 255", "is_private": True}, {}) == "t255-priv"
    session.rollback()
    session.close()



def test_a_sealed_note_leaves_its_private_space_nameless(client, monkeypatch, tmp_path):
    """L-world-class-871: a sealed note's sidecar says only that its space is
    private (no name, no icon, so the folder does not list the private spaces);
    a readable one keeps the name."""
    from tessellate.core.database import Entry

    entry = Entry(content="kept", workspace_id="desk-871", is_private=False)
    related = export_folder._Related(spaces={"desk-871": {"name": "Desk 871", "icon": "ph-lock", "is_private": True}})
    monkeypatch.setattr(export_folder, "_readable", lambda e: ("sealed text", True))
    assert export_folder.note_record(entry, related, tmp_path)["space"] == {"is_private": True}
    monkeypatch.setattr(export_folder, "_readable", lambda e: ("kept", False))
    assert export_folder.note_record(entry, related, tmp_path)["space"]["name"] == "Desk 871"


def test_a_nameless_private_space_comes_back_as_the_vaults_private_space(client, monkeypatch):
    """L-world-class-871: unlocked, a sealed note with a nameless private space
    goes to the first private space here, made ("Private") when there is none;
    locked, to the open space."""
    from tessellate.core import vault
    from tessellate.core.database import Space

    session = deps.get_db().session()
    nameless = {"is_private": True}
    monkeypatch.setattr(vault, "key", lambda: None)
    assert export_folder.space_for(session, nameless, {}) is None
    monkeypatch.setattr(vault, "key", lambda: b"k" * 32)
    made = session.get(Space, export_folder.space_for(session, nameless, {}))
    assert made.is_private and made.name == "Private"
    session.add(Space(id="aaa-871", name="Vault 871", is_private=True))
    session.flush()
    assert export_folder.space_for(session, nameless, {}) == "aaa-871"
    session.rollback()
    session.close()
