"""The desk companion's fallback card window (owner, 2026-12-21: an opaque white box with a taskbar
thumbnail where the see-through figure should be). The real window is the owner's to check on Windows
(its own LEDGER row); these hold the logic: an overlay that cannot even import falls back
with its reason logged, and the card window asks to be see-through, keyed on a colour, with no frame."""

from __future__ import annotations

import logging
import sys
import types

from tessellate.core import desk_companion as dc
from tests.test_desk_companion import FakeWebview, FakeWindow, prefs  # noqa: F401


def _break_runner(monkeypatch):
    """A fake win32 host: the runner module raises on import, as a failed ctypes binding would."""
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setitem(sys.modules, "tessellate.core.overlay.runner", None)  # import raises ImportError


def test_an_overlay_that_will_not_import_falls_back_and_says_why(monkeypatch, caplog):
    _break_runner(monkeypatch)
    with caplog.at_level(logging.WARNING, logger=dc.logger.name):
        assert dc._default_overlay_factory() is None  # noqa: SLF001
    assert "ImportError" in dc.OVERLAY_NOTE or "overlay" in dc.OVERLAY_NOTE
    assert any("could not be loaded" in r.getMessage() for r in caplog.records)


def test_the_fallback_reason_reaches_the_companion_and_its_log(prefs, monkeypatch, caplog):  # noqa: F811
    _break_runner(monkeypatch)
    with caplog.at_level(logging.INFO, logger=dc.logger.name):
        companion = dc.attach(FakeWebview(), FakeWindow(), lambda s="": None, lambda: "http://h/p.html")
    assert companion.overlay_why
    assert any("card window" in r.getMessage() and companion.overlay_why in r.getMessage() for r in caplog.records)


def test_the_card_window_is_see_through_keyed_and_unframed(prefs):  # noqa: F811
    webview = FakeWebview()
    companion = dc.attach(webview, FakeWindow(), lambda s="": None, lambda: "http://h/p.html", overlay_factory=None)
    companion._make()  # noqa: SLF001
    options = webview.made[0].options
    assert options["transparent"] is True and options["shadow"] is False
    assert options["background_color"] == dc.KEY_COLOUR
    assert "card=1" not in options["url"]


def test_a_missing_native_handle_is_a_warning_once(monkeypatch, caplog):
    from tessellate.core import desk_companion_screen as scr

    monkeypatch.setattr(scr, "_NO_HANDLE_LOGGED", set(), raising=False)
    window = types.SimpleNamespace()
    with caplog.at_level(logging.WARNING):
        assert scr.window_handle(window) is None
        assert scr.window_handle(window) is None
    assert sum("no native handle" in r.getMessage() for r in caplog.records) == 1


class _User32:
    """The three calls `key_out_ground` makes, on one window whose extended style is kept."""

    def __init__(self, style):
        self.style, self.keyed = style, None
        self.GetWindowLongPtrW = lambda handle, index: self.style  # noqa: N802
        self.SetWindowLongPtrW = lambda handle, index, value: setattr(self, "style", value)  # noqa: N802

    def SetLayeredWindowAttributes(self, handle, colour, alpha, flags):  # noqa: N802
        self.keyed = (handle, colour, alpha, flags)
        return 1


def test_the_cards_own_ground_is_painted_and_keyed_out(monkeypatch):
    """pywebview's `transparent` left WinForms' grey as a solid box behind the figure (Windows, 2026-12-26)."""
    import ctypes

    from tessellate.core import desk_companion_screen as scr

    user32 = _User32(scr.WS_EX_APPWINDOW)  # as WinForms made it: the style is set here, before the first show
    monkeypatch.setattr(scr.sys, "platform", "win32")
    monkeypatch.setattr(ctypes, "windll", types.SimpleNamespace(user32=user32), raising=False)
    monkeypatch.setitem(sys.modules, "System", types.SimpleNamespace(Action=lambda fn: fn))
    monkeypatch.setitem(sys.modules, "System.Drawing", types.SimpleNamespace(ColorTranslator=types.SimpleNamespace(FromHtml=lambda c: c)))
    monkeypatch.setattr(scr, "window_handle", lambda window: 7)
    form = types.SimpleNamespace(BackColor="Control", BeginInvoke=lambda fn: fn())
    assert scr.key_out_ground(types.SimpleNamespace(native=form), "#010203") is True
    assert form.BackColor == "#010203"
    assert user32.keyed == (7, 0x030201, 255, scr.LWA_COLORKEY)
    assert user32.style == scr.companion_ex_style(0) | scr.WS_EX_LAYERED, "a taskbar button first dropped after the show hides the window again while its page is attaching"


def test_the_card_is_keyed_before_it_is_shown_and_the_quick_panel_is_not(prefs, monkeypatch):  # noqa: F811
    for overlay in (False, True):
        order = []
        webview = FakeWebview()
        companion = dc.attach(webview, FakeWindow(), lambda s="": None, lambda: "http://h/p.html", overlay_factory=None)
        monkeypatch.setattr(dc, "key_out_ground", lambda window, colour, order=order: order.append(colour) or True)
        companion.panel = overlay
        prefs[dc.PREF] = True
        real = webview.create_window
        monkeypatch.setattr(webview, "create_window", lambda *a, real=real, order=order, **k: _noted(real(*a, **k), order))
        companion._sync_card(True)  # noqa: SLF001
        assert order == (["show"] if overlay else [dc.KEY_COLOUR, "show"])


def _noted(window, order):
    real = window.show
    window.show = lambda: (order.append("show"), real())
    return window
