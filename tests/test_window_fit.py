"""L-general-433 and L861: Windows Snap (Win+Left, Win+Right, Snap Layouts) did nothing
or went back on the app window (the owner, Windows at 200%, 2560 by 1504 work area).
pywebview 6.2.1's WinForms form is system dpi aware with AutoScaleMode.Dpi, so its
already physical min_size and first size were scaled a second time. One test per
cause, plus the log that proves it on the owner's next run. Fake form, user32 and
.NET calls with a fixed clock: the real form is unverified here."""
import inspect
import logging
from types import SimpleNamespace

import pytest

from tessellate.core import window_fit

#: The owner's work area: 2560 by 1600 at dpi 192, less a 96 px taskbar.
OWNER_WORK = (0, 0, 2560, 1504)
LOG = "tessellate.core.window_fit"


def test_owner_screen_fits_a_half_snap():
    width, height = window_fit.min_size_physical(window_fit.WINDOW_MIN, 192, OWNER_WORK)
    assert (width, height) == (840, 752)
    assert width <= 2560 // 2 and height <= 1504


def test_double_scaled_value_did_not_fit():
    # What the form held before: pywebview's scale, then WinForms' again.
    doubled = tuple(v * 2 * 2 for v in window_fit.WINDOW_MIN)
    assert doubled[0] > OWNER_WORK[2] // 2 and doubled[1] > OWNER_WORK[3]


def test_create_min_fits_a_quarter_snap_even_scaled_twice():
    # Cause 1: whatever pywebview is handed is scaled twice before the fit runs.
    for dpi, work in ((192, OWNER_WORK), (336, (0, 0, 3840, 2160)), (96, (0, 0, 1366, 728))):
        scale = dpi / 96
        twice = tuple(int(v * scale * scale) for v in window_fit.CREATE_MIN)
        assert twice[0] <= (work[2] - work[0]) // 2 and twice[1] <= (work[3] - work[1]) // 2, dpi


def test_plain_scale_and_bad_dpi():
    assert window_fit.min_size_physical((420, 500), 96, None) == (420, 500)
    assert window_fit.min_size_physical((420, 500), 144, None) == (630, 750)
    assert window_fit.min_size_physical((420, 500), "x", None) == (420, 500)
    assert window_fit.min_size_physical((420, 500), 9999, None) == (420, 500)


def test_small_screen_quarter_snap_fits():
    # 1366 by 728 at 100%: a quarter snap (half each way) still fits.
    assert window_fit.min_size_physical((420, 500), 96, (0, 0, 1366, 728)) == (420, 364)


def test_first_size_scaled_twice_is_brought_back():
    # L-world-class-956: 1200 by 800 asked became 4800 by 3200 at dpi 192.
    asked = window_fit.min_size_physical(window_fit.WINDOW_SIZE, 192, None)
    assert asked == (2400, 1600)
    assert window_fit.oversized((4800, 3200), asked, OWNER_WORK)
    assert window_fit.oversized((2560, 1504), (1200, 800), OWNER_WORK)  # doubled at 100%
    assert not window_fit.oversized((2400, 1500), asked, OWNER_WORK)
    # At most 90% of the work area, centred: never the full height with an
    # 80 px strip on the left (L-general-547, "a centimetre off the edge").
    assert window_fit.first_bounds(window_fit.WINDOW_SIZE, 192, OWNER_WORK) == (128, 75, 2304, 1353)
    assert window_fit.first_bounds(window_fit.WINDOW_SIZE, 96, (0, 0, 1366, 728)) == (83, 36, 1200, 655)
    assert window_fit.first_bounds(window_fit.WINDOW_SIZE, 96, (0, 0, 2560, 1400)) == (680, 300, 1200, 800)
    assert window_fit.first_bounds(window_fit.WINDOW_SIZE, 96, None) is None


class _Clock:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


class _Event:
    def __init__(self):
        self.handlers = []

    def __iadd__(self, fn):
        self.handlers.append(fn)
        return self


def _box(**kw):
    return SimpleNamespace(**kw)


