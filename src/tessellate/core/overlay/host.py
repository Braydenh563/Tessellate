"""The overlay's window and message loop: one layered popup on its own thread.

A `WS_POPUP` window with `WS_EX_LAYERED | TOOLWINDOW | TOPMOST | NOACTIVATE`:
no taskbar button, no Alt+Tab entry, never takes focus. It is drawn with
`UpdateLayeredWindow` (`ULW_ALPHA`) from a reusable DIB section holding
premultiplied BGRA, so the clear pixels are truly clear and, because Windows
does not hit-test alpha-0 pixels of a layered window, let clicks through.
A move is a bare `SetWindowPos` (position only); a redraw happens only when the
frame changes.

**Threads.** Win32 state belongs to the thread that made the window. Every
other thread calls `present`, `move`, `show`, `hide`, `wake` or `stop`, which
queue a command and `PostMessage(WM_APP + 1)` to the window; the window
procedure drains the queue. The loop blocks in `GetMessageW` (no sleep-and-poll)
and is woken by `SetTimer` only when the behaviour asks for a next step, so a
standing figure costs nothing between blinks.

**Never raises into Windows.** The window procedure is held in a module-level
reference (a garbage-collected callback crashes the process) and wrapped so any
exception is logged and answered with `DefWindowProcW`.

The thread opts into per-monitor-V2 dpi awareness for itself, so its pixels
are physical whatever the rest of the process (pywebview's system awareness) does.

Not run on Windows (the sandbox has none): the tests drive a fake `win32`.
"""

from __future__ import annotations

import ctypes
import logging
import queue
import threading
import time
from typing import Any, Callable

from tessellate.core import jobs
from tessellate.core.overlay import pacing
from tessellate.core.overlay import win32 as k

logger = logging.getLogger(__name__)

CLASS_NAME = "TessellateOverlayWindow"
#: Posted by other threads: "the queue has something".
WM_QUEUE = k.WM_APP + 1
#: Posted by the pace timer's thread: "a frame is due" (the answer to the high-resolution timer).
WM_PACE = k.WM_APP + 2
TIMER_ID = 1
#: A timer shorter than this is a busy loop (Windows rounds to about 15.6 ms anyway).
MIN_WAKE_MS = 10
#: A pace post this much before its due time is a stale one (timer wake-ups are never early).
PACE_EARLY_S = 0.003

#: window procedures in use, by host: kept alive for as long as Windows may call them.
_CALLBACKS: list[Any] = []

#: What `on_event` hears: (kind, screen x, screen y) -> the next wake in ms, or None.
EventHandler = Callable[[str, int, int], "int | None"]


class PaceTimer:
    """A high-resolution waitable timer and the thread that waits on it, for a moving figure (see
    `pacing.py` for why this and not `SetTimer`). `arm(delay)` fires once, `delay` seconds on, as a
    `WM_PACE` post to the window. The thread starts on the first arm and blocks with no timeout, so a
    resting figure costs it nothing; `close` fires the timer once more with the stop flag set."""

    def __init__(self, w: Any, post: Callable[[], Any]) -> None:
        self.w = w
        self.post = post
        self.handle = w.kernel32.CreateWaitableTimerExW(None, None, k.CREATE_WAITABLE_TIMER_HIGH_RESOLUTION, k.TIMER_ALL_ACCESS)
        if not self.handle:  # Windows before 10 1803 has no high-resolution flag: the caller keeps SetTimer
            raise OSError(f"no high-resolution timer (error {k.last_error()})")
        self.armed = False
        #: When the armed wait is due, on the host's clock; `_on_pace` drops a post that comes before it.
        self.due = 0.0
        self._stopped = False
        self._thread: threading.Thread | None = None

    def arm(self, delay: float) -> None:
        if self._thread is None:
            self._thread = jobs.thread("overlay-pace", self._wait, stop=self._wake)
        due = ctypes.c_longlong(-max(1, int(delay * 1e7)))  # negative: relative, in 100 ns
        self.armed = bool(self.w.kernel32.SetWaitableTimer(self.handle, ctypes.byref(due), 0, None, None, False))

    def _wake(self) -> None:
        """Quit-time stop for the wait thread: stop flag up, then fire the timer once so the wait returns."""
        self._stopped = True
        due = ctypes.c_longlong(-1)
        self.w.kernel32.SetWaitableTimer(self.handle, ctypes.byref(due), 0, None, None, False)

    def disarm(self) -> None:
        if self.armed:
            self.w.kernel32.CancelWaitableTimer(self.handle)
            self.armed = False

    def _wait(self) -> None:
        kernel32 = self.w.kernel32
        while not self._stopped:
            if kernel32.WaitForSingleObject(self.handle, 0xFFFFFFFF) != k.WAIT_OBJECT_0:
                return  # the handle failed: no more frames from here (the caller's SetTimer takes over)
            if not self._stopped:
                try:
                    self.post()
                except Exception:  # noqa: BLE001 - a post that fails is a skipped frame
                    logger.debug("overlay: pace post failed", exc_info=True)

    def close(self) -> None:
        thread = self._thread
        self._wake()
        if thread is not None:
            thread.join(1.0)
        self.w.kernel32.CloseHandle(self.handle)
        self.armed = False


