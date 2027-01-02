"""The app window on Windows: a size Snap can use, and a log that proves it.

L-general-433 and L861, the owner on Windows at 200% scaling (2560 by 1504 work
area): "I cant windows arrow key split screen with tessellate and another
application", and earlier "it looks like it is about to do it but then it
resets back". Windows snaps a window into half the screen only when its
smallest size fits there; a window that cannot shrink that far is snapped and
then pushed back out to its smallest size.

Causes found in pywebview 6.2.1's WinForms backend (`platforms/winforms.py`):

1. `SetProcessDPIAware()` makes the process system aware, so `GetDpiForWindow`
   is 192 at 200%, and pywebview hands WinForms `min_size` and the first
   `width`/`height` already in physical pixels (times dpi / 96). The form also
   has `AutoScaleMode.Dpi` with `AutoScaleDimensions` 96, so .NET Framework's
   auto scale multiplies them by two once more before the first show: 420 by
   500 became 1680 by 2000 (wider than half the work area, taller than all of
   it) and 1200 by 800 asked for 4800 by 3200.
2. The old fix set the smallest size again from the `shown` event only, so
   anything that scaled it again later (a dpi change, a second auto scale) was
   never undone, and its log line came before the server installed the log
   handlers, so it never reached the owner's log.

So: pywebview gets a smallest size (`CREATE_MIN`) that still fits a quarter
snap when scaled twice at 350%, the real one is set after the first show in
physical pixels and held to half the work area, a first window scaled past
the work area is brought back to the size asked, and a watcher on the form's
own size events logs every settled size with the smallest and largest size,
the frame styles, how long the window's thread took to answer, and every call
this app made on the window since the last line. A size that came back to
where it was with no call from this app is logged as a snap that went back.

L-general-547, the owner 2026-12-13 (snap now holds, but Win+Left "didnt stick
to the left but sat like a centimetre off the edge" and showed no Snap
Assist): at 200% the first window was 2400 by 1504 at 80,0, the whole work
area's height with an 80 px (about 1 cm) strip on the left, so a snap that did
not take left the window looking stuck just short of the edge; the first
window is now at most `FIRST_SHARE` of the work area, centred. Snap Assist
closes when the window is moved or resized after the snap, and Form's
MinimumSize setter calls SetWindowPos on the current bounds, so the smallest
size is never set again while the window is snapped, maximised or minimised,
and at most once per dpi. The styles Snap and Snap Assist need are put back
if anything took them off, and pywebview's `shadow` (a 1 px DWM frame margin
meant for frameless windows) is off for this framed window.

Full screen (the owner, 2026-12-22; L-general-3530): pywebview 6.2.1's
`toggle_fullscreen` leaves through the restore bounds, the border and the old
place, so a maximised window came back as a normal one bigger than the screen,
or moved twice on the way to maximised. `fullscreen_toggle` does its own on the
WinForms window: the window keeps its state, loses its frame and covers the
monitor; leaving puts the frame and the saved placement back, one move. A
window that comes out of maximised or minimised bigger than the work area is
brought back to the first size.

Nothing else runs on the window's thread except full screen, two short
`BeginInvoke`s and the size event, which only notes the time and bounds (no work, no log).
Unverified on real Windows: the fakes in tests/test_window_fit.py stand in for
the form and user32.
"""

from __future__ import annotations

import logging
import sys
import threading
import time
from typing import Any, Callable

from tessellate.core import jobs

logger = logging.getLogger(__name__)

#: The app window's smallest size in logical pixels (the pages lay out from 360 wide).
WINDOW_MIN = (420, 500)
#: The first window size asked of pywebview, logical.
WINDOW_SIZE = (1200, 800)
#: What pywebview gets at create: scaled twice at 350% it is 1470 by 980,
#: still under half of a 3840 by 2160 screen each way.
CREATE_MIN = (120, 80)

#: Seconds without a size event before a size counts as settled.
SETTLE = 0.4
#: Settled-size lines per session; the rest are counted, not logged.
MAX_LINES = 60
#: Seconds to wait for the window's thread to answer the probe.
PROBE_WAIT = 2.0

#: The largest share of the work area the first window takes each way, so it
#: never starts a strip short of an edge (L-general-547).
FIRST_SHARE = 0.9

#: pywebview's `shadow` for the app window: off, the native frame draws its own.
SHADOW = False