class _Form:
    """The WinForms form as far as window_fit touches it."""

    def __init__(self, bounds=(80, 0, 4800, 3200), minimum=(1680, 2000), state=0):
        self.Handle = SimpleNamespace(ToInt64=lambda: 4242)
        self.MinimumSize = _box(Width=minimum[0], Height=minimum[1])
        self.MaximumSize = _box(Width=0, Height=0)
        x, y, w, h = bounds
        self.Bounds = _box(X=x, Y=y, Width=w, Height=h)
        self.WindowState = state
        self.FormBorderStyle = "Sizable"
        self.SizeChanged = _Event()
        self.LocationChanged = _Event()
        self.queued = []

    def move(self, x, y, w, h):
        self.Bounds = _box(X=x, Y=y, Width=w, Height=h)

    def BeginInvoke(self, delegate):  # noqa: N802 - the .NET name
        self.queued.append(delegate)

    def run_queued(self):
        queued, self.queued = self.queued, []
        for fn in queued:
            fn()


class _User32:
    def __init__(self, dpi=192, style=0x00CF0000):  # WS_OVERLAPPEDWINDOW
        self.dpi, self.style = dpi, style

    def GetDpiForWindow(self, handle):  # noqa: N802
        assert handle == 4242
        return self.dpi

    def GetWindowLongW(self, handle, index):  # noqa: N802
        assert (handle, index) == (4242, -16)
        return self.style


def _dotnet():
    return {
        "delegate": lambda fn: fn,
        "size": lambda w, h: _box(Width=w, Height=h),
        "rect": lambda x, y, w, h: _box(X=x, Y=y, Width=w, Height=h),
    }


def _watch(form=None, user32=None, clock=None):
    form = form or _Form()
    window = SimpleNamespace(native=form)
    return window_fit.start(
        window, user32=user32 or _User32(), run=False, work=lambda _u, _h: OWNER_WORK,
        dotnet=_dotnet, clock=clock or _Clock(),
    )


def test_fit_sets_the_minimum_and_first_size_through_begin_invoke(caplog):
    form = _Form()
    with caplog.at_level("INFO", logger=LOG):
        watch = _watch(form)
    assert watch.want == (840, 752)
    # Nothing set on the worker thread: the form's own thread runs it.
    assert (form.MinimumSize.Width, form.MinimumSize.Height) == (1680, 2000)
    form.run_queued()
    assert (form.MinimumSize.Width, form.MinimumSize.Height) == (840, 752)
    assert (form.Bounds.Width, form.Bounds.Height, form.Bounds.X) == (2304, 1353, 128)
    assert "was 1680x2000" in caplog.text and "first size 4800x3200 set to 2304x1353" in caplog.text
    assert form.SizeChanged.handlers == [watch.on_size] and form.LocationChanged.handlers == [watch.on_size]


def test_a_window_at_its_asked_size_or_maximised_keeps_its_size():
    form = _Form(bounds=(0, 0, 2400, 1504))
    _watch(form).form.run_queued()
    assert (form.Bounds.Width, form.Bounds.Height) == (2400, 1504)
    form = _Form(state=2)  # Maximized
    _watch(form).form.run_queued()
    assert form.Bounds.Width == 4800


def test_the_log_waits_for_the_server_log_and_then_says_the_state(caplog):
    # Cause 2: the old line was written before the log handlers existed.
    #: The log starts at WARNING before the fit runs: an earlier test in the
    #: same worker can leave the logger at INFO, so the fit line was captured.
    caplog.set_level(logging.WARNING, logger=LOG)
    clock = _Clock()
    watch = _watch(clock=clock)
    watch.form.run_queued()
    watch.tick()
    assert "app window" not in caplog.text and not watch.started
    caplog.set_level(logging.INFO, logger=LOG)
    watch.tick()
    assert "smallest size 840x752 physical (was 1680x2000" in caplog.text
    assert "2304x1353 at 128,75" in caplog.text and "smallest 840x752, largest none" in caplog.text
    assert "sizing frame yes, maximise box yes, caption yes" in caplog.text


def _settle(watch, clock, *bounds):
    for b in bounds:
        watch.form.move(*b)
        watch.on_size(None, None)
        clock.t += 0.05
    clock.t += window_fit.SETTLE
    watch.tick()


def test_a_snap_that_holds_is_logged_with_the_thread_answer_time(caplog):
    clock = _Clock()
    caplog.set_level(logging.INFO, logger=LOG)
    watch = _watch(clock=clock)
    watch.form.run_queued()
    watch.tick()
    _settle(watch, clock, (80, 0, 2400, 1504), (0, 0, 1280, 1504))
    # the probe went to the window's thread; it answers 12 ms later
    clock.t += 0.012
    watch.form.run_queued()
    watch.tick()
    line = caplog.records[-1].getMessage()
    assert "1280x1504 at 0,0" in line and "2 size events" in line
    assert "window thread answered in 12 ms" in line
    assert "went back" not in caplog.text


