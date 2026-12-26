"""Reminders across a sync (L-general-3191, 2026-12-22): three on one computer were none on the other. The pairs are
`test_sync_segments.py`'s, `test_sync_carries_1222.py`'s (with keys) and `test_folder_sync_q34.py`'s. Times are fixed."""

from __future__ import annotations

import json
from datetime import timedelta

import pytest
from sqlalchemy import select, text

from tessellate.core import crypto, deps, sync_state, vault
from tessellate.core.database import Document, Reminder, Space
from tessellate.core.database_models_more import AuditLog
from tessellate.entry import manager, manager_purge, sync_extras, sync_left
from tessellate.entry.bin import including_binned, purge_document
from tessellate.entry.manager_private import set_private
from tessellate.repo import reminders as repo
from tests._clock import SUITE_NOW
from tests.test_folder_sync_q34 import settle, two  # noqa: F401
from tests.test_sync_carries_1222 import keyed  # noqa: F401
from tests.test_sync_segments import Link, Notebook, _at, pair  # noqa: F401

DUE = SUITE_NOW.replace(tzinfo=None, microsecond=0) + timedelta(days=3)


def at(book: Notebook, minute: int) -> None:
    """The last line in the log happened then."""
    row = book.session.scalars(select(AuditLog).order_by(AuditLog.id.desc())).first()
    row.created_at = _at(minute)
    book.session.commit()


def remind(book: Notebook, words: str, minute: int = 1, **more: object) -> Reminder:
    row = repo.create(book.session, text=words, due_at=DUE, **more)
    row.created_at = _at(minute)
    book.session.commit()
    at(book, minute)
    return row


def rows(book: Notebook) -> list[Reminder]:
    book.session.expire_all()
    with including_binned(book.session):
        return list(book.session.scalars(select(Reminder).order_by(Reminder.id)))


def said(book: Notebook) -> list[str]:
    return sorted(r.text for r in rows(book))


def edit(book: Notebook, words: str, new: str, minute: int) -> None:
    row = next(r for r in rows(book) if r.text == words)
    row.text = new
    manager.log_action(book.session, "edited", "reminder", row.id, "changed")
    at(book, minute)


def test_a_reminder_arrives_whole_and_a_second_pull_changes_nothing(pair):  # noqa: F811
    a, b, pull, _ = pair
    remind(a, "Dentist", priority="high", recurring="monthly", alert_minutes=60)
    row = rows(a)[0]
    row.kind, row.end_at, row.repeat_day = "event", DUE + timedelta(hours=1), 31
    row.skip_dates = '["2030-01-01", "2030-02-01>20300202T090000Z"]'
    row.description, row.location, row.people, row.importance = "Bring the form", "Main street", '["Sam"]', "critical"
    a.session.commit()
    assert pull(b)["applied"] == 1
    row, here = rows(a)[0], rows(b)[0]
    for name in ("text", "due_at", "end_at", "kind", "repeat_day", "priority", "recurring", "alert_minutes", "description",
                 "location", "people", "importance", "done", "created_at", "skip_dates"):
        assert getattr(here, name) == getattr(row, name), name
    assert (pull(b)["applied"], pull(a)["applied"], len(rows(a)), len(rows(b))) == (0, 0, 1, 1)


def test_it_hangs_on_the_same_note_or_document_and_waits_for_one_that_is_not_here(pair):  # noqa: F811
    a, b, pull, links = pair
    b.write("Takes the first id", 1)
    note = a.write("Boiler", 1)
    doc = Document(title="Lease", content="x", created_at=_at(1))
    a.session.add(doc)
    a.session.commit()
    remind(a, "Ring them", entry_id=note.id)
    remind(a, "Sign it", document_id=doc.id)
    whole = links[b.dir].manifest
    links[b.dir].manifest = lambda me: {**whole(me), "reminder": _with(whole(me)["reminder"], note="elsewhere:9")}
    pull(b)
    assert said(b) == ["Sign it"]
    links[b.dir].manifest = whole
    pull(b)
    on = {r.text: r for r in rows(b)}
    assert next(e for e in b.notes() if e.content == "Boiler").id == on["Ring them"].entry_id
    assert b.session.get(Document, on["Sign it"].document_id).title == "Lease"


