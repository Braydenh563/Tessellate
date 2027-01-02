"""L-general-169: the insight and read routes' cold costs are paid at launch, not by the first request.

Warm, `/insights/patterns`, `/insights/day` and `/read` answer in 10 to 40 ms at
200 notes; the first call of each took 0.8 s, 1.6 s and up to 1.5 s (inflect's
engine, the recogniser's patterns, 3 ms of fact reading per note). The warm-up
fills those caches, so the pinned facts are what it leaves behind."""

from __future__ import annotations

import os
import subprocess
import sys

from tessellate.ai import factgraph, insights, promises, realise, warm_reads
from tessellate.core import afterunlock, deps, jobs, lazyre, text_memo


def _seed(client, count: int) -> None:
    for i in range(count):
        body = f"Note {i}: played golf on Saturday. I want to learn guitar. Went to the dentist on {1 + i % 28} March."
        assert client.post("/entries", json={"content": body, "category": "Health"}).status_code == 201


def test_warm_fills_the_fact_cache_for_the_notes_patterns_reads(client):
    _seed(client, 20)
    factgraph._CACHE.clear()
    warm_reads._DONE["ran"] = False
    warm_reads.warm(deps.get_db().session)
    with deps.get_db().session() as session:
        wanted = len(insights.recent_notes(session))
    assert wanted == 20
    # The sample notes the warm-up reads add a few; every real note is cached.
    assert len(factgraph._CACHE) >= wanted


def test_patterns_builds_no_fact_after_the_warm_up(client, monkeypatch):
    _seed(client, 20)
    warm_reads._DONE["ran"] = False
    warm_reads.warm(deps.get_db().session)
    built: list[int] = []
    real = factgraph._note_facts
    monkeypatch.setattr(factgraph, "_note_facts", lambda note: built.append(note["id"]) or real(note))
    assert client.get("/insights/patterns").status_code == 200
    assert built == []


def test_the_first_question_loads_no_module_and_compiles_no_waiting_pattern_after_the_words(client):
    """L-chat-8503: the first question after a start loaded 31 modules and compiled 557 patterns, and at 2,000 notes it
    took 4.3 s; behind the lock screen nobody waits for them."""
    _seed(client, 3)
    warm_reads.warm_code()
    assert lazyre._waiting == []
    before = {name for name in sys.modules if name.startswith("tessellate.ai.")}
    said = client.post("/chat/stream", json={"question": "what do I know about golf?", "notes_only": False, "use_tools": True, "history": []})
    assert said.status_code == 200 and "golf" in said.text.lower()
    assert {name for name in sys.modules if name.startswith("tessellate.ai.")} == before


def test_warm_builds_the_plural_engine_once(client):
    realise._INFLECT.clear()
    warm_reads._DONE["ran"] = False
    warm_reads.warm()
    assert len(realise._INFLECT) == 1
    ran = warm_reads._DONE["ran"]
    warm_reads.warm()
    assert ran and len(realise._INFLECT) == 1


def test_the_first_look_at_the_promises_reads_no_note_after_the_warm_up(client, monkeypatch):
    """L-general-6751: Statistics' first read after a start read every note's promises, 933 ms at 2,000 notes."""
    _seed(client, 5)
    made = client.post("/entries", json={"content": "I told Lena I'd send her the scope.", "category": "Work"})
    assert made.status_code == 201
    promises._READ.clear()
    promises._LEDGERS.clear()
    warm_reads._DONE["ran"] = False
    warm_reads.warm(deps.get_db().session)
    read: list[str] = []
    real = promises.read.read_note
    monkeypatch.setattr(promises.read, "read_note", lambda content, *rest: read.append(content) or real(content, *rest))
    figures, owed = client.get("/statistics?sections=true"), client.get("/promises")
    assert figures.status_code == 200
    assert owed.json()["counts"]["open"] == 1
    assert read == []


