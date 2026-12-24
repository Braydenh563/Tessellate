"""The global capture hotkey on Linux under X11 (L-general-1100), over ctypes.

`XGrabKey` on the root window asks the X server to send this connection the
key press wherever the focus is, which is the whole feature. No new package:
`libX11` is on every X desktop and `core/overlay/xlib.py` already loads it.

* One thread owns one display connection of its own: it grabs the key (four
  times, for Num Lock and Caps Lock being on or off, which are part of the
  modifier state the server matches), then waits on the connection until a
  key press arrives or it is told to stop.
* **A clash is BadAccess.** The server refuses a grab another client holds, but
  as an asynchronous error event, so the grab is followed by `XSync` and a
  handler that notes a BadAccess for a GrabKey request; `listen` then reports it
  the way the Windows backend reports ERROR_HOTKEY_ALREADY_REGISTERED.
* **Wayland has no such call.** A Wayland session does not let one app see keys
  while another window has focus (an X grab through Xwayland only sees X
  windows), so `unavailable()` says so and nothing is grabbed. The same for no
  `DISPLAY` and no libX11: a plain reason, never a crash.

`tests/test_hotkey_x11_1100.py` hands `listen` a fake library; its last test runs the real
libX11 against an Xvfb server (skipped where Xvfb or libXtst is missing).
"""

from __future__ import annotations

import ctypes
import logging
import os
import select
import threading
from typing import Any, Callable

logger = logging.getLogger(__name__)
c = ctypes

# X.h
SHIFT_MASK, LOCK_MASK, CONTROL_MASK, MOD1_MASK, MOD2_MASK, MOD4_MASK = 1, 2, 4, 8, 0x10, 0x40
GRAB_MODE_ASYNC = 1
KEY_PRESS = 2
BAD_ACCESS = 10
X_GRAB_KEY = 33
#: Num Lock (Mod2) and Caps Lock are part of the state a grab must match, so each combination is grabbed.
LOCK_VARIANTS = (0, LOCK_MASK, MOD2_MASK, LOCK_MASK | MOD2_MASK)
#: The hotkey module's modifier bits (the Windows ones) to X's.
_FROM_WINDOWS = {0x1: MOD1_MASK, 0x2: CONTROL_MASK, 0x4: SHIFT_MASK, 0x8: MOD4_MASK}
POLL_SECONDS = 0.25


def x_modifiers(mods: int) -> int:
    """The hotkey module's modifier bits (Alt 1, Ctrl 2, Shift 4, Win 8) as X modifier masks."""
    return sum(x for bit, x in _FROM_WINDOWS.items() if mods & bit)


def unavailable(env: dict | None = None, present: Callable[[], bool] | None = None) -> str:
    """Why a grab cannot be made here, or "" when one can be tried."""
    env = os.environ if env is None else env
    if env.get("WAYLAND_DISPLAY") or str(env.get("XDG_SESSION_TYPE", "")).lower() == "wayland":
        return "A global hotkey is not available on Wayland, which does not let an app watch keys while another window has focus. Use your desktop's keyboard shortcut for the capture command."
    if not env.get("DISPLAY"):
        return "A global hotkey needs an X11 desktop session, and no display was found."
    if not (present or _libx11_present)():
        return "A global hotkey needs libX11, which is not installed."
    return ""


def _libx11_present() -> bool:
    import ctypes.util

    return bool(ctypes.util.find_library("X11"))


class XErrorEvent(c.Structure):
    _fields_ = [("type", c.c_int), ("display", c.c_void_p), ("resourceid", c.c_ulong), ("serial", c.c_ulong),
                ("error_code", c.c_ubyte), ("request_code", c.c_ubyte), ("minor_code", c.c_ubyte)]


class XKeyEvent(c.Structure):
    _fields_ = [("type", c.c_int), ("serial", c.c_ulong), ("send_event", c.c_int), ("display", c.c_void_p),
                ("window", c.c_ulong), ("root", c.c_ulong), ("subwindow", c.c_ulong), ("time", c.c_ulong),
                ("x", c.c_int), ("y", c.c_int), ("x_root", c.c_int), ("y_root", c.c_int),
                ("state", c.c_uint), ("keycode", c.c_uint), ("same_screen", c.c_int)]


class XEvent(c.Union):
    _fields_ = [("type", c.c_int), ("xkey", XKeyEvent), ("pad", c.c_long * 24)]


_ERROR_HANDLER_TYPE = c.CFUNCTYPE(c.c_int, c.c_void_p, c.POINTER(XErrorEvent))


