"""A stdio MCP (Model Context Protocol) server over this app's own tool
registry (ROADMAP.md item 38, ANALYSIS.md §60).

Why expose rather than consume: this app already has a local-process trust
boundary: anyone who can run a process on this machine can already open
`tessellate.db` directly: so a *stdio* server needs no new trust model, it's
the same boundary the app's own SQLite file already sits behind. Consuming
an external MCP server is the harder half (BACKLOG.md §29's missing trust
model for tool calls arriving *from* somewhere else) and is deliberately
not attempted here.

Only non-destructive, currently-enabled tools are offered. `ai.tools`'s own
`destructive` flag exists because a destructive tool needs a human to see
and confirm it before it runs, the chat UI does that with a confirm card
(`agent.py`'s tool loop parks it rather than running it), but a bare
`execute_tool()` call has no such gate built in, and an MCP client (Claude
Desktop, or anything else) has no confirm card to show. So the safe default
here is to never even list `delete_note`/`delete_tag`/`delete_category`/
`delete_document`/`delete_skill`/`merge_categories`, rather than run one
unconfirmed. `tool_enabled()` is reused as-is, so a tool the user turned off
in Settings -> Tools (including the `web_search`/`read_url` online opt-in)
is invisible here too, the same as it already is to the in-app chat model.

Run with `python -m tessellate.mcp_server`, with `TESSELLATE_DATA_DIR` set the
same way the main app expects, it operates on the same notebook, not a
second one. The packaged app runs the same loop as `Tessellate --mcp`.

Besides tools it serves **resources** (notes, `memorymap://note/<id>`, read
through the `list_notes` and `get_note` tools so the private-note guard and the
Settings switches apply unchanged) and **prompts** (the saved skills, filled
the way a skill run fills them). Both stay stdio and read-only: a prompt is
text for the client's model to act on with the tools listed above, never a run.
"""

from __future__ import annotations

import hmac
import json
import logging
import os
import re
import sys
from contextvars import ContextVar
from typing import TextIO

from tessellate.ai import tools, wiring
from tessellate.core import deps, egress, first_line

wiring.register()
logger = logging.getLogger(__name__)

#: Newest first. `initialize` answers with the client's own version when it is
#: one of these (the spec's negotiation), else the newest we speak. The
#: default for a client that names none stays the oldest, as before.
SUPPORTED_PROTOCOLS = ("2025-06-18", "2025-03-26", "2024-11-05")
PROTOCOL_VERSION = "2024-11-05"
SERVER_NAME = "memorymap-ai"
SERVER_VERSION = "0.1.0"


#: Tools that mean something only inside the chat window. `ends_turn` is the
#: registry's own mark for "stops and waits for the person" (`ask_user`,
#: `make_plan`, `run_skill`, `compress_chat`): a bare client has no card to
#: answer, so the call would park for ever. The two names are read-only but
#: describe this app's own screens and one conversation's history.
CHAT_ONLY = frozenset({"get_app_navigation", "search_chat_history", "find_on_screen"})


#: The HTTP client a request came from (`routes_mcp`, INBOX 1860): its name and
#: whether its token may change notes. Per request, so two clients at once never
#: see each other's; unset over stdio, where the Settings switch and
#: `initialize`'s client name decide.
_caller: ContextVar[dict | None] = ContextVar("mcp_caller", default=None)


def writes_allowed() -> bool:
    """Whether an outside client may change notes. Off until the person turns
    it on (audit 1028 K13): a prompt-injected client could otherwise edit notes
    silently, and the activity panel is the only trace. Over HTTP the token
    decides: it was made able to write, or it was not."""
    caller = _caller.get()
    if caller is not None:
        return bool(caller.get("writes"))
    return bool(deps.get_config().get_preference("mcp_writes_enabled", False))


def _who() -> str:
    caller = _caller.get()
    if caller is not None:
        return caller.get("name") or "mcp client"
    return _client["name"] or "mcp client"


def _scope() -> dict | None:
    """The HTTP client's note scope (core/mcp_scope.py), or None for the whole notebook."""
    from tessellate.core import mcp_scope

    caller = _caller.get()
    scope = (caller or {}).get("scope")
    return None if mcp_scope.is_whole(scope) else mcp_scope.clean(scope)


