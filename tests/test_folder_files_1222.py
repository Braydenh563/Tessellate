"""The notebook folder carries what the Library keeps (L-general-4627, L-general-4633).

The export never read the media table, the recordings or the bookmarks, so a document came
back with dead pictures; and a zip kept with a note was opened on the way in, so the note
lost it. Source text: none, every case here writes a folder and reads it back.
"""

from __future__ import annotations

import io
import json
import zipfile

import pytest

from tessellate.entry.dir_import import parse_frontmatter
from tessellate.core import deps
from tessellate.core.database import (
    Attachment, Base, Bookmark, Document, DocumentBookmark, Entry, EntryBookmark, EntryRevision, MediaUpload, Recording)
from tessellate.entry import app_import, export_folder, folder_files, manager

PNG = b"\x89PNG\r\n\x1a\n" + b"fern" * 40
AUDIO = b"\x1aE\xdf\xa3" + b"sound" * 90
CAT = "9a87aa00bb11cc22dd33ee44ff556677.png"


@pytest.fixture()
def session(client):
    found = deps.get_db().session()
    yield found
    found.close()


def _folder(name: str):
    where = deps.get_config().data_dir / name
    where.mkdir(parents=True, exist_ok=True)
    return where


def _fill(session):
    """A note, a document and a picture both show, a recording of the note, and a link both keep."""
    (_folder("media") / CAT).write_bytes(PNG)
    session.add(MediaUpload(filename=CAT, original_name="the cat.png", caption="A cat on a wall", tags='["pets"]',
                            size_bytes=len(PNG), rating=4))
    note = manager.create_entry(session, f"The cat came\n\n![the cat](/media/{CAT})")
    document = Document(title="Cats", content=f"# Cats\n\n![the cat](/media/{CAT})\n", file_type="md")
    session.add(document)
    session.flush()
    (_folder("recordings") / "aa11.webm").write_bytes(AUDIO)
    session.add(Recording(title="Purring", filename="aa11.webm", size_bytes=len(AUDIO), state="done", entry_id=note.id,
                          segments='[{"start": 0, "end": 9, "text": "purr", "speaker": ""}]'))
    link = Bookmark(url="https://example.org/cats", title="All about cats", note="read this", tags="pets", page_text="long page")
    session.add(link)
    session.flush()
    session.add_all([EntryBookmark(entry_id=note.id, bookmark_id=link.id),
                     DocumentBookmark(document_id=document.id, bookmark_id=link.id)])
    session.commit()
    return note, document


def _export(session, **options) -> tuple[bytes, dict]:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        result = export_folder.export(session, deps.get_config().uploads_dir, archive, **options)
    return buffer.getvalue(), result.manifest


def _bring_in(session, data: bytes) -> tuple[dict, app_import.ReadResult]:
    read = app_import.read("memorymap", [("tessellate-notebook.zip", io.BytesIO(data))], parse_frontmatter=parse_frontmatter)
    return export_folder.write(session, read, deps.get_config().uploads_dir), read


def _elsewhere(tmp_path):
    """A second, empty notebook."""
    deps.reset_app_state()
    deps.init_app_state(data_dir=tmp_path / "second")
    return deps.get_db().session()


def test_the_folder_holds_the_picture_the_recording_and_the_link(session):
    note, _ = _fill(session)
    data, manifest = _export(session)
    archive = zipfile.ZipFile(io.BytesIO(data))
    assert archive.read("media/the cat.png") == PNG
    assert archive.read("recordings/aa11.webm") == AUDIO
    record = json.loads(archive.read("media/the cat.png.json"))
    assert (record["original_name"], record["filename"]) == ("the cat.png", CAT)
    counts = manifest["counts"]
    assert (counts["pictures"], counts["recordings"], counts["bookmarks"], counts["missing"]) == (1, 1, 1, 0)


def test_the_words_point_at_the_picture_in_the_folder(session):
    _fill(session)
    data, manifest = _export(session)
    archive = zipfile.ZipFile(io.BytesIO(data))
    assert "](../../media/the%20cat.png)" in archive.read(manifest["notes"][0]["md"]).decode()
    assert "](../media/the%20cat.png)" in archive.read(manifest["documents"][0]["md"]).decode()


def test_everything_comes_back_in_a_second_notebook(session, tmp_path):
    _fill(session)
    data, _ = _export(session)
    second = _elsewhere(tmp_path)
    written, read = _bring_in(second, data)
    assert read.skipped == [] and written["said"] == []
    picture = second.query(MediaUpload).one()
    assert (picture.filename, picture.original_name, picture.caption, picture.tags, picture.rating) == (
        CAT, "the cat.png", "A cat on a wall", '["pets"]', 4)
    assert (_folder("media") / CAT).read_bytes() == PNG
    note, document = second.query(Entry).one(), second.query(Document).one()
    assert f"/media/{CAT}" in note.content and f"/media/{CAT}" in document.content
    take = second.query(Recording).one()
    assert (take.title, take.entry_id, take.state) == ("Purring", note.id, "done")
    assert (_folder("recordings") / take.filename).read_bytes() == AUDIO
    link = second.query(Bookmark).one()
    assert (link.url, link.note, link.tags, link.page_text) == ("https://example.org/cats", "read this", "pets", "long page")
    assert second.query(EntryBookmark).one().entry_id == note.id
    assert second.query(DocumentBookmark).one().document_id == document.id
    assert written["attachments"] == 2
    second.close()


