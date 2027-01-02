"""Screen geometry, window styles, look script and snooze timer for the desk companion."""

from __future__ import annotations

import json
import logging
import re
import sys
import threading
from typing import Any, Callable
from tessellate.core import jobs
from tessellate.core.overlay import capture



logger = logging.getLogger(__name__)


PANEL_GAP = 8


#: Asks the app window which companion it draws (Atlas and its look, or one of the person's own and a hash of
#: how it looks, `capture.FIGURE_JS`) and how the companion may move
#: (Appearance > Companion movement, resolved by `nameMarkBuddyMotion`), in one
#: round trip; empty when it cannot say. A bare look string is still understood.
LOOK_SCRIPT = (
    "(function(){try{const lk=document.getElementById('lock-overlay');return JSON.stringify({"
    "locked:!!(lk&&!lk.classList.contains('hidden')),"
    "remarks:typeof nameMarkBuddyActOff==='function'?!nameMarkBuddyActOff('remark'):null,"
    "look:typeof atlasLook==='function'?atlasLook():'',"
    "who:typeof appearancePref==='function'?appearancePref('avatar-buddy','off'):'off',"
    "figure:" + capture.FIGURE_JS + ","
    "size:typeof nameMarkBuddyScaleSaved==='function'?nameMarkBuddyScaleSaved():1,"
    "motion:typeof nameMarkBuddyMotion==='function'?nameMarkBuddyMotion():null})}catch(e){return ''}})()"
)


_KIND = re.compile(r"[a-z]{1,16}")


def _look_answer(answer: Any) -> dict[str, Any] | None:
    """The app window's answer to LOOK_SCRIPT as a dict, or None when it gave
    none (a bare look string is the older answer)."""
    if isinstance(answer, str) and answer.startswith("{"):
        try:
            data = json.loads(answer)
        except ValueError:
            return None
        return data if isinstance(data, dict) else None
    if answer in ("masculine", "feminine"):
        return {"look": answer}
    return None


def to_logical(area: tuple[int, int, int, int], dpi: Any) -> tuple[int, int, int, int]:
    """A Win32 rectangle (physical pixels: pywebview makes the process DPI aware)
    in the logical pixels pywebview's `create_window` and `move` take, which it
    multiplies by the display's scale (winforms.py, `Location` and `move`).

    **Why the companion was never seen** (the owner, 2026-11-04, INBOX 1633: the
    log said "window made at (2436, 1340)", "shown", "raised above the desktop:
    True"): that corner was physical, pywebview scaled it again, and at 125% or
    150% the window sat past the screen's right edge. A dpi that is missing or
    not sane reads as 96 (no scaling)."""
    try:
        scale = float(dpi) / 96.0
    except (TypeError, ValueError):
        scale = 1.0
    if not 0.5 <= scale <= 5.0:
        scale = 1.0
    return tuple(int(round(v / scale)) for v in area)  # type: ignore[return-value]


def _system_dpi() -> int:
    try:
        import ctypes

        return int(ctypes.windll.user32.GetDpiForSystem())
    except Exception:  # noqa: BLE001 - before Windows 10 1607
        logger.debug("could not read the system dpi", exc_info=True)
        return 96


def pick_area(
    corner: tuple[int, int], areas: list[tuple[int, int, int, int]]
) -> tuple[int, int, int, int] | None:
    """The work area a bottom-right `corner` belongs to: the one that holds it
    (its right and bottom edges count), else the primary (first), so a place saved
    on a monitor that has been unplugged comes back onto one that is there."""
    for left, top, right, bottom in areas:
        if left < corner[0] <= right and top < corner[1] <= bottom:
            return left, top, right, bottom
    return areas[0] if areas else None


def clamp_corner(corner: tuple[int, int], size: tuple[int, int], area: tuple[int, int, int, int]) -> tuple[int, int]:
    """The bottom-right corner moved the least that keeps a `size` window
    wholly inside `area` (a saved place can be on a screen that is gone)."""
    left, top, right, bottom = area
    x = min(max(int(corner[0]), left + size[0]), right)
    y = min(max(int(corner[1]), top + size[1]), bottom)
    return x, y


