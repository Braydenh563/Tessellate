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