def handle_as(caller: dict, message) -> dict | None:  # noqa: ANN001  # any JSON value
    """`handle_request` for one HTTP client (`{"name", "writes", "scope"}`).

    A scoped client's ids are worked out once per message and set where the
    reading tools' one gate reads them (`mcp_scope.current`)."""
    from tessellate.core import mcp_scope

    mark = _caller.set(caller)
    ids = None
    try:
        if (scope := _scope()) is not None:
            with deps.get_db().session() as session:
                ids = mcp_scope.note_ids(session, scope)
        scoped = mcp_scope.current.set(ids)
        try:
            return handle_request(message)
        finally:
            mcp_scope.current.reset(scoped)
    finally:
        _caller.reset(mark)


def offered_tools() -> list[tools.ToolSpec]:
    """Every tool this server will list and run: not destructive, not
    interactive, not turned off in Settings -> Tools, and, unless writes are
    switched on, read-only; a writer gets only `NOTE_WRITES`. A scoped token gets only the tools its scope can
    hold (`mcp_scope.SCOPED_TOOLS`)."""
    from tessellate.core import mcp_scope

    writes = writes_allowed()
    allowed = mcp_scope.SCOPED_TOOLS if _scope() is not None else None
    return [
        spec
        for spec in tools.TOOLS.values()
        if not spec.destructive
        and not spec.ends_turn
        and spec.name not in CHAT_ONLY
        and tools.tool_enabled(spec.name)
        and (_is_read_only(spec) or (writes and spec.name in NOTE_WRITES))
        and (allowed is None or spec.name in allowed)
    ]


#: One token per notebook, made on first use and shown in the snippet Settings
#: hands an outside client (Q22, owner 2026-11-11). The client passes it back
#: as `TESSELLATE_MCP_TOKEN`; a process that does not has no way to read or
#: change notes through this server, so "any local process" stops being enough.
TOKEN_ENV = "TESSELLATE_MCP_TOKEN"
NOT_AUTHORISED = -32001
#: Set by `serve()` once, from the environment; `handle_request` stays pure.
_auth = {"denied": ""}


def token() -> str:
    """This notebook's MCP token, made and kept (as a secret setting) on first ask."""
    import secrets

    config = deps.get_config()
    value = str(config.get_preference("mcp_token", "") or "")
    if not value:
        value = secrets.token_urlsafe(32)
        config.set_preference("mcp_token", value)
    return value


def client_setup(token_value: str | None = None) -> dict:
    """Everything a client needs to start this server: the snippet Settings,
    Tools it can use shows and `--print-config` prints, from one place so the
    two cannot differ. This interpreter (a client's own `python` rarely has
    the app's packages) and this notebook's folder, so it opens the same
    notes; the packaged app answers with its own `--mcp` flag, since its exe
    is the interpreter and takes only its own flags."""
    from tessellate.core.config import resolved_data_dir

    env = {"TESSELLATE_DATA_DIR": str(resolved_data_dir()), TOKEN_ENV: token() if token_value is None else token_value}
    data_dir = env["TESSELLATE_DATA_DIR"]
    if getattr(sys, "frozen", False):
        return {
            "installed": True,
            "command": "Tessellate --mcp",
            "config": {"command": sys.executable, "args": ["--mcp"], "env": env},
            "skill": skill_md([sys.executable], data_dir),
        }
    return {
        "installed": True,
        "command": "python -m tessellate.mcp_server",
        "config": {"command": sys.executable, "args": ["-m", "tessellate.mcp_server"], "env": env},
        "skill": skill_md([sys.executable, "-m", "tessellate"], data_dir),
    }


def print_config(out: TextIO) -> int:
    """`--print-config`: the JSON to paste into a client's `mcpServers`, with
    the real paths and this notebook's token, then exit. Nothing is served and
    nothing leaves this computer; the token is made on the first ask, as
    Settings does (the output is a secret: keep it out of a shared screen)."""
    deps.init_app_state()
    out.write(json.dumps({"mcpServers": {"tessellate": client_setup()["config"]}}, indent=2) + "\n")
    return 0


