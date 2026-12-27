"""Shared test fixtures.

Every test gets a throwaway data directory so nothing ever touches a
real database, and singletons are rebuilt between tests.
"""

from __future__ import annotations

import importlib
import os
import re
import shutil
import sys
import tempfile
import traceback
import warnings
from contextvars import Context, ContextVar
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tessellate.ai import model_manager, spelling, wiring
from tessellate.core import afterunlock, crypto, deps, extras, jobs, selfcheck, taskhistory, vault
from tessellate.core.database_manager import DatabaseManager
from tests import _no_model_server, _one_copy, _own_data, _test_map
from tests._surface_assets import inline_surfaces

assert os.environ["TESSELLATE_DATA_DIR"] == _own_data.FOLDER, "`_own_data` comes before the app: it reads its data folder at import"
wiring.register()
_no_model_server.install()

#: Loaded for what they register (the typed reader, the help topics), which a
#: test that classifies a question without the chat route would otherwise miss.
for _loaded in ("tessellate.ai.commands", "tessellate.ai.help_chat"):
    importlib.import_module(_loaded)


# --- one dependant per route endpoint, however many apps the tests build -------
#
# FastAPI (0.16x) builds an included router's route state on the first request
# an app routes through it, and every test that makes a `client` builds a new
# app: the first request then spent about 1.2 s in `get_dependant` and
# pydantic's TypeAdapters for 633 routes (cProfile, CI time 1102), the same
# work for the same module-level endpoints in every test. A dependant depends
# only on the path, the endpoint and its dependencies, not on the app (the
# overrides are read from the app per request), so one per process is kept.
# Endpoints defined inside `create_app` (`<locals>`) are new per app and are
# not kept, or the cache would pin every dead app the way the callable caches
# below did.


def _share_route_dependants() -> None:
    import fastapi.routing as fastapi_routing

    build = getattr(fastapi_routing, "_build_dependant_with_parameterless_dependencies", None)
    if build is None or getattr(build, "_shared", False):
        return  # another FastAPI: nothing to share, the tests run as they are
    kept: dict = {}

    def per_app(callable_) -> bool:
        return "<locals>" in getattr(callable_, "__qualname__", "<locals>")

    def shared(*, path, call, dependencies):
        if per_app(call) or any(per_app(d.dependency) for d in dependencies):
            return build(path=path, call=call, dependencies=dependencies)
        try:
            key = (path, call, tuple(dependencies))
            found = kept.get(key)
        except TypeError:  # an unhashable dependency: build it as FastAPI would
            return build(path=path, call=call, dependencies=dependencies)
        if found is None:
            found = kept[key] = build(path=path, call=call, dependencies=dependencies)
        return found

    shared._shared = True
    fastapi_routing._build_dependant_with_parameterless_dependencies = shared

    # The response model's field, the other per-route TypeAdapter: only the
    # plain (name, type, mode) form the route state uses is kept.
    make_field = getattr(fastapi_routing, "create_model_field", None)
    if make_field is None:
        return
    fields: dict = {}

    def shared_field(name, type_=None, *args, mode="validation", **kwargs):
        if args or kwargs or per_app(type_):
            return make_field(name, type_, *args, mode=mode, **kwargs)
        try:
            key = (name, type_, mode)
            found = fields.get(key)
        except TypeError:
            return make_field(name, type_, mode=mode)
        if found is None:
            found = fields[key] = make_field(name, type_, mode=mode)
        return found

    fastapi_routing.create_model_field = shared_field


_share_route_dependants()


# --- one simulated overlay hour per session, however many xdist workers ----------
#
# The overlay tests read the same seeded hours (2 to 20 s each) from several files, and every `-n auto` worker used
# to simulate its own copy (the CI profile of 1109: up to four runs of one hour). The controller makes one folder, the
# workers inherit the variable, and `tests/overlay_sim_1670.disk_memo` computes each hour once and shares it.

@pytest.hookimpl(optionalhook=True)
def pytest_xdist_make_scheduler(config, log):
    """`-n`'s default sharing, with each browser module on one worker (tests/_live_files.py)."""
    if config.getoption("dist") != "load":
        return None
    from tests._live_files import LiveFilesTogether

    return LiveFilesTogether(config, log)


def pytest_addoption(parser):
    parser.addoption("--shard", default=None, help="i/n: run only the test files of leg i of n (tests/_shard.py), for parallel CI legs")
    parser.addoption("--named-files", action="append", default=None, help="filled in by _one_scan: the test files the command line named")