def _with(body: dict, **change: object) -> dict:
    found = [{**x, **change} if "note" in x else x for x in body["rows"]]
    return {**body, "rows": found, "digest": sync_extras.digest([found, body["gone"]])}


def test_a_change_on_either_side_travels_whatever_the_clocks_say(pair):  # noqa: F811
    a, b, pull, _ = pair
    remind(a, "Ring the bank", 30)
    pull(b)
    edit(b, "Ring the bank", "Ring the bank about the card", 5)  # B's clock is behind
    pull(a)
    assert said(a) == ["Ring the bank about the card"]
    row = rows(a)[0]
    repo.complete(a.session, row, 0)
    row.done_at = _at(40)
    a.session.commit()
    pull(b)
    assert rows(b)[0].done and rows(b)[0].done_at == _at(40)
    assert (pull(a)["applied"], pull(b)["applied"]) == (0, 0)


def test_changed_on_both_the_later_stands_on_both_and_what_it_replaced_is_in_the_log(pair):  # noqa: F811
    a, b, pull, _ = pair
    remind(a, "Ring the bank")
    pull(b)
    edit(a, "Ring the bank", "Ring the bank at nine", 10)
    edit(b, "Ring the bank", "Ring the bank at ten", 20)
    assert pull(b)["conflicts"] == 1 and said(b) == ["Ring the bank at ten"]
    pull(a)
    assert said(a) == ["Ring the bank at ten"]
    pull(b), pull(a)
    assert said(a) == said(b) == ["Ring the bank at ten"]
    details = a.session.scalars(select(AuditLog.detail).where(AuditLog.entity_type == "reminder")).all()
    assert any("Ring the bank at nine" in (d or "") for d in details)


def test_the_bin_travels_and_what_was_deleted_for_good_does_not_come_back(pair):  # noqa: F811
    a, b, pull, _ = pair
    remind(a, "Old one"), remind(a, "Kept")
    pull(b)
    repo.move_to_bin(b.session, next(r for r in rows(b) if r.text == "Old one"))
    b.session.commit()
    pull(a)
    assert [r.text for r in rows(a) if r.deleted_at] == ["Old one"]
    with including_binned(b.session):
        repo.purge(b.session, next(r for r in rows(b) if r.text == "Old one"))
        b.session.commit()
    for _ in range(3):
        pull(b), pull(a)
    assert said(b) == ["Kept"] and said(a) == ["Kept", "Old one"]


def test_one_missing_from_the_other_computer_is_not_removed_here(pair):  # noqa: F811
    a, b, pull, _ = pair
    remind(a, "Ring the bank")
    pull(b)
    a.session.execute(text("DELETE FROM reminders"))
    a.session.commit()
    pull(b)
    assert said(b) == ["Ring the bank"]


def test_the_same_reminder_made_on_both_before_they_met_is_one(pair):  # noqa: F811
    a, b, pull, _ = pair
    remind(a, "Pay rent"), remind(b, "Pay rent"), remind(b, "Only here")
    for _ in range(2):
        pull(b), pull(a)
    assert said(a) == said(b) == ["Only here", "Pay rent"]
    edit(b, "Pay rent", "Pay the rent", 30)
    pull(a)
    assert said(a) == ["Only here", "Pay the rent"]


def test_it_goes_to_its_space(pair):  # noqa: F811
    a, b, pull, _ = pair
    a.session.add(Space(id="garden", name="Garden", icon="ph-plant"))
    a.session.commit()
    row = remind(a, "Water the beds")
    row.workspace_id = "garden"
    a.session.commit()
    pull(b)
    assert b.session.get(Space, rows(b)[0].workspace_id).name == "Garden"


