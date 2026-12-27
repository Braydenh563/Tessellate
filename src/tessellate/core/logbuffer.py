"""In-memory ring buffer of log records for the Settings, Logs viewer.

Keeps the last few hundred records from the app AND uvicorn so the user
can see what the server is doing without hunting for a terminal. Memory
only: nothing is written to disk, in keeping with the privacy posture.
"""

from __future__ import annotations

from tessellate.core import clock
import itertools
import logging
import re
import threading
from urllib.parse import unquote_plus
from collections import deque

MAX_RECORDS = 500

_records: deque[dict] = deque(maxlen=MAX_RECORDS)
_lock = threading.Lock()

# How many records the ring buffer has thrown away since the last clear, and
# the timestamp of the oldest one still held.
#
# A deque with a maxlen drops silently, which makes a busy hour and a quiet one
# look identical in the viewer: 500 rows either way, and no way to tell whether
# the top row is the beginning of the story or the middle of it. That matters
# most in exactly the case the viewer exists for, chasing something that has
# been failing repeatedly, where the repetition itself is what pushed the first
# occurrence out.
_dropped = 0
_dropped_since: str | None = None

# A monotonic id per record, so a live stream can say where it got to.
#
# Position in the deque cannot do this job: the deque shifts every time it is
# full, so "the 400th record" means something different one message later. A
# never-reused number means a reconnecting reader can ask for "everything after
# 8,317" and get exactly that, no replayed lines, and no silent gap where the
# reconnect landed.
_seq = itertools.count(1)


def _assign_seq() -> int:
    return next(_seq)


# Windows' asyncio Proactor loop logs an "Exception in callback
# _ProactorBasePipeTransport._call_connection_lost" whenever a client drops a
# connection abruptly: a browser reload mid-stream does it every time. It is
# harmless and nothing can be done about it from here, but it fills the log
# viewer with red ERROR lines that look like a broken app.
_NOISE_MARKERS = (
    "_ProactorBasePipeTransport._call_connection_lost",
    "ConnectionResetError",
)


#: Pages that ask again every few seconds: their access lines said nothing
#: and pushed 188 s of real history out of a 500-record buffer (audit 1206 #7).
_POLLING_PATHS = frozenset({"/activity", "/tasks", "/models/spec"})


#: The app's own page files: a load asks for hundreds, and 457 of the 500 records
#: kept were their request lines, so warnings lasted three loads (audit b1, 2026-12-22).
_PAGE_FILE = re.compile(r"/(?:(?:js|css|surfaces|vendor|img|board-library)/.*|[^/]*\.(?:js|json|html|png|svg|ico|webmanifest))?")


def _says_nothing(record: logging.LogRecord) -> bool:
    """An access line that answered fine and was a poll or a page file."""
    args = record.args
    if not (isinstance(args, tuple) and len(args) >= 5 and isinstance(args[4], int)):
        return False
    path = str(args[2]).split("?", 1)[0]
    if path in _POLLING_PATHS:
        return args[4] == 200
    return args[1] == "GET" and args[4] < 400 and _PAGE_FILE.fullmatch(path) is not None