#: DwmSetWindowAttribute: no window animations while this is 1; corner and border.
DWMWA_TRANSITIONS_FORCEDISABLED = 3
DWMWA_WINDOW_CORNER_PREFERENCE, DWMWA_BORDER_COLOR = 33, 34
DWMWA_COLOR_NONE, DWMWA_COLOR_DEFAULT = -2, -1  # 0xFFFFFFFE, 0xFFFFFFFF as c_int

#: GWL_STYLE bits Snap needs (a sizing frame, a maximise box, a caption).
WS_THICKFRAME, WS_MAXIMIZEBOX, WS_CAPTION = 0x00040000, 0x00010000, 0x00C00000
#: With these two, the full set a native window has (WS_OVERLAPPEDWINDOW).
WS_MINIMIZEBOX, WS_SYSMENU = 0x00020000, 0x00080000
SNAP_STYLE = WS_THICKFRAME | WS_MAXIMIZEBOX | WS_MINIMIZEBOX | WS_CAPTION | WS_SYSMENU
#: SetWindowPos flags: no move, no size, no z-order, no activation, frame changed.
SWP_FRAME_ONLY = 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020
SWP_FRAMECHANGED, SWP_NOOWNERZORDER = 0x0020, 0x0200

#: The pywebview window calls this app makes that can move or size it.
WATCHED_CALLS = ("show", "hide", "restore", "maximize", "minimize", "toggle_fullscreen", "resize", "move")


def min_size_physical(
    min_logical: tuple[int, int], dpi: Any, work: tuple[int, int, int, int] | None
) -> tuple[int, int]:
    """`min_logical` in physical pixels at `dpi`, held to half the `work` area
    (left, top, right, bottom, physical) each way so a half or quarter snap fits."""
    scale = _scale(dpi)
    width, height = (int(round(v * scale)) for v in min_logical)
    if work is not None:
        half_w, half_h = (work[2] - work[0]) // 2, (work[3] - work[1]) // 2
        if half_w > 0:
            width = min(width, half_w)
        if half_h > 0:
            height = min(height, half_h)
    return width, height


def _scale(dpi: Any) -> float:
    try:
        scale = float(dpi) / 96.0
    except (TypeError, ValueError):
        return 1.0
    return scale if 0.5 <= scale <= 5.0 else 1.0


def first_bounds(
    size: tuple[int, int], dpi: Any, work: tuple[int, int, int, int] | None
) -> tuple[int, int, int, int] | None:
    """The first window's bounds (x, y, width, height, physical): `size` at
    `dpi`, no bigger than the work area, centred in it. None without a work area."""
    if work is None:
        return None
    scale = _scale(dpi)
    work_w, work_h = work[2] - work[0], work[3] - work[1]
    if work_w <= 0 or work_h <= 0:
        return None
    width = min(int(round(size[0] * scale)), int(work_w * FIRST_SHARE))
    height = min(int(round(size[1] * scale)), int(work_h * FIRST_SHARE))
    return work[0] + (work_w - width) // 2, work[1] + (work_h - height) // 2, width, height


def snap_style(style: int) -> int:
    """`style` (GWL_STYLE) with every bit Snap, Snap Assist and Win+Up need."""
    return (style & 0xFFFFFFFF) | SNAP_STYLE


def refit_allowed(normal: bool, arranged: bool, dpi: int, refit_dpis: set[int]) -> bool:
    """Whether the smallest size may be set again: only on a plain (not snapped,
    maximised or minimised) window, once per dpi, since Form.MinimumSize's setter
    moves the window to its own bounds and that ends a snap and its Snap Assist."""
    return normal and not arranged and dpi not in refit_dpis


def oversized(current: tuple[int, int], asked: tuple[int, int], work: tuple[int, int, int, int] | None) -> bool:
    """True when the shown window is past the work area or well past the size
    asked (a second scale doubles it): the first-show size fix applies."""
    if work is not None and (current[0] > work[2] - work[0] or current[1] > work[3] - work[1]):
        return True
    return current[0] > asked[0] * 1.25 or current[1] > asked[1] * 1.25


def past_work(width: int, height: int, work: tuple[int, int, int, int] | None) -> bool:
    """Bigger than the work area both ways: a window that only looks maximised."""
    return work is not None and width > work[2] - work[0] and height > work[3] - work[1]