def test_a_second_import_makes_nothing_twice_and_puts_a_lost_file_back(session):
    _fill(session)
    data, _ = _export(session)
    (_folder("media") / CAT).unlink()
    written, _ = _bring_in(session, data)
    assert (_folder("media") / CAT).read_bytes() == PNG, "the row was here and its file was not"
    assert written["imported"] == 0
    for model in (MediaUpload, Recording, Bookmark, EntryBookmark, DocumentBookmark):
        assert session.query(model).count() == 1, model.__name__


def test_a_note_written_by_hand_in_the_folder_shows_its_picture(session, tmp_path):
    """No sidecar: the relative address of the folder becomes the app's own."""
    _fill(session)
    data, _ = _export(session)
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as old, zipfile.ZipFile(out, "w") as new:
        for name in old.namelist():
            if not (name.startswith(("notes/", "documents/")) and name.endswith(".json")):
                new.writestr(name, old.read(name))
    second = _elsewhere(tmp_path)
    _bring_in(second, out.getvalue())
    assert f"](/media/{CAT})" in second.query(Entry).one().content
    assert f"](/media/{CAT})" in second.query(Document).one().content
    second.close()


def test_a_picture_whose_file_is_gone_is_counted_as_missing(session):
    _fill(session)
    (_folder("media") / CAT).unlink()
    _, manifest = _export(session)
    assert manifest["missing"] == ["media/the cat.png"]


@pytest.mark.parametrize("name", ["../../evil.png", "page.html", ".hidden.png"])
def test_a_file_that_is_no_picture_of_ours_stays_out(session, tmp_path, name):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        archive.writestr("index.json", json.dumps({"format": export_folder.FORMAT}))
        archive.writestr("media/x.png.json", json.dumps({"filename": name, "original_name": "x"}))
        archive.writestr("media/x.png", PNG)
        archive.writestr(f"media/{name}", PNG)
    _, read = _bring_in(session, out.getvalue())
    held = [row.filename for row in session.query(MediaUpload)]
    assert held in ([], ["x.png"]), held
    assert not (deps.get_config().data_dir / "evil.png").exists()
    assert read.skipped


def test_a_zip_kept_with_a_note_comes_back_as_the_zip(session, tmp_path):
    inner = io.BytesIO()
    with zipfile.ZipFile(inner, "w") as archive:
        archive.writestr("a.md", "a page in a zip")
    note = manager.create_entry(session, "the plan")
    uploads = deps.get_config().uploads_dir
    (uploads / "s1.zip").write_bytes(inner.getvalue())
    session.add(Attachment(entry_id=note.id, filename="plan.zip", stored_name="s1.zip", size=len(inner.getvalue())))
    session.commit()
    data, _ = _export(session)
    second = _elsewhere(tmp_path)
    _, read = _bring_in(second, data)
    assert read.skipped == []
    kept = second.query(Attachment).one()
    assert (deps.get_config().uploads_dir / kept.stored_name).read_bytes() == inner.getvalue()
    second.close()


def test_a_notebook_larger_than_an_ordinary_import_comes_back(session, tmp_path, monkeypatch):
    """The words are held to the import's cap, the pictures are not: they are read one at a time."""
    _fill(session)
    data, _ = _export(session)
    monkeypatch.setattr(app_import, "MAX_ARCHIVE_BYTES", 20_000)
    big = b"\x89PNG\r\n\x1a\n" + b"x" * 40_000
    out = io.BytesIO(data)
    with zipfile.ZipFile(out, "a") as archive:
        archive.writestr("media/big.png", big)
    second = _elsewhere(tmp_path)
    _bring_in(second, out.getvalue())
    assert (_folder("media") / "big.png").read_bytes() == big
    second.close()


def test_what_the_folder_does_not_hold_is_counted(session):
    _fill(session)
    note = session.query(Entry).one()
    session.add(EntryRevision(entry_id=note.id, content="The cat went"))
    session.commit()
    _, manifest = _export(session)
    assert manifest["left_out"].get("earlier versions of notes") == 1


def test_every_table_is_carried_counted_or_named_as_worked_out():
    tables = set(Base.metadata.tables)
    named = folder_files.CARRIED | {row.table for row in folder_files.LEFT_OUT} | set(folder_files.WORKED_OUT)
    assert tables == named, (sorted(tables - named), sorted(named - tables))