def _one_scan(config) -> None:
    """Several test files named on the command line are found in one reading of their folder.

    pytest lists the whole folder again for each file named (5,475 entries, 0.7 s): 200 files took 145 s to find, and
    the gate's few thousand never started (L-general-3701). A test id (`::`) or a name that is not there is left to pytest."""
    here = Path(__file__).parent
    named = [Path(config.invocation_params.dir, arg).resolve() for arg in config.args]
    if len(named) > 1 and all("::" not in str(path) and path.is_relative_to(here) and path.is_file() for path in named):
        config.option.named_files = [path.relative_to(here).as_posix() for path in named]
        config.args[:] = [str(here)]


def pytest_ignore_collect(collection_path, config):
    if _other_leg(collection_path, config):
        return True
    names = config.getoption("named_files")
    if not names:
        return None
    if not hasattr(config, "_named_files"):
        config._named_files = frozenset(str(Path(__file__).parent / name) for name in names)
    return True if collection_path.suffix == ".py" and str(collection_path) not in config._named_files else None


def _other_leg(path: Path, config) -> bool:
    """A test file of another `--shard` leg: left unimported, not collected and deselected (tests/_shard.py)."""
    spec = config.getoption("--shard")
    if not spec or not (path.name.startswith("test_") and path.suffix == ".py"):
        return False
    if not hasattr(config, "_leg_files"):
        from tests import _shard

        config._leg_files = _shard.files_of(Path(__file__).parent, spec)
    return path.name not in config._leg_files


@pytest.hookimpl(wrapper=True)
def pytest_make_collect_report(collector):
    """A test module's long texts become the one copy the others hold, as soon as it is imported."""
    report = yield
    if isinstance(collector, pytest.Module) and report.passed:
        _one_copy.share(collector.obj)
    return report


#: pytest names its failures at the end, and a runner shut down at 94% (run 51124709772) never got there: forty-three red
#: marks and no names. On CI each failure's name goes out as it happens.
def pytest_runtest_logreport(report):
    said = report.failed and _CI_RUN and _CI_RUN[0].pluginmanager.get_plugin("terminalreporter")
    if said:
        said.write_line(f"\nFAILED NOW {report.nodeid} ({report.when})")


_CI_RUN: list = []


# --- a browser module runs on one worker (L-general-7502) ----------
#
# A module that runs `browser_run` starts a server and Chromiums in a module fixture. Spread test by test, every
# xdist worker that got one of its tests ran that fixture again: four servers and up to sixteen browsers for the
# screensaver on four cores, and half an hour of slot waits before the first assertion.

@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(config, items):
    if not config.pluginmanager.hasplugin("xdist"):
        return
    for item in items:
        module = getattr(item, "module", None)
        if hasattr(module, "browser_run"):
            item.add_marker(pytest.mark.xdist_group(module.__name__))


def pytest_configure(config):
    _one_scan(config)
    #: The workers read the command line again, not the option changed here, so they are told through the environment.
    #: By `workerinput`, not the environment: a pytest that a test starts inherits a worker's name and is not one.
    if hasattr(config, "workerinput"):
        config.option.loadgroup = config.option.loadgroup or "TESSELLATE_LOADGROUP" in os.environ
    elif getattr(config.option, "dist", "no") == "load":
        config.option.dist = "loadgroup"
        os.environ["TESSELLATE_LOADGROUP"] = "1"
    if os.environ.get("CI") and not os.environ.get("PYTEST_XDIST_WORKER"):
        _CI_RUN[:] = [config]
    _test_map.register(config)
    if os.environ.get("TESSELLATE_SIM_CACHE") or os.environ.get("PYTEST_XDIST_WORKER"):
        return

    os.environ["TESSELLATE_SIM_CACHE"] = tempfile.mkdtemp(prefix="tessellate-sim-")
    config._tessellate_sim_cache = os.environ["TESSELLATE_SIM_CACHE"]


def pytest_unconfigure(config):
    folder = getattr(config, "_tessellate_sim_cache", None)
    if folder:
        shutil.rmtree(folder, ignore_errors=True)
        os.environ.pop("TESSELLATE_SIM_CACHE", None)


# --- one copy of each source file, however many test modules read it ----------
#
# About 145 test modules read a frontend file into a module-level constant
# (`SRC = (ROOT / "frontend" / "js" / "whiteboard.js").read_text(...)`: 36 of
# them index.html, 24 whiteboard.js, and so on). Every call decoded a fresh
# copy, and the module keeps it for the whole session, so collection alone held
# 180 MB of identical strings in every pytest-xdist worker (measured with
# tracemalloc: 181 MB under `codecs`, of 437 MB traced; about 650 MB RSS before
# the first test ran). Strings are immutable, so handing every caller the same
# object is invisible to the tests and drops that to the 11 MB the files
# really are. Keyed by size and mtime so a test that writes one of these files
# still reads what it wrote. The repo-scanning tests (`tests/_repo_files.py`)
# read every `src/` and `tests/` file and some of `docs/` between them, so those
# trees share the same cache; `errors` is part of the key because a scanner
# that reads with `errors="replace"` gets different text from one that does not.

