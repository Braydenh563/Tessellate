"""One fixed clock for a test (CLAUDE.md section 8: tests use a fixed clock, never the real one).

`user_now` and `utcnow` are imported by name into many modules (`from
tessellate.core.config import user_now`), so patching one module left the
others on the real clock: on 2026-11-21 a note dated "21 November" read as
today's and "the 16th" was in the past. `pin_clock` patches the roots and every
loaded module holding them, and `clock.today`, so one call covers the app: the
person's clock, the UTC clock, a row's own stamp (`database.stamp` reads
`utcnow` by name) and the calendar day. `tests/test_fixed_clock_lint.py` keeps
tests on it."""

from __future__ import annotations

import gc
import sys
import time
import tracemalloc
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime, timezone

from tessellate.core import clock, config, database, database_base

#: The suite's fixed instant: a Saturday at noon UTC, the day `conftest.SUITE_DAY`
#: and `_frozen_clock.FIXED_NOW` use. A test that builds data relative to "now"
#: builds it from this and pins it, so nothing it asserts moves with the calendar.
SUITE_NOW = datetime(2026, 8, 1, 12, 0, tzinfo=timezone.utc)
#: The same instant as this machine's naive wall time (what `datetime.now()` gave).
SUITE_LOCAL = SUITE_NOW.astimezone().replace(tzinfo=None)