def _check_token(given: str) -> str:
    """Empty when `given` is this notebook's token, else what to tell the client."""
    expected = str(deps.get_config().get_preference("mcp_token", "") or "")
    if not expected:
        return "The tool server has no token yet. Open Settings, Tools it can use, and copy the connection snippet into your client."
    if not hmac.compare_digest(given.encode(), expected.encode()):
        return f"The tool server needs {TOKEN_ENV} set to this notebook's token. Open Settings, Tools it can use, and copy the connection snippet."
    return ""


#: Tools that change nothing, so a client may auto-approve them. The registry
#: already lists the writers (`tools.WRITE_TOOLS`, the list the agent loop
#: trusts); `save_user_preference` writes a preference and is not in it.
#: `destructiveHint` is False for everything offered here by construction
#: (the spec's default is True, which would make a client ask before a
#: harmless note edit).
_ALSO_WRITES = frozenset({"save_user_preference"})


#: The writes a token made with "Can add and change notes" gets: notes and
#: documents and their filing, nothing else (L-chat-509). A writer token
#: used to get every non-destructive write (73 tools), so an outside program
#: could switch the night run on (`set_setting`), plant a skill (`save_skill`),
#: or rewrite chats, goals, reminders and boards under a label that named
#: only notes. Settings, skills, chats, goals, reminders, boards and the
#: learned audits are not offered to any token.
NOTE_WRITES = frozenset({
    "create_note", "edit_note", "archive_note", "restore_note", "tag_note",
    "link_notes", "unlink_notes", "create_category", "create_document", "edit_document",
})


def _is_read_only(spec: tools.ToolSpec) -> bool:
    return spec.name not in tools.WRITE_TOOLS and spec.name not in _ALSO_WRITES


def _annotations(spec: tools.ToolSpec) -> dict:
    return {
        "readOnlyHint": _is_read_only(spec),
        "destructiveHint": bool(spec.destructive),
        "openWorldHint": spec.name in tools.ONLINE_TOOLS,
    }


NOTE_URI = re.compile(r"^memorymap://note/(\d+)$")
#: Notes per `resources/list` page (the registry's own page maximum), and the
#: JSON-RPC code the spec gives a resource that is not there.
RESOURCE_PAGE = 25
RESOURCE_NOT_FOUND = -32002
INVALID_PARAMS = -32602
INVALID_REQUEST = -32600
INTERNAL_ERROR = -32603


def _resources_offered() -> bool:
    names = {spec.name for spec in offered_tools()}
    return {"list_notes", "get_note"} <= names


def _run_tool(name: str, arguments: dict) -> dict:
    """One offered tool, run against a fresh session, its plain result."""
    session = deps.get_db().session()
    try:
        return tools.execute_tool(session, name, arguments, agent=_who())
    finally:
        session.close()


def _first_line(text: str, limit: int = 80) -> str:
    line = first_line.of(text)
    line = line.lstrip("#").strip()
    return line[:limit] or "Untitled note"


def _resources_list(params: dict) -> dict:
    if not _resources_offered():
        return {"resources": []}
    try:
        offset = max(0, int((params or {}).get("cursor") or 0))
    except (TypeError, ValueError):
        offset = 0
    result = _run_tool("list_notes", {"limit": RESOURCE_PAGE, "offset": offset})
    resources = [
        {
            "uri": f"memorymap://note/{note['id']}",
            "name": _first_line(note.get("content", "")),
            "description": " · ".join(
                part for part in (f"Note #{note['id']}", note.get("category") or "") if part
            ),
            "mimeType": "text/markdown",
        }
        for note in result.get("notes", [])
    ]
    page = {"resources": resources}
    if result.get("has_more") and result.get("next_offset") is not None:
        page["nextCursor"] = str(result["next_offset"])
    return page


def _resource_templates() -> dict:
    if not _resources_offered():
        return {"resourceTemplates": []}
    return {
        "resourceTemplates": [
            {
                "uriTemplate": "memorymap://note/{id}",
                "name": "A note",
                "description": "One note in full, by its number.",
                "mimeType": "text/markdown",
            }
        ]
    }


def _whole_note(note: dict) -> str:
    """All of a note `get_note` gave the first part of: a resource is one note in full."""
    text, step, last = note["content"], len(note["content"]), note
    while last.get("truncated") and step and len(last["content"]) == step:
        last = _run_tool("get_note", {"id": note["id"], "start": len(text)})
        if "content" not in last or not last.get("part", "").startswith(f"This is characters {len(text) + 1:,} "):
            break
        text += last["content"]
    return text