def monitor_rects(user32: Any, handle: int) -> tuple[tuple[int, int, int, int], tuple[int, int, int, int]] | None:
    """The whole screen and the work area (left, top, right, bottom, physical) of
    the monitor that holds the window, or None."""
    import ctypes
    import ctypes.wintypes as wt

    class _MonitorInfo(ctypes.Structure):
        _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", wt.RECT), ("rcWork", wt.RECT), ("dwFlags", wt.DWORD)]

    monitor = user32.MonitorFromWindow(handle, 2)  # MONITOR_DEFAULTTONEAREST
    info = _MonitorInfo()
    info.cbSize = ctypes.sizeof(_MonitorInfo)
    if not monitor or not user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
        return None
    screen, work = ((r.left, r.top, r.right, r.bottom) for r in (info.rcMonitor, info.rcWork))
    return screen, work


def monitor_work(user32: Any, handle: int) -> tuple[int, int, int, int] | None:
    """The work area of the monitor that holds the window, or None."""
    rects = monitor_rects(user32, handle)
    return None if rects is None else rects[1]


def _dotnet() -> dict[str, Any]:
    """The .NET names pywebview's WinForms backend loaded, through pythonnet."""
    from System import Func, Type  # type: ignore[import-not-found]
    from System.Drawing import Rectangle, Size  # type: ignore[import-not-found]

    return {"delegate": Func[Type], "size": Size, "rect": Rectangle}


def _user32() -> Any:
    if sys.platform != "win32":
        return None
    import ctypes

    return ctypes.windll.user32


def _is_normal(state: Any) -> bool:
    """FormWindowState.Normal is 0; pythonnet's enum takes int() and str()."""
    try:
        return int(state) == 0
    except (TypeError, ValueError):
        return str(state).endswith("Normal")


def _is_maximised(state: Any) -> bool:
    """FormWindowState.Maximized is 2."""
    try:
        return int(state) == 2
    except (TypeError, ValueError):
        return str(state).endswith("Maximized")


def _window_dpi(user32: Any, handle: int) -> int:
    try:
        return int(user32.GetDpiForWindow(handle)) or 96
    except (AttributeError, OSError, TypeError, ValueError):  # before Windows 10 1607 there is no such call
        logger.debug("app window: no per-window dpi, taking 96", exc_info=True)
        return 96


def _dwmapi() -> Any:
    if sys.platform != "win32":
        return None
    import ctypes

    return ctypes.windll.dwmapi


def _dwm_set(dwm: Any, handle: int, attribute: int, number: int) -> None:
    if dwm is None:
        return
    import ctypes

    try:
        value = ctypes.c_int(number)
        dwm.DwmSetWindowAttribute(handle, attribute, ctypes.byref(value), ctypes.sizeof(value))
    except (AttributeError, OSError, TypeError, ValueError):
        logger.debug("app window: window attribute %s stays as it is", attribute, exc_info=True)


def _transitions(dwm: Any, handle: int, off: bool) -> None:
    """Turn the window's minimise and maximise animations off (or back on)."""
    _dwm_set(dwm, handle, DWMWA_TRANSITIONS_FORCEDISABLED, int(off))


def _placement() -> Any:
    """An empty WINDOWPLACEMENT."""
    import ctypes
    import ctypes.wintypes as wt

    class _WindowPlacement(ctypes.Structure):
        _fields_ = [
            ("length", wt.UINT), ("flags", wt.UINT), ("showCmd", wt.UINT),
            ("ptMinPosition", wt.POINT), ("ptMaxPosition", wt.POINT), ("rcNormalPosition", wt.RECT),
        ]

    place = _WindowPlacement()
    place.length = ctypes.sizeof(_WindowPlacement)
    return place


def _corners(dwm: Any, handle: int, full: bool) -> None:
    """Full screen: square corners and no border line; the system's own after."""
    _dwm_set(dwm, handle, DWMWA_WINDOW_CORNER_PREFERENCE, 1 if full else 0)
    _dwm_set(dwm, handle, DWMWA_BORDER_COLOR, DWMWA_COLOR_NONE if full else DWMWA_COLOR_DEFAULT)


