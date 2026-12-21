"""L-general-1100: the Linux capture hotkey over a faked libX11 (no X server is needed or touched)."""

from __future__ import annotations

import ctypes
import sys
import threading

from tessellate.core import hotkey, hotkey_x11


class FakeX:
    """Just enough of libX11: records the calls, can refuse the grab and deliver key presses."""

    def __init__(self, refuse=False, presses=0, keycode=57, stop=None):
        self.refuse, self.presses, self.keycode, self.stop = refuse, presses, keycode, stop
        self.grabs, self.ungrabs, self.closed, self.handler = [], [], False, None

    def XOpenDisplay(self, name): return 1
    def XDefaultRootWindow(self, d): return 99
    def XStringToKeysym(self, k): return 0x4E
    def XKeysymToKeycode(self, d, ks): return self.keycode
    def XConnectionNumber(self, d): return 5
    def XCloseDisplay(self, d): self.closed = True

    def XSetErrorHandler(self, h):
        self.handler = h
        return 0

    def XGrabKey(self, d, code, mods, root, owner, a, b): self.grabs.append((code, mods, root))

    def XSync(self, d, discard):
        if self.refuse and self.handler:
            ev = hotkey_x11.XErrorEvent(error_code=hotkey_x11.BAD_ACCESS, request_code=hotkey_x11.X_GRAB_KEY)
            self.handler(None, ctypes.pointer(ev))

    def XUngrabKey(self, d, code, mods, root): self.ungrabs.append((code, mods))
    def XPending(self, d): return 1 if self.presses else 0

    def XNextEvent(self, d, ptr):
        self.presses -= 1
        ptr.contents.type = hotkey_x11.KEY_PRESS
        ptr.contents.xkey.keycode = self.keycode
        if not self.presses and self.stop:
            self.stop.set()


def run(x, stop, action=None, mods=0x3):
    done, ready = {}, threading.Event()
    hotkey_x11.listen(mods, "N", done, ready, action, stop, x=x, wait=lambda fd, t: True)
    return done, ready


def test_grabs_every_lock_variant_then_ungrabs_on_stop():
    stop = threading.Event()
    stop.set()
    x = FakeX()
    done, ready = run(x, stop)
    assert ready.is_set() and "error" not in done
    # Ctrl+Alt is 4 | 8 in X's masks, grabbed with and without Caps Lock and Num Lock
    assert sorted(m for _, m, _ in x.grabs) == sorted(12 | e for e in hotkey_x11.LOCK_VARIANTS)
    assert sorted(x.ungrabs) == sorted((57, 12 | e) for e in hotkey_x11.LOCK_VARIANTS) and x.closed


def test_refused_grab_is_a_clash_and_leaves_nothing_grabbed():
    x = FakeX(refuse=True)
    done, ready = run(x, threading.Event())
    assert done["error"] == hotkey_x11.BAD_ACCESS and ready.is_set()
    assert len(x.ungrabs) == len(hotkey_x11.LOCK_VARIANTS) and x.closed


def test_key_press_runs_the_action_and_a_failing_action_does_not_end_the_loop():
    stop, calls = threading.Event(), []

    def action():
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("boom")

    run(FakeX(presses=2, stop=stop), stop, action)
    assert calls == [1, 1]


def test_unknown_key_reports_instead_of_grabbing():
    x = FakeX(keycode=0)
    done, ready = run(x, threading.Event())
    assert done["error"] == "no such key" and not x.grabs and x.closed


def test_wayland_no_display_and_no_library_are_plain_reasons():
    assert "Wayland" in hotkey_x11.unavailable({"WAYLAND_DISPLAY": "wayland-0", "DISPLAY": ":0"})
    assert "Wayland" in hotkey_x11.unavailable({"XDG_SESSION_TYPE": "wayland", "DISPLAY": ":0"})
    assert "no display" in hotkey_x11.unavailable({})
    assert "libX11" in hotkey_x11.unavailable({"DISPLAY": ":0"}, present=lambda: False)
    assert hotkey_x11.unavailable({"DISPLAY": ":0"}, present=lambda: True) == ""


