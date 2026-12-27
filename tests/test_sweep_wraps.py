"""A sweep that wraps an app function keeps what hangs on it (L-general-11601)."""

import re
from pathlib import Path

SWEEPS = Path(__file__).resolve().parents[1] / "scratchpad" / "ui-sweeps"
#: Functions the app hangs a table on (`renderMarkdown.tasks`, read-tasks.js).
CARRIERS = ("renderMarkdown",)


def test_no_sweep_replaces_a_function_that_carries_properties_with_a_bare_one():
    bare = re.compile(rf"window\.(?:{'|'.join(CARRIERS)})\s*=\s*(?:async\s+)?(?:function\b|\()")
    copies = re.compile(rf"Object\.assign\(window\.(?:{'|'.join(CARRIERS)}),")
    texts = {p.name: p.read_text(encoding="utf-8") for p in SWEEPS.glob("*.js")}
    found = [name for name, text in texts.items() if bare.search(text) and not copies.search(text)]
    assert not found, f"wrap with a Proxy: {found}"