class NoiseFilter(logging.Filter):
    """Drop known-benign platform chatter before it reaches the buffer."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            text = record.getMessage()
        except (TypeError, ValueError, KeyError, IndexError):  # a bad format string isn't noise
            return True
        if record.name == "uvicorn.access" and _says_nothing(record):
            return False
        return not any(marker in text for marker in _NOISE_MARKERS)


# Anything that could let one logged value pose as a second log line. The
# viewer renders one record per row, so a newline inside a message would draw a
# forged row: and the text being logged includes things the user typed (chat
# questions) and things the internet said (page titles). Control characters go
# for the same reason: they can rewrite what a terminal shows.
_CONTROL_CHARS = {c: None for c in range(0x20) if c not in (0x09,)}
_CONTROL_CHARS[0x7F] = None
MAX_MESSAGE_CHARS = 2000
MAX_VALUE_CHARS = 200


def sanitise(text: str) -> str:
    """Flatten a message to one printable line, capped in length."""
    # The line breaks are stripped explicitly rather than only via the
    # translation table below: they are the whole attack, and spelling them out
    # is what makes this readable as a barrier, to a reviewer and to CodeQL.
    cleaned = str(text).replace("\r\n", " ").replace("\n", " ").replace("\r", " ")
    cleaned = cleaned.translate(_CONTROL_CHARS)
    if len(cleaned) > MAX_MESSAGE_CHARS:
        cleaned = cleaned[: MAX_MESSAGE_CHARS - 1] + "…"
    return cleaned


def safe_value(value: object, limit: int = MAX_VALUE_CHARS) -> str:
    """Make one untrusted value safe to interpolate into a log message.

    `sanitise` runs at the ring buffer, which protects the Settings, Logs
    viewer and nothing else: the terminal, and any handler a user attaches, see
    the raw record. Anything the user typed or the internet said therefore has
    to be cleaned at the *call site*, this is that call.

    Truncation is part of the job. A forged row is the obvious risk; a chat
    question long enough to push every real record out of a 500-record buffer
    is the quieter one.
    """
    cleaned = sanitise(value if isinstance(value, str) else repr(value))
    if len(cleaned) > limit:
        cleaned = cleaned[: limit - 1] + "…"
    return cleaned


class BufferHandler(logging.Handler):
    """A logging handler that appends records to the ring buffer."""

    def emit(self, record: logging.LogRecord) -> None:
        try:
            message = record.getMessage()
        except Exception:  # noqa: BLE001  # a bad %-format must never kill logging (and cannot log itself)
            message = str(record.msg)
        # An exception logged with exc_info carries the traceback separately;
        # keeping it is the difference between "something failed" and knowing
        # what, which is the whole point of the viewer.
        trace = ""
        if record.exc_info:
            try:
                trace = self.format(record).split("\n", 1)[-1]
            except Exception:  # noqa: BLE001  # formatting must never kill logging either
                trace = ""
        global _dropped, _dropped_since
        with _lock:
            # A full deque discards the oldest on append, so count it here, 
            # afterwards there is nothing left to notice.
            if len(_records) == MAX_RECORDS:
                if not _dropped:
                    _dropped_since = _records[0]["time"]
                _dropped += 1
            _records.append(
                {
                    "seq": _assign_seq(),
                    "time": clock.utc().isoformat(),
                    "level": record.levelname,
                    "logger": record.name,
                    "message": sanitise(_scrubbed(message)),
                    # Kept as real multi-line text: the viewer renders it in a
                    # fold, not as rows, so it can't forge a record.
                    "trace": _scrubbed(trace[:8000]),
                }
            )


_TOKEN_QUERY = re.compile(r"(?i)([?&]token=)[^&\s\"]+")


#: A calendar link's token is part of its path (core/reminder_feed.py).
_FEED_TOKEN = re.compile(r"(/reminders/feed/)[^/\s\"?#]+(?=\.ics)")


def _scrub_token(text: str) -> str:
    return _FEED_TOKEN.sub(r"\1[redacted]", _TOKEN_QUERY.sub(r"\1[redacted]", text))


class TokenScrubFilter(logging.Filter):
    """Keep the session token out of the access log.

    Media and file URLs carried the session token as `?token=` until
    2026-09-24 (S1 moved it into an HttpOnly media cookie, routes_auth.py),
    so every image the browser loaded wrote the token into uvicorn's access
    line. Kept as the second layer: an old address saved in a note, or a
    person typing one, still arrives with a `token=`, and the support bundle
    ships this log and Settings shows it.
    Rewrites the value in the record's args (uvicorn formats the path from
    args, not from msg) and in a pre-formatted msg, and never drops the
    record. WORLD_CLASS_PLAN 12, S1."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(
                _scrub_token(a) if isinstance(a, str) else a
                for a in record.args
            )
        if isinstance(record.msg, str):
            record.msg = _scrub_token(record.msg)
        return True


