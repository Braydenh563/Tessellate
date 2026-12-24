"""Links between notes and replies across a sync (audit c3, 2026-12-22): 121 links on one computer were none on the
other. Both ways, twice, cut off part way, over the folder, and on private notes. The pair and the keys are
`test_sync_segments.py`'s and `test_sync_carries_1222.py`'s. Times are stamped, never read off the clock.
"""

from __future__ import annotations

import json
from datetime import timedelta

import pytest
from sqlalchemy import select

from tessellate.ai import librarian, links as ai_links
from tessellate.core import crypto, vault
from tessellate.core.database import EntryLink, RelationType
from tessellate.core.database_models_more import AuditLog
from tessellate.entry import folder_sync, manager, manager_links, manager_wiki, sync_extras_apply, sync_links
from tessellate.entry.manager_private import set_private
from tessellate.repo import relation_types
from tests.test_folder_sync_q34 import note, settle, sync as run, two  # noqa: F401
from tests.test_sync_carries_1222 import keyed, lay_plain  # noqa: F401
from tests.test_sync_segments import Notebook, _at, pair  # noqa: F401


def join(book: Notebook, one: str, other: str, minute: int, **more: object) -> EntryLink:
    link = manager_links.create_link(book.session, of(book, one), of(book, other), **more)
    link.created_at = _at(minute)
    said(book, minute)
    return link


def said(book: Notebook, minute: int) -> None:
    """The newest line of the log was written at `minute`."""
    row = book.session.scalars(select(AuditLog).order_by(AuditLog.id.desc())).first()
    row.created_at = _at(minute)
    book.session.commit()


def of(book: Notebook, text: str):  # noqa: ANN201
    return next(e for e in book.notes() if manager.readable_content(e) == text)


def links(book: Notebook) -> list[tuple]:
    book.session.expire_all()
    words = {e.id: manager.readable_content(e) for e in book.notes()}
    return sorted((words[x.source_entry_id], words[x.target_entry_id], x.reason, x.link_type, x.props, x.origin, x.two_way)
                  for x in book.session.scalars(select(EntryLink)))


def only(book: Notebook) -> EntryLink:
    book.session.expire_all()
    return book.session.scalars(select(EntryLink)).one()


@pytest.fixture()
def trio(pair):  # noqa: F811
    a, b, pull, wires = pair
    for minute, words in enumerate(("lime", "plaster", "hall"), start=1):
        a.write(words, minute)
    return a, b, pull, wires


def test_links_arrive_with_everything_on_them_and_once(trio):
    a, b, pull, _ = trio
    join(a, "lime", "plaster", 4, reason="one is made of the other", link_type="supports", props={"coats": 3})
    join(a, "hall", "lime", 5, origin="wiki", reason="named")
    done = pull(b)
    assert done["error"] == "" and done["links"] == 2
    assert links(b) == links(a) and len(links(b)) == 2
    assert [x.created_at for x in b.session.scalars(select(EntryLink).order_by(EntryLink.created_at))] == [_at(4), _at(5)]
    for book in (b, a, b, a):
        again = pull(book)
        assert again["error"] == "" and again["links"] == again["applied"] == again["conflicts"] == 0
    assert len(links(a)) == len(links(b)) == 2


def test_links_made_on_both_computers_all_stay(trio):
    a, b, pull, _ = trio
    pull(b)
    join(a, "lime", "plaster", 4, reason="from A")
    join(b, "plaster", "hall", 5, reason="from B")
    join(b, "plaster", "lime", 6, reason="the same two notes, later and the other way")
    for book in (a, b, a, b):
        pull(book)
    assert links(a) == links(b) and len(links(a)) == 2
    assert ("plaster", "lime", "the same two notes, later and the other way") in [x[:3] for x in links(a)]


