"""Characterisation of searxng_process._start_from_source (complexity seed L-world-class-916):
the refusals before a spawn, the already-running answer and each way a spawn that never answers is reported."""

from __future__ import annotations

import pytest

from tessellate.search import searxng_install, searxng_manager, websearch


@pytest.fixture()
def state(app_state, monkeypatch):
    monkeypatch.setattr(searxng_manager, "_chosen_port", None)
    monkeypatch.setitem(searxng_install._install_state, "error", "")
    monkeypatch.setitem(searxng_install._install_state, "running", False)
    monkeypatch.setitem(searxng_install._install_state, "auto_start", False)
    monkeypatch.setattr(searxng_manager, "source_installed", lambda d: True)
    monkeypatch.setattr(searxng_manager, "_source_state", lambda d: "stopped")
    monkeypatch.setattr(searxng_manager, "_stop_source", lambda d: {"stopped": True})
    return app_state.data_dir


def _go(data_dir, **kw):
    return searxng_manager._start_from_source(data_dir, **kw)


def test_a_stored_install_error_is_raised_once_and_cleared(state):
    searxng_install._install_state["error"] = "pip failed"
    with pytest.raises(searxng_manager.SearxngError, match="^pip failed$"):
        _go(state)
    assert searxng_install._install_state["error"] == ""


@pytest.mark.parametrize(
    ("auto", "tail"),
    [(True, "It will start on its own when the install finishes."), (False, "Press Start again when it finishes.")],
)
def test_a_running_install_blocks_the_start(state, auto, tail):
    searxng_install._install_state.update(running=True, auto_start=auto)
    with pytest.raises(searxng_manager.SearxngError) as caught:
        _go(state)
    assert str(caught.value) == "SearXNG is still being set up. " + tail


@pytest.mark.parametrize(
    ("on_ready", "tail"),
    [(lambda: None, "It will start on its own when the install finishes."), (None, "Press Start again when it's done.")],
)
def test_a_missing_install_starts_one_and_says_so(state, monkeypatch, on_ready, tail):
    seen = []
    monkeypatch.setattr(searxng_manager, "source_installed", lambda d: False)
    monkeypatch.setattr(searxng_manager, "install_source", lambda d, on_ready=None: seen.append(on_ready))
    with pytest.raises(searxng_manager.SearxngError) as caught:
        _go(state, on_ready=on_ready)
    assert seen == [on_ready]
    assert str(caught.value) == "SearXNG is being set up. This takes a few minutes the first time. " + tail


def test_an_instance_already_answering_is_reused(state, monkeypatch):
    monkeypatch.setattr(searxng_manager, "_source_state", lambda d: "running")
    monkeypatch.setattr(websearch, "probe_searxng", lambda url: True)
    monkeypatch.setattr(searxng_manager, "_start_source", lambda d: pytest.fail("spawned"))
    assert _go(state) == {"url": searxng_manager.base_url(), "started": False, "backend": "source"}


def test_a_running_but_silent_instance_is_restarted(state, monkeypatch):
    monkeypatch.setattr(searxng_manager, "_source_state", lambda d: "running")
    monkeypatch.setattr(websearch, "probe_searxng", lambda url: False)
    monkeypatch.setattr(searxng_manager, "_start_source", lambda d: {"started": True})
    monkeypatch.setattr(searxng_manager, "_wait_until_ready", lambda *a, **k: True)
    assert _go(state) == {"started": True}


def test_an_install_beginning_mid_start_stops_it_with_its_own_message(state, monkeypatch):
    stopped = []
    monkeypatch.setattr(searxng_manager, "_start_source", lambda d: {"started": True})
    monkeypatch.setattr(searxng_manager, "recent_output", lambda d, lines=12: "")

    def wait(timeout, still_starting=None):
        searxng_install._install_state["running"] = True
        return False

    monkeypatch.setattr(searxng_manager, "_wait_until_ready", wait)
    monkeypatch.setattr(searxng_manager, "_stop_source", lambda d: stopped.append(d))
    with pytest.raises(searxng_manager.SearxngError, match="was being reinstalled while it started"):
        _go(state)
    assert stopped == [state]


def test_the_wait_ends_when_the_process_is_gone_or_an_install_begins(state, monkeypatch):
    seen = {}
    monkeypatch.setattr(searxng_manager, "_start_source", lambda d: {"started": True})
    monkeypatch.setattr("tessellate.search.searxng_process._read_pid", lambda d: 42)
    monkeypatch.setattr("tessellate.search.searxng_process._alive", lambda pid: pid == 42)

    def wait(timeout, still_starting=None):
        seen["timeout"] = timeout
        seen["ok"] = still_starting()
        searxng_install._install_state["running"] = True
        seen["during_install"] = still_starting()
        searxng_install._install_state["running"] = False
        return True

    monkeypatch.setattr(searxng_manager, "_wait_until_ready", wait)
    _go(state)
    assert seen == {"timeout": searxng_manager.SOURCE_START_TIMEOUT, "ok": True, "during_install": False}


def _silent_start(monkeypatch, said):
    monkeypatch.setattr(searxng_manager, "_start_source", lambda d: {"started": True})
    monkeypatch.setattr(searxng_manager, "_wait_until_ready", lambda *a, **k: False)
    monkeypatch.setattr(searxng_manager, "recent_output", lambda d, lines=12: said)


def test_the_last_nonblank_line_is_quoted_and_clipped_at_160(state, monkeypatch):
    _silent_start(monkeypatch, "first\n" + "x" * 200 + "\n   \n")
    with pytest.raises(searxng_manager.SearxngError) as caught:
        _go(state)
    text = str(caught.value)
    assert text.startswith("SearXNG started but never answered. The last thing it said was “")
    assert "x" * 159 + "…”" in text and "x" * 160 not in text
    assert text.endswith(f"Its full log is at {searxng_manager.log_path(state)}.")


def test_a_short_last_line_is_quoted_whole(state, monkeypatch):
    _silent_start(monkeypatch, "boom  \n")
    with pytest.raises(searxng_manager.SearxngError, match="was “boom”. Its full log"):
        _go(state)


def test_silence_names_the_port_and_the_log(state, monkeypatch):
    _silent_start(monkeypatch, "")
    with pytest.raises(searxng_manager.SearxngError) as caught:
        _go(state)
    port, log = searxng_manager.host_port(), searxng_manager.log_path(state)
    assert f"port {port} is free. Its log is at {log}." in str(caught.value)
