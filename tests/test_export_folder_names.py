"""The exported folder calls its files by their own names, each once (L-general-10202). Before, the Library's pictures
were `media/<32 hex>.png` and a picture three notes hold was written in each note's folder and again in `media/`."""

from __future__ import annotations

import io
import json
import uuid
import zipfile
from datetime import timedelta

from tessellate.core import deps
from tessellate.core.database import Attachment, Entry, MediaUpload, WhiteboardObject
from tessellate.entry import app_import, export_folder, manager
from tessellate.entry.dir_import import parse_frontmatter

PLAN = b"\x89PNG\r\n\x1a\n" + b"plan" * 40
OTHER = b"\x89PNG\r\n\x1a\n" + b"other" * 40


def _folder(client) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(client.get("/export/folder").content)) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def _upload(client, name: str, data: bytes) -> str:
    return client.post("/media/upload", files={"file": (name, data, "image/png")}).json()["url"]


def _notebook(client, session) -> list[str]:
    """Three notes with one picture attached, a fourth with another of that name, and the first picture on a board
    and in a note's words."""
    for title, data in (("One", PLAN), ("Two", PLAN), ("Three", PLAN), ("Four", OTHER)):
        note = manager.create_entry(session, f"# {title}\n\n![[plan.png]]", category_name="Kitchen")
        session.commit()
        client.post(f"/entries/{note.id}/files", files={"file": ("plan.png", data, "image/png")}).raise_for_status()
    url = _upload(client, "plan.png", PLAN)
    sink = _upload(client, "the sink.png", OTHER)
    manager.create_entry(session, f"# Words\n\n![a]({url}) ![b]({sink})", category_name="Kitchen")
    board = Entry(content="# Board", is_board=True)
    session.add(board)
    session.flush()
    session.add(WhiteboardObject(board_id=board.id, kind="image", x=0, y=0, width=90, height=90, data=json.dumps({"url": url})))
    session.commit()
    return [url, sink]


def _files(folder: dict[str, bytes]) -> list[str]:
    return sorted(name for name in folder if name.startswith(("media/", "attachments/")) or (name.startswith("notes/") and name.endswith(".png"))
                  if not name.endswith(".json"))


def test_each_file_is_written_once_under_its_own_name(client, session):
    _notebook(client, session)
    folder = _folder(client)
    files = _files(folder)
    assert sorted(folder[name] for name in files) == sorted([PLAN, OTHER, OTHER]), files
    assert {name.split("/")[1] for name in files} == {"plan.png", "plan (2).png", "the sink.png"}, files
    words = folder["notes/Kitchen/Words.md"].decode()
    assert "](../../media/plan.png)" in words and "](../../media/the%20sink.png)" in words
    assert "![[plan.png]]" in folder["notes/Kitchen/Three.md"].decode()
    four = folder["notes/Kitchen/Four.md"].decode()
    link = four.split("![[")[1].split("]]")[0]
    other = next(name for name in files if name.endswith(f"/{link}"))
    assert folder[other] == OTHER, "its own plan, not the first"
    drawn = json.loads(folder["boards/Board.canvas"])
    assert [node["file"] for node in drawn["nodes"]] == ["media/plan.png"]


def test_two_library_pictures_the_same_are_one_file_and_both_come_back(client, session):
    urls = [_upload(client, "twin.png", PLAN), _upload(client, "twin.png", PLAN)]
    manager.create_entry(session, f"# Twins\n\n![a]({urls[0]}) ![b]({urls[1]})")
    session.commit()
    folder = _folder(client)
    assert _files(folder) == ["media/twin.png"]
    _emptied(session)
    client.post("/import/app?source=memorymap", files=_sent(folder)).raise_for_status()
    assert sorted(row.filename for row in session.query(MediaUpload)) == sorted(url.rsplit("/", 1)[-1] for url in urls)


def _sent(folder: dict[str, bytes]) -> list:
    return [("files", (f"Export/{name}", data, "application/octet-stream")) for name, data in folder.items()]


def _emptied(session) -> None:
    """As in another notebook: no note, no picture, no file of them on disk."""
    for model in (WhiteboardObject, Attachment, MediaUpload):
        session.query(model).delete()
    for entry in session.query(Entry):
        entry.created_at -= timedelta(days=9)
        entry.content += " was here"
    session.commit()
    for name in ("media", "uploads"):
        for path in (deps.get_config().data_dir / name).glob("*"):
            path.unlink()


def _held(session) -> dict[str, list[bytes]]:
    session.expire_all()
    out: dict = {}
    for row in session.query(Attachment):
        title = session.get(Entry, row.entry_id).content.split("\n")[0].removeprefix("# ")
        out.setdefault(title, []).append((deps.get_config().uploads_dir / row.stored_name).read_bytes())
    return out