_REPO = Path(__file__).resolve().parents[1]
_INDEX_HTML = _REPO / "frontend" / "index.html"
_SURFACE_SCRIPT = re.compile(r'<script type="text/x-surface"([^>]*)>(.*?)</script>', re.S)
_SHARED_PREFIXES = tuple(str(_REPO / d) + os.sep for d in ("frontend", "src", "docs", "tests"))
_real_read_text = Path.read_text
_shared_texts: dict[tuple, str] = {}


def _read_text_once(self, encoding=None, errors=None):
    try:
        if str(self.resolve()).startswith(_SHARED_PREFIXES):
            st = self.stat()
            key = (str(self), encoding, errors, st.st_mtime_ns, st.st_size)
            text = _shared_texts.get(key)
            if text is None:
                text = _real_read_text(self, encoding, errors)
                if self.resolve() == _INDEX_HTML:
                    # A surface fetched on demand (Settings' body, `data-src`) is
                    # put back inside its script first (tests/_surface_assets.py).
                    text = inline_surfaces(text)
                    # The page keeps each surface's markup as raw text in a
                    # `<script type="text/x-surface">` so the parser makes no
                    # nodes for it at boot (settings-body.js). The lints that
                    # read it for ids, classes and structure see the markup
                    # where it always was, a `<template data-surface>`, so
                    # none of them loses a surface; the raw form is held by
                    # tests/test_surface_scripts.py, which reads the file.
                    text = _SURFACE_SCRIPT.sub(r"<template\1>\2</template>", text)
                _shared_texts[key] = text
            return text
    except OSError:
        pass  # let the real call raise the error the test expects
    return _real_read_text(self, encoding, errors)


Path.read_text = _read_text_once


@pytest.fixture(scope="session")
def repo_tree():
    """`repo_files` from `tests/_repo_files.py`: the checkout walked once per
    process, filtered per call. A scanner that builds its file list at import
    (for `parametrize`) imports the function; one that scans inside a test can
    take this fixture instead."""
    from tests._repo_files import repo_files

    return repo_files


@pytest.fixture(autouse=True)
def _own_run_folder(tmp_path, monkeypatch):
    """A test that starts a server claim writes a running-copies record
    (core/run_records.py); it goes to the test's folder, never the
    developer's own per-user one."""
    monkeypatch.setenv("TESSELLATE_RUN_DIR", str(tmp_path / "_run"))


@pytest.fixture(autouse=True)
def _no_quiet_window(monkeypatch):
    """A test signs in and asks for a model at once; the two minutes the app keeps
    after sign-in (core/model_gate.py) are tested in test_quiet_start_l6457.py."""
    from tessellate.core import model_gate

    monkeypatch.setattr(model_gate, "QUIET_SECONDS", 0.0)


@pytest.fixture(autouse=True)
def _parse_in_place(monkeypatch):
    """The app reads uploads in a child process (core/parse_guard.py); the
    suite's fake parsers live in `sys.modules`, which a child cannot see, so
    they run in place. tests/test_parse_guard.py clears this to test the child."""
    monkeypatch.setenv("TESSELLATE_PARSE_INLINE", "1")


@pytest.fixture(autouse=True)
def _no_tracer_left_behind():
    """A test that leaves a tracer, a profiler or tracemalloc on slows every later test in its worker (the CPU-budget
    tests read thread time: L-general-570). The state before is the baseline, so a coverage run's own tracer stays."""
    import tracemalloc

    before = (sys.gettrace(), sys.getprofile(), tracemalloc.is_tracing())
    yield
    after = (sys.gettrace(), sys.getprofile(), tracemalloc.is_tracing())
    if after != before:
        sys.settrace(before[0])
        sys.setprofile(before[1])
        if before[2] is False and after[2]:
            tracemalloc.stop()
        pytest.fail("the test left a tracer, profiler or tracemalloc changed: put it back in a finally", pytrace=False)


#: The suite's fixed day (a Saturday, the same day `_frozen_clock.FIXED_NOW` uses).
SUITE_DAY = date(2026, 8, 1)


