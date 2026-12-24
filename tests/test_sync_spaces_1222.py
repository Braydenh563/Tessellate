"""Spaces across a sync (L-general-3190, 2026-12-22): a note from a space the other computer lacked landed in its
default space, and a move to another space never travelled. The pairs are `test_sync_segments.py`'s,
`test_sync_carries_1222.py`'s (with keys) and `test_folder_sync_q34.py`'s. Times are stamped, never read off the clock.
"""

from __future__ import annotations

import json
import re

import pytest
from sqlalchemy import select, text

from tessellate.api import routes_spaces
from tessellate.core import vault
from tessellate.core.database import Category, Document, DocumentRevision, Entry, Space
from tessellate.core.database_models_more import AuditLog
from tessellate.entry import import_spaces, manager, moving, sync_extras, sync_segments, sync_spaces
from tessellate.entry.manager_private import set_private
from tests.test_folder_sync_q34 import settle, two  # noqa: F401
from tests.test_sync_carries_1222 import keyed, lay_plain  # noqa: F401
from tests.test_sync_segments import Notebook, _at, pair  # noqa: F401


def space(book: Notebook, name: str = "Garden", **more: object) -> str:
    row = Space(id=name.lower(), name=name, icon="ph-plant", **more)
    book.session.add(row)
    book.session.commit()
    return row.id


def note(book: Notebook, words: str, minute: int, where: str = "default", category: str = "Ideas") -> Entry:
    entry = manager.create_entry(book.session, words, category)
    if where != "default":
        moving._move_entries(book.session, [entry], where)  # noqa: SLF001  # written there, with no move in the log
    return book.stamp(entry, minute)


def document(book: Notebook, title: str, minute: int, where: str = "default") -> Document:
    doc = Document(title=title, content="words", workspace_id=where, created_at=_at(minute))
    book.session.add(doc)
    book.session.flush()
    doc.updated_at = _at(minute)
    book.session.commit()
    return doc


def move(book: Notebook, words: str, where: str, minute: int) -> None:
    moving.to_space(book.session, where, [of(book, words).id])
    row = book.session.scalars(select(AuditLog).order_by(AuditLog.id.desc())).first()
    row.created_at = _at(minute)
    book.session.commit()


def of(book: Notebook, words: str) -> Entry:
    return next(e for e in book.notes() if manager.readable_content(e) == words)


def places(book: Notebook) -> dict[str, str]:
    """Each note's and document's space, by its name."""
    book.session.expire_all()
    names = {s.id: s.name for s in book.session.scalars(select(Space))} | {"default": "default"}
    rows = [(manager.readable_content(e), e.workspace_id) for e in book.session.scalars(select(Entry))]
    rows += [(d.title, d.workspace_id) for d in book.session.scalars(select(Document))]
    return {words: names[where or "default"] for words, where in rows}


def spaces(book: Notebook) -> set[str]:
    """The spaces made since the notebook was: a new one has four."""
    return set(book.session.scalars(select(Space.name).where(Space.id.not_in(("default", "work", "personal", "projects")))))


def test_a_note_a_document_and_a_board_land_in_their_space_made_with_its_name_and_look(pair):  # noqa: F811
    a, b, pull, _ = pair
    space(a, hidden_from_all=True)
    space(a, "Empty")
    note(a, "prune the roses", 1, "garden", "Jobs")
    document(a, "Planting plan", 2, "garden")
    board = note(a, "beds", 3, "garden")
    board.is_board = True
    a.session.commit()
    note(a, "call home", 4)
    assert pull(b)["error"] == ""
    assert places(b) == places(a) == {
        "prune the roses": "Garden", "Planting plan": "Garden", "beds": "Garden", "call home": "default"}
    made = b.session.get(Space, "garden")
    assert (made.icon, made.hidden_from_all, made.is_private) == ("ph-plant", True, False)
    assert spaces(b) == {"Garden"}  # an empty space is not sent
    assert [c.workspace_id for c in b.session.scalars(select(Category).where(Category.name == "Jobs"))] == ["garden"]
    again = pull(b)
    assert (again["applied"], again["conflicts"]) == (0, 0)
    assert (pull(a)["applied"], places(a)) == (0, places(b))


