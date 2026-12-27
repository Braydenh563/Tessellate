"""Model-call tracing: every provider call lands in the process ledger
(INBOX 805, B77). Split from `jobruns` so that module stays under its size
cap; the thread's bound run and the request scope stay there, shared state
imported here rather than copied."""

from __future__ import annotations

import re
import time
from contextlib import contextmanager

from tessellate.core.jobruns import Run, _bound, _clip, _request_scope, active, bound, failure_reason


#: What a request is for, in words, keyed by the end of its path. Wording is
#: written here, never derived from a route function's name (audit 1206 #5).
PURPOSES: dict[str, str] = {
    "/improve": "Improve writing",
    "/followups": "Suggest follow-up questions",
    "/tools/execute": "Run a tool you confirmed",
    "/mcp": "Request from an outside program",
    #: Calls a request hands to a thread of its own (`jobs.future`), which carries the request over (L-chat-559).
    "/insights/greeting": "Write the dashboard greeting",
    "/insights/day": "Reword the day's lines",
    "/suggest-title": "Suggest a board title",
    "/narrate": "Describe a board's changes",
}


#: Calls the page makes on its own when it opens, which nobody pressed a button for (L-chat-811).
_BY_THE_APP = ("/insights/greeting", "/insights/day")


def _outside(path: str) -> bool:
    return path.rstrip("/").endswith("/mcp")


def _purpose() -> str:
    """What the request is for, in words, from its path."""
    scope = _request_scope.get()
    if not scope:
        return ""
    path = str(scope.get("path") or "").rstrip("/")
    return next((words for tail, words in PURPOSES.items() if path.endswith(tail)), "")


def _seconds(t0: float) -> str:
    took = time.monotonic() - t0
    if took < 1:
        return f"{max(1, round(took * 1000))} ms"
    return f"{took:.1f} s" if took < 60 else f"{int(took // 60)} min {int(took % 60)} s"


@contextmanager
def _calling():  # noqa: ANN202
    before = getattr(_bound, "calling", False)
    _bound.calling = True
    try:
        yield
    finally:
        _bound.calling = before


def _named(provider, model: str) -> str:  # noqa: ANN001
    """What a call is logged under. Needle ignores the configured chat model
    (it picks tools in process), so the ledger said "Asked <that model> with
    tools" for a call it never made (INBOX 1345 b)."""
    return "needle" if getattr(provider, "name", "") == "needle" else model


def _origin_of(scope) -> str:  # noqa: ANN001
    if not scope:
        return "app"
    path = str(scope.get("path") or "")
    if path.rstrip("/").endswith(_BY_THE_APP):
        return "app"
    return "outside" if _outside(path) else "you"


def _why_of(scope) -> str:  # noqa: ANN001
    return {"you": "Your request needed the model.", "outside": "An outside program asked for it."}.get(_origin_of(scope), "")


def _short(model: str) -> str:
    """A llama.cpp server names its model by the whole path of its file: the status bar says the model, as the page's own
    `shortModelName` does, not the folder it sits in."""
    text = str(model or "")
    if not text.lower().endswith(".gguf"):
        return text
    return re.sub(r"[-_.](?:i?q\d\w*|b?f16|f32)$", "", re.split(r"[\\/]", text)[-1][: -len(".gguf")], flags=re.IGNORECASE)


def _open_call(model: str, tools: bool) -> tuple["Run", "Run | None", str]:
    name = _clip(_short(model)) or "the model"
    parent = active()
    own = None
    if parent is None:
        scope = _request_scope.get()
        own = Run("ai-call", None, title=_purpose() or f"AI request to {name}", origin=_origin_of(scope), why=_why_of(scope))
        own.start()
    run = parent or own
    run.say(f"Asked {name}{' with tools' if tools else ''}.")
    return run, own, name


def _unanswered(run, own, name: str, t0: float, exc: BaseException) -> None:  # noqa: ANN001
    run.say(f"{name} did not answer ({_seconds(t0)}).")
    if own is not None:
        own.fail(failure_reason(exc))


def _answered(run, own, name: str, t0: float) -> None:  # noqa: ANN001
    run.say(f"{name} answered in {_seconds(t0)}.")
    if own is not None:
        own.result = f"answered in {_seconds(t0)}"


def model_call(method):  # noqa: ANN001, ANN201
    """Wrap a provider's `chat` or `chat_tools`: every model call is in the
    ledger. Inside a run (a pool job, a chat answer) it adds two timed lines
    to that run; outside one it is a run of its own, named for the request
    that made it, so no AI work happens unseen."""
    tools = "tools" in method.__name__

    def call(self, model, *args, **kwargs):  # noqa: ANN001, ANN202
        if getattr(_bound, "calling", False):
            return method(self, model, *args, **kwargs)
        run, own, name = _open_call(_named(self, model), tools)
        t0 = time.monotonic()
        try:
            with _calling(), bound(own or run):
                reply = method(self, model, *args, **kwargs)
        except BaseException as exc:
            _unanswered(run, own, name, t0, exc)
            raise
        else:
            _answered(run, own, name, t0)
        finally:
            if own is not None:
                own.finish()
        return reply

    call.__name__ = method.__name__
    call.__qualname__ = getattr(method, "__qualname__", method.__name__)
    call.__doc__ = method.__doc__
    call.__wrapped__ = method
    call.ledgered = True
    return call


def model_stream(method):  # noqa: ANN001, ANN201
    """`model_call` for a streamed reply: the run opens at the first chunk
    and ends however the stream does (finished, closed by the reader, or
    raised), so nothing stays "running"."""
    tools = "tools" in method.__name__

    def stream(self, model, *args, **kwargs):  # noqa: ANN001, ANN202
        if getattr(_bound, "calling", False):
            yield from method(self, model, *args, **kwargs)
            return
        run, own, name = _open_call(_named(self, model), tools)
        t0 = time.monotonic()
        source = None
        try:
            with _calling():
                source = iter(method(self, model, *args, **kwargs))
            while True:
                with _calling(), bound(own or run):
                    try:
                        chunk = next(source)
                    except StopIteration:
                        break
                yield chunk
        except GeneratorExit:
            run.say(f"Stopped reading {name} after {_seconds(t0)}.")
            if own is not None:
                own.cancel("closed before it finished")
            raise
        except BaseException as exc:
            _unanswered(run, own, name, t0, exc)
            raise
        else:
            _answered(run, own, name, t0)
        finally:
            close = getattr(source, "close", None)
            if close is not None:
                close()
            if own is not None:
                own.finish()

    stream.__name__ = method.__name__
    stream.__qualname__ = getattr(method, "__qualname__", method.__name__)
    stream.__doc__ = method.__doc__
    stream.__wrapped__ = method
    stream.ledgered = True
    return stream
