"""One step to set up an MCP client: `--print-config` prints the JSON the
Settings card shows (L-general-1892), from the same builder, and the server
stays unreachable without the token it contains."""

from __future__ import annotations

import io
import json

from tessellate import mcp_server


def test_print_config_matches_the_settings_snippet(app_state, client):
    out = io.StringIO()
    assert mcp_server.print_config(out) == 0
    printed = json.loads(out.getvalue())["mcpServers"]["tessellate"]
    shown = client.get("/capabilities").json()["features"]["mcp"]["config"]
    assert printed == shown
    assert printed["env"]["TESSELLATE_DATA_DIR"] and printed["env"][mcp_server.TOKEN_ENV]


def test_the_token_in_the_printed_config_is_the_one_the_server_demands(app_state):
    out = io.StringIO()
    mcp_server.print_config(out)
    given = json.loads(out.getvalue())["mcpServers"]["tessellate"]["env"][mcp_server.TOKEN_ENV]
    assert mcp_server._check_token(given) == ""
    assert mcp_server._check_token("wrong") != ""
    assert mcp_server._check_token("") != ""


def test_the_module_and_the_launcher_both_offer_the_flag():
    from pathlib import Path

    root = Path(mcp_server.__file__).parent
    assert "--print-config" in (root / "mcp_server.py").read_text(encoding="utf-8")
    assert '"--print-config"' in (root / "__main__.py").read_text(encoding="utf-8")
