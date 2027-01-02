"""Source text: a lint over the tests' own source, so their text is the thing under test.

Tests use a fixed clock, never the real one (CLAUDE.md section 8).

On 2026-11-21 five composer tests failed on py3.13: their fixture pinned
`user_now` on two or three modules, and the modules it missed (`from
tessellate.core.config import user_now` binds the name at import) read the real
day, so "21 November" was today and "the 16th" had passed. `tests/_clock.pin_clock`
pins every holder at once; these lints keep the suite on it."""

from __future__ import annotations

import ast
from pathlib import Path

TESTS = Path(__file__).resolve().parent
#: `datetime.now()`, `date.today()`, `dt.datetime.utcnow()` and the like, as calls:
#: a name in a docstring or a lint's pattern is not a read.
_CLOCK_CALLS = {"now", "today", "utcnow"}
_CLOCK_OWNERS = {"datetime", "date"}


def _sources():
    for path in sorted(TESTS.glob("*.py")):
        if path.name not in {"_clock.py", Path(__file__).name}:
            yield path, path.read_text(encoding="utf-8")


def _real_read_nodes(tree: ast.AST) -> list[tuple[int, ast.Call]]:
    found = []
    for node in ast.walk(tree):
        func = node.func if isinstance(node, ast.Call) else None
        if isinstance(func, ast.Attribute) and func.attr in _CLOCK_CALLS:
            owner = func.value
            name = owner.attr if isinstance(owner, ast.Attribute) else getattr(owner, "id", "")
            if name in _CLOCK_OWNERS:
                found.append((node.lineno, node))
    return found


def _patches_one_clock(text: str) -> bool:
    """A `setattr(module, "user_now", ...)` or `setattr("pkg.mod.utcnow", ...)`,
    read from the syntax tree: a regex over every test file's text cost CodeQL's
    Analyze its 20 minutes (bisect, #248 and #249)."""
    for node in ast.walk(ast.parse(text)):
        func = node.func if isinstance(node, ast.Call) else None
        name = func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else ""
        if name != "setattr":
            continue
        for arg in node.args[:2]:
            value = arg.value if isinstance(arg, ast.Constant) and isinstance(arg.value, str) else ""
            if value.rpartition(".")[2] in _APP_CLOCKS:
                return True
    return False


def _imported(text: str) -> set[str]:
    """Every module a file imports, a relative one with its leading dots."""
    names = set()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            # `from tests import _seed` imports `tests._seed` as surely as
            # `from tests._seed import x` does.
            base = "." * node.level + (node.module or "")
            names.add(base)
            names.update(f"{base}.{alias.name}" if node.module else base + alias.name for alias in node.names)
    return names


def _real_reads(text: str) -> list[int]:
    return [line for line, _node in _real_read_nodes(ast.parse(text))]


def test_the_clock_is_pinned_everywhere_or_not_at_all():
    """Patching `user_now` or `utcnow` on one module leaves every other holder on the real day."""
    offenders = [path.name for path, text in _sources() if _patches_one_clock(text)]
    assert not offenders, f"pin the clock with tests._clock.pin_clock(monkeypatch, NOW): {offenders}"


def test_no_test_reads_the_real_clock():
    """No exceptions: data built relative to "now" is built from `SUITE_NOW` and pinned."""
    offenders = [f"{path.name}:{line}" for path, text in _sources() for line in _real_reads(text)]
    assert not offenders, f"build from tests._clock.SUITE_NOW and pin it with pin_clock: {offenders}"


#: The app's own clocks, called by name or through their module.
_APP_CLOCKS = {"utcnow", "user_now"}
_PINS = ("pin_clock(", "freeze_reminder_clock(")


def _app_clock_calls(text: str) -> list[int]:
    lines = []
    for node in ast.walk(ast.parse(text)):
        func = node.func if isinstance(node, ast.Call) else None
        name = func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else ""
        if name in _APP_CLOCKS:
            lines.append(node.lineno)
    return lines


