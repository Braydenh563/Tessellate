"""The built-in model runner: a tiny local HTTP server around llama.cpp (L-chat-873).

Run by the app as a child process (`ai/llama_process.py`), never imported by
it, the same way `ai/captions_helper.py` is:

    python -m tessellate.ai.llama_helper --model PATH --threads T

It speaks the part of the OpenAI dialect `ai/openai_client.py` uses, so the
app talks to it exactly as it talks to llama-server or LM Studio:

  GET  /                     200 (the probe)
  GET  /v1/models            the one loaded model, named by its file
  POST /v1/chat/completions  `messages`, `tools` (a call written as text is lifted
                             into `tool_calls`), `temperature`, `max_tokens`,
                             `stream`; a stream is SSE ending `data: [DONE]`

It binds 127.0.0.1 only, on a port the system picks, and prints it as its
first stdout line. Every request must carry the per-start secret the app put
in `TESSELLATE_LLAMA_KEY` (never the command line, which other programs can
read), so nothing else on this computer can use the model or read through it.
One lock and one loaded model: a second request waits. The model is an absolute
path to a file that exists; a download is the installer's job (pinned and
checked), so a missing file is refused here.

The engine is `llama-cpp-python` (llama.cpp compiled in, MIT). Everything
else is the standard library, so the dialect is tested with a fake engine and
the suite never imports llama.cpp.
"""

from __future__ import annotations

import argparse
import hmac
import json
import logging
import os
import re
import sys
import threading
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import TextIO

KEY_ENV = "TESSELLATE_LLAMA_KEY"

logger = logging.getLogger(__name__)
MAX_BODY = 8 * 1024 * 1024
#: The request fields handed to the engine; anything else is dropped.
PASSED = ("messages", "tools", "tool_choice", "temperature", "top_p", "max_tokens", "stop", "seed")

#: (the request's fields, stream) -> one completion dict, or the stream's chunks.
Complete = Callable[[dict, bool], "dict | Iterator[dict]"]


def _arguments(body: dict) -> dict:
    return {k: body[k] for k in PASSED if k in body and body[k] is not None}


_CALL_BLOCK = re.compile(r"<tool_call>\s*(.*?)\s*</tool_call>", re.DOTALL)


def _call_body(text: str) -> dict | None:
    """One `<tool_call>` body as a call. llama-cpp-python 0.3.38 renders Qwen's
    tool prompt with its braces doubled, so a small model copies them
    (`{{"name": ...}}}`, measured 2026-12-21): one brace off each end is tried too."""
    for candidate in (text, text[1:-1] if text.startswith("{{") and text.endswith("}") else ""):
        try:
            found = json.loads(candidate)
        except ValueError:
            continue
        if isinstance(found, dict) and isinstance(found.get("name"), str):
            return found
    return None


def lift_tool_calls(message: dict) -> dict:
    """The engine leaves a Hermes-style call as text in `content`; the app reads
    `tool_calls`. Lifted here, in the adapter, so the wire is plain OpenAI."""
    content = str(message.get("content") or "")
    calls = []
    for n, body in enumerate(_CALL_BLOCK.findall(content)):
        found = _call_body(body)
        if found is not None:
            arguments = found.get("arguments") or found.get("parameters") or {}
            calls.append({"id": f"call_{n}", "type": "function", "function": {
                "name": found["name"], "arguments": arguments if isinstance(arguments, str) else json.dumps(arguments)}})
    if not calls:
        return message
    rest = _CALL_BLOCK.sub("", content).strip()
    return {**message, "content": rest or None, "tool_calls": calls}


_TAG = "<tool_call>"


def _with_calls(result: dict) -> dict:
    choices = [
        {**choice, "message": lifted, "finish_reason": "tool_calls"} if lifted is not choice.get("message") else choice
        for choice in result.get("choices") or []
        for lifted in [lift_tool_calls(choice.get("message") or {})]
    ]
    return {**result, "choices": choices}


