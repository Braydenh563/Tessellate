"""The remarks memo, built after a write instead of on the request that follows it (L-general-675).

`GET /insights/remarks` keeps its answer until a write lands (`writes_total()`), the date changes or five
minutes pass. The build is 0.2 to 0.8 s of server time, so the first dashboard visit after any write paid
it. Once the dashboard has asked for remarks, a commit schedules one listed background build (`jobs.thread`)
that waits until the notebook has been quiet for `WARM_QUIET` seconds, so a burst of writes is one build,
and fills the same memo the route reads. A notebook whose dashboard was never opened is never built for."""

from __future__ import annotations

import logging
import threading
import time

from sqlalchemy.orm import Session

from tessellate.core import jobs, text_memo
from tessellate.core.config import user_now
from tessellate.core.read_scope import rescope, scope
from tessellate.core.database import writes_total as _writes_total
from tessellate.core.database_models_jobs import ActivityRun, JobRun, JobRunLog
from tessellate.core.session_events import on_session

logger = logging.getLogger("tessellate.remarks_warm")

#: Models no remark is built from: background jobs write them all the time.
_NOT_NOTES = (ActivityRun, JobRun, JobRunLog)


def writes_total() -> int:
    return _writes_total(_NOT_NOTES)


#: Seconds without a write before the build starts.
WARM_QUIET = 1.5
MEMO: dict = {}
text_memo.register(MEMO.clear)
_lock = threading.Lock()
_worker: threading.Thread | None = None
_here = threading.local()


def memo_key(session: Session, now) -> tuple:  # noqa: ANN001
    return (scope(session), writes_total(), now.date(), now.hour * 12 + now.minute // 5)


def found_for(session: Session, now) -> list:  # noqa: ANN001
    """The six best remarks for `now`, from the memo when nothing moved since it was built."""
    from tessellate.api import remarks_proactive

    key = memo_key(session, now)
    found = MEMO.get("found")
    if MEMO.get("key") != key or found is None:
        found = remarks_proactive.build(session, now.date(), now)[:6]
        MEMO.update(key=key, found=found)
    return found


#: The notebook's write total the last scheduled build was for.
_scheduled_for: dict = {}


def _asked() -> bool:
    """Whether any page has asked for something this worker keeps warm (L-general-2210): the dashboard's
    remarks, the graph's projection or the duplicates scan. A notebook that never opened them is never built for."""
    from tessellate.api import routes_duplicates
    from tessellate.entry import graph_cache

    return "key" in MEMO or "projection" in graph_cache.slots or "key" in routes_duplicates._GROUPS_MEMO


def _warm_others(session: Session) -> None:
    """Rebuild the graph projection and the duplicates scan, when they were asked for, so the first visit
    after a save reads them (cold at 1,200 notes: 924 ms and 430 ms)."""
    from tessellate.api import routes_duplicates, routes_graph_projection
    from tessellate.entry import graph_cache

    if held := graph_cache.slots.get("projection"):
        rescope(session, held[0][0])
        routes_graph_projection.graph_projection(session, routes_graph_projection.MAX_PROJECTED)
    if "key" in routes_duplicates._GROUPS_MEMO:
        rescope(session, routes_duplicates._GROUPS_MEMO["key"][0])
        routes_duplicates._groups(session, routes_duplicates._GROUPS_MEMO["key"][2])


def _warm() -> None:
    global _worker  # noqa: PLW0603
    from tessellate.core import deps

    _here.warming = True
    try:
        seen = writes_total()
        while True:
            time.sleep(WARM_QUIET)
            if writes_total() == seen:
                break
            seen = writes_total()
        config = deps.get_config()
        with deps.get_db().session() as session:
            #: Built as the last request read it: this session names no space, so it read every one of them.
            if "key" in MEMO:
                rescope(session, MEMO["key"][0])
            if "key" in MEMO and config.get_preference("personal_wording", True) is not False:
                found_for(session, user_now(config))
            _warm_others(session)
    except Exception as exc:  # noqa: BLE001  # top of a worker thread; the route builds it itself if this failed
        logger.warning("remarks not warmed: %s", exc)
    finally:
        with _lock:
            _worker = None


def settle(timeout: float = 10.0) -> None:
    """Wait for a scheduled build to finish."""
    end = time.monotonic() + timeout
    while (worker := _worker) is not None and time.monotonic() < end:
        worker.join(0.05)


#: Last in the file: a commit elsewhere may call it the moment it is given, and it reads names from the whole module.
@on_session("after_commit")
def _after_commit(session) -> None:  # noqa: ANN001
    global _worker  # noqa: PLW0603
    if getattr(_here, "warming", False) or not _asked():
        return
    with _lock:
        #: A commit that wrote nothing (every read request ends in one) moves no total and builds nothing.
        total = writes_total()
        if _worker is not None or total == _scheduled_for.get("total"):
            return
        _scheduled_for["total"] = total
        _worker = jobs.thread("remarks-warm", _warm)
