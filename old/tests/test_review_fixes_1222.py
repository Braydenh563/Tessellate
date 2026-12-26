"""Source text: the second look at the viewer and the Graph (2026-12-22), what a fresh reviewer found, fixed.

Each behaviour was driven in Chromium first (the edit guard, the empty stage, Tab in the map's two note boxes, the
graph's search, Trace and Options); these pin the code that carries it."""

from __future__ import annotations

from pathlib import Path

from tests._app_js import documents_text, frontend_text, index_html_text
import re
from tests._js_run import function, run

ROOT = Path(__file__).resolve().parents[1]
VIEW = frontend_text("lightbox-view.js")


def test_every_way_off_an_edit_asks_first():
    """Escape, the X, a click beside the file, the arrows and the strip all closed or paged with the draft unsaved."""
    guard = VIEW[VIEW.index("async function leaveEdit(go)") :][:700]
    assert "if (!editDirty()) return go();" in guard and 'cancelLabel: "Keep editing"' in guard
    assert "lb.escape = () => (lb.editing() ? lb.cancelEdit() : lb.close());" in VIEW and "lb.escape(), (e.overlaySpent = true)" in VIEW, "Escape in an edit is its Cancel"
    assert "wireBackdropClose(lb.overlay, lb.leave," in VIEW and 'closeBtn.addEventListener("click", lb.leave)' in VIEW
    for step in ("() => lb.go(lb.index - 1)", "() => lb.go(lb.index + 1)", "() => lb.go(i)"):
        assert step in VIEW, step


def test_save_is_the_last_filled_button_and_wakes_on_a_change():
    assert VIEW.index("const cancelEditBtn = ") < VIEW.index("const saveFileBtn = "), "Cancel, then Save"
    assert 'saveFileBtn.classList.remove("ghost")' in VIEW
    assert "saveFileBtn.disabled = !editDirty()" in VIEW


def test_a_file_that_cannot_be_shown_says_so_once():
    """A PDF without its package had the package notice over a second sentence, each with an Install."""
    empty = VIEW[VIEW.index("function emptyStage(sentence, extra)") :][:900]
    assert empty.count("Install") == 1 and "Download" in empty
    assert "if (noPages && lb.lightboxExtractedText" in VIEW, "the notice is for a PDF whose text did show"


def test_tab_leaves_the_maps_two_note_boxes():
    docs = documents_text()
    for box in ('"graph-popup-content"', '"graph-new-content"'):
        assert f'{box}: {{ size: "box", live: true, tabMoves: true }}' in docs, box
    keymap = docs[docs.index("function noteSurfaceKeymap(host)") :][:2200]
    assert keymap.count("NOTE_SURFACES[host.id]?.tabMoves") == 2, "Tab and Shift+Tab"


GRAPH_CSS = (ROOT / "frontend/css/graph-lazy.css").read_text(encoding="utf-8")


def _js(name: str) -> str:
    return (ROOT / "frontend/js" / name).read_text(encoding="utf-8")


def test_a_small_map_names_fewer_notes_and_draws_no_leaders():
    """25 names and their leaders over a 706x333 map hid the dots they named (measured at 720x450: 8 now). The small
    map's own rule went the same day: no map at any size draws a leader (GRAPH_PLAN, "the map at rest is quiet")."""
    more = _js("graph-canvas-frame-more.js")
    assert "Math.floor((s.dims.w * s.dims.h) / 28000)" in more and "Math.min(room, big || grouped" in more
    for path in sorted((ROOT / "frontend/js").glob("graph-canvas*.js")):
        assert "gcLabelFar" not in path.read_text(encoding="utf-8"), f"{path.name} leads a name out again"


def test_a_phones_graph_search_shows_the_words_typed():
    """At 390 the box was 74px beside "4 matches", with the X over a cut completion (126px now)."""
    assert 'said.className = "graph-search-word";' in _js("graph-search.js")
    word = GRAPH_CSS[GRAPH_CSS.index("  .graph-search-word {") :][:160]
    assert "clip-path: inset(50%)" in word and "display: none" not in word, "still read aloud"
    ghost = _js("search-suggest.js")
    ghost = ghost[ghost.index("function placeSearchGhost()") :][:1900]
    assert "measureText(rest).width > right - " in ghost and "searchSuggest.ghostItem = null;" in ghost, "unseen is not taken by Tab"


