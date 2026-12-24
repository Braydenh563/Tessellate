"""Source text: the Settings wiring is read from the files (a lazy template).
L-general-995: an optional extra (curl_cffi) reads bot-walled pages with a browser-like
handshake. Off by default, turned on in Settings; with it off, or the extra missing, the
named-wall message stays."""

from __future__ import annotations

from pathlib import Path

import pytest
import requests

from tessellate.core import extras
from tessellate.core.config import DEFAULT_PREFERENCES
from tessellate.search import browser_reads, websearch

ROOT = Path(__file__).resolve().parents[1]
HTML = b"<html><head><title>Walled</title></head><body><article><p>Real words here.</p></article></body></html>"


def _refuse(url):
    response = requests.Response()
    response.status_code = 403
    raise requests.HTTPError(response=response)


class _Answer:
    status_code = 200
    headers = {"content-type": "text/html; charset=utf-8"}
    encoding = "utf-8"

    def __init__(self, body=HTML):
        self._body = body

    def iter_content(self, chunk_size=None):
        yield self._body

    def close(self):
        pass


def test_off_by_default_and_the_wall_message_stays(monkeypatch):
    assert DEFAULT_PREFERENCES["web_browser_reads"] is False
    monkeypatch.setattr(websearch, "_get_external", _refuse)
    monkeypatch.setattr(browser_reads, "enabled", lambda: False)
    with pytest.raises(websearch.WebSearchError) as caught:
        websearch.fetch_readable("https://wall.example/a")
    assert "bot protection" in str(caught.value)


def test_on_with_the_extra_the_wall_is_passed(monkeypatch):
    seen = []

    def browser(url, addresses):
        seen.append((url, [str(a) for a in addresses]))
        return _Answer(), url

    monkeypatch.setattr(websearch, "_get_external", _refuse)
    monkeypatch.setattr(browser_reads, "enabled", lambda: True)
    monkeypatch.setattr(browser_reads, "get", browser)
    monkeypatch.setattr(websearch, "_assert_external", lambda url: ["93.184.216.34"])
    page = websearch.fetch_readable("https://wall.example/a")
    assert "Real words here." in page["text"]
    assert seen and seen[0][0] == "https://wall.example/a"


def test_a_page_that_is_still_walled_says_so(monkeypatch):
    monkeypatch.setattr(websearch, "_get_external", _refuse)
    monkeypatch.setattr(browser_reads, "enabled", lambda: True)
    monkeypatch.setattr(websearch, "_assert_external", lambda url: ["93.184.216.34"])

    def walled(url, addresses):
        raise browser_reads.StillWalled(403)

    monkeypatch.setattr(browser_reads, "get", walled)
    with pytest.raises(websearch.WebSearchError) as caught:
        websearch.fetch_readable("https://wall.example/a")
    assert "bot protection" in str(caught.value) and "wall.example" in str(caught.value)


def test_enabled_needs_the_setting_and_the_extra(monkeypatch):
    class Config:
        def __init__(self, on):
            self.on = on

        def get_preference(self, key, default=None):
            return self.on if key == "web_browser_reads" else default

    for on, installed, want in ((True, True, True), (True, False, False), (False, True, False)):
        monkeypatch.setattr(browser_reads.deps, "peek_config", lambda on=on: Config(on))
        monkeypatch.setattr(browser_reads, "installed", lambda installed=installed: installed)
        assert browser_reads.enabled() is want


def test_the_get_pins_the_checked_address_and_checks_each_hop(monkeypatch):
    """The page is fetched from the address that was checked, and a redirect to a
    private address is refused, as in the plain reader."""
    calls = []

    class Session:
        def __init__(self, **kwargs):
            calls.append(kwargs)

        def get(self, url, **kwargs):
            calls.append((url, kwargs))
            if url.endswith("/a"):
                answer = _Answer()
                answer.status_code = 302
                answer.headers = {"location": "http://127.0.0.1/secret"}
                return answer
            return _Answer()

        def close(self):
            pass

    monkeypatch.setattr(browser_reads, "_session", lambda resolve: Session(resolve=resolve))
    checked = []

    def check(url):
        checked.append(url)
        if "127.0.0.1" in url:
            raise websearch.WebSearchError("private")
        return ["93.184.216.34"]

    monkeypatch.setattr(browser_reads, "_assert_external", check)
    with pytest.raises(websearch.WebSearchError):
        browser_reads.get("https://wall.example/a", ["93.184.216.34"])
    assert checked[-1].startswith("http://127.0.0.1")
    assert calls[0] == {"resolve": ["wall.example:443:93.184.216.34"]}
    assert calls[1][1]["allow_redirects"] is False


def test_the_extra_is_on_the_allowlist_with_a_bound_and_a_hashed_lock():
    extra = extras.EXTRAS_BY_ID["browserreads"]
    assert extra.packages == ("curl_cffi",) and extra.module == "curl_cffi"
    assert any(bound.startswith("curl_cffi") for bound in extras.EXTRA_BOUNDS)
    lock = (ROOT / "requirements" / "extras" / "browserreads.txt").read_text(encoding="utf-8")
    assert "curl-cffi==" in lock and "--hash=sha256:" in lock


def test_the_setting_is_wired_through_every_layer():
    rows = (ROOT / "frontend" / "js" / "settings-rows.js").read_text(encoding="utf-8")
    assert '{ key: "web_browser_reads", id: "pref-web-browser-reads" }' in rows
    html = (ROOT / "frontend" / "surfaces" / "settings.html").read_text(encoding="utf-8")
    assert 'id="pref-web-browser-reads"' in html
    routes = (ROOT / "src" / "tessellate" / "api" / "routes_settings.py").read_text(encoding="utf-8")
    assert routes.count("web_browser_reads") >= 2
