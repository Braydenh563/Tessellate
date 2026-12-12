"""L-general-114, the owner's Windows log: "the window thread did not start within 10.0 s", "did not end within 1.0 s", the card
window took over, and then the late thread fired `ready` into the torn-down runner: `_apply` asserted, "overlay: setup failed".

A fake host that never reports ready until told to; a fixed clock. Real Windows is not run here."""

from __future__ import annotations

import logging
from typing import Any

from tessellate.core.overlay import host as host_mod
from tessellate.core.overlay.runner import OverlayRunner


class _LateHost:
    """Starts late: `start` times out, and the thread's events come after the owner stopped."""

    last: "_LateHost | None" = None

    def __init__(self, w: Any, on_event: Any = None, on_exit: Any = None) -> None:
        self.on_event = on_event
        self.calls: list[str] = []
        _LateHost.last = self

    def start(self, timeout: float = 10.0) -> bool:
        return False

    def stop(self, timeout: float = 1.0) -> bool:
        self.calls.append("stop")
        return False

    def __getattr__(self, name: str) -> Any:
        def call(*_a: Any, **_k: Any) -> None:
            self.calls.append(name)

        return call


class _Backend:
    Host = _LateHost

    def load(self) -> object:
        return object()

    def windows(self, *_a: Any, **_k: Any) -> list:
        return []


def test_a_start_that_timed_out_stays_inert_when_its_thread_comes_up_late(caplog):
    runner = OverlayRunner(backend=_Backend(), clock=lambda: 0.0)
    assert runner.start() is False
    late = _LateHost.last
    assert late is not None and late.on_event is not None
    with caplog.at_level(logging.WARNING):
        assert late.on_event("ready", 0, 0) is None
        assert late.on_event("tick", 0, 0) is None
    assert runner.engine is None and runner.sprites is None
    assert "setup failed" not in caplog.text


def test_apply_on_a_torn_down_runner_returns_instead_of_asserting():
    runner = OverlayRunner(backend=_Backend(), clock=lambda: 0.0)
    assert runner._apply(object()) is None  # type: ignore[arg-type]


def test_the_host_does_not_run_the_ready_path_once_it_was_given_up_on():
    seen: list[str] = []
    host = host_mod.OverlayHost(object(), on_event=lambda kind, x, y: seen.append(kind))
    host._setup = lambda: None  # type: ignore[method-assign]
    host._teardown = lambda: seen.append("teardown")  # type: ignore[method-assign]
    host._stopping = True
    host._run()
    assert seen == ["teardown"]
