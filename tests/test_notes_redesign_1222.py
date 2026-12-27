"""Source text: the closed row is a layout rule and the listeners are wiring; pytest has no layout engine.

Notes, tidied (brief w-dsgn-notes-1222). Measured in the running app with 75 and 405 notes: a closed
row at 1440 was 47.8px with its category anywhere from x 840 to 932 behind three to six marks; it is
45px with every category at x 760 and at most category, state, tags and date.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR
from tests._css_paths import FORMER_08, sheets

FOLDING = (JS_DIR / "phone-dock-folding.js").read_text(encoding="utf-8")
CARD = (JS_DIR / "entry-card.js").read_text(encoding="utf-8")
WIRE = (JS_DIR / "notes-wire.js").read_text(encoding="utf-8")
CSS = sheets(*FORMER_08)


def _rule(selector: str) -> str:
    start = CSS.index(selector + " {")
    return CSS[start : CSS.index("}", start)]


def test_a_closed_row_shows_facts_not_offers():
    """Suggestions, "Linked by", mentions and "+ Tag" are the open row's; closed, they were up to six marks a line."""
    rule = _rule(
        "#entry-list.is-rows > li:not(.row-expanded) > .entry-meta > "
        ":is(.untagged, .untagged-ai, .suggested-tag, .refs, .when, [data-offer])"
    )
    assert "display: none" in rule
    cards = (JS_DIR / "note-cards-late.js").read_text(encoding="utf-8")
    # The "+N" counts what the row would show: tags alone while it is closed.
    assert re.search(
        r'noteMetaFit\.folds = .*is-rows > li:not\(\.row-expanded\).*":scope > \[data-tag\]:not\(\.suggested-tag\)"', cards
    )


def test_the_category_leads_and_its_state_follows():
    """A star or a draft mark in front pushed the category along, so no two rows' categories lined up."""
    assert "let stateSpot = after?.nextSibling" in CARD
    for mark in ("lockedChip", "meetingChip", "draftChip"):
        assert f"addState({mark})" in CARD
    assert "meta.insertBefore(draftChip, meta.firstChild)" not in CARD


def test_add_tag_is_the_last_fact_before_the_date():
    """It is drawn on the card pointed at; mid-line, unseen, it left a gap before "Mentions Jan 14"."""
    card = CARD[CARD.index("function entryItem(") :]
    assert card.index("meta.appendChild(mentionedChip)") < card.index("entryTagAddChip(entry, options, meta, date);")
    assert "meta.insertBefore(more, date)" in CARD
    # A count that arrives after the row was drawn goes in front of it too.
    load = (JS_DIR / "notes-list-load.js").read_text(encoding="utf-8")
    assert 'meta.querySelector(":scope > .tag-add, :scope > .entry-date, :scope > .entry-meta-end")' in load


def test_links_named_above_the_line_are_not_counted_again():
    load = (JS_DIR / "notes-list-load.js").read_text(encoding="utf-8")
    assert 'entry.links.filter((link) => link.direction === "in").length' in load
    assert "counts.note > named" in load


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_a_dock_can_give_up_its_actions_before_its_sort_and_view():
    """With Connections open at 1440 the Notes sort and view went into the ⋯ while Select and Tidy stayed."""
    start = FOLDING.index("const dockFits = {")
    step = FOLDING[FOLDING.index("step(dock, n) {", start) :]
    step = step[: step.index("},") + 1]
    script = (
        "const seen = []; const foldDockArrange = () => seen.push('arrange'); const foldDockActions = () => seen.push('actions');"
        f"const o = {{ {step} }}; for (const m of [true, false]) {{ const dock = {{ matches: () => m }}; o.step(dock, 1); o.step(dock, 2); }}"
        "console.log(JSON.stringify(seen));"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=20)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == ["actions", "arrange", "arrange", "actions"]
    assert re.search(
        r'data-dock-name="notes"[^>]*data-fold-actions-first|data-fold-actions-first[^>]*data-dock-name="notes"',
        (JS_DIR.parent / "surfaces" / "notes.html").read_text(encoding="utf-8"),
    )


def test_the_notes_dock_stays_one_row_down_to_600():
    """600 to 640: title 119, search and Filter 188, actions 162 in 498px stood two rows, 114px; one row, 62."""
    assert re.search(
        r'@media \(max-width: 819\.98px\) \{\s*\[data-dock-name="notes"\] \.dock-find > \.dock-search \{\s*min-width: 6rem;',
        CSS,
    )


