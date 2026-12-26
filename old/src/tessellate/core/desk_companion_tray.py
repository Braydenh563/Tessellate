"""The tray menu's redraw marshalling for the desk companion, out of `desk_companion.py` (L624, the line cap)."""

from __future__ import annotations

from typing import Any, Callable

#: A message id of the app's own on the tray's window (WM_APP + 0x51; pystray uses WM_USER + 10 and 11).
WM_TRAY_MENU = 0x8000 + 0x51


def tray_marshal(icon: Any, post: "Callable[..., Any] | None" = None) -> "Callable[[], Any] | None":
    """The tray's `update_menu`, called where the backend wants it.

    pystray's win32 backend rebuilds the menu (DestroyMenu, then a new one) on
    whatever thread calls it, which raced the tray thread showing that menu
    (review 5899359161); there the call is posted to the tray's own window and
    runs in its message loop. GTK and AppIndicator already hop to their main
    loop, Xorg has no menu, so those are called as they are.
    """
    update = getattr(icon, "update_menu", None)
    if update is None:
        return None
    handlers = getattr(icon, "_message_handlers", None)
    if not isinstance(handlers, dict):
        return update
    if post is None:
        #: Private to pystray (pinned in the desktop extra); a pystray that
        #: moves it gets the plain call, as on the backends that marshal.
        try:
            from pystray._util import win32  # noqa: PLC0415 - Windows only, pystray is optional
        except ImportError:
            return update
        post = win32.PostMessage
    handlers[WM_TRAY_MENU] = lambda wparam, lparam: update()

    def refresh() -> None:
        #: None until the tray runs; its first menu is built then anyway.
        if getattr(icon, "_hwnd", None):
            post(icon._hwnd, WM_TRAY_MENU, 0, 0)

    return refresh
