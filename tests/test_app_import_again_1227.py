"""An app's folder brought in again after its Undo (w-importundo, 2026-12-27). Found driving it: the second import made
new copies beside the binned ones, so Restore all, or the first report's Bring back, left every note there twice."""

from __future__ import annotations

import json

import pytest

from tessellate.core.database import Attachment, Category, Entry, EntryLink, MediaUpload, Reminder, WhiteboardObject
from tests.test_app_import_attachments import PNG
from tests.test_import_undo_1227 import VAULT, _here, _live, _notebook, _redo, _send, _undo

NOTES = {"v/Garden/Roses.md": b"# Roses\n\nPrune in March, see [[Tulips]]\n\n![[bed.png]]", "v/Garden/bed.png": PNG,
         "v/Garden/Tulips.md": b"# Tulips\n\nPlant in autumn\n\n- [ ] Order bulbs @2031-03-04"}


def _state(session) -> tuple:
    session.expire_all()
    live = _live(session)
    return (live, {session.get(Category, session.get(Entry, one).category_id).name for one in live},
            session.query(Attachment).count(), session.query(EntryLink).count(), [r.text for r in session.query(Reminder)])


def test_the_notes_come_back_out_of_the_bin_and_are_there_once(client, session):
    first = _send(client, NOTES)
    whole = _state(session)
    assert whole[1:] == ({"Garden"}, 1, 1, ["Order bulbs"])
    _undo(client, first["report"])
    second = _send(client, NOTES)
    assert (second["imported"], second["already"]) == (2, 0)
    assert _state(session) == whole, "the notes themselves, with their file, link, category and reminder"
    assert session.query(Entry).count() == 2
    _undo(client, second["report"])
    assert _state(session)[0] == []
    _redo(client, second["report"])
    assert _state(session) == whole


def test_a_page_changed_in_the_app_since_comes_in_as_it_is_now(client, session):
    first = _send(client, NOTES)
    _undo(client, first["report"])
    changed = NOTES | {"v/Garden/Tulips.md": b"# Tulips\n\nPlant in October"}
    second = _send(client, changed)
    words = {session.get(Entry, one).content.split("\n")[2] for one in _live(session)}
    assert second["imported"] == 2 and words == {"Prune in March, see [[Tulips]]", "Plant in October"}
    assert session.query(Entry).count() == 3, "the old words stay in the bin"


def test_a_note_binned_with_other_words_in_it_is_left_in_the_bin(client, session):
    first = _send(client, NOTES)
    tulips = next(one for one in first["ids"] if "Tulips\n" in session.get(Entry, one).content)
    client.put(f"/entries/{tulips}", json={"content": "# Tulips\n\nMy own words"})
    client.delete(f"/entries/{tulips}")
    second = _send(client, NOTES)
    assert (second["imported"], second["already"]) == (1, 1) and tulips not in _live(session)


def test_bringing_the_first_back_as_well_makes_no_second_copy(client, session):
    first = _send(client, VAULT)
    _undo(client, first["report"])
    second = _send(client, VAULT)
    here = _live(session)
    files = sorted(row.original_name for row in session.query(MediaUpload))
    assert len(here) == 3, "two notes and the board"
    done = _redo(client, first["report"])
    assert _live(session) == here and sorted(row.original_name for row in session.query(MediaUpload)) == files
    assert (done["notes"], done["media"]) == (0, 0)
    _undo(client, second["report"])
    assert _live(session) == []


@pytest.mark.usefixtures("open_vault")
def test_a_private_note_comes_back_private(client, session):
    first = _send(client, NOTES)
    mine = first["ids"][0]
    sealed = client.post(f"/entries/{mine}/privacy", json={"private": True})
    assert sealed.status_code == 200
    client.delete(f"/entries/{mine}")
    second = _send(client, NOTES)
    assert second["imported"] == 1 and mine in _live(session) and session.get(Entry, mine).is_private


CANVAS = {"v/One.md": b"# One\n\nfirst", "v/pic.png": PNG, "v/loose.csv": b"a,b\n1,2\n",
          "v/Plan.canvas": json.dumps({"nodes": [{"id": "a", "type": "text", "text": "hello", "x": 0, "y": 0, "width": 100, "height": 60},
                                                 {"id": "b", "type": "file", "file": "One.md", "x": 200, "y": 0, "width": 100, "height": 60},
                                                 {"id": "c", "type": "file", "file": "pic.png", "x": 400, "y": 0, "width": 100, "height": 60}],
                                       "edges": [{"id": "e", "fromNode": "a", "toNode": "b"}]}).encode()}


