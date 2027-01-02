"""Error handlers and the two request guards (SpaceGuard, RequestPulse), split out of app (L-world-class-914)."""

from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from pydantic import ValidationError as PydanticValidationError
from sqlalchemy.exc import StatementError
from sqlalchemy.orm.exc import ObjectDeletedError, StaleDataError
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from tessellate.ai import embeddings
from tessellate.ai.provider import ProviderError
from tessellate.api.this_computer import is_another_device, without_folders
from tessellate.core import (
    afterunlock,
    concurrency,
    deps,
    diagring,
    diskspace,
    jobruns,
    jobs,
    origin,
    spare_room,
    validation_copy,
    vault,
)



#: PLAN.md §3 B3. Every one of the ~200 `HTTPException(status_code=..., ...)`
#: call sites across the routers picks a status and a human message; none of
#: them picks a machine-readable `code`, and there are too many to touch by
#: hand without risking exactly the kind of drive-by rewrite CLAUDE.md warns
#: against ("Do NOT rewrite the 400+ raise sites"). Deriving `code` from the
#: status here, once, gets every existing raise a stable code for free and
#: means a *new* route never has to remember to set one.
_STATUS_CODES: dict[int, str] = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    410: "gone",
    413: "too_large",
    415: "unsupported_media_type",
    422: "invalid",
    423: "locked",
    429: "rate_limited",
    500: "internal",
    502: "bad_gateway",
    503: "unavailable",
}


def _code_for_status(status_code: int) -> str:
    """A stable machine-readable name for an HTTP status this app raises.

    Falls back to `http_<code>` for anything not named above rather than
    raising or returning something empty, a status nobody has catalogued
    yet still gets a code a client can safely branch on, just not one with a
    friendly name.
    """
    return _STATUS_CODES.get(status_code, f"http_{status_code}")


async def storable_text(request: Request) -> None:
    """Refuse a JSON body that holds half an emoji before any route keeps it (security review 2026-12-22): a store
    that is a JSON file took it, and every later read of that file was a 500. The error is `_surrogate_handler`'s.
    Only a body the route has read (`_body`), and only one with such an escape, is looked at again."""
    raw = getattr(request, "_body", b"")
    if b"\\ud" in raw or b"\\uD" in raw:
        try:
            said = json.dumps(json.loads(raw), ensure_ascii=False)
        except (ValueError, RecursionError):  # not JSON: the route's to answer
            return
        said.encode("utf-8")