def test_a_snap_that_went_back_with_no_call_from_the_app_is_a_warning(caplog):
    clock = _Clock()
    caplog.set_level(logging.INFO, logger=LOG)
    watch = _watch(clock=clock, form=_Form(bounds=(80, 0, 2400, 1504), minimum=(840, 752)))
    watch.form.run_queued()
    watch.tick()
    _settle(watch, clock, (0, 0, 1280, 1504), (80, 0, 2400, 1504))
    warn = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warn) == 1
    assert "went back to 2400x1504 at 80,0 after 1280x1504 at 0,0" in warn[0].getMessage()


def test_a_size_this_app_set_is_not_called_a_snap_that_went_back(caplog):
    clock = _Clock()
    caplog.set_level(logging.INFO, logger=LOG)
    watch = _watch(clock=clock, form=_Form(bounds=(80, 0, 2400, 1504), minimum=(840, 752)))
    watch.form.run_queued()
    watch.tick()
    watch.note_call("restore")
    _settle(watch, clock, (0, 0, 1280, 1504), (80, 0, 2400, 1504))
    assert not [r for r in caplog.records if r.levelno == logging.WARNING]
    clock.t += window_fit.PROBE_WAIT
    watch.tick()
    assert "calls from this app: restore" in caplog.text
    assert "window thread did not answer in 2 s" in caplog.text


def test_a_smallest_size_scaled_again_later_is_set_again(caplog):
    clock = _Clock()
    caplog.set_level(logging.INFO, logger=LOG)
    watch = _watch(clock=clock)
    watch.form.run_queued()
    watch.tick()
    watch.form.MinimumSize = _box(Width=1680, Height=1504)  # a dpi change scaled it
    _settle(watch, clock, (0, 0, 1680, 1504))
    clock.t += window_fit.PROBE_WAIT
    watch.tick()
    assert "smallest size had moved to 1680x1504, set again" in caplog.text
    watch.form.run_queued()
    assert (watch.form.MinimumSize.Width, watch.form.MinimumSize.Height) == (840, 752)


def test_the_settled_lines_are_capped(caplog, monkeypatch):
    monkeypatch.setattr(window_fit, "MAX_LINES", 2)
    clock = _Clock()
    caplog.set_level(logging.INFO, logger=LOG)
    watch = _watch(clock=clock)
    watch.form.run_queued()
    watch.tick()
    for i in range(4):
        _settle(watch, clock, (i, 0, 1280, 1504))
        clock.t += window_fit.PROBE_WAIT
        watch.tick()
    assert watch.lines == 2 and watch.skipped == 2
    assert "further lines are not logged" in caplog.text


def test_styles_snap_needs_are_reported_missing():
    watch = _watch(user32=_User32(style=0x00C00000))  # caption only: no sizing frame
    assert "sizing frame no, maximise box no, caption yes" in watch.describe()


def test_every_window_call_from_the_app_is_noted_before_and_after_show(monkeypatch):
    shown, started = _Event(), []
    calls = []
    window = SimpleNamespace(
        events=SimpleNamespace(shown=shown), show=lambda: calls.append("show"), restore=lambda: calls.append("restore"),
        native=None,
    )
    monkeypatch.setattr(window_fit, "start", lambda w: started.append(w))
    assert window_fit.follow(window) is True
    window.show()
    before_show = window_fit._calls_before_show.pop(id(window))
    assert calls == ["show"] and before_show == ["show"]
    noted = []
    window_fit._notes[id(window)] = noted.append
    window.restore()
    assert noted == ["restore"] and calls == ["show", "restore"]
    for fn in shown.handlers:
        fn()
        fn()
    assert started == [window]  # Form.Shown once: the fit and watcher start once
    window_fit._notes.pop(id(window))


def test_start_never_raises_and_skips_off_windows(monkeypatch):
    monkeypatch.setattr(window_fit.sys, "platform", "linux")
    assert window_fit.start(SimpleNamespace()) is None
    assert window_fit.start(SimpleNamespace(native=None), user32=_User32(), run=False, dotnet=_dotnet) is None
    assert window_fit.follow(SimpleNamespace()) is False