def test_a_test_that_asks_the_app_clock_has_pinned_it():
    """`utcnow()` or `user_now()` in a test is the real clock unless the file
    pins it; a helper module is pinned through every test file importing it."""
    sources = dict((path.stem, text) for path, text in _sources())
    pinned = {stem for stem, text in sources.items() if any(pin in text for pin in _PINS)}
    imports = {stem: _imported(text) for stem, text in sources.items()}
    offenders = []
    for stem, text in sources.items():
        calls = _app_clock_calls(text)
        if not calls or stem in pinned:
            continue
        users = [s for s, names in imports.items() if {f"tests.{stem}", f".{stem}"} & names] if stem.startswith("_") else [stem]
        if not users or any(user not in pinned for user in users):
            offenders.append(f"{stem}.py:{calls[0]}")
    assert not offenders, f"pin the clock with tests._clock.pin_clock(monkeypatch, SUITE_NOW): {offenders}"


def test_the_lint_sees_a_one_module_patch_and_an_import():
    assert _patches_one_clock('monkeypatch.setattr(routes_chat, "user_now", f)\n')
    assert _patches_one_clock('monkeypatch.setattr("tessellate.core.database.utcnow", f)\n')
    assert not _patches_one_clock('monkeypatch.setattr(config, "user_name", f)\n"setattr(x, \'user_now\', f)"\n')
    assert _imported("from tests._clock import pin_clock\nfrom ._seed import x\nimport tests._frozen_clock\nfrom tests import _app_js\n") == {
        "tests._clock", "tests._clock.pin_clock", "._seed", "._seed.x", "tests._frozen_clock", "tests", "tests._app_js"}


def test_the_lint_sees_an_app_clock_call():
    assert _app_clock_calls("from tessellate.core.database import utcnow\nx = utcnow()\n") == [2]
    assert _app_clock_calls("from tessellate.core import config\nx = config.user_now(c)\n") == [2]
    assert _app_clock_calls('"""`utcnow()` is a mention."""\n') == []


#: The three places the app reads the real clock: every other reader goes
#: through them (`clock.utc`, `clock.wall`, `clock.today`), so a pin reaches it.
_SEAMS = {("core/config.py", "user_now"), ("core/database.py", "utcnow"), ("core/database_base.py", "utcnow"), ("core/clock.py", "today"), ("core/clock.py", "_now")}


def _reads_outside_seams(rel: str, text: str) -> list[int]:
    tree = ast.parse(text)
    inside = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and (rel, node.name) in _SEAMS:
            inside.update(id(n) for n in ast.walk(node))
    return [line for line, node in _real_read_nodes(tree) if id(node) not in inside]


def test_the_app_reads_the_real_clock_only_through_its_seams():
    """`datetime.now()` in a module is a clock no test can pin: on 2026-11-21
    the staleness cutoff and the chart's "this month" read the real day under
    a pinned one."""
    src = TESTS.parent / "src" / "tessellate"
    offenders = [
        f"{rel}:{line}"
        for path in sorted(src.rglob("*.py"))
        for rel in [path.relative_to(src).as_posix()]
        for line in _reads_outside_seams(rel, path.read_text(encoding="utf-8"))
    ]
    assert not offenders, f"read the clock through tessellate.core.clock (utc, wall, today): {offenders}"


def test_the_lint_sees_a_real_read_and_not_a_mention():
    assert _real_reads("import datetime as dt\nx = dt.datetime.now(dt.timezone.utc)\n") == [2]
    assert _real_reads("from datetime import date\nd = date.today()\n") == [2]
    assert _real_reads('"""`date.today()` read the wrong day."""\nP = r"datetime\\.now\\("\n') == []


def test_pin_clock_reaches_a_module_that_imported_user_now_by_name(monkeypatch):
    """A loaded module that holds `user_now` and `utcnow` by name reads the pinned
    clock. A stub module stands in for the app's: reaching a route module at run
    time (routes_chat) cost CodeQL's Analyze its 20 minutes (bisect, #248). The
    `_clock_holders` lint above keeps every real by-name importer in HOLDERS."""
    import sys
    import types
    from datetime import datetime

    from tessellate.core import config, database
    from tests import _clock

    stub = types.ModuleType("tests._clock_stub_holder")
    stub.user_now = config.user_now
    stub.utcnow = database.utcnow
    monkeypatch.setitem(sys.modules, stub.__name__, stub)
    monkeypatch.setattr(
        _clock, "HOLDERS", (*_clock.HOLDERS, (stub.__name__, "user_now"), (stub.__name__, "utcnow"))
    )
    _clock.pin_clock(monkeypatch, datetime(2026, 8, 1, 9, 0))
    # The pinned clocks carry `pinned`; called here, they cost Analyze its 20
    # minutes again (D1c, #249), so the holder is checked by what it now holds.
    assert stub.user_now.pinned and stub.utcnow.pinned


