"""Checks that need a real Windows or macOS machine, run on GitHub's hosted runners.

    python packaging/device_check.py --out out <check>...

Each check asserts, saves a screenshot or a log into --out, and adds a PASS or FAIL line to
--out/results.md (and the job summary). One failing check does not stop the next; the exit
code is 1 when any failed. Run by .github/workflows/device-checks.yml.
"""

from __future__ import annotations

import argparse
import collections
import contextlib
import ctypes
import ctypes.wintypes
import datetime as dt
import functools
import http.cookiejar
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # a test loads this file by its path
import device_day  # noqa: E402
import device_upgrade  # noqa: E402
import frozen_smoke  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
OUT = Path("out")
WINDOWS = sys.platform == "win32"


def say(text: str) -> None:
    #: A Windows runner's console is cp1252: one "↵" in a page's text ended the whole run with its results unsaid.
    print(text.encode(sys.stdout.encoding or "utf-8", "replace").decode(sys.stdout.encoding or "utf-8"), flush=True)


def need(ok: object, words: str) -> None:
    if not ok:
        raise AssertionError(words)


def shot(name: str, box: tuple[int, int, int, int] | None = None) -> None:
    from PIL import ImageGrab

    try:
        ImageGrab.grab(bbox=box, all_screens=box is None).save(OUT / f"{name}.png")
    except OSError as exc:
        say(f"no screenshot {name}: {exc}")


# ---- Windows helpers ---------------------------------------------------------


def user32():
    u = ctypes.WinDLL("user32", use_last_error=True)
    u.SetProcessDPIAware()
    return u


def class_of(hwnd: int) -> str:
    name = ctypes.create_unicode_buffer(64)
    user32().GetClassNameW(hwnd, name, 64)
    return name.value


def windows_of(pid: int | None = None, title: str | None = None, hidden: bool = False) -> list[tuple[int, int, str, tuple[int, int, int, int]]]:
    """Visible (or, with `hidden`, all) top-level windows as (hwnd, pid, title, rect), topmost first."""

    u = user32()
    found: list = []
    proto = ctypes.WINFUNCTYPE(ctypes.wintypes.BOOL, ctypes.wintypes.HWND, ctypes.wintypes.LPARAM)

    def each(hwnd, _):  # noqa: ANN001
        if not hidden and not u.IsWindowVisible(hwnd):
            return True
        owner = ctypes.wintypes.DWORD()
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        text = ctypes.create_unicode_buffer(256)
        u.GetWindowTextW(hwnd, text, 256)
        r = ctypes.wintypes.RECT()
        u.GetWindowRect(hwnd, ctypes.byref(r))
        if (pid is None or owner.value == pid) and (title is None or text.value == title):
            found.append((hwnd, owner.value, text.value, (r.left, r.top, r.right, r.bottom)))
        return True

    u.EnumWindows(proto(each), 0)
    return found