def _register_client_error_handlers(app: FastAPI) -> None:
    """HTTP errors, requests that did not validate, and numbers too large for the store."""
    error_logger = logging.getLogger("tessellate.errors")

    @app.exception_handler(StarletteHTTPException)
    async def _http_exception_handler(
        request, exc: StarletteHTTPException
    ) -> JSONResponse:
        #: A change held while the app was away, resent: with a private space shut, "not found" may only be "not
        #: open", and the page must keep it, not take the item for deleted. One that is nowhere is said to be.
        maybe_shut = getattr(request.state, "sealed_some", False) and not getattr(exc, "nowhere", False)
        if exc.status_code == 404 and "x-held-for" in request.headers and maybe_shut:
            exc = StarletteHTTPException(423, {"detail": "This private space is locked. Unlock it first.", "code": "private_space_locked"})
        detail = exc.detail
        code = _code_for_status(exc.status_code)
        hint = None
        if isinstance(detail, dict):
            # A route opting into the richer shape directly, see the
            # docstring above. `.get("detail", detail)` means a dict that
            # forgot to include its own "detail" key still round-trips as
            # itself rather than silently becoming `None`.
            code = detail.get("code", code)
            hint = detail.get("hint", hint)
            detail = detail.get("detail", detail)
        elif detail == vault.LOCKED:
            code = "private_locked"  # the page asks for the password and sends it again (`api.refuse`)
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": detail, "code": code, "hint": hint},
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_handler(request, exc: RequestValidationError) -> JSONResponse:
        """**One error shape for a request that did not validate** (audit
        2026-10-05, ARCH-12). FastAPI's own answer was `{"detail": [{type,
        loc, msg, input}]}`: no `code`, a list where every other error has a
        sentence, and `input` echoed back, so `POST /auth/unlock` with a
        password sent as a list returned the password in the response body.
        Now the sentence the frontend already built from that list
        (`plainHttpError`), `code: "invalid"`, and the fields, never the input.
        """
        detail, fields = validation_copy.describe(exc.errors(), request.url.path)
        return JSONResponse(
            status_code=422,
            content={"detail": detail, "code": "invalid", "hint": None, "fields": fields},
        )

    @app.exception_handler(UnicodeEncodeError)
    @app.exception_handler(PydanticValidationError)
    async def _surrogate_handler(_request, exc: Exception) -> JSONResponse:
        """A lone surrogate (`\\ud800`) in a JSON string decodes but can not be written as UTF-8: a refused
        request, not a server fault (audit 2026-12-21, B2). One handler for every route; a model a route builds from
        the text (`EntryUpdate`) refuses it as a pydantic error of its own."""
        error_logger.info("text with a character that can not be stored: %s", exc)
        return JSONResponse(
            status_code=422,
            content={"detail": "That text has a character in it that cannot be stored. Take it out and try again.",
                     "code": "invalid", "hint": None, "fields": []},
        )

    @app.exception_handler(StaleDataError)
    @app.exception_handler(ObjectDeletedError)
    async def _gone_handler(_request, exc: Exception) -> JSONResponse:
        """Two requests at once: the row went between this one's read and its write (another tab's delete). Nothing
        was written, and the answer is the 404 the same request a moment later gets (security review 2026-12-22)."""
        error_logger.info("the row went while it was being changed: %s", exc)
        return JSONResponse(
            status_code=404,
            content={"detail": "That was deleted a moment ago.", "code": "not_found", "hint": None},
        )

    @app.exception_handler(OverflowError)
    async def _overflow_handler(_request, exc: OverflowError) -> JSONResponse:
        """A number beyond what the store holds (an id or offset above 2^63)
        names nothing: a refused request, not a server fault (audit 1030 A41)."""
        error_logger.info("a number was too large: %s", exc)
        #: An id in the address that no row can have names nothing, the same
        #: answer `/entries/-1` gives (audit 1031 BK9); only a number the
        #: person typed into a field is a refused request.
        raw = [str(v) for v in (_request.scope.get("path_params") or {}).values()]
        if any(v.lstrip("-").isdigit() and abs(int(v)) >= 2**63 for v in raw):
            return JSONResponse(
                status_code=404,
                content={"detail": "That could not be found.", "code": "not_found", "hint": None},
            )
        return JSONResponse(
            status_code=422,
            content={"detail": "That number is too large.", "code": "invalid", "hint": None, "fields": []},
        )