def _resources_read(params: dict) -> tuple[dict | None, str]:
    """(`result`, "") or (None, why)."""
    uri = str((params or {}).get("uri") or "")
    match = NOTE_URI.match(uri)
    if not match or not _resources_offered():
        return None, f"No resource at {uri or 'that address'}."
    note = _run_tool("get_note", {"id": int(match.group(1))})
    if not isinstance(note, dict) or "error" in note or "content" not in note:
        return None, f"No resource at {uri}."
    note["content"] = _whole_note(note)
    tags = ", ".join(note.get("tags") or [])
    head = [f"Note #{note['id']}"]
    if note.get("category"):
        head.append(f"category: {note['category']}")
    if tags:
        head.append(f"tags: {tags}")
    text = f"<!-- {' · '.join(head)} -->\n\n{note['content']}"
    return {"contents": [{"uri": uri, "mimeType": "text/markdown", "text": text}]}, ""


def _skills() -> list[dict]:
    """The saved skills a client may read: none for a scoped token (L-general-3824). A skill is words about the
    whole notebook and belongs to no category, so there is nothing to check it against."""
    from tessellate.ai import skills

    if _scope() is not None:
        return []
    return skills.catalog(deps.get_config(), set(tools.TOOLS))


def _prompts_list() -> dict:
    return {
        "prompts": [
            {
                "name": skill["name"],
                "description": skill.get("description") or skill.get("when_to_use") or skill.get("prompt", "")[:120],
                "arguments": [
                    {
                        "name": item["name"],
                        "description": item.get("label", ""),
                        "required": bool(item.get("required")) and not item.get("default"),
                    }
                    for item in skill.get("inputs") or []
                ],
            }
            for skill in _skills()
        ]
    }


def _prompts_get(params: dict) -> tuple[dict | None, str]:
    from tessellate.ai import skills

    name = str((params or {}).get("name") or "")
    skill = next((s for s in _skills() if s["name"] == name), None)
    if skill is None:
        return None, f"There is no skill called '{name}'."
    given = (params or {}).get("arguments")
    given = given if isinstance(given, dict) else {}
    missing = skills.missing_inputs(skill, given)
    if missing:
        return None, "Missing: " + ", ".join(missing) + "."
    text = skills.run_instruction(skill, skills.input_values(skill, given))
    return {
        "description": skill.get("description", ""),
        "messages": [{"role": "user", "content": {"type": "text", "text": text}}],
    }, ""


