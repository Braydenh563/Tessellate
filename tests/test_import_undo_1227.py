"""Undo of an import takes back all it made and nothing a person has done since (`api/import_undo.py`): in one run or in
the two a close cut it into, in every kind of thing, from any space, and again after a close in the middle of it."""

from __future__ import annotations

import base64
import io
import json
import zipfile

import pytest

from tessellate.api import import_undo, routes_import, vault_whole
from tessellate.core import deps, one_change
from tessellate.core.database import Bookmark, Category, Conversation, Document, Entry, MediaUpload, Reminder, WhiteboardObject, WhiteboardSketch
from tessellate.entry import app_import, export_folder, import_report, manager
from tests._wait import wait_for
from tests.test_import_cut_off_10600 import _killed_at, _restart
from tests.test_private_space_files import _space, _unlock, signed_in  # noqa: F401  (a fixture)

VAULT = {"v/Trips/one.md": b"# One\n\nfirst", "v/Trips/two.md": b"# Two\n\nsecond", "v/Trips/loose.csv": b"a,b\n1,2\n", "v/other.csv": b"c,d\n3,4\n",
         "v/Plan.canvas": json.dumps({"nodes": [{"id": "a", "type": "text", "text": "hello", "x": 0, "y": 0, "width": 100, "height": 60}], "edges": []}).encode()}


#: One white point.
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8/5+hHgAHggJ/PchI7wAAAABJRU5ErkJggg==")


def _parts(vault: dict) -> list:
    return [("files", (name, data, "application/octet-stream")) for name, data in vault.items()]


def _send(client, vault=VAULT, source="obsidian", **query):
    asked = "&".join(f"{k}={v}" for k, v in query.items())
    answer = client.post(f"/import/app?source={source}&{asked}", files=_parts(vault))
    assert answer.status_code == 201, answer.text
    return answer.json()


def _undo(client, report: str) -> dict:
    answer = client.post(f"/import/reports/{report}/undo")
    assert answer.status_code == 200, answer.text
    return answer.json()


def _redo(client, report: str) -> dict:
    answer = client.post(f"/import/reports/{report}/redo")
    assert answer.status_code == 200, answer.text
    return answer.json()


def _live(session) -> list[int]:
    session.expire_all()
    return [e.id for e in session.query(Entry).filter(Entry.is_deleted.is_(False)).order_by(Entry.id)]


# --- what was written in since stays ------------------------------------------------


def test_a_note_written_in_since_stays_and_is_said_before_the_press(client, session):
    done = _send(client)
    mine = done["ids"][0]
    client.put(f"/entries/{mine}", json={"content": "# One\n\nfirst, and what I added"})
    seen = client.get(f"/import/reports/{done['report']}").json()
    assert seen["undo"] == {"undone": False, "notes": 2, "kept": 1, "names": ["One"]}
    gone = _undo(client, done["report"])
    assert gone["kept"] == 1 and mine not in gone["notes"] and _live(session) == [mine]
    assert session.get(Category, session.get(Entry, mine).category_id).name == "Trips", "nor is its category taken from under it"
    _redo(client, done["report"])
    assert len(_live(session)) == 3 and "what I added" in session.get(Entry, mine).content


def test_a_file_a_kept_note_shows_stays_with_it(client, session):
    done = _send(client)
    shown = session.query(MediaUpload).filter_by(original_name="loose.csv").one()
    mine = client.post("/entries", json={"content": f"My own, with [the table](/media/{shown.filename})"}).json()["id"]
    _undo(client, done["report"])
    assert _live(session) == [mine]
    assert [m.original_name for m in session.query(MediaUpload)] == ["loose.csv"]


def test_a_board_drawn_on_since_stays(client, session):
    done = _send(client)
    board = session.query(Entry).filter(Entry.is_board.is_(True)).one().id
    session.add(WhiteboardObject(board_id=board, kind="text", data='{"content": "mine"}', x=5, y=5))
    session.commit()
    gone = _undo(client, done["report"])
    assert gone["kept"] == 1 and _live(session) == [board]