def test_both_launch_paths_use_the_fit():
    import tessellate.__main__ as launcher

    src = inspect.getsource(launcher._open_window_onto)
    assert "window_fit.CREATE_MIN" in src and "window_fit.follow(window)" in src
    src = inspect.getsource(launcher)
    assert src.count("min_size=window_fit.CREATE_MIN") == 2
    assert src.count("window_fit.follow(window)") == 2
    assert "min_size=window_fit.WINDOW_MIN" not in src and "min_size=(420, 500)" not in src
    assert "width=1200" not in src


@pytest.mark.parametrize("pattern", ["events.resized", "events.moved", ".resize(", ".move(", "SetWindowPos", "MinimumSize"])
def test_nothing_else_sets_or_reacts_to_the_app_window_size(pattern):
    # Cause 3 checked: no handler on the app window re-applies saved bounds on a
    # size or move event and fights a snap. The desk companion sizes its own
    # pywebview window only (`self.window`, desk_companion.py).
    import pathlib

    root = pathlib.Path(window_fit.__file__).parents[1]
    for rel in ("__main__.py", "core/window_hook.py", "core/quit_hook.py", "core/instance_lock.py"):
        assert pattern not in (root / rel).read_text(encoding="utf-8"), rel


# L-general-547: snapped "a centimetre off the edge" and no Snap Assist ------


class _User32Win(_User32):
    """user32 with the calls the snap fixes make, recorded."""

    def __init__(self, arranged=False, **kw):
        super().__init__(**kw)
        self.is_arranged, self.calls = arranged, []

    def IsWindowArranged(self, handle):  # noqa: N802
        return self.is_arranged

    def SetWindowLongW(self, handle, index, value):  # noqa: N802
        self.calls.append(("style", index, value))
        self.style = value

    def SetWindowPos(self, *args):  # noqa: N802
        self.calls.append(("pos",) + args)


def test_snap_style_has_every_bit_snap_and_snap_assist_need():
    assert window_fit.snap_style(0) == 0x00CF0000  # WS_OVERLAPPEDWINDOW
    assert window_fit.snap_style(0x00CF0000) == 0x00CF0000
    assert window_fit.snap_style(0x10C00000) == 0x10CF0000  # visible, caption only: the rest added
    assert window_fit.snap_style(-1) == 0xFFFFFFFF


def test_missing_snap_styles_are_put_back_on_the_window_thread_only_when_missing():
    user32 = _User32Win(style=0x10C00000)
    watch = _watch(user32=user32)
    assert user32.calls == []  # nothing off the window's thread
    watch.form.run_queued()
    assert user32.calls[0] == ("style", -16, 0x10CF0000)
    assert user32.calls[1] == ("pos", 4242, 0, 0, 0, 0, 0, window_fit.SWP_FRAME_ONLY)
    assert "sizing frame yes, maximise box yes, caption yes" in watch.describe()
    user32 = _User32Win()  # already a native frame: untouched
    _watch(user32=user32).form.run_queued()
    assert user32.calls == []


def test_refit_only_on_a_plain_window_once_per_dpi():
    assert window_fit.refit_allowed(True, False, 192, set())
    assert not window_fit.refit_allowed(True, True, 192, set())  # snapped
    assert not window_fit.refit_allowed(False, False, 192, set())  # maximised or minimised
    assert not window_fit.refit_allowed(True, False, 192, {192})
    assert window_fit.refit_allowed(True, False, 144, {192})


class _CountingForm(_Form):
    """A form whose MinimumSize setter is counted: in WinForms it calls
    SetWindowPos on the current bounds, which ends a snap."""

    def __init__(self, **kw):
        self.sets = 0
        super().__init__(**kw)

    def __setattr__(self, name, value):
        if name == "MinimumSize" and hasattr(self, "MinimumSize"):
            self.sets += 1
        super().__setattr__(name, value)


def test_a_snapped_window_is_never_moved_by_the_fit(caplog):
    clock = _Clock()
    caplog.set_level(logging.INFO, logger=LOG)
    user32 = _User32Win()
    watch = _watch(clock=clock, user32=user32, form=_CountingForm(bounds=(128, 75, 2304, 1353), minimum=(840, 752)))
    watch.form.run_queued()
    watch.tick()
    assert watch.form.sets == 0  # already the size wanted: the setter is not called
    user32.is_arranged = True
    watch.form.MinimumSize = _box(Width=1680, Height=1504)
    _settle(watch, clock, (-16, 0, 1312, 1520))
    clock.t += window_fit.PROBE_WAIT
    watch.tick()
    watch.form.run_queued()
    assert watch.form.sets == 1  # the test's own set only
    assert "left (snapped)" in caplog.text
    assert not [c for c in user32.calls if c[0] == "pos"]


