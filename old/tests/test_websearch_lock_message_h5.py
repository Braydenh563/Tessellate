"""With the Offline lock on, web search and reading say so (audit 2026-12-21, H5)."""

from __future__ import annotations

import pytest

from tessellate.core import egress
from tessellate.search import websearch


@pytest.fixture(autouse=True)
def _lock():
    egress.install()
    egress.set_offline_lock(True)
    yield
    egress.set_offline_lock(False)


def test_read_names_the_lock():
    with pytest.raises(websearch.WebSearchError) as caught:
        websearch.fetch_readable("https://example.com/")
    assert "Offline lock" in str(caught.value) and caught.value.reason == "offline_lock"


def test_search_turns_the_refusal_into_a_websearch_error(monkeypatch):
    def refuse(*_a, **_k):
        raise egress.OfflineLockError("Offline lock is on: not connecting to duckduckgo.com.")

    monkeypatch.setattr(websearch, "_search_duckduckgo", refuse, raising=False)
    monkeypatch.setattr(websearch, "_get", refuse, raising=False)
    with pytest.raises(websearch.WebSearchError):
        websearch.search_web("cats", provider="duckduckgo")
