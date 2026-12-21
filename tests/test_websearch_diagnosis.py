"""Telling apart the three ways a web search ends up with nothing, and, 
below that: naming which engine actually answered.

"Web search returns nothing" was filed against the parser and investigated
there more than once. It was the wrong place to look: an empty result list
means the request failed, or it was refused, or it genuinely matched nothing,
and those need different fixes from the person reading the message. These
tests pin the distinction so it can't quietly collapse back into one case.

The engine-attribution tests below are the other half of the same problem:
even a *successful* search needs to say who answered, since DuckDuckGo and
SearXNG have different privacy properties the person chose deliberately.
"""

from __future__ import annotations

import logging

import pytest
import requests

from tessellate.core import deps
from tessellate.search import websearch


class _Response:
    def __init__(self, body: str, status: int = 200):
        self.text = body
        self.status_code = status

    def raise_for_status(self):
        return None


def _session_returning(response):
    class FakeSession:
        def post(self, url, data=None, timeout=None):
            return response

        def close(self):
            return None

    return FakeSession


# A results page with nothing on it is still a big page.
_EMPTY_BUT_REAL = "<html><body>" + ("<div>no matches here</div>" * 400) + "</body></html>"


def test_a_challenge_page_is_reported_as_rate_limiting(monkeypatch):
    """A 200 carrying an anomaly notice is not 'no results'."""
    page = "<html><body>Our systems have detected unusual traffic.</body></html>"
    monkeypatch.setattr(websearch, "_private_session", _session_returning(_Response(page)))

    with pytest.raises(websearch.WebSearchError) as caught:
        websearch._search_duckduckgo("anything", 5)

    message = str(caught.value)
    assert "rate-limiting" in message
    # It has to point somewhere useful, not just say no.
    assert "SearXNG" in message


def test_a_tiny_body_is_reported_as_not_a_results_page(monkeypatch):
    """A real results page is tens of kilobytes even when it finds nothing."""
    monkeypatch.setattr(
        websearch, "_private_session", _session_returning(_Response("<html></html>"))
    )

    with pytest.raises(websearch.WebSearchError) as caught:
        websearch._search_duckduckgo("anything", 5)
    assert "unexpected page" in str(caught.value)


def test_a_genuine_no_results_page_returns_empty_without_raising(monkeypatch):
    """The one case that really is 'nothing matched' must stay quiet."""
    monkeypatch.setattr(
        websearch, "_private_session", _session_returning(_Response(_EMPTY_BUT_REAL))
    )
    assert websearch._search_duckduckgo("anything", 5) == []


def test_a_transport_failure_names_the_transport(monkeypatch, caplog):
    """No egress and a rate limit are not the same problem."""

    class FailingSession:
        def post(self, url, data=None, timeout=None):
            raise requests.exceptions.ProxyError("Tunnel connection failed: 403")

        def close(self):
            return None

    monkeypatch.setattr(websearch, "_private_session", FailingSession)
    with pytest.raises(websearch.WebSearchError) as caught:
        websearch._search_duckduckgo("anything", 5)
    # The person reads that it is the connection; the transport's own words
    # ("Tunnel connection failed: 403") are in the log.
    assert "internet connection" in str(caught.value)
    assert "Tunnel connection failed" not in str(caught.value)
    assert "Tunnel connection failed" in " ".join(r.getMessage() for r in caplog.records)


def test_every_search_logs_status_and_body_length(monkeypatch, caplog):
    """What the Logs screen needs to answer this without a debugger."""
    body = _EMPTY_BUT_REAL
    monkeypatch.setattr(websearch, "_private_session", _session_returning(_Response(body)))

    with caplog.at_level(logging.INFO, logger=websearch.logger.name):
        websearch._search_duckduckgo("anything", 5)

    logged = " ".join(record.getMessage() for record in caplog.records)
    assert "HTTP 200" in logged
    assert str(len(body)) in logged
    assert "0 results parsed" in logged


def test_the_query_itself_is_never_logged(monkeypatch, caplog):
    """Search is the one feature that leaves the machine; the log is a file."""

    class FailingSession:
        def post(self, url, data=None, timeout=None):
            raise requests.exceptions.ConnectTimeout("timed out")

        def close(self):
            return None

    monkeypatch.setattr(websearch, "_private_session", FailingSession)
    with caplog.at_level(logging.DEBUG, logger=websearch.logger.name):
        with pytest.raises(websearch.WebSearchError):
            websearch._search_duckduckgo("my private medical question", 5)

    logged = " ".join(record.getMessage() for record in caplog.records)
    assert "medical" not in logged


