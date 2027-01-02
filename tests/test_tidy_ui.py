"""Tidy's sheet is built from the recipes DESIGN.md names (INBOX 691), and
it is findable from where people look (the owner: "no use having them if the
user doesnt know about them"): the Notes dock, the command palette, Tools and
features, the Guide."""

from __future__ import annotations

import json
import re
from pathlib import Path

from tessellate.ai import help_chat
from tests import _js_scope
from tests._guide import guide
from tests._app_js import lazy_modules_source

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"


def _read(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def test_the_sheet_is_the_inbox_recipe_with_checkable_rows():
    tidy = _read("tidy.js")
    assert 'name: "tidy"' in tidy and "openSheet({" in tidy
    assert 'overview.id = "tidy-overview"' in tidy and 'pane.id = "tidy-review"' in tidy
    assert 'label.className = "note-picker-row tidy-row"' in tidy
    assert 'box.className = "visually-hidden note-picker-box"' in tidy
    assert 'setAttribute("data-help-for", "tidy-help")' in tidy
    #: One filled button: every smallButton is ghost but Apply.
    assert len(re.findall(r"smallButton\([^;]*?,\s*false\)", tidy, re.S)) == 1
    assert "pushUndo(" in tidy and "toastAction(" in tidy
    assert "style=" not in tidy


def test_it_is_lazy_and_reached_from_the_dock():
    app = _read("app.js")
    assert 'tidy: ["/css/tidy-lazy.css", "/js/status-late.js", "/js/notes-list-late.js", "/js/tidy.js", "/js/tidy-shelves.js"]' in lazy_modules_source()
    assert 'tidy: ["openTidySheet"]' in app
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    dock = html[html.index('data-dock-name="notes"') : html.index('id="batch-bar"')]
    assert 'id="notes-tidy"' in dock and 'id="notes-tidy-count"' in dock
    assert '$("notes-tidy").addEventListener("click", () => openTidySheet())' in _read("wiring.js")


def test_it_is_in_the_palette_tools_and_features_and_the_guide():
    #: The note, tag and category rows moved to palette-notes.js (4b6b3f470); the palette loads it first.
    assert "openTidySheet()" in _js_scope.unwrapped(_read("palette-notes.js"))
    catalogue = _read("app-features.js")  # featureCatalog moved here with the boot diet (Brief 80)
    for reveal in ("tidy", "tidy-links", "tidy-duplicates", "tag-manager", "notes-review"):
        assert f'reveal: "{reveal}"' in catalogue
    topics = help_chat._matching_topics("how do I tidy up weak links without the ai")
    assert any(t["id"] == "tidy" for t in topics)


CSS = ROOT / "frontend" / "css" / "tidy-lazy.css"


def _rule(css: str, selector: str) -> str:
    """The body of the first rule whose selector list contains `selector`."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    for match in re.finditer(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", css):
        if selector in [s.strip() for s in match.group(1).split(",")]:
            return match.group(2)
    raise AssertionError(f"no rule for {selector}")


def test_the_automatic_switch_is_the_apps_switch_with_no_chip_behind_it():
    """INBOX 718: the row's accent fill (checked) and neutral lift (hover) read
    as a chip. The switch itself stays the shared pill (no size is declared
    here), and the row is bare in all four states."""
    css = CSS.read_text(encoding="utf-8")
    for state in (
        ".tidy-card .setting-check.tidy-auto",
        ".tidy-card .setting-check.tidy-auto:hover",
        ".tidy-card .setting-check.tidy-auto:has(input:checked)",
        ".tidy-card .setting-check.tidy-auto:has(input:checked):hover",
    ):
        assert "background: transparent" in _rule(css, state), state
    assert not re.search(r"\.tidy-auto[^{]*input[^{]*\{[^}]*(width|height)", css)


def test_one_spacing_token_between_the_blocks_of_the_sheet():
    """INBOX 718: "no vertical spacing between elements". The card's gap is the
    only space between blocks (the inbox recipe's margins are zeroed), it is
    at least --space-3, and Recent runs holds its rows with padding."""
    css = CSS.read_text(encoding="utf-8")
    assert "gap: var(--space-5)" in _rule(css, ".sheet-card.tidy-card")
    assert "margin: 0" in _rule(css, ".tidy-card .inbox-desc")
    assert "padding-block: var(--space-2)" in _rule(css, ".tidy-history-row")


def test_recent_runs_is_a_quiet_disclosure_row():
    """T2 (INBOX 830): Recent runs is DESIGN's disclosure row, a
    `button.ghost.disclosure-row` with the one caret, not a full-width
    bordered box; the list under it folds by `aria-expanded`."""
    tidy = _read("tidy.js")
    block = tidy.split("async function tidyHistory(")[1].split("\n}\n")[0]
    assert 'head.className = "ghost small disclosure-row tidy-history-head";' in block
    assert 'head.setAttribute("aria-expanded", "false")' in block and "list.hidden = true;" in block
    css = CSS.read_text(encoding="utf-8")
    assert "border:" not in _rule(css, ".tidy-history")


def test_a_review_opens_in_place_with_a_back_link_and_no_bar_when_empty():
    """T1 (INBOX 830): the back is a quiet link over the review's name, not a
    bordered button beside a small title; an empty review is one line, with
    no All, None or disabled action."""
    tidy = _read("tidy.js")
    assert 'back.classList.add("quiet", "tidy-back-link");' in tidy
    foot = tidy.split("function tidyFoot(")[1].split("\n}\n")[0]
    assert "state.foot.hidden = !state.rows.length;" in foot
    css = CSS.read_text(encoding="utf-8")
    assert "flex-direction: column" in _rule(css, ".tidy-nav")


def _apply_table() -> dict[str, list[str]]:
    tidy = _read("tidy.js")
    block = tidy[tidy.index("const TIDY_APPLY = {") : tidy.index("function tidyApplyWords")]
    table: dict[str, list[str]] = {}
    for key, words in re.findall(r'"?([\w-]+)"?: \[([^\]]*)\]', block):
        table[key] = re.findall(r'"([^"]*)"', words)
    return table


def test_every_review_button_says_what_it_changes_in_plain_words():
    """INBOX 718: "what is naming???". Each review's button is a plain verb
    with the thing it acts on, the same words the review's description uses
    (so the sheet never names a button it has not explained), and no review
    still says Name, Unlink or Apply alone."""
    from tessellate.entry import tidy as rules

    table = _apply_table()
    assert set(table) == set(rules.REVIEWS)
    for key, (bare, one, many) in table.items():
        assert bare in rules.REVIEWS[key].about, f"{key}: the description never says '{bare}'"
        assert "{n}" in one and "{n}" in many
        for word in (bare, one, many):
            assert not re.match(r"(Name|Unlink|Apply)\b", word), word
    assert table["link-reasons"][0] == "Add reasons"
    tidy = _read("tidy.js")
    assert "Add reasons to all in the background" in tidy
    assert "Name all in the background" not in tidy and "ph:check Name" not in tidy


def test_the_review_picker_is_an_overview_of_all_nine_not_a_dropdown():
    """INBOX 718: "is it possible to see all issues identified??". A row per
    review (eleven since WORLD_CLASS 23 added the two category reviews)
    (icon, name, count, one line on what it finds), the empty ones last, a
    row opens its review and a back button returns."""
    from tessellate.entry import tidy as rules

    tidy = _read("tidy.js")
    assert 'select.id = "tidy-review"' not in tidy and 'select.className = "inbox-kind"' not in tidy
    block = tidy[tidy.index("const TIDY_ICONS") : tidy.index("async function openTidySheet")]
    icons = re.findall(r'^\s*"?([\w-]+)"?: "([\w-]+)",$', block, re.M)
    assert {k for k, _ in icons} == set(rules.REVIEWS), "every review has its glyph"
    assert len({v for _, v in icons}) == len(rules.REVIEWS), "and no two share one"
    font = (ROOT / "frontend" / "vendor" / "phosphor" / "style.css").read_text(encoding="utf-8")
    for _, glyph in icons:
        assert f".ph-{glyph}:" in font, glyph
    #: The clear reviews are said once, on one line that opens them (L-ui-modernisation-6974, 5).
    draw = tidy[tidy.index("function tidyOverviewDraw") : tidy.index("function tidyOverviewRow")]
    assert "Nothing to tidy in ${clear.length}" in draw and 'setAttribute("aria-expanded"' in draw
    assert tidy.count("Nothing to tidy in") == 1 and 'count.textContent = "Nothing to tidy"' not in tidy
    assert 'smallButton("ph:arrow-left All reviews"' in tidy and 'back.id = "tidy-back"' in tidy
    assert 'button.addEventListener("click", () => tidyShow(review.key))' in tidy
    #: The dock's badge is still the total of every review.
    assert "count.textContent = body.total > 99" in tidy


def test_the_help_popover_is_four_short_lines():
    """INBOX 718: "massive and takes up a lot of room". What each review finds
    and changes is in its own description, not the '?'."""
    card = _read("tidy.js").split('helpCard("tidy-help"', 1)[1].split("]);", 1)[0]
    rows = re.findall(r'^\s*\["([^"]*)", "([^"]*)"', card, re.M)
    assert 1 <= len(rows) <= 4
    #: `tests/test_help_short.py` holds every card's words; this one stays the shortest kind.
    assert all(len(text) <= 60 for _, text in rows), rows


def test_a_help_popover_is_never_laid_over_its_own_trigger():
    """INBOX 718: "this popup covers the ? button". `placeHelpPopover` used to
    pin a panel too tall for either side to the window's bottom edge, which
    slid it over a trigger in the lower half. It now takes `menuSidePlan`'s
    answer (below, above, else the roomier side capped and scrolling) and the
    cap is cleared when it closes. `scratchpad/ui-sweeps/tidyflows.js PART=718` measures
    it in a 360px-high window."""
    menus = _read("menus-help.js")
    place = menus[menus.index("function placeHelpPopover") : menus.index("const openHelpPopovers")]
    assert "menuSidePlan(bh, anchor, 10, margin)" in place  # `bh` is box.height read once (L-ui-modernisation-1362 layout box)
    assert "innerHeight - margin - box.height" not in place.replace("window.", "")
    assert 'panel.style.maxHeight = ""' in menus


def test_the_badge_does_not_ask_the_server_while_the_app_is_locked():
    """Audit 2026-10-10: `wiring.js` loads this module 4 s after the page, and
    on the lock screen `GET /tidy` went out with no token: a 401 and a console
    error on every launch."""
    badge = _read("tidy.js").split("async function tidyBadge(", 1)[1].split("\n}\n", 1)[0]
    assert badge.index("if (!authToken()) return;") < badge.index('apiJson("/tidy"')


def test_a_suggestion_can_be_dismissed_for_good_from_its_row():
    """INBOX 783, the owner: "how do I delete a suggestion??". The cross sits
    beside the label (a button inside a label is a second control in the
    first), asks the server to remember it, and the toast's Undo brings it
    back; the '?' says so."""
    tidy = _read("tidy.js")
    assert 'dismiss.className = "ghost icon-only small tidy-dismiss"' in tidy
    assert "li.append(label, dismiss)" in tidy
    assert "/dismiss`" in tidy and '"undismiss"' in tidy and "offerUndo(" in tidy
    assert "cross dismisses it for good" in guide("tidy")
    css = (ROOT / "frontend" / "css" / "tidy-lazy.css").read_text(encoding="utf-8")
    assert ".tidy-row-item" in css and ".tidy-dismiss" in css


def test_the_card_is_tall_enough_for_all_eleven_rows_on_a_laptop():
    """L-world-class-872: the shared sheet stops at 66dvh (594px at 900), and the
    overview's eleven 48px rows with their gaps are 568px before the head and the
    card's padding, so the list scrolled (scrollHeight 572 in clientHeight 491).
    The owner asked to see every issue without a scroll, so this card takes 80dvh
    (720px at 900), which holds the head, the rows and the foot with room over."""
    css = (ROOT / "frontend" / "css" / "tidy-lazy.css").read_text(encoding="utf-8")
    rule = re.search(r"\.sheet-card\.tidy-card\s*\{([^}]*)\}", css)
    assert rule, "no .sheet-card.tidy-card rule"
    match = re.search(r"max-height:\s*(\d+)dvh", rule.group(1))
    assert match and int(match.group(1)) >= 80, "the tidy card must not stop at the sheet's 66dvh"


def test_a_suggested_row_is_a_reason_an_accept_and_a_menu():
    """Source text: the three row builders are the whole of it (L-ui-modernisation-6974, 6); measured in the app."""
    inbox = _read("suggestions-inbox.js")
    assert "inboxScoreBar" not in inbox and "link-suggestion-bar" not in inbox
    acts = inbox[inbox.index("function inboxActions(") :][:600]
    assert "answer: true" in acts and "adaptPace.rows(kind)" in acts
    assert inbox.count("inboxActions(") == 3, "one builder, used by links and by the names and types row"


def test_a_confirm_never_says_ok_and_category_buttons_are_quiet():
    """The verb is run for real (L-ui-modernisation-6974, 7 and 8)."""
    import subprocess

    dialogs = _read("dialogs.js")
    fn = dialogs[dialogs.index("confirmDialog.verb = ") : dialogs.index("// One confirm at a time")]
    asks = ["Delete this?", "Permanently delete this note?", "Restart Tessellate?", "These words come from a note. Add them anyway?"]
    script = f"const confirmDialog={{}};{fn};console.log(JSON.stringify({json.dumps(asks)}.map(confirmDialog.verb)))"
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == ["Delete", "Delete", "Restart", "Continue"]
    assert '[state.allButton, create].forEach((b) => b.classList.add("quiet"));' in _read("categories-panel.js")


def test_a_panel_heads_buttons_never_come_and_go():
    """Source text: one declaration; measured in the app. The owner, 2026-12-27: "those buttons disappear so it looks
    wierd", so where a panel goes and minimise stand beside Close always, not only under the pointer."""
    css = (Path(__file__).resolve().parent.parent / "frontend" / "css" / "panel-movable-lazy.css").read_text()
    hidden = [line for line in css.splitlines() if ":hover" in line and ".panel-min" in line]
    assert not hidden, hidden


def test_a_glyph_only_settings_button_keeps_no_gap_for_its_hidden_words():
    """Source text: the rules that hide the words; measured in the app (each glyph stood 3px left of its middle)."""
    css = (Path(__file__).resolve().parent.parent / "frontend" / "css" / "settings-controls-lazy.css").read_text()
    rules = [body for body in re.findall(r"\{([^{}]*)& > \.ph \{ font-size: var\(--text-lg\)", css)]
    assert len(rules) >= 3 and all("gap: 0;" in body for body in rules)

def test_desktop_sheets_open_at_one_height():
    """Source text: one rule; tops measured 90 for three sheets at 1440x900 (L-ui-modernisation-6974, 3)."""
    css = (Path(__file__).resolve().parent.parent / "frontend" / "css" / "01-forms-settings.css").read_text()
    rule = css[css.index(".modal-overlay.sheet-overlay:not(.sheet-modeless, .sheet-corner, [data-panel-moved]) {") :]
    assert rule[: rule.index("}")].count("align-items: flex-start;") == 1 and "padding-top: 10dvh;" in rule


def test_the_palette_says_each_thing_once():
    """Source text: a row says its sentence and key, and no pane beside the list says them again (L-ui-modernisation-6974, 9).

    The pane went when the palette and Find anything became one box; this keeps a second telling from coming back."""
    front = Path(__file__).resolve().parent.parent / "frontend"
    assert "palette-preview" not in "".join(p.read_text(encoding="utf-8") for p in sorted((front / "css").glob("*.css")))
    assert "palette-preview" not in (front / "index.html").read_text(encoding="utf-8")
    for name in ("app-palette.js", "find-box.js"):
        assert "richPickerPreview(" not in _read(name), name


def test_the_graph_cards_close_out_ranks_the_icon_buttons_centring():
    """Source text: one selector; measured in the app. `button.icon-only` centres itself on its row, so a one-class
    rule left the X halfway down a five-line title (the owner, 2026-12-27)."""
    css = (Path(__file__).resolve().parent.parent / "frontend" / "css" / "graph-lazy.css").read_text()
    assert re.search(r"\.graph-hovercard-head > \.graph-hovercard-close \{[^}]*align-self: flex-start", css)
