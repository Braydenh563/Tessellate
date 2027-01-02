"""An import the app is closed in the middle of is finished at the next start.

Reproduced on the running app: 3,000 files, the process killed after six
seconds. The next start held 600 notes, `/activity` and the job lists said
nothing, no report was kept. A kill is stood in for here by the writer
raising `SystemExit` past its first commit, with the staging folder left as a
dead process leaves it."""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import pytest

from tessellate.api import import_resume, routes_import
from tessellate.core import deps
from tessellate.core.database import Entry, EntryLink
from tessellate.entry import app_import, export_folder


def _root() -> Path:
    return Path(deps.get_config().data_dir) / routes_import.BATCH_DIR


def _killed_at(client, monkeypatch, module, name: str, when: int, source: str, files: list, query: str = "", data=None):
    """Import `files`, and die at the `when`th call of `module.name`: what is staged and committed by then stays."""
    batch = client.post("/import/app/batches").json()["batch"]
    client.post(f"/import/app/batches/{batch}?source={source}", files=files)
    real, calls = getattr(module, name), []

    def dies(*args, **kwargs):
        calls.append(1)
        if len(calls) == when:
            args[0].commit()
            raise SystemExit("the power went")
        return real(*args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(module, name, dies)
        patch.setattr(routes_import.shutil, "rmtree", lambda *a, **k: None)
        with pytest.raises(BaseException):  # noqa: B017, PT011
            client.post(f"/import/app?source={source}&batch={batch}{query}", data=data or {})
    assert (_root() / batch / import_resume.MARK).exists()
    return batch


def _restart(client):
    assert import_resume.look(_root(), 86400) == 1
    waiting = client.get("/import/left").json()
    routes_import.finish_left()
    return waiting, client.get("/import/left").json()


def _files(names):
    return [("files", (f"vault/{n}.md", f"# {n}\n\nwords of {n}".encode(), "text/markdown")) for n in names]


def test_the_next_start_brings_the_rest_and_counts_the_whole(client, monkeypatch):
    names = ["a", "b", "c", "d", "e"]
    batch = _killed_at(client, monkeypatch, app_import, "_make", 3, "obsidian", _files(names), data={"exclude": '["vault/e.md"]'})
    here = client.get("/entries").json()
    assert len(here) == 2
    waiting, after = _restart(client)
    assert waiting == [{"label": "Obsidian", "state": "waiting"}]
    assert after[0]["state"] == "done" and after[0]["made"] == 4, after
    here = client.get("/entries").json()
    assert len(here) == 4, "none twice, and the unticked one stays out"
    report = client.get(f"/import/reports/{after[0]['report']}").json()
    assert report["resumed"] is True and report["counts"]["written"] == 4 and report["counts"]["merged"] == 0
    assert report["undo"]["notes"] == 4, "Undo covers both halves"
    assert not (_root() / batch).exists()
    assert import_resume.look(_root(), 86400) == 0


def test_a_note_already_here_before_the_import_is_not_counted_as_its_own(client, monkeypatch):
    done = client.post("/import/app?source=obsidian", files=_files(["a"])).json()
    _killed_at(client, monkeypatch, app_import, "_make", 2, "obsidian", _files(["a", "b", "c"]))
    _, after = _restart(client)
    report = client.get(f"/import/reports/{after[0]['report']}").json()
    assert report["counts"]["written"] == 2 and report["counts"]["merged"] == 1
    assert report["undo"]["notes"] == 2 and done["ids"][0] not in client.post(f"/import/reports/{report['id']}/undo").json()["notes"]


def test_a_tessellate_folder_keeps_the_links_between_its_two_halves(client, monkeypatch):
    first, second = (client.post("/entries", json={"content": f"# {n}\n\nbody {n}"}).json()["id"] for n in ("one", "two"))
    session = deps.get_db().session()
    session.add(EntryLink(source_entry_id=first, target_entry_id=second, reason="kept together"))
    session.commit()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        export_folder.export(session, deps.get_config().uploads_dir, archive)
    for table in (EntryLink, Entry):
        session.query(table).delete()
    session.commit()
    files = [("files", ("notes.zip", buffer.getvalue(), "application/zip"))]
    _killed_at(client, monkeypatch, export_folder, "_make_entry", 2, "memorymap", files)
    assert session.query(EntryLink).count() == 0
    _, after = _restart(client)
    assert after[0]["state"] == "done" and after[0]["made"] == 2, after
    session.expire_all()
    assert [link.reason for link in session.query(EntryLink)] == ["kept together"]
    session.close()


def test_one_that_always_closes_the_app_is_given_up_in_words(client, monkeypatch):
    batch = _killed_at(client, monkeypatch, app_import, "_make", 2, "obsidian", _files(["a", "b"]))
    mark = _root() / batch / import_resume.MARK
    mark.write_text(json.dumps({**json.loads(mark.read_text()), "tries": import_resume.MAX_TRIES}), encoding="utf-8")
    _, after = _restart(client)
    assert after[0]["state"] == "failed" and "a few at a time" in after[0]["why"]
    assert not (_root() / batch).exists()


def test_a_preview_nobody_confirmed_is_cleared_at_a_start_a_day_on(client):
    batch = client.post("/import/app/batches").json()["batch"]
    assert import_resume.look(_root(), 86400) == 0 and (_root() / batch).exists()
    import_resume.look(_root(), -1)
    assert not (_root() / batch).exists()


def test_many_notes_go_to_the_bin_and_back_in_one_change(client):
    ids = client.post("/import/app?source=obsidian", files=_files(["a", "b", "c"])).json()["ids"]
    client.delete(f"/entries/{ids[0]}")
    done = client.post("/entries/bin-many", json={"ids": [*ids, 99999]}).json()
    assert done == {"moved": ids[1:]}
    here = client.get("/entries").json()
    assert here == []
    done = client.post("/entries/bin-many", json={"ids": ids[1:], "back": True}).json()
    assert done == {"moved": ids[1:]}
    here = client.get("/entries").json()
    assert len(here) == 2, "the one binned before stays in the bin"
    row = client.get("/events?tail=50&entity_type=entry").json()
    assert str(row).count("restored") >= 2, "each note's own history has it"


def test_a_move_that_fails_part_way_moves_none(client, monkeypatch):
    from tessellate.entry import manager

    ids = client.post("/import/app?source=obsidian", files=_files(["a", "b", "c"])).json()["ids"]
    real = manager.soft_delete_entry

    def fails(session, entry, commit=True):
        if entry.id == ids[2]:
            raise RuntimeError("cut here")
        return real(session, entry, commit)

    monkeypatch.setattr(manager, "soft_delete_entry", fails)
    with pytest.raises(RuntimeError):
        client.post("/entries/bin-many", json={"ids": ids})
    here = client.get("/entries").json()
    assert len(here) == 3


def test_the_bin_says_how_many_it_holds_past_one_page(client, monkeypatch):
    """It said 200 with 600 notes in it, beside the button that deletes them all."""
    from tessellate.api import routes_library

    monkeypatch.setattr(routes_library, "PER_KIND_LIMIT", 2)
    ids = [client.post("/entries", json={"content": f"note {n}"}).json()["id"] for n in range(5)]
    client.post("/entries/bin-many", json={"ids": ids})
    body = client.get("/library").json()
    assert body["counts"]["archived"] == 5 and body["truncated"]["archived"] == 5


def _fails_with(monkeypatch, patch, exc):
    def fails(*_args, **_kwargs):
        raise exc
    patch.setattr(app_import, "_make", fails)


def test_one_that_fails_while_it_is_finished_is_tried_at_the_next_start(client, monkeypatch):
    """A full disk took the files and the journal with it: the notes already in had no report and no Undo."""
    batch = _killed_at(client, monkeypatch, app_import, "_make", 2, "obsidian", _files(["a", "b", "c"]))
    with monkeypatch.context() as patch:
        _fails_with(monkeypatch, patch, OSError(28, "No space left on device"))
        _, after = _restart(client)
    assert after[0]["state"] == "failed" and after[0]["again"] is True and (_root() / batch).exists()
    _, after = _restart(client)
    assert after[0]["state"] == "done" and after[0]["made"] == 3


def test_one_given_up_leaves_a_report_and_an_undo_of_what_came_in(client, monkeypatch):
    batch = _killed_at(client, monkeypatch, app_import, "_make", 2, "obsidian", _files(["a", "b", "c"]))
    for left in (True, False):
        with monkeypatch.context() as patch:
            _fails_with(monkeypatch, patch, RuntimeError("the words of a note"))
            _, after = _restart(client)
        assert (_root() / batch).exists() is left
    report = client.get(f"/import/reports/{after[0]['report']}").json()
    assert report["counts"]["written"] == 1 and report["undo"]["notes"] == 1 and "the words of a note" not in str(report)
    undone = client.post(f"/import/reports/{report['id']}/undo")
    here = client.get("/entries").json()
    assert undone.status_code == 200 and here == []


def test_one_that_fails_in_the_request_leaves_a_report_of_what_came_in(client, monkeypatch):
    """The notes written before the error stayed, with no report and no Undo."""
    real, calls = app_import._make, []

    def fails_at_the_second(*args, **kwargs):
        calls.append(1)
        if len(calls) == 2:
            args[0].commit()
            raise RuntimeError("the words of a note")
        return real(*args, **kwargs)

    batch = client.post("/import/app/batches").json()["batch"]
    sent = client.post(f"/import/app/batches/{batch}", files=_files(["a", "b", "c"]))
    assert sent.status_code < 300, sent.text
    with monkeypatch.context() as patch:
        patch.setattr(app_import, "_make", fails_at_the_second)
        with pytest.raises(RuntimeError, match="the words of a note"):
            client.post(f"/import/app?source=obsidian&batch={batch}")
    row = next(run for run in client.get("/jobs/last-runs").json()["jobs"] if run["kind"] == "import")
    report = client.get(f"/import/reports/{row['report']}").json()
    assert report["undo"]["notes"] == 1 and "the words of a note" not in str(report)
    undone = client.post(f"/import/reports/{report['id']}/undo")
    here = client.get("/entries").json()
    assert undone.status_code == 200 and here == []