def test_a_drifting_smallest_size_is_set_again_once_per_dpi(caplog):
    clock = _Clock()
    caplog.set_level(logging.INFO, logger=LOG)
    watch = _watch(clock=clock)
    watch.form.run_queued()
    watch.tick()
    for i in range(3):
        watch.form.MinimumSize = _box(Width=1680, Height=1504)
        _settle(watch, clock, (i, 0, 1680, 1504))
        clock.t += window_fit.PROBE_WAIT
        watch.tick()
        watch.form.run_queued()
    assert caplog.text.count(", set again") == 1
    assert caplog.text.count("already set again at this dpi") == 2


def test_the_app_window_has_no_frameless_shadow_margin():
    import tessellate.__main__ as launcher

    assert window_fit.SHADOW is False
    assert inspect.getsource(launcher).count("shadow=window_fit.SHADOW") == 2


# Leaving full screen (the owner's log, 2026-12-22, 200%) ---------------------

#: Where Windows puts a maximised window on the owner's screen.
MAXIMISED = (-13, -13, 2586, 1530)
NORMAL_BOUNDS = (200, 100, 1800, 1200)


class _StateForm(_Form):
    """`_Form` with WinForms' window states and its restore bounds."""

    def __init__(self, bounds=NORMAL_BOUNDS, state=0):
        self._state, self.is_fullscreen, self.seen = 0, False, []
        super().__init__(bounds=bounds, minimum=(840, 752), state=state)

    Bounds = property(lambda self: self._bounds, lambda self, v: self._set(v))

    def _set(self, box):
        self._bounds = box
        if self._state == 0:
            self.RestoreBounds = box
        if not self.seen or self.seen[-1] != _xywh(box):
            self.seen.append(_xywh(box))

    @property
    def WindowState(self):  # noqa: N802
        return self._state

    @WindowState.setter
    def WindowState(self, state):  # noqa: N802
        if state == self._state:
            return
        self._state = state
        if state == 2:
            self.Bounds = _box(**dict(zip(("X", "Y", "Width", "Height"), MAXIMISED)))
        elif state == 0:
            self.Bounds = self.RestoreBounds

    def Invoke(self, delegate):  # noqa: N802
        delegate()


class _Placing(_User32Win):
    """user32 over a `_StateForm`: its style, its placement, and where it is moved."""

    def __init__(self, form):
        super().__init__()
        self.form = form

    def SetWindowLongW(self, handle, index, style):  # noqa: N802
        assert (handle, index) == (4242, -16)
        self.style = style

    def SetWindowPos(self, handle, after, x, y, w, h, flags):  # noqa: N802
        if not flags & 0x0001:  # SWP_NOSIZE
            self.form.Bounds = _box(X=x, Y=y, Width=w, Height=h)
        return 1

    def GetWindowPlacement(self, handle, ref):  # noqa: N802
        place, b = ref._obj, self.form.RestoreBounds
        place.showCmd = 3 if self.form.WindowState == 2 else 1
        rc = place.rcNormalPosition
        rc.left, rc.top, rc.right, rc.bottom = b.X, b.Y, b.X + b.Width, b.Y + b.Height
        return 1

    def SetWindowPlacement(self, handle, ref):  # noqa: N802
        place = ref._obj
        rc, form = place.rcNormalPosition, self.form
        form.RestoreBounds = _box(X=rc.left, Y=rc.top, Width=rc.right - rc.left, Height=rc.bottom - rc.top)
        form._state = 2 if place.showCmd == 3 else 0
        form.Bounds = _box(**dict(zip(("X", "Y", "Width", "Height"), MAXIMISED))) if form._state == 2 else form.RestoreBounds
        return 1


class _Dwm:
    def __init__(self):
        self.calls = []

    def DwmSetWindowAttribute(self, handle, attribute, value, size):  # noqa: N802
        self.calls.append((attribute, value._obj.value & 0xFFFFFFFF))


SCREEN = (0, 0, 2560, 1600)


def _full(form, dwm=None, user32=None):
    window = SimpleNamespace(native=form, toggle_fullscreen=lambda: pytest.fail("pywebview's toggle moves the window twice"))
    return window_fit.fullscreen_toggle(
        window, dwm=dwm or _Dwm(), user32=user32 or _Placing(form), monitor=lambda _u, _h: (SCREEN, OWNER_WORK), dotnet=_dotnet
    )


def _xywh(box):
    return box.X, box.Y, box.Width, box.Height


