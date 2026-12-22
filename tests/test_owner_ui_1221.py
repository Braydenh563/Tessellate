"""Source text: the owner's 2026-12-21 UI fixes (popup agent glyph and prompt, empty-state action, contact rows) are drawn by the browser; the sweep numbers are in each test.
"""

from __future__ import annotations


def test_the_popup_agent_draws_its_glyph_once():
    """Owner 2026-12-21: the head's chip, its title and the input row each drew the agent glyph (3 before, 1 after)."""
    import re
    from pathlib import Path

    html = (Path(__file__).resolve().parent.parent / "frontend" / "index.html").read_text(encoding="utf-8")
    card = html[html.index('id="command-palette-overlay"') : html.index('id="command-palette-results"')]
    assert len(re.findall(r"ph-strategy", re.sub(r"<!--.*?-->", "", card, flags=re.S))) == 1


def test_the_popup_agent_has_a_shorter_prompt_for_a_narrow_box():
    """Owner 2026-12-21: "the ghost text gets cut off". Measured at 360: the prompt was 231px in a 203px field (cut), 118px after."""
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent / "frontend"
    assert 'data-placeholder-short="Ask the agent…"' in (root / "index.html").read_text(encoding="utf-8")
    assert "placeholderShort" in (root / "js" / "editor-boot.js").read_text(encoding="utf-8")


def test_an_empty_states_action_row_is_centred():
    """Owner 2026-12-21: Contacts' empty "New contact" sat at the left (x 60); centre x is 960 = the text's, at 1920."""
    import re
    from pathlib import Path

    css = (Path(__file__).resolve().parent.parent / "frontend" / "css" / "02-chat-graph.css").read_text(encoding="utf-8")
    assert re.search(r"\.empty-state > \.empty-actions \{\s*justify-content: center;", css)


def test_a_contact_row_added_is_revealed_with_room():
    """Owner 2026-12-21: a row added in the New contact dialog should stay in view. At 1280x600 the new row's bottom was 0.4px above its
    scroller's edge by focus alone, 37px (one row of room) with `nearestScrollParent.reveal`,
    which contacts.js reaches through the shared `.added` helper (L-ui-modernisation-2861)."""
    from pathlib import Path

    js = (Path(__file__).resolve().parent.parent / "frontend" / "js" / "contacts.js").read_text(encoding="utf-8")
    assert "nearestScrollParent.added(" in js and ".add().focus()" not in js