def test_the_module_uses_x11_on_linux_and_says_why_not_on_wayland(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(hotkey_x11, "unavailable", lambda *a, **k: "")
    assert hotkey.supported() and hotkey._backend() == "x11"
    monkeypatch.setattr(hotkey_x11, "unavailable", lambda *a, **k: "A global hotkey is not available on Wayland.")
    s = hotkey.apply("Ctrl+Alt+N")
    assert not s.supported and not s.registered and "Wayland" in s.reason


def test_apply_on_x11_registers_a_clash_and_stops_the_old_grab(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(hotkey_x11, "unavailable", lambda *a, **k: "")
    monkeypatch.setattr(hotkey, "_action", lambda: None)
    seen = {}

    def fake_listen(mods, key, done, ready, action, stop, **_):
        seen["key"], seen["mods"] = key, mods
        done["error"] = hotkey_x11.BAD_ACCESS
        ready.set()

    monkeypatch.setattr(hotkey_x11, "listen", fake_listen)
    s = hotkey.apply("Ctrl+Alt+J")
    assert seen == {"key": "J", "mods": 3}
    assert s.supported and not s.registered and "already used by another program" in s.reason
    stopped = []
    hotkey._listener["stop"] = lambda: stopped.append(1)
    hotkey._stop()
    assert stopped == [1] and hotkey._listener["stop"] is None


def test_x_modifier_masks():
    assert hotkey_x11.x_modifiers(0x1 | 0x2 | 0x4 | 0x8) == 8 | 4 | 1 | 0x40


def test_real_libx11_under_xvfb_grabs_fires_clashes_and_releases(monkeypatch):
    """L-general-1100: the fake library hid a TypeError in the handler restore; this runs the real one."""
    import shutil
    import subprocess
    import time

    import pytest

    if not (shutil.which("Xvfb") and sys.platform.startswith("linux")):
        pytest.skip("needs Xvfb")
    try:
        xt = ctypes.CDLL("libXtst.so.6")
        xl = ctypes.CDLL("libX11.so.6")
    except OSError:
        pytest.skip("needs libX11 and libXtst")
    disp = ":" + str(90 + (id(monkeypatch) % 9))
    srv = subprocess.Popen(["Xvfb", disp, "-screen", "0", "400x300x24"], stderr=subprocess.DEVNULL)
    try:
        time.sleep(1.0)
        monkeypatch.setenv("DISPLAY", disp)
        xl.XOpenDisplay.restype = ctypes.c_void_p
        xl.XOpenDisplay.argtypes = [ctypes.c_char_p]
        xl.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        xl.XStringToKeysym.restype = ctypes.c_ulong
        xl.XFlush.argtypes = [ctypes.c_void_p]
        xt.XTestFakeKeyEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
        d = xl.XOpenDisplay(disp.encode())
        assert d

        def key(name, down):
            xt.XTestFakeKeyEvent(d, xl.XKeysymToKeycode(d, xl.XStringToKeysym(name.encode())), down, 0)

        def combo():
            for k in ("Control_L", "Alt_L", "N"):
                key(k, 1)
            for k in ("N", "Alt_L", "Control_L"):
                key(k, 0)
            xl.XFlush(d)

        def start(action):
            done, ready, stop = {}, threading.Event(), threading.Event()
            th = threading.Thread(target=hotkey_x11.listen, args=(0x3, "N", done, ready, action, stop))
            th.start()
            assert ready.wait(5)
            return done, stop, th

        def wait_for(pred):
            for _ in range(40):
                if pred():
                    return True
                time.sleep(0.1)
            return False

        hits: list[int] = []
        done, stop, th = start(lambda: hits.append(1))
        assert "error" not in done
        combo()
        assert wait_for(lambda: hits)
        done2, stop2, th2 = start(None)
        assert done2["error"] == hotkey_x11.BAD_ACCESS
        th2.join(3)
        stop.set()
        th.join(3)
        done3, stop3, th3 = start(lambda: hits.append(2))
        assert "error" not in done3
        combo()
        assert wait_for(lambda: 2 in hits)
        stop3.set()
        th3.join(3)
    finally:
        srv.terminate()