@pytest.fixture(autouse=True)
def _fixed_day(monkeypatch):
    """No test reads the real calendar through `clock.today()` (CLAUDE.md
    section 8: tests use a fixed clock). The chat reply seed carries the day,
    so composer wording flipped between runs (1693 a, 8 failures on 2026-11-07).
    A test that sets its own day with `monkeypatch.setattr(clock, "today", ...)`
    runs after this fixture and wins."""
    from tessellate.core import clock

    monkeypatch.setattr(clock, "today", lambda: SUITE_DAY)


@pytest.fixture(autouse=True)
def _unpin_clock():
    """A module imported under `pin_clock` keeps the pinned clock past the test."""
    yield
    from tests._clock import unpin_late_imports

    unpin_late_imports()


@pytest.fixture(autouse=True)
def _forget_the_reported_locale():
    """A request's locale is kept in memory for readers that take none (`recognise.note_locale`); a test that
    posted "en-US" must not make the next test's "3/4" month first."""
    yield
    from tessellate.ai import recognise

    recognise._HEMISPHERE["reported"] = None  # noqa: SLF001


@pytest.fixture(autouse=True)
def _no_repo_data_folder():
    """A test that builds the app's config without `app_state` falls back to
    `./data`, which is the repo's own folder when pytest runs from the root
    (four `test_mcp_server` tests did, seen as an untracked `data/` after CI).
    It clears the folder, and in a serial run fails the test that made it. Under
    xdist the workers share the folder, so a leak in one would fail whichever
    test in another worker was running beside it: there it only cleans up, and
    `pytest -p no:xdist <file>` names the offender."""
    folder = Path(__file__).resolve().parents[1] / "data"
    existed = folder.exists()
    yield
    if not existed and folder.exists():
        shutil.rmtree(folder, ignore_errors=True)
        if not os.environ.get("PYTEST_XDIST_WORKER"):
            pytest.fail("this test wrote the repo's data/ folder: use the app_state fixture (or TESSELLATE_DATA_DIR)")


@pytest.fixture()
def unlocked_vault(app_state):
    """A key loaded, for a test that writes a private row: its tags and text
    are sealed at the flush (L-general-779), so a locked vault refuses the
    write (SealedWriteRefused). `app_state` closes the vault after the test."""
    vault.set_key(crypto.new_dek())
    yield


@pytest.fixture(scope="session")
def _db_template(tmp_path_factory):
    """One fresh notebook database, built once per process by the app's own start and copied for each test: making
    the schema, its indexes and the search tables anew cost about 0.1 s in each of 21,000 tests. It is what a second
    start of a new notebook opens. A test that is about creating one builds its own `DatabaseManager`."""
    path = tmp_path_factory.mktemp("db-template") / "tessellate.db"
    DatabaseManager(path).engine.dispose()  # the last close folds the log into the file
    assert not Path(f"{path}-wal").exists(), "the template's write-ahead log was not folded in"
    return path


