"""The desk companion's fallback card window (owner, 2026-12-21: an opaque white box with a taskbar
thumbnail where the see-through figure should be). The real window is the owner's to check on Windows
(LEDGER blocked-hardware row); these hold the logic: an overlay that cannot even import falls back
with its reason logged, and the card window asks to be see-through, keyed on a colour, with no frame."""

from __future__ import annotations

import logging
import sys
import types

import pytest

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

    monkeypatch.setattr(scr, "_NO_HANDLE_LOGGED", False, raising=False)
    window = types.SimpleNamespace()
    with caplog.at_level(logging.WARNING):
        assert scr.window_handle(window) is None
        assert scr.window_handle(window) is None
    assert sum("no native handle" in r.getMessage() for r in caplog.records) == 1
