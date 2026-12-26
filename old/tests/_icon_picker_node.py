"""Run the emoji picker's pure functions in node over the vendored table.

Source text: the picker is a lazy wrapped script, so its table parsing, search
text and skin tone rule are cut out of it (`_js_scope.unwrapped`) and run with
`iconPickerState.data` set to `frontend/vendor/emoji/emoji.json`, exactly what
the browser fetches (L-ui-modernisation-1375). Not named `test_*.py` on
purpose, as `_js_scope.py`.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from tests import _js_scope

ROOT = Path(__file__).resolve().parents[1]
JS = _js_scope.unwrapped((ROOT / "frontend" / "js" / "icon-picker.js").read_text(encoding="utf-8"))
DATA = ROOT / "frontend" / "vendor" / "emoji" / "emoji.json"


def _cut(pattern: str) -> str:
    found = re.search(pattern, JS, re.S | re.M)
    assert found, pattern
    return found.group(0)


def run(expr: str):
    """`expr` evaluated after the table, the state, the tone rule, the search text and the groups are defined."""
    parts = [
        _cut(r"^const ICON_KAOMOJI = \[.*?^\];"),
        _cut(r"^const iconPickerState = .*?;$"),
        "const prefs = { get: () => null };",
        _cut(r"^const ICON_PICKER_TONE_KEY = .*?;$"),
        _cut(r"^iconPickerState\.toned = .*?^\};"),
        _cut(r"^function iconPickerHay\(.*?^\}"),
        _cut(r"^function iconPickerEmojiGroups\(.*?^\}"),
        f"iconPickerState.data = JSON.parse(require('fs').readFileSync({json.dumps(str(DATA))}, 'utf8'));",
        f"console.log(JSON.stringify({expr}));",
    ]
    out = subprocess.run(["node", "-e", "\n".join(parts)], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def hay(name: str) -> str:
    """The search text of the emoji (or emoticon) named `name`, as the picker builds it."""
    return run(
        f"(() => {{ for (const g of iconPickerEmojiGroups()) for (const c of g.items) if (c.name === {json.dumps(name)}) return iconPickerHay(c, g.label); return null; }})()"
    )
