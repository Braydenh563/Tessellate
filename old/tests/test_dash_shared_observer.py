"""The owner's lag log, 2026-12-13 (lane LG): `dashboard.js ResizeObserverCallback 107ms (forced layout 106ms)`,
`ask-chart.js ResizeObserverCallback 20ms` twice, `bundle.js ResizeObserverCallback 139ms`.

Each dashboard-side `ResizeObserver` was its own callback, delivered after the shared jobs' (prefs.js `observeSize`)
and the other widgets' observers had written: the grid's `getComputedStyle`, the chart's rect and the art's width read
what the callback before them had just dirtied. As a job on the shared observer a widget's reads run with every other
job's, before any write. Measured at 1920x1080, CPU 4x, 42 notes, Atlas on: the forced style and layout in
`sizeDashWidgets` (11 + 3 ms in the observer's callback) is gone from the trace (`scratchpad` sweep, lane LG).
"""

from __future__ import annotations

import re

from tests._app_js import frontend_text

WIDGET_FILES = ("dashboard.js", "dashboard-widgets.js", "dash-art.js", "dash-boards.js", "ask-chart.js")


def test_no_dashboard_widget_owns_a_resize_observer() -> None:
    for name in WIDGET_FILES:
        assert "new ResizeObserver(" not in frontend_text(name), f"{name}: a size watch is a job on `observeSize` (prefs.js)"


def test_each_watch_is_a_read_then_a_write() -> None:
    for name, marker in (("dash-art.js", "const sizeJob = {"), ("dash-boards.js", "observeSize(button, {"), ("ask-chart.js", "const job = {")):
        js = frontend_text(name)
        job = js[js.index(marker) :][:1400]
        assert re.search(r"\bread\b", job) and re.search(r"\bwrite\b", job), f"{name}: the job has both halves"


def test_the_grid_job_reads_before_it_writes() -> None:
    js = frontend_text("dashboard.js")
    watch = js[js.index("function watchDashWidgets(") :]
    watch = watch[: watch.index("\n}\n")]
    read = watch[watch.index("dashSizeJob.read = ") : watch.index("dashSizeJob.write = ")]
    write = watch[watch.index("dashSizeJob.write = ") :]
    assert "sizeDashWidgets.read()" in read and "follow?.read()" in read and "sizeDashWidgets(plan)" not in read
    assert "sizeDashWidgets(plan)" in write and "getBoundingClientRect" not in write and "getComputedStyle" not in write
