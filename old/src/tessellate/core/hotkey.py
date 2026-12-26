"""The global quick-capture hotkey (L-general-999).

The keys are the `quick_capture_hotkey` preference's (`DEFAULT` until changed
in Settings, Capture). On Windows it asks the
system for the keys with `RegisterHotKey` (ctypes, no new package): the system
refuses a combination another program already holds, which is the clash
detection, so a clash is shown with a pick-another prompt instead of failing
silently. Elsewhere there is no registration and the status says so.

The window side is a callback (`start(action)`): the desktop launcher passes
the tray's "New note", so the key opens the quick capture window
(`core/capture_window.py`).
"""

from __future__ import annotations

import logging
import sys
import threading
from dataclasses import dataclass
from typing import Callable

from tessellate.core import jobs
from tessellate.core.config import DEFAULT_PREFERENCES

logger = logging.getLogger(__name__)

#: The one place the keys are named: every message, the Settings row and the Guide read this or `status()`.
DEFAULT = DEFAULT_PREFERENCES["quick_capture_hotkey"]
_MODS = {"ctrl": 0x2, "alt": 0x1, "shift": 0x4, "win": 0x8}
_MOD_ORDER = ("Ctrl", "Alt", "Shift", "Win")
_MOD_NOREPEAT = 0x4000
_WM_HOTKEY, _WM_QUIT = 0x0312, 0x0012


@dataclass(frozen=True)
class Status:
    supported: bool
    combo: str
    registered: bool
    reason: str = ""

    def as_dict(self) -> dict:
        return {"supported": self.supported, "combo": self.combo, "registered": self.registered, "reason": self.reason}


def _split(combo: str) -> tuple[int, str]:
    parts = [p.strip() for p in (combo or "").replace(" ", "").split("+") if p.strip()]
    if not parts:
        raise ValueError(f"Press a key combination, such as {DEFAULT}.")
    mods, key = 0, ""
    for p in parts:
        low = "ctrl" if p.lower() == "control" else p.lower()
        if low in _MODS:
            mods |= _MODS[low]
        elif key:
            raise ValueError(f"Use one key with its modifiers, such as {DEFAULT}.")
        else:
            key = p.upper()
    if not key:
        raise ValueError(f"Add a key after the modifiers, such as {DEFAULT}.")
    if not mods & (_MODS["ctrl"] | _MODS["alt"] | _MODS["win"]):
        raise ValueError("Include Ctrl, Alt or Win, or typing that key would trigger it.")
    return mods, key


def _virtual_key(key: str) -> int:
    if len(key) == 1 and key.isalnum() and key.isascii():
        return ord(key)
    if key[0] == "F" and key[1:].isdigit() and 1 <= int(key[1:]) <= 24:
        return 0x70 + int(key[1:]) - 1
    raise ValueError("Use a letter, a digit or F1 to F24 as the key.")


def parse(combo: str) -> tuple[int, int, str]:
    """`(modifier bits, virtual key, normalised text)`, or ValueError saying what to change."""
    mods, key = _split(combo)
    vk = _virtual_key(key)
    names = [n for n in _MOD_ORDER if mods & _MODS[n.lower()]]
    return mods, vk, "+".join([*names, key])


def normalise(combo: str) -> str:
    return parse(combo)[2]


_lock = threading.Lock()
_action: Callable[[], None] | None = None
#: The listening thread's id, for the quit message that ends its loop (0: none).
_listener: dict = {"tid": 0, "stop": None}
_status = Status(False, DEFAULT, False, "The desktop window is not running.")


def _backend() -> str:
    """"win32" (RegisterHotKey), "x11" (XGrabKey, `hotkey_x11`) or "" when this desktop has no way."""
    if sys.platform == "win32":
        return "win32"
    return "x11" if sys.platform.startswith("linux") and not _why_not() else ""


def _why_not() -> str:
    """The sentence for a desktop with no backend (empty on Windows and on a usable X11 session)."""
    if sys.platform == "win32":
        return ""
    if sys.platform == "darwin":
        return "A global hotkey is not available on macOS yet. Use the capture button in the app."
    if sys.platform.startswith("linux"):
        from tessellate.core import hotkey_x11

        return hotkey_x11.unavailable()
    return "A global hotkey is not available on this system."


def supported() -> bool:
    return bool(_backend())


def status() -> Status:
    return _status


def _listen(mods: int, vk: int, combo: str, done: dict, ready: threading.Event) -> None:
    if _backend() == "x11":
        from tessellate.core import hotkey_x11

        stop = threading.Event()
        done["stop"] = stop.set
        hotkey_x11.listen(mods, combo.split("+")[-1], done, ready, _action, stop)
        return
    _listen_windows(mods, vk, done, ready)


def _listen_windows(mods: int, vk: int, done: dict, ready: threading.Event) -> None:
    """One thread owns the registration: the system delivers WM_HOTKEY to the thread that asked."""
    import ctypes.wintypes

    user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
    done["tid"] = kernel32.GetCurrentThreadId()
    if not user32.RegisterHotKey(None, 1, mods | _MOD_NOREPEAT, vk):
        done["error"] = ctypes.get_last_error() or ctypes.GetLastError()
        ready.set()
        return
    ready.set()
    msg = ctypes.wintypes.MSG()
    try:
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == _WM_HOTKEY and _action:
                try:
                    _action()
                except Exception:  # noqa: BLE001
                    logger.exception("quick-capture hotkey action failed")
    finally:
        user32.UnregisterHotKey(None, 1)


def _stop() -> None:
    if _listener.get("stop"):
        _listener["stop"]()  # the X11 loop wakes within a quarter second and ungrabs
    elif _listener["tid"] and sys.platform == "win32":
        import ctypes

        ctypes.windll.user32.PostThreadMessageW(_listener["tid"], _WM_QUIT, 0, 0)
    _listener["tid"] = 0
    _listener["stop"] = None


def apply(combo: str, enabled: bool = True) -> Status:
    """Register `combo` (or release the keys when off); the result says why not."""
    global _status
    with _lock:
        try:
            mods, vk, text = parse(combo)
        except ValueError as exc:
            _status = Status(supported(), combo or DEFAULT, False, str(exc))
            return _status
        _stop()
        if not supported():
            _status = Status(False, text, False, _why_not())
        elif _action is None:
            _status = Status(True, text, False, "The desktop window is not running.")
        elif not enabled:
            _status = Status(True, text, False, "")
        else:
            done: dict = {}
            ready = threading.Event()
            #: RegisterHotKey binds to the thread that calls it: `jobs.thread` gives the loop its own, listed and stoppable.
            jobs.thread("hotkey", lambda: _listen(mods, vk, text, done, ready), stop=_stop)
            ready.wait(5)
            if "error" in done:
                why = done["error"] if isinstance(done["error"], str) and done["error"] != "" and not done["error"].isdigit() else ""
                _status = Status(True, text, False, why and f"{text} could not be set: {why}." or f"{text} is already used by another program. Pick another combination.")
            else:
                _listener["tid"] = done.get("tid", 0)
                _listener["stop"] = done.get("stop")
                _status = Status(True, text, True, "")
        return _status


def start(action: Callable[[], None]) -> Status:
    """Called once by the desktop launcher with what the key does; registers the saved combination."""
    global _action
    from tessellate.core import deps

    _action = action
    cfg = deps.peek_config()
    combo = (cfg.get_preference("quick_capture_hotkey", DEFAULT) if cfg else DEFAULT) or DEFAULT
    on = bool(cfg.get_preference("quick_capture_hotkey_on", True)) if cfg else True
    return apply(combo, on)
