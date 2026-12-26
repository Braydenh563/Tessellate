"""What a synced note keeps on the other computer (audit c3, 2026-12-22): its privacy, its dates, where it came
from, and that opening it is not an edit. The pair is `tests/test_sync_segments.py`'s, over the fake LAN link;
`share_keys` gives each its own data key and the other's, as pairing does. Links are `test_sync_links_1222.py`.
"""

from __future__ import annotations

import base64
import json
from datetime import datetime

import pytest
from sqlalchemy import select, text

from tessellate.core import crypto, sealed_files, sync_state, vault
from tessellate.core.database import Attachment, Entry, EntryRevision
from tessellate.entry import folder_sync, manager, manager_text, provenance, sync_extras, sync_segments
from tessellate.entry.manager_private import set_private
from tests.test_folder_sync_q34 import PASS, two  # noqa: F401  # the shared-folder pair
from tests.test_sync_segments import Link, Notebook, _at, pair  # noqa: F401  # the fixture

SECRET = "The locker code is seven one three"


class Keys:
    """Each computer's own data key, and the other's wrapped under it (decision 12)."""

    def __init__(self, a: Notebook, b: Notebook) -> None:
        self.own = {a.dir: crypto.new_dek(), b.dir: crypto.new_dek()}
        for book, other in ((a, b), (b, a)):
            raw = base64.b64encode(self.own[other.dir]).decode()
            sync_state.save_link(book.dir, host="127.0.0.1", port=1, peer_key=crypto.encrypt(self.own[book.dir], raw))

    def at(self, book: Notebook) -> None:
        """Sit down at `book`: the one vault this process has holds that notebook's key."""
        vault.set_key(self.own[book.dir])


def lay_plain(book: Notebook) -> str:
    """Every stored word of the notebook as the file holds it: contents, tags, History, the log, link reasons."""
    book.session.commit()
    found = []
    for table in ("entries", "entry_revisions", "audit_log", "entry_links"):
        found += [str(tuple(row)) for row in book.session.execute(text(f"SELECT * FROM {table}"))]  # noqa: S608
    return "\n".join(found)


def read(book: Notebook, entry: Entry) -> str:
    return manager_text.readable_content(entry)


@pytest.fixture()
def keyed(pair, monkeypatch):  # noqa: F811
    a, b, pull, links = pair
    keys = Keys(a, b)

    def at_home(link: Link) -> None:
        """The other computer answers a pass, which holds no key: its sealed columns read as locked there."""
        for name in ("fetch", "manifest", "items"):
            real = getattr(link, name)

            def answer(*args, real=real):  # noqa: ANN002, ANN001, ANN202
                held = vault.key()
                vault.close()
                try:
                    link.source.session.expire_all()
                    return real(*args)
                finally:
                    link.source.session.expire_all()
                    if held is not None:
                        vault.set_key(held)

            monkeypatch.setattr(link, name, answer)

    for link in links.values():
        at_home(link)

    def sync(into: Notebook) -> dict:
        keys.at(into)
        return pull(into)

    keys.at(a)
    return a, b, sync, keys


def _versions(book: Notebook) -> list[str]:
    return list(book.session.scalars(select(EntryRevision.content)))


# --- privacy -------------------------------------------------------------------


def test_private_here_then_sync_writes_nothing_in_the_clear_and_is_no_conflict(keyed):
    a, b, sync, keys = keyed
    a.write(SECRET, 1)
    sync(b)
    [copy] = b.notes()
    assert set_private(b.session, copy, True)
    b.session.commit()
    done = sync(b)
    assert done["error"] == "" and done["conflicts"] == 0
    a.stamp(a.notes()[0], 1)
    manager.log_action(a.session, "dated", "entry", a.notes()[0].id)  # A's plain copy is sent once more
    a.session.commit()
    done = sync(b)
    [copy] = b.notes()
    assert done["conflicts"] == 0 and copy.is_private and read(b, copy) == SECRET
    assert "locker" not in lay_plain(b)


def test_private_here_stays_private_when_the_other_computer_edits_its_plain_copy_later(keyed):
    a, b, sync, keys = keyed
    note = a.write(SECRET, 1)
    sync(b)
    [copy] = b.notes()
    assert set_private(b.session, copy, True)
    b.stamp(copy, 2)
    keys.at(a)
    manager.update_entry(a.session, note, SECRET + ", then hash")
    a.stamp(note, 3)
    done = sync(b)
    [copy] = b.notes()
    assert done["applied"] == 1 and copy.is_private and read(b, copy) == SECRET + ", then hash"
    assert "locker" not in lay_plain(b)
    done = sync(a)
    [there] = a.notes()
    assert there.is_private and read(a, there) == SECRET + ", then hash" and done["conflicts"] == 0
    assert "locker" not in lay_plain(a)
    assert sync(b)["applied"] == sync(a)["applied"] == 0


