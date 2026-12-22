"""Audit b2: "1:5:5" and "10:30:15" were half coloured, the editor reading ":5:" and ":30:" as emoji shortcodes."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

SRC = (Path(__file__).resolve().parents[1] / "frontend/js/documents-cm-load.js").read_text(encoding="utf-8")


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_a_time_or_a_ratio_is_not_a_shortcode():
    start = SRC.index("const docCmShortcode = ")
    parser = SRC[start : SRC.index("\n  };\n", start) + 5]
    cases = [":fire:", "(:+1:)", "1:5:5", "10:30:15", "a ratio of 3:2:1", "at :30: past", "see :e_mail:"]
    script = parser + f"""
const found = (text) => {{
  const cx = {{ offset: 0, slice: (a, b) => text.slice(Math.max(a, 0), b), elt: (name, a, b) => text.slice(a, b) }};
  const out = [];
  for (let pos = 0; pos < text.length; pos++) {{
    const hit = docCmShortcode.parse({{ ...cx, addElement: (e) => (out.push(e), pos + e.length) }}, text.charCodeAt(pos), pos);
    if (hit > -1) pos = hit - 1;
  }}
  return out;
}};
console.log(JSON.stringify({json.dumps(cases)}.map(found)));
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30).stdout
    assert json.loads(out) == [[":fire:"], [":+1:"], [], [], [], [], [":e_mail:"]]
    assert 'remove: ["Emoji"]' in SRC