def test_a_space_with_that_name_here_is_the_same_space(pair):  # noqa: F811
    a, b, pull, _ = pair
    space(a)
    b.session.add(Space(id="garden-2", name="garden", icon="ph-leaf"))
    b.session.commit()
    note(a, "prune the roses", 1, "garden")
    document(a, "Planting plan", 2, "garden")
    for book in (b, a, b, a):
        assert pull(book)["conflicts"] == 0
    assert set(places(b).values()) == {"garden"} and set(places(a).values()) == {"Garden"}
    assert len(spaces(b)) == len(spaces(a)) == 1
    assert not a.session.scalars(select(DocumentRevision)).all() + b.session.scalars(select(DocumentRevision)).all()


def test_what_an_older_version_put_in_the_default_space_goes_to_its_own(pair, monkeypatch):  # noqa: F811
    a, b, pull, _ = pair
    space(a)
    note(a, "prune the roses", 1, "garden")
    document(a, "Planting plan", 2, "garden")
    with monkeypatch.context() as older:
        real = import_spaces.sent
        older.setattr(import_spaces, "sent", lambda *of: {"space": real(*of)["space"]})
        older.setattr(sync_spaces, "export", lambda *_: None)
        pull(b)
        assert set(places(b).values()) == {"default"}
        b_note = of(b, "prune the roses")
        manager.update_entry(b.session, b_note, content="prune the roses in March")  # changed there since
        b.stamp(b_note, 9)
        pull(a)
    assert set(places(a).values()) == {"Garden"}
    held = of(b, "prune the roses in March").updated_at
    assert pull(b)["error"] == ""
    assert set(places(b).values()) == {"Garden"} and of(b, "prune the roses in March").updated_at == held
    pull(a)
    assert set(places(a).values()) == {"Garden"}


def test_a_move_travels_both_ways_and_the_later_one_stands(pair):  # noqa: F811
    a, b, pull, _ = pair
    space(a)
    space(b, "Office")
    note(a, "prune the roses", 1)
    pull(b)
    move(a, "prune the roses", "garden", 3)
    assert pull(b)["applied"] == 1 and places(b) == {"prune the roses": "Garden"}
    move(b, "prune the roses", "office", 5)
    assert pull(a)["error"] == "" and places(a) == {"prune the roses": "Office"}
    move(a, "prune the roses", "default", 7)
    move(b, "prune the roses", "garden", 6)
    pull(a)
    pull(b)
    assert places(a) == places(b) == {"prune the roses": "default"}
    assert pull(a)["applied"] == pull(b)["applied"] == 0


def test_deleting_a_space_moves_its_things_there_too_and_does_not_bring_it_back(pair):  # noqa: F811
    a, b, pull, _ = pair
    space(a)
    note(a, "prune the roses", 1, "garden")
    document(a, "Planting plan", 2, "garden")
    pull(b)
    answer = routes_spaces.delete_space("garden", session=b.session)
    assert set(places(b).values()) == {"default"}
    pull(b)
    assert set(places(b).values()) == {"default"} and spaces(b) == set()
    pull(a)
    assert set(places(a).values()) == {"default"}
    routes_spaces.restore_space(routes_spaces.SpaceRestore(**json.loads(json.dumps(answer.restore, default=str))), session=b.session)
    pull(a)
    assert set(places(a).values()) == set(places(b).values()) == {"Garden"}


@pytest.mark.parametrize("spoil", [
    lambda s: s.update(names={"garden": "Garden"}), lambda s: s["items"].append({"kind": "note"}), lambda s: s.update(format=9)])
def test_a_damaged_list_is_refused_whole(pair, monkeypatch, spoil):  # noqa: F811
    a, b, pull, links = pair
    space(a)
    note(a, "prune the roses", 1)
    pull(b)
    move(a, "prune the roses", "garden", 3)
    real = links[b.dir].manifest

    def spoiled(me: str) -> dict:
        answer = real(me)
        spoil(answer["spaces"])
        return answer

    monkeypatch.setattr(links[b.dir], "manifest", spoiled)
    assert pull(b)["error"] == sync_segments.DAMAGED and places(b) == {"prune the roses": "default"}


@pytest.mark.parametrize("named", [
    None, "Garden", {}, {"name": ""}, {"name": "x", "icon": "<b>"}, {"name": "All spaces"}])
def test_a_space_named_badly_never_makes_a_bad_row(pair, named):  # noqa: F811
    a, *_ = pair
    where = import_spaces.land(a.session, {"space": "../x", "space_named": named})
    found = a.session.get(Space, where)
    assert where == "default" or (found.id == "x" and found.icon == "ph-circles-four")


# --- private ---------------------------------------------------------------------------------------------------


