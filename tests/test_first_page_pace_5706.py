"""The first page is not kept waiting by Python's own work (L-general-5706, 3,000 notes).

Measured on the first burst: a third of the interpreter went to looking for a date in sentences that hold none, in a
read of the notes that never paused for a page, and a start spent 0.9 s of 3.9 s on collections that found nothing.
"""

from __future__ import annotations

import gc
import inspect
import random
import subprocess
import sys

import pytest

import tessellate.__main__ as launcher
from tessellate.ai import kept_numbers_store, promises_read, recognise_holidays, recognise_windows
from tessellate.core import afterunlock, gcpace

try:
    from re import _constants as parts, _parser as parser
except ImportError:  # Python 3.10
    import sre_constants as parts
    import sre_parse as parser


def _said(tree, dice: random.Random) -> str:
    """One string the parsed pattern matches, look-arounds aside."""
    out = []
    for op, arg in tree:
        if op is parts.LITERAL:
            out.append(chr(arg))
        elif op is parts.NOT_LITERAL:
            out.append("x")
        elif op is parts.IN:
            kind, value = arg[0]
            out.append(str(dice.randint(1, 9)) if kind is parts.CATEGORY else chr(value if kind is parts.LITERAL else value[0]))
        elif op is parts.BRANCH:
            out.append(_said(dice.choice(arg[1]), dice))
        elif op is parts.SUBPATTERN:
            out.append(_said(arg[-1], dice))
        elif op in (parts.MAX_REPEAT, parts.MIN_REPEAT):
            least, most, inner = arg
            out.extend(_said(inner, dice) for _ in range(dice.randint(least, min(most, least + 1))))
        elif op not in (parts.AT, parts.ASSERT, parts.ASSERT_NOT):
            raise AssertionError(f"teach this test {op}")
    return "".join(out)


def test_no_time_phrase_is_skipped_by_the_quick_look() -> None:
    dice = random.Random(5706)
    tree = parser.parse(recognise_windows._DATE_PHRASE_SOURCE)
    said = {_said(tree, dice) for _ in range(20_000)}
    assert len(said) > 5_000
    assert [s for s in said if not recognise_windows._may_hold_time(s)] == []
    assert [s for s in said if not recognise_windows._may_hold_time(s.upper())] == []


def test_every_holiday_passes_the_quick_look() -> None:
    tree = parser.parse(recognise_holidays.HOLIDAY_NAMES)
    dice = random.Random(5706)
    assert all(recognise_windows._may_hold_time(_said(tree, dice)) for _ in range(2_000))


def test_a_sentence_that_holds_no_time_never_reaches_the_long_pattern(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(recognise_windows, "_date_phrase", lambda: pytest.fail("the long pattern was run"))
    assert recognise_windows.find("Ran 5 km in 27 minutes and felt fine.") == []
    assert recognise_windows.find("") == []


def test_numbers_read_behind_a_page_give_way_to_it(session, monkeypatch: pytest.MonkeyPatch) -> None:
    gave_way = []
    monkeypatch.setattr(kept_numbers_store, "read_ahead", lambda _session, turns: gave_way.append(turns))
    monkeypatch.setattr(kept_numbers_store, "everything", lambda _session: pytest.fail("read in one go"))
    kept_numbers_store._read_behind(kept_numbers_store.read_scope.scope(session))
    assert [type(turns) for turns in gave_way] == [afterunlock.Turns]


def test_the_promise_patterns_wait_for_their_warm_up() -> None:
    asked = "from tessellate.ai import promises_read as p; print(sum(x._compiled is not None for x in p._LAZY), len(p._LAZY))"
    done = subprocess.run([sys.executable, "-c", asked], capture_output=True, text=True, timeout=60, check=True)
    ready, every = map(int, done.stdout.split())
    assert ready == 0 and every > 40
    rests = []
    promises_read.make_ready(lambda: rests.append(1))
    assert len(rests) == len(promises_read._LAZY)
    assert all(p._compiled is not None for p in promises_read._LAZY)


@pytest.fixture
def pace():
    before = gc.get_threshold()
    yield
    gc.set_threshold(*before)
    gc.unfreeze()


def test_the_launcher_paces_the_collector_before_it_imports_the_app() -> None:
    body = inspect.getsource(launcher._run_server)
    assert 0 < body.index("gcpace.begin()") < body.index("import uvicorn") < body.index("import create_app")


def test_what_the_start_built_is_set_aside_once_the_app_is_paced(pace) -> None:
    frozen = gc.get_freeze_count()
    gcpace.settle()
    assert gc.get_freeze_count() == frozen
    gcpace.begin()
    assert gc.get_threshold() == gcpace.THRESHOLDS
    gcpace.settle()
    assert gc.get_freeze_count() > frozen + 1_000
