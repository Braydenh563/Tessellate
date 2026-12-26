"""Saved links across a sync (L-general-3191, 2026-12-22): none of them travelled. The pairs are
`test_sync_segments.py`'s, `test_sync_carries_1222.py`'s (with keys) and `test_folder_sync_q34.py`'s. Times are fixed."""

from __future__ import annotations

import json

import pytest
from sqlalchemy import select, text

from tessellate.core import crypto, vault
from tessellate.api import routes_spaces
from tessellate.core.database import Bookmark, Document, DocumentBookmark, Entry, EntryBookmark, Space
from tessellate.core.database_models_more import AuditLog
from tessellate.entry import manager_purge, sync_extras, sync_left
from tessellate.entry.bin import purge_document
from tessellate.entry.manager_private import set_private
from tessellate.repo import bookmarks as repo
from tessellate.entry import kept_bin
from tests.test_folder_sync_q34 import settle, two  # noqa: F401
from tests.test_sync_carries_1222 import keyed  # noqa: F401
from tests.test_sync_segments import Link, Notebook, _at, pair  # noqa: F401

SITE = "https://example.org/"


def at(book: Notebook, minute: int) -> None:
    """The last line in the log happened then."""
    row = book.session.scalars(select(AuditLog).order_by(AuditLog.id.desc())).first()
    row.created_at = _at(minute)
    book.session.commit()


def save(book: Notebook, page: str, minute: int = 1, **more: object) -> Bookmark:
    row, _twin = repo.create(book.session, url=SITE + page, **{"title": page.title(), **more})
    row.created_at = _at(minute)
    at(book, minute)
    return row


def rows(book: Notebook) -> list[Bookmark]:
    book.session.expire_all()
    return list(book.session.scalars(select(Bookmark).order_by(Bookmark.id)))


def titles(book: Notebook) -> list[str]:
    return sorted(r.title for r in rows(book))


def edit(book: Notebook, title: str, minute: int, /, **change: object) -> None:
    repo.update(book.session, next(r.id for r in rows(book) if r.title == title), **change)
    at(book, minute)


def drop(book: Notebook, title: str, minute: int | None = None) -> None:
    repo.delete(book.session, next(r.id for r in rows(book) if r.title == title))
    book.session.commit()
    if minute is not None:
        at(book, minute)


def binned(book: Notebook) -> list[str]:
    return sorted(r.title for r in kept_bin.binned(book.session, "bookmark"))


def test_a_saved_link_arrives_whole_without_the_fetched_page_and_a_second_pull_changes_nothing(pair):  # noqa: F811
    a, b, pull, _ = pair
    row = save(a, "seeds", note="Order in March", group_name="Garden/Shops", tags=["seeds", "spring"], pinned=True,
               is_read=True, icon="ph:star", color="green")
    row.excerpt, row.page_text, row.favicon = "Seeds by post.", "The whole page", "data:image/png;base64,AAAA"
    a.session.commit()
    assert pull(b)["applied"] == 1
    mine, here = rows(a)[0], rows(b)[0]
    for name in ("url", "title", "note", "group_name", "tags", "pinned", "is_read", "icon", "color", "excerpt", "created_at"):
        assert getattr(here, name) == getattr(mine, name), name
    assert (here.page_text or "", here.favicon or "") == ("", "")
    assert "The whole page" not in json.dumps(sync_extras.manifest(a.session, a.dir, a.device))
    assert (pull(b)["applied"], pull(a)["applied"], len(rows(a)), len(rows(b))) == (0, 0, 1, 1)
    assert rows(a)[0].page_text == "The whole page"


def test_an_edit_travels_back_and_a_new_address_drops_what_was_fetched_from_the_old(pair):  # noqa: F811
    a, b, pull, _ = pair
    row = save(a, "seeds", 30)
    row.page_text, row.favicon = "The whole page", "data:image/png;base64,AAAA"
    a.session.commit()
    pull(b)
    edit(b, "Seeds", 5, note="Closed on Mondays")  # B's clock is behind
    pull(a)
    assert (rows(a)[0].note, rows(a)[0].page_text) == ("Closed on Mondays", "The whole page")
    edit(b, "Seeds", 6, url=SITE + "bulbs")
    pull(a)
    assert (rows(a)[0].url, rows(a)[0].page_text, rows(a)[0].favicon) == (SITE + "bulbs", "", "")