def _register_server_error_handlers(app: FastAPI) -> None:
    """Out of space, a busy database, a slow model, and the catch-all 500 with a reference."""
    error_logger = logging.getLogger("tessellate.errors")

    #: **Out of space is the one failure the person can actually fix, so it
    #: says so.** Measured before this: with the store unable to take another
    #: page, `POST /entries` raised `sqlite3.OperationalError: database or
    #: disk is full` straight out of the route, and the handler below turned
    #: it into `{"detail": "Internal error"}` with a reference number. For a
    #: notebook whose whole promise is that your writing is safe on your own
    #: machine, "Internal error" after pressing save is the worst answer
    #: available: the text is still in the editor, nothing says why it would
    #: not save, and nothing suggests what to do. Reading kept working
    #: throughout, which is worth saying on the way past, because it means
    #: the notebook is intact and this is recoverable.
    #:
    #: Two shapes, one cause. SQLite answers `SQLITE_FULL` as an
    #: `OperationalError` whose message is "database or disk is full"; an
    #: upload, an export or a log write answers `OSError` with `ENOSPC`. Both
    #: mean the same thing to the person and get the same sentence.
    #:
    #: 507, which is what "Insufficient Storage" is for, rather than the 500
    #: this used to be: it is the status a client can branch on, and the
    #: frontend's error toast already shows `detail`.
    #:
    #: Deliberately narrow. `OperationalError` also covers a locked database
    #: and a missing table, and neither is this; matching the message is
    #: uglier than an error code and is what the driver actually gives us,
    #: since `sqlite3` exposes no stable constant for it.
    #: The recognition itself lives in `core/diskspace.py`, because the
    #: pre-write guard below and this after-the-fact handler have to agree
    #: about what "out of space" means, and a second copy of a two-shape
    #: match is exactly the kind of thing that drifts.
    _is_out_of_space = diskspace.out_of_space

    def _is_locked(exc: BaseException) -> bool:
        """SQLite's "database is locked" (or "busy"), through SQLAlchemy or
        the driver: the message is all `sqlite3` gives to tell it apart. A
        connection pool still exhausted after `POOL_TIMEOUT` is the same wait
        (audit 1031 BK1): busy, not a bare 500."""
        import sqlite3

        from sqlalchemy.exc import OperationalError as SAOperationalError
        from sqlalchemy.exc import TimeoutError as SAPoolTimeout

        if isinstance(exc, SAPoolTimeout):
            return True
        if not isinstance(exc, (SAOperationalError, sqlite3.OperationalError)):
            return False
        text = str(exc).lower()
        return "database is locked" in text or "database is busy" in text

    @app.exception_handler(StatementError)
    async def _statement_error_handler(request, exc: StatementError) -> JSONResponse:  # noqa: ANN001
        """L-whiteboard-164: a write to a private row (a board's settings, its objects)
        with the vault locked is the same 423 `locked` a lock answers."""
        if not _sealed_write_refused(exc):
            return await _unhandled_exception_handler(request, exc)
        return JSONResponse(
            status_code=423,
            content={"detail": "Unlock your private notes to change this.", "code": "locked", "hint": None},
        )

    @app.exception_handler(OSError)
    async def _os_error_handler(request, exc: OSError) -> JSONResponse:  # noqa: ANN001
        if not _is_out_of_space(exc):
            return await _unhandled_exception_handler(request, exc)
        return _out_of_space_response(request, exc)

    def _out_of_space_response(request, exc: BaseException | None = None) -> JSONResponse:
        error_logger.error("out of disk space", exc_info=exc)
        return JSONResponse(status_code=507, content=without_folders(request, out_of_space_body()))

    @app.exception_handler(Exception)
    async def _unhandled_exception_handler(_request, exc: Exception) -> JSONResponse:
        if _is_out_of_space(exc):
            return _out_of_space_response(_request, exc)
        if diskspace.cannot_write(exc):
            error_logger.error("the notebook's folder takes no writes", exc_info=exc)
            return JSONResponse(
                status_code=503,
                content={
                    "detail": "Tessellate could not write to its folder, so that was not saved.",
                    "code": "cannot_write",
                    "hint": "What was saved before is safe. Reconnect the drive, or make the folder writable, then try again.",
                },
            )
        if _is_locked(exc):
            # **A busy notebook is a wait, not a bug.** SQLite has one write
            # lock; a write that waited out the busy timeout behind another
            # (a background pass, an import) used to answer "Something went
            # wrong" with a ref number (ARCH-01). 503 with `busy` is a status
            # a client can retry on and a sentence the person can act on.
            error_logger.warning("database busy: %s", exc)
            return JSONResponse(
                status_code=503,
                content={
                    "detail": "The notebook is busy for a moment. Try again.",
                    "code": "busy",
                    "hint": None,
                },
                headers={"Retry-After": str(concurrency.RETRY_AFTER_SECONDS)},
            )
        if getattr(_request.state, "deadline_expired", False) and isinstance(exc, ProviderError):
            # The route's deadline (core/deadline.py) cut the model call and
            # the route had no notes-only fallback of its own.
            return JSONResponse(
                status_code=504,
                content={
                    "detail": "The model took too long to answer. Try again in a moment.",
                    "code": "model_slow",
                    "hint": None,
                },
            )
        # A fresh id per failure, logged next to the real traceback and
        # handed back to the user, "it broke" with no ref is unreportable;
        # this ref is the thing a bug report can actually be filed against.
        ref = uuid.uuid4().hex
        error_logger.exception("Unhandled exception (ref=%s)", ref, exc_info=exc)
        diagring.note_exception(_request.url.path, exc, ref)
        return JSONResponse(
            status_code=500,
            content={
                "detail": (
                    "Tessellate hit an error of its own. Try again, and if it "
                    "keeps happening, check Settings, Logs."
                ),
                "code": "internal",
                "ref": ref,
            },
        )


def _sealed_write_refused(exc: BaseException) -> bool:
    """The failure is (or was raised through SQLAlchemy by) a sealed write with the vault locked."""
    from tessellate.core.database_base import SealedWriteRefused

    seen: set[int] = set()
    while exc is not None and id(exc) not in seen:
        if isinstance(exc, SealedWriteRefused):
            return True
        seen.add(id(exc))
        exc = getattr(exc, "orig", None) or exc.__cause__ or exc.__context__  # type: ignore[assignment]
    return False


