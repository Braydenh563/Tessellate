"""Source text: sizes and grounds are measured in a browser the suite does not run (`scratchpad/ui-sweeps/heads.js
rest`); the rule is held as its CSS and markup. The frame is quieter than the page (L-ui-modernisation-6950) and a
phone's head is two rows at most (L-ui-modernisation-6957; docs/DESIGN.md, "Page anatomy"). Measured before: five things
of 16px/600 on one screen, and docks of 174 (Reminders), 122 (Timeline) and 114 (Ask, Questions) at 390; after: every
page title 18.4/600, panel titles 14.7, and 114, 114, 62 and 62."""

import re

import pytest

from tests._app_js import index_html_text
from tests._css_paths import CSS_DIR

HTML = index_html_text()
FLAT = ':root:is([data-palette="utilitarian"], [data-palette="paper"], [data-palette="mono"])'


def _sheet(name: str) -> str:
    return re.sub(r"/\*.*?\*/", "", (CSS_DIR / name).read_text(encoding="utf-8"), flags=re.S)


def _rule(css: str, selector: str) -> str:
    found = re.findall(rf"(?:(?<=\n)|(?<=^)){re.escape(selector)} \{{([^}}]*)\}}", css)
    assert found, selector
    return " ".join(found)


MISC = _sheet("07-whiteboard-misc.css")
SHELL = _sheet("00-tokens-shell.css")


def test_a_page_title_is_the_largest_and_a_panels_is_a_step_under():
    """Source text: the title is h3's size, a side panel's and a skill card's the size under it."""
    title = _rule(MISC, ".dock-identity h2,\n.dock-chip > strong")
    assert "font-size: var(--text-h3);" in title and "font-weight: 600;" in title
    assert "font-size: var(--text-lg);" in _rule(MISC, ".sidebar-head h2")
    assert "font-size: var(--text-lg);" in _rule(_sheet("library-lazy.css"), ".skill-card .skill-card-title")


def test_the_tab_strip_has_no_box():
    """Source text: no ground and no shadow under the main tabs, and no edge on the chosen one in the flat looks."""
    for body in re.findall(r"\n#tab-bar \{([^}]*)\}", SHELL):
        assert "background" not in body and "box-shadow" not in body, body
    assert "--glide-ring: none;" in _rule(MISC, f"{FLAT} #tab-bar")
    chosen = f"{FLAT} #top-bar #tab-bar button.active"
    assert "box-shadow: none;" in _rule(MISC, chosen).rsplit("var(--pick-ring)", 1)[-1]
    assert MISC.rindex(chosen + " {") > MISC.index(chosen + ",")


def test_the_chosen_tab_keeps_its_ground():
    """Source text: with the edge gone, the soft ground and the accent's ink say which tab is open."""
    group = MISC[MISC.index(f"{FLAT} #top-bar #tab-bar button.active,") :]
    group = group[: group.index("}")]
    assert "background: var(--accent-soft);" in group and "color: var(--accent-text);" in group


@pytest.mark.parametrize("control", ["ask-history-toggle", "questions-ask"])
def test_a_worded_action_folds_with_the_rest_on_a_phone(control):
    """Source text: with no search field to share a row with, one worded button took a row of its own."""
    tag = HTML[HTML.index(f'<button id="{control}"') :]
    tag = tag[: tag.index("</button>")]
    assert "data-fold-narrow" in tag[: tag.index(">")] and 'class="dock-word"' in tag


def test_the_reminders_filter_is_in_the_zone_that_folds():
    """Source text. In the find zone it was a third row at 390."""
    dock = HTML[HTML.index('data-dock-name="reminders"') :]
    assert (
        dock.index('class="dock-group dock-find"')
        < dock.index('class="dock-arrange"')
        < dock.index('id="reminder-filter"')
    )
    assert dock.index('id="reminder-filter"') < dock.index('class="dock-actions"')


def test_a_folded_zone_says_what_it_holds():
    """Source text: Ask's folded zone is a model select and sorts nothing."""
    ask = HTML[HTML.index('data-dock-name="ask"') :]
    assert 'class="dock-arrange" data-fold-word="Model"' in ask[: ask.index("dock-actions")]
    fold = (CSS_DIR.parent / "js" / "phone-dock-folding.js").read_text(encoding="utf-8")
    assert "dataset.foldWord" in fold


def test_captures_stuck_foot_is_one_line_of_buttons_on_a_phone():
    """Source text: at two lines, 107px, it lay over the Filing select at 390x844; at one, 74px, it does not."""
    phone = MISC[
        MISC.index("  .capture-commit-row > #save-draft-btn,\n  .capture-commit-row > #save-btn {")
        - 400 :
    ][:600]
    assert "row-gap: 0;" in phone and "flex: 1 1 100%;" in phone
    assert "flex: 1 1 auto;" in phone.split("#save-btn {", 1)[1]


def test_the_room_for_the_floating_button_is_inside_the_card():
    """Source text: outside it, a short Library page's card stood 49px off the foot at 390 (729 against 778)."""
    lazy = _sheet("library-lazy.css")
    room = "padding-bottom: calc(var(--target-min) + 2 * var(--space-5));"
    assert room in lazy[lazy.index("  .library-view-section > section.card,\n  #wb-boards-landing > section.card {") :][:250]
    assert room not in _rule(lazy, "  body.scroll-top-visible .library-view-section")
