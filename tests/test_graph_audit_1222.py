"""Source text: the graph's rules are canvas and CSS, measured in a browser once; what can run is run in node here.

The graph page, tried by an auditor who did not build it (2026-12-22): zoom, fit, keys and the phone.

The measured half (driven at 1440, 1024 and 390 on 75, 500 and 2,000 notes) is in GRAPH_PLAN; here are the
rules behind it, read from the source or run in node."""

import re
from pathlib import Path

from tests._app_js import frontend_text
from tests.test_graph_label_clarity import _function, _run
from tests._js_run import function
from tests._js_run import run as run_js

HTML = Path("frontend/surfaces/graph.html").read_text(encoding="utf-8")
CSS = "\n".join(Path(f"frontend/css/{name}.css").read_text(encoding="utf-8") for name in ("02-chat-graph", "graph-lazy"))
BUBBLES = frontend_text("graph-canvas-bubbles.js")
SELECT = frontend_text("graph-canvas-select.js")
RENDER = frontend_text("graph-render.js")
POINTER = frontend_text("graph-canvas-pointer.js")


def test_the_map_zooms_out_past_the_scale_its_bubbles_start_at() -> None:
    """2,000 notes: the floor was 0.229 and the bubbles start under 0.219, so no wheel reached them."""
    share = float(re.search(r"GC_ZOOM_OUT_SHARE = ([\d.]+)", BUBBLES).group(1))
    enter = float(re.search(r"GC_BUBBLE_ENTER = ([\d.]+)", BUBBLES).group(1))
    assert share < enter
    out = _run(
        f"const GC_ZOOM_OUT_SHARE = {share}; let fit = 0.3; const gcWholeFit = () => ({{ k: fit }});\n"
        + _function(BUBBLES, "gcZoomFloor")
        + """
        let extent = [0.229, 5];
        const zoom = { scaleExtent: (next) => (next ? ((extent = next), zoom) : extent) };
        const s = { size: "full", zoom, nodes: [1], wholeFit: { k: 9 } };
        gcZoomFloor(s);
        const whole = extent[0];
        gcZoomFloor({ ...s, size: "pane", zoom: { scaleExtent() { throw new Error("a pane keeps its own"); } } });
        console.log(JSON.stringify({ whole, max: extent[1], stale: s.wholeFit }));
        """
    )
    assert abs(out["whole"] - 0.3 * share) < 1e-9 and out["max"] == 5
    assert out["stale"] is None, "the notes may have moved since the fit was measured"


def test_the_floor_is_measured_when_a_gesture_starts_and_when_the_notes_rest() -> None:
    #: `gcMakeZoom` runs in node with a stand-in d3 that keeps the filter it is given: each gesture is put to it.
    source = "\n".join(
        [function("graph-canvas-pointer.js", "gcMakeZoom"), function("graph.js", "graphZoomBy"), function("graph-canvas-worker.js", "gcOnWorkerEnd")]
    )
    stands = """
    let floors = 0;
    const floor = () => floors++, GC = { gcZoomFloor: floor, gcReveal: () => {} }, GraphCanvasKit = { gcZoomFloor: floor };
    const gcWheelScrolls = () => false;
    const s = { panning: false, size: "pane", nodes: [] }, gcTab = { svg: "tab" };
    const graphZoom = "zoom", graphSvg = "tab", graphGlide = () => {};
    let wheelOrDrag;
    const keep = (made, key, value) => { if (key === "filter") wheelOrDrag = value; return made; };
    const d3 = { zoom: () => { const made = new Proxy({}, { get: (_, key) => (value) => keep(made, key, value) }); return made; } };
    const GC_ZOOM_RANGE = [0.1, 4], GC_DRAG_THRESHOLD_PX = 4, zoomWheelDelta = () => 0;
    const gcWorldPoint = () => [0, 0], gcNodeAtWorld = () => null, gcPlateAtWorld = () => null;
    const gcGlideFinish = () => {}, gcDrawHeld = () => {}, gcSavePositions = () => {}, gcRequestDraw = () => {};
    const graphMinimapQueuePaint = () => {}, gcAutoFitDone = () => true, gcSetAutoFitDone = () => {};
    """
    body = """
    gcMakeZoom(s);
    const after = (act) => { floors = 0; act(); return floors; };
    return {
      wheel: after(() => wheelOrDrag({ type: "wheel" })),
      pinch: after(() => wheelOrDrag({ type: "touchstart", touches: [1, 2] })),
      drag: after(() => wheelOrDrag({ type: "mousedown", button: 0 })),
      panning: after(() => { s.panning = true; wheelOrDrag({ type: "wheel" }); }),
      button: after(() => graphZoomBy(2)),
      rest: after(() => gcOnWorkerEnd(s)),
    };
    """
    assert run_js(source, stands, body) == {"wheel": 1, "pinch": 1, "drag": 0, "panning": 0, "button": 1, "rest": 1}