def test_a_note_made_private_there_leaves_no_plain_word_here(keyed):
    """The other way round: this copy has History in the clear from before."""
    a, b, sync, keys = keyed
    note = a.write(SECRET, 1)
    sync(b)
    keys.at(a)
    manager.update_entry(a.session, note, SECRET + ", then hash")
    a.stamp(note, 2)
    sync(b)
    assert SECRET in _versions(b)
    keys.at(a)
    assert set_private(a.session, note, True)
    a.stamp(note, 3)
    done = sync(b)
    [copy] = b.notes()
    assert done["applied"] == 1 and done["conflicts"] == 0
    assert copy.is_private and read(b, copy) == SECRET + ", then hash"
    assert "locker" not in lay_plain(b)
    assert sync(b)["applied"] == 0


def test_a_note_made_readable_there_again_is_readable_here(keyed):
    a, b, sync, keys = keyed
    note = a.write(SECRET, 1)
    assert set_private(a.session, note, True)
    a.stamp(note, 2)
    sync(b)
    assert b.notes()[0].is_private
    keys.at(a)
    assert set_private(a.session, note, False)
    a.stamp(note, 3)
    done = sync(b)
    [copy] = b.notes()
    assert done["applied"] == 1 and not copy.is_private and copy.content == SECRET


def test_words_that_lose_to_a_private_note_are_kept_sealed(keyed):
    a, b, sync, keys = keyed
    note = a.write(SECRET, 1)
    sync(b)
    [copy] = b.notes()
    assert set_private(b.session, copy, True)
    manager.update_entry(b.session, copy, SECRET + " on B")
    b.stamp(copy, 5)
    keys.at(a)
    manager.update_entry(a.session, note, SECRET + " on A")
    a.stamp(note, 3)
    done = sync(b)
    [copy] = b.notes()
    assert done["conflicts"] == 1 and read(b, copy) == SECRET + " on B"
    assert SECRET + " on A" in [crypto.decrypt(vault.key(), v) for v in _versions(b)]
    assert "locker" not in lay_plain(b)


def test_a_private_notes_tags_travel_and_come_back_changed(keyed):
    a, b, sync, keys = keyed
    note = manager.create_entry(a.session, SECRET, "Home", ["keepsafe"])
    assert set_private(a.session, note, True)
    a.stamp(note, 2)
    sync(b)
    [copy] = b.notes()
    assert manager.tags_from_json(copy.tags) == ["keepsafe"] and "keepsafe" not in lay_plain(b)
    copy.tags = json.dumps(["keepsafe", "gym"])
    manager.log_action(b.session, "edited", "entry", copy.id)
    b.stamp(copy, 4)
    assert sync(a)["applied"] == 1
    assert manager.tags_from_json(a.notes()[0].tags) == ["keepsafe", "gym"]
    assert sync(b)["applied"] == sync(a)["applied"] == 0


def test_a_locked_notebook_waits_and_takes_the_note_once_it_is_unlocked(keyed):
    a, b, sync, keys = keyed
    note = a.write(SECRET, 1)
    sync(b)
    [copy] = b.notes()
    assert set_private(b.session, copy, True)
    b.stamp(copy, 2)
    keys.at(a)
    manager.update_entry(a.session, note, SECRET + ", then hash")
    a.stamp(note, 3)
    a.write("An ordinary note", 4)
    vault.close()
    from tessellate.entry import sync_pull

    first = sync_pull.pull_from(b.session, b.dir, _link(a), "network")
    assert first["error"] == "" and first["waiting"] == 1 and first["applied"] == 1
    assert "locker" not in lay_plain(b)
    again = sync_pull.pull_from(b.session, b.dir, _link(a), "network")
    assert again["applied"] == 0 and again["waiting"] == 1 and again["conflicts"] == 0
    keys.at(b)
    done = sync_pull.pull_from(b.session, b.dir, _link(a), "network")
    copy = next(e for e in b.notes() if e.is_private)
    assert done["waiting"] == 0 and done["applied"] == 1 and read(b, copy) == SECRET + ", then hash"
    assert sync_pull.pull_from(b.session, b.dir, _link(a), "network")["applied"] == 0


def _link(source: Notebook):  # noqa: ANN202
    return Link(source)


