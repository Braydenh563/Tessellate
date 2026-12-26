"""L-general-2206: concurrent chat turns must not starve other requests (4 chats made GET /statistics 2.4 s at 1,200 notes)."""

from __future__ import annotations

import threading
import time

from tessellate.ai import personal
from tessellate.api import chat_extra, chat_loaders
from tessellate.core import concurrency
from tessellate.entry import manager


def test_retrieval_gate_lets_only_its_slots_through():
    inside = peak = 0
    lock = threading.Lock()

    @concurrency.prepping
    def work():
        nonlocal inside, peak
        with lock:
            inside += 1
            peak = max(peak, inside)
        time.sleep(0.03)
        with lock:
            inside -= 1

    threads = [threading.Thread(target=work) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert peak == concurrency.PREP_SLOTS


def test_the_newest_notes_pool_is_read_once_until_a_note_changes(session):
    manager.create_entry(session, "# One\n\nFirst note.")
    session.commit()
    reads = []
    real = chat_extra.chat_pool_repo.newest_notes_with_category
    chat_extra.chat_pool_repo.newest_notes_with_category = lambda *a, **k: (reads.append(1), real(*a, **k))[1]
    try:
        chat_loaders._POOL_MEMO.clear()
        first = chat_extra._notes(session)
        again = chat_extra._notes(session)
        assert len(reads) == 1 and first == again
        again[0]["content"] = "edited by a caller"
        assert chat_extra._notes(session)[0]["content"] != "edited by a caller"
        manager.create_entry(session, "# Two\n\nSecond note.")
        session.commit()
        assert len(chat_extra._notes(session)) == 2 and len(reads) == 2
    finally:
        chat_extra.chat_pool_repo.newest_notes_with_category = real


def test_personal_notes_memo_follows_writes_and_is_not_shared(session):
    manager.create_entry(session, "# One\n\nI live in Perth.")
    session.commit()
    personal._NOTES_MEMO.clear()
    first = personal.notes_of(session)
    first[0]["content"] = "changed"
    assert personal.notes_of(session)[0]["content"].startswith("# One")
    manager.create_entry(session, "# Two\n\nMore.")
    session.commit()
    assert len(personal.notes_of(session)) == 2
