"""The notes surface on a phone, as an auditor drove it (2026-10-03).

Each test pins one defect measured in Chromium at 390 with touch:

* A tap on a note opened nothing: the swipe handler settled every lift-off,
  a tap included, and the note page refuses a row that is settling.
* The categories drawer drew a chip cloud: two columns of pills, the long
  name 727px wide in a 320px sheet, 30px rows, each ⋯ 17px above its row;
  choosing a category left the drawer over the list.
* A toast stood over the floating New note button.
* The command palette found nothing for "manage", "categories", "#food" or
  "move".
"""

import re
from pathlib import Path
from tests import _js_scope
from tests._app_js import frontend_text
from tests._css_paths import FORMER_10, sheets


ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"


def _read(name: str) -> str:
    return (FRONTEND / ("js/" + name if name.endswith(".js") else name)).read_text(encoding="utf-8")


def _function(source: str, name: str) -> str:
    start = re.search(rf"^(?:async )?function {name}\(", source, re.M)
    assert start, f"{name} not found"
    rest = source[start.end():]
    end = re.search(r"^}", rest, re.M)
    return rest[: end.start()]


def test_a_tap_is_not_settled_as_a_swipe():
    swipe = _function((frontend_text("phone-shell.js") + frontend_text("phone-gestures.js")), "initRowSwipe")
    end = swipe[swipe.index("const end = "):]
    # The row only settles once the gesture was decided as a horizontal drag;
    # a tap (never decided) leaves the row alone so its click opens the note.
    assert end.index("if (!decided) return;") < end.index("settle(li);")
    page = _function((frontend_text("phone-shell.js") + frontend_text("phone-gestures.js")), "initNotePage")
    assert 'classList.contains("is-settling")' in page


def _phone_block_with(css: str, needle: str) -> str:
    """Every `max-width: 599.98px` block, in load order, joined; one of them holds `needle`.

    One block of 10-responsive.css until UI plan 13b moved each rule beside its
    component, so the phone rules of one surface now sit in several blocks."""
    blocks = []
    for match in re.finditer(r"@media \(max-width: 599\.98px\) \{", css):
        depth, i = 1, match.end()
        while depth:
            depth += {"{": 1, "}": -1}.get(css[i], 0)
            i += 1
        blocks.append(css[match.end():i])
    assert any(needle in b for b in blocks), f"no phone block holds {needle}"
    return "\n".join(blocks)


def _rule(block: str, selector: str) -> str:
    """The last rule for `selector` in `block`: the one that wins on source order."""
    rest = block[block.rindex(selector + " {"):]
    return rest[: rest.index("}")]


def test_the_categories_drawer_is_one_column_of_touch_rows():
    css = sheets(*FORMER_10)
    block = _phone_block_with(css, "#sidebar ul#category-list {")
    lst = _rule(block, "#sidebar ul#category-list")
    assert "flex-direction: column" in lst and "flex-wrap: nowrap" in lst
    assert "min-height: var(--target-min)" in _rule(block, "#sidebar ul#category-list > li")
    # The ⋯ sits in its row: the hover overlay's translate must not outlive
    # its absolute position, a touch must reach it, and it never shrinks.
    kebab = _rule(block, "#category-list li .category-actions")
    for rule in ("position: static", "transform: none", "pointer-events: auto", "flex: 0 0 auto"):
        assert rule in kebab


