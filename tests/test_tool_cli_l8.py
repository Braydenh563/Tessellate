"""`python -m tessellate tool NAME --json` runs one of the tools the MCP server
offers and prints its result (L-general-8), for a shell script or an agent that
has no MCP client. It offers exactly what `offered_tools()` offers.

Reads source text because: the launcher entry point would start the app if run, and the Settings button is browser UI; the CLI itself is run for real above."""

from __future__ import annotations

from tests._app_js import with_pieces

import io
import json
from pathlib import Path

from tessellate import mcp_server
from tessellate.core import deps


def _run(argv):
    out, err = io.StringIO(), io.StringIO()
    code = mcp_server.run_cli(argv, out=out, err=err)
    return code, out.getvalue(), err.getvalue()


def test_no_name_lists_the_offered_tools_as_json(app_state):
    code, out, _ = _run(["--json"])
    assert code == 0
    listed = {t["name"] for t in json.loads(out)}
    assert listed == {spec.name for spec in mcp_server.offered_tools()}


def test_a_tool_runs_and_prints_its_result(app_state):
    code, out, _ = _run(["count_notes", "--json"])
    assert code == 0
    assert "error" not in json.loads(out)


def test_arguments_are_a_json_object(app_state):
    code, _, err = _run(["count_notes", "--args", "[1]"])
    assert code == 2 and "JSON object" in err
    code, _, err = _run(["count_notes", "--args", "{nope"])
    assert code == 2 and "JSON object" in err


def test_an_unknown_or_turned_off_tool_exits_nonzero_and_says_so(app_state):
    code, _, err = _run(["no_such_tool"])
    assert code == 1 and "no_such_tool" in err
    deps.get_config().set_preference("disabled_tools", ["count_notes"])
    code, _, err = _run(["count_notes"])
    assert code == 1 and "count_notes" in err


def test_the_launcher_hands_tool_to_the_cli():
    from tessellate import __main__ as launcher

    src = Path(launcher.__file__).read_text(encoding="utf-8")
    assert 'sys.argv[1] == "tool"' in src and "mcp_server.run_cli" in src


def test_the_skill_lists_the_offered_tools_and_no_secret(app_state):
    text = mcp_server.skill_markdown("python -m tessellate tool")
    assert text.startswith("---\nname: tessellate-notebook\n")
    for spec in mcp_server.offered_tools():
        assert f"`{spec.name}`" in text
    assert "TOKEN" not in text and "token" not in text.lower()


def test_capabilities_hands_the_skill_to_settings(client):
    mcp = client.get("/capabilities").json()["features"]["mcp"]
    assert "tessellate tool" in mcp["skill_md"]
    js = with_pieces("settings-controls.js")
    html = Path("frontend/surfaces/settings.html").read_text(encoding="utf-8")
    assert "mcp.skill_md" in js and 'id="mcp-skill-copy"' in html
