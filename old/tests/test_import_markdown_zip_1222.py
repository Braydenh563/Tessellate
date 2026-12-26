"""The app reads its own Markdown export back as the .zip it wrote (audit a1, 2026-12-22): before, the picker left it
out and the server answered "not a text file". The zip goes through the same importer as the files in it, so what
that keeps, and what it passes over the second time, holds here too. No real clock: `tests/_clock.py` is not needed,
the dates are the export's.
"""

from __future__ import annotations

import io
import json
import struct
import zipfile

import pytest

from tessellate.api import routes_settings_transfer as transfer
from tessellate.entry import dir_import
from tessellate.entry import importer


def _zip(files: dict[str, str | bytes]) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, body in files.items():
            archive.writestr(name, body)
    return out.getvalue()


def _import(client, data: bytes, name: str = "tessellate-markdown.zip"):
    return client.post("/import/markdown", files=[("files", (name, data, "application/zip"))])


def _notes(client) -> list[dict]:
    return sorted(client.get("/entries").json(), key=lambda e: e["content"])


def _empty(client) -> None:
    for note in client.get("/entries").json():
        client.delete(f"/entries/{note['id']}")
    client.post("/recycle-bin/empty")
    assert client.get("/entries").json() == []


def _write(client, content: str, **more) -> int:
    return client.post("/entries", json={"content": content, **more}).json()["id"]


def test_the_apps_own_export_comes_back_whole_and_once(client):
    _write(client, "Lime plaster needs three coats", category="Home", tags=["diy"])
    _write(client, "Boiler service, see [[Lime plaster needs three coats]]", category="Home")
    binned = _write(client, "An old thought")
    client.delete(f"/entries/{binned}")
    before = _notes(client)
    data = client.get("/export/markdown").content
    # Into a notebook that has them all: nothing doubles, the binned one neither.
    again = _import(client, data).json()
    assert again["imported"] == 0 and again["already"] == 3 and again["skipped"] == []
    _empty(client)
    got = _import(client, data)
    assert got.status_code == 201 and got.json()["skipped"] == []
    assert got.json()["imported"] == 3 and got.json()["binned"] == 1
    after = _notes(client)
    keep = ("content", "category", "tags", "created_at", "user_filed")
    assert [{k: n[k] for k in keep[:4]} for n in after] == [{k: n[k] for k in keep[:4]} for n in before]
    boiler, plaster = [n["id"] for n in after]
    from tessellate.core import deps
    from tessellate.core.database import EntryLink

    with deps.get_db().session() as session:
        assert session.query(EntryLink).filter_by(source_entry_id=boiler, target_entry_id=plaster).count() == 1
    # Run once more: every one is already in.
    third = _import(client, data).json()
    assert third["imported"] == 0 and third["already"] == 3 and len(_notes(client)) == 2


def test_an_import_cut_off_part_way_finishes_the_second_time(client, monkeypatch):
    data = _zip({f"Home/{i}-note.md": f"Note number {i}" for i in range(4)})
    made = transfer.manager.create_entry
    calls = []

    def stops(*args, **kwargs):  # noqa: ANN002, ANN003, ANN202
        calls.append(1)
        if len(calls) == 3:
            raise RuntimeError("the laptop lid closed")
        return made(*args, **kwargs)

    monkeypatch.setattr(transfer.manager, "create_entry", stops)
    with pytest.raises(RuntimeError):
        _import(client, data)
    assert len(_notes(client)) == 2
    done = _import(client, data).json()
    assert done["imported"] == 2 and done["already"] == 2 and len(_notes(client)) == 4


def test_a_binned_note_in_the_export_folder_goes_to_the_bin_not_the_list(client):
    files = [("files", ("export/_recycle-bin/9-old.md", b"An old thought", "text/markdown")),
             ("files", ("export/Home/3-new.md", b"A live one", "text/markdown"))]
    got = client.post("/import/markdown", files=files).json()
    assert got["imported"] == 2 and got["binned"] == 1
    assert [n["content"] for n in _notes(client)] == ["A live one"]


def test_the_unpacked_export_read_from_its_folder_adds_nothing(client, tmp_path, monkeypatch):
    """The sibling: "Import a folder" by its path never asked whether a file was the app's own export."""
    _write(client, "Lime plaster needs three coats", category="Home")
    binned = _write(client, "An old thought")
    client.delete(f"/entries/{binned}")
    zipfile.ZipFile(io.BytesIO(client.get("/export/markdown").content)).extractall(tmp_path)
    monkeypatch.setattr(dir_import, "validated_import_directory", lambda _: tmp_path)
    run = dir_import.jobruns.Run("import", None)
    dir_import._import_directory_files(str(tmp_path), run)
    assert [n["content"] for n in _notes(client)] == ["Lime plaster needs three coats"]
    assert "2 already in" in run.result


