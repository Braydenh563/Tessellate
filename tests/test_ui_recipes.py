"""New UI goes through DESIGN.md's recipe index, and drift is a ratchet.

The owner: "all the ui issues and stuff with popup menus, ui not matching
and more happen when new features are added or changed because you don't
follow design.md". Two things a diff cannot show and a review misses:

1. A glass surface that is not on the `[data-glass="off"]` list stays
   glassy with the setting off, and blurs at a radius of its own. Every
   selector that declares a backdrop-filter must be on that list or in the
   families DESIGN.md names.
2. A menu built by hand instead of `kebabMenu()` positions itself, clamps
   itself and closes itself differently from every other menu in the app,
   and that is where "the menu is crushed" reports come from. The count of
   hand-built `role="menu"` elements per file may only fall.

Both are ratchets: the known drift is frozen here so the lint starts green;
a fix removes an entry, a new offender fails the build.
"""

from __future__ import annotations

from tests._design import design_text
from tests._help_text import help_chat_text, help_more_text

import html as html_lib
import re
from html.parser import HTMLParser
from pathlib import Path

from tests import _js_scope
from tests._app_js import JS_DIR, MOVED_OUT, app_js_family, app_js_text, frontend_text, joined_file, lazy_modules_source, with_pieces, documents_text
from tests._js_scope import unwrapped, canvas_text
from tests._css_paths import FORMER_08, FORMER_10, sheets
from tests._css_unwrap import unwrap as _unwrap
from tests._css_unwrap import unwrap_all
from tests._app_js import index_html_text
from tests._js_run import function as js_function, run
from tessellate.ai import help_chat

ROOT = Path(__file__).resolve().parent.parent
CSS = sorted((ROOT / "frontend" / "css").glob("*.css"))
JS = sorted((ROOT / "frontend" / "js").glob("*.js"))

# The families DESIGN.md names as glass on purpose; anything else must be on
# the glass-off list by its own name.
GLASS_FAMILIES = {
    ".card", ".glass", "header#top-bar", "#top-bar", ".modal-card", ".space-dialog",
    ".dock-menu", ".action-menu", ".select-menu", ".help-body",
    ".toast", ".command-palette-card", ".scroll-top", ".notes-subtabs", ".library-subtabs",
    ".contents-heading", ".graph-zoom", ".sidebar-panel",
}

# Selectors that blurred before this lint existed and are not yet on the
# list. May only shrink: fix one by adding it to the `[data-glass="off"]`
# list in 03-dashboard-widgets.css (or by removing its blur) and delete it
# here. Never add to it.
KNOWN_GLASS_DRIFT = set()


def _rules(css: str):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    for match in re.finditer(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", css):
        yield match.group(1).strip(), match.group(2)


def _glass_off_names() -> set[str]:
    css = (ROOT / "frontend" / "css" / "03-dashboard-widgets.css").read_text(encoding="utf-8")
    names = set()
    for selector, body in _rules(css):
        if 'data-glass="off"' in selector and "backdrop-filter: none" in body:
            for part in selector.split(","):
                part = part.strip()
                tail = part.split("]")[-1].strip()
                if tail:
                    names.add(tail.split()[0].split(":")[0])
    return names


def _leading_name(selector: str) -> str:
    selector = selector.strip()
    if selector.startswith("@"):
        return ""
    token = re.split(r"[\s>+~:\[]", selector, maxsplit=1)[0]
    return token or selector


def _without_glass_only_blocks(css: str) -> str:
    """The sheet less each nested block written only for glass on: with glass off there is no blur in it to take away."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    while found := re.search(r""":root:not\(\[data-glass="off"\]\)[^{};,]*\{(?=[^{}]*[;{])""", css):
        depth, at = 1, found.end()
        while depth:
            depth += {"{": 1, "}": -1}.get(css[at], 0)
            at += 1
        css = css[: found.start()] + css[at:]
    return css


def test_every_blurred_surface_is_on_the_glass_off_list_or_in_a_named_family() -> None:
    allowed = _glass_off_names() | GLASS_FAMILIES | KNOWN_GLASS_DRIFT
    offenders = []
    for path in CSS:
        for selector, body in _rules(_without_glass_only_blocks(path.read_text(encoding="utf-8"))):
            if "backdrop-filter:" not in body or "backdrop-filter: none" in body:
                continue
            for part in selector.split(","):
                name = _leading_name(part)
                if not name or name.startswith("@") or name.startswith(":root"):
                    continue
                full = part.strip()
                # Written only for glass on, so with glass off there is no blur to take away.
                if full.startswith(':where(:root:not([data-glass="off"])'):
                    continue
                if any(fam in full for fam in GLASS_FAMILIES):
                    continue
                if name in allowed or any(n in full for n in allowed):
                    continue
                offenders.append(f"{path.name}: {full}")
    assert offenders == [], (
        "a blurred surface that is not on the [data-glass=off] list (DESIGN.md, "
        "Turning it off) or in a named family: " + "; ".join(sorted(set(offenders)))
    )


# Hand-built menus per file, frozen. `kebabMenu()` in app.js is the recipe;
# the two canvases draw their own because they float over a canvas that has
# no DOM under the pointer.
HAND_BUILT_MENUS = {"app.js": 4, "graph-canvas.js": 1, "whiteboard-ctxmenu.js": 1}


def test_hand_built_menus_do_not_multiply() -> None:
    counts = {}
    for path in JS:
        n = path.read_text(encoding="utf-8").count('setAttribute("role", "menu")')
        if n:
            #: The pieces of the old app.js count as app.js (tests/_app_js.py):
            #: a menu moving between them is not a new menu.
            name = "app.js" if app_js_family(path) else path.name
            counts[name] = counts.get(name, 0) + n
    for name, n in counts.items():
        assert n <= HAND_BUILT_MENUS.get(name, 0), (
            f"{name} builds {n} menus by hand; the recipe is kebabMenu(items, label) "
            "in app.js (DESIGN.md, the recipe index)"
        )


#: Past this many rows a menu is a list you have to read rather than a set of
#: choices you can see, and DESIGN.md's recipe says it is grouped. Five is
#: where the app's own menus sit: measured on the branch head, the ones that
#: are not grouped are all four rows or fewer, and the one that was ten
#: (the table cell's) is the case that asked for the rule.
MENU_GROUP_CEILING = 5


def test_a_long_kebab_menu_is_grouped() -> None:
    """Ten undifferentiated rows is a list, not a menu.

    The table cell's menu covered rows, columns, alignment and the whole
    table in one run of ten, and finding "Align centre" in it meant already
    knowing the order. `kebabMenu` draws a hairline wherever an item's `group`
    changes; this is the ratchet that a command table long enough to need that
    actually declares it.

    Counted on the *table* rather than on the rendered menu, because the menu
    exists only in a browser and this suite cannot see the DOM. A command list
    is a JavaScript array literal of objects each carrying `id:`, which is a
    shape this file can count without running anything.
    """
    docs = documents_text()
    table = docs[docs.index("const DOC_TABLE_COMMANDS = ["):]
    table = table[: table.index("\n];")]
    rows = re.findall(r'^\s{2}\{\n\s+id: "([a-z-]+)",\n\s+group: "([a-z]+)",', table, re.M)
    ids = re.findall(r'^\s+id: "([a-z-]+)",$', table, re.M)
    assert len(ids) > MENU_GROUP_CEILING, (
        "this ratchet is about a menu past the ceiling; the table cell's menu "
        f"is now {len(ids)} rows, so either it shrank or the shape it is "
        "counted by changed"
    )
    assert len(rows) == len(ids), (
        f"{len(ids) - len(rows)} of the table cell menu's {len(ids)} commands "
        "carry no `group`, so kebabMenu draws them as one undifferentiated "
        "list (DESIGN.md, the recipe index: a menu past five rows is grouped)"
    )
    assert len(set(g for _, g in rows)) > 1, "one group over the whole menu groups nothing"
    #: And the recipe has to be able to draw it, which is two lines away in
    #: another file: the separator element and the stylesheet rule for it.
    app = app_js_text()
    assert 'rule.className = "menu-sep"' in app and 'role", "separator"' in app, (
        "kebabMenu no longer draws a separator between groups"
    )
    css = (ROOT / "frontend" / "css" / "02-chat-graph.css").read_text(encoding="utf-8")
    assert ".action-menu > .menu-sep" in css, (
        "the separator has no rule, so a grouped menu draws a zero-height gap"
    )


def test_a_submenu_is_a_menu_in_a_menu_with_a_nested_level_where_a_flyout_cannot_go() -> None:
    """INBOX 1469, DESIGN.md "A menu behind a button": a kebabMenu item with
    `items` is a submenu row (hover 150 ms, click, Right or Enter; Left or
    Escape back), a menu in a menu for the tree, and a nested level with a back
    row under `SUBMENU_STACK`; a menu past ten rows is grouped."""
    app = app_js_text()
    body = app.split("function buildMenuGroupButton(", 1)[1].split("\nfunction entryOverflowMenu(", 1)[0]
    for needle in ('"aria-haspopup", "menu"', '"aria-expanded"', 'role", "menu"', "}, 150)", '"ArrowRight"', '"ArrowLeft"', '"Escape"',
                   "menu-back", "menu-group-open", "menu-nested", "submenu-left", "window.matchMedia(SUBMENU_STACK)"):
        assert needle in body, f"a submenu row lost {needle}"
    query = re.search(r'const SUBMENU_STACK = "([^"]+)"', app).group(1)
    css = (ROOT / "frontend" / "css" / "02-chat-graph.css").read_text(encoding="utf-8")
    assert f"@media {query}" in css and ".action-menu.menu-nested > :not(.menu-group-open)" in css, (
        "the nested level's CSS and SUBMENU_STACK name different screens"
    )
    assert "menu-back" in app.split("function openKebabSheet(", 1)[1][:900], "the back row would close the sheet"
    close = app.split("function closeActionMenus(", 1)[1][:1500]
    assert "menu-nested" in close and "menu-group-open" in close, "a closed menu would reopen inside its nested level"
    lib = frontend_text("library.js")
    #: The group's rows are filtered in place now (submenu-1031 compacted it
    #: for the boot budget); the intent, one group holding the text rows, holds.
    assert re.search(r'Text and description", items: (?:words|menuRows\.filter)', lib), "the picture card's text rows are a flat list again"
    clip = (ROOT / "frontend" / "js" / "obj-clip.js").read_text(encoding="utf-8")
    assert "OBJ_MENU_FOLD = 10" in clip and "buildMenuGroupButton(" in clip, "a card's own rows no longer fold past ten"


def test_a_dock_menu_flyout_walks_by_keyboard_and_leaves_with_escape_and_tab() -> None:
    """Audit D48 (2026-11-02), driven with the keyboard in the Documents editor
    (3 groups): a flyout's rows are the dock's own buttons and switches, which
    carry no `role`, so Right on a group row left the focus there; the first
    Escape in a flyout closed the whole menu from navigation.js's capture
    handler and left the flyout drawn at `<body>`; and Tab walked off the end
    of the document. Documents' own wiring (a lazy file, outside the boot gzip
    ratchet) walks the rows and a `window` capture listener, which runs before
    the `document` one, closes the flyout first."""
    docs = documents_text()
    body = docs.split("function foldDocMenuGroup(", 1)[1].split("const docDownloadGroup", 1)[0]
    assert "const rowsOf = " in body and "getClientRects().length" in body, "the flyout's rows are not walked by the keyboard"
    assert 'label:not(.hidden) > input' in body, "a switch row is unreachable by the keyboard again"
    assert '"ArrowRight", "Enter", " "' in body, "Right on a group row no longer moves the focus into its flyout"
    assert re.search(r'window\.addEventListener\(\s*"keydown",.*?closeActionMenus\(\);', docs.split("function foldDocMenuGroup(", 1)[1], re.S), (
        "Escape and Tab no longer close a flyout before the menu's own Escape runs"
    )


def test_a_pointer_anchored_menu_is_the_recipe() -> None:
    """A right-click or long-press menu is `openMenuAtPoint`, not a new shape.

    DESIGN.md's recipe index gains a row with the link context menu (INBOX
    182). The failure it guards against is the one the kebab ratchet above
    guards against one step earlier: a second surface that wants a menu where
    the pointer is, writing its own host, its own clamp and its own closing
    rule. The recipe lives in app.js and every `.pointer-menu-host` in the
    frontend comes from it.
    """
    app = app_js_text()
    assert "function openMenuAtPoint(" in app, (
        "the pointer-anchored menu recipe has gone from app.js; DESIGN.md's "
        "recipe index still points at openMenuAtPoint"
    )
    builders: dict[str, int] = {}
    for path in JS:
        name = "app.js" if app_js_family(path) else path.name
        n = path.read_text(encoding="utf-8").count('className = "pointer-menu-host"')
        builders[name] = builders.get(name, 0) + n
    offenders = {name: n for name, n in builders.items() if n and name != "app.js"}
    assert not offenders, (
        f"{offenders} build a pointer-menu host of their own; the recipe is "
        "openMenuAtPoint(items, ariaLabel, x, y) in app.js (DESIGN.md, the recipe index)"
    )
    assert builders.get("app.js", 0) == 1, (
        f"app.js builds {builders.get('app.js', 0)} pointer-menu hosts; one recipe, one host"
    )


# A sheet is `openSheet()` in app.js (DESIGN.md, "A sheet"). Two predate the
# recipe and are frozen here with their reason: the three sidebars become edge
# sheets below 600 (`.sidebar-sheet-open`) and the graph's dock becomes
# `.graph-popup-sheet`. Each of those brought its own scrim, its own closing
# behaviour and its own bottom inset, which is exactly the drift the recipe
# ends, so the list may shrink and never grow.
HAND_BUILT_SHEETS = {"sidebar-sheet-open", "graph-popup-sheet"}

# The recipe's own classes, including the two a `variant` produces: `openSheet`
# takes one word and stamps `sheet-<word>` on the overlay and
# `sheet-card-<word>` on the card, which is how a sheet that has to sit
# somewhere else (Atlas, in the corner, INBOX 224) stays the one recipe rather
# than becoming a third hand-built sheet. A new variant adds its two names here
# and nothing else; the test below is what keeps that true.
SHEET_RECIPE = {
    # The Guide above 600: no scrim, presses pass through (openSheet `modal: false`).
    "sheet-modeless",
    "sheet-overlay",
    "sheet-card",
    "sheet-head",
    "sheet-title",
    # The one line of state under a title (openSheet's `sub`).
    "sheet-sub",
    "sheet-close",
    "sheet-list",
    "sheet-row",
    "sheet-corner",
    "sheet-card-corner",
    # The note page (UI Phase 11 item 2): full height, a back chevron.
    "sheet-page",
    "sheet-card-page",
    # The way out: `openSheet`'s close adds it for --motion-fast, then removes
    # the overlay (no exit under reduced motion).
    "sheet-leaving",
    # A `<sheet-host>` lifted in by `showModal()` (LEDGER L-world-class-131): the variants
    # `openSheet` stamps for a form, picker or setting ("hosted") and a history ("panel").
    "sheet-hosted",
    "sheet-panel",
    "sheet-card-hosted",
    "sheet-card-panel",
}


def test_only_the_recipe_stamps_a_sheet_variant() -> None:
    """A variant class may only ever be written by `openSheet`.

    Otherwise the variant is the loophole: any file could paint `sheet-corner`
    onto a div of its own and inherit none of the scrim, the tier, the head
    with its X, Escape or the backdrop press.
    """
    for path in JS:
        js = path.read_text(encoding="utf-8")
        for match in re.findall(r'"sheet-(?:card-)?[a-z]+"', js):
            #: "app.js" is the app's code, every piece of it (tests/_app_js.py).
            assert app_js_family(path), f"{path.name} writes {match} by hand"
    app = app_js_text()
    assert app.count("sheet-${variant}") == 1
    assert app.count("sheet-card-${variant}") == 1


def test_a_sheet_is_the_recipe_or_one_of_the_two_that_predate_it() -> None:
    found = set()
    for path in CSS:
        css = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
        for name in re.findall(r"\.([A-Za-z0-9_-]*sheet[A-Za-z0-9_-]*)", css):
            found.add(name)
    unknown = sorted(found - SHEET_RECIPE - HAND_BUILT_SHEETS)
    assert unknown == [], (
        "a sheet built by hand rather than through `openSheet` (DESIGN.md, "
        '"A sheet"): ' + ", ".join(unknown)
    )


def test_the_sheet_recipe_keeps_its_dialog_semantics_and_its_bottom_inset() -> None:
    """The two halves a hand-built sheet has always got wrong.

    A sheet that is not a modal dialog is a panel a screen reader walks past;
    a sheet with no bottom inset puts its last row under the home indicator on
    every phone with one, which is the only surface in the app that cannot be
    checked in this sandbox at all.
    """
    app = app_js_text()
    opener = app[app.index("function openSheet("):]
    opener = opener[: opener.index("\n}\n")]
    for needed in ('"role", "dialog"', '"aria-modal", "true"', '"Escape"', "wireBackdropClose"):
        assert needed in opener, f"openSheet no longer carries {needed}"

    card = ""
    for path in CSS:
        for selector, body in _rules(path.read_text(encoding="utf-8")):
            if selector.strip() == ".sheet-card":
                card = body
    assert "env(safe-area-inset-bottom" in card, (
        "the sheet's own rule no longer pads its foot with the bottom safe-area inset"
    )


def test_the_corner_sheet_variant_floats_rather_than_leaning_on_an_edge() -> None:
    """The half a corner panel gets wrong (INBOX 270).

    `sheet-corner` is the one variant that is deliberately not an edge sheet:
    above the phone break it hovers in the corner over the app. It inherits
    `.sheet-card`'s bottom-sheet geometry, though, and inheriting it silently
    is how it came to sit 10px from the right of the window and 0px from the
    bottom with two square corners against an edge it was not touching. So the
    floating block has to keep saying all three things: one radius for all four
    corners, the same inset on both edges, and a foot padded like a card rather
    than like a row under a home indicator.
    """
    css = sheets("05-sidebars-themes.css", "07-whiteboard-misc.css")
    bodies = [
        body
        for selector, body in _rules(css)
        if selector.strip() == ".sheet-card.sheet-card-corner"
    ]
    assert bodies, "the corner sheet variant has no rule of its own"
    whole = "\n".join(bodies)
    radius = re.findall(r"border-radius:\s*([^;]+);", whole)
    assert radius, "the corner panel no longer states a radius of its own"
    for value in radius:
        assert len(value.split()) == 1, (
            "the corner panel is back to a two-corner radius, which is an edge "
            f"sheet's shape and not a floating panel's: {value.strip()}"
        )
    inline = re.search(r"margin-inline-end:\s*([^;]+);", whole)
    block = re.search(r"margin-block-end:\s*([^;]+);", whole)
    assert inline and block, "the corner panel is leaning on the window's edge again"
    assert inline.group(1).strip() == block.group(1).strip(), (
        "a floating panel has one inset, not one per edge: "
        f"{inline.group(1).strip()} against {block.group(1).strip()}"
    )
    assert "padding-bottom" in whole, (
        "the corner panel kept `.sheet-card`'s safe-area foot, which is an edge "
        "sheet's inset and leaves this one's composer closer to the bottom of "
        "the card than its head is to the top"
    )


# And the two that predate the recipe keep its dismissal even though they do not
# keep its construction (DESIGN.md, "A sheet"): an in-place sheet goes through
# `wireInPlaceSheetDismissal`, so Escape is captured, a press outside closes it
# and focus lands back on the opener. Those three are the half a hand-built
# sheet has always got wrong, and the half that can be shared without moving a
# live subtree in and out of a dialog.
def test_an_in_place_sheet_shares_the_recipe_dismissal() -> None:
    app = app_js_text()
    start = app.index("function wireInPlaceSheetDismissal(")
    body = app[start : app.index("\n}\n", start)]
    for needed in ('"keydown"', '"pointerdown"', "true)", "stopPropagation"):
        assert needed in body, f"wireInPlaceSheetDismissal no longer carries {needed}"
    assert "wireInPlaceSheetDismissal({" in app[app.index("function initSidebarSheetDismissal(") :], (
        "the sidebar sheet has gone back to its own dismissal"
    )


# A fixed set of filter toggles is one well (DESIGN.md, "Two to four toggles
# that belong to one question"), not a row of chips. INBOX 186 is what a row of
# chips looks like once there are four of them at four widths: measured at 820,
# four lines and a 181.2px dock. `.dock-chip-row` was that shape's class and now
# has no user in the page; the count may only stay at zero.
def test_a_fixed_filter_set_is_one_well_rather_than_a_row_of_chips() -> None:
    page = re.sub(
        r"<!--.*?-->", "", (ROOT / "frontend" / "index.html").read_text(encoding="utf-8"), flags=re.S
    )
    assert "dock-chip-row" not in page, (
        "a row of filter chips is back in the page: a filter set that is always "
        "all of its members is `.seg.seg-multi` (DESIGN.md's recipe index), and "
        "a chip is only for a filter you can take off"
    )

    css = "\n".join(path.read_text(encoding="utf-8") for path in CSS)
    bodies = [body for selector, body in _rules(css) if ".seg-multi" in selector]
    assert bodies, ".seg-multi is in DESIGN.md's index but not in the stylesheet"
    # The one property that separates it from `.seg`, and the whole reason the
    # variant exists: `.seg` wraps, and a well in a dock row that wraps is the
    # four-line chip row this replaced.
    assert any("flex-wrap: nowrap" in body for body in bodies), (
        ".seg-multi must declare `flex-wrap: nowrap`: `.seg` itself wraps, and a "
        "wrapping well in a dock row is the shape INBOX 186 reported"
    )


# And the other half of the same recipe, which is behaviour rather than paint:
# a toggle set says which of its members are on. It said so with `aria-pressed`
# per segment while it was a well; since INBOX 214 it is a dock menu of checkbox
# rows, where the state is the checkbox's own and the browser announces it, and
# the caption on the closed button is what says it when the menu is shut.
def test_a_multi_toggle_filter_set_says_which_of_its_members_are_on() -> None:
    #: timeline.js since the Timeline tab was split out of app.js.
    app = frontend_text("timeline.js")
    start = app.index("function renderTimelineKinds(")
    body = app[start : app.index("\n}\n", start)]
    assert 'type = "checkbox"' in body, (
        "renderTimelineKinds builds the rows of a dock menu and each carries a "
        "real checkbox: the state is the control's own, not a class"
    )
    assert "doc-dock-menu-check" in body, (
        "a switch row in a dock menu is `.doc-dock-menu-check`, which is what "
        "keeps the menu open while it is pressed: a menu that shuts on the "
        "click hides the only feedback a switch gives"
    )
    assert "syncTimelineKindsLabel(" in body, (
        "the closed button is the only thing that says what the filter is set "
        "to, so building the rows has to write the caption too"
    )
    #: `change`, not `click`: the checkbox is inside its own <label>, so a press
    #: on the words fires a click on both and a click handler toggles twice.
    handler = app[app.index('$("timeline-kinds")?.addEventListener') :][:200]
    assert handler.startswith('$("timeline-kinds")?.addEventListener("change"'), handler[:80]


# A filter set whose members can outgrow the row it sits in is a dropdown, not
# a well (INBOX 214, the owner: "they clash with the ui at large zoom and they
# dont fit visually"). This is the ratchet on the shape, since the well is the
# thing it would drift back to.
def test_the_timeline_kind_filter_is_one_button_rather_than_four() -> None:
    page = re.sub(
        r"<!--.*?-->", "", (ROOT / "frontend" / "index.html").read_text(encoding="utf-8"), flags=re.S
    )
    start = page.index('id="timeline-kinds-menu"')
    block = page[page.rindex("<details", 0, start) : page.index("</details>", start)]
    assert "dock-menu" in block and "doc-dock-menu-btn" in block, block[:200]
    assert 'id="timeline-kinds-label"' in block, (
        "the button says what the filter is set to, so it needs the span that "
        "carries the state"
    )
    assert 'id="timeline-kinds" class="seg seg-multi"' not in page, (
        "the Timeline's kind filter is a dock menu now, not a `.seg-multi` well: "
        "four glyphs and four words is 441px of a dock row that also holds a "
        "search box, a view switch and Options, which is what INBOX 214 reports"
    )
def test_a_thumb_bar_rides_the_keyboard_inset_it_did_not_measure() -> None:
    """DESIGN.md's recipe for a bar above the on-screen keyboard.

    Two halves, and neither can be seen in this sandbox: headless Chromium has
    no soft keyboard, so what a bar does when one opens is only ever reasoned.

    1. The bar's foot is a `max()` of the platform's own
       `env(keyboard-inset-height)`, the `--keyboard-inset` app.js writes from
       `visualViewport`, and the home-indicator inset. A bar that pads with
       none of them sits under the keys on every phone that has them.
    2. Nothing but `initKeyboardInset` listens to `visualViewport`. The number
       is written once for every surface that wants it; a second listener is
       how two bars end up disagreeing about where the keyboard is by a few
       pixels on every resize, which is the bug this recipe exists to make
       impossible rather than to fix twice.
    """
    feet = []
    for path in CSS:
        for selector, body in _rules(path.read_text(encoding="utf-8")):
            if _leading_name(selector) == ".thumb-bar":
                feet.append((path.name, body))
    assert feet, "no .thumb-bar rule: the recipe's own selector has been renamed"
    padded = [
        body for _, body in feet
        if "var(--keyboard-inset" in body and "env(safe-area-inset-bottom" in body
    ]
    assert padded, (
        ".thumb-bar pads its foot with neither --keyboard-inset nor the "
        "safe-area inset, so it sits under the keyboard and the home indicator"
    )

    listeners = []
    for path in JS:
        text = path.read_text(encoding="utf-8")
        for match in re.finditer(r"visualViewport", text):
            line = text.count("\n", 0, match.start()) + 1
            listeners.append(f"{path.name}:{line}")
    owner = app_js_text()
    body = owner[owner.index("function initKeyboardInset("):]
    body = body[: body.index("\n}\n")]
    assert body.count("visualViewport") == len(listeners), (
        "visualViewport is read outside initKeyboardInset (" + ", ".join(listeners) + "); "
        "read the --keyboard-inset property it writes instead"
    )

    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    for match in re.finditer(r"<div[^>]*class=\"[^\"]*thumb-bar[^\"]*\"[^>]*>", html):
        tag = match.group(0)
        assert 'role="toolbar"' in tag and "aria-label=" in tag, (
            "a thumb bar is a labelled toolbar: " + tag[:80]
        )


def test_the_phone_format_bar_fits_a_360_wide_phone() -> None:
    """Eight 44px targets are 352px; the bar's gaps and padding took it to 393.

    Measured at 360 by `doctoolbarfit.js`: "Insert something" ended at 386, 26px
    past the edge. The 44px floor stays, so the bar drops the gaps and the side
    padding (`justify-content: space-around` spreads what is left).
    """
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    start = html.index('id="doc-phone-bar"')
    bar = html[start : html.index("</div>", start)]
    buttons = [b for b in re.findall(r"<button[^>]*>", bar) if "doc-code-key" not in b]
    buttons = len(buttons)
    assert buttons * 44 <= 360, f"{buttons} targets of 44px cannot fit a 360px bar"
    rule = next(
        body for path in [ROOT / "frontend" / "css" / "09-editor.css"]
        for selector, body in _rules(path.read_text(encoding="utf-8"))
        if _leading_name(selector) == ".thumb-bar" and "position: fixed" in body
    )
    assert re.search(r"gap:\s*0\b", rule) and "padding: var(--space-1) 0;" in rule, (
        "the thumb bar keeps a gap or side padding the 44px targets have no room for"
    )


def test_no_inline_style_attributes_in_the_page() -> None:
    """The CSP rejects them silently (CLAUDE.md, section 6, shape 4)."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert re.search(r"<[^>]+\sstyle=", html) is None


def test_the_quiet_button_recipe_holds() -> None:
    """The default buttons are quiet, not silver (the owner, 2026-09-27).

    Five screenshots of "grey, bordered, raised boxes": the tonal button's
    12% ink fill under a faint rim. The rest face is `--btn-quiet-bg` and
    the grey is state only; an icon standing alone is a ghost; the stepper
    is a recipe with its role, its name and a named unit between two
    labelled icon buttons.
    """
    css = (ROOT / "frontend" / "css" / "01-forms-settings.css").read_text(encoding="utf-8")
    rules = dict((sel.strip(), body) for sel, body in _rules(css))
    assert "background: var(--btn-quiet-bg)" in rules.get("button.ghost", ""), (
        "button.ghost rests on --btn-quiet-bg; --ghost-btn-bg at rest is the silver slab"
    )
    ghost_icon = next((b for s, b in rules.items() if s.startswith(":is(button, summary).ghost:is(.icon-only, .icon-button)") and ":hover" not in s), "")
    assert "background: transparent" in ghost_icon and "border-color: transparent" in ghost_icon
    stepper = rules.get(".stepper", "")
    assert "background: var(--btn-quiet-bg)" in stepper and "outline-offset: -1px" in stepper, (
        "the stepper is one quiet pill whose hairline is drawn inward, so it is the buttons' height"
    )
    #: The accent until 2026-12-26 (L-ui-modernisation-6951): the fill is the cue now, and the accent means "this one".
    #: The working ring is a `.ph-lead` too and keeps its accent, so the rule leaves it out, in `:where()` so a danger
    #: button's own icon rule (one class fewer) still wins.
    assert "color: var(--muted)" in rules.get("button.ghost:not(.icon-only, .icon-button) > .ph-lead:where(:not(.spinner))", ""), (
        "a labelled quiet button's leading icon is muted; the accent is for the main action, the chosen thing and links"
    )
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    groups = re.findall(r'<div class="stepper"[^>]*>(.*?)</div>', html, re.S)
    assert groups, "no .stepper in the page: Reminders' nudges were the first"
    for tag in re.findall(r'<div class="stepper"[^>]*>', html):
        assert 'role="group"' in tag and "aria-label=" in tag, tag
    for body in groups:
        buttons = re.findall(r"<button[^>]*>", body)
        assert len(buttons) == 2 and 'class="stepper-unit"' in body, body
        for button in buttons:
            assert "aria-label=" in button and "title=" in button and "icon-only" in button, button


def test_the_tonal_button_keeps_its_edge_and_its_lift() -> None:
    """`button.ghost` draws a real border and a real shadow.

    Third pass on one report. "control elements and buttons feel more like
    just shapes with text in them, rather than proper official buttons" was
    answered once with a border and a shadow; a pass after took both off and
    raised the fill instead, on a measurement taken in a *toolbar*; the
    report then came back a third time as "all the buttons need to actually
    look like buttons with affordance, not just shapes with text in them".

    So the base recipe is pinned here. A run of these inside something that
    already frames them (a dock, a card's row actions) is quieted by a more
    specific rule, which is the intended shape and is not what this guards
    against: what it guards against is the base rule being flattened again.
    """
    css = (ROOT / "frontend" / "css" / "01-forms-settings.css").read_text(encoding="utf-8")
    body = ""
    for selector, rule in _rules(css):
        if selector.strip() == "button.ghost":
            body = rule
            break
    assert body, "button.ghost has no rule in 01-forms-settings.css"
    assert "border: 1px solid var(--ghost-btn-border)" in body, (
        "button.ghost must draw a visible hairline: the edge is what makes it "
        "read as a control rather than a tinted shape with text in it"
    )
    assert "box-shadow: var(--shadow-sm)" not in body, (
        "button.ghost must not carry the panel shadow. `--shadow-sm` is seven "
        "times heavier in dark than in light, because a shadow over a near "
        "black page needs to be, and it was sized for a panel: under a 28px "
        "control it measured rgba(0, 0, 0, 0.35) on every button in the top "
        "bar at once, reported as \"the border shadow on elements like these "
        "are too strong\". The edge carries the affordance; the filled tier, "
        "one per surface, is what gets a glow"
    )


def test_the_press_cue_does_not_use_the_transform_property() -> None:
    """`button:active` composes with a button's own placement, never replaces it.

    `transform` is one property holding a list, so a press cue written as
    `transform: translateY(1px)` throws away whatever transform the button
    already had. Plenty of buttons here centre themselves with one
    (`left: 50%; transform: translateX(-50%)`), and every press moved them by
    half their own width: reported once for the lightbox arrows and again,
    measured at 68px, for the chat jump-to-latest pill. Written as `translate`
    and `scale`, which are separate properties, the cue cannot collide with
    anything, including buttons nobody has written yet.
    """
    css = (ROOT / "frontend" / "css" / "01-forms-settings.css").read_text(encoding="utf-8")
    body = ""
    for selector, rule in _rules(css):
        if selector.split(",")[0].strip() == "button:active:not(:disabled)":
            body = rule
            break
    assert body, "the global press cue rule has gone missing"
    assert "transform:" not in body, (
        "the press cue must use `translate`/`scale`, not `transform`: "
        "`transform` replaces a button's own centring and makes it jump"
    )
    # The motion pass (2026-10-05): a scale alone, 0.97, reads as the press.
    assert "scale: 0.97" in body and "translate:" not in body


def test_no_dialog_is_a_direct_child_of_a_page() -> None:
    """A modal `<dialog>` must not be authored inside a `.tab-page`.

    It is drawn in the top layer and centres itself with the UA's
    `position: fixed; inset: 0; width: fit-content; margin: auto`, but a
    direct child of a page also matches the content-column rules
    (`.tab-page > *`: `width: 100%` and a cap; `.tab-page > .card`: a bottom
    margin), which are more specific than the `.space-dialog { margin: auto }`
    that protects every other dialog. The two that were written there opened
    1440px wide against the left edge, reported three times as "the ai edit
    history popover still not centering".

    Asserted on the markup rather than on the CSS, because the two CSS fixes
    both misfire: an opt-out rule has to beat `.tab-page > .card` (0,2,0) and
    then also beats the dialog's own width class, and narrowing the column
    rules with `:not(dialog)` raises their specificity and knocks out
    `.dock-fab` (three phone primary actions went off-screen on that attempt).
    """
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    pages = re.findall(
        r'<div[^>]*class="[^"]*\btab-page\b[^"]*"[^>]*id="(tab-[a-z-]+)"'
        r'|<div[^>]*id="(tab-[a-z-]+)"[^>]*class="[^"]*\btab-page\b[^"]*"',
        html,
    )
    assert pages, "no .tab-page elements found; this lint has lost its subject"
    offenders = []
    for match in re.finditer(r"<(?:dialog|sheet-host)[^>]*id=\"([^\"]+)\"", html):
        before = html[: match.start()]
        # The nearest unclosed `.tab-page` opener, if any, is this dialog's page.
        opens = len(re.findall(r'class="[^"]*\btab-page\b', before))
        if not opens:
            continue
        page_start = [m.start() for m in re.finditer(r'class="[^"]*\btab-page\b', before)][-1]
        segment = html[page_start : match.start()]
        # Depth from that opener to the dialog: 1 means direct child.
        depth = segment.count("<div") - segment.count("</div>")
        if depth == 1:
            offenders.append(match.group(1))
    assert offenders == [], (
        "these dialogs are direct children of a page and will take the content "
        "column's width and margins: " + ", ".join(offenders)
    )
def test_a_radial_places_its_slots_without_the_transform_properties() -> None:
    """A ring of actions is placed with `left`/`top`, never with `translate`.

    DESIGN.md's recipe index gained the radial with MINDMAP_PLAN §12.1 item 3
    (the map's node ring). The rule it needs a lint for is the one that is
    invisible in a diff and obvious on screen: the app's press cue is
    `translate` plus `scale` (pinned by the test above), and `translate` is one
    property holding a list, so a slot placed with it is thrown back to the
    ring's centre on every press. Same failure class as the lightbox arrows and
    the chat jump-to-latest pill, both of which were reported before the cue
    was rewritten; this stops the ring re-learning it.
    """
    css = "\n".join((ROOT / "frontend" / "css" / name).read_text(encoding="utf-8") for name in ("07-whiteboard-misc.css", "library-lazy.css"))
    placed = False
    for selector, body in _rules(css):
        if ".wb-map-radial-slot" not in selector:
            continue
        assert "transform:" not in body and "translate:" not in body, (
            f"{selector.strip()} places a radial slot with a transform; the "
            "recipe is `left`/`top` from --wb-radial-r (DESIGN.md, the recipe "
            "index), because the press cue owns `translate`"
        )
        if "left:" in body and "top:" in body:
            placed = True
    assert placed, (
        "the radial recipe has lost its `left`/`top` placement rule; "
        "DESIGN.md's recipe index says a slot is placed that way"
    )


def test_the_radial_band_is_cut_to_its_tiles() -> None:
    """The band under a ring holds its slots rather than a guessed width.

    INBOX 410: with a fixed 3rem band under 7rem pills, every diagonal pill
    hung 32px past the band's outer edge and 28px into its hole. The band is
    now drawn from two edges `wbFitMapRadialBand` measures off the placed
    slots, and the caption hangs under the outer edge; a rule that goes back
    to sizing the band from the radius alone brings the overhang back.
    """
    css = "\n".join((ROOT / "frontend" / "css" / name).read_text(encoding="utf-8") for name in ("07-whiteboard-misc.css", "library-lazy.css"))
    #: The map layer is whiteboard-map.js since the split; read both.
    js = "".join(frontend_text(name) for name in ("whiteboard.js", "whiteboard-map.js"))
    band = [body for selector, body in _rules(css) if selector.strip() == ".wb-map-radial::before"]
    assert band, "the radial's band rule is gone"
    assert "--wb-radial-outer" in band[0] and "--wb-radial-inner" in band[0], (
        "the band must be drawn from the measured inner and outer edges"
    )
    caption = [body for selector, body in _rules(css) if selector.strip() == ".wb-map-radial-caption"]
    assert caption and "--wb-radial-outer" in caption[0], (
        "the ring's caption hangs under the band's outer edge, not the radius"
    )
    place = js.split("function wbPlaceMapRadial(", 1)[1].split("\n}\n", 1)[0]
    assert "wbFitMapRadialBand(ring)" in place, "placing a ring must fit its band"


def test_the_ring_keeps_clear_of_the_board_sidebar_rail() -> None:
    """The ring slides out from under every panel that floats over the canvas.

    mapmorezoom.js at 1440x900: a topic 120px from the canvas's left edge had
    the left 42px of its More wedge under `#wb-sidebar`'s rail (hit-tested
    62 against a drawn 20), because the placement only knew the top bar and
    the tool panel.
    """
    js = frontend_text("whiteboard-map-strip.js")
    place = js.split("function wbPlaceMapRadial(", 1)[1].split("return { dx, dy };", 1)[0]
    walls = place.split("for (const id of [", 1)[1].split("]", 1)[0]
    for wall in ("wb-topbar", "wb-tools-panel", "wb-sidebar"):
        assert f'"{wall}"' in walls, f"the ring must keep clear of #{wall}"


def test_the_radial_is_one_ring_cut_into_sectors() -> None:
    """Each action is a sector of the ring, not a button laid on a band.

    The owner, 2026-09-24: "the radial buttons are still clearly separate, I
    want them to be part of the radial, not just buttons sitting ontop of
    it". A slot is a button the size of the ring, clipped to its wedge by the
    path `wbFitMapRadialBand` writes; its face sits at the wedge's middle; the
    ring's own keys walk the sectors. A rule that goes back to sizing a slot
    as a tile, or a fit that stops writing the clip, is the old ring again.
    """
    css = "\n".join((ROOT / "frontend" / "css" / name).read_text(encoding="utf-8") for name in ("07-whiteboard-misc.css", "library-lazy.css"))
    js = "".join(frontend_text(name) for name in ("whiteboard.js", "whiteboard-map.js"))
    slot = [body for selector, body in _rules(css) if selector.strip() == ".wb-map-radial .wb-map-radial-slot"]
    assert slot, "the sector rule is gone"
    assert "calc(var(--wb-radial-outer) * 2)" in slot[0], "a sector is the whole ring's square, clipped"
    fit = js.split("function wbFitMapRadialBand(", 1)[1].split("\n}\n", 1)[0]
    assert "slot.style.clipPath" in fit and "wbMapRadialSectorPath" in fit, "the fit must cut each slot to its sector"
    assert "--wb-sector-x" in fit and "--wb-sector-y" in fit, "the fit must place each face at its sector's middle"
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    slots = html.count("wb-map-radial-slot")
    assert slots and html.count('class="wb-map-radial-face"') == slots, "every sector draws its icon and word in a face"
    assert 'ring.addEventListener("keydown"' in js, "the ring must answer its own arrows, Enter and Escape"


def test_the_radial_is_a_toolbar_rather_than_a_menu() -> None:
    """A ring claims the role a screen reader can do something with.

    `role="menu"` promises a list walked with the arrow keys; a radial is a
    toolbar arranged in a circle. Claiming the wrong one is worse than
    claiming nothing, and it would also be a hand-built menu, which the
    ratchet above counts.
    """
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    start = html.find('id="wb-map-radial"')
    assert start != -1, "the node radial has gone missing from index.html"
    opening = html[html.rfind("<div", 0, start): html.find(">", start) + 1]
    assert 'role="toolbar"' in opening, (
        "the node radial must be role=toolbar, not a menu (DESIGN.md, the "
        "recipe index)"
    )


def test_every_board_tool_names_its_own_cursor() -> None:
    """A cursor is a promise about what the click will do.

    Reported (INBOX 115): "when Im on the delete tool on the mindmap and
    hover over a mindmap text node, the cursor changes to the grabber hand".
    Two separate causes, both of which this holds shut. The first: a tool
    with no case in `wbCursorForTool` falls through to the `""` Pan returns,
    and `""` means "whatever the CSS says", which for the board container is
    `cursor: grab`. Select was fixed for exactly that once; bucket, sticky
    and text were still falling through three tools later. Measured before
    the fix: six of the eighteen tool/surface pairs showed the open hand
    that means "drag the canvas".
    """
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    js = frontend_text("whiteboard.js")
    tools = set(re.findall(r'data-tool="([a-z-]+)"', html))
    assert len(tools) >= 18, tools
    # The function's own closing brace ends the slice: L634 moved it into
    # whiteboard-caps.js, away from the comment that used to follow it.
    start = js.index("function wbCursorForTool(")
    indent = js[js.rindex("\n", 0, start) + 1 : start]
    body = js[start : js.index("\n" + indent + "}\n", start)]
    brushes = set(re.findall(r'"([a-z]+)"', js[js.index("const WB_BRUSH_TOOLS"):js.index("const WB_HIGHLIGHTER_ALPHA")]))
    # The flyout's further shapes are brushes by the spread of their table's
    # keys; the keys are read off the table, so a new one is still checked.
    if "...Object.keys(WB_MORE_SHAPES)" in js[js.index("const WB_BRUSH_TOOLS"):js.index("const WB_HIGHLIGHTER_ALPHA")]:
        more = js[js.index("const WB_MORE_SHAPES"):js.index("const WB_BRUSH_TOOLS")]
        brushes |= set(re.findall(r'^  "(shape-[a-z-]+)": \{', more, re.M))
    # Pan is the one tool that deliberately returns "": the container's own
    # grab/grabbing pair is its cursor, and the comment on that line says so.
    assert 'return ""; // pan' in body
    tools.discard("pan")
    missing = sorted(t for t in tools if t not in brushes and f'"{t}"' not in body)
    assert not missing, f"tools with no cursor of their own: {missing}"


def test_an_item_does_not_promise_a_drag_under_a_tool_that_does_not_drag() -> None:
    """The second cause: every item on the board carries `cursor: grab`
    because Select and Hand really do drag it, and an item's own rule beats
    the tool cursor written inline on the container. Measured before the
    fix with `getComputedStyle(el).cursor`, once per tool over a map node,
    its text and a whiteboard object: 32 of those pairs answered `grab`
    while the click would have deleted, erased, drawn, filled or linked.
    """
    css = "\n".join((ROOT / "frontend" / "css" / name).read_text(encoding="utf-8") for name in ("07-whiteboard-misc.css", "library-lazy.css"))
    #: The class is every tool but Select and Hand (`updateWbCursor`, held by test_tool_pick_1226.py): the two
    #: attribute negations it replaced styled every item at each pick.
    guard = "#whiteboard-container.wb-tool-makes.wb-tool-makes"
    assert guard in css
    rule = css[css.index(guard) : css.index("}", css.index(guard))]
    assert "cursor: inherit" in rule
    for selector in (".wb-object", ".node-card", ".wb-map-text", ".wb-text-content"):
        assert selector in rule, selector


def test_the_boards_selector_says_which_kind_each_board_is() -> None:
    """Reported (INBOX 115): "whiteboards and mindmaps need to be
    differentiable in the boards selector". Measured before: the top bar's
    `#wb-board-select` listed five options reading `Title (N items)`, four of
    them maps, with nothing on any of them saying so, under an aria-label
    that called all five whiteboards.

    MINDMAP_PLAN §5 item 12 already decided the idiom ("a map says it is one,
    in the row", which `mapChip` follows on the timeline, in a note and in the
    chat). A native `<option>` cannot hold that chip's icon, so the group
    heading carries it, the way three other selects in this app already do.
    """
    js = frontend_text("whiteboard.js")
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    body = js[js.index("async function refreshBoardList") : js.index("async function renameCurrentBoard")]
    assert 'createElement("optgroup")' in body
    assert '"Mind maps"' in body and '"Whiteboards"' in body
    select = html[html.index('<select id="wb-board-select"') :]
    select = select[: select.index(">") + 1]
    assert "Which board or map to show" in select
    assert "Which whiteboard to show" not in select
#: A row that says "you are here" and marks it with a class alone.
#: `classList.toggle("is-current-page", …)` is deliberately not matched: that
#: one highlights every row belonging to a page, which is a filter, not a
#: position.
CURRENT_ROW = re.compile(r'classList\.(?:add|toggle)\(\s*"is-current"')


def test_a_row_that_says_where_you_are_also_says_so_to_a_screen_reader() -> None:
    """DESIGN.md's recipe index: where-you-are is `aria-current`, not a colour.

    The document outline is the case that earned the rule. Measured before it
    had one: scrolled to 70% of a 21-heading document, nothing under
    `#doc-outline` carried a current class or `aria-current`, so the panel
    could not answer the one question a table of contents exists to answer.
    The fix is only half a fix if the mark is paint: a fill that no screen
    reader announces, and that one reader in twelve cannot separate from the
    rows around it, is a mark that is not there.

    So the two halves are checked together. The paint hangs off the attribute
    in CSS, which means removing the attribute removes the paint and the two
    cannot drift apart, and every file that adds the class sets the attribute
    beside it.
    """
    css = "\n".join(path.read_text(encoding="utf-8") for path in CSS)
    assert ".outline-link[aria-current]" in css, (
        "the outline's current row must be painted from [aria-current], so the "
        "mark and its announcement are one thing (DESIGN.md, the recipe index)"
    )
    for path in JS:
        text = path.read_text(encoding="utf-8")
        for match in CURRENT_ROW.finditer(text):
            window = text[match.start() : match.start() + 600]
            assert "aria-current" in window, (
                f"{path.name} marks a row as the current one with a class and "
                "never sets aria-current beside it: that mark is a colour, and "
                "a colour is not a position (DESIGN.md, the recipe index)"
            )


def _tool_palettes() -> list[tuple[str, list[str]]]:
    """Every bar built from `.wb-tool-section`, with what sits loose in it.

    Returns (bar name, complaints). A bar is any element with at least one
    `.wb-tool-section` child; a complaint is a control that is not inside a
    `.wb-tool-section-row`, or a section that is not one label and one row.

    Built as a tree rather than judged while walking, because document order
    does not cooperate: a control dropped into a palette *before* its first
    section would be read while nothing yet knows that the element it sits in
    is a palette at all, which is the one arrangement this most needs to
    catch (proved by putting exactly that into the markup and watching a
    stack-walking version of this pass).
    """
    from html.parser import HTMLParser

    html = re.sub(r"<!--.*?-->", "", (ROOT / "frontend" / "index.html").read_text(encoding="utf-8"), flags=re.S)

    class Tree(HTMLParser):
        def __init__(self) -> None:
            super().__init__()
            self.nodes: list[dict] = []
            self.open: list[int] = []
            self.void = {"input", "img", "br", "hr", "meta", "link"}

        def handle_starttag(self, tag, attrs):
            a = dict(attrs)
            node = {
                "index": len(self.nodes),
                "tag": tag,
                "classes": set((a.get("class") or "").split()),
                "id": a.get("id") or "",
                "type": a.get("type") or "",
                "parent": self.open[-1] if self.open else None,
                "children": [],
            }
            index = len(self.nodes)
            self.nodes.append(node)
            if node["parent"] is not None:
                self.nodes[node["parent"]]["children"].append(index)
            if tag not in self.void:
                self.open.append(index)

        def handle_startendtag(self, tag, attrs):
            self.handle_starttag(tag, attrs)

        def handle_endtag(self, tag):
            for i in range(len(self.open) - 1, -1, -1):
                if self.nodes[self.open[i]]["tag"] == tag:
                    del self.open[i:]
                    return

    tree = Tree()
    tree.feed(html)
    nodes = tree.nodes

    def ancestors(index: int):
        while index is not None:
            yield nodes[index]
            index = nodes[index]["parent"]

    bars: dict[str, list[str]] = {}
    palette_ids: set[int] = set()
    for index, node in enumerate(nodes):
        if "wb-tool-section" in node["classes"] and node["parent"] is not None:
            palette_ids.add(node["parent"])
    for index in palette_ids:
        node = nodes[index]
        bars[node["id"] or "." + "-".join(sorted(node["classes"])[:1])] = []

    def name_of(index: int) -> str:
        node = nodes[index]
        return node["id"] or "." + "-".join(sorted(node["classes"])[:1])

    for index, node in enumerate(nodes):
        if "wb-tool-section" in node["classes"] and node["parent"] in palette_ids:
            labels = sum(
                1 for child in node["children"] if "wb-tool-section-label" in nodes[child]["classes"]
            )
            rows = sum(
                1 for child in node["children"] if "wb-tool-section-row" in nodes[child]["classes"]
            )
            if labels != 1 or rows != 1:
                bars[name_of(node["parent"])].append(
                    f"a section with {labels} labels and {rows} rows"
                )
        is_control = node["tag"] in ("button", "select") or (
            node["tag"] == "input" and node["type"] != "hidden"
        )
        if not is_control:
            continue
        chain = list(ancestors(node["parent"]))
        palette = next((a for a in chain if a["index"] in palette_ids), None)
        if palette is None:
            continue
        if not any("wb-tool-section-row" in a["classes"] for a in chain):
            bars[name_of(palette["index"])].append(
                f"{node['id'] or sorted(node['classes']) or node['tag']} is not in a .wb-tool-section-row"
            )
    return sorted(bars.items())

def test_a_tool_palette_is_all_sections_or_none() -> None:
    """A bar of many tools is labelled sections, and nothing loose beside them.

    DESIGN.md's recipe index, the row for a palette of many tools. The
    whiteboard's rail learned this the expensive way (42 icons in one flat
    group, "neither is a design; both are an inventory") and the sketch pad's
    toolbar was reported in exactly the same words: "the quick sketck popup
    controls need a new redesign as they are clumped and ugly". What the
    recipe buys is that a group has a name and a hairline, and what this
    guards is the half-application: one control dropped into the bar beside
    the sections, which is where the next "clumped" report comes from, since
    it belongs to no group and says nothing about itself.

    Both live palettes (`#wb-tool-group`, `#sketch-toolbar`) are read from the
    markup, so a third one joins the rule by being written, not by being
    listed here.
    """
    palettes = _tool_palettes()
    assert palettes, "no tool palette found: this lint is looking at the wrong markup"
    for bar, complaints in palettes:
        assert not complaints, (
            f"{bar}: " + "; ".join(complaints) + " (DESIGN.md, the recipe index: a "
            "palette of many tools is `.wb-tool-section` wrapping a "
            "`.wb-tool-section-label` and a `.wb-tool-section-row`)"
        )


class _PanelHeads(HTMLParser):
    """Every `.panel-head` in the page, with the chips and buttons inside it.

    A stack walker rather than a regex: a head holds nested spans, and what
    matters is which element a button or a chip is *inside*, not which line it
    sits on.
    """

    VOID = {"input", "img", "br", "hr", "meta", "link"}

    def __init__(self) -> None:
        super().__init__()
        self.stack: list[dict] = []
        self.heads: list[dict] = []

    def handle_starttag(self, tag, attrs) -> None:
        a = dict(attrs)
        classes = set((a.get("class") or "").split())
        head = None
        if "panel-head" in classes:
            head = {
                "id": a.get("id") or "",
                "classes": classes,
                "chips": 0,
                "buttons": [],
            }
            self.heads.append(head)
        else:
            for frame in reversed(self.stack):
                if frame["head"] is not None:
                    head = frame["head"]
                    break
        if head is not None and "panel-head" not in classes:
            if "chip" in classes:
                head["chips"] += 1
            if tag == "button":
                head["buttons"].append(
                    {
                        "id": a.get("id") or "(no id)",
                        "classes": classes,
                        "label": a.get("aria-label") or "",
                    }
                )
        if tag not in self.VOID:
            self.stack.append({"tag": tag, "head": head if "panel-head" in classes else None})

    def handle_endtag(self, tag) -> None:
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index]["tag"] == tag:
                del self.stack[index:]
                return


def _panel_heads() -> list[dict]:
    parser = _PanelHeads()
    parser.feed((ROOT / "frontend" / "index.html").read_text(encoding="utf-8"))
    return parser.heads


def test_a_panel_head_is_identity_one_fact_and_actions_that_do_not_wrap() -> None:
    """DESIGN.md's recipe index, the row for a panel head.

    Reported twice about the same head, the Ask sub-tab's "AI answer": first
    "the ai answer with the ai model badge and the retry, copy and dictate read
    out loud buttons are misalligned because of wrap", then, about the tidier
    two-row result that answered it, "these buttons and badges wrap onto a new
    line and I want them restructured some other way".

    The recipe is the dock grammar applied to a panel head: identity, then at
    most one fact, then the actions, and the row does not wrap. What this lint
    holds is the two halves a future head is most likely to get wrong, because
    each of them looks harmless on its own:

    - **One chip.** A head's width is decided by the facts in it, and a second
      variable-length fact is a second thing with no rule about which of them
      gives way, which is precisely how the reported head came apart.
    - **One kind of control.** DESIGN.md, from the HIG: a group is all icons or
      all text, never mixed. The reported head was mixed (Retry and Copy
      carried labels, the speak button did not), and taking the labels off is
      what let the row fit a 356px column at 1024 (measured,
      `scratchpad/ui-sweeps/askhead.js`). An icon with no `aria-label` is not a
      control, so that is checked with it.

    The `nowrap` itself is checked in the stylesheet: it is one declaration and
    it names the element (`.chat-half h3.answer-head`, 01-forms-settings.css),
    because `.chat-half h3` sets `flex-wrap: wrap` at (0,1,1) and a bare class
    loses to it whatever the source order (measured: the head stayed 88px tall).
    """
    heads = _panel_heads()
    assert heads, "no .panel-head found: this lint is looking at the wrong markup"
    for head in heads:
        name = head["id"] or "+".join(sorted(head["classes"] - {"panel-head"})) or "a .panel-head"
        assert head["chips"] <= 1, (
            f"{name} carries {head['chips']} chips. A panel head states one fact; "
            "a second one is a second claim on a width nobody has ruled on "
            "(DESIGN.md, the recipe index)"
        )
        labelled = [b for b in head["buttons"] if "icon-only" in b["classes"] or "icon-button" in b["classes"]]
        if head["buttons"]:
            assert len(labelled) == len(head["buttons"]), (
                f"{name} mixes icon-only and labelled buttons: "
                + ", ".join(b["id"] for b in head["buttons"] if b not in labelled)
                + " carry words. A group is all icons or all text (DESIGN.md, from the HIG)"
            )
        for button in labelled:
            assert button["label"], (
                f"{name}: {button['id']} is an icon with no aria-label, which is not a control"
            )

    css = sheets("01-forms-settings.css")
    head_rule = next(
        (body for selector, body in _rules(css) if "h3.answer-head" in selector),
        None,
    )
    assert head_rule is not None, (
        "the answer head's rule is missing. It has to come after `.chat-half h3` "
        "and it has to name the element: `.chat-half h3` sets "
        "flex-wrap: wrap at (0,1,1)"
    )
    assert "flex-wrap: nowrap" in head_rule, (
        "the answer head wraps again. The badge ellipsises; the row does not break"
    )


#: Every list row built on the list-row step, with the container whose rows
#: they are. DESIGN.md's recipe index names the shape; this is what has been
#: brought onto it. A new list joins the map rather than picking its own
#: height, and a row that drops the token fails here. The Library's own rows (bookmarks, recordings, contacts among them)
#: left it on 2026-12-22 for "A row in a Library list": a hairline between rows and no gap, pinned by
#: `test_every_library_list_draws_one_row`.
LIST_ROWS = {
    ".timeline-row": ".timeline-rows",
    #: The popup agent's starters (INBOX 231). The grid is both the list and
    #: the rows' only selector, so the container it is spaced by is itself.
    ".command-palette-examples": ".command-palette-examples",
    #: The writing dictionary's words (INBOX 410, the settings-sheet redesign).
    ".doc-dictionary-row": ".doc-dictionary-list",
    #: The Library's Contents outline (INBOX 496, the redesign).
    ".contents-row": ".contents-list",
    #: The model bench's report, one row per model (WORLD_CLASS_PLAN I8).
    ".bench-row": ".bench-results",
    #: The board's Layers tab (WHITEBOARD_PLAN decision 27).
    ".wb-layer-row": ".wb-layers-tree",
    #: The board's named layers above that tree (canvasdepth, INBOX 797).
    ".wb-named-layer": ".wb-named-layer-list",
    #: A code file's snippets, in the code panel (INBOX 788).
    ".doc-snippet-row": ".doc-snippet-list",
    #: A diagram's blocks, in the block pane (1546 P2; the tree is the one list, groups nest inside it).
    ".dgm-card": ".dgm-tree",
    #: The ghosts a suggestion leaves in that pane, one row each (1546 P3, design D8).
    ".dgm-ghost": ".dgm-ghosts",
}


def test_every_library_list_draws_one_row() -> None:
    """DESIGN.md, "A row in a Library list" (2026-12-22): seven Library lists drew six rows (boxed cards, gapped rows, a
    transparent box that filled on hover). One now: a `--divider` hairline under each row, no box of its own."""
    css = "\n".join(path.read_text(encoding="utf-8") for path in CSS)
    hairline = re.compile(r"border-bottom(?:-color)?:\s*(?:1px solid )?var\(--divider\)")
    for row in (".bookmark-row", ".recording-row", ".contacts-row", ".library-file-rows > .library-image-tile"):
        bodies = [body for selector, body in _rules(css) if selector.strip() == row]
        assert any(hairline.search(body) for body in bodies), f"{row} has no hairline under it"
        assert not any("var(--row-h)" in body for body in bodies), row


def test_a_list_row_sits_on_the_list_row_tokens() -> None:
    """DESIGN.md's recipe index: a row in a list is `--row-h` and `--row-gap`.

    `--row-h` was declared for the Timeline and nothing else reached for it,
    so the next list picked its own numbers: the Library's saved links stood
    at 67.2px, or 89.2px once a link had a group, in a list whose gap was a
    spacing step chosen by hand. The token exists precisely so that two lists
    in one app do not answer "how tall is a row" differently.

    Both halves are checked, because a row height without the list's own gap
    is half the recipe: the row is the step and the gap between rows is the
    spacing that goes with it.
    """
    css = "\n".join(path.read_text(encoding="utf-8") for path in CSS)
    rows = {
        _leading_name(selector)
        for selector, body in _rules(css)
        if "var(--row-h)" in body
    }
    #: A dialog's or sheet's rows take the height alone: their lists are ruled or ungapped (DIALOG_LIST_ROWS).
    dialog = {_leading_name(selector) for pairs in DIALOG_LIST_ROWS.values() for selector, step in pairs if step == "--row-h"}
    assert rows - dialog == set(LIST_ROWS), (
        f"rules using --row-h: {sorted(rows)}; rows this lint knows about: "
        f"{sorted(LIST_ROWS)}: a new list row joins LIST_ROWS (DESIGN.md, the "
        "recipe index)"
    )
    for row, container in LIST_ROWS.items():
        gaps = [
            body
            for selector, body in _rules(css)
            if _leading_name(selector) == container and "var(--row-gap)" in body
        ]
        assert gaps, (
            f"{row} sits on --row-h but {container} does not space its rows "
            "with --row-gap: the two are one recipe"
        )


#: The facts line: one short statement per fact, dot separated, on one rank.
#: The Files rows earned it, the picture cards and the saved links share it.
#: Each carries `.library-file-meta` for the rank and a handle of its own for
#: whatever its layout needs, so this is the set of handles.
FACTS_LINES = {".library-image-meta", ".bookmark-meta", ".att-card-meta", ".bench-row-meta"}


def test_the_facts_line_is_one_rule_rather_than_three() -> None:
    """DESIGN.md's recipe index: a line of facts is `.library-file-meta`.

    Three surfaces in the Library say several short things about one object:
    a file row (kind, size, pages, added), a picture card (where it is used,
    what was read out of it) and a saved link (the site, the group, the note).
    Each report behind them was the same report, a column of one-line blocks
    each given a row of its own, so they get one answer. A copy of the rule
    under a second name is how the three drift apart again, and a copy always
    starts by restating the size.

    So: one rule sets the rank, every facts line is built by `metaLine()`, and
    a handle may position its line but never resize it.
    """
    css = "\n".join(path.read_text(encoding="utf-8") for path in CSS)
    shared = [
        selector
        for selector, body in _rules(css)
        if _leading_name(selector) == ".library-file-meta" and "font-size" in body
    ]
    assert len(shared) == 1, (
        "the facts line's rank should come from exactly one rule; found "
        f"{len(shared)}: {shared}"
    )
    js = "\n".join(path.read_text(encoding="utf-8") for path in JS)
    for line in FACTS_LINES:
        name = line[1:]
        beside = re.search(rf'"library-file-meta {name}"', js)
        through = re.search(rf'metaLine\([^;]*?"{name}"', js, re.S)
        assert beside or through, (
            f"{line} is a facts line but nothing builds it with the shared "
            "class: either pass the handle to metaLine() or put "
            f'"library-file-meta {name}" on the element, so the rank comes '
            "from the one rule (DESIGN.md, the recipe index)"
        )
    for line in FACTS_LINES:
        for selector, body in _rules(css):
            if _leading_name(selector) == line:
                assert "font-size" not in body, (
                    f"{selector.strip()} sets its own font size: a facts line "
                    "takes the shared rule's rank (DESIGN.md, the recipe index)"
                )


def test_a_pictures_words_open_a_surface_rather_than_the_card() -> None:
    """DESIGN.md's recipe index: what a picture holds is a mark on its corner,
    and what the mark opens is never the card it sits on.

    The report (INBOX 279): "I als want you to better design the bottom text
    for captions and ocr in the image cards in the library images subtab",
    with a screenshot of six rows of chrome under one thumbnail. The reading
    was a `<details>` opening in place, and a 180px picture tile has no place:
    measured at 1440, opening it took the card from 240.7px to 416.3px and the
    grid gives every card in a row the tallest one's height, so one card's
    transcription resized its five neighbours.

    The way in opens the lightbox instead, at the reading, which is the same
    door the tile's own click and the Files row's "Open reading" use. Since
    2026-12-22 it is a mark on the picture's corner and not a chip on the
    facts line (the owner: the chip made its row taller than its neighbour's),
    so this lint holds that place, that door, and a facts line with no control.
    """
    library = frontend_text("library.js")
    corner = library[library.index("  corner({ image, images }) {") :]
    corner = corner[: corner.index("\n  },\n")]
    assert 'text.className = "library-image-mark library-image-text"' in corner, (
        "the words read in a picture are opened from the mark on its corner "
        "(DESIGN.md, the recipe index)"
    )
    assert "{ focusReading: true }" in corner, "the mark opens the picture at its text"
    frame = library[library.index("  frame(t) {") :]
    frame = frame[: frame.index("\n  },\n")]
    assert "facts.append" not in frame and "createElement(\"button\")" not in frame, (
        "the facts line is read, never pressed: a control in it makes its row taller than its neighbour's"
    )
    assert "metaRow.append(visionField)" not in library, (
        "the picture card's facts line must not hold a disclosure again: what "
        "it opens has to be a surface with room for a transcription"
    )


def _function_body(text: str, name: str) -> str:
    """The source of one top-level function, from its `function` to the next one.

    Crude on purpose: these lints ask what a named function *mentions*, and a
    brace-matching parse of 11,000 lines of JS to answer that would be a second
    thing to get wrong.
    """
    #: The last definition: a lazy piece's stand-in in documents.js has the same name as the real function in
    #: documents-suggest.js, and the lints ask about the real one. A wrapped piece indents its functions.
    start = text.rindex(f"function {name}(")
    indent = "  " if text[max(0, start - 8) : start].endswith("  ") or text[max(0, start - 8) : start].endswith("  async ") else ""
    after = re.search(rf"\n{indent}(?:async )?function ", text[start + 1 :])
    return text[start : start + 1 + after.start()] if after else text[start:]


def test_a_list_row_answers_in_place_rather_than_opening_a_popover() -> None:
    """DESIGN.md's recipe index: a row you can act on expands, it does not pop.

    The report that earned the recipe (INBOX 142): "when I click on the issue
    from the suggestions thing, the box just appears right there in my face."
    The writing panel's rows had no answers of their own, so acting on one
    opened the floating word menu: measured at 1440x900, 335px of menu drawn
    over the 297px panel that asked for it, 70% of the window's height spent on
    one misspelled word, with the sentence being discussed behind both.

    Three halves of the fix, each one a thing any session after could undo
    without noticing:

    1. the panel's row builder must not reach for the floating menu again;
    2. the open row has to say so in the markup (`aria-expanded` on the
       control, `aria-current` on the row) and be painted from the attribute,
       or the mark is a colour and a colour is not a position;
    3. the answers must come from the one builder the menu also uses, because
       two sets of the same four actions is how the panel came to have none.
    """
    js = documents_text()
    css = "\n".join(path.read_text(encoding="utf-8") for path in CSS)

    for name in ("docProseGroupList", "docProseRowAnswers"):
        body = _function_body(js, name)
        assert "openDocSuggest" not in body, (
            f"{name} opens the floating word menu: a list row answers inside the "
            "list (DESIGN.md, the recipe index), it does not draw a popover over "
            "the text it is about"
        )

    rows = _function_body(js, "docProseGroupList")
    assert 'setAttribute("aria-expanded"' in rows, (
        "the writing panel's row control must carry aria-expanded: a row that "
        "opens something has to say whether it is open"
    )
    answers = _function_body(js, "docProseRowAnswers")
    assert 'aria-current", "location"' in answers, (
        "the open row must take aria-current=\"location\", the recipe index's "
        "mark for where you are inside a document"
    )
    assert "docSuggestAnswers(" in answers, (
        "the row's answers must come from docSuggestAnswers, the same builder "
        "the word menu uses: a second copy of those actions is how the two "
        "surfaces drifted apart in the first place"
    )
    assert "scrollIntoView(" not in answers, (
        "bring the open row into view with the panel's own scrollTop: "
        "scrollIntoView walks every scrolling ancestor, the page included "
        "(DESIGN.md, the recipe index)"
    )
    assert ".doc-prose-row[aria-current]" in css, (
        "the open row's paint must hang off [aria-current] so the mark and its "
        "announcement are one thing (DESIGN.md, the recipe index)"
    )


def test_every_selection_bar_is_one_sticky_recipe() -> None:
    """DESIGN.md's recipe index: a bar of actions for a selection sticks.

    INBOX 165, verbatim: "I want the selected bars to be sticky to the top of
    the screen when scrolling". Reported against the Library's own bar, and it
    was the same fault on all seven: the bar sits above the list it governs, so
    the moment you scroll far enough to tick a second item the actions for the
    first are off the screen (measured: the Notes bar at y=-465 with its list
    scrolled 677px).

    Two things a later diff could undo without anyone noticing, which is why
    they are a lint rather than a note:

    1. a new selection bar built without `selectbar` scrolls away again, and
       it will look right in every screenshot taken before the list is long
       enough to scroll;
    2. the sticky ground has to be stacked over an opaque base. The tint alone
       is a 14% wash, which reads correctly at rest on a card and turns into a
       window the moment the list moves under it. `.doc-toolbar` was reported
       for exactly that ("the bar is clear so it is hard to see").
    """
    markup = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    library = frontend_text("library.js")
    css = "\n".join(path.read_text(encoding="utf-8") for path in CSS)

    # Every bar in the markup that shows a selection count, by the two id
    # shapes the app uses for them. A bar built in JS is covered below.
    bars = re.findall(r'<div id="([\w-]*(?:selectbar|batch-bar))" class="([^"]*)"', markup)
    assert len(bars) >= 5, f"the selection bars have moved or been renamed: {bars}"
    for name, classes in bars:
        assert "selectbar" in classes.split(), (
            f"#{name} is a bar of actions for a selection and must carry the "
            "`selectbar` class (DESIGN.md, the recipe index): without it the bar "
            "scrolls away from the list it governs"
        )
        assert "library-contextbar" in classes.split(), (
            f"#{name} must wear the one selection-bar strip, not a bare .row: "
            "a selection is a selection wherever you make it"
        )

    assert 'bar.className = "library-contextbar selectbar hidden"' in library, (
        "createLibrarySelectbar builds the Boards and Links bars: they need the "
        "same recipe class as the ones in the markup"
    )

    sticky = re.search(r"\n\.selectbar \{(.*?)\n\}", css, re.S)
    assert sticky, ".selectbar's own rule is missing: the recipe has no sticky half"
    body = sticky.group(1)
    assert "position: sticky" in body, ".selectbar must be sticky (INBOX 165)"
    assert "--selectbar-top" in body, (
        "`top` must come from `--selectbar-top`: two sticky things in one "
        "scroller park in the same band (commit 27167e3), so a bar under a "
        "sub-tab strip has to stop below it"
    )
    assert "linear-gradient(var(--accent-soft), var(--accent-soft))" in body, (
        "the sticky ground must stack the tint over an opaque base: "
        "`--accent-soft` alone is a 14% wash and the list shows straight "
        "through it while it scrolls"
    )


def test_a_sticky_head_pulled_into_the_padding_pins_where_it_rests() -> None:
    """INBOX 1329: a sticky head that takes back its scroller's padding with
    a negative top margin must pin at the same negative inset. Sticky insets
    are measured from the scroller's content edge, so `top: 0` held every
    dialog head a card-pad below its rest position, over the first 16px of
    the content (Statistics, Suggestions, Settings, Features: 16, 8, 3, 8px
    measured with Playwright). The sidebar head had it right."""
    bad = []
    for path in CSS:
        for selector, body in _rules(path.read_text(encoding="utf-8")):
            if not re.search(r"position:\s*sticky", body):
                continue
            pull = re.search(r"margin-(?:top|block-start):\s*calc\(-1 \* ([^;]+)\);", body)
            if not pull:
                continue
            top = re.search(r"(?<![-\w])(?:top|inset-block-start):\s*([^;]+);", body)
            want = f"calc(-1 * {pull.group(1).strip()})"
            if not top or top.group(1).strip() != want:
                bad.append(f"{path.name}: {selector.splitlines()[-1].strip()} (top {top.group(1) if top else 'unset'}, want {want})")
    assert not bad, "sticky head pinned below its rest position:\n" + "\n".join(bad)


def test_a_suggested_link_is_two_names_a_facts_line_and_one_action_cell() -> None:
    """INBOX 1329 (DESIGN.md, Suggestions a person decides): the Links bar is
    one bulk button and a kebabMenu, not a row of bordered buttons; a row's
    names are cut to one line rather than wrapping chips; its actions are one
    cell. Measured: 75 to 107px a row at 1440 went to 61, 210 to 228px at 390
    went to 131, rows in view 3 to 6 and 1 to 2."""
    inbox = _js_scope.unwrapped((ROOT / "frontend" / "js" / "suggestions-inbox.js").read_text(encoding="utf-8"))
    css = (ROOT / "frontend" / "css" / "inbox-lazy.css").read_text(encoding="utf-8")
    pane = inbox.split("function inboxLinksPane(", 1)[1].split("\nfunction ", 1)[0]
    assert "kebabMenu([suggestReasons, backfill]" in pane
    assert pane.count("smallButton(") == 1, "the Links bar has one button; the rest are its menu's rows"
    row = inbox.split("function inboxLinkRow(", 1)[1].split("\nfunction ", 1)[0]
    #: The cell is one builder (inboxActions, L-ui-modernisation-6974).
    assert "chip(" not in row and "inboxActions(" in row and 'classList.add("link-suggestion-actions")' in inbox
    rules = dict(_rules(css))
    assert "text-overflow: ellipsis" in rules[".link-suggestion-name,\n.link-suggestion-facts > .link-suggestion-why"]
    assert "display: grid" in css.split(".link-suggestion {", 1)[1].split("}", 1)[0]


def test_a_viewport_popup_leaves_the_surfaces_that_can_blur() -> None:
    """DESIGN.md's recipe index: a popup placed in window coordinates lives in
    the window's own frame, and proves it landed there.

    The report that earned the recipe (INBOX 168, with a screenshot): the word
    menu for "tets" drawn at the right edge of the window with its column cut
    off past it and its list under the bottom bar. The arithmetic was never
    wrong: `placeDocSuggest` clamps unconditionally, so the menu cannot leave
    the viewport by adding up badly. It was being laid out against something
    that is not the viewport. A `position: fixed` element takes its containing
    block from the nearest ancestor with a `filter`, `transform` or
    `backdrop-filter`, and `:root[data-bg-art="on"]:not([data-glass="off"])
    .card` gives the document card one whenever the background art is on.
    Measured at 1440x900 with the art on: the menu asked for `left 952, top
    322` and drew at `1245..1485, 399`, 45px past the right edge of the window
    and 53px from its word.

    Two halves, either of which any session after could drop without seeing
    anything move on a machine with the art switched off:

    1. the popup leaves the card while it is open and goes back on the way out;
    2. the placement measures what was drawn and corrects the difference, which
       is cause-agnostic: the next property CSS invents that creates a
       containing block is covered the day it ships.
    """
    js = documents_text()
    app = app_js_text()

    lifts = {
        "openDocSuggest": "docLiftToViewport(",
        "renderDocComplete": "docLiftToViewport(",
        "closeDocSuggest": "docReturnFromViewport(",
        "hideDocComplete": "docReturnFromViewport(",
    }
    for name, call in lifts.items():
        assert call in _function_body(js, name), (
            f"{name} must call {call.rstrip('(')}: a popup placed in window "
            "coordinates cannot be a descendant of a surface that blurs "
            "(DESIGN.md, the recipe index)"
        )

    # The placement goes through the helper rather than writing the numbers
    # itself, or the correction below is one function away from the code that
    # needs it.
    place = _function_body(js, "placeDocSuggest")
    assert "docPlaceFixed(" in place and "style.left" not in place, (
        "placeDocSuggest must place the menu through docPlaceFixed, which "
        "checks the menu landed where it was put (DESIGN.md, the recipe index)"
    )

    # The size is read with the menu parked at the band's left edge, never
    # where the last open left it. A `position: fixed` box with `left` set and
    # no `right` is shrink-to-fit against the room to its right, so a menu
    # still standing near the window's right edge measures narrower than it
    # will draw once moved, and the placement is computed from the wrong
    # width (OPEN.md, "The word menu measures its own width before it is
    # placed").
    parked = place.index("docPlaceFixed(")
    assert parked < place.index("offsetWidth"), (
        "placeDocSuggest must park the menu (docPlaceFixed at the edge) "
        "before it reads its width, or a long candidate near the right edge "
        "measures shrunk"
    )

    # Both of the app's viewport popups measure after placing. Compared by
    # position rather than by name: what matters is that the rect is read
    # *after* the first write, which is the whole of the correction.
    for text, name in ((js, "docPlaceFixed"), (app, "clampToolbarMenu")):
        body = _function_body(text, name)
        wrote = body.index(".style.left")
        assert "getBoundingClientRect()" in body[wrote:], (
            f"{name} sets a fixed popup's position and never checks it landed "
            "there: measure the rect after writing and correct by the "
            "difference (DESIGN.md, the recipe index)"
        )


def test_one_writing_finding_is_drawn_by_one_builder() -> None:
    """DESIGN.md's recipe index: the four surfaces of the writing suggestions
    draw one object one way.

    The report (INBOX 142): "the whole editor intelligence and auto correct and
    dictionary stuff needs a whole ux redesign". Four surfaces had grown
    separately and described one finding in three orders under five names. The
    line is built once (`docFindingLine`: dot, words, reason) and the answers
    are built once (`docSuggestAnswers`), so the panel row and the floating menu
    cannot drift apart again by being edited one at a time.
    """
    js = documents_text()

    for name in ("docProseGroupList", "openDocSuggest"):
        assert "docFindingLine(" in _function_body(js, name), (
            f"{name} must draw its finding with docFindingLine: one object, one "
            "drawing, in the panel and in the menu (DESIGN.md, the recipe index)"
        )
    for name in ("docProseRowAnswers", "openDocSuggest"):
        assert "docSuggestAnswers(" in _function_body(js, name), (
            f"{name} must take its answers from docSuggestAnswers: a second copy "
            "of those actions is how the panel came to have none (DESIGN.md, "
            "the recipe index)"
        )
    # The pieces of the line are made in exactly one place. A second
    # `doc-finding-dot` somewhere else is a second drawing of the same object,
    # whatever it looks like on the day it is written.
    for piece in ("doc-finding-dot", "doc-finding-words", "doc-finding-why"):
        assert js.count(f'"{piece}') + js.count(f"`{piece}") == 1, (
            f"{piece} is built in more than one place: a finding is drawn by "
            "docFindingLine alone (DESIGN.md, the recipe index)"
        )

    #: **And the kinds themselves are named in two places that have to agree.**
    #: `docFindingKind` decides which dot and which underline a finding gets;
    #: `DOC_FINDING_GROUPS` decides which heading it is filed under in the
    #: panel. They agree today, and nothing made them: a fourth kind added to
    #: the first alone renders with its own squiggle and then falls into no
    #: group in the panel, which looks like a finding the panel has lost. A
    #: fourth added to the second alone draws an empty heading forever, since
    #: the panel skips a group with no members. Neither failure throws.
    kinds_drawn = set(re.findall(r'return "([a-z]+)";', _function_body(js, "docFindingKind")))
    groups = js[js.index("const DOC_FINDING_GROUPS = ["):]
    kinds_grouped = set(re.findall(r'\["([a-z]+)", "', groups[: groups.index("\n];")]))
    assert kinds_drawn and kinds_grouped, "one of the two finding-kind tables could not be read"
    assert kinds_drawn == kinds_grouped, (
        "docFindingKind draws "
        + ", ".join(sorted(kinds_drawn))
        + " and DOC_FINDING_GROUPS files "
        + ", ".join(sorted(kinds_grouped))
        + ": a kind in one and not the other is either an underline with no "
        "group in the panel or a heading that can never have a member"
    )
    #: The stylesheet is the third place the same three names appear, as the
    #: class `docFindingKind`'s answer is interpolated into
    #: (`cm-finding-${kind}`), so a kind with no rule there is an underline
    #: with no shape and no colour.
    for kind in sorted(kinds_drawn):
        assert f".cm-finding-{kind}" in js, (
            f"the {kind} finding has no underline rule in docCmTheme, so it "
            "draws as plain text while the panel lists it"
        )


#: **A surface says when its data did not arrive, and says it in one way.**
#:
#: Measured with every request failing (`scratchpad/ui-sweeps/vibefail.js`):
#: four surfaces drew their empty state, so a full notebook read "Your notebook
#: is empty", and the dashboard's tiles printed "0 this week" from arrays that
#: were empty because nothing had been read. Both are the app stating a fact
#: about the person's own notes on no evidence, which is the shape the owner
#: described as making an application untrustworthy.
#:
#: The floor rather than an exact list: a surface added later should be wired
#: too, and this fails the moment one is unwired, which is the direction that
#: matters. The names are here so a rename has to come past this test.
FAILING_SURFACES = {
    "frontend/js/app.js": ("notes", "reminders"),
    "frontend/js/timeline.js": ("timeline",),
    #: The map's failed read is the canvas renderer's; graph.js held the
    #: SVG renderer's copy until that renderer was removed (audit 1029 row 60).
    "frontend/js/graph-canvas.js": ("map",),
    "frontend/js/library.js": ("library",),
    "frontend/js/documents-surface.js": ("documents",),
}


def test_every_wired_surface_still_reports_its_own_failures() -> None:
    for name, whats in FAILING_SURFACES.items():
        #: "frontend/js/app.js" is the app's code, every piece of it.
        js = app_js_text() if name == "frontend/js/app.js" else (
            canvas_text() if name == "frontend/js/graph-canvas.js" else (ROOT / name).read_text(encoding="utf-8"))
        for what in whats:
            assert f'"{what}"' in js and "surfaceFailed(" in js, (
                f"{name} no longer reports a failed read for {what!r}: a surface "
                "that cannot read its data must say so rather than draw its empty "
                "state (DESIGN.md, the recipe index)"
            )
        #: Paired, always. A surface that can enter the failed state and never
        #: leave it is worse than one that never enters it: the message stays
        #: over a working surface until the tab is rebuilt.
        assert "surfaceRecovered(" in js or "loadSurface(" in js, (
            f"{name} calls surfaceFailed with nothing that clears it again "
            "(DESIGN.md, the recipe index)"
        )


def test_the_failed_state_is_built_in_exactly_one_place() -> None:
    app = app_js_text()
    assert app.count('classList.add("is-failed")') == 1, (
        "the failed state is drawn by surfaceFailed alone; a second builder is "
        "how the empty states came to disagree in the first place"
    )
# --- two panes showing one document (DESIGN.md, "Two views of one document") --


def test_the_rendered_blocks_carry_the_line_they_came_from() -> None:
    """The split view's scroll map is a contract across two files: app.js's
    `renderMarkdown` writes `data-src-line` on every block it draws, and
    documents.js's `docScrollAnchors` reads it. Neither half is any use alone,
    and the failure when one goes is silent: the map finds no anchors, falls
    back to the scroll fraction, and the panes are a screenful apart again
    with nothing in the console to say why.

    Measured before the stamps existed: on a document of five sections with a
    table, a code fence and a list in each, the preview was 282, 292, 266, 404
    and 550px out at the five headings, growing downwards because every block
    that takes a different amount of room in the two panes shifts everything
    below it. With them: 0, 75, 0, 0, 0, and the 75 is the editor landing 21px
    short of where the probe asked it to scroll, not the map.
    """
    app_js = app_js_text()
    documents_js = documents_text()
    assert "dataset.srcLine = String(" in app_js, (
        "renderMarkdown must stamp each block with the source line it came "
        "from, or the split view has nothing to line its panes up by"
    )
    assert "dataset.srcLine" in documents_js, (
        "documents.js must read the stamps; a stamp nothing reads is dead "
        "markup on every surface that renders markdown"
    )
    anchors = _function_body(documents_js, "docScrollAnchors")
    #: **Rects, never `offsetTop`** (INBOX 281). The mapping was right the
    #: first time and the measurement of where a block sits was not:
    #: `offsetTop` is taken from the nearest positioned ancestor, and measured
    #: on a real document it ran 218px past the truth at 1440, 230px at 1024,
    #: and 146px once the sidebar was collapsed and a positioned `#doc-layout`
    #: appeared in between. Every anchor carried the bias, so the preview sat
    #: that far past the line the source was showing at every position. It is
    #: the rule `setDocPage` already states in app.js.
    #: The comments in that function discuss `offsetTop` at length, which is
    #: the point of them, so the check reads the code with the prose taken out.
    anchor_code = "\n".join(
        line for line in anchors.splitlines() if not line.lstrip().startswith("//")
    )
    assert "offsetTop" not in anchor_code, (
        "docScrollAnchors must not read offsetTop: it is measured from the "
        "nearest positioned ancestor, not from the pane, and the bias between "
        "them lands on every anchor"
    )
    assert "getBoundingClientRect()" in anchor_code and "preview.scrollTop" in anchor_code, (
        "a block's place in the pane is its rect corrected by the pane's own "
        "rect and scroll"
    )
    assert "clientWidth" in anchor_code, (
        "the cache token has to carry both panes' widths: a pane that changes "
        "width rewraps every paragraph in it, and it can do that without "
        "changing either scroll height"
    )
    assert "docPreviewLineShift" in anchors, (
        "the stamps count lines in the string the preview rendered, which has "
        "the title prepended and the frontmatter taken off: the shift has to "
        "be undone or every titled document lines up two lines out"
    )
    assert "lineBlockAt(" in _function_body(documents_js, "docSourceLineTop"), (
        "CodeMirror only renders the lines near the viewport, so coordsAtPos "
        "answers null for exactly the off-screen anchors this table is built "
        "from; lineBlockAt reads the height map, which covers the document"
    )
    sync = _function_body(documents_js, "syncDocScroll")
    assert "docScrollAnchors(" in sync and "docMapThroughAnchors(" in sync, (
        "the sync must go through the anchor map, with the scroll fraction "
        "kept only for the case where there are no anchors to read"
    )


# --- the guided tour (DESIGN.md, "A guided tour of the interface") ------------

TOUR_JS = Path(joined_file("tour.js"))
TOUR_TABLE = re.compile(r"const TOUR_SECTIONS = \[(.*?)\n\];", re.S)
TOUR_STEP = re.compile(r"\{\s*target: \"([^\"]+)\",\s*side: \"([a-z]+)\",(.*?)\n      \}", re.S)


def _tour_steps() -> list[tuple[str, str, str]]:
    js = TOUR_JS.read_text(encoding="utf-8")
    table = TOUR_TABLE.search(js)
    assert table, "TOUR_SECTIONS not found in tour.js; has the tour's table moved?"
    steps = TOUR_STEP.findall(table.group(1))
    assert steps, "TOUR_SECTIONS declares no steps, or its step shape has changed"
    return steps


def test_every_tour_step_points_at_an_element_that_exists() -> None:
    """A step that names a selector nothing matches is a card pointing at
    nothing, and the app cannot tell you so: `querySelector` answers null and
    the step is silently dropped at runtime.

    The runtime drop is deliberate and is what keeps the tour honest on a
    narrow window (DESIGN.md's row: a hidden element loses its step and the
    counter renumbers). This lint is the other half: dropped because the
    control is hidden *right now* is correct, dropped because somebody renamed
    an id six months ago is a step nobody will ever see again, and only a read
    of the markup can tell the two apart.
    """
    markup = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    ids = set(re.findall(r'\sid="([^"]+)"', markup))
    # The leading id of a compound selector is checked too: a step pointing
    # into a list the tab draws ("#library-grid .library-card-menu > button")
    # has no stable id of its own, but the list it lives in has to exist.
    missing = [
        target
        for target, _side, _rest in _tour_steps()
        if (lead := re.match(r"#([\w-]+)", target)) and lead.group(1) not in ids
    ]
    assert not missing, (
        "tour steps name elements that are not in index.html: "
        f"{sorted(missing)}. A step is a real element plus a sentence "
        "(DESIGN.md, the recipe index)"
    )


def test_every_tour_step_says_where_it_sits_and_what_it_says() -> None:
    """A step is a selector, a side and one sentence, and the side has to be
    one of the four the placer knows how to flip and clamp. A fifth spelling
    would fall through `tourCandidates` to the preferred side alone, which is
    how a card ends up over the thing it is describing."""
    for target, side, rest in _tour_steps():
        assert side in {"top", "bottom", "left", "right"}, (
            f"{target} asks for side {side!r}; the placer knows top, bottom, "
            "left and right"
        )
        assert "title:" in rest and "text:" in rest, (
            f"{target} has no title or no text: a step is an element plus a "
            "sentence (DESIGN.md, the recipe index)"
        )


def test_the_tour_card_is_placed_by_the_measure_and_correct_rule() -> None:
    """DESIGN.md: a popup placed in the window's own coordinates sets its
    position, measures it, and corrects by the difference.

    The same rule `docPlaceFixed` and `clampToolbarMenu` are held to above, and
    for the same measured reason: a `position: fixed` element takes its frame
    from the nearest ancestor carrying a `filter`, and `.card` carries one
    whenever the background art is on, which is how a word menu asked for
    `left: 952` and drew at 1245.

    **The check moved from one frame after the write to every frame the tour
    is up, and this test moved with it** (INBOX 426 y). A single read-back a
    frame later caught a tab switch mid-settle and left its own nudge in
    ("tour-spot asked for 336,275, drew at 1128,4"). `tourPlaceFixed` now
    records the box it asked for, and `tourWatchFrame` measures what was
    drawn on every frame and places again, from a fresh origin, when the two
    differ: the same set, measure, correct, held for as long as it takes.
    """
    js = TOUR_JS.read_text(encoding="utf-8")
    body = _function_body(js, "tourPlaceFixed")
    wrote = body.index(".style.left")
    assert "_tourWant" in body[wrote:], (
        "tourPlaceFixed must record the box it asked for, so what was drawn "
        "can be checked against it (DESIGN.md, the recipe index)"
    )
    watch = _function_body(js, "tourWatchFrame")
    assert "getBoundingClientRect()" in watch and "_tourWant" in watch, (
        "tourWatchFrame must measure what was drawn against what was asked for"
    )
    assert "tourPosition()" in watch, "and place the step again when they differ"
    for name in ("tourPosition", "tourSpotlight"):
        assert "tourPlaceFixed(" in _function_body(js, name), (
            f"{name} must place through tourPlaceFixed, or the correction is "
            "one function away from the code that needs it"
        )


def test_the_tours_dim_never_covers_the_control_it_describes() -> None:
    """The point of the whole surface: the described control is the one bright
    thing on screen.

    A sheet over the page with a highlight drawn on the control is the shape
    this must not become, because the control is then behind a dim layer and
    the tour is the centred slide carousel with extra steps. The cut-out is
    `.tour-spot`: no background of its own and no pointer events, so nothing of
    the tour's is ever drawn on top of the thing being pointed at.

    **The dim moved off this element on 2026-09-21 and this test moved with
    it.** It used to be `.tour-spot`'s own `box-shadow`, spread 100vmax, and
    this test pinned exactly that: an implementation, not the invariant. One
    shadow's reach depends on `vmax` and on its own corner radius inflated by
    the spread, and no probe could read it, which is how the owner came to
    report an undimmed strip three times against a green suite. The dim is now
    the four `.tour-block-panel`s that already tile the window around the hole,
    so what this test asserts is the part that must never change (the spot is a
    hole, not a highlight) plus where the scrim now has to be. Both the old
    shape and a sheet over the whole window still fail it.
    """
    css = "\n".join(path.read_text(encoding="utf-8") for path in CSS)
    rule = re.search(r"\n\.tour-spot \{(.*?)\n\}", css, re.S)
    assert rule, ".tour-spot has no rule; has the tour's cut-out moved?"
    body = rule.group(1)
    assert "background: transparent" in body, (
        ".tour-spot must paint no background: the bright area is the page "
        "itself showing through the hole in the dim"
    )
    assert "pointer-events: none" in body, (
        ".tour-spot must not take pointer events: #tour-block is what stops "
        "the page being used mid-step"
    )
    assert "var(--scrim)" not in body, (
        "the dim must not be cast out of the cut-out again: one shadow's reach "
        "is unmeasurable, which is why the owner reported a lit strip three "
        "times. It belongs on the four .tour-block-panel rectangles"
    )
    panel = re.search(r"\n\.tour-block-panel \{(.*?)\n\}", css, re.S)
    assert panel, ".tour-block-panel has no rule; where is the tour's dim?"
    #: The scrim at 60%: the owner, 2026-10-10, "on the tour it is hard to
    #: see the other features around the things highlighted". Still the
    #: scrim, still on the four panels.
    assert "background: color-mix(in srgb, var(--scrim) 60%, transparent)" in panel.group(1), (
        "the four panels around the hole are the dim, in the app's scrim "
        "colour: they are the rectangles tourdim.js can actually measure"
    )
    block = re.search(r"\n\.tour-block \{(.*?)\n\}", css, re.S)
    assert block and "background: transparent" in block.group(1), (
        "their container must stay transparent, or the dim is a sheet over the "
        "whole window again and the cut-out is a highlight drawn on top of one"
    )


def test_the_tours_dim_leaves_the_control_pressable() -> None:
    """The owner, 2026-09-20: "it doesnt let the user click the highglighted
    items". `#tour-block` was `inset: 0` with a background of its own, and
    `document.elementFromPoint` at the centre of all fifteen steps answered
    `tour-block` rather than the control: the tour pointed at Save and then ate
    the press, which teaches the person that Save is broken.

    The shape that cannot come back is one element over the whole window taking
    presses. The dim is four panels laid out around the hole, and the hole is
    left to the page, so the container itself must take no presses and the
    panels must take them instead.
    """
    css = "\n".join(path.read_text(encoding="utf-8") for path in CSS)
    block = re.search(r"\n\.tour-block \{(.*?)\n\}", css, re.S)
    assert block, ".tour-block has no rule; has the tour's press-catcher moved?"
    assert "pointer-events: none" in block.group(1), (
        ".tour-block spans the window, so it must take no presses itself: the "
        "four .tour-block-panel children take them and the hole between them "
        "is left to the control the step is about"
    )
    panel = re.search(r"\n\.tour-block-panel \{(.*?)\n\}", css, re.S)
    assert panel, (
        ".tour-block-panel has no rule: the dim is four panels around the "
        "hole (DESIGN.md, the recipe index)"
    )
    assert "pointer-events: auto" in panel.group(1), (
        "a .tour-block-panel is the thing that stops the page being used "
        "mid-step, so it has to take presses"
    )
    js = TOUR_JS.read_text(encoding="utf-8")
    panels = _function_body(js, "tourBlockPanels")
    for side in ("tour-block-top", "tour-block-right", "tour-block-bottom", "tour-block-left"):
        assert side in panels, (
            f"tourBlockPanels does not place {side}: all four are laid out "
            "from the cut-out's own rectangle, on every reflow, or the hole "
            "drifts off the control"
        )
    assert "tourBlockPanels(" in _function_body(js, "tourSpotlight"), (
        "the panels are placed by the one function that already runs on every "
        "reflow, or a scroll leaves them where the control used to be"
    )
    markup = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert markup.count('class="tour-block-panel"') == 4, (
        "the tour's dim is four panels around the hole, no more and no fewer"
    )


def test_the_tour_card_has_a_visible_way_out() -> None:
    """The owner, 2026-09-20: "it has no visible way to exit or quit it like a
    button or smth so I had to guess by pressing the escape button". Skip and
    Escape both ended the tour already; neither read as the exit, because Skip
    beside Back and Next reads as "not this part". The X in the card's head is
    where every other panel in this app keeps its close, and all three stay:
    they are one act reached three ways."""
    markup = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    close = re.search(r'<button id="tour-close"[^>]*>', markup, re.S)
    assert close, "the tour card has no #tour-close: the way out has to be visible"
    assert "icon-only" in close.group(0) and "ghost" in close.group(0), (
        "#tour-close is the app's own icon-only ghost button, not a new shape"
    )
    assert 'aria-label="Close the tour"' in close.group(0), (
        "an icon-only button says what it does in its accessible name"
    )
    js = TOUR_JS.read_text(encoding="utf-8")
    assert 'getElementById("tour-close")' in js and "tourClose(false)" in js, (
        "#tour-close must be wired to tourClose, or the button is a picture "
        "of a way out"
    )
    assert 'key === "Escape"' in js, "Escape still ends the tour"
    assert 'getElementById("tour-skip")' in js, "Skip stays: it is the same act"


def test_a_tour_step_waits_for_the_tab_it_switched_to() -> None:
    """A tab switch is not finished when `switchTab` resolves: the tab's own
    content is fetched after it, and for a beat the element the step names is
    in the DOM at zero height. Measuring once and dropping the step then is the
    owner's "it doesnt automatically switch pages on different steps" seen from
    outside: the steps that would have moved the tour quietly stop existing.

    And the guard that decides whether to switch at all reads the markup, not
    `localStorage`: a restore or a history step leaves the stored name and the
    painted tab disagreeing, and the tour then skips the switch.
    """
    js = TOUR_JS.read_text(encoding="utf-8")
    show = _function_body(js, "tourShow")
    assert "await tourWaitForTarget(" in show, (
        "tourShow must wait for the step's target before judging it missing, "
        "or a tab that loads its content costs every step inside it"
    )
    wait = _function_body(js, "tourWaitForTarget")
    assert "tourVisible(" in wait and "tourFrame(" in wait, (
        "the wait polls per frame for a visible target; a frame is when "
        "layout has settled"
    )
    assert "TOUR_WAIT_MS" in wait, "the wait has to end: a target that never arrives costs its step"
    navigate = _function_body(js, "tourNavigate")
    assert "tourActiveTab()" in navigate, (
        "which tab is showing is asked of the markup (tourActiveTab), never "
        "of localStorage alone, or the switch is skipped on a disagreement"
    )
    active = _function_body(js, "tourActiveTab")
    assert "#tab-bar" in active, "tourActiveTab reads the pressed tab button"


def test_the_cut_out_is_never_drawn_where_it_cannot_be_seen() -> None:
    """INBOX 280, the owner at about 2000x1140: "this happens when I press next
    on the welcome tour", with the whole page dimmed except a strip about 100px
    wide at the right edge, no card and nothing highlighted.

    The dim is the cut-out's own `box-shadow`, so a cut-out placed outside the
    window darkens everything and highlights nothing. It got there through the
    invalid-value trap CLAUDE.md names: with a target off the right edge,
    `left` clamps to the target and `right` clamps to the window, so
    `right - left` is **negative**, `width: -994px` is dropped as invalid, and
    the element silently keeps the width it had on the previous step. Measured
    at 2000x1140 with the target moved to x 3000: the cut-out was placed at
    2994 carrying the previous step's 708px width.

    Two rules come out of it, and both are here because neither is visible in
    the output of the other: the box is checked before it is written, and a
    step whose control is not really on screen is dropped rather than drawn.
    """
    js = TOUR_JS.read_text(encoding="utf-8")
    spot = _function_body(js, "tourSpotlight")
    assert "if (width < 1 || height < 1)" in spot, (
        "tourSpotlight must check the clamped box before writing it: a "
        "negative width is invalid CSS, is dropped, and leaves the previous "
        "step's size on an element that has moved"
    )
    assert "tourClearSpotlight()" in spot and "return false" in spot, (
        "a box that cannot be drawn draws no cut-out at all, rather than one "
        "in the wrong place"
    )
    assert "return true" in spot, "and the caller has to be told which happened"

    position = _function_body(js, "tourPosition")
    assert "tourSpotlight(" in position and "if (!lit)" in position, (
        "tourPosition must place the card differently when there is no "
        "cut-out: beside nothing is not a position"
    )

    show = _function_body(js, "tourShow")
    usable = _function_body(js, "tourUsable")
    assert "tourUsable(el)" in show and "tourOnScreen(el)" in usable, (
        "a step whose control is not on screen after the wait is dropped, so "
        "the counter renumbers and the tour moves to one that can be pointed "
        "at (DESIGN.md, the recipe index)"
    )
    #: L-ui-modernisation-401: the reflow is a resize-phase job; its reads moved to `tourReflowRead` (same intent).
    reflow = _function_body(js, "tourReflowRead")
    assert "tourOnScreen(" in reflow, (
        "and a control that leaves the window under the tour costs its step "
        "too, or the card hangs on beside a rectangle that has gone"
    )

    on_screen = _function_body(js, "tourOnScreen")
    assert "clientWidth" in on_screen and "clientHeight" in on_screen, (
        "on screen is measured against the window, not against the document"
    )
    assert "TOUR_ON_SCREEN_MIN" in on_screen, (
        "a few pixels inside the edge is not something to point at; the "
        "threshold is named so it can be argued with"
    )


def test_a_tour_step_with_nothing_to_point_at_is_dropped() -> None:
    """A control hidden by a responsive rule, or gone from the markup, must
    cost its step rather than leave a card anchored to a zero-sized box in the
    corner of the window. Dropping it is also what keeps "3 of 7" true: the
    counter is drawn from the run's own steps, which shrink with it. Since
    the sections chain (the owner, 2026-09-23), it counts the current
    section's steps in the run, so "Graph, 2 of 4" is still a count of cards
    that will really be shown."""
    js = TOUR_JS.read_text(encoding="utf-8")
    show = _function_body(js, "tourShow")
    assert "tourVisible(" in show and "splice(" in show, (
        "tourShow must check the element is visible and drop the step when it "
        "is not (DESIGN.md, the recipe index)"
    )
    render = _function_body(js, "tourRender")
    assert "tourSectionPlace(run)" in render, (
        "the counter must be drawn from the run's own steps, or it promises "
        "steps the tour has already dropped"
    )
    place = _function_body(js, "tourSectionPlace")
    assert "run.steps.filter(" in place and "sectionId" in place, (
        "the per-section count is the run's steps in this section, not the "
        "table's: a dropped step must leave its section's count"
    )


def test_a_tour_steps_second_control_exists_and_says_where_it_went() -> None:
    """On a phone Settings and Timeline live in More, and a step naming the
    gear or the Timeline tab was dropped mid-run there, renumbering the
    counter under the person (measured 2026-09-23 at 390x844: 1 of 15, then
    4 of 14, then 10 of 13). A step's `or` is the control it moved behind, and
    its `orText` is what the card says while pointing at that one instead: a
    card that describes a gear while lighting a button labelled More is the
    tour describing UI that is not there."""
    js = TOUR_JS.read_text(encoding="utf-8")
    table = TOUR_TABLE.search(js).group(1)
    markup = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    ids = set(re.findall(r'\sid="([^"]+)"', markup))
    ors = re.findall(r'\bor: "([^"]+)",\s*orText: "([^"]+)"', table)
    assert len(ors) == len(re.findall(r"\bor: \"", table)), (
        "every step with an `or` control carries an `orText` right after it"
    )
    assert ors, "Settings and Timeline need their phone controls (More)"
    for selector, text in ors:
        assert selector.startswith("#") and selector[1:] in ids, (
            f"the `or` control {selector} is not in index.html"
        )
        # More for the phone's tab overflow and a dock's ⋯; the others (the
        # whiteboard's Tools opener, the reminder form's sheet) are checked by
        # the sweep, which reads each card's words beside the control it lit.
        if selector in ("#phone-more-btn", "#library-boards-more"):
            assert "More" in text, f"{selector}'s words must say the control is in More: {text!r}"
    assert "run.step.orText" in _function_body(js, "tourRender"), (
        "tourRender shows `orText` when the step is pointing at its `or` control"
    )
    assert "tourResolve(" in _function_body(js, "tourReflowRead"), (  # the reflow's read, L-ui-modernisation-401
        "a resize across the phone breakpoint moves the step between its two "
        "controls rather than dropping it"
    )


def test_the_tour_closes_what_is_open_and_will_not_point_under_it() -> None:
    """The fault behind "completely broken on all the slides except the first
    one" (the owner, 2026-09-23), measured before this: with the Atlas guide,
    the command palette, the features browser or the shortcut sheet open, all
    four basics steps had the overlay on top of their control, so the hole in
    the dim showed the overlay. Laid out and inside the window were both true;
    in front was not."""
    js = TOUR_JS.read_text(encoding="utf-8")
    clear = _function_body(js, "tourClearTheWay")
    for closer in ("closeSettingsModal", "closeFinder", "closeFeatures", "closeShortcuts", ".sheet-close"):
        assert closer in clear, f"tourClearTheWay must close what {closer} closes"
    assert "tourClearTheWay(step)" in _function_body(js, "tourNavigate"), "every step clears the way first (keeping Settings only for a Settings step)"
    assert "tourClearTheWay()" in _function_body(js, "openTour"), "and so does opening the tour"
    usable = _function_body(js, "tourUsable")
    assert "tourCovered(el)" in usable, "a control with something drawn over it is not usable"
    covered = _function_body(js, "tourCovered")
    assert "elementsFromPoint" in covered and "#tour-block" in covered, (
        "covered is asked of what is on top, skipping the tour's own layers"
    )


def test_the_tour_count_is_settled_before_the_first_card() -> None:
    """A chrome step (no tab) that is not laid out now never will be during
    this run, so it is left out before the count is written: the counter says
    the same total from the first card to the last."""
    js = TOUR_JS.read_text(encoding="utf-8")
    body = _function_body(js, "openTour")
    assert "step.tab || step.notes || tourVisible(tourResolve(step).el)" in body


def test_typing_in_the_lit_control_is_not_a_tour_key() -> None:
    """The hole is the page and the capture box step invites typing: the
    arrows and Enter inside a field outside the card belong to the field."""
    js = TOUR_JS.read_text(encoding="utf-8")
    start = js.index('document.addEventListener(\n  "keydown"')
    handler = js[start : js.index("true\n);", start)]
    assert "isContentEditable" in handler and "TEXTAREA" in handler and '!target.closest("#tour-card")' in handler


def test_the_tour_is_switched_on_and_its_doors_are_live() -> None:
    """The owner switched the tour off on 2026-09-21 until it was fixed; it is
    on again, and every door reads the one flag rather than being disabled on
    its own (the About button was the door that was missed last time)."""
    js = TOUR_JS.read_text(encoding="utf-8")
    assert re.search(r"^const TOUR_ENABLED = true;$", js, re.M), "TOUR_ENABLED must be true"
    app = app_js_text()
    assert re.search(r"aboutTour\.disabled = true", app), "About's door is still guarded by the flag"
    guard = app[: app.index("aboutTour.disabled = true")].rsplit("\nif (", 1)[1]
    assert "TOUR_ENABLED" in guard, "About's button is disabled only when the flag is off"
    assert "if (!TOUR_ENABLED)" in _function_body(js, "renderTourReplay"), (
        "the replay strip is disabled only when the flag is off"
    )


def test_a_new_tour_section_needs_no_new_code() -> None:
    """One table, or the replay strip and the tour disagree about what exists.

    DESIGN.md's row says a new subject is a section in TOUR_SECTIONS and never
    a second tour. That only holds while everything that offers the tour reads
    that table: the Settings buttons, and the run itself.
    """
    js = TOUR_JS.read_text(encoding="utf-8")
    for name in ("renderTourReplay", "tourStepsFor"):
        assert "TOUR_SECTIONS" in _function_body(js, name), (
            f"{name} must build itself from TOUR_SECTIONS, so a section added "
            "to that table arrives with no markup and no handler to write"
        )


def _tour_sections() -> dict[str, list[tuple[str, str, str]]]:
    """Each section's id, mapped to its steps as `_tour_steps` reads them."""
    table = TOUR_TABLE.search(TOUR_JS.read_text(encoding="utf-8")).group(1)
    starts = [(m.start(), m.group(1)) for m in re.finditer(r'\n  \{\n    id: "([a-z]+)",', table)]
    out = {}
    for i, (start, section_id) in enumerate(starts):
        end = starts[i + 1][0] if i + 1 < len(starts) else len(table)
        out[section_id] = TOUR_STEP.findall(table[start:end])
    return out


def test_every_main_feature_has_a_tour_section_that_walks_into_it() -> None:
    """The owner, 2026-09-23: "they dont guide me through the other main
    features". A section per feature, three to five cards on its own
    controls, and a section that names a tab has to switch to it: the old
    sections pointed at the tab *buttons* and described what was behind
    them."""
    sections = _tour_sections()
    for wanted in ("basics", "notes", "chat", "graph", "library", "boards", "maps",
                   "timeline", "reminders", "settings", "status"):
        assert wanted in sections, f"the tour has no {wanted!r} section"
    for section_id, steps in sections.items():
        # A pair of `media` steps is one card on either side of a breakpoint.
        wide = [s for s in steps if "(max-width" not in s[2]]
        assert 3 <= len(wide) <= 5, f"{section_id} has {len(wide)} cards; a section is three to five"
        for target, _side, rest in steps:
            assert "#tab-btn-" not in target, (
                f"{section_id} points at a tab button ({target}); a section "
                "walks into its feature and points at the feature's controls"
            )
            text = re.search(r'\btext: "([^"]+)"', rest).group(1)
            assert len(text) <= 140, f"{target}: one or two short sentences, not {len(text)} characters"


def test_the_tours_sections_chain_into_each_other() -> None:
    """The owner: "If I want to do the other sections of the tour, I have to
    go into the help settings and click the other tour section buttons". A
    run starts at a section and carries on through every later one; the last
    card of a section says "Next: <section>" beside a Finish."""
    js = TOUR_JS.read_text(encoding="utf-8")
    steps_for = _function_body(js, "tourStepsFor")
    assert "TOUR_SECTIONS.slice(from)" in steps_for, (
        "a run started at a section includes every section after it"
    )
    render = _function_body(js, "tourRender")
    assert "`Next: ${place.next}`" in render and '"Finish"' in render, (
        "the last card of a section offers the next one by name, and Finish"
    )
    skip = js[js.index('getElementById("tour-skip").addEventListener'):]
    skip = skip[: skip.index(");\n") + 3]
    assert "atSectionEnd" in skip and "tourClose(" in skip, (
        "Finish ends the tour as finished (remembered, with its toast), Skip as skipped"
    )


def test_the_tour_never_makes_a_board_or_a_map() -> None:
    """Never create data: a tour that walks into mind maps opens the newest
    one there is, and in a notebook with none it points at New mind map and
    says what that makes. So nothing on the tour's way to a board writes."""
    js = TOUR_JS.read_text(encoding="utf-8")
    for name in ("tourWhiteboard", "tourContext", "tourPrepareSection", "tourNavigate"):
        body = _function_body(js, name)
        for writer in ("method:", "POST", "wbCreateBoard", "createBoard"):
            assert writer not in body, f"{name} must only read ({writer!r} found)"
    sections = _tour_sections()
    map_steps = [rest for target, _side, rest in sections["maps"] if 'wb: "map"' in rest]
    assert map_steps and all('need: "map"' in rest for rest in map_steps), (
        "every step that opens a map needs one to exist"
    )
    needs = _function_body(js, "tourPrepareSection")
    assert "TOUR_NEEDS" in needs, "a section's needs are settled before its first card"


# --- the phone top bar (UI_MODERNISATION_PLAN Phase 11 item 1) ---------------
#
# Below 600 the four everyday-and-session squares (theme, settings, lock,
# quit) become the rows of one `kebabMenu`, so the bar is three controls and
# fits 320 (it was six, and scrolled the page sideways by one button). The
# suite cannot measure that; `scratchpad/ui-sweeps/phonehead.js` does. What
# it can check is that the arrangement is the recipe's: the menu is built by
# `kebabMenu`, the swap is one stylesheet band, and nothing the desktop has
# is dropped rather than moved.

def test_the_phone_top_bar_menu_is_the_kebab_recipe_and_hides_nothing():
    app = app_js_text()
    start = app.index("function initPhoneHeaderMore()")
    body = app[start : app.index("initPhoneHeaderMore();", start)]
    assert "kebabMenu(" in body, "the phone header menu must be the kebabMenu recipe"
    for verb in ("toggleTheme()", "openSettingsModal()", "lockNow()", "quitApp()"):
        assert verb in body, f"the phone header menu lost {verb}, which the desktop bar has"

    css = sheets(*FORMER_10)
    band = css[css.index("Phase 11 item 1: the phone top bar") :]
    band = band[: band.index("}\n}") + 3]
    assert "@media (max-width: 599.98px)" in band
    for ident in ("#theme-btn", "#settings-btn", "#lock-btn", "#quit-btn"):
        assert ident in band, f"{ident} is not swapped for the menu on a phone"
    assert "#header-more" in band


def test_every_sidebar_gets_the_phone_opener_from_the_one_function():
    """Phase 11 items 2 and 3: below 600 the sidebar rail goes and each
    sidebar is opened from a `.dock-nav` button in its own head, mounted by
    `mountPhoneSidebarOpeners` for every id in `SIDEBAR_IDS`. A fourth
    sidebar added without a row here would keep a rail on the phone that
    the other three no longer have."""
    app = app_js_text()
    ids = re.search(r"const SIDEBAR_IDS = \[([^\]]*)\]", app)
    assert ids, "SIDEBAR_IDS is not where this lint expects it"
    sidebars = set(re.findall(r'"([^"]+)"', ids.group(1)))
    rows = re.search(r"const PHONE_SIDEBAR_OPENERS = \[(.*?)\n\];", app, re.S)
    assert rows, "PHONE_SIDEBAR_OPENERS is missing"
    covered = set(re.findall(r'aside: "([^"]+)"', rows.group(1)))
    assert covered == sidebars, f"sidebars without a phone opener: {sorted(sidebars - covered)}"
    css = sheets(*FORMER_10)
    # One phone block of 10-responsive.css until UI plan 13b moved it beside the sidebars (07).
    band = "\n".join(re.findall(r"@media \(max-width: 599\.98px\) \{\n(.*?)\n\}\n", css, flags=re.S))
    for ident in sidebars:
        assert f"#{ident}:not(.sidebar-sheet-open)" in band, f"#{ident} keeps its rail on a phone"


def test_the_row_swipe_presses_the_rows_own_actions():
    """Phase 11 item 2, the HIG rule: a swipe action matches the row's menu.
    The swipe may only reach the star button the row shows and the one bin
    function the row menu's own item calls; a swipe that grew an action of
    its own would be the third copy of a verb, and the first one nobody can
    see."""
    app = app_js_text()
    start = app.index("function initRowSwipe(list, actions)")
    body = app[start : app.index("function openNotePage(", start)]
    assert '".favourite-btn"' in body
    assert "binNoteWithUndo(" in body
    assert 'input[type="checkbox"]' in body, "the reminder swipe presses the row's own Done"
    assert "fetch(" not in body and "api(" not in body, "the swipe calls the row's actions, never the API"
    menu = app[app.index('label: "ph:trash Move to bin",\n') :][:200]
    assert "binNoteWithUndo(" in menu, "the menu row and the swipe must call the same function"
    assert "favourite-btn" in app[app.index("function favouriteButton(") :][:800]


def test_every_right_click_menu_has_a_long_press_twin():
    """Phase 11 item 9: a finger has no second button, so every contextmenu
    listener in app.js, documents.js, graph-canvas.js and whiteboard.js is
    matched by a `wireLongPress` call opening the same thing. Counted per
    file, since the two are always written side by side. graph-canvas.js
    joined the count with Phase 11 item 4 (the hold that opens the node menu,
    and arms the lasso on the empty map) and whiteboard.js with item 7.

    whiteboard.js has a fifth right-click, the board items' own
    (`wbWireContextMenu`), and it keeps its own hold: it was bound through d3
    on every render's new items, and since L-general-507 it is one listener
    per layer that finds the item under the event, with its touch hold beside
    it in the same function. It is taken out of the count by name and its
    hold is asserted directly below.
    """
    #: whiteboard-map.js since the mind map layer was split out of
    #: whiteboard.js (2026-09-24); its node and edge menus came with it.
    for name in ("app.js", "documents.js", "graph-canvas.js", "whiteboard.js", "whiteboard-view.js", "whiteboard-shapes.js", "whiteboard-render.js", "whiteboard-map.js", "whiteboard-map-theme.js", "whiteboard-map-dialogs.js", "whiteboard-map-node.js", "whiteboard-map-link.js", "whiteboard-map-edit.js", "whiteboard-map-tidy.js", "whiteboard-map-radial.js"):
        text = frontend_text(name)
        #: `wbInstances.on` is how the board binds its container's listeners since
        #: L-whiteboard-54 (one copy per board instance); it is a right-click all the same.
        right_clicks = len(re.findall(r'(?:addEventListener|wbInstances\.on)\(\s*"contextmenu"', text))
        #: A note card's controls file their handlers with `rowOn` since L-general-507 (one
        #: listener per kind on the list): a right-click there is matched by a `rowOn(..., "hold")`,
        #: which the host's one `wireLongPress(host, ...)` runs.
        right_clicks += len(re.findall(r'rowOn\(\w+, "contextmenu"', text))
        #: The selection bubble's return is not a menu: a finger already has the
        #: system's own selection bar, and the helper steps aside for touch.
        right_clicks -= text.count('addEventListener("contextmenu", selectionRestoreOnContextMenu)')
        #: The board items' menu, with its own hold (the docstring).
        own = 'layer.addEventListener("contextmenu", (event) => {'
        if own in text:
            hold = text[text.index(own) :][:2500]
            assert 'layer.addEventListener("pointerdown"' in hold and 'event.pointerType !== "touch"' in hold
            right_clicks -= 1
        calls = len(re.findall(r"\bwireLongPress\(", text))
        holds = calls - (1 if name == "app.js" else 0)  # app.js holds the definition
        holds += len(re.findall(r'rowOn\(\w+, "hold"', text)) - text.count("wireLongPress(host, ")
        assert right_clicks == holds, f"{name}: {right_clicks} right-click menus, {holds} long-press twins"

def test_a_selection_bubble_returns_on_one_right_click_helper():
    """Owner 2026-10-11: a dismissed selection bubble comes back on a right-click
    of the selection. One helper owns it; a bubble is built in two files only."""
    selection = frontend_text("selection.js")
    assert len(re.findall(r'addEventListener\(\s*"contextmenu"', selection)) == 1
    assert 'addEventListener("contextmenu", selectionRestoreOnContextMenu)' in selection
    body = selection[selection.index("function selectionRestoreOnContextMenu(") :][:1800]
    for needle in ("defaultPrevented", '"touch"', "selectionBarShow(", "syncSelectionPopup()", "event.preventDefault()"):
        assert needle in body, needle
    builders = sorted(
        p.name
        for p in (ROOT / "frontend" / "js").glob("*.js")
        if re.search(r'className = "selection-(?:popup|bar) ', p.read_text(encoding="utf-8"))
    )
    assert builders == ["editor-selection-bar.js", "selection.js"], f"a new selection bubble must be shown by selectionRestoreOnContextMenu: {builders}"
    assert "selectionRestoreOnContextMenu" in design_text()


# A `<details>` in index.html that heads no named family: prose disclosures in
# the Help guide, the chat's thinking boxes and the like, which take their
# summary from their own surroundings. Frozen, like the hand-built menus
# above: a folded group of settings is `details.settings-fold`, and a new
# unnamed one is a second disclosure shape nobody styled.
BARE_DISCLOSURES = 0

# The families the boot sheets dress as "a heading with a chevron" rather
# than as a control in a row. Every one of its four disclosure rules has to
# name the same set: a family on the flat rule but not the chevron rule is a
# fold with no disclosure mark, and one on the chevron rule but not the hover
# rule loses its pointer feedback.
FOLD_RULES = (
    "> summary {",
    "> summary::-webkit-details-marker",
    "> summary::before",
    "> summary:hover",
)


def _fold_families(css: str, marker: str) -> set[str]:
    """The container classes named on the rule `marker` belongs to.

    The selector list runs from the end of whatever came before (a rule's
    closing brace) to this rule's opening one, with its own comments taken
    out: a comment above these rules quotes selectors while explaining them.
    The rule is the one that names `.settings-fold` at `marker`: since 08
    dissolved (UI plan 13b) the four sit in different files, after other
    rules with the same ending.
    """
    hit = re.search(r"\n\.settings-fold " + re.escape(marker.removesuffix(" {")) + r"(?=\s*[,{])", css).start()
    brace = css.index("{", hit)
    start = max(css.rfind("}", 0, hit), css.rfind("*/", 0, hit)) + 1
    block = re.sub(r"/\*.*?\*/", "", css[start:brace], flags=re.S)
    return set(re.findall(r"\.([a-z-]+)(?=(?:\[open\])? (?:details )?> summary)", block))


def test_a_folded_settings_group_is_keyed_and_remembered() -> None:
    """A whole Settings group that folds carries a unique key (DESIGN.md).

    `wireSettingsFolds` keeps each fold's open state under its
    `data-fold-key`, so a key used twice would open and close two groups
    together, and a keyed `<details>` outside the fold recipe would have no
    chevron. Each long pane's first group starts open, so a pane never opens
    on nothing but closed rows.
    """
    raw = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    markup = re.sub(r"<!--.*?-->", "", raw, flags=re.S)
    keyed = re.findall(r"<details([^>]*data-fold-key=\"([^\"]+)\"[^>]*)>", markup)
    keys = [key for _, key in keyed]
    assert len(keys) == len(set(keys)), f"a fold key used twice: {sorted(keys)}"
    for attrs, key in keyed:
        assert "settings-fold" in attrs, f"{key}: a keyed fold is `details.settings-fold`"
    firsts: dict[str, bool] = {}
    for attrs, key in keyed:
        pane = key.split("-")[0]
        firsts.setdefault(pane, " open" in attrs)
    #: Help opens on its search box and thirteen group heads (L-ui-modernisation-384: its folds are
    #: closed so the pane is 1,409px, not 12,338px), so it is not a pane of closed rows alone.
    firsts.pop("help", None)
    assert all(firsts.values()), f"a pane whose first fold starts closed: {firsts}"
    js = with_pieces("settings.js")
    assert 'onSurface("settings", wireSettingsFolds);' in js, "the folds' open state is remembered by wireSettingsFolds"


def test_a_folded_group_of_settings_is_the_shared_disclosure_recipe() -> None:
    """One fold, dressed in one place (DESIGN.md, the recipe index).

    The graph's display options panel grew back past its own cap (655px of
    list in a 488px box at 1440x900) and three of its six sections are set
    once and then left. Folding them is the recipe the Settings screen
    already has, `details.settings-fold`, and the point of this lint is that
    the next surface that needs a fold reaches for the same three words
    instead of writing a fourth summary of its own.
    """
    css = sheets(*FORMER_08)
    families = [_fold_families(css, marker) for marker in FOLD_RULES]
    for marker, named in zip(FOLD_RULES[1:], families[1:]):
        assert named == families[0], (
            f"the disclosure rule at `{marker}` names {sorted(named)} while the "
            f"flat-summary rule names {sorted(families[0])}; a fold family on one "
            "rule and not another is a fold with no chevron or no hover "
            "(DESIGN.md, the recipe index)"
        )
    assert "settings-fold" in families[0]

    raw = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    markup = re.sub(r"<!--.*?-->", "", raw, flags=re.S)
    bare = 0
    graph_folds = 0
    for attrs in re.findall(r"<details([^>]*)>", markup):
        found = re.search(r'class="([^"]*)"', attrs)
        classes = set(found.group(1).split()) if found else set()
        if "graph-options-fold" in classes:
            graph_folds += 1
            assert "settings-fold" in classes, (
                "a fold in the graph's options panel is the shared "
                "`details.settings-fold` recipe, not a shape of its own"
            )
        if not classes - {"hidden"}:
            bare += 1
    assert bare <= BARE_DISCLOSURES, (
        f"{bare} `<details>` elements in index.html name no family; a folded "
        "group of settings is `details.settings-fold` (DESIGN.md, the recipe "
        "index), and this count may only fall"
    )
    assert graph_folds == 5, (
        "the graph options panel's five sections under View (Show, Filter, "
        "Groups, Display, Physics) are folds of one rank, so "
        "the panel fits its cap with every fold closed (INBOX 1400); see "
        "GRAPH_PLAN.md, 'Decision made, 2026-09-20', "
        "'Decision made, 2026-10-04: a Filter fold' "
        "and 'Decision made, 2026-10-04: a Display fold'"
    )


#: **A grip that scales with `--wb-inv-zoom` carries its own anchor**
#: (INBOX 278). `.wb-sketch-rotate-handle` and `.wb-rotate-handle-stem` are
#: scaled by `1 / k` in 07-whiteboard-misc.css so a grip stays one size to the
#: hand, and that rule deliberately leaves `transform-box` at its `view-box`
#: default, which means the origin has to come from the code that knows the
#: board coordinates. The group selection's grip was added without one and the
#: scale resolved about the view box's origin instead: measured at board
#: (680, 1344) at 0.5x and (170, 336) at 2x for a box whose top centre is
#: (340, 672), which is the owner's "off to the top left or right, or below the
#: top border".
#:
#: The count, rather than the proximity: the group's origin is set in
#: `layoutGroupChrome`, which sits above the element it anchors, so "within N
#: lines of the class" would fail on the code that is correct. One
#: `transform-origin` per grip drawn is the invariant, and a fifth grip added
#: without one breaks this.
GRIP_CLASSES = ("wb-rotate-handle-stem", "wb-sketch-rotate-handle")


def test_a_fold_head_with_a_help_is_full_width_with_its_help_at_the_end() -> None:
    """The owner, 2026-12-13: "these arent 100% width like the others" (the heads
    of Import a document, Import from another app and Web clipper measured 214,
    253 and 164px against 724 for Import markdown at 1440). They had been made
    `fit-content` because the '?' sat right after the words and, on a full-width
    head, covered the head's centre (CI's touch.js at 390). The '?' is drawn over
    the summary's `.fold-help-slot`, so the slot is pushed to the head's end and
    no fold head is ever `fit-content`."""
    slot_rules = []
    for path in CSS:
        for sel, body in _css_rules(path.read_text(encoding="utf-8")):
            if ".fold-help-wrap > details > summary" in sel and "width: fit-content" in body:
                raise AssertionError(f"{path.name}: a fold head is as wide as its words again: {sel}")
            if sel.strip().endswith(".fold-help-slot") and ".fold-help-wrap > details > summary" in sel:
                slot_rules.append((path.name, body))
    assert any("margin-inline-start: auto" in body for _, body in slot_rules), slot_rules
    assert {name for name, _ in slot_rules} >= {"settings-controls-lazy.css", "appearance-panel-lazy.css"}


#: The pane rule (DESIGN.md, "A group of settings folded away"): a pane with this many
#: `.settings-group`s or more folds every one and has a jump row.
FOLD_PANE_MIN_GROUPS = 3
FOLD_EXEMPT_MAX = 5


def _settings_panes() -> dict[str, str]:
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    panes = {}
    for m in re.finditer(r'<section class="settings-section[^"]*" id="(settings-[a-z]+)">(.*?)</section>', html, flags=re.S):
        panes[m.group(1)] = m.group(2)
    return panes


def _top_level_groups(pane: str) -> list[str]:
    """The opening tag of each `.settings-group` that is not inside another one."""
    tags = []
    depth_end = -1
    for m in re.finditer(r"<(div|details)\b[^>]*\bclass=\"[^\"]*\bsettings-group\b[^\"]*\"[^>]*>", pane):
        if m.start() < depth_end:
            continue
        tags.append(m.group(0))
        depth_end = m.end()
        # Groups are not nested in the markup today; a nested one would be counted as a group of its own.
    return tags


def test_a_settings_pane_with_three_groups_folds_every_one() -> None:
    """The owner, 2026-12-13: "why are some sections collapsible and others
    arent". One rule: a pane with three or more groups folds all of them, the
    first open (`data-fold-key`); a group with no heading of its own to fold
    under says why in `data-fold-exempt`, and there are few of those."""
    panes = _settings_panes()
    assert len(panes) >= 17
    exempt = 0
    keys: list[str] = []
    for name, body in panes.items():
        groups = _top_level_groups(body)
        keys += re.findall(r'<details[^>]*data-fold-key="([^"]+)"', body)
        if len(groups) < FOLD_PANE_MIN_GROUPS:
            assert not any(g.startswith("<details") for g in groups) or name == "settings-extras", (
                f"{name} folds {len(groups)} group(s): fewer than {FOLD_PANE_MIN_GROUPS} do not"
            )
            continue
        for tag in groups:
            if "data-fold-exempt=" in tag:
                exempt += 1
                continue
            assert tag.startswith("<details") and "settings-fold" in tag and "data-fold-key=" in tag, (
                f"{name}: a group of a {len(groups)}-group pane does not fold: {tag[:120]}"
            )
        assert re.search(r"<details[^>]*settings-fold[^>]*\sopen>", body), f"{name}: no group is open"
    assert exempt <= FOLD_EXEMPT_MAX, f"{exempt} exempt groups: the rule is one, not a list"
    assert len(keys) == len(set(keys)), "a fold key is used twice"


def _fold_heads(body: str) -> list[tuple[list[str], str]]:
    """Each folding group of a pane, in page order: the selectors a jump tab may aim at it with, and the title in its summary
    (a count chip and a help button are not part of the title)."""
    heads = []
    for m in re.finditer(r'<details\b[^>]*\bclass="[^"]*\bsettings-group\b[^"]*"[^>]*>(?:(?!</details>).)*?<summary[^>]*>.*?</summary>', body, flags=re.S):
        tag = re.match(r"<details[^>]*>", m.group(0)).group(0)
        if "data-fold-exempt=" in tag:
            continue
        key, ident = re.search(r'data-fold-key="([^"]+)"', tag), re.search(r'\bid="([^"]+)"', tag)
        sels = ([f'[data-fold-key="{key.group(1)}"]'] if key else []) + ([f"#{ident.group(1)}"] if ident else [])
        summary = re.search(r"<summary[^>]*>(.*?)</summary>", m.group(0), flags=re.S).group(1)
        summary = re.sub(r'<span class="pop-count".*?</span>|<button.*?</button>', "", summary, flags=re.S)
        heads.append((sels, html_lib.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", summary))).strip()))
    return heads


def test_every_folding_settings_pane_has_a_jump_row() -> None:
    """The owner, 2026-12-13: "why do some settings have quick nav bars at the
    top and others dont?" Every pane the rule above folds has the one
    `.pane-tabs` recipe; it sticks under the pane's dock and a jump stops below both.

    And 2026-12-16 (L-general-569): "the settings quick nav bars dont always match or cover all the titles of
    sections in their page". The row names **every** section title on the pane, in order, in the same words:
    no cap (the row scrolls), no shortened label, no section left out."""
    for name, body in _settings_panes().items():
        groups = _top_level_groups(body)
        navs = re.findall(r'<nav class="tabs-line popup-kinds pane-tabs[^"]*" id="([a-z-]+)"[^>]*>(.*?)</nav>', body, flags=re.S)
        if len(groups) < FOLD_PANE_MIN_GROUPS:
            assert not navs, f"{name} has a jump row but fewer than {FOLD_PANE_MIN_GROUPS} groups"
            continue
        assert len(navs) == 1, f"{name} has {len(navs)} jump rows"
        tabs = re.findall(r"<button[^>]*data-target=(['\"])(.*?)\1[^>]*>(.*?)</button>", navs[0][1], flags=re.S)
        heads = _fold_heads(body)
        assert len(heads) == len([g for g in groups if "data-fold-exempt=" not in g]), f"{name}: a fold head was not read"
        got = []
        for _quote, target, inner in tabs:
            label = html_lib.unescape(re.sub(r"<[^>]+>", "", re.sub(r'<span class="pop-count".*?</span>', "", inner, flags=re.S))).strip()
            got.append((target.replace("'", '"'), label))
        want = [(sels, title) for sels, title in heads]
        assert [label for _t, label in got] == [title for _s, title in want], (
            f"{name}: the jump row says {[label for _t, label in got]}, the sections say {[title for _s, title in want]}"
        )
        for (target, _label), (sels, title) in zip(got, want):
            assert target in sels, f"{name}: the tab for {title!r} aims at {target}, not {sels}"
    #: The rules moved to the Settings lazy sheet (boot CSS budget); what they hold is unchanged.
    css = (ROOT / "frontend" / "css" / "settings-controls-lazy.css").read_text(encoding="utf-8")
    #: The row's own box sticks since 2026-12-22 (the arrows stay with the row), not the row.
    rule = css[css.index("#settings-modal .settings-section > .pane-tabs-bar {") :].split("}", 1)[0]
    assert "position: sticky" in rule and "top: var(--pane-dock-h" in rule and "var(--modal-bg-opaque)" in rule
    assert "scroll-margin-top: calc(var(--pane-stick-h" in css
    panes_js = (ROOT / "frontend" / "js" / "settings-controls-panes.js").read_text(encoding="utf-8")
    assert '"--pane-dock-h"' in panes_js and '"--pane-stick-h"' in panes_js
    #: L-general-569: a fold a script draws gets its tab from the folds on the page, before the row is wired.
    assert panes_js.index("    syncPaneTabs();") < panes_js.index('const tabs = () => [...nav.querySelectorAll("button[data-target]")];', panes_js.index("function ensurePaneTabs"))


def test_every_inverse_scaled_grip_sets_its_own_anchor():
    js = frontend_text("whiteboard.js")
    drawn = sum(js.count(f'"{name}"') for name in GRIP_CLASSES)
    anchored = js.count('.style("transform-origin"')
    assert drawn == 4, (
        f"whiteboard.js draws {drawn} inverse-scaled rotate grips, not the 4 "
        "this lint was measured against (one stem and one knob for a single "
        "shape, one of each for a group selection); count the new one and give "
        "it an anchor before raising this"
    )
    assert anchored >= drawn, (
        f"{drawn} rotate grips are drawn and {anchored} anchors are set: a grip "
        "scaled by `--wb-inv-zoom` with no `transform-origin` is scaled about "
        "the SVG view box's origin and leaves the box it belongs to "
        "(INBOX 278, WHITEBOARD_PLAN)"
    )

    css = "\n".join((ROOT / "frontend" / "css" / name).read_text(encoding="utf-8") for name in ("07-whiteboard-misc.css", "library-lazy.css"))
    rule = css.split(".wb-sketch-rotate-handle,\n.wb-rotate-handle-stem {")[1].split("}")[0]
    assert "scale(var(--wb-inv-zoom))" in rule, (
        "the grip rule this lint guards is gone or renamed; the lint and the "
        "rule move together"
    )
    assert "transform-box" not in rule, (
        "this rule keeps `transform-box` at its `view-box` default on purpose, "
        "because the origin is a pair of board coordinates the drawing code "
        "sets; a `fill-box` here would make those origins mean something else"
    )


#: The canvas grips this recipe covers (DESIGN.md, "A grip you drag on a
#: canvas"). Named rather than discovered by pattern, because the point of the
#: list is that a new grip is added to it deliberately: a grip that nobody
#: thought about is exactly the one that ends up a 4px target at 0.3 zoom, or
#: invisible and still eating the press meant for the line under it.
CANVAS_GRIPS = (
    ".wb-resize-handle",
    ".wb-link-endpoint-handle",
    ".wb-link-bend-handle",
    ".wb-link-waypoint-handle",
    ".wb-link-waypoint-add",
    ".wb-clone-grip",
    ".wb-map-edge-handle",
)


def test_every_canvas_grip_is_one_size_to_the_hand():
    """A grip is a constant size on screen, whatever the board's zoom is.

    The rule and its reason are written out above the rules themselves in
    07-whiteboard-misc.css, after a link's bend grip was measured at 24px
    across at 2x against the 12px it is at 1x. This is that paragraph as a
    lint, so the next grip added is measured against it rather than after it.
    """
    css = "\n".join((ROOT / "frontend" / "css" / name).read_text(encoding="utf-8") for name in ("07-whiteboard-misc.css", "library-lazy.css"))
    missing = [
        grip for grip in CANVAS_GRIPS
        if "scale(var(--wb-inv-zoom))" not in _rules_for(css, grip)
    ]
    assert missing == [], (
        "these canvas grips scale with the board instead of staying one size "
        "to the hand: " + ", ".join(missing)
    )


def test_a_grip_that_is_invisible_does_not_take_the_pointer():
    """An invisible grip with `pointer-events: auto` swallows the press meant
    for whatever is under it. It has happened twice on the map alone: the
    mid-line `+` in front of a line's hit stroke (it forwards the gesture now),
    and the waypoint grip on the same point as that `+`. So a grip that is
    drawn at `opacity: 0` declares `pointer-events: none` in the same rule, and
    opts back in only where it is revealed.

    A rule inside `@starting-style` is not a drawn state: it is where a fade
    in begins for a grip that has just been revealed (the card grips are
    `display: none` at rest, `tests/test_board_pan_layers.py`), and that grip
    is revealed, so it takes the pointer on purpose. Those blocks are left out
    of the read rather than given a `pointer-events` that would never apply."""
    css = "\n".join((ROOT / "frontend" / "css" / name).read_text(encoding="utf-8") for name in ("07-whiteboard-misc.css", "library-lazy.css"))
    css = re.sub(r"@starting-style\s*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}", "", css)
    offenders = []
    for grip in CANVAS_GRIPS:
        for rule in _rule_bodies(css, grip):
            if re.search(r"opacity:\s*0\s*;", rule) and "pointer-events: none" not in rule:
                offenders.append(grip)
    assert offenders == [], (
        "these grips are drawn invisible and still take the pointer: "
        + ", ".join(sorted(set(offenders)))
    )


def _rule_bodies(css: str, selector: str) -> list[str]:
    """Every rule body whose selector list names this class exactly.

    Comments are stripped first, and that is not tidiness: this stylesheet
    explains itself at length, and a comment that mentions a `{` (or sits
    between two selectors in one list, as the grip rule's own does) makes a
    brace-counting parse read the file as a different file.
    """
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    bodies = []
    for match in re.finditer(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", css):
        selectors = [part.strip() for part in match.group(1).split(",")]
        if any(part.split(":")[0].split(" ")[-1] == selector for part in selectors):
            bodies.append(match.group(2))
    return bodies


def _rules_for(css: str, selector: str) -> str:
    return "\n".join(_rule_bodies(css, selector))


def test_the_boards_menu_bar_gets_its_roles_and_its_keyboard_from_one_place() -> None:
    """A `role="menu"` with no `role="menuitem"` in it is an empty menu.

    The board's menus are written in index.html rather than built by
    `kebabMenu`, and that is deliberate: their rows are not all commands (the
    View menu holds a colour input, a grid select and four switches, which a
    command list cannot carry). The cost of writing a menu in markup is that
    its ARIA is written 76 times or not at all, and it was not at all:
    measured on the branch head with `scratchpad/ui-sweeps/wbtopbar.js`, all
    five top-bar menus opened with `role="menu"` and nought `role="menuitem"`
    in them, and ArrowDown moved no focus in any of them.

    So the roles come from one function at boot and the keyboard from the same
    one every other menu in the app uses. This is the ratchet on both: a menu
    added to this bar next year is stamped and wired by the same loop, and a
    role hand-written into the markup would be the drift that starts the next
    one.
    """
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    board = frontend_text("whiteboard.js")
    app = app_js_text()

    menus = re.findall(r'<div id="(wb-[a-z-]+-menu)" class="wb-board-menu', html)
    assert len(menus) >= 5, (
        f"only {len(menus)} `.wb-board-menu` in the markup; the bar's five "
        "menus and the context bar's are the shape this ratchet counts"
    )
    assert 'role="menuitem"' not in html, (
        "a menu row carries a hand-written role in index.html; the roles come "
        "from wbStampMenuRoles so one place decides (DESIGN.md, the recipe index)"
    )
    assert "function wbStampMenuRoles(" in board, "wbStampMenuRoles is gone"
    for shape in ('".wb-menu-item"', '".wb-menu-section"'):
        assert shape in board, f"wbStampMenuRoles no longer stamps {shape}"
    assert "wbStampMenuRoles(menu)" in board and "wireMenuKeyboard(menu, toggle)" in board, (
        "the board's menus are not stamped and wired from the one loop over "
        "`.wb-board-menu-wrap`, so a menu added to the bar gets neither"
    )
    assert '> [role="group"] > [role="menuitem"]' in app, (
        "wireMenuKeyboard no longer looks inside a `role=\"group\"`, so every "
        "menu written in markup loses its arrow keys silently"
    )


def test_a_notice_is_the_recipe_and_not_a_second_private_box() -> None:
    """DESIGN.md's recipe index, added 2026-09-21 with CHAT_PLAN Phase 1's
    low-support line.

    The app had exactly one "something worth knowing about what is on screen"
    box, `.reindex-stale`, built inline with its own border, padding, radius
    and ground. When a second surface needed the same thing there was nothing
    to reuse, which is how a third and a fourth get drawn by hand and the
    owner's "all the ui issues happen when new features are added" happens
    again.

    So: the recipe exists, it has exactly two tones, and nothing redraws it.
    """
    css = "\n".join(path.read_text(encoding="utf-8") for path in CSS)
    rule = re.search(r"\n\.notice \{(.*?)\n\}", css, re.S)
    assert rule, ".notice has no rule; DESIGN.md's recipe index names it"
    body = rule.group(1)
    for declaration in ("border-radius: var(--radius-md)", "background: var(--surface-2)"):
        assert declaration in body, f".notice must carry `{declaration}`"
    warn = re.search(r"\n\.notice-warn > \.ph \{(.*?)\n\}", css, re.S)
    assert warn and "color: var(--warn);" in warn.group(1), "the warn tone is the icon's colour"
    assert not re.search(r"\n\.notice-warn \{", css), (
        "`.notice-warn` colours its icon, never the box: a warning band or edge over an answer reads as a failed "
        "answer, and it is not one"
    )
    #: A third tone would need a rule for when to use it, and DESIGN.md has
    #: none. The index says two.
    tones = set(re.findall(r"\n\.notice-([a-z]+)(?: > \.ph)? \{", css))
    assert tones == {"warn"}, f"two tones and no more; found {sorted(tones)}"

    #: And the box that used to be a class of one now uses it. This is what
    #: keeps the recipe honest: a recipe with one caller is a private box with
    #: a general name.
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert re.search(r'id="reindex-stale"[^>]*class="[^"]*\bnotice\b', html), (
        "`#reindex-stale` was the app's only notice-shaped box and must be "
        "drawn by the recipe, not beside it"
    )
    stale = re.search(r"\n\.reindex-stale:not\(\.hidden\) \{(.*?)\n\}", css, re.S)
    assert stale, ".reindex-stale has no rule"
    for gone in ("border:", "border-radius:", "background:"):
        assert gone not in stale.group(1), (
            f"`.reindex-stale` still sets `{gone}` itself; the recipe draws it now"
        )


def test_an_embedded_board_is_the_one_preview_renderer_and_leaves_a_tombstone() -> None:
    """A board inside a note is drawn once, and never disappears silently.

    INBOX 309 put another of this app's surfaces inside somebody's text, which
    is the third place a board's miniature is drawn (the Library card and the
    dashboard row are the other two). MINDMAP_PLAN §5 item 12 already says why
    that has to go through one renderer: "the app's recurring failure is the
    same object drawn five ways", and the two that existed had already drifted
    into one with edges and labels and one without.

    The second half is the decision recorded in DOCUMENTS_PLAN's "Decisions
    made": a board deleted after somebody put it in a note takes a paragraph
    of that note with it, and a card that renders as nothing teaches the
    reader that the note was always like that. So the reference carries the
    board's title, and a reference that resolves to nothing draws a tombstone
    saying what was there.
    """
    app = app_js_text()
    editor = frontend_text("editor.js")
    css = "\n".join(path.read_text(encoding="utf-8") for path in CSS)

    assert "function boardEmbedElement(" in app and "function boardEmbedFill(" in app, (
        "the board object's card is no longer built in one place"
    )
    # The picture comes from the shared renderer, not from a second SVG builder
    # hand-written for notes.
    fill = app.split("function boardEmbedFill(", 1)[1].split("\nfunction ", 1)[0]
    assert 'mapPreview(board, { size: "card" })' in fill, (
        "the note's board object draws its own miniature instead of calling "
        "mapPreview: DESIGN.md's recipe index says there is one preview renderer"
    )
    assert "createElementNS" not in fill, (
        "the note's board object builds SVG of its own; the picture is "
        "mapPreview's, and a second builder is how the two came to disagree"
    )
    assert "board-embed-gone" in fill and "board-embed-gone" in css, (
        "the tombstone is gone: a deleted board would take the note's "
        "paragraph with it and say nothing (DOCUMENTS_PLAN, decisions made)"
    )
    # One spelling of the reference, shared by both doorways.
    assert "function boardEmbedMarkdown(" in app, "the reference is no longer written in one place"
    assert app.count("`![[${isMap ? \"map\" : \"board\"}:") == 1, (
        "the board reference is spelled in more than one place; the \"/\" menu "
        "and the board's own \"Add to a note\" both go through boardEmbedMarkdown"
    )
    assert "boardEmbedMarkdown(" in editor and "boardEmbedMarkdown(" in app, (
        "a doorway writes its own form of the reference"
    )
    # The whole card is the control, not a link beside a picture.
    assert ".board-embed-open" in css, "the board object's button has no rules of its own"


def test_every_status_bar_control_has_a_way_in_on_a_phone() -> None:
    """Below 600 the status bar is not on screen (INBOX 392, UI_MODERNISATION_PLAN
    Phase 11 item 12): `dockPhoneStatus` moves Back, Undo and the AI dot into
    the header and every other control is a row of the header's menu
    (`PHONE_STATUS_ROWS`). A control added to the bar later with neither would
    exist on a desktop and not on a phone, which Phase 11's decision forbids
    ("nothing is hidden that the desktop has"). The notes count and the
    palette hint, hidden below 720 by the bar's own band, and the clock, a
    desktop opt-in, are the named exceptions. The bar's ⋯ holds nothing of its
    own (L-ui-modernisation-6975): its rows are the bar's buttons, each checked
    here by its own id."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    app = app_js_text()
    footer = re.search(r'<footer[^>]*id="status-bar".*?</footer>', html, flags=re.S)
    assert footer, "the status bar is gone from index.html"
    ids = set(re.findall(r'<button[^>]*\bid="([^"]+)"', footer.group(0)))
    rows = re.search(r"const PHONE_STATUS_ROWS = \[(.*?)\];", app, flags=re.S)
    assert rows, "PHONE_STATUS_ROWS is gone from app.js"
    in_menu = set(re.findall(r'id: "([^"]+)"', rows.group(1)))
    docker = app.split("function dockPhoneStatus", 1)[1][:2000]
    for name in ("status-back", "status-undo", "status-find", "ai-status"):
        assert f'$("{name}")' in docker, f"{name} is no longer moved into the phone header"
    moved = {"status-back", "status-undo", "ai-status"}
    exceptions = {"status-notes", "status-command", "status-clock"}
    assert 'bar.querySelectorAll(`[data-tuck="${group}"]`)' in app, "the bar's ⋯ draws rows that are no button of the bar"
    ids -= {"status-more"}
    # The transient ones bring the bar itself back while they show. The list is
    # `watchStatusBarIdle`'s (a class on the root, which replaced a root-anchored
    # `:has()` that made every DOM write re-match the page: OPEN 813).
    watcher = app.split("function watchStatusBarIdle", 1)[1][:600]
    transient = {name for name in ids if f"#{name}" in watcher}
    assert "status-task" in transient, "a running job no longer brings the phone's status bar back"
    # The agent's runs do not (INBOX 430, the owner: "hide the agent-runs bar
    # on phones and fold its count into More"): their count is More's badge
    # and their way in is More's "Agent activity" row.
    assert "status-activity" not in transient, "the agent's runs bring the phone's status bar back again"
    # Four are rows of the tab bar's More sheet already, which is their way in.
    more = app.split("function openPhoneMoreSheet", 1)[1][:5000]
    in_more = {"status-reminders", "status-agent", "status-guide", "status-activity"}
    assert '"Agent activity"' in more and '$("status-activity")?.click()' in more, (
        "More no longer holds the agent's runs, their only way in on a phone"
    )
    #: Reminders is a tab on the bar or, moved behind it, a row of More: either way in on a phone.
    assert "for (const tab of tabBarOrder.behind())" in more, "More no longer lists the tabs the bar does not hold"
    for word in ("Ask the agent", "Guide"):
        assert f'"{word}"' in more, f"'{word}' left the More sheet; give its status control a header row"
    missing = sorted(ids - in_menu - moved - exceptions - transient - in_more)
    assert not missing, (
        f"status-bar controls with no way in on a phone: {missing}; add each to "
        "PHONE_STATUS_ROWS (app.js), which makes it a row of the header menu"
    )
    responsive = sheets(*FORMER_10)
    assert "--status-bar-h: 0px" in responsive, (
        "the phone band no longer takes the status bar's height back"
    )


def test_a_menu_behind_a_button_is_an_action_sheet_on_a_phone() -> None:
    """DESIGN.md, "A menu behind a button": below 600 both ⋯ builders open the
    sheet recipe through `openKebabSheet` (INBOX 392: "a bottom sheet instead
    of a popover"). A third builder, or one of these two losing the branch,
    would put a popover back on a phone for that one menu."""
    app = app_js_text()
    for builder in ("function kebabMenu(", "function entryOverflowMenu("):
        body = app.split(builder, 1)[1][:3000]
        assert "PHONE_ACTION_SHEET" in body and "openKebabSheet(" in body, (
            f"{builder.split('(')[0][9:]} no longer opens as an action sheet below 600"
        )
    sheet = app.split("function openKebabSheet(", 1)[1][:2500]
    assert "openSheet(" in sheet and "has-submenu" in sheet, (
        "openKebabSheet no longer uses the sheet recipe, or closes on a group's own row"
    )


def test_a_coarse_pointer_gets_the_touch_floor_at_every_width() -> None:
    """DESIGN.md, "Hit targets": the 44px floor follows the pointer, not only
    the width (INBOX 392). Measured with a touch context at 1024x768 before:
    search boxes, sub-tabs and dock buttons at 36px and the status bar's items
    at 28, because every floor was written for `max-width: 819.98px` and an
    iPad in landscape is 1024. The `:root` token and the dock's own floor are
    the two a regression would lose first. The token is 44px at every text size
    (tests/test_target_min_small_1111.py)."""
    touch_query = "@media (max-width: 819.98px), (pointer: coarse)"
    shell = "\n".join((ROOT / "frontend" / "css" / name).read_text(encoding="utf-8") for name in ("07-whiteboard-misc.css", "library-lazy.css"))
    token = re.search(r"@media[^{\n]*\{\s*:root\s*\{\s*--target-min:\s*44px;", shell)
    assert token and token.group(0).startswith(touch_query), (
        "the 44px --target-min is no longer declared for a coarse pointer at every width"
    )
    dock = re.search(r"@media[^{\n]*\{\s*\.dock button,", shell)
    assert dock and dock.group(0).startswith(touch_query), (
        "the dock's 44px floor is width-only again; a finger at 1024 gets 36px controls"
    )


def test_every_icon_only_button_meets_the_touch_floor() -> None:
    """The icon-only floor, app-wide (uipolish-0924 item 3, OPEN.md 0.3.3).

    A button with an icon and no words is only recognisable in a browser (its
    words are an aria-label, its markup an `<i>` beside text nodes a selector
    cannot see), so the measurement is `scratchpad/ui-sweeps/iconfloor.js`,
    in `gate.sh --sweeps`: every icon-only button on every tab, a document, a
    board and Settings, in a touch context, none under 44px (296 measured at
    1024, 106 at 390, 0 under). What this holds statically is that the sweep
    stays in the gate, and the one it found: the toast's close, a bare
    `button` that no class floor reached (20x20 before)."""
    gate = (ROOT / "scripts" / "gate.sh").read_text(encoding="utf-8")
    sweeps = re.search(r"for s in ([^;]+); do step \"sweep-\$s\"", gate)
    assert sweeps and "iconfloor" in sweeps.group(1).split(), "iconfloor.js left the --sweeps list"
    css = (ROOT / "frontend" / "css" / "02-chat-graph.css").read_text(encoding="utf-8")
    block = re.search(
        r"@media \(max-width: 819\.98px\), \(pointer: coarse\) \{\s*\.toast-close \{([^}]*)\}", css
    )
    assert block, "the toast's close lost its touch floor"
    assert "min-width: var(--target-min)" in block.group(1)
    assert "min-height: var(--target-min)" in block.group(1)


def test_code_diagnostics_are_drawn_in_the_apps_ink() -> None:
    """A syntax error in a code document is the recipe DESIGN.md names (INBOX
    392): CodeMirror's linter and completion list, restyled in `docCmTheme`
    onto the app's tokens. The library's own lint and completion styles are
    fixed colours (#d11, a red SVG squiggle, white on #17c), right on a white
    page and wrong on the dark one; the underline is the prose findings'
    shape so an error in code and a misspelling in prose are one idea."""
    #: documents.js (the theme) and documents-code.js (docCodeTools, split
    #: out of documents.js on 2026-09-24), joined.
    docs = "\n".join(
        (ROOT / "frontend" / "js" / name).read_text(encoding="utf-8")
        for name in ("documents.js", "documents-prose-check.js", "documents-complete.js", "documents-suggest-panel.js", "documents-commands.js", "documents-templates.js", "documents-cm-load.js", "documents-find-panel.js", "documents-tablemenu.js", "documents-preview.js", "documents-edit-keys.js", "documents-richpaste.js", "documents-block-ids.js", "documents-links-panels.js", "documents-save.js", "documents-code.js", "documents-code-check.js", "documents-code-css.js", "documents-code-emmet.js", "documents-code-tools.js", "documents-code-debug.js", "documents-code-run.js", "documents-cm.js", "documents-cm-theme.js", "documents-cm-theme-rules.js")
    )
    theme = docs.split("function docCmChromeRules() {", 1)[1]
    for selector in (
        '".cm-lintRange-error"',
        '".cm-lint-marker-error"',
        '".cm-diagnostic-error"',
        '".cm-tooltip-autocomplete ul li[aria-selected]"',
    ):
        assert selector in theme, f"docCmTheme no longer restyles {selector}"
    # The lint block of the theme, from its heading to the next one, with
    # its comments taken out: the comments name the library's own colours on
    # purpose, to say why they are restated.
    lint = theme.split("a code file's diagnostics and completions", 1)[1].split("--- Live preview", 1)[0]
    code = "\n".join(line for line in lint.splitlines() if not line.strip().startswith("//"))
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", code), (
        "a hex colour in the code diagnostics' theme: use the app's tokens"
    )
    assert 'backgroundImage: "none"' in code, (
        "the library's baked-in red squiggle is back under the app's own underline"
    )
    # The tools are for code only, and Plain turns them off.
    tools = docs.split("function docCodeTools(CM) {", 1)[1].split("\n}\n", 1)[0]
    assert "type.previewable" in tools and 'docView === "plain"' in tools, (
        "the code tools no longer stand down for prose and for Plain"
    )
    # Never by running the file.
    region = docs.split("// Code documents as a code editor", 1)[1].split("function docCmExtensions(CM)", 1)[0]
    region = "\n".join(line for line in region.splitlines() if not line.strip().startswith("//"))
    assert "new Function" not in region and "eval(" not in region, (
        "a code check that executes the file: the CSP forbids it and it is not a check"
    )


def test_an_icon_picker_keeps_its_name_and_hides_its_word_by_clipping() -> None:
    """The note strip's colour pickers are icons with a caret (the owner, at
    the 1184px desktop window: "Preview" wrapped alone onto a second row).
    The word leaves the row but not the accessibility tree: it is clipped,
    never `display: none`, and the opener's name is the select's own
    aria-label. The worded buttons follow the same rule where they go
    icon-only."""
    app = app_js_text()
    enhance = app.split("function enhanceSelect(select) {", 1)[1].split("\nfunction ", 1)[0]
    assert "select.dataset.selectIcon" in enhance and "select-opener-icon" in enhance, (
        "enhanceSelect no longer draws the icon face data-select-icon asks for"
    )
    css = "\n".join(p.read_text(encoding="utf-8") for p in CSS)
    for selector in (".select-opener-icon .select-value {", ".note-toolbar .toolbar-word {"):
        assert selector in css, f"{selector} has no rule"
        body = css.split(selector, 1)[1].split("}", 1)[0]
        assert "clip-path" in body and "display: none" not in body, (
            f"{selector} must clip the word, not remove it: it is the control's name"
        )
    page = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    #: To the strip's own end: it sits under the text since L-ui-modernisation-39.
    bar = page.split('id="note-toolbar"', 1)[1].split("</div>", 1)[0]
    assert bar.count('data-select-icon="') == 2, "the note strip's colour pickers are words again"
    for select in re.findall(r"<select[^>]*data-select-icon[^>]*>", bar):
        assert "aria-label=" in select and "title=" in select, (
            "an icon picker needs an aria-label (its name) and a title (its hover text)"
        )


#: **The segmented-control radius table** (DESIGN.md, "Segmented controls";
#: OPEN.md's App wide row). Measured 2026-09-21 and again 2026-09-23: five
#: track radii in the app and none of them written down, so each new toggle
#: picked one. The table names them, and this holds every rule that rounds a
#: track to one of its rows, so a sixth cannot appear by a new rule reaching
#: for whatever token was nearest. The value maps to the one context it is
#: allowed in (None: anywhere).
SEG_TRACK_RADII = {
    "var(--radius-choice)": None,  # a choice control
    "var(--radius-strip)": None,  # a sub-tab strip
    "var(--radius-pill)": ".chat-dock-controls",  # the chat dock's Ask or Agent track
    "var(--radius-md)": ".dock",  # in a bar the control takes the bar's corner
    "0": ".doc-sidebar-tabs",  # a full-bleed strip
}


def _seg_track_names() -> set[str]:
    names = {
        ".seg",
        ".seg-compact",
        ".segmented-control",
        ".notes-subtabs",
        ".library-subtabs",
        ".doc-sidebar-tabs",
        ".ocr-rail-switch",
    }
    page = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    for tag in re.findall(r"<[a-z]+\s[^>]*>", page):
        classes = re.search(r'class="([^"]*)"', tag)
        ident = re.search(r'\sid="([^"]+)"', tag)
        if (
            classes
            and ident
            and re.search(r"(?<![\w-])(seg|segmented-control)(?![\w-])", classes.group(1))
        ):
            names.add("#" + ident.group(1))
    return names


#: INBOX 665 (the owner: "i dont really like these multi pill elements exept
#: in some small cases like the little view mode 2 pill ones"). A `.seg` well
#: of four or more choices written in index.html, each with where its
#: conversion is placed (archive/agent-remaining/seg665-1006.md). The list may only
#: shrink: a new well of four is a `<select>` or previews (DESIGN.md).
SEG_OF_FOUR_PLACED: dict[str, str] = {
    #: Empty since libr-1011 (ledger row 1234): the Attach picker's five sources
    #: were the one well of four that stayed (INBOX 670); INBOX 715 ("i dont
    #: like pills like that in popups") is later, and they are a
    #: `.tabs-line.popup-kinds` strip carrying their counts now.
    #: Improve writing's four modes: the owner's brief of 2026-12-22 asks for this
    #: strip as the app's shared one ("is that tab pill in the popup consistent in
    #: design with the rest of the app??"), a setting for Start rather than a kind.
    "improve-modes": "under Improve writing's head, spanning the dialog",
}


class _SegWells(HTMLParser):
    """Every `.seg` / `.segmented-control` in the page with its option count."""

    def __init__(self) -> None:
        super().__init__()
        self.depth = 0
        self.open: list[list] = []
        self.found: dict[str, int] = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "input":
            if a.get("type") == "radio" and self.open:
                self.open[-1][2] += 1
            return
        if tag in ("br", "img", "meta", "link"):
            return
        self.depth += 1
        classes = (a.get("class") or "").split()
        if tag == "div" and ("seg" in classes or "segmented-control" in classes) and "tabs-line" not in classes:
            self.open.append([self.depth, a.get("id") or ".".join(classes), 0])
        elif tag == "button" and self.open and self.depth == self.open[-1][0] + 1:
            self.open[-1][2] += 1

    def handle_endtag(self, tag):
        if tag in ("input", "br", "img", "meta", "link"):
            return
        if self.open and self.open[-1][0] == self.depth:
            _, name, count = self.open.pop()
            self.found[name] = count
        self.depth -= 1


def test_a_pill_well_holds_two_or_three_choices() -> None:
    """DESIGN.md's `.seg` row (INBOX 665): a well is for two or three short
    choices always in view. Measured before by `scratchpad/seg665_inventory.py`:
    25 wells in the page, four of them four or five wide, plus the map topic
    bar's eight selects drawn as wells of three to thirteen. The two the owner
    named among the threes (Questions' state, AI skills' kinds) are selects."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    html = re.sub(r"<!--.*?-->", "", html, flags=re.S)
    wells = _SegWells()
    wells.feed(html)
    wide = {name for name, count in wells.found.items() if count >= 4}
    assert wide <= set(SEG_OF_FOUR_PLACED), f"a new pill well of four or more: {sorted(wide - set(SEG_OF_FOUR_PLACED))}"
    for name in ("questions-state", "skills-kind", "font-seg", "density-seg", "graph-layout"):
        assert name not in wells.found, f"#{name} is a select (INBOX 665, 670), not a well"
        assert f'<select id="{name}"' in html


def test_font_and_density_are_lists_that_keep_their_handlers() -> None:
    """INBOX 670: Settings, Appearance, Font and Density were wells of four.
    Each is a `<select>` (ids kept) that writes the same setting as before,
    and `renderAppearance` sets the list from the stored value."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    font = html[html.index('<select id="font-seg"') :]
    font = font[: font.index("</select>")]
    assert re.findall(r'value="(\w+)"', font) == ["system", "serif", "literata", "mono", "arial", "readable", "lexend", "opendyslexic"]
    density = html[html.index('<select id="density-seg"') :]
    density = density[: density.index("</select>")]
    assert re.findall(r'value="(\w+)"', density) == ["auto", "comfortable", "compact", "spacious"]
    js = with_pieces("settings.js")
    assert 'wire("font-seg").addEventListener("change"' in js and 'prefs.set("font", e.target.value)' in js
    assert 'wire("density-seg").addEventListener("change"' in js
    assert '$("font-seg").value = appearancePref("font")' in js
    assert '$("density-seg").value = prefs.get("density", null) || "auto"' in js
    assert "#font-seg button" not in js and "#density-seg button" not in js


def test_the_suggestions_inbox_kinds_are_a_list_with_counts() -> None:
    """INBOX 670: the inbox's four kinds, each carrying a count, were a
    `.seg` well (the shape INBOX 665 took away from Questions). One select,
    `#inbox-kind`, its rows "Links (3)"; the arrows of the list replace the
    tabs' own, and the panes follow the value."""
    js = _js_scope.unwrapped((ROOT / "frontend" / "js" / "suggestions-inbox.js").read_text(encoding="utf-8"))
    assert 'document.createElement("select")' in js and 'kind.id = "inbox-kind"' in js
    assert "inbox-seg" not in js and 'className = "seg' not in js and '"tablist"' not in js
    assert 'kind.addEventListener("change"' in js and "inboxShow(kind.value)" in js
    assert "option.dataset.label" in js, "the counts ride on the select's rows"
    css = "\n".join(p.read_text(encoding="utf-8") for p in CSS)
    assert ".inbox-seg" not in css
    reveal = (ROOT / "frontend" / "js" / "reveal-targets.js").read_text(encoding="utf-8")
    assert "#inbox-tab-" not in reveal


def test_a_visual_choice_is_a_row_of_previews() -> None:
    """DESIGN.md "A visual choice in a popup" (INBOX 665). Measured before
    with `seg665-probe.js` at 1440 on a themed map: the Shape door 333px with
    Box and Fill wrapping to 103px rows, the Text door's icons to three lines.
    After: every row 32px, one line, the door 155px. The rows are previews in
    one label column, the follow choice a trailing reset, never a well."""
    wm = frontend_text("whiteboard-map.js")
    assert "wbMapChoiceRow" not in wm and "wb-map-choices" not in wm
    assert '"seg wb-map-theme-scope"' not in wm
    for name in ("function wbMapPickRow(", "function wbMapSizeStepper(", "function wbMapMarkerGlyph("):
        assert name in wm
    seg = wm[wm.index("function wbMapMarkerSeg(") :]
    seg = seg[: seg.index("\n}\n")]
    assert 'className = "seg"' not in seg and '"wb-map-picks"' in seg
    css = "\n".join(p.read_text(encoding="utf-8") for p in CSS)
    picks = css[css.index(".wb-map-picks {") :]
    assert "flex-wrap: nowrap;" in picks[: picks.index("}")]
    assert "grid-template-columns: 5rem minmax(0, 1fr);" in css


def test_a_segmented_track_is_rounded_by_the_table() -> None:
    names = _seg_track_names()
    offenders = []
    for path in CSS:
        for selector, body in _rules(path.read_text(encoding="utf-8")):
            radius = re.search(r"(?<![\w-])border-radius\s*:\s*([^;]+)", body)
            if not radius or selector.startswith("@"):
                continue
            value = " ".join(radius.group(1).replace("!important", "").split())
            for part in selector.split(","):
                part = " ".join(part.split())
                #: The last compound is the element the rule rounds: `.seg
                #: button` rounds a segment, which is not what this table is
                #: about, and `.dock .seg` rounds a track.
                last = re.split(r"\s*[\s>+~]\s*", part)[-1]
                #: `.seg::before` is a box drawn inside the track (the
                #: selection indicator, INBOX 459 (2)), rounded like the
                #: segment it sits on; it is not the track.
                if "::" in last:
                    continue
                if not set(re.findall(r"[.#][\w-]+", last)) & names:
                    continue
                if value not in SEG_TRACK_RADII:
                    offenders.append(f"{path.name}: {part} -> {value}")
                    continue
                scope = SEG_TRACK_RADII[value]
                if scope and scope not in part:
                    offenders.append(f"{path.name}: {part} -> {value} (only under {scope})")
    assert not offenders, (
        "a segmented track rounded off the table (DESIGN.md, 'Segmented controls'):\n  "
        + "\n  ".join(offenders)
    )


#: **Where a control may still be a capsule** (DESIGN.md, "Pills are rare, and
#: never dashed"; INBOX 394 h). Every other rule that rounds a control to
#: `--radius-pill` fails `test_a_control_is_a_pill_only_where_named`. The key
#: is the selector as it is written, the value is why it earns the shape.
PILL_CONTROLS = {
    ".icon-btn": "a round icon button is a circle, not a pill",
    ".att-chip-pill": "the staged attachment chip, one quiet line (INBOX 1476, the owner: very clean and dynamic)",
    ".wb-tool-group button": "the board's round tool buttons, a square box (L-ui-modernisation-228)",
    ".lightbox-close": "a round button over a photo",
    ".lightbox-nav": "a round button over a photo",
    ".chat-jump-latest": "floats over the thread, the floating-action shape",
    ".dock-fab": "the floating action button",
    ".chat-dock-controls .seg": "Ask or Agent, one track with one sliding pill (the owner, 2026-12-22)",
    ".chat-dock-controls .seg>button": "the halves of that track",
    ".chat-context-pill": "the context meter in the chat composer's row",
    ".minimised-pill": "a minimised panel's pill (INBOX 1475, the owner's reference: a rounded pill with the glyph, the name and an x)",
    ".minimised-pill-x": "the round x inside that pill",
    ".entry-meta>.chip.suggested-tag>.suggested-tag-dismiss": "the round x inside a suggested tag, as in a minimised pill",
    ".doc-suggest-list-inline>.doc-suggest-item": "inline spelling candidates are quiet pills, the owner's decision (INBOX 549)",
    "#notif-btn.has-unread::after": "an unread dot",
    ".notif-unread-chip": "a count badge",
    ".selection-bar button": "a floating bar over a canvas",
    ".wb-context button": "the board's floating context bar",
    ".wb-map-strip>button.icon-only": "a round icon button in the map's floating strip",
    '.wb-map-node[data-shape="pill"]': "a node shape the person picked",
    "#entry-list .link-connection>.menu-wrap>button": "the round kebab inside a connection",
    ".entry-links>button.ghost.entry-links-more": "one more link pill in the row of link pills (INBOX 592)",
    ".stepper>.stepper-btn": "a round minus or plus inside the stepper's pill (DESIGN.md 'Stepper')",
    "body .chip.item-label": "the status label: a tinted pill without an edge, the owner's decision (INBOX 553 (c))",
    ".entry-meta .chip.item-label": "the status label on a note line, the same pill (INBOX 553 (c))",
}

_PILL_CONTROL = re.compile(
    r"(?<![\w-])(button|summary|select)(?![\w-])"
    r"|chip|pill|btn|toggle|\.seg(?![\w-])|-close|-nav\b|jump|fab|suggest|starter"
)


def test_a_control_is_a_pill_only_where_named() -> None:
    offenders = []
    for path in CSS:
        for selector, body in _rules(path.read_text(encoding="utf-8")):
            radius = re.search(r"(?<![\w-])border-radius\s*:\s*([^;]+)", body)
            if not radius or not re.search(r"radius-pill|\b9{3,}px", radius.group(1)):
                continue
            for part in selector.split(","):
                part = " ".join(part.split())
                last = re.split(r"\s*[\s>+~]\s*", part)[-1]
                if not _PILL_CONTROL.search(last):
                    continue
                if re.sub(r"\s*>\s*", ">", part) not in PILL_CONTROLS:
                    offenders.append(f"{path.name}: {part}")
    assert not offenders, (
        "a control drawn as a capsule outside PILL_CONTROLS (DESIGN.md, 'Pills are "
        "rare'): use --radius-md for a button or a navigation row, --radius-sm for a "
        "label, or add it with its reason:\n  " + "\n  ".join(offenders)
    )


def test_no_control_marks_itself_with_a_dashed_edge() -> None:
    """A dashed edge is an empty slot; the dashboard's skill pills wore one to
    say "this runs something", which read as a drop zone (INBOX 394 h)."""
    css = "\n".join(p.read_text(encoding="utf-8") for p in CSS)
    for selector, body in _rules(css):
        if ".quick-link" in selector:
            assert "dashed" not in body, f"{selector} is dashed again"


def test_a_template_preview_is_the_page_the_row_would_make() -> None:
    """DESIGN.md's recipe for a dialog of choices that each make something:
    the preview is drawn by the function that creates the thing, so it cannot
    describe a template differently from what it is, and it is inert and
    hidden from a screen reader, which has each row's own hint."""
    docs = documents_text()
    body = _function_body(docs, "showDocTemplatePreview")
    assert "docTemplateFill(template)" in body and "renderMarkdown(" in body
    page = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    pane = re.search(r'<div id="doc-template-preview"[^>]*>', page)
    assert pane and 'aria-hidden="true"' in pane.group(0) and "inert" in pane.group(0)


def test_the_table_s_two_named_radii_are_tokens() -> None:
    tokens = (ROOT / "frontend" / "css" / "00-tokens-shell.css").read_text(encoding="utf-8")
    assert "--radius-choice:" in tokens and "--radius-strip:" in tokens
    design = design_text()
    assert "--radius-choice" in design and "--radius-strip" in design



def test_a_search_and_read_pane_is_one_field_one_list_and_one_scroller() -> None:
    """DESIGN.md's recipe index, the row for a side pane that searches and
    reads (the chat tab's Web panel).

    The owner, 2026-09-24: "the web browser sidebar needs a major improved
    modern and professional redesign". Measured before
    (`scratchpad/ui-sweeps/webpanel.js`): four boxed controls above the
    results in two heights and two radii, the engine's state as a chip with a
    worded Stop on its own row, and the page text in a bordered box that
    scrolled inside a column that scrolled too. Each of those is the kind of
    thing the next change puts back one piece at a time, so each is held here:

    - the head is a `.panel-head` whose one fact is the engine dot, carrying
      its words as a title and an accessible name, never a chip;
    - the field is one well holding the glyph, the input and at most Stop,
      which starts hidden (Enter searches; there is no Search button);
    - the reader text draws no box and does not scroll: the reader is the
      pane's one scroller.
    """
    page = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    start = page.index('<aside id="web-panel"')
    panel = page[start : page.index("</aside>", start)]

    head = re.search(r'<h3 class="panel-head web-panel-head">(.*?)</h3>', panel, re.S)
    assert head, "the Web panel's head left the `h3.panel-head` recipe"
    assert 'class="chip' not in head.group(1), "the engine state is a dot, not a chip"
    dot = re.search(r'<span id="web-engine-dot"[^>]*>', head.group(1))
    assert dot and 'role="img"' in dot.group(0) and "aria-label=" in dot.group(0) and "title=" in dot.group(0), (
        "the engine dot carries its words as a title and an accessible name: colour is never the only signal"
    )

    field = re.search(r'<div class="search-field web-search-field"[^>]*>(.*?)</div>', panel, re.S)
    assert field, "the search field is one `.web-search-field` well"
    buttons = re.findall(r"<button\b[^>]*>", field.group(1))
    assert len(buttons) == 1 and 'id="web-stop"' in buttons[0] and "hidden" in buttons[0], (
        "the field holds one button, Stop, hidden until something is loading; Enter searches"
    )
    assert 'id="web-go"' not in page, "a Search button beside the field is the form this replaced"

    css = "\n".join(p.read_text(encoding="utf-8") for p in CSS)
    for selector, body in _rules(css):
        parts = [" ".join(p.split()) for p in selector.split(",")]
        if any(p.endswith(".web-reader-text") for p in parts):
            assert not re.search(r"overflow-y\s*:\s*(auto|scroll)", body), (
                f"{selector}: the reader text scrolls again; the reader is the pane's one scroller"
            )
            assert not re.search(r"(?<![\w-])border\s*:\s*(?!0|none)", body), (
                f"{selector}: the reader text is boxed again; a page is prose, not a field"
            )


def test_the_persons_mark_is_one_builder_and_one_painter() -> None:
    """DESIGN.md's recipe index, "A mark generated from a name".

    The local profile's mark is deterministic from the display name, so the
    person must draw the same mark in the chat, the Settings head and the
    profile's head. A second builder, a holder the painter cannot find, or a
    surface back on a generic glyph is how they would come to disagree after
    a rename.
    """
    app = app_js_text()
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    #: The builder is avatars.js's since the faces were split out of app.js.
    avatars = frontend_text("avatars.js")
    assert avatars.count("function nameMark(") == 1, "the name mark is no longer drawn in one place"
    for path in JS:
        if path.name not in {"avatars.js", *MOVED_OUT["avatars.js"]}:
            assert "function nameMark(" not in path.read_text(encoding="utf-8"), (
                f"{path.name} draws a second name mark"
            )
    painter = app.split("function paintUserMarks(", 1)[1].split("\nfunction ", 1)[0]
    assert "[data-user-mark]" in painter and "nameMark(seed" in painter, (
        "paintUserMarks no longer redraws every holder of the person's mark"
    )
    # Both heads are holders the painter can find.
    assert 'id="profile-avatar" data-user-mark=' in html, "the profile head's mark is not painted"
    assert re.search(r'id="settings-profile-btn"[^>]*>\s*<span[^>]*data-user-mark=', html), (
        "the Settings head's mark is not painted"
    )
    # The chat's own bubble is a holder too, and never the old glyph.
    #: Built by `userMarkEl`, which Chat's bubbles and the popup agent's share.
    bubble = app.split("function addBubble(", 1)[1].split("\nfunction ", 1)[0]
    mark = app.split("function userMarkEl(", 1)[1].split("\nfunction ", 1)[0]
    assert "userMarkEl()" in bubble and "dataset.userMark" in mark and "nameMark(userMarkSeed()" in mark, (
        "the user's chat bubble no longer carries the profile's mark"
    )
    palette = (ROOT / "frontend" / "js" / "palette.js").read_text(encoding="utf-8")
    assert "userMarkEl()" in palette, "the popup agent's bubble lost the profile's mark"
    assert '"ph:user"' not in bubble, "the user's chat bubble went back to a generic glyph"
    # Painted when the preferences arrive and after a save.
    assert app.count("paintUserMarks();") >= 3, "the person's mark is not repainted on load and save"


def test_a_whole_window_mode_leaves_one_fading_dock_with_a_way_out() -> None:
    """DESIGN.md's recipe for a surface given the whole window (the documents
    editor's focus mode, INBOX 425 i).

    Four things a later edit could quietly break, each of which the owner
    would only find by being stuck in the mode:

    1. The floating dock is a labelled toolbar on the glass-panel recipe and
       carries a worded Exit, so the way out is always a visible control and
       never only a key.
    2. Its idle state changes opacity and pointer events, nothing else: a fade
       that moved or resized the dock would be a layout change on every wake.
    3. The fade stops under reduced motion.
    4. Escape asks before it leaves: bubble phase, not already spent by the
       editor (`defaultPrevented`), and not while a dialog is open over the
       page (`activeOverlay`). The first version listened in the capture
       phase and left the mode underneath an open slash menu.
    """
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    tag = re.search(r"<div[^>]*id=\"doc-focus-bar\"[^>]*>", html)
    assert tag, "the focus mode's floating dock is gone"
    assert 'role="toolbar"' in tag.group(0) and "aria-label=" in tag.group(0)
    assert "card glass" in tag.group(0), "the floating dock is not the glass-panel recipe"
    bar = html[tag.start(): html.index("\n    </div>", tag.start())]
    assert re.search(r'id="doc-focus-exit"[^>]*>.*Exit</button>', bar, flags=re.S), (
        "the floating dock has no worded Exit"
    )

    idle = []
    reduced = False
    for path in CSS:
        text = path.read_text(encoding="utf-8")
        for selector, body in _rules(text):
            if "doc-focus-idle" in selector and "doc-focus-bar" in selector:
                idle.append(body)
        stripped = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
        for rule in re.finditer(r'\[data-motion="reduced"\]\)[^{}]*doc-focus-bar[^{}]*\{([^{}]*)\}', stripped):
            if "transition: none" in rule.group(1):
                reduced = True
    assert idle, "no idle rule for the floating dock"
    for body in idle:
        props = {p.split(":")[0].strip() for p in body.split(";") if ":" in p}
        assert props <= {"opacity", "pointer-events"}, f"the idle dock changes more than its opacity: {props}"
    assert reduced, "the floating dock's fade has no reduced-motion block"

    docs = documents_text()
    handler = docs.split('if (event.key !== "Escape" || event.defaultPrevented) return;', 1)
    assert len(handler) == 2, "focus mode's Escape no longer checks that the editor did not spend it"
    body = handler[1].split("});", 1)[0]
    assert "docFocusOn()" in body and "activeOverlay()" in body, (
        "focus mode's Escape no longer asks whether a dialog is open over the page"
    )


def test_a_citation_mark_previews_its_source_on_the_help_popover_recipe() -> None:
    """DESIGN.md, "A preview of a cited source" (INBOX 80). A mark's press
    used to call `flashEntry` and leave the chat; it now opens a peek, built
    as a `.help-popover` placed by `placeHelpPopover`, so the peek cannot
    grow a shell, caret or tier of its own. Measured by
    `scratchpad/ui-sweeps/citepeek.js` at 1440 and 390."""
    source = with_pieces("capture-ask.js")
    marker = source[source.index("function citationMarker(") :]
    marker = marker[: marker.index("\n}\n")]
    assert "flashEntry(" not in marker, "a citation mark navigates on its own press again"
    assert "openCitationPeek(link" in marker
    peek = source[source.index("function openCitationPeek(") :]
    peek = peek[: peek.index("\n}\n")]
    assert '"help-popover citation-peek"' in peek, "the peek is not a help popover"
    assert "placeHelpPopover(panel, link)" in peek, "the peek places itself instead of through the popover's placement"
    assert "document.body.appendChild(panel)" in peek, "the peek must leave for <body>, or a card's filter clips it"
    assert 'openBeside("note", source.noteId' in peek, "the peek has no way to the note"
    for path in CSS:
        for selector, body in _rules(path.read_text(encoding="utf-8")):
            if "citation-peek" in selector:
                for prop in ("z-index", "box-shadow", "backdrop-filter", "position"):
                    assert f"{prop}:" not in body, f"{selector} sets its own {prop}: the shell is the help popover's"


#: **The rich picker** (DESIGN.md's recipe index, "A list of choices picked by
#: typing or browsing"). The "/" menu's rows, taken out of editor.js so every
#: picker draws the same row (the owner: "I reallllllyyyy like the design of
#: this popup panel menu for the / commands. can we do more similar design
#: styles elsewhere in the app??"). The anatomy's classes are stamped by
#: rich-picker.js and nowhere else, so a picker cannot hand-roll a row that
#: looks nearly like one.
RICH_PICKER_PARTS = ("row", "tile", "keys", "group", "label", "about", "text", "hit", "preview-head")

#: The pickers that draw through the recipe: (file, function).
RICH_PICKERS = [
    ("editor.js", "editorRenderMenu"),
    ("library.js", "openLibraryCreatePicker"),
    ("chord-guide.js", "chordGuideGroup"),
    ("selection.js", "pickerListbox"),
]


def _notes_picker_body() -> str:
    """`pickNotesDialog`, now at the end of whiteboard.js's moved block: it ends
    where the next function, an `async` one, begins."""
    text = frontend_text("whiteboard.js")
    start = text.index("function pickNotesDialog(")
    return text[start : text.index("\nasync function addBoardToNote(", start)]


def test_every_notebook_picker_is_the_picker_dialog() -> None:
    """INBOX 548: the "choose from your notebook" dialogs share one shell on
    the dialog recipes (`pickerDialog`: the head with its X, the search field
    well, the dialog foot), never the confirm alert's card and a bare input."""
    source = frontend_text("selection.js")
    shell = _function_body(source, "pickerDialog")
    for part in ("dialogHead(", '"search-field"', "space-dialog"):
        assert part in shell, part
    head = _function_body(source, "dialogHead")
    assert '"dialog-head"' in head and '"dialog-head-btn"' in head and '"dialog-head-title"' in head
    #: pickNotesDialog moved to whiteboard.js, its only caller (search-boot-1005).
    for picker in ("pickEntryDialog", "pickLibraryItemDialog", "pickNotesDialog", "pickMediaDialog"):
        body = _notes_picker_body() if picker == "pickNotesDialog" else _function_body(source, picker)
        assert "pickerDialog(" in body, picker
        assert "confirm-card" not in body and "confirm-text" not in body, picker
    assert "notePickerRow(" in _notes_picker_body()


def test_a_picker_row_never_shrinks_and_its_sources_span_the_dialog() -> None:
    """INBOX 572 (the owner: "this whole popup panel is cooked"). The list is
    a column flex box of one fixed height, so with more rows than fit every
    row shrank to the target floor (28px measured with 25 notes) while its
    32px tile stayed whole and hung over the next row's title. A row never
    shrinks and has one height; the sources are a full-width `.tabs-line.popup-kinds`
    strip carrying their counts; the source is remembered; a title
    is clipped by the row's width (CSS), never by a character count."""
    rows = _css_block(".entry-pick-card > .entry-pick-list > li")
    assert "flex: none" in rows
    rich = _css_block(".entry-pick-list > .entry-pick-row")
    assert "height: var(--row-h-2)" in rich
    seg = _css_block(".entry-pick-card > .picker-kinds")
    assert "align-self: stretch" in seg and "overflow-x: auto" in seg
    tab = _css_block(".entry-pick-card > .picker-kinds > button")
    #: `min-width: 0` until ten kinds shared the strip (L-general-3324): the names were pressed into each other before it scrolled.
    assert "flex: 1 1 auto" in tab and "min-width: max-content" in tab
    source = frontend_text("selection.js")
    body = _function_body(source, "pickLibraryItemDialog")
    assert "seg-count" in body and "pickerRememberedSource" in body
    assert 'seg.className = "tabs-line popup-kinds picker-kinds"' in body
    assert "noteLabel(row, 70)" not in _function_body(source, "libraryPickLabel")


#: Script-built dialogs that open on the confirm alert's `confirm-head`
#: (a question and its answers, which DESIGN.md exempts): may only fall. A
#: dialog that is not a question takes `dialogHead` (selection.js; INBOX 548).
CONFIRM_HEAD_DIALOGS = {"dialogs.js": 1}

#: Each dialog list's row and the step of the scale it stands on (L-ui-modernisation-6974).
DIALOG_LIST_ROWS = {
    "04-chat-dock-appearance.css": [(".manage-cat-row", "--row-h"), (".manage-suggest-row", "--row-h"), (".note-picker-row", "--row-h-2")],
    "07-whiteboard-misc.css": [(".sheet-list > .row", "--row-h"), (".finder-row", "--row-h")],
    "01-forms-settings.css": [(".shortcut-list li", "--row-h"), ("#features-overlay .modal-nav button", "--row-h")],
    "utilities-lazy.css": [(".stats-overlay .cat-row", "--row-h")],
    "inbox-lazy.css": [(".link-suggestion", "--row-h-2")],
    "chat-forks-lazy.css": [(".fork-tree .fork-row", "--row-h-2")],
    "triage-lazy.css": [(".triage-list > .triage-row", "--row-h-2")],
    "tidy-lazy.css": [(".tidy-history-row", "--row-h")],
    "05-sidebars-themes.css": [(".doc-dictionary-list > .doc-dictionary-row", "--row-h")],
}


def test_a_dialog_list_row_stands_on_the_row_scale() -> None:
    for name, rows in DIALOG_LIST_ROWS.items():
        css = (ROOT / "frontend" / "css" / name).read_text(encoding="utf-8")
        for selector, step in rows:
            body = re.search(r"^" + re.escape(selector) + r" \{([^}]*)\}", css, re.M)
            assert body and re.search(r"min-height: (max\()?var\(" + step + r"\)", body[1]), f"{name}: {selector} is not on {step}"
    #: A set min-height drops a flex item's content floor: a search result shrank to 44px and lost its match line.
    misc = (ROOT / "frontend" / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8")
    assert "flex-shrink: 0" in re.search(r"^\.finder-row \{([^}]*)\}", misc, re.M)[1]
    inbox = (ROOT / "frontend" / "css" / "inbox-lazy.css").read_text(encoding="utf-8")
    phone = inbox[inbox.index("@media (max-width: 599.98px)") :]
    assert "min-height: calc(var(--row-h-2) + 1rem)" in phone and '"facts facts"' in phone, "a phone suggestion: reason under names and buttons"
    #: The dialog button floor (44px, high specificity) must not undo a picker row's 56px.
    assert ":not(.icon-only, .icon-button, .note-picker-row, .in-words)" in (ROOT / "frontend" / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8")



def test_a_script_built_dialog_opens_with_the_dialog_head() -> None:
    counts = {}
    for path in JS:
        n = path.read_text(encoding="utf-8").count('"row confirm-head"')
        if n:
            counts[path.name] = n
    assert counts == CONFIRM_HEAD_DIALOGS, (
        f"confirm-head dialogs are now {counts}: a new dialog takes dialogHead(title, close); "
        "a converted one lowers CONFIRM_HEAD_DIALOGS"
    )

#: Lists that still build their own `role="option"` rows. May only fall:
#: convert one to `richPickerRow` and lower its count here (the test fails
#: until you do, so the ratchet cannot silently loosen). The ones meant to
#: stay are not pickers of this shape: the document's word completion is an
#: inline ghost of the next word, the enhanced select is a `<select>`'s own
#: list, and a space's icon choice is a grid of glyphs. The Manage categories
#: panel left this list for a grid (INBOX 433: an option may not hold its ⋯).
#: The board library's tiles are the same shape as a space's icons: a grid of
#: pictures you place, walked in two directions, each opening its menu by
#: right-click or Shift+F10 rather than holding a ⋯ (WHITEBOARD_PLAN decision
#: 25; DESIGN.md, "A grid of things you place"). The icon and emoji picker is
#: the third grid of glyphs (MINDMAP_PLAN decision 43; DESIGN.md, "An icon or
#: an emoji, picked or dragged"): its tiles are dragged as well as picked.
HAND_BUILT_OPTION_ROWS = {"documents-complete.js": 1, "icon-picker.js": 1, "sheets-selects.js": 1, "find-box.js": 1, "whiteboard-library.js": 1}


def test_only_the_rich_picker_stamps_its_anatomy() -> None:
    stamp = re.compile(
        r"""(?:className\s*[=+]|classList\.(?:add|toggle)\()[^;\n]*["'`][^"'`]*\brich-picker-(?:"""
        + "|".join(re.escape(part) for part in RICH_PICKER_PARTS)
        + r""")\b"""
    )
    for path in JS:
        if path.name == "rich-picker.js":
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            assert not stamp.search(line), (
                f"{path.name}:{number} stamps a rich picker class by hand; build the row with "
                "richPickerRow / richPickerGroup / richPickerPreview (rich-picker.js)"
            )


def test_every_rich_picker_draws_its_rows_through_the_recipe() -> None:
    for name, function in RICH_PICKERS:
        body = _function_body(frontend_text(name), function)
        assert "richPickerRow(" in body, f"{name} {function} no longer draws its rows with richPickerRow"


def test_a_palette_keycap_names_a_real_shortcut() -> None:
    """A palette row's keycap is read from the shortcut registry by name
    (`chord`), so a row naming a chord that does not exist draws no key at
    all, silently. Every name has to be in `DEFAULT_SHORTCUTS`."""
    app = app_js_text()
    table = app[app.index("const DEFAULT_SHORTCUTS = {") :]
    table = table[: table.index("\n};")]
    registry = set(re.findall(r"^\s{2}(\w+): \{ keys:", table, re.M))
    commands = _function_body(app, "paletteCommands")
    chords = re.findall(r'chord: "(\w+)"', commands)
    assert len(chords) >= 10, f"only {len(chords)} palette rows say their chord"
    missing = sorted(set(chords) - registry)
    assert not missing, f"palette rows name chords the registry does not have: {missing}"


def test_hand_built_option_rows_do_not_multiply() -> None:
    option = re.compile(r"""setAttribute\("role", "option"\)|\.role\s*=\s*["']option["']""")
    counts = {}
    for path in JS:
        if path.name == "rich-picker.js":
            continue
        n = len(option.findall(path.read_text(encoding="utf-8")))
        if n:
            counts[path.name] = n
    for name, n in counts.items():
        assert n <= HAND_BUILT_OPTION_ROWS.get(name, 0), (
            f"{name} builds {n} role=option rows by hand; a list of choices picked by typing or "
            "browsing is the rich picker (richPickerRow, rich-picker.js; DESIGN.md's recipe index)"
        )
    assert counts == HAND_BUILT_OPTION_ROWS, (
        f"a list moved to the rich picker: lower HAND_BUILT_OPTION_ROWS to {counts}"
    )


# A dialog's head (DESIGN.md, "A dialog's head"; INBOX 431 f): title, its
# '?' beside it, then icon-only actions with Close last, all
# `.dialog-head`/`.dialog-head-actions`/`.dialog-head-btn`. Rolled out to
# doc-ai (the reference), Notifications, Earlier versions, Connections, the
# bin, Keyboard shortcuts, Tools & features, Meeting notes, Improve writing,
# Quick sketch and now Settings (`settings-close` kept its outer
# `.row.space-between`, the width-breakpoint rule's own selector, and only
# grew a `.dialog-head-actions` wrapper around the button itself, so the
# 10-responsive.css rule needed no change). Empty on purpose: the next
# offender is a real one.
DIALOG_HEAD_TEXT_CLOSE_DRIFT: set[str] = set()


def test_a_dialog_head_close_is_the_icon_recipe_not_a_text_button() -> None:
    """A modal head's Close is the recipe's icon-only ghost X, not a plain
    word. `skill-run-cancel` and `chat-compress-cancel` are not dialog heads
    (a form's Cancel and an inline panel's Cancel) and are not counted."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    offenders = set(re.findall(r'<button id="([a-z0-9-]+-close)" class="ghost small">Close</button>', html))
    unknown = sorted(offenders - DIALOG_HEAD_TEXT_CLOSE_DRIFT)
    assert unknown == [], (
        f"{unknown} closes a dialog with a text button instead of the "
        "dialog-head recipe's icon-only ghost X (DESIGN.md, \"A dialog's head\")"
    )
    assert offenders <= DIALOG_HEAD_TEXT_CLOSE_DRIFT, (
        "a text Close button was fixed: shrink DIALOG_HEAD_TEXT_CLOSE_DRIFT to match"
    )


def test_the_dialog_head_button_recipe_has_one_shared_definition() -> None:
    """The doc-ai panel's head used to size its buttons with its own
    surface-scoped rule (`.doc-ai-card .doc-ai-head-btn.ghost`); that fork is
    exactly what the shared `.dialog-head-btn` recipe replaces, so it must
    not come back, in doc-ai's file or anywhere else."""
    for path in CSS:
        css = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
        assert ".doc-ai-head" not in css, (
            f"{path.name} still styles .doc-ai-head*; the recipe is the shared "
            ".dialog-head/.dialog-head-actions/.dialog-head-btn (01, 04 and 07)"
        )
    consistency = sheets("07-whiteboard-misc.css")
    assert "--dialog-head-btn-size" in consistency
    assert ".dialog-head-btn.ghost" in consistency, (
        "the shared dialog-head-btn sizing rule has moved or gone missing"
    )
    assert ":focus-visible" in consistency[consistency.index("dialog-head") :], (
        "the dialog-head recipe lost its visible :focus-visible ring"
    )


def test_every_dialog_head_action_carries_the_recipe_class() -> None:
    """A button inside `.dialog-head-actions`, or the '?' sitting directly in
    `.dialog-head`, is unstyled without `.dialog-head-btn`: the shared rule
    is ancestor-scoped (three classes deep, to outrank
    `button.small.icon-only`'s padding), so a button that forgets the class
    renders with the wrong padding and no ring, silently."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    for match in re.finditer(r'<span class="[^"]*dialog-head-actions[^"]*">(.*?)</span>', html, re.S):
        for btn in re.finditer(r"<button\b[^>]*>", match.group(1)):
            assert "dialog-head-btn" in btn.group(0), (
                f"a button in a .dialog-head-actions group is missing dialog-head-btn: {btn.group(0)[:80]}"
            )


def test_a_field_is_the_button_s_shape():
    """Fields, selects and the custom select's opener take the button's corner.

    The consistency pass (scratchpad/ui-sweeps/consistency.js, 1093, 1440 and
    390): fields came out at two radii, 6.4px (`--radius-lg`, the base rule)
    and 5.6px (`calc(var(--radius) * 0.7)`, on no tier, from a later global
    rule), beside 4.8px buttons, so a filter and its New button, or magic add
    and Add, were two shapes; the header's icon buttons sat at 2px, the
    concentric corner of a shell that no longer exists. Now every control
    outside a bar is on a tier and fields match buttons.
    """
    text = "\n".join(p.read_text(encoding="utf-8") for p in CSS)
    assert "calc(var(--radius) * 0.7)" not in re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    forms = (ROOT / "frontend" / "css" / "01-forms-settings.css").read_text(encoding="utf-8")
    base = next(body for sel, body in _rules(forms) if 'input[type="datetime-local"]' in sel and "box-sizing: border-box" in body)
    assert "border-radius: var(--radius-md)" in base
    misc = "\n".join((ROOT / "frontend" / "css" / name).read_text(encoding="utf-8") for name in ("07-whiteboard-misc.css", "library-lazy.css"))
    opener = next(body for sel, body in _rules(misc) if sel.strip() == ".select-opener")
    assert "border-radius: var(--radius-md)" in opener


def test_a_dialog_head_title_out_ranks_the_card_heading_margin():
    """`.card h2` (0,1,1) kept its bottom margin over `.dialog-head-title`
    (0,1,0), so every recipe dialog's title sat 4.8px above its buttons'
    centre line (scratchpad/ui-sweeps/dialogheads.js). The reset needs two
    classes."""
    consistency = sheets("07-whiteboard-misc.css")
    rule = next(body for sel, body in _rules(consistency) if ".dialog-head > .dialog-head-title" in sel)
    assert "margin: 0" in rule


# --- one popup, three tiers (INBOX 456; DESIGN.md, "A popup window or panel") ---
# The owner: "make sure all the popup windows and panels are the same design
# and style." Measured with scratchpad/ui-sweeps/popupinv.js (42 surfaces, 1440
# and 390, light and dark): the dialogs shared a shell; the heads did not (a
# 12px uppercase title, a worded Cancel where the recipe has the X, a 28px X
# beside a 32px one) and the panels came in three radii and four paddings.

# Closes that are not a popup's: an in-page panel (a column, a sidebar, a bar)
# or a search's own clear. They keep their own 28px ghost until their panels
# are folded into the recipe. May only shrink.
IN_PAGE_CLOSE_DRIFT = {
    "ask-history-close", "notes-rail-close", "web-panel-close",
    "wb-search-close", "wb-empty-hint-close", "global-find-close",
}


def test_every_popup_close_is_the_dialog_head_button() -> None:
    """A `*-close` icon button in index.html is `.dialog-head-btn`, which is
    what makes it 32px (44 on touch), quiet, ringed on focus and at the same
    corner of every popup. Before: twelve popups drew a 28px or 36px X of their
    own beside a 32px one."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    offenders = set()
    for m in re.finditer(r'<button\b[^>]*\bid="([a-z0-9-]+-close)"[^>]*>', html):
        if "dialog-head-btn" not in m.group(0):
            offenders.add(m.group(1))
    unknown = sorted(offenders - IN_PAGE_CLOSE_DRIFT)
    assert unknown == [], (
        f"{unknown} closes a popup without `dialog-head-btn` (DESIGN.md, \"A dialog's head\")"
    )
    assert offenders >= IN_PAGE_CLOSE_DRIFT, (
        "an in-page close joined the recipe: shrink IN_PAGE_CLOSE_DRIFT to match"
    )


def test_every_small_dialog_opens_with_the_dialog_head() -> None:
    """Each `<dialog class="card space-dialog">` names itself in a
    `.dialog-head` (title, then a Close) rather than a bare `h3`, which the
    eyebrow rule drew at 12px uppercase beside the 16px head of every other
    dialog."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    #: A popup that is a form or a picker is a `<sheet-host>` now (131), with the same head.
    dialogs = re.findall(r"<(dialog|sheet-host)\b[^>]*space-dialog[^>]*>(.*?)</\1>", html, re.S)
    dialogs = [body for _tag, body in dialogs]
    #: 12 since the Tensions dialog became the suggestions sheet (KG9).
    assert len(dialogs) >= 12, "the small dialogs moved: this lint is looking at the wrong markup"
    for body in dialogs:
        first = body.lstrip()[:400]
        assert 'class="dialog-head' in first, f"a small dialog opens without .dialog-head: {first[:120]!r}"
        head = body[body.index('class="dialog-head') :][:1800]
        assert "dialog-head-title" in head, f"a small dialog's head has no .dialog-head-title: {head[:120]!r}"
        assert "dialog-head-btn" in head and "ph-x" in head, f"a small dialog's head has no Close: {head[:120]!r}"


def test_a_sheet_s_head_and_close_are_the_dialog_head_recipe() -> None:
    """`openSheet` is the one builder of sheets; its head, title and X are the
    recipe's classes, so every sheet's close is the dialog head's close."""
    text = frontend_text("phone-shell.js")
    start = text.index("function openSheet(")
    body = text[start : start + 6000]
    assert 'head.className = "sheet-head dialog-head"' in body
    assert 'title.className = "sheet-title dialog-head-title"' in body
    assert "dialog-head-btn sheet-close" in body


def test_the_dialog_head_title_is_one_size_whatever_tag_carries_it() -> None:
    """`.card h3` is the 12px uppercase eyebrow; a head written as `h3` or
    `strong` was a different surface (Quick note measured 12px uppercase beside
    Earlier versions' 16px)."""
    consistency = sheets("07-whiteboard-misc.css")
    rule = next(body for sel, body in _rules(consistency) if sel.strip() == ".dialog-head .dialog-head-title")
    assert "font-size: var(--text-body)" in rule
    assert "text-transform: none" in rule


# The dialog and sheet shells, then the panels: one radius token each. The last
# declaration in file order is the one that paints (the stylesheets are
# concatenated 00 to 10), so that is the one asserted.
DIALOG_TIER = {"modal-card", "space-dialog", "sheet-card", "sheet-card-corner", "command-palette-card",
               "finder-card", "confirm-card"}
PANEL_TIER = {"notif-panel", "note-picker-panel", "agent-monitor", "graph-popup", "graph-new", "tour-card",
              "wb-navigator"}


def _last_radius_by_class() -> dict[str, str]:
    last: dict[str, str] = {}
    for path in CSS:
        for selector, body in _rules(path.read_text(encoding="utf-8")):
            m = re.search(r"(?<![\w-])border-radius:\s*([^;]+);", body)
            if not m or m.group(1).strip() == "inherit":  # a layer inside the card that follows the card's own corner
                continue
            for part in selector.split(","):
                tail = re.split(r"[\s>+~]+", part.strip())[-1].split(":")[0]
                if re.search(r"[#\[]", tail):
                    continue
                for cls in re.findall(r"\.([\w-]+)", tail):
                    if cls in DIALOG_TIER | PANEL_TIER:
                        last[cls] = m.group(1).strip()
    return last


def test_dialogs_and_panels_share_one_radius_token() -> None:
    """Dialogs, sheets and panels are `--radius` (a sheet's bottom corners 0);
    only the anchored popover shell is `--radius-lg`. The notifications panel
    sat in the popover shell and drew 6.4px beside every other panel's 8px."""
    last = _last_radius_by_class()
    allowed = re.compile(r"(var\(--radius\)|0)( (var\(--radius\)|0))*")
    bad = {cls: value for cls, value in last.items() if not allowed.fullmatch(value)}
    assert bad == {}, f"a dialog or panel has its own corner: {bad}"
    assert "notif-panel" in last and "agent-monitor" in last
    misc = "\n".join((ROOT / "frontend" / "css" / name).read_text(encoding="utf-8") for name in ("07-whiteboard-misc.css", "library-lazy.css"))
    shell = next(body for sel, body in _rules(misc) if ".help-popover" in sel and ".action-menu" in sel and "border-radius" in body)
    assert "border-radius: var(--radius-lg)" in shell, "the popover shell's corner moved off --radius-lg"


def test_the_panel_tier_is_padded_by_one_token() -> None:
    """The floating panels (notifications, agent activity, the node popup, the
    tour's card, the board overview) are padded `--panel-pad`; they were
    9.6, 12.8, 16 and 8px. Source text: one token by name is the point, and the pixels are the same either way."""
    consistency = sheets("07-whiteboard-misc.css")
    assert "--panel-pad: var(--space-5)" in consistency
    rule = next(body for sel, body in _rules(consistency) if ".card.agent-monitor" in sel and ".notif-panel" in sel)
    assert "padding: var(--panel-pad)" in rule
    chat = (ROOT / "frontend" / "css" / "04-chat-dock-appearance.css").read_text(encoding="utf-8")
    # The popup reads the token itself since 2026-12-26; its own name for the same value went.
    assert "padding: var(--panel-pad)" in _rules_for(chat, ".graph-popup") and "--graph-popup-pad" not in chat
    assert "note-picker-panel" in next(sel for sel, _ in _rules(consistency) if ".card.agent-monitor" in sel)
    # The shared rule pads the picker, so its own rule states no padding (it repeated the value and never won).
    assert "padding" not in re.search(r"\.note-picker-panel \{[^}]*\}", chat).group(0)


def test_the_attach_picker_is_a_panel_on_the_dialog_recipe() -> None:
    """INBOX 467, the owner: the Attach picker "need[s] a redesign to be
    consistent with the others". Its head is the dialog head, its segment the
    app's `.seg`, its rows the name over one muted line with the category as a
    dot and quiet text (never a filled badge), its footer the dialog footer
    recipe (`.space-dialog-actions`, a ghost then the one filled action)."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    start = html.index('id="note-picker-panel"')
    panel = html[start : html.index('id="chat-model-panel"', start) if 'id="chat-model-panel"' in html[start:] else start + 6000]
    assert 'class="dialog-head"' in panel and "dialog-head-btn" in panel
    assert 'class="tabs-line popup-kinds note-picker-sources"' in panel
    assert 'class="row space-dialog-actions note-picker-foot"' in panel
    assert 'id="note-picker-clear" class="ghost"' in panel and 'id="note-picker-done" class="accent"' in panel
    js = with_pieces("chat-attach.js")
    assert 'cat.className = "chip"' not in js and 'kind.className = "chip"' not in js, (
        "a picker row's category or kind is quiet text on the second line, not a filled chip"
    )
    assert "note-picker-category" in js and "paintCategoryDot(cat, entry.category)" in js


def test_the_search_field_input_beats_the_global_field_rule() -> None:
    """INBOX 485, the owner: "there is an overlapping textbox??". The input
    inside a `.search-field` well turned its own box off with one class
    (0,1,0), which lost to the global `input[type="search"]` rule (0,1,1)
    whenever the field was not focused: a 42px bordered box drawn 5px above
    the 32px well. The reset is two classes, for rest, hover and focus."""
    css = "\n".join(path.read_text(encoding="utf-8") for path in CSS)
    rules = [(sel, body) for sel, body in _rules(css) if "search-field-input" in sel]
    selectors = [sel for sel, _ in rules]
    reset = next(sel for sel, body in rules if "border: 0 none" in body)
    for state in ("", ":hover", ":focus"):
        assert f".search-field > .search-field-input{state}" in reset, f"the reset misses {state or 'rest'}"
    assert not any(re.fullmatch(r"\.search-field-input(:\w+)?", part.strip()) for sel in selectors for part in sel.split(",")), (
        "a one-class `.search-field-input` rule loses to `input[type=search]`; write `.search-field > .search-field-input`"
    )


def test_the_attach_panel_rows_are_one_renderer_with_keys() -> None:
    """INBOX 485, the owner: "that whole panel needs to be better redesigned".
    Every source draws its rows through `notePickerRow` (a leading tile or the
    picture, the name over one muted line, a check at the right, the real
    checkbox visually hidden), pictures are a grid, and the keys walk it:
    arrows, Home and End, Enter is Done, the tabs' arrows switch source."""
    js = with_pieces("chat-attach.js")
    # The list renderer is lazy (attach-to.js, op4-1005); the row is lazy too
    # (pick-row.js), named by the attachTo and library bundles.
    lazy = (ROOT / "frontend" / "js" / "attach-to.js").read_text(encoding="utf-8") + "\nfunction "
    render = _function_body(lazy, "renderNotePickerList")
    assert "async function renderNotePickerList" not in js
    assert "notePickerRow(shape, row)" in render and "renderNotePickerOtherSource" not in js
    row_js = (ROOT / "frontend" / "js" / "pick-row.js").read_text(encoding="utf-8") + "\nfunction "
    row = _function_body(row_js, "notePickerRow")
    assert '"visually-hidden note-picker-box"' in row and "richPickerTile(" in row and "note-picker-check" in row
    assert "grid: true" in _function_body(js, "notePickerShape")
    keys = _function_body(js, "notePickerKeydown")
    for key in ("ArrowDown", "ArrowUp", "ArrowLeft", "ArrowRight", "Home", "End", "Enter"):
        assert f'"{key}"' in keys, f"the Attach panel lost its {key}"
    wiring = (ROOT / "frontend" / "js" / "wiring.js").read_text(encoding="utf-8")
    assert "notePickerKeydown(event)" in wiring
    # The two image tables number their rows separately: a note's picture is
    # sent as a file, never as a media upload id.
    shape = _function_body(js, "notePickerShape")
    assert 'row.store === "file") return attachLibraryFile(' in shape
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert 'data-help-for="note-picker-help"' in html and 'id="note-picker-help"' in html


def test_enter_on_an_attach_row_ticks_it_and_keeps_focus() -> None:
    """INBOX 1300 C09: arrows down the list then Enter did nothing the owner
    expected (it closed the panel as Done with the row unticked). Enter on a
    row ticks it like Space; Enter in the search field is still Done."""
    js = with_pieces("chat-attach.js")
    keys = _function_body(js, "notePickerKeydown")
    enter = keys[keys.index('event.key === "Enter"', keys.index("if (at < 0) return;")) :]
    enter = enter[: enter.index("} else if")]
    assert "target.click()" in enter and "note-picker-done" not in enter


def test_the_attach_picker_rows_show_what_they_hold() -> None:
    """UI_MODERNISATION_PLAN, "the picker's other four sources have no
    thumbnail" (op4-1005): a map's row draws the map (`mapPreview` at its row
    size), a PDF's row its first page where the server can draw one, a
    document's row its kind (prose, table, code); all inside the one 2rem
    tile, so a row's height is unchanged, and a page that fails to load
    puts the glyph back."""
    js = app_js_text()
    shape = _function_body(js, "notePickerShape")
    assert 'face: (row) => mapPreview(row, { size: "row" })' in shape
    assert "row.has_pages ? notePickerPage(" in shape
    assert '"ph:file-code"' in shape and '"ph:table"' in shape
    row = _function_body(js, "notePickerRow")
    assert "face: shape.face?.(row)" in row
    assert 'tile.addEventListener("error"' in row and "tile.replaceWith(richPickerTile(" in row
    css = (ROOT / "frontend" / "css" / "05-sidebars-themes.css").read_text(encoding="utf-8")
    # One selector per child since L-ui-modernisation-466 (each is filed under its tag).
    assert ".rich-picker-tile-face > img,\n.rich-picker-tile-face > svg" in css


def test_every_dialog_dims_the_page_with_the_one_scrim_token() -> None:
    """The dim behind a dialog is `var(--scrim)`. It was four values (a literal
    `rgba(10, 12, 18, 0.45)` on the 26 modal dialogs, `rgba(10, 12, 24, 0.45)`
    on three more, the token on the popup agent and nothing at all on Find
    anything, whose `.lock-overlay` painted the opaque page and hid the app)."""
    for path in CSS:
        for selector, body in _rules(path.read_text(encoding="utf-8")):
            m = re.search(r"(?<![\w-])background:\s*([^;]+);", body)
            if m and re.search(r"rgba\(\s*10,\s*12,\s*(18|24)", m.group(1)):
                raise AssertionError(f"{path.name}: {selector!r} dims with a literal; use var(--scrim)")
    misc = "\n".join((ROOT / "frontend" / "css" / name).read_text(encoding="utf-8") for name in ("07-whiteboard-misc.css", "library-lazy.css"))
    rule = next(body for sel, body in _rules(misc) if ".command-palette-overlay" in sel and ".finder-overlay" in sel)
    assert "background: var(--scrim)" in rule, "Find anything must dim the app like the popup agent does, not replace it"


def test_a_hovered_row_keeps_its_hint_readable():
    """A settings row's hover is `--row-hover-bg`, never the pressed button
    tone: `--ghost-btn-bg-hover` put the row's muted hint at 3.85:1 in light
    and 3.23:1 in dark (scratchpad/ui-sweeps/rowhover.js); the chosen row's
    20% accent hover put it at 4.12:1. Now 4.77:1 and 5.29:1 at worst."""
    text = "\n".join(p.read_text(encoding="utf-8") for p in CSS)
    tokens = (ROOT / "frontend" / "css" / "00-tokens-shell.css").read_text(encoding="utf-8")
    assert tokens.count("--row-hover-bg:") == 2, "light and dark (the dark palette is written once)"
    for selector in ('.setting-check:has(input[type="checkbox"]:checked):hover', "  .check-row:hover", "  .setting-check:hover"):
        #: The rule may carry the hover's focus twin after it (Phase 13 decision 15).
        m = re.search(re.escape(selector) + r"(?:,\s*[^{,]+)*\s*\{([^}]*)\}", text)
        assert m, selector
        body = m.group(1)
        assert "var(--row-hover-bg)" in body and "--ghost-btn-bg-hover" not in body, selector


def test_no_glassmorphism_generator_shadow():
    """Shadows are cast in the app's ink, never the blue-violet
    `rgba(31, 38, 135, ...)` glassmorphism generators print by default, a
    recognisable tell of a generated interface (scratchpad/ui-sweeps/devibe.js
    found it on every floating action button, blurred 40px)."""
    text = "\n".join(p.read_text(encoding="utf-8") for p in CSS)
    code = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    assert not re.search(r"rgba\(\s*31,\s*38,\s*135", code)


# ---- A choice among colours: the swatch picker (INBOX 441 (4)) -------------


def test_a_swatch_is_drawn_only_by_the_swatch_picker() -> None:
    """DESIGN.md "A choice among colours": one builder, `swatchPicker`
    (categories-panel.js), a radiogroup whose every swatch names itself and
    whose arrows move the choice. A second hand-built row of colour dots would
    bring back the accent swatches' problems (no name, no keys, no ring)."""
    for path in JS:
        text = path.read_text(encoding="utf-8")
        if path.name == "categories-panel.js":
            continue
        assert "swatch-option" not in text, f"{path.name} builds a swatch by hand; use swatchPicker"
    body = _function_body(_js_scope.unwrapped(frontend_text("categories-panel.js")), "swatchPicker")
    assert 'setAttribute("role", "radiogroup")' in body
    assert 'setAttribute("role", "radio")' in body
    assert 'setAttribute("aria-label"' in body, "a swatch with no name says nothing to a screen reader"
    assert 'setAttribute("aria-checked"' in body
    for key in ("ArrowRight", "ArrowLeft", "ArrowUp", "ArrowDown", "Home", "End"):
        assert key in body, f"the swatch picker does not answer {key}"
    assert ".style.setProperty(" in body and "style=" not in body, "paint through the CSSOM, not style="


def test_a_swatch_shows_focus_and_its_choice_without_colour() -> None:
    css = re.sub(r"/\*.*?\*/", "", "\n".join(p.read_text(encoding="utf-8") for p in CSS), flags=re.S)
    focus = [b for sel, b in _rules(css) if ".swatch-option:focus-visible" in sel]
    assert focus and "outline" in focus[0], "a swatch needs a visible focus ring"
    checked = [b for sel, b in _rules(css) if '.swatch-option[aria-checked="true"]' in sel and "box-shadow" in b]
    assert checked, "the checked swatch must be a shape (a ring), not only a colour"


def test_the_colour_item_is_on_a_categorys_menu_and_loads_lazily() -> None:
    """The colour and the icon are one sheet now (brief w-caticons-1222), so the item opens `openCategoryLook`."""
    notes = frontend_text("notes-list.js")
    assert "openCategoryLook([meta])" in notes
    assert '"openCategoryLook"' in (ROOT / "frontend" / "js" / "app.js").read_text(encoding="utf-8")


# --- a Settings section's own index, and the setting search (INBOX 444) ----------


def _css_block(selector: str) -> str:
    """The body of the first rule whose selector is exactly this one."""
    css = re.sub(r"/\*.*?\*/", "", "\n".join(p.read_text(encoding="utf-8") for p in CSS), flags=re.S)
    match = re.search(re.escape(selector) + r"\s*\{([^{}]*)\}", css)
    assert match, f"no rule for {selector}"
    return match.group(1)


def test_a_settings_pane_names_its_groups_once() -> None:
    """DESIGN.md, "A long Settings section's index". The groups are named in the
    pane's tab row; the sidebar and the phone's picker hold pages only (they
    repeated the groups under "On this page", so a page named its sections
    three times over). The pane's dock still sticks on `--modal-bg-opaque`,
    never a tint alone."""
    bar = _css_block("#settings-modal .settings-section > .dock")
    assert "position: sticky" in bar and "var(--modal-bg-opaque)" in bar
    code = (ROOT / "frontend" / "js" / "settings-find.js").read_text(encoding="utf-8")
    assert "settings-nav-group" not in code and "settingsIndex" not in code


def test_the_setting_search_results_are_quiet_rows() -> None:
    """The results are rows in a list the search field frames, so no row is a
    filled button: one name over one line saying where it is."""
    row = _css_block(".settings-result")
    assert "--accent-surface" not in row and "box-shadow" not in row
    assert "flex-direction: column" in row


def test_a_model_card_is_the_surface_three_tile_with_one_primary_action() -> None:
    """DESIGN.md, "A model you can download, install or use". The card sits on
    the surface-3 tier inside the group's surface-2 and draws no border (the
    border budget), and the code that builds it makes one primary action and
    never a filled button of its own choosing: the filled tier is for the
    group's starting pick."""
    card = _css_block(".model-card")
    assert "var(--surface-3)" in card
    assert "border: 1px solid transparent" in card
    code = unwrapped((ROOT / "frontend" / "js" / "settings-models.js").read_text(encoding="utf-8"))
    assert code.count('classList.add("model-card-primary")') == 1, "one primary action per card"
    assert "const filled = !!model.recommended || !!model.custom;" in code
    assert "innerHTML" not in code
    # Fit is the server's verdict, never recomputed in the page.
    assert "fit_for" not in code and "FITS_BELOW" not in code


class _SettingsFilledButtons(HTMLParser):
    """Counts the filled buttons written into each Settings section's markup:
    a `<button>` that is not ghost, a link, an icon, a switch, part of a
    segmented well, hidden, or a card/tile/swatch that only looks like one."""

    QUIET = {"ghost", "linklike", "icon-only", "icon-button", "hidden", "doc-dock-menu-item"}
    #: `tabs-line` (INBOX 1478): a pane's tab row is navigation, not an action.
    WELLS = {"seg", "segmented-control", "accent-swatches", "theme-presets", "theme-grid", "tabs-line"}
    VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}

    def __init__(self) -> None:
        super().__init__()
        self.stack: list[tuple[str, set[str], str | None]] = []
        self.filled: dict[str, list[str]] = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = set((a.get("class") or "").split())
        section = a.get("id") if tag == "section" and "settings-section" in classes else None
        if tag == "button":
            owner = next((s for _, _, s in reversed(self.stack) if s), None)
            in_well = any(c & self.WELLS for _, c, _ in self.stack)
            looks_like = any(k in c for c in classes for k in ("card", "tile", "swatch", "color"))
            if owner and not in_well and not looks_like and not classes & self.QUIET \
                    and a.get("role") != "switch":
                self.filled.setdefault(owner, []).append(a.get("id") or "?")
        if tag not in self.VOID:
            self.stack.append((tag, classes, section))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                return


def test_a_settings_section_has_at_most_one_filled_button() -> None:
    """DESIGN.md's button ramp: the filled tier is the one action a surface is
    for, one per page. Import & export carried five (Export full backup, Find
    duplicates, both Imports, Back up now), Appearance four, Personas and
    What it learned two each (INBOX 437 (4)); every other action on a
    Settings page is the tonal `ghost`."""
    parser = _SettingsFilledButtons()
    parser.feed((ROOT / "frontend" / "index.html").read_text(encoding="utf-8"))
    assert parser.filled, "the parser found no Settings sections"
    over = {s: ids for s, ids in parser.filled.items() if len(ids) > 1}
    assert not over, f"more than one filled button on a Settings page: {over}"


def test_a_card_opens_from_its_name() -> None:
    """DESIGN_RECIPES, "A card with more behind it". Source text: a skill card carries one fact and its name opens the steps and
    tools below it; the cards are dealt into columns rather than laid in a grid whose rows stretch."""
    code = frontend_text("library.js")
    start = code.index("function skillCard(")
    card = code[start:code.index("\n}\n", start)]
    assert 'createElement("details")' not in card
    assert '"skill-card-open card-open"' in card
    assert 'setAttribute("aria-controls"' in card and 'setAttribute("aria-expanded"' in card
    assert "card.append(detail)" in card
    assert "Reads only" not in card and "skill-card-gate" not in code, "one fact a card, and the missing model is said once"
    assert 'offline.dataset.offlineLine = "Needs a model' in code
    render = code[code.index("function renderSkillCards("):]
    assert "skillColumnCount(grid)" in render[:4000], "skill cards are dealt into columns"
    assert "display: flex" in _css_block(".skills-grid")


def test_one_builder_draws_a_thinking_fold() -> None:
    """INBOX 457, the owner: "make sure all the thinking boxes are the same
    style and consistent". Five surfaces drew the model's reasoning and no two
    matched (Chat's caret-triangle fold, the popup agent's monospace tool-chip
    box, Ask's dashed "Model's thinking", the Guide's smaller copy, the writing
    room's "What Atlas was thinking"). `thinkingFold` (chat-agent-late.js) is the
    one builder; a second one, a fold in the markup, or a stylesheet giving
    one surface's body its own look fails here."""
    js = {path.name: path.read_text(encoding="utf-8") for path in JS}
    js["help-chat.js"] = with_pieces("help-chat.js")  # the streamed turn is help-chat-stream.js (L624)
    fold_classes = [
        (name, m.group(0))
        for name, text in js.items()
        for m in re.finditer(r'className\s*=\s*"[^"]*\b(?:thinking-fold|step-thinking|cmd-palette-thinking|help-chat-think|thinking-text)\b[^"]*"', text)
    ]
    #: The builder, plus Agent Activity's run row, which borrows the old
    #: disclosure look for a run (not reasoning) and says so in its class.
    allowed = {
        ("chat-agent-late.js", 'className = "agent-step thinking-fold"'),
        ("agent-activity.js", 'className = "agent-step step-thinking agent-run-step"'),
    }
    assert set(fold_classes) == allowed and len(fold_classes) == len(allowed), (
        f"a thinking fold built outside thinkingFold: {sorted(set(fold_classes) - allowed)}"
    )
    bodies = [name for name, text in js.items() for _ in re.finditer(r'className\s*=\s*"thinking"', text)]
    assert bodies == ["chat-agent-late.js"], f"the reasoning body is built in {bodies}"
    #: Every surface that shows reasoning asks the builder.
    for name, call in (
        ("chat-turn.js", "const el = thinkingFold();"),
        ("palette.js", "thinkingBox = thinkingFold();"),
        ("help-chat.js", "const think = thinkingFold();"),
        ("ask-compose.js", 'thinkingFoldIn(thinkingHost)'),
        ("writing-desk.js", 'thinkingFoldIn(thinkingHost)'),
    ):
        assert call in (frontend_text(name) if name == "chat-turn.js" else js[name]), f"{name} no longer draws its reasoning with the one fold"
    html = re.sub(r"<!--.*?-->", "", (ROOT / "frontend" / "index.html").read_text(encoding="utf-8"), flags=re.S)
    assert not re.search(r"<details[^>]*>\s*<summary[^>]*>[^<]*thinking", html, flags=re.I), (
        "a thinking fold written into index.html instead of built by thinkingFold"
    )
    assert 'class="thinking' not in html
    #: One look: the body has one rule and no surface restyles it.
    selectors = [sel for path in CSS for sel, _ in _rules(path.read_text(encoding="utf-8"))]
    body_rules = [s for s in selectors if re.search(r"\.thinking(?![\w-])", s)]
    assert body_rules == [".thinking"], f"the thinking body is restyled per surface: {body_rules}"
    stale = [s for s in selectors if re.search(r"#thinking-box|#draft-thinking|help-chat-think|cmd-palette-thinking|thinking-text", s)]
    assert not stale, f"a surface's own thinking style came back: {stale}"


def test_a_managed_list_row_shows_its_count_as_quiet_text_never_a_pill() -> None:
    # INBOX 466, the owner: "it is wierd with all these numbers floating in
    # the manage categories popup". The count follows the name as muted text
    # ("Hobbies · 10"); a pill's ground, radius and padding do not come back.
    body = _css_block(".manage-cat-count")
    for banned in ("background", "border-radius", "padding", "min-width", "text-align: center"):
        assert banned not in body, f"the count is a pill again: {banned}"
    assert "color: var(--muted)" in body
    sheet = (ROOT / "frontend" / "css" / "04-chat-dock-appearance.css").read_text(encoding="utf-8")
    name = re.search(r"^\.manage-cat-name \{([^{}]*)\}", sheet, re.M).group(1)
    assert "flex: 0 1 auto" in name, "the name hugs its text so the count sits after it"
    design = design_text()
    assert "never a pill: INBOX 466" in design


def test_an_assistant_head_asks_one_function_for_its_face() -> None:
    """INBOX 463 (2), the owner: "the user should be able to customise the
    assistant/ai chat message bubbles across all chat interfaces to be either
    atlas or the animated app logo". Appearance, Assistant avatar (`atlas`, the
    default, or `emblem`) is read by `assistantAvatar` (chat-agent.js) and
    nowhere else: every head of the app's own voice paints through it, so one
    setting changes them all and a new surface cannot draw a face of its own
    that ignores it."""
    js = {path.name: path.read_text(encoding="utf-8") for path in JS}
    js["help-chat.js"] = with_pieces("help-chat.js")  # the streamed turn is help-chat-stream.js (L624)
    #: Atlas's drawing calls belong to the decider, atlas.js and avatars.js
    #: (their own files), the welcome card's large greeting, Settings' find
    #: row (a result's icon, not a reply head) and the palette row's face (`paletteRowParts`, app-features.js).
    allowed = {"atlas.js", "atlas-geo.js", "atlas-looks.js", "atlas-parts.js", "atlas-body.js", "avatars.js", "avatars-mood.js", "avatars-mark.js", "avatars-parts.js",
               "avatars-costumes.js", "avatars-wear.js", "avatars-kinds.js", "avatars-draw.js", "avatars-draw-body.js", "avatars-draw-face.js", "avatars-draw-held.js", "avatars-lines.js", "avatars-acts.js", "avatars-state.js", "avatars-world.js", "avatars-shape.js", "avatars-spots.js", "avatars-ride.js", "avatars-follow.js", "avatars-travel.js", "avatars-go.js", "avatars-place.js", "avatars-views.js", "avatars-act.js", "avatars-mind.js", "avatars-work.js", "avatars-notice.js", "avatars-build.js", "avatars-sync.js", "chat-agent.js", "settings-wiring.js", "onboarding.js", "settings-panes.js", "app-features.js"}
    strays = [
        name
        for name, text in js.items()
        if name not in allowed and re.search(r"\batlas(?:Avatar|Draw|Mark)\(", re.sub(r"(?m)^\s*//.*$", "", text))
    ]
    assert not strays, f"a head draws Atlas on its own, ignoring Assistant avatar: {strays}"
    chat = js["chat-agent.js"]
    assert len(re.findall(r"\batlas(?:Avatar|Draw)\(size", chat)) == 2, "Atlas is drawn in assistantAvatar alone"
    #: Each reply head's holder is painted by the persona painter, which sends
    #: the app's own voice through the decider.
    for name, call in (
        ("answer-kit.js", "paintPersonaAvatar(avatar,"),
        ("palette.js", "paintPersonaAvatar(agentAvatar,"),
    ):
        assert call in js[name], f"{name}'s reply head no longer asks paintPersonaAvatar"
    assert "paintAssistantAvatar(host, size)" in js["atlas.js"], "the guide and agent heads skip the setting"
    assert "paintAssistantAvatar(mark," in js["help-chat.js"], "the guide sheet's head skips the setting"
    #: INBOX 471: Ask's answer, the writing room's draft and the guide's chat
    #: rows wear the same reply head (the face, then the name), painted through
    #: the same function, so the setting and its live repaint reach them.
    index_html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert index_html.count("data-assistant-head") == 2, "Ask's answer and the draft each carry one static head holder"
    assert re.search(r'class="answer-title msg-role msg-role-assistant">\s*<span class="msg-avatar" data-assistant-head', index_html)
    assert re.search(r'<label for="draft-text"[^>]*>.{0,80}msg-avatar" data-assistant-head', index_html)
    assert "paintAssistantAvatar(holder, 20)" in chat[chat.index("function paintAssistantHeads") :][:200]
    #: `assistantHeadRow` moved to help-chat.js (lazy) with its only callers (Brief 101a).
    assert "paintAssistantAvatar(avatar, 20)" in js["help-chat.js"][js["help-chat.js"].index("function assistantHeadRow") :][:600]
    #: The section just shown, not every section (L603): a hidden one fills its own when shown.
    assert "paintAssistantHeads($(wanted) || document)" in js["navigation-tabs.js"], "a section change fills the static heads"
    guide = js["help-chat.js"]
    assert guide.count("assistantHeadRow(GUIDE_NAME)") == 4, "a guide row, its pending row, the streamed one and the revealed one each open with the head"
    #: The setting: a default, a control, a live repaint and a reset.
    settings = with_pieces("settings.js")  # the listener moved to settings-controls.js with the lazy body (INBOX 1501)
    assert '"assistant-avatar": "atlas"' in settings
    assert "repaintAssistantAvatars()" in settings[settings.index('wire("assistant-avatar").addEventListener') :][:300]
    index = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert 'id="assistant-avatar"' in index and '<option value="emblem">App emblem</option>' in index
    #: The emblem is the logo's own builder (`emblemArt`), never a second
    #: drawing of the mark, and a head is left out of the lift.
    assert "emblemArt(size, { head: true })" in js["assistant-avatar.js"]
    assert "renderEmblem(" not in chat


def test_board_text_is_made_editable_in_one_place() -> None:
    """WHITEBOARD_PLAN decision 12 added a third thing typed in place on the
    board (a shape's text, after a text box and a topic), and DESIGN.md's
    recipe index names the one way to do it: `wbBeginTextEdit` turns an
    element into a plain-text editor (so Enter is a line break the save can
    read, not a `<div>`) and `wbEndTextEdit` turns it back. An editor that
    sets `contenteditable` itself skips both halves, which is how "start",
    Enter, "- item" once saved as "start- item"."""
    for name in ("whiteboard.js", "whiteboard-view.js", "whiteboard-shapes.js", "whiteboard-render.js", "whiteboard-map.js", "whiteboard-map-theme.js", "whiteboard-map-dialogs.js", "whiteboard-map-node.js", "whiteboard-map-link.js", "whiteboard-map-edit.js", "whiteboard-map-tidy.js", "whiteboard-map-radial.js"):
        text = frontend_text(name)
        code = re.sub(r"(?m)^\s*//.*$", "", text)
        makers = [
            m.start()
            for m in re.finditer(r"""(?:setAttribute\(\s*"contenteditable",\s*"(?:true|plaintext-only)"|contentEditable\s*=\s*["'](?:true|plaintext-only))""", code)
        ]
        begin = code.find("function wbBeginTextEdit(")
        end = code.find("\n}", begin)
        strays = [at for at in makers if not (begin != -1 and begin < at < end)]
        assert not strays, f"{name} makes board text editable outside wbBeginTextEdit ({len(strays)} places)"
    wb = frontend_text("whiteboard.js")
    #: A shape's text and a connector's label (decision 13) share one editor.
    edit = wb[wb.index("function wbOpenSketchLabelEditor(") :][:4000]
    assert "wbBeginTextEdit(editor)" in edit and "wbEditedText(editor)" in edit
    for caller in ("wbEditShapeLabel", "wbEditLinkLabel"):
        assert "wbOpenSketchLabelEditor(" in wb[wb.index(f"function {caller}(") :][:1500], caller


def test_a_frame_is_one_kind_reached_three_ways() -> None:
    """WHITEBOARD_PLAN decision 14 (DESIGN.md's frame row): one object kind,
    reached by the F key, the rail's Add section and the Insert menu, board
    only; its title typed through the board's one editor; its drag carrying
    what it holds through the bulk mover; its inside letting the pointer
    through; the Guide naming it."""
    wb = frontend_text("whiteboard.js")
    wbmap = frontend_text("whiteboard-map.js")
    index = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    css = unwrap_all("\n".join((ROOT / "frontend" / "css" / name).read_text(encoding="utf-8") for name in ("07-whiteboard-misc.css", "library-lazy.css")))
    assert 'f: "frame",' in wb
    assert '"sticky", "text", "frame",' in wbmap, "a map's F never picks the frame"
    assert 'data-tool="frame"' in index and 'data-wb-insert="frame"' in index
    assert "Frame (F)" in index
    edit = wb[wb.index("function wbEditFrameTitle(") :][:2000]
    assert "wbBeginTextEdit(titleEl, before)" in edit and "wbEndTextEdit(titleEl)" in edit
    # C17: the hint edits its own text, and an undo repaints what the edit wrote.
    assert "wbBeginTextEdit(titleEl, before)" in edit and "_wbPaintKey = null" in edit
    begin = wb[wb.index("function wbBeginTextEdit(") :][:900]
    assert "ownText !== undefined" in begin
    assert "|| wbFrameDragOrigin(d, d._dragAlone)" in wb
    assert "wbCaptureBulkMoveOrigin(null, keys)" in wb[wb.index("function wbFrameDragOrigin(") :][:400]
    frame_rule = css[css.index(".wb-object-frame {") :][:600]
    assert "pointer-events: none;" in frame_rule and "background: transparent;" in frame_rule
    guide = re.sub(r'"\s*\n\s*"', "", help_chat_text())
    assert "F frame" in guide and "title drags it and what is inside it" in guide
    assert "Ctrl+Shift+L locks the selection" in guide


def test_a_locked_item_is_out_of_reach_in_one_way() -> None:
    """WHITEBOARD_PLAN decision 15 (DESIGN.md's lock row): a locked item lets
    the pointer through (one CSS rule, children named, above every per-part
    rule), and the selections that do not go through the pointer pass it by
    by asking `wbIsLocked`: Select all, the marquee, the lasso, a group's
    click and a frame's drag. The way back is on the board's own menu."""
    wb = frontend_text("whiteboard.js")
    css = "\n".join((ROOT / "frontend" / "css" / name).read_text(encoding="utf-8") for name in ("07-whiteboard-misc.css", "library-lazy.css"))
    assert "#whiteboard-container .wb-locked,\n#whiteboard-container .wb-locked * {\n  pointer-events: none;" in css
    #: Edit inside a group (L-whiteboard-7) shares each of these lines: what is outside the open group is out of reach the same way.
    assert "return out.filter(([kind, item]) => !wbIsLocked(kind, item) && !wbHiddenOnBoard(kind, item) && !wbFmtState.isolate?.outside(kind, item) /* L-whiteboard-7: dimmed outside an open group */);" in wb
    assert wb.count('if (wbIsLocked("object", obj) || wbFmtState.isolate?.outside("object", obj)) continue;') == 2, "the marquee and the lasso"
    assert wb.count('if (parsed.locked || wbFmtState.isolate?.outside("sketch", sketch)) continue;') == 2
    assert wb.count('if (node.locked || wbFmtState.isolate?.outside("node", node)) continue;') == 2
    assert "!wbIsLocked(memberKind, candidate)" in wb
    assert "if (!withLocked && wbIsLocked(kind, item)) continue;" in wb[wb.index("function wbFrameContents(") :][:800]
    assert "function wbFrameContents(frame, { withLocked = false } = {})" in wb, "a drag passes locked items by; only Export this frame takes them"
    paint = wb[wb.index("function renderWhiteboard()") :]
    assert "wbPaintLocks();" in paint[: paint.index("\n}\n")]
    assert "Unlock ${locked} locked item" in wb


def test_drag_to_delete_is_one_target_on_the_three_drags() -> None:
    """INBOX 660 (DESIGN.md's drag-to-delete row): the three item drags (a
    card, a box or topic, a shape) mark their gesture as a move, and each
    one's end asks `wbTrashTake` before it saves anything, so a drop on the
    target is put back and then deleted, never saved and then deleted. The
    delete is the selection's own, one Undo step (`wbRecordGesture`) with a
    toast; the target is a floating panel (on the glass-off list), hidden
    from the tree, and its styles ride the Library bundle, not the boot CSS."""
    wb = frontend_text("whiteboard.js")
    lazy = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    for kind in ("sketch", "object", "node"):
        assert f'wbBeginGesture(() => wbRestoreMove("{kind}", d), true)' in wb, kind
        assert f'wbTrashTake(d._gesture, "{kind}", d);' in wb, kind
    assert wb.count("wbTrashTake(d._gesture,") == 3, "one target, asked at the three drags' ends and nowhere else"
    obj_end = wb[wb.index("async function objDragEnd(") :]
    assert obj_end.index("wbTrashTake(") < obj_end.index("delete d._bulkOrigin;"), "asked while the drag still holds its origin"
    node_end = wb[wb.index("async function dragEndNode(") :]
    assert node_end.index("wbTrashTake(") < node_end.index("await wbSaveNode(d);")
    delete = wb[wb.index("async function wbTrashDelete(") :]
    delete = delete[: delete.index("\n}\n")]
    assert "await wbRecordGesture(" in delete and 'toastAction(words, "Undo"' in delete
    take = wb[wb.index("function wbTrashTake(") :]
    take = take[: take.index("\n}\n")]
    assert "gesture.restore?.()" in take and "gesture.cancelled = true;" in take
    target = wb[wb.index("function wbTrashTarget(") :]
    target = target[: target.index("\n}\n")]
    assert '"whiteboard-floating-panel wb-trash card glass hidden"' in target
    assert 'setAttribute("aria-hidden", "true")' in target
    assert "!wbGesture.overTrash" in wb, "the edge pan holds still over the target"
    assert ".whiteboard-floating-panel.wb-trash {" in lazy and ".wb-trash.wb-trash-hot {" in lazy
    for css in CSS:
        if css.name != "library-lazy.css":
            assert "wb-trash" not in css.read_text(encoding="utf-8"), css.name


def test_sidebar_drags_reach_the_delete_target() -> None:
    """LEDGER L262 (INBOX 660 follow-up): a Layers row and a Library tile you made are the browser's own drag, which sends
    no pointer moves, so the target answers dragover/drop itself and takes the pointer only for that drag
    (`wb-trash-dnd`); a native drag's pointercancel must not hide it. A row deletes through `wbTrashDelete` (one Undo
    step); a tile through `wbLibDelete` (its toast and Undo); built-in tiles offer nothing; the canvas's library drop
    ignores a drop on the target. Measured: scratchpad/ui-sweeps/wbtrash660.js, 55/55 with the board and map."""
    wb = frontend_text("whiteboard.js")
    lib = frontend_text("whiteboard-library.js")
    lazy = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    target = wb[wb.index("function wbTrashTarget(") :]
    target = target[: target.index("\n}\n")]
    for ev in ("dragover", "dragleave", "drop"):
        assert f'addEventListener("{ev}"' in target, ev
    assert "if (!wbTrash.drop) wbTrashHide();" in wb, "a native drag's pointercancel leaves the target up"
    assert "wbTrash.dndBegin(() => wbTrashDelete([key])" in lib
    assert 'if (tile._entry.ref.startsWith("item:"))' in lib and "wbTrash.dndBegin(() => wbLibDelete(tile._entry))" in lib
    assert lib.count("wbTrash.dndEnd();") == 2, "both lists end the target on dragend"
    assert lib.count('e.target.closest?.(".wb-trash")') == 2, "the canvas's library dragover and drop step aside"
    assert ".wb-trash.wb-trash-dnd {" in lazy


def test_presenting_is_one_mode_with_one_bar() -> None:
    """WHITEBOARD_PLAN decision 16 (DESIGN.md's presentation row): the
    Present button starts it and its arrow holds the other ways; one host class hides the chrome and
    makes the board a view; the keys are taken on the window in the capture
    phase so no board key acts; the bar's text is a polite live region."""
    wb = frontend_text("whiteboard.js")
    index = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    css = "\n".join((ROOT / "frontend" / "css" / name).read_text(encoding="utf-8") for name in ("07-whiteboard-misc.css", "library-lazy.css")).replace(":is(.wb-presenting, .wb-viewing)", ".wb-presenting")
    present = index[index.index('id="wb-present-menu"') :][:3000]
    assert 'data-wb-cmd="present"' in present and 'data-wb-cmd="present-start"' in present
    assert 'data-wb-cmd="present-map"' in present, "a map presents by branch (MINDMAP_PLAN 21)"
    #: Studying a map (MINDMAP_PLAN decision 36) is the same mode and bar.
    assert "return wbStudy.on ? wbMapStudySteps() : wbMapPresentSteps();" in wb
    assert 'id="wb-study-show"' in index and "wbMapEndStudy();" in wb
    #: INBOX 1425: the caption cell holds the page picker (a kebabMenu), no longer bare text.
    #: L-whiteboard-2132: the slot is not a live region (it also holds the page list); the page is said through `wbAnnounce`.
    assert 'id="wb-present-count" class="wb-present-count wb-present-pick-slot"></span>' in index
    assert "wbAnnounce(`Page ${at + 1} of ${steps.length}" in wb
    assert "#library-view-whiteboard.wb-presenting .wb-topbar," in css
    assert "#library-view-whiteboard.wb-presenting #wb-html-layer," in css
    keys = wb[wb.index("let wbPresent = null;") :]
    assert "event.stopImmediatePropagation();" in keys and "}, true);" in keys
    assert ".wb-board-menu [data-wb-surface]" in frontend_text("whiteboard-map.js")
    guide = help_chat_text()
    assert "Present, in the top bar: one frame" in guide


def test_the_text_box_grip_stands_on_an_opaque_ground() -> None:
    """The "⠿" tab on a text box or sticky's top edge: `--card` (once `--card-bg`) is a glass
    in most looks, so on a sticky's yellow the muted glyph measured 1.68:1 in
    dark (`scratchpad/ui-sweeps/wbgripink.js`; 7.86:1 on the opaque ground)."""
    css = "\n".join((ROOT / "frontend" / "css" / name).read_text(encoding="utf-8") for name in ("07-whiteboard-misc.css", "library-lazy.css"))
    #: The rule moved to library-lazy.css in guarded pieces (L-ui-modernisation-51): read every piece of it.
    rule = "}".join(body for sel, body in _rules(css) if _unwrap(sel) == ".wb-object-grip")
    assert "background: var(--modal-bg-opaque);" in rule and "var(--card)" not in rule


def test_a_maps_boundaries_and_summaries_are_drawn_in_one_pass() -> None:
    """MINDMAP_PLAN decisions 19 and 20 (DESIGN.md's row): one function draws
    both from where the topics are, after the lines on every render and on the
    selection bar's frame so a drag carries them; every change goes through
    the topic's one undo step; both reach the image export; neither takes the
    pointer; and a theme reset keeps them."""
    wb = frontend_text("whiteboard.js")
    wm = frontend_text("whiteboard-map.js") + frontend_text("whiteboard-map-record.js")  # L-whiteboard-49: the Undo-recorded commands moved to whiteboard-map-record.js
    css = "\n".join((ROOT / "frontend" / "css" / name).read_text(encoding="utf-8") for name in ("07-whiteboard-misc.css", "library-lazy.css"))
    render = wb[wb.index("function renderWhiteboard()") :]
    assert render.index("wbRenderMapStructure();") > render.index("wbRenderMapEdges();")
    assert "if (wbIsMap()) wbRenderMapStructure();" in wb[wb.index("function wbQueueSelectionBar()") :][:400]
    setter = wm[wm.index("async function wbMapSetStructure(") :][:300]
    assert "await wbMapSetNodeStyle(node, patch);" in setter
    assert 'structure(".wb-map-boundaries > *")' in wb and 'structure(".wb-map-summaries > *")' in wb
    assert ".wb-map-boundaries,\n.wb-map-summaries {\n  --wb-boundary: var(--accent);\n  pointer-events: none;" in css
    for key in ("boundary", "boundary_label", "summary", "summary_span"):
        assert f'"{key}"' in wm[wm.index("const WB_MAP_CONTENT_KEYS") :][:200]


def test_a_topics_markers_are_one_row_from_one_icon_set() -> None:
    """MINDMAP_PLAN decision 34 (DESIGN.md's marker row): the marks are drawn
    by one function into one row from the paint pass, the icons come from a
    fixed Phosphor set with no emoji in it, every change is the topic's one
    undo step, and the markers are content (a branch copy keeps them)."""
    wm = frontend_text("whiteboard-map.js") + frontend_text("whiteboard-map-record.js")  # L-whiteboard-49: the Undo-recorded commands moved to whiteboard-map-record.js
    paint = wm[wm.index("function wbPaintMapNodeStyle(") :][:6000]
    assert "wbMapPaintMarkers(markers, d.data || {});" in paint
    painter = wm[wm.index("function wbMapPaintMarkers(") :]
    painter = painter[: painter.index("\n}\n")]
    assert painter.count("wb-map-mark") >= 3 and wm.count("wb-map-mark ") == painter.count("wb-map-mark ")
    icons = wm[wm.index("const WB_MAP_MARKER_ICONS") :][:600]
    assert all(ord(ch) < 0x2000 for ch in icons), "an emoji in the marker set"
    assert "await wbMapSetNodeStyle(live, patch);" in wm[wm.index("function wbMapOpenMarkers(") :][:1500]
    keys = wm[wm.index("const WB_MAP_CONTENT_KEYS") :][:200]
    for key in ("priority", "progress", "flag", "markers"):
        assert f'"{key}"' in keys


def test_a_comment_thread_is_one_popover_reached_three_ways() -> None:
    """WHITEBOARD_PLAN decision 17 (DESIGN.md's comment row): the mark, the
    item menu and a topic's menu open the one thread, in the help popover's
    shell; every change goes through `wbSetComments`; the marks are painted
    after every render and follow a drag on the selection bar's frame."""
    wb = frontend_text("whiteboard.js")
    css = "\n".join((ROOT / "frontend" / "css" / name).read_text(encoding="utf-8") for name in ("07-whiteboard-misc.css", "library-lazy.css"))
    assert wb.count("wbOpenComments(") == 4, "the definition, the mark, the item menu, the topic menu"
    assert 'panel.className = "help-popover wb-comments";' in wb
    #: The window is the function's own length (it grew Attach and replies,
    #: 2026-10-10): the placing must still be inside it.
    opener = wb[wb.index("function wbOpenComments(") :]
    assert "placeHelpPopover(panel, target);" in opener[: opener.index("\nfunction ", 10)]
    assert wb.count("await wbSetComments(") == 2, "a post, and every change to a comment (reply, edit, resolve, delete)"
    assert "wbPaintCommentMarks();" in wb[wb.index("function renderWhiteboard()") :]
    assert "wbPaintCommentMarks();" in wb[wb.index("function wbQueueSelectionBar()") :][:300]
    assert '".wb-comment-pin",' in wb[wb.index("const WB_INV_ZOOM_GRIPS") :][:200]
    assert "#library-view-whiteboard.wb-presenting .wb-comment-marks {\n  display: none;" in css
    guide = re.sub(r'"\s*\n\s*"', "", help_chat_text())
    assert "Right-click an item, Comment…" in guide and "Comment… starts a thread" in guide


def test_a_document_thread_is_a_sidecar_drawn_in_the_comments_rows() -> None:
    """DOCUMENTS_PLAN DX24t (DESIGN.md's document-thread row): the thread is a
    record beside the text and never in it, every save sends it, Reply and
    Resolve share the head row (a row that grew a line for Reply showed 2
    remarks where 4 fit), the panel is not redrawn under a reply being typed,
    and the styles live in the lazy sheet, out of the boot budget."""
    comments = (ROOT / "frontend" / "js" / "documents-comments.js").read_text(encoding="utf-8")
    docs = frontend_text("documents.js")
    lazy = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    boot_css = (ROOT / "frontend" / "css" / "05-sidebars-themes.css").read_text(encoding="utf-8")
    assert "threads: renderDocComments.threads()" in docs, "every save carries the sidecar"
    assert "head.append(open, reply, resolve);" in comments
    assert "if (docCommentReplying && list.contains(document.activeElement)" in comments
    assert "innerHTML" not in comments[comments.index("function docCommentReplyForm") :], "built with the DOM, never markup"
    for selector in (".doc-comment-who", ".doc-comment-replies", ".doc-comment-reply-form", ".doc-comments-resolved-toggle"):
        assert selector + " {" in lazy, selector
    assert ".doc-comment-item" not in boot_css, "the comments panel's styles are lazy"


def test_the_writing_rooms_selects_get_their_own_line_on_a_phone() -> None:
    """OPEN.md, "Writing Room at phone width": one nowrap row held what to
    write, tone, length and Use notes, so each select was 62px wide at 390 with
    its value cut to 16px. Below 600 the row wraps and the first select takes
    the line; `scratchpad/ui-sweeps/phonecapture.js` measures the three values
    (89, 65 and 59px shown of what they need)."""
    css = (ROOT / "frontend" / "css" / "04-chat-dock-appearance.css").read_text(encoding="utf-8")
    at = css.index("@media (max-width: 599.98px) {\n  .draft-controls.draft-desk-controls {")
    block = css[at : css.index("\n}\n", at)]
    assert "flex-wrap: wrap;" in block
    assert ".draft-desk-controls > .select-shell:first-child" in block and "flex-basis: 100%;" in block


def test_a_menu_fades_out_through_the_one_class_every_close_path_sets() -> None:
    """OPEN.md, perfpolish: menus left instantly though they entered with a
    reveal. Every close path (the opener again, Escape, a press outside,
    `closeActionMenus`) is `.hidden`, so the exit is CSS: opacity and a
    discrete `display` transition, no press taken while it goes. A menu moved
    to the body goes home after the fade, in both places that move one home
    (`closeActionMenus` and `wireEscapedActionMenu`'s observer), because moving
    a node cancels a transition. `scratchpad/ui-sweeps/kebabfirst.js` samples
    the frames: 4 part way, gone by about 150ms, on all eight kebab and select
    close paths."""
    css = sheets(*FORMER_10)
    # The motion pass (2026-10-05): the exit runs on Interface animations'
    # `--ui-fast` on `--ease-in` and shrinks back as it fades; on the closed state only.
    at = css.index(".action-menu.hidden {\n  opacity: 0;\n  scale: 0.96;\n  pointer-events: none;")
    block = css[at : css.index("}", at)]
    assert "opacity var(--ui-fast) var(--ease-in)" in block
    assert "display var(--ui-fast) linear allow-discrete" in block
    menus = (ROOT / "frontend" / "js" / "menus.js").read_text(encoding="utf-8")
    assert "restoreEscapedMenuAfterExit(menu);" in menus[menus.index("function closeActionMenus()") :][:900]
    assert "const exit = menuExitMs(menu);" in menus, "the escape observer must wait for the exit too"
    assert "function menuExitMs(menu)" in menus


#: INBOX 1415: the floating panels that opened and closed between two frames
#: (audit: computed `animation: none`, `transition: all 0s`) now take the
#: menu's two rules. A new floating panel shown by `.hidden` joins this list.
FLOATING_PANELS = (
    ".space-menu", ".notif-panel", "#status-clock-detail", ".nav-history-menu", ".chat-model-panel",
    ".global-find-bar", ".note-picker-panel", ".chat-skills-panel", ".chat-dock-more-panel", ".graph-popup",
)


def test_floating_panels_open_and_close_on_the_menu_recipe() -> None:
    css = sheets(*FORMER_10)
    # Each panel is its own selector, filed under its class (L342).
    enter = css.index(":where(.space-menu):is(.space-menu, #status-clock-detail):not(.hidden),")
    enter_block = css[enter : css.index("}", enter)]
    assert "animation: ui-fade var(--ui-base) var(--ease-out), ui-grow var(--ui-slow) var(--ease-out) 1ms;" in enter_block
    assert ":not(.hidden)" in enter_block.split("{")[0]
    leave = css.index(").hidden {\n  opacity: 0;\n  scale: 0.96;", enter)
    head = css[css.rindex(":is(", 0, leave) : leave]
    leave_block = css[leave : css.index("}", leave)]
    assert "opacity var(--ui-fast) var(--ease-in)" in leave_block
    assert "display var(--ui-fast) linear allow-discrete" in leave_block
    assert "pointer-events: none;" in leave_block
    for sel in FLOATING_PANELS:
        assert sel in enter_block.split("{")[0], f"{sel} must grow in with the menu recipe"
        assert sel in head, f"{sel} must leave with the menu recipe"


def test_sub_views_whose_read_failed_say_so_instead_of_claiming_empty() -> None:
    """INBOX 1415, measured with every request failing (a fresh load, then each
    Library sub-view): Boards, Images, Contents, Bookmarks and Documents drew
    "No ... yet" over a full notebook and Recordings printed the server's raw
    line. Each now takes `surfaceFailed` (a plain line and Try again) and
    `surfaceRecovered`. Not here: the chat list, the notes list's skeleton
    rows and the skills list, whose fixes are in boot scripts that sit at the
    gzip ratchet (OPEN.md)."""
    js = "\n".join(
        frontend_text(name)
        for name in ("library.js", "whiteboard.js", "whiteboard-view.js", "whiteboard-shapes.js", "whiteboard-render.js", "boards-gallery.js", "meetings.js")
    )

    def body(start: str, length: int = 5200) -> str:
        at = js.index(start)
        return js[at : at + length]

    assert 'surfaceFailed(empty, LIBRARY_MEDIA_COPY[libraryMediaKind].what' in body("async function renderLibraryImagesGallery(", 9000)
    assert "surfaceFailed(empty, \"this document's contents\", renderContents)" in body("async function renderContents(")
    assert 'surfaceFailed(empty, "your bookmarks", renderBookmarks)' in body("async function renderBookmarks(")
    assert 'surfaceFailed(empty, "your documents", renderLibraryDocuments)' in body("async function renderLibraryDocuments(")
    assert 'surfaceFailed(empty, "your boards"' in body("function drawLibraryBoardsGallery(")
    assert 'surfaceFailed(failed, "your recordings", renderRecordings)' in body("async function renderRecordings(", 1500)
    assert "error.message" not in body("async function renderRecordings(", 1200), "no raw server line on the page"


def test_the_dashboard_does_not_move_itself_while_it_loads() -> None:
    """INBOX 1415, layout shift at boot measured with a PerformanceObserver
    (`layout-shift`): 0.105 at boot, 0.077 of it the loading outline moving by
    `top` every 80ms to follow the grid, and 32px of the greeting lost when the
    Get started card removed the "Add your name" offer after the page had
    painted. The outline follows by `translate` (no layout), and the offer is
    not drawn while the card that carries it is, or is about to be, up."""
    dash = frontend_text("dashboard.js")
    at = dash.index("function dashFillingSkeleton(")
    body = dash[at : dash.index("\n}\n", at)]
    assert "outline.style.translate" in body
    assert "outline.style.top =" not in body and "outline.style.left =" not in body
    nudge = dash[dash.index("function renderNameNudge(") :][:700]
    assert 'prefs.get("getStartedHidden", null)' in nudge and 'prefs.get("firstStepsHidden", null)' in nudge


def test_a_locked_load_is_not_logged_as_a_failure() -> None:
    """The lock screen is the expected state at boot, not a failed load: the
    browser log used to open with `WARN browser: [notes] could not load:
    Locked`. `loadSurface` still shows the surface's failed state (with Retry)
    but logs only a real failure; `api()` marks the 401 `isLockout`."""
    nav = frontend_text("navigation.js")
    at = nav.index("async function loadSurface(")
    body = nav[at : nav.index("\n}\n", at)]
    assert "if (!error?.isLockout) recordBrowserLog(" in body, (
        "loadSurface must not log a locked read (error.isLockout) as a WARN"
    )
    assert "locked.isLockout = true" in app_js_text()


#: **The second level of tabs is one recipe, `.tabs-line`** (DESIGN.md, "A
#: second-level tab strip"; INBOX 522). The top bar's pills are the frame; a
#: strip under it is text on the page with a 2px accent line under the chosen
#: tab, one height, one gap, no icons.
TABS_LINE_STRIPS = ("notes-subtabs", "library-subtabs", "doc-sidebar-tabs", "wb-format-tabs", "doc-tabs")


def test_every_second_level_strip_is_a_tabs_line() -> None:
    page = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    for strip in TABS_LINE_STRIPS:
        tag = re.search(rf'<div[^>]*id="{strip}"[^>]*>', page)
        assert tag, strip
        classes = re.search(r'class="([^"]*)"', tag.group(0)).group(1).split()
        assert "tabs-line" in classes, f"#{strip} is not a .tabs-line"
        #: INBOX 682: `#doc-sidebar-tabs` was the one strip that kept `.seg`, and
        #: the flat looks' choice-control fill, edge and square corner (08) drew
        #: its chosen tab as a grey bordered slab. No strip keeps it now.
        assert "seg" not in classes, f"#{strip} is a choice control again (.seg boxes it in a pill)"
        end = page.index("</div>", tag.end())
        assert "<i " not in page[tag.end() : end], (
            f"#{strip} has an icon: second-level tabs are words only (one icon rule)"
        )


def test_a_tabs_line_is_never_boxed_again() -> None:
    """No rule gives a second-level strip a fill, an edge, a corner or a blur
    of its own (the pill-in-a-card look this replaced), and no rule re-sizes
    its tabs: height, padding and the line live in the one `.tabs-line >
    button` rule. The only fill is the glass a sticky strip takes while
    content passes under it (`[data-scrolled]`)."""
    names = {".tabs-line", ".notes-subtabs", ".library-subtabs", ".doc-sidebar-tabs"}
    offenders = []
    for path in CSS:
        for selector, body in _rules(path.read_text(encoding="utf-8")):
            if selector.startswith("@") or "data-scrolled" in selector or "data-glass" in selector:
                continue
            for part in selector.split(","):
                part = " ".join(part.split())
                pieces = re.split(r"\s*[\s>+~]\s*", part)
                last = pieces[-1]
                if "::" in last or ":hover" in last:
                    continue
                if set(re.findall(r"\.[\w-]+", last)) & names:
                    for prop, ok in (
                        ("border-radius", {"0"}),
                        ("backdrop-filter", {"none"}),
                        ("background", {"transparent", "none"}),
                        ("border", {"0", "none"}),
                    ):
                        found = re.search(rf"(?<![\w-]){prop}\s*:\s*([^;]+)", body)
                        if found and " ".join(found.group(1).split()) not in ok:
                            offenders.append(f"{path.name}: {part} sets {prop}")
                elif last == "button" and len(pieces) > 1 and set(re.findall(r"\.[\w-]+", pieces[-2])) & (names - {".tabs-line"}):
                    for prop in ("height", "padding", "background", "border-radius", "font-weight"):
                        if re.search(rf"(?<![\w-]){prop}\s*:", body):
                            offenders.append(f"{path.name}: {part} sets {prop}")
    assert not offenders, "a second-level strip drawn off the .tabs-line recipe:\n  " + "\n  ".join(offenders)


def test_the_top_bar_well_never_grows_to_fill_the_gap() -> None:
    """INBOX 522: `#tab-bar` was `flex: 1 1 auto` between the header's two
    groups, so its inset well spanned the gap with the tabs centred in it (630px
    round 503px of tabs at 1150, and on every boot before the first measure).
    The well hugs its tabs in every mode; centring is auto margins."""
    offenders = []
    for path in CSS:
        for selector, body in _rules(path.read_text(encoding="utf-8")):
            if selector.startswith("@"):
                continue
            for part in selector.split(","):
                if part.split()[-1].split(">")[-1].strip() != "#tab-bar":
                    continue
                if "#phone-tab-dock" in part:  # the phone's bottom dock is full width on purpose
                    continue
                grow = re.search(r"(?<![\w-])flex\s*:\s*([\d.]+)", body)
                if grow and float(grow.group(1)) > 0:
                    offenders.append(f"{path.name}: {' '.join(part.split())} -> flex: {grow.group(1)}")
                if re.search(r"(?<![\w-])flex-grow\s*:\s*[1-9]", body):
                    offenders.append(f"{path.name}: {' '.join(part.split())} -> flex-grow")
    assert not offenders, "the top bar's well grows past its tabs:\n  " + "\n  ".join(offenders)


# ---------------------------------------------------------------------------
# One see-through recipe (UI_MODERNISATION_PLAN 102, DESIGN "Glass & materials"
# rule 1: "two variants, never a third"). The regular variant is
# `--glass-filter` (panes); menus and windows that float take `--glass-filter-float`. A
# surface takes one of the two by token. The literals below are the ones that
# existed when the ratchet was written, with their counts; the counts may only
# shrink, and a value not in this table fails.
# ---------------------------------------------------------------------------
#: `--bar-blur` (2026-12-24): the same dials with a floor, for a bar whose words have page words passing right behind them
#: (DESIGN.md, Glass; glass-bars-lazy.css, the one file that may use it: tests/test_glass_bars.py).
GLASS_TOKENS = {"var(--glass-filter)", "var(--glass-filter-float)", "var(--bar-blur)", "none", "none !important"}
LITERAL_BACKDROPS = {
    "blur(6px) saturate(150%) !important": 1,
    "blur(16px)": 1,
}


def _backdrop_values() -> list[str]:
    values = []
    for path in CSS:
        for _selector, body in _rules(path.read_text(encoding="utf-8")):
            values += [
                v.strip()
                for v in re.findall(r"(?<!-webkit-)backdrop-filter:\s*([^;]+);", body)
            ]
    return values


def test_the_float_tier_is_one_token() -> None:
    tokens = (ROOT / "frontend" / "css" / "00-tokens-shell.css").read_text(encoding="utf-8")
    assert re.search(r"--glass-filter-float:\s*blur\(var\(--glass-blur\)\) saturate", tokens)
    # Written out, it is the token's job now.
    assert not [v for v in _backdrop_values() if v.startswith("blur(var(--glass-blur))")]


def test_no_third_glass_variant_and_the_literals_only_shrink() -> None:
    counts: dict[str, int] = {}
    for value in _backdrop_values():
        if value not in GLASS_TOKENS:
            counts[value] = counts.get(value, 0) + 1
    unknown = {v: n for v, n in counts.items() if v not in LITERAL_BACKDROPS}
    grown = {v: n for v, n in counts.items() if n > LITERAL_BACKDROPS.get(v, 0)}
    assert not unknown and not grown, (
        "a backdrop-filter that is none of the tier tokens "
        f"(DESIGN.md, Glass & materials, rule 1): {unknown or grown}"
    )


def test_the_chat_sidebar_head_is_one_quiet_row():
    """INBOX 578, the owner: "this section in the chat sidebar looks awkward"
    (a filled 81px "+ New" in the head and a 144px "Recent" sort field alone
    on a row under it). The Notes sidebar's shape: the title, then quiet icon
    controls in the one head row. The sort and grouping are one `kebabMenu`
    (`#chat-sidebar-view`, chat-order.js), New chat a quiet labelled row under them, so the tab's one
    filled action stays Send; and the row under the head is the list.
    `scratchpad/ui-sweeps/gl1005.js PART=chathead` measures it."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    start = html.index('<aside class="card sidebar-panel" id="chat-sidebar">')
    aside = html[start : html.index("</aside>", start)]
    head = re.sub(r"<!--.*?-->", "", aside[aside.index('class="row space-between sidebar-head"') : aside.index('<div id="conv-empty"')], flags=re.S)
    #: The empty line sits between the head and the list (the owner,
    #: 2026-10-10: "should that no chats text be at the top not the bottom??").
    between = aside[aside.index('<div id="conv-empty"') : aside.index('<ul id="conversation-list">')]
    assert between.rstrip().endswith("</div>") and between.count("<") == 2
    #: The sort became a `kebabMenu` that also groups (chat-order.js, L-world-class-180): its slot, not a native select.
    assert 'id="chat-sidebar-view"' in head and "<select" not in head
    new = re.search(r'<button id="chat-new"[^>]*>', head).group(0)
    # In words on a row of the list's width (2026-12-22: the third of four 15px glyphs was found by hovering
    # each), and still quiet, so Send stays the tab's one filled action.
    assert 'class="ghost chat-new-row"' in new and "New chat</button>" in head
    assert "chat-new" not in head[: head.index('id="chat-sidebar-view"')] and head.index("</span>") < head.index('id="chat-new"')
    assert head.rstrip().endswith("</div>")
    text = "\n".join(p.read_text(encoding="utf-8") for p in CSS)
    # The old field-under-the-head rule (a 9rem floor) is gone, not overridden.
    bodies = [body for sel, body in _rules(text) if "#chat-sidebar .select-shell" in sel.split(",")]
    assert not any("min-width: 9rem" in body for body in bodies)


def test_a_chat_folder_is_one_row_made_dragged_and_managed_in_one_way():
    """L-chat-300, the owner: drag chats together to group them, a + to make a folder, rename,
    and delete with the choice of keeping the chats. One file draws it (`chat-folders.js`); the
    row is a `.conv-folder` with a `kebabMenu`, the delete is the confirm card with both
    choices and an Undo, the keyboard route is the chat's Move to folder, and the sheet is on
    tokens (no raw px for space or radius)."""
    js = (ROOT / "frontend" / "js" / "chat-folders.js").read_text(encoding="utf-8")
    css = (ROOT / "frontend" / "css" / "chat-folders-lazy.css").read_text(encoding="utf-8")
    assert "kebabMenu(folderMenuItems(folder)" in js and 'className = "conv-folder"' in js
    assert 'smallButton("ph:folder-plus"' in js and 'button.id = "chat-new-folder"' in js
    assert "confirmDialog(" in js and "Also delete" in js and "appendChild(overlay)" not in js and js.count("offerUndo(") >= 3
    assert "li.draggable = true" in js and 'addEventListener("drop"' in js
    order = (ROOT / "frontend" / "js" / "chat-order.js").read_text(encoding="utf-8")
    assert "New folder…" in order and "Manage folders" in order, "the picker is the keyboard route"
    assert "folder" in (ROOT / "frontend" / "js" / "chat-list.js").read_text(encoding="utf-8")
    for line in css.splitlines():
        if re.match(r"\s*(padding|margin|gap|border-radius)[a-z-]*:", line):
            assert "px" not in line, f"a raw pixel size in the folders sheet: {line.strip()}"
    assert "style=" not in js.replace("styles", "")


def test_no_help_panel_is_hand_wired():
    """Every '?' is the `data-help-for` recipe (DESIGN.md): a button naming its
    `.help-body` panel, wired by `initHelpToggles` and nothing else. The older
    shape was a `.graph-help-panel` opened by an `initHelpToggle(buttonId,
    panelId)` call (or its own click, outside-click and Escape listeners, as
    the Graph's was), which put nine popovers on a second code path and a
    second stylesheet. WORLD_CLASS_PLAN A8 moved them all; this keeps them
    moved."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    # A fetched surface's stub lists its ids in `data-ids` (the Graph moved to a file, L-general-1630): a name there is no element.
    assert "graph-help-panel" not in re.sub(r'id="graph-help-panel"|data-help-for="graph-help-panel"|aria-controls="graph-help-panel"|data-ids="[^"]*"', "", html), (
        "a `.graph-help-panel` element: use a `.help-body` panel and `data-help-for`"
    )
    for js in JS:
        text = js.read_text(encoding="utf-8")
        assert not re.search(r"\binitHelpToggle\(", text), f"{js.name}: a hand-wired help pair (initHelpToggle)"
        assert not re.search(r"""getElementById\(["'][\w-]*help[\w-]*["']\)\.classList\.(?:remove|toggle)\(["']hidden["']\)""", text), (
            f"{js.name}: a help panel shown by hand"
        )
    for css in CSS:
        assert ".graph-help-panel" not in re.sub(r"/\*.*?\*/", "", css.read_text(encoding="utf-8"), flags=re.S), (
            f"{css.name}: CSS for a hand-wired help panel"
        )
    # Every trigger that points at a panel through aria-controls and carries
    # the '?' class also carries `data-help-for` for the same panel.
    for button in re.finditer(r"<button[^>]*\bgraph-help-toggle\b[^>]*>", html):
        tag = button.group(0)
        assert "data-help-for=" in tag, f"a '?' with no data-help-for: {tag[:120]}"


def test_an_on_off_row_is_one_recipe_whichever_class_it_carries() -> None:
    """DESIGN.md's recipe index, "An on/off setting": a checkbox `.check-row`
    and a `.setting-check` draw the same row (OPEN.md, Settings and help,
    "Toggle rows onto one recipe (no lavender-filled bars)").

    The fill was unified by the consistency pass (now in the component files: a checked
    checkbox row has no fill, only a hairline between rows), but the gap from
    the switch to its label was not: measured in Settings at 1440,
    `togglerows.js`, 15 `.check-row` switch rows at 6.4px against 8
    `.setting-check` rows at 9.6px, two shapes of one control a scroll apart.
    Both now take `--space-4`, and the switch comes first in the markup as it
    does on screen, so a screen reader meets it in the order the eye does.
    """
    text = "\n".join(p.read_text(encoding="utf-8") for p in CSS)
    assert re.search(
        r'\n\.check-row \{[^}]*\bgap:\s*var\(--space-4\)', text
    ), "a .check-row must take the same --space-4 gap as .setting-check"
    block = text[text.index("label.setting-check,\n.setting-check {"):]
    block = block[: block.index("}")]
    assert "column-gap: var(--space-4)" in block, "the .setting-check gap is --space-4"

    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    for match in re.finditer(r'<label class="setting-check[^"]*"[^>]*>(.*?)</label>', html, re.S):
        inner = match.group(1)
        if 'type="checkbox"' not in inner:
            continue
        assert inner.strip().startswith("<input"), (
            "a .setting-check row leads with its switch: " + inner.strip()[:80]
        )


def test_the_ai_skills_dock_holds_one_row() -> None:
    """INBOX 599, the owner, with the AI skills dock in two rows: "can you
    clean up and redesign this top docks??". Measured with `settingsheads.js`:
    90px and two rows at 1100 and 820 before, one row (50px) at 1440, 1280 and
    1100 after. Three parts, any of which any session after could undo:

    1. the sort is an icon-and-caret picker (`data-select-icon`) and an icon
       picker in a dock is not held to a worded select's 9rem floor;
    2. the kind filter is one worded select (INBOX 665: it was a pill well
       of three whose words left the row under 58rem), its counts on its rows;
    3. the planned two-line break (INBOX 450) waits for a dock under 700px.
    """
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    sort = re.search(r'<select id="skills-sort"[^>]*>', html).group(0)
    assert 'data-select-icon="ph-' in sort
    kind = html[html.index('<select id="skills-kind"'):]
    kind = kind[: kind.index("</select>")]
    assert kind.count("<option ") == 3 and "toolbar-word" not in kind
    css = "\n".join(p.read_text(encoding="utf-8") for p in CSS)
    assert ".dock:has(.toolbar-word) {\n  container: dock / inline-size;" in css
    assert ".dock .select-shell:has(.select-opener-icon) {\n  min-width: 0;" in css
    assert "@container dock (max-width: 700px)" in css
    assert "skills-page" not in css


def test_every_settings_pane_opens_on_its_dock() -> None:
    """DESIGN.md, "A Settings pane's head" (INBOX 599, the owner: "keep doing
    it for the settings pages ... make sure all the design styles across all
    pages and popups are consistent"). Measured with `settingsheads.js` before:
    21 panes opened on a bare 18.4px title row with the '?' at the far right
    and the section index as a second strip under it, Logs on a `.dock` with a
    12px title. After: every pane's head is a `.dock` (title 16px 600, the index
    inside it, the '?' last), one row and one control height at 1440.

    A pane written in the markup opens on `.dock.settings-pane-title`; a pane
    without one gets the same shape from `ensureSettingsPaneTitle`, and the
    dock is what sticks. The index is the pane's own tab row (`.pane-tabs`).
    """
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    html = re.sub(r"<!--.*?-->", "", html, flags=re.S)
    for match in re.finditer(r'<section class="settings-section[^"]*" id="(settings-[a-z]+)">\s*<([a-z]+)([^>]*)>', html):
        pane, tag, attrs = match.groups()
        assert "help-head" not in attrs, f"{pane} opens on a bare help-head row: make it the pane's dock"
        if "dock" in attrs:
            assert tag == "div" and re.search(r'class="dock\b', attrs), pane
    settings = with_pieces("settings.js")
    body = _function_body(settings, "ensureSettingsPaneTitle")
    assert '"dock settings-pane-title"' in body and '"dock-identity"' in body
    title = _css_block("#settings-modal .settings-section > .dock h3")
    # 600 is `.card h3`'s own weight; the size and the ink are this rule's. A step above its groups' heads (2026-12-22).
    assert "var(--text-h3)" in title and "var(--ink)" in title


def test_the_note_edit_form_is_one_composition() -> None:
    """INBOX 606, then 616, the owner: "its better but still needs a more
    modern and professional ui/ux redesign (the note edit form)", "the attach
    a link button doesnt do anything", "there is no padding around the tag
    entries", the folded strip "looks really awkward" and the category
    dropdown is "completely out of place". Measured with `noteedit616.js` at
    1440 and 390, light and dark. Now: one `.note-composer` surface holding
    the title, the properties line (the category chip, then the tag chips and
    the add-tag input, no well and no '#' icon), the strip and the text; under
    it the files and a slim foot: Attach a link and the word count at the
    left, Cancel then the one filled Save at the right. Related is one
    disclosure line, closed."""
    form = _function_body(app_js_text(), "renderEditForm")
    assert 'surface.className = "note-composer note-edit-surface"' in form
    assert "field: tagField" in form and "tagChipsField(tagsInput, {" in form
    assert "ph-hash" not in form and "search-field" not in form
    assert 'chip("", "category note-edit-category"' in form
    assert "meta.append(categoryChip, tagField)" in form
    #: The strip is under the text since L-ui-modernisation-39 (13.2: the text first).
    assert "surface.append(titleInput, meta, textarea, toolbarEl)" in form
    assert "li.append(surface, marginHost, chipsHost, foot)" in form
    assert "foot.append(count, marginBtn, row)" in form
    assert form.index('smallButton("Cancel"') < form.index("    saveButton\n  );")
    panels = (ROOT / "frontend" / "js" / "note-edit-panels.js").read_text(encoding="utf-8")
    assert panels.count('li.insertBefore(panel, li.querySelector(":scope > .note-edit-foot"))') == 2
    assert "foot.prepend(attachButton)" in panels
    rows = unwrapped((ROOT / "frontend" / "js" / "note-panels.js").read_text(encoding="utf-8"))
    #: INBOX 709: the + is inside the note's chip, the chip the one control.
    assert 'chip("", "link entry-related-chip", linkIt)' in rows
    assert 'relChip.setAttribute("aria-label", `Link to ${name}`)' in rows
    assert 'add.className = "ph ph-plus entry-related-add"' in rows
    assert 'smallButton("ph:plus"' not in rows


def test_the_note_edit_forms_attach_a_link_opens_the_picker() -> None:
    """INBOX 616, the owner: "the note edit form attach a link button doesnt
    do anything". It appended a bare select to the References panel, which is
    hidden while the note has none, so the first press drew nothing visible;
    a pick re-ran the panel and added a second Attach button. Now the press
    opens the app's one-thing picker on its Bookmarks source and a pick
    repaints the one panel (`noteeditflow.js`: refs 1, shown 1, one button)."""
    panels = (ROOT / "frontend" / "js" / "note-edit-panels.js").read_text(encoding="utf-8")
    picker = _function_body(panels + "\nfunction ", "openBookmarkAttachPicker")
    assert 'pickLibraryItemDialog("Attach a link", { sources: ["link"] })' in picker
    assert 'createElement("select")' not in picker
    assert "openBookmarkAttachPicker(entry, refresh)" in panels
    related = panels[panels.index("function renderRelatedWhileEditing("):panels.index("function renderNoteBookmarksWhileEditing(")]
    assert "note-edit-related-toggle" in related and "list.hidden = true" in related


def test_a_notes_strip_is_one_icon_row_and_only_capture_folds() -> None:
    """INBOX 616: the folded strip was an empty band with three icons and a
    caret, and B, I, S were typed letters beside Phosphor icons. The note
    strip (Capture's and the edit form's clone) is icons only, at every width.
    **Intent moved 2026-12-01 (the owner: once open it could not be folded
    again, and folded it was an empty grey bar):** Capture's strip
    (`#note-toolbar`) now folds from a visible caret, remembered, and folds to
    a quiet row with no fill; only the edit form's clone (no id) is left out of
    the fold, which is what INBOX 616 protected."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    strip = html[html.index('id="note-toolbar"'):]
    strip = strip[: strip.index("</div>")]
    assert "<strong>B</strong>" not in strip and "<em>I</em>" not in strip
    for icon in ("ph-text-b", "ph-text-italic", "ph-text-strikethrough", "ph-code-simple"):
        assert icon in strip
    docs = _function_body(documents_text(), "applyDocToolbarCollapsed")
    assert 'bar.classList.contains("note-toolbar") && bar.id !== "note-toolbar"' in docs
    assert 'collapsed && !keepsOpen' in docs
    css = (ROOT / "frontend" / "css" / "05-sidebars-themes.css").read_text(encoding="utf-8")
    rule = css.index(".note-toolbar .toolbar-word {")
    assert "@media" not in css[css.rfind("}", 0, rule) : rule]


def test_a_dialog_foot_is_one_height_with_its_filled_action_last() -> None:
    """DESIGN.md, "A popup window or panel": the foot (INBOX 599, the owner:
    "make sure all the design styles across all pages and popups are
    consistent"). The popup census (`popupinv.js`, foot fields) found, at 1440:
    eight `.space-dialog-actions` feet with two button heights (40 and 38, the
    base button size) beside the confirm alert's and the pickers' 32, and the
    Extract and Improve writing feet with the filled action first, at the left.
    Now every dialog foot is `row right space-dialog-actions`: `small` buttons,
    ghosts first, the one filled action last."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    html = re.sub(r"<!--.*?-->", "", html, flags=re.S)
    feet = re.findall(r'<div class="row right space-dialog-actions">(.*?)</div>', html, re.S)
    assert len(feet) >= 12
    for foot in feet:
        buttons = re.findall(r"<button[^>]*>", foot)
        for button in buttons:
            assert re.search(r'class="[^"]*\bsmall\b', button), f"a dialog foot button is not small: {button}"
        kinds = ["ghost" if re.search(r'class="[^"]*\bghost\b', b) else "filled" for b in buttons]
        assert kinds.count("filled") <= 1 and (not kinds.count("filled") or kinds[-1] == "filled"), kinds
    for name in ("note-properties.js", "quick-access.js"):
        code = (ROOT / "frontend" / "js" / name).read_text(encoding="utf-8")
        assert '.className = "ghost small";' in code and '.className = "accent small";' in code, name


#: `p.muted` empty lines not yet on the recipe. Empty since op5-1005 moved the
#: last nine (Documents', Chat's, Ask's, the graph's and the whiteboard's).
EMPTY_LINES_NOT_YET: set[str] = set()


def test_an_empty_line_in_a_small_panel_is_the_recipe():
    """DESIGN.md's recipe index, "An empty line in a small panel" (OPEN.md,
    visual-c; op4-1005). `.empty-state` is a centred block with 2rem of
    padding for a surface whose content area is empty; a short list in a
    glance panel or a Settings section says so in one `.empty-line` instead.
    Measured before: fourteen such lines in four type sizes and five
    margins. Every `<p id="...-empty">` is one of the two recipes, or a
    named one still waiting for its owner."""
    html = re.sub(r"<!--.*?-->", "", (ROOT / "frontend" / "index.html").read_text(encoding="utf-8"), flags=re.S)
    off = set()
    for tag in re.findall(r"<p\b[^>]*>", html):
        ident = re.search(r'\bid="([a-z0-9-]+-empty)"', tag)
        if not ident:
            continue
        found = re.search(r'\bclass="([^"]*)"', tag)
        classes = found.group(1).split() if found else []
        if "empty-line" not in classes and "empty-state" not in classes:
            off.add(ident.group(1))
    assert off <= EMPTY_LINES_NOT_YET, f"an empty line off the recipe: {sorted(off - EMPTY_LINES_NOT_YET)}"
    css = "\n".join((ROOT / "frontend" / "css" / name).read_text(encoding="utf-8") for name in ("07-whiteboard-misc.css", "library-lazy.css"))
    rule = next(body for sel, body in _rules(css) if sel.strip() == ".empty-line")
    for part in ("var(--muted)", "var(--text-md)", "text-align: start", "margin: var(--space-3) 0"):
        assert part in rule, f".empty-line lost {part}"


#: "Nothing here yet" lines the scripts build that are not a small panel's
#: empty line: an empty state's own title, a picker's status, a canvas
#: placeholder, an embed, a row of its own list. Only shrinks.
JS_YET_LINES_OFF_RECIPE = {
    "attach-to.js": "a picker's status line",
    # documents.js split into pieces (L308): the same two lines, moved.
    "documents-check-ai.js": "a `.notice` (no model), a recipe of its own",
    "documents-graph.js": "a plot's placeholder over its canvas",
    "documents-sections.js": "a plot's placeholder over its canvas",
    # library.js split (this branch): the same two lines, moved.
    "library-ocr-tools.js:ocr": "the reading panel's own block (`ocr-empty-title`)",
    "library-readings.js:ocr": "the reading panel's own block (`library-image-ocr-empty`)",
    "notes-list-late.js": "an embed's body, inside the note (moved from markdown.js with the embed)",
    "note-edit-panels.js": "the related panel's whole text",
    "settings-data.js": "a row of the recent-changes list (`li`)",
    "timeline.js": "a day's bucket on the timeline",
    "whiteboard-library.js": "a row of the frames list (`li`)",
}


def test_a_scripted_empty_line_is_the_recipe():
    """L765 (owner decided 2026-11-12: align every empty state to the
    recipe). Inventory: every `.empty-state` in index.html already had an
    icon (or the emblem), an `.empty-title` and one sentence; the gap was the
    lines the scripts build. A `p` that says a panel has nothing "yet" is
    `p.muted.empty-line`, or an `.empty-title`, or named above. Seven were
    a bare `p.muted` in five sizes and margins (saved looks, saved setups,
    map groups, bookmark groups, a note's history, board snapshots, board
    comments)."""
    off = []
    for path in sorted((ROOT / "frontend" / "js").glob("*.js")):
        lines = path.read_text(encoding="utf-8").split("\n")
        for i, line in enumerate(lines):
            said = re.search(r"\b(\w+)\.textContent\s*=\s*[\"'`](?:No |Nothing )[^\"'`]*\byet\b", line)
            if not said:
                continue
            name = said.group(1)
            made = next((re.search(rf"\b{name}\.className\s*=\s*\"([^\"]*)\"", lines[j]) for j in range(i - 1, max(-1, i - 12), -1)
                         if re.search(rf"\b{name}\.className\s*=", lines[j])), None)
            classes = made.group(1).split() if made else []
            if {"empty-line", "empty-title"} & set(classes):
                continue
            key = path.name if path.name in JS_YET_LINES_OFF_RECIPE else f"{path.name}:ocr" if "ocr" in " ".join(classes) else path.name
            if key not in JS_YET_LINES_OFF_RECIPE:
                off.append(f"{path.name}:{i + 1}")
    assert not off, f"an empty line off the recipe (p.muted.empty-line): {off}"
    for name in ("02-chat-graph.css", "library-lazy.css"):
        css = (ROOT / "frontend" / "css" / name).read_text(encoding="utf-8")
        for sel in (".graph-groups-empty", ".wb-comments-empty"):
            for sel_text, body in _rules(css):
                if sel in sel_text:
                    assert "font-size" not in body and "margin" not in body, f"{sel} overrides the recipe"


def test_a_label_on_a_settings_list_row_takes_the_ink():
    """`contrast.js` (op4-1005): "Built-in" on a Settings, Skills row read
    4.27:1 in light, `--muted` on three stacked tints (the fold, the row, the
    label). A label there takes `--ink`, as the ok label already does."""
    css = sheets("01-forms-settings.css", "07-whiteboard-misc.css")
    rule = next(
        body for sel, body in _rules(css)
        if ".entry-list > li > :is(.skill-row, .persona-row) .chip.item-label" in sel
    )
    assert "color: var(--ink)" in rule


def test_the_installed_models_are_model_cards():
    """UI_MODERNISATION_PLAN 444, decision 10 (op4-1005): "the Installed models
    list is the old row list". It is the suggested downloads' own card now
    (`buildModelCard` as a custom model, in the lazy settings-models.js), in
    a `.model-grid`, with no "Installed" badge in a list where every card is
    installed; the boot copy and its fixed-column CSS are gone, and the
    status poll calls it behind a `typeof` guard, as it does the suggested
    list."""
    lazy = unwrapped((ROOT / "frontend" / "js" / "settings-models.js").read_text(encoding="utf-8"))
    body = _function_body(lazy, "renderInstalledModels")
    assert "buildModelCard(model, state)" in body and 'listed: "installed"' in body
    assert "list.dataset.sig === sig" in body, "a poll must not redraw the cards under an open menu"
    assert 'state.installed && !model.listed' in lazy
    boot = with_pieces("ai-tools.js")
    assert "function renderInstalledModels" not in boot
    status = with_pieces("status.js")
    #: Drawn under the one check that the lazy settingsUi file has loaded.
    assert 'if (typeof renderSuggested === "function") {\n      renderInstalledModels(status);' in status
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert '<div id="installed-list" class="model-grid"></div>' in html
    css = (ROOT / "frontend" / "css" / "01-forms-settings.css").read_text(encoding="utf-8")
    assert "#installed-list li" not in css


def test_the_autonomous_override_names_what_it_falls_back_to():
    """444 decision 10 counted "a background-job model chosen in Models and in
    Background tasks" as one setting in two places. They are two (the utility
    model, and the autonomous pass's own override), and the override's
    default now says which model it means, in the per-feature pickers' words
    (INBOX 430): "Same as utility model (currently llama3.2)" (op4-1005)."""
    js = with_pieces("status-settings.js")  # moved off boot with the other Settings pickers (2026-12-06)
    body = _function_body(js, "renderAutonomousModelPicker")
    assert "Same as {name:backgroundModel|low}${fallback ? ` (currently ${fallback})`" in body
    assert "status.utility_model || status.chat_model" in body


def test_the_ocr_toolbars_segment_track_grows_round_its_touch_buttons() -> None:
    """OPEN.md, "the OCR workspace head": the segment's track was 32px while a
    finger's buttons in it were 44, so it sat 12px short and they sat 6px below
    their neighbours. The workspace's one dock has one height for all of it, at
    least a finger's: the track, the zoom's buttons and the presses beside them
    read `--control-h`."""
    css = sheets("ocr-lazy.css")
    at = css.index("@media (pointer: coarse), (max-width: 819.98px) {")
    block = css[at : css.index("\n}\n", at)]
    assert "--control-h: max(var(--control-h-lg), var(--target-min));" in block
    assert re.search(r"\.ocr-zoom > button \{\s*height: var\(--control-h\);", block)
    base = sheets(*FORMER_10)
    assert re.search(r"\.seg \{[^}]*height: var\(--control-h\)", base)


#: **A control inside a rounded container takes the container's tokens**
#: (DESIGN.md, "Controls inside a rounded container"; INBOX 682 and 683, the
#: owner: "the square active goes out of the circular pill"). Each key is a
#: selector as written; each value is the one corner every rule that rounds
#: it may use. The table bar's "Copy | ... | X" drew its buttons with
#: `--radius-inner`, a card surface's concentric corner that is 0 below a 12px
#: corner setting, so a rounded square sat in a capsule.
CONTROLS_IN_ROUNDED_CONTAINERS = {
    ".code-actions > .code-copy": "var(--radius-in-pill)",
    ".code-actions > .menu-wrap > button": "var(--radius-in-pill)",
    ".whiteboard-floating-panel.whiteboard-floating-panel.bottom-right > button": "var(--radius-in-pill)",
    ".timeline-days .timeline-day.ghost.small": "var(--radius-in-choice)",
    ".graph-zoom .graph-zoom-btn": "var(--radius-in-md)",
    ".tabs-line > button": "var(--radius-md)",
}


def test_a_control_in_a_rounded_container_takes_the_container_tokens() -> None:
    found: dict[str, list[str]] = {key: [] for key in CONTROLS_IN_ROUNDED_CONTAINERS}
    for path in CSS:
        for selector, body in _rules(path.read_text(encoding="utf-8")):
            if selector.startswith("@"):
                continue
            radius = re.search(r"(?<![\w-])border-radius\s*:\s*([^;]+)", body)
            if not radius:
                continue
            value = " ".join(radius.group(1).replace("!important", "").split())
            for part in selector.split(","):
                part = " ".join(part.split())
                if part in found:
                    found[part].append(value)
    offenders = []
    for key, want in CONTROLS_IN_ROUNDED_CONTAINERS.items():
        if not found[key]:
            offenders.append(f"{key}: no rule rounds it (expected {want})")
        offenders += [f"{key}: {value} (expected {want})" for value in found[key] if value != want]
    assert not offenders, "a control inside a rounded container off the table:\n  " + "\n  ".join(offenders)


def test_the_contained_corner_tokens_are_defined_from_the_table() -> None:
    tokens = (ROOT / "frontend" / "css" / "00-tokens-shell.css").read_text(encoding="utf-8")
    for name, value in (
        ("--radius-in-pill", "var(--radius-pill)"),
        ("--radius-in-choice", "max(var(--radius-md), calc(var(--radius-choice) - var(--space-1)))"),
        ("--radius-in-md", "max(var(--radius-sm), calc(var(--radius-md) - var(--space-1)))"),
    ):
        got = re.search(rf"{re.escape(name)}\s*:\s*([^;]+);", tokens)
        assert got and " ".join(got.group(1).split()) == value, f"{name} is not {value}"
    design = design_text()
    assert "### Controls inside a rounded container" in design


def test_no_second_level_strip_is_also_a_choice_control() -> None:
    """The class that gave the Documents sidebar's tabs a grey, edged, square
    slab in the flat looks (INBOX 682): `.seg` and `.tabs-line` are two
    recipes, never one element's two classes."""
    page = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    offenders = [
        tag
        for tag in re.findall(r"<[a-z]+\s[^>]*>", page)
        if (classes := re.search(r'class="([^"]*)"', tag))
        and {"seg", "tabs-line"} <= set(classes.group(1).split())
    ]
    assert not offenders, f"an element is both .seg and .tabs-line: {offenders}"


# --- One sidebar row recipe for every rail (INBOX 702) ----------------------------
#: A left rail's rows. Hover is the neutral `--row-hover-bg`, the current row
#: may carry the accent (`--accent-soft`), and the row's ⋯ is a plain ghost
#: icon that fills only under its own pointer. The owner, with two screenshots:
#: "the hover and button styles on the notes sidebar is different from the
#: others. is that intentional??" (a blue-tinted hover on Notes, grey on Chats).
RAIL_ROWS = {
    "#sidebar li": ("#sidebar li.active",),
    "#category-list li": (),
    "#conversation-list li": ("#conversation-list li.active-conv",),
    ".modal-nav button": (".modal-nav button.active",),
}
#: Every `.sidebar-panel` is a rail with rows above, or is named here with why not.
RAIL_PANELS = {
    "sidebar": "Notes categories",
    "chat-sidebar": "Chats",
    "doc-sidebar": "Documents (cards with a resting fill; hover is the next neutral tier)",
    "skills-sidebar": "Skill logs: a log, not a list of rows with a menu",
}
#: Wrappers of a row's ⋯ in a rail; the recipe rule in 04-chat-dock-appearance.css
#: names each.
RAIL_MENUS = ("#category-list li .category-actions", "#conversation-list li .entry-actions", ".doc-item .doc-item-menu")


def _rail_background(body: str) -> str | None:
    found = re.search(r"(?:^|;)\s*background(?:-color)?\s*:\s*([^;]+)", body)
    return " ".join(found.group(1).split()) if found else None


def test_a_rail_row_hovers_neutral_and_the_current_row_is_the_only_accent() -> None:
    css = "\n".join(path.read_text(encoding="utf-8") for path in CSS)
    seen_hover: set[str] = set()
    seen_current: set[str] = set()
    offenders = []
    for selector, body in _rules(css):
        fill = _rail_background(body)
        if fill is None:
            continue
        for part in (p.strip() for p in selector.split(",")):
            for row, currents in RAIL_ROWS.items():
                if part == f"{row}:hover":
                    seen_hover.add(row)
                    if fill != "var(--row-hover-bg)":
                        offenders.append(f"{part} fills {fill}: a rail row hovers var(--row-hover-bg)")
                for current in currents:
                    if part in (current, f"{current}:hover"):
                        seen_current.add(current)
                        if fill != "var(--accent-soft)":
                            offenders.append(f"{part} fills {fill}: the current row is var(--accent-soft)")
    assert not offenders, "\n".join(offenders)
    assert seen_hover >= {"#sidebar li", "#conversation-list li", ".modal-nav button"}, seen_hover
    assert seen_current >= {"#sidebar li.active", "#conversation-list li.active-conv", ".modal-nav button.active"}, seen_current


def test_every_rail_is_a_known_rail() -> None:
    page = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    panels = set(re.findall(r'<aside[^>]*class="[^"]*\bsidebar-panel\b[^"]*"[^>]*id="([\w-]+)"', page))
    panels |= set(re.findall(r'<aside[^>]*id="([\w-]+)"[^>]*class="[^"]*\bsidebar-panel\b', page))
    assert panels == set(RAIL_PANELS), (
        f"sidebar panels {sorted(panels)}; known {sorted(RAIL_PANELS)}: a new rail takes the row recipe "
        "(DESIGN.md, 'A sidebar row') and joins RAIL_ROWS and RAIL_PANELS"
    )


def test_a_rail_rows_menu_is_a_plain_ghost_icon_that_fills_on_its_own_hover() -> None:
    css = sheets("07-whiteboard-misc.css")
    plain = [body for selector, body in _rules(css) if all(menu in selector for menu in RAIL_MENUS) and selector.endswith("button")]
    hover = [body for selector, body in _rules(css) if all(menu in selector for menu in RAIL_MENUS) and re.search(r"button:hover(,|$)", selector)]
    assert plain and hover, "the rail ⋯ recipe rule (04-chat-dock-appearance.css) is missing or no longer names every rail's menu"
    assert _rail_background(plain[0]) == "transparent", "a rail ⋯ has no fill at rest or while its row is hovered"
    assert _rail_background(hover[0]) == "var(--ghost-btn-bg)", "a rail ⋯ fills only under its own pointer"
    assert "border-radius: var(--radius-md)" in plain[0], "the fill stays inside the row's own radius"


#: **Every `.seg` pill inside a popup, by name** (INBOX 715, the owner: "i
#: dont like pills like that in popups"). DESIGN.md's row "A popup that
#: chooses a kind" is a `.tabs-line` tab strip under the head; the New board
#: dialog's Board | Mind map and the icon picker's Emoji | Icons were pills and
#: are strips now. What is left is either a setting's value or a view of one
#: pane (DESIGN.md's `.seg` row: two or three short choices), or a kind switch
#: placed in `docs/roadmap/archive/agent-remaining/board715-1006.md`. The lists only
#: shrink: a new pill in a popup fails here.
SEG_IN_POPUPS = {
    "doc-history-filter": "Earlier versions: All or AI edits, a filter of one list",
    "ocr-zoom": "the OCR workspace's zoom",
    "ocr-view": "the OCR workspace's view of one page",
    "theme-seg": "Settings: a value",
    "fontsize-seg": "Settings: a value",
    "border-style-seg": "Settings: a value",
    "motion-seg": "Settings: a value (Follow the system, Always on, Off; INBOX 1506)",
    "privacy-range": "Settings: a value",
    "log-view-toggle": "Settings: a view of one log",
}
SEG_BUILT_IN_SCRIPT = {
    ("menus.js", "seg seg-compact confirm-seg"): "promptDialog's `segment`, a value",
    ("documents-export.js", "seg"): "the print setup's values",
    ("skills.js", "seg seg-compact chat-skill-pace"): "a skill's pace, a value",
    ("whiteboard-export.js", "seg seg-compact wb-export-seg"): "Export this board: an option's value (the area, the size, where it is saved)",
    ("timeline-calendar.js", "seg seg-compact timeline-cal-span"): "not a popup: the calendar head's view mode (Year, Month, Week, Day)",
    ("dashboard-focus.js", "seg focus-presets-seg"): "not a popup: the focus timer's length, a value (UI_MODERNISATION V8)",
}


class _PopupPills(HTMLParser):
    """Every `.seg` inside a dialog, a `[popover]` or a `role="dialog"`, by id."""

    VOID = {"input", "img", "br", "hr", "meta", "link", "source", "area", "col", "embed", "param", "track", "wbr", "base"}

    def __init__(self) -> None:
        super().__init__()
        self.stack: list[tuple[str, bool]] = []
        self.found: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        popup = tag == "dialog" or "popover" in a or a.get("role") == "dialog"
        if "seg" in (a.get("class") or "").split() and any(p for _, p in self.stack):
            self.found.append(a.get("id") or "?")
        if tag not in self.VOID:
            self.stack.append((tag, popup))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break


def test_a_popup_chooses_a_kind_with_a_tab_strip() -> None:
    """INBOX 715: a popup's kind switch is a `.tabs-line.popup-kinds` with
    `role="tablist"`, its tabs `role="tab"` with `aria-selected`, never a
    `.seg` pill; no new pill appears in a popup, in the markup or in script."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    pills = _PopupPills()
    pills.feed(re.sub(r"<!--.*?-->", "", html, flags=re.S))
    assert set(pills.found) <= set(SEG_IN_POPUPS), sorted(set(pills.found) - set(SEG_IN_POPUPS))
    built = set()
    for path in JS:
        for classes in re.findall(r'\.className = "(seg(?: [^"]*)?)";', path.read_text(encoding="utf-8")):
            built.add((path.name, classes))
    assert built <= set(SEG_BUILT_IN_SCRIPT), sorted(built - set(SEG_BUILT_IN_SCRIPT))
    # The two the owner named are tab strips.
    assert re.search(r'class="tabs-line popup-kinds[^"]*" id="wb-template-kind" role="tablist"', html)
    picker = _js_scope.unwrapped((ROOT / "frontend" / "js" / "icon-picker.js").read_text(encoding="utf-8"))
    assert 'tabs.className = "tabs-line popup-kinds icon-picker-modes"' in picker
    assert 'b.setAttribute("role", "tab")' in picker and '"aria-selected"' in picker
    guide = (ROOT / "frontend" / "js" / "help-chat.js").read_text(encoding="utf-8")
    assert 'seg.className = "tabs-line popup-kinds help-chat-views"' in guide


#: **A Rows line starts with its kind icon** (INBOX 722, the owner: "theres a
#: wierd gap at the start of the library all tab lines view"). With one picture
#: in the list, every row without one reserved a 3rem `::before` slot so the
#: thumbnails would line up, which pushed every other row's icon 63px in
#: (measured: icon at x 75 against a 14px row padding). The thumbnail now sits
#: after the title and the preview, in a slot only the row that has one pays
#: for, so the icon is at the row's own padding on every row.
def test_a_library_row_reserves_no_leading_slot_for_a_thumbnail() -> None:
    css = "\n".join(path.read_text(encoding="utf-8") for path in CSS)
    for selector, body in _rules(css):
        if ".library-list" in selector and "::before" in selector and "content" in body:
            raise AssertionError(f"a Rows line reserves space before its icon: {selector}")
    thumb = [
        body for selector, body in _rules("".join((ROOT / "frontend/css" / name).read_text(encoding="utf-8") for name in ("00-tokens-shell.css", "library-lazy.css")))
        if ".library-list .library-card-thumb" in [part.strip() for part in _unwrap(selector).split(",")]
    ]
    assert thumb, "the Rows thumbnail rule is missing"
    #: The row is a grid now (the 2026-12-22 pass), so "after the title" is a column number, not an `order`.
    column = re.search(r"grid-column\s*:\s*(\d+)", "\n".join(thumb))
    titles = [body for selector, body in _rules((ROOT / "frontend/css/library-lazy.css").read_text(encoding="utf-8")) if selector.startswith(".library-list .library-card-title")]
    title = re.search(r"grid-column\s*:\s*(\d+)", "\n".join(titles))
    assert column and title and int(column.group(1)) > int(title.group(1)), "a Rows thumbnail follows the title; it never leads the row"
    assert "has-thumbs" not in frontend_text("library.js")


#: **The hover tick is a control with its icon, not an empty box** (INBOX 722,
#: the owner: an empty square beside the hovered row's ⋯). It was neither a
#: leftover nor a pin: it is the Library's selection tick (`.library-card-tick`,
#: wired to the bulk bar, labelled "Select <title>"), revealed on hover. Drawn
#: unchecked it was a 28px blank square next to the 28px ⋯, which reads as a
#: control that failed to load. An unchecked tick now shows a faint check, so it
#: says what it is before it is pressed, and it carries a title.
def test_the_library_hover_tick_shows_its_check_and_names_itself() -> None:
    css = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    faint = [
        body for selector, body in _rules(css)
        if ".library-card-tick:not(:checked)::after" in selector
    ]
    assert faint, "an unchecked Library tick draws a faint check (library-lazy.css)"
    assert 'content: ""' in faint[0] and "border-width: 0 2px 2px 0" in faint[0]
    assert re.search(r"border(?:-color)?\s*:[^;]*var\(--(?:muted|faint)", faint[0]) or "border-color: var(--muted)" in faint[0]
    script = frontend_text("library.js")
    assert re.search(r'tick\.className = "library-card-tick";\s*tick\.title = "Select"', script), "the tick names itself on hover"


#: **One ⋯ (INBOX 722, the owner: "meatball buttons have a visible outline, is
#: that consistent with the rest of the app?? i dont think it is").** The app's
#: rule, DESIGN.md's "A ⋯ or ⋮ that opens a menu" row: a plain ghost icon, no fill, edge
#: or shadow at rest, `--ghost-btn-bg` only under its own pointer or while its
#: menu is open, drawn at `--radius-md`. `kebabMenu` gives every opener the one
#: class, `kebab-opener`, and it is styled once in 07-whiteboard-misc.css; a surface
#: that wants its ⋯ dressed differently does not get to say so.
SHARED_OPENER = ":is(button, summary).kebab-opener.icon-only"


def test_the_kebab_opener_is_one_shared_ghost_icon_styled_once() -> None:
    script = with_pieces("sheets-selects.js")
    assert 'opener.classList.add("icon-only", "kebab-opener")' in script, "kebabMenu's opener carries the shared class"

    shared = sheets("07-whiteboard-misc.css")
    named = [(selector, body) for selector, body in _rules(shared) if ".kebab-opener" in selector]
    plain = [body for selector, body in named if ":hover" not in selector]
    at_rest = [body for selector, body in named if ":not(:hover" in selector]
    hover = [body for selector, body in named if ":not(:hover" not in selector and ":is(:hover" in selector]
    assert plain and at_rest and hover, "the shared kebab opener rule (07-whiteboard-misc.css) is missing"
    assert all(_rail_background(body) == "transparent" for body in at_rest), "a ⋯ has no fill at rest"
    rest = "\n".join(plain)
    assert re.search(r"border(?:-color)?\s*:\s*transparent", rest), "a ⋯ has no edge at rest"
    assert re.search(r"box-shadow\s*:\s*none", rest), "a ⋯ has no shadow at rest"
    assert "border-radius: var(--radius-md)" in rest
    assert any(_rail_background(body) == "var(--ghost-btn-bg)" for body in hover), "a ⋯ fills only under its own pointer"

    # No other rule in the app dresses the opener: a selector that names
    # `.kebab-opener`, or the library's ⋯ chip that this replaced, may not set
    # a resting fill, edge or shadow anywhere else.
    for path in CSS:
        for selector, body in _rules(path.read_text(encoding="utf-8")):
            # The shared rule itself (07-whiteboard-misc.css since UI plan 13b).
            if all(part.strip().startswith(SHARED_OPENER) for part in selector.split(",\n")):
                continue
            names_opener = ".kebab-opener" in selector or (
                'button[aria-haspopup="menu"]' in selector and "library-card-menu" in selector
            )
            if names_opener and re.search(r"(?:^|;)\s*(?:background(?:-color)?|border(?:-color)?|box-shadow)\s*:", body):
                raise AssertionError(f"{path.name}: {selector} dresses the ⋯ opener; styled once, under {SHARED_OPENER}")


#: **A rail row's ⋮ overlays the row; it never reserves a column** (INBOX 722,
#: the owner: "there's quite a big gap on the right side of the chat sidebar
#: chat items"). Measured at rest before: a chat's title 34px and a Documents
#: title 33px short of the row's padding edge (the hidden ⋮ still held a flex
#: item, and a 2rem `padding-right`, open); the Notes categories rail was
#: already right (its `.category-actions` is absolute and the count is the last
#: thing in the row). Now every rail's menu is absolutely placed, the row keeps
#: only its own padding, and the words fade under the ⋮ while it shows.
def test_a_rail_rows_title_takes_the_full_width_and_its_menu_overlays_it() -> None:
    css = "\n".join(path.read_text(encoding="utf-8") for path in CSS)

    def declared(selector: str, prop: str) -> list[str]:
        return [
            re.search(rf"(?:^|;)\s*{prop}\s*:\s*([^;]+)", body).group(1).strip()
            for sel, body in _rules(css)
            if selector in [part.strip() for part in _unwrap(sel).split(",")] and re.search(rf"(?:^|;)\s*{prop}\s*:", body)
        ]

    assert "absolute" in declared("#conversation-list li .entry-actions", "position"), "a chat row's ⋮ overlays the row"
    assert "absolute" in declared("#category-list li .category-actions", "position") or "absolute" in declared(".category-actions", "position")
    assert "absolute" in declared(".menu-wrap.doc-item-menu", "position"), "a Documents row's ⋮ overlays the row"
    # On a touch screen it was opacity 0 there, and the words faded short of it: the show rule needs the hide rule's
    # weight, and the line under the title the row's width.
    touch = css[css.index("were a blank 44px the row's words faded under") :]
    assert touch[touch.index("*/") + 2 :].split("}")[0].split() == [".menu-wrap.doc-item-menu", "{", "opacity:", "1;"]
    assert "stretch" in declared(".doc-item-meta", "align-self")
    # No right padding held back for the ⋮: the row keeps its own 0.6rem, the
    # old `var(--space-9)` (2rem) reservation is gone.
    #: Written as longhands since the row's rule moved to library-lazy.css (L-ui-modernisation-51).
    paddings = declared(".doc-item-button", "padding") + declared(".doc-item-button", "padding-right")
    assert paddings and all("space-9" not in value for value in paddings), "the Documents row reserves a column for its ⋮"
    # The words fade under the ⋮ rather than stopping short of it.
    fades = [body for sel, body in _rules(css) if "#conversation-list li" in sel and "mask-image" in body]
    assert fades, "the end of a chat's title fades under its ⋮"
    assert any(":hover" in sel and "doc-item" in sel for sel, body in _rules(css) if "mask-image" in body)


def test_a_note_cards_details_line_ends_the_card_and_keeps_the_space_before_edited() -> None:
    """INBOX 760, the owner: "you still havent fixed the positioning of the
    dates and times". The wiki-link row, the why line and the review answers
    are built after `.entry-meta`, so a card with links showed its time 48px
    (one row) to 113px (three, at 390) above the card's foot against 7.4px on
    a card with none (`scratchpad/ui-sweeps/carddate.js`, retired: `git show 625b385:scratchpad/ui-sweeps/carddate.js`). Card view is a
    column flex whose details line has the last `order`, and the "· edited"
    suffix is spaced by the date's own gap, because its leading space collapses
    inside that inline flex box (a no-break space was 3px, under the 4px step)."""
    css = sheets("01-forms-settings.css", "02-chat-graph.css", "07-whiteboard-misc.css")
    card = "#entry-list:not(.is-rows) > li"
    rules = list(_rules(css))

    def body(selector: str) -> str:
        return "\n".join(b for s, b in rules if s == selector)

    assert re.search(r"display\s*:\s*flex", body(card)) and re.search(r"flex-direction\s*:\s*column", body(card))
    meta = body("#entry-list > li:not(.list-window-sentinel) > .entry-meta.entry-meta")
    assert re.search(r"order\s*:\s*1\b", meta), "the details line is last in card view"
    parts = body(f"{card}:not(.list-window-sentinel) > :not(.entry-meta, .entry-title)")
    assert re.search(r"margin-bottom\s*:\s*0\b", parts), "flex margins do not collapse, so the parts drop theirs"
    assert "!important" not in "\n".join([body(card), meta, parts])
    # The row view is a grid placed by explicit cell; the card rule must not reach it.
    assert ":not(.is-rows)" in card
    # The suffix keeps a space in its text (for reading aloud and copying); the
    # flex box collapses it, so the date's gap is what is seen.
    date = next(b for s, b in _rules(sheets("06-timeline-dialogs.css")) if s == ".entry-meta > .entry-date")
    assert re.search(r"(?<![\w-])gap\s*:\s*var\(--space-1\)", date)
    assert 'textContent: " · edited"' in ((ROOT / "frontend" / "js" / "note-cards.js").read_text(encoding="utf-8") + (ROOT / "frontend" / "js" / "entry-card.js").read_text(encoding="utf-8"))
    # The phone rule that hides the suffix is still there.
    assert re.search(r"display\s*:\s*none", body(".entry-meta.note-meta .entry-edited"))
def test_the_no_model_notice_is_one_row_on_the_notice_recipe() -> None:
    """INBOX 767 (the owner, 2026-10-10): the Chat tab's no-model line was "ugly
    and on multiple rows": a long sentence, then the button and the close on a
    second row, in a box of its own.

    So it is the notice recipe now, in the recipe's order: the plug icon as the
    first child (built by `setLabel` on the container, so `.notice > .ph`
    styles it), one short sentence, the button, the close last. The long
    explanation moved to the button's `title`.
    """
    status = app_js_text()
    start = status.index("function renderAiOfflineNotice(")
    body = status[start : status.index("\n}\n", start)]
    assert 'setLabel(container, "ph:plugs")' in body  # the row's order is run in tests/test_ui_1017b.py
    assert 'text.className = "ai-offline-text"' in body

    #: Every container draws the recipe's box, so none keeps a private one.
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    for ident in ("chat-offline", "ask-offline", "draft-offline", "command-palette-offline"):
        assert re.search(rf'id="{ident}" class="ai-offline-note notice hidden"', html), ident
    #: The dashboard's digest built one too until owner-1026b K3, when the
    #: digest stopped needing a model; any offline box it builds is the recipe's.
    dashboard = with_pieces("dashboard.js")
    built = re.findall(r'offline\.className = "([^"]+)"', dashboard)
    assert all(c == "ai-offline-note notice hidden" for c in built), built

    #: One short sentence per surface (under 90 characters), no exclamation mark.
    #: The palette's line uses `getElementById`: `$` would build its surface template at boot (X15).
    sentences = re.findall(r'renderAiOfflineNotice\(\s*(?:\$|document\.getElementById)\("[a-z-]+"\),\s*"([^"]+)"', status)
    assert len(sentences) == 4, sentences
    for sentence in sentences:
        assert len(sentence) < 90 and "!" not in sentence, sentence

    css = "\n".join(path.read_text(encoding="utf-8") for path in CSS)
    row = re.search(r"\n\.ai-offline-note\.notice \{(.*?)\n\}", css, re.S)
    assert row and "align-items: center" in row.group(1), ".ai-offline-note.notice has no row rule"
    assert re.search(r"\n\.ai-offline-text \{[^}]*flex: 1 1 12rem;[^}]*min-width: 0", css), (
        "the sentence takes the spare width and can shrink, or the button is pushed out of the box"
    )
    #: `.notice` does not wrap; this row alone wraps, so the action steps to a
    #: second row when the words would be squeezed under 12rem (mono, a narrow card).
    notice = re.search(r"\n\.notice \{(.*?)\n\}", css, re.S).group(1)
    assert "flex-wrap" not in notice and "flex-wrap: wrap" in row.group(1)
    phone = re.search(r"@media \(max-width: 599\.98px\) \{\s*\.ai-offline-note\.notice \{(.*?)\n  \}(.*?)\n\}\n", css, re.S)
    assert phone and "display: grid" in phone.group(1), "under 600px (599.98px) the row is a grid"
    assert re.search(r"\.icon-only\) \{[^}]*grid-area: 2 / 2", phone.group(2)), "the button sits under the sentence"
    assert re.search(r"\.ai-offline-note > \.notice-end \{[^}]*grid-area: 2 / 3", phone.group(2)), (
        "the eye and the close sit beside the button, so the sentence has the whole first row"
    )




def test_what_a_field_was_read_as_is_one_chip_row() -> None:
    """DESIGN.md, "What a field's words were read as" (CHAT_PLAN decision 50):
    the chips under a field come from quickadd.js alone, and no surface asks
    the reading route for itself, so every field reads, asks and saves the
    same way."""
    own = {"quickadd.js"}
    builders = [p.name for p in JS if p.name not in own and "qa-chips" in p.read_text(encoding="utf-8")]
    assert not builders, f"a chip row built outside quickadd.js: {builders}"
    #: One chip per field (L-ui-modernisation-642): the editor is the chip's
    #: pencil and the app's picker, never a second set of controls in the row.
    edit = (ROOT / "frontend" / "js" / "quickadd-edit.js").read_text(encoding="utf-8")
    assert 'chip("ph:pencil-simple", "tag qa-chip-edit"' in edit and "qa-chip-host" in edit
    assert "shown.has(field)" in edit, "a field with a read chip must not get an add chip too"
    readers = [
        p.name
        for p in JS
        if p.name not in own and re.search(r"""["'`]/(?:api/)?read\?""", p.read_text(encoding="utf-8"))
    ]
    assert not readers, f"a surface asking /read itself rather than through quickAddAttach: {readers}"
# Phase 12 decisions 2 and 3 (UI_MODERNISATION_PLAN; DESIGN.md, the ten rules
# 4 and 6) had an icon button answer hover with its glyph alone; the owner
# retired that on 2026-10-10 (INBOX 784/788): every button takes the one quiet
# box, `test_every_button_answers_hover_with_the_same_quiet_box` below.
_NOT = re.compile(r":not\((?:[^()]|\([^()]*\))*\)")


def _served_rules():
    from tessellate.api.asset_strip import strip_for_path

    for path in CSS:
        served = strip_for_path(path.name, path.read_bytes()).decode("utf-8")
        served = re.sub(r"@(media|supports|container)[^{]*\{", "", served)
        for m in re.finditer(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", served):
            yield path.name, [s.strip() for s in m.group(1).split(",")], m.group(2)


#: The fills a button's hover may paint: the quiet tokens the recipe names (a
#: tonal button's `--ghost-btn-bg`, a status item's `--chip-bg`, a row's veil,
#: a surface step, the filled
#: button's own deeper step).
_BUTTON_HOVER_OK = re.compile(
    r"^(transparent|none|var\(--(ghost-btn-bg|ghost-btn-bg-hover|surface-2|chip-bg|hover-veil|row-hover-bg|accent-surface-hover|button-ground)\)"
    r"|linear-gradient\(var\(--hover-veil\), var\(--hover-veil\)\)(?: var\(--[a-z-]+\))?)\s*(!important)?$"
)


def test_every_button_answers_hover_with_the_same_quiet_box() -> None:
    """INBOX 784/788, the owner: "not all buttons have the same hover states ...
    all the ui styles across the app need to be consistent". An icon button used
    to answer hover with its glyph's colour and no box (Phase 12 decision 2) while
    a labelled button beside it took a box; the top bar showed both. One recipe now
    (DESIGN.md, "One hover for every button"): a quiet fill from the recipe's
    tokens, the glyph to full ink, and the accent colour kept for what is chosen.
    The tokens an icon's hover paints are no longer nulled, and no icon selector's
    hover is a colour change alone."""
    forms = (ROOT / "frontend" / "css" / "01-forms-settings.css").read_text(encoding="utf-8")
    #: `button:is(...)` and `summary:is(...)` may stand apart: a type keeps the rule out of
    #: the universal bucket (L-ui-modernisation-465); the shared fill is the same rule.
    assert not re.search(r"(?::is\(button, summary\)|button|summary):is\(\.icon-only[^{]*\{[^}]*--hover-veil: transparent", forms), (
        "an icon button's hover tokens are nulled again: that is the glyph-only grammar the owner retired"
    )
    assert not re.search(r":is\(\.icon-only, \.icon-button[^)]*\):is\(:hover, :focus-visible\) \{\s*--ink: var\(--accent-text\)", forms)
    assert re.search(r"(?::is\(button, summary\)|button):is\(\.icon-only, \.icon-button[^{]*\{\s*--ghost-btn-bg: var\(--hover-veil\)", forms), (
        "borderless buttons share one fill, the veil (the bell and 'All spaces' measured 0.12 and 0.07 side by side)"
    )
    assert re.search(
        r":is\(button, summary\)\.ghost:is\(\.icon-only, \.icon-button\)[^{]*:is\(:hover, :focus-visible, \[aria-expanded=\"true\"\]\) \{\s*background: var\(--ghost-btn-bg\)",
        forms,
    ), "the icon button's hover fill is gone from 01-forms-settings.css"
    bad = []
    for name, sels, body in _served_rules():
        #: `:not(:hover)` is a rest rule, not a hover rule; and the image tile's
        #: chip sits on a photograph, where a translucent quiet box vanishes on a
        #: white one (2026-10-27), so its lit states are opaque by design
        #: (tests/test_small_fixes_1027.py pins them).
        hits = [
            s
            for s in sels
            if ":hover" in _NOT.sub("", s)
            and re.search(r"\.icon-(only|button)\b", _NOT.sub("", s))
            and ".library-image-tile .library-image-actions" not in s
        ]
        if not hits:
            continue
        values = re.findall(r"(?:^|;)\s*background(?:-color)?\s*:\s*([^;]+)", body)
        for value in values:
            if not _BUTTON_HOVER_OK.match(value.strip()):
                bad.append(f"{name}: {hits[0][:80]} -> background {value.strip()[:40]}")
        color = re.search(r"(?:^|;)\s*color\s*:\s*([^;]+)", body)
        if color and not values and "accent" in color.group(1):
            bad.append(f"{name}: {hits[0][:80]} -> only the glyph goes to {color.group(1).strip()[:30]}")
    assert not bad, "an icon button's hover departs from the one recipe (DESIGN.md, One hover for every button):\n" + "\n".join(bad)


def test_the_dashboards_search_doorway_answers_hover_with_the_box() -> None:
    """`.dash-find` was the one button answering hover with its glyph and an
    accent edge. It takes the veil box and full ink like every other button."""
    bad = []
    found = 0
    for name, sels, body in _served_rules():
        if not any("dash-find" in s and (":hover" in s or ":focus-visible" in s) for s in sels):
            continue
        found += 1
        if "--hover-veil" not in body:
            bad.append(f"{name}: {sels[0][:70]} has no veil")
        if re.search(r"border-color\s*:\s*var\(--accent", body):
            bad.append(f"{name}: {sels[0][:70]} answers with the accent edge")
    assert found >= 2 and not bad, "\n".join(bad) or "the .dash-find hover rules are gone"


def test_a_backlink_row_action_is_the_quiet_row_action() -> None:
    """The unlinked mention's Link (Connections and a document's panel) was a
    bordered ghost button. It is the list row's action: no edge or fill at
    rest, the veil on hover, like the insight verdicts."""
    css = (ROOT / "frontend" / "css" / "05-sidebars-themes.css").read_text(encoding="utf-8")
    m = re.search(r"\.doc-backlink-foot > button\.doc-backlink-action \{([^}]*)\}", css)
    assert m, "the backlink action's row recipe is gone"
    assert re.search(r"border:\s*0", m.group(1)) and "background: transparent" in m.group(1)
    assert re.search(r"doc-backlink-action:is\(:hover, :focus-visible\):not\(:disabled\) \{\s*background: var\(--hover-veil\)", css)


def test_every_help_trigger_is_one_shape() -> None:
    """The owner: "Some tooltip buttons are circles and some are rounded squares"."""
    round_ = []
    for name, sels, body in _served_rules():
        if not any(re.search(r"graph-help-toggle|data-help-for", s) for s in sels):
            continue
        for value in re.findall(r"(?:^|;)\s*border-radius\s*:\s*([^;]+)", body):
            if re.search(r"50%|999|radius-pill", value):
                round_.append(f"{name}: {sels[0][:70]} -> {value.strip()}")
    assert not round_, "a help trigger is drawn round; it takes the button radius:\n" + "\n".join(round_)


def test_a_date_or_time_field_is_the_picker_recipe() -> None:
    """Phase 12 decision 5: the page's date and time fields are enhanced at boot,
    keep their native value (a write repaints, a focus lands on the face) and
    read typed words with `ai/when`, never a second picker built by hand."""
    selects = with_pieces("sheets-selects.js")
    boot = selects[selects.index("function watchForSelects()"):]
    boot = boot[: boot.index("bodyNodesAdded.records.push")]
    assert 'querySelectorAll(\'input:is([type="date"], [type="time"], [type="datetime-local"])\')' in boot and "enhanceDateField(field)" in boot
    body = selects[selects.index("function enhanceDateField(input)"):]
    body = body[: body.index("\n}\n")]
    for need in ('Object.defineProperty(input, "value"', "input.focus = (options) => opener.focus(options)",
                 'ensureModule("dateField")', "dateFieldWire(input, opener, panel, label, isTime)"):
        assert need in body, need
    panel = (ROOT / "frontend" / "js" / "date-field.js").read_text(encoding="utf-8")
    for need in ("wireHelpPopover(opener, panel)", '"/reminders/when"', '"timeline-monthpop-grid"'):
        assert need in panel, need
    others = [p.name for p in JS if p.name != "date-field.js" and "/reminders/when" in p.read_text(encoding="utf-8")]
    assert not others, f"a second typed-date reader: {others}"


def test_an_insights_verdicts_are_one_compact_pair_on_the_sentences_row() -> None:
    """INBOX 782, the owner: "redesign the confirm and not right buttons ... and
    any other similar instances of them across the app". Chat's pattern lines
    and Tidy's Patterns draw them with `insightLine` (status.js); the
    dashboard's ⋯ takes the same two items from `insightVerdictItems` (status-late.js). No
    other file words the pair, and the pair is quiet (no edge, no fill at
    rest), not two full-size bordered buttons under the sentence."""
    status = with_pieces("status.js")
    assert "function insightLine(" in status and "function insightVerdicts(" in with_pieces("status-late.js")
    assert "function insightVerdictItems" in with_pieces("status-late.js")
    copies = []
    for path in JS:
        text = path.read_text(encoding="utf-8")
        code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("//"))
        if path.name != "status-late.js" and re.search(r"""["'](?:ph:x )?Not right["']""", code):
            copies.append(path.name)
        if path.name not in ("status.js", "status-late.js") and "insightVerdicts(" in code:
            copies.append(f"{path.name} calls the pair directly: use insightLine")
    assert not copies, f"the Confirm and Not right pair is drawn in one place; also in: {copies}"
    css = "\n".join(
        m.group(0) for m in re.finditer(r"\.insight-verdict\s*\{[^}]*\}", (ROOT / "frontend" / "css" / "04-chat-dock-appearance.css").read_text(encoding="utf-8"))
    )
    assert "border: 0" in css and "background: transparent" in css, "the pair is quiet at rest"
    for name in ("chat-turn.js", "tidy.js"):
        assert "insightLine(" in frontend_text(name), name


def test_a_changed_setting_is_marked_by_the_rows_recipe():
    """DESIGN.md, "A setting changed from its default" (WORLD_CLASS_PLAN 25f).

    One file marks a changed row and draws its reset; a second marker or a
    reset built elsewhere would be two looks for one fact.
    """
    rows = (ROOT / "frontend" / "js" / "settings-rows.js").read_text(encoding="utf-8")
    assert 'button.className = "icon-only ghost small setting-reset"' in rows
    assert 'rowEl.classList.toggle("setting-modified", modified)' in rows
    others = [p.name for p in JS if p.name != "settings-rows.js" and "setting-modified" in p.read_text(encoding="utf-8")]
    assert not others, f"a changed setting marked outside settings-rows.js: {others}"
    css = "\n".join(p.read_text(encoding="utf-8") for p in CSS)
    #: The bar sits in the gutter, outside the text edge (the owner,
    #: 2026-10-11: an inset bar on the text edge clashed with the label).
    rule = re.search(r"#settings-modal \.setting-modified::before \{([^}]*)\}", css)
    assert rule and "background: var(--accent-text)" in rule.group(1)
    #: One token from a plain row's text edge; a padded row (switch, check)
    #: is one padding nearer, so every recipe's bar lands on one x (INBOX
    #: 1610; intent moved by 1696 c: two gutters sat on the group's border;
    #: tests/test_settings_row_bar.py).
    assert "inset-inline-start: calc(-1 * var(--setting-bar-inset))" in rule.group(1) and "border:" not in rule.group(1)


def test_one_calendar_grid_of_dom_cells() -> None:
    """TIMELINE_PLAN section 9 (decisions 14, 15, 16, 19): the app has one
    calendar, the Timeline's, drawn by timeline-calendar.js as DOM cells in a
    CSS grid (no SVG), every day through `timelineCalCell`, three rows and a
    "+n" in a month cell, and its keys and drags on one delegated listener
    each on the view's box, never one per cell. The reminders tab opens it
    rather than drawing a month of its own."""
    cal = _js_scope.unwrapped((ROOT / "frontend" / "js" / "timeline-calendar.js").read_text(encoding="utf-8"))
    assert "const TIMELINE_CAL_ROWS = 3;" in cal
    #: A press on a day opens it, and the written notes are chips with titles
    #: wherever the cell has the room (the owner, 2026-10-11): fitted by
    #: measuring, never by a count that ignores the cell's height.
    assert "function timelineCalPick(" in cal and "timelineCalPick(cell.dataset.calDay)" in cal
    assert 'event.key === "Enter" || event.key === " "' in cal
    assert "timelineCalFit(grid)" in cal and "cell.clientHeight" in cal
    assert "<svg" not in cal and "createElementNS" not in cal, "the calendar is DOM cells, not SVG"
    assert cal.count('className = "timeline-cal-cell"') == 1, "every day is built by timelineCalCell"
    for event in ("keydown", "dragstart", "dragover", "drop"):
        assert len(re.findall(rf'addEventListener\("{event}"', cal)) == 1, event
    code = app_js_text()
    assert "function renderReminderCalendar" not in code, "one calendar (decision 19)"
    assert 'timelineCalendarCall("timelineCalendarReminders")' in code
    others = [p.name for p in JS if p.name != "timeline-calendar.js" and re.search(r"class(?:Name)?\s*=\s*[\"'][^\"']*-cal-grid", p.read_text(encoding="utf-8"))]
    assert not others, f"a second month grid: {others}"


def test_web_results_are_one_fold_read_in_place():
    """CHAT_PLAN decision 66 (INBOX 810): web results are one fold in the
    Thinking fold's look, a page read in place as text, built in one place."""
    text = frontend_text("ask-compose.js")
    body = text[text.index("function renderWebSources"):text.index("//: The digest's one offer")]
    assert 'fold.className = "agent-step web-fold"' in body and 'summary.className = "fold-summary"' in body
    assert "/websearch/read?url=" in body and "innerHTML" not in body and "iframe" not in body
    builders = [p.name for p in (ROOT / "frontend/js").glob("*.js") if "web-fold" in p.read_text(encoding="utf-8")]
    assert builders == ["ask-compose.js"], builders


def test_why_this_answer_is_one_fold_built_once():
    """CHAT_PLAN B30: how an answer was made is one fold in the Thinking
    fold's look, its lines text (never markup), built in one place."""
    text = frontend_text("ask-compose.js")
    start = text.index("function renderAskWhy")
    body = text[start:text.index("\n}\n", start)]
    assert 'fold.className = "agent-step why-fold"' in body and 'summary.className = "fold-summary"' in body
    assert "innerHTML" not in body and "textContent" in body
    builders = [p.name for p in (ROOT / "frontend/js").glob("*.js") if "why-fold" in p.read_text(encoding="utf-8")]
    assert builders == ["ask-compose.js"], builders


def test_answer_shape_is_lifted_in_one_place():
    """CHAT_PLAN decision 71: a count's figure and a who card are lifted from
    the rendered answer in one function, on tokens, without markup strings."""
    text = frontend_text("ask-digest.js")
    body = text[text.index("function digestShape"):text.index("//: **Short by default, More expands**")]
    assert 'className = "digest-figure"' in body and 'className = "digest-card"' in body
    assert "innerHTML" not in body and "setLabel(head" in body
    css = (ROOT / "frontend/css/ask-compose-lazy.css").read_text(encoding="utf-8")
    card = css[css.index(".digest-card {"):css.index("}", css.index(".digest-card {"))]
    for token in ("var(--surface-2)", "var(--border)", "var(--radius-md)", "var(--space-3)"):
        assert token in card, token
    builders = [p.name for p in (ROOT / "frontend/js").glob("*.js") if "digest-card" in p.read_text(encoding="utf-8")]
    assert builders == ["ask-digest.js"], builders
    more = text[text.index("function digestMore"):]
    assert 'className = "linklike digest-more"' in more and "aria-expanded" in more and ".hidden = true" in more
    ask = frontend_text("answer-kit.js")
    assert "digestShape(answerEl, support.shape, support.figure)" in ask and "digestMore(answerEl, support.more)" in ask


# A note's or document's name is shown through one helper (INBOX 820, the
# owner: layers "and potentially other places in the app dont handle inline md
# rendering or cut it out"; a board's Layers row read "Note card: **Current
# Commit..."). `noteNamePlain(content, limit)` in chat-attach.js drops the
# frontmatter, takes the first line with words and turns its Markdown into the
# words it means. A hand-rolled `.split("\n")[0]` on a note's content hands the
# reader the stored syntax, so each remaining one is named here with why it is
# not a name; a new one fails the build.
FIRST_LINE_SPLIT = re.compile(r'\.split\("\\n"\)\[0\]')
FIRST_LINE_NOT_A_NAME = {
    "answer-ground.js": 1,  # a figure caption's own words, not a note (placeAnswerFigures, moved from capture-ask.js)
    "documents-code-check.js": 1,  # a parser message (split out of documents-code.js, L-world-class-914)
    "documents-code-run.js": 1,  # a run message
    "documents-code-tools.js": 1,  # a search seed from code
    "documents-codekit.js": 2,  # a snippet's first line of code
    "documents-prose-fill.js": 1,  # a prose-check option's text (split out of documents-prose.js)
    "documents-wiring.js": 1,  # a placeholder (note surfaces, moved out of documents.js, L-documents-117)
    "editor.js": 1,  # the link target a [[wiki link]] resolves by (stored words, brackets stripped)
    "quick-note.js": 1,  # the quick-note field's own typed title
}


def test_a_note_is_named_through_note_name_plain_not_its_first_line() -> None:
    found: dict[str, int] = {}
    for path in JS:
        text = "\n".join(line for line in path.read_text(encoding="utf-8").splitlines() if not line.lstrip().startswith("//"))
        count = len(FIRST_LINE_SPLIT.findall(text))
        if count:
            found[path.name] = count
    assert found == FIRST_LINE_NOT_A_NAME, (
        f"a first-line split on content outside noteNamePlain: {found} (allowed {FIRST_LINE_NOT_A_NAME}); "
        "name a note with noteNamePlain(content, limit) (chat-attach.js)"
    )


def test_note_name_plain_is_defined_once_and_used_by_the_name_sites() -> None:
    text = with_pieces("chat-attach.js")
    assert len(re.findall(r"^function noteNamePlain\(", text, flags=re.M)) == 1
    used = {p.name for p in JS if "noteNamePlain(" in frontend_text(p.name)}
    for name in ("whiteboard.js", "dashboard.js", "graph.js", "entry-menu.js", "palette.js", "notes-list.js", "phone-gestures.js"):  # note-cards.js name site moved to entry-menu.js (L611)
        assert name in used, name


# --- INBOX 803: the quiet tier in a card, a disclosure row, a counted chip -----------


def _forms_css() -> str:
    return (ROOT / "frontend" / "css" / "01-forms-settings.css").read_text(encoding="utf-8")


def test_a_ghost_in_a_card_is_quiet() -> None:
    """The owner (INBOX 803): "Im still iffy about the design use of these
    buttons styles in some places", three times over, each a tinted bordered
    box inside a card or a panel. One rule draws the quiet tier for every
    ghost in a card that is not a dialog, at the tonal rule's own weight
    (`:where`), with the same tint under the pointer and the keyboard."""
    css = _forms_css()
    head = ":where(.card) button.ghost:where(:not(:is(dialog, .modal-card, .modal) *))"
    #: INBOX 1580, "hard to tell that it's a button": the card's ghost and `.quiet` are one rule. Its words were the accent
    #: until 2026-12-26 (L-ui-modernisation-6951); now they are ink and the fill at rest is what says it is a button.
    rest = re.search(re.escape(head) + r",\s*button\.ghost\.quiet \{([^}]*)\}", css)
    assert rest and "border-color: transparent" in rest.group(1) and "background: var(--btn-fill)" in rest.group(1)
    assert "color: var(--ink)" in rest.group(1)
    assert re.search(
        re.escape(head) + r":hover,\s*" + re.escape(head) + r":is\(:focus-visible, :has\(:focus-visible\)\),\s*button\.ghost\.quiet:hover,[^{]*\{[^}]*--ghost-btn-bg",
        css,
    )
    assert css.index(head) > css.index("button.ghost:hover,"), "after the tonal rule, so it wins on order"


def test_a_disclosure_is_a_row_not_a_boxed_button() -> None:
    css = _forms_css()
    assert re.search(r"button\.ghost\.disclosure-row \{[^}]*width: 100%[^}]*border-color: transparent[^}]*background: none", css)
    assert re.search(r"button\.ghost\.disclosure-row:hover,\s*button\.ghost\.disclosure-row:is\(:focus-visible", css)
    assert '"ghost small disclosure-row night-kind-toggle"' in with_pieces("dashboard.js")


def test_a_counted_filter_is_a_chip() -> None:
    body = _function_body(canvas_text(), "gcFilterChip")
    assert 'chip(label, "tag graph-filter-chip", onClick)' in body
    assert "library-chip" not in body.replace("library-chip-count", "")


# --- INBOX 804/810/813: row actions, a set to start, bar controls -------------------


def _css_all() -> str:
    return "\n".join(p.read_text(encoding="utf-8") for p in CSS)


def test_a_rows_repeated_action_is_quiet_and_two_fold_into_its_menu() -> None:
    """DESIGN.md, Row actions (INBOX 810): a column of thirty-one bordered
    "Change" buttons was the loudest thing in the Shortcuts pane. A repeated
    action is a quiet text button and a destructive one is muted until aimed at.
    The rule moved on 2026-12-26 (DESIGN.md, "At rest"): two or more are all in
    the ⋯, the first also beside it on hover; before, three folded behind a
    first that was always drawn. The quiet button stands on the soft fill since
    L-ui-modernisation-6951, the same day."""
    body = _function_body(with_pieces("sheets-selects.js"), "rowActions")
    assert 'b.classList.add("quiet")' in body and 'b.classList.add("danger")' in body
    assert "actions.length < (answer ? 3 : 2)" in body and "kebabMenu(answer ? actions.slice(1) : actions, ariaLabel)" in body
    css = _forms_css()
    assert re.search(r"button\.ghost\.quiet \{[^}]*border-color: transparent;[^}]*background: var\(--btn-fill\)", css)
    assert re.search(r"button\.ghost\.quiet\.danger \{[^}]*color: var\(--muted\)", css)
    assert re.search(
        r"button\.ghost\.quiet\.danger:hover,\s*button\.ghost\.quiet\.danger:is\(:focus-visible, :has\(:focus-visible\)\) \{[^}]*color: var\(--error\)",
        css,
    )
    # The learned row (rowActions(acts, ...)) moved to settings-controls.js with the Learned section, 2026-11-02.
    for name, needle in (("settings-controls-learned.js", "rowActions(acts, "), ("settings-data.js", "rowActions([")):
        assert needle in (ROOT / "frontend" / "js" / name).read_text(encoding="utf-8"), name


def test_a_shortcuts_keys_are_its_rebind_button() -> None:
    """The key chip is the button (title "Change"); no column of Change."""
    body = _function_body((ROOT / "frontend" / "js" / "shortcut-sheet.js").read_text(encoding="utf-8"), "buildShortcutList")
    assert '"ghost small quiet shortcut-key"' in body and "change.append(combo, pen)" in body
    assert 'change.title = capturing ? "Cancel" : "Change"' in body
    assert "textContent = capturingShortcut === id ? \"Cancel\" : \"Change\"" not in body
    assert re.search(r"\.shortcut-list button\.shortcut-key \{[^}]*min-height: var\(--target-min\)", _css_all())


def test_a_set_to_start_is_rows_with_their_descriptions_not_a_wall() -> None:
    """DESIGN.md, "A set of things to start" (INBOX 804): Help's fourteen tour
    buttons became one row each, the section's name over its one-line blurb,
    under the pane's one filled button (Start the tour) and a quiet second."""
    tour = _function_body(frontend_text("tour.js"), "renderTourReplay")
    assert '"ghost small tour-row"' in tour and "tour-row-blurb" in tour and "section.blurb" in tour
    assert 'createElement("li")' in tour
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert '<ul id="tour-replay-buttons"' in html
    assert '<button id="tour-start-btn" class="small" type="button">' in html
    assert re.search(r'<button id="show-guide-btn" class="ghost small quiet"', html)
    css = _css_all()
    assert re.search(r"button\.ghost\.tour-row \{[^}]*border-color: transparent;[^}]*background: none", css)


def test_a_bar_has_one_select_one_filter_trigger_and_one_view_order() -> None:
    """DESIGN.md, Bar controls (INBOX 813). One bar select: the dock's
    edgeless inset, also in the Ask composer, Ask's head, the Timeline's day strip and the chat strip. One filter
    trigger: icon and word, the word a `.dock-word` that leaves on a phone.
    One view order: list, then grid."""
    css = sheets("07-whiteboard-misc.css")
    rule = re.search(
        r"\.dock \.select-shell > \.select-opener,\s*\.ask-composer \.select-shell > \.select-opener,\s*"
        r"\.ask-header-actions \.select-shell > \.select-opener,\s*\.timeline-daystrip-head \.select-shell > \.select-opener,\s*"
        r"\.chat-dock-controls \.select-shell > \.select-opener \{([^}]*)\}",
        css,
    )
    assert rule and "border: 1px solid transparent" in rule.group(1) and "var(--field-inset)" in rule.group(1)
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    for summary in re.findall(r"<summary[^>]*>\s*<i class=\"ph ph-funnel-simple[^\n]*", html):
        assert '<span class="dock-word">Filter</span>' in summary, summary[:120]
    assert re.search(r"\.dock \.dock-menu > summary \.dock-word", _css_all())
    for seg in re.findall(r'<div class="seg[^"]*"[^>]*>(.*?)</div>', html, re.S):
        if "ph-rows" in seg and "ph-squares-four" in seg:
            assert seg.index("ph-rows") < seg.index("ph-squares-four"), "a view switch is list, then grid"


def test_the_chat_strip_is_words_round_one_track() -> None:
    """DESIGN.md, Bar controls: Chat's strip was eight capsules of one weight
    (three recipes once, L-world-class-250). The owner's round of 2026-12-22:
    its controls are words with no ground at rest and one corner, round the
    Ask | Agent track, the one pill: the track carries the ground and the
    unchosen half none ("could be better"). The Ask Atlas offer rests on the
    chip's ground and lifts to a grey edge and ground: a hover is never the
    accent (DESIGN.md, Colour, 2026-12-26)."""
    rules: dict[str, str] = {}
    for sel, body in _rules(_css_all()):
        key = " ".join(sel.split())
        rules[key] = rules.get(key, "") + body
    family = next(
        (sel for sel, body in rules.items() if ".chat-dock-controls>.chat-tool-group>button" in sel and "border-radius" in body), None
    )
    assert family, "one rule gives the strip's words their corner"
    for member in (".chat-dock-bar>.note-picker>button", ".chat-dock-controls .chat-dock-more>button", ".chat-dock-controls .chat-voice-pill"):
        assert member in family, member
    for decl in ("border-radius: var(--radius-md)", "border: 1px solid transparent", "background: transparent"):
        assert decl in rules[family], decl
    track = rules.get(".chat-dock-controls .seg", "")
    for decl in ("background: var(--chip-bg)", "border-radius: var(--radius-pill)", "overflow: hidden"):
        assert decl in track, f"the pair is one track: {decl}"
    unchosen = rules.get('.chat-dock-controls .seg>button:not(.active, [aria-pressed="true"])', "")
    assert "background: none" in unchosen, "an unchosen segment shows the track, not a second ground"
    offer = rules.get(".help-atlas > .atlas-suggest", "")
    assert "background: var(--chip-bg)" in offer and "border: 1px solid transparent" in offer
    lift = rules.get(".help-atlas > .atlas-suggest:hover, .help-atlas > .atlas-suggest:focus-visible", "")
    assert "border-color: var(--edge-hover)" in lift and "background: var(--row-hover-bg)" in lift


def test_the_documents_assistant_is_one_composer_at_one_height() -> None:
    """INBOX 804: the asks, the field and its send were three heights and
    three looks. The field is the search well with the send inside it; the
    asks and tools are quiet chips; all at `--control-h`."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert '<form id="doc-assist-form" class="search-field doc-assist-form">' in html
    css = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    assert re.search(r"\.search-field\.doc-assist-form \{[^}]*height: var\(--control-h\)", css)
    chips = re.search(r"\.doc-assist-asks > button\.ghost,\s*\.doc-assist-tools > button\.ghost \{([^}]*)\}", css)
    assert chips and "height: var(--control-h)" in chips.group(1) and "border-color: transparent" in chips.group(1)
    line = re.search(r"\.cm-console-line \{([^}]*)\}", css)
    assert line and "padding: var(--space-1) var(--space-3)" in line.group(1), "the ring keeps clear of the rule above"


def test_a_toasts_action_is_a_quiet_text_action() -> None:
    """INBOX 811, the owner of a toast's bordered grey Undo: the action is
    the accent's text on no face and no edge; the toast is wide enough that
    a one-sentence notice and its Undo stay one line."""
    css = (ROOT / "frontend" / "css" / "02-chat-graph.css").read_text(encoding="utf-8")
    rule = re.search(r"\.toast-action,\s*\.toast \.toast-help \{([^}]*)\}", css)
    assert rule and "background: none" in rule.group(1) and "color: var(--accent-text)" in rule.group(1)
    assert "border: 1px solid transparent" in rule.group(1)
    assert re.search(r"\.toast > \.toast-msg \{[^}]*text-wrap: pretty", css)
    assert re.search(r"\.toast \{[^}]*max-width: 30rem", _forms_css())


def test_a_menu_has_no_gap_at_its_ends() -> None:
    """The owner: "some dropdown menus across the app have wierd gaps at the
    start and end". A dock menu's section pads itself from the hairline
    between sections, never from the menu's own first and last edge."""
    css = (ROOT / "frontend" / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8")
    assert re.search(r"\.dock-menu-list > :is\(\.dock-menu-section, \.dock-arrange-label\):first-child \{\s*padding-top: 0;", css)
    assert re.search(r"\.dock-menu-list > \.dock-menu-section:last-child \{\s*padding-bottom: 0;", css)
    sweep = (ROOT / "scratchpad" / "ui-sweeps" / "menus.js").read_text(encoding="utf-8")
    assert "inset top" in sweep and ".dock-menu-check" in sweep


def test_an_address_for_another_device_is_one_block_drawn_by_one_renderer() -> None:
    """INBOX 867, the owner of the receipt's run-on list of four addresses:
    "can this be better styled and easier to read??". Settings, Other
    devices and the privacy receipt draw one block, from one function: the
    first address large with Copy, the rest behind a disclosure row."""
    js = ROOT / "frontend" / "js"
    controls = with_pieces("settings-controls.js")
    body = controls.split("function renderLanAddresses(", 1)[1].split("\n}\n", 1)[0]
    assert '"lan-address"' in body and "copyToClipboard(" in body
    assert "disclosure-row" in body and "aria-expanded" in body
    assert 'renderLanAddresses($("account-lan-addresses")' in controls
    assert 'renderLanAddresses(where' in (js / "settings-data.js").read_text(encoding="utf-8")
    for name in ("settings-controls.js", "settings-data.js"):
        text = (js / name).read_text(encoding="utf-8")
        assert 'addresses.join(" or ")' not in text and '.join(", ") || listening.host' not in text, name
def test_note_card_show_more_hugs_its_label():
    """INBOX 901: a `display: block` button spans the card, so "Show more"
    sat centred far from the text with a card-wide focus ring."""
    css = (ROOT / "frontend" / "css" / "03-dashboard-widgets.css").read_text()
    m = re.search(r"#entry-list:not\(\.is-rows\) \.entry-more \{([^}]*)\}", css)
    assert m, "card-view .entry-more rule missing"
    body = m.group(1)
    assert "width: fit-content" in body
    assert "text-align: start" in body
    assert "width: 100%" not in body


def test_assistant_tools_are_an_even_grid():
    """The owner: the code assistant's tool buttons wrapped 3+1."""
    css = (ROOT / "frontend" / "css" / "library-lazy.css").read_text()
    assert re.search(r"\.doc-assist-tools \{[^}]*grid-template-columns: repeat\(2, minmax\(0, 1fr\)\)", css)
    assert not re.search(r"\.doc-assist-tools,\s*\.doc-assist-apply", css)


def test_no_model_notice_action_keeps_its_border():
    """The owner: the Connect a model action must read as a button. A card
    quiets its ghost buttons to edgeless, so the notice restores the edge."""
    css = (ROOT / "frontend" / "css" / "03-dashboard-widgets.css").read_text()
    m = re.search(r"\.ai-offline-note > button\.ghost:not\(\.icon-only\) \{([^}]*)\}", css)
    assert m, "no-model notice action rule missing"
    assert "border-color: var(--ghost-btn-border)" in m.group(1)
    assert "transparent" not in m.group(1)


def test_file_reading_text_fits_up_to_a_page():
    """The owner: the extracted text in a Files row was quite short."""
    css = (ROOT / "frontend" / "css" / "library-lazy.css").read_text()
    m = re.search(r"\.library-file-reading-text \{([^}]*)\}", css)
    #: INBOX 827 L1: the owner's reading column is up to half the window (was 55vh).
    assert m and "max-height: min(28rem, 50vh)" in m.group(1)
    # 11rem written as a token calc (L-ui-modernisation-51): --control-h-lg is 2rem, so 5.5 of them.
    assert re.search(r"\.library-image-card-fold > \.library-image-reading-body \{\s*max-height: calc\(var\(--control-h-lg\) \* 5\.5\)", css)
#: DESIGN.md, "A control that acts on the computer Tessellate runs on". Every
#: static control that reaches a `this_computer_only` route or a this-computer
#: preference (routes_settings `_THIS_COMPUTER_PREFERENCES`).
THIS_COMPUTER_CONTROLS = {
    "llm-provider-select", "llm-provider-apply", "local-only-ai", "restore-bundle", "import-dir",
    "pref-searxng", "searxng-detect", "searxng-start", "searxng-stop", "searxng-reinstall", "searxng-autostart",
    "pref-update-check", "pref-auto-update", "pref-update-channel-main", "update-install-version",
    "extras-list", "extras-bulk-install", "embed-choices", "embed-pull-go",
    "embedding-apply", "pref-semantic-auto-install", "quit-btn", "app-quit",
}


class _ThisComputerScan(HTMLParser):
    VOID = {"input", "img", "br", "hr", "meta", "link", "source", "wbr", "area", "col", "embed", "track"}

    def __init__(self) -> None:
        super().__init__()
        self.stack: list[bool] = []
        self.marked: set[str] = set()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        inside = (bool(self.stack) and self.stack[-1]) or "data-this-computer" in attrs
        if inside and attrs.get("id"):
            self.marked.add(attrs["id"])
        if tag not in self.VOID:
            self.stack.append(inside)

    def handle_endtag(self, tag):
        if tag not in self.VOID and self.stack:
            self.stack.pop()


def test_a_control_that_acts_on_this_computer_says_so_elsewhere() -> None:
    from tessellate.api.this_computer import CONTAINER_REFUSAL, REFUSAL

    scan = _ThisComputerScan()
    scan.feed((ROOT / "frontend" / "index.html").read_text(encoding="utf-8"))
    assert not THIS_COMPUTER_CONTROLS - scan.marked, sorted(THIS_COMPUTER_CONTROLS - scan.marked)
    held = (ROOT / "frontend" / "js" / "held-back.js").read_text(encoding="utf-8")
    assert f'const THIS_COMPUTER_ONLY = "{REFUSAL}";' in held
    assert f'? "{CONTAINER_REFUSAL}"' in held
    #: skills-boot.js since L-general-153: the other-device answer is asked at load, so it stayed eager.
    skills = (ROOT / "frontend" / "js" / "skills-boot.js").read_text(encoding="utf-8")
    assert "markOtherDevice().catch" in skills


def test_a_panel_head_is_a_title_and_not_the_eyebrow() -> None:
    """Row 1586: `h3.panel-head` (and the board sidebar's and Format panel's
    `h3.wb-sidebar-title`) names a whole card or column, so it draws in the
    dialog title's voice; `.card h3` (the eyebrow, 12px) is for a label over
    one group. Measured: five panel heads and both board panel heads at 12px
    beside the Web panel's 16px."""
    consistency = sheets("07-whiteboard-misc.css")
    rule = next(
        body for sel, body in _rules(consistency)
        if ".card h3.panel-head" in sel and "h3.wb-sidebar-title" in sel
    )
    assert "font-size: var(--text-body)" in rule
    assert "text-transform: none" in rule
    assert "color: var(--ink)" in rule
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    heads = re.findall(r'<(\w+) class="panel-head\b', html)
    assert heads and set(heads) == {"h3"}, f"a panel head left the h3 recipe: {sorted(set(heads))}"


#: Heads that may paint a ground. `.modal-card > .dialog-head` paints the card's
#: own opaque ground (the same token, no sheen on a modal card, so no block);
#: the two `peeking` heads are the translucent state of a panel while the app
#: behind it is being previewed. A bare sticky head takes its ground only when
#: stuck, from the recipe in 07-whiteboard-misc.css, and its `@supports not`
#: fallback is the card's own wash (`test_nested_surfaces_1489.BARE_STICKY`).
HEAD_GROUND_ALLOWED = {
    ".modal-card > .dialog-head",
    ".modal-overlay.peeking .modal-card > .dialog-head",
    ".appearance-panel.peeking > .dialog-head",
}


def test_no_popup_head_paints_a_block_of_its_own() -> None:
    """INBOX 1503, the owner: "the dark rectangle behind the agent runs popup
    panel header doesnt look professional". The Activity head was sticky on
    `--modal-bg-opaque` inside a glass panel whose surface is a sheen over
    `--card`: measured at one y, the head was (22, 22, 21) against the panel's
    (27, 27, 26) in dark and (247, 247, 245) against (240, 240, 239) in light.
    A head, a panel head or a monitor head names no ground at rest; a sticky
    one takes it from the stuck-ground recipe."""
    found = set()
    for css in CSS:
        for selector, body in _rules(css.read_text(encoding="utf-8")):
            grounds = re.findall(r"(?<![\w-])background(?:-color|-image)?:\s*([^;]*);", body)
            if not any(v.strip() not in {"none", "transparent"} for v in grounds):
                continue
            for part in _unwrap(selector).split(","):
                part = " ".join(part.split())
                last = re.split(r"[\s>+~]+", part)[-1]
                if re.search(r"(\.dialog-head|\.panel-head|\.monitor-header)(:[\w-]+(\([^)]*\))?)*$", last):
                    found.add(part)
    assert found <= HEAD_GROUND_ALLOWED, f"a head paints a ground of its own: {sorted(found - HEAD_GROUND_ALLOWED)}"
    # The allowance only shrinks: a name that no longer paints is deleted from it.
    assert found >= HEAD_GROUND_ALLOWED, sorted(HEAD_GROUND_ALLOWED - found)


#: Filters built by hand before `listFilter` existed (row 1643): each keeps
#: its own field because its list does more than hide rows (a sort, a scope,
#: a count). May only shrink; a new long list calls `listFilter`.
HAND_BUILT_FILTERS = {
    "Filter widgets", "Filter notes", "Filter headings", "Filter this index",
    "Filter logs", "Filter tags", "Filter categories", "Filter names",
}


def test_a_long_list_is_typed_to_through_the_one_recipe() -> None:
    """Row 1643 (WORLD_CLASS_PLAN 22.2, "every list with more than 20 rows
    can be filtered by typing"): `listFilter` is the one builder, the
    shortcut list (31 rows) and the space menu use it, and no new
    hand-built "Filter ..." field joins the eight that predate it."""
    selects = with_pieces("sheets-selects.js")
    body = selects.split("function listFilter(", 1)[1][:3000]
    assert 'field.className = "search-field list-filter hidden"' in body
    assert 'event.key === "Escape"' in body and "list-filter-empty" in body
    wiring = frontend_text("reveal-targets.js")
    # `rows` since 2026-12-22: the sets' headings are not rows to filter.
    assert "listFilter(list, { label: \"Filter shortcuts\", rows: " in wiring.split("function buildShortcutList", 1)[1][:4000]
    spaces = (ROOT / "frontend" / "js" / "spaces-find.js").read_text(encoding="utf-8")
    assert "listFilter(menu," in spaces.split("function renderSpaceMenu", 1)[1][:3000]
    found = set()
    for path in [ROOT / "frontend" / "index.html", *sorted((ROOT / "frontend" / "js").glob("*.js"))]:
        found |= set(re.findall(r'(?:placeholder\s*=\s*|manageSearchField\()"(Filter[^"]*)"', path.read_text(encoding="utf-8")))
    assert found <= HAND_BUILT_FILTERS, f"a hand-built filter field: {sorted(found - HAND_BUILT_FILTERS)}; call listFilter"
    assert found == HAND_BUILT_FILTERS, "a hand-built filter moved to listFilter: shrink HAND_BUILT_FILTERS"


def test_the_local_chip_shows_the_privacy_verdict_and_opens_the_record() -> None:
    """Row 1641 (WORLD_CLASS_PLAN 22.1 item 9): the top bar's Local chip reads
    `/privacy/verdict`, opens Settings, Privacy, stays hidden until it has an
    answer, and is a row of the phone's header menu below 600."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    header = re.search(r'<header id="top-bar">(.*?)</header>', html, re.S).group(1)
    chip = re.search(r'<button id="privacy-chip"[^>]*>', header)
    assert chip and "hidden" in chip.group(0), "the Local chip left the top bar, or shows before it knows"
    status = with_pieces("status.js")
    assert '"/privacy/verdict"' in status
    assert 'openSettingsModal("privacy")' in status.split("function startPrivacyChip", 1)[1][:600]
    # Its one call site: every unlock, beside the reminder watch.
    assert "startPrivacyChip();" in status.split("function startReminderWatch(", 1)[1][:900]
    phone = frontend_text("phone-shell.js")
    rows = re.search(r"const PHONE_STATUS_ROWS = \[(.*?)\];", phone, re.S).group(1)
    assert '"privacy-chip"' in rows
    responsive = sheets(*FORMER_10)
    assert "#top-bar #privacy-chip" in responsive


def test_the_flag_marker_is_one_toggle_not_two_previews():
    """Ledger 1546 (seg665 item 5): an on/off marker is a single pressed-state button."""
    wm = frontend_text("whiteboard-map.js")
    assert 'wbMapMarkerToggle("Flag"' in wm
    assert 'wbMapMarkerSeg("Flag"' not in wm
    toggle = wm[wm.index("function wbMapMarkerToggle("):]
    toggle = toggle[: toggle.index("\n}\n")]
    assert "aria-pressed" in toggle and "choose(!on)" in toggle
def test_a_check_result_row_is_the_health_row_with_a_mark():
    """DESIGN.md, "The result of a check on this computer": Settings, About,
    Maintenance's rows are the Health group's `.setting-row`, the label led by
    one `.doctor-mark` whose glyph and tone both carry the result, built in
    one place."""
    js = frontend_text("settings-controls.js")
    build = js[js.index("function maintenanceDoctorRow(row) {"):]
    build = build[: build.index("\n}\n")]
    assert 'el.className = "setting-row doctor-row";' in build and "doctor-mark is-" in build
    assert 'label.className = "setting-label";' in build and 'value.className = "setting-control muted";' in build
    for tone, glyph in (("ok", "check-circle"), ("warn", "warning"), ("x", "x-circle")):
        assert f'{tone}: ["{glyph}",' in js
    builders = [p.name for p in JS if "doctor-mark" in p.read_text(encoding="utf-8")]
    assert builders == ["settings-controls-maintenance.js"], builders
    css = _css_all()
    for tone, token in (("ok", "--ok"), ("warn", "--warn"), ("x", "--error")):
        assert re.search(rf"\.doctor-mark\.is-{tone} \{{\s*color: var\({token}\);", css), tone
def test_the_drop_veil_takes_no_press_and_has_no_blur() -> None:
    """DESIGN.md "A drop target" (ledger libr-1011 row 1266): the veil laid over
    the window while files are dragged in must not catch the drag, and a blurred
    full-window surface is the cost the glass-off list exists to avoid."""
    css = (ROOT / "frontend" / "css" / "file-drop-lazy.css").read_text(encoding="utf-8")
    veil = _css_block_in(css, ".drop-veil")
    assert "pointer-events: none" in veil and "position: fixed" in veil
    assert "backdrop-filter" not in css and "blur(" not in css
    assert "var(--accent-soft)" in veil and "var(--accent)" in veil
    design = design_text()
    assert "**The drop veil**" in design
    for path in JS:
        if path.name != "file-drop.js":
            assert "drop-veil" not in path.read_text(encoding="utf-8"), f"{path.name} builds its own drop veil"


def _css_block_in(css: str, selector: str) -> str:
    start = css.index(selector + " {")
    return css[start : css.index("}", start)]


def test_a_modal_cards_dialog_head_is_sticky_on_an_opaque_surface() -> None:
    """C12: the head stays at the top of a scrolling modal card. Browser half:
    scratchpad/ui-sweeps/dialogheadsticky.js."""
    css = sheets("07-whiteboard-misc.css")
    start = css.index(".modal-card > .dialog-head {")
    block = css[start : css.index("}", start)]
    assert "position: sticky;" in block and "top: calc(-1 * var(--card-pad-y));" in block
    assert "background: var(--modal-bg-opaque);" in block


def test_help_rows_do_not_animate_hover() -> None:
    """C25: scrolling Help at 4x CPU was 33.3ms a frame (median) because the wheel
    starts a hover transition on a new row every frame; 16.7 without them
    (scratchpad/ui-sweeps/helplag.js)."""
    css = sheets("07-whiteboard-misc.css")
    start = css.index("#settings-help summary,")
    block = css[start : css.index("}", start)]
    assert "#settings-help .linklike" in block and "transition: none;" in block


def test_a_dot_on_the_graph_answers_with_its_hover_card():
    """DESIGN.md, "A card about one dot on a canvas" (INBOX 1300 C11): the
    hover card, never the native title, for a note on the Graph tab."""
    canvas = canvas_text()
    css = (ROOT / "frontend" / "css" / "graph-lazy.css").read_text(encoding="utf-8")
    assert "s.canvas.title = node ? gcTooltip(node, s)" not in canvas
    assert "gcHoverCardFrame(s);" in canvas
    rule = css[css.index(".graph-hovercard {") :].split("}")[0]
    assert "backdrop-filter" not in rule and "var(--modal-bg-opaque)" in rule
    # The card may be closed and switched off (DESIGN.md). It takes the pointer, so the map
    # under it is not hit-tested (the owner, 2026-12-13: "my mouse hover still registers
    # things behind it"); it was the X alone before.
    assert "gcHoverCardDismiss" in canvas and '"Hide this card"' in canvas
    assert "pointer-events: auto;" in rule and "pointer-events: none;" not in rule
    assert "gcHoverCardOn(s)" in canvas and 'id="graph-card-on"' in (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")


def test_ghost_topics_are_one_lazy_layer_with_four_keys():
    """DESIGN.md, "Suggestions offered under a map topic": the picker dialog is
    gone; ghosts live in the lazy Library sheet, never the boot CSS."""
    js = frontend_text("whiteboard-map.js")
    body = js[js.index("function wbMapBranchPicker(") :]
    body = body[: body.index("\n}\n")]
    assert "pickerDialog(" not in body
    for needle in ('"Tab"', '"Enter"', '"Escape"', "is-taken", "wb-ghosts", "wb-ghost-acts", 'smallButton("Add all"', 'smallButton("Drop"'):
        assert needle in body, needle
    lazy = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    assert ".wb-ghosts {" in lazy and ".wb-ghost.is-taken {" in lazy
    for boot in ("00-tokens-shell", "01-forms-settings", "02-chat-graph", "03-dashboard-widgets", "04-chat-dock-appearance", "05-sidebars-themes", "06-timeline-dialogs", "07-whiteboard-misc"):
        assert "wb-ghost" not in (ROOT / "frontend" / "css" / f"{boot}.css").read_text(encoding="utf-8")
    rule = lazy[lazy.index(".wb-ghosts {") :].split("}")[0]
    assert "backdrop-filter" not in rule
    # The board view is one stacking context (L-ui-modernisation-230, dock - 2):
    # a layer on <body> at the strip's old 22 drew under the whole view (measured:
    # the hit test at a ghost's centre answered wb-svg-layer). The ghosts live in
    # the view, at the strip's level, last in its order.
    assert 'getElementById("library-view-whiteboard")' in body and "document.body.append(layer)" not in body
    assert 'layer.style.zIndex = "2"' in body


def test_the_library_peek_is_the_help_popover_shell_and_closes_on_drag() -> None:
    script = (ROOT / "frontend" / "js" / "whiteboard-library.js").read_text(encoding="utf-8")
    assert '"help-popover wb-lib-peek"' in script, "the peek is the help popover's shell"
    assert "wbLibPeekSoon(tile);" in script and "wbLibPeekSoon(tile, 0)" in script, "hover waits, focus is at once"
    assert 'e.pointerType === "touch"' in script, "no peek under a touch"
    drag = script[script.index('list?.addEventListener("dragstart"') :][:300]
    assert "wbLibPeekClose();" in drag, "a drag hides the peek"
    assert 'e.key !== "Escape" || !wbLibPeek.panel' in script, "Escape hides it"
    assert "tile.title =" not in script[script.index("function wbLibTile(") :][:1500], "a native title would stack on the peek"
    css = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    assert re.search(r"\.help-popover\.wb-lib-peek \{[^}]*pointer-events: none", css), "the peek takes no pointer"


def test_the_file_viewer_is_one_frame_with_its_details_beside_the_file() -> None:
    """DESIGN.md, "A full-screen viewer of a file" (INBOX 1300 C30): one
    opaque frame of a bar, the stage, the details beside it and a foot; the
    name and four controls in a top `.dock`, the view in a foot `.dock` with
    the filmstrip, the '?' on the `data-help-for` recipe, the details a
    `dl.note-props`, the overflow a `kebabMenu`; the bars rest only for an idle mouse, and the
    chrome's CSS is the lazy sheet's, never the boot CSS."""
    view = frontend_text("lightbox-view.js")
    for needle in (
        'topbar.className = "dock lightbox-topbar"',
        'dock.className = "dock lightbox-dock"',
        'film.className = "lightbox-filmstrip"',
        'helpBtn.setAttribute("data-help-for", "lightbox-help")',
        "const menu = kebabMenu(",
        "lb.overlay.append(topbar, lb.stageWrap, lb.info, lb.bottom);",
        "lb.bottom.append(lb.film, lb.dock);",
        "note-props lightbox-facts",
        'document.addEventListener("keydown", onKey, true)',
    ):
        assert needle in view, needle
    #: The bar's own buttons stay few; the rest are named rows of the ⋯.
    assert view.count("lb.topActions)") == 3, "the run itself, Download and Details; Close and the ⋯ are placed"
    rest = view[view.index("const canRest = () =>") :][:400]
    for guard in ("!keysSeen", "!lb.reducedMotion()", ":focus-visible"):
        assert guard in rest, f"the bars must not rest: {guard}"
    assert 'e.pointerType === "mouse"' in view[view.index("const wake = (e) =>") :][:400]
    lazy = (ROOT / "frontend" / "css" / "lightbox-lazy.css").read_text(encoding="utf-8")
    assert '"stage info" minmax(0, 1fr)' in lazy
    for rule in (".lightbox .lightbox-topbar {", ".lightbox-bottom {", ".lightbox .lightbox-filmstrip {", ".lightbox.lightbox-idle .lightbox-topbar,"):
        assert rule in lazy, rule
    assert re.search(r'\[data-motion="reduced"\]\) \.lightbox \.lightbox-glide \{\s*transition: none', lazy)
    for boot in ("00-tokens-shell", "01-forms-settings", "02-chat-graph", "03-dashboard-widgets", "04-chat-dock-appearance", "05-sidebars-themes", "06-timeline-dialogs", "07-whiteboard-misc"):
        text = (ROOT / "frontend" / "css" / f"{boot}.css").read_text(encoding="utf-8")
        for name in ("lightbox-topbar", "lightbox-dock", "lightbox-filmstrip", "lightbox-thumb"):
            assert name not in text, f"{name} in {boot}.css: the viewer's chrome is lazy"


def test_one_attachment_chip_serves_chat_and_the_popup_agent() -> None:
    """DESIGN.md, "A file waiting on the next message" (attach-1026 A1): the
    chip is built in exactly one function; Chat's images, documents and files
    and the popup agent's staged files all call it, and no surface hand-builds
    a second file chip (the old `attachment-chip-image` card is gone)."""
    attach = frontend_text("chat-attach.js")
    chip = frontend_text("att-chip.js")
    assert chip.count("function attachmentChip(") == 1
    builder = chip[chip.index("function attachmentChip(") :].split("\nfunction ")[0]
    for needle in (
        '"att-chip-stem"',
        '"att-chip-ext"',
        '"att-chip-facts"',
        'document.createElement("progress")',
        '"att-chip-x"',
        'setAttribute("aria-label", remove.title)',
        "attachmentIconClass(",
        "formatFileSize(",
    ):
        assert needle in builder, needle
    # A notebook document is `notebookCard`, which is this chip (INBOX 1460:
    # `test_a_notebook_item_on_a_message_is_the_one_file_card`).
    for fn in ("renderImageAttachments", "renderFileAttachments"):
        body = attach[attach.index(f"function {fn}(") :][:1800]
        assert "attachmentChip(" in body, fn
    assert "attachmentChip(" in frontend_text("palette.js")
    assert "attachment-chip-image" not in frontend_text("chat-attach.js")
    css = (ROOT / "frontend" / "css" / "04-chat-dock-appearance.css").read_text(encoding="utf-8")
    stem = css[css.index(".att-chip-stem {") :][:200]
    assert "text-overflow: ellipsis" in stem
    ext = css[css.index(".att-chip-ext {") :][:120]
    assert "flex: 0 0 auto" in ext
    assert "min-width: var(--target-min)" in css[css.index(".att-chip-x {") :][:400]
    # A staged file is not uploaded before Send, and a failed send deletes
    # what it already uploaded (A2).
    palette = frontend_text("palette.js")
    commit = palette[palette.index("async function agentCommitFiles(") :][:1800]
    assert 'method: "DELETE"' in commit
    assert "agentStageFiles(" in frontend_text("settings-wiring.js")


def test_a_staged_chip_is_one_quiet_pill() -> None:
    """DESIGN.md, "A file waiting on the next message" (INBOX 1476, the owner:
    the grey slab is not "very clean and dynamic"): a chip with a remove x is
    the `.att-chip-pill`, and the selection, OCR and web-page chips that were
    hand-built `.attachment-chip` slabs are built by `attachmentChip` too."""
    attach = frontend_text("chat-attach.js")
    chip = frontend_text("att-chip.js")
    builder = chip[chip.index("function attachmentChip(") :][:3400]
    assert "const pill = onRemove !== undefined;" in builder
    assert "att-chip-pill" in builder
    selection = attach[attach.index("function renderSelectionAttachment(") :][:1600]
    assert "attachmentChip(" in selection
    assert "attachmentChip(" in frontend_text("chat.js")[frontend_text("chat.js").index("function renderWebPageAttachment(") :][:900]
    for name in ("chat-attach.js", "chat.js"):
        assert "attachment-chip" not in frontend_text(name), name
        assert "attachment-remove" not in frontend_text(name), name
    css = (ROOT / "frontend" / "css" / "04-chat-dock-appearance.css").read_text(encoding="utf-8")
    pill = css[css.index(".att-chip-pill {") :][:400]
    for needle in ("min-height: var(--control-h-lg)", "border: 0", "var(--radius-pill)", "var(--accent-soft)"):
        assert needle in pill, needle
    assert "max-width: 14ch" in css[css.index(".att-chip-pill .att-chip-stem {") :][:80]
    assert ".attachment-chip" not in css and ".attachment-remove" not in css


def test_a_notebook_item_on_a_message_is_the_one_file_card() -> None:
    """DESIGN.md, "A note, document, mind map or library file on a chat
    message" (INBOX 1460): staged and sent cards are built by `notebookCard`
    from `attachmentChip`; no surface hand-builds a second note chip."""
    agent = frontend_text("chat-agent.js")
    attach = frontend_text("chat-attach.js")
    assert agent.count("function notebookCard(") == 1
    assert "attachmentChip(" in agent[agent.index("function notebookCard(") :][:1600]
    for fn in ("renderAttachments", "renderBoardAttachments", "renderDocumentAttachments"):
        assert "notebookCard(" in attach[attach.index(f"function {fn}(") :][:1200], fn
    assert 'setLabel(label, `ph:paperclip ${noteLabel(entry)}`)' not in attach
    assert "msg-attachment-note" not in agent


# --- A growing field is capped, and its foot stays in view (INBOX 1357) ---------
# The owner: "fix the class, not the case". Save went off the screen once a
# note passed 18 to 30 lines; the capture box had a cap of its own (an
# `#capture`-only rule) while the note edit form, the same `.note-composer`
# shell and the same editor, grew to 1,630px with Save 29px below a 900px
# window. Browser half: type 60 lines into the field and compare the foot's
# `getBoundingClientRect().bottom` with the window's, at 1440x900 and 390x844.

_SHEETS = ROOT / "frontend" / "css"

# How each editor in `NOTE_SURFACES` (documents.js) is kept from pushing its
# foot away. A new key fails until it is placed here, which is the point.
_SURFACE_BOUND = {
    "entry-content": "composer",
    "entry-edit-content": "composer",
    "graph-popup-content": "size",
    "graph-new-content": "size",
    "draft-text": "column",
    "draft-thoughts": "column",
    "wb-card-editor": "size",
}
# Content-derived `rows` (a textarea sized to its text) and the selector the
# cap is on. A new file with `.rows = Math.` fails until it is placed.
_ROWS_BOUND = {
    "chat-edit.js": ".msg-edit textarea",
    "gesture-kit.js": ".answer-editor textarea",
    "whiteboard-comments.js": ".wb-comments-box",
}


def _sheet_rule(sheet: str, selector: str) -> str:
    css = (_SHEETS / sheet).read_text(encoding="utf-8")
    for sel, body in _rules(css):
        if selector in [s.strip() for s in sel.split(",")]:
            return body
    raise AssertionError(f"{selector} has no rule in {sheet}")


def test_a_growing_field_has_one_cap_and_every_composer_uses_it() -> None:
    cap = _sheet_rule("library-lazy.css", ".note-composer .note-surface-stretch .cm-editor .cm-scroller")
    assert "max-height: min(22rem, 45vh)" in cap
    # The note edit form is a writing surface: the window's height less its chrome, never
    # less than the shared cap (352px was 20% of a 1440x900 window; 388 with this, the card ending at the list's foot).
    note = _sheet_rule("library-lazy.css", ".note-edit-surface .note-surface-stretch .cm-editor .cm-scroller")
    assert "max-height: max(min(22rem, 45vh), 100dvh - 32rem)" in note
    # The per-id rule is the case-fix this replaced; it must not return.
    assert "#capture .note-surface-stretch" not in (_SHEETS / "library-lazy.css").read_text(encoding="utf-8")


def test_every_note_editor_says_how_it_is_bounded() -> None:
    documents = frontend_text("documents.js")
    table = documents[documents.index("const NOTE_SURFACES = {") :]
    table = table[: table.index("\n};")]
    ids = set(re.findall(r'^\s+"([a-z-]+)": \{ size:', table, flags=re.M))
    assert ids == set(_SURFACE_BOUND), (
        "NOTE_SURFACES changed: place the new editor in _SURFACE_BOUND and make sure its foot "
        "cannot be pushed out of view (DESIGN.md, 'A growing field is capped')"
    )
    sized = (_SHEETS / "09-editor.css").read_text(encoding="utf-8") + (_SHEETS / "library-lazy.css").read_text(encoding="utf-8")  # L-ui-modernisation-31
    assert "max-height: 18rem" in sized and "max-height: 22rem" in sized  # size: inline / box


def test_a_textarea_sized_from_its_text_is_capped() -> None:
    found = {p.name for p in JS if re.search(r"\.rows = Math\.", p.read_text(encoding="utf-8"))}
    assert found == set(_ROWS_BOUND), f"content-derived rows in {sorted(found)}: cap it and place it in _ROWS_BOUND"
    for selector in _ROWS_BOUND.values():
        assert "max-height: min(22rem, 45vh)" in _sheet_rule("library-lazy.css", selector)


def test_the_foot_under_a_growing_field_is_pinned_to_the_scroll() -> None:
    for sheet, selector in (
        ("library-lazy.css", ".note-edit-foot"),
        ("07-whiteboard-misc.css", "#capture .capture-commit-row"),  # from first paint: it moved when the lazy sheet landed
    ):
        body = _sheet_rule(sheet, selector)
        assert "position: sticky" in body and "bottom: 0" in body, selector


def test_the_popups_save_row_stands_above_the_action_dock() -> None:
    """INBOX 1421, then 1630: the detail panel is a column (head, scrolling body,
    Save row, dock), so the Save row sits above the dock by order and no sticky
    offset is written by `placeGraphPopup` any more."""
    graph = with_pieces("graph.js")
    place = graph[graph.index("function placeGraphPopup(") :]
    place = place[: place.index("\n}\n")]
    assert "saveRow.style.bottom" not in place
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert html.index('id="graph-popup-saverow"') < html.index('id="graph-popup-actions"')
    dock = _sheet_rule("04-chat-dock-appearance.css", ".graph-popup-actions")
    assert "position: sticky" not in dock


def test_a_text_run_is_the_documented_recipe_and_never_a_style_attribute() -> None:
    """INBOX 1403: part of a card's text is a run in the text, set from the
    selection bar's Text style through the colour popover's own element."""
    design = design_text()
    docs = documents_text()
    board = frontend_text("whiteboard.js")
    assert "**A run**" in design and "wbOpenRunMenu" in design, "DESIGN.md lost the text-run recipe"
    style = docs[docs.index("function mdRunNode(") : docs.index("\n}\n", docs.index("function mdRunNode(")) + 3]
    assert "setAttribute" not in style, "a run's size and face are CSSOM: the CSP rejects a style attribute"
    menu = board[board.index("async function wbOpenRunMenu(") : board.index("function wbBulletTextLines(")]
    assert "wbColourMenu()" in menu and "swatchPicker(" in menu, "a run's menu is the colour popover, not a hand-built one"
    assert "createElement(\"div\")" not in menu.replace("const box = document.createElement(\"div\");", ""), "a hand-built menu shell"


def test_the_present_bar_caption_is_a_page_picker():
    """INBOX 1425: the caption is a kebabMenu opener (centred, ellipsised, caret) whose
    rows are every step, the current one aria-current; the presentation's keys wait while
    it is open and Esc closes it first. The history bar keeps its plain text cell."""
    wb = frontend_text("whiteboard.js")
    css = (ROOT / "frontend" / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8") + (
        ROOT / "frontend" / "css" / "library-lazy.css"
    ).read_text(encoding="utf-8")  # L-ui-modernisation-31: Library-only rules live in library-lazy.css
    index = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    body = wb[wb.index("function wbPresentCaption(") : wb.index("//: **A laser pointer while presenting**")]
    assert 'kebabMenu(items, "Go to a page")' in body and "run: () => wbPresentShow(i)" in body
    assert 'setAttribute("aria-current", "step")' in body and '"wb-present-pick"' in body
    keys = wb[wb.index("let wbPresent = null;") :]
    assert '.action-menu:not(.hidden)' in keys and "closeActionMenus();" in keys
    assert "text-align: center" in css and "text-overflow: ellipsis" in css
    assert ".wb-present-pick-caret" in css and "wb-present-pick-slot" in css
    assert 'id="wb-history-when" class="wb-present-count"' in index


#: panelMovable (INBOX 1427): a dialog, popover or floating panel is draggable
#: and resizable when it wears the dialog-head recipe (js/panel-movable.js
#: adopts any panel that holds one). These are the ones that do not, each with
#: the reason. May only shrink: give one a `.dialog-head` and delete its row.
PANEL_FIXED_HTML = {
    "lock-card": "the lock screen is the page, nothing sits behind it to drag over",
    "chat-context-pop": "a small readout anchored to its button, closes on a click away",
    "chat-dock-more-panel": "an anchored overflow list, no head",
    "timeline-month-pop": "an anchored month picker, no head",
    "status-clock-detail": "an anchored readout, no head",
    "lan-popover": "an anchored readout, no head",
    "obj-tray": "an anchored list held by a status bar control (INBOX 1467), with its own head row",
    "chat-model-panel": "an anchored picker, no head",
    "sketch-overlay": "the full-window drawing surface",
    "onboarding-overlay": "the first-run tour, full window",
}
PANEL_FIXED_JS = {
    "colour-picker.js": "a popover anchored to the colour it sets (a foot sheet on a phone), never a movable panel",
    "dialogs.js": "confirm and prompt dialogs: small, centred, answered at once",
    "library-contents-more.js": "the Activity card's read-only detail dialog: small, centred, closed at once (it was masked while library.js held a head elsewhere)",
    "library-link-groups.js": "the bookmark folder manager: a small centred list dialog, re-rendered in place (same note)",
    "reset-ask.js": "the question every reset asks: a confirm with tick boxes, small, centred, answered at once",
    "chat-edit.js": "an inline edit overlay",
    "citation-peek.js": "an anchored panel",
    "chat-copy.js": "Copy or save chat: a confirm with tick boxes, small, centred, answered at once",
    "edit-conflict.js": "a blocking choice",
    "editor-inline-ai.js": "an anchored overlay",
    "editor-selection-bar.js": "the formatting bar",
    "graph-popup.js": "anchored node popups",
    "graph-trace.js": "anchored node popups",
    "icon-picker.js": "an anchored picker",
    "print-dialog.js": "an anchored overlay (the print setup)",
    "whiteboard-library-more.js": "an anchored picker at the pointer, closed by a pick or Escape",
    "lightbox-actions.js": "the image viewer's overlays",
    "lightbox-view.js": "the image viewer",
    "settings-controls-maintenance.js": "an anchored control overlay",
    "whiteboard-map-more.js": "a topic's audio player, an anchored popover",
    "whiteboard-map-stamps.js": "the affinity sort's confirm card (head from `dialogHead`), fixed like every confirm",
    "timeline-cal-blocks.js": "the calendar's card for a reminder or event (head from `popoverHead`), an anchored popover",
    "menus-help.js": "the help card every script's '?' is built by (`helpCard`), an anchored popover",
    "sheets-selects.js": "the select popup",
    "skills.js": "an anchored panel",
    "status-panels.js": "an anchored readout (the model offer popover)",
    "tag-suggest.js": "an anchored suggestion panel",
    "update-dialogs.js": "update prompts: small, blocking",
    "whiteboard-export.js": "the export dialog, moved from whiteboard.js with its anchored panel",
    "whiteboard-present.js": "the map proposal's review dialog, moved from whiteboard-export.js with it (L624; folded in, L-general-111)",
    "whiteboard-map-marks.js": "the marker and filter popovers, moved from whiteboard-map.js",
    "whiteboard-format-colour.js": "the colour popover, an anchored panel moved from whiteboard-format.js",
    "whiteboard-map-dialogs.js": "anchored map panels",
    "whiteboard-map-node.js": "anchored map panels",
    "whiteboard-comments.js": "anchored board panels",
}


class _DialogHeads(HTMLParser):
    VOID = {"input", "img", "br", "hr", "meta", "link", "source", "wbr"}

    def __init__(self) -> None:
        super().__init__()
        self.stack: list[dict] = []
        self.dialogs: list[dict] = []

    def handle_starttag(self, tag, attrs) -> None:
        a = dict(attrs)
        classes = (a.get("class") or "").split()
        if "dialog-head" in classes:
            for frame in self.stack:
                frame["head"] = True
        if tag in self.VOID:
            return
        node = {
            "tag": tag,
            "id": a.get("id") or "",
            "help": "help-body" in classes,
            "dialog": tag == "dialog" or a.get("role") == "dialog",
            "head": False,
        }
        self.stack.append(node)
        if node["dialog"]:
            self.dialogs.append(node)

    def handle_endtag(self, tag) -> None:
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index]["tag"] == tag:
                del self.stack[index:]
                return


def test_every_popup_panel_opts_in_to_panel_movable_or_says_why_not() -> None:
    """DESIGN.md, recipe `panelMovable`: the head is the handle."""
    parser = _DialogHeads()
    parser.feed((ROOT / "frontend" / "index.html").read_text(encoding="utf-8"))
    headless = {d["id"] for d in parser.dialogs if not d["head"] and not d["help"] and d["id"]}
    assert headless == set(PANEL_FIXED_HTML), (
        "a dialog or popup with no `.dialog-head` cannot be dragged or resized; give it "
        "the head recipe, or list it in PANEL_FIXED_HTML with the reason. "
        f"new: {sorted(headless - set(PANEL_FIXED_HTML))}, stale: {sorted(set(PANEL_FIXED_HTML) - headless)}"
    )
    built = {
        path.name
        for path in JS
        if 'setAttribute("role", "dialog")' in path.read_text(encoding="utf-8")
        and "dialog-head" not in path.read_text(encoding="utf-8")
    }
    assert built == set(PANEL_FIXED_JS), (
        "a script builds a dialog with no `.dialog-head`: give it the head recipe or list "
        f"the file in PANEL_FIXED_JS. new: {sorted(built - set(PANEL_FIXED_JS))}, stale: {sorted(set(PANEL_FIXED_JS) - built)}"
    )


def test_the_panel_movable_recipe_is_in_the_index_and_the_guide() -> None:
    design = design_text()
    assert "`panelMovable`" in design and "panel-movable.js" in design
    topics = help_more_text()
    assert "Drag its head" in topics


def test_the_appearance_panel_recipe_is_in_the_index_and_the_guide() -> None:
    """INBOX 1435: moved nodes, a strip outside the scroller, Peek by token mix."""
    design = design_text()
    assert "`appearancePanel`" in design and "appearance-panel.js" in design
    assert "never copied" in design and "`.pane-tabs-bar`" in design
    css = (ROOT / "frontend" / "css" / "appearance-panel-own-lazy.css").read_text(encoding="utf-8")
    strip = css[css.index(".appearance-panel > .pane-tabs-bar {") :].split("}")[0]
    assert "flex: none" in strip, "the strip is outside the scroller"
    assert "position: sticky" not in css, "the strip is outside the scroller, not stuck inside it"
    topics = help_more_text()
    assert '"id": "appearance-panel"' in topics and "Pop out" in topics


def test_the_notes_rail_resize_recipe_is_in_the_index() -> None:
    """INBOX 1443: a width property the grid reads, a sibling separator, keys and Home."""
    design = design_text()
    assert "`notesRailResize`" in design and "`grid-auto-columns`" in design
    # The grip moved into the side panel the three pages share (L-general-5701).
    js = (ROOT / "frontend" / "js" / "page-aside.js").read_text(encoding="utf-8")
    assert "ASIDE_STEP = 16" in js and '"Home"' in js and "(pointer: fine) and (min-width: 600px)" in js


def test_the_shared_picture_control_is_in_the_index_and_the_guide() -> None:
    """UX review 1031 item 12: one grip and align button for every surface that
    shows a note's picture, with its keys, its hit area and its ground held."""
    design = design_text()
    assert "`imageWireEdit`" in design and "image-layout.js" in design
    assert "`.cm-md-image-grip`" in design and "`.cm-md-image-align`" in design
    css = (ROOT / "frontend" / "css" / "image-edit-lazy.css").read_text(encoding="utf-8")
    grip = css[css.index(".cm-md-image-grip {") : css.index("}", css.index(".cm-md-image-grip {"))]
    assert "width: 24px" in grip and "height: 24px" in grip, "a 24px hit area on every pointer"
    layout = unwrapped((ROOT / "frontend" / "js" / "image-layout.js").read_text(encoding="utf-8"))
    assert 'addEventListener("focusin"' in layout, "the control exists before the pointer does"
    topics = help_chat_text()
    assert "Tab to the corner and use the arrow keys" in topics


def test_a_card_is_one_reference_and_a_list_reorders_by_drag() -> None:
    """INBOX 1467 parts 1 and 2: one reference shape, one reorder engine, none in the boot."""
    design = design_text()
    assert "`objRefFromCard(el)`" in design and "`obj-reorder.js`" in design
    js = ROOT / "frontend" / "js"
    ref = (js / "obj-ref.js").read_text(encoding="utf-8")
    assert "function objRefFromCard" in ref and "function objRender" in ref
    drag = (js / "obj-drag.js").read_text(encoding="utf-8")
    assert "OBJ_DRAG_PX = 4" in drag and "OBJ_DRAG_MS = 250" in drag and '"Escape"' in drag
    reorder = (js / "obj-reorder.js").read_text(encoding="utf-8")
    assert "offerUndo" in reorder and "altKey" in reorder
    css = (ROOT / "frontend" / "css" / "objmove-lazy.css").read_text(encoding="utf-8")
    assert ".obj-gap" in css and ".obj-ghost" in css
    clip = (js / "obj-clip.js").read_text(encoding="utf-8")
    assert "OBJ_MENU_ROWS" in clip and "function objPasteAt" in clip and 'addEventListener("copy"' in clip
    assert "`objKebabRows`" in design and "`wbPlaceNote`" in design
    tray = (js / "obj-tray.js").read_text(encoding="utf-8")
    assert "sessionStorage" in tray and "wireHelpPopover" in tray and "OBJ_MENU_ROWS.push" in tray
    carry = (js / "obj-carry.js").read_text(encoding="utf-8")
    assert "OBJ_NAV_HOLD_MS = 500" in carry and "OBJ_MODES.carry" in carry and "objPasteAt" in carry
    assert "`OBJ_MODES.carry`" in design and "`#obj-tray`" in design
    edge = (js / "drag-edge.js").read_text(encoding="utf-8")
    assert "/js/obj-ref.js" in edge and "/css/objmove-lazy.css" in edge
    # INBOX 1593: one drag flag for every kind of drag, and the tray is a zone with a cue.
    assert "`dragFlag.active()`" in design and "`objTrayDoor`" in design
    holders = [p.name for p in js.glob("*.js") if "const dragFlag = " in p.read_text(encoding="utf-8")]
    assert holders == ["menus.js"], f"the drag flag is defined in {holders}; one flag, one place"
    assert "html.obj-dragging #status-tray:not(.obj-target)" in css and "dashed" in css


def test_a_live_view_mark_reveals_per_span() -> None:
    """INBOX 1473 b: Live view shows a span's marks while the caret is in or beside it.

    One rule (`docLiveSpanTouched`), named in DESIGN.md's recipe index; the
    line-wide reveal survives only as the code fence's block rule, and the
    Guide has a topic for it. The browser half is scratchpad/ui-sweeps/cm-reveal.js.
    Source text: for the recipe index row and the one definition; the reveal itself is run.
    """
    index_rows = [line for line in design_text().splitlines() if line.startswith("|") and "`docLiveSpanTouched(" in line]
    assert index_rows, "the span rule is not in the recipe index"
    js = ROOT / "frontend" / "js"
    defined = [p.name for p in js.glob("*.js") if "function docLiveSpanTouched(" in p.read_text(encoding="utf-8")]
    assert defined == ["documents-live-table.js"], f"the span rule is defined in {defined}; one recipe, one place"
    #: The build's own two rules, run on "alpha **one** beta" (the span is 6 to 13) as the caret moves.
    build = (js / "documents-cm.js").read_text(encoding="utf-8")
    rules = "\n".join(re.search(rf"^ *const {name} = \([^)]*\) =>[^;]*;", build, re.M)[0] for name in ("rangeRevealed", "blockRevealed"))
    stands = """
    let caret;
    const probe = (from, to) => docLiveSpanTouched([{ from: caret, to: caret }], from, to);
    const touched = probe, doc = { lineAt: () => ({ from: 0, to: 18 }) };
    """
    seen = run(js_function("documents-live-table.js", "docLiveSpanTouched"), stands, rules + """
    return [16, 14, 13, 9, 6, 5].map((at) => ((caret = at), [rangeRevealed(6, 13), blockRevealed(6, 13)]));
    """)
    #: In "beta" or one past the closing marks the span stays rendered and only the block reveals; in or beside it, both.
    assert seen == [[False, True], [False, True], [True, True], [True, True], [True, True], [False, True]]
    assert any(t["id"] == "live-view-marks" for t in help_chat.HELP_TOPICS)


def test_an_equation_field_has_one_door() -> None:
    """INBOX 1473 a: a drawn or typed equation is edited in one MathLive field,
    built in math-field.js and nowhere else (DESIGN.md's equation-field row).
    A second hand-built `<math-field>` would bring back the policy refusals the
    shim there exists for, and a second LaTeX box that drifts from the field.
    """
    for path in JS:
        text = path.read_text(encoding="utf-8")
        if path.name == "math-field.js":
            continue
        assert "new MathfieldElement" not in text, f"{path.name} builds a math field of its own"
        assert 'createElement("math-field")' not in text, f"{path.name} builds a math field of its own"
    design = design_text()
    assert "mathFieldPane" in design and "openMathInPlace" in design
    field = _js_scope.unwrapped((ROOT / "frontend" / "js" / "math-field.js").read_text(encoding="utf-8"))
    assert 'setAttribute("style"' not in field and ".style.cssText" in field


def test_a_private_chat_is_one_flag_with_three_doors_and_one_confirm() -> None:
    """INBOX 1481: the recipe is in the index, there is one send path, one mark and one confirm."""
    design = design_text()
    assert "`chatConv.private`" in design and "`chatPrivateToggle`" in design and "`chatLeaveHeld`" in design
    js = app_js_text()
    #: One flag, read where a turn is written: no second send path for a private chat.
    assert js.count("convRef.private") == 4 and "private: true" not in js
    #: One mark, one confirm: the lazy file holds the only dialog, and the three doors share its function.
    private = (ROOT / "frontend" / "js" / "chat-private.js").read_text(encoding="utf-8")
    assert private.count("confirmDialog(") == 1
    assert js.count("chatPrivateToggle") >= 3
    css = (ROOT / "frontend" / "css" / "chat-private-lazy.css").read_text(encoding="utf-8")
    assert "var(--space-3)" in css and not re.search(r"#[0-9a-fA-F]{3,6}\b|\b\d+px\b", css)


def test_every_popup_has_one_anatomy() -> None:
    """INBOX 1478, the owner's reference screenshots (a Skills popup with tabs
    and counts, a Theme popup of dot tiles, three minimised pills): an accent
    glyph in every head, a glyph tab row with counts where a popup has tabs,
    content in bordered cards headed by a glyph and a title, and the theme
    tiles as four overlapping dots over the name (DESIGN.md, "A popup's
    anatomy"). The styles are one lazy sheet, never the boot sheets."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    phosphor = (ROOT / "frontend" / "vendor" / "phosphor" / "style.css").read_text(encoding="utf-8")
    bare = []
    for match in re.finditer(r'<(?:h[1-6]|strong|span)[^>]*dialog-head-title[^>]*>', html):
        # The glyph is in the title or beside it, inside the same head.
        head_at = max(html.rfind("dialog-head", 0, match.start() + 1), 0)
        window = html[html.rfind("<div", 0, head_at) : match.end() + 400]
        if "pop-glyph" not in window:
            bare.append(html[match.start() : match.end() + 60].replace("\n", " "))
    assert not bare, f"a popup head without its glyph (class pop-glyph): {bare}"
    for name in set(re.findall(r'class="ph ph-([a-z0-9-]+) pop-(?:glyph|tab-glyph)"', html)):
        assert f".ph-{name}:before" in phosphor, f"ph-{name} is not in the icon font"
    sheet = (ROOT / "frontend" / "css" / "popup-anatomy-lazy.css").read_text(encoding="utf-8")
    for selector in (".dialog-head .pop-glyph", ".pop-card", ".pop-card-head", ".pop-card .pop-card-title", ".pop-count", ".popup-kinds > button > .pop-tab-glyph"):
        assert selector in sheet, f"{selector} is not in popup-anatomy-lazy.css"
    assert "backdrop-filter" not in sheet, "a blur belongs on the glass-off list, never in the anatomy sheet"
    boot = "".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "frontend" / "css").glob("[0-9]*.css")))
    assert ".pop-card" not in boot and ".pop-glyph" not in boot, "the anatomy is lazy (the boot CSS is at its cap)"
    entries = (ROOT / "frontend" / "js" / "lazy-entries.js").read_text(encoding="utf-8")
    assert 'popupAnatomy: ["/css/popup-anatomy-lazy.css", "/js/popup-glyph.js"]' in entries
    assert 'ensureModule("popupAnatomy")' in (ROOT / "frontend" / "js" / "drag-edge.js").read_text(encoding="utf-8")
    assert "popup-anatomy-lazy.css" in (ROOT / "tests" / "_css_paths.py").read_text(encoding="utf-8")
    design = design_text()
    assert "| A popup's anatomy" in design and "pop-glyph" in design and "`.pop-card`" in design


def test_a_pane_tab_row_names_sections_that_exist() -> None:
    """The glyph tab row on a Settings pane (`.pane-tabs`, `ensurePaneTabs`):
    each tab names its section by `data-target`, a glyph and a word, and a
    count is a `.pop-count` with an id the script fills."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    # Extra classes may follow (`edge-fade` on the two rows that scroll).
    navs = re.findall(r'<nav class="tabs-line popup-kinds pane-tabs(?: [a-z-]+)*" id="([a-z-]+)"[^>]*>(.*?)</nav>', html, flags=re.S)
    #: Tools and Appearance joined with L771 (the owner 2026-11-12: keep one
    #: pane each, add the jump row Skills has).
    #: Every pane of three groups or more has one now (the row at "A Settings pane's jump row", checked by
    #: `test_every_folding_settings_pane_has_a_jump_row`); this test is about the tabs' own anatomy.
    assert {"skills-tabs", "tasks-tabs", "tools-tabs", "appearance-tabs"} <= {name for name, _ in navs}
    for name, inner in navs:
        buttons = re.findall(r"<button[^>]*data-target=(['\"])(.*?)\1[^>]*>(.*?)</button>", inner, flags=re.S)
        assert len(buttons) >= 2, name
        for _quote, target, body in buttons:
            assert 'class="ph ph-' in body and "pop-tab-glyph" in body, f"{name}: a tab without a glyph"
            if target.startswith("#"):
                assert f'id="{target[1:]}"' in html, f"{name}: {target} is not in the page"
            else:
                assert target in html.replace("'", '"') or target.replace('"', "'") in html, f"{name}: {target}"
        for ident in re.findall(r'class="pop-count" id="([a-z-]+)"', inner):
            assert any(f'$("{ident}")' in p.read_text(encoding="utf-8") for p in JS), f"nothing fills #{ident}"
    controls = with_pieces("settings-controls.js")
    assert "function ensurePaneTabs(box)" in controls and "  ensurePaneTabs(box);" in controls
    activity = html[html.index('id="activity-tabs"') : html.index('id="activity-running"')]
    assert activity.count("pop-tab-glyph") == 3 and activity.count("pop-count") == 3


def test_a_pane_jump_row_names_every_group_in_the_groups_own_words() -> None:
    """L-general-569 (the owner, 2026-12-16: the quick nav "dont always match or
    cover all the titles of sections in their page like on the appearences page").
    The markup names up to eight groups in short words; `syncPaneTabs` runs as the
    row is wired, sets each tab's word to its group's heading, adds a tab for a
    group the markup left out (Your data 13, Account 11) and keeps the row in the
    page's order. The row is one line that scrolls and always sticks (the owner,
    2026-12-22: "some settings pages quick nav sections are quite tall and also
    they arent all sticky", then "a horizontal scroll bar ... sticky at the top
    and it has arrows on wither side"): this replaces wrapping and the two-line
    `data-tall` rule of 2026-12-21.
    The sweep that opens every pane and compares the words is the measurement;
    this holds the wiring."""
    panes = (ROOT / "frontend" / "js" / "settings-controls-panes.js").read_text(encoding="utf-8")
    # Two builds of this row met in a merge (w-general6 and w-perf11); the one kept is the inner `syncPaneTabs`.
    wire = panes[panes.index("function ensurePaneTabs(box)") :]
    assert "function syncPaneTabs()" in wire
    assert wire.index("    syncPaneTabs();") < wire.index("const tabs = () =>")
    css = (ROOT / "frontend" / "css" / "settings-controls-lazy.css").read_text(encoding="utf-8")
    anatomy = (ROOT / "frontend" / "css" / "popup-anatomy-lazy.css").read_text(encoding="utf-8")
    rule = anatomy[anatomy.index("\n.pane-tabs {") :].split("}", 1)[0]
    assert "overflow-x: auto" in rule and "flex-wrap" not in rule
    assert "data-tall" not in css and "data-tall" not in panes
    # the strip is in the pane tools, reached through the kit (its file was over the size bound)
    tools = (ROOT / "frontend" / "js" / "settings-pane-tools.js").read_text(encoding="utf-8")
    strip = tools[tools.index("function paneTabsStrip(nav) {") :].split("\n  }\n", 1)[0]
    # the scroll row recipe: the fades, the arrows, and a box that sticks with both
    assert 'nav.classList.add("edge-fade", "scroll-row")' in strip and "edgeFadeWire(nav)" in strip
    assert "const centre = paneTabsStrip(nav);" in wire


def test_the_theme_tile_is_the_app_drawn_over_the_name() -> None:
    """The owner's brief (magic-1226): cards show the app, not dots. Was: four overlapping dots over the name."""
    appearance = (ROOT / "frontend" / "js" / "settings-appearance.js").read_text(encoding="utf-8")
    tiles = appearance[appearance.index("function renderThemePresets()") :].split("\n  }\n", 1)[0]
    assert "miniPage(preset.values.palette, name), caption" in tiles
    assert "theme-dot" not in tiles and "borderBottom" not in tiles


def test_a_popup_title_names_its_glyph_in_node() -> None:
    import json
    import shutil
    import subprocess

    from tests._js_scope import unwrapped_copy

    if shutil.which("node") is None:
        return
    script = (
        'const vm=require("node:vm"),fs=require("node:fs");'
        'const ctx={document:{addEventListener(){}},Element:class{}};vm.createContext(ctx);'
        'vm.runInContext(fs.readFileSync(process.argv[1],"utf8")+"\\n;globalThis.f=popupGlyphFor;",ctx);'
        "console.log(JSON.stringify([\"Colour for 3 categories\",\"Manage tags\",\"Kind of link\",\"Add to 31 October\",\"Review the map before it is made\",\"Find notes worth combining\",\"Unlabelled thing\",\"Cite a source\"].map(ctx.f)));"
    )
    out = subprocess.run(["node", "-e", script, str(unwrapped_copy(ROOT / "frontend" / "js" / "popup-glyph.js"))], capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == ["palette", "tag", "link", "calendar-plus", "eye", "app-window", "app-window", "quotes"]


def test_a_popup_head_keeps_its_tools_with_close_at_the_end() -> None:
    """INBOX 1491, the owner: "minimise button is in the middle of the meeting
    popup?". The shared sheet head was `justify-content: space-between`, so
    with a title, a minimise and a close the free space was split in two and
    the minimise sat mid-head (268px from Close at 1440; People and things
    250px). The class: a head whose end group is not wrapped in
    `.dialog-head-actions` must put the title's slack on the title, not
    between the buttons, and what panel-movable.js adds (the position menu,
    minimise) goes beside Close, never after it."""
    css = sheets(*FORMER_10)
    head = re.search(r"\.sheet-head \{([^}]*)\}", css)
    assert head and "space-between" not in head.group(1), "a sheet head spreads its buttons; the title takes the slack"
    title = re.search(r"\.sheet-head > \.sheet-title,\s*\.sheet-title \{([^}]*)\}", css)
    assert title and re.search(r"flex:\s*1 1 auto", title.group(1)), "the sheet title must grow so the end group sits together"
    # No shared head recipe may spread its children: the end group would split.
    for path in sorted((ROOT / "frontend" / "css").glob("*.css")):
        for sel, body in re.findall(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", path.read_text(encoding="utf-8")):
            names = [s.strip() for s in sel.split(",")]
            if any(re.fullmatch(r"(?:\.[\w-]+ )*\.(?:sheet-head|dialog-head)(?: > \.(?:sheet-head|dialog-head))?", n.split("}")[-1].strip()) for n in names):
                assert "space-between" not in body, f"{path.name}: {sel.strip()[:60]} spreads a shared popup head"
    js = (ROOT / "frontend" / "js" / "panel-movable.js").read_text(encoding="utf-8")
    adopt = js[js.index("function panelAdopt") : js.index("function panelGripRoom")]
    # The menu joins Close's own group and `panelHeadSettle`, run by every adopt, puts it in front (2026-12-22).
    assert "(closeBtn?.parentElement || actions || head).append(st.place)" in adopt and "panelHeadSettle(panel, st);" in adopt, (
        "the position menu goes before Close when the head has no actions wrapper (it was appended after it)"
    )
    design = design_text()
    assert "| A popup head's end group" in design and "`tests/test_ui_recipes.py` (`test_a_popup_head_keeps_its_tools_with_close_at_the_end`" in design


def test_close_is_the_last_control_of_every_popup_head() -> None:
    """INBOX 1498, the owner: "this order of buttons on the guide doesnt make
    sense" (help, more, minimise, close, then a reset in its own square).
    One order for every head: the actions (move aside, put back, restart), the
    head's help and more, minimise, Close last, and no head button carries a
    fill of its own at rest. `panelHeadSettle` (panel-movable.js) is the one
    place the order is made for the buttons that file adds; this checks the
    markup that is written by hand, and the settle itself."""
    from html.parser import HTMLParser

    class Heads(HTMLParser):
        def __init__(self) -> None:
            super().__init__()
            self.stack: list[tuple[str, bool]] = []
            self.heads: list[list[str]] = []
            self.open_heads = 0

        def handle_starttag(self, tag, attrs):
            if tag in {"br", "img", "input", "meta", "link", "hr"}:
                return
            a = dict(attrs)
            is_head = "dialog-head" in (a.get("class") or "").split()
            self.stack.append((tag, is_head))
            if is_head:
                self.heads.append([])
            if tag == "button" and any(h for _t, h in self.stack[:-1]) and self.heads:
                self.heads[-1].append((a.get("aria-label") or a.get("title") or a.get("id") or "").strip())

        def handle_endtag(self, tag):
            while self.stack and self.stack[-1][0] != tag:
                self.stack.pop()
            if self.stack:
                self.stack.pop()

    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    parser = Heads()
    parser.feed(html)
    checked = 0
    for buttons in parser.heads:
        closers = [i for i, name in enumerate(buttons) if name.lower().startswith("close")]
        if not closers:
            continue
        checked += 1
        assert closers[-1] == len(buttons) - 1, f"a popup head puts a control after Close: {buttons}"
        mins = [i for i, name in enumerate(buttons) if name.lower().startswith("minimi")]
        assert not mins or mins[-1] == closers[-1] - 1, f"minimise is not just before Close: {buttons}"
    assert checked >= 20, "the head parser found too few heads to mean anything"

    js = _js_scope.unwrapped((ROOT / "frontend" / "js" / "panel-movable.js").read_text(encoding="utf-8"))
    settle = js[js.index("function panelHeadSettle") : js.index("function panelCloseBtn")]
    assert "tail.insertBefore(st.min, closeBtn)" in settle, "minimise goes directly before Close"
    # The owner, 2026-12-16 (L-chat-725), moved this order: reset and push no longer go before the head's help, which
    # put them left of the title on Find anything. They open the right-hand group that holds Close. 2026-12-22: the two
    # are one position menu (`.panel-place`), in the same place.
    assert "tail.insertBefore(st.place, ref);" in settle, "the position menu opens the group that holds Close"
    assert "own[own.indexOf(lead) + 1] || st.min || closeBtn" in settle, "a group that holds the title starts after it"
    assert js.count("panelHeadSettle(panel, st);") == 1 and "panelHeadSettle(panel, st);\n  if (st.min) {" in js, "every adopt settles the head"

    # No head button has a fill of its own at rest (hover, focus and pressed may).
    head_buttons = re.compile(r"\.(?:dialog-head-btn|panel-place|panel-min|sheet-close)\b")
    states = re.compile(r":(?:hover|focus|focus-visible|active)|\[aria-(?:expanded|pressed)|:disabled|\[disabled")
    for path in sorted((ROOT / "frontend" / "css").glob("*.css")):
        text = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
        for sel, body in re.findall(r"([^{}@]+)\{([^{}]*)\}", text):
            rest = [s.strip() for s in _unwrap(sel).split(",") if head_buttons.search(s) and not states.search(s) and ".hidden" not in s]
            fill = re.search(r"(?:^|;)\s*background(?:-color)?:\s*([^;]+)", body)
            if rest and fill and not re.fullmatch(r"none|transparent|inherit|initial|unset", fill.group(1).strip()):
                raise AssertionError(f"{path.name}: {rest[0][:70]} fills a head button at rest ({fill.group(1).strip()[:40]})")


def test_the_motion_vocabulary_is_one_set() -> None:
    """INBOX 1506 B: one set of durations, one settling curve, one gentle
    overshoot, and everything the vocabulary moves is a transform or opacity."""
    css = {p.name: re.sub(r"/\*.*?\*/", "", p.read_text(encoding="utf-8"), flags=re.S) for p in CSS}
    tokens = css["00-tokens-shell.css"]
    for name, value in (("fast", "0.12s"), ("base", "0.18s"), ("slow", "0.24s")):
        assert re.search(rf"--motion-{name}:\s*{re.escape(value)};", tokens), f"--motion-{name} is {value}"
    # One overshoot: the curve is declared once and passes 1 by a little, not a lot.
    springs = re.findall(r"--ease-spring:\s*cubic-bezier\(([^)]*)\)", tokens)
    assert len(springs) == 1 and not re.search(r"--ease-(?:overshoot|pop|bounce)\b", "".join(css.values()))
    y1 = float(springs[0].split(",")[1])
    assert 1.1 <= y1 <= 1.4, f"the overshoot is gentle, not {y1}"

    # A menu: grows on the arriving curve (the spring until the owner's two-curve pass,
    # 2026-12-21), its first eight rows arrive a step apart, no more.
    # In 10-responsive.css until UI plan 13b moved the menu recipe beside the
    # menus (07) and its keyframes to 09's closing block.
    responsive = css["07-whiteboard-misc.css"] + css["09-editor.css"]
    assert "ui-grow var(--ui-slow) var(--ease-out) 1ms" in responsive
    # No `:not(.hidden)` on the menu (2026-11-21): it made every `hidden` toggle restyle a
    # whole subtree (test_css_invalidation), and a shown menu starts its rows' animations anyway.
    # The rows are named (2026-12-26, test_css_invalidation): a bare `:nth-child` restyled the page at any insert.
    rows = r"\.action-menu > :is\(\.menu-item, [^)]*\)"
    assert re.search(rows + r":nth-child\(-n \+ 8\)", responsive)
    delays = re.findall(rows + r":nth-child\((\d+)\)\{animation-delay:([^}]*)\}", responsive)
    assert [int(n) for n, _ in delays] == list(range(2, 9)), "rows 2 to 8 each have a step of delay, and nothing past 8"
    assert all("var(--ui-step)" in d for _, d in delays)
    for frames in ("ui-grow", "ui-row"):
        body = re.search(r"@keyframes " + frames + r"\s*\{(.*?)\n\}", responsive, re.S).group(1)
        assert set(re.findall(r"([a-z-]+)\s*:", body)) <= {"opacity", "translate", "scale"}, f"{frames} moves a layout property"

    # A plus becomes a minus: the lazy sheet draws it from transforms only, the
    # still sheet removes the turn, and nothing in the frontend uses SMIL.
    lazy = css["library-lazy.css"]
    pm = [(s, b) for s, b in re.findall(r"(?:(?<=[{}])|\A)([^{}]*\.ui-pm[^{}]*)\{([^{}]*)\}", lazy)]
    assert len(pm) >= 4, "the .ui-pm recipe moved; point this lint at it"
    for selector, body in pm:
        for m in re.finditer(r"transition:\s*([^;]*);", body):
            assert re.fullmatch(r"transform var\(--ui-(?:fast|base|slow)\) var\(--ease-(?:out|spring)\)", m.group(1).strip()), (
                f".ui-pm transitions transform on a token and a curve, not {m.group(1)}"
            )
    assert '<span class="ui-pm' in (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    still = css["motion-still.css"]
    assert re.search(r'data-motion="reduced"\] \.action-menu > \*\s*\{\s*animation: none !important', still)
    # Pseudo-elements are not valid inside `:is()`, so each is its own selector.
    assert re.search(
        r'data-motion="reduced"\] \.ui-pm,\s*:root\[data-motion="reduced"\] \.ui-pm::before,'
        r'\s*:root\[data-motion="reduced"\] \.ui-pm::after\s*\{\s*transition: none !important',
        still,
    )
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert not re.search(r"<(?:animate|animateTransform|animateMotion|set)\b", html), "no SMIL in the page"

def test_the_format_panel_is_one_grid_of_helped_groups():
    """INBOX 1510(a), DESIGN.md's properties-panel row: every row is a label
    and a control on one grid; X and Y, W and H are pairs with the lock
    between W and H; each group has an icon head; spinners only under the
    pointer or the focus.

    Moved 2026-12-22 (a '?' on every head drew a column of question marks):
    the panel has one '?'. The same day the '?' became a short card, so what was
    "each group has a popover that names its controls" is asked of the Guide's
    pages for the panel: every row's own name is there."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    panel = html[html.index('<aside id="wb-format"') : html.index("</aside>", html.index('<aside id="wb-format"'))]
    assert "wb-fmt-grid" not in panel
    for row in re.findall(r'<(?:div|label) class="wb-fmt-row"[^>]*>(<[^>]+>)', panel):
        assert 'class="wb-fmt-label"' in row, row
    assert re.findall(r'data-help-for="([^"]+)"', panel) == ["wb-fmt-help"]
    groups = re.split(r'<div class="wb-fmt-group" data-fmt-group="', panel)[1:]
    assert len(groups) == panel.count('class="wb-fmt-group') >= 10, len(groups)
    #: Every board topic: the panel's groups are spread over them by what a group is for.
    from tessellate.ai.help_chat import HELP_TOPICS

    said = " ".join(t["body"] for t in HELP_TOPICS if t["id"].startswith("board-")).lower()
    asked = 0
    for group in groups:
        gid = group[: group.index('"')]
        assert re.search(r'<h4 class="wb-fmt-head"><i class="ph ph-[\w-]+" aria-hidden="true"></i><span[^>]*>[^<]+</span></h4>', group), gid
        for label in re.findall(r'<span class="wb-fmt-label"[^>]*>([^<]+)</span>', group):
            assert label.lower() in said, (gid, label)
            asked += 1
    assert asked > 60, asked
    assert panel.count('class="wb-fmt-pair"') >= 2 and re.search(r'id="wb-fmt-link" class="[^"]*\bwb-fmt-lock\b', panel)
    css = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    row = css[css.index("\n.wb-fmt-row {") :]
    assert "grid-template-columns: 6rem minmax(0, 1fr);" in row[: row.index("}")]
    assert 'input[type="number"]::-webkit-inner-spin-button {\n  opacity: 0;' in css
    assert ":is(:hover, :focus-visible)::-webkit-inner-spin-button" in css
    assert ".wb-fmt-row" not in (ROOT / "frontend" / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8")


def test_a_setting_under_an_off_parent_stays_usable():
    # The owner, 2026-11-01: "why are the glass controls disabled, i wanna use
    # them". A parent pref being off dims a row (`.dependent-off`), never
    # stops it (`.disabled-row` has no pointer); using it turns the parent on.

    settings = app_js_text() + frontend_text("settings.js") + frontend_text("settings-controls.js")
    dead = re.findall(r'toggle\(\s*"disabled-row",\s*[^;]*(?:appearancePref|bgArtOn)\(', settings)
    assert not dead, dead
    assert "function glassWake(" in settings and "function renderGlassRows(" in settings
    css = (ROOT / "frontend" / "css" / "04-chat-dock-appearance.css").read_text(encoding="utf-8")
    rule = css[css.index(".dependent-off:not(:hover,:focus-within) :is(input,select,button)") :]
    assert "pointer-events" not in rule[: rule.index("}")]


def test_a_status_line_a_render_fills_is_never_collapsed_behind_a_question_mark():
    # The owner, 2026-11-01 ("this section is structured wierdly"): the
    # Progress indicators line, long while Motion asked for less movement, was
    # collapsed into a '?' and left that '?' alone on its own line once emptied.
    body = frontend_text("settings.js").split("function collapseLongSettingHints(")[1].split("\n}\n")[0]
    assert 'label small.muted:not([id]), .setting-label small.muted:not([id])' in body


def test_a_text_field_beside_a_button_is_one_row_at_one_control_height():
    """The Clock's timer (the owner, 2026-11-02): the length field measured 41.6px
    beside a 32px Start. A field and the button beside it are sized by two
    unrelated rules, so a row that pairs them says the height and both take
    it: `.row.field-row` (DESIGN.md, "A text field beside a button"). The one
    expression is the button's own (`max(--target-min, --button-min-h)`), so a
    coarse pointer lifts the field with the button, and the field zeroes its
    vertical padding so the text centres in the shorter box. The Clock's
    timer row uses it. scratchpad/ui-sweeps/inbox1557-field-button-height.js
    measures the rows in the browser."""
    css = (ROOT / "frontend" / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8")
    floor = "max(var(--target-min), var(--button-min-h))"
    rules = {sel: body for sel, body in _rules(css) if ".row.field-row" in sel and "min-height" in body}
    assert rules, "no `.row.field-row` height rule"
    for body in rules.values():
        assert f"min-height: {floor}" in body, body
    names = " ".join(rules)
    assert ".row.field-row > input" in names and ".row.field-row > button" in names and ".select-opener" in names
    padding = next(body for sel, body in _rules(css) if sel.strip() == ".row.field-row > input")
    assert "padding-block: 0" in padding
    tools = frontend_text("clock-panel.js")
    assert 'clockEl("form", "row field-row clock-length")' in tools


def test_a_diagram_is_edited_as_blocks():
    """DESIGN.md, "A diagram edited as blocks" (1546 P2): one tree, no `innerHTML`, and the
    pointer mode answers ahead of `carry`.

    The block pane is a tree of cards a hand drags and a keyboard walks, over the one model
    the document's source is printed from. Three things keep it from becoming a second
    editor: it has one tree (a second list of the same blocks would be two states to keep
    equal), it builds its DOM from nodes (a label is a person's text, and a string of
    markup is where it would stop being one), and its pointer mode is asked before the
    generic `carry` grab, which takes every card and would win a press on a block."""
    code = (ROOT / "frontend" / "js" / "diagram-builder.js").read_text(encoding="utf-8")
    body = re.sub(r"//.*", "", code)
    assert body.count('"role", "tree"') == 1
    assert not re.search(r"innerHTML|insertAdjacentHTML|outerHTML|DOMParser", body)
    #: obj-drag.js is one closure now (ranked row 37a); these tests slice or run its private functions, so they read it as it was before it was wrapped (`_js_scope.unwrapped`): same code, same assertions.
    drag = _js_scope.unwrapped((ROOT / "frontend" / "js" / "obj-drag.js").read_text(encoding="utf-8"))
    seed = drag[drag.index("function objDragSeed(event) {") :]
    seed = seed[: seed.index("\n}\n")]
    assert "OBJ_MODES[name].seed?.(event)" in seed
    assert seed.index("OBJ_MODES[name].seed?.(event)") < seed.index("OBJ_MODES[name].grab?.(hit)")
    # 1661 D2: the toolbar is built in diagram-bar.js (lazy), still one dock named "diagram".
    assert (ROOT / "frontend" / "js" / "diagram-bar.js").read_text(encoding="utf-8").count('dataset.dockName = "diagram"') == 1, "the palette is a dock"
    css = (ROOT / "frontend" / "css" / "diagram-lazy.css").read_text(encoding="utf-8")
    assert "var(--row-h)" in css and "var(--row-gap)" in css, "the cards sit on the list-row tokens"


#: **A grid of keys or tiles, a row's bordered ghost, a `.seg` alone on its line**
#: (INBOX 1566, the owner: "I dont like excessive use of these glowy grey styled
#: buttons, they feel vibe coded ... use them intentionally"; "the pill has been
#: chucked there with no thought"). DESIGN.md's three rows: "A grid of keys or
#: tiles", "A toolbar's secondary actions, and the foot of a dialog", "A `.seg`
#: alone on its line". The Calculator and equations panel is the first surface
#: on them; the others in `docs/roadmap/agent-remaining/a30n-1103.md` are the
#: next sweep, frozen below so a new one fails and a converted one comes out.
KEY_GRIDS = {
    ("reply-kit.js", "calc-keys"): "the Calculator's keypad",
    ("math-editor.js", "math-editor-grid"): "the equation palette's tiles",
}
#: A tile or key still built as a bordered ghost, by file: only falls. Empty: the map templates' tile is `ghost quiet`
#: (no edge, no face, the tint under the pointer), measured at a 0px border.
GHOST_TILE_DRIFT: set[tuple[str, str]] = set()
#: A `.seg` and the row it shares with the control it governs, by (file, id or class string): scripted
#: (`.className = "seg ..."`) and in index.html's markup alike. A lone one says `seg-fill` instead.
SEG_SHARES_ROW: dict[tuple[str, str], str] = {
    ("skills.js", "seg seg-compact chat-skill-pace"): "`paceRow`: the label, then Auto and Manual",
    ("whiteboard-export.js", "seg seg-compact wb-export-seg"): "`.wb-export-row`: the option's name, then its choices, then what they come to",
    ("timeline-calendar.js", "seg seg-compact timeline-cal-span"): "the calendar head, beside the month and its arrows",
    ("dashboard-focus.js", "seg focus-presets-seg"): "`.focus-presets`, beside the stepper",
    ("index.html", "doc-history-filter"): "`.doc-history-bar`, beside Name this version",
    ("index.html", "seg notes-view-toggle"): "the Notes dock, beside Sort and Select",
    ("index.html", "entry-view-seg"): "the new-note box's formatting strip, between its tools and the Insert menu",
    ("index.html", "chat-mode-seg"): "the chat tool row, beside the persona and skill pickers",
    ("index.html", "timeline-view-seg"): "the Timeline dock",
    ("index.html", "reminder-filter"): "the Reminders bar, beside the search",
    ("index.html", "doc-view-seg"): "the Documents dock, beside the cluster's other controls",
    ("index.html", "doc-diagram-seg"): "the Documents dock, in place of Edit and Read for a diagram",
    ("index.html", "library-view"): "the Library dock",
    ("index.html", "library-boards-view"): "the Library dock",
    ("index.html", "library-docs-view"): "the Library dock",
    # A dropdown until the design pass of 2026-12-22; it sits beside the sort like the two above.
    ("index.html", "bookmark-view"): "the Library dock",
    ("index.html", "ocr-view"): "the OCR workspace's toolbar",
    ("index.html", "theme-seg"): "a Settings row: the label and its help, then the control",
    ("index.html", "fontsize-seg"): "a Settings row: the label and its help, then the control",
    ("index.html", "border-style-seg"): "a Settings row: the label and its help, then the control",
    ("index.html", "motion-seg"): "a Settings row: the label and its help, then the control",
    ("index.html", "privacy-range"): "the receipt's `.privacy-range-row`, beside its heading",
    ("index.html", "log-view-toggle"): "the log dock's arrange group",
}
#: Row builders held to "at most one bordered ghost, and only beside a filled button".
ROW_BUILDERS = [
    ("reply-kit.js", "replyCalcActions"),
    ("math-editor.js", "mathEditorLede"),
    ("math-editor.js", "mathEditorMount"),
    ("math-field.js", "mathFieldLatexBox"),
]


def _rule_exact(css: str, selector: str) -> str:
    """The body of the rule whose selector is exactly `selector` (comments dropped)."""
    return "\n".join(body for sel, body in _rules(css) if sel == selector)


def _js_function(name: str, fn: str) -> str:
    text = _js_scope.unwrapped(frontend_text(name))
    start = text.index(f"function {fn}(")
    return text[start : text.index("\n}\n", start)]


def test_a_grid_of_keys_or_tiles_is_the_quiet_inset_fill_with_no_edge() -> None:
    css = (ROOT / "frontend" / "css" / "key-grid-lazy.css").read_text(encoding="utf-8")
    recipe = {sel: body for sel, body in _rules(css) if ".key-grid" in sel}
    base = recipe[".key-grid > button"]
    for want in ("border: 0;", "background: var(--chip-bg);", "box-shadow: none;"):
        assert want in base, f"a key is the quiet inset fill with no edge: {want}"
    assert "var(--ghost-btn-border)" in recipe[':root[data-contrast="on"] .key-grid > button']
    filled = [sel for sel, body in recipe.items() if "var(--accent-surface)" in body]
    assert filled == [".key-grid > button.is-equals"], f"one filled key per grid: {filled}"
    for (name, grid), what in KEY_GRIDS.items():
        literals = re.findall(r'["`]([^"`]*)["`]', frontend_text(name))
        built = [lit.split() for lit in literals if grid in lit.split()]
        assert built and all("key-grid" in tokens for tokens in built), f"{what} is not on `.key-grid`"
    # No key or tile is built as a bordered ghost again (a `quiet` one has no edge).
    drift = set()
    for path in JS:
        for classes in re.findall(r'className = [`"]([^`"]*\bghost\b[^`"]*)[`"]', path.read_text(encoding="utf-8")):
            names = classes.split()
            if "quiet" in names:
                continue
            drift |= {(path.name, n) for n in names if re.search(r"-(?:key|tile)$", n)}
    assert drift <= GHOST_TILE_DRIFT, f"a grid of ghosts: {sorted(drift - GHOST_TILE_DRIFT)}"


def _bordered_ghosts(body: str) -> tuple[list[str], bool]:
    """Labelled ghost buttons a builder leaves bordered, and whether it has a filled one."""
    found = []
    for match in re.finditer(r"(?:const (\w+) = )?smallButton\(([^;]*?)\);", body):
        var, args = match.groups()
        label = re.match(r'\s*(["`])(.*?)\1', args)
        filled = re.search(r",\s*false\s*\)?$", args.strip())
        if filled or not label or (label.group(2).startswith("ph:") and " " not in label.group(2)):
            continue
        if var and re.search(rf'\b{var}\.classList\.add\([^)]*"quiet"', body):
            continue
        found.append(label.group(2))
    for match in re.finditer(r'className = "([^"]*\bghost\b[^"]*)"', body):
        names = match.group(1).split()
        if "quiet" not in names and "icon-only" not in names:
            found.append(match.group(1))
    return found, bool(re.search(r"smallButton\([^;]*,\s*false\)", body))


def test_a_row_has_at_most_one_bordered_ghost_and_only_beside_a_filled_button() -> None:
    for name, fn in ROW_BUILDERS:
        found, has_filled = _bordered_ghosts(_js_function(name, fn))
        assert len(found) <= 1, f"{fn}: a toolbar's secondary actions are `ghost quiet`, not {found}"
        assert not found or has_filled, f"{fn}: a bordered ghost {found} with no filled button beside it"
    foot = _js_scope.unwrapped(frontend_text("reply-kit.js"))
    assert 'asEquation.classList.add("quiet", "calc-as-equation")' in foot
    assert "row.append(asEquation, copy, insert)" in foot, "the one filled Insert is last"
    css = (ROOT / "frontend" / "css" / "reply-kit-lazy.css").read_text(encoding="utf-8")
    assert "justify-content: flex-end" in _rule_exact(css, ".calc-actions-buttons"), "a dialog foot sits at the end"
    assert "margin-inline-end: auto" in _rule_exact(css, ".calc-actions-buttons .calc-as-equation")


def test_a_seg_alone_on_its_line_spans_the_row() -> None:
    css = (ROOT / "frontend" / "css" / "03-dashboard-widgets.css").read_text(encoding="utf-8")
    well = _rule_exact(css, ".seg.seg-fill")
    assert "display: flex" in well and "width: 100%" in well
    assert "flex: 1 1 0" in _rule_exact(css, ".seg.seg-fill > button"), "the segments are equal"
    judged = set()
    for path in JS:
        text = path.read_text(encoding="utf-8")
        for match in re.finditer(r'\.className = "(seg(?: [^"]*)?)";', text):
            if "seg-fill" in text[match.end() : match.end() + 300]:
                continue
            judged.add((path.name, match.group(1)))
    # The markup too (index.html): keyed by the element's id, else its class string.
    html = re.sub(r"<!--.*?-->", "", (ROOT / "frontend" / "index.html").read_text(encoding="utf-8"), flags=re.S)
    for match in re.finditer(r'<div\b([^>]*)>', html):
        attrs = match.group(1)
        cls = re.search(r'\bclass="([^"]*)"', attrs)
        if not cls or "seg" not in cls.group(1).split() or "seg-fill" in cls.group(1).split():
            continue
        ident = re.search(r'\bid="([^"]*)"', attrs)
        judged.add(("index.html", ident.group(1) if ident else cls.group(1)))
    assert judged <= set(SEG_SHARES_ROW), (
        f"a `.seg` alone on its line spans the row (`seg-fill`), or SEG_SHARES_ROW names the row it joins: {sorted(judged - set(SEG_SHARES_ROW))}"
    )
    assert not set(SEG_SHARES_ROW) - judged, f"no such `.seg` now, take it out of SEG_SHARES_ROW: {sorted(set(SEG_SHARES_ROW) - judged)}"
    assert all(len(reason) > 12 for reason in SEG_SHARES_ROW.values())
    #: Inline and Display is a `.tabs-line` since INBOX 1622 (no pills in a popup), so it is no `.seg` to span.
    modes = _js_function("math-editor.js", "mathEditorModes")
    assert "tabs-line popup-kinds" in modes and 'classList.toggle("active"' in modes


def test_a_settings_action_is_a_quiet_fill_not_a_boxed_ghost() -> None:
    """INBOX 1566: Settings drew seventeen bordered ghosts on Import & export alone. A ghost in a Settings section
    has no edge: accent text until 2026-12-26, ink on the soft fill since (L-ui-modernisation-6951); only `.edged` (a
    lone secondary beside a filled button) and `.danger` keep one."""
    css = (ROOT / "frontend" / "css" / "settings-controls-lazy.css").read_text(encoding="utf-8")
    rules = {sel: body for sel, body in _rules(css) if "button.ghost" in sel and "#settings-modal" in sel}
    base = next(body for sel, body in rules.items() if ":is(:hover" not in sel and ":first-child" not in sel)
    for want in ("border-color: transparent;", "background: var(--btn-fill);", "color: var(--ink);"):
        assert want in base, want
    sel = next(sel for sel, body in rules.items() if "border-color: transparent" in body)
    assert ':not([data-contrast="on"])' in sel and all(f".{keep}" in sel for keep in ("edged", "danger", "icon-only", "quiet"))
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    edged = [found for found in re.findall(r'class="[^"]*\bedged\b[^"]*"', html) if "setting-keys" not in found]  # a key chip is a kbd, edged by its own rule
    assert edged == ['class="ghost small edged"'], "`.edged` is for a lone secondary beside a filled one"


def test_a_dialog_foot_has_one_bordered_secondary_and_its_third_action_is_quiet() -> None:
    """INBOX 1566: Manage templates, Choose a file and Turn into shapes sat bordered beside Cancel and a filled button. A
    foot's third action is `ghost quiet` and waits at the start; the Calculator's History bar, its panel buttons and the
    chat's Change the model are quiet too. INBOX 1584: the History toggle itself became a `disclosure-row` (the label and its
    count on the left), and Clear is the one quiet text action on that line."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    for ident in ("note-template-manage", "wb-import-choose"):
        assert re.search(rf'class="ghost quiet small" id="{ident}"', html), ident
    css = "\n".join(path.read_text(encoding="utf-8") for path in CSS)
    assert "margin-inline-end: auto" in _rule_exact(css, ".space-dialog-actions > .quiet:first-child")
    kit = _js_scope.unwrapped(frontend_text("reply-kit.js"))
    for want in ('"ghost small disclosure-row calc-log-toggle"', '"ghost quiet small calc-again"', 'clear.classList.add("quiet")', 'change.classList.add("quiet")'):
        assert want in kit, want
    #: Statistics, Calculator and an answer layout's record (reply-layout.js, L-chat-633): each panel's way on is quiet.
    assert kit.count('"ghost quiet small reply-panel-open"') == 3


def test_a_radical_leaves_room_between_the_sign_and_the_radicand() -> None:
    """INBOX 1566: the x in the Radical group, a Live widget and the Read view touched the root sign (one ink component at 4x;
    the radicand's top and left edge are where the browser draws the bar and the hook). Padding on the radicand is room inside
    the sign; one boot rule on every `math`, not one per surface (documents-math.js draws all three)."""
    css = (ROOT / "frontend" / "css" / "05-sidebars-themes.css").read_text(encoding="utf-8")
    assert "msqrt > *" not in (ROOT / "frontend" / "css" / "math-editor-lazy.css").read_text(encoding="utf-8")
    body = _rule_exact(css, "math :is(msqrt > *, mroot > :first-child)")
    assert re.search(r"padding:\s*0\.\d+em 0\.\d+em 0;", body), body


def test_a_doubt_is_one_check_this_chip() -> None:
    """DESIGN.md, "A doubt the app has about something it did itself": one chip on the server's word, its menu
    the reason, the runner-up, Keep and the full choice (the owner, 2026-12-22: no percentages on cards)."""
    late = frontend_text("note-cards-late.js")
    make = late[late.index("function filingCheckChip(") :]
    make = make[: make.index("\n};\n")]
    assert "entry.filing_check" in make and "ai_confidence" not in make
    assert '"review"' in make and 'setAttribute("aria-haspopup", "menu")' in make
    menus = frontend_text("chip-menus.js")
    menu = menus[menus.index("function openFilingCheckMenu(") :]
    menu = menu[: menu.index("\n}\n")]
    assert menu.index("File in ") < menu.index("Keep in ") < menu.index("Choose another category")
    assert "ai_confidence" not in menu


def test_an_offer_with_a_dismiss_is_the_split_chip() -> None:
    """DESIGN.md, "An offer on a thing that is taken or dismissed": a
    suggested tag is two halves inside one edge, a 24px dismiss half and not
    `.unlink`'s glyph after the words (INBOX 1583: the x's 28px box hung over
    the 24px chip, 4px after the words). Each half has its hover and focus
    twin, and under a finger the dismiss keeps the touch floor."""
    js = frontend_text("entry-card.js")
    loop = js[js.index("for (const tag of suggestions) {") :]
    loop = loop[: loop.index("meta.appendChild(group);")]
    assert 'discard.className = "suggested-tag-dismiss"' in loop and '"unlink"' not in loop
    css = sheets("01-forms-settings.css", "07-whiteboard-misc.css")
    dismiss = _rule_exact(css, ".entry-meta > .chip.suggested-tag > .suggested-tag-dismiss")
    assert "width: 1.5rem" in dismiss, dismiss
    # INBOX 1597 (intent moved, the owner: "these suggested tags still look wierd"): no divider between the
    # halves and the take's hover tints the whole chip, so it reads as one chip, not two boxes.
    assert "border-inline-end" not in _rule_exact(css, ".entry-meta > .chip.suggested-tag > .suggested-tag-take")
    assert "var(--chip-bg)" in _rule_exact(css, ".entry-meta > .chip.suggested-tag:has(> .suggested-tag-take:is(:hover, :focus-visible))")
    assert "outline: 1px dashed var(--border)" in _rule_exact(css, ".entry-meta > .chip.suggested-tag")
    assert "border-radius: var(--radius-pill)" in dismiss
    assert "var(--error)" in _rule_exact(css, ".entry-meta > .chip.suggested-tag > .suggested-tag-dismiss:is(:hover, :focus-visible)")
    coarse = re.search(r"@media \(max-width: 819\.98px\), \(pointer: coarse\) \{\s*\.entry-meta > \.chip\.suggested-tag > \.suggested-tag-dismiss[^{]*\{([^}]*)\}", css)
    assert coarse and "width: var(--target-min)" in coarse.group(1) and "margin-inline-end: calc(1.5rem - var(--target-min))" in coarse.group(1)


# --- A row of chips that scrolls sideways (INBOX 1578) ------------------------

_SCROLL_ROW_MEMBERS = (".library-filters", ".wb-map-templates-row", ".launch-row")


def test_a_sideways_chip_row_is_the_scroll_row_recipe() -> None:
    """Find anything's kind row hid its bar and ran under Sort. The class: a chip
    row that scrolls on x is `edge-fade scroll-row` (a thin bar on a pointer,
    the fade, arrows at an end with more behind it), and no rule of its own hides
    the bar again."""
    shell = (ROOT / "frontend" / "css" / "00-tokens-shell.css").read_text(encoding="utf-8")
    assert re.search(r"\.scroll-row \{\s*scrollbar-width: none;", shell)
    fine = shell.split("@media (hover: hover) and (pointer: fine) {\n  .scroll-row {", 1)[1].split("}", 1)[0]
    assert "scrollbar-width: thin" in fine
    # every class list that names scroll-row names edge-fade too (the arrows hang off the fade's classes)
    seen = 0
    for path in [ROOT / "frontend" / "index.html", *JS]:
        for classes in re.findall(r'(?:class="|className = ")([^"]*\bscroll-row\b(?!-)[^"]*)"', path.read_text(encoding="utf-8")):
            seen += 1
            assert "edge-fade" in classes.split(), (path.name, classes)
    # L-chat-724: Find anything's kind row no longer scrolls (one row, a More menu), so it left the recipe
    assert seen >= 4, seen
    # no rule for a member of the recipe hides its bar
    for css in CSS:
        for sel, body in _rules(css.read_text(encoding="utf-8")):
            if any(m in sel for m in _SCROLL_ROW_MEMBERS):
                assert "scrollbar-width: none" not in body, (css.name, sel)
                if "::-webkit-scrollbar" in sel:
                    assert "display: none" not in body, (css.name, sel)
    # the arrows come with the fade, and only for the class
    fade = (ROOT / "frontend" / "js" / "shell-reminders.js").read_text(encoding="utf-8")
    sync = fade.split("function syncEdgeFade(", 1)[1].split("\n}\n", 1)[0]
    assert 'bar.matches(".scroll-row")' in sync and "scrollRowArrows(bar, hidden > 1" in sync
    # the arrows are a lazy file the first overflowing row fetches (`lazyScript`), not boot's weight
    assert 'lazyScript("/js/scroll-row.js")' in sync
    arrows = (ROOT / "frontend" / "js" / "scroll-row.js").read_text(encoding="utf-8")
    assert 'button.setAttribute("aria-hidden", "true")' in arrows and "button.tabIndex = -1" in arrows
    # the finder has no wiring of its own
    assert "finderSyncFilterEdges" not in app_js_text()
    assert "`.scroll-row`" in design_text()


#: INBOX 1580 (the owner, of the Digest's "Generate this week's digest" and the
#: Calculator's "Insert as equation": "it's kinda hard to tell that its a
#: button"). The shared quiet tier (`button.ghost.quiet`, a ghost in a card)
#: stands on a fill that shows at rest; these are the places a `button.ghost` /
#: `.quiet` is drawn with no ground, each led by an icon or standing in a row,
#: a bar or a calendar whose frame is the cue. May only shrink: give one the
#: fill and delete its row. (The bars, the calendar and the key cap were named
#: on 2026-12-26, L-ui-modernisation-6951, when the test began to read the
#: resting rules it had passed over: `:not(:hover)` had hidden them.)
BORDERLESS_ICON_LED = {
    r"\.dock\b": "the dock: every control leads with its icon (DESIGN.md, the dock)",
    r"\.dock-actions\b|\.chat-composer|\.whiteboard-floating-panel|\.wb-context|\.wb-map-strip|\.doc-prose-(rowhead|tools)": "a bar of tools: the bar is the frame",
    r"\.timeline-(daystrip-label|day|monthday|cal-item|cal-dayhead)\b|\.reminder-day-row": "a day or an entry on the calendar's own ground",
    r"\.sheet-head\b|\.monitor-header-actions": "the controls beside a panel title: icon-only buttons",
    r"\.entry-actions|\.library-image-actions|\.category-actions": "a card's or a row's actions: an icon each, or a ⋯",
    r"\.capture-tools-row|\.capture-filing-row": "the capture bar's tools: an icon each",
    r"\.shortcut-key\b": "the key cap inside is drawn with its own face",
    r"\.disclosure-row": "a disclosure: its caret leads",
    r"\.doc-template-choice": "a whole tile is the target, its icon leads",
    r"\.graph-link-peek-notes|\.obj-tray-use|\.calc-again": "a row of a list (a linked note, a collected thing, a past sum): the row is the target",
    r"\.chat-dock-more-panel": "a row of the composer's options panel, an icon each",
}


def test_a_worded_button_stands_on_a_fill_or_is_a_blue_link() -> None:
    """INBOX 1580, the owner: "it's kinda hard to tell that its a button". The first answer was accent words on no ground;
    since 2026-12-26 (L-ui-modernisation-6951) a button's words are ink and a soft fill that shows at rest is what says it
    is a button. So bare dark words are the fault this looks for: a rule that takes a ghost's ground away gives its words
    the accent (a link), or is a bar, a list row or an icon tool, named above. It no longer asks that the rule also names
    the border, which let a rule that only cleared the ground pass."""
    css_all = {path.name: path.read_text(encoding="utf-8") for path in CSS}
    # The two routes into the quiet tier: ink on the fill, and the fill is a real share of the look's own ink.
    forms = css_all["01-forms-settings.css"]
    tier = next(body for selector, body in _rules(forms) if selector.startswith(":where(.card) button.ghost:where(:not(:is(dialog") and "button.ghost.quiet" in selector)
    assert "background: var(--btn-fill)" in tier and "color: var(--ink)" in tier, "the quiet tier lost its fill"
    fills = re.findall(r"--btn-fill:\s*([^;]+);", "\n".join(css_all.values()))
    #: On a light page's glass over a background the ink's share was a grey patch (the owner, 2026-12-26), so there the fill
    #: is a brighter place in the pane: white, by half or more. A mix of the two is held to both.
    ink = r"color-mix\(in srgb, var\(--ink\) (\d+)%, transparent\)"
    white = r"rgba\(255, 255, 255, (0\.\d+)\)"
    #: How far the ink's share comes back as the Opacity dial closes on a flat look.
    dial = re.escape("clamp(0%, calc((var(--glass-opacity) - 0.7) * 333.4%), 100%)")
    for fill in fills:
        inks, whites = re.findall(ink, fill), re.findall(white, fill)
        rest = re.sub(rf"{ink}|{white}|{dial}|color-mix\(\s*in srgb, |[\s,)]", "", fill)
        assert not rest and (inks or whites), f"a fill of something else: {fill}"
        assert all(int(share) >= 8 for share in inks) and all(float(share) >= 0.5 for share in whites), f"a fill too faint to see: {fill}"
    assert re.fullmatch(ink, fills[0]), "at rest the fill is the look's own ink"
    offenders = []
    for name, css in css_all.items():
        for selector, body in _rules(css):
            if not re.search(r"(?<![-\w])background(-color)?:\s*(none|transparent)\b", body):
                continue
            if re.search(r"(?<![-\w])color:\s*var\(--accent|(?<![-\w])border:\s*1px solid", body):
                continue  # a link, or a button its own drawn edge shows
            for part in (p.strip() for p in re.split(r",(?![^()]*\))", selector)):
                #: What a rule leaves out does not say what it covers: `:not(:hover)` is the resting state.
                part = re.sub(r":not\((?:[^()]|\([^()]*\))*\)", "", part)
                if not re.search(r"button\.ghost|\.ghost\.small|\.quiet\b", part):
                    continue
                if re.search(r":(hover|focus|active|disabled)|::|icon-only|icon-button|menu-item|kebab|\.danger|\.edged", part):
                    continue
                if any(re.search(pattern, part) for pattern in BORDERLESS_ICON_LED):
                    continue
                offenders.append(f"{name}: {part[:110]}")
    assert not offenders, (
        "A worded button stands on `--btn-fill`, or is a link in the accent (`.place-link`); bare dark words do not say "
        "they can be pressed (INBOX 1580; DESIGN.md, One main action per view):\n  " + "\n  ".join(offenders)
    )
    every = "\n".join(css_all.values())
    unused = [pattern for pattern in BORDERLESS_ICON_LED if not re.search(pattern, every)]
    assert not unused, f"remove from BORDERLESS_ICON_LED: {unused}"


def test_a_cards_one_action_sits_left_with_an_icon_and_a_dialogs_primary_stays_filled() -> None:
    """INBOX 1580: the Dashboard Digest's button was stretched across its card (`.dash-body` is a
    flex column) with its words centred; the two named actions lead with an icon; the Calculator's
    one filled button is still `primary`."""
    forms = (ROOT / "frontend" / "css" / "01-forms-settings.css").read_text(encoding="utf-8")
    assert "align-self: flex-start" in _rule_exact(forms, ".dash-body>button")
    dash = frontend_text("dashboard.js")
    assert dash.count('smallButton("ph:sparkle Generate this week\'s digest"') == 2
    kit = _js_scope.unwrapped(frontend_text("reply-kit.js"))
    assert 'smallButton("ph:function Insert as equation"' in kit
    assert 'insert.classList.add("primary")' in kit and "false);\n  insert.classList.add" in kit


#: The popups, menus, tooltips and previews that float and still arrive with no
#: motion recipe (INBOX 1565). May only shrink: give one its recipe in
#: ui-reveal-lazy.css (or beside its menu in 10-responsive.css) and delete it
#: here; a new floating class that is not here must carry a recipe in the same
#: commit. A preview that is a swatch drawn in place, not a thing that opens,
#: stays on the list.
UNMOTIONED_FLOATING = {
    "theme-preview",
}
FLOATING_SUFFIXES = ("menu", "popup", "popover", "tooltip", "hovercard", "dropdown", "suggest", "peek", "preview")


def _floating_and_motioned_classes() -> tuple[dict[str, str], set[str]]:
    """Classes named like a floating thing that are laid out over the page
    (position absolute or fixed, a z-index or a medium/large shadow in a rule
    whose last compound selector is the class), and every class that appears in
    a rule which moves: a `ui-` keyframe or an opacity/transform transition."""
    class_re = re.compile(r"\.([a-z][a-z0-9]*(?:-[a-z0-9]+)*)")
    floating: dict[str, str] = {}
    motioned: set[str] = set()
    for path in CSS:
        for selector, body in _rules(path.read_text(encoding="utf-8")):
            moves = bool(
                re.search(r"animation(?:-name)?\s*:[^;]*\bui-(?:fade|grow|row)", body)
                or re.search(r"transition(?:-property)?\s*:[^;]*\b(?:opacity|scale|translate|transform)\b", body)
            )
            lays_over = bool(re.search(r"position\s*:\s*(?:absolute|fixed)|z-index\s*:|box-shadow\s*:\s*var\(--shadow-(?:md|lg)", body))
            for part in selector.split(","):
                if moves:
                    motioned.update(class_re.findall(part.strip()))
            for part in _unwrap(selector).split(","):
                part = part.strip()
                if lays_over and part:
                    for name in class_re.findall(re.split(r"[\s>+~]+", part)[-1]):
                        if name.endswith(FLOATING_SUFFIXES):
                            floating.setdefault(name, path.name)
    return floating, motioned


def test_every_floating_popup_menu_tooltip_and_preview_class_carries_a_motion_recipe() -> None:
    """INBOX 1565, the owner: the graph hover card's fade is the quality wanted
    app wide. A class named `*-menu`, `*-popup`, `*-popover`, `*-tooltip`,
    `*-hovercard`, `*-dropdown`, `*-suggest`, `*-peek` or `*-preview` that is
    laid over the page must be named in a rule that moves (`ui-fade` and
    `ui-grow`, or a transition of opacity, scale or translate), so a new popup
    cannot arrive in one frame. `scratchpad/ui-sweeps/motionflag.js` measures
    what the browser then draws."""
    floating, motioned = _floating_and_motioned_classes()
    assert len(floating) >= 20, "the lint found too few floating classes: the suffixes or the detection moved"
    missing = sorted(name for name in floating if name not in motioned and name not in UNMOTIONED_FLOATING)
    assert not missing, (
        "A popup, menu, tooltip or preview class with no motion recipe (add it to a `:is()` list in "
        "ui-reveal-lazy.css or 10-responsive.css):\n  " + "\n  ".join(f"{n} ({floating[n]})" for n in missing)
    )
    stale = sorted(name for name in UNMOTIONED_FLOATING if name not in floating or name in motioned)
    assert not stale, f"remove from UNMOTIONED_FLOATING (it has a recipe now, or is gone): {stale}"


class _SettingRows(HTMLParser):
    """Every `.setting-row` in the page with its direct children, and whether a
    child holds a control or any text."""

    CONTROLS = {"input", "select", "textarea", "button", "a", "summary", "canvas", "svg", "img"}
    VOID = {"input", "br", "img", "meta", "link", "hr", "source"}

    def __init__(self) -> None:
        super().__init__()
        self.stack: list[dict] = []
        self.rows: list[dict] = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        node = {"tag": tag, "classes": (attrs.get("class") or "").split(), "id": attrs.get("id"), "kids": [], "controls": False, "text": False}
        if self.stack:
            self.stack[-1]["kids"].append(node)
        if tag in self.CONTROLS:
            for up in self.stack:
                up["controls"] = True
            node["controls"] = True
        if "setting-row" in node["classes"]:
            self.rows.append(node)
        if tag not in self.VOID:
            self.stack.append(node)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index]["tag"] == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        if data.strip():
            for up in self.stack:
                up["text"] = True


def test_a_settings_row_with_a_text_value_shares_one_alignment() -> None:
    """INBOX 1585 (the owner: "these arent aligned"): "Model latency" centred its
    label on the help button while the value sat top-aligned, 5px high; a row with
    a visible hint centred the value on the whole label block, 10.6px low. A text
    value is `.setting-control.muted` (the doctor row's recipe too), and a row that
    holds one aligns the value to the name's baseline, so the two share a line
    wherever they sit side by side. The sweep reading the centres across Settings
    at both widths and both themes: `scratchpad/ui-sweeps/settingsvalign.js`."""
    parser = _SettingRows()
    parser.feed((ROOT / "frontend" / "index.html").read_text(encoding="utf-8"))
    plain = []
    for row in parser.rows:
        values = [kid for kid in row["kids"] if "setting-label" not in kid["classes"]]
        if len(values) != 1 or values[0]["controls"] or not values[0]["text"]:
            continue
        if "muted" not in values[0]["classes"]:
            plain.append(values[0]["id"] or " ".join(values[0]["classes"]) or values[0]["tag"])
    assert not plain, f"a text value on a Settings row is `.setting-control.muted`: {plain}"
    css = "\n".join(path.read_text(encoding="utf-8") for path in CSS)
    rule = re.search(r"\.setting-row:has\(>\s*\.setting-control\.muted:not\(\.row\)\)\s*\{([^}]*)\}", css)
    assert rule, "the text-value row rule is gone (04-chat-dock-appearance.css)"
    assert re.search(r"align-items:\s*baseline", rule.group(1))
    doctor = with_pieces("settings-controls.js")
    assert 'value.className = "setting-control muted"' in doctor
    assert "A Settings row whose right side is text" in design_text()
    # A control cluster (L-ui-modernisation-459, the owner on Glass opacity:
    # "these arent aligned"): the cluster shares the name's line in a grid whose
    # first row is the name and the cluster, centred together; the name line's
    # '?' adds no height to it. `settingsvalign.js MODE=controls`: 23.94px
    # before, 1.00px after.
    flat = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    grid = re.search(r"\.setting-row:not\(\.setting-row-stack\):has\(> \.setting-label:first-child:not\(:last-child\)\)[^{]*\{([^}]*)\}", flat)
    assert grid and "display: grid" in grid.group(1) and "align-items: center" in grid.group(1), "the control row grid is gone"
    assert re.search(r"> \.setting-label \{\s*display: contents;", flat), "the label steps aside so its name shares the cluster's row"
    hint = re.search(r"\.setting-hint-row > \.graph-help-toggle \{([^}]*)\}", flat)
    assert hint and re.search(r"margin-block:\s*calc\(\(1lh - 2rem\) / 2\)", hint.group(1)), "the '?' takes no height of the name's line"


def test_an_inline_toggle_is_a_bare_switch():
    """INBOX 1600: a switch inside a bordered pill read as two containers; the track is the boundary."""
    css = re.sub(r"/\*.*?\*/", "", (ROOT / "frontend" / "css" / "06-timeline-dialogs.css").read_text(encoding="utf-8"), flags=re.S)
    bodies = [b for s, b in re.findall(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", css) if s.strip() == ".checkbox-label"]
    assert any("border: 1px solid transparent" in b for b in bodies)
    assert ".checkbox-label:has(input:checked)" not in css, "the knob says on; a checked fill doubles it"


def test_a_status_bar_popover_has_the_one_close_head() -> None:
    """INBOX 1603: "this tray popup is now showing and I cant close it, there
    isnt even a minimise or close x button". Every status-bar popover that holds
    things (Tray, Other devices) builds its head with `popoverHead`, passing its
    panel so the close x is made; none builds a bare title of its own."""
    menus = frontend_text("js/menus.js")
    panels = frontend_text("js/status-panels.js")
    assert "function popoverHead(" in panels and '"popover-close"' in panels
    for name, call in (("js/obj-tray.js", 'popoverHead("Tray"'), ("js/lan-watch.js", 'popoverHead("Other devices"')):
        text = frontend_text(name)
        assert call in text, name
        assert 'textContent = "Tray"' not in text and 'textContent = "Other devices"' not in text, name
    # A lost dragend must not keep the drag flag up (outside presses would never close again).
    flag = menus[menus.index("const dragFlag"):menus.index("function closeActionMenusOnScroll")]
    press = flag[flag.index('addEventListener("pointerdown"'):]
    assert 'kinds.delete("native")' in press[:400]
    html = frontend_text("index.html")
    assert 'id="finder-close"' in html
    # Wrapped: a bare closeFinder would take the click event for its `now` and skip the closing motion.
    assert 'getElementById("finder-close")?.addEventListener("click", () => closeFinder())' in frontend_text("js/search.js")


def test_no_settings_field_height_reaches_a_search_fields_input() -> None:
    """INBOX 1609: "the icon and text in the logs search bar arent aligned". The
    Settings-wide control height (an id rule) reached the search field recipe's
    bare input and made it 32px inside a 28px field. A rule that sizes
    `input[type="search"]` under an id must leave `.search-field-input` out."""
    offenders = []
    for path in CSS:
        text = path.read_text(encoding="utf-8")
        for m in re.finditer(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", text):
            if not re.search(r"(^|[;\s])(height|min-height)\s*:", m.group(2)):
                continue
            for sel in m.group(1).split(","):
                sel = re.sub(r"/\*.*?\*/", "", sel, flags=re.S).strip()
                if "#" in sel and sel.endswith('input[type="search"]'):
                    offenders.append(f"{path.name}: {sel}")
    assert offenders == [], offenders


def test_the_diagram_zoom_bar_is_a_plain_corner_dock():
    """DESIGN.md, "A zoom control on a picture that scrolls": a plain `.dock` over the stage, not a new bar."""
    view = (ROOT / "frontend" / "js" / "diagram-view.js").read_text(encoding="utf-8")
    css = (ROOT / "frontend" / "css" / "diagram-lazy.css").read_text(encoding="utf-8")
    assert 'bar.className = "dock dgm-zoom"' in view and "data-dock-name" not in view and "dockName" not in view
    # In the stage beside the scrolling figure, so it stays in its corner while the figure scrolls.
    assert "stage.append(bar)" in view and "stage.append(fig)" in view
    rule = css[css.index(".dgm-zoom {") : css.index("}", css.index(".dgm-zoom {"))]
    assert "position: absolute;" in rule and "box-shadow: var(--shadow-md);" in rule and "--modal-bg" in rule
    # Every control is a button with a title (the icon-only ones become aria-labels).
    assert view.count("smallButton(") == 3 and "valueField(levelHost" in view  # the fourth is the typeable readout (INBOX 1694 b)
    assert "A zoom control on a picture that scrolls" in design_text()


def test_the_canvas_draws_its_drop_target_and_marquee_on_the_overlay():
    """DESIGN.md, "A drop target, a lifted shape and a marquee on a picture": classes on overlay boxes, tokens only."""
    css = (ROOT / "frontend" / "css" / "diagram-lazy.css").read_text(encoding="utf-8")
    rule = css[css.index(".dgm-marquee {") : css.index("}", css.index(".dgm-marquee {"))]
    assert "var(--accent)" in rule and "var(--accent-soft)" in rule and "pointer-events: none;" in rule
    assert ".dgm-box.dgm-target," in css and ".dgm-box.dgm-lifted" in css
    assert "A drop target, a lifted shape and a marquee on a picture" in design_text()


def test_a_split_inside_a_dialog_or_page_is_the_sidebar_handle_on_a_grid():
    """DESIGN.md, "A split inside a dialog or page": `.sidebar-resize` as a grid item, not a handle of its own."""
    split = (ROOT / "frontend" / "js" / "diagram-split.js").read_text(encoding="utf-8")
    css = (ROOT / "frontend" / "css" / "diagram-lazy.css").read_text(encoding="utf-8")
    assert 'className = "sidebar-resize dgm-split-handle"' in split
    for needle in ('"role", "separator"', '"aria-orientation", "vertical"', '"tabindex", "0"', "trackSeparatorValue(", "prefs.set(", "ArrowLeft", "event.shiftKey"):
        assert needle in split, needle
    # A grid item, not the sidebars' absolute strip, and a variable on the grid, not a width on a panel.
    start = css.index(".dgm-split-handle.sidebar-resize {")
    # Relative since L-ui-modernisation-500 (its `::after` hit area needs a positioned box); still a grid item, never the sidebars' absolute strip.
    assert "position: relative;" in css[start : css.index("}", start)] and "position: absolute;" not in css[start : css.index("}", start)]
    assert "--dgm-list" in css and "minmax(14rem, min(var(--dgm-list)" in css and "240px" in css
    # The diagram files never build a second handle of their own.
    for js in JS:
        if js.name.startswith("diagram-") and js.name != "diagram-split.js":
            assert 'className = "sidebar-resize' not in js.read_text(encoding="utf-8"), js.name
    assert "A split inside a dialog or page" in design_text()
    # 1661 m: each side folds to a rail, one kept value so one side always shows, and no other diagram file folds a panel.
    for needle in ('"ghost small icon-only dgm-fold"', "`ghost dgm-rail`", '"aria-keyshortcuts", key', 'const FOLD = "diagram.fold"', '"BracketLeft"'):
        assert needle in split, needle
    assert "grid-template-columns: 2rem minmax(0, 1fr);" in css and "writing-mode: vertical-rl;" in css
    for js in JS:
        if js.name.startswith("diagram-") and js.name != "diagram-split.js":
            assert "dgm-rail" not in js.read_text(encoding="utf-8") and "dgm-no-outline" not in js.read_text(encoding="utf-8"), js.name


def test_the_edge_handle_and_the_rename_input_are_the_recipe():
    """DESIGN.md, "An edge handle and an input on a picture": a smallButton on the overlay, tokens only, a 44px touch target."""
    edges = (ROOT / "frontend" / "js" / "diagram-edges.js").read_text(encoding="utf-8")
    css = (ROOT / "frontend" / "css" / "diagram-lazy.css").read_text(encoding="utf-8")
    assert 'smallButton("ph:arrow-bend-down-right"' in edges and "dgm-rename" in edges and "dgm-rubber" in edges
    rule = css[css.index(".dgm-rubber {") : css.index("}", css.index(".dgm-rubber {"))]
    assert "var(--accent)" in rule
    handle = css[css.index(".dgm-handle {") : css.index("}", css.index(".dgm-handle {"))]
    assert "var(--modal-bg)" in handle and "var(--shadow-md)" in handle
    assert "dataset.side" in edges and 'dgm-handle[data-side="left"]' in css  # INBOX 1679: one handle a side
    assert "An edge handle and an input on a picture" in design_text()



def _css_rules(text: str):
    """(selector, body) pairs of the flat rules in a stylesheet, comments out."""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.findall(r"([^{}@]+)\{([^{}]*)\}", text)


def test_a_panel_fold_is_a_full_width_row_closed_as_open():
    """INBOX A2: a fold that is a full-width panel open (Thinking, Why this
    answer, Web results, a long block, Grounded in) is a full-width row
    closed, so opening never moves the layout sideways. Every one of them
    wears `.fold-summary`, so no stylesheet may give that summary a width of
    its own (a `fit-content` pill is the bug), and its caret sits at the end."""
    every = []
    for path in CSS:
        every.extend((path.name, s, b) for s, b in _css_rules(path.read_text(encoding="utf-8")))
    for name, sel, body in every:
        for one in sel.split(","):
            one = one.strip()
            if one.endswith((".fold-summary", ".chat-sources-summary")) and "[open]" not in one:
                m = re.search(r"(?<![-\w])(?:max-)?width\s*:\s*([^;]+)", body)
                assert not m or m.group(1).strip() in {"100%", "auto"}, (name, one, m.group(0))
    chat = (ROOT / "frontend/css/02-chat-graph.css").read_text(encoding="utf-8")
    assert re.search(r"\.chat-sources-summary::before\s*\{\s*order:\s*1;\s*margin-inline-start:\s*auto", chat)
    disclosure = (ROOT / "frontend/css/02-chat-graph.css").read_text(encoding="utf-8")
    assert ".fold-summary::after" in disclosure
    for name, sel, body in every:
        if "[open] > .fold-summary" in sel and ".thinking-fold" in sel + ".thinking-fold":
            assert "width: auto" not in body, (name, sel, "an open-only width means closed differs")


def test_the_ask_column_heads_are_one_recipe():
    """INBOX A1: the answer head and the Matching records head share a height
    (`--control-h-lg`) and a title size (`--text-body`), so the first box under
    each column starts at the same y."""
    def strip(p):
        return re.sub(r"/\*.*?\*/", "", (ROOT / p).read_text(encoding="utf-8"), flags=re.S)

    m = re.search(r"\.chat-half h3\s*\{([^}]*)\}", strip("frontend/css/01-forms-settings.css"))
    assert m and "min-height: var(--control-h-lg)" in m.group(1)
    m = re.search(r"\.answer-head \.msg-role\s*\{([^}]*)\}", strip("frontend/css/03-dashboard-widgets.css"))
    assert m and "font-size: var(--text-body)" in m.group(1)


#: A fold the answer surfaces draw that is not under the answer: the long
#: answer's own card (inside the answer) and a web page read in the run's
#: steps (`timeline.holder`). Every other fold is a part of the answer's foot.
NOT_FOOT_FOLDS = {"long-fold", "web-fold"}
#: A fold the row finds by its holder, so its class stays named by its one
#: builder (`test_why_this_answer_is_one_fold_built_once`, B30).
FOOT_HOLDERS = {"why-trail": "why-fold"}


def test_what_an_answer_carries_is_one_foot_row() -> None:
    """CHAT_PLAN B2, the owner: "when they stack up below it gets a little
    unprofessional". DESIGN.md "What an answer carries under it": one
    `.answer-foot-bar` of chips, built only by `answerFootGather`, from the
    parts in `ANSWER_FOOT_PARTS`. A new fold under an answer joins that list
    (or NOT_FOOT_FOLDS, with why), never a row of its own."""
    js = ROOT / "frontend" / "js"
    kit = (js / "answer-foot.js").read_text(encoding="utf-8")  # the foot moved out of answer-kit.js (function size seed)
    parts = kit[kit.index("const ANSWER_FOOT_PARTS = [") :]
    parts = parts[: parts.index("\n  ];\n")]
    finds = set(re.findall(r'find: "\.([\w-]+)', parts))
    finds |= {FOOT_HOLDERS[f] for f in finds if f in FOOT_HOLDERS}
    folds = set()
    for name in ("answer-kit.js", "answer-foot.js", "ask-compose.js", "chat-turn.js", "palette.js", "reply-kit.js"):
        for classes in re.findall(r'className = "([^"]*-fold[^"]*)"', (js / name).read_text(encoding="utf-8")):
            folds |= {c for c in classes.split() if c.endswith("-fold")}
    loose = folds - finds - NOT_FOOT_FOLDS
    assert not loose, f"a fold under an answer that is not a foot part: {sorted(loose)}"
    makers = [p.name for p in JS if '"answer-foot-bar"' in p.read_text(encoding="utf-8")]
    assert makers == ["answer-foot.js"], makers
    assert kit.count('bar.className = "answer-foot-bar"') == 1
    design = design_text()
    assert "**An answer's foot**" in design and "`answerFootGather`" in design
def test_a_message_sent_mid_reply_waits_in_the_composer_queue():
    """DESIGN.md, "One composer queue" (CHAT_PLAN B3): every chat surface makes its queue from `composerQueue`, none disables its box mid-reply, one painter."""
    js = ROOT / "frontend" / "js"
    texts = {p.name: p.read_text(encoding="utf-8") for p in js.glob("*.js")}
    for name, made in (("palette-boot.js", 'composerQueue("chat", chatQueue)'), ("palette-boot.js", 'composerQueue("agent", {'), ("help-chat.js", 'composerQueue("guide", {')):
        assert made in texts[name], name
    assert [n for n, t in texts.items() if "composerQueue.paint = " in t] == ["reply-kit.js"]
    assert [n for n, t in texts.items() if 'className = "chat-queue"' in t] == ["reply-kit.js"]
    for name, box in (("palette.js", "cmdPaletteInput"), ("help-chat.js", '$("help-chat-input")'), ("chat-turn.js", "input")):
        assert f"{box}.disabled = true" not in texts[name] and f"{box}.disabled = busy" not in texts[name], name
    assert "One composer queue" in design_text()


def test_a_zoom_readout_is_a_value_field():
    """DESIGN.md, "A number you read and may type" (INBOX 1694 b): the viewer, the diagram view and the board's zoom
    and page number are `valueField`s, so a person can type 150 and Enter or pick from the list. A readout written
    as a bare `%` text is the drift; the files that still have one are frozen and may only fall."""
    js = ROOT / "frontend" / "js"
    for name in ("lightbox-view.js", "diagram-view.js", "whiteboard.js"):
        assert "valueField(" in frontend_text(name), name
    field = (js / "value-field.js").read_text(encoding="utf-8")
    # Typeable, announced, restorable, and its list is the app's menu rather than a new one.
    # Intent moved (PR 216 review): the field still sets a phone keyboard; which one now follows what it accepts
    # (numeric for whole numbers from zero, decimal for fractions, text where a minus is), see test_value_field_review_216.py.
    for needle in ('input.inputMode = ', 'setAttribute("aria-label"', '"Escape"', "kebabMenu(", "onCommit"):
        assert needle in field, needle
    assert 'role="menu"' not in field and "style." not in field
    assert "A number you read and may type" in design_text()
    readout = re.compile(r"textContent = `[^`]*%`")
    frozen = {
        "documents-instruments.js": 1, "graph.js": 1, "library-ocr-regions.js": 1, "library-ocr-workspace.js": 1, "settings-controls.js": 1, "settings-controls-appearance.js": 4, "settings-panes.js": 1,
        "settings-appearance.js": 5, "suggestions-inbox.js": 1, "whiteboard-format.js": 2,
    }
    found = {}
    for path in JS:
        count = len(readout.findall(path.read_text(encoding="utf-8")))
        if count:
            found[path.name] = count
    over = {k: v for k, v in found.items() if v > frozen.get(k, 0)}
    assert over == {}, f"a new bare percent readout: build it with valueField ({over})"


def test_every_slider_with_a_readout_is_a_value_field():
    """INBOX 1694 c (the owner: "type in values for the thickness slider ... same with any other sliders"): a range
    input's readout is replaced by a typeable field the first time the pointer or focus reaches it
    (`valueField.range`, value-field.js), found from the slider by `output[for]`, `<id>-value` or `<id>-out`. A
    readout the finder cannot reach, or a slider built in script with a bespoke number, is the drift."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    app = app_js_text()
    field = (ROOT / "frontend" / "js" / "value-field.js").read_text(encoding="utf-8")
    # The hook: one delegated listener, then the module upgrades every slider already drawn.
    lazy = (ROOT / "frontend" / "js" / "lazy-entries.js").read_text(encoding="utf-8")
    # Pointer and keyboard both fetch it (a keyboard-only user never hovers), and only on a range input: a plain
    # number box has no readout the recipe owns, so it does not pay for the module.
    assert lazy.count('"[type=range]", "vf"') == 2 and 'warmOnFirst("focusin", "[type=range]", "vf")' in lazy and "input[max]" not in lazy and "vf:" in app
    # A surface that writes a readout in code is re-read on the next reach, or by an explicit refresh.
    assert "valueField.refresh" in field and "vfRefresh" in field
    for name in ("settings-appearance.js", "settings-panes.js"):
        assert "valueField?.refresh()" in (ROOT / "frontend" / "js" / name).read_text(encoding="utf-8"), name
    for needle in ('dispatchEvent(new Event("input"', 'dispatchEvent(new Event("change"', "slider.min", "slider.max", "slider.step", "ArrowUp"):
        assert needle in field, needle
    ids = [a or b for a, b in re.findall(r'<input[^>]*type="range"[^>]*?id="([^"]+)"|<input[^>]*?id="([^"]+)"[^>]*type="range"', html)]
    assert len(ids) >= 24
    # Every `.slider-value` readout is named for its slider, so the finder reaches it.
    for readout in re.findall(r'class="slider-value" id="([^"]+)"', html):
        base = readout[: -len("-value")]
        assert base in ids or base + "-slider" in ids, readout
    # A static slider with neither a readout nor `data-unit` (which asks for a field after it) is a scrubber or has its
    # own number box; the list is frozen and may only fall.
    bare = sorted(
        i for i in ids
        if f'id="{i}-value"' not in html and f'id="{i}-out"' not in html and f'for="{i}"' not in html
        and not re.search(rf'id="{re.escape(i)}"[^>]*data-unit=|data-unit=[^>]*id="{re.escape(i)}"|type="range" id="{re.escape(i)}" data-unit', html)
        and i.replace("-slider", "") + "-value" not in html.replace('id="', " ")
    )
    assert bare == [], bare  # graph-time-slider's date label is left alone in code (see the remaining list)
    # The history scrubber is a field that reads "3 of 12": its length is read live, since the board grows it.
    assert 'id="wb-history-slider" data-unit="" data-value-of' in html and 'hasAttribute("data-value-of")' in field
    # Sliders built in script: the files that draw one are frozen.
    built = sorted(
        p.name for p in JS if re.search(r'type = "range"|type: "range"', p.read_text(encoding="utf-8"))
    )
    # dash-art-view.js reads a date ("5 November 2026"), as graph-time-slider does: no number there to type.
    # colour-picker.js's hue slider has no readout: its number is the hex box beside it.
    assert built == ["colour-picker.js", "dash-art-view.js", "meetings-recordings-more.js", "settings-health.js", "sketch-colour.js", "whiteboard-format-colour.js"], built


def test_a_picked_sidebar_row_keeps_a_row_of_room():
    """INBOX 1696 e: a row picked or walked to at a sidebar's edge is brought in by the one helper,
    `nearestScrollParent.reveal`, with its own height of room (tests/test_row_room_1696.py runs the arithmetic)."""
    design = design_text()
    assert "**`nearestScrollParent.reveal(row)`**" in design and "tests/test_row_room_1696.py" in design
    js = ROOT / "frontend" / "js"
    settings = (js / "settings.js").read_text(encoding="utf-8")
    helper = settings.split("nearestScrollParent.reveal = function revealRow(", 1)[1].split("\n};\n", 1)[0]
    #: The room is the row's own height, not a pad in pixels.
    assert "Math.min(at.height," in helper and "box.scrollTo(" in helper
    #: The trees' keys never scroll by hand beside it.
    library = frontend_text("library.js")
    tree = library.split("function contentsTreeKeys(event) {", 1)[1].split("\n}\n", 1)[0]
    assert "nearestScrollParent.reveal(target)" in tree and "scrollIntoView" not in tree


#: Files that still decorate a built menu's rows by index into `:scope > .menu-item`. A glyph on a menu row rides on its
#: item (`lead`, the kebabMenu recipe), so a regrouped menu keeps it on the right row; these may only fall, never grow.
INDEX_MATCHED_MENU_ROWS = {"diagram-builder.js", "diagram-kindbar.js", "library-doc-types.js"}


def test_a_menu_rows_glyph_rides_on_its_item_not_on_its_index() -> None:
    js = ROOT / "frontend" / "js"
    now = {p.name for p in js.glob("*.js") if 'querySelectorAll(":scope > .menu-item")' in p.read_text(encoding="utf-8")}
    assert now <= INDEX_MATCHED_MENU_ROWS, f"{sorted(now - INDEX_MATCHED_MENU_ROWS)} match menu rows by index; give the item a `lead` instead"
    assert 'typeof item.lead === "function"' in frontend_text("sheets-selects.js")
    assert "`lead`" in design_text()


def test_a_menu_that_belongs_to_a_row_is_a_kebab_menu_with_an_anchor_and_a_choice_marks_its_current_row() -> None:
    """INBOX 1771 (hub review): the connector row's ⋯ was a hand-drawn opener whose menu a second function placed. The recipe grew one option
    instead: `kebabMenu(items, label, { anchor })` places the open menu off the anchor's box (`kebabMenu.beside`), and an item's `current`
    marks the chosen row. A surface draws neither a ⋯ nor a placement of its own."""
    js = ROOT / "frontend" / "js"
    selects = frontend_text("sheets-selects.js")
    assert "{ anchor = null } = {}" in selects and "kebabMenu.beside(menu, anchor.getBoundingClientRect(), opener)" in selects
    #: A radio row (`radio`, the chat's persona and length pill) says it as `aria-checked` instead.
    assert 'if (item.current) button.setAttribute(item.radio ? "aria-checked" : "aria-current", "true")' in selects
    css = sheets("07-whiteboard-misc.css")
    assert '.action-menu .menu-item[aria-current="true"]' in css
    design = design_text()
    assert "{ anchor: element }" in design and "`current`" in design
    users = {p.name for p in js.glob("*.js") if re.search(r"kebabMenu\.beside\(|\", \{ anchor: ", p.read_text(encoding="utf-8"))}
    assert users <= {"sheets-selects.js", "diagram-builder.js"}, f"a new row-anchored menu: name it here and measure it ({sorted(users)})"
    # no second placement: the connector file neither places a menu nor opens one at a point.
    joins = (js / "diagram-joins.js").read_text(encoding="utf-8")
    assert "function beside" not in joins and "openMenuAtPoint" not in joins and "escapeMenuToBody" not in joins


def test_a_diagram_change_is_one_marked_picture() -> None:
    """dgai-1110, DESIGN.md's recipe row: a proposed change and a compare of two versions are one picture drawn by the
    frame from the marked model, with one filled Apply beside a ghost Discard, and the versions are the document's."""
    ai = (ROOT / "frontend" / "js" / "diagram-ai.js").read_text(encoding="utf-8")
    assert ai.count("diagramAiPure.marked(") == 2 and "mermaidFill(fig, source)" in ai
    assert "CATEGORY_PALETTE.green" in ai and "createElementNS" not in ai and "innerHTML" not in ai
    assert '"ph:check Apply"' in ai and '"ph:x Discard"' in ai and 'apply.classList.add("accent")' in ai
    assert "/revisions" in ai and "localStorage" not in ai
    css = (ROOT / "frontend" / "css" / "diagram-lazy.css").read_text(encoding="utf-8")
    assert ".dgm-versions-legend > .dgm-mark-del::before" in css and "var(--error)" in css


# --- A lock toggle (INBOX 1736) ------------------------------------------------
_LT_HTML = index_html_text()
_LT_CSS = "\n".join(p.read_text(encoding="utf-8") for p in CSS)
_LT_DESIGN = design_text()


def _button(ident: str) -> str:
    match = re.search(rf'<button[^>]*id="{ident}"[^>]*>.*?</button>', _LT_HTML, re.S)
    assert match, ident
    return match.group(0)


def test_a_lock_toggle_in_the_markup_is_a_recipe_button():
    for ident in ("entry-private", "quick-note-private", "graph-new-private"):
        button = _button(ident)
        assert "lock-toggle" in button, ident
        assert 'aria-pressed="false"' in button, ident
        assert "lock-toggle-label" in button, ident


def test_a_lock_toggle_built_in_script_and_the_shared_sync_use_the_recipe():
    js = app_js_text()
    # The capture card builds its own button; sync() makes any button one.
    assert "lock-toggle" in js.split("captureCard.mountLock", 1)[1][:900]
    sync = js.split("createNoteSafely.lock = {", 1)[1].split("ask(button", 1)[0]
    assert 'classList.add("lock-toggle")' in sync
    assert "Private on" in sync
    assert "ph-lock" in sync


def test_a_lock_toggle_pressed_state_is_an_accent_fill_with_a_focus_ring():
    rule = re.search(r'button\.ghost\.lock-toggle\[aria-pressed="true"\]:is\(:hover, :active, :focus-visible\)\s*\{([^}]*)\}', _LT_CSS)
    assert rule, "no pressed rule for .lock-toggle"
    body = rule.group(1)
    assert "var(--accent-surface)" in body and "var(--on-accent)" in body
    assert re.search(r"button\.lock-toggle:focus-visible\s*\{[^}]*outline", _LT_CSS)


def test_a_lock_toggle_recipe_is_in_the_design_index():
    assert "A lock toggle" in _LT_DESIGN and "lock-toggle" in _LT_DESIGN


def test_a_lock_toggle_graph_new_note_head_groups_its_actions_on_the_right():
    block = _LT_HTML.split('id="graph-new"', 1)[1].split("graph-new-hint", 1)[0]
    assert 'class="dialog-head-actions"' in block
    assert block.index("graph-new-title") < block.index("dialog-head-actions") < block.index("graph-new-close")


def test_a_lock_toggle_graph_new_note_sends_the_lock_on_create():
    js = with_pieces("graph.js")
    save = js.split("async function saveGraphNewNote", 1)[1].split("// --- export as PNG", 1)[0]
    assert "createNoteSafely.lock" in save and ".ask(" in save
    assert "graph-new-private" in js.split("function openGraphNewNote", 1)[1].split("function placeGraphNewNote", 1)[0]


def test_a_lock_toggle_keeps_its_space_and_enter_inside_a_graph_popup() -> None:
    js = with_pieces("graph.js")
    keys = js.split('box.addEventListener("keydown"', 1)[1][:2600]
    assert 'closest?.(".graph-popup")) return' in keys


def test_a_missing_optional_package_notice_has_one_builder() -> None:
    """DESIGN.md, "A notice for a missing optional package" (INBOX 1748): a
    surface never builds its own; it calls `extraNoticeMount`."""
    own = "extra-notice.js"
    stray = [
        p.name
        for p in JS
        if p.name != own and re.search(r'createElement\([^)]*\)[^;]*;?\s*[^;]*"notice extra-notice', p.read_text(encoding="utf-8"))
    ]
    assert not stray, f"an optional-package notice built outside {own}: {stray}"
    assert "notice extra-notice hidden" in (ROOT / "frontend" / "js" / own).read_text(encoding="utf-8")
    assert "A notice for a missing optional package" in design_text()


# ---- The wrapzoom sweep (the owner, 2026-11-11: "make sure the wrapping and
# ui issues arent an issue anywhere else from zoom or resolution"). Measured by
# `scratchpad/ui-sweeps/wrapzoom-notes.js` across the zoom and resolution
# matrix; each test pins the cause of one defect class on the Notes, Library,
# Timeline and Reminders surfaces.


def test_a_footer_row_of_worded_buttons_clips_its_words_rather_than_wrapping() -> None:
    """The Writing room's Copy, Insert into a note and Save as note needed 476px
    in a 472px column at 1280, so Insert went onto a second line. The row never
    wraps: two columns give the draft 30rem (no width query of its own, see
    test_breakpoints), and under Phase 9's 600 the two ghosts keep their icon
    (`.toolbar-word`)."""
    row = _sheet_rule("04-chat-dock-appearance.css", ".draft-actions-row")
    assert "flex-wrap: nowrap" in row
    cols = _sheet_rule("04-chat-dock-appearance.css", ".draft-columns")
    assert "grid-template-columns: minmax(0, 1fr) minmax(30rem, 1fr)" in cols
    css = (_SHEETS / "04-chat-dock-appearance.css").read_text(encoding="utf-8")
    assert re.search(r"@media \(max-width: 599\.98px\) \{\s*\.draft-actions-row > button \.toolbar-word \{", css)
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    row_html = html[html.index('class="row draft-controls draft-actions-row"') :]
    row_html = row_html[: row_html.index('id="draft-save-split"')]
    assert row_html.count('<span class="toolbar-word">') == 2


def test_a_rail_opener_never_rides_over_the_strip_above_its_split() -> None:
    """At 768 Skill logs is a rail on the left and its opener (x 7 to 51) sat
    on the Library's "All" sub-tab (x 9). The strip keeps the rail clear while
    the Skills view shows, as the column beside the sidebar does. And the
    sidebar is wired when the Library surface is built: straight to Library
    after unlock, it had no opener at all."""
    css = (_SHEETS / "library-lazy.css").read_text(encoding="utf-8")
    band = css[css.index("@media (min-width: 600px) and (max-width: 819.98px)") :]
    rule = re.search(r"#tab-library > #library-subtabs:has\(~ #library-view-skills:not\(\.hidden\)\)\s*\{([^}]*)\}", band)
    # The rail sits a page gutter in from the edge since lane WL, so the strip clears that too.
    assert rule and "padding-left: calc(max(var(--sidebar-toggle-size), var(--target-min)) + 2 * var(--sidebar-toggle-inset) + var(--page-gutter))" in rule.group(1)
    js = frontend_text("sheets-selects.js")
    wired = re.search(r"for \(const name of \[([^\]]*)\]\) onSurface\(name, wire\)", js)
    assert wired and '"library"' in wired.group(1)


def test_a_split_chips_touch_overhang_is_never_clipped_or_laid_over_a_neighbour() -> None:
    """At 768 the suggested tag's 44px dismiss hung 20px past a chip that
    clips (a row's chips are `overflow: hidden`), so only the chip's own 24px
    took a press, and in cards the overhang lay over the next chip. Under a
    finger the chip keeps the overhang's width after it, never clips it, and a
    row's lane keeps the overhang's height as padding with the same negative
    margin (measured: every edge of the box hits the dismiss in rows)."""
    css = sheets("01-forms-settings.css", "07-whiteboard-misc.css")
    # The touch band's rules went to more than one file when 08 dissolved
    # (UI plan 13b); each is still under the same query.
    head = "@media (max-width: 819.98px), (pointer: coarse) {\n"
    blocks = [css[m.end() : css.index("\n}\n", m.end())] for m in re.finditer(re.escape(head), css)]
    assert any(".suggested-tag > .suggested-tag-dismiss::before," in b for b in blocks)
    band = "\n".join(b for b in blocks if ".suggested-tag" in b)
    assert re.search(r"\.entry-meta > \.chip\.suggested-tag \{\s*margin-inline-end: calc\(var\(--target-min\) - 1\.5rem\);", band)
    assert re.search(r"\.entry-list \.entry-meta > \.chip\.suggested-tag\.suggested-tag \{\s*overflow: visible;", band)
    lane = re.search(r"\.entry-meta:has\(> \.chip\.suggested-tag\) \{([^}]*)\}", band)
    assert lane and "padding-block: calc((var(--target-min) - 1.5rem) / 2)" in lane.group(1)
    assert "margin-block: calc((1.5rem - var(--target-min)) / 2)" in lane.group(1)


def _docks_html() -> list[tuple[str, str, str]]:
    """(name, opening tag, whole element) for every `.dock[data-dock-name]`."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    out = []
    for m in re.finditer(r'<div class="dock"[^>]*data-dock-name="([^"]+)"[^>]*>', html):
        depth = 0
        for t in re.finditer(r"<(/?)div\b", html[m.start() :]):
            depth += -1 if t.group(1) else 1
            if depth == 0:
                out.append((m.group(1), m.group(0), html[m.start() : m.start() + t.end()]))
                break
    return out


def test_a_dock_with_an_arrange_zone_has_somewhere_to_fold_it() -> None:
    """`fitDock` folds the arrange zone into the dock's ⋯ when the row runs out
    of room; a dock with no ⋯ (or `data-dock-more` to make one) wraps instead.
    The Questions dock had none and was two lines and 114px at 768."""
    homeless = [
        name
        for name, tag, whole in _docks_html()
        if 'class="dock-arrange' in whole.replace("dock-group dock-arrange", "dock-arrange")
        and "data-dock-more=" not in tag
        and not re.search(r'class="[^"]*\bdock-more\b', whole)
        and not re.search(r'dock-arrange[\s\S]*class="[^"]*\bdock-menu\b', whole)
    ]
    assert not homeless, f"docks whose arrange zone cannot fold: {homeless}"
    questions = next(whole for name, _, whole in _docks_html() if name == "questions")
    assert re.search(r'id="questions-refresh"[^>]*data-fold-narrow', questions)


def test_the_ask_composer_holds_its_controls_beside_the_field_at_tablet_width() -> None:
    """At 768 the controls are 391px (two 44px icons under the touch floor)
    and the field had 214px of a 638px composer, so a 14rem basis dropped the
    whole group under it. 12rem keeps one line there (measured 59px tall)."""
    css = (_SHEETS / "07-whiteboard-misc.css").read_text(encoding="utf-8")
    rule = re.search(r"\.ask-composer > #question,\s*\.ask-composer > #question:focus,\s*\.ask-composer > #question:focus-visible \{\s*flex: ([^;]+);", css)
    assert rule and rule.group(1) == "1 1 12rem"


def test_a_sticky_commit_foot_holds_one_line_and_never_hides_the_focus() -> None:
    """Quick capture's commit row was two lines at 768 (78px) and 960 at 200%
    (86px), Save dropped onto the Tags label, and at 1280 by 720 the stuck foot
    hid the category, the space picker and the document button (32px each)
    from a reader who focused them. Beside a window's width the row is one
    line, its hint taking the ellipsis with the sentence on its title; every
    control above the foot stops the foot's height short of the page's edge."""
    css = (_SHEETS / "07-whiteboard-misc.css").read_text(encoding="utf-8")
    wide = css[css.index("@media (min-width: 600px) {\n  .capture-commit-row {") :]
    wide = wide[: wide.index("\n}\n")]
    assert "flex-wrap: nowrap" in wide and "text-overflow: ellipsis" in wide and "min-width: 0" in wide
    js = (ROOT / "frontend" / "js" / "spaces-find.js").read_text(encoding="utf-8")
    fn = js[js.index("function updateCaptureSpaceLabel") :]
    assert "label.title = label.textContent" in fn[: fn.index("\n}\n")]
    lazy = (_SHEETS / "library-lazy.css").read_text(encoding="utf-8")
    foot = re.search(r"#capture > :not\(\.capture-commit-row\) :is\([^)]*\) \{([^}]*)\}", lazy)
    assert foot and "scroll-margin-bottom: calc(var(--control-h) + 2 * var(--space-2))" in foot.group(1)


def test_a_confirmations_decline_is_the_quiet_action_not_a_bordered_ghost() -> None:
    """L527: Cancel beside a tool-confirm's filled Confirm was a second bordered box.
    Accent words on no ground until 2026-12-26; ink on the soft fill since (L-ui-modernisation-6951)."""
    css = (ROOT / "frontend" / "css" / "02-chat-graph.css").read_text(encoding="utf-8")
    m = re.search(r"\.tool-confirm \.row > button\.ghost \{([^}]*)\}", css)
    assert m, "the confirmation's decline recipe is gone"
    body = m.group(1)
    assert re.search(r"border:\s*0", body) and "background: var(--btn-fill)" in body and "color: var(--ink)" in body
    assert re.search(r"\.tool-confirm \.row > button\.ghost:is\(:hover, :focus-visible\):not\(:disabled\) \{\s*background: var\(--ghost-btn-bg\)", css)


def test_a_scroll_rows_arrows_are_for_a_pointer_not_touch() -> None:
    """On touch the swipe is the control: an arrow sat over the last chip that shows and covered
    its middle at 390 (L-world-class-35, touch.js), so `hover: none` hides the arrows."""
    shell = (ROOT / "frontend/css/00-tokens-shell.css").read_text(encoding="utf-8")
    assert re.search(r"@media \(hover: none\) \{\s*button\.scroll-row-arrow\.icon-only \{\s*display: none;", shell)


def test_the_document_status_bar_gives_way_instead_of_overflowing() -> None:
    """L-world-class-36: #doc-statusbar was 80px over at 320 to 820 (overlap.js)."""
    #: The status bar's rules sit in the lazy Library sheet with the rest of the editor's (L-documents-1).
    css = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    m = re.search(r"\.doc-statusbar > #doc-caret,\s*\.doc-statusbar > \.doc-statusbar-button \{([^}]*)\}", css)
    assert m and "min-width: 0" in m.group(1) and "overflow: hidden" in m.group(1)
    assert re.search(r"\.doc-statusbar > #doc-caret \{\s*flex-shrink: 8;\s*text-overflow: ellipsis;", css)
    assert re.search(r"\.doc-statusbar-button > span \{[^}]*text-overflow: ellipsis", css)
    assert re.search(r"@media \(max-width: 599\.98px\) \{\s*\.doc-statusbar > \.doc-statusbar-button \{\s*flex-shrink: 1;", css)


def test_the_optional_package_notice_keeps_its_action_whole() -> None:
    """L-world-class-36: "Open packages" ran 21px past its button at 320 and 390 (Settings).
    The unshrinking action is now the package notice's action group, the install
    button and the close together (2026-11-22, the close never wraps alone)."""
    css = sheets(*FORMER_08)
    assert re.search(r"\.extra-notice \{\s*flex-wrap: wrap;", css)
    assert re.search(r"\.notice > \.notice-end \{[^}]*flex: none;", css)


def test_the_more_tags_chip_keeps_its_finger_target_inside_its_box() -> None:
    """L-world-class-36: the 24px "+N" chip's overhang ran 10px past its box at 390."""
    css = sheets(*FORMER_10)
    assert re.search(r"\.entry-meta\.note-meta > \.note-meta-more \{\s*min-width: var\(--target-min\);", css)


def test_a_reminders_phone_time_may_wrap_instead_of_overflowing() -> None:
    """L-world-class-36: the nowrap time ran 6px past its column at 320. It is one of the facts under the
    words now, a wrapping line the row's width allows (2026-12-22)."""
    css = (ROOT / "frontend" / "css" / "reminders-lazy.css").read_text(encoding="utf-8")
    assert "min-width: 0;" in css[css.index(".reminder-main {") :].split("}", 1)[0]
    assert "nowrap" not in css
    assert 'facts.className = "row reminder-facts' in frontend_text("shell-reminders.js") or "reminder-facts" in frontend_text("shell-reminders.js")


def test_ask_as_of_slider_is_one_value_with_the_day():
    """H8, L-world-class-91: Ask's time travel has a slider beside the day picker, the recipe "A day picked on a
    slider": days back from today, drawn right to left, typeable (`data-unit`), and kept in step with the day input."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert re.search(r'<input type="range" id="ask-as-of-slider"[^>]*data-unit=" days back"', html)
    assert html.index('id="ask-as-of"') < html.index('id="ask-as-of-slider"') < html.index('id="ask-as-of-clear"')
    css = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "frontend" / "css").glob("*.css"))
    assert re.search(r"\.ask-as-of-slider \{[^}]*direction: rtl", css)
    wiring = (ROOT / "frontend" / "js" / "settings-wiring.js").read_text(encoding="utf-8")
    assert '$("ask-as-of-slider").addEventListener("input"' in wiring
    #: L-world-class-352: the span runs from the oldest note (no fixed 365) and a typed day moves the slider. `showAskAsOf` moved to the lazy gesture-kit.js for the gzip cap.
    assert not re.search(r'id="ask-as-of-slider"[^>]*max="365"', html)
    assert "oldest_day" in (ROOT / "frontend" / "js" / "gesture-kit.js").read_text(encoding="utf-8")
    assert "box.oninput" in (ROOT / "frontend" / "js" / "gesture-kit.js").read_text(encoding="utf-8")
    design = design_text()
    assert "| A day picked on a slider" in design


def test_every_canvas_has_one_zoom_order():
    """L-world-class-351: the graph stacked In, Out, Fit, Full screen in a
    column with Fit drawn as arrows-out and Full screen as frame-corners, while
    the board's pill read Out, level, In, Fit with the same two glyphs swapped
    and Full screen up in the top bar. One order, one shape, one set of keys."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    graph = html.split('id="graph-zoom"', 1)[1].split("</div>", 1)[0]
    ids = re.findall(r'<button id="([\w-]+)"', graph)
    assert ids == ["graph-zoom-out", "graph-zoom-in", "graph-zoom-fit", "graph-fullscreen"], ids
    board = html.split('data-panel-id="zoom"', 1)[1].split("</div>", 1)[0]
    ids = re.findall(r'<button id="([\w-]+)"', board)
    assert ids[-2:] == ["wb-zoom-fit", "wb-fullscreen"], ids
    assert ids.index("wb-zoom-out") < ids.index("wb-zoom-in") < ids.index("wb-zoom-fit"), ids
    for strip in (graph, board):
        assert re.search(r'zoom-fit"[^>]*>\s*<i class="ph ph-frame-corners"', strip)
        assert re.search(r'fullscreen"[^>]*>\s*<i class="ph ph-arrows-out"', strip)
        assert "(Ctrl+-)" in strip and "Ctrl+=" in strip and "(Ctrl+0)" in strip
    widgets = (ROOT / "frontend" / "css" / "03-dashboard-widgets.css").read_text(encoding="utf-8")
    assert re.search(r"\.graph-zoom \{[^}]*flex-direction: row", widgets)
    graph_js = with_pieces("graph.js")
    keys = graph_js.split('graphZoomRoving($("graph-zoom"));', 1)[1][:1200]
    assert "event.ctrlKey || event.metaKey" in keys
    assert all(code in keys for code in ("Equal:", "Minus:", "Digit0:"))
    assert 'strip.setAttribute("aria-orientation", "horizontal")' in graph_js
    #: The larger constellation, a map of the same notebook (L-ui-modernisation-8505): it had no zoom, fit or way back.
    sky = (ROOT / "frontend" / "js" / "dash-art-move.js").read_text(encoding="utf-8")
    assert re.findall(r'button\("ph:([\w-]+)", "[^"]*\((Ctrl\+[^)]*)\)"', sky) == [
        ("minus", "Ctrl+-"), ("plus", "Ctrl+Plus or Ctrl+="), ("frame-corners", "Ctrl+0"),
    ]
    assert "bar.append(out, nearer, fit);" in sky and 'className: "graph-zoom art-zoom"' in sky
    assert all(code in sky for code in ("Equal:", "Minus:", "Digit0:"))


# --- the Help accordion is one named family (LEDGER L-world-class-114) ---------------

#: The thirteen groups of Settings, Help, in order. Each is one `h3` and one
#: `.help-accordion` that `renderHelpTopics` draws from `GET /help/topics`; a
#: topic is a `details[data-topic]` in it. A fourteenth group, or a rename, is
#: a decision for the Guide's table (`HELP_GROUPS`) and this list together.
HELP_ACCORDIONS = (
    "Getting started",
    "Writing notes",
    "Filing, tags and categories",
    "Asking Atlas",
    "Documents and code",
    "Boards and maps",
    "Library and files",
    "Graph, Timeline, Reminders and Dashboard",
    "Small tools",
    "Look and feel",
    "Models and the AI",
    "Privacy and your data",
    "Settings and support",
)

#: Topics whose own title does not bring the Guide's chat to them (the Guide ranks by
#: keywords, and these titles are phrased for a reader of the list, not an asker).
#: May only fall: LEDGER L-world-class-420 gives each its keywords.
GUIDE_MISSES_BY_TITLE = 0


def test_the_help_accordion_is_thirteen_named_groups_drawn_by_one_builder() -> None:
    from tessellate.ai.help_topics_more import HELP_GROUPS

    assert tuple(title for title, _ in HELP_GROUPS) == HELP_ACCORDIONS
    js = frontend_text("settings-find.js")
    draw = js[js.index("function renderHelpTopics(") :][:2200]
    assert 'list.className = "help-accordion"' in draw and "list.dataset.helpGroup = group.title" in draw
    assert 'document.createElement("h3")' in draw, "a group head is an h3 above its accordion"
    row = js[js.index("function helpTopicRow(") :][:600]
    assert "details.dataset.topic = topic.id" in row
    raw = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    markup = re.sub(r"<!--.*?-->", "", raw, flags=re.S)
    assert 'id="help-topics"' in markup
    pane = markup[markup.index('id="help-topics"') : markup.index('id="help-empty"')]
    assert "<details" not in pane, "a help topic is drawn from the table, never written into index.html"


def test_every_accordion_id_is_a_guide_topic_and_the_guide_finds_most_by_title() -> None:
    from tessellate.ai import help_chat
    from tessellate.ai.help_topics_more import HELP_GROUPS

    guide = {topic["id"] for topic in help_chat.HELP_TOPICS}
    listed = [topic_id for _, ids in HELP_GROUPS for topic_id in ids]
    assert sorted(listed) == sorted(guide), "an accordion row with no Guide topic, or a topic with no row"
    served = [t["id"] for g in help_chat.help_listing()["groups"] for t in g["topics"]]
    assert sorted(served) == sorted(guide), "help_listing dropped a topic the Guide has"
    misses = [
        topic["id"]
        for topic in help_chat.HELP_TOPICS
        if topic["id"] not in [t["id"] for t in help_chat.topics_for(help_chat.topic_title(topic))][: help_chat.MAX_TOPICS]
    ]
    assert len(misses) <= GUIDE_MISSES_BY_TITLE, f"{len(misses)} topics the Guide cannot find by their own title: {misses[:12]}"


# --- a popup is the kind 27.2's table rules (LEDGER L-world-class-131, decision 63) ----

#: WORLD_CLASS_PLAN 27.2, the fifteen popups the table rules. A dialog only when it must
#: interrupt (a key, an irreversible step); a form, a picker or a setting is a sheet; a history
#: is a panel read beside the page. A sheet or a panel is a `<sheet-host>` in the markup, which
#: `showModal()` lifts into `openSheet` (phone-shell.js), so the scrim, the tier, Escape, the
#: backdrop press and the leaving fade are the recipe's and every caller keeps the dialog API.
POPUP_KINDS = {
    "recovery-key-dialog": "dialog",
    "space-delete-dialog": "dialog",
    "space-create-dialog": "sheet",
    "space-edit-dialog": "sheet",
    "doc-storage-dialog": "sheet",
    "doc-template-dialog": "sheet",
    "note-template-dialog": "sheet",
    "wb-template-dialog": "sheet",
    "wb-import-dialog": "sheet",
    "quick-note": "sheet",
    "doc-history-dialog": "panel",
    "doc-ai-history-dialog": "panel",
    "doc-word-goal-dialog": "sheet",
    "goal-new-dialog": "sheet",
    "doc-dictionary-dialog": "sheet",
    "dash-widgets-dialog": "sheet",
    "doc-replace-dialog": "sheet",
    "doc-stats-dialog": "sheet",
}


def test_each_popup_is_the_kind_the_table_rules() -> None:
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    markup = re.sub(r"<!--.*?-->", "", html, flags=re.S)
    native = set(re.findall(r'<dialog\b[^>]*\bid="([^"]+)"', markup))
    hosts = dict(re.findall(r'<sheet-host\b[^>]*\bid="([^"]+)"([^>]*)>', markup))
    assert native == {i for i, kind in POPUP_KINDS.items() if kind == "dialog"}, (
        f"a popup is a native <dialog> only when it must interrupt: {sorted(native)}"
    )
    assert set(hosts) == {i for i, kind in POPUP_KINDS.items() if kind != "dialog"}, sorted(hosts)
    for ident, kind in POPUP_KINDS.items():
        if kind == "dialog":
            continue
        attrs = hosts[ident]
        assert ("data-sheet-kind=\"panel\"" in attrs) == (kind == "panel"), f"{ident} is a {kind}"
        assert "card" not in re.search(r'class="([^"]*)"', attrs).group(1).split(), f"{ident}: the sheet is the card, a host is not a second one"


def test_a_sheet_host_is_lifted_into_the_one_sheet_recipe() -> None:
    js = frontend_text("phone-shell.js")
    start = js.index('customElements.define("sheet-host", class extends HTMLElement')
    body = js[start : start + 1800]
    for needed in ("get open()", "showModal()", "close()", "openSheet({", "headless: true", 'variant: panel ? "panel" : "hosted"', "modal: !panel", 'new Event("close")'):
        assert needed in body, needed
    sheet = js[js.index("function openSheet(") :][:9000]
    assert "headless" in sheet and "if (!headless)" in sheet, "a host brings its own dialog head, so the sheet draws none"


def test_the_sheet_host_has_its_geometry_and_no_native_dialog_rules_left_for_it() -> None:
    css = sheets(*FORMER_10)
    for needed in ("sheet-host[hidden]", ".sheet-card.sheet-card-hosted", ".sheet-card.sheet-card-panel", ".sheet-overlay.sheet-hosted", ".sheet-overlay.sheet-panel"):
        assert needed in css, needed
    every = "\n".join(p.read_text(encoding="utf-8") for p in CSS)
    assert ".dash-widgets-dialog[open]" not in every, "a closed host is `hidden`, not a native [open] dialog"
    assert "#doc-history-dialog {" not in every, "a host's width is its class, so the phone rule can win"


def test_a_web_link_names_its_site_one_way() -> None:
    """Source text: a note's link card and a web search result share one host
    line rule and both name the site with `sourceHost` (L386)."""
    chat_css = (ROOT / "frontend" / "css" / "02-chat-graph.css").read_text(encoding="utf-8")
    assert re.search(r"\.link-card-host,\s*\.web-result-site\s*\{", chat_css)
    lazy = (ROOT / "frontend" / "css" / "ask-compose-lazy.css").read_text(encoding="utf-8")
    assert not re.search(r"\.web-result-site\s*\{", lazy), "a second host-line rule"
    assert "sourceHost(url)" in (ROOT / "frontend" / "js" / "markdown.js").read_text(encoding="utf-8")
    assert "sourceHost(source.url)" in (ROOT / "frontend" / "js" / "ask-compose.js").read_text(encoding="utf-8")


def test_a_show_all_button_repeated_down_a_picker_is_the_quiet_text_action() -> None:
    """INBOX 1566 sweep (L-documents-46): four bordered ghosts down the icon picker at 390 became `ghost quiet`
    (border transparent, accent text, the edge back under [data-contrast="on"]); the Reminders filter chips
    and the widget dialog's rows were already borderless."""
    assert 'more.classList.add("icon-picker-more", "quiet")' in frontend_text("icon-picker.js")


def test_a_document_in_a_list_is_a_page_not_a_line_of_grey() -> None:
    """INBOX 1325 / L-documents-54: a Library document card draws `.doc-list-page` (DESIGN.md "A document in a
    list"): tokens only, decoration (aria-hidden), text through `textContent`, between the tick and the words. The 3:4
    miniature is gone (2026-12-22): at 3.5rem its scaled words could not be read, so the page is a band at reading size.
    Its own border and ground went on 2026-12-23: they were a box inside the card's box."""
    css = (_SHEETS / "library-lazy.css").read_text(encoding="utf-8")
    rules = {sel: body for sel, body in _rules(css) if sel.startswith(".doc-list-page")}
    page, lines = rules[".doc-list-page"], rules[".doc-list-page-lines"]
    assert "block-size: 8rem" in page and "overflow: hidden" in page and "var(--radius-sm)" in page
    assert "background" not in page and "border:" not in page
    assert "font-size: var(--text-base)" in lines and "line-clamp: " in lines
    assert "scale(" not in "".join(rules.values())
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", "".join(rules.values()))
    js = frontend_text("library.js")
    assert 'page.setAttribute("aria-hidden", "true")' in js and "open.append(top, page, body, menu)" in js
    assert "innerHTML" not in js[js.index('page.className = "doc-list-page"') :][:900]


def test_a_row_with_rows_under_it_has_a_disclosure() -> None:
    """DOCUMENTS_PLAN D14 (L-documents-44): a parent row's disclosure is a quiet icon button with `aria-expanded`
    whose caret turns, and a child steps in by a spacing token per level (DESIGN.md "A list row with rows under it")."""
    css = (_SHEETS / "library-lazy.css").read_text(encoding="utf-8")
    rules = dict(_rules(css))
    assert "margin-inline-start: var(--space-7)" in rules["#library-docs-list > li.doc-tree-child"]
    assert "rotate(90deg)" in rules['.doc-tree-toggle[aria-expanded="true"] .ph']
    js = (ROOT / "frontend" / "js" / "documents-subpages.js").read_text(encoding="utf-8")
    assert 'toggle.className = "ghost icon-btn doc-tree-toggle"' in js and 'toggle.setAttribute("aria-expanded"' in js
    assert "calc(${at.depth} * var(--space-7))" in js and "style=" not in js


def test_a_board_tag_is_a_chip_a_fold_is_a_view_rule_and_a_drop_target_has_no_blur() -> None:
    """WHITEBOARD_PLAN section 12. A tag is the Library's chip, never a new pill; a folded frame hides what it holds
    through `wbItemHidden` (so export and present skip it with no code of their own); the frame under a carried item
    is an outline in a token colour, so it needs no glass-off entry; none of it adds a top-level name."""
    struct = (ROOT / "frontend" / "js" / "whiteboard-structure-more.js").read_text(encoding="utf-8")
    assert 'chip(tag, "tag wb-tag-chip"' in struct
    wb = frontend_text("whiteboard.js")
    assert "structure?.folded(kind, item)" in wb[wb.index("function wbItemHidden") :][:900]
    lazy = (_SHEETS / "library-lazy.css").read_text(encoding="utf-8")
    drop = re.search(r"\.wb-object-frame\.wb-drop-target \{([^}]*)\}", lazy)
    assert drop and "var(--accent)" in drop.group(1) and "backdrop-filter" not in drop.group(1)
    assert not re.search(r"^(?:const|let|var|function)\s", struct, re.M)


def test_a_tool_rail_is_one_tab_stop_per_section() -> None:
    """DESIGN.md "A toolbar of many tools" (L269): the board's rail is a `role=toolbar` of labelled `role=group`
    sections, roved by `whiteboard-keys.js`; the recipe row and the file must not drift apart."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    rail = html[html.index('id="wb-tool-group"') : html.index('id="wb-history-bar"')]
    assert 'role="toolbar" aria-label="Whiteboard tools"' in html
    sections = re.findall(r'<div class="wb-tool-section(?:\s[^"]*)?"[^>]*>', rail)
    assert sections and all('role="group"' in s and "aria-label=" in s for s in sections)
    src = (ROOT / "frontend" / "js" / "whiteboard-keys.js").read_text(encoding="utf-8")
    assert "tabIndex = button === keep ? 0 : -1" in src and '"Home"' in src and '"End"' in src
    design = design_text()
    assert "A toolbar of many tools" in design and "whiteboard-keys.js" in design


def test_a_note_s_provenance_is_one_chip_built_in_the_note_card() -> None:
    """L-general-13: the origin chip is drawn once, in entry-card.js, from the server's `source_kind`;
    no second place builds a `source-path` chip, and nothing reads `source_url` to draw its own."""
    card = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "entry-card.js").read_text(encoding="utf-8")
    assert card.count('"source-path"') == 1
    assert "!entry.source_kind || !entry.source_label" in card
    assert "Imported from ${entry.source_path}" not in card
    others = [
        p.name
        for p in (Path(__file__).resolve().parents[1] / "frontend" / "js").glob("*.js")
        if p.name != "entry-card.js" and '"source-path"' in p.read_text(encoding="utf-8")
    ]
    assert others == []


def test_the_overdue_triage_is_a_sheet_with_one_undo_per_act() -> None:
    """L-general-12: Triage opens `openSheet`, never a hand-built overlay, and each act (and the bulk
    one) joins the undo stack once."""
    js = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "reminder-triage.js").read_text(encoding="utf-8")
    assert "openSheet({" in js
    assert 'createElement("dialog")' not in js and "modal-overlay" not in js
    assert js.count("pushUndo(") == 3  # the outcome append, the one triage act (a row or all rows), clear done
    assert ".style." not in js and "style=" not in js


def test_a_reminder_brief_is_the_span_sheet_with_connection_rows() -> None:
    """L-general-11: the meeting-prep brief is `openSheet` with one `connectionRowEl` per note,
    never a hand-built overlay, bordered buttons or new styles."""
    js = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "reminder-notify.js").read_text(encoding="utf-8")
    body = js[js.index("async function reminderBriefSheet") :]
    body = body[: body.index("\n  }\n") ]
    assert "openSheet({" in body and "connectionRowEl(" in body
    assert 'createElement("button")' not in body and "modal-overlay" not in body
    assert ".style." not in body and "style=" not in body and "className" in body


def test_no_stylesheet_declares_the_weight_650() -> None:
    """A font with static weights (Segoe UI and most system faces) has no 650 and
    resolves it to Bold 700, so a head set at 650 drew a step heavier than the 600
    the recipes name (DESIGN.md, `.card h2`). Group heads, nav rows and titles are
    600; measured at 1366x768 the Settings heads were 600 and 650 side by side
    (L-world-class-105)."""
    hits = []
    for path in sorted((ROOT / "frontend" / "css").glob("*.css")):
        css = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
        hits += [path.name for _ in re.finditer(r"font-weight:\s*650\b", css)]
    assert not hits, f"declare 600, not 650: {hits}"


def test_a_submenu_row_carries_current_like_a_top_level_row_and_a_settings_menu_uses_it() -> None:
    """A radio or checkbox in a flyout is the row's `current` (`aria-current`), drawn by the one chosen-row rule, never a hand-drawn tick;
    the diagram builder's ... menu (Spacing, Lines, Look) is the first user (DESIGN.md "A menu behind a button")."""
    design = design_text()
    assert "A submenu row takes `current` too" in design
    menus = (ROOT / "frontend" / "js" / "menus.js").read_text(encoding="utf-8")
    assert 'item.current) button.setAttribute("aria-current", "true")' in menus.split("function buildMenuItemButton(", 1)[1].split("\n}\n", 1)[0]
    embed = (ROOT / "frontend" / "js" / "diagram-embed.js").read_text(encoding="utf-8")
    assert "current: level === now" in embed and "current: hand" in embed


def test_the_agent_asks_in_one_card_and_a_suggested_edit_is_the_document_diff() -> None:
    """L-world-class-181: the agent's request is drawn by tool-consent.js alone (what, why, Allow,
    Allow always, Decline), and a suggested edit is `docRenderDiff` with per-hunk toggles, never a
    second diff. "Allow always" is never offered for a removal."""
    js_dir = Path(__file__).resolve().parents[1] / "frontend" / "js"
    consent = (js_dir / "tool-consent.js").read_text(encoding="utf-8")
    assert "docRenderDiff(view, ops, { hunks, skipped, onToggleHunk" in consent
    assert "diff-removed" not in consent and "diff-added" not in consent
    # L-chat-352: the one rule (toolConsentRemembers) also covers a removal, a parked taint card and
    # an online tool, so the button test moved from `!event.removes` into that function.
    assert "if (toolConsentRemembers(event)) row.appendChild(" in consent
    assert "removes" in consent[consent.index("function toolConsentRemembers") :][:400]
    assert "skip_hunks: skip" in consent
    others = [p.name for p in js_dir.glob("*.js") if p.name != "tool-consent.js" and "/chat/tools/execute\", {" in p.read_text(encoding="utf-8") and "Allow always" in p.read_text(encoding="utf-8")]
    assert others == []
    kit = frontend_text("answer-kit.js")
    body = kit[kit.index("function renderToolConfirm(") :]
    body = body[: body.index("\n}\n")]
    assert 'lazyScript("/js/tool-consent.js")' in body and "smallButton(" not in body
    assert ".style." not in consent and "style=" not in consent


def test_an_agent_edit_in_the_open_document_is_the_card_s_press() -> None:
    """L-documents-41: the in-editor review draws the card's own hunks with the suggestion mode's
    marks, and never saves on its own: every way out of it is the card's Allow or Decline."""
    js_dir = Path(__file__).resolve().parents[1] / "frontend" / "js"
    review = (js_dir / "doc-agent-review.js").read_text(encoding="utf-8")
    consent = (js_dir / "tool-consent.js").read_text(encoding="utf-8")
    assert 'ins.className = "cm-suggest-ins"' in review and 'class: "cm-suggest-del"' in review
    assert "docRenderDiff(" not in review and "docDiffLines(" not in review
    assert "/chat/tools/execute\", {" not in review.split("saved(result, ran)")[0]
    assert "if (all === false) onReject();\n      else onAccept();" in review
    assert "onAccept: () => allow(false), onReject: decline" in consent
    assert "CM.state.EditorState.readOnly.from(f" in review


def test_the_capture_strip_recipe_holds() -> None:
    """The formatting strip's four rules (DESIGN.md, the toolbar with more tools than a row holds).

    Reported on Capture: the menu opener a filled pill among bare buttons, Insert the first tool
    behind More with room to spare, and a caret as tall as the three-line placeholder.
    """
    theme = "\n".join((ROOT / "frontend" / "js" / n).read_text(encoding="utf-8") for n in ("documents-cm-theme.js", "documents-cm-theme-rules.js"))
    placeholder = re.search(r'"\.cm-placeholder":\s*\{([^}]*)\}', theme)
    assert placeholder and 'position: "absolute"' in placeholder.group(1), (
        "a placeholder in the line's flow makes an empty line as tall as the placeholder"
    )
    css = (ROOT / "frontend" / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8")
    assert re.search(r"\n\.doc-toolbar summary:not\(\.fold-summary, \.chat-sources-summary\) \{[^}]*background: none", css), (
        "the strip's menu opener is bare: the plain summary's rule would paint it as a pill"
    )
    docs = documents_text()
    extras = docs[docs.index("function mountEditorToolbarExtras"):]
    extras = extras[: extras.index("for (const menu of EDITOR_TOOLBAR_MENUS)")]
    assert extras.index('"ph:plus Insert"') < extras.index("doc-toolbar-pair"), (
        "the row folds from its end, so Insert must come before the Undo and Indent pairs"
    )
    assert 'document.fonts?.addEventListener?.("loadingdone", fitDocToolbars)' in docs, "a late font must refit the strip"
    #: The note's Live, Source and Read switch (L-documents-53) sat in the strip as a `.seg` well: 40px
    #: tall beside 32px tools, every segment filled and the chosen one rimmed (the owner: a grey pill that
    #: pushed Insert to a hidden line). In the strip it is the strip's own buttons, the chosen one in the
    #: strip's one "on" (the accent edge and soft fill, as Bold pressed).
    seg = _css_block("#note-toolbar > #entry-view-seg")
    assert re.search(r"padding:\s*0", seg) and re.search(r"background:\s*transparent", seg), seg
    rest = _css_block("#note-toolbar > #entry-view-seg > button:not([aria-pressed=\"true\"])")
    assert re.search(r"background:\s*transparent", rest) and "box-shadow: none" in rest, rest
    on = _css_block("#note-toolbar > #entry-view-seg > button[aria-pressed=\"true\"]")
    assert "var(--accent-soft)" in on and "var(--accent)" in on and "box-shadow: none" in on, on


def test_the_map_of_meaning_names_groups_and_draws_ties_with_one_recipe() -> None:
    """Owner 2026-11-22: the Map of meaning is names, nearest-meaning ties and a fallback line, all from
    the one projection route; the layout control carries its own help, and DESIGN.md indexes it."""
    graph = with_pieces("graph.js")
    canvas = canvas_text()
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    design = design_text()
    assert "mapLinks" in graph and "gcDrawMeaningNames" in canvas
    assert 'data-help-for="graph-layout-help"' in html and 'id="graph-layout-help"' in html
    assert "The meaning map" in design and "gcDrawMeaningNames" in design
    assert "mapLinks" not in canvas.replace("graphLate.mapLinks", "")  # one tie builder, in graph.js


def test_a_glyph_swapping_toggle_is_complete() -> None:
    """L457: `data-glyph-on` needs its `-off`, `aria-pressed` and a glyph that is one of the two."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "frontend"
    files = [root / "index.html", *(root / "surfaces").glob("*.html")]
    found = 0
    for path in files:
        text = path.read_text(encoding="utf-8")
        for tag in re.finditer(r"<button\b[^>]*data-glyph-on=[^>]*>.*?</button>", text, re.S):
            found += 1
            html = tag.group(0)
            on = re.search(r'data-glyph-on="([^"]+)"', html).group(1)
            off = re.search(r'data-glyph-off="([^"]+)"', html)
            assert off and "aria-pressed=" in html, f"{path.name}: {on} needs data-glyph-off and aria-pressed"
            icon = re.search(r'<i class="ph ([^" ]+)', html)
            assert icon and icon.group(1) in (on, off.group(1)), f"{path.name}: glyph is neither state"
    assert found >= 2


def test_a_muted_empty_line_built_in_js_is_the_recipe():
    """L765 (owner 2026-11-12: align to the recipe): an element a script gives `muted` and then fills
    with "No ..." or "Nothing ..." is `.empty-line`, as the static `<p id="...-empty">` lines are."""
    off = []
    for path in sorted((ROOT / "frontend" / "js").glob("*.js")):
        lines = path.read_text(encoding="utf-8").split("\n")
        for i, line in enumerate(lines):
            made = re.match(r'\s*(\w+)\.className = "(muted[^"]*)";', line)
            if not made or "empty-line" in made.group(2):
                continue
            if re.search(rf'\b{made.group(1)}\.textContent = [`"\'](No |Nothing )', "\n".join(lines[i + 1 : i + 5])):
                off.append(f"{path.name}:{i + 1}")
    assert not off, f"an empty line off the recipe: {off}"


def test_a_row_added_or_removed_after_first_paint_fades_and_the_first_paint_never_does():
    """L462: lists key their rows (`windowRows.keyed`, row-window.js) so a refresh reuses the nodes it
    already drew; only a row that arrives after the first paint wears `.row-enter`, a row that goes
    wears `.row-leave` for a beat, and both are opacity only, on `--ui-fast`, off under reduced motion."""
    css = {p.name: re.sub(r"/\*.*?\*/", "", p.read_text(encoding="utf-8"), flags=re.S) for p in CSS}
    rules = "".join(b for n, b in css.items() if n != "motion-still.css")
    for name in ("row-enter", "row-leave"):
        assert re.search(rf"\.{name}\s*\{{[^}}]*animation:\s*row-fade-(?:in|out) var\(--ui-fast\) var\(--ease-out\)", rules), f".{name} is one opacity fade on --ui-fast"
    for frames in ("row-fade-in", "row-fade-out"):
        body = re.search(rf"@keyframes {frames}\s*\{{(.*?)\}}\s*\}}", rules, re.S).group(1)
        assert set(re.findall(r"([a-z-]+)\s*:", body)) == {"opacity"}, f"{frames} moves only opacity"
    assert re.search(r'data-motion="reduced"\][^{]*\.row-enter[^{]*\{\s*animation:\s*none;', css["motion-still.css"])
    assert re.search(r'data-motion="reduced"\][^{]*\.row-leave', css["motion-still.css"])
    keyed = (ROOT / "frontend" / "js" / "row-window.js").read_text(encoding="utf-8")
    assert "windowRows.keyed" in keyed, "the keyed-rows helper lives on windowRows (no new global name)"
    # Never on the first render: the class is added only once something was painted and the list is on screen.
    assert re.search(r"live = painted &&", keyed) and re.search(r"if \(live && !old\)[^\n]*row-enter", keyed), "row-enter waits for the first paint"
    reminders = (ROOT / "frontend" / "js" / "shell-reminders.js").read_text(encoding="utf-8")
    reminders += (ROOT / "frontend" / "js" / "reminder-edit.js").read_text(encoding="utf-8")
    assert "windowRows.keyed" in reminders and "reminderRows.row(" in reminders, "Reminders keys its rows by id"
    #: The chat list moved to chat-list.js on the other branch.
    chats = (ROOT / "frontend" / "js" / "chat-list.js").read_text(encoding="utf-8")
    assert "windowRows.keyed" in chats and "loadConversationList.rows.row(" in chats, "the chat list keys its rows by id"
    library = (ROOT / "frontend" / "js" / "library-render.js").read_text(encoding="utf-8")
    assert "windowRows.keyed(true)" in library and "renderLibrary.rows.row(" in library, "the Library fades a new card in (ids only, no node reuse)"
    timeline = (ROOT / "frontend" / "js" / "timeline.js").read_text(encoding="utf-8")
    assert "windowRows.keyed(true)" in timeline and "timelineWindow.rows.row(" in timeline, "the Timeline feed fades a new row in"
    assert "timelineWindow.rows.end(feed, [...visible], true)" in timeline, "a later page is marked seen, never new"


def test_the_sidebar_is_a_hierarchy_of_two() -> None:
    """L-ui-modernisation-296: the Notes sidebar drew Categories, Most used and
    Saved searches all at 16px/600 ink, three rival titles. The title stays the
    heading; the two groups under it are the eyebrow (12px/600 muted, measured
    at 1440). The h2 markup stays, so the fold carets still find their heads."""
    forms = (ROOT / "frontend/css/01-forms-settings.css").read_text(encoding="utf-8")
    eyebrow = forms[forms.index(".card h3,\n.eyebrow,") :]
    eyebrow = eyebrow[: eyebrow.index("}")]
    assert "#sidebar :is(#most-used-box, #saved-finds-box) > h2 {" in eyebrow
    folds = frontend_text("categories-panel.js")
    assert 'head: () => document.querySelector("#most-used-box h2")' in folds
    assert 'head: () => document.querySelector("#saved-finds-box h2")' in folds


def test_a_diagram_builder_message_is_seen_as_well_as_heard():
    """L-documents-126 (audit 2026-12-06 row 2): all 89 `say(` calls wrote only to the visually hidden
    `.dgm-live`, so a refusal ("No block in the diagram has those words.") changed nothing on screen.
    One `say` writes both; only the arrow walk and a pane's fold may speak alone (each shows itself)."""
    js = ROOT / "frontend" / "js"
    builder = (js / "diagram-builder.js").read_text(encoding="utf-8")
    say = builder[builder.index("const say = (S, text) =>") :]
    say = say[: say.index("\n  };\n")]
    assert "S.live.textContent = text" in say and "diagramModel.kindbar?.said(S, text)" in say
    bar = (js / "diagram-kindbar.js").read_text(encoding="utf-8")
    said = bar[bar.index("function said(S, text)") :]
    said = said[: said.index("\n  }\n")]
    assert "S.said.textContent = text" in said and 'setAttribute("aria-hidden", "true")' in said
    speakers = sorted(p.name for p in js.glob("diagram-*.js") if "S.live.textContent =" in p.read_text(encoding="utf-8"))
    assert speakers == ["diagram-builder.js", "diagram-split.js", "diagram-view.js"], speakers
    rule = (ROOT / "frontend" / "css" / "diagram-lazy.css").read_text(encoding="utf-8")
    rule = rule[rule.index(".dgm-said {") :]
    rule = rule[: rule.index("}")]
    for decl in ("position: absolute;", "pointer-events: none;", "z-index: var(--layer-raised);"):
        assert decl in rule


def test_a_dock_that_scrolls_keeps_its_menu_in_reach():
    """L-documents-128 (audit 2026-12-06 row 4): at 390 the flowchart dock scrolled 341 px of controls in 300
    and its menu, the only way to Suggest, Redo, Ask and Copy as, lay 31 px past the bar. Every rule that lets a
    diagram dock scroll pins the menu at its end, on a ground nothing shows through."""
    css = (ROOT / "frontend" / "css" / "diagram-lazy.css").read_text(encoding="utf-8")
    blocks = [b for b in re.split(r"\n(?=@)", css) if ".dgm-dock:has(> .dgm-addsplit) {\n    flex-shrink: 0;\n    overflow-x: auto;" in b
              or ".dgm-dock:has(> .dgm-addsplit) {\n    overflow-x: auto;" in b]
    assert len(blocks) == 2, len(blocks)
    for block in blocks:
        menu = block[block.index(".dgm-dock:has(> .dgm-addsplit) .dgm-more {") :]
        menu = menu[: menu.index("}")]
        for decl in ("position: sticky;", "inset-inline-end: 0;"):
            assert decl in menu
        # The ground is the stuck-ground recipe's (bare at rest, opaque once stuck), not a --card of its own (INBOX 1489).
        assert "var(--card)" not in menu
    recipe = (ROOT / "frontend" / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8")
    recipe = recipe[recipe.index("@supports (container-type: scroll-state)") :][:2500]
    assert ".dgm-dock:has(> .dgm-addsplit) .dgm-more::before" in recipe and "var(--modal-bg-opaque)" in recipe



def test_a_stuck_bar_fades_its_edges():
    """The owner, 2026-12-13: notes peeked above and around the stuck Notes dock, cut hard at its edges. While
    stuck it fills the strip's margin above it and fades the rows below into the ground, a gradient and never a
    blur (a blur under a sticky bar is redrawn on every scrolled frame)."""
    #: In the sheet the Notes sidebar loads (sidebar-folds-lazy.css): the boot stylesheets are at their cap.
    css = (ROOT / "frontend" / "css" / "sidebar-folds-lazy.css").read_text(encoding="utf-8")
    sel = '#tab-notes .dock[data-dock-name="notes"][data-scrolled="1"]'
    shared = css[css.index(f"{sel}::before,\n  {sel}::after {{") :]
    shared = shared[: shared.index("}")]
    assert "pointer-events: none;" in shared and "position: absolute;" in shared
    below = css[css.rindex(f"{sel}::after {{\n") :]
    below = below[: below.index("}")]
    assert "linear-gradient(to bottom, var(--modal-bg-opaque), transparent)" in below and "top: calc(100% - var(--radius-lg) + 1px);" in below
    above = css[css.index(f"{sel}::before {{\n") :]
    above = above[: above.index("}")]
    assert "bottom: calc(100% - var(--radius-lg) + 1px);" in above and "var(--modal-bg-opaque)" in above
    assert "backdrop-filter" not in shared + below + above


def test_a_dock_that_opens_a_card_is_the_cards_head():
    """L-ui-modernisation-3060: 17 of 17 card docks were a bordered box inside a bordered box, their title 11px in from
    the content under it. The dock is the card's own head: edge to edge, the card's inset, one hairline, no fill."""
    css = (ROOT / "frontend" / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8")
    rule = css[css.index(".card > .dock:first-child {") :]
    rule = rule[: rule.index("}")]
    for line in (
        "margin: calc(-1px - var(--card-pad-y)) calc(-1px - var(--card-pad-x)) var(--card-pad-y);",
        "padding-inline: var(--card-pad-x);", "border-color: transparent transparent var(--border);", "border-radius: 0;", "background: none;",
    ):
        assert line in rule, line


#: A coloured bar down one side says "selected", "quoted", "warning" and "generated" all at once, so it says nothing.
#: Neutral structure (`--border`, `--divider`), the one `--quote-bar` and these are what is left; it only shrinks.
SIDE_STRIPES = {
    "var(--callout-accent)",  # a callout's kind, the writer's own choice
    "var(--wb-branch-edge)",  # a mind map branch's own colour
    "currentColor",  # an arrowhead
    "var(--error)", "var(--warn)",  # a log line's level, in a wall of log lines
}


def test_no_side_stripe_marks_a_state():
    found = {}
    for path in sorted((ROOT / "frontend" / "css").glob("*.css")):
        css = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
        for colour in re.findall(r"border-(?:left|inline-start): [2-9]px solid ([^;]+);", css):
            if colour not in SIDE_STRIPES | {"var(--border)", "var(--divider)"}:
                found.setdefault(path.name, []).append(colour)
    assert found == {"diagram-lazy.css": ["var(--accent)"]}, (
        f"{found}: a selected row takes the selected fill, quoted words take `var(--quote-bar)`, a notice is `.notice`"
    )
    #: The same stripe as an inset shadow: a note's own colour in rows, and the Library's book spines, are content.
    inset = {
        colour
        for path in (ROOT / "frontend" / "css").glob("*.css")
        for selector, body in _rules(re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S))
        for colour in re.findall(r"inset [2-9]px 0 0 ([^;,]+)", body)
        if not selector.strip().startswith(".library-")
    }
    assert inset <= {"var(--swatch)"}, inset


def test_the_editors_card_sets_its_padding_through_the_card_tokens() -> None:
    """A head reaches its card's edge by the two padding tokens; the editor's card set `padding` alone, so an open
    document's head stood 4px outside the card on three sides."""
    for body in [b for s, b in _rules(_css_all()) if s.strip() in (".doc-main", "#tab-documents:not(.doc-focus) .doc-main")]:
        for value in re.findall(r"(?<![-\w])padding(?:-inline|-block)?: ([^;]+);", body):
            assert "--card-pad-" in value or value.strip() == "0", value


def test_high_contrast_outranks_every_looks_own_colours() -> None:
    """High contrast set its tokens at one class less than a look's dark palette, so in every look but Classic the quiet
    text, the panels and the edges stayed as they were (4.41:1 for a muted hint in the default look)."""
    css = {p.name: re.sub(r"/\*.*?\*/", "", p.read_text(encoding="utf-8"), flags=re.S) for p in (ROOT / "frontend" / "css").glob("0*.css")}
    blocks = [s.strip() for s, body in _rules(css["02-chat-graph.css"]) if "--muted: var(--ink)" in body]
    looks = [s.strip() for s, body in _rules(css["05-sidebars-themes.css"]) if "--muted:" in body and s.strip().startswith(":root[")]
    assert len(blocks) == 1 and looks
    assert blocks[0].count("[") > max(s.count("[") for s in looks)

def test_a_side_panels_title_is_level_with_the_pages() -> None:
    """The panel's head row is a control-h-lg tall and a dock's a dense control: started at the same inset, "Chats"
    stood 2px under "New chat". Row and toggle both start at `--sidebar-toggle-top`, which takes the half off."""
    css = _css_all()
    assert re.search(r"--sidebar-toggle-top: calc\(var\(--sidebar-toggle-inset\) - \(.*--control-h-dense.*\) / 2\);", css)
    assert "margin-top: calc(var(--sidebar-toggle-top) - var(--card-pad-y));" in css
    toggle = [b for s, b in _rules(css) if s.strip().endswith(".sidebar-collapse-toggle") and "position: absolute" in b]
    assert toggle and any("top: var(--sidebar-toggle-top);" in b for b in toggle)


#: L-ui-modernisation-396, DESIGN.md's "One resize phase": a window resize listener of its own reads
#: the layout another listener has just written. Work on a resize is a job in the one phase
#: (prefs.js `onViewportResize`, `observeSize`); the listeners left only fall.
WINDOW_RESIZE_LISTENERS = 2


def test_work_on_a_resize_is_a_job_in_the_one_phase() -> None:
    found = sum(len(re.findall(r'window\.addEventListener\(\s*"resize"', p.read_text(encoding="utf-8"))) for p in JS)
    assert found <= WINDOW_RESIZE_LISTENERS, (
        f"{found} window resize listeners against {WINDOW_RESIZE_LISTENERS}: a new one is a job in the one resize "
        "phase (`onViewportResize({ read, write })`, DESIGN.md's recipe index)"
    )
    design = design_text()
    index = design[design.index("## The recipe index") :]
    assert "**One resize phase** (prefs.js)" in index and "`onViewportResize(job)`" in index
    prefs = frontend_text("prefs.js")
    assert prefs.count("new ResizeObserver(") == 1 and prefs.count('window.addEventListener("resize"') == 1


#: L-ui-modernisation-401: on a board, eight window resizes at 4x spent 520 of 574ms of ResizeObserver time in the
#: panel metrics' `publish`: three observers of their own, each writing a property on the board's section that the
#: next one's read (the tools row's `offsetTop`) restyled the whole board for (7,254 elements). The board's own
#: observers only fall; its size work is a job in the one phase, every read before any write.
BOARD_RESIZE_OBSERVERS = 2


def test_the_board_measures_its_panels_in_the_one_resize_phase() -> None:
    found = sum(p.read_text(encoding="utf-8").count("new ResizeObserver(") for p in JS if p.name.startswith("whiteboard"))
    assert found <= BOARD_RESIZE_OBSERVERS, f"{found} board ResizeObservers against {BOARD_RESIZE_OBSERVERS}"
    pan = frontend_text("whiteboard-pan.js")
    block = pan[pan.index("const panelRead = (entries) =>") :]
    block = block[: block.index("observeSize(panel, { read: panelRead, write: panelWrite });")]
    read, write = block.split("const panelWrite = ", 1)
    assert "offsetTop" in read and "borderBoxSize" in read
    for writes in ("setProperty", "observeSize.vars", "classList", "dispatchEvent", ".style."):
        assert writes not in read, f"the read half writes ({writes})"
    assert "observeSize.vars(" in write and 'classList.toggle("wb-rail-wrapped"' in write
    menus = frontend_text("whiteboard-menus.js")
    assert "observeSize(toolsPanel, { read: liftRead, write: liftWrite });" in menus
    assert "wb-panel-resize" not in menus + pan


def test_the_ocr_region_bar_keeps_its_buttons_one_size_on_one_line() -> None:
    """L-general-443 (owner: "buttons not same size or height"): the bar is
    absolutely placed, so with `width: auto` it shrank to the room right of its
    last `left` and "Read text" wrapped (42.8px against Describe's 32 at 1280).
    It takes its own natural width, wraps its parts rather than a label, and is
    measured from the pane's left edge."""
    css = sheets("ocr-lazy.css")
    bar = next(body for sel, body in _rules(css) if sel == ".ocr-region-popover")
    assert "width: max-content" in bar and "flex-wrap: wrap" in bar
    assert "max-width: calc(100% - var(--space-4))" in bar
    buttons = next(body for sel, body in _rules(css) if sel == ".ocr-region-popover > button")
    assert "white-space: nowrap" in buttons and "flex: none" in buttons
    place = frontend_text("library-ocr-regions.js").split("function ocrPlaceRegionPopover()")[1].split("const size =")[0]
    assert 'popover.style.left = "0px"' in place
    assert "label.textContent" in place, "the size label is written before the bar is measured"


def test_a_gallery_is_dealt_row_major_by_the_card_token() -> None:
    """L-ui-modernisation-414: Notes' Cards is dealt left to right by script, counting columns by `CARD_MIN_REM`;
    CSS columns read down a column first and `dense` reorders the cards. The Library's grids are plain CSS grids
    of the same track, one height a row (L-ui-modernisation-6963), and never CSS columns either."""
    design = design_text()
    index = design[design.index("## The recipe index") :]
    assert "**Dealt row-major by script**" in index and "`CARD_MIN_REM`" in index
    for path in CSS:
        for selector, body in re.findall(r"(?:(?<=[{}])|\A)([^{}]*)\{([^{}]*)\}", _unwrap(path.read_text(encoding="utf-8"))):
            if re.search(r"#entry-list|library-grid|#library-boards-grid", selector):
                assert not re.search(r"(^|[;\s])(columns|column-count|column-width)\s*:|dense", body), (path.name, selector)
    notes = frontend_text("notes-list-view-late.js")
    assert "group % cols" in notes
    assert "CARD_MIN_REM * " in notes


def test_an_answer_layout_is_the_recipe() -> None:
    """L-chat-633: data an answer shows under its words is one `panel: "layout"` block, made by
    `answer_layout.event` and drawn by `replyLayoutPanel` in the reply panel's shell; no other file
    stamps a reply panel by hand or sends a layout event of its own."""
    design = design_text()
    index = design[design.index("## The recipe index") :]
    assert "**An answer layout**" in index and "`replyLayoutPanel`" in index
    for path in JS:
        if path.name != "reply-kit.js":
            assert 'className = "reply-panel' not in path.read_text(encoding="utf-8"), path.name
    for path in (ROOT / "src" / "tessellate").rglob("*.py"):
        if path.name != "answer_layout.py":
            assert '"panel": "layout"' not in path.read_text(encoding="utf-8"), path.name
    assert "Kit.replyPanelShell(" in frontend_text("reply-layout.js")


def test_a_quoted_question_is_a_linklike_ask() -> None:
    """DESIGN.md, "A question an answer quotes": one builder, plain tier, both surfaces."""
    js = app_js_text()
    assert len(re.findall(r'className: "linklike answer-ask"', js)) == 1, "one builder: AnswerKit.askableQuotes"
    owners = {p.name for p in (Path(__file__).resolve().parents[1] / "frontend" / "js").glob("*.js") if "answer-ask" in p.read_text(encoding="utf-8")}
    assert owners == {"answer-kit.js"}, owners
    assert "askableQuotes(body, picks, send)" in js and 'AnswerKit.askableQuotes($("ai-answer")' in js, "Chat and Ask both draw it"


#: Docks whose visible title is hidden or is content: the '?' stays in the
#: action run (DESIGN.md "A help '?'", the one exception). May only shrink.
HELP_IN_DOCK_ACTIONS = {"dash-help", "chat-help", "timeline-intro", "graph-help-panel"}
#: '?'s still drawn at a row's end. May only shrink; empty since L-ui-modernisation-460.
HELP_PUSHED_RIGHT: set[str] = set()


def test_a_help_button_sits_right_after_its_words() -> None:
    """The owner, 2026-12-13: "in some areas the ? tooltip buttons are aligned to
    the right but others they are after the text". A '?' sits right after the
    words it explains (proximity); the right of a row is for actions. No rule
    pushes a help toggle to the row's end, and no dock with a visible title keeps
    its '?' in `.dock-actions`. Measured by `scratchpad/ui-sweeps/settingsvalign.js MODE=help`."""
    pushed = []
    for path in CSS:
        css = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
        for sel, body in re.findall(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", css):
            sel = " ".join(sel.split())
            if not re.search(r"graph-help-toggle|setting-hint-toggle|fold-help|data-help-for|#wb-help-btn", sel):
                continue
            if re.search(r"margin-(?:left|inline-start):\s*auto|margin:[^;]*\sauto\s*;", body):
                for one in sel.split(","):
                    one = one.strip()
                    #: A fold head's slot is the one exception (the owner, 2026-12-13: every fold head is
                    #: full width, its '?' at the head's end), held by its own test above.
                    if one.endswith(".fold-help-slot"):
                        continue
                    if re.search(r"help", one.split()[-1]) and one not in HELP_PUSHED_RIGHT:
                        pushed.append(f"{path.name}: {one}")
    assert not pushed, f"a '?' sits after its words, never pushed right: {pushed}"
    stale = sorted(s for s in HELP_PUSHED_RIGHT if not any(s in p.read_text(encoding="utf-8") for p in CSS))
    assert not stale, f"fixed, take them off HELP_PUSHED_RIGHT: {stale}"
    html = index_html_text() + "".join(p.read_text(encoding="utf-8") for p in (ROOT / "frontend" / "surfaces").glob("*.html"))
    in_actions = set()
    for m in re.finditer(r'<div class="dock-actions[^"]*"[^>]*>(.*?)</div>', html, flags=re.S):
        for help_for in re.findall(r'data-help-for="([^"]+)"', m.group(1)):
            in_actions.add(help_for)
    extra = sorted(in_actions - HELP_IN_DOCK_ACTIONS)
    assert not extra, f"a dock's '?' goes in `.dock-identity` after its title: {extra}"
    assert "A help '?'" in design_text()


def test_neighbouring_controls_keep_the_space_1_floor() -> None:
    """The owner, 2026-12-13: "there are a lot of ui gap and spacing issues
    around". DESIGN.md (Spacing) sets the floor between neighbours at
    `--space-1`, and `scratchpad/ui-sweeps/spacing.js` measures it in CI
    (stable.txt). These rows were at 0 to 3.2px before lane W: a settings ghost
    button after a sibling hung into the row's gap, and the phone board bar,
    phone header and boards tool row had their gap taken to 0 or 2px."""
    design = design_text()
    assert "The floor between neighbours is `--space-1`" in design and "spacing.js" in design
    stable = (ROOT / "scratchpad" / "ui-sweeps" / "stable.txt").read_text(encoding="utf-8")
    assert re.search(r"^spacing \d+s", stable, flags=re.M), "spacing.js runs in CI"
    lazy = (ROOT / "frontend" / "css" / "settings-controls-lazy.css").read_text(encoding="utf-8")
    #: A button hung out of its row so its bare words met the text's edge, and a second one hung into the first
    #: (Import a folder, 1.6px). It has a ground of its own since 2026-12-26 (L-ui-modernisation-6951), so none hangs.
    assert not re.search(r"button\.ghost[^{}]*\{[^}]*margin-inline-start:\s*calc\(-1", lazy), "a filled button never hangs out of its row"
    css = "".join(p.read_text(encoding="utf-8") for p in CSS)
    for sel in (".wb-topbar .wb-topbar-right {\n    gap: var(--space-1);", "#top-bar .header-cluster-nav {\n    gap: var(--space-1);"):
        assert sel in css, sel
    assert "--sidebar-toggle-lane: calc(var(--sidebar-toggle-size) + var(--space-3));" in css


def test_the_filing_offer_row_keeps_the_form_row_gap_below() -> None:
    """Owner, 2026-12-13: the capture form's filing suggestion touched the Tags
    field below (measured 0px at 1440 and 390; the note box above was 9.6px).
    Every other `#capture` row ends with `--space-4`; this one now does too,
    in the lazy sheet, so the boot CSS does not grow."""
    lazy = (ROOT / "frontend" / "css" / "quickadd-lazy.css").read_text(encoding="utf-8")
    assert "#capture > .note-offers {\n  margin-bottom: var(--space-4);" in lazy


def test_a_cited_item_is_the_item_card_recipe() -> None:
    """The item card (DESIGN.md recipe index): one renderer, lazy, words as text, an own-store address only."""
    js = (ROOT / "frontend" / "js" / "reply-items.js").read_text(encoding="utf-8")
    css = (ROOT / "frontend" / "css" / "reply-items-lazy.css").read_text(encoding="utf-8")
    lazy = (ROOT / "frontend" / "js" / "lazy-entries.js").read_text(encoding="utf-8")
    assert "Kit.panels = { ...(Kit.panels || {}), items: replyItemsPanel }" in js
    assert "Kit.replyPanelShell(" in js
    assert "innerHTML" not in js and "insertAdjacentHTML" not in js, "every word on a card is text"
    assert re.search(r"OWN\.test\(String\(item\.src", js), "a picture's address is checked as the notebook's own"
    assert '"/css/reply-items-lazy.css", "/js/reply-items.js"' in lazy
    assert "reply-items" not in index_html_text(), "the cards are lazy, never in the boot"
    assert "!important" not in css
    assert "minmax(min(100%, 15rem), 1fr)" in css and ".reply-items.is-single" in css
    assert not re.search(r"\d+px", css.replace("1px solid", "")), "spacing and radius are tokens"


def test_connection_tallies_are_quiet_outline_chips_with_singular_words_and_collapsed_rows_stay_one_line() -> None:
    """Owner, 2026-12-13: the Connections badges were heavy blue boxes ("1 documents"), and a
    collapsed Notes row drew a whole table and no picture. The tally is `.chip-quiet` (no edge,
    no fill), words with a singular are pairs, and a collapsed row swaps a block for its brief."""
    js = (ROOT / "frontend" / "js" / "connections.js").read_text(encoding="utf-8")
    css = "".join(p.read_text(encoding="utf-8") for p in CSS) + (ROOT / "frontend" / "css" / "connections-lazy.css").read_text(encoding="utf-8")
    assert 'chip.className = "chip chip-quiet"' in js
    assert '["document", "documents"]' in js and '"documents"]' not in js.replace('["document", "documents"]', "")
    assert 'class="chip chip-quiet" id="notes-rail-count"' in index_html_text()
    quiet = css[css.index(".chip.chip-quiet {") :].split("}", 1)[0]
    assert "background: transparent" in quiet and "border-radius: var(--radius-sm)" in quiet
    assert "min-height: var(--control-h-hit)" in quiet and "!important" not in quiet
    assert "#entry-list.is-rows li:not(.row-expanded) .entry-more" in css, "the id rule that shows Show more must lose in a row"
    assert ".entry-list.is-rows li:not(.row-expanded) .entry-md-block" in css
    assert "inline-size: var(--control-h-dense)" in css and "object-fit: cover" in css
    assert "function noteRowGlance" in (ROOT / "frontend" / "js" / "notes-list-late.js").read_text(encoding="utf-8")


def test_a_jump_tab_whose_target_is_not_drawn_is_hidden() -> None:
    """Blind tester, 2026-12-13: Settings, Models with no backend had jump buttons
    that did nothing (their groups are not rendered). The row hides such a tab and
    shows it again when the target gets a box."""
    panes_js = (ROOT / "frontend" / "js" / "settings-controls-panes.js").read_text(encoding="utf-8")
    assert "getClientRects().length" in panes_js and "tab.hidden = !shown[i]" in panes_js
    assert "observeSize(aim(tab), stick)" in panes_js
    css = (ROOT / "frontend" / "css" / "popup-anatomy-lazy.css").read_text(encoding="utf-8")
    assert ".popup-kinds > button[hidden] {\n  display: none;" in css


def test_a_settings_jump_row_never_comes_before_its_pane_dock() -> None:
    """A jump row is sticky at `top: var(--pane-dock-h)`: put before the pane's dock in the markup, it
    stuck over the dock at scroll 0, and on a phone the dock covered its tabs (Personas, Learned, Web
    search, Account and Privacy, measured at 390 2026-12-13: elementFromPoint on Style hit the dock)."""
    html = (ROOT / "frontend" / "surfaces" / "settings.html").read_text(encoding="utf-8")
    early = []
    for name, body in re.findall(r'<template data-surface="([^"]+)">(.*?)</template>', html, flags=re.S):
        nav, dock = body.find("pane-tabs"), body.find('class="dock')
        if nav >= 0 and dock >= 0 and nav < dock:
            early.append(name)
    assert not early, early


def test_the_no_model_banners_say_no_model_is_needed() -> None:
    """L-ui-modernisation-473: Ask, Chat, the agent and the writing desk open with what works without a model."""
    js = (ROOT / "frontend" / "js" / "status-bar.js").read_text(encoding="utf-8")
    assert js.count('"No model needed:') == 4


def test_the_goals_page_offers_new_goal_and_new_list_in_its_dock_alone() -> None:
    """L-ui-modernisation-475 drew both creators in the empty state too. The rule moved on 2026-12-26 (DESIGN.md, "At rest": an empty
    state's button never repeats the dock's), so the blank page has them once, in the head; `tests/test_said_once.py` keeps the other half."""
    page = (ROOT / "frontend" / "surfaces" / "notes.html").read_text(encoding="utf-8")
    dock = page.split('data-dock-name="goals"', 1)[1].split('id="goals-list"', 1)[0]
    assert 'id="goals-new-goal"' in dock and 'id="goals-new-list"' in dock


def test_the_ask_records_column_never_hides_for_a_message_that_searched_nothing() -> None:
    """L-ui-modernisation-474: a greeting (`search_mode` "none") hid the Matching records column; measured 2026-12-20
    at 1440: after "hello there" the column is drawn (549px) and says "No matching records."."""
    js = (ROOT / "frontend" / "js" / "ask-compose.js").read_text(encoding="utf-8")
    assert 'search_mode === "none"' not in js
    assert '.chat-half:last-child")?.classList.add("hidden")' not in js
def test_a_builder_dialog_takes_the_large_dialog_size_not_a_rem_cap() -> None:
    """L-ui-modernisation-478: the diagram builder stayed 1188 px wide at 1440 and at 2560.

    `.dialog-large` is the one size rule for a builder-class dialog, clamped on the window (vw for
    the width, dvh for the height), so a larger window gives the picture more room. The diagram
    dialog wears it and keeps no width or height of its own."""

    lazy = (ROOT / "frontend" / "css" / "diagram-lazy.css").read_text(encoding="utf-8")
    rule = re.search(r"\.dialog-large\s*\{([^}]*)\}", lazy)
    assert rule and re.search(r"width:[^;]*vw", rule.group(1)) and re.search(r"height:[^;]*dvh", rule.group(1))
    embed = (ROOT / "frontend" / "js" / "diagram-embed.js").read_text(encoding="utf-8")
    assert '"card modal-card space-dialog dgm-dialog dialog-large"' in embed
    base = re.search(r"\n\.dgm-dialog\s*\{([^}]*)\}", lazy)
    assert base and not re.search(r"(?<![a-z-])(width|height):", base.group(1))
    assert "`.dialog-large`" in design_text()


def test_the_large_dialog_rule_is_loaded_wherever_a_dialog_wears_it() -> None:
    """Source text: which stylesheet a class is declared in against which scripts name it; nothing runs.

    L-ui-modernisation-545 (a reviewer's follow-up, decided 2026-12-20 with the owner's authority): `.dialog-large`
    stays in diagram-lazy.css while the diagram builder is its only wearer, because the boot sheet had 35 bytes of
    headroom under its cap and the rule costs about 40 gzipped. The day a second dialog wears the class, a dialog
    opened without the diagram bundle would get no size at all, so this fails and the rule moves to a sheet both
    load (never by raising the boot cap)."""

    wearers = sorted(
        path.name
        for folder, pattern in (("frontend/js", "*.js"), ("frontend", "*.html"), ("frontend/surfaces", "*.html"))
        for path in (ROOT / folder).glob(pattern)
        if "dialog-large" in path.read_text(encoding="utf-8")
    )
    assert wearers == ["diagram-embed.js"], f"move .dialog-large out of diagram-lazy.css: {wearers} wear it"
    declared = sorted(p.name for p in (ROOT / "frontend" / "css").glob("*.css") if re.search(r"\.dialog-large\s*\{", p.read_text(encoding="utf-8")))
    assert declared == ["diagram-lazy.css"], declared


def test_a_sealed_picture_shows_a_locked_tile_not_a_broken_frame() -> None:
    """L-general-790 (and its review): a picture shared with a private note stays sealed; while the vault is
    locked a readable note shows one tile with the way in, built from tokens, never an inline style.

    The tile is swapped in only on the server's own "sealed" answer (423, or the 409 "Unlock first."), never
    on any failed load; every failure handler asks first (media.js, the Notes list, the Library card); the
    tile's rules are a lazy sheet, not boot CSS; it has a hover and focus mark; a thumbnail slot gets the lock
    alone; a vault opened anywhere announces `vaultstate` and every tile goes back to its picture."""

    js = ROOT / "frontend" / "js"
    lazy_js = (js / "locked-picture.js").read_text(encoding="utf-8")
    assert "Locked picture, unlock to see it" in lazy_js and "ensureVaultOpen" in lazy_js
    assert ".style" not in lazy_js
    #: A confirmed answer only: a ranged GET once per address, 423 or the 409 text, never the bare failure.
    #: Through `api()` (tests/test_no_bare_fetch.py), quiet, owning its 401: the refusal's status and detail decide.
    assert 'Range: "bytes=0-0"' in lazy_js and "err.status === 423" in lazy_js and '"Unlock first."' in lazy_js
    assert "silent: true, ownsAuthErrors: true" in lazy_js
    assert "probes.has(src)" in lazy_js
    #: Before the state is known the picture waits; a restore puts back what media.js hid.
    assert "stateKnown()" in lazy_js and 'classList.remove("hidden")' in lazy_js
    assert 'document.addEventListener("vaultstate"' in lazy_js and "restore(tile)" in lazy_js
    chip = (js / "att-chip.js").read_text(encoding="utf-8")
    assert "locked-picture" not in chip and "lockedPicture" not in chip, "boot bytes: the tile is lazy"
    media = (js / "media.js").read_text(encoding="utf-8")
    assert "async function keptAsLockedPicture" in media and "await keptAsLockedPicture(img)" in media
    assert "keptAsLockedPicture(img)" in (js / "notes-list.js").read_text(encoding="utf-8")
    assert 'if (img.id || img.closest(".lightbox"))' in media, "the lightbox's one image is hidden, never swapped for a span"
    assert "keptAsLockedPicture(thumb)" in (js / "library-cards.js").read_text(encoding="utf-8")
    assert "lockedPictureLightbox" in (js / "lightbox-doc.js").read_text(encoding="utf-8")
    app = (js / "app.js").read_text(encoding="utf-8")
    store = (js / "store.js").read_text(encoding="utf-8")
    assert 'Object.defineProperty(globalThis, "vaultOpen"' in store and 'new Event("vaultstate")' in store
    assert "\nlet vaultOpen =" not in app
    #: Not in boot CSS (the cap is not raised for it); the lazy sheet carries every rule.
    for name in ("00-tokens-shell", "01-forms-settings", "05-sidebars-themes", "07-whiteboard-misc"):
        assert ".locked-picture" not in (ROOT / "frontend" / "css" / f"{name}.css").read_text(encoding="utf-8"), name
    css = (ROOT / "frontend" / "css" / "locked-picture-lazy.css").read_text(encoding="utf-8")
    rule = re.search(r"\n\.locked-picture\s*\{([^}]*)\}", css)
    assert rule and "var(--radius-md)" in rule.group(1) and "var(--border)" in rule.group(1)
    assert "max-width: 100%" in rule.group(1) and "cursor: pointer" in rule.group(1)
    assert ".locked-picture:hover" in css and ".locked-picture:focus-visible" in css and "var(--accent)" in css
    assert ".locked-picture[data-compact]" in css
    assert "`.locked-picture`" in design_text()


def test_every_picture_failure_handler_asks_before_it_says_deleted() -> None:
    """L-general-970/971: the whiteboard, a chat source, the nav history and the finder rows ask
    `keptAsLockedPicture` first, so a sealed picture is a tile there too."""
    js = ROOT / "frontend" / "js"
    for name, anchor in (
        ("whiteboard-items.js", "keptAsLockedPicture(this)"),
        ("chat-turn.js", "keptAsLockedPicture(img)"),
        ("nav-history.js", "keptAsLockedPicture(thumb)"),
        ("search-kinds.js", "keptAsLockedPicture(thumb)"),
    ):
        assert anchor in (js / name).read_text(encoding="utf-8"), name


def test_the_tile_re_reads_its_slot_with_the_shared_size_observer() -> None:
    """L-general-971: the compact form follows the slot as it resizes, through `observeSize` (prefs.js, the
    one shared observer), and the job stops when the tile goes back to its picture."""
    lazy = (ROOT / "frontend" / "js" / "locked-picture.js").read_text(encoding="utf-8")
    assert "observeSize(" in lazy and "observeSize.stop(" in lazy and "new ResizeObserver" not in lazy


def _hover_hide_rules_outside_a_hover_query() -> list[str]:
    """Rules whose selector needs a positive :hover or :focus-within and that set opacity 0."""
    bad: list[str] = []
    for sheet in sorted((ROOT / "frontend" / "css").glob("*.css")):
        css = re.sub(r"/\*.*?\*/", "", sheet.read_text(encoding="utf-8"), flags=re.S)
        stack: list[str] = []  # the prelude of every open block
        pos = 0
        for m in re.finditer(r"[{}]", css):
            if m.group() == "{":
                stack.append(css[pos : m.start()].strip())
            else:
                prelude = stack.pop() if stack else ""
                body = css[pos : m.start()]
                if "{" not in body and not prelude.startswith("@"):
                    sel = re.sub(r":not\((?:[^()]|\([^()]*\))*\)", "", prelude)
                    sel = re.sub(r":where\((?:[^()]|\([^()]*\))*\)", "", sel)
                    if re.search(r":hover|:focus-within", sel) and re.search(r"(?<![-\w])opacity:\s*0\s*(;|$)", body.strip()):
                        if not any("hover: hover" in p or p.startswith("@starting-style") for p in stack):
                            bad.append(f"{sheet.name}: {prelude[:90]!r}")
            pos = m.end()
    return bad


def test_a_hover_hide_rule_sits_inside_a_hover_hover_query() -> None:
    """L-ui-modernisation-601: a rule that hides on :hover outranks a `(hover: none)` rule that shows (on touch the
    last tap leaves :hover on, so a control was invisible yet tappable). Wrapped in `(hover: hover)`, touch never
    meets it and no rule has to out-rank it."""
    assert _hover_hide_rules_outside_a_hover_query() == []


#: A title is a short name (L-ui-modernisation-600): over this, the sentence is an explanation, and an explanation
#: reachable only by hover cannot be read on touch or by keyboard, so it goes behind `data-help-for` or into text.
TITLE_MAX = 40
_TITLE_BASELINE = ROOT / "tests" / "title_length_baseline.json"


_TITLE_KEY = re.compile(r"\.title\s*=(?!=)\s*|setAttribute\(\s*[\"']title[\"']\s*,\s*|(?<![\"'`])\btitle:\s*")
_TITLE_STR = re.compile(r"\"((?:[^\"\\\n]|\\.)*)\"|'((?:[^'\\\n]|\\.)*)'|`((?:[^`\\]|\\.)*)`")


def _expr_end(text: str, i: int) -> int:
    """Where the expression starting at `i` ends: a `,` `;` or closing bracket outside strings and brackets."""
    depth, quote, n = 0, None, len(text)
    while i < n:
        c = text[i]
        if quote:
            if c == "\\":
                i += 2
                continue
            if quote == "`" and c == "$" and text[i + 1 : i + 2] == "{":
                hole = 1
                i += 2
                while i < n and hole:
                    hole += (text[i] == "{") - (text[i] == "}")
                    i += 1
                continue
            if c == quote:
                quote = None
        elif c in "\"'`":
            quote = c
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            if depth == 0:
                return i
            depth -= 1
        elif c in ",;" and depth == 0:
            return i
        i += 1
    return i


def _long_title_literals() -> dict[str, int]:
    """Per file, the count of `title` string literals over TITLE_MAX with no `data-help-for` beside them."""
    found: dict[str, int] = {}
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    n = 0
    for tag in re.finditer(r"<[a-zA-Z][^<>]*>", html):
        m = re.search(r'\btitle="([^"]*)"', tag.group())
        if m and len(m.group(1)) > TITLE_MAX and "data-help-for" not in tag.group():
            n += 1
    if n:
        found["index.html"] = n
    pats = (
        re.compile(r'\btitle="([^"]+)"'),
        re.compile(r"\.title\s*=\s*([\"'])((?:(?!\1).)+)\1"),
        re.compile(r"\btitle:\s*([\"'])((?:(?!\1).)+)\1"),
    )
    for js in sorted((ROOT / "frontend" / "js").glob("*.js")):
        text = js.read_text(encoding="utf-8")
        lines = text.splitlines()
        seen: set[tuple[int, str]] = set()
        for number, line in enumerate(lines, 1):
            if "data-help-for" in line:
                continue
            for pat in pats:
                for m in pat.finditer(line):
                    if len(m.group(m.lastindex)) > TITLE_MAX:
                        seen.add((number, m.group(m.lastindex)))
        # L-ui-modernisation-2082: the whole expression a title is given, so a ternary's branches, a
        # template literal (its `${...}` holes left out) and a literal continued on the next line count too.
        for m in _TITLE_KEY.finditer(text):
            number = text.count("\n", 0, m.start()) + 1
            if "data-help-for" in lines[number - 1] or lines[number - 1].lstrip().startswith(("//", "*", "/*")):
                continue
            for lit in _TITLE_STR.finditer(text[m.end() : _expr_end(text, m.end())]):
                body = re.sub(r"\$\{[^}]*\}", "", next(g for g in lit.groups() if g is not None))
                if len(body) > TITLE_MAX:
                    seen.add((number, body))
        if seen:
            found[js.name] = len(seen)
    return found


def test_a_title_over_forty_characters_has_a_data_help_for_or_is_shortened() -> None:
    """L-ui-modernisation-600: new long titles fail. The known ones are frozen per file in
    tests/title_length_baseline.json; a file may only fall, and a fall must lower its entry."""
    import json

    baseline = json.loads(_TITLE_BASELINE.read_text(encoding="utf-8"))
    found = _long_title_literals()
    grew = {f: (n, baseline.get(f, 0)) for f, n in found.items() if n > baseline.get(f, 0)}
    assert not grew, f"a title over {TITLE_MAX} characters (file: found, allowed): {grew}; shorten it and move the sentence behind data-help-for"
    stale = {f: (found.get(f, 0), n) for f, n in baseline.items() if found.get(f, 0) < n}
    assert not stale, f"lower these entries in title_length_baseline.json (file: found, listed): {stale}"


def test_a_pane_tab_label_is_never_zero_sized() -> None:
    """L-ui-modernisation-602: below 600 the jump row's words were set to
    `font-size: 0`, so eight bare icons were all a phone showed. The row keeps
    its words and scrolls instead."""
    for path in (ROOT / "frontend" / "css").glob("*.css"):
        text = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
        for sels, body in re.findall(r"([^{}@;]+)\{([^{}]*)\}", text):
            if ".pane-tabs" in sels and re.search(r"font-size:\s*0\s*[;}]", body + ";"):
                raise AssertionError(f"{path.name}: {sels.strip()} hides the tab word with font-size: 0")


def test_the_open_acts_are_a_bare_chip_row():
    js = (ROOT / "frontend/js/reply-kit.js").read_text(encoding="utf-8")
    body = js[js.index("function replyOpenPanel("):js.index("function replyStatsPanel(")]
    assert "replyPanelShell" not in body and "reply-open-kind" not in body and "reply-open-row" not in body
    assert '"ghost small reply-open-button"' in body and "data-item-anchor" in body


def test_the_recipe_index_titles_are_unique():
    """L-ui-modernisation-490: one row per need; a repeated "You need" cell is a stale copy."""
    text = design_text()
    start = text.index("## The recipe index")
    needs = [ln.split("|")[1].strip() for ln in text[start:].splitlines() if ln.startswith("| ") and ln.count("|") > 3]
    needs = [n for n in needs if n not in ("You need", "---")]
    assert len(needs) > 100
    repeated = sorted({n for n in needs if needs.count(n) > 1})
    assert not repeated, repeated


def test_one_top_bar_glyph_names_one_destination():
    """L-ui-modernisation-612: no two top-bar tabs, and no tab and the bell, share a glyph."""
    html = (Path(__file__).resolve().parent.parent / "frontend" / "index.html").read_text(encoding="utf-8")
    tabs = re.findall(r'<button role="tab" id="tab-btn-[a-z-]+".*?<i class="ph (ph-[a-z-]+) tab-icon"', html, re.S)
    assert len(tabs) == 7
    bell = re.search(r'id="notif-btn".*?<i class="ph (ph-[a-z-]+)"', html, re.S).group(1)
    assert len(set(tabs)) == len(tabs), tabs
    assert bell not in tabs, bell


def test_a_file_under_a_job_wears_the_media_busy_chip():
    """L-general-736: one chip, the shared ring, a polite live host, repainted from the polled tasks."""
    js = (ROOT / "frontend/js/media-busy.js").read_text(encoding="utf-8")
    assert 'setLabel(next, `ph:spin ${word}…`)' in js and '"chip chip-busy media-busy-chip"' in js
    assert 'setAttribute("aria-live", "polite")' in js and '"mm-tasks"' in js
    assert 'new Event("mm-tasks")' in (ROOT / "frontend/js/status-bar.js").read_text(encoding="utf-8")
    assert "MediaBusy.host(" in (ROOT / "frontend/js/library.js").read_text(encoding="utf-8")
    assert "MediaBusy.host(" in (ROOT / "frontend/js/lightbox-view.js").read_text(encoding="utf-8")
    # The tile-only rules live in the Library's lazy sheet: in the boot sheets they put boot CSS over its gzip cap.
    css = (ROOT / "frontend/css/library-lazy.css").read_text(encoding="utf-8")
    assert ".media-busy-host:empty" in css and "var(--space-2)" in css.split(".library-image-frame > .media-busy-host")[1][:200]


def test_every_library_tab_stands_on_one_card_glass_panel():
    """L-chat-722: All's grid sat on the page ground while the other tabs stood on a `.card.glass` panel.

    Each Library view holds one panel that contains its dock and its list; the All view's panel closes after the
    empty state, and no stylesheet strips the panel from All at any width (a `#tab-library .library-controls`
    rule once made it bare under 1100px).
    """
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    views = re.findall(r'<div id="(library-view-[a-z]+)" class="library-view-section[^"]*">', html)
    assert {"library-view-documents", "library-view-docs", "library-view-media", "library-view-links",
            "library-view-recordings", "library-view-contents", "library-view-skills", "library-view-contacts"} <= set(views)
    for view in ("library-view-documents", "library-view-docs", "library-view-media", "library-view-links",
                 "library-view-recordings", "library-view-contents", "library-view-contacts"):
        body = html[html.index(f'id="{view}"'):]
        assert re.match(r'[^>]*>\s*<section class="card[^"]*glass', body, re.S), view
    all_view = html[html.index('id="library-view-documents"'):html.index('id="library-view-docs"')]
    assert all_view.count("<section") == 1 and all_view.count("</section>") == 1
    assert all_view.index('id="library-grid"') < all_view.index("</section>")
    assert all_view.index('id="library-empty"') < all_view.index("</section>")
    css = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    assert not re.search(r"#tab-library \.library-controls\s*\{", css)
    assert not re.search(r"library-controls\s*\{\s*display: contents", css)


def test_a_find_panel_is_the_compact_recipe() -> None:
    """Owner, 2026-12-20: an editor's find is `docCmSearch`, the one floating panel, never the library's default
    (three rows, 270px, the document pushed down)."""
    js = ROOT / "frontend" / "js"
    for path in sorted(js.glob("*.js")):
        text = path.read_text(encoding="utf-8")
        if path.name == "documents-find-panel.js":
            assert "createPanel: (view) => docFindPanel(" in text
            continue
        assert "CM.search.search({ top: true })" not in text, f"{path.name}: use docCmSearch(CM)"


def _progress_classes() -> set[str]:
    """Every class a <progress> wears: in the HTML, and in JS after createElement("progress")."""
    found: set[str] = set()
    pages = [ROOT / "frontend/index.html", *sorted((ROOT / "frontend/surfaces").glob("*.html"))]
    for page in pages:
        for match in re.finditer(r'<progress\b[^>]*\bclass="([^"]+)"', page.read_text(encoding="utf-8")):
            found.update(match.group(1).split())
    for path in JS:
        text = path.read_text(encoding="utf-8")
        for match in re.finditer(r'(?:const|let)?\s*([\w.]+) = document\.createElement\("progress"\);', text):
            near = text[match.end() : match.end() + 400]
            named = re.search(re.escape(match.group(1)) + r'\.className = "([^"]+)"', near)
            if named:
                found.update(named.group(1).split())
    return found - {"hidden"}


def test_every_progress_bar_is_the_one_recipe():
    """DESIGN.md, "How far it has got" (the owner, 2026-12-21: "the loading bars and stuff should be consistent
    app wide"). One <progress> rule draws every bar: no surface restyles its height, track, fill or radius, no
    second set of progress pseudo-elements, and no hand-built progressbar (the first steps' span did)."""
    forms = (ROOT / "frontend/css/01-forms-settings.css").read_text(encoding="utf-8")
    base = forms[forms.index("\nprogress {") :][:1400]
    for needle in ("appearance: none", "block-size: var(--space-2)", "var(--radius-pill)", "background: var(--surface-3)",
                   "progress::-webkit-progress-value", "progress::-moz-progress-bar", "progress:indeterminate {",
                   "animation: progress-sweep"):
        assert needle in base, needle
    chat = (ROOT / "frontend/css/02-chat-graph.css").read_text(encoding="utf-8")
    assert ':root[data-motion="reduced"]:not([data-progress-motion="always"]) progress:indeterminate,' in chat
    classes = _progress_classes()
    assert {"task-progress", "install-progress", "first-steps-progress", "att-chip-bar"} <= classes, classes
    banned = re.compile(r"(?:^|;)\s*(height|block-size|appearance|accent-color|background(?:-color)?|border-radius)\s*:")
    offenders = []
    for path in CSS:
        css = path.read_text(encoding="utf-8")
        if path.name != "01-forms-settings.css" and re.search(r"::-(?:webkit|moz)-progress-", css):
            offenders.append(f"{path.name}: progress pseudo-element")
        for selector, body in _rules(css):
            last = [part.strip().split()[-1] for part in selector.split(",") if part.strip()]
            if any(re.search(r"\." + re.escape(c) + r"(?![\w-])", tail) for c in classes for tail in last):
                if banned.search(body):
                    offenders.append(f"{path.name}: {selector}")
    assert not offenders, offenders
    hand_built = [p.name for p in JS if '"progressbar"' in p.read_text(encoding="utf-8")]
    assert not hand_built, hand_built


def test_a_wait_is_the_loading_family_and_arrives_after_a_beat():
    """DESIGN.md, "Loading, one family" (the owner, 2026-12-21). A wait with no shape is `loadingLine` (the ring
    and what is coming, centred, a polite status) or, on a status line that later says the result, the ring in its
    label; never bare "Loading…" words. A placeholder and a loading line arrive after --motion-slow, so a fast load
    never flashes one (the skeleton's every animation list carries the delayed fade, reduced motion included)."""
    app = (ROOT / "frontend/js/navigation-tabs.js").read_text(encoding="utf-8")
    helper = app[app.index("function loadingLine(") :][:400]
    assert 'el.className = "loading-line"' in helper and 'setAttribute("role", "status")' in helper
    assert "setLabel(el, `ph:spin ${label}`)" in helper
    forms = (ROOT / "frontend/css/01-forms-settings.css").read_text(encoding="utf-8")
    rule = forms[forms.index(".loading-line {") :][:500]
    for needle in ("justify-content: center", "align-items: center",
                   "animation: ui-fade var(--motion-base) var(--ease-out) var(--motion-slow) backwards"):
        assert needle in rule, needle
    chat = (ROOT / "frontend/css/02-chat-graph.css").read_text(encoding="utf-8")
    delayed = "ui-fade var(--motion-base) var(--ease-out) var(--motion-slow) backwards"
    for selector, body in _rules(chat):
        if re.search(r"\.skeleton\s*$", selector.split(",")[0].strip()) and "animation:" in body:
            assert delayed in body, selector
    bare = re.compile(r'(?:textContent|innerText|\.value)\s*=\s*["`\']Loading')
    offenders = [f"{p.name}:{text[: m.start()].count(chr(10)) + 1}" for p in JS
                 for text in [p.read_text(encoding="utf-8")] for m in bare.finditer(text)]
    assert not offenders, offenders


def test_no_surface_keeps_its_own_loading_motion():
    """DESIGN.md, "Loading, one family": a wait moves with the family's own keyframes (`spinner-turn`,
    `spinner-pulse`, `progress-sweep`, `skeleton-sweep`, `shimmer`, `ui-fade`), never a per-surface copy. The graph's reload line and
    the OCR engine dot had their own sweep and pulse; a picture placeholder's words arrive after the same beat."""
    css = {p.name: p.read_text(encoding="utf-8") for p in (ROOT / "frontend/css").glob("*.css")}
    every = "\n".join(css.values())
    for gone in ("graph-reloading", "ocr-dot-pulse"):
        assert f"@keyframes {gone}" not in every, gone
    graph = css["graph-lazy.css"]
    assert "animation: progress-sweep" in graph[graph.index('#graph-stats[aria-busy="true"] {') :][:300]
    library = css["ocr-lazy.css"]
    assert "animation: spinner-pulse" in library[library.index(".ocr-engine-dot.is-busy {") :][:200]
    delayed = "ui-fade var(--motion-base) var(--ease-out) var(--motion-slow) backwards"
    for name, selector in (("mermaid-lazy.css", ".md-mermaid-pending::before {"),
                           ("doc-graph-lazy.css", ".md-graph-pending::before {")):
        assert delayed in css[name][css[name].index(selector) :][:200], selector
    # A wait's words name what is coming and carry the ring: no "ph:spin Loading…" with no noun, and no
    # "Searching…" / "Saving…" written as plain text (the auditor's finding, 2026-12-21).
    plain = re.compile(r'(?:"ph:spin Loading…"|textContent\s*=\s*"(?:Searching|Saving|Loading)…")')
    offenders = [f"{p.name}:{text[: m.start()].count(chr(10)) + 1}" for p in JS
                 for text in [p.read_text(encoding="utf-8")] for m in plain.finditer(text)]
    assert not offenders, offenders


#: The companion, Atlas and the faces, the screensaver's walker and the board's flowing connector keep their own
#: timing (DESIGN.md, Motion: the large decorative motion); every other script-run animation is interface motion.
_DECORATIVE_JS = re.compile(r"^(avatars|atlas|bg-art-quiet|companion|nm-|screensaver|whiteboard-paint|diagram-)")
_KEYFRAME_STEP = re.compile(r"^(?:from|to|[\d.]+%)(?:\s*,\s*(?:from|to|[\d.]+%))*$")


def _call_args(text: str, start: int) -> str:
    depth, i = 0, start
    while i < len(text):
        depth += {"(": 1, ")": -1}.get(text[i], 0)
        if depth == 0 and text[i] == ")":
            return text[start : i + 1]
        i += 1
    return text[start:]


def test_interface_motion_is_two_curves_and_three_durations() -> None:
    """The owner, 2026-12-21: "every animation done right, professionally and in a modern way", hovers "cheap
    though and consistent". The interface moves on three durations (`--motion-fast`, `-base`, `-slow`: 120, 180
    and 240ms; a leaving is `--ui-fast` on `--ease-in`, the fast one) and two curves: `--ease-out` for whatever arrives, changes
    or travels, `--ease-in` for whatever leaves. Before this pass a menu grew on a spring, the tab indicator
    travelled on an in-out curve, exits decelerated like entrances, three `display` exits ran on `ease`, and
    script-run fades named 200, 240 and `ease-out` of their own. Loops (spinners, progress) and the decorative
    set are outside it."""
    from tests.test_motion_tokens import DECORATIVE, EFFECT_SELECTORS, _rules_with_selectors, _split_top

    tokens = re.sub(r"/\*.*?\*/", "", (ROOT / "frontend" / "css" / "00-tokens-shell.css").read_text(encoding="utf-8"), flags=re.S)
    assert "--ui-exit" not in tokens, "a leaving runs on --ui-fast with --ease-in, not on a fourth duration token"
    assert re.search(r"--ease-in:\s*cubic-bezier\(0\.4, 0, 1, 1\);", tokens), "the leaving curve is a token"
    raw_curve = re.compile(r"\b(?:ease-in-out|ease-out|ease-in|ease)\b(?![-\w(])|cubic-bezier\(|var\(--ease-(?:in-out|spring)\)")
    offenders = []
    for where, selector, body in _rules_with_selectors():
        if DECORATIVE.search(selector) or EFFECT_SELECTORS.search(selector) or _KEYFRAME_STEP.match(selector):
            continue
        for prop, value in re.findall(r"(?<![-\w])(transition|animation|transition-timing-function|animation-timing-function)\s*:\s*([^;]+)", body):
            for item in _split_top(value):
                item = item.strip()
                if "infinite" in item or "!important" in item:
                    continue
                why = []
                if raw_curve.search(re.sub(r"var\(--ease-(?:out|in)\)", "", item)):
                    why.append("a curve other than --ease-out or --ease-in")
                if re.search(r"calc\(var\(--(?:ui|motion)-\w+\)\s*\*", item):
                    why.append("a duration off the scale")
                if "var(--ease-in)" in item and "var(--ui-fast)" not in item:
                    why.append("--ease-in off the fast duration (a leaving is --ui-fast)")
                if prop == "transition" and re.match(r"outline(?:-color)?\b", item):
                    why.append("a focus ring that fades in (it shows at once: the 2026-12-21 audit read alpha 0 at 14ms)")
                if prop == "transition" and re.search(r"var\(--(?:ui|motion)-", item) and not re.search(r"var\(--ease-|\blinear\b|steps\(", item):
                    why.append("no curve (runs on `ease`)")
                if why:
                    offenders.append(f"{where} {selector[:50]}: {item[:70]} ({', '.join(why)})")
    for path in JS:
        if _DECORATIVE_JS.match(path.name):
            continue
        text = path.read_text(encoding="utf-8")
        for m in re.finditer(r"\.animate\(", text):
            args = _call_args(text, m.end() - 1)
            if re.search(r"\bduration:\s*\d", args) or re.search(r"\beasing:\s*[\"'`]", args):
                offenders.append(f"{path.name}:{text.count(chr(10), 0, m.start()) + 1}: a script animation names its own timing (use uiTiming)")
        for m in re.finditer(r"\.style\.transition\s*=\s*([^;]+);", text):
            if re.search(r"\d+m?s\b|\bease(?:-in|-out|-in-out)?\b(?![-\w])|cubic-bezier", re.sub(r"var\(--[\w-]+\)", "", m.group(1))):
                offenders.append(f"{path.name}:{text.count(chr(10), 0, m.start()) + 1}: a script transition names its own timing")
    assert not offenders, "Interface motion runs on the scale and the two curves (DESIGN.md, Motion):\n" + "\n".join(offenders)


# L-ui-modernisation-486 (UX-10): every search input is the recipe's `.search-field-input`
# inside a `.search-field` well. A field that stays outside it needs its reason here.
SEARCH_FIELD_EXCEPTIONS: dict[str, str] = {}


def _search_inputs_outside_the_recipe(text: str) -> list[str]:
    """ids of `input[type=search]` whose parent is not a `.search-field` or that lack the input class."""
    stack: list[tuple[str, bool]] = []
    bad: list[str] = []

    class Walk(HTMLParser):
        def handle_starttag(self, tag, attrs):
            a = dict(attrs)
            classes = (a.get("class") or "").split()
            if tag == "input":
                if a.get("type") == "search":
                    in_well = bool(stack) and stack[-1][1]
                    if not (in_well and "search-field-input" in classes):
                        bad.append(a.get("id") or a.get("placeholder") or "?")
                return
            if tag in {"br", "img", "meta", "link", "hr", "source", "path"}:
                return
            stack.append((tag, "search-field" in classes))

        def handle_endtag(self, tag):
            while stack and stack[-1][0] != tag:
                stack.pop()
            if stack:
                stack.pop()

    Walk().feed(text)
    return bad


def test_every_search_input_sits_in_a_search_field_well() -> None:
    """The class of INBOX 485 and UX-10: a bare `input[type=search]` draws its own box and has no magnifier."""
    # Under pytest `index.html` reads with every surface's markup inlined (conftest), so one file is every field.
    bad = _search_inputs_outside_the_recipe((ROOT / "frontend" / "index.html").read_text(encoding="utf-8"))
    assert sorted(set(bad) - set(SEARCH_FIELD_EXCEPTIONS)) == [], "put the input in `div.search-field` with `.search-field-input`"
    assert set(SEARCH_FIELD_EXCEPTIONS) <= set(bad), "an exception that now follows the recipe is removed"


# JS-built dialog fields not yet on the recipe (LEDGER row L-ui-modernisation-1368, filed with
# L-ui-modernisation-486): each is a hand-made box in a lazy dialog. The set only shrinks.
#: Empty since the viewer's find took the well (2026-12-22): it had its own light-on-dark box while its ground was always dark.
JS_SEARCH_FIELD_EXCEPTIONS: set[str] = set()


def test_every_js_built_search_input_takes_the_recipe_class() -> None:
    """A built `type = "search"` input names `search-field-input` within the lines around it."""
    bad = []
    for path in JS:
        lines = path.read_text(encoding="utf-8").splitlines()
        for n, line in enumerate(lines):
            if re.search(r'\.type\s*=\s*"search"', line):
                near = "\n".join(lines[max(0, n - 6) : n + 8])
                if "search-field-input" not in near:
                    bad.append(f"{path.name}:{n + 1}")
    assert sorted(set(bad) - JS_SEARCH_FIELD_EXCEPTIONS) == [], bad
    assert JS_SEARCH_FIELD_EXCEPTIONS <= set(bad), "an exception that now follows the recipe is removed"


def test_the_emoji_skin_tone_is_one_radio_group_in_the_picker() -> None:
    """DESIGN.md's picker row (L-ui-modernisation-1376): a skin tone is chosen in
    one place, the picker's `.icon-picker-tones` radio group, remembered on this
    device; no other script builds a tone control or a second set of modifiers
    (avatars-draw.js's skin tones are a drawn face's colours, not emoji)."""
    root = Path(__file__).resolve().parents[1]
    picker = (root / "frontend" / "js" / "icon-picker.js").read_text(encoding="utf-8")
    assert 'tones.className = "icon-picker-tones";' in picker and '"radiogroup"' in picker
    others = sorted(
        path.name
        for path in (root / "frontend" / "js").glob("*.js")
        if path.name != "icon-picker.js" and re.search(r"0x1f3f[a-f]|\\u\{1F3F[B-F]\}|icon-picker-tone", path.read_text(encoding="utf-8"), re.I)
    )
    assert others == [], others
    design = design_text()
    assert "`.icon-picker-tones`, a `role=\"radiogroup\"`" in design


def test_a_contact_is_the_entity_pages_sheet_from_the_recipes_l747():
    """L-general-747: the contact book is built from the recipe index, never from scratch. The Library tab is a
    dock (title and help, one search, one filled New contact routed by the empty-action listener) over a list
    that the lock purges; a contact is `openSheet` with the entity page's sections and a `kebabMenu`; a log
    line's acts are `rowActions`; the forms are the properties sheet's rows; a link to a note opens the note;
    no inline style and no blur of its own."""
    html = index_html_text()
    view = html[html.index('id="library-view-contacts"') : html.index('id="library-view-recordings"')]
    assert 'data-dock-name="library-contacts"' in view and 'data-help-for="contacts-help"' in view
    assert 'class="search-field dock-search"' in view and 'id="contacts-search"' in view
    assert view.count('class="small"') == 1 and 'data-empty-action="new-contact"' in view
    assert 'id="contacts-list"' in view and "data-holds-notebook" in view
    js = frontend_text("contacts.js")
    for needed in ("openSheet({", "kebabMenu(contactMenuItems(page)", "rowActions([", "entity-section", "prop-row",
                   "pickEntryDialog(", "flashEntry(note.id)", "empty-state", 'dataset.emptyAction = "new-contact"',
                   'setAttribute("data-holds-notebook"', "ensureVaultOpen()"):
        assert needed in js, needed
    assert ".style." not in js and "innerHTML" not in js
    assert '"new-contact": () => openContactEditor()' in frontend_text("navigation.js")
    entity = frontend_text("entity-page.js")
    assert "openContact(page.contact)" in entity and "openContactEditor({ name: page.name, entity_id: page.id })" in entity
    css = (ROOT / "frontend" / "css" / "inbox-lazy.css").read_text(encoding="utf-8")
    block = css[css.index(".contacts-list {") :]
    #: A breakpoint is a px number by rule; no length is.
    assert "backdrop-filter" not in block and not re.search(r"\d+px", re.sub(r"@media[^{]*", "", block).replace("1px solid", ""))


def test_other_names_are_chips_with_one_field_1222():
    """DESIGN.md, "The other names a record goes by": one builder on both pages, chips with a remove, one field."""
    js = frontend_text("other-names.js")
    for needed in ('"tag", remove)', "kept-add other-name-add", "confirmDialog(asked.message", "toastAction(", 'event.key !== "Escape"'):
        assert needed in js, needed
    assert ".style." not in js and "innerHTML" not in js
    assert "alsoCalled(page, `/contacts/${page.id}`)" in frontend_text("contacts.js")
    entity = frontend_text("entity-page.js")
    assert "alsoCalled(page, `/entities/${page.id}`)" in entity and "separated by commas" not in entity
    #: A sheet opens on its head, never on this field: a phone's keyboard would cover it.
    assert "addForm(open)" in js and "other-name-add hidden" in js


def test_the_reminders_page_is_a_form_rail_and_a_list_of_facts():
    """DESIGN.md, "A page that adds one kind of thing to a list it shows" (2026-12-22): the form is a rail beside
    the list from 1100 and a sheet below; a field per part under its own word; a row's facts are one line under
    its words; every act a row shows on hover is in its menu too, for a finger and a keyboard."""
    css = (ROOT / "frontend" / "css" / "reminders-lazy.css").read_text(encoding="utf-8")
    assert "grid-template-columns: 22rem minmax(0, calc(var(--content-max) - 22rem - var(--space-3)));" in css, "the page's own width (L-ui-modernisation-6953), was 72rem"
    assert "@media (max-width: 1099.98px) {\n  #tab-reminders > .reminders-rail {\n    display: none;" in css
    # Registered in lazy-entries.js since 2026-12-22: app.js is at its own cap.
    assert 'LAZY_MODULES.reminders = ["/css/reminders-lazy.css", ' in lazy_modules_source()
    form = frontend_text("reminder-edit.js")
    assert "function editField(" in form and ".style." not in form[form.index("function reminderEditForm(") :]
    rows = frontend_text("shell-reminders.js")
    row = rows[rows.index("function reminderItem(") : rows.index("function reminderTarget(")]
    menu = row[row.index("const menuItems = []") :]
    for act in ("Snooze 1 hour", "Snooze to tomorrow", "Edit"):
        assert act in menu, act
    assert row.index("facts.appendChild(due)") < row.index("facts.appendChild(repeat)")


def test_a_goal_and_a_project_share_one_card_head():
    """DESIGN.md, the task row: `listHead` draws both, facts and bar under the name; a contact's row is columns."""
    kit = frontend_text("list-kit.js")
    assert "function listHead(" in kit
    for name in ("goals-view.js", "tasks-view.js"):
        view = frontend_text(name)
        assert "listHead({" in view and 'goal-title' not in view, name
    css = (ROOT / "frontend" / "css" / "goals-lazy.css").read_text(encoding="utf-8")
    assert "grid-template-columns: repeat(auto-fill, minmax(min(100%, 26rem), 1fr));" in css
    assert "color: var(--warn);" in css[css.index(".goal-late {") :].split("}", 1)[0]
    contacts = frontend_text("contacts.js")
    assert "contacts-avatar" in contacts and "function initials(" in contacts


def test_a_checklist_is_one_component_on_goals_and_tasks_l2782():
    """L-general-2782: a Goals step and a task are one row (`list-kit.js`'s drawn check, `.task-row`, the thin
    `.task-bar` inside `listHead`, `listEmpty`) and one add line (`listAddLine`: a quiet button that opens the field in place; Escape
    or leaving it empty collapses it). Neither view builds its own."""
    kit = frontend_text("list-kit.js")
    for needed in ("function listCheck(", "function listBar(", "function listEmpty(", "function listAddLine(",
                   'event.key !== "Escape"', 'addEventListener("focusout"', "list-add-open"):
        assert needed in kit, needed
    app = app_js_text()
    for lazy, file in (("goalsView", "goals-view"), ("tasksView", "tasks-view")):
        assert re.search(rf'{lazy}(?:: | = )\[[^\]]*"/js/list-kit\.js", (?:"/js/row-select\.js", )?"/js/{file}\.js"', app), lazy
    for name in ("goals-view.js", "tasks-view.js"):
        view = frontend_text(name)
        for used in ("listCheck(", "listAddLine(", "listEmpty(", "listHead(", "listAddOpen("):
            assert used in view, (name, used)
        assert 'type = "checkbox"' not in view and 'createElement("progress")' not in view
        assert 'createElement("form")' not in view and "goal-add" not in view and "task-add" not in view
    css = (ROOT / "frontend" / "css" / "goals-lazy.css").read_text(encoding="utf-8")
    assert ".list-add-open {" in css and ".list-add-form > input:focus {" in css
    assert ".goal-add" not in css and ".task-add" not in css
    assert "list-add" in design_text()


def test_a_settings_item_is_edited_in_its_own_row() -> None:
    """The owner, 2026-12-22: "there is no way to cancel edits on writing guides in settings and it just pastes it below in the form".
    An Edit in Settings is `rowEdit.button`, never a plain one that fills the Add form or asks in a prompt."""
    loose = []
    for path in sorted([*JS_DIR.glob("settings-*.js"), JS_DIR / "personas-pane.js", JS_DIR / "skill-editor.js"]):
        source = path.read_text(encoding="utf-8")
        loose += [f"{path.name}: {hit}" for hit in re.findall(r'smallButton\(\s*"Edit"[^)]{0,60}', source)]
        for list_id in ("guide-list", "skill-list", "template-list", "persona-list", "memory-list", "learned-list"):
            loose += [f"{path.name}: {list_id} drawn without rowEdit.fill"] if re.search(rf'\$\("{list_id}"\)\.replaceChildren\([^)]', source) else []
    assert not loose, loose


def test_a_clock_card_is_worded_equal_buttons_with_stop_apart():
    """DESIGN.md, "A clock, a timer or an alarm" (the owner, 2026-12-22): the buttons were four bare
    icons, each alone at the left of a wide column. A press on a clock says its word, the buttons of a
    card share one row in equal columns at a finger's height, and the cross that stops the clock is in
    the card's head, not in that row."""
    js = frontend_text("clock-panel.js")
    css = (ROOT / "frontend" / "css" / "utilities-lazy.css").read_text(encoding="utf-8")
    bare = re.findall(r'smallButton\("(ph:[\w-]+)"', js)
    assert bare == ["ph:x"], f"an icon-only press in the Clock: {bare}"
    head = js.split("function clockHead(", 1)[1].split("\n  }\n", 1)[0]
    assert 'smallButton("ph:x", "Stop", onRemove)' in head
    assert not re.search(r"clockActions\([^)]*\bremove\b", js)
    row = next(body for sel, body in _rules(css) if sel.strip() == ".clock-actions")
    assert "grid-auto-columns: minmax(0, 1fr)" in row
    button = next(body for sel, body in _rules(css) if sel.strip() == ".clock-actions > button")
    assert "min-height: max(2.75rem, 44px)" in button
    assert 'clockEl("table", "clock-laps")' in js and '"Fastest" ? "ph-lightning" : "ph-hourglass"' in js
    #: Two or more timers are short cards, their buttons quiet and in columns that hold still when a word changes.
    assert "const compact = items.size > 1;" in js and 'main.classList.toggle("ghost", compact)' in js
    short = next(body for sel, body in _rules(css) if sel.strip() == ".is-timer.is-compact > .clock-actions")
    assert "grid-auto-columns: 4.5rem" in short


def test_a_form_in_an_answer_is_the_form_card():
    """L-chat-2239: a chat form is drawn from a spec with `.field`, as text, and only ever by ask-form.js."""
    js = (ROOT / "frontend" / "js" / "ask-form.js").read_text(encoding="utf-8")
    assert 'className = "field"' in js and "tool-confirm chat-form" in js
    assert "innerHTML" not in js and "insertAdjacentHTML" not in js
    assert 'lazyScript("/js/ask-form.js")' in (ROOT / "frontend" / "js" / "ask-compose.js").read_text(encoding="utf-8")


def test_a_filing_field_wears_its_label_above_its_row() -> None:
    """Capture's labels sat in a loose left column with their controls wrapped raggedly under them (design pass,
    2026-12-22). Each `.capture-field` is a label, then one row, and the label names what is under it."""
    page = (ROOT / "frontend" / "surfaces" / "notes.html").read_text(encoding="utf-8")
    fields = re.findall(r'<div class="capture-field(?: [^"]*)?"([^>]*)>\s*<(label|span)([^>]*)>[^<]+</\2>\s*<div class="capture-field-row', page)
    assert len(fields) == len(re.findall(r'class="capture-field[ "]', page)) == 3
    for field, tag, label in fields:
        assert "capture-field-label" in label
        if tag == "label":
            assert 'for="' in label
        else:
            named = re.search(r'id="([^"]+)"', label).group(1)
            assert 'role="group"' in field and f'aria-labelledby="{named}"' in field


#: Settings lists of items a person can act on, and the class that marks one as a row where it is not an `li` of an
#: `.entry-list`.
SETTINGS_ROW_CLASSES = (".memory-row", ".exports-row")


def test_every_settings_list_draws_one_row() -> None:
    """DESIGN.md, "A row in a Settings list" (2026-12-22): Settings drew its lists four ways (Templates and Personas as
    cards, memory rows as boxes, exports as tinted pills, the rest divided). One now: the list sits in a group, the
    group is the card, and a row is a `--divider` hairline with no box or ground of its own."""

    class Lists(HTMLParser):
        def __init__(self) -> None:
            super().__init__()
            self.stack: list[tuple[str, str]] = []
            self.loose: list[str] = []

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            classes = (attrs.get("class") or "").split()
            wanted = "entry-list" in classes or attrs.get("id") in ("memory-list", "exports-list")
            if wanted and not any("settings-group" in c.split() for _, c in self.stack):
                self.loose.append(attrs.get("id"))
            if tag not in ("br", "hr", "img", "input", "meta", "link", "path"):
                self.stack.append((tag, attrs.get("class") or ""))

        def handle_endtag(self, tag):
            for i in range(len(self.stack) - 1, -1, -1):
                if self.stack[i][0] == tag:
                    del self.stack[i:]
                    break

    page = Lists()
    page.feed((ROOT / "frontend" / "surfaces" / "settings.html").read_text(encoding="utf-8"))
    assert page.loose == [], f"Settings lists outside a group draw cards: {page.loose}"

    css = "\n".join(path.read_text(encoding="utf-8") for path in CSS)
    rules = list(_rules(css))
    shared = [
        body
        for selector, body in rules
        if "#settings-modal .settings-group" in selector and all(row in selector for row in SETTINGS_ROW_CLASSES)
    ]
    assert any("var(--divider)" in body for body in shared), "no one rule divides every Settings row"
    for selector, body in rules:
        if selector.strip() in SETTINGS_ROW_CLASSES:
            assert not re.search(r"(?<![-\w])(border|border-radius|background)\s*:", body), (
                f"{selector.strip()} draws a box of its own: {body.strip()}"
            )
    # A phone: the row's words keep a line of their own width and its presses wrap under them (one word a line without).
    assert any("flex-wrap: wrap" in body for selector, body in rules if selector.strip() == ".memory-row")


def test_a_dialogs_mode_strip_is_one_recipe() -> None:
    """Owner, 2026-12-22: the chosen segment filled the track top to bottom, with
    near-square corners in a round track and an outline of its own. One inset on
    all four sides, concentric corners, no edge, and no panel restating it."""
    css = "\n".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "frontend" / "css").glob("*.css")))
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    page = "".join(p.read_text(encoding="utf-8") for p in [ROOT / "frontend" / "index.html", *sorted((ROOT / "frontend" / "surfaces").glob("*.html"))])
    rules = re.findall(r"(?:(?<=[{}])|\A)([^{}]*)\{([^{}]*)\}", css)
    strips = ("improve-modes", "doc-ai-mode", "doc-ai-verb")
    for name in strips:
        tag = re.search(rf'<div[^>]*id="{name}"[^>]*>', page).group(0)
        assert 'class="segmented-control seg-fill"' in tag, name
        for selector, body in rules:
            if not re.search("#" + name + r"\b", selector):
                continue
            restated = re.findall(r"(?<![\w-])(padding[\w-]*|border[\w-]*|box-shadow|background[\w-]*|height|min-height)\s*:", body)
            assert not restated, f"{selector.strip()} restates the shared strip: {restated}"
    base = re.search(r"(?m)^\.segmented-control \{([^}]*)\}", css).group(1)
    assert "border: 0" in base or "border:" not in base, "an edge outside the padding makes the inset uneven"
    label = re.search(r"(?m)^\.segmented-control label \{([^}]*)\}", css).group(1)
    assert "border-radius: var(--radius-in-choice)" in label


def test_every_dialog_head_has_room_under_it() -> None:
    """Owner, 2026-12-22, "also no vertical gap": the head's buttons touched what
    followed. One low-weight rule, so any dialog can still say otherwise."""
    css = "\n".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "frontend" / "css").glob("*.css")))
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    assert re.search(r":where\(\.dialog-head\) \{\s*margin-bottom: var\(--space-3\);", css)
    listed = re.search(r":where\(([^()]*)\) > :where\(\.dialog-head\) \{\s*margin-bottom: 0;", css).group(1)
    rules = re.findall(r"(?:(?<=[{}])|\A)([^{}]*)\{([^{}]*)\}", css)
    for card in (name.strip() for name in listed.split(",")):
        own = " ".join(body for selector, body in rules if re.search(re.escape(card) + r"(?![\w-])", selector.replace("#improve-card", ".improve-card")))
        assert re.search(r"(?<![\w-])(?:row-)?gap:", own), f"{card} gives up the head's space and has no gap of its own"


def test_a_choice_among_pictures_is_the_selects_own_rows_in_a_grid() -> None:
    """Every `data-menu-group` a surface names has a drawer, which dresses the select's option rows and makes none of
    its own; its picture boxes keep their shape before there is a picture and hide from a screen reader."""
    pages = [ROOT / "frontend" / "index.html", *sorted((ROOT / "frontend" / "surfaces").glob("*.html"))]
    named = {name for page in pages for name in re.findall(r'data-menu-group="([\w-]+)"', page.read_text(encoding="utf-8"))}
    assert named, "the recipe has a caller"
    scripts = {path: path.read_text(encoding="utf-8") for path in JS}
    css = "\n".join(path.read_text(encoding="utf-8") for path in CSS)
    for name in named:
        path, text = next((p, t) for p, t in scripts.items() if f"enhanceSelect.groups ||= {{}}).{name} =" in t)
        assert 'createElement("button")' not in text, f"{path.name} draws rows of its own"
        assert 'setAttribute("aria-hidden", "true")' in text
        assert 'setAttribute("data-holds-notebook", "")' in text
    shape = re.search(r"(?m)^\.scene-picture \{([^}]*)\}", css).group(1)
    assert "aspect-ratio" in shape and "background: var(--surface-2)" in shape


def test_an_offer_about_typed_words_keeps_the_box() -> None:
    """DESIGN_RECIPES, "An offer about words just typed": read after a pause, pressed without moving the caret,
    its own shortcut to reach it (never Tab, which is the box's) and Escape to put it away (name-offer.js,
    L-general-6354)."""
    js = frontend_text("name-offer.js")
    assert "SETTLE_MS = 300" in js and 'addEventListener("mousedown", (event) => event.preventDefault())' in js
    assert 'event.key === "Escape"' in js and "matchesShortcut(event, shortcuts.takeOffer.keys)" in js and 'shortcutHint("takeOffer")' in js
    assert 'inside && event.key === "Tab"' in js
    #: A touch screen has no key to press, so none is named there.
    assert re.search(r"@media \(pointer: coarse\)\s*\{\s*\.name-offer > kbd\s*\{\s*display: none", sheets("library-lazy.css"))