def _pictures(client, session) -> list[int]:
    """What each picture on a live board answers."""
    session.expire_all()
    return [client.get(json.loads(row.data)["url"]).status_code for row in session.query(WhiteboardObject).filter_by(kind="image")
            if not session.get(Entry, row.board_id).is_deleted]


def test_a_board_comes_back_with_its_picture_and_its_note(client, session):
    first = _send(client, CANVAS)
    here, files = _live(session), session.query(MediaUpload).count()
    _undo(client, first["report"])
    second = _send(client, CANVAS)
    assert _live(session) == here and second["boards"] == first["boards"]
    assert _pictures(client, session) == [200] and session.query(MediaUpload).count() == files
    held = client.get("/bin").json()
    assert not held["files"] and not any(held["rows"].values()), "nothing is left waiting"
    _undo(client, second["report"])
    assert _live(session) == [] and session.query(MediaUpload).count() == 0


def test_the_first_import_can_still_be_brought_back_whole_after_the_second_was_undone_too(client, session):
    first = _send(client, CANVAS)
    here, files = _live(session), session.query(MediaUpload).count()
    _undo(client, first["report"])
    _undo(client, _send(client, CANVAS)["report"])
    _redo(client, first["report"])
    assert _live(session) == here and session.query(MediaUpload).count() == files and _pictures(client, session) == [200]


def test_a_board_drawn_on_and_binned_by_hand_is_left_there(client, session):
    [board] = _send(client, CANVAS)["boards"]
    session.query(WhiteboardObject).filter_by(kind="text").one().x = 999
    session.commit()
    client.delete(f"/entries/{board}")
    [new] = _send(client, CANVAS)["boards"]
    assert new != board and session.get(Entry, board).is_deleted


def test_a_loose_file_with_other_bytes_is_not_the_one_in_the_bin(client, session):
    first = _send(client, CANVAS)
    _undo(client, first["report"])
    _send(client, CANVAS | {"v/loose.csv": b"a,b\n9,9\n"})
    [now] = [row for row in session.query(MediaUpload) if row.original_name == "loose.csv"]
    assert client.get(f"/media/{now.filename}").content == b"a,b\n9,9\n"


def test_restore_all_after_importing_again_makes_no_second_copy(client, session):
    first = _send(client, CANVAS)
    whole = (_live(session), session.query(MediaUpload).count())
    _undo(client, first["report"])
    _send(client, CANVAS)
    client.post("/bin/restore-all")
    assert (_live(session), session.query(MediaUpload).count()) == whole


def test_a_notebook_folder_too_is_there_once_however_it_comes_back(client, session):
    folder = _notebook(client, session)
    first = _send(client, folder, source="memorymap")
    whole = _here(session)
    _undo(client, first["report"])
    _send(client, folder, source="memorymap")
    _redo(client, first["report"])
    assert _here(session) == whole
    client.post("/bin/restore-all")
    assert _here(session) == whole


def test_a_markdown_file_whose_note_is_in_the_bin(client, session):
    send = lambda: client.post("/import/markdown", files=[("files", ("Roses.md", "# Roses\n\nPrune", "text/markdown"))]).json()  # noqa: E731
    first = send()
    client.post("/entries/bin-many", json={"ids": first["ids"]})
    second = send()
    client.post("/bin/restore-all")
    assert len(_live(session)) == 1, second


@pytest.mark.usefixtures("open_vault")
def test_a_file_marked_private_since_does_not_come_back_open(client, session):
    send = lambda text: client.post("/import/markdown", files=[("files", ("Roses.md", text, "text/markdown"))]).json()  # noqa: E731
    client.post("/entries/bin-many", json={"ids": send("# Roses\n\nPrune")["ids"]})
    [mine] = send("---\nprivate: true\n---\n# Roses\n\nPrune")["ids"]
    session.expire_all()
    assert session.get(Entry, mine).is_private and _live(session) == [mine]
