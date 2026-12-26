"""A poll the page makes by itself must not refresh the idle clock (L-general-2213)."""

from __future__ import annotations

from tessellate.api import routes_auth


def test_a_background_poll_leaves_the_idle_clock_alone(monkeypatch):
    monkeypatch.setattr(routes_auth.time, "time", lambda: 1_000.0)
    routes_auth._active_tokens["t-poll"] = [900.0, 900.0]
    try:
        assert routes_auth._token_valid("t-poll", 600, touch=False)
        assert routes_auth._active_tokens["t-poll"][1] == 900.0
        assert routes_auth._token_valid("t-poll", 600)
        assert routes_auth._active_tokens["t-poll"][1] == 1_000.0
        monkeypatch.setattr(routes_auth.time, "time", lambda: 1_700.0)
        assert not routes_auth._token_valid("t-poll", 600, touch=False)  # idle for 700 s, never kept alive by a poll
    finally:
        routes_auth._active_tokens.pop("t-poll", None)