def _register_error_handlers(app: FastAPI) -> None:
    """Make every failure this app returns machine-readable JSON.

    Before this, an `HTTPException` route returned `{"detail": ...}`, fine
    for the message, but the frontend had nothing to branch on except
    parsing that string, and a route that let an exception escape uncaught
    (the space-delete `IntegrityError`, found in the §40 audit) fell through
    to Starlette's default `ServerErrorMiddleware`, which in production mode
    answers with a bare `text/plain` "Internal Server Error", not JSON, no
    correlation id, and (worse) sometimes a raw traceback if debug ever got
    left on. Two handlers close both gaps:

    - Every `HTTPException` (FastAPI's own class subclasses Starlette's, so
      registering on the Starlette base catches both) gets `code` and `hint`
      added alongside its existing `detail`, `detail` is left exactly as
      the route set it, which is what keeps every existing
      `response.json()["detail"] == "..."` assertion passing unchanged.
      A route may already pass a *dict* detail (`{"detail": ..., "hint": ...,
      "code": ...}`) to override any of the three explicitly; nothing in
      this codebase does yet, but nothing has to change here the day one
      does.
    - Anything else, a bug, not a deliberately raised HTTP error, becomes
      `500 {"detail": <a plain sentence>, "code": "internal", "ref": <uuid>}`.
      The traceback goes to the log keyed by that same `ref` (`logger.exception`,
      so it's a full traceback, not just the one-line summary `.warning` would
      give) and never reaches the response body: a stack trace in an HTTP
      response is a real information leak (paths, versions, sometimes a
      query with a value in it) and this app has no other layer that would
      have stopped it reaching the client.
    """
    _register_client_error_handlers(app)
    _register_server_error_handlers(app)


#: **"The disk is full" is not something a person can act on; "your notebook
#: is on /home/you/.local/share, which has 4.2 MB left, free about 46 MB" is.**
#: The owner asked for exactly that (INBOX 266, item 6: "which disk, roughly
#: how much is needed, what to delete"), so the sentence is built from the
#: numbers rather than written once and frozen. One function, because the
#: guard that refuses a write before it starts and the handler that catches
#: one that already failed have to say the same thing.
def out_of_space_body(wanted: int | None = None) -> dict:
    data_dir = None
    try:
        data_dir = str(deps.get_config().data_dir)
    except Exception:  # noqa: BLE001  # pragma: no cover - only before the config exists
        logging.getLogger(__name__).debug("out_of_space_body: only before the config exists", exc_info=True)
    free = diskspace.free_bytes(data_dir) if data_dir else None
    where = f" Your notebook is in {data_dir}." if data_dir else ""
    room = f" There is {diskspace.human_bytes(free)} free there." if free is not None else ""
    need = ""
    if wanted is not None and data_dir:
        short = diskspace.shortfall(data_dir, wanted)
        if short:
            need = f" Free up about {diskspace.human_bytes(short)} and try again."
    return {
        "detail": "This computer has run out of disk space, so that could not be saved.",
        "code": "out_of_space",
        "hint": (
            f"{where}{room}{need or ' Free some space and try again.'}"
            " Nothing already in your notebook has been lost, and you can still"
            " read and export it. Emptying the bin, or deleting old backups"
            " and exports in Settings, is usually the quickest space to find."
        ).strip(),
        #: The numbers as numbers too, so the Settings panel and any future
        #: caller are not reduced to parsing the sentence.
        "free_bytes": free,
        "data_dir": data_dir,
    }


