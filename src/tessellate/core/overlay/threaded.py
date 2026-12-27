"""What the Windows and X11 hosts share: one window on its own thread, driven by calls from any thread.

A subclass makes the window in `_run` through `_brought_up`, draws in `_apply`, and says how its loop is
woken (`_signal`) and asked to close (`_ask_close`).
"""

from __future__ import annotations

import logging
import queue
import threading
from typing import Any, Callable

from tessellate.core import jobs
from tessellate.core.overlay import pacing

#: What `on_event` hears: (kind, screen x, screen y) -> the next wake in ms, or None.
EventHandler = Callable[[str, int, int], "int | None"]


class ThreadedHost:
    THREAD_NAME = "tessellate-overlay"
    START_TIMEOUT = 10.0
    #: The subclass's own logger, so a line names the platform's module.
    log = logging.getLogger(__name__)

    def __init__(self, w: Any, on_event: EventHandler | None = None, on_exit: Callable[[], Any] | None = None, *, through: bool = False) -> None:
        #: A window no click reaches (the remark bubble, `bubble.py`).
        self.through = through
        self.w = w
        self.on_event = on_event
        #: Called once, on the overlay thread, when its loop ends without `stop`
        #: having been asked for (the thread died after a good start).
        self.on_exit = on_exit
        self._stopping = False
        self._thread: threading.Thread | None = None
        self._ready = threading.Event()
        self._error: str | None = None
        self._queue: queue.SimpleQueue[tuple[Any, ...]] = queue.SimpleQueue()
        self.hwnd: int | None = None
        self._tid: int | None = None
        self._size = (0, 0)
        self.pos = (0, 0)
        self.visible = False
        self._drawn = False
        self._late = False  # `start` waited out its time while the thread was still setting up
        self._logged_ok = False
        self.pacer = pacing.Pacer()  # a moving figure wakes on a 60 Hz grid (pacing.py)

    # --- life ------------------------------------------------------------------

    def _spawn(self) -> threading.Thread:
        return jobs.thread(self.THREAD_NAME, self._run)

    def start(self, timeout: float | None = None) -> bool:
        """Make the window on its own thread; True once it exists."""
        if self._thread is not None:
            return self.alive
        timeout = self.START_TIMEOUT if timeout is None else timeout
        self._thread = self._spawn()
        if not self._ready.wait(timeout):
            #: Not a failure: a cold start loads the frames for longer than the wait (owner report 2026-12-21: ready at
            #: 10.7 s against a 10 s wait, so the window was closed and the card showed on the first minimise). The owner
            #: asks `starting` and adopts the window when it comes; a real setup error later reaches `on_exit`.
            self._late = True
            self.log.warning("overlay: the window thread did not start within %.1f s, still waiting for it", timeout)
            return False
        if self._error:
            self.log.warning("overlay: the window could not be made (%s)", self._error)
            return False
        return True

    @property
    def alive(self) -> bool:
        return bool(self._thread and self._thread.is_alive() and self.hwnd)

    @property
    def starting(self) -> bool:
        """The window thread is still setting up, with no error and nobody having stopped it: it may yet come."""
        return bool(self._thread and self._thread.is_alive() and not self._ready.is_set() and not self._error and not self._stopping)

    def stop(self, timeout: float = 1.0) -> bool:
        """Ask the window to close, then wait for its thread. True when it ended in time."""
        thread = self._thread
        if thread is None:
            return True
        self._stopping = True
        self._ask_close()
        thread.join(timeout)
        ended = not thread.is_alive()
        if not ended:
            self.log.warning("overlay: the window thread did not end within %.1f s", timeout)
        return ended

    def _brought_up(self, make: Callable[[], Any]) -> bool:
        """On the window's thread: run `make`, tell the owner, and answer whether the loop is to be run."""
        try:
            make()
            if self._stopping:
                #: Given up on before the window was made (L-general-114): its owner is gone, so the ready path is not run.
                self.log.warning("overlay: the window came up after it was given up on, closing it")
                self._ready.set()
                self._teardown()
                return False
            if self.on_event is not None:
                #: Once, on this thread, with the window made: the owner builds what
                #: needs this thread's dpi awareness. An exception is a failed start.
                self.on_event("ready", 0, 0)
        except Exception as exc:  # noqa: BLE001 - reported to start(); the coordinator falls back
            self.log.warning("overlay: setup failed", exc_info=True)
            self._error = f"{type(exc).__name__}: {exc}"
            self._ready.set()
            self._teardown()
            if self._late and self.on_exit is not None and not self._stopping:
                try:
                    self.on_exit()  # `start` gave up waiting and the owner adopted the window: it learns it is not coming
                except Exception:  # noqa: BLE001
                    self.log.warning("overlay: the exit callback failed", exc_info=True)
            return False
        self._ready.set()
        return True

    # --- calls from any thread ------------------------------------------------------

    def _call(self, *command: Any) -> None:
        if threading.get_ident() == self._tid:
            self._apply(command)
            return
        self._queue.put(command)
        self._signal()

    def present(self, bgra: bytes, width: int, height: int, x: int, y: int) -> None:
        """Draw a premultiplied BGRA frame with its top-left at (x, y)."""
        self._call("present", bgra, int(width), int(height), int(x), int(y))

    def move(self, x: int, y: int) -> None:
        self._call("move", int(x), int(y))

    def show(self) -> None:
        self._call("show")

    def hide(self) -> None:
        self._call("hide")

    def wake(self, ms: int) -> None:
        self._call("wake", int(ms))

    def cursor(self, idc: int) -> None:
        """The pointer's shape over the window: a system cursor id (`IDC_SIZENWSE`, ...), 0 for the arrow."""
        self._call("cursor", int(idc))

    # --- the platform's own -----------------------------------------------------------

    def _run(self) -> None:
        raise NotImplementedError

    def _apply(self, command: tuple[Any, ...]) -> None:
        raise NotImplementedError

    def _signal(self) -> None:
        raise NotImplementedError

    def _ask_close(self) -> None:
        raise NotImplementedError

    def _teardown(self) -> None:
        raise NotImplementedError