def test_a_change_and_a_removal_travel_and_a_link_nobody_removed_does_not_go(trio):
    a, b, pull, _ = trio
    link = join(a, "lime", "plaster", 4, reason="first")
    join(a, "lime", "hall", 4, reason="kept")
    pull(b)
    manager_links.set_link_reason(a.session, link, "second")
    said(a, 6)
    assert pull(b)["links"] == 1
    assert "second" in [x[2] for x in links(b)]
    manager_links.delete_link(b.session, next(x for x in b.session.scalars(select(EntryLink)) if x.reason == "second"))
    said(b, 8)
    assert pull(a)["links"] == 1 and [x[2] for x in links(a)] == ["kept"]
    assert pull(b)["links"] == 0 and [x[2] for x in links(b)] == ["kept"]
    # Gone with no line that says so: a notebook put back from an older backup. The link comes back.
    a.session.delete(only(a))
    a.session.commit()
    assert pull(b)["links"] == 0 and len(links(b)) == 1
    assert pull(a)["links"] == 1 and len(links(a)) == 1


def test_reasons_the_audit_rewrote_and_the_undo_that_put_them_back_both_travel(trio, monkeypatch):
    a, b, pull, _ = trio
    join(a, "lime", "plaster", 4, reason=manager_links.AUTO_REASON_TEXT)
    join(a, "lime", "hall", 4, reason="kept")
    pull(b)
    monkeypatch.setattr(librarian, "generate_link_reason", lambda *_: "both dry at the same speed")
    batch: dict = {}
    assert ai_links.audit_vague_links(a.session, None, None, batch=batch) == 1
    said(a, 6)
    assert pull(b)["links"] == 1 and links(a) == links(b)
    assert "both dry at the same speed" in [x[2] for x in links(b)]
    assert pull(a)["links"] == 0 and pull(b)["links"] == 0  # settled
    ai_links.restore_link_reasons(a.session, batch["log_id"])
    said(a, 8)
    assert pull(b)["links"] == 1 and links(a) == links(b)
    assert manager_links.AUTO_REASON_TEXT in [x[2] for x in links(b)]


def test_a_link_made_again_after_it_was_removed_is_kept(trio):
    a, b, pull, _ = trio
    link = join(a, "lime", "plaster", 4, reason="first")
    pull(b)
    manager_links.delete_link(a.session, link)
    said(a, 5)
    join(b, "lime", "hall", 6, reason="other")
    manager_links.delete_link(b.session, next(x for x in b.session.scalars(select(EntryLink)) if x.reason == "first"))
    said(b, 7)
    join(b, "lime", "plaster", 8, reason="again")
    for book in (a, b, a):
        pull(book)
    assert links(a) == links(b) and sorted(x[2] for x in links(a)) == ["again", "other"]


def test_a_name_taken_out_of_a_note_takes_its_link_on_both(pair):  # noqa: F811
    a, b, pull, _ = pair
    a.write("Lime putty", 1)
    holder = a.write("Order more [[Lime putty]]", 2)
    manager_wiki.sync_wiki_links(a.session, holder)
    pull(b)
    assert only(b).origin == "wiki"
    manager.update_entry(a.session, holder, "Order more putty")
    manager_wiki.sync_wiki_links(a.session, holder)
    a.stamp(holder, 5)
    pull(b)
    assert links(b) == []


def test_a_pull_cut_off_among_the_links_takes_the_rest_next_time(trio, monkeypatch):
    a, b, pull, _ = trio
    join(a, "lime", "plaster", 4, reason="one")
    join(a, "lime", "hall", 5, reason="two")
    monkeypatch.setattr(sync_links, "BATCH", 1)
    whole, seen = sync_links._Apply.link, []  # noqa: SLF001

    def stops(self, line):  # noqa: ANN001, ANN202
        seen.append(line)
        if len(seen) == 2:
            raise RuntimeError("the laptop lid closed")
        return whole(self, line)

    monkeypatch.setattr(sync_links._Apply, "link", stops)  # noqa: SLF001
    assert pull(b)["error"] and len(links(b)) == 1
    done = pull(b)
    assert done["error"] == "" and done["links"] == 1 and links(b) == links(a)