#: Query keys whose values are safe to log: paging, switches, ids and kinds,
#: nothing a person typed. Everything else is redacted, so a new route's
#: `?q=` (or `?title=`, `?name=`) is covered the day it is added without
#: anyone remembering to list it; the cost is that an unlisted benign key
#: shows `[redacted]` in the log, which is the safe way round.
SAFE_QUERY_KEYS = frozenset(
    {
        "limit", "offset", "page", "per_page", "tail", "since", "before", "after", "as_of",
        "days", "depth", "kind", "type", "entity_type", "entity_id", "entry_id", "id", "ids",
        "space", "workspace", "boards", "hybrid", "semantic", "ai", "include_quiet",
        "include_archived", "include_deleted", "sort", "order", "format", "v", "into", "mode",
        "level", "seq", "stream", "category_id", "reader",
    }
)

#: A path and its query string inside a log line: `/search?q=sourdough&limit=5`.
#:
#: **A match starts only at the start of a run** (`(?<![^\s"?#])`), and the run
#: is taken whole as group 1 (it is written back unchanged either way). The
#: first form began at every `/` and scanned to the end of the run each time,
#: so `"what? " + "/" * 28000` took 2.4 s on the thread that writes every log
#: line; now each run is read twice, once to see it holds a `/` and once to
#: take it.
_PATH_QUERY = re.compile(r"(?<![^\s\"?#])(?=[^\s\"?#]*/)([^\s\"?#]*)\?([^\s\"#]*)")


def _scrub_query_string(query: str) -> str:
    parts = []
    for pair in query.split("&"):
        key, sep, value = pair.partition("=")
        if sep and value and unquote_plus(key).strip().lower() not in SAFE_QUERY_KEYS:
            value = "[redacted]"
        parts.append(f"{key}{sep}{value}")
    return "&".join(parts)


def scrub_query_strings(text: str) -> str:
    """Redact the value of every query parameter not in `SAFE_QUERY_KEYS`.

    A search is what a person is thinking about, and `GET /search?q=...` was
    written into uvicorn's access line, the Settings log viewer and the
    support bundle in full: "q=my diagnosis". The keys stay, so the line still
    says which route and which parameters were used.
    """
    return _FEED_TOKEN.sub(r"\1[redacted]", _PATH_QUERY.sub(lambda m: f"{m.group(1)}?{_scrub_query_string(m.group(2))}", text))


def _scrubbed(text: str) -> str:
    """The finished line, whatever its words were made of: an argument that is an address object (httpx2 logs one) or an
    error naming the page it asked for is no `str`, so the filters below pass it by."""
    return scrub_query_strings(_scrub_token(text)) if "?" in text or ".ics" in text else text


#: A quoted span in a log line: `%r` of a question, a run's title, a note's
#: title. Straight and curly quotes, one line at most.
_QUOTED = re.compile(r"'[^'\n]{1,400}'|\"[^\"\n]{1,400}\"|“[^”\n]{1,400}”|‘[^’\n]{1,400}’")


def withhold_quoted(text: str) -> str:
    """`text` with every quoted span replaced, for a file that leaves this
    machine (the support bundle, L565). A log line quotes what a person typed
    (the chat's question, an agent run's title), and a question is where a
    note's words come back: the bundle carried "the quixotic walrus" from a
    chat about the note. The live viewer keeps them; it never leaves."""
    return _QUOTED.sub("[quoted text withheld]", text or "")


def for_bundle(records: list[dict]) -> list[dict]:
    """The records with their message and trace quotes withheld."""
    return [{**r, "message": withhold_quoted(r.get("message", "")), "trace": withhold_quoted(r.get("trace", ""))} for r in records]


class QueryScrubFilter(logging.Filter):
    """Keep what people search for out of the access log and the log viewer.

    Rewrites the record's args (uvicorn formats the path from args, not from
    msg) and a pre-formatted msg, and never drops the record. On the access
    logger so the terminal line is clean too, and on the buffer's handler as
    the catch-all for any other logger that prints a URL (httpx logs the
    outbound `?q=` to a local SearXNG at INFO).
    """

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(
                scrub_query_strings(a) if isinstance(a, str) and "?" in a else a
                for a in record.args
            )
        elif isinstance(record.args, dict):
            record.args = {
                k: scrub_query_strings(v) if isinstance(v, str) and "?" in v else v
                for k, v in record.args.items()
            }
        if isinstance(record.msg, str) and "?" in record.msg:
            record.msg = scrub_query_strings(record.msg)
        return True