def fullscreen_toggle(
    window: Any,
    *,
    user32: Any = None,
    dwm: Any = None,
    monitor: Callable[[Any, int], tuple[tuple[int, int, int, int], tuple[int, int, int, int]] | None] = monitor_rects,
    dotnet: Callable[[], dict[str, Any]] = _dotnet,
) -> Callable[[], None]:
    """Full screen and back, one move each way (L-general-3530). pywebview's own
    leave goes through the restore bounds, the border and the old place before it
    could be maximised again, so on the WinForms window this does it instead: the
    window keeps its state, full screen takes the frame off and covers the
    monitor, and leaving puts the frame and the saved placement back."""
    saved: list[tuple[int, Any]] = []  # (frame bits, placement) while full screen

    def toggle() -> None:
        form = getattr(window, "native", None)
        if form is None or not hasattr(form, "is_fullscreen"):  # not the WinForms window
            window.toggle_fullscreen()
            return

        def on_thread() -> None:
            u, d = user32 or _user32(), dwm or _dwmapi()
            handle = int(form.Handle.ToInt64())
            if saved:
                _leave(form, u, d, handle, monitor(u, handle), *saved.pop())
            else:
                entered = _enter(form, u, d, handle, monitor(u, handle))
                if entered:
                    saved.append(entered)

        form.Invoke(dotnet()["delegate"](on_thread))

    return toggle


def _enter(form: Any, user32: Any, dwm: Any, handle: int, rects: Any) -> tuple[int, Any] | None:
    """Cover the monitor without a frame (window's thread). What to put back, or
    None when Windows would not say where the window is."""
    import ctypes

    place = _placement()
    if rects is None or not user32.GetWindowPlacement(handle, ctypes.byref(place)):
        logger.warning("app window: could not read its place, staying as it is")
        return None
    style = int(user32.GetWindowLongW(handle, -16)) & 0xFFFFFFFF
    left, top, right, bottom = rects[0]
    form.is_fullscreen = True  # first: the size events that follow read it
    _corners(dwm, handle, True)
    user32.SetWindowLongW(handle, -16, style & ~SNAP_STYLE)
    user32.SetWindowPos(handle, 0, left, top, right - left, bottom - top, SWP_NOOWNERZORDER | SWP_FRAMECHANGED)
    return style & SNAP_STYLE, place


def _leave(form: Any, user32: Any, dwm: Any, handle: int, rects: Any, frame: int, place: Any) -> None:
    """Put the frame and the placement from before full screen back (window's thread)."""
    import ctypes

    normal = place.rcNormalPosition
    width, height = normal.right - normal.left, normal.bottom - normal.top
    screen, work = rects if rects is not None else (None, None)
    if width <= 0 or height <= 0 or past_work(width, height, work):
        first = first_bounds(WINDOW_SIZE, _window_dpi(user32, handle), work)
        if first is not None:  # a placement counts from the work area's corner
            x, y = first[0] - (work[0] - screen[0]), first[1] - (work[1] - screen[1])
            normal.left, normal.top, normal.right, normal.bottom = x, y, x + first[2], y + first[3]
    _transitions(dwm, handle, True)
    try:
        _corners(dwm, handle, False)
        user32.SetWindowLongW(handle, -16, (int(user32.GetWindowLongW(handle, -16)) & 0xFFFFFFFF) | frame)
        user32.SetWindowPlacement(handle, ctypes.byref(place))
        user32.SetWindowPos(handle, 0, 0, 0, 0, 0, SWP_FRAME_ONLY)
        form.is_fullscreen = False
    finally:
        _transitions(dwm, handle, False)


def _wh(size: Any) -> str:
    width, height = getattr(size, "Width", "?"), getattr(size, "Height", "?")
    return "none" if width == 0 and height == 0 else f"{width}x{height}"


