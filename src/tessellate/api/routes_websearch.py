"""Web search: the opt-in DuckDuckGo/SearXNG lookup, page reader, and
SearXNG process admin (install/start/stop/reinstall).

Split out of `routes_settings.py`'s "web search" section
(ROADMAP.md §0/§4): self-contained apart from the app-wide `router`
pattern every route module follows.
"""

from __future__ import annotations

import threading
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.ai import backend_hint
from tessellate.api.this_computer import this_computer_only
from tessellate.core import deps, egress
from tessellate.core.deps import get_session
from tessellate.entry import manager
from tessellate.search import web_expand, websearch

router = APIRouter(tags=["settings"])

def _fetch_failed(exc: Exception) -> HTTPException:
    """A refused address is the request's fault (400); anything else is the far side's (502)."""
    from tessellate.search import websearch

    status = 400 if getattr(exc, "reason", None) == websearch.REASON_UNSAFE_URL else 502
    return HTTPException(status_code=status, detail=str(exc))


def _require_web_search() -> str:
    """403 while the preference is off so nothing can quietly go online.
    Returns the configured SearXNG URL ('' = use DuckDuckGo)."""
    config = deps.get_config()
    if egress.offline_lock():
        raise HTTPException(
            status_code=403,
            detail={"detail": "Offline lock is on, so web search is paused. Turn it off in Settings, Privacy.", "code": "offline_lock"},
        )
    if not config.get_preference("web_search_enabled", False):
        raise HTTPException(
            status_code=403,
            detail="Web search is turned off. Enable it in Settings, Web search "
            "(one of the two features that can go online, with the update check).",
        )
    return str(config.get_preference("searxng_url", "") or "")


@router.get("/websearch/providers")
def web_search_providers() -> dict:
    """The engine choices, for the selector in Settings, Web search.

    Served rather than duplicated in the frontend so the list can't drift from
    what `search_web` will actually accept.
    """
    searxng_url, provider = websearch.settings_from(deps.get_config())
    return {
        "selected": provider,
        "searxng_url": searxng_url,
        "providers": [
            {"id": key, **value} for key, value in websearch.PROVIDERS.items()
        ],
    }


@router.get("/websearch")
def web_search(
    q: str,
    limit: int = Query(default=5, ge=1, le=20),
    provider: str | None = Query(default=None, max_length=32),
    session: Session = Depends(get_session),
) -> dict:
    """Opt-in web lookup through whichever engine the user chose (or, for this
    one search, the `provider` asked for; an unknown name is a 422, audit 1030 A11)."""
    _require_web_search()
    if provider is not None and provider not in websearch.PROVIDERS:
        raise HTTPException(status_code=422, detail=f"Unknown search provider {provider!r}: expected one of {', '.join(websearch.PROVIDERS)}.")
    searxng, chosen = websearch.settings_from(deps.get_config())
    provider = provider or chosen
    try:
        results = web_expand.search(
            deps.get_config(),
            q,
            # Matches this route's own `le=20` bound. Used to clamp to 10
            # regardless of what was asked for: both providers already fetch
            # one page and slice it (rows[:limit] / _parse_results(body,
            # limit)), so nothing about asking for up to 20 costs a second
            # request: the frontend's "show more" reveals the rest of what
            # was already fetched, not a second search.
            limit=max(1, min(limit, 20)),
            searxng_url=searxng or None,
            provider=provider,
        )
    except websearch.WebSearchError as exc:
        #: The cause travels as `code` (INBOX 1556), so the panel offers to start
        #: SearXNG without reading the sentence.
        detail = {"detail": str(exc), "code": exc.reason} if exc.reason else str(exc)
        raise HTTPException(status_code=502, detail=detail) from exc
    manager.log_action(session, "web_searched", "chat", detail=q[:120])
    session.commit()
    # Which engine actually answered, not which one was asked for, under
    # "auto" those differ, and the difference is the interesting part. Resolved
    # even when nothing came back: "no results" is exactly when you want to
    # know who found nothing, and it is the case the panel used to go quiet.
    answered = results[0]["engine"] if results else ("searxng" if searxng else "duckduckgo")
    return {
        "query": q,
        "results": results,
        "provider": answered,
        "answered_by": websearch.answered_by(answered),
        "requested_provider": provider,
    }


