"""Concurrent model turns are capped so reads never queue behind them (L-general-676).

45 slow chat turns used up the 40 worker threads and `GET /entries` waited 23 s.
`core/concurrency.py` holds the cap; over it a turn answers 429 with a plain
sentence, and a slot is given back when the turn ends, however it ends."""

from __future__ import annotations

import asyncio

import pytest
from fastapi import HTTPException

from tessellate.core import concurrency


@pytest.fixture(autouse=True)
def _fresh_slots(monkeypatch):
    monkeypatch.setattr(concurrency, "_turns", concurrency._new_turns(2))  # noqa: SLF001


def test_the_cap_leaves_threads_for_reads():
    assert concurrency.MODEL_TURNS <= concurrency.WORKER_THREADS // 2


def test_over_the_cap_is_a_429_with_a_plain_sentence():
    first, second = concurrency.take_turn(), concurrency.take_turn()
    with pytest.raises(HTTPException) as caught:
        concurrency.take_turn()
    assert caught.value.status_code == 429
    assert caught.value.detail == "Still working on the last one."
    assert caught.value.headers["Retry-After"] == str(concurrency.RETRY_AFTER_SECONDS)
    first.release()
    concurrency.take_turn().release()
    second.release()


def test_release_is_idempotent():
    slot = concurrency.take_turn()
    slot.release()
    slot.release()  # a second release must not mint a third slot
    a, b = concurrency.take_turn(), concurrency.take_turn()
    with pytest.raises(HTTPException):
        concurrency.take_turn()
    a.release()
    b.release()


def test_a_stream_gives_its_slot_back_at_the_end_and_when_dropped():
    async def lines():
        yield "a"
        yield "b"

    async def run():
        slot = concurrency.take_turn()
        assert [x async for x in concurrency.holding(slot, lines())] == ["a", "b"]
        slot = concurrency.take_turn()
        gen = concurrency.holding(slot, lines())
        await gen.__anext__()
        await gen.aclose()

    asyncio.run(run())
    a, b = concurrency.take_turn(), concurrency.take_turn()
    a.release()
    b.release()


def test_the_routes_answer_429_when_the_slots_are_taken_and_free_them_after(ai_client, fake_ollama):
    held = [concurrency.take_turn(), concurrency.take_turn()]
    for path in ("/chat/stream", "/chat"):
        refused = ai_client.post(path, json={"question": "what did I write about tea?"})
        assert refused.status_code == 429
        assert refused.json()["detail"] == "Still working on the last one."
    held[0].release()
    streamed = ai_client.post("/chat/stream", json={"question": "what did I write about tea?"})
    blocked = ai_client.post("/chat", json={"question": "what did I write about tea?"})
    assert (streamed.status_code, blocked.status_code) == (200, 200)
    held[1].release()
    # Both finished turns gave their slot back: two more can start.
    again = [concurrency.take_turn(), concurrency.take_turn()]
    for slot in again:
        slot.release()


def test_a_burst_of_reads_is_one_background_write_that_keeps_the_edit_time(app_state, session):
    from sqlalchemy import event

    from tessellate.core import deps, read_counts
    from tessellate.core.database import Entry
    from tessellate.entry import manager

    ids = [manager.create_entry(session, f"# N{i}\n\nbody {i}\n").id for i in range(3)]
    session.commit()
    edited = {i: session.get(Entry, i).updated_at for i in ids}
    said: list[str] = []
    engine = deps.get_db().engine
    hook = lambda conn, cur, stmt, *a: said.append(stmt)  # noqa: E731
    event.listen(engine, "before_cursor_execute", hook)
    try:
        for _ in range(4):
            read_counts.bump(ids)
        read_counts.settle()
    finally:
        event.remove(engine, "before_cursor_execute", hook)
    session.expire_all()
    assert [session.get(Entry, i).access_count for i in ids] == [4, 4, 4]
    assert {i: session.get(Entry, i).updated_at for i in ids} == edited
    assert len([s for s in said if s.lstrip().upper().startswith("UPDATE ENTRIES")]) <= 2  # a burst folds into one or two passes
