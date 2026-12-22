"""Source text: the behaviour is CSS and front-end script that only a browser renders, and pytest has none, so these pin the rules' text.

L303 and L326: the Writing Room's two boxes end on one line.

Measured at 1440x900 with both boxes mounted: the thoughts box was 326.8px and the draft box 294.8px
(32px apart). Head, box and foot are rows both panes share (subgrid), so the boxes end level whatever
each foot holds. The graph's two note boxes (`graph-popup-content`, `graph-new-content`) were
measured too: 146px empty, 352px (the `min(22rem, 45vh)` cap) with 60 lines, and the popup ends at
y=838.5 in a 900px window with no scroll.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_head_box_and_foot_are_three_shared_rows_so_both_panes_line_up():
    """Neither foot's height is written down any more (owner, 2026-12-22): the thoughts foot was held to a
    calc() of the draft's, which left a dead 100px under the thoughts where the panes stack. Both panes stand
    on the grid's own three rows; measured at 1440 the two boxes end level and Draft sits level with Save."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    room = html[html.index('<div class="draft-columns">') : html.index('id="ask"')]
    assert room.count('<div class="draft-body">') == room.count('<div class="draft-foot">') == 2
    foot = room[room.index('<div class="draft-foot">') : room.index('<div class="draft-column">', 60)]
    for marker in ("draft-desk-controls", 'id="draft-sources"', 'id="draft-status"', 'id="draft-rule-line"', 'id="draft-compose"'):
        assert marker in foot, marker
    css = (ROOT / "frontend" / "css" / "04-chat-dock-appearance.css").read_text(encoding="utf-8")
    columns = re.search(r"\n\.draft-columns \{([^}]*)\}", css).group(1)
    column = re.search(r"\n\.draft-column \{([^}]*)\}", css).group(1)
    assert "grid-template-rows: auto minmax(0, 1fr) auto;" in columns
    assert "grid-template-rows: subgrid;" in column and "grid-row: span 3;" in column
    assert not re.search(r"\.draft-foot \{[^}]*min-height", css)
    run = re.search(r"\n\.draft-run-row \{([^}]*)\}", css).group(1)
    assert "margin-top: auto;" in run


def test_the_earlier_drafts_row_is_one_fixed_line_in_the_shared_foot():
    """L888: the row appears with the second pass and took 42.4px from the draft box alone
    (285.2 to 242.8 beside a 294.8 thoughts box, docsverify-write.js). One control tall, and in the
    foot, whose row both panes share, so it takes the same from both boxes."""
    css = (ROOT / "frontend" / "css" / "04-chat-dock-appearance.css").read_text(encoding="utf-8")
    row = re.search(r"\n\.draft-versions \{([^}]*)\}", css)
    assert row and "flex-wrap: nowrap;" in row.group(1) and "min-height: var(--control-h);" in row.group(1)
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    second = html[html.index('id="draft-text"') : html.index('class="row draft-controls draft-actions-row"')]
    assert second.index('<div class="draft-foot">') < second.index('id="draft-versions"')


def test_an_empty_desk_has_one_filled_button_and_each_pane_ends_in_its_own_action():
    """Draft left the dock for the end of the brief it runs; Copy, Insert and Save wait for a draft."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    dock = html[html.index('data-dock-name="writing-room"') : html.index('id="draft-help-body"')]
    assert 'id="draft-compose"' not in dock and 'id="draft-model-pill"' in dock
    for ident in ("draft-copy", "draft-insert", "draft-save"):
        tag = re.search(rf'<button id="{ident}"[^>]*>', html).group(0)
        assert " disabled" in tag, ident
    count = (ROOT / "frontend" / "js" / "chat-agent.js").read_text(encoding="utf-8")
    body = count[count.index("function updateDraftCount()") :][:600]
    assert '".draft-actions-row button"' in body and 'button.disabled = !$("draft-text").value.trim()' in body
    # The caret is made when the room first opens, after that first count: it starts as Save does.
    desk = (ROOT / "frontend" / "js" / "writing-desk.js").read_text(encoding="utf-8")
    assert 'opener.disabled = !$("draft-text").value.trim();' in desk[desk.index("function draftSaveMenuInit()") :][:1800]


def test_the_filled_button_is_the_next_step():
    """Draft and Save as note stood filled side by side (the design review of 2026-12-22): with a draft to save,
    Draft is tinted and Save is the one filled button."""
    css = (ROOT / "frontend" / "css" / "04-chat-dock-appearance.css").read_text(encoding="utf-8")
    rule = re.search(r"\n\.draft-columns:has\(#draft-save:not\(:disabled\)\) #draft-compose \{([^}]*)\}", css)
    assert rule and "background: var(--accent-soft);" in rule.group(1)


def test_a_bare_box_has_no_margin_so_it_matches_its_mounted_surface():
    """L-documents-73: the global textarea margin (9.6px) made the bare draft box 285.2 beside a
    mounted thoughts surface of 294.8 (real-model run at 1440x900)."""
    css = (ROOT / "frontend" / "css" / "04-chat-dock-appearance.css").read_text(encoding="utf-8")
    rule = re.search(r"\n\.draft-column textarea \{([^}]*)\}", css)
    assert rule and "margin: 0;" in rule.group(1)
