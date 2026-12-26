"""A board changed on both computers (it has no History), and a private link that waits for a key (LEDGER L-general-3714)."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from tests.test_sync_carries_1222 import keyed  # noqa: F401
from tests.test_sync_extras import _board
from tests.test_sync_private_moves_1222 import lay
from tests.test_sync_segments import _at, pair  # noqa: F401
from tests.test_sync_spaces_1222 import note
from tessellate.core.database import Entry, WhiteboardObject
from tessellate.entry import manager_private, private_space, sync_left


def boards(book) -> dict[str, list[float]]:
    """Each board's words and where its shapes are."""
    book.session.expire_all()
    return {service_words(b): sorted(o.x for o in book.session.scalars(select(WhiteboardObject).where(WhiteboardObject.board_id == b.id)))
            for b in book.session.scalars(select(Entry).where(Entry.is_board.is_(True), Entry.deleted_at.is_(None)))}


def service_words(entry: Entry) -> str:
    from tessellate.entry.manager import readable_content

    return readable_content(entry)


def shape(book, x: float, minute: int) -> None:
    board = next(b for b in book.session.scalars(select(Entry).where(Entry.is_board.is_(True))) if "(before" not in service_words(b))
    book.session.add(WhiteboardObject(board_id=board.id, kind="rect", data="{}", x=x, updated_at=_at(minute)))
    book.session.commit()


COPY = "Garden plan (before the other computer's version)"


@pytest.mark.parametrize("later", ["a", "b"])
def test_changed_on_both_the_version_that_gives_way_is_kept_as_a_board(pair, later):  # noqa: F811
    a, b, pull, _ = pair
    _board(a, note(a, "roses", 1), 2)
    pull(b), pull(a)
    shape(a, 111, 20 if later == "a" else 10), shape(b, 222, 10 if later == "a" else 20)
    said = 0
    for _ in range(3):
        said += pull(b)["conflicts"] and 1
        said += pull(a)["conflicts"] and 1
    won, lost = (111, 222) if later == "a" else (222, 111)
    assert boards(a) == boards(b) and set(boards(a)) == {"Garden plan", COPY}
    assert won in boards(a)["Garden plan"] and lost not in boards(a)["Garden plan"] and lost in boards(a)[COPY]
    assert said >= 1


def test_changed_on_one_only_no_copy_is_made(pair):  # noqa: F811
    a, b, pull, _ = pair
    _board(a, note(a, "roses", 1), 2)
    pull(b), pull(a)
    shape(b, 222, 9)
    pull(a), pull(b)
    assert list(boards(a)) == list(boards(b)) == ["Garden plan"]


def test_a_private_boards_kept_version_is_private_too(keyed):  # noqa: F811
    a, b, sync, keys = keyed
    row = _board(a, note(a, "roses", 1), 2)
    sync(b), sync(a)
    keys.at(b)
    mine = next(x for x in b.session.scalars(select(Entry).where(Entry.is_board.is_(True))))
    mine.content = "Locker 4417km plan"
    b.stamp(mine, 5)
    keys.at(a)
    private_space.switch(a.session, row, True)
    a.stamp(row, 30)
    a.session.commit()
    sync(b)
    keys.at(b)
    assert "Locker 4417km plan (before the other computer's version)" in boards(b)
    b.session.expire_all()
    assert all(x.is_private for x in b.session.scalars(select(Entry).where(Entry.is_board.is_(True))))
    assert "4417km" not in lay(b)


def test_a_private_link_without_the_other_key_is_said_to_wait(pair):  # noqa: F811
    from tessellate.core import crypto, vault
    from tessellate.core.database import EntryLink

    a, b, pull, _ = pair
    one, two = note(a, "one", 1), note(a, "two", 2)
    pull(b)
    vault.set_key(crypto.new_dek())
    manager_private.set_private(a.session, one, True)
    a.session.add(EntryLink(source_entry_id=one.id, target_entry_id=two.id, reason="4417km"))
    a.session.commit()
    vault.close()
    done = pull(b)
    assert done["waiting"] >= 1
    assert sync_left.held(done["waiting"], "network", False).endswith("pair again with both notebooks unlocked.")

