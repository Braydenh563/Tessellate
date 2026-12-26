"""The quick capture window (L-general-711): a small window over every other app, for one note.

Opened by the tray's "New note" and by the system-wide shortcut (`core/hotkey.py`, the one source of which keys and
whether they are on). A second pywebview window over `capture.html`, which saves through the Quick note's own path. It
is made once, hidden, a little after the app is up when the shortcut is on, so the keys open it at once; closing it
only hides it. Where it cannot be made, or the app is still starting, the caller brings the app window forward as before.
"""

from __future__ import annotations

import logging
import sys
import threading
from typing import Any, Callable
from urllib.parse import urlsplit

from tessellate.core import hotkey, instance_lock, jobs

logger = logging.getLogger(__name__)

SIZE = (480, 320)
MIN_SIZE = (320, 240)
#: Seconds after the app answers before the window is made ahead of its first use.
PRELOAD_AFTER = 8.0
#: How long one call waits for another before it gives up: a stuck web view never holds the tray's menu.
LOCK_WAIT = 5.0

#: Options an older pywebview may not know, dropped together.
_NEWER = ("hidden", "easy_drag", "focus", "min_size")
#: What the page runs each time it is shown: the lock is asked, the unsaved words come back, the box takes the keys.
_SHOWN = "document.dispatchEvent(new Event('captureshown'))"


class CaptureApi:
    """What the page may ask of its window (pywebview exposes the public methods only)."""

    def __init__(self, owner: CaptureWindow) -> None:
        self._owner = owner

    def close(self) -> bool:
        return self._owner.hide()

    def open_app(self) -> bool:
        self._owner.hide()
        self._owner.open_app()
        return True


class CaptureWindow:
    def __init__(self, webview: Any, url: Callable[[], str], open_app: Callable[[], None]) -> None:
        self.webview, self.url, self.open_app = webview, url, open_app
        self.window: Any = None
        #: The app answers, so the page can load. Until then the caller's own way is used.
        self.ready = False
        self.closing = False
        self._lock = threading.RLock()

    def _make(self) -> Any:
        options: dict[str, Any] = {
            "url": self.url(),
            "width": SIZE[0],
            "height": SIZE[1],
            "min_size": MIN_SIZE,
            "frameless": True,
            "on_top": True,
            "easy_drag": False,  # the heading moves it (`pywebview-drag-region`): a drag in the box selects words
            "hidden": True,
            "focus": True,
            "js_api": CaptureApi(self),
        }
        try:
            window = self.webview.create_window("Quick note", **options)
        except TypeError:
            for name in _NEWER:
                options.pop(name)
            window = self.webview.create_window("Quick note", **options)
        try:
            window.events.closing += self._on_closing
        except AttributeError:  # an older pywebview without window events
            logger.debug("the capture window has no closing event")
        return window

    def _on_closing(self) -> bool:
        """Alt+F4 puts it away like Escape does, so what was typed is still there; only quitting closes it."""
        if self.closing:
            return True
        self.hide()
        return False

    def _ensure(self) -> Any:
        """The window, made if it is due, or None (called under the lock)."""
        if self.window is None and self.ready and not self.closing:
            try:
                self.window = self._make()
            except Exception:  # noqa: BLE001 - the caller has another way to a new note
                logger.warning("the quick capture window could not be made", exc_info=True)
        return self.window

    def preload(self) -> None:
        self._locked(self._ensure)

    def show(self) -> bool:
        """Bring it up with the keyboard in it. False when there is no window to show."""
        return bool(self._locked(self._show))

    def _show(self) -> bool:
        window = self._ensure()
        if window is None:
            return False
        try:
            window.show()
        except Exception:  # noqa: BLE001 - its web view is gone: the next press makes another
            logger.warning("the quick capture window could not be shown", exc_info=True)
            self.window = None
            return False
        take_keyboard(window)
        #: On a thread: `evaluate_js` waits for a page that is still loading, and the shortcut's listener must not.
        jobs.thread("capture-window-shown", lambda: _tell(window))
        return True

    def hide(self) -> bool:
        window = self.window
        if window is None:
            return False
        try:
            window.hide()
        except Exception:  # noqa: BLE001 - nothing to put away
            logger.debug("the quick capture window could not be hidden", exc_info=True)
            return False
        return True

    def close(self) -> None:
        """Gone for good: a hidden window would keep the web view's loop, and the app, from ending."""
        self.closing = True
        window, self.window = self.window, None
        if window is None:
            return
        try:
            window.destroy()
        except Exception:  # noqa: BLE001
            logger.debug("the quick capture window could not be destroyed", exc_info=True)

    def _locked(self, act: Callable[[], Any]) -> Any:
        if not self._lock.acquire(timeout=LOCK_WAIT):
            logger.warning("the quick capture window is still busy; this press is skipped")
            return None
        try:
            return act()
        finally:
            self._lock.release()


def _tell(window: Any) -> None:
    try:
        window.evaluate_js(_SHOWN)
    except Exception:  # noqa: BLE001 - the page readies itself when it loads
        logger.debug("the quick capture page was not told it is shown", exc_info=True)


def take_keyboard(window: Any) -> bool:
    """Windows only: make it the foreground window. The press that asked for it (the shortcut, the tray) is what lets
    this process do so; elsewhere `show` gives the focus."""
    if sys.platform != "win32":
        return False
    from tessellate.core.desk_companion_screen import window_handle

    handle = window_handle(window)
    if not handle:
        return False
    import ctypes

    return bool(ctypes.windll.user32.SetForegroundWindow(handle))


_active: CaptureWindow | None = None


def attach(webview: Any, main_window: Any, origin: Callable[[], str], *, new_note: Callable[[], None], open_app: Callable[[], None]) -> CaptureWindow:
    """Make the capture window's owner and start the shortcut, which runs `new_note`. `origin` is the app's own address:
    the window shares its sign-in. The shortcut waits for the app to answer: before that there are no saved settings to
    read the person's own keys, or that they are off, from."""
    global _active  # noqa: PLW0603
    owner = _active = CaptureWindow(webview, lambda: origin() + "/capture.html?window=1", open_app)
    try:
        main_window.events.closed += lambda *_args: owner.close()
    except AttributeError:
        logger.debug("the app window has no closed event")

    def begin() -> None:
        port = urlsplit(origin()).port or 80
        if not instance_lock.wait_until_answering(port, given_up=lambda: owner.closing) or owner.closing:
            return
        owner.ready = True
        if hotkey.start(new_note).registered:
            jobs.timer(PRELOAD_AFTER, owner.preload)

    jobs.thread("capture-shortcut", begin, stop=owner.close)
    return owner


def show() -> bool:
    """Open the quick capture window. False when there is none to open, and the caller opens a note its own way."""
    return _active is not None and _active.show()


def shutdown() -> None:
    if _active is not None:
        _active.close()
