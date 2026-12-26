"""A vault or a folder of notes picked in the browser brings its pictures and files (L-general-4628).

The page kept only the `.md` files of the folder and dropped the rest without
a word, and a second import skipped every note already here, so its files
could never come. Sent whole, they are held to neither the 5 MB of a note's
own text nor the 200 MB of an export read into memory.
"""

from __future__ import annotations

import json

from tessellate.core.database import Attachment, Entry
from tessellate.entry import app_import

VAULT = {
    "Vault/Cells.md": b"# Cells\n\n![[cell.png]] and [the paper](files/paper.pdf)",
    "Vault/Plain.md": b"# Plain\n\nNo picture here.",
    "Vault/cell.png": b"\x89PNG cell",
    "Vault/files/paper.pdf": b"%PDF-1.4 paper",
}


def _send(client, files: dict, source: str = "obsidian", exclude: list[str] | None = None, dry: bool = False) -> dict:
    """As the page sends a picked folder: opened, sent in parts, then read from the batch."""
    batch = client.post("/import/app/batches").json()["batch"]
    rows = [("files", (name, data, "application/octet-stream")) for name, data in files.items()]
    for at in range(0, len(rows), 2):
        part = client.post(f"/import/app/batches/{batch}?source={source}", files=rows[at : at + 2])
        assert part.status_code == 200, part.text
    got = client.post(f"/import/app?source={source}&batch={batch}" + ("&dry_run=1" if dry else ""),
                      data={"exclude": json.dumps(exclude or [])})
    assert got.status_code in (200, 201), got.text
    return got.json()


def _held(session) -> dict[str, bytes]:
    from tessellate.core import deps

    session.expire_all()
    where = deps.get_config().uploads_dir
    return {row.filename: (where / row.stored_name).read_bytes() for row in session.query(Attachment)}


def test_a_picked_vault_brings_its_picture_and_its_file(client, session):
    body = _send(client, VAULT)
    assert (body["imported"], body["attachments"]) == (2, 2)
    assert _held(session) == {"cell.png": b"\x89PNG cell", "paper.pdf": b"%PDF-1.4 paper"}


def test_importing_again_puts_the_missing_files_on_the_notes_already_here(client, session):
    words = {name: data for name, data in VAULT.items() if name.endswith(".md")}
    assert _send(client, words)["attachments"] == 0
    rows = {row["title"]: row for row in _send(client, VAULT, dry=True)["notes"]}
    assert (rows["Cells"]["already"], rows["Cells"]["missing"]) == (True, 2)
    assert (rows["Plain"]["already"], rows["Plain"]["missing"]) == (True, 0)
    body = _send(client, VAULT)
    assert (body["imported"], body["already"], body["attachments"], len(body["mended"])) == (0, 2, 2, 1)
    assert sorted(_held(session)) == ["cell.png", "paper.pdf"]
    #: Nothing to put back now, and Undo is offered for notes this run made alone.
    again = _send(client, VAULT)
    assert (again["attachments"], again["mended"], again["ids"]) == (0, [], [])
    assert session.query(Entry).count() == 2


def test_a_note_left_unticked_gets_no_file(client, session):
    _send(client, {name: data for name, data in VAULT.items() if name.endswith(".md")})
    assert _send(client, VAULT, exclude=["Vault/Cells.md"])["attachments"] == 0


def test_a_picture_larger_than_a_notes_text_may_be_comes_in(client, session, monkeypatch):
    """A phone's photograph is past the 5 MB a note's own file is held to."""
    monkeypatch.setattr(app_import, "MAX_FILE_BYTES", 100)
    monkeypatch.setattr(app_import, "MAX_ARCHIVE_BYTES", 1000)
    body = _send(client, {**VAULT, "Vault/cell.png": b"p" * 5000})
    assert body["attachments"] == 2 and body["skipped"] == []
    assert _held(session)["cell.png"] == b"p" * 5000


def test_two_pictures_of_one_name_are_both_kept(client, session):
    body = _send(client, {"V/n.md": b"![](a/image.png) ![](b/image.png)", "V/a/image.png": b"one", "V/b/image.png": b"two"})
    assert body["attachments"] == 2
    assert _held(session) == {"image.png": b"one", "image (2).png": b"two"}


def test_an_apple_notes_folder_brings_its_pictures(client, session):
    body = _send(client, {"Notes/Trip.html": b'<p>The pier</p><img src="Trip/pier.jpg">', "Notes/Trip/pier.jpg": b"jpg"}, "apple")
    assert body["attachments"] == 1
    assert _held(session) == {"pier.jpg": b"jpg"}


def test_a_locked_private_note_is_named_not_given_a_readable_file(client, session, monkeypatch):
    from tessellate.core import vault

    _send(client, {"V/n.md": b"the plan ![[a.png]]"})
    note = session.query(Entry).one()
    note.is_private = True
    session.commit()
    monkeypatch.setattr(vault, "key", lambda: None)
    body = _send(client, {"V/n.md": b"the plan ![[a.png]]", "V/a.png": b"png"})
    assert body["attachments"] == 0
    report = client.get(f"/import/reports/{body['report']}").json()
    assert "Unlock private notes" in json.dumps(report["notes"])