@pytest.fixture()
def app_state(tmp_path, monkeypatch, _db_template):
    """Fresh singletons pointed at a temp dir. Yields the ConfigManager."""
    # Make sure a developer's real .env can't leak into tests.
    monkeypatch.setenv("TESSELLATE_DATA_DIR", str(tmp_path / "data"))
    deps.reset_app_state()
    model_manager.reset_jobs()
    # The vault's key is module-level too: a test that unlocked it left the
    # next test in the same process reading private notes with a stale key
    # ("couldn't be decrypted" where "unlock to read it" was asserted), which
    # only showed once the suite ran in parallel and the order changed.
    vault.close()
    # So is the time of the last request: left from the test before, it made this one's start-up work wait out the
    # calm second on the main thread, a second of sleep in thousands of tests (L-general-7501).
    afterunlock.pulse["at"] = 0.0
    # Process-global like the log buffer, so it leaks between tests exactly the
    # way the job registry does, and a test asserting "no jobs have finished"
    # would otherwise pass or fail on what ran before it.
    taskhistory.clear()
    # The app's start enqueues the speller's one-per-process warm-up on the job
    # pool; whichever test first started an app saw it in `/tasks` ("Warm: warm
    # the spelling lists"), so test_tasks passed or failed on the order a worker
    # ran its files in. No test wants the job, and the lists load on first use.
    spelling._WARMED["started"] = True
    # The same for the insight reads' warm-up (L-general-169): its "Warming up" run
    # reached the history tests' lists (test_process_ledger).
    from tessellate.ai import warm_reads

    warm_reads._DONE.update(ran=True, at=None)
    # The extras installer's one-at-a-time record is process-global too: an
    # install a test queued and the pool then dropped (or a removal still
    # running at teardown) stayed "running" for the next test, which saw
    # "Installing ... (needle)" in `/tasks`.
    extras.reset_for_tests()
    (tmp_path / "data").mkdir(exist_ok=True)
    database = tmp_path / "data" / _db_template.name
    with pytest.MonkeyPatch.context() as start:
        if not database.exists():
            shutil.copyfile(_db_template, database)
            selfcheck.observe_start(tmp_path / "no-database-yet")  # to the app this is still a first start
            # A start's catch-up of the search table reads an empty notebook here and writes nothing.
            # Held off for this one start only: a reload, or a test's own start, runs it.
            start.setattr(DatabaseManager, "_ensure_search_index", lambda self: None)
        deps.init_app_state(data_dir=tmp_path / "data")
    # The last confirmed card's Undo is process-global: a card a test confirmed
    # answered the next test's bare "undo" ("Undone: add the note ..."), so the
    # keys line it asserts depended on what ran before it.
    from tessellate.ai import consent_store

    consent_store.reset_for_tests()
    # A sign-in from a new device on the network is held up to 45 s for this
    # computer's Allow. No test answers it unless it means to, so each one
    # that reached the hold sat out the whole wait (47 s for the IPv6 throttle
    # test, CI time 1102). A test about the wait sets its own.
    from tessellate.api import routes_auth

    monkeypatch.setattr(routes_auth, "DEVICE_WAIT_SECONDS", 0.3)
    yield deps.get_config()
    # A worker the test started (the embedding warm-up after a capture, a
    # caption job after an attach) would otherwise rebuild the app state from
    # the repo's `data/` once it is reset.
    jobs.shutdown(2.0)
    for late in jobs.join_threads():
        at = "".join(traceback.format_stack(sys._current_frames().get(late.ident), 6)) if late.is_alive() else "ended"
        warnings.warn(f"the thread {late.name!r} outlived its test; it is at:\n{at}", stacklevel=1)
    extras.reset_for_tests()
    vault.close()
    deps.reset_app_state()
    model_manager.reset_jobs()
    taskhistory.clear()


@pytest.fixture()
def session(app_state):
    s = deps.get_db().session()
    yield s
    s.close()


def _started_app():
    """`create_app()`, with the Tidy badge's warm-up over: it reads the notebook on its own thread, and a test that
    counts scans or lists what runs would pass or fail on which came first."""
    from tessellate.api.app import create_app
    from tessellate.core import jobs

    app = create_app()
    for job in jobs._seated("thread"):
        if job.name == "tidy-warmup" and job.thread is not None:
            job.thread.join(10)
    return app


@pytest.fixture()
def client(app_state):
    """TestClient with ALL AI unavailable, proves capture and keyword
    search work with zero AI, and keeps results identical whether or not
    the developer happens to have Ollama running."""
    from tests.fakes import FakeEmbeddingService, FakeOllama

    deps.override_ai(
        ollama=FakeOllama(running=False),
        embeddings=FakeEmbeddingService(available=False),
    )
    return TestClient(_started_app())


@pytest.fixture()
def fake_ollama(app_state):
    from tests.fakes import FakeOllama

    fake = FakeOllama(running=True)
    deps.override_ai(ollama=fake)
    return fake


@pytest.fixture()
def fake_embeddings(app_state):
    from tests.fakes import FakeEmbeddingService

    fake = FakeEmbeddingService(available=True)
    deps.override_ai(embeddings=fake)
    return fake


@pytest.fixture()
def ai_client(app_state, fake_ollama, fake_embeddings):
    """TestClient with working (fake) AI: full Phase 2 behaviour.

    The categories the fake model names exist already: since L-general-600 a name the notebook
    lacks is a chip, never a write, so a test of "the model files it" starts from a notebook
    that has the category."""
    client = TestClient(_started_app())
    for name in ("Dad Jokes", "Shopping", "Sport Results", "Misc"):
        client.post("/categories", json={"name": name})
    return client


# --- a fake OpenAI-compatible transport (§6) ---------------------------------
#
# The fixtures live here so pytest finds them by name; `FakeResponse` and `sse`
# are ordinary helpers and live in `fakes_http.py`, because importing a *test*
# module to get them re-binds everything else that import carries, which is
# how `client` from `test_providers` came to shadow the `client` fixture above
# and silently decide which HTTP client three files' tests were handed.


@pytest.fixture
def capture_post(monkeypatch):
    """Swap `requests.post` inside the OpenAI client and record the payloads."""
    from tests.fakes_http import FakeResponse

    sent: list[dict] = []
    queued: list = []

    def fake_post(url, json=None, headers=None, stream=False, timeout=None):
        sent.append({"url": url, "json": json})
        return queued.pop(0) if queued else FakeResponse(payload={})

    monkeypatch.setattr("tessellate.ai.openai_client.requests.post", fake_post)
    return type("Capture", (), {"sent": sent, "queue": queued})()


