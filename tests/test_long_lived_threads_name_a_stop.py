"""CI ran 90 minutes and was cancelled (2026-11-12): the autonomous loop ran
on `jobs.thread` without a stop, so `jobs.join_threads` (every app test's
teardown) waited its full 5 s for a thread that sleeps for hours."""

from __future__ import annotations

import threading

from tessellate.ai import autonomous
from tessellate.core import jobs


def test_the_autonomous_loop_is_stoppable_and_teardown_does_not_wait_for_it(app_state):
    # The loop reads the config on its first line: without a scratch data dir it wrote the repo's data/
    # folder, or died at once and left no thread to find (CI, Python 3.13), whichever came first.
    autonomous.start()
    try:
        assert any(row["name"] == "autonomous-agent" and row["stoppable"] for row in jobs.threads())
        #: Teardown never joins it: a join is what waited, so it is counted, not timed (L-general-70).
        joined = []
        for job in jobs._seated("thread"):
            if job.name == "autonomous-agent":
                real = job.thread.join  # still joined by `autonomous.stop()` below

                def counted_join(*a, real=real, **k):  # named, not a lambda using a None result: CodeQL's implicit-None query timed out on that shape (as 1ef1937ef)
                    joined.append(1)
                    return real(*a, **k)

                job.thread.join = counted_join
        assert "real" in locals(), "the loop's thread was not found to watch"
        jobs.join_threads(timeout=3.0)
        assert joined == []
    finally:
        autonomous.stop()


def test_a_thread_that_never_ends_is_waited_for_once_and_named():
    end = threading.Event()
    jobs.thread("stuck-on-purpose", end.wait)
    try:
        assert [t.name for t in jobs.join_threads(timeout=0.05)] == ["stuck-on-purpose"]
        assert jobs.join_threads(timeout=0.05) == []
        jobs.thread("a-new-one", lambda: None)
        assert jobs.join_threads() == []
    finally:
        end.set()
