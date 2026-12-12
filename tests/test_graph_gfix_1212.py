"""Map fixes from the 2026-12-12 deep audit: L-graph-56, 57, 58, 59, 62, 63, 70, 71.

Source-text checks (the repo's way for classic scripts); the live numbers are
in the commit messages.
"""

from __future__ import annotations

import re

from tests._app_js import index_html_text, raw_with_pieces

GRAPH = raw_with_pieces("graph.js")
MINIMAP = raw_with_pieces("graph-minimap.js")
HTML = index_html_text()


def _fn(src: str, name: str) -> str:
    start = re.search(rf"(?:async )?function {name}\(", src)
    assert start, name
    return src[start.start() : src.index("\n}\n", start.start())]


# --- L-graph-56 ---------------------------------------------------------------
def test_new_note_form_asks_before_it_drops_typed_text():
    body = _fn(MINIMAP, "closeGraphNewNote")
    assert "graphNewMayLeave()" in body and "graphNewIsDirty()" in _fn(MINIMAP, "graphNewMayLeave")
    assert "Discard your changes to this note?" in MINIMAP
    assert "Keep editing" in MINIMAP
    # the save path closes without asking
    assert "closeGraphNewNote(true)" in _fn(MINIMAP, "saveGraphNewNote")


# --- L-graph-57 ---------------------------------------------------------------
#: Controls in #graph-options that are not map settings: the Groups query box is
#: a text field for adding a group (groups are kept by Reset on purpose).
NOT_SETTINGS = {"graph-group-query"}


def test_every_options_control_is_in_the_defaults_table_or_excluded():
    start = HTML.index('id="graph-options"')
    block = HTML[start : HTML.index('id="graph-options-reset"', start)]
    #: The layout list is the table's `layout` row (its pref is `graph-layout`).
    ids = [i if i != "graph-layout" else "layout" for i in re.findall(r'<(?:input|select)\b[^>]*\bid="([^"]+)"', block)]
    assert len(ids) > 25, ids
    table = GRAPH[GRAPH.index("const GRAPH_DEFAULTS") :]
    table = table[: table.index("\n};")]
    missing = [i for i in ids if i not in NOT_SETTINGS and f'"{i}"' not in table and f"{i}:" not in table]
    assert not missing, f"controls the reset would leave alone: {missing}"


def test_reset_covers_shape():
    assert '"graph-shape": "organic"' in GRAPH


# --- L-graph-58 ---------------------------------------------------------------
def test_apply_settings_is_silent_and_renders_once():
    body = _fn(GRAPH, "graphApplySettings")
    assert "graphLate.applying = true" in body and "graphLate.applying = false" in body
    assert body.count("renderGraph()") == 1
    render = raw_with_pieces("graph-render.js")
    assert "graphLate.applying" in render[render.index("async function renderGraph()") :][:300]


# --- L-graph-59 ---------------------------------------------------------------
def test_saved_view_is_the_settings_capture_and_applies_through_it():
    cap = _fn(GRAPH, "graphCaptureView")
    assert "graphCaptureSettings()" in cap
    app = _fn(GRAPH, "graphApplyView")
    assert "graphApplySettings(" in app and "graphViewSettings(view)" in app
    assert "'max'" in GRAPH or '"max"' in GRAPH


def test_a_legacy_view_maps_onto_the_table_keys():
    legacy = _fn(GRAPH, "graphViewSettings")
    for old, new in (("gravity", "graph-gravity"), ("entities", "graph-entities"), ("orphans", "graph-hide-orphans")):
        assert old in legacy and new in legacy


# --- L-graph-62 ---------------------------------------------------------------
def test_popup_and_new_note_save_on_ctrl_s_and_ctrl_enter():
    assert "function graphSaveChord(" in GRAPH
    for popup, call in (("graph-popup", "saveGraphPopup"), ("graph-new", "saveGraphNewNote")):
        assert re.search(rf'\$\("{popup}"\)\.addEventListener\("keydown", \(e\) => \{{[^}}]*graphSaveChord\(e\)[^}}]*{call}', GRAPH, re.S), popup


# --- L-graph-63 ---------------------------------------------------------------
SELECT = raw_with_pieces("graph-canvas-select.js")


def test_right_click_on_empty_map_opens_the_ground_menu_through_the_pointer_recipe():
    wire = SELECT[SELECT.index("function gcWireNodeMenu") :][:1200]
    assert "gcShowGroundMenu(" in wire
    menu = SELECT[SELECT.index("function gcShowGroundMenu") :][:2500]
    assert "openMenuAtPoint(" in menu
    for label in ("New note here", "Fit to view", "Select all", "Paste as a note"):
        assert label in menu, label