@pytest.fixture
def openai_client(tmp_path, monkeypatch):
    """An `OpenAICompatClient` that can never reach the network. Its requests
    log a job run, so the data dir is a scratch one, never the repo's."""
    from tessellate.ai.openai_client import OpenAICompatClient

    monkeypatch.setenv("TESSELLATE_DATA_DIR", str(tmp_path))

    c = OpenAICompatClient(base_url="http://localhost:1234/v1")
    c._catalog = []
    c._context_lengths = {"m": 8192}
    return c


# --- no test may run pip ------------------------------------------------------
#
# The suite once installed torch. `EmbeddingService` auto-installs the
# "semantic" extra when the sentence-transformers backend is selected and the
# import fails, and one test reached that path with a real thread: the full
# run then carried a live `pip install sentence-transformers` for twenty
# minutes, `/debug/health` reported it as a running job (which failed
# test_debug_health), and the sandbox venv grew by 700 MB of packages
# CLAUDE.md says never to install. Every test that means to exercise the
# installer already fakes `extras.subprocess.Popen` itself (a monkeypatch
# inside the test overrides this one); everything else gets a Popen that
# refuses, so an accidental install is a loud failure instead of a silent
# download.


@pytest.fixture(autouse=True)
def _no_test_runs_pip(monkeypatch):
    from tessellate.core import extras

    # `extras.subprocess` is the one shared `subprocess` module, so a blanket
    # refusal broke every other Popen in the process: `platform.platform()`
    # runs `file` through it, and the support bundle test failed in isolation
    # while passing in the full run only because an earlier test had filled
    # platform's cache. Refuse pip; let everything else through.
    real_popen = extras.subprocess.Popen

    def guard(args, *rest, **kwargs):
        argv = args if isinstance(args, (list, tuple)) else [args]
        #: The command `pip`, not any text holding the letters: a temp file's
        #: random name ("tmpq7pipx2.js") failed a test on CI that way, 2026-10-12.
        if any(os.path.basename(str(part)).lower() in ("pip", "pip3", "pip.exe", "pip3.exe") for part in argv):
            raise RuntimeError(
                "a test reached the real installer; fake extras.subprocess.Popen "
                "or extras.start in the test (see conftest._no_test_runs_pip)"
            )
        return real_popen(args, *rest, **kwargs)

    monkeypatch.setattr(extras.subprocess, "Popen", guard)
    yield


# --- Brief 13: the harness fixtures (tests/test_harness_verifier_spec.py) -----
#
# Both are `FakeOllama` with a script, and both stand in for a *reported* small
# model behaviour rather than for a model in general:
#
# - `fake_model_with_paged_list` fetches one page and stops, which is the
#   behaviour CHAT_PLAN decision 10 is about. The run's paging nudge is what
#   gets it to page two, and the point of the spec is that the app does the
#   nudging rather than hoping.
# - `fake_model_that_loops` calls the same tool for ever, which is the shape
#   the run budget exists to bound.
#
# Neither says anything about what a real small model does with either prompt:
# every provider test here runs against a fake transport (CLAUDE.md section 4).


@pytest.fixture()
def fake_model_with_paged_list(app_state, fake_embeddings):
    """Pages `list_notes` twenty at a time, one page per turn, then reads one
    note and answers."""
    from tests.fakes import FakeOllama

    fake = FakeOllama(running=True)
    script: list[list[dict]] = []
    for page in range(4):
        script.append(
            [{"name": "list_notes", "arguments": {"offset": page * 20, "limit": 20}}]
        )
        script.append([])  # the round that answers, ending the turn
    script.append([{"name": "get_note", "arguments": {"note_id": 1}}])
    script.append([])
    fake.tool_script = script
    deps.override_ai(ollama=fake)
    return fake


@pytest.fixture()
def fake_model_that_loops(app_state, fake_embeddings):
    """Calls one tool for ever, and reports a thousand tokens a round.

    The token figures are the fixture's own, not a measurement: they are
    chosen so the budget in the spec (2,000 tokens) is reached in two rounds
    and the test is about the enforcement rather than about arithmetic.
    """
    from tests.fakes import FakeOllama

    fake = FakeOllama(running=True)
    fake.tool_script = [
        [{"name": "notebook_overview", "arguments": {}}] for _ in range(40)
    ]
    fake.stats = {**fake.stats, "prompt_tokens": 600, "output_tokens": 400}
    deps.override_ai(ollama=fake)
    return fake