def test_one_way_to_add_a_note_in_sight():
    """ "Add a note" heads the list, so the phone's floating New note waits until it has scrolled away.

    Source text: only a scrolled browser reports it."""
    assert (
        'classList.toggle("bar-in-sight", told.at(-1).isIntersecting)' in WIRE
        and '.observe($("capture-bar"))' in WIRE
    )
    assert "visibility: hidden" in _rule(".dock-fab.bar-in-sight")


def test_enter_in_the_title_goes_on_to_the_note():
    """L-general-4672. Ctrl+Enter still saves; a word being composed is not an Enter."""
    body = WIRE[WIRE.index('$("entry-title").addEventListener("keydown"') :][:420]
    assert "event.isComposing" in body and "event.ctrlKey" in body and "focusCaptureBox()" in body


def test_dictate_offers_its_package_where_it_is_pressed():
    """The notice stood in Capture on every visit (47px); now it comes with a press of Dictate."""
    nav = (JS_DIR / "navigation-tabs.js").read_text(encoding="utf-8")
    kit = (JS_DIR / "gesture-kit.js").read_text(encoding="utf-8")
    assert '"voice"' not in nav[nav.index("function showNotesSection") :]
    body = kit[kit.index("async function toggleDictation(") :][:1400]
    assert 'extraNoticeMount(offer, "voice", { fresh: true })' in body


def test_the_sidebar_folds_once_a_drawing():
    """Two calls for one drawing gave Tags two carets and a Right key that undid itself."""
    panel = (JS_DIR / "categories-panel.js").read_text(encoding="utf-8")
    body = panel[panel.index("function foldSide(pressed)") :]
    assert body.index("if (!drawn || drawn.dataset.folded) return;") < body.index(
        "sidebarTags.nest();"
    )


# The rest is what the audit of the redesign found.


def test_a_rows_real_tags_come_before_the_offer_of_one():
    """At 1440, 27 of 33 tagged rows showed "+2" and no tag; an open row on a phone hid them beside "+ Tag"."""
    cards = (JS_DIR / "note-cards-late.js").read_text(encoding="utf-8")
    body = cards[cards.index("noteMetaFit.decide = ") :]
    assert body.index('matches(".tag-add"))') < body.index("line.fold.push(line.folds[i])")
    assert 'if (phone && line.meta.closest(".is-rows > li.row-expanded")) return line;' in body
    assert "flex: 0 0 8.5rem" in CSS  # the category column holds "Needs a category" whole
    # A pointed-at row keeps room for its strip, so the "+N" is fitted to what is left.
    assert "noteMetaFit.room(meta, kept)" in cards


def test_a_phones_note_menu_starts_with_edit_and_manage_has_properties():
    menu = (JS_DIR / "entry-menu.js").read_text(encoding="utf-8")
    assert "menu.prepend(buildMenuItemButton({ label: \"ph:pencil-simple Edit\"" in menu
    manage = menu[menu.index('"ph:sliders-horizontal Manage", [') :][:90]
    assert "properties" in manage and "cardlessEdit" not in manage


def test_a_menu_row_gives_its_dialog_somewhere_to_return_the_focus():
    """History and Properties closed onto <body>: the menu had shut before they asked what had the focus."""
    menus = (JS_DIR / "menus.js").read_text(encoding="utf-8")
    run = menus[menus.index("buildMenuItemButton.run = ") :][:900]
    assert run.index("keep.opener?.focus(") < run.index("await run();")
    history = (JS_DIR / "note-history.js").read_text(encoding="utf-8")
    assert "noteRowFor(id))?.focus(" in history


def test_a_menu_goes_home_when_its_neighbour_has_left():
    """insertBefore threw once the list had been redrawn under an open menu."""
    menus = (JS_DIR / "menus.js").read_text(encoding="utf-8")
    assert "home.next?.parentNode === home.parent ? home.next : null" in menus


def test_space_and_enter_tick_a_row_while_selecting():
    body = WIRE[WIRE.index("initEntryListKeyboardNav.ticks = ") :][:520]
    assert '[" ", "Enter"]' in body and "check.click()" in body and body.rstrip().count("}, true);") == 1


def test_a_phones_sidebar_sheet_is_a_dialog():
    side = (JS_DIR / "sidebar-resize.js").read_text(encoding="utf-8")
    body = side[side.index("function setSidebarSheet(") : side.index("function applySidebarSheetMode(")]
    assert '"aria-modal": "true"' in body and "under.inert = dialog" in body and ".focus(" in body


#: What a fresh pair of eyes met (the blind test, 2026-12-22).