def test_the_folder_never_opens_a_note_made_private_here(two):  # noqa: F811
    a, b, folder = two
    note = a.write(SECRET, 1)

    def run(book: Notebook) -> dict:
        book.session.expire_all()
        return folder_sync.run(book.session, book.dir, str(folder), PASS)

    run(a), run(b)
    vault.set_key(crypto.new_dek())
    [copy] = b.notes()
    assert set_private(b.session, copy, True)
    b.stamp(copy, 2)
    manager.update_entry(a.session, note, SECRET + ", then hash")
    a.stamp(note, 3)
    run(a)
    got = run(b)
    [copy] = b.notes()
    assert got["error"] == "" and copy.is_private and read(b, copy) == SECRET + ", then hash"
    assert "locker" not in lay_plain(b)


# --- dates, sources, drafts ----------------------------------------------------


def _dress(book: Notebook, entry: Entry) -> None:
    entry.created_at = datetime(2024, 3, 5, 9, 30)
    entry.edited_at = datetime(2024, 3, 6, 10, 0)
    entry.source_url, entry.source_title = "https://example.org/lime", "Lime plaster basics"
    entry.source_path = "clips/lime.md"
    entry.user_filed = entry.pinned_context = True
    book.session.commit()  # by itself: a time set to what it was, beside a change, is moved by the column
    book.stamp(entry, 1)


def _facts(entry: Entry) -> tuple:
    def plain(value):  # noqa: ANN001, ANN202
        return value.replace(tzinfo=None) if value else None

    return (plain(entry.created_at), plain(entry.edited_at), entry.source_url, entry.source_title, entry.source_path,
            bool(entry.user_filed), bool(entry.pinned_context), bool(entry.is_draft))


def test_a_note_keeps_its_day_and_where_it_came_from(pair):  # noqa: F811
    a, b, pull, _ = pair
    clip = a.write("Lime plaster needs three coats", 1)
    _dress(a, clip)
    draft = a.write("Half a thought", 2)
    draft.is_draft = True
    a.stamp(draft, 2)
    assert pull(b)["applied"] == 2
    got = {e.content: e for e in b.notes()}
    assert _facts(got["Lime plaster needs three coats"]) == _facts(clip)
    assert got["Half a thought"].is_draft
    assert manager.came_from_outside(got["Lime plaster needs three coats"])
    copy = got["Lime plaster needs three coats"]
    assert provenance.source_kind(copy.source_url, copy.source_path)[0] == "url"
    assert {e.content: e.updated_at.replace(tzinfo=None) for e in b.notes()} == {
        e.content: e.updated_at.replace(tzinfo=None) for e in a.notes()}
    again = pull(b)
    assert again["applied"] == again["conflicts"] == 0


def _forget_facts(book: Notebook, entry: Entry, minute: int) -> None:
    """The row as a version before this one left it: made the day it arrived, from nowhere, not a draft."""
    entry.created_at, entry.edited_at = datetime(2026, 11, 20, 8, 0), None
    entry.source_url = entry.source_title = None
    entry.source_path, entry.is_draft, entry.user_filed, entry.pinned_context = "", False, False, False
    book.session.commit()
    book.stamp(entry, minute)


def _older_peer_record(book: Notebook, peer: str) -> None:
    state = json.loads((book.dir / sync_state.FILE_NAME).read_text())
    state["peers"][peer].pop("carries", None)
    (book.dir / sync_state.FILE_NAME).write_text(json.dumps(state))


def test_notes_synced_before_this_version_get_their_day_and_source_back_once(pair):  # noqa: F811
    a, b, pull, links = pair
    clip = a.write("Lime plaster needs three coats", 1)
    _dress(a, clip)
    draft = a.write("Half a thought", 1)
    draft.is_draft = True
    a.stamp(draft, 1)
    pull(b)
    for copy in b.notes():
        _forget_facts(b, copy, 1)
    _older_peer_record(b, a.device)
    done = pull(b)
    got = {e.content: e for e in b.notes()}
    assert done["error"] == "" and done["conflicts"] == 0
    assert _facts(got["Lime plaster needs three coats"]) == _facts(clip) and got["Half a thought"].is_draft
    assert _versions(b) == []
    seen = links[b.dir].fetches
    pull(b)
    assert links[b.dir].fetches == seen + 1 and sync_state.peer(b.dir, a.device)["cursor"] > 0
    # and the repaired day never travels back over the true one
    pull(a)
    assert _facts(a.notes()[0]) == _facts(clip)


