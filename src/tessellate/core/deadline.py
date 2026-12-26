"""No route waits on the model for ever (audit 1029 H3, H4).

One table of deadlines for the routes that ask the model for a small job.
`guard` is a dependency on every unlocked router: for a route in the table it
binds a stop flag that fires when the deadline passes or the browser goes
away. The provider calls (`ai/provider_http.py`) read that flag, cut their
connection to the model the moment it fires and fail like any other model
failure, so each route's own notes-only fallback runs; a route with none
answers 504 (`api/app.py`). A route not in the table is not touched: chat,
imports and pulls legitimately run long.
"""

from __future__ import annotations

import asyncio
import contextvars
import logging

from fastapi import Request

from tessellate.core.activity import StopEvent

#: Seconds, by (method, route template). A title or a tag list is short work;
#: a digest or a summary reads more, so it gets longer. Add a route here, not
#: a number in the route.
DEADLINES: dict[tuple[str, str], float] = {
    ("POST", "/drafts/title"): 15.0,
    ("POST", "/entries/suggest-tags"): 15.0,
    ("POST", "/entries/{entry_id}/reevaluate"): 30.0,
    ("POST", "/chat/followups"): 15.0,
    #: Both waited out a slow model's whole 25 s (deep audit 1212 harness row 10).
    ("POST", "/chat/compress"): 30.0,
    ("POST", "/personas/suggest-thinking-words"): 15.0,
    #: Listed so Stop in the form stops the model too (settings-drafts.js).
    ("POST", "/personas/draft"): 30.0,
    ("POST", "/templates/draft"): 30.0,
    #: The answer with no stream and no Stop button (the API's and an MCP
    #: client's route): a hung runner held it 25 s and more (audit 1031 HR3).
    #: The page's own chat is `/chat/stream`, which stays out.
    ("POST", "/chat"): 60.0,
    ("POST", "/help/ask"): 30.0,
    ("POST", "/insights/digest"): 30.0,
    #: Decorations: a banner or a note beside a pair never waits for a model.
    ("GET", "/insights/greeting"): 4.0,
    ("GET", "/entries/tensions"): 10.0,
}

#: How often a waiting route looks for a browser that has gone.
WATCH_SECONDS = 0.5


class Deadline(StopEvent):
    """The stop flag of one route, which also says whether it was the clock that set it."""

    #: The seconds the route had, once they ran out; None while they have not, or when the browser left.
    ran_out: float | None = None

    def run_out(self, seconds: float) -> None:
        self.ran_out = seconds
        self.set()


_current: contextvars.ContextVar[Deadline | None] = contextvars.ContextVar("model_deadline", default=None)
_log = logging.getLogger("tessellate.deadline")


def current() -> Deadline | None:
    """The flag for the route this thread is serving, or None outside one."""
    return _current.get()


def ran_out() -> float | None:
    """The seconds this route had, when they ran out; None otherwise."""
    event = _current.get()
    return event.ran_out if event is not None else None


def seconds_for(method: str, template: str) -> float | None:
    return DEADLINES.get((method.upper(), template))


async def _watch(request: Request, event: StopEvent) -> None:
    while not event.is_set():
        await asyncio.sleep(WATCH_SECONDS)
        if await request.is_disconnected():
            event.set()


async def guard(request: Request):  # noqa: ANN201
    route = request.scope.get("route")
    seconds = seconds_for(request.method, getattr(route, "path", ""))
    if seconds is None:
        yield
        return
    event = Deadline()

    def expire() -> None:
        request.state.deadline_expired = True
        _log.info("%s %s passed its %s s deadline", request.method, request.url.path, seconds)
        event.run_out(seconds)

    from tessellate.core import jobs  # the request path imports this before the pool exists

    timer = jobs.timer(seconds, expire)
    watcher = asyncio.ensure_future(_watch(request, event))
    _current.set(event)
    try:
        yield
    finally:
        timer.cancel()
        watcher.cancel()