@router.post("/websearch/detect-searxng", dependencies=[Depends(this_computer_only)])
def detect_searxng(url: str = "", session: Session = Depends(get_session)) -> dict:
    """Test a SearXNG URL, or scan the usual local ports for one.

    Saves the working URL to preferences so the user never has to know how the
    connection is wired up, if they have an instance running, this finds it.
    """
    from tessellate.search import websearch

    config = deps.get_config()
    if url:
        found = url.rstrip("/") if websearch.probe_searxng(url) else None
    else:
        found = websearch.discover_searxng()

    if not found:
        return {
            "found": False,
            "detail": "No SearXNG found. Start one (see the setup note) and try again.",
        }
    config.set_preference("searxng_url", found)
    websearch.clear_cache()  # results from the old provider are stale now
    manager.log_action(session, "edited", "preferences", detail=f"searxng_url={found}")
    session.commit()
    return {"found": True, "url": found}


#: Per data folder, so one notebook's answer is never another's.
_status_latest: dict[str, backend_hint.Latest] = {}
_status_lock = threading.Lock()
STATUS_BUDGET = 0.25


def _status_probe_for(data_dir):  # noqa: ANN001
    from tessellate.search import searxng_manager

    def probe() -> dict:
        return {
            **searxng_manager.status(data_dir),
            # What the instance itself said in this session's run, and when.
            # Its output used to go to DEVNULL, which is why a failed start
            # could only ever be guessed at (L-general-115: never an older run's).
            **searxng_manager.current_output(data_dir),
        }

    with _status_lock:
        latest = _status_latest.setdefault(str(data_dir), backend_hint.Latest(None))
    return latest, probe


def prewarm_status() -> None:
    """Start the first status probe at launch, so the first Settings open has an answer.

    Without it the first request on a cold start waits out STATUS_BUDGET and
    gets the 503 below (the fonts-b sweep saw exactly that on a slow runner).
    """
    latest, probe = _status_probe_for(deps.get_config().data_dir)
    latest.get(probe, budget=0)


@router.get("/websearch/searxng/status")
def searxng_status() -> dict:
    """Is a Tessellate-managed SearXNG installed, running, and answering?"""
    latest, probe = _status_probe_for(deps.get_config().data_dir)
    #: `status()` spawns `docker info`, which against a daemon that never
    #: answers holds a worker for its whole timeout: 5 s on every open of the
    #: chat tab and Settings (audit 1029 H6). Asked on a thread; a slow answer
    #: is served from the last one.
    answer = latest.get(probe, budget=STATUS_BUDGET)
    if answer is None:
        raise HTTPException(status_code=503, detail="Still checking whether Docker is up. Try again in a moment.")
    return answer


@router.post("/websearch/searxng/start", dependencies=[Depends(this_computer_only)])
def searxng_start(session: Session = Depends(get_session)) -> dict:
    """Run SearXNG for the user and switch web search over to it."""
    from tessellate.search import searxng_docker, searxng_manager, websearch

    config = deps.get_config()
    # Pressing Start is the one moment `docker_available`'s short memory could
    # be seen to be wrong: the usual sequence is "it says Docker is not
    # running, so start Docker Desktop, then press Start", and a remembered
    # "no" would send that press to the from-source backend instead. Asking
    # again costs one `docker info` per button press.
    searxng_docker.forget_docker_daemon_state()
    try:
        # When nothing is installed yet, this kicks off a background install
        # that ends by starting SearXNG itself, the callback points web
        # search at it the moment it answers, with no second Start press.
        result = searxng_manager.start(
            config.data_dir,
            on_ready=lambda url: (
                config.set_preference("searxng_url", url),
                websearch.clear_cache(),
            ),
        )
    except searxng_manager.SearxngError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    config.set_preference("searxng_url", result["url"])
    websearch.clear_cache()
    manager.log_action(session, "edited", "preferences", detail="searxng started")
    session.commit()
    return {"running": True, **result}


@router.post("/websearch/searxng/reinstall", dependencies=[Depends(this_computer_only)])
def searxng_reinstall(session: Session = Depends(get_session)) -> dict:
    """Throw the SearXNG install away and build a fresh one.

    A part-finished install looks installed and dies on start, which reads as
    "it just doesn't work" with nothing to act on, and the only fix was to go
    and delete folders by hand.
    """
    from tessellate.search import searxng_manager

    config = deps.get_config()
    try:
        # The rebuilt SearXNG starts itself when the install lands; the
        # callback points web search back at it, so reinstall is one press.
        result = searxng_manager.reinstall_source(
            config.data_dir,
            on_ready=lambda url: (
                config.set_preference("searxng_url", url),
                websearch.clear_cache(),
            ),
        )
    except searxng_manager.SearxngError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    config.set_preference("searxng_url", "")  # nothing to point at until it's back
    websearch.clear_cache()
    manager.log_action(session, "edited", "preferences", detail="searxng reinstalled")
    session.commit()
    return result


