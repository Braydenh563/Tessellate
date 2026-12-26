"""Which functions of the app each test file runs, recorded while the suite runs (L-general-3701).

`TESSELLATE_TEST_MAP=<folder>` turns it on (CI's test legs do); each process writes one JSON file there, and
`scripts/pick_tests.py --build` joins them into the map `gate.sh --changed` picks from. Python's own monitoring says
when a function starts, once per function and test file, so recording costs next to nothing where line coverage would
double the suite. Not named `test_*.py` on purpose, as `_app_js.py`."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOL = 4  # an id no debugger, coverage or profiler claims


class Recorder:
    def __init__(self, folder: str) -> None:
        self.folder = Path(folder)
        self.ran: dict[str, set[str]] = {}
        self.secs: dict[str, float] = {}
        self.now: set[str] | None = None
        self.name = ""
        self.roots = tuple(f"{ROOT / part}{os.sep}" for part in ("src", "scripts"))

    def started(self, code, _offset):
        if self.now is not None and code.co_filename.startswith(self.roots):
            self.now.add(f"{code.co_filename[len(str(ROOT)) + 1:]}::{code.co_qualname}")
        return sys.monitoring.DISABLE

    def start(self) -> None:
        sys.monitoring.use_tool_id(TOOL, "tessellate-test-map")
        sys.monitoring.register_callback(TOOL, sys.monitoring.events.PY_START, self.started)
        sys.monitoring.set_events(TOOL, sys.monitoring.events.PY_START)

    def pytest_runtest_logstart(self, nodeid):
        name = nodeid.split("::")[0]
        if name != self.name:
            self.name, self.now = name, self.ran.setdefault(name, set())
            sys.monitoring.restart_events()

    def pytest_runtest_logreport(self, report):
        name = report.nodeid.split("::")[0]
        self.secs[name] = self.secs.get(name, 0.0) + report.duration

    def pytest_unconfigure(self):
        sys.monitoring.free_tool_id(TOOL)
        if self.ran:
            self.folder.mkdir(parents=True, exist_ok=True)
            out = {"ran": {k: sorted(v) for k, v in self.ran.items()}, "secs": self.secs}
            (self.folder / f"map-{os.getpid()}.json").write_text(json.dumps(out), encoding="utf-8")


def register(config) -> None:
    folder = os.environ.get("TESSELLATE_TEST_MAP")
    # The xdist controller runs no test itself. Python 3.11 has no sys.monitoring: that leg records nothing.
    controller = getattr(config.option, "numprocesses", None) and not os.environ.get("PYTEST_XDIST_WORKER")
    if folder and hasattr(sys, "monitoring") and not controller:
        recorder = Recorder(folder)
        recorder.start()
        config.pluginmanager.register(recorder, "tessellate-test-map")