def test_a_row_made_under_a_pinned_clock_is_stamped_with_it(monkeypatch, session):
    """`created_at` defaults to `database.stamp`, which reads the pinned `utcnow`;
    before, a note made under a pinned 30 October was stamped with the real day."""
    from datetime import datetime, timezone

    from tessellate.core import clock
    from tessellate.entry import manager
    from tests._clock import pin_clock

    when = datetime(2026, 8, 1, 9, 0, tzinfo=timezone.utc)
    pin_clock(monkeypatch, when)
    entry = manager.create_entry(session, "# Pinned\n\nWritten on the pinned day.")
    session.commit()
    assert entry.created_at.replace(tzinfo=timezone.utc) == when
    assert clock.today() == when.date()


def _module_level(nodes):
    """Statements run at import: a function's or class's own imports bind a local."""
    for node in nodes:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            yield node
            yield from _module_level(ast.iter_child_nodes(node))


def _clock_holders() -> set[tuple[str, str]]:
    root = TESTS.parent
    found = set()
    for path in [*(root / "src").rglob("*.py"), *TESTS.rglob("*.py")]:
        parts = path.relative_to(root / "src" if path.is_relative_to(root / "src") else root).with_suffix("").parts
        name = ".".join(parts[:-1] if parts[-1] == "__init__" else parts)
        for node in _module_level(ast.parse(path.read_text(encoding="utf-8")).body):
            if isinstance(node, ast.ImportFrom) and node.level == 0:
                found |= {(name, a.name) for a in node.names if a.name in {"user_now", "utcnow"} and a.asname is None}
    return found


def test_the_pin_lists_every_module_that_holds_a_clock_by_name():
    """`pin_clock` patches the fixed `HOLDERS` pairs, so a new `from ... import
    user_now` (or `utcnow`) at a module's top must be listed, and a listed one
    that no longer imports it must go."""
    from tests._clock import HOLDERS

    found = _clock_holders()
    assert len(HOLDERS) == len(set(HOLDERS))
    assert not found - set(HOLDERS), f"add to tests/_clock.HOLDERS: {sorted(found - set(HOLDERS))}"
    assert not set(HOLDERS) - found, f"drop from tests/_clock.HOLDERS: {sorted(set(HOLDERS) - found)}"


# L-general-70: a wall-time bound fails on a slow or busy runner and passes on
# a fast one, so it measures the machine, not the code. A budget is CPU time
# (read through tests/_clock), an op count, or a fake held by an event.
_WALL = {"perf_counter", "perf_counter_ns", "monotonic", "monotonic_ns", "time", "time_ns"}
_BOUND = (ast.Lt, ast.LtE, ast.Gt, ast.GtE)
_WRAPS = {"round", "float", "int", "abs", "max", "min", "sum"}


def _wall_read(node: ast.AST, bare: set[str]) -> bool:
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    if isinstance(func, ast.Attribute):
        return func.attr in _WALL and getattr(func.value, "id", "") == "time"
    return isinstance(func, ast.Name) and func.id in bare