def _private(book: Notebook) -> None:
    """A reminder on a private note, one on a private document and one in a private space."""
    note = book.write("The locker code", 1)
    set_private(book.session, note, True)
    book.stamp(note, 2)
    doc = Document(title="Scan", content="x", is_private=True, created_at=_at(1))
    book.session.add_all([doc, Space(id="hidden", name="Clinic", icon="ph-lock", is_private=True)])
    book.session.commit()
    remind(book, "Biopsy on the note", entry_id=note.id)
    remind(book, "Biopsy on the paper", document_id=doc.id)
    row = remind(book, "Biopsy in the space")
    row.workspace_id = "hidden"
    book.session.commit()
    remind(book, "Buy milk")


def test_a_private_reminder_never_leaves_and_is_counted(keyed):  # noqa: F811
    a, b, sync, keys = keyed
    _private(a)
    sent = json.dumps(sync_extras.manifest(a.session, a.dir, a.device))
    assert "Buy milk" in sent and "iopsy" not in sent and "Clinic" not in sent
    assert sync_left.said(a.session, "network") == "Stayed on this computer: 3 private reminders."
    sync(b)
    assert said(b) == ["Buy milk"]
    assert not any("iopsy" in str(tuple(r)) for t in ("reminders", "audit_log")
                   for r in b.session.execute(text(f"SELECT * FROM {t}")))  # noqa: S608


def test_the_folder_carries_the_ordinary_ones_only(two, monkeypatch):  # noqa: F811
    a, b, folder = two
    vault.set_key(crypto.new_dek())
    _private(a)
    seen = []
    real = sync_extras.manifest
    monkeypatch.setattr(sync_extras, "manifest", lambda *x, **k: seen.append(json.dumps(real(*x, **k))) or json.loads(seen[-1]))
    settle(a, b, folder)
    assert said(b) == ["Buy milk"]
    assert seen and not any("iopsy" in x for x in seen)


def test_what_is_private_here_is_not_written_to(keyed):  # noqa: F811
    a, b, sync, keys = keyed
    remind(a, "Ring the ward")
    sync(b)
    b.session.add(Space(id="hidden", name="Clinic", icon="ph-lock", is_private=True))
    b.session.commit()
    row = rows(b)[0]
    row.text, row.workspace_id = "Ring the ward about Sam", "hidden"
    b.session.commit()
    keys.at(a)
    edit(a, "Ring the ward", "Ring the ward soon", 40)
    sync(b)
    assert said(b) == ["Ring the ward about Sam"]
    assert "ward about" not in str(b.session.execute(text("SELECT text FROM reminders")).all())


@pytest.mark.parametrize("change", [{"due_at": None}, {"text": ""}, {"due_at": "soon"}])
def test_one_that_cannot_be_stored_is_left_out_and_the_rest_come(pair, change):  # noqa: F811
    a, b, pull, links = pair
    note = a.write("n", 1)
    remind(a, "Broken", entry_id=note.id), remind(a, "Good")
    whole = links[b.dir].manifest
    links[b.dir].manifest = lambda me: {**whole(me), "reminder": _with(whole(me)["reminder"], **change)}
    assert pull(b)["error"] == "" and said(b) == ["Good"]


def test_a_list_changed_on_the_way_is_refused_whole(pair):  # noqa: F811
    a, b, pull, links = pair
    remind(a, "Ring the bank")
    whole = links[b.dir].manifest

    def tampered(me: str) -> dict:
        found = whole(me)
        found["reminder"]["rows"][0]["text"] = "Pay this account"
        return found

    links[b.dir].manifest = tampered
    assert pull(b)["error"] and said(b) == []


def test_an_older_version_sends_none_and_nothing_is_lost(pair):  # noqa: F811
    a, b, pull, links = pair
    remind(a, "Ring the bank")
    pull(b)
    whole = links[b.dir].manifest
    links[b.dir].manifest = lambda me: {k: v for k, v in whole(me).items() if k != "reminder"}
    assert pull(b)["error"] == "" and said(b) == ["Ring the bank"]
    assert sync_state.peer(b.dir, a.device)["rows"]["reminder"]


def test_an_edit_in_the_app_says_when_it_was_made(client):
    made = client.post("/reminders", json={"text": "Ring", "due_at": (DUE + timedelta(days=9000)).isoformat() + "Z"}).json()
    client.put(f"/reminders/{made['id']}", json={"text": "Ring Sam"})
    with deps.get_db().session() as session:
        lines = session.scalars(select(AuditLog.detail).where(AuditLog.entity_type == "reminder", AuditLog.action == "edited")).all()
    assert lines == ["changed"]