def _load() -> Any:
    from tessellate.core.overlay import xlib

    x = xlib._lib("X11", "libX11.so.6")
    sig = xlib._sig
    try:
        x.XInitThreads()
    except Exception:  # noqa: BLE001 - an old libX11: this connection is only ever used by its own thread
        logger.debug("hotkey: XInitThreads missing", exc_info=True)
    sig(x.XOpenDisplay, c.c_void_p, c.c_char_p)
    sig(x.XCloseDisplay, c.c_int, c.c_void_p)
    sig(x.XDefaultRootWindow, c.c_ulong, c.c_void_p)
    sig(x.XStringToKeysym, c.c_ulong, c.c_char_p)
    sig(x.XKeysymToKeycode, c.c_ubyte, c.c_void_p, c.c_ulong)
    sig(x.XGrabKey, c.c_int, c.c_void_p, c.c_int, c.c_uint, c.c_ulong, c.c_int, c.c_int, c.c_int)
    sig(x.XUngrabKey, c.c_int, c.c_void_p, c.c_int, c.c_uint, c.c_ulong)
    sig(x.XSync, c.c_int, c.c_void_p, c.c_int)
    sig(x.XPending, c.c_int, c.c_void_p)
    sig(x.XNextEvent, c.c_int, c.c_void_p, c.POINTER(XEvent))
    sig(x.XConnectionNumber, c.c_int, c.c_void_p)
    # The previous handler comes back as a bare pointer, so it is taken as one too: a typed CFUNCTYPE argument
    # refuses the int the restore passes (found on a real libX11 under Xvfb, L-general-1100).
    sig(x.XSetErrorHandler, c.c_void_p, c.c_void_p)
    return x


def _ungrab(x: Any, dpy: Any, root: int, keycode: int, xmods: int) -> None:
    for extra in LOCK_VARIANTS:
        x.XUngrabKey(dpy, keycode, xmods | extra, root)


def _grab(x: Any, dpy: Any, root: int, keycode: int, xmods: int) -> bool:
    """Grab every lock variant; False when the server refused (BadAccess), with nothing left grabbed."""
    seen: list[tuple[int, int]] = []

    def on_error(_dpy, event):  # noqa: ANN001, ANN202 - an Xlib callback: record, never exit
        e = event.contents
        seen.append((int(e.error_code), int(e.request_code)))
        return 0

    handler = _ERROR_HANDLER_TYPE(on_error)  # kept alive while it is installed
    previous = x.XSetErrorHandler(handler)
    for extra in LOCK_VARIANTS:
        x.XGrabKey(dpy, keycode, xmods | extra, root, 1, GRAB_MODE_ASYNC, GRAB_MODE_ASYNC)
    x.XSync(dpy, 0)  # the server's refusal arrives as an event: flushed here so it is seen now
    x.XSetErrorHandler(previous)
    if (BAD_ACCESS, X_GRAB_KEY) in seen:
        _ungrab(x, dpy, root, keycode, xmods)
        return False
    return True


def _serve(x: Any, dpy: Any, keycode: int, action: Callable[[], None] | None, stop: threading.Event,
           wait: Callable[[int, float], bool] | None) -> None:
    fd = x.XConnectionNumber(dpy)
    wait = wait or (lambda f, t: bool(select.select([f], [], [], t)[0]))
    event = XEvent()
    while not stop.is_set():
        if not wait(fd, POLL_SECONDS):
            continue
        while x.XPending(dpy):
            x.XNextEvent(dpy, c.pointer(event))
            if event.type == KEY_PRESS and event.xkey.keycode == keycode and action:
                try:
                    action()
                except Exception:  # noqa: BLE001
                    logger.exception("quick-capture hotkey action failed")


def listen(mods: int, key: str, done: dict, ready: threading.Event, action: Callable[[], None] | None,
           stop: threading.Event, x: Any = None, wait: Callable[[int, float], bool] | None = None) -> None:
    """The thread that owns the grab. `mods` are the hotkey module's modifier bits and `key` the
    key's name ("N", "5", "F9"). Sets `done["error"]` (BadAccess, or a word for why) before `ready`
    when the grab fails; otherwise runs until `stop` is set. `x` and `wait` are the tests' fakes."""
    x = _load() if x is None else x
    dpy = x.XOpenDisplay(None)
    if not dpy:
        done["error"] = "no display"
        ready.set()
        return
    root, keysym = x.XDefaultRootWindow(dpy), x.XStringToKeysym(key.encode())
    keycode = int(x.XKeysymToKeycode(dpy, keysym)) if keysym else 0
    xmods = x_modifiers(mods)
    if not keycode:
        done["error"] = "no such key"
    elif not _grab(x, dpy, root, keycode, xmods):
        done["error"] = BAD_ACCESS
    if "error" in done:
        x.XCloseDisplay(dpy)
        ready.set()
        return
    ready.set()
    try:
        _serve(x, dpy, keycode, action, stop, wait)
    finally:
        _ungrab(x, dpy, root, keycode, xmods)
        x.XSync(dpy, 0)
        x.XCloseDisplay(dpy)
