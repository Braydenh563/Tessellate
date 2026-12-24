"""Source text: core/hotkey.py, the Settings row and the preference route.

L-general-999: the global quick-capture hotkey. Parsing is pure; registration is
Windows-only, so the clash path is tested with a faked ctypes layer.
"""

from __future__ import annotations

import sys
import threading
from pathlib import Path

import pytest

from tessellate.core import hotkey

ROOT = Path(__file__).resolve().parents[1]


def test_default_parses_to_ctrl_alt_n():
    mods, vk, text = hotkey.parse("Ctrl+Alt+N")
    assert (mods, vk, text) == (0x3, ord("N"), "Ctrl+Alt+N")


def test_normalises_order_case_and_spaces():
    assert hotkey.normalise("alt + control + j") == "Ctrl+Alt+J"
    assert hotkey.normalise("win+f9") == "Win+F9"


@pytest.mark.parametrize("bad", ["", "N", "Shift+N", "Ctrl+Alt", "Ctrl+A+B", "Ctrl+Enter", "Ctrl+F25"])
def test_refuses_with_a_reason(bad):
    with pytest.raises(ValueError) as exc:
        hotkey.parse(bad)
    assert str(exc.value).endswith(".")


def test_bad_combination_reports_not_registered(monkeypatch):
    s = hotkey.apply("Shift+N")
    assert not s.registered and "Ctrl, Alt or Win" in s.reason


def test_unsupported_platform_says_so(monkeypatch):
    # L-general-1100: Linux under X11 now has a backend, so the "no backend" case is macOS.
    monkeypatch.setattr(sys, "platform", "darwin")
    s = hotkey.apply("Ctrl+Alt+N")
    assert not s.supported and not s.registered and "macOS" in s.reason


def test_clash_is_detected_and_named(monkeypatch):
    monkeypatch.setattr(hotkey, "supported", lambda: True)
    monkeypatch.setattr(hotkey, "_action", lambda: None)

    def fake_listen(mods, vk, combo, done, ready):
        done["error"] = 1409  # ERROR_HOTKEY_ALREADY_REGISTERED
        ready.set()

    monkeypatch.setattr(hotkey, "_listen", fake_listen)
    s = hotkey.apply("Ctrl+Alt+N")
    assert s.supported and not s.registered
    assert "already used by another program" in s.reason and "Pick another" in s.reason


def test_registered_when_the_system_accepts(monkeypatch):
    monkeypatch.setattr(hotkey, "supported", lambda: True)
    monkeypatch.setattr(hotkey, "_action", lambda: None)
    monkeypatch.setattr(hotkey, "_stop", lambda: None)

    def fake_listen(mods, vk, combo, done, ready):
        done["tid"] = 7
        ready.set()

    monkeypatch.setattr(hotkey, "_listen", fake_listen)
    s = hotkey.apply("Ctrl+Alt+J")
    assert s.registered and s.combo == "Ctrl+Alt+J" and s.reason == ""
    off = hotkey.apply("Ctrl+Alt+J", enabled=False)
    assert not off.registered and off.reason == ""
    assert isinstance(threading.Event(), threading.Event)


def test_defaults_and_route_and_launcher_are_wired():
    from tessellate.core.config import DEFAULT_PREFERENCES as D

    assert D["quick_capture_hotkey"] == "Ctrl+Alt+N" and D["quick_capture_hotkey_on"] is True
    routes = (ROOT / "src/tessellate/api/routes_settings.py").read_text()
    assert '"/hotkey/status"' in routes and "hotkey.apply(" in routes
    main = (ROOT / "src/tessellate/__main__.py").read_text()
    assert "new_note=lambda: _tray_new_note(window)" in main and "hotkey.start(new_note)" in (ROOT / "src/tessellate/core/capture_window.py").read_text()
    html = (ROOT / "frontend/surfaces/settings.html").read_text()
    assert 'id="pref-capture-hotkey"' in html and 'id="capture-hotkey-status"' in html