@pytest.mark.parametrize("state", [2, 0])
def test_full_screen_and_back_are_one_move_each_and_keep_the_state(state):
    # L-general-3530: pywebview's leave went restore bounds, border, old place, maximised.
    form, dwm = _StateForm(), _Dwm()
    form.WindowState = state
    user32 = _Placing(form)
    toggle = _full(form, dwm, user32)
    before = _xywh(form.Bounds)
    form.seen = [before]
    toggle()
    assert form.is_fullscreen and form.seen == [before, SCREEN]
    assert user32.style & 0x00CF0000 == 0, "no frame in full screen"
    form.seen = [SCREEN]
    toggle()
    assert form.seen == [SCREEN, before]
    assert form.WindowState == state and not form.is_fullscreen
    assert user32.style == 0x00CF0000 and _xywh(form.RestoreBounds) == NORMAL_BOUNDS
    form.WindowState = 0  # the owner's restore-down
    assert _xywh(form.Bounds) == NORMAL_BOUNDS
    # Square and borderless while full, as before after; no animation on the way back.
    assert dwm.calls == [(33, 1), (34, 0xFFFFFFFE), (3, 1), (33, 0), (34, 0xFFFFFFFF), (3, 0)]


def test_oversized_normal_bounds_are_not_kept_through_full_screen():
    form = _StateForm(bounds=MAXIMISED)
    toggle = _full(form)
    toggle()
    toggle()
    assert form.Bounds.Width <= 2560 and form.Bounds.Height <= 1504


def test_a_window_with_no_winforms_form_just_toggles():
    calls = []
    window = SimpleNamespace(native=None, toggle_fullscreen=lambda: calls.append(1))
    window_fit.fullscreen_toggle(window)()
    assert calls == [1]


@pytest.mark.parametrize(
    "bounds, healed", [(MAXIMISED, True), ((0, 0, 3000, 900), False), (NORMAL_BOUNDS, False)]
)
def test_a_window_restored_to_more_than_the_work_area_is_brought_back(caplog, bounds, healed):
    caplog.set_level(logging.INFO, logger=window_fit.logger.name)
    clock, form = _Clock(), _StateForm(state=2)
    watch = _watch(form, _User32Win(), clock)
    form.run_queued()
    form.RestoreBounds = _box(**dict(zip(("X", "Y", "Width", "Height"), bounds)))
    form.WindowState = 0
    _settle(watch, clock, _xywh(form.Bounds))
    form.run_queued()
    assert (_xywh(form.Bounds) != bounds) is healed
    if healed:
        assert form.Bounds.Width <= 2560 and form.Bounds.Height <= 1504


def test_a_window_maximised_again_before_the_queued_size_runs_keeps_its_maximised_size(caplog):
    """Restore then maximise (the second copy's handover): the size must not land on the maximised window (L-general-10703)."""
    caplog.set_level(logging.INFO, logger=window_fit.logger.name)  # the watcher waits for the log to be live
    clock, form = _Clock(), _StateForm(state=2)
    watch = _watch(form, _User32Win(), clock)
    form.run_queued()
    form.RestoreBounds = _box(**dict(zip(("X", "Y", "Width", "Height"), MAXIMISED)))
    form.WindowState = 0
    _settle(watch, clock, _xywh(form.Bounds))
    form.WindowState = 2
    before = _xywh(form.Bounds)
    form.run_queued()
    assert _xywh(form.Bounds) == before


def test_a_normal_window_the_owner_stretched_is_left_alone():
    clock, form = _Clock(), _StateForm()
    watch = _watch(form, _User32Win(), clock)
    form.move(*MAXIMISED)
    _settle(watch, clock, MAXIMISED)
    form.run_queued()
    assert _xywh(form.Bounds) == MAXIMISED


def test_the_desktop_window_registers_the_fitted_full_screen_toggle():
    import tessellate.__main__ as launcher

    assert "window_fit.fullscreen_toggle(window)" in inspect.getsource(launcher)


def test_a_restored_event_that_runs_late_does_not_forget_maximised():
    import tessellate.__main__ as launcher

    events = SimpleNamespace(maximized=_Event(), restored=_Event(), minimized=_Event())
    window = SimpleNamespace(events=events, native=SimpleNamespace(WindowState=2))
    launcher._track_window_state(window)
    for handler in events.maximized.handlers + events.restored.handlers:
        handler()
    assert launcher._WINDOW_MEMORY[id(window)]["maximised"] is True