@pytest.fixture(autouse=True)
def _forget_the_docker_probe():
    """`docker_available()` remembers its last answer for fifteen seconds, and
    a whole test session runs well inside fifteen seconds.

    Without this, one test that fakes a stopped daemon leaves "no" behind for
    every test after it that asks the real function, and which tests those are
    depends on the order they ran in. Cleared on both sides so a test is
    neither poisoned by its predecessor nor the thing that poisons its
    successor."""
    from tessellate.search import searxng_docker

    searxng_docker.forget_docker_daemon_state()
    yield
    searxng_docker.forget_docker_daemon_state()


@pytest.fixture(autouse=True)
def _no_real_keyring():
    """Secret settings (core/secrets_store.py) use the OS keyring when one is
    present; a developer's machine must never have a test write into theirs.
    Every test starts on a store with no keyring, so the owner-only file in the
    test's own data dir is used; a test that wants a keyring sets a fake."""
    from tessellate.core import pinstore

    pinstore.set_store(pinstore.Store())
    yield
    pinstore.set_store(None)


@pytest.fixture(autouse=True)
def _forget_the_ocr_probe():
    """`/models/status` remembers the OCR reader question for thirty seconds
    (routes_models.ocr_probe); a test that fakes a reader must not leave its
    answer to the next one. Read from `sys.modules`, as the fixture below."""
    def forget():
        module = sys.modules.get("tessellate.api.routes_models")
        if module is not None:
            module.forget_ocr_probe()

    forget()
    yield
    forget()


@pytest.fixture(autouse=True)
def _forget_ollama_down():
    """The refused-connection memory is module level; a test that refused one
    must not make the next test's Ollama look off. Read from `sys.modules`,
    not imported: importing it here reaches the config before a test's
    `app_state` does, and the default config writes the repo's `data/`."""
    def forget():
        module = sys.modules.get("tessellate.ai.ollama_client")
        if module is not None:
            module._down_until.clear()

    forget()
    yield
    forget()


@pytest.fixture(autouse=True)
def _forget_asked_image_readers():
    """`media_process._ASKED` is per run; a test's upload ids and hashed file
    names repeat in the next test's notebook (INBOX 1465)."""
    module = sys.modules.get("tessellate.core.media_process")
    if module is not None:
        module._ASKED.clear()
    yield
    if module is not None:
        module._ASKED.clear()


@pytest.fixture(autouse=True)
def _no_run_left_open():
    """The live runs are one list for the whole app. A test that stubs the thread a run is made on leaves its run in it,
    and a later test that asks for an empty list failed for it on every leg (`main`, 2026-12-25)."""
    yield
    module = sys.modules.get("tessellate.core.activity")
    if module is not None:
        module.clear()


@pytest.fixture(autouse=True)
def _forget_span_reviews():
    """`timeline_span` keeps a span's model review per process; a test's
    note ids repeat in the next test's notebook."""
    module = sys.modules.get("tessellate.api.timeline_span")
    if module is not None:
        module._SPAN_SAID.clear()
        module._SPAN_FLIGHTS.clear()
    yield
    if module is not None:
        module._SPAN_SAID.clear()
        module._SPAN_FLIGHTS.clear()


@pytest.fixture(autouse=True)
def _forget_greeting_flights():
    """`routes_insights._GREETING_FLIGHT` keeps a model greeting that ran past
    `GREETING_WAIT` for the next request of its block: on a slow runner one
    test's late flight answered the next test's greeting (CI 3.11, a night
    greeting read "Lunchtime already", a composed one read "ai")."""
    module = sys.modules.get("tessellate.api.routes_insights")
    if module is not None:
        module._GREETING_FLIGHT.clear()
    yield
    if module is not None:
        module._GREETING_FLIGHT.clear()


@pytest.fixture(autouse=True)
def _reset_the_librarian():
    """The librarian's Quit flag and hold are module level (one scheduler per
    process), so a test that pressed Quit left them set for every test after
    it in the same process, in whatever order that run happened to have.
    Cleared on both sides, like `_forget_the_docker_probe` above. See
    tests/test_autonomous_state_isolation.py.

    Every test app starts the scheduler and `jobs.join_threads` skips it (it
    names a stop), so it outlived its test: a pass it queued set `_working`,
    and a later test's /tasks listed an "autonomous" row (CI leg 2, c3d48412).
    Stopped and cleared here, as test_autonomous.py's own fixture does."""
    from tessellate.ai import autonomous

    autonomous.reset_state()
    yield
    autonomous.stop()
    autonomous._working.clear()
    autonomous.reset_state()
    from tessellate.ai import briefing

    briefing.stop()