def test_options_gives_focus_back_and_opens_one_section_at_a_time():
    assert 'if (panel.contains(document.activeElement)) $("graph-options-toggle").focus();' in _js("wiring.js")
    html = index_html_text()
    assert html.count('<details name="graph-options-fold" class="dock-menu-section settings-fold graph-options-fold') == 5
    assert "#graph-options-toggle.is-on {\n  background: var(--ghost-btn-bg);" in GRAPH_CSS


def test_trace_is_an_action_and_takes_a_searched_note():
    html = index_html_text()
    menu = html[html.index('id="graph-more-menu"') :]
    assert 'id="graph-trace-toggle"' in menu[: menu.index("</details>")]
    go = _js("graph-popup.js")
    assert "pickTraceEnd.searched(found.list);" in go[go.index("function graphSearchGo(") : go.index("function graphSearchClear(")]
    pick = _js("graph-layout.js")
    pick = pick[pick.index("pickTraceEnd.searched = ") :][:400]
    assert "if (!traceModeActive || list.length !== 1) return;" in pick and "pickTraceEnd(node);" in pick


def test_the_legend_keys_every_line_and_ring_the_map_draws():
    """The variants sat in a sheet loaded before `.legend-line`, so a reasoned link's key drew grey like a plain one's."""
    #: A cascade rule: each variant is one class, so it must come after the base in the same sheet.
    rules = [m.group(1) for m in re.finditer(r"^\.(legend-line(?:-\w+)?)(?:::\w+)? \{", GRAPH_CSS, re.M)]
    assert rules[0] == "legend-line" and "legend-line-reasoned" in rules, rules
    kinds = re.search(r"^ *const GC_KEY_BROKEN = \[.*?\];", _js("graph-canvas-key.js"), re.M | re.S)[0]
    source = kinds + "\n" + function("graph-canvas-key.js", "gcLegendEdgeKey")
    stands = """
    const words = [], classes = [];
    const element = () => ({ style: {}, setAttribute() {}, append(...kids) { words.push(...kids.filter((k) => typeof k === "string" && k.trim())); } });
    const document = { getElementById: () => ({ querySelectorAll: () => [] }), createElement: () => {
      const el = element(); Object.defineProperty(el, "className", { set(v) { classes.push(...v.split(" ")); } }); return el; } };
    const gcKeyFact = element, graphLayoutIsComputed = () => false, GC = { gcEdgeStyle: () => ({ dash: [4, 2], colour: "muted" }) };
    """
    drawn, said = run(source, stands, """
    const nodes = [{ id: 1, category: "a", favourite: true, is_favourite: true }, { id: 2, category: "b" }];
    const kinds = ["similar", "thread", "map", "tagged", "comention", "unresolved"].map((kind) => ({ kind, source: 1, target: 2 }));
    gcLegendEdgeKey({ nodes, edges: [...kinds, { kind: "link", source: 1, target: 2 },
      { kind: "link", reason: "both", link_type: "contradicts", source: 1, target: 2 }] });
    return [classes, words];
    """)
    assert said == ["Link", "Link with a reason", "Similar", "Reply", "On a board", "Has the tag", "Named together",
                    "Not written yet", "Contradicts", "Between categories"]
    #: A favourite has no mark on the map (the owner, 2026-12-24), so the key says nothing of one (the list above).
    assert "legend-line-reasoned" in drawn, "a reasoned link's key is drawn as a plain one's"
    styled = {name for name in drawn if name.startswith("legend-line-") and name not in ("legend-line-link", "legend-line-broken")}  # plain, and styled in place
    assert styled <= set(rules), f"a key line with no rule of its own draws as a plain link: {styled - set(rules)}"