#: Every module holding `user_now` or `utcnow` by name (a module-level `from
#: ... import`), written out: the pin is this fixed set of pairs, not a sweep
#: of `sys.modules` with computed names (that sweep cost CodeQL's points-to
#: three times its run). `tests/test_fixed_clock_lint.py` fails when a module
#: imports either name and is missing here, or is listed and no longer does.
HOLDERS: tuple[tuple[str, str], ...] = (
    ("tessellate.ai.briefing", "utcnow"),
    ("tessellate.api.chat_by_name", "user_now"),
    ("tessellate.api.chat_elsewhere", "user_now"),
    ("tessellate.api.chat_extra", "user_now"),
    ("tessellate.api.chat_general", "user_now"),
    ("tessellate.api.chat_nearest", "user_now"),
    ("tessellate.api.onebox", "user_now"),
    ("tessellate.api.routes_kept_numbers", "user_now"),
    ("tessellate.api.routes_review", "utcnow"),
    ("tessellate.api.study_review", "utcnow"),
    ("tessellate.api.wb_items", "utcnow"),
    ("tessellate.entry.revision_sitting", "utcnow"),
    ("tests.test_adapt_reasons", "utcnow"),
    ("tests.test_agent_tools_827", "utcnow"),
    ("tests.test_bin_kept_things_1222", "utcnow"),
    ("tessellate.ai.autonomous", "utcnow"),
    ("tessellate.ai.composer", "user_now"),
    ("tessellate.ai.entities", "utcnow"),
    ("tessellate.ai.facts", "utcnow"),
    ("tessellate.core.clock_sight", "utcnow"),
    ("tessellate.core.database", "utcnow"),
    ("tessellate.ai.learned_audit_run", "utcnow"),
    ("tessellate.ai.notebook_stats", "utcnow"),
    ("tessellate.ai.questions", "utcnow"),
    ("tessellate.ai.tools._common", "user_now"),
    ("tessellate.ai.tools.chats", "user_now"),
    ("tessellate.ai.adapt_feeds", "user_now"),
    ("tessellate.ai.adapt_sources", "user_now"),
    ("tessellate.api.chat_form", "user_now"),
    ("tessellate.entry.capture", "user_now"),
    ("tests.test_adapt_answers_use", "utcnow"),
    ("tests.test_turn_cpu", "utcnow"),
    ("tessellate.api.chat_said", "user_now"),
    ("tessellate.api.chat_items", "utcnow"),
    ("tessellate.api.chat_service", "user_now"),
    ("tessellate.api.chat_service_assist", "user_now"),
    ("tessellate.api.chat_service_composed", "user_now"),
    ("tessellate.api.chat_service_first", "user_now"),
    ("tessellate.api.chat_service_offline", "user_now"),
    ("tessellate.api.chat_service_parts", "user_now"),
    ("tessellate.api.chat_service_retrieve", "user_now"),
    ("tessellate.api.chat_service_slash", "user_now"),
    ("tessellate.api.chat_service_told", "user_now"),
    ("tessellate.api.remarks_warm", "user_now"),
    ("tessellate.api.chat_turn", "user_now"),
    ("tessellate.api.routes_board_library", "utcnow"),
    ("tessellate.entry.board_place", "utcnow"),
    ("tessellate.api.routes_chat_meta", "user_now"),
    ("tessellate.api.routes_code_snippets", "utcnow"),
    ("tessellate.api.routes_conversations", "utcnow"),
    ("tessellate.api.routes_documents", "utcnow"),
    ("tessellate.api.routes_editor", "user_now"),
    ("tessellate.api.routes_entries", "utcnow"),
    ("tessellate.api.routes_entries_links", "user_now"),
    ("tessellate.api.routes_files", "utcnow"),
    ("tessellate.api.routes_files_exports", "utcnow"),
    ("tessellate.api.routes_files_readings", "utcnow"),
    ("tessellate.api.routes_insights", "user_now"),
    ("tessellate.api.routes_insights", "utcnow"),
    ("tessellate.api.routes_learned", "utcnow"),
    ("tessellate.api.routes_meetings", "utcnow"),
    ("tessellate.api.routes_ocr_corrections", "utcnow"),
    ("tessellate.api.routes_read", "utcnow"),
    ("tessellate.api.routes_recordings", "utcnow"),
    ("tessellate.api.reminder_calendar", "utcnow"),
    ("tessellate.api.routes_reminders", "utcnow"),
    ("tessellate.entry.reminders", "utcnow"),
    ("tessellate.api.routes_settings", "utcnow"),
    ("tessellate.api.routes_settings_transfer", "utcnow"),
    ("tessellate.api.routes_settings_audit", "utcnow"),
    ("tessellate.api.routes_statistics", "user_now"),
    ("tessellate.api.routes_tidy", "user_now"),
    ("tessellate.api.routes_timeline", "utcnow"),
    ("tessellate.api.timeline_repeats", "utcnow"),
    ("tessellate.api.timeline_when", "utcnow"),
    ("tessellate.api.routes_vision", "user_now"),
    ("tessellate.api.routes_vision", "utcnow"),
    ("tessellate.api.routes_webclip", "user_now"),
    ("tessellate.core.deps", "utcnow"),
    ("tessellate.core.events", "utcnow"),
    ("tessellate.core.reading_bin", "utcnow"),
    ("tessellate.core.recordings", "utcnow"),
    ("tessellate.core.vault", "utcnow"),
    ("tessellate.entry.bin", "utcnow"),
    ("tessellate.entry.dir_import", "utcnow"),
    ("tessellate.entry.folder_sync", "utcnow"),
    ("tessellate.entry.kept_bin", "utcnow"),
    ("tessellate.entry.listing", "utcnow"),
    ("tessellate.entry.manager", "utcnow"),
    ("tessellate.entry.manager_purge", "utcnow"),
    ("tessellate.entry.manager_wiki", "utcnow"),
    ("tessellate.entry.saved_words", "utcnow"),
    ("tessellate.entry.tidy", "utcnow"),
    ("tessellate.entry.wiki_names", "utcnow"),
    ("tessellate.repo.bookmarks", "utcnow"),
    ("tessellate.repo.documents", "utcnow"),
    ("tessellate.repo.goal_reminders", "utcnow"),
    ("tessellate.repo.goals", "utcnow"),
    ("tessellate.repo.reminders", "utcnow"),
    ("tessellate.search.webstore", "utcnow"),
    ("tests.test_date_field_when", "utcnow"),
    ("tests.test_digest_structure", "utcnow"),
    ("tests.test_document_revisions", "utcnow"),
    ("tests.test_related_reasons_494", "utcnow"),
    ("tests.test_engine_dialogue", "user_now"),
    ("tests.test_engine_plan", "user_now"),
    ("tests.test_import_bin_clock", "utcnow"),
    ("tests.test_insight_verdicts", "user_now"),
    ("tests.test_insights_api", "utcnow"),
    ("tests.test_night_pairs", "utcnow"),
    ("tests.test_pair_passes_paths", "utcnow"),
    ("tests.test_properties_never_in_previews", "utcnow"),
    ("tests.test_query_plans", "utcnow"),
    ("tests.test_questions_own", "utcnow"),
    ("tests.test_questions_spec", "utcnow"),
    ("tests.test_recordings", "utcnow"),
    ("tests.test_recycle_bin", "utcnow"),
    ("tests.test_reminder_scoped_token", "utcnow"),
    ("tests.test_staleness", "utcnow"),
    ("tests.test_task_lines", "utcnow"),
    ("tests.test_tensions_derive_paths", "utcnow"),
    ("tests.test_tensions_table_b4", "utcnow"),
    ("tests.test_timeline", "utcnow"),
    ("tests.test_timeline_query_count", "utcnow"),
    ("tests.test_undo_bin", "utcnow"),
    ("tests.test_web_store_1111", "utcnow"),
    ("tests.test_table_kinds_cards_entities", "utcnow"),
)

