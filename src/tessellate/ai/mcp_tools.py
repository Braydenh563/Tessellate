"""Outside MCP servers as agent tools (L-chat-2033): the saved list, the registry entries, the call.

The person adds a server in Settings, Tools (a name and a command, on this computer only) and switches on the
tools they want; none is on by default. Each switched-on tool enters the agent's registry as `mcp__<server>__<tool>`
and is `destructive`, so every call parks for a confirm card and "approved" runs never skip it. A result is tainted
(`mark_outside`), so the turn parks anything that sends something out. The Offline lock removes them all: a spawned
program can dial out, which the lock cannot see.
"""

from __future__ import annotations

import re
import shlex

from tessellate.ai import mcp_client
from tessellate.ai.mcp_client import McpError, McpServer
from tessellate.ai.tools import _common
from tessellate.ai.tools._common import ToolError, ToolSpec
from tessellate.core import deps, egress

PREF = "mcp_servers"
PREFIX = "mcp__"
NAME_MAX = 24
_NAME = re.compile(rf"^[a-z0-9][a-z0-9-]{{0,{NAME_MAX - 1}}}$")
_EMPTY_SCHEMA = {"type": "object", "properties": {}}


def _config():
    return deps.peek_config() or deps.get_config()


def load() -> list[dict]:
    rows = _config().get_preference(PREF, []) or []
    return [row for row in rows if isinstance(row, dict) and row.get("name")]


def _save(rows: list[dict]) -> None:
    _config().set_preference(PREF, rows)
    sync()


def find(name: str) -> dict:
    for row in load():
        if row["name"] == name:
            return row
    raise ToolError(f"There is no outside server called {name[:40]}.")


MAX_SERVERS = 20


def add(name: str, command: str) -> dict:
    name = (name or "").strip().lower()
    if not _NAME.match(name):
        raise ToolError(f"Name it with letters, numbers and dashes, up to {NAME_MAX} characters.")
    try:
        argv = shlex.split(command or "")
    except ValueError:
        argv = []
    if not argv:
        raise ToolError("Give the command that starts the server.")
    rows = load()
    if any(row["name"] == name for row in rows):
        raise ToolError(f"{name} is already in the list.")
    if len(rows) >= MAX_SERVERS:
        raise ToolError(f"The list holds at most {MAX_SERVERS} outside servers. Remove one first.")
    row = {"name": name, "command": " ".join(shlex.quote(part) for part in argv), "tools": [], "enabled": []}
    _save([*rows, row])
    return row


def remove(name: str) -> None:
    find(name)
    _save([row for row in load() if row["name"] != name])


def set_enabled(name: str, tools: list[str]) -> dict:
    row = find(name)
    known = {t["name"] for t in row.get("tools") or []}
    row["enabled"] = sorted(set(tools) & known)
    _save([row if r["name"] == name else r for r in load()])
    return row


def refresh(name: str) -> dict:
    """Start the server once and keep the tools it lists. Newly listed tools stay off; ones that vanished leave the switches."""
    row = find(name)
    if egress.offline_lock():
        raise ToolError("The Offline lock is on, so outside servers do not start.")
    try:
        with McpServer(name, shlex.split(row["command"])) as server:
            listed = server.list_tools()
    except McpError as exc:
        raise ToolError(str(exc)) from exc
    row["tools"] = [{"name": t["name"], "description": str(t.get("description") or "")[:200]} for t in listed][:50]
    row["enabled"] = [t for t in row.get("enabled") or [] if t in {x["name"] for x in row["tools"]}]
    row["schemas"] = {t["name"]: t.get("inputSchema") for t in listed if isinstance(t.get("inputSchema"), dict)}
    _save([row if r["name"] == name else r for r in load()])
    return row


def public(row: dict) -> dict:
    return {"name": row["name"], "command": row["command"], "tools": row.get("tools") or [], "enabled": row.get("enabled") or []}


def _handler(server: str, tool: str):
    def run(_session, args: dict) -> dict:
        if egress.offline_lock():
            raise ToolError("The Offline lock is on, so outside servers do not run.")
        row = find(server)
        arguments = {k: v for k, v in (args or {}).items() if not k.startswith("__")}
        try:
            with McpServer(server, shlex.split(row["command"])) as running:
                text = running.call(tool, arguments, row.get("enabled") or [])
        except McpError as exc:
            raise ToolError(str(exc)) from exc
        _common.mark_outside()
        return {"result": text, "label": f"ph:plug Ran {tool} on {server}"}

    return run


def sync() -> None:
    """Make the registry hold exactly the tools switched on now (none under the Offline lock)."""
    from tessellate.ai.tools.tool_table import TOOLS

    for key in [k for k in TOOLS if k.startswith(PREFIX)]:
        del TOOLS[key]
    if egress.offline_lock():
        return
    for row in load():
        schemas = row.get("schemas") or {}
        listed = {t["name"]: t for t in row.get("tools") or []}
        for tool in row.get("enabled") or []:
            if tool not in listed:
                continue
            name = mcp_client.tool_name(row["name"], tool)
            schema = schemas.get(tool)
            TOOLS[name] = ToolSpec(
                name=name,
                description=f"(Outside tool from {row['name']}.) {listed[tool]['description']}"[:260],
                parameters=schema if isinstance(schema, dict) and schema.get("type") == "object" else _EMPTY_SCHEMA,
                handler=_handler(row["name"], tool),
                destructive=True,
            )
