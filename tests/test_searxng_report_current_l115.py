"""Source text: only the last test reads Settings' script, whose label renders in a browser; the rest call the code.

L-general-115 (the owner 2026-12-05): Settings read "Installed and ready:
press Start SearXNG" yet "What SearXNG reported" showed a traceback ("I havent
even run it yet"): the log of an earlier session's run. And an engine that
answered 403 filled the report and the Logs screen with a whole traceback.

Times are set on the file, not read from the clock: `_LAUNCHED` is pinned.
"""

import os

from tessellate.search import searxng_install, searxng_process

TRACE = """\
2026-12-05 10:00:01 ERROR:searx.engines.startpage: exception : HTTP error 403
Traceback (most recent call last):
  File "searx/search/processors/online.py", line 116, in search
    search_results = self._search_basic(query, params)
  File "searx/network/raise_for_httperror.py", line 70, in raise_for_httperror
    raise SearxEngineAccessDeniedException()
searx.exceptions.SearxEngineAccessDeniedException: HTTP error 403 (suspended_time=180)
2026-12-05 10:00:02 INFO:searx.webapp: ready
"""


def _log(tmp_path, text: str, mtime: float):
    path = searxng_process.log_path(tmp_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    os.utime(path, (mtime, mtime))
    return path


def test_a_refused_engine_is_one_line_naming_it(tmp_path):
    _log(tmp_path, TRACE, 2_000_000_000)
    said = searxng_process.recent_output(tmp_path).splitlines()
    assert not any("Traceback" in s or s.startswith("  ") for s in said), said
    assert "startpage refused the search and is paused: HTTP error 403 (suspended_time=180)" in said
    assert said[-1].endswith("ready")


def test_any_other_traceback_keeps_its_exception_line(tmp_path):
    _log(tmp_path, "Traceback (most recent call last):\n  File \"x\", line 1\nOSError: [Errno 98] Address already in use\n", 2_000_000_000)
    assert searxng_process.recent_output(tmp_path) == "OSError: [Errno 98] Address already in use"


def test_an_earlier_sessions_run_is_not_reported(tmp_path, monkeypatch):
    monkeypatch.setattr(searxng_process, "_LAUNCHED", 1_900_000_000.0)
    _log(tmp_path, TRACE, 1_800_000_000)
    assert searxng_process.current_output(tmp_path) == {"output": "", "output_at": None}
    _log(tmp_path, TRACE, 1_950_000_000)
    now = searxng_process.current_output(tmp_path)
    assert now["output_at"] == 1_950_000_000_000 and "startpage refused" in now["output"]


def test_no_log_reports_nothing(tmp_path):
    assert searxng_process.current_output(tmp_path) == {"output": "", "output_at": None}


def test_install_clears_the_old_report(tmp_path, monkeypatch):
    path = _log(tmp_path, TRACE, 1_800_000_000)
    monkeypatch.setattr(searxng_install, "_install_stage", lambda *a: (_ for _ in ()).throw(RuntimeError("stop here")))
    try:
        searxng_install.install_source(tmp_path)
    except RuntimeError:
        pass  # the stubbed stage raises on purpose; only the cleared report matters
    finally:
        searxng_install._install_state["running"] = False
    assert not path.exists()


def test_settings_labels_the_report_with_its_time():
    from tests._app_js import app_js_text

    js = app_js_text()
    assert "info.output_at" in js and "What SearXNG reported at ${new Date(info.output_at)" in js