def _error(msg_id, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": message}}


def _tool_list_payload() -> list[dict]:
    return [
        {
            "name": spec.name,
            "description": spec.description,
            "inputSchema": spec.parameters,
            "annotations": _annotations(spec),
        }
        for spec in offered_tools()
    ]


_ICON_PREFIX = re.compile(r"^ph:[\w-]+\s*")


def _clean_label(result):  # noqa: ANN001  # whatever the tool returned
    """The app's `label` leads with an icon token (`ph:folders Listed your
    categories`) for its own UI; an outside client reads that as text."""
    if isinstance(result, dict) and isinstance(result.get("label"), str):
        result = {**result, "label": _ICON_PREFIX.sub("", result["label"])}
    return result


#: Who is on the other end, from `initialize`'s `clientInfo.name` (H4): every
#: write a tool call makes is filed under it in the event log, so the activity
#: panel says "Claude Desktop" rather than "Atlas" for a change Atlas never made.
_client = {"name": ""}


def _call_tool(name: str, arguments: dict) -> dict:
    """Runs one tool call against a fresh session, in MCP's own result
    shape (a `content` list plus `isError`, not this app's own
    `{"error": ...}` convention `execute_tool` returns internally)."""
    if name not in {spec.name for spec in offered_tools()}:
        return {
            "content": [{"type": "text", "text": f"Unknown or unavailable tool '{name}'"}],
            "isError": True,
        }
    from tessellate.core import mcp_scope

    session = deps.get_db().session()
    try:
        scope = _scope()
        why = mcp_scope.write_refusal(session, scope, name, arguments or {}) if scope is not None else ""
        result = {"error": why} if why else tools.execute_tool(session, name, arguments or {}, agent=_who())
        if not why and name in tools.WRITE_TOOLS:
            _stamp_outside_writer(session, arguments or {}, result)
    finally:
        session.close()
    result = _clean_label(result)
    is_error = isinstance(result, dict) and "error" in result
    return {"content": [{"type": "text", "text": json.dumps(result)}], "isError": is_error}


def _stamp_outside_writer(session, arguments: dict, result: object) -> None:  # noqa: ANN001
    """A note an outside client wrote or edited is somebody else's text: say so (`source_path`), so the in-app
    agent that reads it later treats its turn as holding outside words (`manager.came_from_outside`, audit
    2026-12-21, H4). Best effort: the tool already ran, and a failure here must not hide its result."""
    from tessellate.core.database import Entry

    ids = {arguments.get("note_id"), result.get("id") if isinstance(result, dict) else None} - {None}
    try:
        for note_id in ids:
            entry = session.get(Entry, int(note_id)) if str(note_id).isdigit() else None
            if entry is not None and not entry.source_path:
                entry.source_path = f"mcp:{_who()}"[:500]
        session.commit()
    except Exception:  # noqa: BLE001
        session.rollback()
        logger.warning("could not mark a note written by an outside client", exc_info=True)


class _Refused(Exception):
    """A method that answers with a JSON-RPC error rather than a result."""

    def __init__(self, code: int, why: str) -> None:
        super().__init__(why)
        self.code = code
        self.why = why


def _initialize(message: dict) -> dict:
    params = message.get("params") or {}
    info = params.get("clientInfo") or {}
    if _caller.get() is None:  # an HTTP client is named by its token, not here
        _client["name"] = str(info.get("name") or "") if isinstance(info, dict) else ""
    asked = params.get("protocolVersion")
    if asked in SUPPORTED_PROTOCOLS:
        version = asked
    elif asked:
        version = SUPPORTED_PROTOCOLS[0]
    else:
        version = PROTOCOL_VERSION
    capabilities: dict = {"tools": {}}
    if _scope() is None:
        capabilities["prompts"] = {}
    if _resources_offered():
        capabilities["resources"] = {}
    answer = {
        "protocolVersion": version,
        "capabilities": capabilities,
        "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
    }
    if (scope := _scope()) is not None:
        from tessellate.core import mcp_scope

        answer["instructions"] = f"This link reaches only {mcp_scope.describe(scope)}. A new note must be filed inside that."
    return answer


def _tools_call(message: dict) -> dict:
    params = message.get("params") or {}
    arguments = params.get("arguments") or {}
    if not isinstance(arguments, dict) or not isinstance(params.get("name", ""), str):
        raise _Refused(INVALID_PARAMS, "name must be a string and arguments an object")
    return _call_tool(params.get("name", ""), arguments)


def _resources_read_method(message: dict) -> dict:
    result, why = _resources_read(message.get("params") or {})
    if result is None:
        raise _Refused(RESOURCE_NOT_FOUND, why)
    return result


def _prompts_get_method(message: dict) -> dict:
    result, why = _prompts_get(message.get("params") or {})
    if result is None:
        raise _Refused(INVALID_PARAMS, why)
    return result


#: Each method's answer. Notifications that get no reply are not here: they
#: fall to the same `None` an unknown notification does.
_METHODS = {
    "initialize": _initialize,
    "ping": lambda message: {},
    "tools/list": lambda message: {"tools": _tool_list_payload()},
    "tools/call": _tools_call,
    "resources/list": lambda message: _resources_list(message.get("params") or {}),
    "resources/templates/list": lambda message: _resource_templates(),
    "resources/read": _resources_read_method,
    "prompts/list": lambda message: _prompts_list(),
    "prompts/get": _prompts_get_method,
}


def handle_request(message: dict) -> dict | None:
    """One JSON-RPC message in, one response out, or `None` for a
    notification, which gets no reply at all (a bare `id`-less message, per
    JSON-RPC 2.0). Kept pure, no stdio touched here, so the protocol
    logic is directly testable without a real subprocess or a live client.
    """
    if not isinstance(message, dict):
        return _error(None, INVALID_REQUEST, "A JSON-RPC message is an object")
    method = message.get("method")
    msg_id = message.get("id")
    is_notification = "id" not in message
    if _auth["denied"] and method != "ping":
        return None if is_notification else _error(msg_id, NOT_AUTHORISED, _auth["denied"])
    handler = _METHODS.get(method)
    if handler is None:
        if is_notification or str(method).startswith("notifications/"):
            return None
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "error": {"code": -32601, "message": f"Unknown method '{method}'"},
        }
    try:
        if not isinstance(message.get("params") or {}, dict):
            raise _Refused(INVALID_PARAMS, "params must be an object")
        result = handler(message)
    except _Refused as refused:
        return None if is_notification else _error(msg_id, refused.code, refused.why)
    except (AttributeError, TypeError, ValueError, KeyError):
        # A shape the handlers did not expect is the caller's, not a crash.
        return None if is_notification else _error(msg_id, INVALID_PARAMS, "Invalid params")
    if is_notification:
        return None
    return {"jsonrpc": "2.0", "id": msg_id, "result": result}