def test_an_updated_page_written_in_since_keeps_those_words(client, session):
    note = client.post("/entries", json={"content": "# Garden\n\nPlant the beans."}).json()["id"]
    with zipfile.ZipFile(io.BytesIO(client.get("/export/folder").content)) as archive:
        folder = {name: archive.read(name) for name in archive.namelist()}
    page = next(name for name in folder if name.endswith("Garden.md"))
    done = _send(client, folder | {page: folder[page].replace(b"the beans", b"the peas")}, source="memorymap")
    assert done["updated"] == 1 and done["undoable"] is True
    client.put(f"/entries/{note}", json={"content": "# Garden\n\nPlant the peas and the leeks."})
    gone = _undo(client, done["report"])
    session.expire_all()
    assert gone["kept"] == 1 and gone["updated"] == [] and "leeks" in session.get(Entry, note).content


# --- every kind, every space --------------------------------------------------------


def _notebook(client, session) -> dict[str, bytes]:
    client.post("/entries", json={"content": "# Garden\n\nPlant the beans.", "category": "Outdoors"})
    client.post("/documents", json={"title": "Handbook", "content": "# Handbook\n\nwords"})
    client.post("/bookmarks", json={"url": "https://example.org/a", "title": "A link"})
    client.post("/reminders", json={"text": "Water them", "due_at": "2031-01-01T09:00:00"})
    session.add(Conversation(title="About beans", messages='[{"role": "user", "content": "when?"}]'))
    session.commit()
    with zipfile.ZipFile(io.BytesIO(client.get("/export/folder").content)) as archive:
        folder = {name: archive.read(name) for name in archive.namelist()}
    for model in (Entry, Document, Bookmark, Reminder, Conversation):
        session.query(model).delete()
    session.query(Category).filter(Category.name == "Outdoors").delete()
    session.commit()
    return folder


def _here(session) -> dict[str, int]:
    session.expire_all()
    count = {model.__name__: session.query(model).count() for model in (Document, Bookmark, Reminder, Conversation)}
    return count | {"Entry": len(_live(session)), "Outdoors": session.query(Category).filter(Category.name == "Outdoors").count()}


def test_a_notebook_folder_goes_whole_and_comes_back_whole(client, session):
    done = _send(client, _notebook(client, session), source="memorymap")
    all_of_it = {"Document": 1, "Bookmark": 1, "Reminder": 1, "Conversation": 1, "Entry": 1, "Outdoors": 1}
    assert _here(session) == all_of_it
    _undo(client, done["report"])
    assert _here(session) == dict.fromkeys(all_of_it, 0)
    _redo(client, done["report"])
    assert _here(session) == all_of_it
    assert "when?" in session.query(Conversation).one().messages
    _undo(client, done["report"])
    assert _here(session) == dict.fromkeys(all_of_it, 0), "and again"


def test_undo_reaches_the_space_the_import_went_into_from_another(client, session):
    space = client.post("/spaces", json={"name": "Allotment"}).json()["id"]
    answer = client.post("/import/app?source=obsidian", files=_parts(VAULT), headers={"X-Workspace-ID": space})
    report = answer.json()["report"]
    here = client.get(f"/import/reports/{report}", headers={"X-Workspace-ID": "default"}).json()
    assert here["undo"]["notes"] == 3
    gone = client.post(f"/import/reports/{report}/undo", headers={"X-Workspace-ID": "default"}).json()
    assert len(gone["notes"]) == 3 and _live(session) == [] and session.query(MediaUpload).count() == 0


def test_a_category_the_filing_made_for_its_notes_goes_too_but_not_one_with_more_in_it(client, session):
    done = _send(client, {"v/a.md": b"alpha", "v/b.md": b"beta"})
    #: The app's own filing first, or it settles over the state set here.
    assert wait_for(lambda: not (session.expire_all() or session.query(Entry).filter_by(filing_state="pending").count()), 10)
    for entry_id, name in zip(done["ids"], ("Filed one", "Filed two"), strict=True):
        entry = session.get(Entry, entry_id)
        manager.record_filing(session, entry, name)
        entry.filing_state = manager.AUTO_FILED
    session.commit()
    client.post("/entries", json={"content": "mine", "category": "Filed two"})
    _undo(client, done["report"])
    session.expire_all()
    names = {c.name for c in session.query(Category)}
    assert "Filed one" not in names and "Filed two" in names


# --- cut off ------------------------------------------------------------------------


def _undone_whole(client, session, after: list[dict]) -> None:
    assert after[0]["state"] == "done", after
    _undo(client, after[0]["report"])
    assert _live(session) == [] and session.query(MediaUpload).count() == 0
    assert "Trips" not in {c.name for c in session.query(Category)}
    _redo(client, after[0]["report"])
    assert len(_live(session)) == 3 and session.query(MediaUpload).count() == 2
    assert "Trips" in {c.name for c in session.query(Category)}