def test_the_reader_collects_the_articles_links_but_not_the_chrome():
    """Links come back [{text, url}] so an agent can cite and open
    without a second search, from the article only, cleaned the same way
    every reader URL is: absolute, tracking-stripped, http(s) or nothing."""
    page = (
        "<html><body><nav><a href='/home'>Home</a></nav><article>"
        "<p><a href='/wiki/Ability?utm_source=x'>Ability</a>"
        "<a href='javascript:alert(1)'>bad</a>"
        "<a href='mailto:a@b.c'>mail</a></p></article></body></html>"
    )
    links = websearch._page_links(page, "https://wiki.example/wiki/Seraphine")
    assert {"text": "Ability", "url": "https://wiki.example/wiki/Ability"} in links
    assert all(link["url"].startswith("http") for link in links)
    assert not any(link["text"] == "Home" for link in links)


def test_a_bot_wall_is_named_rather_than_dumped_as_a_status(monkeypatch):
    """Reported: 'Couldn't open that page: 403 Client Error: Forbidden for
    url: https://162.159.142.170:443/…'. The IP-literal is our pinning, not
    something the user typed, and the 403 is the site's bot protection: the
    message should say that instead of leaving both to be puzzled over."""
    import requests

    def refuse(url):
        response = requests.Response()
        response.status_code = 403
        raise requests.HTTPError(response=response)

    monkeypatch.setattr(websearch, "_get_external", refuse)
    with pytest.raises(websearch.WebSearchError) as caught:
        websearch.fetch_readable("https://wiki.example/wiki/Seraphine")
    message = str(caught.value)
    assert "bot protection" in message
    assert "wiki.example" in message
    assert "162." not in message and "http" not in message


# --- which engine answered ----------------------------------------------------


def test_an_answer_names_the_engine_and_what_it_meant():
    """DuckDuckGo and SearXNG have different privacy properties and the person
    chose one deliberately in Settings. Without this the choice is invisible at
    the only moment it applies."""
    searx = websearch.answered_by("searxng")
    ddg = websearch.answered_by("duckduckgo")
    assert "SearXNG" in searx["label"] and searx["detail"]
    assert "DuckDuckGo" in ddg["label"] and ddg["detail"]
    assert searx["detail"] != ddg["detail"]


def test_an_unknown_engine_is_described_rather_than_crashed_on():
    assert websearch.answered_by("something new")["label"] == "something new"
    assert websearch.answered_by("")["label"] == "unknown"


def test_the_search_route_reports_who_answered_even_with_no_results(ai_client, monkeypatch):
    """"Nothing found" and "nothing found *by DuckDuckGo*" are different facts,
    and only the second one can be acted on."""
    monkeypatch.setattr(websearch, "search_web", lambda *a, **k: [])
    deps.get_config().set_preference("web_search_enabled", True)
    body = ai_client.get("/websearch?q=anything").json()
    assert body["answered_by"]["label"]


def test_searxng_results_name_the_engines_that_actually_found_them():
    """SearXNG is a metasearch engine: "via SearXNG" says where the query was
    assembled, not who answered it."""
    row = {"url": "https://example.com", "title": "T", "engines": ["qwant", "mojeek"]}
    assert websearch._upstream_engines(row) == ["qwant", "mojeek"]


def test_a_single_engine_key_is_accepted_too():
    assert websearch._upstream_engines({"engine": "mojeek"}) == ["mojeek"]


def test_upstream_engine_names_are_cleaned_before_they_reach_the_page():
    """Third-party text on its way to the DOM."""
    row = {"engines": ["<script>alert(1)</script>", "qwant"]}
    names = websearch._upstream_engines(row)
    assert all("<" not in name and ">" not in name for name in names)


def test_a_flood_of_engine_names_cannot_push_the_result_off_the_row():
    row = {"engines": [f"engine{n}" for n in range(50)]}
    assert len(websearch._upstream_engines(row)) <= websearch.MAX_UPSTREAM_ENGINES


def test_a_missing_engines_key_is_not_an_error():
    """Presentational only: an upstream schema change must not break search."""
    assert websearch._upstream_engines({"url": "https://example.com"}) == []
    assert websearch._upstream_engines({"engines": "not a list"}) == []


# --- SearXNG as the recommended default ---------------------------------------


def test_the_default_still_falls_back_so_search_works_out_of_the_box():
    """The roadmap said "flip the default to SearXNG". Read literally that is
    the `searxng` mode: which exists precisely so it will NOT fall back, and
    would therefore make every search fail on a fresh notebook that has no
    SearXNG yet. `auto` already prefers SearXNG whenever it is running, which
    is the behaviour actually wanted; what was missing was saying so."""
    assert websearch.DEFAULT_PROVIDER == "auto"
    assert "recommended" in websearch.PROVIDERS["auto"]["label"].lower()
    assert "searxng" in websearch.PROVIDERS["auto"]["detail"].lower()


def test_searxng_only_still_refuses_to_fall_back():
    """The one person who most wants SearXNG is running it so their queries
    stay on their own network; a silent fallback would be the whole point
    lost."""
    assert "fails" in websearch.PROVIDERS["searxng"]["detail"]