def test_a_zip_beside_loose_files_and_what_is_in_it_that_is_no_note(client):
    data = _zip({"vault/a.md": "First note", "vault/b.txt": "Second note", "vault/pic.png": b"\x89PNG", "vault/c.md": "  ",
                 "__MACOSX/vault/._a.md": "junk", "vault/d.md": b"\xff\xfe\x00\x00\x01"})
    files = [("files", ("mine.zip", data, "application/zip")), ("files", ("loose.md", b"Third note", "text/markdown"))]
    got = client.post("/import/markdown", files=files).json()
    assert got["imported"] == 3 and [n["content"] for n in _notes(client)] == ["First note", "Second note", "Third note"]
    said = " ".join(got["skipped"])
    assert "mine.zip: 1 file in it that is not a note" in said and "vault/c.md: empty" in said and "vault/d.md" in said
    assert "._a.md" not in said


def test_a_path_that_climbs_out_is_only_a_name(client):
    got = _import(client, _zip({"../../etc/evil.md": "Climbing note"})).json()
    assert got["imported"] == 1
    from tessellate.core import deps
    from tessellate.core.database import Entry

    with deps.get_db().session() as session:
        assert session.query(Entry).one().source_path == "etc/evil.md"


@pytest.mark.parametrize(("data", "says"), [
    (b"PK not really", "not a zip that can be opened"),
    (_zip({"pic.png": b"\x89PNG"}), "1 file in it that is not a note"),
])
def test_a_zip_that_cannot_be_read_says_so(client, data, says):
    got = _import(client, data).json()
    assert got["imported"] == 0 and any(says in line for line in got["skipped"])


def test_a_file_past_the_size_for_a_note_is_left_out_without_being_unpacked(client):
    got = _import(client, _zip({"big.md": "a" * (dir_import.MAX_IMPORT_BYTES + 1), "small.md": "Small note"})).json()
    assert got["imported"] == 1 and any("big.md: larger than 1 MB" in line for line in got["skipped"])


def test_a_zip_that_lies_about_a_size_is_cut_at_the_limit():
    data = bytearray(_zip({"liar.md": "a" * 3_000_000}))
    # The central directory says 10 bytes; the stream holds three million.
    at = data.rfind(b"PK\x01\x02")
    data[at + 24:at + 28] = struct.pack("<I", 10)
    found = list(importer.markdown_files([_Upload("x.zip", bytes(data))], 1024))
    assert all(len(text) <= 1024 for _, text, _, _ in found)


def test_too_many_notes_are_refused_before_one_is_made(client, monkeypatch):
    monkeypatch.setattr(importer, "MAX_ZIP_NOTES", 3)
    got = _import(client, _zip({f"{i}.md": f"Note {i}" for i in range(4)}))
    assert got.status_code == 422 and "4" in got.json()["detail"] and _notes(client) == []


def test_a_locked_zip_says_which_files_need_the_password():
    data = bytearray(_zip({"sealed.md": "words"}))
    for sign, offset in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):
        data[data.find(sign) + offset] |= 1
    [(name, text, why, _)] = importer.markdown_files([_Upload("x.zip", bytes(data))], 1024)
    assert name == "sealed.md" and text == "" and "password" in why


def test_the_preview_lists_the_notes_in_the_zip_and_an_unticked_one_stays_out(client):
    _import(client, _zip({"v/here.md": "Already here"}))
    data = _zip({"v/here.md": "Already here", "v/a.md": "# Lime plaster\n\nThree  coats", "v/b.md": "Not wanted", "v/7-plaster-mix.md": "Plaster mix\nOne to three", "v/c.md": " ",
                 "p.png": b"x"})
    seen = client.post("/import/markdown/preview", files=[("files", ("mine.zip", data, "application/zip"))]).json()
    assert [(r["title"], r["snippet"], r["already"]) for r in seen["notes"]] == [
        ("here", "Already here", True), ("Lime plaster", "Three coats", False), ("b", "Not wanted", False),
        ("Plaster mix", "One to three", False)]
    assert seen["more"] == 0 and seen["skipped"] == ["v/c.md: empty", "mine.zip: 1 file in it that is not a note"]
    assert len(_notes(client)) == 1
    unticked = json.dumps([r["key"] for r in seen["notes"] if r["title"] == "b"])
    got = client.post("/import/markdown", files=[("files", ("mine.zip", data, "application/zip"))], data={"exclude": unticked})
    assert got.json()["imported"] == 2 and got.json()["already"] == 1
    assert [n["content"] for n in _notes(client)] == ["# Lime plaster\n\nThree  coats", "Already here", "Plaster mix\nOne to three"]


class _Upload:
    def __init__(self, filename: str, data: bytes) -> None:
        self.filename, self.file = filename, io.BytesIO(data)


def test_the_preview_shows_the_words_not_the_block_above_them(client):
    text = b"---\ntitle: Sauces\naisle: 4\n---\n\nPesto needs pine nuts.\n"
    [row] = client.post("/import/markdown/preview", files=[("files", ("s.md", text))]).json()["notes"]
    assert (row["title"], row["snippet"]) == ("Sauces", "Pesto needs pine nuts.")
