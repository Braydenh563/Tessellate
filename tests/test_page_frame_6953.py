"""Source text: layout is measured in a browser the suite does not run (`scratchpad/ui-sweeps/heads.js rest`); the rule
is held as its CSS and markup. Every page shares one frame (L-ui-modernisation-6953; docs/DESIGN.md, "Page anatomy" 3
and 4). Measured at 1440 with real scrollbars before: right edges 1418, 1422 and 1432, feet from 310 to 855; after:
1432 and 855 on every page."""

import re

import pytest

from tests._app_js import index_html_text
from tests._css_paths import CSS_DIR

SHELL = (CSS_DIR / "00-tokens-shell.css").read_text(encoding="utf-8")
FRAME = SHELL[SHELL.index("/* **One frame**") : SHELL.index("\n.layout {")]
HTML = index_html_text()
SCROLLERS = ("#tab-notes .layout > .tab-main", ".tab-page > .library-view-section", "#wb-boards-landing")


def test_every_scroller_keeps_its_bar_in_the_gutter():
    """Source text: the three nested scrollers take one rule, and the page itself the same sum."""
    block = FRAME[: FRAME.index("scrollbar-gutter: stable;")]
    for scroller in SCROLLERS:
        assert scroller in block, scroller
    assert "margin-right: calc(-1 * var(--page-gutter));" in block
    bars = FRAME[FRAME.index("@media (hover: hover) and (pointer: fine)") :]
    for scroller in (*SCROLLERS, "\n    .tab-page,"):
        assert scroller in bars, scroller
    assert "padding-right: max(0px, calc(var(--page-gutter) - var(--space-3)));" in bars, "the padding is what the bar leaves"
    assert "width: min(var(--space-3), var(--page-gutter));" in bars, "never wider than the gutter it stands in"


def test_no_other_rule_moves_a_scrollers_right_edge():
    """Source text: a second right padding on one of them is how Notes stood 14px short of the Library."""
    again = []
    for path in sorted(CSS_DIR.glob("*.css")):
        text = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
        for m in re.finditer(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", text):
            mine = re.search(r"(\.layout ?> ?\.tab-main|(?<=> )\.library-view-section|#wb-boards-landing)\s*(,|$)", m.group(1))
            if mine and re.search(r"(padding|margin)(-right|-inline(-end)?)?:", m.group(2)):
                again.append(f"{path.name}: {m.group(1).strip()[:80]}")
    allowed = [a for a in again if a.startswith("00-tokens-shell.css")]
    assert again == allowed, again


@pytest.mark.parametrize("surface", ["capture", "ask"])
def test_a_form_page_has_the_same_head_as_a_list(surface):
    """Source text: Capture and Ask open with a dock, the `?` in its identity zone after the title."""
    card = HTML[HTML.index(f'<section class="card" id="{surface}">') :]
    dock = card[card.index('<div class="dock"') : card.index('<div class="help-body') if surface == "ask" else card.index('id="capture-help-hint"')]
    assert card.index('<div class="dock"') < card.index("<h2")
    identity = dock[dock.index("dock-identity") : dock.index("</div>")]
    assert identity.index("<h2") < identity.index("graph-help-toggle")


@pytest.mark.parametrize(("dock", "title"), [("chat", 'id="chat-title"'), ("timeline", '<h2 id="timeline-count"'), ("graph", 'id="graph-stats"')])
def test_the_help_follows_the_title(dock, title):
    """Source text: the `?` stood 930px (Chat) and 1220px (Timeline) from the title it explains."""
    bar = HTML[HTML.index(f'data-dock-name="{dock}"') :]
    end = min(i for i in (bar.find("dock-actions"), bar.find("dock-find")) if i > 0)
    assert bar.index(title) < bar.index("graph-help-toggle") < end


def test_a_short_page_reaches_the_foot():
    """Source text: a card in the Notes column, the skills list and Reminders takes the height that is left."""
    assert "#tab-notes .layout > .tab-main > .card {\n  flex: 1 0 auto;" in FRAME
    skills = (CSS_DIR / "07-whiteboard-misc.css").read_text(encoding="utf-8")
    assert ".skills-split > .tab-main > .card {\n  flex: 1 0 auto;" in skills
    reminders = (CSS_DIR / "reminders-lazy.css").read_text(encoding="utf-8")
    assert "align-content: stretch;" in reminders and "#reminder-month,\n  #reminder-compose:has(+ .hidden) {\n    flex: 1 0 auto;" in reminders
    #: `.tab-page > *` centres its children, which in the Reminders grid is down the page.
    assert "#reminder-list-card {\n  align-self: stretch;\n  flex: 1 0 auto;" in reminders


def test_a_narrow_screen_folds_the_help_out_of_a_title_zone_too():
    """L-graph-8200: the Graph's `?` follows its title, and on a phone that zone is hidden: the `?` must still reach the menu."""
    js = (CSS_DIR.parent / "js" / "phone-dock-folding.js").read_text(encoding="utf-8")
    assert ':scope > :is(.dock-actions, .dock-identity) > [data-fold-narrow]' in js
    assert ':scope > * > .dock-action-slot[data-for=' in js
