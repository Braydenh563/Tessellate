"""L133: the learning loop's reads on a notebook past test size.

3,000 notes and 3,000 corrections (refiles across 12 categories), then each
read the filing path makes is timed on a fixed seed. The numbers measured on
2026-11-14: corrections 17 ms, boosts 14, filing_accuracy 78, excluded_categories 22,
filing_evidence 31. The budget is one second each (over ten times the slowest), so a read that
turns into a per-note pass fails here rather than on someone's notebook. This thread's
CPU time, not wall time (L-general-70): a loaded runner stretched a 17 ms read to 2.6 s. Not the process's
either: on CI (py3.13, 2026-11-29) filing_accuracy, 36 ms here, was billed 3.5 s, the CPU of other threads
still running in the same worker."""

from __future__ import annotations

import gc
import time

from tessellate.ai import filing_examples, learning
from tessellate.entry import manager

CATEGORIES = [f"Cat{i}" for i in range(12)]


def _seed(session) -> str:
    for i in range(3000):
        entry = manager.create_entry(session, f"# Note {i}\n\nA note about {CATEGORIES[i % 12].lower()} and topic{i % 40} with some words.")
        learning.record(session, kind="refile", subject={"entry_id": entry.id}, from_value=CATEGORIES[i % 12], to_value=CATEGORIES[(i + 1) % 12], excerpt=entry.content[:80])
    session.commit()
    return "A note about cat3 and topic7 with some words."


def _timed(fn) -> float:
    """The least of three runs of this thread's CPU, collector off and run before.

    The seeding leaves 3000 notes and corrections of garbage; a collection that fires inside a read bills the
    whole heap walk to it (py3.11, CI 2026-11-30: filing_accuracy, 21 to 40 ms here, billed 2.4 s). A read that
    really scanned per note is slow in all three runs, so the least still catches it; the budget is unchanged.
    """
    gc.collect()
    gc.disable()
    try:
        runs = []
        for _ in range(3):
            start = time.thread_time()
            fn()
            runs.append(time.thread_time() - start)
    finally:
        gc.enable()
    return min(runs)


def test_the_filing_reads_stay_fast_on_3000_notes_and_corrections(session):
    text = _seed(session)
    spent = {
        "corrections": _timed(lambda: learning.corrections(session, "refile")),
        "boosts": _timed(lambda: learning.boosts(session, "filing")),
        "filing_accuracy": _timed(lambda: learning.filing_accuracy(session)),
        "excluded_categories": _timed(lambda: learning.excluded_categories(session, text)),
        "filing_evidence": _timed(lambda: filing_examples.filing_evidence(session, text)),
    }
    slow = {k: round(v, 3) for k, v in spent.items() if v > 1.0}
    assert not slow, slow


def test_filing_accuracy_reads_the_refiled_ids_without_loading_audit_rows(session):
    """Loading each correction row whole built 3,000 objects and decoded their JSON to read one integer;
    that allocation burst let a full garbage collection land inside the read on CI (2.7 s of thread CPU,
    #222 at ae1ad8ff). The id column alone builds none."""
    from sqlalchemy import event

    from tessellate.core.database_models_more import AuditLog

    _seed(session)
    session.expunge_all()
    loaded = []

    def on_load(target, _context):
        loaded.append(target)

    event.listen(AuditLog, "load", on_load)
    try:
        result = learning.filing_accuracy(session)
    finally:
        event.remove(AuditLog, "load", on_load)
    assert loaded == []
    assert result["refiles"] > 0, result