def test_a_cards_last_tag_outlasts_a_plain_facts_words():
    """A gallery card read "+3" beside a calendar: the "Mentions Jan 14" chip goes to its icon before the last tag."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    js = (JS_DIR / "note-cards-late.js").read_text(encoding="utf-8")
    fn = js[js.index("noteMetaFit.lastWords = ") :]
    fn = fn[: fn.index("\n};\n") + 3]
    script = f"""
const noteMetaFit = {{}};
const matchMedia = () => ({{ matches: false }});
{fn}
const word = (cls) => ({{ parentElement: {{ cls, matches: (s) => s.split(", ").includes(cls) }} }});
const [one, two] = ["one", "two"];
const line = noteMetaFit.decide({{ folds: [one, two], meta: {{ closest: () => null }} }},
  {{ natural: 330, spans: [60, 60], first: one, gap: 0, edited: null, words: [[word(".when"), 90], [word(".category"), 40]] }}, 210);
console.log(JSON.stringify([line.fold, line.icons.map((c) => c.cls)]));
"""
    out = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout
    assert json.loads(out) == [["two"], [".when"]]


def test_a_hidden_suggestion_is_not_counted_in_a_closed_row():
    """Not drawn, it measured -1088px, so every real tag folded for it: 27 of 33 tagged rows showed none."""
    late = (JS_DIR / "note-cards-late.js").read_text(encoding="utf-8")
    assert '":scope > [data-tag]:not(.suggested-tag)"' in late


def test_undo_and_dismiss_give_the_focus_to_the_list():
    status = (JS_DIR / "status.js").read_text(encoding="utf-8")
    body = status[status.index("function dismissToast(") :][:800]
    assert body.index("note.contains(document.activeElement)") < body.index("note.remove()") < body.index("focusPageList(")
    shell = (JS_DIR / "phone-shell.js").read_text(encoding="utf-8")
    land = shell[shell.index("function focusPageList(") :][:900]
    assert '[aria-modal="true"]:not(.hidden, .hidden *)' in land, "a hidden overlay still answers checkVisibility"


def test_a_redrawn_row_gives_the_focus_to_the_button_of_the_same_name():
    source = (JS_DIR / "notes-list.js").read_text(encoding="utf-8")
    body = source[source.index("function restoreNoteControl(") :][:900]
    assert "same.find((el) => el.ariaLabel === held.name) || same[0]" in body


def test_deleting_an_empty_category_does_not_speak_of_its_notes():
    panel = (JS_DIR / "categories-panel.js").read_text(encoding="utf-8")
    assert '"It held no notes."' in panel
    assert '(name !== "Uncategorised" || countOf(name))' in panel, "an empty Uncategorised is not a category to manage"


def test_a_history_row_never_stands_empty():
    history = (JS_DIR / "note-history.js").read_text(encoding="utf-8")
    assert "This is the note as it is now." in history and "The same words, with other properties." in history


def test_the_bin_and_the_archive_open_without_a_menu_over_them():
    targets = (JS_DIR / "reveal-targets.js").read_text(encoding="utf-8")
    assert "library-filter-menu" not in targets
    assert targets.count("#library-filters [aria-pressed=\"true\"]") == 2


def test_the_newest_change_is_folded_into_the_now_card():
    """The function is cut from the script and run: the event that made the words on screen goes on the "Now" card
    (1 taken); an older text, a filing or a compacted one stays a row (0)."""
    history = (JS_DIR / "note-history.js").read_text(encoding="utf-8")
    start = history.index("openEntryHistory.foldNewest = ")
    fold = history[start : history.index("\n};\n", start) + 4]
    run = subprocess.run(
        ["node", "-e", """
const openEntryHistory = {}; const HISTORY_ACTION_WORDS = { edited: 'Edited' };
const relativeTime = () => 'just now', whenText = () => 'exact', historyActorLabel = (a) => a, chipWords = (c, w) => { c.textContent = w; };
const document = { createElement: () => ({}) };
""" + fold + """
const card = () => ({ textContent: 'Now', added: [], append(...a) { this.added.push(...a); } });
const run = (made) => { const head = card(); return [openEntryHistory.foldNewest(head, made, 'new'), head.textContent, head.added.length]; };
console.log(JSON.stringify([
  run({ action: 'edited', content: 'new', actor: 'You' }), run({ action: 'edited', content: 'old' }),
  run({ action: 'filed', content: 'new' }), run({ action: 'edited', content: 'new', compacted: true }), run(undefined),
]));
"""], capture_output=True, text=True, check=True)
    got = json.loads(run.stdout)
    assert got[0] == [1, "Now \u00b7 edited just now", 2]
    assert got[1:] == [[0, "Now", 0]] * 4
