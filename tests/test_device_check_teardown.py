"""The restart checks' 1411 finder (packaging/device_check.py) goes red on the line Chromium prints (L-world-class-962)."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("device_check", ROOT / "packaging" / "device_check.py")
device_check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(device_check)

LINE = "[1226/000000.000:ERROR:window_impl.cc(124)] Failed to unregister class Chrome_WidgetWin_0. Error = 1411"


def test_the_1411_line_and_a_traceback_are_found_and_named():
    found = device_check.teardown_errors({"stderr": f"started\n{LINE}\n", "app": "Traceback (most recent call last):"})
    assert found == [f"stderr: {LINE}", "app: Traceback (most recent call last):"]


def test_a_quiet_run_and_a_time_that_reads_1411_are_not():
    assert device_check.teardown_errors({"stderr": "14:11:00 started on port 1411\n"}) == []


def test_a_line_written_to_fd_2_reaches_the_file_the_checks_read(tmp_path, monkeypatch):
    monkeypatch.setattr(device_check, "OUT", tmp_path)
    device_check.prove_1411_is_seen()  # raises when the planted line is not in what was captured
    assert (tmp_path / "planted-stderr.log").stat().st_size > 0


def test_do_not_disturb_is_pressed_once_however_many_checks_want_banners(monkeypatch):
    """The button turns it over: a second check's press put it on again and hid every banner after it."""
    pressed = []
    monkeypatch.setattr(device_check, "notification_centre", lambda: None)
    monkeypatch.setattr(device_check, "shot", lambda name: None)
    monkeypatch.setattr(device_check, "toast_press", lambda name, seconds: pressed.append(name) or "pressed")
    device_check.banners_on.cache_clear()
    assert [device_check.banners_on(), device_check.banners_on()] == ["pressed", "pressed"]
    device_check.banners_on.cache_clear()
    assert pressed == ["Do not disturb"]


def test_the_trace_summary_counts_a_nested_events_time_once_for_the_main_thread():
    main = {"name": "thread_name", "pid": 1, "tid": 2, "args": {"name": "CrRendererMain"}}
    task = {"name": "RunTask", "ph": "X", "pid": 1, "tid": 2, "ts": 0, "dur": 10000}
    style = {"name": "recalcStyle", "ph": "X", "pid": 1, "tid": 2, "ts": 100, "dur": 4000}
    other = {"name": "Paint", "ph": "X", "pid": 1, "tid": 3, "ts": 100, "dur": 9000}
    assert device_check.trace_summary([main, task, style, other]) == "RunTask 6, recalcStyle 4"


def test_a_drive_takes_the_main_window_not_a_small_one_beside_it():
    """The quick capture window can reach the server first: the check then waited a minute for a lock screen there."""
    ours = device_check.is_app_page
    assert ours("http://127.0.0.1:8790/", 8790) and ours("http://127.0.0.1:8790/?design=now#notes", 8790)
    assert not ours("http://127.0.0.1:8790/capture.html?window=1", 8790)
    assert not ours("http://127.0.0.1:8790/desktop-companion.html", 8790)
    assert not ours("http://127.0.0.1:8791/", 8790) and not ours("about:blank", 8790)
