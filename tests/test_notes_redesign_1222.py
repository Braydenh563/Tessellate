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
    cards = (JS_DIR / "note-cards.js").read_text(encoding="utf-8")
    # The "+N" counts what the row would show: tags alone while it is closed.
    assert re.search(
        r'noteMetaFit\.folds = .*is-rows > li:not\(\.row-expanded\).*":scope > \[data-tag\]"', cards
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
    """ "Add a note" heads the list, so the phone's floating New note waits until it has scrolled away."""
    assert (
        'classList.toggle("bar-in-sight", seen.isIntersecting)' in WIRE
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