def rect_of(hwnd: int) -> tuple[int, int, int, int]:
    r = ctypes.wintypes.RECT()
    user32().GetWindowRect(hwnd, ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def drag(start: tuple[int, int], delta: tuple[int, int]) -> None:
    u = user32()
    u.SetCursorPos(*start)
    time.sleep(0.3)
    u.mouse_event(0x0002, 0, 0, 0, 0)  # left down
    for i in range(1, 21):
        time.sleep(0.03)
        u.SetCursorPos(start[0] + delta[0] * i // 20, start[1] + delta[1] * i // 20)
        u.mouse_event(0x0001, 0, 0, 0, 0)
    time.sleep(0.2)
    u.mouse_event(0x0004, 0, 0, 0, 0)  # left up
    time.sleep(0.8)


def wait_for(what, timeout: float, words: str):  # noqa: ANN001, ANN201
    end = time.time() + timeout
    while time.time() < end:
        got = what()
        if got:
            return got
        time.sleep(0.5)
    raise AssertionError(f"timed out after {timeout:.0f} s: {words}")


def health(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as r:
            return r.status == 200
    except OSError:
        return False


def logs_of(data: Path) -> str:
    return "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in sorted(data.glob("logs/*.log")))


#: The data folders this check made, for the report of a failure.
FOLDERS: list[Path] = []


def data_folder(**prefs: object) -> Path:
    """A new notebook's folder, with these preferences already chosen."""
    data = Path(tempfile.mkdtemp())
    if prefs:
        (data / "preferences.json").write_text(json.dumps(prefs), encoding="utf-8")
    FOLDERS.append(data)
    return data


def powershell(script: str) -> str:
    done = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True, errors="replace", timeout=60)
    if done.stderr.strip():
        say(f"powershell: {done.stderr.strip()[:600]}")
    return done.stdout


def explain(name: str) -> None:
    """What was running, listening and on screen when `name` failed, and the app's own words: into --out and the log."""
    lines = []
    if WINDOWS:
        lines += ["-- processes (pid, parent, started, command)"]
        lines += powershell(
            "Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^(python|pythonw|cmd|powershell|tessellate|msedgewebview2)' "
            "-and $_.CommandLine -notlike '*--type=*' } | ForEach-Object { \"$($_.ProcessId) $($_.ParentProcessId) "
            "$($_.CreationDate.ToString('HH:mm:ss')) $($_.CommandLine)\" }"
        ).splitlines()
        held = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True).stdout.splitlines()
        lines += ["-- listening on 8000 and 87xx", *(x.strip() for x in held if re.search(r":(8000|87\d\d)\s.*LISTENING", x))]
        lines += ["-- windows", *(f"{w[1]} {w[2]!r} {w[3]}" for w in windows_of() if w[2])]
    for data in FOLDERS:
        lock = data / "instance.lock"
        said = [x for x in logs_of(data).splitlines() if not re.search(r'"(GET|HEAD) /', x)]
        held_by = re.sub(r'("token": ")[^"]*', r"\1...", lock.read_text(encoding="utf-8")) if lock.exists() else "none"
        lines += [f"-- {data}: instance.lock {held_by}", *said[-60:]]
    (OUT / f"fail-{name}.txt").write_text("\n".join(lines), encoding="utf-8")
    say("\n".join(x[:300] for x in lines))


def kill_tree(proc: subprocess.Popen) -> None:
    if WINDOWS:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
    else:
        proc.kill()


# ---- packaged Windows app ----------------------------------------------------


def exe() -> Path:
    return ROOT / "dist" / "Tessellate" / "Tessellate.exe"


def splash_pids() -> list[int]:
    """The processes drawing scripts/splash.ps1 now."""
    ask = (
        "Get-CimInstance Win32_Process -Filter \"Name='powershell.exe'\" | "
        "Where-Object { $_.ProcessId -ne $PID -and $_.CommandLine -like '*-File*splash.ps1*' } | ForEach-Object { $_.ProcessId }"
    )
    got = subprocess.run(["powershell", "-NoProfile", "-Command", ask], capture_output=True, text=True, timeout=60).stdout
    return [int(x) for x in got.split()]


def main_window(not_pid: int = 0):  # noqa: ANN201
    """The app's own window titled Tessellate, from a process other than `not_pid`."""
    return [w for w in windows_of(title="Tessellate") if w[3][2] - w[3][0] > 600 and w[1] != not_pid]


def app_window(data: Path, port: int, stderr=None):  # noqa: ANN001, ANN201
    """The packaged app, launched as the Start Menu does: (process, hwnd, splash seen) once the page is in the window."""
    env = dict(os.environ, TESSELLATE_DATA_DIR=str(data), TESSELLATE_PORT=str(port))
    started = time.time()
    proc = subprocess.Popen([str(exe()), "--desktop"], env=env, cwd=tempfile.gettempdir(), stdout=stderr, stderr=stderr)
    seen: list[int] = []

    def serving() -> bool:
        if not seen:
            seen.extend(splash_pids())
        return health(port)

    wait_for(serving, 90, "the server answering /health")
    main = wait_for(main_window, 60, "a main window titled Tessellate")
    say(f"window after {time.time() - started:.1f} s: {main[0][3]}")
    time.sleep(8)  # the splash goes and the page draws
    return proc, main[0][0], bool(seen)


def check_packaged_start_drag() -> str:
    data = data_folder()
    proc, hwnd, splashed = app_window(data, 8771)
    try:
        u = user32()
        mine = windows_of(pid=next(w[1] for w in windows_of(title="Tessellate")))
        say(f"visible windows of the app: {[(w[2], w[3]) for w in mine]}")
        big = [w for w in mine if w[3][2] - w[3][0] > 100 and w[3][3] - w[3][1] > 100]
        need(len(big) == 1, f"{len(big)} windows of the app are up ({[w[2] for w in big]})")
        need(splashed, "no splash was seen while starting, so its end proves nothing")
        splash_ended("the splash ending")
        u.ShowWindow(hwnd, 1)
        u.SetForegroundWindow(hwnd)
        # The runner's own console can be on top, and SetForegroundWindow is refused to a background process.
        u.SetWindowPos(ctypes.wintypes.HWND(hwnd), ctypes.wintypes.HWND(-1), 0, 0, 0, 0, 0x0003)  # topmost, same place and size
        time.sleep(1)
        before = rect_of(hwnd)
        shot("start-before-drag")
        drag((before[0] + 250, before[1] + 15), (120, 80))
        after = rect_of(hwnd)
        shot("start-after-drag")
        moved = (after[0] - before[0], after[1] - before[1])
        need(abs(moved[0] - 120) <= 20 and abs(moved[1] - 80) <= 20, f"dragged by (120, 80), the window moved by {moved}")
        need(u.IsHungAppWindow(hwnd) == 0, "the window is not responding")
        return f"one window after the splash; {before} -> {after}, moved {moved}"
    finally:
        (OUT / "start.log").write_text(logs_of(data), encoding="utf-8")
        kill_tree(proc)


PASSWORD = "testpassword123"


def returning_page(browser):  # noqa: ANN001, ANN201
    """A page past the welcome and the tour, which otherwise sit over everything a check presses."""
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.add_init_script("localStorage.setItem('onboardingDone', '1'); localStorage.setItem('tourDone', '1');")
    return page


def splash_ended(what: str) -> None:
    """The splash's own process gone soon after the window is up; it would otherwise give up only after minutes."""
    started = time.time()
    wait_for(lambda: not splash_pids(), 30, what)
    say(f"the splash's process had ended {time.time() - started:.1f} s after being asked")


def open_settings(page, section: str, tab: str = "") -> None:  # noqa: ANN001
    """A Settings section, at its tab (the old design) or that group opened in the one page (the new). A first desktop run asks its console question over the page: answered first."""
    page.wait_for_timeout(4000)
    asked = page.locator(".confirm-overlay .confirm-actions button")
    while asked.count():
        asked.first.click()
        page.wait_for_timeout(800)
    page.evaluate(f"openSettingsModal({section!r})")
    if tab:
        strip = page.locator(f'#{section}-tabs button[title="{tab}"]')
        group = page.locator(f"#settings-{section} details.settings-fold", has=page.locator(f'summary h3:text-is("{tab}")'))
        strip.or_(group).locator("visible=true").first.wait_for(timeout=20_000)
        if strip.is_visible():
            strip.click()
        elif not group.evaluate("fold => fold.open"):
            group.locator("summary h3").click()


def press_restart(port: int) -> None:
    """Restart, pressed in the page: Settings, About, the button, then the question's own yes."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as play:
        browser = play.chromium.launch(channel="msedge")
        try:
            page = returning_page(browser)
            page.goto(f"http://127.0.0.1:{port}", wait_until="domcontentloaded")
            page.fill("#lock-password", PASSWORD)
            page.click("#lock-submit")
            page.wait_for_timeout(3000)
            open_settings(page, "about")
            page.click("#about-restart")
            with page.expect_response(lambda r: r.url.endswith("/system/restart")) as asked:
                page.click(".confirm-actions button:last-child")
            need(asked.value.json().get("restarting"), f"the app would not restart: {asked.value.json()}")
        finally:
            browser.close()


def set_password(port: int) -> None:
    body = json.dumps({"password": PASSWORD}).encode()
    setup = urllib.request.Request(f"http://127.0.0.1:{port}/auth/setup", data=body, headers={"Content-Type": "application/json"})
    urllib.request.urlopen(setup, timeout=60).close()


def teardown_errors(texts: dict[str, str]) -> list[str]:
    """Every line of the captured output and logs that says a window class failed to go, or that Python fell over."""
    bad = ("Error = 1411", "Failed to unregister class Chrome_WidgetWin", "Traceback")
    return [f"{name}: {line}" for name, text in texts.items() for line in text.splitlines() if any(b in line for b in bad)]


def captured(data: Path, stdio: Path) -> dict[str, str]:
    return {stdio.name: stdio.read_text(encoding="utf-8", errors="replace"), f"{stdio.stem} app log": logs_of(data)}


def prove_1411_is_seen() -> None:
    """A child writes the line to fd 2, where Chromium writes it, into a file opened as the app's is: it must be found."""
    stdio = OUT / "planted-stderr.log"
    line = "[1226/000000.000:ERROR:window_impl.cc(124)] Failed to unregister class Chrome_WidgetWin_0. Error = 1411"
    with stdio.open("w") as f:
        subprocess.run([sys.executable, "-c", f"import os; os.write(2, {(line + chr(10)).encode()!r})"], stdout=f, stderr=f, check=True)
    found = teardown_errors({"planted": stdio.read_text(encoding="utf-8")})
    need(len(found) == 1, f"a planted 1411 line was not found: {found}")


def restart_once(start, data: Path, port: int, round_: int) -> str:  # noqa: ANN001
    """One fresh start, its native output in a file, Restart pressed, the new window up, then closed."""
    stdio = OUT / f"{start.__name__}-{round_}-stderr.log"
    with stdio.open("w") as out:
        proc = start(data, port, out)
    old = main_window()[0][1]
    if round_ == 1:
        set_password(port)
    press_restart(port)
    wait_for(lambda: not health(port), 60, f"press {round_}: the old copy leaving")
    wait_for(lambda: health(port), 180, f"press {round_}: the new copy answering")
    new = wait_for(lambda: main_window(not_pid=old), 90, f"press {round_}: the window coming back")[0]
    time.sleep(8)
    splash_ended(f"press {round_}: the splash ending")
    close_window(new, f"press {round_}")
    try:
        proc.wait(30)
    except subprocess.TimeoutExpired:
        kill_tree(proc)
        raise AssertionError(f"press {round_}: the first copy's process was still running") from None
    found = teardown_errors(captured(data, stdio))
    need(not found, f"press {round_}: {found[:5]}")
    return f"{new[3]}"


def close_window(window, what: str) -> None:  # noqa: ANN001
    """The window's X, with close-to-tray off: the process ends with it. The caller opens the app again at once, as a person does."""
    started = time.time()
    user32().PostMessageW(window[0], 0x0010, 0, 0)  # WM_CLOSE
    wait_for(lambda: window[1] not in app_pids(), 15, f"{what}: the closed app's process ending")
    say(f"{what}: closed and gone in {time.time() - started:.1f} s")


def app_pids() -> set[int]:
    """The app's processes and its launcher's: python, pythonw, the packaged exe, and cmd running start.bat."""
    ask = (
        "Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'Tessellate.exe' -or ($_.Name -match '^pythonw?.exe$' -and "
        "$_.CommandLine -like '*-m tessellate*') -or ($_.Name -eq 'cmd.exe' -and $_.CommandLine -match 'start(-desktop)?.bat') } | "
        "ForEach-Object { $_.ProcessId }"
    )
    return {int(x) for x in powershell(ask).split()}


def end_app(port: int) -> None:
    """Nothing of the app left running, on whatever port, so the next check starts clean."""
    for pid in {w[1] for w in main_window()} | app_pids():
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True)
    port_processes_gone(port)


def packaged(data: Path, port: int, out):  # noqa: ANN001, ANN201
    return app_window(data, port, out)[0]


def restart_five(start, port: int) -> str:  # noqa: ANN001
    prove_1411_is_seen()
    # Close must quit, not hide to the tray, or nothing exits and nothing can log 1411.
    data = data_folder(close_to_tray=False, show_console_on_startup=False)
    try:
        for i in range(1, 6):
            restart_once(start, data, port, i)
    finally:
        (OUT / f"restart-{start.__name__}.log").write_text(logs_of(data), encoding="utf-8")
        if sys.exc_info()[0] is None:
            end_app(port)
    return "Restart pressed in the page five times, closed and opened again on the same port each time; no 1411 or traceback in stderr or logs (a planted one is found)"


def check_packaged_restart() -> str:
    return restart_five(packaged, 8772)


def source_desktop(data: Path, port: int, out):  # noqa: ANN001, ANN201
    """start-desktop.bat on the .venv the launcher built, its output in `out`."""
    env = dict(os.environ, TESSELLATE_DATA_DIR=str(data), TESSELLATE_PORT=str(port))
    proc = subprocess.Popen(["cmd", "/c", ".\\start-desktop.bat"], cwd=ROOT, env=env, stdout=out, stderr=out, stdin=subprocess.DEVNULL)
    wait_for(main_window, 900, "a main window titled Tessellate")
    wait_for(lambda: health(port), 60, f"the window's server answering on {port}")
    time.sleep(8)
    return proc


def check_desktop_restart() -> str:
    return restart_five(source_desktop, 8774)


def consoles() -> set[int]:
    """Visible console windows, the classic one and Windows Terminal."""
    return {w[0] for w in windows_of() if class_of(w[0]) in ("ConsoleWindowClass", "CASCADIA_HOSTING_WINDOW_CLASS")}


def console_state() -> str:
    """Every console window, hidden ones too, and every console host with its parent: why one is or is not on screen."""
    u = user32()
    kinds = ("ConsoleWindowClass", "CASCADIA_HOSTING_WINDOW_CLASS", "PseudoConsoleWindow")
    seen = [f"{class_of(w[0])} pid {w[1]} {w[2]!r} {w[3]} visible {bool(u.IsWindowVisible(w[0]))}" for w in windows_of(hidden=True)
            if class_of(w[0]) in kinds]
    hosts = powershell(
        "Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^(conhost|openconsole|windowsterminal|cmd|python)' } | "
        "ForEach-Object { \"$($_.ProcessId) $($_.ParentProcessId) $($_.CommandLine)\" }")
    return "\n".join([*seen, hosts])


def check_desktop_console() -> str:
    """Restart with the console hidden in Settings brings the window back and no console; shown, a console comes (the control)."""
    got = {}
    for shown in (False, True):
        data = data_folder(close_to_tray=False, show_console_on_startup=shown, console_view_intro_seen=True)
        with (OUT / f"console-{int(shown)}-stderr.log").open("w") as out:
            source_desktop(data, 8775, out)
        try:
            old = main_window()[0][1]
            set_password(8775)
            before = consoles()
            press_restart(8775)
            wait_for(lambda: not health(8775), 60, "the old copy leaving")
            wait_for(lambda: health(8775), 180, "the new copy answering")
            wait_for(lambda: main_window(not_pid=old), 90, "the window coming back")
            time.sleep(8)
            got[shown] = len(consoles() - before)
            say(f"console {'shown' if shown else 'hidden'}:\n{console_state()}")
            shot(f"console-{int(shown)}")
        finally:
            (OUT / f"console-{int(shown)}-app.log").write_text(logs_of(data), encoding="utf-8")
            if sys.exc_info()[0] is None:
                end_app(8775)
    need(got[True] >= 1, f"with the console shown none appeared, so this cannot see one: {got}")
    need(got[False] == 0, f"Restart with the console hidden opened {got[False]} console window(s)")
    return f"new visible console windows after Restart: hidden 0, shown {got[True]}"


def one_way(name: str, start, data: Path, port: int, console: bool) -> None:  # noqa: ANN001
    """Started this way: one window and no loop; started again: still the one; closed: no window, process or console left."""
    before = consoles()
    start()
    wait_for(main_window, 90, f"{name}: the window")
    wait_for(lambda: health(port), 60, f"{name}: the server answering on {port}")
    time.sleep(6)  # long enough for a second window, or a second round of the launcher
    need(len(main_window()) == 1, f"{name}: {len(main_window())} windows")
    rounds = len(re.findall(r"^--- .* start\.bat", logs_of(data), re.M))
    need(rounds <= 1, f"{name}: start.bat ran {rounds} times for one start")
    left = len(consoles() - before)
    need(left == (1 if console else 0), f"{name}: {left} new console windows, wanted {int(console)}")
    first = main_window()[0]
    start()
    time.sleep(10)
    need([w[1] for w in main_window()] == [first[1]], f"{name}, started twice: windows of {[w[1] for w in main_window()]}, not {first[1]}")
    close_window(first, name)
    wait_for(lambda: not app_pids(), 15, f"{name}: every process of the app and its launcher ending")
    need(not consoles() - before, f"{name}: a console window was left after the close")


def background_then_window(name: str, login, start, data: Path, port: int) -> None:  # noqa: ANN001
    """Started with the computer: serving, no window and no console; then started by hand: one window onto it."""
    before = consoles()
    login()
    wait_for(lambda: health(port), 90, f"{name}: the server answering on {port}")
    time.sleep(6)
    need(not main_window(), f"{name}: a window opened")
    need(not consoles() - before, f"{name}: a console opened")
    serving = app_pids()
    start()
    window = wait_for(main_window, 60, f"{name}: the window, asked for by hand")[0]
    time.sleep(6)
    need(len(main_window()) == 1 and window[1] in serving, f"{name}: {main_window()} is not the one window of {serving}")
    close_window(window, name)
    wait_for(lambda: not app_pids(), 15, f"{name}: every process of the app ending")


def check_packaged_ways() -> str:
    """The installed exe, double-clicked and started with the computer."""
    port = 8776
    env = dict(os.environ, TESSELLATE_PORT=str(port))

    def run(*args: str):  # noqa: ANN202
        return lambda: subprocess.Popen([str(exe()), *args], env=env, cwd=tempfile.gettempdir())

    env["TESSELLATE_DATA_DIR"] = str(data := data_folder(close_to_tray=False))
    one_way("the exe", run("--desktop"), data, port, console=False)
    env["TESSELLATE_DATA_DIR"] = str(data := data_folder(close_to_tray=False))
    background_then_window("start at login", run("--in-background"), run("--desktop"), data, port)
    return "the exe: one window, still one when started again, nothing left after the close; at login: none until asked for, then one"


def check_desktop_ways() -> str:
    """The Desktop shortcut with the console hidden and shown, start-desktop.bat, and the Startup shortcut, opened as Explorer does."""
    port = 8777
    launch([".\\start.bat", "--shortcut"], "ways-shortcut")
    link = desktop_folder() / "Tessellate.lnk"
    python = str(ROOT / ".venv" / "Scripts" / "python.exe")
    turn = "from tessellate.core import start_with as s; print(s.place() if s.set_on({}) else '')"
    kept = {k: os.environ.get(k) for k in ("TESSELLATE_DATA_DIR", "TESSELLATE_PORT")}
    os.environ["TESSELLATE_PORT"] = str(port)

    def use(**prefs: object) -> Path:
        data = data_folder(close_to_tray=False, **prefs)
        os.environ["TESSELLATE_DATA_DIR"] = str(data)
        return data

    try:
        one_way("the shortcut, console hidden", lambda: os.startfile(link), use(show_console_on_startup=False), port, console=False)
        one_way("the shortcut, console shown", lambda: os.startfile(link), use(show_console_on_startup=True), port, console=True)
        bat = ROOT / "start-desktop.bat"
        one_way("start-desktop.bat", lambda: os.startfile(bat), use(show_console_on_startup=False), port, console=False)
        data = use(show_console_on_startup=False)
        said = subprocess.run([python, "-c", turn.format(True)], cwd=ROOT, capture_output=True, text=True)
        need(said.stdout.strip().endswith(".lnk"), f"start with the computer was not turned on: {said.stdout} {said.stderr[-300:]}")
        startup = said.stdout.strip()
        background_then_window("start at login", lambda: os.startfile(startup), lambda: os.startfile(link), data, port)
        subprocess.run([python, "-c", turn.format(False)], cwd=ROOT, check=True, capture_output=True)
        need(not Path(startup).exists(), "turning start with the computer off left its shortcut")
    finally:
        for key, was in kept.items():
            os.environ.pop(key, None) if was is None else os.environ.__setitem__(key, was)
    return "shortcut (console hidden, shown), start-desktop.bat: one window each, one round of start.bat, nothing left after the close; at login none"


def check_packaged_mcp() -> str:
    """`Tessellate.exe --mcp` driven by the MCP Python client over stdio."""
    import asyncio

    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    data = tempfile.mkdtemp()

    env = dict(os.environ, TESSELLATE_DATA_DIR=data)
    printed = subprocess.run([str(exe()), "--mcp", "--print-config"], env=env, capture_output=True, text=True, timeout=120).stdout
    config = json.loads(printed[printed.index("{") :])
    config = next(iter(config.get("mcpServers", {"": config}).values()))

    async def run() -> list[str]:
        params = StdioServerParameters(command=config["command"], args=config["args"], env=dict(os.environ, **config["env"]))
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await asyncio.wait_for(session.initialize(), 90)
                tools = await asyncio.wait_for(session.list_tools(), 60)
                return [t.name for t in tools.tools]

    names = asyncio.run(run())
    (OUT / "mcp-tools.txt").write_text("\n".join(names), encoding="utf-8")
    need(names, "the MCP server listed no tools")
    return f"initialize and tools/list answered; {len(names)} tools"


# ---- Windows, from source ----------------------------------------------------


def splash_process(status: Path, *more: str) -> subprocess.Popen:
    script = str(ROOT / "scripts" / "splash.ps1")
    return subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script, "-StatusFile", str(status), *more])


def taskbar_ids() -> list[str]:
    """Every taskbar button's automation id and name: the id carries the program's own taskbar id."""
    script = (
        # A note's name is in curly quotes, which the console's own code page cannot carry.
        "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes; $a = [System.Windows.Automation.AutomationElement];"
        "$bar = $a::RootElement.FindFirst('Children', (New-Object System.Windows.Automation.PropertyCondition($a::ClassNameProperty, 'Shell_TrayWnd')));"
        "$bar.FindAll('Descendants', [System.Windows.Automation.Condition]::TrueCondition) |"
        " ForEach-Object { $_.Current.AutomationId + ' ' + $_.Current.Name } | Where-Object { $_.Trim() }"
    )
    done = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True, timeout=60)
    return done.stdout.splitlines()


def children(hwnd: int) -> list[tuple[int, str]]:
    """The visible controls inside a window, with what each says."""

    u = user32()
    found: list[tuple[int, str]] = []

    def each(child, _):  # noqa: ANN001
        text = ctypes.create_unicode_buffer(4096)
        u.GetWindowTextW(child, text, 4096)
        if u.IsWindowVisible(child):
            found.append((child, text.value))
        return True

    u.EnumChildWindows(hwnd, ctypes.WINFUNCTYPE(ctypes.wintypes.BOOL, ctypes.wintypes.HWND, ctypes.wintypes.LPARAM)(each), 0)
    return found


def press(hwnd: int, name: str) -> None:
    """The button of this name in the splash, pressed: a real click where it is drawn."""
    u = user32()
    # The buttons are labels, and so is a failed row's mark, which has the Close button's sign: the topmost is the button.
    held = sorted((c for c, says in children(hwnd) if says == name), key=lambda c: rect_of(c)[1])
    need(held, f"nothing in the splash says {name!r}: {[says for _, says in children(hwnd) if says]}")
    left, top, right, bottom = rect_of(held[0])
    u.SetForegroundWindow(hwnd)
    u.SetCursorPos((left + right) // 2, (top + bottom) // 2)
    u.mouse_event(0x0002, 0, 0, 0, 0)
    u.mouse_event(0x0004, 0, 0, 0, 0)


def corners(box: tuple[int, int, int, int]) -> str:
    """Whether the window's four corners show what is behind it, said and not failed: Windows takes the request everywhere,
    and draws every window square, Notepad too, on a machine with no graphics card (these runners, 2026-12-26)."""
    left, top, right, bottom = box
    seen = grab(box).convert("RGB")
    wide, high, far = right - left, bottom - top, round(16 * system_dpi() / 96)
    for x, y, dx, dy in ((0, 0, 1, 1), (wide - 1, 0, -1, 1), (0, high - 1, 1, -1), (wide - 1, high - 1, -1, -1)):
        outside, inside = seen.getpixel((x, y)), seen.getpixel((x + dx * far, y + dy * far))
        if sum(abs(a - b) for a, b in zip(outside, inside, strict=True)) <= 24:
            return f"corner {x}, {y} is square, as every window here is without a graphics card"
    return "corners rounded"


def check_splash() -> str:
    """scripts/splash.ps1: draws at one size, its buttons work, it wears the app's taskbar id, shows a failure, leaves on __done__."""
    status = Path(tempfile.mkdtemp()) / "status.txt"
    status.write_text("1|5|Checking Python|3.13|active\n", encoding="utf-8")
    log = status.with_name("launcher.log")
    log.write_text("the log's own line\n", encoding="utf-8")
    proc = splash_process(status, "-LogPath", str(log))

    def splash():  # noqa: ANN202
        return [w for w in windows_of(pid=proc.pid) if w[3][2] - w[3][0] > 200]

    try:
        first = wait_for(splash, 30, "the splash window")[0]
        time.sleep(2)
        shot(f"splash-working-{system_dpi()}", first[3])
        shape = corners(first[3])
        with status.open("a", encoding="utf-8") as f:
            f.write("1|5|Checking Python|3.13|done\n2|5|Installing|packages|active\n")
        time.sleep(2)
        second = splash()[0]
        press(second[0], "Details")
        time.sleep(1)
        said = [says for _, says in children(second[0])]
        need("Hide details" in said and any("the log's own line" in s for s in said), f"Details did not show the log: {said}")
        shot(f"splash-details-{system_dpi()}", second[3])
        ids = taskbar_ids()
        need(any("memorymap.desktop.app.1" in i for i in ids), f"the splash is not under the app's own taskbar id: {ids}")
        status.write_text("__done__\n", encoding="utf-8")
        wait_for(lambda: proc.poll() is not None, 20, "the splash leaving on __done__")
        status.write_text("2|5|Installing|no network|failed\n", encoding="utf-8")
        proc = splash_process(status)
        wait_for(splash, 30, "the failure card")
        time.sleep(2)
        failed = splash()[0]
        shot(f"splash-failed-{system_dpi()}", failed[3])
        u = user32()
        press(failed[0], "\u2013")
        time.sleep(1)
        need(u.IsIconic(failed[0]), "the splash's Minimise did not minimise it")
        u.ShowWindow(failed[0], 9)
        time.sleep(1)
        press(failed[0], "\u00d7")
        wait_for(lambda: proc.poll() is not None, 20, "the splash leaving on its Close button")
        sizes = {(w[3][2] - w[3][0], w[3][3] - w[3][1]) for w in (first, second, failed)}
        need(len(sizes) == 1, f"the splash changed size: {sizes}")
        wide = round(520 * system_dpi() / 96)
        need(abs(next(iter(sizes))[0] - wide) <= 2, f"at {system_dpi()} dpi the splash is {sizes}, not {wide} wide")
        return f"at {system_dpi()} dpi drew at {sizes.pop()}, one size through a step and a failure; {shape}; Details, Minimise and Close pressed, under the app's taskbar id, left on __done__"
    finally:
        if proc.poll() is None:
            kill_tree(proc)


def check_hotkey() -> str:
    """RegisterHotKey on real Windows: the key fires the action, and a taken combination says so."""
    from tessellate.core import hotkey

    u = user32()
    fired = threading.Event()
    hotkey.start(fired.set)
    combo = "Ctrl+Alt+Shift+J"
    first = hotkey.apply(combo)
    need(first.registered, f"not registered: {first.reason}")
    for vk in (0x11, 0x12, 0x10, 0x4A):
        u.keybd_event(vk, 0, 0, 0)
    for vk in (0x4A, 0x10, 0x12, 0x11):
        u.keybd_event(vk, 0, 2, 0)
    need(fired.wait(5), "the keys were pressed and nothing fired")
    hotkey.apply(combo, enabled=False)
    other = "Ctrl+Alt+Shift+K"
    mods, vk, _ = hotkey.parse(other)
    need(u.RegisterHotKey(None, 1, mods, vk), "the clash could not be set up")
    clash: list = []
    worker = threading.Thread(target=lambda: clash.append(hotkey.apply(other)))
    worker.start()
    worker.join(20)
    u.UnregisterHotKey(None, 1)
    need(clash and not clash[0].registered, "a taken combination was reported as registered")
    hotkey.apply(other, enabled=False)
    return f"registered and fired; a taken key answered: {clash[0].reason}"


def check_parse_memory() -> str:
    """The parse child's job object: an allocation past the cap fails in the child, not the app."""
    from tessellate.core import parse_guard

    parse_guard.MEMORY_BYTES = 512 * 1024**2
    need(parse_guard.enabled(), "the parse child is off")
    try:
        parse_guard.run("check", bytearray, (1536 * 1024**2,), timeout=60)
    except parse_guard.ParseStopped as exc:
        words = str(exc)
    else:
        raise AssertionError("1.5 GB was allocated under a 512 MB cap")
    finally:
        parse_guard.stop_all()
    need(words == parse_guard.TOO_BIG, f"stopped with another sentence: {words}")
    return f"1.5 GB under a 512 MB cap was refused: {words}"


def count_flips(runner, seconds: float, every=None) -> list[float]:  # noqa: ANN001
    """When the overlay's window was hidden or shown, while `every` (if given) runs twice a second."""
    calls: list[float] = []
    host = runner.host
    real = host.hide, host.show
    host.hide = lambda: (calls.append(time.time()), real[0]())
    host.show = lambda: (calls.append(time.time()), real[1]())
    try:
        end = time.time() + seconds
        while time.time() < end:
            if every:
                every()
            time.sleep(0.5)
    finally:
        host.hide, host.show = real
    return calls


def most_in(times: list[float], span: float = 3.0) -> int:
    """The most entries of `times` inside any stretch of `span` seconds."""
    return max((sum(1 for t in times if first <= t < first + span) for first in times), default=0)


def flips_while_switching(runner) -> str:  # noqa: ANN001
    """Open windows and bring one then another to the front, with the hide/show calls counted (L-chat-904)."""
    u = user32()
    control = count_flips(runner, 0.1, lambda: (runner.hide(), runner.show()))
    need(len(control) >= 2, f"the counter did not see a hide and a show that were asked for: {len(control)}")
    opened: list[subprocess.Popen] = []
    switches: list[float] = []

    def switch() -> None:
        if len(opened) < 4:
            opened.append(subprocess.Popen(["notepad.exe"]))
        found = [w[0] for w in windows_of(title="Untitled - Notepad")]
        if len(found) < 2:
            return
        before = u.GetForegroundWindow()
        # A minimise and restore brings a window forward where SetForegroundWindow alone is refused.
        target = next((h for h in found if h != before), found[0])
        u.ShowWindow(target, 6)
        u.ShowWindow(target, 9)
        u.SetForegroundWindow(target)
        time.sleep(0.2)
        if u.GetForegroundWindow() != before:
            switches.append(time.time())

    try:
        flips = count_flips(runner, 15, switch)
    finally:
        for p in opened:
            kill_tree(p)
    need(most_in(switches) >= 3, f"never three window switches inside 3 s: {len(switches)} in 15 s")
    need(most_in(flips) < 4, f"the overlay hid and showed {most_in(flips)} times inside 3 s while windows switched")
    return f"{len(switches)} window switches ({most_in(switches)} inside one 3 s), {len(flips)} hide/show"


def perch_on(runner, mine: int, pad: int) -> None:  # noqa: ANN001
    """"Perch" puts the figure on the real window: its box ends near that window's top edge, inside its width."""
    need(runner.command("perch"), "the perch command was refused")

    def there() -> bool:
        a, b = rect_of(mine), rect_of(pad)
        return abs(a[3] - b[1]) <= 40 and b[0] - 60 <= (a[0] + a[2]) // 2 <= b[2] + 60

    try:
        wait_for(there, 60, "the figure reaching the window's top edge")
    except AssertionError as exc:
        raise AssertionError(f"{exc}; figure {rect_of(mine)}, window {rect_of(pad)}") from None
    say(f"perched: figure {rect_of(mine)} on window {rect_of(pad)}")
    shot("overlay-perched")


def check_overlay_looks() -> str:
    """Both figures open a whole window on the screen, at the smallest, the usual and the largest companion size."""

    from tessellate.core.overlay import host, sizing, sprites, win32
    from tessellate.core.overlay.runner import OverlayRunner

    w = win32.load()
    u = user32()
    u.FindWindowW.restype = ctypes.c_void_p
    screen = (u.GetSystemMetrics(0), u.GetSystemMetrics(1))
    sizes = {}
    for look in sprites.LOOKS:
        for scale in (sizing.MIN_SCALE, sizing.MEDIUM, sizing.MAX_SCALE):
            runner = OverlayRunner(w=w, look=look, scale=scale, on_died=lambda: None)
            try:
                need(runner.start(30), f"{look} {scale}: did not start")
                runner.show()
                time.sleep(3)
                mine = u.FindWindowW(host.CLASS_NAME, None)
                r = rect_of(mine)
                sizes[f"{look} x{scale}"] = (r[2] - r[0], r[3] - r[1])
                need(min(r[2] - r[0], r[3] - r[1]) > 60, f"{look} {scale}: window {r}")
                drawn = drawn_on_screen(mine, runner.hide, runner.show)
                need(drawn[0] > r[0] and drawn[1] > r[1] and drawn[2] < r[2], f"{look} {scale}: drawn {drawn} is cut by its window {r}")
                # The window's empty strip under the feet may pass the screen's edge; the figure may not.
                need(drawn[0] >= 0 and drawn[1] >= 0 and drawn[2] <= screen[0] and drawn[3] < screen[1], f"{look} {scale}: drawn {drawn} leaves the screen")
                shot(f"look-{look}-{scale}-{SCALE_DPI}", r)
            finally:
                runner.stop()
            time.sleep(1)
    for look in sprites.LOOKS:
        small, large = sizes[f"{look} x{sizing.MIN_SCALE}"], sizes[f"{look} x{sizing.MAX_SCALE}"]
        need(large[1] > small[1] * 1.8, f"{look}: the size setting changes nothing, {small} to {large}")
    return f"whole and uncut on a {screen[0]}x{screen[1]} screen at {SCALE_DPI * 100 // 96}%: {sizes}"


SCALE_DPI = 96  # what set_scale last left the virtual display at


def set_scale(percent: int, width: int, height: int) -> str:
    """Change the virtual display's scale live, then ask a new process what it gets."""

    subprocess.run(["powershell", "-NoProfile", "-Command", f"Set-DisplayResolution -Width {width} -Height {height} -Force"], capture_output=True)
    time.sleep(3)
    u = user32()
    paths, modes = (ctypes.c_byte * (72 * 16))(), (ctypes.c_byte * (64 * 32))()
    np, nm = ctypes.c_uint32(16), ctypes.c_uint32(32)
    need(u.QueryDisplayConfig(2, ctypes.byref(np), paths, ctypes.byref(nm), modes, None) == 0, "QueryDisplayConfig failed")
    source = bytes(paths)[:12]  # adapter LUID and source id

    class Info(ctypes.Structure):
        _fields_ = [("type", ctypes.c_int32), ("size", ctypes.c_uint32), ("source", ctypes.c_byte * 12), ("rel", ctypes.c_int32 * 3)]

    info = Info(-3, ctypes.sizeof(Info), (ctypes.c_byte * 12).from_buffer_copy(source))
    got = u.DisplayConfigGetDeviceInfo(ctypes.byref(info))
    need(got == 0, f"the display will not say its scales (error {got})")
    low, now, high = info.rel
    steps = [100, 125, 150, 175, 200]
    want = min(steps.index(percent) + low, high)
    info.type, info.size = -4, 24
    info.rel[0] = want
    got = u.DisplayConfigSetDeviceInfo(ctypes.byref(info))
    need(got == 0, f"setting the scale failed (error {got}); allowed steps {low}..{high}")
    time.sleep(3)
    ask = "import ctypes; u=ctypes.windll.user32; u.SetProcessDPIAware(); print(u.GetDpiForSystem())"
    dpi = int(subprocess.run([sys.executable, "-c", ask], capture_output=True, text=True).stdout.strip())
    global SCALE_DPI
    SCALE_DPI = dpi
    # Without this the harness reads scaled-down rectangles and calls a 150% window 100%.
    u.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
    need(dpi == 96 * percent // 100, f"asked for {percent}%, a new process gets {dpi} dpi (allowed steps {low}..{high})")
    return f"virtual display, not a real screen: a new process gets {dpi} dpi"


def check_scale_150() -> str:
    return set_scale(150, 1920, 1080)


def check_scale_175() -> str:
    return set_scale(175, 2560, 1600)


def system_dpi() -> int:
    return SCALE_DPI


def check_wayland_hotkey() -> str:
    """Under a real Wayland compositor with no X server, the hotkey row says it is not available."""
    from tessellate.core import hotkey

    need(os.environ.get("WAYLAND_DISPLAY") and not os.environ.get("DISPLAY"), "not a Wayland-only session")
    subprocess.run(["weston-info"] if not shutil.which("wayland-info") else ["wayland-info"], check=True, capture_output=True, timeout=30)
    state = hotkey.apply("Ctrl+Alt+Shift+J")
    need(not state.supported and not state.registered and state.reason, f"{state.as_dict()}")
    return f"headless weston (not a real screen): {state.reason}"


def check_wayland_row() -> str:
    """The same session's app: Settings, Keyboard shortcuts, the hotkey row, opened in the page and read."""
    from playwright.sync_api import sync_playwright

    need(os.environ.get("WAYLAND_DISPLAY") and not os.environ.get("DISPLAY"), "not a Wayland-only session")
    env = dict(os.environ, TESSELLATE_DATA_DIR=tempfile.mkdtemp(), PYTHONPATH=str(ROOT / "src"), TESSELLATE_LAUNCHED="1", BROWSER="true")
    cmd = [sys.executable, "-m", "tessellate"]
    with (OUT / "wayland-server.log").open("w") as log:
        proc = subprocess.Popen(cmd, env=dict(env, TESSELLATE_PORT="8776"), cwd=ROOT, stdout=log, stderr=log, stdin=subprocess.DEVNULL)
        try:
            wait_for(lambda: health(8776), 90, "the server answering /health")
            set_password(8776)
            with sync_playwright() as play:
                browser = play.chromium.launch()
                try:
                    page = returning_page(browser)
                    page.goto("http://127.0.0.1:8776", wait_until="domcontentloaded")
                    page.fill("#lock-password", PASSWORD)
                    page.click("#lock-submit")
                    page.wait_for_timeout(3000)
                    open_settings(page, "shortcuts", "Capture from anywhere")
                    line = page.locator("#capture-hotkey-status")
                    wait_for(lambda: line.inner_text().strip(), 30, "the hotkey row's line")
                    line.scroll_into_view_if_needed()
                    said = line.inner_text().strip()
                    off = page.locator("#pref-capture-hotkey").is_disabled() and page.locator("#pref-capture-hotkey-on").is_disabled()
                    status = page.evaluate("apiJson('/hotkey/status')")
                    page.screenshot(path=str(OUT / "wayland-hotkey-row.png"))
                finally:
                    browser.close()
        finally:
            kill_tree(proc)
    need(line and not status["supported"], f"the app says the key is supported: {status}")
    need(said == status["reason"] and off, f"the row reads {said!r} (status says {status['reason']!r}), controls disabled: {off}")
    return f"headless weston: the row reads {said!r}, both controls disabled"


def grab(box: tuple[int, int, int, int]):  # noqa: ANN201
    """The screen inside `box`, layered windows (the companion's) included."""
    from PIL import ImageGrab

    return ImageGrab.grab(bbox=box, include_layered_windows=True, all_screens=True).convert("RGB")


def drawn_box(with_it, without) -> tuple[int, int, int, int] | None:  # noqa: ANN001
    """Where two pictures of the same spot clearly differ: what a window drew there, its soft shadow left out."""
    from PIL import ImageChops

    return ImageChops.difference(with_it, without).convert("L").point(lambda v: 255 if v > 48 else 0).getbbox()


def drawn_on_screen(hwnd: int, hide, show) -> tuple[int, int, int, int]:  # noqa: ANN001
    """The screen rectangle a see-through window's own pixels cover, read with it up and with it hidden."""
    box = rect_of(hwnd)
    up = grab(box)
    hide()
    time.sleep(0.4)
    bare = grab(box)
    show()
    time.sleep(0.4)
    drawn = drawn_box(up, bare)
    need(drawn, f"nothing is drawn in {box}")
    return box[0] + drawn[0], box[1] + drawn[1], box[0] + drawn[2], box[1] + drawn[3]


def overlay_hwnd() -> int:
    from tessellate.core.overlay import host

    u = user32()
    u.FindWindowW.restype = ctypes.c_void_p
    return u.FindWindowW(host.CLASS_NAME, None)


def check_overlay_repaint() -> str:
    """A new look chosen from the companion's own menu is on the screen within a second, where it stood (L-chat-899)."""
    from types import SimpleNamespace

    os.environ["TESSELLATE_DATA_DIR"] = str(data_folder(desktop_companion=True))
    from tessellate.core import desk_companion as dc

    chosen = {"look": "masculine"}

    def app_window_says(script: str) -> str:
        """The app window's half: it takes the choice and answers with the look it now draws."""
        if script != dc.LOOK_SCRIPT:
            chosen["look"] = "feminine"
            return "ok"
        return json.dumps({"locked": False, "look": chosen["look"], "who": "atlas", "size": 1, "motion": None})

    main_page = SimpleNamespace(evaluate_js=app_window_says, show=lambda: None, hide=lambda: None)
    companion = dc.attach(SimpleNamespace(create_window=lambda *_a, **_k: None, screens=[]), main_page, lambda _s: None, lambda: "http://127.0.0.1/")
    try:
        companion.main_hidden = True
        companion.sync()
        need(companion.runner is not None and companion.shown, f"the figure is not up: {companion.overlay_why}")
        time.sleep(5)
        old = overlay_hwnd()
        box = rect_of(old)
        was = drawn_on_screen(old, companion.runner.hide, companion.runner.show)
        before = grab(box)
        started = time.time()
        said = companion.choose_companion("atlas:feminine")
        need(said == "ok" and companion.look == "feminine", f"the choice was answered {said!r}, look {companion.look}")

        def new_look_is_up() -> bool:
            now = overlay_hwnd()
            return bool(now) and rect_of(now)[3] - rect_of(now)[1] != box[3] - box[1] and drawn_box(grab(box), before) is not None

        while not new_look_is_up():
            need(time.time() - started < 10, "the new look never reached the screen")
        took = time.time() - started
        new = overlay_hwnd()
        shot("overlay-new-look", rect_of(new))
        now_at = drawn_on_screen(new, companion.runner.hide, companion.runner.show)
        moved = abs((now_at[0] + now_at[2]) - (was[0] + was[2])) // 2
        need(took <= 1.0, f"the new look took {took:.2f} s to reach the screen")
        need(moved <= 12, f"the figure moved {moved} px sideways when its look changed: {was} to {now_at}")
        return f"the new look was on the screen {took:.2f} s after the choice, {moved} px from where it stood"
    finally:
        companion.close()


class _Midway(random.Random):
    """The engine's dice for one request: the first title bar in reach, taken by its middle."""

    def random(self) -> float:
        return 0.0

    def uniform(self, a: float, b: float) -> float:
        return (a + b) / 2

    def randrange(self, *_a, **_k) -> int:  # noqa: ANN002, ANN003
        return 0


def ask_to_hang(runner) -> None:  # noqa: ANN001
    """One request, on the engine's own thread, for the trip it otherwise takes by chance: hang from a window's title bar."""
    engine = runner.engine
    menu = engine._command

    def hang(name: str, now: float) -> bool:
        engine._command = menu
        runner._scan(now, force=True)
        engine._free_for_command(now)
        dice, engine.rng = engine.rng, _Midway()
        try:
            engine._hang(now)
        finally:
            engine.rng = dice
        return engine.hang_on is not None

    engine._command = hang
    need(runner.command("wave"), "the request was refused")


def trips(runner, seconds: float) -> dict[str, int]:  # noqa: ANN001
    """How often the figure began each kind of move while watched."""
    seen: dict[str, int] = {}
    last = runner.engine.state
    end = time.time() + seconds
    while time.time() < end:
        now = runner.engine.state
        if now != last:
            seen[now] = seen.get(now, 0) + 1
        last = now
        time.sleep(0.03)
    return seen


def check_overlay_feet_hang() -> str:
    """Its feet on a window's edge, a hang from a title bar that moves, and a caret beside it in the corner: no loop (906, 774)."""
    from tessellate.core.overlay import win32
    from tessellate.core.overlay.runner import OverlayRunner

    u = user32()
    pad_proc = subprocess.Popen(["notepad.exe"])
    runner = None
    try:
        pad = wait_for(lambda: windows_of(title="Untitled - Notepad"), 30, "a real window to stand on")[0][0]
        u.ShowWindow(pad, 1)
        u.MoveWindow(pad, 200, 330, 600, 300, True)
        runner = OverlayRunner(w=win32.load(), on_died=lambda: None, reduced=False, roam_windows=True)
        need(runner.start(30), "the overlay did not start")
        runner.show()
        time.sleep(4)
        mine = overlay_hwnd()
        engine = runner.engine
        perch_on(runner, mine, pad)
        wait_for(lambda: engine.perch is not None and engine.state in ("stand", "sit"), 30, "the figure standing on the window")
        time.sleep(1.5)
        drawn = drawn_on_screen(mine, runner.hide, runner.show)
        gap = rect_of(pad)[1] - drawn[3]
        say(f"standing ({engine.state}): drawn {drawn}, the window's top edge {rect_of(pad)[1]}")
        shot("overlay-feet", (drawn[0] - 40, drawn[1] - 40, drawn[2] + 40, drawn[3] + 40))
        need(abs(gap) <= 4, f"its feet are {gap} px above the window's edge (minus: sunk into it)")

        ask_to_hang(runner)
        wait_for(lambda: engine.state == "hang", 60, "the figure hanging")
        need(engine.hang_on is not None, "it hangs from the screen's top, not the title bar")
        need(rect_of(pad)[0] <= (rect_of(mine)[0] + rect_of(mine)[2]) // 2 <= rect_of(pad)[2], f"it hangs at {rect_of(mine)}, beside {rect_of(pad)}")
        shot("overlay-hang")
        u.MoveWindow(pad, 330, 300, 600, 300, True)  # the title bar is somewhere new
        moved = trips(runner, 40)
        need(moved.get("hang", 0) <= 2 and moved.get("warp", 0) <= 4, f"it looped after the title bar moved: {moved} in 40 s")

        # The corner loop: a caret beside the figure on the taskbar's line made it step aside once a second.
        floor = engine.current_monitor().area[3]
        right = engine.current_monitor().area[2]
        u.MoveWindow(pad, right - 420, floor - 150, 420, 150, True)
        u.ShowWindow(pad, 6)
        u.ShowWindow(pad, 9)
        u.SetForegroundWindow(pad)
        wait_for(lambda: engine.caret is not None, 20, "the engine reading Notepad's caret")
        corner = trips(runner, 30)
        need(corner.get("warp", 0) <= 4, f"it kept stepping aside from the caret in the corner: {corner} in 30 s")
        return f"feet {gap} px from the window's edge; hung from its title bar, then {moved} in 40 s after it moved; {corner} in 30 s with a caret in the corner"
    finally:
        if runner is not None:
            runner.stop()
        kill_tree(pad_proc)


#: The app itself, with the see-through figure refused as it is where layered windows fail.
CARD_APP = """import sys
from tessellate.core.overlay import runner
runner.OverlayRunner.start = lambda self, timeout=10.0: False
sys.argv = ["tessellate", "--desktop", "--hidden-relaunch"]
from tessellate.__main__ import main
main()
"""


def blank_card(hwnd: int, port: int) -> str:
    """Why the card may show nothing: drawn late or never, under another window or not, and what the app said of it."""
    u = user32()
    began, late = time.monotonic(), None
    while late is None and time.monotonic() - began < 30:
        up = grab(rect_of(hwnd))
        u.ShowWindow(hwnd, 0)
        time.sleep(0.5)
        bare = grab(rect_of(hwnd))
        u.ShowWindow(hwnd, 8)
        time.sleep(2)
        if drawn_box(up, bare):
            late = f"drawn {time.monotonic() - began:.0f} s later"
    ex, middle = u.GetWindowLongW(hwnd, -20) & 0xFFFFFFFF, rect_of(hwnd)
    point = ctypes.wintypes.POINT((middle[0] + middle[2]) // 2, (middle[1] + middle[3]) // 2)
    over = ctypes.create_unicode_buffer(80)
    u.GetWindowTextW(u.GetAncestor(u.WindowFromPoint(point), 2), over, 80)
    logged = [line for line in json.dumps(signed_in(port)("/logs?limit=500")).split("}, {") if "desk companion" in line]
    return (
        f"the card draws nothing ({late or 'nor in the next 30 s'}; topmost {bool(ex & 8)}; "
        f"window over its middle {over.value!r}; {logged[-3:]})"
    )


def check_companion_card() -> str:
    """The fallback card in the real app: see-through, no taskbar button, and the log says why it is used (L-general-2760)."""
    port = 8778
    data = data_folder(desktop_companion=True, close_to_tray=False)
    env = dict(os.environ, TESSELLATE_DATA_DIR=str(data), TESSELLATE_PORT=str(port), PYTHONPATH=str(ROOT / "src"))
    u = user32()
    venv = ROOT / ".venv" / "Scripts" / "python.exe"  # made by the launcher checks, which a picked run may not hold
    python = str(venv if venv.exists() else sys.executable)
    with (OUT / "companion-card.log").open("w") as log:
        subprocess.Popen([python, "-c", CARD_APP], cwd=ROOT, env=env, stdout=log, stderr=log)
        window = wait_for(main_window, 120, "a main window titled Tessellate")[0]
        wait_for(lambda: health(port), 60, "the server answering /health")
        time.sleep(8)
        u.ShowWindow(window[0], 6)  # minimised: the companion is due
        card = wait_for(lambda: windows_of(title="Tessellate companion"), 60, "the companion's card")[0]
        time.sleep(8)  # its page draws
        ex = u.GetWindowLongW(card[0], -20) & 0xFFFFFFFF
        need(ex & 0x80 and not ex & 0x40000, f"the card has a taskbar button: extended style {ex:#x}")
        box = rect_of(card[0])
        shot("companion-card", (box[0] - 40, box[1] - 40, box[2] + 40, box[3] + 40))
        up = grab(box)
        u.ShowWindow(card[0], 0)
        time.sleep(0.5)
        bare = grab(box)
        u.ShowWindow(card[0], 8)  # shown again, without the focus
        if not drawn_box(up, bare):
            need(False, blank_card(card[0], port))
        w, h = up.size
        spots = [(2, 2), (w - 3, 2), (2, h - 3), (w - 3, h - 3)]
        solid = [p for p in spots if max(abs(a - b) for a, b in zip(up.getpixel(p), bare.getpixel(p), strict=True)) > 12]
        need(not solid, f"the card is not see-through at {solid} of {w}x{h}: {[up.getpixel(p) for p in solid]}")
        said = re.search(r"the overlay could not start \((.+?)\), using the card window instead", json.dumps(signed_in(port)("/logs?limit=500")))
        need(said, "the Logs screen does not say why the card is used")
        drew = re.search(r"the card drew [\d.]+ s after its window was made \([\d.]+ s of page\)", json.dumps(signed_in(port)("/logs?limit=500")))
        say(drew[0] if drew else "the card's page never reported a first frame")
    end_app(port)
    return f"the real app's card {w}x{h}: its four corners show the desktop, tool window without a taskbar button; this check forces the card, so the log says {said[1]!r}"


def signed_in(port: int):  # noqa: ANN201
    """A caller for the app on `port`, signed in with the checks' password: path in, JSON out."""
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    base = f"http://127.0.0.1:{port}"

    def ask(path: str, body: dict | bytes | None = None, method: str | None = None, seconds: int = 60):  # noqa: ANN202
        data = body if body is None or isinstance(body, bytes) else json.dumps(body).encode()
        kind = "application/octet-stream" if isinstance(body, bytes) else "application/json"
        asked = urllib.request.Request(base + path, data=data, method=method, headers={"Content-Type": kind})
        try:
            with opener.open(asked, timeout=seconds) as r:
                return json.load(r)
        except urllib.error.HTTPError as error:
            raise AssertionError(f"{path} answered {error.code}: {error.read(600).decode(errors='replace')}") from None

    first = bool(ask("/auth/status").get("setup_required"))
    token = ask("/auth/setup" if first else "/auth/unlock", {"password": PASSWORD}).get("token")
    if token:
        opener.addheaders = [("X-Auth-Token", token)]
    return ask


#: The app in its own window, whose page a check can drive: the web view answers on a debugging port, as pywebview offers.
DRIVEN_APP = """import sys, time, webview
webview.settings["REMOTE_DEBUGGING_PORT"] = int(sys.argv[1])
if sys.argv[2] == "late":
    from tessellate.core.overlay import host
    setup = host.OverlayHost._setup
    host.OverlayHost._setup = lambda self: (time.sleep(12), setup(self))[1]
sys.argv = ["tessellate", "--desktop", "--hidden-relaunch"]
from tessellate.__main__ import main
main()
"""


@contextlib.contextmanager
def driven(data: Path | None, port: int, how: str = "plain", app: Path | None = None, secret: str = PASSWORD):  # noqa: ANN201
    """The desktop app, signed in: (its window, its page in the real web view, a caller for its server).

    From source, or `app`, an installed Tessellate.exe started as its Start menu shortcut does. `data` None is its own folder.
    """
    from playwright.sync_api import sync_playwright

    venv = ROOT / ".venv" / "Scripts" / "python.exe"
    env = {k: v for k, v in os.environ.items() if k != "TESSELLATE_DATA_DIR"} | {"TESSELLATE_PORT": str(port)}
    env |= {"TESSELLATE_DATA_DIR": str(data)} if data else {}
    cdp = port + 500
    argv, cwd = [str(venv if venv.exists() else sys.executable), "-c", DRIVEN_APP, str(cdp), how], str(ROOT)
    if app:
        argv, cwd = [str(app), "--desktop"], tempfile.gettempdir()
    else:
        env["PYTHONPATH"] = str(ROOT / "src")
    with (OUT / f"driven-{port}-{how}.log").open("a") as log, web_view_port(cdp if app else 0):
        subprocess.Popen(argv, cwd=cwd, env=env, stdout=log, stderr=log)
        try:
            window = wait_for(main_window, 120, "a main window titled Tessellate")[0]
            wait_for(lambda: health(port), 60, "the server answering /health")
            ask = signed_in(port)
            with sync_playwright() as play:
                page = web_page(play, cdp, port)
                sign_in(page, secret)
                try:
                    yield window, page, ask
                finally:  # before the app is ended: what it said, and the screen as it was
                    with contextlib.suppress(OSError):  # a check may have closed the app itself
                        (OUT / f"app-log-{port}.json").write_text(json.dumps(ask("/logs?limit=500"), indent=0), encoding="utf-8")
                    shot(f"driven-{port}-last")
        finally:
            end_app(port)


@contextlib.contextmanager
def web_view_port(cdp: int):  # noqa: ANN201
    """The installed app's web view answers on `cdp` while this holds; 0 changes nothing. Its administrator's policy is
    the one way in: an app this elevated passes over the environment's own arguments."""
    if not cdp:
        yield
        return
    import winreg

    where = r"Software\Policies\Microsoft\Edge\WebView2\AdditionalBrowserArguments"
    with winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, where) as key:
        winreg.SetValueEx(key, "Tessellate.exe", 0, winreg.REG_SZ, f"--remote-debugging-port={cdp}")
    try:
        yield
    finally:
        winreg.DeleteKey(winreg.HKEY_LOCAL_MACHINE, where)


def sign_in(page, secret: str = PASSWORD) -> None:  # noqa: ANN001
    try:
        page.wait_for_selector("#lock-password", state="visible", timeout=60_000)
    except Exception as error:  # what the page was showing instead, or the run says only that 60 s passed
        lock = "[...document.querySelectorAll('#lock-overlay, #lock-password')].map((e) => [e.id, e.className, e.dataset.mode, e.getClientRects().length])"
        raise AssertionError(f"no lock screen: {page.url[:80]}; {page.evaluate(f'[document.readyState, document.visibilityState, {lock}]')}") from error
    page.evaluate("() => { for (const key of ['onboardingDone', 'tourDone']) localStorage.setItem(key, '1'); localStorage.setItem('nm-buddy-hint', 'done'); }")
    # The page can have asked before `signed_in` set the password, and then still says "choose one": asked again.
    if page.get_attribute("#lock-overlay", "data-mode") != "unlock":
        page.reload(wait_until="domcontentloaded")
        page.wait_for_selector("#lock-overlay[data-mode=unlock] #lock-password", state="visible", timeout=60_000)
    page.fill("#lock-password", secret)
    page.click("#lock-submit")
    page.wait_for_selector("#tab-btn-notes", state="visible", timeout=60_000)
    # The tabs are drawn under the lock too: only the lock gone says the page is signed in.
    page.wait_for_selector("#lock-overlay", state="hidden", timeout=60_000)
    time.sleep(4)


def is_app_page(url: str, port: int) -> bool:
    """The main window's address: quick capture and the companion are pages of the same server, and may be up first."""
    at = urllib.parse.urlsplit(url)
    return at.netloc.endswith(f":{port}") and at.path in ("", "/", "/index.html")


def web_page(play, cdp: int, port: int):  # noqa: ANN001, ANN201
    """The window's page once it has left the loading page. Attached afresh each try: a page that moved to another
    process while attached is not told to the old connection. A failure says what each try saw."""
    seen: dict[str, None] = {}

    def found():  # noqa: ANN202
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{cdp}/json", timeout=3) as r:
                listed = [(row.get("type"), row.get("url", "")[:80]) for row in json.load(r)]
            seen[f"lists {listed}"] = None
            if not any(kind == "page" and is_app_page(url, port) for kind, url in listed):
                return None
            browser = play.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp}", timeout=15_000)
        except Exception as error:  # noqa: BLE001 - not listening yet
            seen[f"attach: {str(error)[:200]}"] = None
            return None
        pages = [p for c in browser.contexts for p in c.pages]
        seen[f"attached: {[p.url[:80] for p in pages]}"] = None
        page = next((p for p in pages if is_app_page(p.url, port)), None)
        if page is None:
            browser.close()
        return page

    try:
        return wait_for(found, 90, "the app's page")
    except AssertionError as error:
        raise AssertionError(f"{error}; {' | '.join(seen)}") from None


def open_card(page) -> None:  # noqa: ANN001
    device_day.open_card(page)
    page.wait_for_selector("[data-cc=file]", state="attached", timeout=20_000)


def check_webview_paste() -> str:
    """Text, a picture and a file from the Windows clipboard into a note, in the app's own window; then a kill during a save (L-world-class-960)."""
    data, port = data_folder(console_view_intro_seen=True, update_choice_made=True), 8781
    pasted, late = "pasted from Windows", "typed just before the power went"
    folder = Path(tempfile.mkdtemp())
    (folder / "minutes.txt").write_text("the attached file's words", encoding="utf-8")
    clip = "Add-Type -AssemblyName System.Windows.Forms, System.Drawing; "
    with driven(data, port) as (_, page, ask):
        open_card(page)
        for put, seen in (
            (f"Set-Clipboard -Value '{pasted}'", f"() => document.querySelector('[data-cc=body]').value.includes('{pasted}')"),
            (clip + "[System.Windows.Forms.Clipboard]::SetImage((New-Object System.Drawing.Bitmap 40, 30))", "() => document.querySelector('[data-cc=thumbs] img')"),
            (f"Set-Clipboard -Path '{folder / 'minutes.txt'}'", "() => document.querySelector('[data-cc=chips]').textContent.includes('minutes')"),
        ):
            subprocess.run(["powershell", "-NoProfile", "-STA", "-Command", put], check=True, timeout=60)
            page.focus("[data-cc=body]")
            page.keyboard.press("Control+V")
            page.wait_for_function(seen, timeout=15_000)
        shot("webview-paste")
        page.click("[data-cc=save]")
        note = wait_for(lambda: next((e for e in ask("/entries") if pasted in e["content"]), None), 30, "the pasted note")
        need("/media/" in note["content"], f"the picture is not in the note: {note['content'][:200]}")
        wait_for(lambda: "minutes" in json.dumps(ask(f"/entries/{note['id']}")), 30, "the file on the note")
        open_card(page)
        page.fill("[data-cc=body]", late)
        time.sleep(1.5)
        page.evaluate("() => { document.querySelector('[data-cc=save]').click(); }")
        for pid in app_pids():
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True)
    with driven(data, port) as (_, page, ask):
        kept = [e["content"] for e in ask("/entries")]
        need(any(pasted in words for words in kept), f"the first note is gone after the kill: {kept}")
        saved = sum(late in words for words in kept)
        open_card(page)
        draft = page.input_value("[data-cc=body]")
        need(saved == 1 or late in draft, f"the words of the killed save are lost: {saved} notes, the card holds {draft!r}")
        need(saved < 2, "the killed save was made twice")
    return f"text, picture and file pasted and saved; after a kill during the next save: {'in the note' if saved else 'back in the card'}"


def finger(moves: list[list[tuple[int, int]]], pause: float = 0.02) -> None:
    """Real touch, injected as a digitizer sends it: each list is one finger's path, all of one length, then every finger lifts."""

    class PointerInfo(ctypes.Structure):
        _fields_ = [
            ("type", ctypes.c_uint32), ("id", ctypes.c_uint32), ("frame", ctypes.c_uint32), ("flags", ctypes.c_uint32), ("device", ctypes.wintypes.HANDLE),
            ("target", ctypes.wintypes.HWND), ("at", ctypes.wintypes.POINT), ("himetric", ctypes.wintypes.POINT), ("raw", ctypes.wintypes.POINT), ("raw_himetric", ctypes.wintypes.POINT),
            ("time", ctypes.wintypes.DWORD), ("history", ctypes.c_uint32), ("input", ctypes.c_int32), ("keys", ctypes.wintypes.DWORD), ("counter", ctypes.c_uint64),
            ("button", ctypes.c_uint32),
        ]  # fmt: skip

    class Touch(ctypes.Structure):
        _fields_ = [
            ("pointer", PointerInfo), ("flags", ctypes.c_uint32), ("mask", ctypes.c_uint32), ("contact", ctypes.wintypes.RECT), ("contact_raw", ctypes.wintypes.RECT),
            ("orientation", ctypes.c_uint32), ("pressure", ctypes.c_uint32),
        ]  # fmt: skip

    u = user32()
    if not getattr(finger, "ready", False):
        need(u.InitializeTouchInjection(10, 3), f"no touch injection here (error {ctypes.get_last_error()})")
        finger.ready = True  # type: ignore[attr-defined]
    down, update, up = 0x10002 | 0x4, 0x20002 | 0x4, 0x40000
    steps = len(moves[0])
    for i in range(steps + 1):
        batch = (Touch * len(moves))()
        for n, path in enumerate(moves):
            x, y = path[min(i, steps - 1)]
            one = batch[n]
            one.pointer.type, one.pointer.id, one.pointer.at = 2, n, ctypes.wintypes.POINT(x, y)
            one.pointer.flags = down if i == 0 else up if i == steps else update
            one.flags, one.mask, one.pressure = 0, 0x5, 512
            one.contact = ctypes.wintypes.RECT(x - 4, y - 4, x + 4, y + 4)
        need(u.InjectTouchInput(len(moves), batch), f"touch step {i} refused (error {ctypes.get_last_error()})")
        time.sleep(pause)


def check_webview_touch() -> str:
    """A finger in the app's own window: a tap opens a tab, a swipe scrolls, two fingers zoom the graph (L-world-class-1018)."""

    data, port = data_folder(console_view_intro_seen=True, update_choice_made=True), 8782
    with driven(data, port) as (window, page, ask):
        for i in range(40):
            ask("/entries", {"content": f"note {i} about gardens and bridges\n\n" + "a line of it\n" * 4})
        user32().SetWindowPos(ctypes.wintypes.HWND(window[0]), ctypes.wintypes.HWND(-1), 0, 0, 0, 0, 0x0003)
        page.reload()
        page.wait_for_selector("#tab-btn-notes", state="visible", timeout=60_000)
        time.sleep(5)
        page.evaluate("() => { window.touches = 0; addEventListener('pointerdown', (e) => { if (e.pointerType === 'touch') window.touches += 1; }, true); }")
        # Where the page's (0, 0) is on the screen, from a real press the page reports.
        corner = page.evaluate("() => [screenX + (outerWidth - innerWidth) / 2, screenY + outerHeight - innerHeight, devicePixelRatio]")

        def at(x: float, y: float) -> tuple[int, int]:
            return round((corner[0] + x) * corner[2]), round((corner[1] + y) * corner[2])

        def middle(selector: str) -> tuple[int, int]:
            box = page.locator(selector).bounding_box()
            need(box, f"{selector} is not drawn")
            return at(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)

        finger([[middle("#tab-btn-library")] * 3])
        page.wait_for_function("() => !document.getElementById('tab-library').classList.contains('hidden')", timeout=10_000)
        need(page.evaluate("() => window.touches") == 1, "the page did not see a finger")
        finger([[middle("#tab-btn-notes")] * 3])
        page.wait_for_function("() => !document.getElementById('tab-notes').classList.contains('hidden')", timeout=10_000)
        time.sleep(2)
        size = page.evaluate("() => [innerWidth, innerHeight]")
        scrolled = "() => Math.max(scrollY, ...[...document.querySelectorAll('main, main *')].map((e) => e.scrollTop))"
        before = page.evaluate(scrolled)
        # In the middle of the widest thing on show that scrolls: the list stands at the side in the new design.
        across = page.evaluate("""() => {
            const long = [...document.querySelectorAll('main *')].filter((e) => e.scrollHeight > e.clientHeight + 400
                && /auto|scroll/.test(getComputedStyle(e).overflowY) && e.checkVisibility()).sort((a, b) => b.clientWidth - a.clientWidth)[0];
            const box = long?.getBoundingClientRect();
            return box ? box.x + box.width / 2 : innerWidth * 0.55;
        }""")
        finger([[at(across, size[1] * 0.8 - 12 * i) for i in range(30)]])
        time.sleep(1.5)
        after = page.evaluate(scrolled)
        shot("webview-touch-scroll")
        need(after > before + 150, f"a swipe of 350 px scrolled {after - before} px")
        page.evaluate("() => switchTab('graph')")
        page.wait_for_function("() => typeof graphSvg !== 'undefined' && graphSvg && graphSvg.node()", timeout=30_000)
        time.sleep(6)
        # The new design's map keeps a zoom of its own beside the old one's: the one on show.
        zoom = "() => d3.zoomTransform([...document.querySelectorAll('#tab-graph svg')].filter((e) => e.checkVisibility()).sort((a, b) => b.clientWidth * b.clientHeight - a.clientWidth * a.clientHeight)[0]).k"
        seen = "() => `touch points ${navigator.maxTouchPoints}, ontouchstart ${'ontouchstart' in window}, fingers ${window.touches}`"
        near = page.evaluate(zoom)
        x, y = at(size[0] * 0.5, size[1] * 0.55)
        finger([[(x - 40 - 6 * i, y) for i in range(20)], [(x + 40 + 6 * i, y) for i in range(20)]])
        time.sleep(1)
        far = page.evaluate(zoom)
        shot("webview-touch-pinch")
        need(far > near * 1.3, f"two fingers apart left the graph's zoom at {near:.2f} to {far:.2f}; {page.evaluate(seen)}")
    return f"a tap opened Library, a 350 px swipe scrolled {after - before:.0f} px, two fingers took the graph from {near:.2f} to {far:.2f}"


def check_second_device() -> str:
    """Another client at the network address: the certificate checks, the password is asked for, the same notes (L-world-class-1016)."""
    import ssl

    data, port = data_folder(console_view_intro_seen=True, update_choice_made=True), 8783
    with driven(data, port) as (_, page, ask):
        ask("/entries", {"content": "a note the other device reads"})
        state = ask("/auth/lan-access", {"enabled": True, "current_password": PASSWORD})
        need(state["allow_lan"], f"the switch did not take: {json.dumps(state)[:600]}")
    with driven(data, port) as (_, page, ask):
        state = ask("/auth/lan-access")
        if ask("/auth/lan-watch?since=-1").get("held"):
            state = ask("/auth/lan-networks/allow", {"current_password": PASSWORD})
        (OUT / "second-device.json").write_text(json.dumps(state, indent=2), encoding="utf-8")
        url = next((u for u in state["addresses"] if u.startswith("https://") and "[" not in u), "")
        need(url, f"no network address to give another device: {json.dumps(state)[:600]}")
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/auth/lan-certificate.pem", timeout=30) as r:
            trusted = ssl.create_default_context(cadata=r.read().decode())
        base = url.rstrip("/")
        # A client of its own, with its own cookies: the app knows a device by the one it hands out.
        client = urllib.request.build_opener(urllib.request.HTTPSHandler(context=trusted), urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

        def other(path: str, body: dict | None = None, token: str = "") -> tuple[int, dict]:
            head = {"Content-Type": "application/json", **({"X-Auth-Token": token} if token else {})}
            asked = urllib.request.Request(base + path, data=json.dumps(body).encode() if body is not None else None, headers=head)
            try:
                with client.open(asked, timeout=90) as r:
                    return r.status, json.load(r)
            except urllib.error.HTTPError as exc:
                return exc.code, {"detail": exc.read().decode(errors="replace")[:300]}

        shut, _ = other("/entries")
        need(shut in (401, 403, 423), f"the notes are open to another device without a password: {shut}")
        wrong, _ = other("/auth/unlock", {"password": "not the password"})
        need(wrong == 401, f"a wrong password answered {wrong}")
        code, got = other("/auth/unlock", {"password": PASSWORD})
        asked_here = ask("/auth/lan-access")["pending"]
        if not got.get("token"):
            need(asked_here, f"refused with {code} {got}, and nobody here is asked")
            ask(f"/auth/lan-devices/{asked_here[0]['id']}/allow", {})
            code, got = other("/auth/unlock", {"password": PASSWORD})
        need(got.get("token"), f"the right password answered {code}: {got}")
        code, notes = other("/entries", token=got["token"])
        need("a note the other device reads" in json.dumps(notes), f"the other device sees {code}: {json.dumps(notes)[:300]}")
    how = "after this computer allowed it" if asked_here else "at once"
    return f"{base.split('//')[1].split(':')[0]}: certificate checked, {shut} without a password, {wrong} with a wrong one, the same notes {how}"


def check_first_draws() -> str:
    """What the page's own thread is held for in the real web view: the graph's first draw, a mood change (L-chat-912, 913)."""
    data, port = data_folder(console_view_intro_seen=True, update_choice_made=True), 8784
    with driven(data, port) as (_, page, ask):
        for i in range(60):
            ask("/entries", {"content": f"note {i}: gardens, bridges and #tag{i % 7}"})
        page.reload()
        page.wait_for_selector("#tab-btn-notes", state="visible", timeout=60_000)
        time.sleep(6)
        page.evaluate(
            "() => { window.held = []; new PerformanceObserver((l) => { for (const e of l.getEntries()) window.held.push(Math.round(e.duration)); })"
            ".observe({ type: 'longtask' }); }"
        )
        spans = {}
        for name, act in (
            ("graph", "() => switchTab('graph')"),
            ("graph at rest", "() => {}"),
            ("dashboard", "() => switchTab('dashboard')"),
            ("mood", "() => { if (typeof setAtlasMood === 'function') setAtlasMood('happy', 0, { quiet: true }); }"),
        ):
            page.evaluate("() => { window.held.length = 0; }")
            page.evaluate(act)
            time.sleep(6)
            spans[name] = page.evaluate("() => window.held")
            shot(f"first-{name.replace(' ', '-')}")
        need(sum(spans["graph at rest"]) == 0, f"the graph at rest still holds the page: {spans}")
        need(max(spans["graph"], default=0) <= 400, f"the graph's first draw holds the page: {spans}")
        need(max(spans["mood"], default=0) <= 280, f"a mood change holds the page: {spans}")
    return f"long tasks in ms: {spans}"


def figure_up() -> bool:
    mine = overlay_hwnd()
    return bool(mine and user32().IsWindowVisible(mine))


def cards() -> list:
    """The companion's windows on show but the figure's own, which has the same title."""
    figure = overlay_hwnd()
    return [w for w in windows_of(title="Tessellate companion") if w[0] != figure]


def card_away() -> None:
    """No window of the companion's but the figure: the quick panel is made hidden, and may be seen for a moment as it is."""

    def gone() -> bool:
        return not cards()

    try:
        wait_for(gone, 15, "the card or panel hidden")
    except AssertionError as error:
        shot("companion-card-left")
        raise AssertionError(f"{error}; {cards()}") from None


def check_companion_one() -> str:
    """Your own companion on the desk: its frames are drawn once, quickly, and it is one figure, never the card as well (900, 775)."""
    port = 8785
    data = data_folder(console_view_intro_seen=True, update_choice_made=True, desktop_companion=True, close_to_tray=False)
    u = user32()
    with driven(data, port) as (window, page, ask):
        page.evaluate("() => openSettingsModal()")
        page.wait_for_selector("#avatar-buddy", state="attached", timeout=20_000)
        page.evaluate("() => ensureModule('settingsControls')")
        page.evaluate("() => { const b = document.getElementById('avatar-buddy'); b.value = 'custom'; b.dispatchEvent(new Event('change', { bubbles: true })); }")
        page.keyboard.press("Escape")
        time.sleep(3)
        u.ShowWindow(window[0], 6)  # the companion is due, and with it its frames
        drew = wait_for(
            lambda: re.search(r"drew (\d+) frames for \S+ in ([\d.]+) s", json.dumps(ask("/logs?limit=500"))), 150, "the log saying the frames were drawn"
        )
        wait_for(figure_up, 60, "the figure on the desk")
        card_away()
        for _ in range(6):
            time.sleep(2)
            need(figure_up(), "the figure went away")
            need(not cards(), "the card is up beside the figure")
        box = rect_of(overlay_hwnd())
        shot("companion-one", (box[0] - 60, box[1] - 60, box[2] + 60, box[3] + 60))
        need(float(drew[2]) <= 15, f"the frames took {drew[2]} s")
    OWN_LOOK.append(data)
    return f"{drew[1]} frames of your own look drawn in {drew[2]} s; one figure for 12 s, no card"


#: The data folder in which `check_companion_one` drew a companion of your own.
OWN_LOOK: list[Path] = []


def check_companion_late() -> str:
    """A start slower than the 10 s wait: the figure is taken when it comes, in your own look, and no card is left behind (L-general-778)."""
    port = 8786
    need(OWN_LOOK, "run companion-one first: this starts from the look it drew")
    data = OWN_LOOK[-1]
    with driven(data, port, "late") as (window, _, ask):
        user32().ShowWindow(window[0], 6)
        wait_for(figure_up, 90, "the late figure")

        def ready() -> list:
            """The "overlay: ready" lines so far, each with the look it drew."""
            return re.findall(r"overlay: ready, look=[^,\"]*", json.dumps(ask("/logs?limit=500")))

        # Frames drawn during the late start restart the figure, and that start is late too: waited for, not read at once.
        try:
            wait_for(lambda: any("look=c-" in line for line in ready()), 60, "the late figure in your own companion's look")
        except AssertionError as error:
            raise AssertionError(f"{error}; ready lines: {ready()}") from None
        time.sleep(5)
        card_away()
        said = json.dumps(ask("/logs?limit=500"))
        need("still waiting for it" in said, "the start was not late, so this proves nothing")
        need("setup failed" not in said, "the late window failed to set up")
        shot("companion-late")
    return "a start 12 s late: the figure came in your own companion's look, one window, no card left"


def click(x: int, y: int) -> None:
    """The left button at a place on the screen."""
    user32().SetCursorPos(x, y)
    for step in (2, 4):
        user32().mouse_event(step, 0, 0, 0, 0)


#: What was on the notification or in the centre when `toast_press` last looked.
TOAST = {"saw": ""}


def toast_press(name: str, seconds: int) -> str:
    """Press what is called `name` on a notification or in the notification centre, looked for this long: 'pressed', or what was there."""
    script = (
        "Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes; $a = [System.Windows.Automation.AutomationElement];"
        f"$end = (Get-Date).AddSeconds({seconds}); $all = [System.Windows.Automation.Condition]::TrueCondition; $saw = @();"
        # The centre and the banner are the shell's own windows, which the root's children leave out: found by their class.
        "Add-Type -Namespace Mm -Name Win -MemberDefinition '[DllImport(\"user32.dll\", CharSet = CharSet.Unicode)] public static extern IntPtr FindWindowEx(IntPtr p, IntPtr c, string k, string n);';"
        "function Shell { $h = [IntPtr]::Zero; while (($h = [Mm.Win]::FindWindowEx([IntPtr]::Zero, $h, 'Windows.UI.Core.CoreWindow', [NullString]::Value)) -ne [IntPtr]::Zero) {"
        " try { $a::FromHandle($h) } catch {} } };"
        "while ((Get-Date) -lt $end) { $saw = @(); foreach ($w in @(Shell)) {"
        " if ($w.Current.Name -match '^(Search|Start)$') { continue }; $in = @($w.FindAll('Descendants', $all));"
        " $saw += @($in | ForEach-Object { $_.Current.Name } | Where-Object { $_ });"
        f" foreach ($b in $in) {{ if ($b.Current.Name -ne '{name}') {{ continue }}; $p = $null;"
        " if ($b.TryGetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern, [ref]$p)) { 'saw: ' + $w.Current.Name + ' / ' + ($saw -join ' / '); $p.Invoke(); 'pressed'; exit }"
        " if ($b.TryGetCurrentPattern([System.Windows.Automation.TogglePattern]::Pattern, [ref]$p)) { 'saw: ' + ($saw -join ' / '); $p.Toggle(); 'pressed'; exit } } }"
        " Start-Sleep -Milliseconds 300 }; 'saw: ' + ($saw -join ' / ') + '; windows: ' + (@(Shell | ForEach-Object { $_.Current.Name }) -join ' / ')"
    )
    ran = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, encoding="utf-8", errors="replace", timeout=seconds + 60)
    said = ran.stdout.strip().lstrip("\ufeff")
    TOAST["saw"], _, pressed = said.rpartition("\n") if said.endswith("\npressed") else (said, "", said)
    return pressed


def toast_by_hand() -> str:
    """The app's own notification command, run here: what it answers or says is wrong within 10 s."""
    from tessellate.core import reminder_notifier as rn

    argv, extra, _ = rn.build_command("powershell", "Reminder", "By hand", with_actions=True)
    proc = subprocess.Popen(argv, env={**os.environ, **extra}, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        out, wrong = proc.communicate(timeout=10)
    except subprocess.TimeoutExpired:
        shot("toast-by-hand")
        proc.kill()
        return "still listening after 10 s, so it was posted"
    return f"ended with {proc.returncode}: {out.strip()} {' '.join(wrong.split())[:500]}"


def notification_centre() -> None:
    """Windows and N: opened, or put away."""
    for key, up in ((0x5B, 0), (0x4E, 0), (0x4E, 2), (0x5B, 2)):
        user32().keybd_event(key, 0, up, 0)
    time.sleep(3)


@functools.cache
def banners_on() -> str:
    """Do not disturb off: a runner has it on, which sends every notification to the centre without a banner.
    Pressed once a run: the button turns it over, so a second check's press put it on again (run 52018750165)."""
    notification_centre()
    quiet = toast_press("Do not disturb", 10)
    if quiet != "pressed":  # the centre opens with its first button, this one, under the keyboard
        for up in (0, 2):
            user32().keybd_event(0x20, 0, up, 0)
        time.sleep(1)
    shot("toast-quiet")
    notification_centre()
    return quiet


def ring(ask, text: str, wait: int, note: int | None = None) -> int:  # noqa: ANN001
    """A reminder due in `wait` seconds, about `note`: its id."""
    due = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + wait))
    return ask("/reminders", {"text": text, "due_at": due, "entry_id": note})["id"]


def check_reminder_toast() -> str:
    """A due reminder as Windows' own notification, its Done pressed on the banner, and another's from the notification centre (L-world-class-1011)."""
    data, port, u = data_folder(console_view_intro_seen=True, update_choice_made=True), 8787, user32()
    with driven(data, port) as (window, _, ask):
        u.ShowWindow(window[0], 6)
        quiet = banners_on()

        def done(number: int) -> bool:
            return any(r["id"] == number and r["done"] for r in ask("/reminders?include_done=true"))

        first = ring(ask, "Water the ferns", 6)
        got = toast_press("Done", 60)
        shot("toast-banner")
        if got != "pressed":
            got += "; posted by hand: " + toast_by_hand()
        need(got == "pressed", f"no Done on a banner (Do not disturb: {quiet}); {got}")
        wait_for(lambda: done(first), 20, "Done on the banner marking the reminder done")

        later = ring(ask, "Ring the dentist", 6)
        time.sleep(50)  # looked for every 30 s; its banner is up about 7 s, then gone to the centre
        notification_centre()
        # Folded there: the arrow beside its time, then Done, the left of its two buttons.
        right = u.GetSystemMetrics(0)
        click(right - 272, 118)
        time.sleep(2)
        shot("toast-centre")
        got = toast_press("Done", 10)
        if got != "pressed":
            click(right - 255, 218)
        shot("toast-centre-pressed")
        wait_for(lambda: done(later), 20, f"Done in the notification centre marking the reminder done ({got})")
    return "Done worked in the notification centre after the banner had gone, and on the banner"


def installed(extras: list[str], setup: Path | None = None) -> Path:
    """Setup (this build's, or `setup`) run silently, with these packages ticked: the folder the app is in."""
    setup = setup or max((ROOT / "dist" / "installer").glob("Tessellate-Setup-*.exe"), key=lambda p: p.stat().st_mtime)
    folder = Path(tempfile.mkdtemp()).resolve() / "Tessellate"  # long names: the firewall refuses the runner's 8.3 temp path
    done = subprocess.run(
        [str(setup), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", f"/DIR={folder}", f"/EXTRAS={','.join(extras)}"], timeout=600,
    )
    need(done.returncode == 0, f"Setup exited {done.returncode}")
    return folder


@contextlib.contextmanager
def no_notes_yet():  # noqa: ANN201
    """The person's own notes folders put aside while this holds, so the app makes its own, as on a new computer."""
    roaming, kept = Path(os.environ["APPDATA"]), Path(tempfile.mkdtemp())
    names = ("Tessellate", "MemoryMap AI")  # brand: keep

    def move(here: Path, there: Path) -> None:
        for name in names:
            if (here / name).exists():
                shutil.move(here / name, there / name)

    move(roaming, kept)
    try:
        yield roaming / names[0]
    finally:
        used = Path(tempfile.mkdtemp())
        move(roaming, used)
        FOLDERS.extend(p for p in used.iterdir())
        move(kept, roaming)


def check_upgrade_last_release() -> str:
    """The newest published release, used, then this build's Setup over it as the app's own updater runs it: all is still there."""
    before = Path(tempfile.mkdtemp())
    repo = os.environ.get("GITHUB_REPOSITORY", "braydenh563/tessellate")
    subprocess.run(["gh", "release", "download", "--repo", repo, "--pattern", "Tessellate-Setup-*-windows-x86_64.exe", "--dir", str(before)],
                   check=True, timeout=300)
    old = next(before.glob("*.exe"))
    was, port = old.name.split("-")[2], 8799
    ours = max((ROOT / "dist" / "installer").glob("Tessellate-Setup-*.exe"), key=lambda p: p.stat().st_mtime)
    exe = installed([], old) / "Tessellate.exe"
    env = {k: v for k, v in os.environ.items() if k != "TESSELLATE_DATA_DIR"} | {"TESSELLATE_PORT": str(port)}
    with no_notes_yet() as data:
        try:
            subprocess.Popen([str(exe), "--desktop"], env=env, cwd=tempfile.gettempdir())
            wait_for(lambda: health(port), 90, f"{was} answering /health")
            ask = signed_in(port)
            need(ask("/health")["version"] == was, f"not {was}: {ask('/health')}")
            kept = device_upgrade.fill(ask)
            shot("upgrade-before")
            end_app(port)
            done = subprocess.run([str(ours), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/RELAUNCH=1"], env=env, timeout=600)
            need(done.returncode == 0, f"Setup exited {done.returncode}")
            wait_for(main_window, 120, "the app opening again by itself after the update")
        finally:
            end_app(port)
        with driven(None, port, app=exe) as (window, page, ask):
            now = ask("/health")["version"]
            need(now == frozen_smoke.source_version(), f"{exe} is still {now}")
            said = device_upgrade.compare(ask, kept, data)
            asked = device_day.first_questions(page)
            need(any("console window" in q for q in asked), f"the first start asked only {asked}")
            device_day.search(page, "boiler", "Idris Vale")
            shot("upgrade-after")
            man = next(e["id"] for e in device_upgrade.rows(ask, "/entries?limit=100") if e["content"].startswith("Idris Vale"))
            user32().ShowWindow(window[0], 6)
            quiet = banners_on()
            ring(ask, "Bleed the radiators", 6, note=man)
            got = toast_press(f"Snooze {ask('/preferences')['snooze_minutes']} minutes", 60)
            need(got == "pressed" and "from your note" in TOAST["saw"], f"no banner for a reminder on a note (Do not disturb: {quiet}); {got}; {TOAST['saw'][:300]}")
            need(not device_day.wrong(ask), f"in Logs: {device_day.wrong(ask)}")
    return f"{was} to {now}: {said}; it opened again by itself; a reminder on its note was shown"


def check_setup_packages() -> str:
    """Setup with two packages asked for: the app installs them at its first start, as one job the bell shows (757, 767)."""
    wanted = ["documents", "pdfpages"]
    folder = installed(wanted)
    roaming = Path(os.environ["APPDATA"])
    picks = [p for p in roaming.glob("*/pending-extras.txt") if p.read_text(encoding="utf-8").strip() == ",".join(wanted)]
    need(len(picks) == 1, f"Setup left the picks in {picks}, not in one data folder")
    FOLDERS.append(picks[0].parent)
    port = 8779
    env = {k: v for k, v in os.environ.items() if k != "TESSELLATE_DATA_DIR"}
    subprocess.Popen([str(folder / "Tessellate.exe"), "--desktop"], env=dict(env, TESSELLATE_PORT=str(port)), cwd=tempfile.gettempdir())
    wait_for(lambda: health(port), 90, "the installed app answering /health")
    ask = signed_in(port)
    bell: set[str] = set()
    steps: list[str] = []

    def over() -> dict | None:
        tasks = ask("/tasks")
        bell.update(line for line in re.findall(r'"(Installing 2 packages[^"]*)"', json.dumps(tasks["tasks"])))
        now = ask("/extras?sizes=false")
        if now["step"] and now["step"] not in steps:
            steps.append(now["step"])
        items = now["bulk"].get("items") or []
        return now if items and not now["bulk"]["running"] else None

    ended = wait_for(over, 420, "the packages' job ending")
    say(f"the bell showed {sorted(bell)}; steps {steps}")
    here = {e["id"]: e["installed"] for e in ended["extras"] if e["id"] in wanted}
    need(all(here.get(x) for x in wanted), f"not installed: {here}; {ended['bulk']}; {ended['log'][-5:]}")
    need(bell, "the bell never listed the job")
    need(len(steps) >= 2, f"the progress never moved: {steps}")
    need(not picks[0].exists(), "the picks are still waiting after the install")
    end_app(port)
    return f"Setup's two picks installed at the first start; the bell showed {sorted(bell)[0]!r} through {len(steps)} steps; no pick left waiting"


# ---- a day in the app: the same steps from source and in the installed app (packaging/device_day.py) ----


def fresh() -> Path:
    """A new notebook whose window's X ends the app, with the first questions answered."""
    return data_folder(console_view_intro_seen=True, update_choice_made=True, close_to_tray=False)


def day(app: Path | None, port: int) -> str:
    """A note written, found, asked about in Chat; a reminder shown under the app's own name, its Snooze pressed."""
    with driven(fresh(), port, app=app) as (window, page, ask):
        device_day.write(page, ask)
        device_day.search(page, "boiler", "Idris Vale")
        device_day.chat(page, "Who is the boiler man?", "Idris Vale")
        shot(f"day-chat-{port}")
        device_day.remind(page, ask, "Ring the plumber in 3 minutes")
        user32().ShowWindow(window[0], 6)
        quiet = banners_on()
        minutes = ask("/preferences")["snooze_minutes"]
        number, before = ring(ask, "Bleed the radiators", 6), time.time()
        got = toast_press(f"Snooze {minutes} minutes", 60)
        shot(f"day-snooze-{port}")
        need(got == "pressed", f"no Snooze on a banner (Do not disturb: {quiet}); {got}")

        def later() -> float:
            due = next(r["due_at"] for r in ask("/reminders?include_done=true") if r["id"] == number)
            return dt.datetime.fromisoformat(due.replace("Z", "+00:00")).replace(tzinfo=dt.UTC).timestamp() - before

        wait_for(lambda: later() > 60, 20, "Snooze on the banner moving the reminder")
        need(abs(later() - minutes * 60) < 90, f"Snooze {minutes} minutes moved it {later():.0f} s on")
        name = "Tessellate" if app else "Windows PowerShell"
        need(name in TOAST["saw"], f"the notification is not under {name}: {TOAST['saw'][:400]}")
        need(not device_day.wrong(ask), f"errors in Logs: {device_day.wrong(ask)}")
        return f"a note written, found, answered in Chat; a reminder under the name {name}, Snooze put it {later() / 60:.0f} minutes on"


def pin(app: Path | None, port: int) -> str:
    """A PIN set, the app closed and opened, unlocked with it, forgotten; no error in Logs (L-world-class-986)."""
    data = fresh()
    with driven(data, port, app=app) as (window, page, ask):
        device_day.pin_set(page, ask, "482915")
        need(not device_day.wrong(ask), f"errors in Logs after Set PIN: {device_day.wrong(ask)}")
        close_window(window, "after Set PIN")
    with driven(data, port, app=app, secret="482915") as (_, page, ask):
        device_day.pin_forget(page, ask)
        need(not device_day.wrong(ask), f"errors in Logs after Forget PIN: {device_day.wrong(ask)}")
    return "set, the window closed and opened, unlocked with it, forgotten; no error in Logs"


def settings_file(app: Path | None, port: int) -> str:
    """Export settings then Import settings in the window keeps skills, personas, templates and guides (L-world-class-975)."""
    with driven(fresh(), port, app=app) as (_, page, ask):
        return device_day.settings_file(page, ask)


def packages(app: Path | None, port: int) -> str:
    """Live captions, then the built-in model, installed from Settings, Packages and used (L-world-class-965, L-chat-8450)."""
    said, data = [], fresh()
    with driven(data, port, app=app) as (_, page, ask):
        for bundle, use in (
            ("captions", lambda: device_day.caption(ask, device_day.speech(Path(tempfile.mkdtemp())))),
            ("builtinmodel", lambda: device_day.builtin_chat(ask)),
        ):
            try:
                said += [device_day.install(page, ask, bundle), use()]
            except Exception as error:  # noqa: BLE001 - the second is tried whatever the first did
                said.append(f"FAILED {bundle}: {error}")
        need(not any(line.startswith("FAILED") for line in said), "; ".join(said))
    # This machine may have AVX-512 where a person's does not: the engine must hold none (vmovups zmm, as compiled).
    engines = [f for root in (data, ROOT / ".venv", Path(sys.prefix)) if root.exists() for f in root.rglob("ggml-cpu.dll")]
    need(engines, "no ggml-cpu.dll found to read")
    held = {str(f): f.read_bytes().count(b"\x62\xf1\x7c\x48") for f in engines}
    need(not any(held.values()), f"the built-in model's engine is compiled for AVX-512, which most computers lack: {held}")
    return "; ".join(said)


@contextlib.contextmanager
def served(data: Path, port: int, name: str):  # noqa: ANN201
    """The app served from source with no window, on any computer: a caller for it, signed in."""
    venv = ROOT / ".venv" / "bin" / "python"
    env = dict(os.environ, TESSELLATE_DATA_DIR=str(data), PYTHONPATH=str(ROOT / "src"))
    cmd = [str(venv if venv.exists() else sys.executable), "-m", "uvicorn", "tessellate.api.app:create_app", "--factory", "--port", str(port)]
    with (OUT / f"{name}.log").open("a") as log:
        proc = subprocess.Popen(cmd, env=env, cwd=ROOT, stdout=log, stderr=log)
        try:
            wait_for(lambda: health(port), 90, "the server answering /health")
            yield signed_in(port)
        finally:
            stopped(proc, port)


def stopped(proc: subprocess.Popen, port: int) -> None:
    """End the server and wait until its port no longer answers."""
    kill_tree(proc)
    wait_for(lambda: not health(port), 30, "the server stopping")


def check_served_packages() -> str:
    """The same two packages on any computer, its app served from source with no window."""
    said = []
    with served(fresh(), 8789, "served-packages") as ask:
        sound = device_day.speech(Path(tempfile.mkdtemp()))
        for bundle, use in (("captions", lambda: device_day.caption(ask, sound)), ("builtinmodel", lambda: device_day.builtin_chat(ask))):
            got = device_day.installed(ask, bundle, lambda ids: ask("/extras/bulk", {"action": "install", "ids": ids}))
            said += [got, use()]
    return f"{this_computer()}: " + "; ".join(said)


def check_served_day() -> str:
    """The settings file, and the PIN across a restart where this computer has a store for one, in the engine its own
    window draws with (WebKit on a Mac, else Chromium): L-world-class-975 and 986 where the window cannot be driven."""
    from playwright.sync_api import sync_playwright

    data, engine, pin = fresh(), "webkit" if sys.platform == "darwin" else "chromium", "482915"

    @contextlib.contextmanager
    def opened(secret: str):  # noqa: ANN202
        with served(data, 8788, "served-day") as ask, sync_playwright() as play:
            page = getattr(play, engine).launch().new_page(viewport={"width": 1280, "height": 860})
            page.goto("http://127.0.0.1:8788", wait_until="domcontentloaded")
            sign_in(page, secret)
            yield page, ask
            need(not device_day.wrong(ask), f"errors in Logs: {device_day.wrong(ask)}")

    with opened(PASSWORD) as (page, ask):
        file = device_day.settings_file(page, ask)
        store = ask("/auth/account")["pin"]["available"]
        if store:
            device_day.pin_set(page, ask, pin)
    if store:
        with opened(pin) as (page, ask):
            device_day.pin_forget(page, ask)
    need(store or sys.platform.startswith("linux"), "no protected store for a PIN on this computer")
    kept = "a PIN set, the app stopped and started, unlocked with it, forgotten" if store else "no protected store here, so no PIN"
    return f"{this_computer()}, {engine}: {kept}; {file}"


def check_board_right_drag() -> str:
    """On a board, a right-drag moves the view and opens no menu; a right-click that stays put opens it (L-world-class-1012)."""
    from playwright.sync_api import sync_playwright

    engine = "webkit" if sys.platform == "darwin" else "chromium"
    place = "() => document.getElementById('wb-svg-layer').style.transform"
    menus = "() => [...document.querySelectorAll('.action-menu')].filter((m) => !m.classList.contains('hidden') && m.getBoundingClientRect().width > 0).length"
    with served(fresh(), 8789, "board-right-drag") as _, sync_playwright() as play:
        page = returning_page(getattr(play, engine).launch())
        page.goto("http://127.0.0.1:8789", wait_until="domcontentloaded")
        sign_in(page, PASSWORD)
        page.evaluate("() => switchTab('library')")
        page.click('#library-subtabs [data-target="library-view-whiteboard"]')
        page.evaluate(
            "async () => { await ensureModule('boards'); wbShowCanvasView(); await createNewBoard.sweep.wbCreateBlankBoard('Right drag', 'board'); }"
        )
        page.wait_for_function("() => window.currentBoardId && document.getElementById('whiteboard-container').offsetParent")
        page.wait_for_timeout(1500)
        box = page.locator("#whiteboard-container").bounding_box()
        x, y = box["x"] + box["width"] * 0.4, box["y"] + box["height"] * 0.6
        before = page.evaluate(place)
        page.mouse.move(x, y)
        page.mouse.down(button="right")
        page.mouse.move(x + 180, y - 90, steps=12)
        page.mouse.up(button="right")
        page.wait_for_timeout(800)
        after, opened = page.evaluate(place), page.evaluate(menus)
        need(after != before, f"the right-drag did not move the board: {before!r}")
        need(not opened, f"the right-drag opened {opened} menu")
        page.mouse.click(x, y, button="right")
        page.wait_for_timeout(800)
        need(page.evaluate(menus) == 1, "a right-click that stays put opens no menu")
        page.screenshot(path=str(OUT / "board-right-drag.png"))
    return f"{this_computer()}, {engine}: a right-drag moved the board ({before!r} to {after!r}) and opened no menu; a still right-click opened it"


def check_mac_notification() -> str:
    """The app in the background on a Mac posts a due reminder's system notification (L-world-class-1011)."""
    need(sys.platform == "darwin", "a Mac check")
    port, data, words = 8790, fresh(), "Water the plants on the balcony"
    env = dict(os.environ, TESSELLATE_DATA_DIR=str(data), TESSELLATE_PORT=str(port), PYTHONPATH=str(ROOT / "src"))
    python = str(ROOT / ".venv" / "bin" / "python")
    with (OUT / "mac-notification.log").open("w") as log:
        app = subprocess.Popen([python, "-m", "tessellate", "--in-background"], cwd=ROOT, env=env, stdout=log, stderr=log)
        try:
            wait_for(lambda: health(port), 90, "the app answering /health")
            ask = signed_in(port)
            due = dt.datetime.now(dt.timezone.utc) + dt.timedelta(seconds=45)
            made = ask("/reminders", {"text": words, "due_at": due.isoformat()})
            fired = data / "notified-reminders.json"
            wait_for(lambda: fired.exists() and str(made["id"]) in fired.read_text(encoding="utf-8"), 150, "the reminder being posted")
            time.sleep(2)
            subprocess.run(["screencapture", "-x", str(OUT / "mac-notification.png")], check=False, timeout=30)
            time.sleep(8)
            said = logs_of(data) + (OUT / "mac-notification.log").read_text(encoding="utf-8", errors="replace")
            need("notification went wrong" not in said and "no system notifier" not in said, "the log says the notification was not shown")
        finally:
            kill_tree(app)
    return f"{this_computer()}: a reminder came due with no window and was posted through osascript; screenshot mac-notification.png"


def this_computer() -> str:
    import platform

    return f"{platform.system()} {platform.machine()}"


def exe_in_setup() -> Path:
    """The app Setup put in place, installed once for all the checks that open it."""
    if "exe" not in SETUP:
        SETUP["exe"] = installed([]) / "Tessellate.exe"
    return SETUP["exe"]


#: Where Setup put the app, once it ran.
SETUP: dict[str, Path] = {}


def check_day() -> str:
    return day(None, 8790)


def check_updater_old_installer() -> str:
    """The newest published installer with its real signature, on this machine: taken as itself, refused under a newer number
    (L-general-3820)."""
    from tessellate.core import update_verify

    folder = Path(tempfile.mkdtemp())
    repo = os.environ.get("GITHUB_REPOSITORY", "braydenh563/tessellate")
    name = "Tessellate-Setup-*-windows-x86_64.exe"
    subprocess.run(["gh", "release", "download", "--repo", repo, *(x for end in ("", ".sig", ".manifest") for x in ("--pattern", name + end)),
                    "--dir", str(folder)], check=True, timeout=300)
    old = next(folder.glob("*.exe"))
    was = old.name.split("-")[2]
    sig, manifest = (p.read_bytes() if (p := old.with_name(old.name + end)).exists() else None for end in (".sig", ".manifest"))
    say_of = lambda offered: update_verify.refusal(old, offered=offered, digest=None, signature=sig, manifest=manifest, installed="0.0.0")  # noqa: E731
    need(say_of(was) is None, f"the published {was} is refused as itself: {say_of(was)}")
    major, minor, patch = was.split("-")[0].split(".")
    newer = f"{major}.{minor}.{int(patch) + 1}"  # below OLD_FORM_ENDS, so the old form is what answers
    refused = say_of(newer)
    need(refused, f"the published {was} offered as {newer} would run")
    return f"the published {was} ({'manifest' if manifest else 'old signature'}) is accepted as itself; offered as {newer}: {refused!r}"


def check_pin() -> str:
    return pin(None, 8791)


def check_settings_file() -> str:
    return settings_file(None, 8792)


def check_packages() -> str:
    return packages(None, 8793)


def check_installed_day() -> str:
    return day(exe_in_setup(), 8794)


def check_installed_pin() -> str:
    return pin(exe_in_setup(), 8795)


def check_installed_settings_file() -> str:
    return settings_file(exe_in_setup(), 8796)


def check_installed_packages() -> str:
    return packages(exe_in_setup(), 8797)


def check_installed_needle() -> str:
    """Setup with Needle ticked: the first start fetches it, and the app then has tools with no model server (L-general-740)."""
    folder = installed(["needle"])
    with driven(None, 8798, app=folder / "Tessellate.exe") as (_, page, ask):
        began = time.time()
        wait_for(lambda: next(e for e in ask("/extras?sizes=false")["extras"] if e["id"] == "needle")["installed"], 420, "Needle installed at the first start")
        took = time.time() - began
        need(ask("/models/status")["tools_engine"] == "needle", f"the app does not use it: {ask('/models/status')}")
        need(not device_day.wrong(ask), f"errors in Logs: {device_day.wrong(ask)}")
    return f"Needle, ticked in Setup, was in {took:.0f} s after the first sign-in, and runs the tools with no model server"


def check_installed_needle_offline() -> str:
    """The same with no network for the app, on a new computer's data folder: Setup carries Needle's files (L-general-740)."""
    dead = "http://127.0.0.1:9"  # nothing listens: every fetch through it fails
    with mock.patch.dict(os.environ, {"HTTP_PROXY": dead, "HTTPS_PROXY": dead, "NO_PROXY": "127.0.0.1,localhost"}), no_notes_yet():
        try:
            urllib.request.build_opener().open("https://github.com", timeout=20)
        except OSError:
            return f"With no network: {check_installed_needle()}"
        raise AssertionError("the network was not off, so this run proves nothing")


def open_menu(user) -> int:  # noqa: ANN001
    """The popup menu on screen now, or 0. Asked for by class: the window list does not promise to hold menus."""
    hwnd = user.FindWindowExW(None, None, "#32768", None)
    while hwnd and not user.IsWindowVisible(hwnd):
        hwnd = user.FindWindowExW(None, hwnd, "#32768", None)
    return hwnd or 0


def menu_of(user, icons: list[int]):  # noqa: ANN001, ANN201
    """The tray icon's own menu, opened as a right click opens it: (its handle, {words: (place, item)})."""
    user.SetCursorPos(500, 500)
    # pystray makes two windows of one class (the icon's and the menu's owner) and only the icon's listens: send to both.
    for icon in icons:
        user.PostMessageW(icon, 0x0400 + 11, 0, 0x0205)  # pystray's WM_NOTIFY with WM_RBUTTONUP, what the shell sends it
    menu = wait_for(lambda: open_menu(user), 20, "the tray's menu")
    hmenu = ctypes.c_void_p(user.SendMessageW(menu, 0x01E1, 0, 0))  # MN_GETHMENU
    items = {}
    for place in range(user.GetMenuItemCount(hmenu)):
        words = ctypes.create_unicode_buffer(128)
        user.GetMenuStringW(hmenu, place, words, 128, 0x400)
        box = ctypes.wintypes.RECT()
        user.GetMenuItemRect(None, hmenu, place, ctypes.byref(box))
        items[words.value] = (place, ((box.left + box.right) // 2, (box.top + box.bottom) // 2))
    return hmenu, items


def check_installed_tray_companion() -> str:
    """The installed app's tray "Show desktop companion", pressed in the real menu: the figure comes, see-through, and goes (L-general-7842)."""
    port = 8801
    u = user32()
    u.SendMessageW.restype = ctypes.c_void_p
    u.FindWindowExW.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_wchar_p]
    u.FindWindowExW.restype = ctypes.c_void_p
    u.IsWindowVisible.argtypes = [ctypes.c_void_p]
    u.GetMenuItemCount.argtypes = [ctypes.c_void_p]
    u.GetMenuState.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_uint]
    u.GetMenuStringW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_int, ctypes.c_uint]
    u.GetMenuItemRect.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p]
    words = "Show desktop companion"

    def figure():  # noqa: ANN202
        return [w for w in windows_of(title="Tessellate companion") if class_of(w[0]) == "TessellateOverlayWindow" and w[3][2] - w[3][0] > 40]

    with driven(fresh(), port, app=exe_in_setup()) as (window, _, ask):
        icons = wait_for(
            lambda: [w[0] for w in windows_of(window[1], hidden=True) if class_of(w[0]).endswith("SystemTrayIcon")], 30, "the tray icon's window"
        )
        hmenu, items = menu_of(u, icons)
        need(words in items, f"the tray menu holds {list(items)}")
        need(not u.GetMenuState(hmenu, items[words][0], 0x400) & 0x8, "ticked before anyone ticked it")
        click(*items[words][1])
        time.sleep(1)
        u.ShowWindow(window[0], 6)  # minimised: the companion is due
        began = time.time()
        said = lambda: re.findall(r'desk companion[^"]*', json.dumps(ask("/logs?limit=500")))  # noqa: E731
        try:
            up = wait_for(figure, 30, "the figure")[0]
        except AssertionError as none:
            raise AssertionError(f"{none}; Logs: {said()[-6:]}") from None
        took = time.time() - began
        time.sleep(5)
        box = figure()[0][3]
        shot("tray-companion", (box[0] - 40, box[1] - 40, box[2] + 40, box[3] + 40))
        seen = grab(box)
        u.ShowWindow(up[0], 0)
        time.sleep(0.5)
        bare = grab(box)
        u.ShowWindow(up[0], 8)
        need(drawn_box(seen, bare), "the figure's window draws nothing")
        wide, tall = seen.size
        corners = [(2, 2), (wide - 3, 2), (2, tall - 3), (wide - 3, tall - 3)]
        solid = [p for p in corners if max(abs(a - b) for a, b in zip(seen.getpixel(p), bare.getpixel(p), strict=True)) > 12]
        need(not solid, f"a square card, not a see-through figure: solid at {solid} of {wide}x{tall}")
        need(not [line for line in said() if "using the card window" in line], f"the card stood in for the figure: {said()[-6:]}")
        hmenu, items = menu_of(u, icons)
        need(u.GetMenuState(hmenu, items[words][0], 0x400) & 0x8, "the menu does not show the tick")
        click(*items[words][1])
        wait_for(lambda: not figure(), 15, "the figure gone after unticking")
    return f"ticked in the tray's menu: the see-through figure ({wide}x{tall}) came {took:.0f} s after minimising, and left when unticked"


def tap(*keys: int) -> None:
    """These virtual keys down in order and up again, as a hand presses them."""
    u = user32()
    for vk in keys:
        u.keybd_event(vk, 0, 0, 0)
    for vk in reversed(keys):
        u.keybd_event(vk, 0, 2, 0)
    time.sleep(0.1)


def type_words(words: str) -> None:
    for letter in words:
        tap(0x20 if letter == " " else ord(letter.upper()))


def check_installed_capture() -> str:
    """Quick capture in the installed app (L-general-711): the shortcut over another app, Enter, Escape keeping the words,
    the tray's New note opening the same window, and the tray's Quit ending the app."""
    from tessellate.core import hotkey

    port, u = 8803, user32()
    u.GetForegroundWindow.restype = ctypes.c_void_p
    u.SendMessageW.restype = ctypes.c_void_p
    u.FindWindowExW.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_wchar_p]
    u.FindWindowExW.restype = ctypes.c_void_p
    u.IsWindowVisible.argtypes = [ctypes.c_void_p]
    u.GetMenuItemCount.argtypes = [ctypes.c_void_p]
    u.GetMenuStringW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_int, ctypes.c_uint]
    u.GetMenuItemRect.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p]

    def capture():  # noqa: ANN202
        return [w[0] for w in windows_of(title="Quick note")]

    def opened(how: str) -> None:
        hwnd = wait_for(capture, 20, f"the Quick note window from {how}")[0]
        wait_for(lambda: u.GetForegroundWindow() == hwnd, 10, f"the keyboard in the window opened from {how}")
        time.sleep(1.5)  # the page puts the caret in its box

    def gone(how: str) -> None:
        wait_for(lambda: not capture(), 15, f"the window put away after {how}")

    with driven(fresh(), port, app=exe_in_setup()) as (window, _, ask):
        combo = ask("/preferences")["quick_capture_hotkey"]
        mods, key, _text = hotkey.parse(combo)
        keys = [vk for bit, vk in ((2, 0x11), (1, 0x12), (4, 0x10), (8, 0x5B)) if mods & bit] + [key]
        icons = wait_for(
            lambda: [w[0] for w in windows_of(window[1], hidden=True) if class_of(w[0]).endswith("SystemTrayIcon")], 30, "the tray icon's window"
        )
        time.sleep(12)  # the shortcut waits for the app to answer, and the window is made 8 s after that
        u.ShowWindow(window[0], 6)
        other = subprocess.Popen(["notepad.exe"])
        try:
            note = wait_for(lambda: [w for w in windows_of() if "Notepad" in w[2]], 20, "Notepad over the app")[0]
            time.sleep(1)
            # The runner's console covers it, and a background process may not bring a window forward: topmost, then a click.
            u.SetWindowPos(ctypes.wintypes.HWND(note[0]), ctypes.wintypes.HWND(-1), 0, 0, 0, 0, 0x0003)
            click(note[3][0] + 100, note[3][1] + 12)
            wait_for(lambda: u.GetForegroundWindow() == note[0], 10, "the keyboard in Notepad, not the app")
            tap(*keys)
            opened(f"{combo} over Notepad")
            shot("capture-window")
            type_words("harvest supper")
            tap(0x1B)
            gone("Escape")
            tap(*keys)
            opened("the shortcut again")
            type_words(" saturday")
            tap(0x0D)
            wait_for(lambda: any("harvest supper saturday" in e["content"].lower() for e in ask("/entries")), 20,
                     f"the note saved with the words Escape kept, notes: {[e['content'] for e in ask('/entries')]}")
            gone("Enter")
        finally:
            other.kill()
        hmenu, items = menu_of(u, icons)
        click(*items["New note"][1])
        opened("the tray's New note")
        tap(0x1B)
        gone("Escape")
        hmenu, items = menu_of(u, icons)
        click(*items["Quit"][1])
        wait_for(lambda: not health(port) and not app_pids(), 30, "the app ended by the tray's Quit")
    return f"{combo} over Notepad opened Quick note with the keyboard; Escape kept the words; Enter saved and it went; the tray's New note opened it; Quit ended the app"


