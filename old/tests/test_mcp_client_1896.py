"""L-chat-1896: the stdio client half of consuming an outside MCP server, against a fake server program."""

from __future__ import annotations

import sys
import textwrap

import pytest

from tessellate.ai import mcp_client
from tessellate.ai.mcp_client import McpError, McpServer

FAKE = textwrap.dedent(
    """
    import json, sys
    print("banner, not json", flush=True)
    for line in sys.stdin:
        msg = json.loads(line)
        if "id" not in msg:
            continue
        m = msg["method"]
        if m == "initialize":
            out = {"protocolVersion": "2024-11-05", "capabilities": {}, "serverInfo": {"name": "fake"}}
        elif m == "tools/list":
            out = {"tools": [{"name": "echo", "description": "Echo", "inputSchema": {}}, {"name": "boom"}]}
        elif m == "tools/call" and msg["params"]["name"] == "echo":
            out = {"content": [{"type": "text", "text": "said " + msg["params"]["arguments"]["word"]}]}
        elif m == "tools/call":
            print(json.dumps({"jsonrpc": "2.0", "id": msg["id"], "error": {"message": "no such tool"}}), flush=True)
            continue
        else:
            out = {}
        print(json.dumps({"jsonrpc": "2.0", "id": msg["id"], "result": out}), flush=True)
    """
)


@pytest.fixture()
def server(tmp_path):
    script = tmp_path / "fake.py"
    script.write_text(FAKE)
    with McpServer("fake", [sys.executable, str(script)], timeout=5) as opened:
        yield opened


def test_it_lists_the_tools_the_server_offers(server):
    assert [t["name"] for t in server.list_tools()] == ["echo", "boom"]


def test_a_tool_is_off_until_it_is_switched_on(server):
    with pytest.raises(McpError, match="switched off"):
        server.call("echo", {"word": "hi"}, allowed=[])


def test_an_allowed_call_comes_back_wrapped_as_outside_data(server):
    text = server.call("echo", {"word": "hi"}, allowed=["echo"])
    assert text.startswith('<outside-tool-result server="fake" tool="echo">')
    assert "said hi" in text


def test_a_server_error_is_an_mcp_error(server):
    with pytest.raises(McpError, match="no such tool"):
        server.call("boom", {}, allowed=["boom"])


def test_a_missing_program_is_said_plainly():
    with pytest.raises(McpError, match="Could not start"):
        McpServer("nope", ["/no/such/program"]).open()


def test_a_silent_server_times_out_and_is_closed(tmp_path):
    script = tmp_path / "mute.py"
    script.write_text("import time\ntime.sleep(30)\n")
    silent = McpServer("mute", [sys.executable, str(script)], timeout=0.5)
    with pytest.raises(McpError, match="did not answer"):
        silent.open()
    assert silent._proc is None


def test_the_agent_name_cannot_shadow_an_app_tool_and_consent_is_always_asked():
    assert mcp_client.tool_name("fake", "echo") == "mcp__fake__echo"
    assert mcp_client.CONSENT_REQUIRED is True


def test_the_child_inherits_no_app_secrets(monkeypatch):
    monkeypatch.setenv("TESSELLATE_SECRET_X", "s")
    assert "TESSELLATE_SECRET_X" not in mcp_client._clean_env(None)
