"""Source text: the fit is measured by chattoolrow.js in a browser; these pin the rules it found.

The chat composer's tool row never clips a control (lane CB, the owner's
split-screen report: the strip read "Skills | Web, Plan, Atlas · Normal,
Def..., Ask, Age" and ran past the composer's right edge).

Measured before (scratchpad/ui-sweeps/chattoolrow.js, dark): the mode group
(persona pill, model picker, Ask|Agent, gear) overran the strip by 101px at
900, 114 at 768 and 155 at 600, the model picker squeezed to its 5rem floor
("Default (off)" cut to "Def..."). Cause: under the 47rem container query the
group is one line (`nowrap`) on a 16rem basis, and `.chat-tool-group` lets
every group shrink to nothing (`min-width: 0`), so the group took 352px for
499px of controls once the pill joined it. Fixed: the group is never narrower
than its controls (it takes the line below instead), the model picker keeps
its own label's width up to the 12rem cap, and under 35rem the pill sheds its
words for the persona's mark, as the toggles beside it already do.

2026-12-22: the model picker left the row for the options panel (the header names
the model at a glance), so nothing in the row is squeezed or wraps: the row sheds,
in order, the segment's icons (54rem), the tools' words (47rem), the pill's words
(36rem). Measured one line and no overflow at 1440, 1200, 1100, 1024, 900, 768,
700, 640 and 390 (chattoolrow.js).
"""

from __future__ import annotations

import re
from pathlib import Path

from tests._css_paths import FORMER_10, sheets

ROOT = Path(__file__).resolve().parents[1]

CSS = re.sub(r"/\*.*?\*/", "", sheets(*FORMER_10), flags=re.S)


def _container(width: str) -> str:
    blocks = re.findall(rf"@container chat-dock \(width < {width}\)\s*\{{(.*?)\n\}}\n", CSS, flags=re.S)
    assert blocks, width
    return "\n".join(blocks)


def _rule(block: str, selector_tail: str) -> str:
    found = [m.group(2) for m in re.finditer(r"(?:(?<=[{}])|\A)([^{}]*)\{([^}]*)\}", block) if m.group(1).strip().endswith(selector_tail)]
    assert found, selector_tail
    return "\n".join(found)


def test_the_mode_group_is_never_narrower_than_its_controls():
    """The segment's icons go before any word does; a word alone keeps a finger's width."""
    block = _container("54rem")
    assert "display: none" in _rule(block, ".seg .ph-lead")
    assert "min-width: var(--control-h)" in _rule(block, ".seg button")


def test_the_model_picker_keeps_its_label_up_to_the_cap():
    """Out of the row that cut "Default (off)" to "Def...": a labelled row of the options panel."""
    html = (ROOT / "frontend/surfaces/chat.html").read_text(encoding="utf-8")
    panel = html[html.index('id="chat-dock-more-panel"') :]
    row = panel[: panel.index("</div>")]
    assert 'id="chat-feature-model"' in row and ">Model<" in row


def test_the_pill_sheds_its_words_after_the_toggles_do():
    """Under 47rem the toggles are squares (54rem while the model picker shared the row); under 36rem the pill keeps
    its mark and caret, its words in the accessible name."""
    assert "font-size: 0" in _rule(_container("47rem"), "#chat-skills-btn")
    assert "display: none" in _rule(_container("36rem"), ".chat-voice-words")


def test_the_pill_shows_the_whole_name_where_there_is_room():
    """Not a fixed 12rem: the owner at 1960 saw "Tired Wizard · N..." with the strip half empty.
    A share of the dock grows with it; the tooltip carries the whole name where it is still cut."""
    # 40, not 35 (lane WL): "Tired Wizard · Normal" was cut at 700 to 875 with 35.
    assert "max-width: 40cqi" in _rule(CSS, ".chat-dock-controls .chat-voice-pill")
    js = (ROOT / "frontend/js/chat-model-panel.js").read_text(encoding="utf-8")
    assert "opener.title = named.replace(" in js  # still the whole name; the title text shrank in 762be5d0


def test_the_companion_keeps_off_the_composer_below_its_edge():
    """Measured at 1100: sat on the bottom bar, its body covered the strip's gap 67px deep, and no
    control box saw it. The composer below its top 24px (where dangling legs go) is an obstacle."""
    js = (ROOT / "frontend/js/avatars-world.js").read_text(encoding="utf-8")
    assert 'document.querySelector("#tab-chat .chat-dock")' in js and "top: dock.top + 24" in js