@pytest.mark.parametrize(("module", "name", "when"), [(app_import, "_make", 2), (vault_whole, "_held", 2), (vault_whole, "_write_boards", 1), (vault_whole, "_connect", 1)])
def test_undo_takes_back_both_halves_of_an_import_cut_off(client, session, monkeypatch, module, name, when):
    """Between two notes, between two files, before the boards, and in the middle of drawing one."""
    vault = dict(VAULT)
    if name == "_connect":
        canvas = json.loads(vault["v/Plan.canvas"])
        canvas["nodes"].append(canvas["nodes"][0] | {"id": "b", "x": 300})
        canvas["edges"] = [{"id": "e", "fromNode": "a", "toNode": "b"}]
        vault["v/Plan.canvas"] = json.dumps(canvas).encode()
    _killed_at(client, monkeypatch, module, name, when, "obsidian", _parts(vault))
    _, after = _restart(client)
    report = client.get(f"/import/reports/{after[0]['report']}").json()
    assert report["counts"]["written"] == 2 and report["beside"] == {"attached": 0, "library": 2, "boards": 1, "reminders": 0}
    if name == "_connect":
        assert (session.query(WhiteboardObject).count(), session.query(WhiteboardSketch).count()) == (2, 1), "drawn whole, once"
    _undone_whole(client, session, after)


def test_a_folder_cut_off_after_its_pages_were_updated_gives_their_old_words_back(client, session, monkeypatch):
    ids = [client.post("/entries", json={"content": f"# {n}\n\nold {n}"}).json()["id"] for n in ("one", "two")]
    with zipfile.ZipFile(io.BytesIO(client.get("/export/folder").content)) as archive:
        folder = {name: archive.read(name).replace(b"old ", b"new ") if name.endswith(".md") else archive.read(name) for name in archive.namelist()}
    _killed_at(client, monkeypatch, export_folder, "_update", 2, "memorymap", _parts(folder))
    _, after = _restart(client)
    session.expire_all()
    assert all("new " in session.get(Entry, i).content for i in ids)
    gone = _undo(client, after[0]["report"])
    session.expire_all()
    assert len(gone["updated"]) == 2 and all("old " in session.get(Entry, i).content for i in ids)


def test_an_undo_cut_off_is_finished_by_the_next_press_and_redo_brings_all(client, session, monkeypatch):
    done = _send(client)
    with monkeypatch.context() as patch:
        def dies(*_args):
            raise SystemExit("the power went")
        patch.setattr(import_undo, "_take_media", dies)
        with pytest.raises(BaseException):  # noqa: B017, PT011
            client.post(f"/import/reports/{done['report']}/undo")
    #: All of it or none since 2026-12-27: the notes used to be in the Bin already, and their files not.
    assert _live(session) == sorted(done["ids"]) and session.query(MediaUpload).count() == 2
    seen = client.get(f"/import/reports/{done['report']}").json()
    assert seen["undo"]["undone"] is False, "the rest is still to go"
    _undo(client, done["report"])
    assert session.query(MediaUpload).count() == 0
    back = _redo(client, done["report"])
    assert back["notes"] == 3 and back["media"] == 2


def test_the_reports_undo_is_one_change_however_many_notes(client, session, monkeypatch):
    done = _send(client, {f"v/{n}.md": f"note {n}".encode() for n in range(12)})
    calls = []
    real = manager.move_many
    monkeypatch.setattr(manager, "move_many", lambda s, ids, back: calls.append(len(ids)) or real(s, ids, back))
    _undo(client, done["report"])
    assert calls == [12]


def test_an_import_with_nothing_new_offers_no_undo(client):
    _send(client)
    again = _send(client)
    assert again["undoable"] is False
    assert client.get(f"/import/reports/{again['report']}").json()["undo"] is None
    assert import_report.load(deps.get_config().data_dir, again["report"])["made"]["notes"] == []
    assert routes_import.BATCH_DIR


def test_undo_and_bring_back_in_many_changes_move_the_whole_notebook(client, session, monkeypatch):
    """A small lot size stands in for a large import: reminders and files weigh more than notes, and go in lots too."""
    files = _notebook(client, session)
    done = _send(client, files, source="memorymap")
    full = _here(session)
    monkeypatch.setattr(one_change, "AT_ONCE", 1)
    monkeypatch.setattr(one_change, "WEIGHT", 1)
    monkeypatch.setattr(one_change, "GAP_SECONDS", 0)
    gone = _undo(client, done["report"])
    assert (gone["kept"], gone["beside"]) == (0, 0) and not any(_here(session).values()), _here(session)
    _redo(client, done["report"])
    assert _here(session) == full
    assert _undo(client, done["report"])["kept"] == 0, "what Bring back did is not a person's work"
    assert not any(_here(session).values())


