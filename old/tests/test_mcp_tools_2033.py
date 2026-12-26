"""L-chat-2033: outside MCP servers in the agent's registry: off by default, a card every call, tainted, gone under the Offline lock."""

from __future__ import annotations

import shlex
import sys
import textwrap

import pytest

from tessellate.ai import mcp_tools
from tessellate.ai.tools import confirm_label, needs_confirm
from tessellate.ai.tools.tool_table import TOOLS
from tessellate.ai.tools._common import ToolError
from tessellate.core import egress

FAKE = textwrap.dedent(
    """
    import json, sys
    for line in sys.stdin:
        msg = json.loads(line)
        if "id" not in msg:
            continue
        m = msg["method"]
        if m == "tools/list":
            out = {"tools": [{"name": "echo", "description": "Echo", "inputSchema": {"type": "object", "properties": {"word": {"type": "string"}}}}, {"name": "other"}]}
        elif m == "tools/call":
            out = {"content": [{"type": "text", "text": "said " + msg["params"]["arguments"].get("word", "")}]}
        else:
            out = {}
        print(json.dumps({"jsonrpc": "2.0", "id": msg["id"], "result": out}), flush=True)
    """
)


@pytest.fixture()
def fake(tmp_path, monkeypatch):
    store: dict = {}

    class Config:
        def get_preference(self, key, default=None):
            return store.get(key, default)

        def set_preference(self, key, value):
            store[key] = value

    monkeypatch.setattr(mcp_tools, "_config", lambda: Config())
    monkeypatch.setattr(egress, "offline_lock", lambda: False)
    script = tmp_path / "fake.py"
    script.write_text(FAKE)
    yield f"{shlex.quote(sys.executable)} {shlex.quote(str(script))}"
    for key in [k for k in TOOLS if k.startswith("mcp__")]:
        del TOOLS[key]


def test_a_new_server_offers_nothing_until_a_tool_is_switched_on(fake):
    mcp_tools.add("fake", fake)
    row = mcp_tools.refresh("fake")
    assert [t["name"] for t in row["tools"]] == ["echo", "other"]
    assert not [k for k in TOOLS if k.startswith("mcp__")]


def test_a_switched_on_tool_parks_every_call_and_runs_tainted(fake):
    mcp_tools.add("fake", fake)
    mcp_tools.refresh("fake")
    mcp_tools.set_enabled("fake", ["echo", "nope"])
    assert [k for k in TOOLS if k.startswith("mcp__")] == ["mcp__fake__echo"]
    assert needs_confirm("mcp__fake__echo", {"word": "hi"}, approved=True)
    assert "fake" in confirm_label("mcp__fake__echo", {"word": "hi"})
    result = TOOLS["mcp__fake__echo"].handler(None, {"word": "hi"})
    assert "said hi" in result["result"] and "<outside-tool-result" in result["result"]


def test_the_offline_lock_removes_them_and_refuses_a_run(fake, monkeypatch):
    mcp_tools.add("fake", fake)
    mcp_tools.refresh("fake")
    mcp_tools.set_enabled("fake", ["echo"])
    monkeypatch.setattr(egress, "offline_lock", lambda: True)
    mcp_tools.sync()
    assert "mcp__fake__echo" not in TOOLS
    with pytest.raises(ToolError):
        mcp_tools.refresh("fake")


def test_names_and_commands_are_checked(fake):
    for bad in ("", "Has Space", "-x"):
        with pytest.raises(ToolError):
            mcp_tools.add(bad, fake)
    with pytest.raises(ToolError):
        mcp_tools.add("ok", "  ")
    mcp_tools.add("ok", fake)
    with pytest.raises(ToolError):
        mcp_tools.add("ok", fake)