def test_a_phone_toast_stands_above_the_floating_button():
    css = sheets(*FORMER_10)
    selector = 'body:is([data-tab=notes],[data-tab=graph],[data-tab=library],[data-tab=timeline],[data-tab=reminders]) #toast-box'
    lifted = _rule(_phone_block_with(css, selector), selector)
    # The fab's own line (its offset above the tab bar) plus its height.
    assert "var(--bottom-tabs-h) + var(--space-5)" in lifted
    assert "var(--target-min)" in lifted
    fab = (FRONTEND / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8")
    assert "bottom: calc(var(--status-bar-h) + var(--bottom-tabs-h) + var(--space-5)" in fab


def test_the_command_palette_carries_the_notes_rows():
    #: The rows moved to palette-notes.js (L624, the file size ratchet).
    palette = _js_scope.unwrapped(_read("palette-notes.js"))
    rows = _function(palette, "notesPaletteCommands")
    for label in (
        "Manage categories",
        "Go to category: ${name}",
        "Show notes tagged #${tag}",
        "to category`",
        "Tidy notes, links and tags",
        "Name link reasons",
        "Find duplicate notes",
    ):
        assert label in rows, label
    # The palette's row shape (`docPaletteCommands`): group, label, run.
    #: Six, then three more for Tidy (INBOX 691): the reviews, and two by name;
    #: then two for the note in hand (L693): ask Atlas about it, file it again;
    #: then "Sort unfiled notes into categories".
    assert rows.count("group: ") == rows.count("run: ") == 12
    # Every run waits for Enter's keypress to finish, or a sheet that focuses
    # its first row takes that keypress as a press on the row.
    assert rows.count("run: paletteLater(") == 12
    assert "filterNotesByTag(tag)" in rows
    assert "chooseNoteCategory(ids," in rows and "openManageCategories()" in rows
    assert "openBulkTags(ids)" in rows and "openTagsSheet()" in rows
    go = _function(palette, "paletteGoToCategory")
    assert '$("category-list")' in go and ".click()" in go
    hand = _function(palette, "paletteNotesInHand")
    for source in ("selectedIds", "notePageOpenId", "appState.get(\"note\")", "overlayReturnFocus"):
        assert source in hand
    # Both sheets load on first use, so the palette may call them at boot.
    app = _read("app.js")
    assert '"chooseNoteCategory"' in app and '"openManageCategories"' in app


def test_the_palette_asks_for_the_notes_rows_with_the_query():
    palette = _js_scope.unwrapped(_read("app-palette.js"))
    #: Brief 90 moved the list's assembly into `paletteBase`, which `paletteMatches` reads first.
    assert "paletteBase(lowered)" in _function(palette, "paletteMatches")
    assert "...notesPaletteCommands(lowered)" in _function(palette, "paletteBase")


def test_the_drawer_opener_says_what_it_holds_and_closes_on_a_choice():
    shell = (frontend_text("phone-shell.js") + frontend_text("phone-gestures.js"))
    assert '[data-dock-name="notes"]\', label: "Categories" }' in shell
    assert "Categories and tags" not in shell
    # One closer for Notes' categories and Chat's conversations (chatpass: Chat's + left its drawer open).
    # (`mountPhoneSidebarOpeners.closeOnChoose`: a property, not a global, so a load-time block names no surface id, test_surface_templates.)
    assert 'onSurface("notes", () => mountPhoneSidebarOpeners.closeOnChoose("sidebar", ["category-list"]));' in shell
    close = shell[shell.index("mountPhoneSidebarOpeners.closeOnChoose = "):]
    close = close[: close.index("\n};\n")]
    # Through the one setter, which keeps the sidebar's inert in step (sheets-selects.js).
    assert "setSidebarSheet(aside, false)" in close
    assert 'setAttribute("aria-expanded", "false")' in close


def test_a_note_line_still_too_wide_after_folding_wraps_instead_of_clipping_its_actions():
    """UX audit 2026-10-19, 390 wide: a long-titled card's category (104px),
    three 44px icon facts, the time and the 44px More actions button need 392px
    in a 316px line; the li (overflow hidden, scrollWidth 418 vs 358) cut the
    button at x 388-432. After the fix a line that `fitNoteMetas` has folded
    (any `.is-icon` child) may wrap: the li scrollWidth equals its clientWidth
    (358) and the button sits at x 312-356."""
    css = (FRONTEND / "css/01-forms-settings.css").read_text(encoding="utf-8")
    #: L-ui-modernisation-439 widened the wrap from folded lines to every phone
    #: line (a line with nothing left to fold overflowed too); folded lines still wrap.
    assert ".entry-meta.note-meta:not(.is-measuring) {\n    flex-wrap: wrap;" in css


def test_the_phone_history_menu_opens_below_the_header_not_above_the_viewport():
    """UX audit 2026-10-19, 390x844: `openNavHistoryMenu` anchors to
    `#status-back` (header, y 6-50) and always opens upward, so the menu sat
    at top -304, wholly off screen. After: y 62 to 369."""
    css = (FRONTEND / "css/nav-history-lazy.css").read_text(encoding="utf-8")
    block = css[css.index("#status-nav-history-menu {"):]
    block = block[: block.index("}")]
    assert "translate: 0 calc(100% + var(--target-min) + 2 * var(--space-1));" in block
    assert "!important" not in block