def test_bring_back_that_fails_part_way_changes_nothing_and_the_next_press_brings_all(client, session, monkeypatch):
    """The files and the category were back, the notes were not, and the next report counted no files."""
    done = _send(client)
    _undo(client, done["report"])
    with monkeypatch.context() as patch:
        def dies(*_args, **_kwargs):
            raise OSError("no space left")
        patch.setattr(import_undo.manager, "move_many", dies)
        refused = client.post(f"/import/reports/{done['report']}/redo")
    assert refused.status_code == 500
    assert session.query(MediaUpload).count() == 0 and _live(session) == []
    back = _redo(client, done["report"])
    assert (back["notes"], back["media"]) == (3, 2)
    assert sorted(_live(session)) == sorted(done["ids"])


def test_what_is_written_between_two_changes_of_bring_back_stays_at_the_next_undo(client, session, monkeypatch):
    done = _send(client)
    _undo(client, done["report"])
    monkeypatch.setattr(one_change, "AT_ONCE", 1)
    monkeypatch.setattr(one_change, "WEIGHT", 1)
    edits = []

    def meanwhile():
        here = _live(session)
        if here and not edits:
            edits.append(client.put(f"/entries/{here[0]}", json={"content": "# One\n\nmy own words"}).status_code)

    monkeypatch.setattr(import_undo, "let_others_write", meanwhile)
    _redo(client, done["report"])
    assert edits == [200]
    assert _undo(client, done["report"])["kept"] == 1 and len(_live(session)) == 1


@pytest.mark.parametrize("by", ["ocr", "vision-ocr", "correction", "cleared"])
def test_a_picture_whose_words_a_person_typed_stays(client, session, by):
    done = _send(client, {"v/a.md": b"# A\n\nwords", "v/scan.png": PNG})
    picture = session.query(MediaUpload).one().id
    answer = {
        "ocr": lambda: client.post(f"/media/{picture}/ocr", json={"text": "my typed transcript", "edited": True}),
        "vision-ocr": lambda: client.post(f"/media/{picture}/vision-ocr", json={"text": "my typed transcript"}),
        "correction": lambda: client.put(f"/media/{picture}/ocr-correction", json={"text": "my typed transcript"}),
        "cleared": lambda: client.post(f"/media/{picture}/ocr", json={"text": ""}),
    }[by]()
    assert answer.status_code == 200, answer.text
    assert _undo(client, done["report"])["kept"] == 1
    session.expire_all()
    assert session.query(MediaUpload).count() == 1


def test_the_words_of_a_private_notes_task_are_not_written_into_the_report(client, open_vault):
    task = "\n- [ ] Ring the clinic about it 📅 2020-01-01\n"
    done = _send(client, {"v/p.md": b"---\nprivate: true\n---\nHealth" + task.encode(), "v/o.md": ("Garden" + task.replace("clinic", "nursery")).encode()})
    kept = "".join(path.read_text(encoding="utf-8") for path in import_report.folder(deps.get_config().data_dir).glob("*.json"))
    assert "clinic" not in kept and "nursery" in kept
    said = [line["reason"] + line["name"] for line in client.get(f"/import/reports/{done['report']}").json()["notes"]]
    assert any("1 open task was due on a day gone by, so it has no reminder in a private note" in line for line in said), said


def test_a_report_of_an_import_into_a_private_space_names_nothing(signed_in):  # noqa: F811
    client = signed_in
    space = _space(client)
    _unlock(client)
    files = _parts({"v/o.md": "Garden\n- [ ] Ring the nursery 📅 2020-01-01\n".encode(), "v/Clinic letter.md": b"a\x00b"})
    done = client.post("/import/app?source=obsidian", files=files, headers={"X-Workspace-ID": space})
    assert done.status_code == 201, done.text
    kept = "".join(path.read_text(encoding="utf-8") for path in import_report.folder(deps.get_config().data_dir).glob("*.json"))
    assert "nursery" not in kept and "Clinic" not in kept and "the space is private" in kept
    assert "Clinic letter" in str(done.json()["skipped"]), "the answer on the screen still says which"