def test_the_settings_copy_no_longer_calls_searxng_optional():
    from tessellate.api.app import FRONTEND_DIR

    # The Settings panes live in surfaces/settings.html now, and the pane tab bar names the fold first, so the block
    # is read from the fold's own heading, not from the first mention of its name.
    html = (FRONTEND_DIR / "surfaces" / "settings.html").read_text(encoding="utf-8")
    block = html.split('<h3 class="inline-h3">Your SearXNG instance', 1)[1][:1600]
    assert "optional, self-hosted" not in block
    assert "recommended" in block.lower()


#: **A rate limit is a reason to look for the other engine, not to stop.**
#:
#: Asked for directly: "if duck duck go is rate limiting it automatically
#: tries searxng and if it isnt installed it suggests it." The fallback that
#: already existed ran the other way, SearXNG then DuckDuckGo, and only when
#: an instance was already configured: a person with no `searxng_url` who hit
#: a challenge page got the error and nothing else, while `discover_searxng`
#: sat one call away.
def test_a_rate_limited_duckduckgo_looks_for_a_searxng_and_uses_it(monkeypatch):
    from tessellate.search import websearch

    websearch.clear_cache()
    monkeypatch.setattr(
        websearch,
        "_search_duckduckgo",
        lambda *_a, **_k: (_ for _ in ()).throw(
            websearch.WebSearchError("DuckDuckGo is rate-limiting this app")
        ),
    )
    monkeypatch.setattr(websearch, "discover_searxng", lambda: "http://127.0.0.1:8888")
    seen = {}

    def _fake_searxng(query, limit, base_url):
        seen["base_url"] = base_url
        return [{"title": "t", "url": "https://e.test/", "snippet": "s", "domain": "e.test", "engine": "searxng"}]

    monkeypatch.setattr(websearch, "_search_searxng", _fake_searxng)
    results = websearch.search_web("anything", limit=3, provider="auto")
    assert results and results[0]["engine"] == "searxng"
    assert seen["base_url"] == "http://127.0.0.1:8888"


def test_it_only_goes_looking_for_a_challenge_not_for_a_dead_network(monkeypatch):
    """A timeout means the network is down, and probing four local ports on a
    machine with no network is four more timeouts before the same message."""
    from tessellate.search import websearch

    websearch.clear_cache()
    monkeypatch.setattr(
        websearch,
        "_search_duckduckgo",
        lambda *_a, **_k: (_ for _ in ()).throw(
            websearch.WebSearchError("DuckDuckGo request failed: timed out")
        ),
    )
    looked = []
    monkeypatch.setattr(websearch, "discover_searxng", lambda: looked.append(1) or None)
    with pytest.raises(websearch.WebSearchError, match="timed out"):
        websearch.search_web("anything", limit=3, provider="auto")
    assert not looked, "a dead network is not a reason to probe for another engine"


def test_with_no_searxng_anywhere_the_message_says_what_to_do(monkeypatch):
    from tessellate.search import websearch

    websearch.clear_cache()
    monkeypatch.setattr(
        websearch,
        "_search_duckduckgo",
        lambda *_a, **_k: (_ for _ in ()).throw(
            websearch.WebSearchError("DuckDuckGo is rate-limiting this app")
        ),
    )
    monkeypatch.setattr(websearch, "discover_searxng", lambda: None)
    with pytest.raises(websearch.WebSearchError) as caught:
        websearch.search_web("anything", limit=3, provider="auto")
    assert "rate-limiting" in str(caught.value)


def test_the_rate_limit_message_names_the_way_out(monkeypatch):
    """Every failure names its way out. The message a person actually sees has
    to say what would make this work, and this app has a one-press SearXNG
    install (`/websearch/searxng/install`), so it points at that rather than
    leaving them to find it."""
    from tessellate.search import websearch

    class _Challenge:
        status_code = 200
        text = "unusual traffic detected, are you a robot"

        def raise_for_status(self):
            return None

    class _Session:
        """A `requests.Session` only as far as this function uses one.

        `post` as well as `get`, and a `close`: the DuckDuckGo path posts the
        query and the caller closes the session in a `finally`, and a stub
        missing either turns a message assertion into an AttributeError three
        frames away from what is being tested.
        """

        def get(self, *_args, **_kwargs):
            return _Challenge()

        def post(self, *_args, **_kwargs):
            return _Challenge()

        def close(self):
            return None

    monkeypatch.setattr(websearch, "_private_session", _Session)
    with pytest.raises(websearch.WebSearchError) as caught:
        websearch._search_duckduckgo("anything", 3)
    message = str(caught.value)
    assert "rate-limiting" in message
    assert "Settings" in message and "install" in message, (
        "the message has to name where the way out is, not only that one exists"
    )


def test_a_challenge_page_is_named_as_what_was_seen_before_the_guess(monkeypatch):
    """L-chat-794: the failure line says what came back (a check page), then what it usually means."""
    page = "<html><body>Our systems have detected unusual traffic.</body></html>"
    monkeypatch.setattr(websearch, "_private_session", _session_returning(_Response(page)))
    with pytest.raises(websearch.WebSearchError) as caught:
        websearch._search_duckduckgo("anything", 5)
    assert str(caught.value).startswith("DuckDuckGo answered with a check page instead of results")
