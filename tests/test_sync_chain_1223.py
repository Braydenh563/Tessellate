"""L-general-5500: three computers in a chain, A to B to C. What A shuts away leaves B, and B is the only one that can
tell C, so B passes the closing on: the name and the time, nothing of what it said."""

from __future__ import annotations

import json

import pytest

from tests.test_folder_sync_q34 import settle  # noqa: F401
from tests.test_sync_private_moves_1222 import SECRET, board, lay, shut_away
from tests.test_sync_segments import Link, Notebook, pair  # noqa: F401
from tests.test_sync_spaces_1222 import document, note
from tessellate.core import vault
from tessellate.core.database import Document
from tessellate.entry import moving, moving_things, private_space, sync_extras, sync_pull, sync_segments


@pytest.fixture()
def chain(app_state, tmp_path):
    """A, B and C, and `sync(into, from)`: whoever takes holds its own key, whoever answers holds none."""
    books = [Notebook(tmp_path, name) for name in "abc"]
    held = {book.dir: (name * 32).encode()
            for book, name in zip(books, "abc", strict=True)}

    class Quiet(Link):
        def _answer(self, real, *args):  # noqa: ANN001, ANN002, ANN202
            key = vault.key()
            vault.close()
            try:
                self.source.session.expire_all()
                return real(*args)
            finally:
                self.source.session.expire_all()
                vault.set_key(key) if key is not None else None

        def fetch(self, *args):  # noqa: ANN002, ANN202
            return self._answer(super().fetch, *args)

        def manifest(self, *args):  # noqa: ANN002, ANN202
            return self._answer(super().manifest, *args)

        def items(self, *args):  # noqa: ANN002, ANN202
            return self._answer(super().items, *args)

    def sync(into: Notebook, source: Notebook, reads: int | None = None) -> dict:
        vault.set_key(held[into.dir])
        link = Quiet(source)
        link.reads = reads or link.reads
        done = sync_pull.pull_from(into.session, into.dir, link, "lan")
        assert done["error"] == ""
        return done

    def at(book: Notebook) -> None:
        vault.set_key(held[book.dir])

    at(books[0])
    yield *books, sync, at
    vault.close()
    for book in books:
        book.session.close()


@pytest.mark.parametrize("reads", [None, 2])
def test_what_one_shuts_away_is_shut_two_computers_on(chain, reads):
    a, b, c, sync, at = chain
    rows = note(a, SECRET, 1), board(a, SECRET, 2), document(a, SECRET, 3)
    sync(b, a), sync(c, b)
    assert len(c.notes()) == 2 and c.session.query(Document).count() == 1
    at(a)
    shut_away(a, *rows)
    sync(b, a)
    assert b.notes() == [] and b.session.query(Document).count() == 0
    told = json.dumps([sync_segments.export_segment(b.session, b.device, 0, c.device, 3), sync_extras.manifest(b.session, b.dir, b.device)])
    assert "4417" not in told
    sync(c, b, reads)
    assert "4417" not in lay(c)
    assert all(e.is_private for e in c.notes()) and len(c.notes()) == 2
    assert [d.is_private for d in c.session.query(Document)] == [True]
    assert sync(c, b)["applied"] == 0


def test_the_author_hears_nothing_new_and_opens_it_again_for_all(chain):
    a, b, c, sync, at = chain
    rows = [note(a, SECRET, 1), document(a, SECRET, 2)]
    sync(b, a), sync(c, b)
    at(a)
    shut_away(a, *rows)
    sync(b, a), sync(a, b)
    assert [e.is_private for e in a.notes()] == [True]
    moving.to_space(a.session, "default", [rows[0].id])
    moving_things.to_space(a.session, "default", "document", [rows[1].id])
    private_space.unseal_entry(a.session, rows[0])
    private_space.unseal_document(a.session, rows[1])
    a.session.commit()
    sync(b, a)
    assert [e.content for e in b.notes()] == [SECRET] and [d.title for d in b.session.query(Document)] == [SECRET]
    assert sync_extras._given_up(b.session, sync_extras.names_for(b.session, b.dir, b.device)) == {}
    sync(c, b)
    assert not c.notes()[0].is_private


def test_a_third_computer_that_never_had_it_makes_nothing_of_it(chain):
    a, b, c, sync, at = chain
    rows = note(a, SECRET, 1), document(a, SECRET, 2)
    sync(b, a)
    at(a)
    shut_away(a, *rows)
    sync(b, a), sync(c, b)
    assert c.notes() == [] and c.session.query(Document).count() == 0
