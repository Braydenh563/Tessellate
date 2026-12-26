"""INBOX 1300 C11: "I wanna be able to hover over and click graph nodes and see
their values and dates etc".

Before: a hovered note answered with the browser's own title tooltip (one line
of category, connections and uses, after a second's wait, never from the
keyboard), and the click popup's info line had the created date only. Now a
hover card stands beside the note (from the pointer or the arrow keys) with
its dates, links, views, length, properties and tags; a click still opens the
note's popup, whose info line carries the same dates.
"""

import re
from pathlib import Path

from tests._design import design_text
from tests._js_scope import gc_frame, canvas_text
from tests._guide import guide
from tests._app_js import frontend_text, index_html_text, with_pieces
from tests.test_graph_compose_1400 import _run

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "frontend" / "js"
CANVAS = canvas_text()
GRAPH = with_pieces("graph.js")
HTML = index_html_text()
CSS = (ROOT / "frontend" / "css" / "graph-lazy.css").read_text(encoding="utf-8")


def _function(text: str, name: str) -> str:
    start = re.search(rf"\nfunction {name}\(", text).start() + 1
    return text[start : text.index("\n}\n", start) + 2]


FACTS = (
    "const GC_ENTITY_HELP = 'An entity is a person';\n"
    + re.search(r"^const wikiLinks = \{.*?^\};\n", frontend_text("shell-reminders.js"), re.S | re.M).group(0)
    + _function(CANVAS, "gcHoverCardFacts")
)


def test_a_notes_card_has_its_dates_links_views_length_values_and_tags() -> None:
    script = FACTS + """
const node = { id: 7, preview: "Gym Routine Overview", category: "Health", created_at: "2026-10-01T09:00:00+00:00",
  updated_at: "2026-10-18T09:00:00+00:00", edited_at: "2026-10-17T09:00:00+00:00", access_count: 3, words: 120, tags: ["gym", "plan"], _links: 4 };
const entry = { properties: { status: ["done"], due: ["2026-10-20"], who: ["[[Sam]]", "[[Alex]]"] } };
const day = (iso) => "D" + iso.slice(5, 10);
const ago = (iso) => "A" + iso.slice(5, 10);
console.log(JSON.stringify(gcHoverCardFacts(node, entry, day, ago)));
"""
    card = _run(script)
    facts = dict(card["facts"])
    assert card["title"] == "Gym Routine Overview" and card["sub"] == "Health"
    assert facts["Created"] == "D10-01" and facts["Edited"] == "A10-17"
    assert facts["Links"] == "4" and facts["Views"] == "3" and facts["Words"] == "120"
    props = dict(card["props"])
    assert props == {"status": "done", "due": "2026-10-20", "who": "Sam, Alex"}
    # The tags are a list now: each is a press on the card that lights its notes (2026-12-13).
    assert card["tags"] == ["gym", "plan"]


def test_a_card_says_never_edited_and_never_opened_plainly() -> None:
    script = FACTS + """
const node = { id: 1, preview: "Sleep log", category: "Health", created_at: "2026-10-01T09:00:00+00:00",
  updated_at: "2026-10-09T09:00:00+00:00", edited_at: null, access_count: 0, words: 0, tags: [], _links: 0 };
console.log(JSON.stringify(gcHoverCardFacts(node, null, (i) => "d", (i) => "a")));
"""
    facts = dict(_run(script)["facts"])
    assert "Edited" not in facts, "never edited by a person: the app's own writes are not an edit"
    assert facts["Views"] == "Not opened yet" and facts["Links"] == "None"


def test_a_node_that_is_not_a_note_says_what_it_is() -> None:
    script = FACTS + """
console.log(JSON.stringify(gcHoverCardFacts({ id: "e1", type: "entity", preview: "Kyoto", category: "Entity" }, null, (i) => "", (i) => "")));
"""
    card = _run(script)
    assert card["title"] == "Kyoto" and card["note"].startswith("An entity is")
    assert card["facts"] == []


def test_the_card_follows_the_pointer_and_the_keyboard_and_the_title_is_gone() -> None:
    frame = _function(CANVAS, "gcHoverCardFrame")
    assert "gcKeyboardId(s)" in frame and "s.hoveredId" in frame
    assert "gcHoverCardFrame(s)" in gc_frame(CANVAS)
    # The native tooltip no longer doubles the card for a note on the tab.
    assert "s.canvas.title = node ? gcTooltip(node, s)" not in CANVAS
    card = _function(CANVAS, "gcHoverCardEl")
    assert 'role", "tooltip"' in card or "role = \"tooltip\"" in card
    assert "aria-describedby" in frame