def check_installed_snap() -> str:
    """Win+Up, Win+Left, Win+Right and a drag to the edge in the installed app: flush to the work area (L-general-547)."""
    u = user32()
    dwm = ctypes.WinDLL("dwmapi")
    work = ctypes.wintypes.RECT()
    u.SystemParametersInfoW(0x30, 0, ctypes.byref(work), 0)  # SPI_GETWORKAREA
    half = (work.right - work.left) // 2

    with driven(fresh(), 8804, app=exe_in_setup()) as (window, _, ask):
        hwnd = window[0]

        def drawn() -> tuple[int, int, int, int]:
            r = ctypes.wintypes.RECT()
            dwm.DwmGetWindowAttribute(ctypes.wintypes.HWND(hwnd), 9, ctypes.byref(r), ctypes.sizeof(r))  # what is seen, no shadow
            return r.left, r.top, r.right, r.bottom

        def flush(side: str, how: str) -> None:
            x = work.left if side == "left" else work.right - half
            want = (x, work.top, x + half, work.bottom)
            end = time.time() + 8
            while time.time() < end and any(abs(a - b) > 2 for a, b in zip(drawn(), want, strict=True)):
                time.sleep(0.5)
            shot(f"snap-{how.replace('+', '-').replace(' ', '-')}")
            need(all(abs(a - b) <= 2 for a, b in zip(drawn(), want, strict=True)), f"after {how} the window is {drawn()}, the {side} half is {want}")
            time.sleep(1)  # Snap Assist comes a moment after the snap, and holds the keyboard until it is gone

            def ours() -> bool:
                if u.GetForegroundWindow() == hwnd:
                    return True
                tap(0x1B)
                return False

            wait_for(ours, 10, f"Snap Assist closing after {how}")

        u.GetForegroundWindow.restype = ctypes.c_void_p
        u.SetForegroundWindow(hwnd)
        time.sleep(3)
        first = drawn()
        click(first[0] + 200, first[1] + 12)  # its title bar: a background process is refused the foreground
        wait_for(lambda: u.GetForegroundWindow() == hwnd, 10, "the keyboard in the app's window")
        tap(0x5B, 0x26)
        wait_for(lambda: u.IsZoomed(hwnd), 8, f"Win+Up maximising the window ({drawn()})")
        tap(0x5B, 0x28)
        wait_for(lambda: not u.IsZoomed(hwnd), 8, "Win+Down restoring it")
        time.sleep(1)
        tap(0x5B, 0x25)
        flush("left", "Win+Left")
        left = drawn()
        tap(0x5B, 0x27)  # from the left half, Right restores
        wait_for(lambda: drawn() != left, 8, f"Win+Right leaving the left half ({left})")
        time.sleep(1)
        tap(0x5B, 0x27)
        flush("right", "Win+Right")
        box = drawn()
        drag((box[0] + 200, box[1] + 15), (work.left - box[0] - 200, (work.bottom // 2) - box[1] - 15))
        flush("left", "a drag to the edge")
        said = re.findall(r'app window:[^"]*', json.dumps(ask("/logs?limit=500")))
        need(said, "the log holds no 'app window:' line, so it says nothing about resizing")
        need(not [x for x in said if "set again" in x], f"the app set the window's size again: {said[-3:]}")
    return f"opened at {first}; Win+Up maximised; Win+Left, Win+Right and a drag to the edge were flush with half of {half * 2}x{work.bottom - work.top}"


ENGLISH = "The harvest supper is on Saturday evening."
ENGLISH_HEARD = ("harvest", "supper", "saturday")
GREEK = "Η συνάντηση είναι το Σάββατο"


def printed(words: str, turn: int = 0) -> str:
    """A photo of a printed line, as base64 PNG, turned `turn` degrees."""
    import base64
    import io

    from PIL import Image, ImageDraw, ImageFont

    face = ImageFont.truetype("arial.ttf", 48)
    page = Image.new("RGB", (1300, 320), "white")
    ImageDraw.Draw(page).text((60, 120), words, font=face, fill="black")
    out = io.BytesIO()
    page.rotate(turn, expand=True, fillcolor="white").save(out, "PNG")
    return base64.b64encode(out.getvalue()).decode()


#: The Library's Upload, from the app's own page.
UPLOAD = """async ([png, name]) => {
  const bytes = Uint8Array.from(atob(png), (c) => c.charCodeAt(0));
  const form = new FormData();
  form.append("file", new Blob([bytes], {type: "image/png"}), name);
  form.append("direct", "true");
  return apiJson("/media/upload", {method: "POST", headers: authHeaders(), body: form});
}"""


def peak_memory(act) -> tuple[object, int]:  # noqa: ANN001
    """`act()`, and the most memory in MB the app's processes held while it ran."""
    most, over = [0], threading.Event()

    def watch() -> None:
        while not over.is_set():
            said = powershell("(Get-Process Tessellate -ErrorAction SilentlyContinue | Measure-Object WorkingSet64 -Sum).Sum").strip()
            most[0] = max(most[0], int(said or 0) // 1_000_000)
            over.wait(0.2)

    watcher = threading.Thread(target=watch)
    watcher.start()
    try:
        return act(), most[0]
    finally:
        over.set()
        watcher.join()


@contextlib.contextmanager
def no_tesseract():  # noqa: ANN201
    """Every Tesseract the app would find moved aside while this holds, so only the app's reader can read.

    One at a time, asked as the app asks (PATH, then where its installers put it): a runner has the program and,
    on PATH, a second launcher for it.
    """
    from tessellate.core import ocr

    def next_one():  # noqa: ANN202
        ocr._probe_windows_tesseract.cache_clear()
        return shutil.which("tesseract") or ocr._probe_windows_tesseract()

    moved: list[tuple[Path, Path]] = []
    try:
        while (found := next_one()) is not None:
            need(len(moved) < 6, f"Tesseract is still found at {found} after moving {[str(f) for _, f in moved]}")
            aside = Path(f"{found}.aside")
            Path(found).rename(aside)
            moved.append((aside, Path(found)))
        yield
    finally:
        for aside, exe in reversed(moved):
            aside.rename(exe)


def check_installed_ocr() -> str:
    """The installed app reads a photo with the reader it came with, cut off from the network, upright and on its side;
    turns it off and on; then takes the Greek pack, cancelled once, and reads Greek (L-general-4668)."""
    exe, port, rule = exe_in_setup(), 8802, "tessellate-check-no-network"
    powershell(f"New-NetFirewallRule -DisplayName {rule} -Direction Outbound -Action Block -Program '{exe}'")
    need(rule in powershell(f"Get-NetFirewallRule -DisplayName {rule} | Format-List DisplayName"), "the firewall rule was not made")
    setup = max((ROOT / "dist" / "installer").glob("Tessellate-Setup-*.exe"), key=lambda p: p.stat().st_mtime)
    try:
        with no_tesseract(), driven(fresh(), port, app=exe) as (_, page, ask):
            row = lambda extra: next(e for e in ask("/extras?sizes=false")["extras"] if e["id"] == extra)  # noqa: E731
            need(row("rapidocr")["installed"] and row("rapidocr").get("bundled"), f"RapidOCR does not come with the app: {row('rapidocr')}")
            readers = ask("/ocr-readers?settled=true")
            need(not readers["engine"]["tesseract"], f"Tesseract is here, so this proves nothing about RapidOCR: {readers['engine']}")

            def read(words: str, name: str, turn: int = 0, seconds: int = 120) -> tuple[str, dict]:
                sent = page.evaluate(UPLOAD, [printed(words, turn), name])
                meta = "/media/meta/" + sent["url"].rsplit("/", 1)[-1]
                wait_for(lambda: ask(meta)["ocr_text"], seconds, f"words read off {name}")
                return ask(meta)["ocr_text"], ask(meta)

            (upright, shown), memory = peak_memory(lambda: read(ENGLISH, "page.png"))
            need(all(w in upright.lower() for w in ENGLISH_HEARD), f"read {upright!r}")
            turned, _ = read(ENGLISH, "turned.png", 90)
            need(all(w in turned.lower() for w in ENGLISH_HEARD), f"on its side it read {turned!r}")
            ask("/extras/rapidocr/bundled", {"on": False})
            need(not row("rapidocr")["installed"], "turned off, it still says it is here")
            try:
                ask(f"/media/{shown['id']}/ocr", {})
                need(False, "turned off, it still read")
            except AssertionError as refused:
                need("answered 4" in str(refused), str(refused))
            ask("/extras/rapidocr/bundled", {"on": True})
            again = ask(f"/media/{shown['id']}/ocr", {}, seconds=120)["ocr_text"]
            need("supper" in again.lower(), f"turned on again it read {again!r}")
            powershell(f"Remove-NetFirewallRule -DisplayName {rule}")
            pack = "ocr-lang-greek"
            ask(f"/extras/{pack}/install", {})
            cancelled = ask("/tasks/cancel", {"kind": "extra", "name": pack})["stopped"]  # what the row's Cancel sends
            wait_for(lambda: not row(pack)["installing"], 120, "the cancelled download to stop")
            left = row(pack)["installed"]
            if not left:
                ask(f"/extras/{pack}/install", {})
                wait_for(lambda: row(pack)["installed"], 600, f"the Greek pack ({row(pack)['step']})")
            greek, _ = read(GREEK, "greek.png")
            need("Σάββατο".casefold() in greek.casefold(), f"the Greek page read {greek!r}")
            newer = ask("/extras/rapidocr/newer", seconds=120)
            wrong = device_day.wrong(ask)
    finally:
        powershell(f"Remove-NetFirewallRule -DisplayName {rule} -ErrorAction SilentlyContinue")
    how = "cancelled and installed again" if cancelled and not left else "installed (done before Cancel reached it)"
    return (
        f"no way out of the app: read {upright!r}, the same on its side, off and on; at most {memory} MB while reading; "
        f"Greek {how}, read {greek!r}; newer version: {newer}; Setup is {setup.stat().st_size // 1_000_000} MB; errors in Logs: {wrong}"
    )


def check_public_network() -> str:
    """Windows calls this network public: other devices are kept out, and Settings says why (L-world-class-975)."""
    was = powershell("(Get-NetConnectionProfile | Select-Object -First 1).NetworkCategory").strip()
    powershell("Get-NetConnectionProfile | Set-NetConnectionProfile -NetworkCategory Public")
    try:
        now = powershell("(Get-NetConnectionProfile | Select-Object -First 1).NetworkCategory").strip()
        need(now == "Public", f"the network is {now!r}, was {was!r}")
        data, port = fresh(), 8799
        with driven(data, port) as (_, page, ask):
            ask("/auth/lan-access", {"enabled": True, "current_password": PASSWORD})
        with driven(data, port) as (_, page, ask):
            said = device_day.lan_held(page, "Windows calls this network public")
            shot("public-network")
            return f"Settings says {said!r} (the network was {was})"
    finally:
        powershell(f"Get-NetConnectionProfile | Set-NetConnectionProfile -NetworkCategory {was if was in ('Public', 'Private') else 'Private'}")


TINY_MODEL = "https://huggingface.co/ggml-org/models/resolve/main/tinyllamas/stories260K.gguf"


def check_pin_llama_server() -> str:
    """Not a check of the app: the newest llama.cpp release hashed on this machine, for the pins file (by hand, before new pins)."""
    done = subprocess.run([sys.executable, str(ROOT / "scripts" / "pin_llama_server.py"), "--out", str(OUT / "llama_server.json")],
                          capture_output=True, text=True, timeout=900)
    need(done.returncode == 0, done.stderr[-1500:])
    os.environ["LLAMA_PINS"] = str(OUT / "llama_server.json")
    say(done.stdout)
    return "every platform's file fetched, and hashed the same as GitHub says"


def check_llama_server() -> str:
    """The pinned release as Settings fetches it: downloaded, hashed, unpacked, started on a real model file, asked, stopped (L-chat-2055)."""
    os.environ["TESSELLATE_DATA_DIR"] = str(data_folder())
    from tessellate.ai import llama_server

    llama_server.SHIPPED = Path(os.environ.get("LLAMA_PINS") or llama_server.SHIPPED)
    model = Path(tempfile.mkdtemp()) / "stories260K.gguf"
    urllib.request.urlretrieve(TINY_MODEL, model)
    began = time.time()
    got = llama_server.download()
    need(got["downloaded"], f"not downloaded: {got}")
    fetched, began = time.time() - began, time.time()
    up = llama_server.start(str(model))
    started = time.time() - began
    try:
        body = json.dumps({"messages": [{"role": "user", "content": "Once upon a time"}], "max_tokens": 16}).encode()
        asked = urllib.request.Request(f"http://127.0.0.1:{up['port']}/v1/chat/completions", data=body, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(asked, timeout=60) as r:
            said = json.load(r)["choices"][0]["message"]["content"]
        need(said.strip(), "it answered with nothing")
    finally:
        llama_server.stop()
    need(not llama_server.running(), "it was still running after Stop")
    return f"llama.cpp {got['version']} for {got['platform']}: {got['size'] / 1e6:.0f} MB in {fetched:.0f} s, answering {started:.1f} s after Start, said {said[:40]!r}, gone after Stop"


def check_overlay() -> str:
    """The desk companion's real window: it starts, finds windows to stand on, and survives twenty toggles."""
    import logging

    logging.basicConfig(filename=str(OUT / "overlay.log"), level=logging.INFO, force=True)
    from tessellate.core.overlay import host, win32
    from tessellate.core.overlay.runner import OverlayRunner

    w = win32.load()
    u = user32()
    pads = [subprocess.Popen(["notepad.exe"]) for _ in range(1)]
    wait_for(lambda: windows_of(title="Untitled - Notepad"), 30, "a real window to stand on")
    pad = windows_of(title="Untitled - Notepad")[0][0]
    u.ShowWindow(pad, 1)
    u.MoveWindow(pad, 200, 250, 600, 350, True)
    # A server has animations off, which declines Perch: the app's own movement setting overrides the OS flag.
    runner = OverlayRunner(w=w, on_died=lambda: None, reduced=False)
    try:
        need(runner.start(30), "the overlay did not start")
        runner.show()
        time.sleep(4)

        u.FindWindowW.restype = ctypes.c_void_p
        mine = u.FindWindowW(host.CLASS_NAME, None)
        need(mine, "no overlay window")
        mons = [m[0] for m in win32.monitors(w)]
        tally: collections.Counter = collections.Counter()
        found = win32.windows(w, os.getpid(), mine, mons, tally)
        stand = [i for i in found if i.perch]
        say(f"window scan: {len(found)} listed, {len(stand)} standable, {dict(tally)}")
        need(stand, f"0 standable windows: {dict(tally)}")
        ex = u.GetWindowLongW(ctypes.c_void_p(mine), -20) & 0xFFFFFFFF
        need(ex & 0x80000 and ex & 0x80 and ex & 0x08000000, f"not layered, tool and no-activate: {ex:#x}")
        need(ex & 0x8, f"not topmost: {ex:#x}")
        focus = u.GetForegroundWindow()
        for _ in range(20):
            runner.hide()
            time.sleep(0.1)
            runner.show()
            time.sleep(0.15)
        time.sleep(2)
        r = rect_of(mine)
        need(u.IsWindowVisible(ctypes.c_void_p(mine)), "hidden after twenty toggles")
        need(u.GetForegroundWindow() == focus, "the overlay took the focus")
        shot("overlay")
        perch_on(runner, mine, pad)
        flips = len(count_flips(runner, 12))
        need(flips < 4, f"the overlay hid and showed {flips} times in 12 idle seconds")
        switching = flips_while_switching(runner)
        cpu = time.process_time()
        time.sleep(20)
        idle = (time.process_time() - cpu) / 20
        return (
            f"layered, topmost, no focus taken; {len(stand)} standable windows; visible after 20 toggles; window {r[2] - r[0]}x{r[3] - r[1]}; "
            f"perched on a real window; {flips} hide/show in 12 idle s; {switching}; "
            f"idle {idle:.1%} of a core over 20 s"
        )
    finally:
        runner.stop()
        for p in pads:
            kill_tree(p)


def check_overlay_interval() -> str:
    """Walking for over a minute, the timer's frame gaps read 16.7 ms in the log's own line (L-general-7840)."""
    import logging

    log = OUT / "overlay-interval.log"
    logging.basicConfig(filename=str(log), level=logging.INFO, force=True)
    from tessellate.core.overlay import win32
    from tessellate.core.overlay.runner import OverlayRunner

    u = user32()
    runner = OverlayRunner(w=win32.load(), on_died=lambda: None, reduced=False)
    try:
        need(runner.start(30), "the overlay did not start")
        runner.show()
        time.sleep(2)
        need(runner.command("come"), "Come here was refused")
        # It follows the pointer: moved side to side, it keeps walking past the log's minute.
        ends = (80, u.GetSystemMetrics(0) - 80)
        for turn in range(30):
            u.SetCursorPos(ends[turn % 2], u.GetSystemMetrics(1) - 80)
            time.sleep(2.5)
    finally:
        runner.stop()
    lines = re.findall(r"overlay: frame interval over (\d+) frame wakes: p50 ([\d.]+) ms, p95 ([\d.]+) ms", log.read_text(errors="replace"))
    need(lines, "no 'overlay: frame interval' line in the log after 75 s of following")
    wakes, p50, p95 = max(lines, key=lambda row: int(row[0]))
    said = f"{wakes} frame wakes, p50 {p50} ms, p95 {p95} ms"
    need(abs(float(p50) - 16.7) <= 1 and float(p95) <= 19.7, said)
    return said


def check_overlay_bubble() -> str:
    """The companion's remark bubble (L-chat-1382): inside the work area, two lines, clicks pass it, gone after its time."""

    from tessellate.core.overlay import bubble, host, win32
    from tessellate.core.overlay.runner import OverlayRunner

    w = win32.load()
    u = user32()
    u.FindWindowW.restype = ctypes.c_void_p
    u.WindowFromPoint.restype = ctypes.c_void_p
    u.WindowFromPoint.argtypes = [ctypes.wintypes.POINT]
    line = "Ring the dentist about the crown before the insurance year ends and ask what it costs, due today."
    runner = OverlayRunner(w=w, on_died=lambda: None, reduced=True)
    try:
        need(runner.start(30), "the overlay did not start")
        runner.show()
        time.sleep(3)
        runner.say(line)
        time.sleep(2)
        mine = u.FindWindowW(host.CLASS_NAME + "Bubble", None)
        need(mine and u.IsWindowVisible(ctypes.c_void_p(mine)), "no bubble window")
        ex = u.GetWindowLongW(ctypes.c_void_p(mine), -20) & 0xFFFFFFFF
        need(ex & 0x20 and ex & 0x80000 and ex & 0x08000000, f"not click-through, layered and no-activate: {ex:#x}")
        left, top, right, bottom = rect_of(mine)
        areas = [m[0] for m in win32.monitors(w)]
        need(any(a[0] <= left and a[1] <= top and right <= a[2] and bottom <= a[3] for a in areas), f"outside the work area {areas}: {(left, top, right, bottom)}")
        under = u.WindowFromPoint(ctypes.wintypes.POINT((left + right) // 2, (top + bottom) // 2))
        need(under != mine, "a click at its middle would hit the bubble")
        shot(f"overlay-bubble-{SCALE_DPI}")
        time.sleep(bubble.seconds(line) + 1)
        need(not u.IsWindowVisible(ctypes.c_void_p(mine)), "still up after its time")
        return f"{right - left}x{bottom - top} at {(left, top)}, system dpi {system_dpi()}; clicks pass; gone after {bubble.seconds(line):.0f} s"
    finally:
        runner.stop()


def check_ollama_warm() -> str:
    """With a real Ollama, the filing model is loaded before the first note, and files it (L-general-757)."""
    home = Path(tempfile.mkdtemp())
    packed = home / "ollama.zip"
    urllib.request.urlretrieve("https://github.com/ollama/ollama/releases/latest/download/ollama-windows-amd64.zip", packed)
    shutil.unpack_archive(packed, home)
    packed.unlink()
    exe_path = next(home.rglob("ollama.exe"))
    env = dict(os.environ, OLLAMA_MODELS=str(home / "models"))
    model, port = "smollm2:135m", 8781

    def loaded() -> list[str]:
        with contextlib.suppress(OSError), urllib.request.urlopen("http://127.0.0.1:11434/api/ps", timeout=5) as r:
            return [m["name"] for m in json.load(r)["models"]]
        return []

    def ollama_up() -> bool:
        with contextlib.suppress(OSError), urllib.request.urlopen("http://127.0.0.1:11434/api/version", timeout=5):
            return True
        return False

    with (OUT / "ollama.log").open("w") as log:
        server = subprocess.Popen([str(exe_path), "serve"], env=env, stdout=log, stderr=log)
        try:
            wait_for(ollama_up, 60, "Ollama answering")
            subprocess.run([str(exe_path), "pull", model], env=env, check=True, capture_output=True, timeout=600)
            need(not loaded(), f"a model was loaded before the app started: {loaded()}")
            data = data_folder(console_view_intro_seen=True, update_choice_made=True, close_to_tray=False)
            began = time.time()
            with driven(data, port) as (_, page, ask):
                warmed = wait_for(loaded, 120, "the filing model loaded with no note written")
                ready = time.time() - began
                began = time.time()
                note = device_day.write(page, ask)
                filed = time.time() - began
                wait_for(lambda: "filing model warmed up" in json.dumps(ask("/logs?limit=500")), 60, "Logs saying the filing model was warmed up")
        finally:
            kill_tree(server)
    return f"real Ollama, {model}: loaded {warmed} {ready:.0f} s after the app started, before any note; the first note ({note['id']}) saved in {filed:.1f} s"


def check_overlay_click() -> str:
    """A click on a clear part of the companion's box reaches the window behind; one on the figure is the figure's (L-general-687)."""
    from tessellate.core.overlay import host, win32
    from tessellate.core.overlay.runner import OverlayRunner

    w = win32.load()
    u = user32()
    u.FindWindowW.restype = u.WindowFromPoint.restype = u.GetForegroundWindow.restype = u.GetAncestor.restype = ctypes.c_void_p
    u.WindowFromPoint.argtypes = [ctypes.wintypes.POINT]
    u.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    u.IsZoomed.argtypes = [ctypes.c_void_p]
    behind = subprocess.Popen(["notepad.exe"])
    other = None
    runner = OverlayRunner(w=w, on_died=lambda: None, reduced=True)
    try:
        wait_for(lambda: windows_of(title="Untitled - Notepad"), 30, "a window to lie behind")
        pad = windows_of(title="Untitled - Notepad")[0][0]
        u.ShowWindow(pad, 3)
        need(runner.start(30), "the overlay did not start")
        runner.show()
        time.sleep(5)
        mine = u.FindWindowW(host.CLASS_NAME, None)
        need(mine, "no overlay window")
        box = rect_of(mine)
        up = grab(box)
        runner.hide()
        time.sleep(1)
        bare = grab(box)
        runner.show()
        time.sleep(2)
        wide, tall = up.size

        def drawn(x: int, y: int) -> bool:
            return max(abs(a - b) for a, b in zip(up.getpixel((x, y)), bare.getpixel((x, y)), strict=True)) > 40

        def all_of(x: int, y: int, want: bool) -> bool:
            return all(drawn(x + dx, y + dy) == want for dx in (-4, 0, 4) for dy in (-4, 0, 4))

        spots = [(x, y) for y in range(4, tall - 4, 3) for x in range(4, wide - 4, 3)]
        clear = next(((box[0] + x, box[1] + y) for x, y in spots if all_of(x, y, False)), None)
        solid = next(((box[0] + x, box[1] + y) for x, y in sorted(spots, key=lambda p: abs(p[0] - wide // 2) + abs(p[1] - tall // 2)) if all_of(x, y, True)), None)
        need(clear and solid, f"no clear and solid spot in {wide}x{tall}: {clear}, {solid}")

        def under(spot: tuple[int, int]) -> int | None:
            return u.GetAncestor(u.WindowFromPoint(ctypes.wintypes.POINT(*spot)), 2)

        need(under(solid) == mine, f"a click on the figure at {solid} would go past it")
        need(under(clear) == pad, f"a click at the clear {clear} would not reach the window behind")
        # A second window in a corner takes the keyboard, then the clear spot is clicked for real.
        other = subprocess.Popen(["notepad.exe"])
        small = wait_for(lambda: [x for x in windows_of(title="Untitled - Notepad") if x[0] != pad], 30, "a second window")[0][0]
        u.MoveWindow(small, 0, 0, 240, 180, True)
        time.sleep(1)
        need(u.GetForegroundWindow() != pad, "the window behind already had the keyboard")
        click(*clear)
        time.sleep(1)
        need(u.GetForegroundWindow() == pad, "the window behind did not take the real click")
        shot("overlay-click")
        return f"box {wide}x{tall}: a real click at the clear {clear} went to the window behind; {solid} on the figure is the figure's"
    finally:
        runner.stop()
        for p in (behind, other):
            if p:
                kill_tree(p)


def rects_while(hwnd: int, act, seconds: float = 2.0) -> list[tuple[int, int, int, int]]:  # noqa: ANN001
    """Every different place the window was in while `act` ran and for `seconds` after, in order."""
    seen = [rect_of(hwnd)]
    over = threading.Event()

    def watch() -> None:
        while not over.is_set():
            here = rect_of(hwnd)
            if here != seen[-1]:
                seen.append(here)
            time.sleep(0.002)

    watcher = threading.Thread(target=watch)
    watcher.start()
    try:
        act()
        time.sleep(seconds)
    finally:
        over.set()
        watcher.join()
    return seen


def check_rates() -> str:
    """Update rates reads the European Central Bank's real file: its day, and each rate as the file gives it (L-general-3780)."""
    with served(fresh(), 8791, "rates") as ask:
        said = ask("/utilities/rates/update", {})
        held = ask("/utilities/rates")
    with urllib.request.urlopen("https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml", timeout=30) as r:
        page = r.read().decode()
    day = re.search(r"time=['\"]([0-9-]+)", page)[1]
    euro = {code: float(rate) for code, rate in re.findall(r"currency=['\"]([A-Z]{3})['\"] rate=['\"]([0-9.]+)", page)}
    bank = held["bank"]
    need(bank and bank["date"] == day, f"the app holds {bank}, the bank's file is from {day}; it said {said}")
    codes = [c for c in bank["codes"] if c != "USD"]
    want = {c: (1.0 if c == "EUR" else euro[c]) / euro["USD"] for c in codes}
    off = {c: (held["rates"][c], round(want[c], 6)) for c in codes if abs(held["rates"][c] / want[c] - 1) > 0.005}
    need(not off, f"rates that differ from the bank's file: {off}")
    return f"{len(codes)} rates from the bank's file of {day}, each within 0.5% of it; the app said {said.get('message', said)!r}"


def check_fullscreen() -> str:
    """Full screen and back on a real WinForms window: a maximised window stays maximised, a small one keeps its place."""
    import webview

    from tessellate.core import window_fit

    result: dict = {}
    window = webview.create_window("Fit check", html="<p>fit</p>", width=1000, height=700)

    def run() -> None:
        try:
            time.sleep(3)
            u = user32()
            hwnd = windows_of(title="Fit check")[0][0]
            toggle = window_fit.fullscreen_toggle(window)
            for name, maximise in (("maximised", True), ("small", False)):
                u.ShowWindow(hwnd, 9)
                time.sleep(1)
                small = rect_of(hwnd)
                if maximise:
                    u.ShowWindow(hwnd, 3)
                    time.sleep(1)
                before = rect_of(hwnd)
                way_in = rects_while(hwnd, toggle)
                full = rect_of(hwnd)
                shot(f"fullscreen-{name}-{system_dpi()}")
                way_back = rects_while(hwnd, toggle)
                zoomed = bool(u.IsZoomed(hwnd))
                u.ShowWindow(hwnd, 9)  # the title bar's restore
                time.sleep(1)
                result[name] = (before, full, way_in, way_back, zoomed, small, rect_of(hwnd))
        except Exception as exc:  # noqa: BLE001 - reported below
            result["error"] = repr(exc)
        finally:
            window.destroy()

    webview.start(run)
    need("error" not in result and len(result) == 2, f"{result}")
    for name, (before, full, way_in, way_back, zoomed, small, restored) in result.items():
        need(full != before, f"{name}: full screen did not change the window")
        need(way_in == [before, full], f"{name}: entering full screen went through {way_in}, more than one move")
        need(way_back == [full, before], f"{name}: leaving full screen went through {way_back}, a second jump")
        need(zoomed == (name == "maximised"), f"{name}: maximised reads {zoomed}")
        need(restored == small, f"{name}: restore gave {restored}, the window before was {small}")
    return f"at {system_dpi()} dpi, one move each way: {({k: v[:2] for k, v in result.items()})}"


def check_tray_maximised() -> str:
    """A maximised window closed to the tray, or minimised, comes back maximised when the app is opened again (L-general-3530)."""
    port = 8780
    data = data_folder(close_to_tray=True, console_view_intro_seen=True, update_choice_made=True)
    u = user32()
    with driven(data, port) as (window, _, _ask):
        hwnd = window[0]
        u.ShowWindow(hwnd, 3)
        time.sleep(2)
        full = rect_of(hwnd)
        venv = ROOT / ".venv" / "Scripts" / "python.exe"
        python = str(venv if venv.exists() else sys.executable)
        env = dict(os.environ, TESSELLATE_DATA_DIR=str(data), TESSELLATE_PORT=str(port), PYTHONPATH=str(ROOT / "src"))
        for how, put_away in (("closed to the tray", lambda: u.PostMessageW(hwnd, 0x0010, 0, 0)), ("minimised", lambda: u.ShowWindow(hwnd, 6))):
            put_away()
            wait_for(lambda: not u.IsWindowVisible(hwnd) or u.IsIconic(hwnd), 15, f"the window {how}")
            time.sleep(2)
            subprocess.run([python, "-m", "tessellate", "--desktop"], cwd=ROOT, env=env, capture_output=True, timeout=90)
            wait_for(lambda: u.IsWindowVisible(hwnd) and not u.IsIconic(hwnd), 30, f"opening again after it was {how}")
            time.sleep(2)
            need(u.IsZoomed(hwnd) and rect_of(hwnd) == full, f"{how}, then opened: {rect_of(hwnd)}, maximised {bool(u.IsZoomed(hwnd))}, was {full}")
    return f"closed to the tray and minimised, each opened again maximised at {full}"


# ---- launchers, Windows and macOS --------------------------------------------


def launch(args: list[str], name: str, timeout: int = 600, keys: str | None = None) -> str:
    env = dict(os.environ, TESSELLATE_DATA_DIR=tempfile.mkdtemp())
    cmd = ["cmd", "/c", *args] if WINDOWS else ["bash", *args]
    done = subprocess.run(
        cmd, cwd=ROOT, env=env, capture_output=True, text=True, errors="replace", timeout=timeout, input=keys or ""
    )
    text = done.stdout + done.stderr
    (OUT / f"{name}.log").write_text(text, encoding="utf-8")
    need(done.returncode == 0, f"{args} exited {done.returncode}: {text[-600:]}")
    need("is not recognized" not in text and "command not found" not in text, f"{args} ran a missing command: {text[-600:]}")
    return text


ESC = "\x1b"


def mark_lines() -> list[tuple[str, int, str]]:
    """Every line of every .bat that prints a `[!]` mark, as (file, line number, line)."""
    return [
        (bat.name, n, line)
        for bat in sorted(ROOT.glob("*.bat"))
        for n, line in enumerate(bat.read_text(encoding="utf-8").splitlines(), 1)
        if re.search(r"\[\^*!\]", line) and not line.lstrip().lower().startswith("rem")
    ]


def check_bat_marks() -> str:
    """Each `[!]` line, run by real cmd with delayed expansion, prints its mark and all of its words."""
    lines = mark_lines()
    need(lines, "no [!] line was found")
    bad = []
    for name, n, line in lines:
        stored = 'set "MM_ROW_MARK=' in line
        net = "0" if '=="0"' in line else "1"
        script = ["@echo off", "setlocal EnableDelayedExpansion", f'set "ESC={ESC}"', 'set "MM_PORT=8000"', f'set "MM_PIP_NET={net}"']
        if "errorlevel 1" in line:
            script.append("cmd /c exit 1")
        script.append(line)
        if stored:
            script.append("echo !MM_ROW_MARK!X")
        probe = Path(tempfile.mkdtemp()) / "probe.bat"
        probe.write_bytes(("\r\n".join(script) + "\r\n").encode("utf-8"))
        # "warn" is what the `if /i "%~1"=="warn"` line is called with.
        got = subprocess.run(["cmd", "/c", str(probe), "warn"], capture_output=True, timeout=60).stdout
        words = "X" if stored else line.split("[0m ", 1)[1].replace("!MM_PORT!", "8000")
        lead = "  " if stored else " "  # `echo` takes one of the two spaces as its separator
        want = f"{lead}{ESC}[1;33m[!]{ESC}[0m {words}\r\n".encode()
        say(f"{name}:{n} {got!r}")
        if got != want:
            bad.append(f"{name}:{n} printed {got!r}, not {want!r}")
    (OUT / "bat-marks.txt").write_text("\n".join(bad) or f"{len(lines)} lines right", encoding="utf-8")
    need(not bad, f"{len(bad)} of {len(lines)} lines lose text: {bad[:2]}")
    return f"{len(lines)} lines print their mark and every word"


def desktop_folder() -> Path:
    if WINDOWS:
        ask = ["powershell", "-NoProfile", "-Command", "[Environment]::GetFolderPath('Desktop')"]
        return Path(subprocess.run(ask, capture_output=True, text=True).stdout.strip())
    return Path.home() / "Desktop"


def says(text: str, words: str, what: str) -> None:
    need(words in text, f"{what} does not say {words!r}: {text[-600:]}")


def check_launchers() -> str:
    """Each launcher by the words it prints and what it leaves on the disk, not by its exit code alone."""
    ext = "bat" if WINDOWS else "sh"
    start, uninstall = (f".\\start.{ext}", f".\\uninstall.{ext}") if WINDOWS else (f"./start.{ext}", f"./uninstall.{ext}")
    desktop = desktop_folder()
    desktop.mkdir(exist_ok=True)
    helped = launch([start, "--help"], "start-help")
    for flag in ("--doctor", "--shortcut", "--reinstall"):
        says(helped, flag, "start --help")
    for name, args in (("start-doctor", [start, "--doctor"]), ("doctor", [f".\\doctor.{ext}" if WINDOWS else f"./doctor.{ext}"])):
        table = launch(args, name)
        for row in ("Python", "Port"):
            says(table, row, name)
    before = set(desktop.iterdir())
    made = launch([start, "--shortcut"], "start-shortcut")
    says(made, "[done]", "start --shortcut")
    new = sorted(p.name for p in set(desktop.iterdir()) - before if not p.name.startswith("."))  # Finder writes .DS_Store
    say(f"the shortcut left on the Desktop: {new}")
    need(new, "start --shortcut said done and nothing new is on the Desktop")
    dry = launch([uninstall, "--dry-run", "--shortcuts"], "uninstall-dry-run")
    says(dry.lower(), "dry run", "the dry run")
    for name in new:
        says(dry, str(desktop / name), "uninstall --dry-run --shortcuts")
        need((desktop / name).exists(), f"the dry run removed {name}")
    need((ROOT / "pyproject.toml").exists() and (ROOT / "src").is_dir(), "the dry run removed something")
    if WINDOWS:
        kept = launch([".\\reinstall.bat"], "reinstall-no", keys="N\r\n")
        says(kept, "Nothing changed.", "reinstall.bat answered N")
        need("Removing" not in kept, "reinstall.bat answered N and went on")
        menu = launch([".\\tools.bat"], "tools-menu", keys="7Q")
        says(menu, "Tessellate tools", "tools.bat")
        version = (ROOT / "src" / "tessellate" / "__init__.py").read_text(encoding="utf-8").split('__version__ = "')[1].split('"')[0]
        says(menu, version, "tools.bat choice 7")
    return f"each said what it did; --shortcut left {new} and the dry run names it"


def port_processes_gone(port: int) -> None:
    """End whatever still serves `port`: a restart leaves a process this script never started."""
    if WINDOWS:
        script = f"Get-NetTCPConnection -LocalPort {port} -State Listen | ForEach-Object {{ taskkill /F /T /PID $_.OwningProcess }}"
        subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True)
    else:
        subprocess.run(["bash", "-c", f"lsof -ti tcp:{port} | xargs kill -9"], capture_output=True)


def check_start_and_restart() -> str:
    """A fresh checkout: the launcher builds .venv and serves, then "Restart now" brings a new copy up."""
    data = tempfile.mkdtemp()
    env = dict(os.environ, TESSELLATE_DATA_DIR=data)
    cmd = ["cmd", "/c", ".\\start.bat", "--no-browser"] if WINDOWS else ["bash", "./start.sh", "--no-browser"]
    with (OUT / "start-full.log").open("w") as log:
        proc = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=log, stderr=log, stdin=subprocess.DEVNULL)
        try:
            wait_for(lambda: health(8000), 900, "the launcher's server answering on 8000")
            base = "http://127.0.0.1:8000"
            body = json.dumps({"password": "testpassword123"}).encode()
            setup = urllib.request.Request(base + "/auth/setup", data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(setup, timeout=60) as reply:
                token = json.load(reply)["token"]
            restart = urllib.request.Request(base + "/system/restart", data=b"{}", method="POST", headers={"X-Auth-Token": token})
            with urllib.request.urlopen(restart, timeout=60) as reply:
                say(f"restart: {reply.read()[:200]}")
            wait_for(lambda: not health(8000), 60, "the old copy leaving")
            wait_for(lambda: health(8000), 180, "the new copy answering")
            version = subprocess.run(
                [str(ROOT / ".venv" / ("Scripts/python.exe" if WINDOWS else "bin/python")), "--version"], capture_output=True, text=True
            ).stdout.strip()
            return f"the launcher built .venv ({version}) and served; Restart now stopped it and a new copy answered"
        finally:
            (OUT / "start-full-app.log").write_text(logs_of(Path(data)), encoding="utf-8")
            port_processes_gone(8000)
            kill_tree(proc)


def check_start_tab() -> str:
    """start.bat with nothing after it: its own browser tab opens on the app, at the first start and at the next."""
    data = tempfile.mkdtemp()
    said = []
    for turn in ("first", "next"):
        with (OUT / f"start-tab-{turn}.log").open("w") as log:
            env = dict(os.environ, TESSELLATE_DATA_DIR=data)
            before, began = {w[0] for w in windows_of()}, time.time()

            def opened(before=before) -> list:  # noqa: ANN001 - the windows of whichever browser this PC prefers
                return [w for w in windows_of() if w[0] not in before and class_of(w[0]) in ("Chrome_WidgetWin_1", "MozillaWindowClass")]

            proc = subprocess.Popen(["cmd", "/c", ".\\start.bat"], cwd=ROOT, env=env, stdout=log, stderr=log, stdin=subprocess.DEVNULL)
            try:
                wait_for(lambda: health(8000), 900, "the launcher's server answering on 8000")
                served = time.time() - began
                try:
                    # The page's own scripts asked for, not the window's title: a browser's first run leaves that empty.
                    drawn = lambda: '"GET /js/' in (OUT / f"start-tab-{turn}.log").read_text(errors="replace")  # noqa: E731, B023
                    tab = wait_for(lambda: drawn() and opened(), 60, "a browser window with the app in it")[0]
                except AssertionError as error:
                    raise AssertionError(f"{error}; new windows: {[(w[2], class_of(w[0])) for w in windows_of() if w[0] not in before]}") from None
                said.append(f"{turn} start: server {served:.1f} s, its tab {time.time() - began:.1f} s ({tab[2]!r})")
                time.sleep(4)
                shot(f"start-tab-{turn}")
            finally:
                port_processes_gone(8000)
                kill_tree(proc)
                for left in {w[1] for w in opened()}:
                    subprocess.run(["taskkill", "/T", "/F", "/PID", str(left)], capture_output=True)
                time.sleep(3)
    return "; ".join(said)


def check_start_desktop() -> str:
    """start-desktop.bat on the .venv the launcher built: the window opens and drags."""
    data = Path(tempfile.mkdtemp())
    env = dict(os.environ, TESSELLATE_DATA_DIR=str(data))
    with (OUT / "start-desktop.log").open("w") as log:
        proc = subprocess.Popen(["cmd", "/c", ".\\start-desktop.bat"], cwd=ROOT, env=env, stdout=log, stderr=log, stdin=subprocess.DEVNULL)
        try:
            main = wait_for(
                lambda: [w for w in windows_of(title="Tessellate") if w[3][2] - w[3][0] > 600], 900, "a main window titled Tessellate"
            )[0]
            time.sleep(15)
            shot("start-desktop")
            profile = sorted(p.name for p in data.iterdir())
            (OUT / "data-folder.txt").write_text("\n".join(profile), encoding="utf-8")
            return f"window {main[3]}; data folder holds {profile}"
        finally:
            (OUT / "start-desktop-app.log").write_text(logs_of(data), encoding="utf-8")
            kill_tree(proc)
            for w in windows_of(title="Tessellate"):
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(w[1])], capture_output=True)


def git(folder: Path, *args: str) -> None:
    who = ["-c", "user.name=check", "-c", "user.email=check@localhost"]
    done = subprocess.run(["git", "-C", str(folder), *who, *args], capture_output=True, text=True)
    need(done.returncode == 0, f"git {args[0]}: {done.stderr.strip()[-300:]}")


def last_change(box: tuple[int, int, int, int], began: float, seconds: float = 12) -> float:
    """When the window's picture last changed by more than a caret or a spinner, in seconds since `began`."""
    from PIL import ImageChops, ImageStat

    before, at, end = grab(box), time.time(), time.time() + seconds
    while time.time() < end:
        time.sleep(0.2)
        now = grab(box)
        if ImageStat.Stat(ImageChops.difference(before.convert("L"), now.convert("L"))).mean[0] > 0.5:
            before, at = now, time.time()
    return at - began


def timed_start(app: Path, data: Path, name: str) -> list[tuple[float, str]]:
    """start-desktop.bat from nothing to the drawn page: every line it says and what is seen, with the seconds since the start."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("MM_")}
    env |= {"TESSELLATE_DATA_DIR": str(data), "PYTHONUNBUFFERED": "1"}
    began, seen = time.time(), []
    proc = subprocess.Popen(["cmd", "/c", ".\\start-desktop.bat"], cwd=app, env=env, text=True, errors="replace",
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)  # fmt: skip

    def read() -> None:
        for line in proc.stdout:
            seen.append((time.time() - began, line.strip()))

    threading.Thread(target=read, daemon=True).start()

    def first(what, words: str) -> object:  # noqa: ANN001
        got = wait_for(what, 900, words)
        seen.append((time.time() - began, f"SEEN {words}"))
        return got

    try:
        first(splash_pids, "the splash")
        window = first(main_window, "the app's window")[0]
        first(lambda: health(8000), "the server's answer")
        seen.append((last_change(window[3], began), "SEEN the drawn page"))
        shot(f"startup-{name}")
        return sorted(line for line in seen if line[1])
    finally:
        end_app(8000)
        kill_tree(proc)
        time.sleep(3)


def check_startup_times() -> str:
    """The first start after an update, step by step, beside a start with nothing to update (L-general-8502).

    A copy of this checkout follows a local "GitHub", so the pull is real and the network's part is only pip's own.
    """
    base = Path(tempfile.mkdtemp())
    origin, app, data = base / "origin", base / "app", data_folder(console_view_intro_seen=True, show_console_on_startup=False, update_choice_made=True, auto_update_enabled=True)
    git(ROOT, "clone", "-q", str(ROOT), str(origin))
    git(origin, "checkout", "-q", "-B", "main")
    git(base, "clone", "-q", str(origin), str(app))
    report, totals = [], []
    for name, touched in (("first", None), ("plain", None), ("update", "README.md"), ("update-requirements", "requirements.txt")):
        if touched:
            with (origin / touched).open("a", encoding="utf-8") as f:
                f.write("\n# a line the update brings\n")
            git(origin, "commit", "-q", "-am", "an update")
        lines = timed_start(app, data, name)
        report += [f"== {name}", *(f"{at:7.1f} {text}" for at, text in lines)]
        (OUT / "startup-times.txt").write_text("\n".join(report), encoding="utf-8")
        totals.append(f"{name} " + ", ".join(f"{text[9:]} {at:.1f} s" for at, text in lines if text.startswith("SEEN ")))
        if touched:
            need((app / touched).read_text(encoding="utf-8").count("the update brings"), f"the start did not pull {touched}")
    for log in (data / "logs").glob("launcher-*.log"):
        shutil.copy(log, OUT / f"startup-{log.name}")
    return "; ".join(totals)


# ---- the installer button on Linux (needs github.com, which the build box is refused) ----


def check_searxng_install() -> str:
    """The page's own Install button, with Docker not usable by the app, then a web question answered with a source.

    The archive comes from github.com. A `docker` that fails stands first on PATH, so the app takes the from-source install.
    """
    from playwright.sync_api import sync_playwright

    data = Path(tempfile.mkdtemp())
    no_docker = Path(tempfile.mkdtemp())
    (no_docker / "docker").write_text("#!/bin/sh\nexit 1\n")
    (no_docker / "docker").chmod(0o755)
    path = f"{no_docker}{os.pathsep}{os.environ['PATH']}"
    env = dict(os.environ, TESSELLATE_DATA_DIR=str(data), PYTHONPATH=str(ROOT / "src"), PATH=path)
    cmd = [sys.executable, "-m", "uvicorn", "tessellate.api.app:create_app", "--factory", "--port", "8773"]
    base = "http://127.0.0.1:8773"
    with (OUT / "searxng-server.log").open("w") as log:
        proc = subprocess.Popen(cmd, env=env, cwd=ROOT, stdout=log, stderr=log)
        try:
            wait_for(lambda: health(8773), 90, "the server answering /health")
            with sync_playwright() as play:
                browser = play.chromium.launch()
                page = returning_page(browser)
                try:
                    return press_install(page, base)
                finally:
                    page.screenshot(path=str(OUT / "searxng-page.png"))
                    browser.close()
        finally:
            kill_tree(proc)


def press_install(page, base: str) -> str:  # noqa: ANN001
    body = json.dumps({"password": "testpassword123"}).encode()
    setup = urllib.request.Request(base + "/auth/setup", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(setup, timeout=60) as reply:
        token = json.load(reply)["token"]
    put = urllib.request.Request(
        base + "/preferences",
        data=json.dumps({"web_search_enabled": True}).encode(),
        method="PUT",
        headers={"Content-Type": "application/json", "X-Auth-Token": token},
    )
    urllib.request.urlopen(put, timeout=60).close()
    page.goto(base, wait_until="domcontentloaded")
    page.fill("#lock-password", "testpassword123")
    page.click("#lock-submit")
    page.wait_for_timeout(3000)
    open_settings(page, "websearch", "Your SearXNG instance")
    button = page.locator("#searxng-start")
    button.wait_for(state="visible", timeout=60_000)
    # Off until the first status answer has named it Install or Start.
    page.wait_for_function("!document.querySelector('#searxng-start').disabled", timeout=60_000)
    words = button.inner_text().strip()
    need("Install" in words, f"the button says {words!r}, not Install: is SearXNG already there?")
    say(f"host state: {page.inner_text('#searxng-host-state')!r}, backend: {page.inner_text('#searxng-backend')!r}")
    button.click()

    def installed() -> bool:
        now = page.evaluate("apiJson('/websearch/searxng/status', {silent: true}).catch(() => ({}))")
        need(not now.get("install_error"), f"install failed: {now.get('install_error')}")
        if now.get("responding"):
            need(now["backend"] != "docker" and not now["docker"], f"Docker did it: {now['backend']}")
            (OUT / "searxng-status.json").write_text(json.dumps(now, indent=2), encoding="utf-8")
            return True
        return False

    wait_for(installed, 900, "SearXNG answering after Install")
    page.keyboard.press("Escape")
    page.evaluate("switchTab('chat')")
    page.click("#web-search-toggle")
    page.locator("#web-query").wait_for(state="visible", timeout=30_000)
    # A public engine can refuse one query from a runner's address; another question, not a weaker pass.
    for query in ("Python programming language", "Wikipedia tessellation", "Ubuntu release notes"):
        page.fill("#web-query", query)
        with page.expect_response(lambda r: "/websearch?q=" in r.url, timeout=120_000) as asked:
            page.press("#web-query", "Enter")
        answer = asked.value.json()
        (OUT / "searxng-answer.json").write_text(json.dumps(answer, indent=2), encoding="utf-8")
        need(answer.get("provider") == "searxng", f"answered by {answer.get('provider')!r}, not the installed SearXNG")
        if not answer.get("results"):
            say(f"no results for {query!r}")
            continue
        title = page.locator("#web-results .web-result-title").first
        title.wait_for(state="visible", timeout=30_000)
        source = title.get_attribute("data-url") or ""
        need(source.startswith("http"), f"the first result has no source address: {source!r}")
        return f"Install pressed in the page, no Docker; {query!r} answered by SearXNG, first source {source}"
    raise AssertionError("SearXNG installed and answered no question with a result")


@functools.cache
def reliability_tree() -> Path:
    """The reliability work before it lands: `RELIABLE_REF`'s tree in a folder of its own, this run's kill points beside it."""
    ref = os.environ.get("RELIABLE_REF", "claude/w-reliable3-1226")
    tree = Path(tempfile.mkdtemp()) / "reliable"
    subprocess.run(["git", "fetch", "-q", "--depth=1", "origin", ref], cwd=ROOT, check=True)
    subprocess.run(["git", "worktree", "add", "-q", "--detach", str(tree), "FETCH_HEAD"], cwd=ROOT, check=True)
    for name in ("kill_points_windows.py", "bad_days.py", "bad_days_browser.js", "small_disk.py", "no_message_box.py"):
        shutil.copy(ROOT / "scripts" / name, tree / "scripts")
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pytest"], check=True)
    return tree


def script_check(command: list[str], name: str) -> str:
    """One bad-day run in that tree, its whole output kept beside the report."""
    tree = reliability_tree()
    log = OUT / f"{name}.log"
    #: Straight to the file: a run stopped by its limit still leaves what it said, the stuck test's stack included.
    with log.open("wb") as out:
        done = subprocess.run(command, cwd=tree, stdout=out, stderr=subprocess.STDOUT, timeout=1200, check=False,
                              env={**os.environ, "PYTHONPATH": os.pathsep.join([str(tree / "src"), str(tree / "scripts")]), "PYTHON": sys.executable, "PYTHONUTF8": "1",
                                   "PYTHONUNBUFFERED": "1", "NODE_PATH": str(tree / "node_modules")})
    said = log.read_text(encoding="utf-8", errors="replace").strip()
    say(said[-4000:])
    need(done.returncode == 0, f"{name} ended {done.returncode}: {said[-600:]}")
    #: A day whose small disk would not mount checked nothing, and ends 0 all the same.
    left_out = [line.strip() for line in said.splitlines() if "skipped:" in line]
    need(not left_out, f"{name} left a day out: {'; '.join(left_out)}")
    return said.splitlines()[-1] if said else f"{name} passed"


def check_reliable_lock() -> str:
    """Two copies' save lock, the start check and a backup from a newer version, on this system's own files."""
    tests = [f"tests/test_{n}.py" for n in ("save_lock_two_copies_1226", "start_check_1222", "newer_backup_1227")]
    return script_check([sys.executable, "-m", "pytest", "-v", "-p", "no:cacheprovider", "-p", "no_message_box", "-o", "faulthandler_timeout=120", *tests], "reliable-lock")


def check_reliable_days() -> str:
    """Every bad day, the small disks made by `small_disk.py`. Windows has no SIGKILL: ending a process is the same call as SIGTERM."""
    shim = ("import runpy, signal, sys; signal.SIGKILL = getattr(signal, 'SIGKILL', signal.SIGTERM); "
            "sys.path.insert(0, 'scripts'); sys.argv[0] = 'scripts/bad_days.py'; runpy.run_path(sys.argv[0], run_name='__main__')")
    return script_check([sys.executable, "-c", shim, "full_disk", "read_only", "two_copies", "held_by_another", "torn_files", "clock_and_zone"], "reliable-days")


def check_reliable_kills() -> str:
    return script_check([sys.executable, "scripts/kill_points_windows.py"], "reliable-kills")


def check_reliable_browser() -> str:
    """All the days of `bad_days_browser.js`, in Chromium."""
    tree = reliability_tree()
    for command in (["npm", "install", "--no-save", "--no-package-lock", "playwright"], ["npx", "playwright", "install", "chromium"]):
        subprocess.run([shutil.which(command[0]), *command[1:]], cwd=tree, check=True)
    return script_check([shutil.which("node"), "scripts/bad_days_browser.js"], "reliable-browser")


def trace_summary(events: list[dict], top: int = 10) -> str:
    """The renderer main thread's costliest trace events by self time, in ms."""
    mains = {(e["pid"], e["tid"]) for e in events if e.get("name") == "thread_name" and e["args"].get("name") == "CrRendererMain"}
    spans = sorted((e for e in events if e.get("ph") == "X" and (e["pid"], e["tid"]) in mains), key=lambda e: (e["pid"], e["tid"], e["ts"], -e.get("dur", 0)))
    spent: collections.Counter = collections.Counter()
    stack: list[tuple[tuple, float, str]] = []
    for e in spans:
        thread = (e["pid"], e["tid"])
        while stack and (stack[-1][0] != thread or stack[-1][1] <= e["ts"]):
            stack.pop()
        ms = e.get("tdur", e.get("dur", 0)) / 1000
        if stack:
            spent[stack[-1][2]] -= ms
        spent[e["name"]] += ms
        stack.append((thread, e["ts"] + e.get("dur", 0), e["name"]))
    return ", ".join(f"{name} {ms:.0f}" for name, ms in spent.most_common(top))


def check_map_zoom() -> str:
    """A two-sided 500-topic mind map's pan and zoom frames in Chromium on this system (L-mindmap-11350)."""
    node_dir = Path(tempfile.mkdtemp())
    for command in (["npm", "install", "--no-save", "--no-package-lock", "playwright"], ["npx", "playwright", "install", "chromium"]):
        subprocess.run([shutil.which(command[0]), *command[1:]], cwd=node_dir, check=True)
    port, data = 8786, data_folder()
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), TESSELLATE_DATA_DIR=str(data), TESSELLATE_NO_AUTO_INSTALL="1", HF_HUB_OFFLINE="1")
    log = OUT / "map-zoom.log"
    with (OUT / "map-zoom-server.log").open("w") as served:
        app = subprocess.Popen([sys.executable, "-m", "uvicorn", "tessellate.api.app:create_app", "--factory", "--port", str(port)],
                               cwd=ROOT, env=env, stdout=served, stderr=served)
        try:
            wait_for(lambda: health(port), 90, "the server answering /health")
            with log.open("wb") as out:
                subprocess.run([shutil.which("node"), "scratchpad/ui-sweeps/mapperf.js"], cwd=ROOT, stdout=out, stderr=subprocess.STDOUT, timeout=1200, check=False,
                               env=dict(env, BASE=f"http://127.0.0.1:{port}", SIZES="500", HALF="1", STEPS="1", NODE_PATH=str(node_dir / "node_modules"),
                                        SCRATCH=str(node_dir)))
            #: A second open under a timeline trace (which slows it, so not the measured one): where the time goes here.
            trace = OUT / "map-open-trace.json"
            with (OUT / "map-open-trace.log").open("wb") as out:
                subprocess.run([shutil.which("node"), "scratchpad/ui-sweeps/mapperf.js"], cwd=ROOT, stdout=out, stderr=subprocess.STDOUT, timeout=1200, check=False,
                               env=dict(env, BASE=f"http://127.0.0.1:{port}", SIZES="500", HALF="1", STEPS="1", TRACE_OF="open", PAN_TRACE=str(trace),
                                        NODE_PATH=str(node_dir / "node_modules"), SCRATCH=str(node_dir)))
        finally:
            app.kill()
    if trace.exists():
        say("open, main-thread self time: " + trace_summary(json.loads(trace.read_text(encoding="utf-8"))["traceEvents"]))
    said = log.read_text(encoding="utf-8", errors="replace")
    say(said[-4000:])
    frames = [line for line in said.splitlines() if "zoom med/worst" in line or line.strip().startswith("500 |")]
    need("checks passed" in said and frames, f"mapperf did not finish: {said[-600:]}")
    return f"measured: {frames[-1].strip()}; {said.strip().splitlines()[-1]}"


def main() -> int:
    global OUT
    # A runner's console is cp1252: one Greek letter in a result line ended the run with the check unreported.
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="out")
    parser.add_argument("checks", nargs="+")
    args = parser.parse_args()
    OUT = Path(args.out).resolve()
    OUT.mkdir(parents=True, exist_ok=True)
    failed = 0
    for name in args.checks:
        say(f"== {name}")
        FOLDERS.clear()
        began = time.time()
        try:
            line = f"PASS {name}: {globals()['check_' + name.replace('-', '_')]()}"
        except Exception as exc:  # noqa: BLE001 - every check reports, then the next runs
            traceback.print_exc()
            shot(f"fail-{name}")
            try:
                explain(name)
            except Exception:  # noqa: BLE001 - the report must not hide the failure it is about
                traceback.print_exc()
            if WINDOWS:
                end_app(8000)
            line = f"FAIL {name}: {type(exc).__name__}: {exc}"
            failed += 1
        say(line)
        say(f"{name} took {time.time() - began:.0f} s")
        for target in (OUT / "results.md", os.environ.get("GITHUB_STEP_SUMMARY")):
            if target:
                with open(target, "a", encoding="utf-8") as f:
                    f.write(f"- {line}\n")
    (OUT / "done.json").write_text(json.dumps({"failed": failed}), encoding="utf-8")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
