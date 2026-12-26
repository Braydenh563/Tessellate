"""Behaviour: the kept log buffer ignores polling access lines and a repeating run logs only when its outcome changes (L-general-146)."""

from __future__ import annotations

import logging

from tessellate.core import jobrun_log, jobruns, logbuffer


def _access(path: str, status: int = 200) -> logging.LogRecord:
    return logging.LogRecord("uvicorn.access", logging.INFO, "", 0, '%s - "%s %s HTTP/%s" %d', ("127.0.0.1:1", "GET", path, "1.1", status), None)


def test_polling_access_lines_stay_out_and_other_requests_stay_in():
    flt = logbuffer.NoiseFilter()
    for path in ("/activity", "/models/spec", "/tasks?x=1", "/tasks"):
        assert flt.filter(_access(path)) is False, path
    assert flt.filter(_access("/entries")) is True
    assert flt.filter(_access("/tasks", 500)) is True


def test_a_repeating_run_logs_once_until_its_outcome_changes(caplog):
    jobrun_log._last.clear()
    with caplog.at_level(logging.INFO, logger=jobruns.logger.name):
        for _ in range(5):
            with jobruns.job_run("warm", title="Warming up: the search model", persist=False):
                pass
    lines = [r.getMessage() for r in caplog.records if "Warming up: the search model" in r.getMessage()]
    assert len(lines) == 2, lines  # one started, one finished


def test_the_pane_names_the_oldest_kept_record_not_the_first_dropped():
    logbuffer.clear()
    log = logging.getLogger("t146")
    handler = logbuffer.BufferHandler()
    for i in range(logbuffer.MAX_RECORDS + 5):
        record = log.makeRecord("t146", logging.INFO, "", 0, f"line {i}", (), None)
        handler.emit(record)
    stats = logbuffer.stats()
    assert stats["dropped"] == 5
    times = [r["time"] for r in logbuffer.recent(logbuffer.MAX_RECORDS)]
    assert stats["oldest_kept"] == min(times)
    assert any("line 5" in r["message"] for r in logbuffer.recent(logbuffer.MAX_RECORDS)) and stats["held"] == logbuffer.MAX_RECORDS
