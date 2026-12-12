"""A fake `win32` for the overlay's tests: records every call and runs a real
message queue, so `OverlayHost` runs its loop on a thread exactly as it would
on Windows (the module imports and runs on any platform)."""

from __future__ import annotations

import ctypes
import queue
import threading
from typing import Any

from tessellate.core.overlay import win32 as k

#: A message only the fake's loop sees: `drained` posts it behind the queued commands.
_DRAINED = 0xBFFF


class FakeDll:
    def __init__(self, owner: "FakeWin32", name: str) -> None:
        self._owner = owner
        self._name = name

    def __getattr__(self, fn: str) -> Any:
        if fn.startswith("_"):
            raise AttributeError(fn)

        def call(*args: Any) -> Any:
            return self._owner.call(self._name, fn, args)

        return call


class FakeWin32:
    def __init__(self, cursor: tuple[int, int] = (500, 400)) -> None:
        self.calls: list[tuple[str, str, tuple[Any, ...]]] = []
        self.threads: dict[str, set[int]] = {}
        self.messages: "queue.Queue[tuple[int, int, int, int]]" = queue.Queue()
        self.wndproc: Any = None
        self.cursor = cursor
        self.buffers: list[Any] = []
        self.layered: list[dict[str, Any]] = []
        self.dib_bits: Any = None
        self.timers: dict[int, int] = {}
        #: The high-resolution pace timer: `SetWaitableTimer` files its delay under timer id 1 as well (so a
        #: test that waits for "the next wake" sees either kind), and the timer fires only when a test calls
        #: `fire_pace()`: a fake that fired by itself would run the figure at full speed.
        self.pace_delays: list[float] = []
        self.pace_fire = threading.Event()
        #: (work area, dpi) of each monitor, and the answers the shell gives.
        self.monitor_list: list[tuple[tuple[int, int, int, int], int]] = [((0, 0, 1920, 1040), 96)]
        self.monitor_full: list[tuple[int, int, int, int]] = []  # each monitor's whole rectangle (rcMonitor), if a test sets it
        self.autohide = False  # the taskbar's auto-hide setting
        self.notification = 5  # QUNS_ACCEPTS_NOTIFICATIONS
        self.animations = 1
        #: (GetTickCount, last input tick); None answers "unknown" like a failed call.
        self.last_input: tuple[int, int] | None = None
        #: Visible windows, topmost first, as the shell reports them:
        #: {hwnd: {"rect", "title", "pid", "ex", "iconic", "zoomed", "cloaked", "visible"}}.
        self.window_list: dict[int, dict[str, Any]] = {}
        #: The foreground window's text caret: (client rect, the client area's screen origin), or None for none.
        self.caret: tuple[tuple[int, int, int, int], tuple[int, int]] | None = None
        for name in ("user32", "gdi32", "kernel32", "shcore", "shell32", "dwmapi"):
            setattr(self, name, FakeDll(self, name))

    def names(self, dll: str | None = None) -> list[str]:
        return [fn for d, fn, _ in self.calls if dll is None or d == dll]

    def drained(self, timeout: float = 2.0) -> bool:
        """True once the overlay thread has run every command queued before this call. A test that calls the runner
        from its own thread queues its presents (`OverlayHost._call`): they are drawn later, on the overlay thread,
        so a count or a pixel read straight after can see the frame before (the idle tween test read the last step's
        half-way picture, about 1 run in 3 under load). Each queued command posts a message, and the loop drains the
        whole queue on the first, so a marker posted now is reached only after all of them: an event, not a sleep."""
        done = threading.Event()
        self.messages.put((0, _DRAINED, 0, done))
        return done.wait(timeout)

    def post(self, msg: int, wparam: int = 0, lparam: int = 0) -> None:
        self.messages.put((1234, msg, wparam, lparam))

    def call(self, dll: str, fn: str, args: tuple[Any, ...]) -> Any:
        #: A byref is logged as the object it points at: Python 3.11's collector cannot see through a byref, so a
        #: logged one kept the window class, its procedure and so the whole runner alive (L-general-71).
        self.calls.append((dll, fn, tuple(a._obj if type(a).__name__ == "CArgObject" else a for a in args)))
        self.threads.setdefault(fn, set()).add(threading.get_ident())
        handler = getattr(self, f"_{fn}", None)
        return handler(*args) if handler else 1

    # --- the few calls with behaviour -------------------------------------------------
    def _RegisterClassExW(self, ref: Any) -> int:
        self.wndproc = ref._obj.lpfnWndProc
        return 1

    def _UnregisterClassW(self, *args: Any) -> int:
        self.wndproc = None  # as Windows: the class, and with it the procedure, is let go
        return 1

    def _CreateWindowExW(self, *args: Any) -> int:
        return 1234

    def _GetModuleHandleW(self, _name: Any) -> int:
        return 77

    def _GetMessageW(self, ref: Any, *_rest: Any) -> int:
        hwnd, msg, wparam, lparam = self.messages.get()
        while msg == _DRAINED:  # the test's marker (`drained`): never dispatched
            lparam.set()
            hwnd, msg, wparam, lparam = self.messages.get()
        m = ref._obj
        m.hwnd, m.message, m.wParam, m.lParam = hwnd, msg, wparam, lparam
        return 0 if msg == k.WM_QUIT else 1

    def _DispatchMessageW(self, ref: Any) -> int:
        m = ref._obj
        return self.wndproc(m.hwnd, m.message, m.wParam, m.lParam)

    def _PostMessageW(self, hwnd: Any, msg: int, wparam: int, lparam: int) -> int:
        self.messages.put((hwnd, msg, wparam, lparam))
        return 1

    def _PostQuitMessage(self, _code: int) -> None:
        self.messages.put((0, k.WM_QUIT, 0, 0))

    def _DestroyWindow(self, hwnd: Any) -> int:
        # Windows sends WM_DESTROY synchronously from DestroyWindow.
        if self.wndproc is not None:
            self.wndproc(hwnd, k.WM_DESTROY, 0, 0)
        return 1

    def _DefWindowProcW(self, *_args: Any) -> int:
        return 0

    def _CreateWaitableTimerExW(self, *_args: Any) -> int:
        return 4321

    def _SetWaitableTimer(self, _handle: Any, due_ref: Any, *_rest: Any) -> int:
        due = int(due_ref._obj.value)
        if due == -1:  # the host closing: wake the waiting thread so it can end
            self.pace_fire.set()
            return 1
        self.pace_delays.append(-due / 1e7)
        self.timers[1] = max(1, round(-due / 1e4))
        return 1

    def _CancelWaitableTimer(self, _handle: Any) -> int:
        self.timers.pop(1, None)
        return 1

    def _WaitForSingleObject(self, _handle: Any, _ms: int) -> int:
        self.pace_fire.wait()
        self.pace_fire.clear()
        return 0

    def fire_pace(self) -> None:
        self.pace_fire.set()

    def _SetTimer(self, _hwnd: Any, ident: int, ms: int, _cb: Any) -> int:
        self.timers[ident] = ms
        return ident

    def _GetCursorPos(self, ref: Any) -> int:
        ref._obj.x, ref._obj.y = self.cursor
        return 1

    def _GetWindowRect(self, hwnd: Any, ref: Any) -> int:
        """The overlay's own window is 10,20,110,170. Another window's rectangle includes the 7 px invisible resize
        border of Windows 10 and 11 that its extended frame bounds (`rect`) leave out: a test gives it as `outer`."""
        win = self.window_list.get(int(hwnd)) if isinstance(hwnd, int) else None
        box = win.get("outer", win["rect"]) if win else (10, 20, 110, 170)
        ref._obj.left, ref._obj.top, ref._obj.right, ref._obj.bottom = box
        return 1

    def _CreateDIBSection(self, _dc: Any, info_ref: Any, _usage: int, bits_ref: Any, _sec: Any, _off: int) -> int:
        header = info_ref._obj.bmiHeader
        size = header.biWidth * abs(header.biHeight) * 4
        self.dib_bits = ctypes.create_string_buffer(size)
        self.buffers.append(self.dib_bits)
        bits_ref._obj.value = ctypes.addressof(self.dib_bits)
        return 555

    def _UpdateLayeredWindow(self, hwnd: Any, _dst: Any, at: Any, size: Any, _src: Any, origin: Any, key: int, blend: Any, flags: int) -> int:
        # Only the newest frame keeps its pixels: a copy of every frame grew a worker past 6 GB in a long sweep and the
        # kernel killed it, losing the CI runner (3.11 legs, 2026-11-22). Tests read the pixels of `layered[-1]` only.
        if self.layered:
            self.layered[-1].pop("pixels", None)
        self.layered.append(
            {
                "at": (at._obj.x, at._obj.y), "size": (size._obj.cx, size._obj.cy), "flags": flags,
                "alpha_format": blend._obj.AlphaFormat, "const_alpha": blend._obj.SourceConstantAlpha,
                "pixels": bytes(self.dib_bits.raw),
            }
        )
        return 1

    def _EnumDisplayMonitors(self, _dc: Any, _rect: Any, callback: Any, _data: Any) -> int:
        for index in range(len(self.monitor_list)):
            callback(index + 100, None, None, 0)
        return 1

    def _GetMonitorInfoW(self, hmon: Any, ref: Any) -> int:
        left, top, right, bottom = self.monitor_list[int(hmon) - 100][0]
        work = ref._obj.rcWork
        work.left, work.top, work.right, work.bottom = left, top, right, bottom
        if self.monitor_full:  # the whole monitor, for the taskbar tests; otherwise left zero
            full = ref._obj.rcMonitor
            full.left, full.top, full.right, full.bottom = self.monitor_full[int(hmon) - 100]
        return 1

    def _FindWindowW(self, cls: Any, _title: Any) -> int:
        """The primary taskbar (class Shell_TrayWnd) is window 9001 when a test lists it; 0 when there is none."""
        return 9001 if cls == "Shell_TrayWnd" and 9001 in self.window_list else 0

    def _FindWindowExW(self, _parent: Any, after: Any, cls: Any, _title: Any) -> int:
        """The next window of class `cls` (a listed window's `cls`) after `after` (None: from the first)."""
        order = [h for h, win in self.window_list.items() if win.get("cls") == cls]
        if after:
            order = order[order.index(int(after)) + 1:] if int(after) in order else []
        return order[0] if order else 0

    def _GetClassNameW(self, hwnd: Any, buf: Any, _size: int) -> int:
        """A window's class: its `cls`, Shell_TrayWnd for 9001, else none."""
        win = self.window_list.get(int(hwnd)) if isinstance(hwnd, int) else None
        name = (win.get("cls") or ("Shell_TrayWnd" if int(hwnd) == 9001 else "")) if win else ""
        buf.value = name
        return len(name)

    def _SHAppBarMessage(self, message: int, data: Any) -> int:
        """ABM_GETSTATE (4): ABS_AUTOHIDE is 1, per window when a test gives `autohide` on it. ABM_GETTASKBARPOS (5):
        the window's `edge` (ABE_LEFT 0 to ABE_BOTTOM 3) and its rectangle, or 0 when a test gives no edge."""
        win = self.window_list.get(int(data._obj.hWnd or 0)) if data is not None else None
        if message == 4:
            return int(win["autohide"] if win and "autohide" in win else self.autohide)
        if message == 5 and win and "edge" in win:
            data._obj.uEdge = win["edge"]
            rc = data._obj.rc
            rc.left, rc.top, rc.right, rc.bottom = win["rect"]
            return 1
        return 0

    def _GetDpiForMonitor(self, hmon: Any, _kind: int, x_ref: Any, y_ref: Any) -> int:
        x_ref._obj.value = y_ref._obj.value = self.monitor_list[int(hmon) - 100][1]
        return 0

    # --- windows and monitors under a point ---------------------------------------------------
    def _EnumWindows(self, callback: Any, _data: Any) -> int:
        for hwnd in list(self.window_list):
            callback(hwnd, 0)
        return 1

    def _win(self, hwnd: Any) -> dict[str, Any]:
        return self.window_list[int(hwnd)]

    def _IsWindowVisible(self, hwnd: Any) -> int:
        return int(self._win(hwnd).get("visible", True))

    def _IsIconic(self, hwnd: Any) -> int:
        return int(self._win(hwnd).get("iconic", False))

    def _IsZoomed(self, hwnd: Any) -> int:
        return int(self._win(hwnd).get("zoomed", False))

    def _GetWindowLongW(self, hwnd: Any, index: int) -> int:
        win = self._win(hwnd)
        if index == -16:  # GWL_STYLE: WS_VISIBLE unless the window is listed hidden, or a test gives `style`
            return int(win.get("style", 0x10000000 if win.get("visible", True) else 0))
        return int(win.get("ex", 0))

    def _GetWindowTextLengthW(self, hwnd: Any) -> int:
        return len(self._win(hwnd).get("title", "x"))

    #: The foreground window (a test sets it to a listed window to put a full-screen program in front).
    foreground = 900

    def _GetForegroundWindow(self) -> int:
        return self.foreground

    #: `(percent, on mains)` the fake reports, or None for a desktop with no battery (flag 128), the default.
    battery: tuple[int, bool] | None = None

    def _GetSystemPowerStatus(self, ref: Any) -> int:
        status = ref._obj
        if self.battery is None:
            status.BatteryFlag = 128
        else:
            status.BatteryLifePercent, status.ACLineStatus = self.battery[0], int(self.battery[1])
        return 1

    def _GetGUIThreadInfo(self, _thread: int, ref: Any) -> int:
        info = ref._obj
        if self.caret is None:
            info.hwndCaret = None
            return 1
        left, top, right, bottom = self.caret[0]  # client space; ClientToScreen adds self.caret[1]
        info.hwndCaret = 901
        info.rcCaret.left, info.rcCaret.top, info.rcCaret.right, info.rcCaret.bottom = left, top, right, bottom
        return 1

    def _ClientToScreen(self, _hwnd: Any, ref: Any) -> int:
        ox, oy = self.caret[1] if self.caret else (0, 0)
        ref._obj.x += ox
        ref._obj.y += oy
        return 1

    def _GetAncestor(self, hwnd: Any, _flags: int) -> int:
        return int(self._win(hwnd).get("root", hwnd))  # the root owner; a window with no owner is its own

    def _GetLastActivePopup(self, hwnd: Any) -> int:
        return int(self._win(hwnd).get("popup", hwnd))

    def _GetWindowThreadProcessId(self, hwnd: Any, pid_ref: Any) -> int:
        if pid_ref is None:
            return 77
        pid_ref._obj.value = self._win(hwnd).get("pid", 4242)
        return 1

    def _DwmGetWindowAttribute(self, hwnd: Any, attr: int, ref: Any, _size: int) -> int:
        win = self._win(hwnd)
        if attr == k.DWMWA_CLOAKED:
            ref._obj.value = int(win.get("cloaked", False))  # real values: 1 app, 2 shell, 4 inherited
        else:
            r = ref._obj
            # `frame` stands in for what DWM answers when it is not the window's rectangle: an empty one for a window
            # that draws its own frame (INBOX 1696 b), and `rect` then comes from GetWindowRect (`outer`)
            r.left, r.top, r.right, r.bottom = win.get("frame", win["rect"])
        return 0

    def _MonitorFromPoint(self, pt: Any, _flags: int) -> int:
        best, best_d = 100, None
        for index, (area, _dpi) in enumerate(self.monitor_list):
            dx = max(area[0] - pt.x, 0, pt.x - area[2] + 1)
            dy = max(area[1] - pt.y, 0, pt.y - area[3] + 1)
            d = dx * dx + dy * dy
            if best_d is None or d < best_d:
                best, best_d = 100 + index, d
        return best

    def _GetLastInputInfo(self, ref: Any) -> int:
        if self.last_input is None:
            return 0
        ref._obj.dwTime = self.last_input[1]
        return 1

    def _GetTickCount(self) -> int:
        return self.last_input[0] if self.last_input else 0

    def _SHQueryUserNotificationState(self, ref: Any) -> int:
        ref._obj.value = self.notification
        return 0

    def _SystemParametersInfoW(self, _action: int, _param: int, ref: Any, _flags: int) -> int:
        ref._obj.value = self.animations
        return 1