def test_a_reply_stays_under_its_note_and_is_not_an_edit(trio):
    a, b, pull, _ = trio
    child = of(a, "plaster")
    child.parent_id = of(a, "lime").id
    a.stamp(child, 7)
    assert pull(b)["error"] == ""
    here = of(b, "plaster")
    assert here.parent_id == of(b, "lime").id
    assert here.updated_at.replace(tzinfo=None) == _at(7).replace(tzinfo=None)
    # A loop is refused: B has the parent answering the child already.
    above = of(b, "lime")
    here.parent_id, above.parent_id = None, here.id
    b.session.commit()
    assert pull(b)["error"] == "" and of(b, "plaster").parent_id is None


def test_a_kind_of_link_a_person_added_comes_with_its_link(trio):
    a, b, pull, _ = trio
    key = relation_types.create(a.session, name="Mixed with", inverse="Mixed into", colour="#aa5500")["key"]
    relation_types.create(a.session, name="Never used")
    a.session.commit()
    join(a, "lime", "plaster", 4, reason="r", link_type=key)
    pull(b)
    [kind] = b.session.scalars(select(RelationType)).all()
    assert (kind.key, kind.name, kind.inverse, kind.colour) == (key, "Mixed with", "Mixed into", "#aa5500")
    assert only(b).link_type == key


def test_a_kind_with_the_same_name_here_is_the_same_kind(trio):
    a, b, pull, _ = trio
    key = relation_types.create(a.session, name="Mixed with", key="old_name")["key"]
    relation_types.create(b.session, name="Mixed with")
    a.session.commit()
    b.session.commit()
    join(a, "lime", "plaster", 4, reason="r", link_type=key)
    pull(b)
    assert only(b).link_type == "mixed_with"


def test_an_older_version_sends_no_links_and_nothing_here_goes(trio):
    a, b, pull, wires = trio
    pull(b)
    join(b, "lime", "plaster", 4, reason="mine")
    wire = wires[b.dir]
    whole = wire.manifest
    wire.manifest = lambda me: {k: v for k, v in whole(me).items() if k != "links"}
    done = pull(b)
    assert done["error"] == "" and done["links"] == 0 and len(links(b)) == 1
    # And an older reader is handed a manifest it still accepts: the lines and their digest are as they were.
    assert sync_extras_apply.checked(whole(b.device), a.device) is not None


@pytest.mark.parametrize("spoil", [lambda x: x["links"][0].update({"reason": "changed on the way"}),
                                   lambda x: x.update({"gone": "all"}), lambda x: x["links"][0].pop("at")])
def test_a_damaged_list_is_refused_whole(trio, spoil):
    a, b, pull, wires = trio
    join(a, "lime", "plaster", 4, reason="r")
    wire = wires[b.dir]
    whole = wire.manifest

    def spoilt(me: str) -> dict:
        answer = whole(me)
        spoil(answer["links"])
        return answer

    wire.manifest = spoilt
    assert "damaged" in pull(b)["error"] and links(b) == []


# --- private notes -------------------------------------------------------------------


def test_a_link_on_a_private_note_is_readable_there_and_in_no_file(keyed):  # noqa: F811
    a, b, sync, keys = keyed
    a.write("lime", 1)
    a.write("plaster", 2)
    assert set_private(a.session, of(a, "lime"), True)
    a.session.commit()
    join(a, "lime", "plaster", 4, reason="the locker behind the door", props={"where": "locker shelf"})
    done = sync(b)
    assert done["error"] == "" and done["links"] == 1 and done["waiting"] == 0
    assert links(b)[0][2:5] == ("the locker behind the door", None, {"where": "locker shelf"})
    assert "locker" not in lay_plain(b)
    assert sync(b)["links"] == 0


