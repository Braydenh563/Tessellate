"""Owner 2026-12-21: "what's due this week" listed a reminder with no link, no citation and no open chip.
A reminder made from a note links to that note, cites it and offers to open it. Fixed clock: Tuesday 22 December 2026."""

from __future__ import annotations

from datetime import datetime

from tessellate.ai import composer_plan, composer_study

NOW = datetime(2026, 12, 22, 0, 30)
NOTES = [{"id": 5, "content": "# Golf\n\nI'm going to go and play golf at Boomerang Hills.", "created_at": datetime(2026, 12, 20, 9, 0)}]
REMINDER = {"id": 1, "entry_id": 5, "text": "I'm going to go and play golf at Boomerang Hills", "due_at": datetime(2026, 12, 22, 1, 0), "done": False}


def _reply():
    ctx = composer_study.Ctx(question="What's due this week?", notes=list(NOTES), now=NOW, reminders=[REMINDER])
    return composer_plan.answer(ctx)


def test_the_reminder_links_cites_and_offers_to_open_its_note():
    reply = _reply()
    assert "](#/notes/5)" in reply.text, reply.text
    assert [c["note_id"] for c in reply.cites] == [5], reply.cites
    assert "Open the Golf note" in reply.asks, reply.asks
    assert "at at" not in reply.text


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