@router.post("/websearch/searxng/stop", dependencies=[Depends(this_computer_only)])
def searxng_stop(session: Session = Depends(get_session)) -> dict:
    """Stop the managed instance and fall back to DuckDuckGo."""
    from tessellate.search import searxng_manager, websearch

    config = deps.get_config()
    try:
        result = searxng_manager.stop(config.data_dir)
    except searxng_manager.SearxngError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    # Point search back at DuckDuckGo so nothing tries the dead instance.
    config.set_preference("searxng_url", "")
    websearch.clear_cache()
    manager.log_action(session, "edited", "preferences", detail="searxng stopped")
    session.commit()
    return {"running": False, **result}


class _Block(BaseModel):
    type: str = Field(default="p", max_length=20)
    level: int | None = Field(default=None, ge=1, le=6)
    text: str = Field(default="", max_length=5000)


class AnalyseBody(BaseModel):
    blocks: list[_Block] = Field(default_factory=list, max_length=2500)


@router.post("/websearch/analyse")
def web_analyse(body: AnalyseBody) -> dict:
    """A fetched page's key points, key terms and sections, read by the
    composer's rules with no model (`ai/page_analysis.py`). It takes the
    blocks the reader already holds and fetches nothing, so it needs no web
    switch: nothing goes out."""
    from tessellate.ai import page_analysis

    found = page_analysis.analyse([b.model_dump() for b in body.blocks])
    #: `n` is the section's place among the page's headings, which is how the
    #: panel finds the heading it drew (the nth `.reader-heading`).
    return {**found, "sections": [{**s, "n": n} for n, s in enumerate(found["sections"])]}


class _StoredAges(BaseModel):
    urls: list[str] = Field(default_factory=list, max_length=50)


class _StoredRefetch(BaseModel):
    url: str = Field(min_length=1, max_length=2000)


@router.post("/websearch/stored/ages")
def web_stored_ages(body: _StoredAges) -> dict:
    """When each of these pages was last fetched, for the ones kept (under 7 days)."""
    from tessellate.search import webstore

    return {"ages": webstore.ages(body.urls)}


@router.post("/websearch/stored/refetch")
def web_stored_refetch(body: _StoredRefetch) -> dict:
    """Fetch a source page again and keep the new copy; the answer is not changed."""
    from tessellate.search import webstore

    _require_web_search()
    parsed = urlparse(body.url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise HTTPException(status_code=400, detail="Only web addresses that start with http or https are allowed.")
    try:
        page = websearch.fetch_readable(body.url)
    except websearch.WebSearchError as exc:
        raise _fetch_failed(exc) from exc
    webstore.remember(body.url, page)
    return {"ages": webstore.ages([body.url])}


@router.delete("/websearch/stored")
def web_stored_clear() -> dict:
    """Forget every kept page."""
    from tessellate.search import webstore

    return {"cleared": webstore.clear()}


@router.get("/websearch/read")
def web_read(url: str, session: Session = Depends(get_session)) -> dict:
    """Fetch a page as plain readable text.

    Deliberately not an embedded browser: the page is stripped to text on the
    server, so no third-party script, tracker, or iframe ever runs in the app.
    """
    from tessellate.ai.tools import tool_browser
    from tessellate.search import websearch

    _require_web_search()

    # A cheap shape check for a clean 400; the security check that matters is
    # in fetch_readable, which re-runs it on every redirect hop.
    #
    # There is deliberately NO host allowlist here. One was added briefly and
    # it only permitted the search engines themselves, but the reader exists
    # to open the *results*, which live on whatever site published them, so it
    # rejected every real page with "URL host is not allowed".
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise HTTPException(status_code=400, detail="Only web addresses that start with http or https are allowed.")

    try:
        page = websearch.fetch_readable(url)
    except websearch.WebSearchError as exc:
        raise _fetch_failed(exc) from exc
    tool_browser.hold(page)
    manager.log_action(session, "web_read", "chat", detail=url[:120])
    session.commit()
    return page

