"""An answer that is served at once, from the last look, while a fresh look runs.

For a status that is milliseconds on a healthy machine and seconds on one whose
other half is hung: the OCR readers ask `tesseract` twice and the model runner
once, and took 5041 ms in the owner's log of 2026-12-22 (a runner heard from
half a minute ago that then hung: its list's timeout).
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import Generic, TypeVar

from tessellate.core import jobs as bgpool

T = TypeVar("T")


class LastAnswer(Generic[T]):
    """`ask()` waits `budget` seconds for its own look, then serves the last answer.

    `key` says whose answer it is (another model manager is another install's):
    a last answer kept under another key is never served.
    """

    def __init__(self, name: str, look: Callable[[], T], key: Callable[[], object], budget: float = 0.25) -> None:
        self.name = name
        self.look = look
        self.key = key
        self.budget = budget
        self._known: tuple[object, T] | None = None

    def _run(self, box: dict, done: threading.Event) -> None:
        try:
            key = self.key()
            box["value"] = self.look()
            self._known = (key, box["value"])
        except Exception as exc:  # noqa: BLE001  # re-raised to whoever waited for it
            box["error"] = exc
        finally:
            done.set()

    def prewarm(self) -> None:
        """The first look, on its own thread, so the first ask finds an answer known."""
        bgpool.thread(self.name, lambda: self._run({}, threading.Event()))

    def ask(self, settled: bool = False) -> tuple[T, bool]:
        """The answer, and whether a look is still running behind it. `settled` waits
        however long that takes; so does the first ask of all, with no last answer."""
        box: dict = {}
        done = threading.Event()
        known = self._known
        if settled or known is None or known[0] is not self.key():
            self._run(box, done)
        else:
            bgpool.thread(self.name, lambda: self._run(box, done))
            if not done.wait(self.budget):
                return known[1], True
        if "error" in box:
            raise box["error"]
        return box["value"], False
