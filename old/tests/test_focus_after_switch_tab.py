"""Source text: the rule covers every caller of `switchTab`, most behind menus a test cannot reach.

A caller that focuses something on the page it switches to waits for the switch.

`switchTab` reveals its page only after `confirmLeavingUnsavedWork` resolves, so
`switchTab("notes"); $("note-search").focus();` focused a box that was still
hidden: "/" from the Dashboard landed on Notes with the focus on the page and the
typing went nowhere.
"""

from __future__ import annotations

import re
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"

#: A switch nothing waited for: not `await`ed, returned or chained.
BARE_SWITCH = re.compile(r"""(?<![\w.])switchTab\(\s*"[a-z]+"\s*\)\s*;""")
#: Focus put off a frame or a timer lands after the reveal.
DEFERRED = ("requestAnimationFrame", "setTimeout", "afterFrames", ".then(")

#: (file, line text): the focus there does not depend on the switch.
ALLOWED = {
    # `mountNoteSurfaceNow(box).then(focus)` takes the focus once the page is up.
    ("wiring.js", 'if ($("tab-notes").classList.contains("hidden")) switchTab("notes");'),
}


def test_no_focus_on_the_arriving_page_before_it_is_revealed() -> None:
    offenders = []
    for path in sorted(JS.glob("*.js")):
        lines = path.read_text(encoding="utf-8").split("\n")
        for i, line in enumerate(lines):
            code = line.split("//")[0]
            if not BARE_SWITCH.search(code) or re.search(r"(await|return)\s+switchTab", code) or (path.name, code.strip()) in ALLOWED:
                continue
            indent = len(line) - len(line.lstrip())
            for later in lines[i : i + 6]:
                body = later.split("//")[0]
                if body.strip() and len(body) - len(body.lstrip()) < indent:
                    break
                if any(word in body for word in DEFERRED):
                    break
                if ".focus(" in body:
                    offenders.append(f"{path.name}:{i + 1} {later.strip()}")
                    break
    assert not offenders, "focus() on a page switchTab has not revealed yet:\n" + "\n".join(offenders)