def _held(text: str) -> int:
    """How many characters at the end of `text` could be the start of a call's tag."""
    return next((n for n in range(min(len(text), len(_TAG) - 1), 0, -1) if _TAG.startswith(text[-n:])), 0)


def _delta(delta: dict, finish: str | None = None) -> dict:
    return {"choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}


def _gated(chunks: Iterator[dict]) -> Iterator[dict]:
    """A streamed tool turn: words go out as they come, a `<tool_call>` is held
    until it is whole and sent as `tool_calls`. While one is held, an empty
    chunk goes out per token, so a Stop is noticed and the model stops."""
    text, sent, finish = "", 0, "stop"
    for chunk in chunks:
        for choice in chunk.get("choices") or []:
            delta = choice.get("delta") or {}
            finish = choice.get("finish_reason") or finish
            if delta.get("tool_calls"):  # an engine that parses calls itself
                yield _delta({"tool_calls": delta["tool_calls"]})
            text += delta.get("content") or ""
            start = text.find(_TAG)
            upto = start if start >= 0 else len(text) - _held(text)
            yield _delta({"content": text[sent:upto]} if upto > sent else {})
            sent = max(sent, upto)
    message = lift_tool_calls({"content": text[sent:]})
    calls = [{"index": i, **call} for i, call in enumerate(message.get("tool_calls") or [])]
    delta = {"tool_calls": calls} if calls else {}
    if message.get("content"):
        delta["content"] = message["content"]
    yield _delta(delta, "tool_calls" if calls else finish)


def _answer(complete: Complete, arguments: dict, stream: bool) -> "dict | Iterator[dict]":
    """The engine's answer, with a tool turn's text calls lifted."""
    result = complete(arguments, stream)
    if not arguments.get("tools"):
        return result
    return _gated(result) if stream else _with_calls(dict(result))  # type: ignore[arg-type]


class _Handler(BaseHTTPRequestHandler):
    """The dialect; `make_handler` binds the engine, the model's name and the lock."""

    complete: Complete
    model_name: str
    lock: threading.Lock
    key: str

    protocol_version = "HTTP/1.1"

    def log_message(self, *args) -> None:  # noqa: ANN002
        return  # stderr is the app's log file; a line per request is noise

    def _json(self, status: int, data: dict) -> None:
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        if self.close_connection:  # or the client reuses the socket just closed
            self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def _length(self) -> int:
        """The body's length, 0 for one that is not a plain number (a negative one would read until the caller hangs up)."""
        said = self.headers.get("Content-Length") or ""
        return int(said) if said.isascii() and said.isdigit() else 0

    def _allowed(self) -> bool:
        if not self.key or hmac.compare_digest(self.headers.get("Authorization", "").encode(), f"Bearer {self.key}".encode()):
            return True
        self.close_connection = True
        #: Read what was sent first: closing on an unread body resets the connection and the 401 is lost.
        self.rfile.read(min(self._length(), MAX_BODY))
        self._json(401, {"error": {"message": "not allowed"}})
        return False

    def do_GET(self) -> None:  # noqa: N802
        if not self._allowed():
            return
        if self.path in ("/", ""):
            self._json(200, {"ok": True})
        elif self.path.rstrip("/") == "/v1/models":
            self._json(200, {"object": "list", "data": [{"id": self.model_name, "object": "model", "owned_by": "tessellate"}]})
        else:
            self._json(404, {"error": {"message": "not found"}})

    def _body(self) -> dict | None:
        length = self._length()
        if length <= 0 or length > MAX_BODY:
            return None
        try:
            data = json.loads(self.rfile.read(length))
        except ValueError:
            return None
        return data if isinstance(data, dict) and isinstance(data.get("messages"), list) else None

    def _event(self, data: dict) -> None:
        self.wfile.write(b"data: " + json.dumps(data).encode("utf-8") + b"\n\n")
        self.wfile.flush()

    def _stream(self, arguments: dict) -> None:
        """SSE. The headers go before the lock, so a queued request shows it was
        taken, and one stopped while queued is found out before it generates."""
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        try:
            with self.lock:
                self.wfile.write(b": working\n\n")
                self.wfile.flush()
                try:
                    for chunk in _answer(self.complete, arguments, True):
                        self._event({**chunk, "model": self.model_name})  # type: ignore[dict-item]
                except (BrokenPipeError, ConnectionResetError):
                    raise
                except Exception as exc:  # noqa: BLE001  # said to the app, and the helper keeps serving
                    logger.warning("answer failed: %s", type(exc).__name__)
                    self._event({"error": {"message": f"{type(exc).__name__}: {exc}"}})
                    return
            self.wfile.write(b"data: [DONE]\n\n")
        except (BrokenPipeError, ConnectionResetError):
            return  # the app stopped reading (Stop): leaving the loop stops the model

    def do_POST(self) -> None:  # noqa: N802
        if not self._allowed():
            return
        if self.path.rstrip("/") != "/v1/chat/completions":
            self._json(404, {"error": {"message": "not found"}})
            return
        body = self._body()
        if body is None:
            self._json(400, {"error": {"message": "send JSON with a messages list"}})
            return
        if body.get("stream"):
            self._stream(_arguments(body))
            return
        with self.lock:
            try:
                result = _answer(self.complete, _arguments(body), False)
            except Exception as exc:  # noqa: BLE001  # the app reads the message, the helper keeps serving
                logger.warning("answer failed: %s", type(exc).__name__)
                self._json(500, {"error": {"message": f"{type(exc).__name__}: {exc}"}})
                return
        #: llama.cpp names the model by its path; the app shows this name, so never a folder.
        self._json(200, {**dict(result), "model": self.model_name})  # type: ignore[arg-type]


def make_handler(complete: Complete, model_name: str, lock: threading.Lock, key: str = "") -> type[BaseHTTPRequestHandler]:
    fields = {"complete": staticmethod(complete), "model_name": model_name, "lock": lock, "key": key}
    return type("Handler", (_Handler,), fields)


def serve(complete: Complete, model_name: str, port: int = 0, out: TextIO | None = None, key: str = "") -> ThreadingHTTPServer:
    """Bind 127.0.0.1, say the port, and return the server (not yet serving)."""
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(complete, model_name, threading.Lock(), key))
    server.daemon_threads = True
    line = f"{server.server_address[1]}\n"
    if out is None:
        #: Descriptor 1, not `sys.stdout`: the packaged app has no console and
        #: points `sys.stdout` at a log file, while the app reads the pipe.
        os.write(1, line.encode())
    else:
        out.write(line)
        out.flush()
    return server