def test_changed_on_both_the_later_stands_on_both(pair):  # noqa: F811
    a, b, pull, _ = pair
    save(a, "seeds")
    pull(b), pull(a)
    edit(a, "Seeds", 20, title="Seed shop")
    edit(b, "Seeds", 10, title="Seed merchant")
    assert pull(a)["conflicts"] == 1
    assert pull(b)["conflicts"] == 1
    assert titles(a) == titles(b) == ["Seed shop"]
    assert any("Seed merchant" in (d or "") for d in b.session.scalars(select(AuditLog.detail)))


@pytest.mark.parametrize("both_read", [True, False])
def test_one_deleted_on_either_goes_from_both_and_one_changed_since_is_kept(pair, both_read):  # noqa: F811
    a, b, pull, _ = pair
    save(a, "seeds"), save(a, "bulbs"), save(b, "roses")
    pull(b)
    if both_read:
        pull(a)
    #: A delete is a change of the row since it has a bin (L-general-3330): the later of two changes stands, on both,
    #: where a deleted one used to stay away for good on the computer that deleted it.
    drop(b, "Seeds", 20), drop(b, "Bulbs", 20)
    edit(a, "Bulbs", 40, note="Half price")
    for _ in range(2):
        pull(a), pull(b)
    for book in (a, b):
        assert titles(book) == ["Bulbs", "Roses"]


def test_the_bin_travels_with_a_restore_and_a_delete_for_good(pair):  # noqa: F811
    a, b, pull, _ = pair
    save(a, "seeds")
    pull(b)
    drop(a, "Seeds", 20)
    pull(b)
    assert titles(b) == [] and binned(b) == ["Seeds"]
    repo.restore(b.session, kept_bin.binned(b.session, "bookmark")[0])
    b.session.commit()
    at(b, 30)
    pull(a)
    assert titles(a) == ["Seeds"] and binned(a) == []
    drop(a, "Seeds", 40)
    pull(b)
    repo.purge(a.session, kept_bin.binned(a.session, "bookmark")[0])
    a.session.commit()
    for _ in range(2):
        pull(b), pull(a)
    for book in (a, b):
        assert titles(book) == binned(book) == []


def test_one_missing_without_a_word_is_not_removed_here(pair):  # noqa: F811
    a, b, pull, _ = pair
    save(a, "seeds")
    pull(b)
    a.session.execute(text("DELETE FROM bookmarks"))
    a.session.commit()
    pull(b)
    assert titles(b) == ["Seeds"]


def test_the_same_link_saved_on_both_is_one_and_one_with_other_words_keeps_both(pair):  # noqa: F811
    a, b, pull, _ = pair
    save(a, "seeds"), save(b, "seeds")
    save(a, "bulbs", note="Mine"), save(b, "bulbs", note="Yours")
    for _ in range(2):
        pull(b), pull(a)
    for book in (a, b):
        assert sorted((r.title, r.note) for r in rows(book)) == [("Bulbs", "Mine"), ("Bulbs", "Yours"), ("Seeds", "")]


def test_an_address_the_app_would_refuse_is_never_stored(pair):  # noqa: F811
    a, b, pull, _ = pair
    save(a, "seeds")
    a.session.execute(text("UPDATE bookmarks SET url = 'javascript:alert(1)'"))
    a.session.commit()
    save(a, "bulbs", icon="ph:star")
    a.session.execute(text("UPDATE bookmarks SET icon = '<img src=x>' WHERE title = 'Bulbs'"))
    a.session.commit()
    assert pull(b)["error"] == ""
    assert [(r.title, r.icon) for r in rows(b)] == [("Bulbs", "")]


def _private(book: Notebook) -> None:
    book.session.add(Space(id="hidden", name="Clinic", icon="ph-lock", is_private=True))
    book.session.commit()
    row = save(book, "biopsy", note="Biopsy results", group_name="Ordinary")
    row.workspace_id = "hidden"
    book.session.commit()
    row.title, row.url, row.note = "Biopsy again", SITE + "biopsy2", "Biopsy results again"
    book.session.commit()
    save(book, "seeds")


