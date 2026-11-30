"""L-general-78 probe. Run: pytest -p threadprobe (with scratchpad/probe on PYTHONPATH, PROBE_OUT=<file>).
Per test, other_s is CPU other threads spent inside a process_time() window
(process minus thread time); convert a budget to thread_time only where it is 0.
thread_hits counts Thread.start and pool submits inside a window.
"""

import json
import os
import threading
import time
import concurrent.futures as cf
import pytest

_real_pt = time.process_time
state = {"open": False, "hits": 0, "calls": 0}
out = {}


def pt():
    state["calls"] += 1
    state["open"] = not state["open"]
    now, th = _real_pt(), time.thread_time()
    if state["open"]:
        state["t0"] = (now, th)
    else:
        dp, dt = now - state["t0"][0], th - state["t0"][1]
        state["other"] = max(state.get("other", 0.0), dp - dt)
        state["self"] = max(state.get("self", 0.0), dt)
    return now


_ts = threading.Thread.start


def tstart(self, *a, **k):
    if state["open"]:
        state["hits"] += 1
    return _ts(self, *a, **k)


_sub = cf.ThreadPoolExecutor.submit


def submit(self, *a, **k):
    if state["open"]:
        state["hits"] += 1
    return _sub(self, *a, **k)


time.process_time = pt
threading.Thread.start = tstart
cf.ThreadPoolExecutor.submit = submit


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_call(item):
    state.update(open=False, hits=0, calls=0, other=0.0, self=0.0)
    yield
    if state["calls"]:
        out[item.nodeid] = {
            "calls": state["calls"],
            "thread_hits": state["hits"],
            "other_s": round(state["other"], 4),
            "self_s": round(state["self"], 4),
        }


def pytest_sessionfinish(session):
    with open(os.environ["PROBE_OUT"], "a") as f:
        for k, v in out.items():
            f.write(json.dumps([k, v]) + "\n")
