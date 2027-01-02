"""Reminders and saved links that become private after a share (LEDGER L-general-3380), one deleted for good (3383), what a
saved link is attached to (3382) and a move back by a computer whose clock is behind (3384)."""

from __future__ import annotations

from sqlalchemy import select

from tests.test_folder_sync_q34 import settle, two  # noqa: F401
from tests.test_sync_carries_1222 import keyed  # noqa: F401
from tests.test_sync_private_moves_1222 import lay, shut_away
from tests.test_sync_reminders_1222 import remind, rows as reminders
from tests.test_sync_segments import pair  # noqa: F401
from tests.test_sync_spaces_1222 import document, move, note, places, space
from tests.test_sync_bookmarks_1222 import edit as edit_link, save, titles
from tessellate.core import crypto, vault
from tessellate.core.database import DocumentBookmark, EntryBookmark
from tessellate.entry import manager, moving, moving_things, private_space
from tessellate.repo import bookmarks, reminders as repo


def test_a_reminder_and_a_link_shut_away_leave_the_other_computer_and_come_back(keyed):  # noqa: F811
    a, b, sync, keys = keyed
    about = note(a, "the note", 1)
    remind(a, "locker 4417km", entry_id=about.id), remind(a, "alone 4417km")
    link = save(a, "https://example.org/4417km", title="4417km")
    sync(b)
    assert len(reminders(b)) == 2 and len(titles(b)) == 1
    keys.at(a)
    shut_away(a, about)
    moving_things.to_space(a.session, "vault", "bookmark", [link.id])
    alone = next(r for r in reminders(a) if r.text.startswith("alone"))
    moving_things.to_space(a.session, "vault", "reminder", [alone.id])
    a.session.commit()
    done = sync(b)
    assert done["error"] == "" and "4417km" not in lay(b)
    sync(a), sync(b)
    assert len(reminders(a)) == 2 and len(titles(a)) == 1, "given up there, it is not deleted here"
    keys.at(a)
    a.session.expire_all()  # read just now with B's key held
    moving.to_space(a.session, "default", [about.id])
    private_space.after_leaving(a.session, [about.id], keep_private=False)
    moving_things.to_space(a.session, "default", "bookmark", [link.id])
    a.session.commit()
    sync(b), sync(b)
    assert [r.text for r in reminders(b)] == ["locker 4417km"] and titles(b) == ["4417km"]


def test_the_other_computers_own_reminder_goes_too_and_returns(keyed):  # noqa: F811
    a, b, sync, keys = keyed
    remind(b, "locker 4417km")
    sync(a), sync(b)
    keys.at(a)
    space(a, "Vault", is_private=True)
    [row] = reminders(a)
    moving_things.to_space(a.session, "vault", "reminder", [row.id])
    a.session.commit()
    sync(b)
    assert reminders(b) == [] and "4417km" not in lay(b)
    sync(a)
    keys.at(a)
    moving_things.to_space(a.session, "default", "reminder", [row.id])
    a.session.commit()
    for _ in range(2):
        sync(b), sync(a)
    assert [r.text for r in reminders(b)] == [r.text for r in reminders(a)] == ["locker 4417km"]


def test_a_link_changed_there_since_stays_and_says_so_once(keyed):  # noqa: F811
    a, b, sync, keys = keyed
    link = save(a, "https://example.org/x", title="One")
    sync(b)
    edit_link(b, "One", 9, title="Mine now")
    keys.at(a)
    space(a, "Vault", is_private=True)
    moving_things.to_space(a.session, "vault", "bookmark", [link.id])
    a.session.commit()
    assert sync(b)["conflicts"] == 1 and titles(b) == ["Mine now"]
    assert sync(b)["conflicts"] == 0


def test_through_a_folder_too(two):  # noqa: F811
    a, b, folder = two
    link = save(a, "https://example.org/4417km", title="4417km")
    settle(a, b, folder)
    assert titles(b) == ["4417km"]
    vault.set_key(crypto.new_dek())
    space(a, "Vault", is_private=True)
    moving_things.to_space(a.session, "vault", "bookmark", [link.id])
    a.session.commit()
    vault.close()
    settle(a, b, folder)
    assert titles(b) == [] and "4417km" not in lay(b)


def test_a_reminder_deleted_for_good_before_a_sync_goes_there_too(pair):  # noqa: F811
    a, b, pull, _ = pair
    remind(a, "Dentist"), remind(a, "Rent")
    pull(b), pull(a)
    for row in reminders(a):
        repo.move_to_bin(a.session, row)
        repo.purge(a.session, row)
    a.session.commit()
    kept = next(r for r in reminders(b) if r.text == "Rent")
    kept.text = "Rent, and the gas"
    manager.log_action(b.session, "edited", "reminder", kept.id, "changed")
    b.session.commit()
    pull(b)
    assert {r.text: bool(r.deleted_at) for r in reminders(b)} == {"Dentist": True, "Rent, and the gas": False}, "an edit beats a delete"
    repo.restore(b.session, next(r for r in reminders(b) if r.text == "Dentist"))
    b.session.commit()
    pull(b), pull(b)
    assert not any(r.deleted_at for r in reminders(b)), "taken out of the bin here, it is not binned again"


def on(book) -> tuple[int, int]:
    book.session.expire_all()
    return len(book.session.scalars(select(EntryBookmark)).all()), len(book.session.scalars(select(DocumentBookmark)).all())


def test_what_a_saved_link_is_on_travels_and_comes_off(pair):  # noqa: F811
    a, b, pull, links = pair
    about, doc, link = note(a, "the note", 1), document(a, "the page", 2), save(a, "https://example.org/x", title="One")
    bookmarks.attach_to_entry(a.session, about.id, link.id)
    bookmarks.attach_to_document(a.session, doc.id, link.id)
    a.session.commit()
    pull(b)
    assert on(b) == (1, 1)
    pull(a)
    [mine] = b.session.scalars(select(EntryBookmark))
    bookmarks.detach_from_entry(b.session, mine.entry_id, mine.bookmark_id)
    b.session.commit()
    pull(b)
    assert on(b) == (0, 1), "taken off here, it is not put back"
    pull(a)
    assert on(a) == (0, 1)
    whole = links[b.dir].manifest
    links[b.dir].manifest = lambda me: {**(m := whole(me)), "bookmark": {k: v for k, v in m["bookmark"].items() if "more" not in k}}
    pull(b)
    assert on(b) == (0, 1), "an older version says nothing of it: nothing comes off"


def test_a_move_back_counts_though_that_clock_is_behind(pair):  # noqa: F811
    a, b, pull, _ = pair
    space(a, "Garden")
    note(a, "roses", 1)
    pull(b)
    move(a, "roses", "garden", 30)
    pull(b), pull(a)
    assert places(b) == {"roses": "Garden"}
    move(b, "roses", "default", 5)
    pull(b)
    assert places(b) == {"roses": "default"}, "the next pull does not move it away again"
    pull(a)
    assert places(a) == {"roses": "default"}
    pull(b), pull(a)
    assert places(a) == places(b) == {"roses": "default"}