def test_a_link_in_a_private_space_never_leaves_and_is_counted(keyed):  # noqa: F811
    a, b, sync, keys = keyed
    _private(a)
    sent = json.dumps(sync_extras.manifest(a.session, a.dir, a.device))
    assert "Seeds" in sent and "iopsy" not in sent and "Clinic" not in sent
    assert sync_left.said(a.session, "network") == "Stayed on this computer: 1 private saved link."
    sync(b)
    assert titles(b) == ["Seeds"]


def test_the_folder_carries_the_ordinary_ones_only(two):  # noqa: F811
    a, b, folder = two
    vault.set_key(crypto.new_dek())
    _private(a)
    settle(a, b, folder)
    assert titles(b) == ["Seeds"]


def test_only_an_edit_is_said_in_the_log_not_that_a_link_was_opened(session):
    row, _ = repo.create(session, url=SITE, title="Seeds")
    repo.update(session, row.id, is_read=True)
    repo.update(session, row.id, note="Order in March")
    session.flush()
    actions = session.scalars(select(AuditLog.action).where(AuditLog.entity_type == "bookmark")).all()
    assert sorted(actions) == ["created", "edited"]


def test_read_there_and_marked_unread_here_ends_the_same_on_both(pair):  # noqa: F811
    a, b, pull, _ = pair
    save(a, "seeds")
    pull(b), pull(a)
    for minute, read in ((10, True), (20, False), (30, True), (40, False)):
        book, other = (b, a) if read else (a, b)
        edit(book, "Seeds", minute, is_read=read)
        pull(other)
        assert [r.is_read for r in rows(a) + rows(b)] == [read, read], minute


@pytest.mark.parametrize("on", ["note", "document"])
@pytest.mark.parametrize("purged", [False, True])
def test_a_link_on_a_private_item_never_leaves_nor_when_that_item_is_deleted_for_good(pair, on, purged):  # noqa: F811
    a, b, pull, _ = pair
    vault.set_key(crypto.new_dek())
    row = save(a, "clinic")
    if on == "note":
        owner = a.write("The results", 1)
        repo.attach_to_entry(a.session, owner.id, row.id)
        set_private(a.session, owner, True)
    else:
        owner = Document(title="Will", content="words", is_private=True)
        a.session.add(owner)
        a.session.flush()
        a.session.add(DocumentBookmark(document_id=owner.id, bookmark_id=row.id))
    a.session.commit()
    if purged and on == "note":
        manager_purge.purge_entries(a.session, [owner], a.dir / "uploads")
    elif purged:
        purge_document(a.session, owner)
    a.session.commit()
    for folder in (False, True):
        assert "linic" not in json.dumps(sync_extras.manifest(a.session, a.dir, a.device, folder=folder))
    assert sync_left.said(a.session, "network") == "Stayed on this computer: 1 private saved link."
    pull(b)
    assert rows(b) == []


def test_one_deleted_here_does_not_come_back_by_way_of_a_third_computer(pair, tmp_path):  # noqa: F811
    a, b, pull, links = pair
    c = Notebook(tmp_path, "c")
    save(a, "seeds")
    pull(b)
    links[c.dir] = Link(a)
    pull(c)
    drop(b, "Seeds")
    links[b.dir] = Link(c)
    pull(b)
    assert rows(b) == []
    links[a.dir] = links[c.dir] = Link(b)
    pull(a), pull(c)
    assert rows(a) == rows(c) == []
    c.session.close()


def test_a_link_on_a_note_of_a_private_space_stays_home_when_the_space_is_deleted(session):
    session.add(Space(id="hidden", name="Clinic", icon="ph-lock", is_private=True))
    row, _ = repo.create(session, url=SITE + "clinic", title="Clinic")
    note = Entry(content="The results", workspace_id="hidden", is_private=True)
    session.add(note)
    session.flush()
    session.add(EntryBookmark(entry_id=note.id, bookmark_id=row.id))
    session.commit()
    vault.set_key(crypto.new_dek())
    routes_spaces.purge_space_contents(session, "hidden")
    session.commit()
    vault.close()
    assert sync_left.said(session, "network") == "Stayed on this computer: 1 private saved link."