def _wall_bounds(text: str) -> list[int]:
    tree = ast.parse(text)
    bare = {a.asname or a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module == "time"
            for a in n.names if a.name in _WALL and a.name != "time"}
    lines = set()
    for scope in ast.walk(tree):
        if not isinstance(scope, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        nodes = list(ast.walk(scope))
        stamps = {t.id for n in nodes if isinstance(n, ast.Assign) and _wall_read(n.value, bare)
                  for t in n.targets if isinstance(t, ast.Name)}
        spans: set[str] = set()

        def span(e: ast.AST) -> bool:
            if isinstance(e, ast.BinOp):
                if isinstance(e.op, ast.Sub) and any(
                    _wall_read(x, bare) or (isinstance(x, ast.Name) and x.id in stamps) for x in (e.left, e.right)
                ):
                    return True
                return span(e.left) or span(e.right)
            if isinstance(e, ast.Name):
                return e.id in spans
            if isinstance(e, ast.Call) and isinstance(e.func, ast.Name) and e.func.id in _WRAPS:
                return any(span(a) for a in e.args)
            return False

        for _ in range(2):  # a span of a span (ms = elapsed * 1000)
            for n in nodes:
                if isinstance(n, (ast.Assign, ast.AnnAssign)) and n.value is not None and span(n.value):
                    targets = n.targets if isinstance(n, ast.Assign) else [n.target]
                    spans |= {t.id for t in targets if isinstance(t, ast.Name)}
        # Only asserted bounds: a poll loop that gives up after a while is a timeout, not a budget.
        asserted = [c for n in nodes if isinstance(n, ast.Assert) for c in ast.walk(n.test)]
        lines |= {n.lineno for n in asserted if isinstance(n, ast.Compare) and isinstance(n.ops[0], _BOUND)
                  and any(span(p) for p in (n.left, *n.comparators))}
    return sorted(lines)


def test_no_test_bounds_wall_time():
    """No exceptions: time CPU through tests/_clock, count operations, or hold a fake on an event."""
    offenders = [f"{path.name}:{line}" for path, text in _sources() for line in _wall_bounds(text)]
    assert not offenders, f"wall-time bounds depend on the runner's speed: {offenders}"


def test_the_lint_sees_a_wall_bound_and_not_a_cpu_one():
    assert _wall_bounds("import time\nt = time.perf_counter()\nf()\nassert time.perf_counter() - t < 0.5\n") == [4]
    assert _wall_bounds("import time\nt = time.monotonic()\ne = time.monotonic() - t\nms = e * 1000\nassert ms < 9\n") == [5]
    assert _wall_bounds("from time import perf_counter as pc\na = pc()\nassert pc() - a > 1\n") == [3]
    assert _wall_bounds("import time\nt = time.process_time()\nassert time.process_time() - t < 0.5\n") == []
    assert _wall_bounds("import time\ndeadline = time.monotonic() + 5\nwhile time.monotonic() < deadline: pass\n") == []
    assert _wall_bounds("import time\nt = time.monotonic()\nwhile time.monotonic() - t < 5: pass\n") == []


#: The wall and CPU clocks a test must not subtract and compare with a budget:
#: `time.perf_counter() - t0 < 2` flakes on a loaded runner (L-general-70).
_TIMERS = {"perf_counter", "monotonic", "time", "perf_counter_ns", "monotonic_ns", "process_time"}


def _is_timer_call(node: ast.AST) -> bool:
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    if isinstance(func, ast.Attribute):
        return func.attr in _TIMERS and getattr(func.value, "id", "") == "time"
    return isinstance(func, ast.Name) and func.id in _TIMERS


def _timer_budget_lines(tree: ast.AST) -> list[int]:
    """Lines of a comparison whose side is a difference of two timer reads (a call
    or a name assigned from one), directly or through a name holding that
    difference. Read from the syntax tree, per function."""
    lines = []
    for fn in (n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))):
        reads = set()
        for node in ast.walk(fn):
            if isinstance(node, ast.Assign) and any(_is_timer_call(x) for x in ast.walk(node.value)):
                reads |= {t.id for t in node.targets if isinstance(t, ast.Name)}

        def timed(expr: ast.AST) -> bool:
            return any(_is_timer_call(x) or (isinstance(x, ast.Name) and x.id in reads) for x in ast.walk(expr))

        diffs = {
            id(n)
            for n in ast.walk(fn)
            if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Sub) and timed(n.left) and timed(n.right)
        }
        held = set()
        for node in ast.walk(fn):
            if isinstance(node, ast.Assign) and any(id(x) in diffs for x in ast.walk(node.value)):
                held |= {t.id for t in node.targets if isinstance(t, ast.Name)}
        for node in ast.walk(fn):
            if isinstance(node, ast.Compare) and any(
                id(x) in diffs or (isinstance(x, ast.Name) and x.id in held) for x in ast.walk(node)
            ):
                lines.append(node.lineno)
    return sorted(set(lines))


def test_no_test_bounds_a_wall_or_cpu_clock_difference_against_a_number():
    """A speed budget is read through `tests/_clock.cpu_time` / `cpu_now` (compute),
    a wait is asserted by its outcome (an event, a count, a returned status), and a
    lower bound through `wall_time`: a `perf_counter() - start < 2` compared with a
    number fails a loaded runner for no reason of the code's (L-general-70)."""
    found = {}
    for path in sorted(TESTS.rglob("*.py")):
        if path.name in {"_clock.py", Path(__file__).name}:
            continue
        lines = _timer_budget_lines(ast.parse(path.read_text(encoding="utf-8")))
        if lines:
            found[path.relative_to(TESTS).as_posix()] = lines
    assert not found, f"read the budget through tests/_clock (cpu_time, cpu_now, wall_time): {found}"