def _start_process() -> None:
    """State, then the connection record and the Offline lock: this process opens its own sockets (web search,
    read_url), so the lock the app installs at launch has to be installed here too (audit 2026-12-21, H2)."""
    deps.init_app_state()
    egress.install()
    config = deps.get_config()
    egress.configure(config.data_dir / egress.LEDGER_NAME)
    egress.set_offline_lock(bool(config.get_preference("offline_lock", False)))


def serve(stdin: TextIO = sys.stdin, stdout: TextIO = sys.stdout) -> None:
    """The stdio loop: one JSON-RPC message per line in, one per line out, 
    MCP's stdio transport, no `Content-Length` framing. A line that isn't
    valid JSON is dropped rather than crashing the server; a client sending
    garbage shouldn't take down an otherwise-working session.
    """
    _start_process()
    _auth["denied"] = _check_token(os.environ.get(TOKEN_ENV, ""))
    try:
        _serve_lines(stdin, stdout)
    finally:
        _auth["denied"] = ""


def _serve_lines(stdin: TextIO, stdout: TextIO) -> None:
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            continue
        try:
            response = handle_request(message)
        except Exception:  # one bad message never ends the server
            logger.exception("mcp message failed")
            response = _error(message.get("id") if isinstance(message, dict) else None, INTERNAL_ERROR, "Internal error")
        if response is not None:
            stdout.write(json.dumps(response) + "\n")
            stdout.flush()


def skill_md(command: list[str], data_dir: str) -> str:
    """A SKILL.md an agent (Claude Code and the like) keeps in its skills folder
    (L-general-34): its description routes "my notes" intents here, and its body
    runs `tool NAME --json` per offered tool. No token: the CLI runs in the
    person's own shell, the same boundary as stdio."""
    import shlex

    rows = "\n".join(
        f"- `{spec.name}`: {first_line.of(spec.description)}" for spec in offered_tools()
    )
    #: Shell-quoted, not wrapped in double quotes: a `"`, `$` or backtick in
    #: the folder or the interpreter's path broke out of them (review).
    command, env = shlex.join(command), shlex.quote(f"TESSELLATE_DATA_DIR={data_dir}")
    return (
        "---\nname: tessellate\ndescription: Read and search the person's Tessellate "
        "notebook. Use when they ask about their notes, what they wrote, or what is due.\n---\n\n"
        f"Run with {env} set:\n\n"
        f"    {command} tool NAME --json '{{\"key\": \"value\"}}'\n\n"
        f"`{command} tool --list` lists every tool with its arguments. "
        f"{TOKEN_ENV} must also be set, to the token Settings, Tools it can use, shows; it is not written here. "
        "Output is one JSON line; exit 1 means the tool failed.\n\n"
        f"Tools:\n{rows}\n"
    )