@pytest.fixture(autouse=True)
def _release_fastapi_callable_caches():
    """Stop FastAPI's process-wide callable caches from pinning every test app.

    `fastapi.dependencies.models` keeps three `lru_cache`s (generator, async
    generator and coroutine classification, 4,096 entries each) keyed by the
    *identity* of each endpoint and dependency callable. `create_app()` defines
    its system routes (`/health`, `/openapi.json`, `/changelog`...) as closures
    over the `app` being built, so one cache entry holds that closure, the
    closure holds the `FastAPI` instance, and the instance holds every router,
    route context, pydantic field and the first request's lazily built
    `_EffectiveRouteContext` objects: about 8 MB per app. The caches only
    evict at 4,096 entries, so a test process kept a few hundred dead apps and
    every pytest-xdist worker climbed to 2 to 2.7 GB by the end of the suite
    (four of them filled a 16 GB CI runner, which then shut down mid-run).
    Measured with a per-test RSS plugin: 7 to 9 MB per test that builds an app,
    perfectly linear, and `gc.get_referrers` on a dead app ends at
    `_is_*_callable_cached`.

    The app itself does not leak: a real process builds one. Clearing between
    tests is the whole fix, and it is a clear, not a patch, so what a test
    sees is unchanged (the caches only memoise a classification that is cheap
    to recompute). Found by `cache_clear` rather than by name so a FastAPI
    release that renames or adds one of them is still covered."""
    yield

    models = sys.modules.get("fastapi.dependencies.models")
    if models is not None:
        for value in vars(models).values():
            clear = getattr(value, "cache_clear", None)
            if callable(clear):
                clear()


@pytest.fixture(autouse=True)
def _fresh_digest_context():
    """The digest keeps its per-answer state in context variables. The public
    entries run in a copy of the caller's context, but a helper called directly
    (`_pattern` reaches `_next_gap`, which appends to the gap leads) writes to
    the test's own context, and pytest runs every test of a worker in one. A
    test then read the leads an earlier one had used, so "a day ago" came out
    as another wording, depending on which tests shared the worker. Reset every
    one to its default per test."""
    from tessellate.ai import composer_digest, composer_digest_sentences

    # The variables live in the layer module they were moved to (K24); each is reset where it is defined.
    for module in (composer_digest, composer_digest_sentences):
        for var in vars(module).values():
            if isinstance(var, ContextVar):
                try:
                    var.set(Context().run(var.get))  # a fresh context answers with the variable's own default
                except LookupError:
                    # A variable with no default has nothing an earlier test could
                    # have left behind, so there is nothing to reset.
                    continue


@pytest.fixture(autouse=True)
def _interpreter_state_guard():
    """L-general-570: a test that leaves a tracer, a profiler, tracemalloc or
    the collector changed makes every later test of the worker slower (a CPU
    budget test billed 5.8 s for 0.1 s of work on one CI worker). Record the
    state before the test (coverage installs its own tracer at session start,
    so the baseline is whatever is there, not None) and fail the test that
    leaves any of it different, naming what changed and restoring it so the
    next test starts clean."""
    import gc
    import tracemalloc

    before = (sys.gettrace(), sys.getprofile(), tracemalloc.is_tracing(), gc.isenabled(), gc.get_threshold())
    yield
    after = (sys.gettrace(), sys.getprofile(), tracemalloc.is_tracing(), gc.isenabled(), gc.get_threshold())
    if after == before:
        return
    names = ("sys.gettrace()", "sys.getprofile()", "tracemalloc.is_tracing()", "gc.isenabled()", "gc.get_threshold()")
    changed = [f"{n}: {b!r} -> {a!r}" for n, b, a in zip(names, before, after) if b != a]
    sys.settrace(before[0])
    sys.setprofile(before[1])
    if before[2] != after[2]:
        tracemalloc.start() if before[2] else tracemalloc.stop()
    (gc.enable if before[3] else gc.disable)()
    gc.set_threshold(*before[4])
    pytest.fail("test left interpreter state changed (" + "; ".join(changed) + "); restore it in a finally", pytrace=False)


@pytest.fixture()
def open_vault(session):
    """An unlocked private vault for one test, locked again afterwards."""
    vault.close()
    vault.create(session, "test-passphrase")
    session.commit()
    yield
    vault.close()


def pytest_runtest_logfinish(nodeid, location):
    """Drop what each model remembers about the finished test's engine (tests/test_engine_memory.py): a long worker
    held every engine it had opened, 908 MB against 660 MB over 1,600 tests."""
    from tessellate.core.database import Base

    for mapper in Base.registry.mappers:
        mapper.__dict__.pop("_compiled_cache", None)
