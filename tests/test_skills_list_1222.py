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


def test_a_toast_steps_aside_for_the_panel_its_focused_button_opened() -> None:
    """The gear keeps the focus when it opens its panel, so the toast was measured against the gear alone: at 1024 it
    lay over the panel's rows (now 0.12 and inert there, checked in the browser)."""
    body = re.search(r"^function toastYield\(.*?^\}", frontend_text("status.js"), re.S | re.M).group(0)
    assert 'getAttribute?.("aria-expanded") === "true"' in body and "aria-controls" in body
    assert '"[role=dialog]:not(.hidden)"' in body


def test_an_answers_costs_wait_for_the_pointer_and_its_warnings_do_not() -> None:
    from tests._app_js import FRONTEND_DIR

    css = (FRONTEND_DIR / "css" / "answer-foot-lazy.css").read_text(encoding="utf-8")
    rule = next(line for line in css.splitlines() if ":not(:hover, :focus-within) > .answer-foot-bar" in line)
    assert ":not(.msg-meta-tight)" in rule and ":not(.msg-meta-when, .msg-meta-stopped)" in rule
    assert "@media (hover: hover)" in css.split(rule)[0][-60:]


def test_a_grounding_chip_reads_the_notes_name_not_its_first_words() -> None:
    assert "noteNamePlain(entry?.content, " in frontend_text("answer-sources.js")


def test_the_ask_and_writing_model_pickers_are_filled_and_wired_when_notes_opens() -> None:
    """Only Chat's surface did both, so Ask read "Inherited" and a pick there changed nothing until the next
    changed status (at 1440: still "Inherited" 10 s after the page opened)."""
    from tests._app_js import FRONTEND_DIR

    assert 'onSurface("notes", () => { syncFeatureModelSelects(); wireFeatureModelSelects(); })' in frontend_text("ai-tools.js")
    for page in ("notes", "chat"):
        assert ">Inherited<" not in (FRONTEND_DIR / "surfaces" / f"{page}.html").read_text(encoding="utf-8")


def test_a_heading_in_an_ask_answer_is_no_smaller_than_its_text() -> None:
    from tests._app_js import FRONTEND_DIR

    css = (FRONTEND_DIR / "css" / "01-forms-settings.css").read_text(encoding="utf-8")
    assert "font-size: var(--text-lg);" in css.split("\n.answer h5 {", 1)[1].split("}", 1)[0]


def test_an_evidence_card_is_read_whole_and_is_no_card_in_the_answers_box() -> None:
    """An `aria-label` replaced the passage and the verdict for a screen reader (audit 1222), and a source is a
    row of the page, never a card (L-chat-8500)."""
    assert 'setAttribute("aria-label"' not in frontend_text("answer-sources.js").split("function sourceRow(", 1)[1].split("\n}\n", 1)[0]
    from tests._app_js import FRONTEND_DIR

    css = (FRONTEND_DIR / "css" / "answer-sources-lazy.css").read_text(encoding="utf-8")
    rule = css.split("\nbutton.answer-source-open {", 1)[1].split("}", 1)[0]
    assert "border: 0;" in rule and "background: none;" in rule


def test_a_composer_control_that_needs_a_model_shows_it_at_rest() -> None:
    """The quiet transparent edge hid the dashed one: Plan with no model looked as ready as Skills (audit 1222)."""
    from tests._app_js import FRONTEND_DIR

    css = (FRONTEND_DIR / "css" / "04-chat-dock-appearance.css").read_text(encoding="utf-8")
    rule = css.split('.chat-dock-bar .chat-tool-group>button.ghost.ai-unavailable:not([aria-pressed="true"]),', 1)[1].split("}", 1)[0]
    assert ".chat-dock-controls .seg>button.ai-unavailable" in rule
    #: Muted beside Skills' ink, without a dashed edge (L-ui-modernisation-6970: dashed is an empty slot).
    assert "dashed" not in rule and "color: var(--muted)" in rule


def test_the_trail_claims_no_cited_note_when_nothing_matched() -> None:
    from tessellate.ai import why

    marks = {"read": 0.0, "searched": 0.0, "answered": 0.0, "done": 0.1}
    said = " ".join(r["text"] for r in why.lines(intent="search", mode="keyword", matched=0, used=0, composed=True, marks=marks))
    assert "with no model" in said and "it cites" not in said