def engine(model: Path, threads: int, context: int) -> Complete:  # pragma: no cover - needs llama.cpp
    from llama_cpp import Llama

    llm = Llama(model_path=str(model), n_ctx=context, n_threads=threads, verbose=False)

    def complete(arguments: dict, stream: bool) -> dict | Iterator[dict]:
        return llm.create_chat_completion(stream=stream, **arguments)

    return complete


def _exit_when_stdin_closes() -> None:  # pragma: no cover - process plumbing
    try:
        while os.read(0, 4096):  # descriptor 0: a windowed build has no `sys.stdin`
            pass
    finally:
        os._exit(0)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", required=True)
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--context", type=int, default=4096)
    parser.add_argument("--exit-on-stdin-close", action="store_true")
    args = parser.parse_args(argv)
    key = os.environ.pop(KEY_ENV, "")
    if not key:  # started by hand: without the secret any program here could use the model
        sys.stderr.write(f"{KEY_ENV} is not set\n")
        return 2
    model = Path(args.model)
    if not model.is_absolute() or not model.is_file():
        sys.stderr.write(f"model file not found: {model}\n")
        return 2
    complete = engine(model, args.threads, args.context)
    server = serve(complete, model.stem, args.port, key=key)
    if args.exit_on_stdin_close:
        threading.Thread(target=_exit_when_stdin_closes, daemon=True).start()
    server.serve_forever()
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