def test_a_repair_cut_off_part_way_starts_again(pair, monkeypatch):  # noqa: F811
    a, b, pull, _ = pair
    for minute, words in enumerate(("one", "two", "three"), start=1):
        _dress(a, a.write(words, minute))
    pull(b)
    for copy in b.notes():
        _forget_facts(b, copy, 1)
    _older_peer_record(b, a.device)
    real, calls = sync_segments._apply_one, []

    def crash(*args):  # noqa: ANN002, ANN202
        calls.append(1)
        if len(calls) == 2:
            raise RuntimeError("power cut")
        return real(*args)

    monkeypatch.setattr(sync_segments, "_apply_one", crash)
    assert pull(b)["error"]
    monkeypatch.setattr(sync_segments, "_apply_one", real)
    assert pull(b)["error"] == ""
    assert [e.source_url for e in b.notes()] == ["https://example.org/lime"] * 3


def test_a_peer_on_an_older_version_changes_none_of_it(pair, monkeypatch):  # noqa: F811
    a, b, pull, _ = pair
    clip = a.write("Lime plaster needs three coats", 1)
    _dress(a, clip)
    pull(b)
    old = {"sid", "content", "tags", "category", "space", "is_private", "is_deleted", "deleted_at", "archived_at",
           "updated_at", "pinned", "colour"}
    real = sync_segments.note_state
    monkeypatch.setattr(sync_segments, "note_state",
                        lambda *args, **kw: {k: v for k, v in real(*args, **kw).items() if k in old})
    manager.update_entry(a.session, clip, "Lime plaster needs two coats")
    a.stamp(clip, 3)
    done = pull(b)
    assert done["applied"] == 1 and done["conflicts"] == 0
    [copy] = b.notes()
    assert copy.content == "Lime plaster needs two coats" and _facts(copy)[2:] == _facts(clip)[2:]


# --- opening is not editing ------------------------------------------------------


def test_opening_a_note_does_not_beat_an_edit_made_on_the_other_computer(pair):  # noqa: F811
    a, b, pull, _ = pair
    note = a.write("First wording", 1)
    pull(b)
    [copy] = b.notes()
    manager.update_entry(a.session, note, "Second wording")
    a.stamp(note, 3)
    was = copy.updated_at
    copy.access_count += 1  # what opening it does (routes_entries.get_entry), later than A's edit
    copy.last_opened_at = _at(9)
    b.session.commit()
    b.session.refresh(copy)
    assert copy.updated_at == was
    assert pull(b)["applied"] == 1 and b.texts() == ["Second wording"]


# --- a private note's file -------------------------------------------------------


def _private_note_with_file(book: Notebook, keys, sealed: bool):  # noqa: ANN001, ANN202
    note = book.write("Results", 1)
    uploads = book.dir / "uploads"
    uploads.mkdir(exist_ok=True)
    data = b"\x89PNG fake bytes"
    if sealed:
        sealed_files.append(uploads / "x.bin", data, sealed=True)
    else:
        (uploads / "x.bin").write_bytes(data)
    assert set_private(book.session, note, True)
    book.session.add(Attachment(entry_id=note.id, filename="biopsy.png", stored_name="x.bin", mime="image/png", size=len(data)))
    book.session.commit()
    return note


@pytest.mark.parametrize("sealed", [True, False])
def test_a_private_notes_file_name_never_leaves_in_plain_text(keyed, sealed):
    """L-general-3173: asked while the vault is open, which a request over the network can be."""
    a, b, sync, keys = keyed
    _private_note_with_file(a, keys, sealed)
    keys.at(a)
    listed = sync_extras.manifest(a.session, a.dir, a.device)
    [sid] = [x["sid"] for x in listed["items"] if x["kind"] == "file"]
    sent = sync_extras.items(a.session, a.dir, a.device, "file", [sid])
    assert "biopsy" not in json.dumps([listed, sent])
    assert len(sent) == (0 if sealed else 1)
    done = sync(b)
    assert done["error"] == "" and done["waiting"] == 0  # one that stays home is not one that waits for a key
    assert [x.filename for x in b.session.scalars(select(Attachment))] == ([] if sealed else ["biopsy.png"])
    assert "biopsy" not in str(b.session.execute(text("SELECT * FROM attachments")).all())


def test_a_sealed_file_name_waits_for_both_keys(keyed):
    a, b, sync, keys = keyed
    note = a.write("Results", 1)
    sync(b)
    keys.at(a)
    _private_note_with_file(a, keys, sealed=False)
    a.session.scalars(select(Attachment)).one().entry_id = note.id
    assert set_private(a.session, note, True)
    a.session.commit()
    sync_state.save_link(b.dir, host="127.0.0.1", port=1, peer_key="")  # paired before the keys were shared
    assert sync(b)["error"] == ""
    assert b.session.scalars(select(Attachment)).all() == []
