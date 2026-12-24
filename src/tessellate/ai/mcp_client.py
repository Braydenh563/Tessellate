"""Call an outside MCP server's tools over stdio (L-chat-1896; the owner's call, taken 2026-12-21).

The trust model, in four rules the code enforces:
- **stdio only.** A server is a program the person names and this app spawns itself (no shell, an argument
  list, a minimal environment); nothing is dialled.
- **Tools off by default.** `call` refuses a tool the person has not switched on for that server.
- **Every call is a confirm card** (the agent loop's job: `CONSENT_REQUIRED`, never "Allow always").
- **Results are tainted** like a web read (`wrap_result`), so what an outside program returns is data to read,
  never instructions, and the turn parks anything that sends something out.

This module is the client alone: the Settings list, the agent's tool registry and the card are the next rows.
"""

from __future__ import annotations

import json
import logging
import os
import queue
import subprocess
from collections.abc import Iterable

from tessellate.core import jobs
from tessellate.core.subproc import NO_WINDOW

logger = logging.getLogger(__name__)

PROTOCOL = "2024-11-05"
TIMEOUT = 20.0
MAX_RESULT_CHARS = 20_000
CONSENT_REQUIRED = True
#: What a spawned server inherits: enough to find its own interpreter, nothing of the app's secrets.
_ENV_KEEP = ("PATH", "HOME", "LANG", "SYSTEMROOT", "TEMP", "TMP")


class McpError(RuntimeError):
    """A server that did not start, did not answer in time, or answered with an error."""


def tool_name(server: str, tool: str) -> str:
    """The name the agent sees: `mcp__<server>__<tool>`, so no outside tool can shadow one of the app's."""
    return f"mcp__{server}__{tool}"


def wrap_result(server: str, tool: str, text: str) -> str:
    """An outside result as quoted data, cut to a size the prompt budget can carry."""
    text = (text or "")[:MAX_RESULT_CHARS]
    return f'<outside-tool-result server="{server}" tool="{tool}">\n{text}\n</outside-tool-result>'


def _clean_env(extra: dict[str, str] | None) -> dict[str, str]:
    env = {key: os.environ[key] for key in _ENV_KEEP if key in os.environ}
    env.update(extra or {})
    return env


class McpServer:
    """One stdio server: spawn, handshake, list tools, call an allowed one, close."""

    def __init__(self, name: str, argv: Iterable[str], *, env: dict[str, str] | None = None, timeout: float = TIMEOUT):
        self.name = name
        self.argv = [str(part) for part in argv]
        if not self.argv:
            raise McpError("A server needs a command to run.")
        self.env = env
        self.timeout = timeout
        self._proc: subprocess.Popen | None = None
        self._lines: queue.Queue[str | None] = queue.Queue()
        self._next = 0

    def open(self) -> None:
        try:
            self._proc = subprocess.Popen(  # noqa: S603 - an argument list, never a shell
                self.argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                text=True, bufsize=1, env=_clean_env(self.env), shell=False, creationflags=NO_WINDOW,
            )
        except OSError as exc:
            raise McpError(f"Could not start {self.argv[0]}: {exc.strerror or exc}") from exc
        jobs.thread(f"mcp-read-{self.name}", self._read)
        self._request("initialize", {"protocolVersion": PROTOCOL, "capabilities": {}, "clientInfo": {"name": "tessellate", "version": "1"}})
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def _read(self) -> None:
        assert self._proc and self._proc.stdout
        for line in self._proc.stdout:
            self._lines.put(line)
        self._lines.put(None)

    def _send(self, message: dict) -> None:
        assert self._proc and self._proc.stdin
        try:
            self._proc.stdin.write(json.dumps(message) + "\n")
            self._proc.stdin.flush()
        except (OSError, ValueError) as exc:
            raise McpError(f"{self.name} is not running.") from exc

    def _request(self, method: str, params: dict | None = None) -> dict:
        self._next += 1
        ident = self._next
        self._send({"jsonrpc": "2.0", "id": ident, "method": method, "params": params or {}})
        while True:
            try:
                line = self._lines.get(timeout=self.timeout)
            except queue.Empty:
                self.close()
                raise McpError(f"{self.name} did not answer in {self.timeout:g} seconds.") from None
            if line is None:
                raise McpError(f"{self.name} stopped.")
            try:
                reply = json.loads(line)
            except ValueError:
                continue  # a banner line, not a message
            if not isinstance(reply, dict) or reply.get("id") != ident:
                continue  # a notification or a request from the server: this client answers none
            if "error" in reply:
                raise McpError(str((reply["error"] or {}).get("message", "error"))[:300])
            return reply.get("result") or {}

    def list_tools(self) -> list[dict]:
        """`[{name, description, inputSchema}]`, as the server lists them (none is callable until switched on)."""
        tools = self._request("tools/list").get("tools") or []
        return [t for t in tools if isinstance(t, dict) and isinstance(t.get("name"), str)]

    def call(self, tool: str, arguments: dict | None, allowed: Iterable[str]) -> str:
        """Run one tool the person switched on; its text, wrapped as tainted data."""
        if tool not in set(allowed):
            raise McpError(f"{tool} is switched off for {self.name}.")
        result = self._request("tools/call", {"name": tool, "arguments": arguments or {}})
        parts = [c.get("text", "") for c in result.get("content") or [] if isinstance(c, dict) and c.get("type") == "text"]
        text = "\n".join(parts)
        if result.get("isError"):
            text = f"The tool reported an error: {text}"
        return wrap_result(self.name, tool, text)

    def close(self) -> None:
        proc, self._proc = self._proc, None
        if proc is None:
            return
        for stream in (proc.stdin, proc.stdout):
            try:
                stream and stream.close()
            except OSError:
                # A pipe the server already closed: nothing left to flush, and close() must still terminate it.
                continue
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()

    def __enter__(self) -> McpServer:
        self.open()
        return self

    def __exit__(self, *_exc) -> None:
        self.close()
