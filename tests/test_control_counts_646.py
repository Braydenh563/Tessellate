"""Source text: counts the controls index.html declares in the status bar's tools zone and Chat's dock row; nothing runs.

L-ui-modernisation-646. An audit read the Chat composer and the status bar as crowded "by eye" (11 composer
controls, about 10 icon-only status bar buttons). Measured in the running app on the showcase notebook
(seed-showcase.py, 75 notes) at 1440 by 900, 2026-12-20: the status bar draws 14 controls, 10 of them an icon alone
(Agent, Guide, Find, tray, other devices, back, forward, history, undo, redo; each has its name as a tooltip and an
accessible name) beside the status dot, and Chat draws 13: five round the field (attach notes, attach a file, the
field, dictate, Send) and eight in the dock row (Skills, Web, Plan, the voice pill, the model, the two mode buttons,
More). At 390 by 844 Chat draws 8 and the status bar is not drawn.

Decided with the owner's authority: nothing moves today. Both bars were already folded once (the status bar into
three zones, INBOX 307; persona and answer length into the voice pill; private chat and the rest behind More), every
control left is named, in words or in a tooltip, five of the icons are the conventional back, forward, history,
undo and redo, and no use counts exist to call one of the rest rarely used. What the audit asked for that was missing is a number that cannot drift, so these
hold today's: a new doorway or dock control has to fold an older one into a menu (the status bar's `tools` zone was
"the only zone that grows"; it now grows no further than this).

Like the other frontend lints this cannot see the DOM; the drawn counts above were taken with Playwright over
`#status-bar` and `#chat-main .chat-dock` (visible button, select, textarea and input elements).
"""

from __future__ import annotations

import re
from pathlib import Path

from tests.test_status_bar_grammar import _parsed

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "frontend" / "index.html"

#: The status bar's drawn doorways: the Guide, Find anything and the menu that ends the zone (the clock
#: is a fact and stands in the state zone). The rest carry
#: `data-tuck`: a row of that menu until they have news (7 stood here before they folded). Never raise it.
TOOLS_ZONE_MOST = 3
#: The controls index.html declares in Chat's dock row before the More menu (the skills button and the voice pill
#: are drawn by script on top of these). Lower it when one folds away; never raise it.
DOCK_ROW_MOST = 7


def test_the_status_bar_takes_no_more_doorways_than_it_has() -> None:
    tucked = re.findall(r'<button id="([\w-]+)"[^>]*\bdata-tuck="', INDEX.read_text(encoding="utf-8"))
    tools = [ident for ident in _parsed().zone_controls.get("tools", []) if ident not in tucked]
    assert 0 < len(tools) <= TOOLS_ZONE_MOST, (
        f"the status bar's tools zone holds {len(tools)} controls ({tools}) and the most is {TOOLS_ZONE_MOST}: "
        "fold a doorway into a menu (kebabMenu) before adding another"
    )


def test_the_chat_dock_row_takes_no_more_controls_than_it_has() -> None:
    html = INDEX.read_text(encoding="utf-8")
    start = html.index('<div class="chat-dock-controls">')
    row = html[start : html.index('<div class="chat-dock-more">', start)]
    controls = re.findall(r"<(?:button|select|input)\b[^>]*>", row)
    assert 0 < len(controls) <= DOCK_ROW_MOST, (
        f"Chat's dock row declares {len(controls)} controls and the most is {DOCK_ROW_MOST}: "
        "a new one goes behind More (#chat-dock-more-panel) or replaces one"
    )
