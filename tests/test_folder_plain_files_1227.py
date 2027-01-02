"""The notebook folder brings back every kind of file the Library keeps.

Found by driving it: a notebook with `plants.csv` in the Library was exported, and importing that
folder said "not a kind of file the Library keeps". The Library's Upload keeps any file (L-general-4610),
the export writes any file, and only the way in still knew pictures, PDFs and video.
"""

from __future__ import annotations

import io
import json
import zipfile

import pytest

from tessellate.core.database import MediaUpload, Recording
from tessellate.entry import manager
from tests.test_folder_files_1222 import AUDIO, PNG, _bring_in, _elsewhere, _export, _folder, session  # noqa: F401


def _keep(session, name: str, data: bytes, at: int) -> str:  # noqa: F811
    stored = f"{at:032x}.{name.rsplit('.', 1)[1]}"
    (_folder("media") / stored).write_bytes(data)
    session.add(MediaUpload(filename=stored, original_name=name, size_bytes=len(data)))
    session.commit()
    return stored


def _zip() -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        archive.writestr("inside.md", "# Not a note of ours")
    return out.getvalue()


@pytest.mark.parametrize(("name", "data"), [
    ("plants.csv", b"plant,month\ntulip,11\n"), ("settings.json", b'{"a": 1}'), ("readme.md", b"# Read me"),
    ("old.zip", _zip()), ("letter.docx", b"PK word"), ("raw.bin", b"\x00\x01")])
def test_a_file_of_any_kind_comes_back(session, tmp_path, name, data):  # noqa: F811
    stored = _keep(session, name, data, 7)
    folder, manifest = _export(session)
    second = _elsewhere(tmp_path)
    written, read = _bring_in(second, folder)
    assert (read.skipped, written["said"], manifest["counts"]["missing"]) == ([], [], 0)
    row = second.query(MediaUpload).one()
    assert (row.filename, row.original_name) == (stored, name)
    assert (_folder("media") / stored).read_bytes() == data


@pytest.mark.parametrize("names", [("a.csv", "a.csv.json"), ("a.csv.json", "a.csv"), ("a.json.json", "a.json", "a.csv"),
                                   ("x.txt", "x.txt.json", "x.txt.json.json")])
def test_a_file_named_like_another_ones_record_is_not_written_over(session, tmp_path, names):  # noqa: F811
    """`a.csv` has its record beside it as `a.csv.json`, which can be a file's own name too."""
    for at, name in enumerate(names, 1):
        _keep(session, name, json.dumps({"mine": name}).encode(), at)
    folder, _ = _export(session)
    members = zipfile.ZipFile(io.BytesIO(folder)).namelist()
    assert len(members) == len(set(members))
    second = _elsewhere(tmp_path)
    _, read = _bring_in(second, folder)
    assert read.skipped == []
    for row in second.query(MediaUpload):
        assert json.loads((_folder("media") / row.filename).read_bytes()) == {"mine": row.original_name}
    assert second.query(MediaUpload).count() == len(names)


def test_a_stray_file_with_no_record_is_named_not_kept(session):  # noqa: F811
    folder, _ = _export(session)
    grown = io.BytesIO(folder)
    with zipfile.ZipFile(grown, "a") as archive:
        archive.writestr("media/Thumbs.db", b"windows")
    _, read = _bring_in(session, grown.getvalue())
    assert read.skipped == ["media/Thumbs.db: not a kind of file the Library keeps"]
    assert session.query(MediaUpload).count() == 0


def test_the_import_says_which_files_a_note_shows_and_which_only_the_library_holds(session, tmp_path):  # noqa: F811
    """It said "2 files on notes" of a picture a note shows and a file no note does."""
    shown = _keep(session, "gate.png", PNG, 1)
    _keep(session, "plants.csv", b"tulip,11\n", 2)
    manager.create_entry(session, f"The gate\n\n![gate](/media/{shown})")
    (_folder("recordings") / "aa11.webm").write_bytes(AUDIO)
    session.add(Recording(title="On no note", filename="aa11.webm", size_bytes=len(AUDIO), state="done"))
    session.commit()
    folder, _ = _export(session)
    written, _ = _bring_in(_elsewhere(tmp_path), folder)
    assert (written["attachments"], written["library"]) == (1, 2)
