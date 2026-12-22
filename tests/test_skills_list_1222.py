"""Source text: the composer's Skills list and the Agent panel's starters, read from the page's scripts. The presses,
the filter and the sizes were driven in Chromium at 1440, 390 and 320 (the owner's round of 2026-12-22).

A skill took four presses (Skills, the select, a row, Run) and is now two; the Agent panel listed 60 rows of one group
under four others, and headed every tab's own group "On Dashboard".
"""

import re

from tests._app_js import frontend_text


def _fn(name: str) -> str:
    source = "\n".join(frontend_text(f) for f in ("skills.js", "palette.js"))
    return re.search(rf"^(?:async )?function {name}\(.*?^\}}", source, re.S | re.M).group(0)


def test_the_skills_menu_is_the_list_with_a_find_over_it() -> None:
    panel = _fn("buildSkillsPanel")
    assert 'listFilter(list, { label: "Find a skill", rows: ".chat-skill" })' in panel
    assert 'createElement("select")' not in panel + _fn("loadChatSkills") + _fn("fillSkillList")
    assert 'openSettingsModal("skills")' in panel, "adding a skill keeps its way in"
    assert "ArrowDown" in panel and "ArrowUp" in panel and '"Enter"' in panel


def test_a_skill_that_cannot_run_says_why_on_its_row_and_on_a_press() -> None:
    fill = _fn("fillSkillList")
    assert '"aria-disabled", "true"' in fill and "why ? toast(why" in fill


def test_the_agents_kinds_are_tabs_and_only_the_chosen_one_is_drawn() -> None:
    draw = _fn("renderAgentStarters")
    assert '"tabs-line popup-kinds starter-kinds"' in draw
    assert "panel.replaceChildren(...kinds[kind].map(" in draw
    assert 'label: "Find something it can do"' in draw
    for key in ("ArrowRight", "ArrowLeft", "Home", "End"):
        assert key in draw


def test_a_tabs_name_is_read_off_the_strip_not_the_page_body() -> None:
    """`body[data-tab]` matched first, so the name was always the strip's first tab, Dashboard."""
    source = frontend_text("palette.js")
    assert '`#tab-bar [data-tab="${tab}"] .tab-label`' in source
    assert '(`[data-tab="${tab}"] .tab-label`)' not in source