def tick(book: Notebook, words: str, minute: int, done: bool = True) -> None:
    row = next(r for r in rows(book) if r.text == words)
    row.done = done
    manager.log_action(book.session, "edited", "reminder", row.id, "done" if done else "reopened")
    at(book, minute)


@pytest.mark.parametrize("back", [30, 2])  # and with that computer's clock behind
def test_a_change_taken_back_on_the_other_computer_comes_back_too(pair, back):  # noqa: F811
    a, b, pull, _ = pair
    remind(a, "Dentist")
    pull(b), pull(a)
    edit(b, "Dentist", "Doctor", 20)
    pull(a)
    edit(a, "Doctor", "Dentist", back)
    for _ in range(3):
        pull(b), pull(a)
    assert said(a) == said(b) == ["Dentist"]


def test_ticked_there_reopened_here_and_ticked_again_ends_the_same_on_both(pair):  # noqa: F811
    a, b, pull, _ = pair
    remind(a, "Dentist")
    pull(b), pull(a)
    tick(b, "Dentist", 10), pull(a)
    tick(a, "Dentist", 20, done=False), pull(b)
    assert [r.done for r in rows(b)] == [False]
    tick(b, "Dentist", 30)
    pull(b)
    assert [r.done for r in rows(b)] == [True], "the second tick is not undone by a list read before"
    pull(a), pull(b)
    assert [r.done for r in rows(a) + rows(b)] == [True, True]


def test_the_later_words_here_are_never_replaced_in_silence_after_an_earlier_win(pair):  # noqa: F811
    a, b, pull, _ = pair
    remind(a, "Dentist")
    pull(b), pull(a)
    edit(a, "Dentist", "Dentist, Tuesday", 10), edit(b, "Dentist", "Dentist, Friday", 20)
    pull(b)  # B's stands
    edit(a, "Dentist, Tuesday", "Dentist, Monday", 12)
    pull(b)
    assert said(b) == ["Dentist, Friday"]
    pull(a)
    assert said(a) == ["Dentist, Friday"]


@pytest.mark.parametrize("on", ["note", "document"])
def test_one_on_a_private_item_stays_home_when_that_item_is_deleted_for_good(pair, on):  # noqa: F811
    a, b, pull, _ = pair
    vault.set_key(crypto.new_dek())
    if on == "note":
        owner = a.write("The results", 1)
        remind(a, "Ring the clinic", entry_id=owner.id)
        set_private(a.session, owner, True)
        a.session.commit()
        manager_purge.purge_entries(a.session, [owner], a.dir / "uploads")
    else:
        owner = Document(title="Will", content="words", is_private=True)
        a.session.add(owner)
        a.session.commit()
        remind(a, "Ring the clinic", document_id=owner.id)
        purge_document(a.session, owner)
    a.session.commit()
    assert said(a) == ["Ring the clinic"]
    assert "clinic" not in json.dumps(sync_extras.manifest(a.session, a.dir, a.device))
    assert sync_left.said(a.session, "network") == "Stayed on this computer: 1 private reminder."
    pull(b)
    assert rows(b) == []


def test_one_deleted_here_does_not_come_back_by_way_of_a_third_computer(pair, tmp_path):  # noqa: F811
    a, b, pull, links = pair
    c = Notebook(tmp_path, "c")
    remind(a, "Dentist")
    pull(b)
    links[c.dir] = Link(a)
    pull(c)
    b.session.delete(rows(b)[0])
    b.session.commit()
    links[b.dir] = Link(c)
    pull(b)
    assert rows(b) == []
    c.session.close()


def test_one_lost_to_a_restored_backup_comes_again(pair):  # noqa: F811
    a, b, pull, _ = pair
    remind(a, "Dentist")
    pull(b), pull(b)
    b.session.execute(text("DELETE FROM reminders"))
    b.session.commit()
    sync_state.restored(b.dir)
    pull(b)
    assert said(b) == ["Dentist"]
