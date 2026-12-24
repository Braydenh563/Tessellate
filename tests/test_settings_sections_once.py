"""Source text: what is absent (a second and third list of the same sections) has no behaviour to drive.

A Settings page names its sections once (the owner, 2026-12-22: the sidebar
repeats the page's sections under "On this page" while the page already has a
sticky row of section tabs). The tab row stays: it is beside what it opens, it
says which group is open, and it works at every width. The sidebar and the
phone's picker list the pages and nothing under them, so choosing a page never
pushes the next one down, and the phone's picker always reads the page's name.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"


def test_no_script_or_sheet_draws_a_section_list_in_the_sidebar():
    for path in [*(FRONTEND / "js").glob("*.js"), *(FRONTEND / "css").glob("*.css"), FRONTEND / "index.html"]:
        text = path.read_text(encoding="utf-8")
        assert "settings-nav-group" not in text, path.name
        assert "On this page" not in text, path.name


def test_the_phone_picker_holds_pages_only():
    js = (FRONTEND / "js" / "phone-settings-jump.js").read_text(encoding="utf-8")
    assert "new Option(button.textContent.trim(), button.dataset.section" in js
    assert "#${" not in re.sub(r"querySelector\(`[^`]*`\)", "", js), "an option that names a group, not a page"


def test_the_guide_names_the_tab_row_and_not_a_second_list():
    from tessellate.ai.help_topics_more import MORE_TOPICS

    body = next(t["body"] for t in MORE_TOPICS if t["id"] == "settings-overview")
    assert "On this page" not in body
    assert "row of jump buttons" in body