def premultiplied_dib_bytes(width: int, height: int) -> int:
    """Bytes in a 32-bit bitmap of this size."""
    return int(width) * int(height) * 4


class OverlayHost:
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
        self._proc: Any = None
        self._screen_dc: Any = None
        self._mem_dc: Any = None
        self._bitmap: Any = None
        self._old_bitmap: Any = None
        self._bits = ctypes.c_void_p()
        self._size = (0, 0)
        self.pos = (0, 0)
        self.visible = False
        self._taskbar_msg = 0
        self._cursor = 0  # the system cursor over the window while the pointer is on the size handle; 0: the arrow
        self._handlers = self._build_handlers()
        self._drawn = False
        self._late = False  # `start` waited out its time while the thread was still setting up
        self._logged_ok = False
        self.pacer = pacing.Pacer()
        self._pace: PaceTimer | None = None
        self._pace_failed = False
        self._timer_set = False
        #: The clock the pacer's grid is on; tests replace it.
        self.monotonic: Callable[[], float] = time.monotonic

    # --- life ------------------------------------------------------------------

    def start(self, timeout: float = 10.0) -> bool:
        """Make the window on its own thread; True once it exists."""
        if self._thread is not None:
            return self.alive
        self._thread = jobs.thread("tessellate-overlay", self._run, stop=self.stop)
        if not self._ready.wait(timeout):
            #: Not a failure: a cold start loads the frames for longer than the wait (owner report 2026-12-21: ready at
            #: 10.7 s against a 10 s wait, so the window was closed and the card showed on the first minimise). The owner
            #: asks `starting` and adopts the window when it comes; a real setup error later reaches `on_exit`.
            self._late = True
            logger.warning("overlay: the window thread did not start within %.1f s, still waiting for it", timeout)
            return False
        if self._error:
            logger.warning("overlay: the window could not be made (%s)", self._error)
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
        """WM_CLOSE to the window, then wait for its thread. True when it ended in time."""
        thread = self._thread
        if thread is None:
            return True
        self._stopping = True
        if self.hwnd:
            self.w.user32.PostMessageW(self.hwnd, k.WM_CLOSE, 0, 0)
        thread.join(timeout)
        ended = not thread.is_alive()
        if not ended:
            logger.warning("overlay: the window thread did not end within %.1f s", timeout)
        return ended

    # --- calls from any thread ------------------------------------------------------

    def _call(self, *command: Any) -> None:
        if threading.get_ident() == self._tid:
            self._apply(command)
            return
        self._queue.put(command)
        if self.hwnd:
            self.w.user32.PostMessageW(self.hwnd, WM_QUEUE, 0, 0)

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

    def reassert(self) -> None:
        self._call("topmost")

    def cursor(self, idc: int) -> None:
        """The pointer's shape over the window: a system cursor id (`IDC_SIZENWSE`, ...), 0 for the arrow."""
        self._call("cursor", int(idc))

    # --- the window's thread ------------------------------------------------------------

    def _run(self) -> None:
        try:
            self._setup()
            if self._stopping:
                #: Given up on before the window was made (L-general-114): its owner is gone, so the ready path is not run.
                logger.warning("overlay: the window came up after it was given up on, closing it")
                self._ready.set()
                self._teardown()
                return
            if self.on_event is not None:
                #: Once, on this thread, with the window made: the owner builds what
                #: needs this thread's dpi awareness. An exception is a failed start.
                self.on_event("ready", 0, 0)
        except Exception as exc:  # noqa: BLE001 - reported to start(); the coordinator falls back
            logger.warning("overlay: setup failed", exc_info=True)
            self._error = f"{type(exc).__name__}: {exc}"
            self._ready.set()
            self._teardown()
            if self._late and self.on_exit is not None and not self._stopping:
                try:
                    self.on_exit()  # `start` gave up waiting and the owner adopted the window: it learns it is not coming
                except Exception:  # noqa: BLE001
                    logger.warning("overlay: the exit callback failed", exc_info=True)
            return
        self._ready.set()
        if not self._queue.empty():
            #: Commands made while the window was still being set up (a show) were never announced: no window to post to.
            self.w.user32.PostMessageW(self.hwnd, WM_QUEUE, 0, 0)
        if self._stopping:
            #: The owner gave up waiting (`start` timed out and `stop` ran) while this thread was still making
            #: the window and loading the frames, which a busy machine does slowly (INBOX 1692 k: ready one
            #: second after a 3 s wait). A window nobody holds must not stay on the desktop beside the card.
            logger.warning("overlay: the window came up after it was given up on, closing it")
            self._teardown()
            return
        try:
            self._pump()
        except Exception:  # noqa: BLE001 - the thread ends, the app does not
            logger.warning("overlay: the message loop failed", exc_info=True)
        finally:
            self._teardown()
        if self.on_exit is not None and not self._stopping:
            try:
                self.on_exit()
            except Exception:  # noqa: BLE001 - the thread is ending anyway
                logger.warning("overlay: the exit callback failed", exc_info=True)

    def _setup(self) -> None:
        u = self.w.user32
        self._tid = threading.get_ident()
        aware = getattr(u, "SetThreadDpiAwarenessContext", None)
        if aware is not None:
            try:
                aware(k.DPI_PER_MONITOR_V2)
            except Exception:  # noqa: BLE001 - an older Windows: pixels stay as the process has them
                logger.debug("overlay: per-monitor dpi awareness not set", exc_info=True)
        self._taskbar_msg = int(u.RegisterWindowMessageW("TaskbarCreated") or 0)
        instance = self.w.kernel32.GetModuleHandleW(None)
        self._proc = k.WNDPROC(self._wndproc)
        _CALLBACKS.append(self._proc)
        cls = k.WNDCLASSEXW()
        cls.cbSize = ctypes.sizeof(k.WNDCLASSEXW)
        cls.lpfnWndProc = self._proc
        cls.hInstance = instance
        cls.hCursor = u.LoadCursorW(None, k.IDC_ARROW)
        name = CLASS_NAME + "Bubble" if self.through else CLASS_NAME  # one class per window kind: registering twice fails
        cls.lpszClassName = name
        if not u.RegisterClassExW(ctypes.byref(cls)):
            raise OSError(f"RegisterClassExW failed (error {k.last_error()})")
        hwnd = u.CreateWindowExW(
            k.EX_STYLE | (k.WS_EX_TRANSPARENT if self.through else 0), name, "Tessellate companion", k.WS_POPUP, 0, 0, 1, 1, None, None, instance, None
        )
        if not hwnd:
            raise OSError(f"CreateWindowExW failed (error {k.last_error()})")
        self.hwnd = int(hwnd)
        self._screen_dc = self.w.user32.GetDC(None)
        self._mem_dc = self.w.gdi32.CreateCompatibleDC(self._screen_dc)

    def _pump(self) -> None:
        u = self.w.user32
        msg = k.MSG()
        while True:
            got = u.GetMessageW(ctypes.byref(msg), None, 0, 0)
            if got <= 0:
                return
            u.TranslateMessage(ctypes.byref(msg))
            u.DispatchMessageW(ctypes.byref(msg))

    def _teardown(self) -> None:
        g, u = self.w.gdi32, self.w.user32
        for step in (
            lambda: self._pace and self._pace.close(),
            lambda: self._old_bitmap and g.SelectObject(self._mem_dc, self._old_bitmap),
            lambda: self._bitmap and g.DeleteObject(self._bitmap),
            lambda: self._mem_dc and g.DeleteDC(self._mem_dc),
            lambda: self._screen_dc and u.ReleaseDC(None, self._screen_dc),
            lambda: self.hwnd and u.DestroyWindow(self.hwnd),
            lambda: u.UnregisterClassW(CLASS_NAME + "Bubble" if self.through else CLASS_NAME, self.w.kernel32.GetModuleHandleW(None)),
        ):
            try:
                step()
            except Exception:  # noqa: BLE001 - tearing down: keep going to the next resource
                logger.debug("overlay: a resource was not released", exc_info=True)
        self._bitmap = self._mem_dc = self._screen_dc = None
        self.hwnd = None
        self.visible = False
        if self._proc in _CALLBACKS:
            _CALLBACKS.remove(self._proc)
        #: The callback holds this host's bound method and the host holds it: Python 3.11 cannot collect
        #: through a ctypes thunk, so the host, its runner and their pictures were never freed (L-general-71).
        self._proc = None

    # --- the window procedure ----------------------------------------------------------

    def _wndproc(self, hwnd: Any, msg: int, wparam: int, lparam: int) -> int:
        try:
            handled = self._message(hwnd, msg, wparam, lparam)
            if handled is not None:
                return handled
        except Exception:  # noqa: BLE001 - an exception must never cross into Windows
            logger.warning("overlay: message %#x failed", msg, exc_info=True)
        return int(self.w.user32.DefWindowProcW(hwnd, msg, wparam, lparam) or 0)

    def _message(self, hwnd: Any, msg: int, wparam: int, lparam: int) -> int | None:
        """The result for a message this window handles, else None (DefWindowProcW)."""
        if self._taskbar_msg and msg == self._taskbar_msg:
            #: The taskbar was rebuilt (Explorer restarted): topmost is lost with it.
            self.reassert_now()
            self._event("taskbar")
            return 0
        handler = self._handlers.get(msg)
        return handler(hwnd, wparam) if handler else None

    def _build_handlers(self) -> dict[int, Callable[[Any, int], int | None]]:
        return {
            WM_QUEUE: self._on_queue,
            k.WM_TIMER: self._on_timer,
            WM_PACE: self._on_pace,
            k.WM_LBUTTONDOWN: self._on_down,
            k.WM_MOUSEMOVE: lambda _h, _w: self._answered("move"),
            k.WM_LBUTTONUP: self._on_up,
            k.WM_RBUTTONUP: lambda _h, _w: self._answered("right"),
            k.WM_MOUSEACTIVATE: lambda _h, _w: k.MA_NOACTIVATE,
            k.WM_SETCURSOR: self._on_setcursor,
            k.WM_DISPLAYCHANGE: self._on_display,
            k.WM_DPICHANGED: self._on_display,
            k.WM_SETTINGCHANGE: self._on_setting,
            k.WM_POWERBROADCAST: self._on_power,
            k.WM_CLOSE: self._on_close,
            k.WM_DESTROY: self._on_destroy,
        }

    def _on_setcursor(self, _hwnd: Any, _wparam: int) -> int | None:
        """Over the size handle the pointer is the diagonal resize cursor, as on the app's grip (the owner,
        2026-11-07: "the mouse cursor doesnt change when hovering over it"); elsewhere the class's arrow."""
        if not self._cursor:
            return None
        self.w.user32.SetCursor(self.w.user32.LoadCursorW(None, self._cursor))
        return 1

    def _answered(self, kind: str) -> int:
        self._event(kind)
        return 0

    def _on_queue(self, _hwnd: Any, _wparam: int) -> int:
        while True:
            try:
                command = self._queue.get_nowait()
            except queue.Empty:
                return 0
            try:
                self._apply(command)
            except Exception:  # noqa: BLE001 - one bad command leaves the rest
                logger.warning("overlay: command %s failed", command[0], exc_info=True)

    def _on_timer(self, hwnd: Any, _wparam: int) -> int:
        self.w.user32.KillTimer(hwnd, TIMER_ID)
        self._timer_set = False
        return self._answered("tick")

    def _on_pace(self, _hwnd: Any, _wparam: int) -> int:
        pace = self._pace
        if pace is None or not pace.armed:  # a frame posted before the timer was re-armed or cancelled
            return 0
        if self.monotonic() < pace.due - PACE_EARLY_S:  # a post from the wait before a re-arm: the real one follows
            return 0
        pace.armed = False
        return self._answered("tick")

    def _on_down(self, hwnd: Any, _wparam: int) -> int:
        self.w.user32.SetCapture(hwnd)
        return self._answered("down")

    def _on_up(self, _hwnd: Any, _wparam: int) -> int:
        self.w.user32.ReleaseCapture()
        return self._answered("up")

    def _on_display(self, _hwnd: Any, _wparam: int) -> int:
        self._event("display")
        self.reassert_now()
        return 0

    def _on_setting(self, hwnd: Any, wparam: int) -> int | None:
        if wparam == k.SPI_SETWORKAREA:
            return self._on_display(hwnd, wparam)
        return None

    def _on_power(self, _hwnd: Any, wparam: int) -> int:
        if wparam == k.PBT_APMSUSPEND:
            self._event("suspend")
        elif wparam == k.PBT_APMRESUMEAUTOMATIC:
            self.reassert_now()
            self._event("resume")
        return 1

    def _on_close(self, hwnd: Any, _wparam: int) -> int:
        self.w.user32.DestroyWindow(hwnd)
        self.hwnd = None
        return 0

    def _on_destroy(self, hwnd: Any, _wparam: int) -> int:
        self.w.user32.KillTimer(hwnd, TIMER_ID)
        self.w.user32.PostQuitMessage(0)
        return 0

    def _event(self, kind: str) -> None:
        if self.on_event is None:
            return
        x, y = k.cursor_pos(self.w)
        try:
            wake = self.on_event(kind, x, y)
        except Exception:  # noqa: BLE001 - a behaviour bug never reaches Windows
            logger.warning("overlay: handler failed on %s", kind, exc_info=True)
            return
        if wake is not None:
            self._set_timer(wake)

    def _set_timer(self, ms: int) -> None:
        """Wake after `ms`: a moving figure's next-frame ask on the pacing grid, any other as a `SetTimer`.
        One of the two is pending at a time."""
        ms = int(ms)
        pace = self._pace_timer() if self.pacer.paced(ms) else self._pace
        if pace is not None and self.pacer.paced(ms):
            if self._timer_set:
                self.w.user32.KillTimer(self.hwnd, TIMER_ID)
                self._timer_set = False
            now = self.monotonic()
            delay = max(0.0, self.pacer.next(now, ms) - now)
            pace.arm(delay)
            pace.due = now + delay
            return
        self.pacer.reset()
        if pace is not None:
            pace.disarm()
        self.w.user32.SetTimer(self.hwnd, TIMER_ID, max(MIN_WAKE_MS, ms), None)
        self._timer_set = True

    def _pace_timer(self) -> PaceTimer | None:
        if self._pace is None and not self._pace_failed:
            try:
                hwnd = self.hwnd
                self._pace = PaceTimer(self.w, lambda: self.w.user32.PostMessageW(hwnd, WM_PACE, 0, 0))
            except Exception as exc:  # noqa: BLE001 - the figure still moves, on the system tick
                logger.info("overlay: frame pacing unavailable, using the system timer (%s)", exc)
                self._pace_failed = True
        return self._pace

    # --- commands, on the window's thread -------------------------------------------------

    def _apply(self, command: tuple[Any, ...]) -> None:
        if not self.hwnd:
            return
        name = command[0]
        if name == "present":
            self._draw(*command[1:])
        elif name == "move":
            self._move(command[1], command[2])
        elif name == "show":
            self.w.user32.ShowWindow(self.hwnd, k.SW_SHOWNOACTIVATE)
            self.visible = True
            self.reassert_now()
            self._log_ok()
        elif name == "hide":
            self.w.user32.KillTimer(self.hwnd, TIMER_ID)
            self._timer_set = False
            if self._pace is not None:
                self._pace.disarm()
            self.w.user32.ShowWindow(self.hwnd, k.SW_HIDE)
            self.visible = False
        elif name == "wake":
            self._set_timer(command[1])
        elif name == "topmost":
            self.reassert_now()
        elif name == "cursor":
            self._cursor = int(command[1])
            self.w.user32.SetCursor(self.w.user32.LoadCursorW(None, self._cursor or k.IDC_ARROW))

    def reassert_now(self) -> None:
        if self.hwnd and self.visible:
            self.w.user32.SetWindowPos(self.hwnd, k.HWND_TOPMOST, 0, 0, 0, 0, k.SWP_TOPMOST)

    def _move(self, x: int, y: int) -> None:
        if (x, y) == self.pos:
            return
        self.pos = (x, y)
        self.w.user32.SetWindowPos(self.hwnd, None, x, y, 0, 0, k.SWP_MOVE)

    def _ensure_bitmap(self, width: int, height: int) -> None:
        if (width, height) == self._size and self._bitmap:
            return
        g = self.w.gdi32
        info = k.BITMAPINFO()
        header = info.bmiHeader
        header.biSize = ctypes.sizeof(k.BITMAPINFOHEADER)
        header.biWidth, header.biHeight = width, -height  # negative: top-down rows
        header.biPlanes, header.biBitCount, header.biCompression = 1, 32, k.BI_RGB
        bits = ctypes.c_void_p()
        bitmap = g.CreateDIBSection(self._screen_dc, ctypes.byref(info), k.DIB_RGB_COLORS, ctypes.byref(bits), None, 0)
        if not bitmap or not bits.value:
            raise OSError(f"CreateDIBSection failed (error {k.last_error()})")
        old = g.SelectObject(self._mem_dc, bitmap)
        if self._bitmap:
            g.DeleteObject(self._bitmap)
        else:
            self._old_bitmap = old
        self._bitmap, self._bits, self._size = bitmap, bits, (width, height)

    def _draw(self, bgra: bytes, width: int, height: int, x: int, y: int) -> None:
        if len(bgra) != premultiplied_dib_bytes(width, height):
            raise ValueError(f"frame is {len(bgra)} bytes, a {width}x{height} bitmap needs {premultiplied_dib_bytes(width, height)}")
        self._ensure_bitmap(width, height)
        ctypes.memmove(self._bits.value, bgra, len(bgra))
        blend = k.BLENDFUNCTION(k.AC_SRC_OVER, 0, 255, k.AC_SRC_ALPHA)
        at, size, origin = k.POINT(x, y), k.SIZE(width, height), k.POINT(0, 0)
        ok = self.w.user32.UpdateLayeredWindow(
            self.hwnd, self._screen_dc, ctypes.byref(at), ctypes.byref(size), self._mem_dc,
            ctypes.byref(origin), 0, ctypes.byref(blend), k.ULW_ALPHA,
        )
        if not ok:
            raise OSError(f"UpdateLayeredWindow failed (error {k.last_error()})")
        self.pos = (x, y)
        self._drawn = True

    def rect(self) -> tuple[int, int, int, int] | None:
        """The window's rectangle as Windows has it."""
        if not self.hwnd:
            return None
        r = k.wintypes.RECT()
        if not self.w.user32.GetWindowRect(self.hwnd, ctypes.byref(r)):
            return None
        return r.left, r.top, r.right, r.bottom

    def _log_ok(self) -> None:
        if self._logged_ok:
            return
        self._logged_ok = True
        logger.info(
            "overlay: layered window ok, rect=%s, exstyle=%#x (requested), drawn=%s",
            self.rect(), k.EX_STYLE, self._drawn,
        )