class SpaceGuard:
    """Refuse a write that cannot fit, before a byte of it is read.

    **Where it cannot be forgotten**, which is the whole point: every write
    in this app arrives as one non-GET request with a `Content-Length`, so
    one ASGI middleware covers the routes that exist, the routes added
    tomorrow, and the ones nobody remembered to check. A per-call-site check
    would have to be remembered fifty times.

    What it buys over letting the write fail: the failure happens without
    consuming the last megabyte. Measured (INBOX 266): a 50 MB upload onto a
    nearly-full disk used to write until the filesystem was at zero, and at
    zero even `POST /auth/unlock` answered 507, so the person could not open
    their notebook at all. Refusing the upload up front leaves the disk
    exactly as full as it was and the notebook exactly as usable.

    GET and HEAD are never touched: reading a notebook needs no space, and
    that stays true right down to the last byte.
    """

    #: Bodies below this are never weighed. A note, a preference, a
    #: whiteboard stroke: at this size the arithmetic is noise next to the
    #: 2 MB headroom, and weighing them only adds a way to refuse work the
    #: disk could plainly do.
    SMALL_BODY_BYTES = 64 * 1024

    def __init__(self, app) -> None:  # noqa: ANN001
        self.app = app

    async def __call__(self, scope, receive, send) -> None:  # noqa: ANN001
        if scope.get("type") != "http" or scope.get("method") in ("GET", "HEAD", "OPTIONS"):
            await self.app(scope, receive, send)
            return
        try:
            data_dir = deps.get_config().data_dir
        except Exception:  # noqa: BLE001  # pragma: no cover - before the config exists
            logging.getLogger(__name__).debug("a write came before the settings were read, so its room is not checked", exc_info=True)
            await self.app(scope, receive, send)
            return
        #: Off the loop while low: the room is written back the moment there is plenty.
        left = await asyncio.to_thread(spare_room.left, data_dir) if spare_room.owed(data_dir) else spare_room.left(data_dir)
        wanted = _content_length(scope) or 0
        if wanted > self.SMALL_BODY_BYTES:
            wanted += 0 if left is None else spare_room.SIZE
            fits = diskspace.has_room_for(data_dir, wanted)
        else:
            fits = left is None or left >= diskspace.WRITE_HEADROOM_BYTES or _makes_room(scope)
        if not fits:
            logging.getLogger("tessellate.errors").error(
                "refused a %s-byte write: %s has %s free", wanted, data_dir, diskspace.free_bytes(data_dir)
            )
            response = JSONResponse(status_code=507, content=without_folders(Request(scope), out_of_space_body(wanted)))
            await response(scope, receive, send)
            return

        async def saying_low(message) -> None:  # noqa: ANN001
            if message["type"] == "http.response.start":
                message = {**message, "headers": [*message.get("headers", ()), (b"x-low-disk", str(left).encode())]}
            await send(message)

        await self.app(scope, receive, send if left is None else saying_low)


#: What still answers when the last of the room is left: opening the notebook, and what clears space or stops work.
_ROOM_PATHS = ("/auth/", "/recycle-bin/", "/tasks/", "/jobs/", "/shutdown")


def _makes_room(scope) -> bool:  # noqa: ANN001
    return scope.get("method") == "DELETE" or scope.get("path", "").startswith(_ROOM_PATHS)


def _content_length(scope) -> int | None:  # noqa: ANN001
    for name, value in scope.get("headers", ()):
        if name == b"content-length":
            try:
                return int(value)
            except ValueError:
                return None
    return None


#: A request that changes something: someone at this computer acting.
_ACTS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


class RequestPulse:
    """Pure ASGI, one line of work per request: tells the embedding warm-up
    that the app is busy, so the model load waits for a quiet moment rather
    than landing on top of the dashboard's first fetches
    (`ai.embeddings.note_request`)."""

    def __init__(self, app) -> None:  # noqa: ANN001
        self.app = app

    async def __call__(self, scope, receive, send) -> None:  # noqa: ANN001
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return
        embeddings.note_request()
        started = time.perf_counter()
        status = 0

        async def timed_send(message) -> None:  # noqa: ANN001
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                afterunlock.pulse["waiting"] -= 1
            await send(message)

        #: Which device this request is for (core/origin.py): carried into
        #: the jobs it queues, so a phone's save cannot start an install here.
        another = is_another_device(Request(scope))
        if not another and scope.get("method") in _ACTS and origin.has_deferred():
            origin.run_deferred(jobs.enqueue)
        #: The request's endpoint names a model call no run owns (INBOX 805).
        afterunlock.pulse["waiting"] += 1
        try:
            with origin.acting_for(another), jobruns.for_request(scope):
                await self.app(scope, receive, timed_send)
        finally:
            if not status:  # it ended with no answer begun
                afterunlock.pulse["waiting"] -= 1
            #: A slow route is one line in the diagnostics report (core/diagring.py).
            diagring.note_request(scope.get("method", ""), scope.get("path", ""), (time.perf_counter() - started) * 1000, status)
