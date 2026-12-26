"""Source text: the rule is about every stylesheet at once, and a browser sees one page at a time.
What the pointer is over never looks chosen (docs/DESIGN.md, Colour and "Focus and hover").

The accent means "this one": the main action, the chosen item, a link, focus. A hundred
`:hover` rules painted it too (an edge, a soft ground or the words), so in Appearance the
theme tile under the pointer and the chosen one were the same blue frame. A hover is a
grey now: `--row-hover-bg` on a row, `--ghost-btn-bg` on a button, `--edge-hover` on a
card's edge, `--ghost-btn-border-hover` on a control's.
"""

from __future__ import annotations

import re

from tests._css_paths import CSS_FILES
from tests._css_unwrap import unwrap_all
from tests.test_hover_focus_pairs import NOT, _split_top

ACCENT = re.compile(r"var\(--accent(?:-text|-soft|-surface)?\)")

#: The part already says "this one" without the pointer: chosen, or on.
CHOSEN = re.compile(r"\.active\b|\.active-conv\b|\.is-active\b|\.is-in-strip\b|:checked|aria-(?:pressed|selected)=\"?true")

#: Reviewed: what the pointer would do here is what the accent says.
ALLOWED = {
    '[data-current-tool^="link-"]': "the connector tool is held: the lit item is the one the line will join",
    ".wb-link-endpoint-handle": "the end of a selected line, a drawn selection",
    ".link-button:is(": "a link, in the accent at rest: its words go darker, they do not turn blue",
    "button.recording-play": "a filled button, in the accent at rest",
}


def _painted() -> list[str]:
    out = []
    for path in CSS_FILES:
        css = unwrap_all(re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S))
        for match in re.finditer(r"([^{};]+)\{([^{}]*)\}", css):
            if ":hover" not in match.group(1) or not ACCENT.search(match.group(2)):
                continue
            for part in _split_top(match.group(1).strip()):
                own = NOT.sub("", part)
                if ":hover" in own and not CHOSEN.search(own):
                    out.append(f"{path.name}: {' '.join(part.split())}")
    return out


def test_nothing_that_is_only_pointed_at_wears_the_accent():
    bad = [one for one in _painted() if not any(name in one for name in ALLOWED)]
    assert not bad, "a hover is a grey, never the accent (DESIGN.md, Colour):\n" + "\n".join(bad)


def test_every_allowed_hover_is_still_there():
    painted = _painted()
    gone = [name for name in ALLOWED if not any(name in one for one in painted)]
    assert not gone, f"no longer painted, so no longer allowed: {gone}"