def cli(argv: list[str], out: TextIO) -> int:
    """`python -m tessellate tool [NAME] [--args JSON] [--json]`: list the
    offered tools, or run one and print its result. Always JSON on `out`
    (`--json` is accepted so a script states what it expects). Exit 0 on
    success, 1 for a tool that is unavailable or errored, 2 for bad arguments.
    The shell already has the notebook's files, the same boundary as stdio."""
    import argparse

    parser = argparse.ArgumentParser(prog="tessellate tool", add_help=False)
    parser.add_argument("name", nargs="?")
    parser.add_argument("--args", default="{}")
    parser.add_argument("--json", action="store_true")
    try:
        given = parser.parse_args(argv)
    except SystemExit:
        out.write(json.dumps({"error": "usage: tool [NAME] [--args JSON] [--json]"}) + "\n")
        return 2
    _start_process()
    if not given.name:
        out.write(json.dumps({"tools": _tool_list_payload()}) + "\n")
        return 0
    try:
        arguments = json.loads(given.args)
    except json.JSONDecodeError:
        arguments = None
    if not isinstance(arguments, dict):
        out.write(json.dumps({"error": "--args must be a JSON object"}) + "\n")
        return 2
    reply = _call_tool(given.name, arguments)
    text = json.loads(reply["content"][0]["text"]) if not reply["isError"] or reply["content"][0]["text"].startswith("{") else None
    if text is None:
        out.write(json.dumps({"tool": given.name, "error": reply["content"][0]["text"]}) + "\n")
        return 1
    out.write(json.dumps({"tool": given.name, "result": text}) + "\n")
    return 1 if reply["isError"] else 0


if __name__ == "__main__":
    if "--print-config" in sys.argv[1:]:
        raise SystemExit(print_config(sys.stdout))
    serve()


def run_tool_command(argv: list[str], stdout: TextIO = sys.stdout) -> int:
    """`tessellate tool NAME [--json ARGS]` (L-general-8): one tool call from a
    shell, for an agent that runs commands but speaks no MCP. The same tools
    and the same token as the server: the ones `offered_tools()` lists, and
    `TESSELLATE_MCP_TOKEN` set to this notebook's token. `tool --list` prints
    them. The result is the tool's own JSON on one line; exit 1 on an error."""
    import argparse

    parser = argparse.ArgumentParser(prog="tessellate tool", description="Run one of this notebook's tools and print its JSON result.")
    parser.add_argument("name", nargs="?", help="the tool to run (tool --list names them)")
    parser.add_argument("--json", default="{}", metavar="ARGS", help="the tool's arguments as one JSON object")
    parser.add_argument("--list", action="store_true", help="list the tools this notebook offers, one JSON line each")
    args = parser.parse_args(argv)
    _start_process()
    denied = _check_token(os.environ.get(TOKEN_ENV, ""))
    if denied:
        print(json.dumps({"error": denied}), file=stdout)
        return 2
    if args.list or not args.name:
        for spec in offered_tools():
            print(json.dumps({"name": spec.name, "description": spec.description, "parameters": spec.parameters}), file=stdout)
        return 0
    try:
        arguments = json.loads(args.json)
    except json.JSONDecodeError as error:
        print(json.dumps({"error": f"--json is not JSON: {error.msg}"}), file=stdout)
        return 2
    if not isinstance(arguments, dict):
        print(json.dumps({"error": "--json must be one JSON object"}), file=stdout)
        return 2
    _client["name"] = _client["name"] or "command line"
    result = _call_tool(args.name, arguments)
    text = result["content"][0]["text"]
    if result["isError"] and not text.startswith("{"):
        text = json.dumps({"error": text})
    print(text, file=stdout)
    return 1 if result["isError"] else 0


def skill_snippet(command: list[str], env: dict[str, str]) -> str:
    """A SKILL.md an agent that runs shell commands can keep (Settings, Tools
    it can use): when to reach for this notebook, then which tool a request
    maps to, one line each, and the command that runs it."""
    import shlex

    prefix = " ".join([*(f"{key}={shlex.quote(value)}" for key, value in env.items()), *map(shlex.quote, command)])
    lines = [
        "---",
        "name: tessellate-notebook",
        (
            "description: Read and search the person's Tessellate notebook (their notes, reminders and documents). "
            "Use when they ask what they wrote, saved or planned, or to find a note."
        ),
        "---",
        "",
        "Run one tool and read its JSON result:",
        "",
        f"    {prefix} tool NAME --json '{{\"argument\": \"value\"}}'",
        "",
        f"`{prefix} tool --list` prints each tool's arguments. Pick the tool by what is asked:",
        "",
    ]
    for spec in offered_tools():
        first = re.split(r"(?<=\.)\s", spec.description.strip(), maxsplit=1)[0]
        lines.append(f"- {spec.name}: {first}")
    return "\n".join(lines) + "\n"