def test_the_popup_info_line_carries_the_edit_date() -> None:
    info = _function(GRAPH, "renderGraphPopupInfo")
    assert "edited_at" in info and "updated_at" not in info and "Edited" in info


def test_the_card_is_on_the_recipe_and_styled_with_tokens() -> None:
    rule = CSS[CSS.index(".graph-hovercard {") :][:900]
    assert "var(--modal-bg-opaque)" in rule and "backdrop-filter" not in rule
    assert "px" not in rule.split("}")[0].replace("1px solid", ""), "sizes and shadows from tokens; the hairline is the one px"
    design = design_text()
    assert "`gcHoverCardFacts`" in design


def test_the_help_says_hover_shows_the_card() -> None:
    #: The card opens with what a new person needs; the hover card is in the Guide topic (standing order 13).
    assert "Hover a note for its dates, links" in guide("graph-controls")


def test_the_card_closes_with_its_x_or_escape_and_stays_while_the_x_is_reached() -> None:
    """The owner: "toggle on and off and/or close the mini details panels"."""
    fill = _function(CANVAS, "gcHoverCardFill")
    assert 'smallButton("ph:x", "Hide this card"' in fill and "close.tabIndex = -1" in fill
    dismiss = _function(CANVAS, "gcHoverCardDismiss")
    assert "s._cardOff = card._for" in dismiss and "return true" in dismiss
    frame = _function(CANVAS, "gcHoverCardFrame")
    # Closed stays closed on the same note; the pointer on the card (2026-12-13: the whole
    # card, which `gcCardHold` reads), or just off the note, keeps the card.
    assert "s._cardOff == null" in frame and "gcCardHold(s, shown, now)" in frame and "GC_CARD_LINGER_MS" in frame
    assert "card._over" in _function(CANVAS, "gcCardHold")
    # L-graph-132: only another note (an id, not empty map) brings a closed card back.
    assert "s._cardOff != null && id != null && s._cardOff !== id" in frame
    # Escape on the map hides a shown card first and does nothing else then.
    assert 'event.key !== "Escape" || !gcHoverCardDismiss(s)' in _function(CANVAS, "gcHoverCardEl")
    # The whole card takes the pointer now (2026-12-13), not the X alone.
    assert "pointer-events: auto;" in CSS[CSS.index(".graph-hovercard {") :].split("}")[0]


def test_show_details_on_hover_is_a_stored_display_switch_default_on() -> None:
    assert 'id="graph-card-on" checked' in HTML and "Show details on hover" in HTML
    stored = GRAPH[GRAPH.index("const GRAPH_STORED_SWITCHES") :].split("];", 1)[0]
    assert '"graph-card-on"' in stored
    assert 'prefs.set("graph-card-on"' in GRAPH and '"graph-card-on": true,' in GRAPH
    on = _function(CANVAS, "gcHoverCardOn")
    assert 'prefs.get("graph-card-on", null) !== "0"' in on
    # Off hides the card and takes the canvas's aria-describedby with it.
    frame = _function(CANVAS, "gcHoverCardFrame")
    assert "gcHoverCardOn(s)" in frame and 'removeAttribute("aria-describedby")' in frame


def test_the_card_stays_across_the_gap_between_its_dot_and_its_close_x() -> None:
    """A walk of 313 px at 290 px/s took 1,078 ms, past the 600 ms linger, so the
    X could not be reached: the pointer inside the box of dot and card keeps it."""
    bridge = _function(CANVAS, "gcCardBridge")
    assert "s._ptr" in bridge and "card._ax" in bridge
    # Read by `gcCardHold` since 2026-12-13, which the frame asks.
    assert "gcCardBridge(s, card)" in _function(CANVAS, "gcCardHold")
    assert 'addEventListener("pointermove"' in _function(CANVAS, "gcHoverCardEl")


#: The owner, 2026-12-13: "I keep trying to move my mouse over the popup on the
#: graph while keeping it visible but it keeps dissappearing, I think my mouse
#: hover still registers things behind it when it is visible". The card took no
#: pointer, so the canvas under it hit-tested the notes it covered and the card
#: jumped to them or hid.
def test_the_card_takes_the_pointer_so_the_map_behind_it_is_not_hit_tested() -> None:
    """Source text: hit-testing under the card needs a browser with real pointer events;
    the hover sweep (12 of 12 steps onto the card, 8 of 8 across a covered note) is the
    behaviour check, this keeps the CSS and the listeners that make it."""
    rule = CSS[CSS.index(".graph-hovercard {") :].split("}")[0]
    assert "pointer-events: auto;" in rule and "pointer-events: none" not in rule
    assert "user-select: text;" in rule, "the card's words can be selected and copied"
    el = _function(CANVAS, "gcHoverCardEl")
    # The pointer on the card keeps it; leaving asks for a frame so the grace starts.
    assert 'card.addEventListener("pointerenter"' in el and 'card.addEventListener("pointerleave"' in el
    # A wheel over the card still zooms the map under it.
    assert 'card.addEventListener("wheel"' in el and "s.canvas.dispatchEvent(new WheelEvent" in el


