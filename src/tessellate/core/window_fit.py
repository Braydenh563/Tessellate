"""The app window's smallest size on Windows, set once it is on screen.

L-general-433, the owner on Windows at 200% scaling: "I cant windows arrow key
split screen with tessellate and another application" (Win+Left and Win+Right
did nothing). Windows snaps a window into half the screen only when its
smallest size fits there. pywebview hands WinForms `min_size` already in
physical pixels (logical times dpi / 96), and WinForms' `AutoScaleMode.Dpi`
then scales the form, its smallest size included, once more when the form
first shows: the same double scale `desk_companion_screen.physical_rect`
records for the companion's size (the owner's card came up twice as big). At
dpi 192 the asked 420 by 500 became 1680 by 2000 physical, wider than half of
the owner's 2560 by 1504 work area and taller than all of it, so the window
could not be snapped and could not be shown smaller than the screen.

So the smallest size is set again after the first show, in physical pixels
at the window's own dpi, and never more than half the monitor's work area
each way (a half snap and a quarter snap both fit). The old value goes in
the log, so the owner's next log says what it was. Only async calls from
this worker thread (`BeginInvoke`), as everywhere the desk companion touches
a form (it froze the window once, `raise_on_desktop`).
"""

from __future__ import annotations

import logging
import sys
from typing import Any, Callable

logger = logging.getLogger(__name__)

#: The app window's smallest size in logical pixels (the pages lay out from 360 wide).
WINDOW_MIN = (420, 500)


def min_size_physical(
    min_logical: tuple[int, int], dpi: Any, work: tuple[int, int, int, int] | None
) -> tuple[int, int]:
    """`min_logical` in physical pixels at `dpi`, held to half the `work` area
    (left, top, right, bottom, physical) each way so a half or quarter snap fits."""
    try:
        scale = float(dpi) / 96.0
    except (TypeError, ValueError):
        scale = 1.0
    if not 0.5 <= scale <= 5.0:
        scale = 1.0
    width, height = (int(round(v * scale)) for v in min_logical)
    if work is not None:
        half_w, half_h = (work[2] - work[0]) // 2, (work[3] - work[1]) // 2
        if half_w > 0:
            width = min(width, half_w)
        if half_h > 0:
            height = min(height, half_h)
    return width, height


def monitor_work(user32: Any, handle: int) -> tuple[int, int, int, int] | None:
    """The work area (physical) of the monitor that holds the window, or None."""
    import ctypes
    import ctypes.wintypes as wt

    class _MonitorInfo(ctypes.Structure):
        _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", wt.RECT), ("rcWork", wt.RECT), ("dwFlags", wt.DWORD)]

    monitor = user32.MonitorFromWindow(handle, 2)  # MONITOR_DEFAULTTONEAREST
    info = _MonitorInfo()
    info.cbSize = ctypes.sizeof(_MonitorInfo)
    if not monitor or not user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
        return None
    work = info.rcWork
    return work.left, work.top, work.right, work.bottom


def _dotnet() -> tuple[Callable[[Callable[[], None]], Any], Callable[[int, int], Any]]:
    """(make a delegate, make a Size): pythonnet's, which pywebview's WinForms backend loaded."""
    from System import Func, Type  # type: ignore[import-not-found]
    from System.Drawing import Size  # type: ignore[import-not-found]

    return Func[Type], Size


def fit_min_size(
    window: Any,
    *,
    user32: Any = None,
    work: Callable[[Any, int], tuple[int, int, int, int] | None] = monitor_work,
    dotnet: Callable[[], tuple[Any, Any]] = _dotnet,
) -> tuple[int, int] | None:
    """Set the shown window's smallest size (WinForms only): the physical size
    asked, or None where there is nothing to set. Never raises."""
    if user32 is None:
        if sys.platform != "win32":
            return None
        import ctypes

        user32 = ctypes.windll.user32
    try:
        form = window.native
        handle = int(form.Handle.ToInt64())
        try:
            dpi = int(user32.GetDpiForWindow(handle)) or 96
        except Exception:  # noqa: BLE001 - before Windows 10 1607
            dpi = 96
        want = min_size_physical(WINDOW_MIN, dpi, work(user32, handle))
        delegate, size = dotnet()
        was = form.MinimumSize

        def apply() -> None:
            form.MinimumSize = size(*want)

        form.BeginInvoke(delegate(apply))
        logger.info(
            "app window: smallest size %sx%s physical (was %sx%s, dpi %s)",
            want[0], want[1], getattr(was, "Width", "?"), getattr(was, "Height", "?"), dpi,
        )
        return want
    except Exception:  # noqa: BLE001 - a cosmetic fix is never worth the window
        logger.debug("could not set the app window's smallest size", exc_info=True)
        return None


def follow(window: Any) -> bool:
    """Fit the smallest size each time the window is shown (a later show may be
    on another monitor). False when this pywebview has no `shown` event."""
    try:
        window.events.shown += lambda *_a: fit_min_size(window)
        return True
    except Exception:  # noqa: BLE001 - an older pywebview without window events
        logger.debug("no shown event to fit the window's smallest size on", exc_info=True)
        return False
