"""L-general-716: an Evernote, Notion or Obsidian import keeps the files a note
carries (an Evernote resource, a Markdown image or embed) as the note's attachments."""

from __future__ import annotations

import base64
import hashlib

from tessellate.core.database import Attachment, Entry
from tessellate.entry import app_import

PNG = b"\x89PNG\r\n\x1a\n" + b"x" * 40


def _enex(data: bytes, name: str = "scan.png") -> bytes:
    md5 = hashlib.md5(data).hexdigest()
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<en-export><note><title>Receipt</title>
<content><![CDATA[<en-note><div>paid</div><en-media hash="{md5}" type="image/png"/></en-note>]]></content>
<created>20240102T030405Z</created>
<resource><data encoding="base64">{base64.b64encode(data).decode()}</data><mime>image/png</mime>
<resource-attributes><file-name>{name}</file-name></resource-attributes></resource></note></en-export>""".encode()


def test_evernote_resource_is_attached():
    got = app_import.read("evernote", [("Home.enex", _enex(PNG))])
    note = got.notes[0]
    assert [a["filename"] for a in note.record["attachments"]] == ["scan.png"]
    assert list(note.files.values()) == [PNG]


def test_evernote_without_resources_has_none():
    xml = b"<en-export><note><title>t</title><content>hi</content></note></en-export>"
    assert app_import.read("evernote", [("a.enex", xml)]).notes[0].files == {}


def test_obsidian_embed_and_markdown_image_are_attached():
    files = [
        ("v/a.md", b"see ![[pic.png]] and ![x](img/b.jpg) and [[other]]"),
        ("v/pic.png", PNG),
        ("v/img/b.jpg", b"jpg"),
        ("v/unused.png", b"nope"),
    ]
    note = app_import.read("obsidian", files, lambda t: ({}, t)).notes[0]
    assert sorted(a["filename"] for a in note.record["attachments"]) == ["b.jpg", "pic.png"]


def test_notion_relative_image_is_attached():
    files = [
        ("Page 1a2b3c4d5e6f1a2b3c4d5e6f1a2b3c4d.md", b"# Page\n![](Page/shot%20one.png)"),
        ("Page/shot one.png", PNG),
    ]
    note = app_import.read("notion", files).notes[0]
    assert [a["filename"] for a in note.record["attachments"]] == ["shot one.png"]


def test_write_stores_the_files(client, session, tmp_path):
    note = app_import.read("evernote", [("Home.enex", _enex(PNG))]).notes[0]
    out = app_import.write(session, "evernote", [note], uploads_dir=tmp_path)
    session.commit()
    row = session.query(Attachment).one()
    assert row.entry_id == out["entries"][0].id and row.filename == "scan.png"
    assert (tmp_path / row.stored_name).exists()
    assert out["attachments"] == 1
    assert session.query(Entry).count() == 1