def test_a_link_that_cannot_be_opened_yet_waits_and_comes_after_the_unlock(keyed):  # noqa: F811
    a, b, sync, keys = keyed
    a.write("lime", 1)
    a.write("plaster", 2)
    sync(b)
    assert set_private(b.session, of(b, "lime"), True)
    b.session.commit()
    join(a, "lime", "plaster", 4, reason="the locker behind the door")
    real, keys.at = keys.at, lambda book: vault.close()
    done = sync(b)
    assert done["links"] == 0 and done["waiting"] >= 1 and links(b) == []
    assert "locker" not in lay_plain(b)
    keys.at = real
    assert sync(b)["links"] == 1
    assert only(b).reason == "the locker behind the door" and "locker" not in lay_plain(b)


# --- the shared folder -----------------------------------------------------------------


def _folder_join(book: Notebook, one: str, other: str, minute: int, **more: object) -> EntryLink:
    return join(book, one, other, minute, **more)


def test_the_folder_carries_links_and_nothing_about_a_private_note(two, monkeypatch):  # noqa: F811
    a, b, folder = two
    vault.set_key(crypto.new_dek())
    for minute, words in enumerate(("lime", "plaster", "hall"), start=1):
        note(a, words, minute)
    _folder_join(a, "lime", "plaster", 4, reason="open words")
    assert set_private(a.session, of(a, "hall"), True)
    a.session.commit()
    _folder_join(a, "hall", "plaster", 5, reason="the locker")
    sent = sync_links.export(a.session, a.device, folder=True)
    assert len(sent["links"]) == 1 and sent["gone"] == [] and f"{of(a, 'hall').id}\"" not in json.dumps(sent["links"])
    assert not crypto.is_encrypted(sent["links"][0]["reason"])
    run(a, folder)
    done = run(b, folder)
    assert done["error"] == "" and done["links"] == 1 and [x[:3] for x in links(b)] == [("lime", "plaster", "open words")]
    settle(a, b, folder)
    assert len(links(a)) == 2 and len(links(b)) == 1


def test_a_note_made_private_after_it_went_out_is_still_withdrawn_with_the_links_it_came_with(two):  # noqa: F811
    a, b, folder = two
    vault.set_key(crypto.new_dek())
    for minute, words in enumerate(("lime", "plaster", "hall"), start=1):
        note(a, words, minute)
    _folder_join(a, "lime", "plaster", 4, reason="open words")
    settle(a, b, folder)
    assert len(links(b)) == 1
    assert set_private(a.session, of(a, "lime"), True)
    a.session.commit()
    run(a, folder)
    done = run(b, folder)
    assert done["conflicts"] == 0 and sorted(e.content for e in b.notes()) == ["hall", "plaster"] and links(b) == []
    # A link made on B is work done there: that note stays, and says so.
    _folder_join(b, "plaster", "hall", 6, reason="mine")
    assert set_private(a.session, of(a, "hall"), True)
    a.session.commit()
    run(a, folder)
    # Sealed there, for this one process holds the key for both (`sync_here.close`).
    assert run(b, folder)["applied"] == 1 and len(links(b)) == 1 and of(b, "hall").is_private


def test_a_large_notebook_exports_its_links_in_a_few_reads(trio):
    a, *_ = trio
    from sqlalchemy import event

    ends = of(a, "lime").id, of(a, "plaster").id, of(a, "hall").id
    a.session.add_all(EntryLink(source_entry_id=ends[i % 3], target_entry_id=ends[(i + 1) % 3],
                                created_at=_at(1) + timedelta(seconds=i)) for i in range(50))
    a.session.commit()
    asked = []
    event.listen(a.session.get_bind(), "before_cursor_execute", lambda *args: asked.append(args[2]))
    sync_links.export(a.session, a.device)
    assert len(asked) <= 6
    assert folder_sync.FORMAT == "tessellate-sync"
