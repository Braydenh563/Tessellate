"""The test modules share one copy of the long texts they read (`tests/_one_copy.py`)."""

from __future__ import annotations

from types import ModuleType

import pytest

from tests import _one_copy

LONG = 30_000


def _module(**names) -> ModuleType:
    module = ModuleType("made_up")
    vars(module).update(names)
    return module


def test_equal_long_texts_become_one_object() -> None:
    first = _module(JS="".join(["one copy "] * LONG), PARTS={"a": "".join(["two "] * LONG)})
    second = _module(CSS="".join(["one copy "] * LONG), PARTS=["".join(["two "] * LONG)])
    assert first.JS is not second.CSS, "two reads make two objects"
    _one_copy.share(first)
    _one_copy.share(second)
    assert second.CSS is first.JS
    assert second.PARTS[0] is first.PARTS["a"]


def test_nothing_else_of_a_module_changes() -> None:
    different, short, held = "x" * LONG, "short", {"n": 1, "s": "short"}
    module = _module(A=different, B="y" * LONG, SHORT=short, HELD=held, N=3)
    _one_copy.share(module)
    assert module.A == "x" * LONG and module.B == "y" * LONG
    assert module.SHORT is short and module.HELD is held and held == {"n": 1, "s": "short"} and module.N == 3


def test_the_run_shares_them_as_it_collects(request: pytest.FixtureRequest) -> None:
    """Every module is passed through `share` when it is collected: this one's own long constant is a kept copy."""
    assert _one_copy._kept.get(KEPT) is request.module.KEPT


KEPT = "".join(["kept while collecting "] * LONG)