def panel_corner(
    pet: tuple[int, int, int, int], size: tuple[int, int], area: tuple[int, int, int, int]
) -> tuple[int, int]:
    """The bottom-right corner for a `size` panel beside the figure `pet`
    (x, y, width, height, logical pixels: the drawn pixels' box, not the window): to its left when that fits inside
    `area`, else to its right, bottoms level; held inside `area` either way."""
    x, y, w, h = pet
    right = x - PANEL_GAP
    if right - size[0] < area[0]:
        right = x + w + PANEL_GAP + size[0]
    return clamp_corner((right, y + h), size, area)


def monitor_for(
    point: tuple[int, int], monitors: list[tuple[tuple[int, int, int, int], int]]
) -> tuple[tuple[int, int, int, int], int]:
    """The (physical work area, dpi) holding a physical point, else the nearest."""
    def gap(m: tuple[tuple[int, int, int, int], int]) -> int:
        left, top, right, bottom = m[0]
        dx, dy = max(left - point[0], 0, point[0] - right + 1), max(top - point[1], 0, point[1] - bottom + 1)
        return dx * dx + dy * dy

    return min(monitors, key=gap)


def panel_placement(
    pet: tuple[int, int, int, int],
    size: tuple[int, int],
    monitors: list[tuple[tuple[int, int, int, int], int]],
    dpi: int | None = None,
) -> tuple[tuple[int, int, int, int], int]:
    """Where the quick panel goes, in physical pixels: ((x, y, width, height), dpi).

    `pet` is the figure's physical rectangle, `size` the panel's logical size,
    `monitors` each work area (physical) with its dpi, and `dpi` the scale of the
    monitor the panel lands on when Windows said (MonitorFromPoint, then
    GetDpiForMonitor); without it the monitor list's own dpi for that monitor is
    used. **Why all in physical pixels** (the owner asked for mixed-dpi screens): a
    logical corner means one scale for the whole desktop, but a 100 percent monitor
    left of a 150 percent primary has no single one, and the panel's own window
    reports the scale of the monitor it last sat on, not the one it lands on. The
    panel is beside the figure, left when that fits on the monitor, else right,
    bottoms level, and held inside that monitor's work area."""
    x, y, w, h = pet
    area, own = monitor_for((x + w // 2, y + h), monitors)
    scale = (dpi or own or 96) / 96.0
    pw, ph = max(1, round(size[0] * scale)), max(1, round(size[1] * scale))
    gap = round(PANEL_GAP * scale)
    right = x - gap
    if right - pw < area[0]:
        right = x + w + gap + pw
    bottom = y + h
    right = min(max(right, area[0] + pw), area[2])
    bottom = min(max(bottom, area[1] + ph), area[3])
    return (right - pw, bottom - ph, pw, ph), int(round(scale * 96))


#: Win32 extended window styles. A tool window has no taskbar button and no
#: Alt+Tab entry; no-activate means showing it never steals the keyboard from
#: what the person is typing in. APPWINDOW would force a taskbar button back.
WS_EX_TOOLWINDOW = 0x00000080


WS_EX_NOACTIVATE = 0x08000000


WS_EX_APPWINDOW = 0x00040000

#: A window whose alpha or colour key the desktop honours.
WS_EX_LAYERED = 0x00080000

#: `SetLayeredWindowAttributes`: the key is the colour.
LWA_COLORKEY = 0x1


def companion_ex_style(style: int) -> int:
    """`style` (a window's extended style) as the companion needs it: a tool
    window that does not take focus, never an app window."""
    return (int(style) | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE) & ~WS_EX_APPWINDOW


#: SetWindowPos: HWND_TOPMOST, and the flags that move nothing, resize nothing,
#: take no focus, show the window and do not wait for its thread
#: (SWP_ASYNCWINDOWPOS; see `raise_on_desktop`).
HWND_TOPMOST = -1


SWP_FLAGS = 0x0001 | 0x0002 | 0x0010 | 0x0040 | 0x4000  # NOSIZE | NOMOVE | NOACTIVATE | SHOWWINDOW | ASYNCWINDOWPOS


SW_HIDE = 0


SW_RESTORE = 9


SW_SHOWNOACTIVATE = 4


_NO_HANDLE_LOGGED: set[str] = set()  # holds "logged" once the warning has been written


def window_handle(window: Any) -> int | None:
    """The native handle of a pywebview window on Windows (its WinForms form), or None.
    Read only once the window is shown, so the handle already exists: reading it
    earlier would make the form on this (worker) thread."""
    try:
        return int(window.native.Handle.ToInt64())
    except Exception as exc:  # noqa: BLE001 - not WinForms, or not compiled yet
        if "logged" not in _NO_HANDLE_LOGGED:  # once: without it the window keeps its taskbar button and is never raised
            _NO_HANDLE_LOGGED.add("logged")
            logger.warning("desk companion: no native handle (%s); the window stays an ordinary one", exc)
        return None


#: SetWindowPos for an exact place: no activate, show, async (never waits on the
#: window's own thread); size and position both applied.
SWP_PLACE = 0x0010 | 0x0040 | 0x4000


def physical_rect(rect: tuple[int, int, int, int], dpi: Any) -> tuple[int, int, int, int]:
    """A logical (x, y, width, height) in the physical pixels SetWindowPos takes.

    **Why it is set by hand** (the owner, 2026-11-04, 200% scaling: the companion
    showed as a card twice its size running off the screen's right edge, its
    left edge in the right place): pywebview sets the form's size in physical
    pixels and WinForms' `AutoScaleMode.Dpi` scales it again when the form first
    shows. The place after every show is the one this returns."""
    try:
        scale = float(dpi) / 96.0
    except (TypeError, ValueError):
        scale = 1.0
    if not 0.5 <= scale <= 5.0:
        scale = 1.0
    return tuple(int(round(v * scale)) for v in rect)  # type: ignore[return-value]


def hit_script(kind: Any, ident: Any) -> str:
    """The one line of script that opens a search hit in the app window, or
    "" for anything that is not a known kind and a whole number. Both are
    checked here: the page is not trusted with a script of the app's."""
    from tessellate.search import index as search_index

    if not isinstance(kind, str) or not _KIND.fullmatch(kind) or kind not in search_index.KINDS:
        return ""
    if isinstance(ident, bool) or not isinstance(ident, int) or ident < 0:
        return ""
    return (
        "if (typeof routeHashFor === 'function') {"
        f" const h = routeHashFor({json.dumps(kind)}, {ident}); if (h) location.hash = h; }}"
    )


class _SnoozeTimer:
    """The snooze countdown as a listed thread Job (`jobs.thread`) with the `threading.Timer` surface
    (`start`, `cancel`, `join`, `is_alive`): cancel wakes the wait at once, so closing never lingers."""

    def __init__(self, delay: float, fire: Callable[[], None]) -> None:
        self._delay, self._fire = delay, fire
        self._cancelled = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = jobs.thread("desk-snooze", self._run, stop=self._cancelled.set)

    def _run(self) -> None:
        if not self._cancelled.wait(self._delay):
            self._fire()

    def cancel(self) -> None:
        self._cancelled.set()

    def join(self, timeout: float | None = None) -> None:
        if self._thread is not None:
            self._thread.join(timeout)

    def is_alive(self) -> bool:
        return self._thread is not None and self._thread.is_alive()


def key_out_ground(window: Any, colour: str) -> bool:
    """Windows only: paint the window's own ground in `colour` and leave that colour out of what the screen shows.

    pywebview's `transparent` clears the page's ground, not the window's: WinForms' light grey stood behind the
    figure as a solid box (seen on a hosted Windows machine, 2026-12-26). The colour is set on the window's own
    thread without waiting for it; the key is a Win32 call, so WinForms does not reset the window's other styles.
    The tool window's style is set here too, before the first show: set after it (`raise_on_desktop`), the window is
    hidden and shown again while its page attaches."""
    if sys.platform != "win32":
        return False
    handle = window_handle(window)
    if not handle:
        return False
    try:
        import ctypes

        from System import Action  # type: ignore[import-not-found]
        from System.Drawing import ColorTranslator  # type: ignore[import-not-found]

        form = window.native

        def paint() -> None:
            form.BackColor = ColorTranslator.FromHtml(colour)

        form.BeginInvoke(Action(paint))
        user32 = ctypes.windll.user32
        get_style, set_style = user32.GetWindowLongPtrW, user32.SetWindowLongPtrW
        get_style.restype = set_style.restype = ctypes.c_ssize_t
        set_style(handle, -20, companion_ex_style(get_style(handle, -20)) | WS_EX_LAYERED)
        red, green, blue = (int(colour[i : i + 2], 16) for i in (1, 3, 5))
        return bool(user32.SetLayeredWindowAttributes(handle, red | green << 8 | blue << 16, 255, LWA_COLORKEY))
    except Exception:  # noqa: BLE001 - a boxed figure beats none
        logger.warning("desk companion: the card's ground could not be keyed out", exc_info=True)
        return False