def test_moving_from_the_note_to_the_card_keeps_it_and_leaving_both_hides_it_soon() -> None:
    linger = re.search(r"const GC_CARD_LINGER_MS = (\d+);", CANVAS)
    grace = re.search(r"const GC_CARD_GRACE_MS = (\d+);", CANVAS)
    assert linger and 150 <= int(linger.group(1)) <= 250, "a short grace, the usual hover bridge"
    assert grace and 150 <= int(grace.group(1)) <= 250
    hold = _function(CANVAS, "gcCardHold")
    assert "card._over" in hold and "gcCardBridge(s, card)" in hold and "gcCardWedge(" in hold
    frame = _function(CANVAS, "gcHoverCardFrame")
    assert "gcCardHold(s, shown, now)" in frame


def test_a_note_crossed_on_the_way_to_the_card_does_not_take_it() -> None:
    """The safe triangle: from the dot's centre to the card's box. A point on the way
    holds the card; one beyond the card, or off to the side, does not."""
    card = "{left: 100, top: 0, right: 300, bottom: 200}"
    probe = _function(CANVAS, "gcCardWedge") + (
        f"const c = {card};"
        "console.log(JSON.stringify(["
        "gcCardWedge(0, 100, 50, 100, c),"   # straight at the card
        "gcCardWedge(0, 100, 60, 40, c),"    # toward its top corner
        "gcCardWedge(0, 100, 150, 100, c),"  # on the card
        "gcCardWedge(0, 100, 50, -60, c),"   # up and away
        "gcCardWedge(0, 100, -40, 100, c),"  # behind the dot
        "gcCardWedge(0, 100, 400, 100, c)"   # past the card
        "]))"
    )
    assert _run(probe) == [True, True, True, False, False, False]


def test_a_tag_on_the_card_lights_its_notes() -> None:
    fill = _function(CANVAS, "gcHoverCardFill")
    assert "gcCardTagChip(" in fill
    chip_fn = _function(CANVAS, "gcCardTagChip")
    assert "graphHighlightIds = new Set(" in chip_fn and "applyGraphHighlight()" in chip_fn
    assert "tabIndex = -1" in chip_fn, "the card is a tooltip: nothing in it takes focus"


def test_a_press_hides_the_keyboards_card_until_a_key_goes_down() -> None:
    """A closed note gives the arrow keys its place, and its card then lay over the next note: on a phone every third tap hit
    the card. The card for a keyboard's place is for a hand on the keys."""
    source = (JS / "graph-canvas-card.js").read_text(encoding="utf-8")
    start = source.index("  let pressed = false;")
    listens = source[start : source.index("\n\n", start)]
    frame = source[source.index("  function gcHoverCardFrame(s) {") :]
    frame = frame[: frame.index("    const card = show ?")] + "    return Boolean(show);\n  }\n"
    script = """
const heard = {};
globalThis.document = { addEventListener: (kind, run) => { heard[kind] = run; }, getElementById: () => null };
const [gcCardWaits, gcHoverCardOn, gcCardHold, GC_CARD_LINGER_MS] = [() => false, () => true, () => false, 200];
const gcKeyboardId = () => 7;
""" + listens + "\n" + frame + """
const s = { size: "full", hoveredId: null, byId: new Map([[7, { id: 7 }], [8, { id: 8 }]]) };
const out = [gcHoverCardFrame(s)];
heard.pointerdown({ type: "pointerdown" }); out.push(gcHoverCardFrame(s));
heard.keydown({ type: "keydown", key: "Escape" }); out.push(gcHoverCardFrame(s)); // it closes what the press opened
s.hoveredId = 8; out.push(gcHoverCardFrame(s));
s.hoveredId = null; heard.keydown({ type: "keydown", key: "ArrowLeft" }); out.push(gcHoverCardFrame(s));
console.log(JSON.stringify(out));
"""
    assert _run(script) == [True, False, False, True, True]
