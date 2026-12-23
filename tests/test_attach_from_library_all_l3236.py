"""Source text: the picker is a browser dialog; only its file says which list call it reads.

L-general-3236: Attach from Library reads every page of /media, not the first.

Runs the page's own function in node with stubs; no browser runs in this suite."""

import json
import subprocess
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js" / "lightbox-actions.js"


def test_the_picker_is_given_every_upload():
    source = JS.read_text(encoding="utf-8")
    start = source.index("  async function attachFromLibrary(entry) {")
    #: The read and its two refusals: what follows only draws.
    head = source[start : source.index('    const overlay = document.createElement("div");', start)]
    script = """
const paged = [], apiJson = async () => null, toast = () => {}, voiceLine = () => "";
const apiPagedList = async (path, size) => { paged.push([path, size]); return []; };
""" + head + """  }
(async () => { await attachFromLibrary({}); console.log(JSON.stringify(paged)); })();
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30)
    assert json.loads(out.stdout) == [["/media", 200]]
