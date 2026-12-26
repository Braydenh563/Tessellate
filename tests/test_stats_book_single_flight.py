"""L-general-5706: two statistics reads asking at once build one book, not two side by side."""

from __future__ import annotations

import threading
from datetime import UTC, datetime

from tessellate.ai import stats_book
from tessellate.core import deps


def test_two_reads_at_once_build_one_book(client, monkeypatch):
    posted = client.post("/entries", json={"content": "Golf on Monday", "category": "Health"})
    assert posted.status_code == 201
    stats_book._BOOKS.clear()
    building, release, built = threading.Event(), threading.Event(), []
    real = stats_book.Book

    def slow(session, now):
        built.append(1)
        building.set()
        release.wait(5)
        return real(session, now)

    monkeypatch.setattr(stats_book, "Book", slow)
    now = datetime(2026, 1, 5, 12, tzinfo=UTC)
    got = []

    def read():
        with deps.get_db().session() as session:
            got.append(stats_book.book(session, now))

    first, second = threading.Thread(target=read), threading.Thread(target=read)
    first.start()
    assert building.wait(5)
    second.start()
    second.join(0.2)
    release.set()
    first.join(10)
    second.join(10)
    assert len(built) == 1 and len(got) == 2 and got[0] is got[1]