def test_a_private_space_is_never_named_and_what_is_in_it_stays_home(keyed):  # noqa: F811
    a, b, pull, keys = keyed
    keys.at(a)
    space(a, "Therapy", is_private=True)
    note(a, "a hard week", 1)
    note(a, "before it moved", 2)
    set_private(a.session, of(a, "before it moved"), True)
    for words in ("a hard week", "before it moved"):
        moving.to_space(a.session, "therapy", [of(a, words).id])
    sent = json.dumps([sync_segments.export_segment(a.session, a.device, 0, b.device),
                       sync_extras.manifest(a.session, a.dir, a.device)])
    assert "herapy" not in sent and "hard week" not in sent
    pull(b)
    assert spaces(b) == set() and "herapy" not in lay_plain(b)


def test_a_space_that_is_private_here_seals_what_lands_and_waits_while_locked(keyed, monkeypatch):  # noqa: F811
    a, b, pull, keys = keyed
    space(a, "Office")
    keys.at(b)
    space(b, "Office", is_private=True)
    note(a, "the pay talk", 1, "office")
    document(a, "Pay plan", 2, "office")
    board = note(a, "pay board", 2, "office")
    board.is_board = True
    a.session.commit()
    note(a, "call home", 3)
    with monkeypatch.context() as locked:
        locked.setattr(keys, "at", lambda _: vault.close())
        held = pull(b)
    assert held["error"] == "" and held["waiting"] == 3
    assert [manager.readable_content(e) for e in b.notes()] == ["call home"]
    keys.at(b)
    done = pull(b)
    assert done["error"] == "" and done["waiting"] == 0
    [sealed, wall] = [e for e in b.notes() if e.workspace_id == "office"]
    assert wall.is_private and wall.sealed_by_space
    assert sealed.is_private and sealed.sealed_by_space
    assert "the pay talk" not in lay_plain(b)
    [doc] = b.session.scalars(select(Document))
    assert doc.workspace_id == "office" and doc.sealed_by_space
    # Changed there later: still sealed here, though it is readable there.
    theirs = a.session.scalars(select(Document)).one()
    theirs.content = "the new pay plan"
    a.session.flush()
    theirs.updated_at = _at(8)
    board.content = "the pay board in May"
    a.stamp(board, 8)
    talk = of(a, "the pay talk")
    manager.update_entry(a.session, talk, content="the pay talk in May")
    a.stamp(talk, 8)
    assert pull(b)["error"] == ""
    on_disk = lay_plain(b) + str(b.session.execute(text("SELECT title, content FROM documents")).all())
    assert "pay" not in re.sub(r"mmenc1:[\w+/=]+", "", on_disk).casefold()  # by chance in a ciphertext's letters
    b.session.expire_all()
    assert (doc.content, doc.is_private, doc.sealed_by_space) == ("the new pay plan", True, True)
    assert {"the pay talk in May", "the pay board in May"} < {manager.readable_content(e) for e in b.notes()}


def test_a_move_there_never_takes_a_note_into_or_out_of_a_private_space_here(keyed):  # noqa: F811
    a, b, pull, keys = keyed
    space(a, "Office")
    space(a)
    note(a, "the pay talk", 1)
    note(a, "prune the roses", 1)
    keys.at(b)
    pull(b)
    space(b, "Office", is_private=True)
    move(b, "prune the roses", "office", 2)
    move(a, "the pay talk", "office", 4)
    move(a, "prune the roses", "garden", 4)
    assert pull(b)["error"] == ""
    assert places(b) == {"the pay talk": "default", "prune the roses": "Office"}
    assert of(b, "prune the roses").is_private


def test_the_folder_carries_spaces_and_none_a_private_note_alone_is_in(two):  # noqa: F811
    a, b, folder = two
    vault.close()
    vault.create(a.session, "a-passphrase")
    space(a)
    space(a, "Clinic")
    note(a, "prune the roses", 1, "garden")
    note(a, "test results", 2, "clinic")
    set_private(a.session, of(a, "test results"), True)
    listed = json.dumps(sync_spaces.export(a.session, sync_extras.names_for(a.session, a.dir, a.device), True))
    assert "Garden" in listed and "linic" not in listed
    settle(a, b, folder)
    assert places(b) == {"prune the roses": "Garden"} and spaces(b) == {"Garden"}
    move(a, "prune the roses", "default", 5)
    settle(a, b, folder)
    assert places(b) == {"prune the roses": "default"}