def install() -> None:
    """Attach the buffer to the root logger and uvicorn's loggers.

    Idempotent: calling twice (tests, reloads) adds nothing. Uvicorn
    configures its own loggers with propagate=False, so the root handler
    alone would miss request logs; we attach to them directly."""
    handler = BufferHandler()
    handler.addFilter(NoiseFilter())
    handler.addFilter(QueryScrubFilter())
    handler.addFilter(TokenScrubFilter())
    targets = ["", "uvicorn", "uvicorn.access", "uvicorn.error"]
    for name in targets:
        logger = logging.getLogger(name)
        if not any(isinstance(h, BufferHandler) for h in logger.handlers):
            logger.addHandler(handler)
    # On the logger, not the handler, so the terminal line is scrubbed too.
    access = logging.getLogger("uvicorn.access")
    if not any(isinstance(f, TokenScrubFilter) for f in access.filters):
        access.addFilter(TokenScrubFilter())
    if not any(isinstance(f, QueryScrubFilter) for f in access.filters):
        access.addFilter(QueryScrubFilter())
    # asyncio logs the Proactor noise on its own logger; filter it at source so
    # it doesn't reach the terminal either.
    asyncio_logger = logging.getLogger("asyncio")
    if not any(isinstance(f, NoiseFilter) for f in asyncio_logger.filters):
        asyncio_logger.addFilter(NoiseFilter())
    root = logging.getLogger()
    if root.level > logging.INFO or root.level == logging.NOTSET:
        root.setLevel(logging.INFO)


def recent(limit: int = 200) -> list[dict]:
    """Newest records last (natural reading order), capped at `limit`."""
    with _lock:
        records = list(_records)
    return records[-limit:]


def since(seq: int, limit: int = MAX_RECORDS) -> list[dict]:
    """Records newer than `seq`, oldest first: the live stream's whole job.

    A reader that has been away longer than the buffer is deep gets whatever
    survived rather than an error: the records it missed are genuinely gone,
    and `stats()['dropped']` is what tells it so. Returning nothing would be
    worse than returning the tail, because a stalled-looking stream is
    indistinguishable from a quiet server.
    """
    with _lock:
        newer = [record for record in _records if record.get("seq", 0) > seq]
    return newer[-limit:] if limit else newer


def latest_seq() -> int:
    """The id of the newest record, or 0 when nothing has been logged.

    A viewer opening for the first time uses this to start from "now" rather
    than replaying the buffer it has already been handed.
    """
    with _lock:
        return _records[-1].get("seq", 0) if _records else 0


def stats(limit: int = 200) -> dict:
    """What the viewer needs to say how complete its picture is.

    `dropped` counts records the ring buffer discarded; `truncated` counts ones
    it still holds but this request did not ask for. They are different
    problems: the first is gone for good, the second is one bigger `limit`
    away: and telling a reader they are the same would send them looking in
    the wrong place.
    """
    with _lock:
        held = len(_records)
        return {
            "held": held,
            "capacity": MAX_RECORDS,
            "dropped": _dropped,
            "dropped_since": _dropped_since,
            #: The oldest record still held: what the pane prints, since
            #: `dropped_since` is when the first one was lost.
            "oldest_kept": _records[0]["time"] if _records else None,
            "truncated": max(0, held - limit),
        }


def clear() -> None:
    """Empty the buffer. The sequence counter deliberately keeps counting.

    Restarting it at 1 would break every stream already open: a reader holding
    "I have seen up to 8,317" would treat the next thousand records as older
    than what it had and show none of them, a log console that goes silent
    the moment you press Clear.
    """
    global _dropped, _dropped_since
    with _lock:
        _records.clear()
        # The count describes the records that *were* here; clearing them
        # clears it too, or the viewer would report a gap in a log it had
        # just emptied itself.
        _dropped = 0
        _dropped_since = None
