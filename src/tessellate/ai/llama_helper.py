"""The built-in model runner: a tiny local HTTP server around llama.cpp (L-chat-873).

Run by the app as a child process (`ai/llama_process.py`), never imported by
it, the same way `ai/captions_helper.py` is:

    python -m tessellate.ai.llama_helper --model PATH --port N --threads T

It speaks the part of the OpenAI dialect `ai/openai_client.py` uses, so the
app talks to it exactly as it talks to llama-server or LM Studio:

  GET  /                     200 (the probe)
  GET  /v1/models            the one loaded model, named by its file
  POST /v1/chat/completions  `messages`, `tools` (a call written as text is lifted
                             into `tool_calls`), `temperature`, `max_tokens`,
                             `stream`; a stream is SSE ending `data: [DONE]`

It binds 127.0.0.1 only and prints its port as its first stdout line. One
lock and one loaded model: a second request waits. The model is an absolute
path to a file that exists; a download is the installer's job (pinned and
checked), so a missing file is refused here.

The engine is `llama-cpp-python` (llama.cpp compiled in, MIT). Everything
else is the standard library, so the dialect is tested with a fake engine and
the suite never imports llama.cpp.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import threading
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import TextIO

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


def _with_calls(result: dict) -> dict:
    choices = [
        {**choice, "message": lifted, "finish_reason": "tool_calls"} if lifted is not choice.get("message") else choice
        for choice in result.get("choices") or []
        for lifted in [lift_tool_calls(choice.get("message") or {})]
    ]
    return {**result, "choices": choices}


def _as_stream(result: dict) -> Iterator[dict]:
    """A tool turn answered whole, then sent as one stream chunk: a call is
    only known once its closing tag is out, so there is nothing to stream early."""
    for n, choice in enumerate(result.get("choices") or []):
        message = choice.get("message") or {}
        delta = {"role": "assistant", "content": message.get("content")}
        if message.get("tool_calls"):
            delta["tool_calls"] = [{"index": i, **call} for i, call in enumerate(message["tool_calls"])]
        yield {"choices": [{"index": n, "delta": delta, "finish_reason": choice.get("finish_reason")}]}


def _answer(complete: Complete, arguments: dict, stream: bool) -> "dict | Iterator[dict]":
    """The engine's answer; a tool turn is answered whole, its text calls lifted."""
    if not arguments.get("tools"):
        return complete(arguments, stream)
    result = _with_calls(dict(complete(arguments, False)))  # type: ignore[arg-type]
    return _as_stream(result) if stream else result


class _Handler(BaseHTTPRequestHandler):
    """The dialect; `make_handler` binds the engine, the model's name and the lock."""

    complete: Complete
    model_name: str
    lock: threading.Lock

    protocol_version = "HTTP/1.1"

    def log_message(self, *args) -> None:  # noqa: ANN002
        return  # stderr is the app's log file; a line per request is noise

    def _json(self, status: int, data: dict) -> None:
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        if self.path in ("/", ""):
            self._json(200, {"ok": True})
        elif self.path.rstrip("/") == "/v1/models":
            self._json(200, {"object": "list", "data": [{"id": self.model_name, "object": "model", "owned_by": "tessellate"}]})
        else:
            self._json(404, {"error": {"message": "not found"}})

    def _body(self) -> dict | None:
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > MAX_BODY:
            return None
        try:
            data = json.loads(self.rfile.read(length))
        except ValueError:
            return None
        return data if isinstance(data, dict) and isinstance(data.get("messages"), list) else None

    def _stream(self, chunks: Iterator[dict]) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        try:
            for chunk in chunks:
                self.wfile.write(b"data: " + json.dumps(chunk).encode("utf-8") + b"\n\n")
                self.wfile.flush()
            self.wfile.write(b"data: [DONE]\n\n")
        except (BrokenPipeError, ConnectionResetError):
            return  # the app stopped reading (Stop): nothing left to send to

    def do_POST(self) -> None:  # noqa: N802
        if self.path.rstrip("/") != "/v1/chat/completions":
            self._json(404, {"error": {"message": "not found"}})
            return
        body = self._body()
        if body is None:
            self._json(400, {"error": {"message": "send JSON with a messages list"}})
            return
        stream = bool(body.get("stream"))
        with self.lock:
            try:
                result = _answer(self.complete, _arguments(body), stream)
                if stream:
                    self._stream({**chunk, "model": self.model_name} for chunk in result)  # type: ignore[union-attr]
                    return
            except Exception as exc:  # noqa: BLE001  # the app reads the message, the helper keeps serving
                self._json(500, {"error": {"message": f"{type(exc).__name__}: {exc}"}})
                return
        #: llama.cpp names the model by its path; the app shows this name, so never a folder.
        result = {**dict(result), "model": self.model_name}  # type: ignore[arg-type]
        self._json(200, result)


def make_handler(complete: Complete, model_name: str, lock: threading.Lock) -> type[BaseHTTPRequestHandler]:
    return type("Handler", (_Handler,), {"complete": staticmethod(complete), "model_name": model_name, "lock": lock})


def serve(complete: Complete, model_name: str, port: int = 0, out: TextIO = sys.stdout) -> ThreadingHTTPServer:
    """Bind 127.0.0.1, print the port, and return the server (not yet serving)."""
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(complete, model_name, threading.Lock()))
    server.daemon_threads = True
    out.write(f"{server.server_address[1]}\n")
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
        sys.stdin.read()
    finally:
        os._exit(0)


def main(argv: list[str] | None = None) -> int:  # pragma: no cover - process plumbing
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", required=True)
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--context", type=int, default=4096)
    parser.add_argument("--exit-on-stdin-close", action="store_true")
    args = parser.parse_args(argv)
    model = Path(args.model)
    if not model.is_absolute() or not model.is_file():
        sys.stderr.write(f"model file not found: {model}\n")
        return 2
    complete = engine(model, args.threads, args.context)
    server = serve(complete, model.stem, args.port)
    if args.exit_on_stdin_close:
        threading.Thread(target=_exit_when_stdin_closes, daemon=True).start()
    server.serve_forever()
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