class SnapWatch:
    """The fit and the watcher for one window. `tick()` runs on its own
    thread every quarter second; `on_size` runs on the window's thread."""

    def __init__(
        self,
        window: Any,
        *,
        user32: Any,
        work: Callable[[Any, int], tuple[int, int, int, int] | None] = monitor_work,
        dotnet: Callable[[], dict[str, Any]] = _dotnet,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.window, self.user32, self.work, self.clock = window, user32, work, clock
        self.net = dotnet()
        self.form = window.native
        self.handle = int(self.form.Handle.ToInt64())
        self.want: tuple[int, int] | None = None
        self.fit_said = ""
        self._lock = threading.Lock()
        self._sizes: list[tuple[float, tuple[int, int, int, int]]] = []
        self._calls: list[str] = []
        self._settled: list[tuple[int, int, int, int]] = []
        self._pending: tuple[str, float] | None = None
        self._probe: float | None = None
        self.lines = 0
        self.skipped = 0
        self.started = False
        self.refit_dpis: set[int] = set()
        self.was_normal = _is_normal(getattr(self.form, "WindowState", 0))
        b = self.form.Bounds
        self._settled.append((b.X, b.Y, b.Width, b.Height))

    # The window's thread ---------------------------------------------------
    def on_size(self, *_args: Any) -> None:
        """SizeChanged and LocationChanged: the time and bounds only."""
        b = self.form.Bounds
        with self._lock:
            if len(self._sizes) < 256:
                self._sizes.append((self.clock(), (b.X, b.Y, b.Width, b.Height)))

    # Any thread ------------------------------------------------------------
    def note_call(self, name: str) -> None:
        with self._lock:
            self._calls.append(name)

    def dpi(self) -> int:
        return _window_dpi(self.user32, self.handle)

    def arranged(self) -> bool:
        """Snapped (IsWindowArranged, Windows 10 and later); False when unknown."""
        try:
            return bool(self.user32.IsWindowArranged(self.handle))
        except (AttributeError, OSError, TypeError, ValueError):
            return False

    def _style(self) -> int:
        try:
            return int(self.user32.GetWindowLongW(self.handle, -16)) & 0xFFFFFFFF
        except Exception:  # noqa: BLE001  # a closed or foreign window: -1 means "no style to mend"
            logger.debug("app window: style unreadable, leaving the snap bits alone", exc_info=True)
            return -1

    def _ensure_style(self) -> bool:
        """Put back any snap style bit missing (window's thread). True when it changed."""
        style = self._style()
        if style < 0 or snap_style(style) == style:
            return False
        self.user32.SetWindowLongW(self.handle, -16, snap_style(style))
        self.user32.SetWindowPos(self.handle, 0, 0, 0, 0, 0, SWP_FRAME_ONLY)
        logger.info("app window: snap styles put back (style %#x to %#x)", style, snap_style(style))
        return True

    def _invoke(self, fn: Callable[[], None]) -> None:
        self.form.BeginInvoke(self.net["delegate"](fn))

    def fit(self, first: bool = False) -> tuple[int, int] | None:
        """Set the smallest size (and on the first show, a size past the work
        area back to the one asked) on the window's thread. Never raises."""
        try:
            dpi = self.dpi()
            work = self.work(self.user32, self.handle)
            want = min_size_physical(WINDOW_MIN, dpi, work)
            was = self.form.MinimumSize
            b = self.form.Bounds
            normal = _is_normal(getattr(self.form, "WindowState", 0))
            bounds = None
            if first and normal and oversized((b.Width, b.Height), min_size_physical(WINDOW_SIZE, dpi, None), work):
                bounds = first_bounds(WINDOW_SIZE, dpi, work)
            size, rect, form = self.net["size"], self.net["rect"], self.form

            def apply() -> None:
                if first:
                    self._ensure_style()
                if (getattr(form.MinimumSize, "Width", None), getattr(form.MinimumSize, "Height", None)) != want:
                    form.MinimumSize = size(*want)  # its setter moves the window: only when it changes
                if bounds is not None:
                    form.Bounds = rect(*bounds)

            if bounds is not None or b.Width < want[0] or b.Height < want[1]:
                self.note_call("first size" if bounds else "smallest size")  # it will move
            self._invoke(apply)
            self.want = want
            self.fit_said = (
                f"smallest size {want[0]}x{want[1]} physical (was {_wh(was)}, dpi {dpi}, work {work})"
                + (f"; first size {b.Width}x{b.Height} set to {bounds[2]}x{bounds[3]}" if bounds else "")
            )
            logger.info("app window: %s", self.fit_said)
            return want
        except Exception:  # noqa: BLE001 - a cosmetic fix is never worth the window
            logger.warning("app window: could not set its smallest size", exc_info=True)
            return None

    def describe(self) -> str:
        f = self.form
        b = f.Bounds
        style = self._style()
        flags = (
            "unknown" if style < 0 else ", ".join(
                f"{name} {'yes' if style & bit == bit else 'no'}"
                for name, bit in (("sizing frame", WS_THICKFRAME), ("maximise box", WS_MAXIMIZEBOX), ("caption", WS_CAPTION))
            )
        )
        return (
            f"{b.Width}x{b.Height} at {b.X},{b.Y} {getattr(f, 'WindowState', '?')}; "
            f"smallest {_wh(f.MinimumSize)}, largest {_wh(f.MaximumSize)}; "
            f"border {getattr(f, 'FormBorderStyle', '?')}, {flags}; dpi {self.dpi()}"
        )

    def _answered(self) -> None:
        posted = self._pending[1] if self._pending else None
        if posted is not None:
            self._probe = self.clock() - posted

    def tick(self) -> None:
        """Log what settled since the last tick, once the log is live."""
        if not logger.isEnabledFor(logging.INFO):
            return  # before the server installs the log handlers: keep it all
        now = self.clock()
        if not self.started:
            self.started = True
            logger.info("app window: %s; %s", self.fit_said or "smallest size not set", self.describe())
        if not self._flush_probe(now):
            return
        with self._lock:
            if not self._sizes or now - self._sizes[-1][0] < SETTLE:
                return
            sizes, calls = self._sizes, self._calls
            self._sizes, self._calls = [], []
        text = self._settle(sizes, calls)
        self._pending = (text, self.clock())
        self._invoke(self._answered)

    def _flush_probe(self, now: float) -> bool:
        """Write the last settle line once the window thread answers; False while waiting for it."""
        if self._pending is None:
            return True
        text, posted = self._pending
        if self._probe is None and now - posted < PROBE_WAIT:
            return False
        answer = (
            f"answered in {self._probe * 1000:.0f} ms" if self._probe is not None
            else f"did not answer in {PROBE_WAIT:.0f} s"
        )
        self._pending, self._probe = None, None
        self._line(f"{text}; window thread {answer}")
        return True

    def _settle(self, sizes: list, calls: list) -> str:
        """Warn on a snap Windows undid, set a drifted smallest size again, and say what settled."""
        last = sizes[-1][1]
        before = self._settled[-1] if self._settled else None
        self._settled = (self._settled + [last])[-4:]
        by_app = ", ".join(calls) if calls else "none"
        text = f"{self.describe()}; {len(sizes)} size events; calls from this app: {by_app}"
        tried = next((s for _t, s in sizes if s != last), None)
        if before is not None and last == before and not calls and tried is not None:
            logger.warning(
                "app window: went back to %sx%s at %s,%s after %sx%s at %s,%s with no call from this app "
                "(a snap Windows undid)", last[2], last[3], last[0], last[1], tried[2], tried[3], tried[0], tried[1],
            )
        ms = self.form.MinimumSize
        if self.want is not None and (getattr(ms, "Width", None), getattr(ms, "Height", None)) != self.want:
            dpi, arranged = self.dpi(), self.arranged()
            normal = _is_normal(getattr(self.form, "WindowState", 0))
            if refit_allowed(normal, arranged, dpi, self.refit_dpis):
                self.refit_dpis.add(dpi)
                text += f"; smallest size had moved to {_wh(ms)}, set again"
                self.fit()
            else:
                text += f"; smallest size had moved to {_wh(ms)}, left ({'snapped' if arranged else 'not a plain window' if not normal else 'already set again at this dpi'})"
        elif self.arranged():
            text += "; snapped"
        return text + self._heal()

    def _heal(self) -> str:
        """A window just out of maximised or minimised, Normal and bigger than the
        work area, gets the first size. One the user stretched is left alone."""
        was, self.was_normal = self.was_normal, _is_normal(getattr(self.form, "WindowState", 0))
        if was or not self.was_normal or self.arranged() or getattr(self.form, "is_fullscreen", False):
            return ""
        work, b = self.work(self.user32, self.handle), self.form.Bounds
        bounds = first_bounds(WINDOW_SIZE, self.dpi(), work) if past_work(b.Width, b.Height, work) else None
        if bounds is None:
            return ""
        form, rect = self.form, self.net["rect"]

        def apply() -> None:
            #: Asked again on the window's thread: a maximise made since would keep its flag and take this size.
            if _is_normal(getattr(form, "WindowState", 0)):
                form.Bounds = rect(*bounds)

        self.note_call("restored size")
        self._invoke(apply)
        return f"; restored bigger than the work area, set to {bounds[2]}x{bounds[3]}"

    def _line(self, text: str) -> None:
        if self.lines >= MAX_LINES:
            self.skipped += 1
            return
        self.lines += 1
        logger.info("app window: %s%s", text, "; further lines are not logged" if self.lines == MAX_LINES else "")


WINDOW_MEMORY: dict[int, dict[str, bool]] = {}


def track_window_state(window) -> None:
    """Remember whether the window is maximised and whether it is minimised, from
    pywebview's own events. `restore()` sets the Normal state, so calling it on a
    maximised window shrank it (INBOX 1688); a hide to the tray keeps the state, a
    minimise keeps the maximised flag."""
    mem = {"maximised": False, "minimised": False}  # fresh: an id can be reused
    WINDOW_MEMORY[id(window)] = mem

    def on(maximised: bool | None, minimised: bool):
        def handler() -> None:
            if maximised is not None:
                mem["maximised"] = maximised
            mem["minimised"] = minimised

        return handler

    def restored() -> None:
        # Events run on their own threads: a late one must not forget a maximise
        # made since (leaving full screen goes through Normal to Maximized).
        state = getattr(getattr(window, "native", None), "WindowState", None)
        on(state is not None and _is_maximised(state), False)()

    try:
        events = window.events
        events.maximized += on(True, False)
        events.restored += restored
        events.minimized += on(None, True)
    except Exception as exc:  # noqa: BLE001 - an older pywebview without the events
        logger.debug("window state events are not available: %s", exc)


def reassert_window_state(window) -> None:
    """Before the window is shown again: restore only a minimised one, then put a
    maximised one back to maximised (a restore from minimised on some backends
    lands on Normal). On Windows a maximised one goes back in one step: by way of
    Normal it was drawn small first, and a busy window thread left it so for
    seconds. A window that was never minimised is not touched."""
    mem = WINDOW_MEMORY.get(id(window))
    if not mem or not mem["minimised"]:
        return
    was_maximised = mem["maximised"]  # the restore event below clears it
    if not (was_maximised and sys.platform == "win32"):
        try:
            window.restore()
        except Exception as exc:  # noqa: BLE001 - optional on older pywebview
            logger.debug("window.restore() did not work: %s", exc)
    if was_maximised:
        try:
            window.maximize()
        except Exception as exc:  # noqa: BLE001
            logger.debug("window.maximize() did not work: %s", exc)


def wrap_calls(window: Any, note: Callable[[str], None]) -> None:
    """Note every call this app makes that can move or size `window`."""
    for name in WATCHED_CALLS:
        original = getattr(window, name, None)
        if not callable(original):
            continue

        def wrapped(*args: Any, _name: str = name, _fn: Callable[..., Any] = original, **kwargs: Any) -> Any:
            note(_name)
            return _fn(*args, **kwargs)

        try:
            setattr(window, name, wrapped)
        except Exception:  # noqa: BLE001 - a window class that refuses attributes
            logger.debug("could not watch window.%s", name, exc_info=True)


def start(window: Any, *, user32: Any = None, run: bool = True, **kw: Any) -> SnapWatch | None:
    """The first show on Windows: fit, subscribe the size events, start the
    watcher thread. None off Windows or when the form is not there. Never raises."""
    user32 = user32 if user32 is not None else _user32()
    if user32 is None:
        return None
    try:
        watch = SnapWatch(window, user32=user32, **kw)
        watch.fit(first=True)
        watch.form.SizeChanged += watch.on_size
        watch.form.LocationChanged += watch.on_size
    except Exception:  # noqa: BLE001
        logger.warning("app window: could not watch its size", exc_info=True)
        return None
    pending = _calls_before_show.pop(id(window), [])
    for name in pending:
        watch.note_call(name)
    _notes[id(window)] = watch.note_call
    if run:
        stop = threading.Event()

        def loop() -> None:
            while not stop.wait(0.25):
                try:
                    watch.tick()
                except Exception:  # noqa: BLE001 - the log is never worth the window
                    logger.debug("app window watch failed", exc_info=True)
                    return

        jobs.thread("window-watch", loop, stop=stop.set)
    return watch


_notes: dict[int, Callable[[str], None]] = {}
_calls_before_show: dict[int, list[str]] = {}


def follow(window: Any) -> bool:
    """Wrap the window's calls and start the fit and watcher on its first show.
    False when this pywebview has no `shown` event."""

    def note(name: str) -> None:
        to = _notes.get(id(window))
        if to is not None:
            to(name)
        else:
            _calls_before_show.setdefault(id(window), []).append(name)

    wrap_calls(window, note)
    started: list[bool] = []

    def on_shown(*_a: Any) -> None:
        if not started:
            started.append(True)
            start(window)

    try:
        window.events.shown += on_shown
        return True
    except Exception:  # noqa: BLE001 - an older pywebview without window events
        logger.debug("no shown event to fit the window's smallest size on", exc_info=True)
        return False