def test_the_lint_sees_a_timer_difference_compared_with_a_budget():
    tree = ast.parse(
        "import time\n"
        "def test_a():\n    t0 = time.perf_counter()\n    work()\n    assert time.perf_counter() - t0 < 2\n"
        "def test_b():\n    t0 = time.monotonic()\n    work()\n    took = time.monotonic() - t0\n    assert took < 1\n"
        "def test_c():\n    deadline = time.time() + 5\n    assert deadline > 0\n"
    )
    assert _timer_budget_lines(tree) == [5, 10]


# L-general-8529: a bare CPU-clock read is billed for whatever runs on it, a
# full garbage collection of the whole test process included (3.3 s for 6 ms of
# work on CI). `least_cpu` runs the work again when it went over, `cpu_window`
# covers a request's own threads, and the helpers' stopwatches are for a test
# that already takes a least or a middle of many. Code a test hands to a child
# process is a string, which this does not read: a child's heap is its own.
_CPU_CLOCKS = {"thread_time", "thread_time_ns", "process_time", "process_time_ns"}
_CLOCK_HELPERS = {"_clock.py", "_cpu_window.py"}
#: File to why it reads the clock itself. An entry no longer needed fails too.
#: A request over a TestClient runs on other threads, so the process clock is meant there; `cpu_window` cannot hold
#: one that starts the app's own job loop, which outlives its join (test_perf_2000 hung on it).
_REQUEST_LEAST = "times requests, other threads' work included, and takes the least of several: one collection is not billed"
_OWN_CLOCK_READS = {
    "test_chat_measures_l219.py": _REQUEST_LEAST,
    "test_graph_local_scaling.py": _REQUEST_LEAST,
    "test_perf_2000.py": _REQUEST_LEAST,
    "test_perf_budget.py": _REQUEST_LEAST,
    "test_budgets.py": "hands the process clock to routes_bench.time_share, which takes the median, over up to three rounds",
    "test_composer_compose_1026.py": "the median and 95th percentile of 1,200 turns: one collection moves neither",
    "test_learning_large_l133.py": "collects first, then keeps the collector off for its three runs",
    "test_overlay_tick_bench_387.py": "spins the CPU on purpose, to plant a slow tick the budget must catch",
    "test_overlay_spin_1696.py": "the median of over 35 pictures drawn in one throw, which cannot be thrown again on the same runner",
}


def _cpu_clock_reads(tree: ast.AST) -> list[int]:
    """Lines that name a CPU clock of `time`: called, handed on, or imported by name."""
    modules = {a.asname or a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names if a.name == "time"}
    lines = {n.lineno for n in ast.walk(tree)
             if isinstance(n, ast.Attribute) and n.attr in _CPU_CLOCKS and getattr(n.value, "id", "") in modules}
    lines |= {n.lineno for n in ast.walk(tree)
              if isinstance(n, ast.ImportFrom) and n.module == "time" and any(a.name in _CPU_CLOCKS for a in n.names)}
    return sorted(lines)


def test_no_test_reads_the_cpu_clock_itself():
    found = {}
    for path in sorted(TESTS.rglob("*.py")):
        name = path.relative_to(TESTS).as_posix()
        text = path.read_text(encoding="utf-8")
        if name in _CLOCK_HELPERS or not ("thread_time" in text or "process_time" in text):
            continue
        if lines := _cpu_clock_reads(ast.parse(text)):
            found[name] = lines
    bare = {name: lines for name, lines in found.items() if name not in _OWN_CLOCK_READS}
    assert not bare, f"a budget is read through tests/_clock.least_cpu or tests/_cpu_window: {bare}"
    stale = sorted(set(_OWN_CLOCK_READS) - set(found))
    assert not stale, f"drop from _OWN_CLOCK_READS, no longer read: {stale}"


def test_the_lint_sees_every_way_of_reading_a_cpu_clock():
    assert _cpu_clock_reads(ast.parse("import time\nt = time.thread_time()\nshare(timer=time.process_time)\n")) == [2, 3]
    assert _cpu_clock_reads(ast.parse("import time as clock\nclock.process_time_ns()\n")) == [2]
    assert _cpu_clock_reads(ast.parse("from time import thread_time as now\n")) == [1]
    assert _cpu_clock_reads(ast.parse("import time\ntime.monotonic()\ncode = 'time.process_time()'\n")) == []
