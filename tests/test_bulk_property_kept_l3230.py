"""Source text: the prompt loop is a browser dialog with no server side.

L-general-3230: a refused property save asks again with what was typed still in the box.

Runs the page's own function in node with stubs; no browser runs in this suite."""

import json
import subprocess
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js" / "library-bulk.js"


def test_what_was_typed_comes_back_until_it_saves_or_is_left():
    source = JS.read_text(encoding="utf-8")
    start = source.index("  async function libraryMetaProperty(")
    fn = source[start : source.index("\n  }\n", start) + 4]
    script = """
const asked = [], sent = [], answers = ["Client: Ali", "Client: Ali Khan"];
const promptDialog = async (message, initial) => { asked.push(initial); return answers.shift() ?? ""; };
const write = async (body) => { sent.push(body.property_value); return sent.length > 1; };
""" + fn + """
(async () => { await libraryMetaProperty(write); console.log(JSON.stringify([asked, sent])); })();
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30)
    assert json.loads(out.stdout) == [["", "Client: Ali"], ["Ali", "Ali Khan"]]