_REAL_USER_NOW = config.user_now
_REAL_UTCNOW = database.utcnow


def pin_clock(monkeypatch, now: datetime | Callable[[], datetime]) -> None:  # noqa: ANN001
    """Every clock answers `now` (or `now()`, for a clock a test moves).

    A naive `now` is the person's wall time on this machine's zone; an aware
    one is an instant `user_now` reads in the person's zone. `utcnow` gives
    the same instant in UTC."""

    def moment() -> datetime:
        return now() if callable(now) else now

    def user(settings=None):  # noqa: ANN001, ANN202
        # A naive pin is the wall time itself; an aware one is an instant,
        # read in the person's zone as the real `user_now` reads it.
        at = moment()
        return at if at.tzinfo is None else config.on_users_clock(settings, at, at.tzinfo)

    def utc() -> datetime:
        return moment().astimezone(timezone.utc)

    user.pinned = utc.pinned = True  # type: ignore[attr-defined]

    monkeypatch.setattr(config, "user_now", user)
    monkeypatch.setattr(database, "utcnow", utc)
    monkeypatch.setattr(database_base, "utcnow", utc)  # `stamp` lives here and reads it by name
    monkeypatch.setattr(clock, "today", lambda: moment().date())
    # Every holder, the tests' own too: a test that imported `utcnow` by name
    # and calls it reads the pinned clock like the app does.
    fakes = {"user_now": user, "utcnow": utc}
    for name, attr in HOLDERS:
        module = sys.modules.get(name)
        if module is None or (not hasattr(module, attr) and getattr(module.__spec__, "_initializing", False)):
            continue  # half imported on another thread: its own import line, still to run, takes the pinned one
        monkeypatch.setattr(module, attr, fakes[attr])


def unpin_late_imports() -> None:
    """Put the real clocks back on a module first imported while a clock was
    pinned (an app module, or a test file collected late): its `from ...
    import user_now` took the pinned function, which monkeypatch never set
    and so never undoes (`conftest._unpin_clock`)."""
    reals = {"user_now": _REAL_USER_NOW, "utcnow": _REAL_UTCNOW}
    for name, attr in HOLDERS:
        module = sys.modules.get(name)
        if module is not None and getattr(getattr(module, attr, None), "pinned", False) is True:
            setattr(module, attr, reals[attr])


class Wall:
    """Wall seconds the `with wall_time()` block took (`took`), set on exit."""

    took = 0.0