def test_the_plural_engine_is_not_made_to_check_types_as_it_loads():
    """`typeguard` rewriting `inflect`'s methods held every page for 1.1 s, about four seconds after each unlock. A
    fresh process, so the import is the one the app makes."""
    said = subprocess.run([sys.executable, "-c", (
        "import typeguard, typeguard._decorators as d\n"
        "whole = typeguard.typechecked\n"
        "d.instrument = lambda target: (_ for _ in ()).throw(AssertionError(f'{target} is rewritten'))\n"
        "from tessellate.ai import realise\n"
        "print(realise.plural_of('box'), realise.with_article('hour'), realise.count_noun(2, 'category'), typeguard.typechecked is whole)"
    )], capture_output=True, text=True, check=False, env={**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)})
    assert said.stdout.split("\n")[0] == "boxes an hour two categories True", said.stderr[-800:]


def test_an_unlock_after_a_lock_reads_the_notes_again_and_another_device_does_not(client, monkeypatch):
    """L-general-8551: a lock lets go of what was read of the notes, and the work that had read them ran once a process."""
    _seed(client, 3)
    ran: list[str] = []
    monkeypatch.setattr(afterunlock.jobs, "thread", lambda _name, run: run())
    monkeypatch.setattr(afterunlock, "SETTLE_SECONDS", 0)
    monkeypatch.setattr(afterunlock, "_wait_for_quiet", lambda: None)
    monkeypatch.setattr(jobs, "enqueue", lambda kind, func, *args, **_named: ran.append(kind) if func is warm_reads.warm and func(*args) is None else None)
    monkeypatch.setitem(warm_reads._DONE, "ran", False)
    monkeypatch.setitem(warm_reads._DONE, "at", None)
    warm_reads.warm(deps.get_db().session)
    afterunlock.fire()
    assert ran == [], "nothing was let go: another device's unlock reads nothing again"
    text_memo.forget()
    assert len(promises._READ) == 0
    afterunlock.fire()
    assert ran == ["warm"]
    assert len(promises._READ) == 3
    afterunlock.fire()
    assert ran == ["warm"]


def test_the_first_look_at_still_open_reads_no_task_after_the_warm_up(client, monkeypatch):
    """L-general-9550: the first read of the list after a start read every note's boxes, 1.8 s at 2,000 notes."""
    from tessellate.api import routes_note_tasks

    client.post("/entries", json={"content": "# Shed\n\n- [ ] Buy screws", "defer_filing": True})
    warm_reads._DONE["ran"] = False
    warm_reads.warm(deps.get_db().session)
    read: list[int] = []
    real = routes_note_tasks._project
    monkeypatch.setattr(routes_note_tasks, "_project", lambda entry, *rest: read.append(entry.id) or real(entry, *rest))
    assert client.get("/still-open").json()["totals"]["mine"] == 1
    assert read == []


def test_the_first_question_finds_what_it_reads_of_the_notes_already_read(client, monkeypatch):
    """L-general-6366: at 5,000 notes the first answer after an unlock took 4.7 s, reading every note's abbreviations,
    promises and changes; and one reading that failed must not cost the others."""
    from tessellate.ai import composer_money_records, glossary, moved_on
    from tessellate.api import app as app_module

    client.post("/entries", json={"content": "Cloud Computing (CC) moved from Monday to Tuesday. I spent $12 on lunch."})
    text_memo.forget()
    queued = []
    monkeypatch.setattr(warm_reads, "warm_in_background", queued.append)
    monkeypatch.setattr(app_module, "warm_reads", warm_reads, raising=False)
    app_module._warm_reads()
    assert queued, "the launch asks for the reading"
    named = {reader.__module__.rsplit(".", 1)[-1] for reader in warm_reads.READERS}
    assert {"chat_pool", "routes_still_open", "dates_ahead"} <= named

    def broken(_session, _turns):
        raise RuntimeError("no")

    monkeypatch.setattr(warm_reads, "READERS", [broken, *warm_reads.READERS])
    warm_reads._DONE["ran"] = False
    warm_reads.warm(deps.get_db().session)
    held = [cache.cache_info().misses for cache in (glossary.of_text, composer_money_records._read_note)]
    ledgers = len(moved_on._LEDGERS)
    said = client.post("/chat/stream", json={"question": "what do I know about lunch?"}, headers={"X-Workspace-ID": "all"})
    assert said.status_code == 200
    assert [cache.cache_info().misses for cache in (glossary.of_text, composer_money_records._read_note)] == held
    assert len(moved_on._LEDGERS) == ledgers