def test_the_folder_comes_back_with_every_file(client, session):
    urls = _notebook(client, session)
    folder = _folder(client)
    _emptied(session)
    client.post("/import/app?source=memorymap", files=_sent(folder)).raise_for_status()
    assert _held(session) == {"One": [PLAN], "Two": [PLAN], "Three": [PLAN], "Four": [OTHER]}
    pictures = {row.filename: row.original_name for row in session.query(MediaUpload)}
    assert pictures == {urls[0].rsplit("/", 1)[-1]: "plan.png", urls[1].rsplit("/", 1)[-1]: "the sink.png"}
    words = next(e.content for e in session.query(Entry) if e.content.startswith("# Words") and "was here" not in e.content)
    assert f"![a]({urls[0]}) ![b]({urls[1]})" in words
    assert {row.filename for row in session.query(Attachment)} == {"plan.png"}, "the name the note knows it by"
    shown = [json.loads(o.data)["url"] for o in session.query(WhiteboardObject)]
    assert shown == [urls[0]]


def test_the_folder_as_a_vault_brings_every_file(client, session):
    _notebook(client, session)
    folder = _folder(client)
    _emptied(session)
    body = client.post("/import/app?source=obsidian", files=_sent(folder)).json()
    held = _held(session)
    assert [held[title] for title in ("One", "Two", "Three", "Four")] == [[PLAN], [PLAN], [PLAN], [OTHER]]
    #: From Obsidian reads this notebook's own folder as itself (L-general-10203): the pictures a note's words
    #: show come back as the Library's uploads, under their own names, as in the app's own way back.
    assert body["source"] == "memorymap" and len(body["boards"]) == 1
    assert {row.original_name for row in session.query(MediaUpload)} == {"plan.png", "the sink.png"}


def test_a_folder_written_before_still_brings_its_files(client, session):
    """`media/<stored>` and a note's files beside it, as exports were until 2026-12-27."""
    stored = f"{uuid.uuid4().hex}.png"
    note = {"id": 3, "content": f"# Old\n\n![a](/media/{stored})", "category": "Reading", "sealed": False,
            "attachments": [{"id": 1, "filename": "plan.png", "file": "plan.png"}]}
    files = [("files", (name, data, "application/octet-stream")) for name, data in (
        ("index.json", json.dumps({"format": export_folder.FORMAT}).encode()),
        ("notes/Reading/Old.json", json.dumps(note).encode()),
        ("notes/Reading/Old.md", f"# Old\n\n![a](../../media/{stored})\n".encode()),
        ("notes/Reading/Old/plan.png", PLAN),
        (f"media/{stored}", OTHER),
        (f"media/{stored}.json", json.dumps({"filename": stored, "original_name": "sink.png"}).encode()),
    )]
    client.post("/import/app?source=memorymap", files=files).raise_for_status()
    assert _held(session) == {"Old": [PLAN]}
    assert [(row.filename, row.original_name) for row in session.query(MediaUpload)] == [(stored, "sink.png")]


def test_a_page_with_no_sidecar_keeps_its_pictures_and_files(client, session):
    urls = _notebook(client, session)
    folder = {name: data for name, data in _folder(client).items() if not (name.startswith("notes/") and name.endswith(".json"))}
    _emptied(session)
    session.query(Entry).delete()
    session.commit()
    client.post("/import/app?source=memorymap", files=_sent(folder)).raise_for_status()
    assert _held(session) == {"One": [PLAN], "Two": [PLAN], "Three": [PLAN], "Four": [OTHER]}
    assert any(f"![a]({urls[0]})" in e.content for e in session.query(Entry))


def test_a_copy_edited_elsewhere_still_shows_the_picture(client, session):
    _notebook(client, session)
    folder = _folder(client)
    folder["notes/Kitchen/Words.md"] += b"\nMore.\n"
    folder["notes/Kitchen/Words.md"] = folder["notes/Kitchen/Words.md"].replace(b"# Words", b"# Words\n\nOak.")
    read = app_import.read("memorymap", [(f"Export/{name}", data) for name, data in folder.items()], parse_frontmatter)
    words = next(note.body for note in read.notes if note.body.startswith("# Words"))
    assert "Oak." in words and "](/media/" in words and "../" not in words, words


def test_a_record_cannot_choose_where_a_file_lands(client, session):
    named = "f" * 32 + ".png"
    files = [("files", (name, data, "application/octet-stream")) for name, data in (
        ("index.json", json.dumps({"format": export_folder.FORMAT}).encode()),
        ("media/a.png", PLAN), ("media/a.png.json", json.dumps({"filename": "../../evil.png", "also": [{"filename": "../x.png"}]}).encode()),
        ("media/b.png", OTHER), ("media/b.png.json", json.dumps({"filename": "page.html", "also": [{"filename": named}, 7]}).encode()),
    )]
    client.post("/import/app?source=memorymap", files=files).raise_for_status()
    assert sorted(row.filename for row in session.query(MediaUpload)) == sorted(["a.png", "b.png", named])
    assert not (deps.get_config().data_dir / "evil.png").exists() and not (deps.get_config().data_dir / "x.png").exists()