@contextmanager
def wall_time() -> Iterator[Wall]:
    """For a LOWER bound only ("never sooner than 10 ms"): load only lengthens
    the wall clock, so `took >= floor` cannot flake. An upper bound waits on
    an event (`wait_for`) or uses `cpu_time`."""
    wall = Wall()
    started = time.monotonic()
    try:
        yield wall
    finally:
        wall.took = time.monotonic() - started


class Cpu:
    """CPU seconds (this thread) the `with cpu_time()` block used (`took`), set on exit.
    `why` says what else was billed to the block (L-general-570: a budget
    missed 55 times over on one CI leg and nothing recorded the cause): the
    collector's share and count, and any tracer, profiler or allocation
    tracing left on. Put it in the assertion message of a budget."""

    took = 0.0
    why = ""


@contextmanager
def cpu_time() -> Iterator[Cpu]:
    """Measure a speed budget in CPU time, not wall time: a loaded runner
    stretches the wall clock but not the work, so a bound on `took` is a bound
    on the algorithm (L-general-96). Per thread: BLAS workers spin and would
    inflate a process-wide figure. Waiting costs none, so never use it for a
    block that is meant to wait."""
    cpu = Cpu()
    spent = {"at": 0.0, "s": 0.0, "n": 0, "full": 0}
    kernel, faults = _kernel_share()

    def collector(phase: str, info: dict) -> None:
        if phase == "start":
            spent["at"] = time.thread_time()
        else:
            spent["s"] += time.thread_time() - spent["at"]
            spent["n"] += 1
            spent["full"] += info.get("generation") == 2

    gc.callbacks.append(collector)
    started = time.thread_time()
    try:
        yield cpu
    finally:
        cpu.took = time.thread_time() - started
        gc.callbacks.remove(collector)
        cpu.why = (
            f"collector {spent['s'] * 1000:.0f} ms in {spent['n']} runs ({spent['full']} full, counts {gc.get_count()}), "
            f"trace {sys.gettrace() is not None}, profile {sys.getprofile() is not None}, tracemalloc {tracemalloc.is_tracing()}, "
            f"kernel {(_kernel_share()[0] - kernel) * 1000:.0f} ms over {_kernel_share()[1] - faults} page faults"
        )


def _kernel_share() -> tuple[float, int]:
    """This thread's seconds inside the kernel and its page faults: finding memory for a big array on a full runner is
    billed to whoever asks. Nothing on Windows, which has no `resource`."""
    try:
        import resource
    except ImportError:
        return 0.0, 0
    used = resource.getrusage(resource.RUSAGE_THREAD if hasattr(resource, "RUSAGE_THREAD") else resource.RUSAGE_SELF)
    return used.ru_stime, used.ru_minflt + used.ru_majflt


def least_cpu(work: Callable[[], object], under: float, runs: int = 3) -> tuple[Cpu, object]:
    """`cpu_time()` for a budget on repeatable work: run it again when it went over, and answer the cheapest run with what
    the work returned. Slow code is slow every time. What the machine bills to a thread is not: 6.3 s once on CI for a scan
    of 0.1 s, 5.8 s for one of 0.1 s, 4.0 s for one of 4 ms (L-general-570, L-chat-935; CI, 2026-12-23)."""
    least = None
    for _ in range(runs):
        with cpu_time() as cpu:
            made = work()
        if least is None or cpu.took < least.took:
            least = cpu
        if least.took < under:
            break
    return least, made


def cpu_seconds() -> float:
    """This process's CPU time: a speed bound on it counts work done, so a
    loaded machine that merely waits cannot fail a linear-time test."""
    return time.process_time()


def cpu_now() -> float:
    """A stopwatch on this thread's CPU time, for a speed budget on pure compute
    (`start = cpu_now()` ... `assert cpu_now() - start < 0.5`): the same
    guarantee as `cpu_time` for a test that times several spans or reads the
    figure in an assert. Never for a block that waits."""
    return time.thread_time()