def test_fit_to_screen_brings_in_every_note_on_a_phone_too() -> None:
    """390 wide: the button left 354 of 500 and 1,770 of 2,000 notes off the screen."""
    assert "gcTab.fitWhole = true;" in _function(RENDER, "graphFitWhole")
    assert "!gcTab.fitWhole" in RENDER[RENDER.index("const crowd = ") : RENDER.index("const part = ")]
    assert "if (s.fitWhole) return GRAPH_WHOLE_FLOOR;" in _function(RENDER, "gcFitFloor")
    assert "graphFitWhole();" in _function(RENDER, "graphKeyboardZoomPan")
    assert 'addEventListener("click", () => graphFitWhole())' in frontend_text("graph.js")


def test_the_keyboard_opens_a_notes_menu_and_selects_several() -> None:
    keys = _function(SELECT, "gcWireSelectKeys")
    assert 'event.key === "ContextMenu"' in keys and '"F10"' in keys
    assert "shiftKey: true" in keys and "gcClickNode" in keys, "the Shift-click's own path"
    assert "gcShowNodeMenu(" in keys and "gcShowGroundMenu(" in keys
    assert "gcClearSelection(s)" in keys, "Escape lets go of a selection a drag left with the focus on the page"
    label = _function(RENDER, "initGraphKeyboard")
    assert "Shift with Space selects it" in label and "Shift with F10 opens its menu" in label


def test_a_wheel_lets_go_of_the_keyboards_note() -> None:
    start = POINTER[POINTER.index('.on("start"') : POINTER.index('.on("zoom"')]
    assert "clearGraphKeyboardFocus()" in start


def test_the_help_card_is_true_for_a_finger() -> None:
    panel = HTML[HTML.index('id="graph-help-panel"') :]
    panel = panel[: panel.index("</div>")]
    assert "Right-click or hold a dot" in panel
    assert "hold the map and drag" in panel
    assert "Scroll or pinch" in panel


def test_the_two_link_actions_do_not_wear_the_same_chain() -> None:
    icon = {i: re.search(rf'id="graph-selection-{i}".*?<i class="ph (ph-[a-z-]+)', HTML).group(1) for i in ("link", "link-one", "unlink")}
    assert len(set(icon.values())) == 3 and "link" not in icon["link-one"], icon


def test_the_phone_selection_bar_is_one_row() -> None:
    fold = re.search(r"((?:#graph-selection-[a-z-]+,\s*)+#graph-selection-[a-z-]+) \{\s*display: none;", CSS).group(1)
    ids = set(re.findall(r"#graph-selection-([a-z-]+)", fold))
    popup = Path("frontend/js/graph-popup.js").read_text(encoding="utf-8")
    rows = set(re.findall(r'"([a-z-]+)"', re.search(r"matches \? (\[[^\]]+\])", popup).group(1)))
    assert ids == rows, "what leaves the bar is a row of its menu"


def test_a_menu_at_a_point_slides_until_it_fits() -> None:
    menus = Path("frontend/js/menus.js").read_text(encoding="utf-8")
    assert 'opener.classList.contains("pointer-menu-anchor") && menuFoot() - 2 * margin' in menus


# --- what a tester who had never seen the page found -------------------------


def test_link_on_the_map_waits_for_the_map_and_opens_no_picker_over_it():
    more = frontend_text("js/graph-popup-more.js")
    run = more[more.index('word: "Link on the map"') :][:900]
    assert run.index('linkSource = "pick";') < run.index("beginOrCompleteLink(entry);")
    assert "Now click another note" not in more


def test_a_tap_picks_the_next_note_once_one_is_picked():
    card = frontend_text("js/graph-canvas-card.js")
    out = _run(
        _function(card, "gcClickPicks")
        + "let traceModeActive = false, linkSource = null, touch = true; const matchMedia = () => ({ matches: touch });"
        "const s = { selected: new Set([1]), size: 'full' }, none = { selected: new Set(), size: 'full' };"
        "const got = [gcClickPicks({}, s), gcClickPicks({}, none), gcClickPicks({ shiftKey: true }, none)];"
        "linkSource = 4; got.push(gcClickPicks({}, s)); linkSource = null; touch = false; got.push(gcClickPicks({}, s));"
        "console.log(JSON.stringify(got));"
    )
    assert out == [True, False, True, False, False]
    assert "gcClickPicks(event, s) && !node.isGroup" in _function(card, "gcClickNode")


def test_a_held_drag_draws_a_box():
    arm = _function(frontend_text("js/graph-canvas-select.js"), "gcArmTouchLasso")
    assert "box: true, from: [x, y]" in arm


def test_a_fitted_map_is_fitted_again_when_its_new_layout_rests():
    start = _function(frontend_text("js/graph-canvas-worker.js"), "gcStartWorker")
    line = next(row for row in start.splitlines() if "s.fitAgainAtEnd =" in row)
    assert "!s.userZoomed" in line and "graphAutoFitOn()" in line


def test_a_phones_search_has_the_row_while_it_is_typed_in():
    css = frontend_text("css/graph-lazy.css")
    assert '.dock[data-dock-name="graph"]:has(#graph-search:focus) > .dock-actions {' in css
