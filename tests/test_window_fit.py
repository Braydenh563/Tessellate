"""L-general-433: Win+Left and Win+Right did nothing on the app window (the owner,
Windows at 200%). Windows snaps a window into half the screen only when its smallest
size fits there; WinForms scaled pywebview's already physical min_size a second time,
so 420 by 500 became 1680 by 2000 physical on a 2560 by 1504 work area. The window's
smallest size is set again once it is shown, in physical pixels, held to half the
work area. Fake win32 and .NET calls: the real form is unverified here."""
from types import SimpleNamespace

from tessellate.core import window_fit

#: The owner's work area: 2560 by 1600 at dpi 192, less a 96 px taskbar.
OWNER_WORK = (0, 0, 2560, 1504)


def test_owner_screen_fits_a_half_snap():
    width, height = window_fit.min_size_physical(window_fit.WINDOW_MIN, 192, OWNER_WORK)
    assert (width, height) == (840, 752)
    assert width <= 2560 // 2 and height <= 1504


def test_double_scaled_value_did_not_fit():
    # What the form held before: pywebview's scale, then WinForms' again.
    doubled = tuple(v * 2 * 2 for v in window_fit.WINDOW_MIN)
    assert doubled[0] > OWNER_WORK[2] // 2 and doubled[1] > OWNER_WORK[3]


def test_plain_scale_and_bad_dpi():
    assert window_fit.min_size_physical((420, 500), 96, None) == (420, 500)
    assert window_fit.min_size_physical((420, 500), 144, None) == (630, 750)
    assert window_fit.min_size_physical((420, 500), "x", None) == (420, 500)
    assert window_fit.min_size_physical((420, 500), 9999, None) == (420, 500)


def test_small_screen_quarter_snap_fits():
    # 1366 by 728 at 100%: a quarter snap (half each way) still fits.
    assert window_fit.min_size_physical((420, 500), 96, (0, 0, 1366, 728)) == (420, 364)


class _Form:
    def __init__(self):
        self.Handle = SimpleNamespace(ToInt64=lambda: 4242)
        self.MinimumSize = SimpleNamespace(Width=1680, Height=2000)
        self.queued = []

    def BeginInvoke(self, delegate):  # noqa: N802 - the .NET name
        self.queued.append(delegate)


class _User32:
    def __init__(self, dpi):
        self.dpi = dpi

    def GetDpiForWindow(self, handle):  # noqa: N802
        assert handle == 4242
        return self.dpi


def _dotnet():
    return (lambda fn: fn), (lambda w, h: SimpleNamespace(Width=w, Height=h))


def test_fit_sets_the_form_minimum_through_begin_invoke(caplog):
    form = _Form()
    window = SimpleNamespace(native=form)
    with caplog.at_level("INFO", logger="tessellate.core.window_fit"):
        got = window_fit.fit_min_size(
            window, user32=_User32(192), work=lambda _u, _h: OWNER_WORK, dotnet=_dotnet
        )
    assert got == (840, 752)
    # Nothing set on this worker thread: the form's own thread runs it.
    assert (form.MinimumSize.Width, form.MinimumSize.Height) == (1680, 2000)
    assert len(form.queued) == 1
    form.queued[0]()
    assert (form.MinimumSize.Width, form.MinimumSize.Height) == (840, 752)
    assert "was 1680x2000" in caplog.text


def test_fit_never_raises_and_skips_off_windows(monkeypatch):
    monkeypatch.setattr(window_fit.sys, "platform", "linux")
    assert window_fit.fit_min_size(SimpleNamespace()) is None
    broken = SimpleNamespace(native=None)
    assert window_fit.fit_min_size(broken, user32=_User32(96), dotnet=_dotnet) is None


def test_follow_fits_on_every_show(monkeypatch):
    calls = []
    monkeypatch.setattr(window_fit, "fit_min_size", lambda w: calls.append(w))

    class _Event:
        def __init__(self):
            self.handlers = []

        def __iadd__(self, fn):
            self.handlers.append(fn)
            return self

    window = SimpleNamespace(events=SimpleNamespace(shown=_Event()))
    assert window_fit.follow(window) is True
    for fn in window.events.shown.handlers:
        fn()
    assert calls == [window]
    assert window_fit.follow(SimpleNamespace()) is False


def test_both_launch_paths_use_the_fit():
    import inspect

    import tessellate.__main__ as launcher

    for fn in (launcher._open_window_onto,):
        src = inspect.getsource(fn)
        assert "window_fit.WINDOW_MIN" in src and "window_fit.follow(window)" in src
    src = inspect.getsource(launcher)
    assert src.count("min_size=window_fit.WINDOW_MIN") == 2
    assert src.count("window_fit.follow(window)") == 2
    assert "min_size=(420, 500)" not in src
