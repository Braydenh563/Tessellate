// Tessellate: Whiteboard subsystem (extracted from app.js).
//
// This is the "Whiteboard" tab: boards, cards, sketches-as-objects, links,
// mind-mapping, export: the OneNote/draw.io-style canvas built across
// HISTORY.md §53-§58/§61 (ROADMAP.md Priority 0 item 2; style.css's half of
// that item was split first, into frontend/css/*.css).
//
// Loaded as a second classic (non-module) <script> tag, after app.js, so it
// shares app.js's global scope: everything here can call `$`, `api`,
// `apiJson`, `toast`, `switchTab`, `confirmDialog`, `openSketch` (the
// separate Quick Sketch modal, see below) and the rest of app.js's helpers
// directly, and app.js's command palette calls `createNewBoard`/
// `wbShowCanvasView` right back. None of that requires a particular load
// order: every cross-file call here happens at runtime, inside a function
// body or an event-listener callback, never at parse time. app.js loads
// first only because this file's own top-level code (the `wbZoom = d3.zoom()`
// assignment) needs `d3` from /vendor/d3.v7.min.js, which the existing
// script order already guarantees, nothing here needs app.js to have run
// first.
//
// NOT included here: the "Quick Sketch" pad (`openSketch`/`closeSketch`/
// `saveSketch`, sketch-pad.js and its `.sp-*` markup), which stayed in
// app.js. It looks related by name, the task that produced this split
// flagged it explicitly for a call, but it is a separate, still-live Wave F
// ("Platform") feature: a full-screen freehand pad that saves a PNG as a
// note, reachable from the command palette and the floating action menu,
// unrelated by call graph to the board/card system below except that the
// whiteboard toolbar's "Add sketch" button opens it (`openSketch()`, called
// at runtime from `initWhiteboard`). Moving it here would have been a scope
// mistake, not a cleanup, so it was left where it was.
//
// ALSO NOT included here any more: the Library's Documents/Image-Gallery
// sub-tabs, their own selection state, and the `#library-subtabs` switcher: 
// all genuinely Library-owned code (they switch and populate OTHER Library
// sub-tabs, not this one) that had ended up in this file's own
// DOMContentLoaded listener purely because it was written in the same block
// as this tab's own two controls (`wb-boards-new`/`wb-back-to-boards`,
// still below). Moved out to frontend/js/library.js in the app.js split's
// second file (§88.3); see that file's own header for the full list and the
// reasoning. `renderLibraryBoardsGallery`/`wbShowBoardsLanding`/
// `wbShowCanvasView` stayed: they render and switch between *this* tab's
// own two views (a boards gallery and the canvas), which is whiteboard's own
// concern even though the gallery happens to live inside the Library's
// Whiteboard sub-tab.

// ======================= WHITEBOARD LOGIC =======================
// **Held-space panning, middle-mouse panning, and wheel zoom from every
// tool.** Reported directly: "the whiteboard is really annoying to use with
// the tools, I'm constantly having to switch between tools to select and move
// around."
//
// That was structural rather than a missing shortcut. Panning *was* a tool, 
// you pressed V to pan and S to select, and `selectWbTool` disabled the zoom
// behaviour outright for every other tool (`container.on(".zoom", null)`),
// which also took **wheel zoom** with it. So while drawing you could neither
// scroll the canvas nor zoom it without first changing tool and then changing
// back.
//
// Every drawing app people already know (Figma, Excalidraw, tldraw) solves
// this the same way, and it is a filter rather than a mode: the zoom
// behaviour stays attached at all times, and decides per-event whether a
// gesture is a pan. Held space, the middle or the right mouse button pans
// from *any* tool; a plain left-drag pans only with Pan, so the Select drag
// on bare canvas stays the marquee and drawing and the lasso are untouched.
let wbSpaceHeld = false;
//: **Tab on a map adds a topic only after the person has engaged the map**
//: (MINDMAP_PLAN, decisions: "Tab adds only when armed"). Set by a pointer
//: press on the canvas, a selection or any map key, cleared when focus lands
//: on a control outside the canvas, so the Tab that brings focus in, and the
//: Tab after it, move on as Tab does everywhere else instead of adding a topic.
let wbMapKeysArmed = false;
//: True from a middle-button press inside the boards view to its release (or
//: the window losing focus), set by the capture listeners in initWhiteboard.
let wbMidPanHeld = false;


function wbZoomFilter(event) {
  if (wbCompanionHeld(event, "filter")) return false;
  //: **A plain wheel zooms about the pointer** (the owner, 2026-10-18: "mouse
  //: scroll on the whiteboard and mindmap still doesnt zoom"; this reverses the
  //: earlier plain-wheel pan, recorded in WHITEBOARD_PLAN decision 24). Ctrl or
  //: a trackpad pinch zooms too; Shift+wheel is left out so the native
  //: listener in initWhiteboard can pan sideways. Panning is a drag, Space, or
  //: the middle button.
  //: Never while the middle button is held: see the plain-wheel listener in
  //: initWhiteboard, the same stray tilt with Ctrl down would zoom mid-pan.
  if (event.type === "wheel") return (event.ctrlKey || event.metaKey || !event.shiftKey) && !wbTrackpadPan(event) && !wbMidPanHeld && (event.buttons & 4) !== 4;
  // Middle button pans from anywhere. `buttons` rather than `button` because
  // mousemove reports the held set, and the drag half of the gesture needs to
  // pass the filter too.
  if (event.button === 1 || (event.buttons & 4) === 4) return true;
  //: Right button pans from bare canvas only (draw.io's convention: a card or
  //: a drawn shape keeps its right-click menu). The press that does not move
  //: past the slop is a click, see the right-press bookkeeping in
  //: initWhiteboard.
  if (event.type === "mousedown" && event.button === 2) return wbIsBareCanvas(event.target);
  //: **Two fingers always navigate; one finger belongs to the tool.**
  //: (UI_MODERNISATION_PLAN Phase 11 item 7, "view and light edit only on a
  //: phone: pan, zoom, select, move".) One finger stays as it was, for the
  //: reason below: a drag while a brush is selected is a stroke, and stealing
  //: it for a pan would make the board undrawable on a tablet. But that left
  //: a phone with no way to move or zoom the board at all unless it first
  //: went and found the Pan tool: measured at 390x844 on a fresh board, a
  //: pinch from 80px to 280px between the fingers with the default Select
  //: tool scaled it by exactly 1.000. Two fingers is what every drawing app
  //: people already know reserves for the camera (Figma, Excalidraw,
  //: Procreate), and it cannot collide with a tool, because no tool here is
  //: drawn with two.
  if (event.type.startsWith("touch")) {
    if (event.touches && event.touches.length > 1) return true;
    //: **And one finger on bare canvas pans with Select too** (INBOX 430,
    //: the owner: "the whiteboard doesn't pan by touch drag", with Select,
    //: the tool a board opens on: measured with `wbtouchpan.js`, a finger
    //: dragged 80px over empty canvas moved it 0px at 390 and 768). On a
    //: touch screen a drag across nothing is how every canvas app moves the
    //: view; a finger that starts on a card still moves the card, and the
    //: area select stays with a mouse or a pen, where a drag across nothing
    //: has always meant it. Drawing tools keep the finger for the stroke.
    if (window.currentTool === "select") return wbIsBareCanvas(event.target);
    return window.currentTool === "pan";
  }
  // Left button: Pan tool, or space held down.
  if (event.button === 0 || event.buttons === 1 || event.buttons === 0) {
    //: **A left drag on empty canvas draws the selection box, on a map and a
    //: board alike** (the owner, 2026-10-30, INBOX 1452: "left click drag
    //: select instead of pan on the whiteboard and mindmap is the way to go,
    //: that way right click hold can be pan and trackpad users two finger
    //: pan"). This reverses INBOX 1445 and 1450, where the plain drag panned
    //: and Shift drew the box; the right button, two trackpad fingers, Space
    //: and the middle button pan.
    return window.currentTool === "pan" || wbSpaceHeld;
  }
  return false;
}


let wbZoom = d3
  .zoom()
  .scaleExtent([0.1, 4])
  .wheelDelta(zoomWheelDelta)
  .filter(wbZoomFilter)
  .on("zoom", handleWbZoom)
  .on("start.companion", (e) => wbCompanionHeld(e.sourceEvent, "zoom"))
  .on("end.shield", wbEndPanShield);
let wbState = { nodes: [], sketches: [], objects: [] };
let wbHintForcedOpen = false; // the "?" help button's override: see renderWhiteboard
let wbInitialized = false;
// ROADMAP.md Tier 2 §11: Select was folded into Pan, with no visible
// "this is selected" state and no way to delete without switching to the
// Delete tool. `{kind: "sketch"|"node", id}` of whatever's currently
// selected, or null. Rotate isn't part of this, `WhiteboardNode` has no
// angle column at all, so rotation needs a real backend change, not a
// frontend-only pass; left as its own separate item.
let wbSelectedItem = null;
// `selectWbTool` is a closure defined inside `initWhiteboard` (it needs that
// scope's `container`/`toolGroup`); this holds the current one so code
// outside it, placing a text box switches back to Select once typed , 
// can still call it, the same shape the delete-refs above already use.
let wbSelectToolRef = null;
// Same shape again, for the marquee/lasso selection drag. Reported directly:
// "there's a permanent selection box on my mindmap", a dashed accent
// rectangle sitting on the canvas at rest, ~330x375, with nothing selected.
//
// Measured, not guessed: the rect is a real `.wb-marquee` element, and it
// leaked three different ways, all of them because the *only* thing that
// removed it was a `pointerup` on the board container. Release the button
// anywhere else (over the top bar, over the left rail, off the window) and
// the pointerup never reaches that listener; a second pointerdown then
// overwrote `wbMarqueeEl` and orphaned the first rect for good. It survives
// a re-render and a board reopen too, because it lives in `#wb-zoom-group`,
// which the render joins by data and never clears wholesale.
//
// So the drag now captures the pointer and ends on `pointerup`,
// `pointercancel` or `lostpointercapture`, and this ref lets Escape, a
// click on empty canvas and every board load sweep up anything that still
// got left behind.
let wbCancelSelectionDragRef = null;
// True only between an eraser mousedown and mouseup, the drawing tools
// leave one mark per click-drag, the eraser is meant to remove everything
// the pointer crosses while held, so it needs a "currently held" flag the
// per-item hover handlers in renderWhiteboard can check.
let wbErasing = false;
// True for the span of an in-progress link drag (dragStart → dragEndNode on
// a card, with a link-type tool selected), lets the plain hover listener
// in initWhiteboard step aside rather than fight the drag's own per-frame
// anchor-hint redraw with a second, slightly-stale one.
let wbLinkDragActive = false;
//: Enough for any real board, and a ceiling so this cannot grow forever as
//: boards and their cards are deleted. Deleting a board does not come back
//: here to tidy up, and it should not have to: the oldest entries fall off
//: instead, and the only cost of dropping one is a card that opens clamped.
//: The ceiling, WB_EXPANDED_MAX, is a local of wbSaveExpandedNodes (the shared-scope ratchet, L634).


//: One sync per frame however many renders asked for it. `renderWhiteboard`
//: runs on every state change and a drag can fire several in a frame;
//: measuring once at the end of the frame is both cheaper and more correct,
//: since it reads the layout every one of those renders has settled into.
let wbClampSyncFrame = null;


//: **All three layers pan the same way** ("shapes and links lag behind"): the
//: SVG groups take a CSS transform like the cards, so the compositor moves
//: them. Safe because every drag resolves points through `getScreenCTM()`,
//: measured to fold a CSS transform in identically; `transform-origin: 0 0`
//: is set in CSS beside the layers. The layer transform is written on every
//: event (the compositor paints the last one anyway); grid variables, the
//: selection bar and the navigator wait for one frame (PLAN.md P2;
//: `panlag.js`). A frame of latency is not measurable on this box.
let wbZoomFrame = 0;
let wbZoomPending = null;


//: The board's origin in screen coordinates: where board 0,0 sits before the
//: pan transform is applied. Every screen-to-board conversion in this file
//: subtracts the live d3 transform itself, so what it needs here is the
//: untransformed canvas box, and since the swap above that is the container
//: rather than the SVG (which now moves).
//:
//: **Measured once per gesture** (MINDMAP_PLAN.md §13a). Every frame of a
//: drag writes SVG geometry (`d` on each moved edge) before anything asks
//: for this, and an SVG attribute write dirties layout, so each frame's first
//: `getBoundingClientRect` paid for a fresh layout of the whole board. On a
//: 500-topic branch drag that single call was the largest cost left on the
//: path once the topic measurements and the element lookups were cached.
//:
//: The canvas box cannot move during a gesture: a pointer is down on it. It
//: can move between gestures (a panel opens, the window resizes, the page
//: scrolls, full screen is toggled), so the cache is dropped at the start of
//: every gesture as well as at the end of one, and on resize and scroll.
let wbCanvasRectCache = null;


//: The origin `wbScreenToBoard` wants, cached with the rect it is read from
//: and dropped with it (`wbClearCanvasRectCache`), so a drag pays for it once.
let wbCanvasOriginCache = null;


//: And whenever nothing is being dragged, which closes the one gap the five
//: above leave: a keyboard shortcut can open a panel and move the canvas
//: without any pointer event at all, and the next read would have been taken
//: against the box the canvas used to have. `buttons` is 0 for a hover and
//: non-zero for every frame of a gesture, so this costs a hovering pointer
//: exactly what it cost before the cache and costs a drag nothing.
window.addEventListener(
  "pointermove",
  (event) => {
    if (!event.buttons) wbClearCanvasRectCache();
  },
  true
);


function wbEndPanShield() {
  wbInstances.container()?.classList.remove("wb-hand-pan");
  //: The bar was placed from held measurements all through the pan; place it
  //: once with real ones when the pan has been idle, so its clearance from the
  //: handle is exact again. **Not at every gesture end:** a wheel gesture ends
  //: whenever frames come slower than d3's 150 ms, so on a heavy board every
  //: step ended one, and a full measure per step is the lag this removes
  //: (measured 2026-10-12: 19 ends in 20 steps, 72 ms each).
  if (!wbAddGate.panBarHold) return;
  clearTimeout(wbAddGate.panBarTimer);
  wbAddGate.panBarTimer = setTimeout(() => {
    wbAddGate.panBarTimer = 0;
    if (wbAddGate.panBarHold) wbUpdateSelectionBar();
  }, 250);
}


function handleWbZoom(e) {
  wbMarkMoving();
  //: A view that is not where the last fit put it is not "fitted" any more,
  //: so a panel opening does not pull it back (`wbRefitIfFitted`).
  if (wbFit.on && (e.sourceEvent || (Date.now() > wbFit.until && !wbSameView(e.transform, wbFit.target)))) wbFit.on = false;
  wbStartPanShield(e);
  wbApplyZoomTransform(e.transform);
  wbZoomPending = e.transform;
  if (wbZoomFrame) return;
  wbZoomFrame = requestAnimationFrame(wbZoomFrameWork);
}


let wbCullFrame = 0;
//: Non-zero while an animated fit runs: the cull has drawn the fit's
//: destination and does nothing until it lands (`wbZoomToFit`).
let wbCullHeld = 0;
let wbCullHoldCount = 0;


//: The grid's spacing in board coordinates. Scaled by the zoom so a square
//: stays a square of the *board*, not of the screen, panning and zooming
//: move the ruling with the content, which is the whole point of a grid you
//: can snap to.
//: A board may set its own (Format panel, Board: `background.grid_size`); `wbApplyBackground` assigns it, so snap,
//: the nudge and the drawn grid all read the one value.
let WB_GRID_SPACING = 24;


let wbInvZoomSheet = null;


//: **The other items' boxes, gathered once per gesture, not once per pointer
//: move** (INBOX 114, "laggy to drag and pan", three passes unattributed).
//: Measured on an 80-card board: `wbAlignmentGuides` cost 7.67ms per move,
//: because every move ran a `querySelector` and an `offsetWidth` read per
//: card, and the first of those reads after the dragged card's transform
//: write forces a layout of the whole board. A mouse reports at 120Hz or
//: more, so that was a frame's budget spent before anything was painted. The
//: other cards do not move while one is dragged, so their boxes are read
//: once, on the first move, and reused until the pointer is released.
let wbGuideBoxCache = null;


let wbRevealSig = "";
let wbRevealTimer = 0;

window.addEventListener("pointerdown", () => clearTimeout(wbRevealTimer), true);
window.addEventListener("pointerup", () => { if (wbSelectedItem || wbMultiSelection.size) wbQueueReveal(); }, true);

// whiteboard-navigator.js: whiteboard-navigator.js: the live minimap: its paint, cost gate and drag. (moved out, L286).
// whiteboard-search.js: whiteboard-search.js: the find-a-card bar. (moved out, L286).

// whiteboard-connectors.js: whiteboard-connectors.js: connection anchors, link routing and the connector pan (moved out, L286).

// whiteboard-arrange.js: whiteboard-arrange.js: align, distribute and arrange commands. (moved out, L286).


//: **Copy a style off one thing and put it on another.** Asked for directly:
//: "I want a tool or way to copy styles of shapes and links and add them to
//: another shape or link connector of a similar type."
//:
//: Modelled on Excalidraw's copy/paste-style rather than on PowerPoint's
//: format-painter *mode*: select a source, copy, select a target, paste. A
//: painter mode would mean a third cursor state and a "what am I armed with"
//: question on every click; this reuses the selection the board already has.
//:
//: "A similar type" is enforced, not assumed, a text box's style is its
//: font size and its background, a sketch's is its stroke and fill, and
//: pasting one onto the other would either do nothing or write fields the
//: renderer does not read. The copy remembers which kind it came from and
//: refuses the mismatch out loud.
let wbCopiedStyle = null; // { kind: "sketch" | "object", style: {...} }


// spacing across the fan-out axis
// spacing per depth level, left → right
// ring spacing per depth level

/** Put a card into edit mode with its text selected.
 *
 *  A concept map is written by typing, so the node a branch gesture just
 *  created has to be typeable *now*, not after finding a menu. Selecting
 *  the placeholder means the first keystroke replaces it, which is what
 *  makes `Tab, type, Tab, type` a fluent way to work rather than a sequence
 *  of edits.
 */

// whiteboard-bar.js: whiteboard-bar.js: the selection bar and context strip over a map or board. (moved out, L286).
//: **Once a frame during a drag, not once a move** (INBOX 424a). A drag move
//: can arrive several times between two paints (a fast mouse, a slow
//: machine), and each one placed the bar from scratch: the selection's
//: bounds, a style flush for the bar's own size, two rect reads. Only the
//: last placement before a paint is ever seen, so the drag handlers queue
//: one and the frame places it from whatever the selection is by then. Every
//: other caller (a click, a render, a pan frame) still places it at once.
let wbSelectionBarFrame = 0;

// whiteboard-stacking.js: whiteboard-stacking.js: the stacking order, layer order and the bulk move of a s (moved out, L286).
//: **A dragged selection's bar moves by the drag, it is not re-measured**
//: (INBOX 445). The bar over a multi-selection is placed from the union of
//: every member's box, and `wbItemBBox` reads a text box's or card's rendered
//: size, so each frame of a group drag measured all of them straight after
//: the drag had written their transforms: a forced layout per frame, two
//: per move counted, and on an 80-item drag 165ms of 40 moves in
//: `wbUpdateSelectionBar` alone. The members move rigidly, so the box at the
//: start plus the drag's delta is the same box. Set by `wbApplyBulkMove`,
//: dropped when the pointer comes up, after which the bar measures again.
let wbBulkBarBounds = null;
window.addEventListener("pointerup", () => { wbBulkBarBounds = null; }, true);
window.addEventListener("pointercancel", () => { wbBulkBarBounds = null; }, true);

// --- The gesture conventions (the owner, 2026-09-23) -----------------------
//
// "the whiteboard and mindmap are still missing a lot of those small features
// that we as user's use all the time and take for granted but very much
// notice when they arent there." What follows is shared by the three drags
// (card, object, shape), their resize and rotate grips and the link draw:
// Escape to put a gesture back, Shift to keep a move on one axis, Alt to
// leave a copy behind, and one undo step for everything a drag moved.
// `scratchpad/ui-sweeps/canvasconventions.js` measures each of them.

//: **The gesture in flight, so Escape can put it back.** Every editor people
//: know treats Escape mid-drag as "never mind": Figma, tldraw and Excalidraw
//: all return the item to where it was taken from and record nothing. d3-drag
//: has no way to abort a gesture from outside, so a cancelled one is left to
//: run out: its handlers read `cancelled`, ignore the rest of the pointer's
//: travel and save nothing when it is released. `restore` is written by the
//: drag that begins the gesture, because only it knows what it changed.
let wbGesture = null;
//: A card, box or shape in the pointer is written only on release, so the page asks before a reload or a close takes it (L-world-class-97). A listener here, not a call in navigation.js: that file is boot, and this one loads lazily.
window.addEventListener("beforeunload", (event) => wbGesture?.move && !wbGesture.cancelled && event.preventDefault());


window.addEventListener("pointerdown", (e) => { wbTrash.down = [e.clientX, e.clientY]; }, true);
window.addEventListener("pointermove", (e) => {
  const g = wbGesture;
  if (!g || !g.move || g.cancelled) {
    if (wbTrash.rect) wbTrashHide();
    return;
  }
  if (!wbTrash.rect) {
    //: Shown on the drag's first few pixels, never on a click.
    if (Math.hypot(e.clientX - wbTrash.down[0], e.clientY - wbTrash.down[1]) < 6) return;
    const el = wbTrashTarget();
    if (!el) return;
    wbTrashSetHot(false);
    el.classList.remove("hidden");
    wbTrash.rect = el.getBoundingClientRect();
  }
  const r = wbTrash.rect;
  const pad = 8;
  const over = e.clientX >= r.left - pad && e.clientX <= r.right + pad && e.clientY >= r.top - pad && e.clientY <= r.bottom + pad;
  if (over !== Boolean(g.overTrash)) {
    g.overTrash = over;
    wbTrashSetHot(over);
    wbAnnounce(over ? "Over Delete. Release to delete, or move away to keep it." : "Off Delete.");
  }
}, true);
//: A sidebar drag ends the pointer stream with a pointercancel the moment the browser takes the drag over, so that one leaves the target up.
window.addEventListener("pointercancel", () => { if (!wbTrash.drop) wbTrashHide(); }, true);
//: Any drag whose end returns before its own `wbTrashTake` and
//: `wbEndGesture` would leave the target up and the move live until the next
//: drag (INBOX 1405), so after every release, once the drags' own end
//: handlers have run, a move still carried is let go and the target hidden.
window.addEventListener("pointerup", () => setTimeout(() => {
  if (wbGesture?.move) wbGesture = null;
  wbTrashHide();
}), true);


// Copy/paste: reported directly: "can't copy/paste objects drawn or made
// on whiteboard". One snapshot, not a real OS clipboard: this app has
// nothing to gain from `navigator.clipboard` here (no cross-tab/cross-app
// paste target makes sense for a sketch's own path data), and a plain
// in-memory value is simpler and needs no permission prompt.
let wbClipboard = null; // { items: [{kind, payload}], box: {minX, minY, maxX, maxY}, stamp, at }
//: Whether the browser's paste event followed the last Ctrl+V (FEAT-09).

//: Where the pointer last was over the canvas, or null once it has left.
//: Paste lands here (below), which is what Figma, Miro and tldraw all do
//: with a keyboard paste while the pointer is on the canvas. Kept as the raw
//: client point and turned into board units only when a paste asks: it is
//: written on every pointer move, pans included, and a layout read per move
//: is the cost the pan path has been cleared of (`wbSyncGridToTransform`).
let wbPointerClient = null;

// whiteboard-place.js: whiteboard-place.js: paste from other apps, where a placed thing lands, clone an (moved out, L286).
// --- Right-click / long-press menu for a selection (ROADMAP §89.12) --------
//
// Asked as a question, alongside cut above: today the only way to act on a
// selection is a keyboard shortcut, and `wbOpenDockedMenu`'s reparent-to-body
// technique (a few hundred lines up) is the only precedent in this file for
// a menu that has to escape a clipped, scrolling ancestor, so this reuses
// that shape rather than inventing a second one, just triggered by a gesture
// on the canvas instead of a toolbar toggle.
let wbCtxMenuEl = null;


onSurface("board", () => {
  const board = document.getElementById("whiteboard-container"); // page wiring, at load (L-whiteboard-53)
  const reach = (e) => {
    const el = e.target?.closest?.(".wb-object, .node-card");
    if (el) wbEnsureHandles(el);
  };
  board?.addEventListener("pointerover", reach, { passive: true });
  board?.addEventListener("focusin", reach);
});

// whiteboard-textedit.js: whiteboard-textedit.js: the text box and sticky editor, runs, text style bar and (moved out, L286).
//: The parents of the topics one Undo took away, in the order they went. A
//: batch (a duplicated branch) removes several, and most of their parents go
//: with them, so `wbUndo` picks the first that is still on the board.
let wbUndoParents = [];
// whiteboard-comments.js: whiteboard-comments.js: comments threads, item links and their marks on the boar (moved out, L286).
let wbCommentState = null;


window.currentBoardId = null;


// whiteboard-sketch-text.js: whiteboard-sketch-text.js: text inside shapes, fit-to-shape, connector labels an (moved out, L286).

//: The middle of a link's shaft: the first subpath of its drawn `d`, before
//: any arrowhead strokes appended after it, measured on one hidden path so
//: a curve's middle is where the curve is rather than the chord's.
let wbLinkMeasurePath = null;

// Coalesce a burst of state changes into one paint.
//
// **This is the cause of the whiteboard feeling "janky and uncomfortable".**
// renderWhiteboard() below is a full d3 data-join over every sketch, node and
// object on the board, and it was called directly from 48 places. A single
// user action routinely touches several of them, move a card, update its
// links, mark the board dirty, refresh the selection, so one drag or one
// paste could repaint the entire board three or four times in the same frame,
// each pass re-joining every item and re-binding every handler.
//
// Nothing here makes the render itself cheaper. It makes it happen once per
// frame instead of once per state change, which is where the wasted work
// actually was. requestAnimationFrame rather than a microtask because the
// point is to land exactly one paint per displayed frame.
//
// **Safe to batch because no caller reads the DOM straight after rendering**, 
// checked across all 48 sites before converting them; a call followed by a
// getBoundingClientRect or querySelector would have needed to stay synchronous
// and none was. `renderWhiteboardNow()` is kept for anything that ever does.
let wbRenderQueued = false;
//: The queued frame itself, so a synchronous render can call it off rather
//: than merely lower the flag it checks (MINDMAP_PLAN.md §13a). Without this
//: `renderWhiteboardNow` left the frame standing: opening a board queues a
//: render, renders synchronously to measure the nodes for the fit, and then
//: paid for a second full render of the same unchanged board one frame later.
//: On a 500-topic map that was the whole board rendered twice on every open.
let wbRenderFrame = 0;


function wbSketchDragMove(event, d) {
      if (d._linkKind === "sketch") return dragging.call(this, event, d);
      if (d._dragOriginalD == null || d._gesture?.cancelled) return;
      const step = wbTouchSlopStep(d._gesture, event, d3.zoomTransform(wbInstances.container()).k);
      if (!step) return;
      // First real movement of this gesture, decide once whether this is
      // a solo move or a bulk move of the whole multi-selection. Decided
      // here rather than "start" (see its own comment) specifically so
      // a zero-movement click never reaches this at all.
      if (d._bulkOrigin === undefined) {
        d._bulkOrigin = wbDragIsBulkMove("sketch", d.id)
          ? wbCaptureBulkMoveOrigin(wbMultiKey("sketch", d.id))
          : null;
      }
      // Board units already, no `/ transform.k`: this drag's container is the
      // sketch group's parent inside the zoomed `#wb-zoom-group` (see the link
      // endpoint handle's own note). A shape dragged at 2x followed the
      // pointer at half speed until this was measured: 30px of travel for a
      // 60px drag, against the card beside it, which moved the full 60.
      d._dragRawDX += step.dx;
      d._dragRawDY += step.dy;
      const bypassSnap = event.sourceEvent?.altKey;
      const lock = wbAxisLock(d._dragRawDX, d._dragRawDY, event.sourceEvent?.shiftKey);
      let dx = lock === "y" ? 0 : wbSnap(d._dragRawDX, bypassSnap);
      let dy = lock === "x" ? 0 : wbSnap(d._dragRawDY, bypassSnap);
      //: **A sketch gets the alignment guides too.** Reported: "Alignment bars
      //: don't appear for group selections". Measured, a group of *cards* has
      //: had them since `wbBulkGroupBox` landed, and they draw correctly; this
      //: handler is the one that never asked for them at all, solo or in a
      //: group. So a marquee that happened to catch a sketch, dragged by that
      //: sketch, was the one selection on the board with no guides, which is
      //: exactly the report.
      //:
      //: A sketch has no x/y/width/height, only a path, so its box comes from
      //: `wbPathBBox` and goes into the shared union through `self`.
      if (!bypassSnap) {
        const origin = wbPathBBox(d._dragOriginalD);
        if (origin) {
          const group = wbBulkGroupBox(d, "sketch", { ...origin, dx, dy });
          const box = group || {
            x: origin.minX + dx,
            y: origin.minY + dy,
            w: origin.maxX - origin.minX,
            h: origin.maxY - origin.minY,
          };
          const snap = wbAlignmentGuides(
            wbDragExcludeKeys(d, "sketch"), box.x, box.y, box.w, box.h, wbAlignTol()
          );
          if (lock !== "y") dx += snap.dx;
          if (lock !== "x") dy += snap.dy;
          wbShowAlignmentGuides(snap.guideLines);
        }
      } else {
        wbClearAlignmentGuides();
      }
      const newD = wbTransformPathD(d._dragOriginalD, { dx, dy });
      d._dragLiveD = newD;
      const el = wbInstances.query(`.sketch-group[data-id="${d.id}"]`);
      el?.querySelector(".sketch-path")?.setAttribute("d", newD);
      el?.querySelector(".sketch-hitbox")?.setAttribute("d", newD);
      wbNudgeShapeLabel(el, dx, dy);
      if (d._bulkOrigin) wbApplyBulkMove(d._bulkOrigin, dx, dy);
      if (d._linkedSketches?.length) wbUpdateLinkedSketches(d.id, d._linkedSketches);
      wbQueueSelectionBar();
      // Handles would otherwise trail the sketch by a whole render, cheap
      // to keep in step since there are at most 8 of them.
      wbClearSketchHandles();
    }

function renderWhiteboard() {
  const { entriesById, sketchSelection } = renderWhiteboardPart1();
  const { sketchDrag } = renderWhiteboardPart2();
  const { sketchUpdate } = renderWhiteboardPart3({ sketchDrag, sketchSelection });
  const { linkEnds, strokePaintKey } = renderWhiteboardPart4();
  renderWhiteboardPart5({ linkEnds, sketchUpdate, strokePaintKey });
  const { canvas, nodeResizeDrag, nodeSelection, stackRank } = renderWhiteboardPart6({ sketchSelection, sketchUpdate });
  const { nodeEnter, nodeRotateDrag, wbCardExpandHeight } = renderWhiteboardPart7({ nodeSelection, stackRank });
  renderWhiteboardPart8({ canvas, entriesById, nodeEnter, nodeResizeDrag, nodeRotateDrag, nodeSelection, stackRank, wbCardExpandHeight });
  renderWhiteboardPart9();
}

function renderWhiteboardPart1() {
  wbPruneSelection();
  //: A render replaces every map node's element, so every measurement taken
  //: from the previous set is about to describe something that is gone.
  wbClearMapNodeSizeCache();
  wbItemElCache.clear();
  wbItemElIndex.count = -1;
  //: And the overview's items were drawn from that set: the next pan frame
  //: redraws them rather than only moving its rectangle.
  wbNavState.stale = true;
  // Built once per render, not once per card: `allEntries.find(...)` inside
  // a per-card callback is O(cards × notebook size) on every single render
  //, for a large notebook that is real, measurable work paid on every
  // whiteboard update, not just once. A note's id never changes shape
  // (string vs number) across a session, so this Map stays valid for the
  // whole render pass below.
  const entriesById = new Map(allEntries.map((e) => [String(e.id), e]));

  // Objects count too: a board holding only a text box or an image is
  // not empty, and left out of this sum the hint sat on top of them.
  const wbBoardHolds = (wbState.nodes?.length || 0) + (wbState.sketches?.length || 0) + (wbState.objects?.length || 0);
  // Asked for directly: an option to turn the hint off entirely, once
  // it's served its purpose, `localStorage`, the same durability the
  // onboarding tour's own "don't show again" already uses.
  // `wbHintForcedOpen` overrides both checks: the "?" help button's way
  // back after a dismiss, or on a board that already has content.
  // A map gets `#wb-map-empty` instead: this panel is the whiteboard's
  // own help, and on an emptied map it was pens, shapes and the eraser
  // sitting over a surface none of them apply to.
  const wbHintHidden = !wbHintForcedOpen && (wbIsMap() || wbBoardHolds > 0 || prefs.get("wbEmptyHintDismissed", null) === "1");
  //: Both are the page board's: an embedded board's render leaves them be (L-whiteboard-58).
  if (!wbInstances.active.container) {
    document.getElementById("wb-empty-hint")?.classList.toggle("hidden", wbHintHidden);
    //: A card turned off still leaves one line on an empty board (audit 1028 B34).
    document.getElementById("wb-empty-cue")?.classList.toggle("hidden", !(wbHintHidden && !wbIsMap() && wbBoardHolds === 0));
  }

  // Render Sketches (SVG)
  const svgGroup = d3.select(wbInstances.layer("wb-zoom-group"));
  //: Every stroke's group wherever its band put it (decision 43); a new one
  //: is made in the base layer and `wbPlaceSketchBands` moves it.
  const sketchSelection = svgGroup.selectAll(() => wbInstances.queryAll("#wb-zoom-group > g.sketch-group, #wb-html-layer > svg.wb-sketch-band > g.sketch-group"))
    .data((wbState.sketches || []).filter(wbSketchIsDrawable), d => d.id);
  return { entriesById, sketchSelection };
}

function renderWhiteboardPart2() {
    

  // Move: reported directly: "can't move objects made or drawn on
  // whiteboard". Cards/objects get this from their own `d3.drag`; a sketch
  // never had one at all. Filtered to the Select tool only, the same as a
  // click here means "select" rather than "erase", under any other tool
  // (pan, a brush, eraser/delete) this must stay out of the way entirely,
  // pan in particular, since the canvas's own zoom/pan drag needs an
  // unclaimed pointerdown to reach it.
  const sketchDrag = d3.drag()
    .clickDistance(WB_CLICK_SLOP)
    .filter((event) => !wbIsSecondTouch(event) && !event.button && (window.currentTool === "select" || Boolean(window.currentTool?.startsWith("link-"))))
    .on("start", function (event, d) {
      event.sourceEvent.stopPropagation();
      // A link tool drags a *link* out of the shape, not the shape, the same
      // delegation `objDrag` does for text boxes and stickies.
      if (window.currentTool?.startsWith("link-")) {
        if (!wbSketchParsedData(d)) return;
        d._linkKind = "sketch";
        return dragStart.call(this, event, d);
      }
      const parsed = wbSketchParsedData(d);
      d._linkedSketches = wbLinkedSketchesFor(d.id, "sketch");
      d._dragOriginalD = parsed ? parsed.d : null;
      d._moveUndoBefore = WB_KIND_INFO.sketch.payload(d);
      d._altCopy = Boolean(event.sourceEvent?.altKey);
      //: A connector drawn between two cards has no path of its own to
      //: carry (its ends follow the cards), so it starts no move: the delete
      //: target came up on its drag and stayed (INBOX 1405).
      d._gesture = d._dragOriginalD == null ? null : wbBeginGesture(() => wbRestoreMove("sketch", d), true);
      // Raw (never-snapped) running totals, applied fresh from the
      // *original* d each frame, the same fix as `dragging`'s own comment
      // above: re-snapping an already-snapped value every frame discards
      // the sub-grid remainder and can get stuck.
      d._dragRawDX = 0;
      d._dragRawDY = 0;
      // Selection itself is deliberately *not* touched here, it lives
      // entirely in the 'click' listener below, which only ever fires for a
      // genuinely unmoved gesture (d3 suppresses the native click once real
      // movement crosses the threshold). Doing it here too, keyed off "did
      // this drag start", was tried and had a real bug: `wbDragIsBulkMove`
      // is also true for a second shift-click meant to *toggle a member
      // back off* an existing multi-selection, so treating every "start" as
      // "begin a bulk move" swallowed that click's toggle entirely: a
      // second shift-click on an already-selected item did nothing.
      // `d._bulkOrigin` itself is decided lazily, on the first real "drag"
      // frame below, for the same reason.
    })
    .on("drag", wbSketchDragMove)
    .on("end", async function (event, d) {
      //: Every exit, before the early returns below: a guide left on the
      //: canvas after the drag that drew it is a line pointing at nothing.
      wbClearAlignmentGuides();
      if (d._linkKind === "sketch") {
        const r = dragEndNode.call(this, event, d);
        d._linkKind = null;
        return r;
      }
      if (d._dragOriginalD == null) {
        delete d._linkedSketches;
        return;
      }
      //: Dropped on the delete target: put back, then deleted (INBOX 660).
      wbTrashTake(d._gesture, "sketch", d);
      delete d._linkedSketches;
      const finalD = d._dragLiveD;
      const bulkOrigin = d._bulkOrigin;
      const moveBefore = d._moveUndoBefore;
      const altCopy = d._altCopy;
      delete d._dragOriginalD;
      delete d._dragRawDX;
      delete d._dragRawDY;
      delete d._dragLiveD;
      delete d._bulkOrigin;
      delete d._moveUndoBefore;
      delete d._altCopy;
      const cancelled = wbEndGesture(d._gesture);
      delete d._gesture;
      if (cancelled) {
        wbScheduleRender();
        return;
      }
      // `finalD`/`bulkOrigin` are only ever set once real movement occurred
      // (in "drag" above): a zero-movement click leaves both undefined, so
      // this correctly does nothing rather than a wasted save.
      if (finalD) await wbSaveSketchD(d, finalD);
      await wbFinishDrag(
        finalD && moveBefore ? { action: "move", kind: "sketch", id: d.id, before: moveBefore } : null,
        bulkOrigin, altCopy
      );
      wbScheduleRender();
    });
  return { sketchDrag };
}

function renderWhiteboardPart3({ sketchDrag, sketchSelection }) {
  const sketchEnter = sketchSelection.enter()
    .append("g")
    .attr("class", "sketch-group")
    .attr("data-id", d => d.id)
    .call(sketchDrag)
    .on("dblclick", async (event, d) => {
      // Asked for directly: "double click on lines, add points for curving
      // lines and connections." Only a link has a bend; a drawn shape's own
      // double-click is left to whatever else wants it.
      let parsed = null;
      try { parsed = JSON.parse(d.data); } catch { parsed = null; }
      //: A closed shape's double-click types into it (decision 12).
      if (wbJustDrilled()) { event.stopPropagation(); return; }
      if (wbShapeLabelKind(parsed) && (window.currentTool === "select" || window.currentTool === "pan")) {
        event.stopPropagation();
        event.preventDefault();
        if (window.currentTool === "pan") wbSelectToolRef?.("select");
        selectWbItem("sketch", d.id);
        wbEditShapeLabel(d);
        return;
      }
      if (!parsed || !(parsed.type || "").startsWith("link-")) return;
      event.stopPropagation();
      if (["er", "iso", "loop"].includes(wbLinkShape(parsed)?.route)) {
        toast("This line is drawn from its two ends. Change the line shape to add bends.", "info");
        return;
      }
      const endpoints = wbResolveLinkEndpoints(parsed);
      if (!endpoints) return;
      const [px, py] = wbClientToBoard(event.clientX, event.clientY);
      //: A bend through the click, among the link's others in the order
      //: the line passes them (every connector style, wb-phase2 step 1).
      const live = { ...parsed, bend: undefined, points: wbLinkWaypoints(parsed, endpoints) };
      const points = wbWaypointInsert(live.points, wbLinkDrawnLine(live, endpoints), { x: px, y: py })
        .map((p) => ({ x: Math.round(p.x), y: Math.round(p.y) }));
      const before = WB_KIND_INFO.sketch.payload(d);
      await wbSaveSketchProps(d, { points, bend: undefined });
      wbPushUndo({ action: "move", kind: "sketch", id: d.id, before });
      wbAnnounce("Bend added. Drag it to move it, double-click it to take it out.");
      wbSelectToolRef?.("select");
      selectWbItem("sketch", d.id);
      wbScheduleRender();
    })
    .on("click", (event, d) => {
      // ROADMAP row 0(b), asked for directly: with the Hand active, a plain
      // click on something switches to Select and selects it. A pan is a
      // drag; a click that moved nothing is a choice of *this*, and every
      // whiteboard app (Miro, FigJam, tldraw) reads it that way.
      if (window.currentTool === "select" || window.currentTool === "pan") {
        event.stopPropagation(); // don't also hit the "empty canvas clears selection" handler
        if (window.currentTool === "pan") wbSelectToolRef?.("select");
        wbHandleItemClick("sketch", d.id, event);
        return;
      }
      // Reported directly, same family as the pen's single-click dot: a
      // plain click with the eraser (no drag across anything) did nothing, 
      // only `mouseenter` while `wbErasing` was true caught a stroke, which
      // needs movement to fire at all. The eraser is "delete, but you can
      // also drag across several", a single click should erase the one
      // thing clicked, the same as the delete tool does.
      if (window.currentTool === "delete" || window.currentTool === "eraser") wbDeleteSketch(d);
      if (window.currentTool === "bucket") { event.stopPropagation(); wbBucketFillSketch(d); }
    })
    .on("pointerenter", (event, d) => {
      if (window.currentTool === "eraser" && wbErasing) wbDeleteSketch(d);
    });

  sketchEnter.append("path")
    .attr("class", "sketch-hitbox")
    .attr("fill", "none")
    .attr("stroke", "transparent")
    .attr("stroke-width", "20")
    // A closed shape (rect/circle/triangle/diamond) reads as solid, so
    // clicking its interior should select it, not just the ~20px band
    // around its outline that's the only sensible hit-area an open pen/line
    // squiggle has. Reported directly ("shapes are hard to select"): every
    // sketch used `pointer-events: stroke`, so a rectangle's hollow middle
    // silently didn't count as a click on it.
    .attr("pointer-events", (d) => wbSketchIsClosedShape(d) ? "all" : "stroke");

  sketchEnter.append("path")
    .attr("class", "sketch-path")
    .attr("fill", "none")
    .attr("stroke-width", "3")
    .attr("stroke-linecap", "round")
    .attr("stroke-linejoin", "round")
    .attr("pointer-events", "none");

  wbWireContextMenu(sketchEnter, "sketch");

  const sketchUpdate = sketchEnter.merge(sketchSelection);

  // A cross-link on a map is drawn dashed (MINDMAP_PLAN.md §5 item 9, the
  // systems-map convention for "related, but not part of the tree"). The
  // sketch itself is untouched, this is a class, so the same link on an
  // ordinary board still draws exactly as it always did, and nothing about the
  // stored data changes when a board's type does.
  const crossLinkIds = new Set(
    wbIsMap() ? (window.wbMapState?.crossLinks || []).map((l) => `${l.from_id}:${l.to_id}`) : []
  );
  //: **A link's body is canvas, as far as starting a selection goes** (INBOX
  //: 180: "I cant drag highlight to select shapes"). Every link carries a
  //: transparent 20px hit band so it can be clicked, and that band is inside
  //: a `.sketch-group`, which `wbIsEmptyCanvasTarget` reads as "something is
  //: here, this gesture belongs to it". On a board whose connectors sweep
  //: across the middle, which is where anyone starts a rubber-band drag, the
  //: marquee therefore refused to begin and the drag did nothing at all.
  //: Nothing is lost by allowing it: a link cannot be dragged by its body
  //: (its own drag handler returns immediately, a link has no path data of
  //: its own to move), and a plain click still selects it, because a gesture
  //: under the marquee's 4px threshold ends without touching the selection.
  //: This class is what the test reads; it is set here rather than at enter
  //: so a sketch reclassified by an edit cannot keep a stale one.
  //: **A class is written only when it changes** (audit 1028 B4). d3's `classed` re-sets the
  //: `class` attribute even when the token is already right, so an unchanged board of 530
  //: sketches made 1,060 DOM writes a render (two per group, counted with a MutationObserver).
  const classIfChanged = (selection, name, want) => selection.each(function(d) {
    const on = !!want(d);
    if (this.classList.contains(name) !== on) this.classList.toggle(name, on);
  });
  classIfChanged(sketchUpdate, "wb-link-sketch", (d) => {
    try {
      return String(JSON.parse(d.data)?.type || "").startsWith("link-");
    } catch {
      return false;
    }
  });

  classIfChanged(sketchUpdate, "wb-map-crosslink", (d) => {
    if (!crossLinkIds.size) return false;
    let parsed;
    try {
      parsed = JSON.parse(d.data);
    } catch {
      return false;
    }
    return crossLinkIds.has(`${parsed?.sourceId}:${parsed?.targetId}`);
  });
  return { sketchUpdate };
}

function renderWhiteboardPart4() {
  //: **A pen or highlighter stroke is repainted only when its look can have
  //: changed** (audit 1028 B3, B4): the key is its data plus what decides the
  //: ink (the board's colour and the light or dark mode), the way
  //: `wbObjectPaintKey` does for a topic. Null for everything else: a
  //: connector's path comes from the items at its ends, and a shape has a
  //: label and a rough look. 300 strokes cost 90ms a render at 4x throttle
  //: whatever had moved; a gesture that moved a stroke's drawn path and did
  //: not put it back is caught by the skip's own check of that path.
  wbBoardBgCache.pass = false; // a second render in one task re-reads the colour
  const strokeInk = `${wbBoardBg()}|${document.documentElement.dataset.mode}`;
  wbBoardBgCache.pass = true;
  queueMicrotask(() => { wbBoardBgCache.pass = false; });
  //: A shape (W30 B4) adds its id (the rough seed) and the board's rough default; a connector
  //: adds the ends it resolves to now, so a moved or resized end repaints it. Words with a
  //: placeholder (`%date%`, `%page%`, `%length%` change with the day, the frames and the line),
  //: a map's cross-links and a raw path string never skip.
  const linkEnds = new Map();
  const strokePaintKey = (d) => {
    if (typeof d.data !== "string" || !d.data.startsWith("{")) return null;
    if (!d.data.includes("link-")) {
      if (/"shape":\s*"(?:draw|highlighter)"/.test(d.data)) return `${d.data}|${strokeInk}`;
      return d.data.includes('"d"') && !d.data.includes("%") ? `${d.data}|${d.id}|${strokeInk}|${wbBoardBackground().rough}` : null;
    }
    if (d.data.includes("%") || wbIsMap()) return null;
    let parsed = null;
    try { parsed = JSON.parse(d.data); } catch (e) { return null; }
    if (!String(parsed?.type || "").startsWith("link-") || wbMapCrossLinkLook(parsed)) return null;
    const ends = wbResolveLinkEndpoints(parsed);
    linkEnds.set(d.id, ends);
    return `${d.data}|${strokeInk}|${JSON.stringify(ends)}`;
  };
  //: **Every topic's box in one walk before the connectors read them** (W30 D26). The render cleared
  //: the size cache, so each link end asked `wbMapNodeSize` for its own `querySelector` walk of the
  //: page: with 500 topics and 300 links that was 7.4 s of 12 renders at 4x CPU (about 600 ms each).
  //: The index takes one `querySelectorAll` and one batch of reads, as a drag's first frame does.
  //: A board's connectors need the same batch (W30): each one read both ends'
  //: `offsetWidth` on a DOM the strokes before it had just written, 6.6 ms for 30
  //: connectors on 500 objects. The sizes are the ones on screen now, as before.
  //: Off a map only the objects a connector ends on are measured, found through the item index
  //: (`wbItemElement`): the walk over all 500 and their reads were 2.3 ms of a 10 ms render.
  const hasLinks = wbIsMap() || (wbState.sketches || []).some((s) => typeof s.data === "string" && s.data.includes("link-"));
  if (hasLinks && wbState.sketches?.length) wbIndexMapNodeElements(!wbIsMap());
  return { linkEnds, strokePaintKey };
}

function renderWhiteboardPart5({ linkEnds, sketchUpdate, strokePaintKey }) {
  sketchUpdate.each(function(d) {
    const r1 = wbRenderPassPart1({ d, linkEnds, strokePaintKey, thisArg: this });
    if (!r1) return;
    const { strokeKey, wbRenderPassState } = r1;
    const r2 = wbRenderPassPart2({ d, strokeKey, thisArg: this, wbRenderPassState });
    if (!r2) return;
  });
  return {};
}

function renderWhiteboardPart6({ sketchSelection, sketchUpdate }) {
  sketchSelection.exit().remove();
  //: Off a map the sizes were read before the objects below were repainted, so none is kept.
  if (!wbIsMap()) wbClearMapNodeSizeCache();
  //: **A shape's z is its paint order** (found with FEAT-07). SVG paints in
  //: document order, and a new sketch was appended last whatever its z, so
  //: Bring forward on a shape wrote a number nothing read. The groups are
  //: placed in the stack order by `wbPlaceSketchBands`, into the base layer
  //: or a band between two cards (decision 43), not by d3's `sort`, whose
  //: `order` would pull every group into one parent. Then each connector
  //: that jumps hops over the lines under it (wb-phase2 step 1), in paint
  //: order. Not on a map, whose lines have no order to keep.
  const sketchGroups = new Map(sketchUpdate.nodes().map((el) => [el.__data__.id, el]));
  const stackOrder = wbStackOrder();
  const painted = wbPlaceSketchBands(sketchGroups, stackOrder);
  if (!wbIsMap()) wbApplyLineJumps(painted);

  // Render Nodes (Cards)
  const canvas = d3.select(wbInstances.layer("wb-html-layer"));
  //: One sort of the board's items serves the bands above, the cards here and the objects below (W30).
  const stackRank = new Map(stackOrder.map((e, i) => [e.key, i + 1]));
  const nodeSelection = canvas.selectAll(".wb-card.node-card")
    .data(wbState.nodes, d => d.id);
    

  //: Card resize: asked for directly ("resizing... cards"). `width`/`height`
  //: are nullable (unset means "auto", the CSS-sized default every card used
  //: before this existed); a resize sets them explicitly for the first time.
  //: Shares `resizeDrag`'s own maths (see `renderWbObjects`) rather than a
  //: second copy: the two differ only in which element/datum they close
  //: over, so it's built inline here with the same shape.
  function nodeResizeDrag(handle) {
    let rawDX = 0, rawDY = 0;
    return d3.drag()
      // The handle sits inside the card it resizes, see
      // `wbStableDragContainer`. Matters for `w`/`n`, which move x/y too.
      .container(wbStableDragContainer(".node-card"))
      .on("start", (event, d) => {
        event.sourceEvent.stopPropagation();
        rawDX = 0;
        rawDY = 0;
        d._resizeUndoBefore = WB_KIND_INFO.node.payload(d);
        d._linkedSketches = wbLinkedSketchesFor(d.id, "node");
        //: Measured once, at the press: the height the text needs.
        const card = wbInstances.query(`.node-card[data-id="${d.id}"]`);
        d._fitH = card && !wbExpandedNodes.has(d.id) ? wbCardFitHeight(card) : null;
        d._gesture = wbBeginGesture(() => wbRestoreBox("node", d, d._resizeUndoBefore));
      })
      .on("drag", (event, d) => {
        if (d._gesture?.cancelled) return;
        const transform = d3.zoomTransform(wbInstances.container());
        rawDX += event.dx / transform.k;
        rawDY += event.dy / transform.k;
        const startW = d._resizeStartW ?? (d._resizeStartW = d.width || WB_CARD_DEFAULT_SIZE.w);
        const startH = d._resizeStartH ?? (d._resizeStartH = d.height || WB_CARD_DEFAULT_SIZE.h);
        const startX = d._resizeStartX ?? (d._resizeStartX = d.x);
        const startY = d._resizeStartY ?? (d._resizeStartY = d.y);
        const box = wbResizeBox({ x: startX, y: startY, w: startW, h: startH }, handle, rawDX, rawDY,
          event.sourceEvent.shiftKey, event.sourceEvent.altKey, WB_OBJECT_MIN_SIZE);
        let width = box.w, height = box.h, x = box.x, y = box.y;
        //: Guided, never preset (INBOX 825 item 2): a neighbour's edge, width
        //: or height, the grid, or the text's own height; Alt and Shift hold them off.
        if (!event.sourceEvent.shiftKey && !event.sourceEvent.altKey) {
          ({ width, height } = wbGuidedResize("node", d, handle, { x: startX, y: startY, w: startW, h: startH }, width, height, { fit: d._fitH }));
          if (handle.includes("w")) x = startX + (startW - width);
          if (handle.includes("n")) y = startY + (startH - height);
        }
        d.width = width;
        d.height = height;
        d.x = x;
        d.y = y;
        const el = wbInstances.query(`.node-card[data-id="${d.id}"]`);
        if (el) {
          el.style.width = `${width}px`;
          el.style.height = `${height}px`;
          el.style.transform = wbItemTransform(d);
        }
        //: **The arrows and the links follow a card's resize as they follow a
        //: move** (the owner, 2026-10-26: "the side arrows dont move with it").
        //: The object's resize did this; the card's left the four arrows and
        //: every link on the old box until the release (measured: the right
        //: arrow 17px outside the box at the press, 98px inside it at +120).
        wbMapNodeSizeCache?.delete(d.id);
        if (d._linkedSketches?.length) wbUpdateLinkedSketches(d.id, d._linkedSketches);
        wbQueueSelectionBar();
      })
      .on("end", async (event, d) => {
        wbClearAlignmentGuides();
        delete d._linkedSketches;
        delete d._fitH;
        delete d._resizeStartW;
        delete d._resizeStartH;
        delete d._resizeStartX;
        delete d._resizeStartY;
        const before = d._resizeUndoBefore;
        delete d._resizeUndoBefore;
        const cancelled = wbEndGesture(d._gesture);
        delete d._gesture;
        //: Escape put it back; and a press that resized nothing (each half of
        //: the double-click that fits the text is one) is not a resize.
        if (cancelled || (before && before.width === (d.width ?? null) && before.height === (d.height ?? null))) return;
        await wbSaveNode(d);
        wbFmtState.keys?.record({ kind: "turn", deg: (d.rotation || 0) - (before?.rotation || 0) });
        if (before) wbPushUndo({ action: "move", kind: "node", id: d.id, before });
        wbScheduleRender();
      });
  }
  return { canvas, nodeResizeDrag, nodeSelection, stackRank };
}

function renderWhiteboardPart9() {
  if (typeof wbFmtState !== "undefined") wbFmtState.paintCaptions?.();

  // After the nodes, never before: an edge is drawn between two *measured*
  // boxes (`wbMapNodeSize` reads `offsetHeight`, since a map node's height is
  // its text's), so running this first would measure the previous render's
  // sizes and leave every edge one frame stale, visible as edges that lag
  // behind a node the moment its text changes length.
  //: Held while an add opens its topic (`wbAddGate.renderHold`): written right after.
  if (wbAddGate.renderHold) wbAddGate.renderHold.edges = true;
  else {
    wbRenderMapEdges();
    //: A map's boundaries and summaries, from the boxes just measured.
    wbRenderMapStructure();
  }

  // Every element above was just rebuilt, so any `.wb-selected` class set
  // before this render is gone with it, re-apply from the state that
  // actually persists (`wbSelectedItem`), not the DOM.
  wbApplySelectionHighlight();
  wbPaintLocks();
  wbPaintHidden();
  wbFmtState.isolate?.paint();
  wbFmtState.structure?.paint();
  wbPaintCommentMarks();
  wbCloseOrphanedPopovers();

  //: A frame later, not now: a fresh element has to be drawn once before it
  //: is culled, which is what gives `contain-intrinsic-size: auto` a size to
  //: remember it by (see `wbCullNow`).
  wbScheduleCull();
  return {};
}

function wbRenderPassPart1({ d, linkEnds, strokePaintKey, thisArg }) {
    const wbRenderPassState = {};
    const strokeKey = strokePaintKey(d);
    const drawn = thisArg.querySelector(".sketch-path");
    if (strokeKey && thisArg._wbStrokeKey === strokeKey && drawn?.getAttribute("d") === thisArg._wbStrokeD) return null;
    wbRenderPassState.pathData = d.data;
    let hitboxData = null;
    let shapedLine = false;
    let stroke = "var(--text-color)";
    let strokeWidth = "3";
    let strokeOpacity = 1;
    let fill = "none";
    let fillOpacity = 1;
    let dashArray = null;
    let isHighlighterStroke = false;
    wbRenderPassState.shapeData = null;
    wbRenderPassState.linkData = null;
    try {
      const parsed = JSON.parse(d.data);
      if (parsed.d) {
        wbRenderPassState.shapeData = parsed;
        wbRenderPassState.pathData = parsed.d;
        //: A hollow end (outline diamond, circle, square) stops the drawn shaft at its edge, as a link's does; the hit band keeps the whole line.
        if (wbSketchTakesCaps(parsed)) {
          const caps = wbSketchCaps(parsed);
          const trimmed = wbFmtState.inkMore?.trimShaft(parsed.d, caps.startCap, caps.endCap, (parsed.width || 3) * 4 + 6, caps, wbShaftEnd);
          if (trimmed && trimmed !== parsed.d) { hitboxData = parsed.d; wbRenderPassState.pathData = trimmed; }
        }
        // `shape` names the tool that drew it, which is what says "highlighter"
        // rather than "a stroke that happens to carry an opacity": a pen
        // stroke restyled through the context bar could have one too.
        isHighlighterStroke = parsed.shape === "highlighter";
        stroke = parsed.noStroke ? "none" : (wbDefaultInk(parsed.color) || stroke);
        // Highlighter strokes carry their own width/opacity (see the mouseup
        // handler that writes them), everything else keeps the defaults
        // above, set explicitly every render so a reused element can't keep
        // a stale highlighter width after its data changes.
        if (parsed.width) strokeWidth = String(parsed.width);
        if (parsed.opacity != null) strokeOpacity = parsed.opacity;
        // Fill/dash: asked for directly ("fill colour/transparency...
        // stroke width, style, and colour"). Absent on any sketch drawn
        // before this existed, which is exactly why these default to "no
        // fill, solid" rather than reading undefined.
        if (parsed.fill) {
          fill = parsed.fill;
          fillOpacity = parsed.fillOpacity != null ? parsed.fillOpacity : 1;
        }
        dashArray = wbDashArray(parsed.dash || "solid", parsed.width || 3, wbDashPatternOf(parsed.dashPattern));
        //: Smoothed ink is the stroke's outline, filled with its colour (whiteboard-ink-more.js).
        if (parsed.ink) {
          fill = stroke;
          fillOpacity = strokeOpacity;
          stroke = "none";
          dashArray = null;
        }
      } else if (parsed.type && parsed.type.startsWith("link-")) {
        wbRenderPassState.linkData = parsed;
        stroke = parsed.color || stroke;
        strokeWidth = String(parsed.width || 3);
        dashArray = wbDashArray(parsed.dash || "solid", parsed.width || 3, wbDashPatternOf(parsed.dashPattern));
        const look = wbMapCrossLinkLook(parsed);
        if (look) {
          //: The branch's own drawing (see `wbMapCrossLinkLook`): a ribbon is
          //: a filled outline, so it paints with fill and no stroke, and the
          //: hitbox keeps the centreline so the whole length stays a target.
          const colour = look.colour || stroke;
          wbRenderPassState.pathData = look.d;
          hitboxData = look.line;
          stroke = look.ribbon ? "none" : colour;
          strokeWidth = String(look.width);
          dashArray = null;
          if (look.ribbon) {
            fill = colour;
            fillOpacity = 1;
          }
        } else {
          const endpoints = linkEnds.has(d.id) ? linkEnds.get(d.id) : wbResolveLinkEndpoints(parsed);
          wbRenderPassState.pathData = endpoints ? wbLinkPathD(parsed.type, endpoints.source, endpoints.target, wbLinkCaps(parsed), parsed.width, parsed.bend, wbLinkShape(parsed)) : "";
          //: A connector shape (double, arrows, pipe, wire; `wbFmtState.shapeMore`): the outline round the centre
          //: line is what is drawn, the centre line stays the hit band and the label's path.
          const shaped = endpoints && parsed.shape ? wbFmtState.shapeMore?.shapedLink(parsed, endpoints) : null;
          if (shaped) {
            shapedLine = true;
            wbRenderPassState.pathData = shaped.d;
            hitboxData = shaped.centre;
            strokeWidth = String(shaped.stroke);
            dashArray = null;
            if (shaped.paint !== "outline") {
              fill = stroke;
              fillOpacity = shaped.paint === "tube" ? 0.2 : 1;
            }
          }
        }
      }
    } catch(e) {}
    d3.select(thisArg).select(".sketch-hitbox").attr("d", hitboxData ?? wbRenderPassState.pathData);
    //: The hand-drawn look (canvasdepth2): only the drawn line is roughened,
    //: so the hit band, the ports and the label keep the true shape.
    //: Rounded corners (draw.io's, `data.round`) and flow (`data.flow`): the
    //: drawn line only, like the rough look, so the hit band keeps the true
    //: shape. A flowing line with no dashes of its own gets the dashed look,
    //: since the marching is the dashes moving.
    const styled = wbRenderPassState.shapeData || wbRenderPassState.linkData;
    const plainLine = !(wbRenderPassState.linkData && wbMapCrossLinkLook(wbRenderPassState.linkData)) && !shapedLine;
    if (styled?.round && plainLine) wbRenderPassState.pathData = wbRoundedPathD(wbRenderPassState.pathData, styled.round, Boolean(wbRenderPassState.linkData));
    else if (styled?.curve && plainLine) wbRenderPassState.pathData = wbRoundedPathD.curved(wbRenderPassState.pathData, Boolean(wbRenderPassState.linkData));
    const flowing = Boolean(styled?.flow) && plainLine;
    if (flowing && !dashArray) dashArray = wbDashArray("dashed", Number(strokeWidth) || 3);
    const flowPeriod = flowing && dashArray ? dashArray.split(" ").map(Number).reduce((a, b) => a + b, 0) * (dashArray.split(" ").length % 2 ? 2 : 1) : 0;
    if (wbDrawsRough(wbRenderPassState.shapeData || wbRenderPassState.linkData, !plainLine)) wbRenderPassState.pathData = wbRoughD(wbRenderPassState.pathData, d.id);
    // A gradient or a fill style swaps the plain colour for a paint server in
    // this group's own defs (null when there is none, which also drops a stale one).
    const fillPaint = wbSyncFillDefs(thisArg, d.id, wbRenderPassState.shapeData);
    if (fillPaint) fill = fillPaint;
    d3.select(thisArg).select(".sketch-path")
      .classed("wb-flow", flowing)
      // The highlighter's multiply, re-applied every render and cleared on
      // every other kind so a reused element cannot keep it: the same reason
      // the width and opacity above are set explicitly rather than only when
      // present. Inline rather than a class because the export clones these
      // nodes into a standalone SVG.
      .style("mix-blend-mode", isHighlighterStroke ? wbHighlighterBlend() : null)
      // The flat end a marker leaves, set here rather than only on the live
      // path: the enter selection above appends every sketch with a round cap
      // and nothing updated it, so a highlighter stroke was square while it
      // was being drawn and round from the first render after mouseup
      // (measured: `getComputedStyle(...).strokeLinecap` read round on both
      // saved strokes while the pad read square).
      .attr("stroke-linecap", isHighlighterStroke ? HIGHLIGHTER_STYLE.lineCap : "round")
      .attr("stroke-linejoin", isHighlighterStroke ? HIGHLIGHTER_STYLE.lineJoin : "round")
      .attr("d", wbRenderPassState.pathData)
      .attr("stroke", stroke)
      .attr("stroke-width", strokeWidth)
      .attr("stroke-opacity", strokeOpacity)
      .attr("fill", fill)
      .attr("fill-opacity", fillOpacity)
      // `null` removes the attribute entirely (d3's own convention) rather
      // than setting `stroke-dasharray=""`, which some renderers treat as
      // "zero-length dashes" instead of "solid", a reused element from a
      // dashed sketch must not leave a stale dasharray on a solid one.
      .attr("stroke-dasharray", dashArray);
    wbSetFlowAnimation(d3.select(thisArg).select(".sketch-path").node(), flowing ? flowPeriod : 0);
    return { strokeKey, wbRenderPassState };
}

function wbRenderPassPart2({ d, strokeKey, thisArg, wbRenderPassState }) {
    //: The Format panel's opacity and shadow (decision 19), on the group so
    //: the label goes with the shape; an attribute and an inline style, both
    //: of which the export's clone keeps.
    const look = wbRenderPassState.shapeData || wbRenderPassState.linkData;
    d3.select(thisArg)
      .attr("opacity", look?.alpha != null && look.alpha < 1 ? look.alpha : null)
      .style("filter", wbShadowCss(look));
    wbSyncSketchTip(thisArg, look);
    // After the path, which the label is laid out from (decision 12).
    wbPaintShapeLabel(thisArg, wbRenderPassState.shapeData, d);
    wbFmtState.effects?.paintShape(thisArg, wbRenderPassState.shapeData, wbRenderPassState.pathData, d.id); // glass, picture fill, label shadow (whiteboard-effects.js)
    wbPaintLinkLabel(thisArg, d, wbRenderPassState.linkData);
    thisArg._wbStrokeKey = strokeKey;
    thisArg._wbStrokeD = strokeKey ? wbRenderPassState.pathData : null;
    //: The plain path, for the jump pass to go back to when its jumps no longer apply.
    thisArg._wbPlainD = strokeKey ? wbRenderPassState.pathData : null;
    return {};
}

//: Min size a resize can shrink an object to, small enough for a sticky
//: note, too small to lose an image/text box entirely off the canvas.
const WB_OBJECT_MIN_SIZE = 40;

const WB_SAVE_MANY_MAX = 5000;

//: **A folded topic's element is kept for the expand that brings it back**
//: (INBOX 424e). A collapse takes a branch out of the DOM (see the note on
//: `objectData` in `renderWbObjects` for why it is removed rather than
//: hidden), and the expand that followed built every one of those topics
//: again from nothing: measured at 4x CPU, expanding the root of a 120-topic
//: map was one 1,207ms task, `wbBuildMapNode` and the `setAttribute`s under
//: it the largest part. The elements are kept here, by id, while their topic
//: is folded away, and the expand takes each one back instead of building it.
//:
//: Only for the very datum it was built for: the node's own controls close
//: over `d`, so an element built for an object that has since been replaced
//: (the board refetched) would act on a row the board no longer holds. That
//: one is built fresh, exactly as before.
const wbMapNodePool = new Map();

// Cards and sketches each render in their own function, inlined into
// renderWhiteboard directly; objects get their own function instead, two
// genuinely different element shapes (an <img>, a contenteditable <div>)
// sharing one drag+resize+select scaffold reads better factored out than
// inlined a third time.
//: **A sticky's day is a chip** (CHAT_PLAN section 2, the board's row): the
//: first day a sticky names ("launch friday 3pm") shows as a chip on its
//: paper, read by the server in one request for the board (`POST
//: /read/dates`, the one recogniser; quoted words skipped), and a day still
//: to come is a reminder a press away, with Undo. Painted on a pause after a
//: render, from a cache keyed by the words, so a pan or a move asks nothing.
const wbStickyDates = { timer: 0, read: new Map() };

//: **A sketch's JSON parsed once per version of its data** (audit 1028 B17):
//: the link lookups walk every sketch on the board, strokes included, and
//: most of them are not links. Keyed by id and checked against the data
//: string itself, so an edit (a new string) is parsed again and nothing stale
//: is served. Only link records are kept, as the callers only read them; a
//: stroke or a bad blob is remembered as null so it is not parsed again.
const wbLinkParseCache = new Map();

function dragging(event, d) {
  if (window.currentTool === "eraser" || window.currentTool === "delete" || window.currentTool === "bucket") return;
  if (d._gesture?.cancelled) return;
  if (window.currentTool && window.currentTool.startsWith("link-")) {
    const [mx, my] = d3.pointer(event, wbInstances.layer("wb-zoom-group"));

    // A fixed source anchor stays put; a floating one re-aims at the live
    // pointer every frame: the same rectangle-intersection the render path
    // uses, not the old fixed centre-point.
    const fixedStart = wbAnchorPoint(d._linkKind || "node", d, d.linkSourceAnchor);
    const start = fixedStart || wbEdgePoint(d._linkKind || "node", d, mx, my);
    //: A cross-link between two map topics is drawn in the map's own curve
    //: while it is dragged; anything else keeps the tool the person picked
    //: (the first version of this curved every link from a text box, sticky
    //: or image on a plain board too).
    const tool = (wbIsMap() && WB_MAP_KINDS.has(d.kind)) ? wbMapCrossLinkType() : window.currentTool;
    d.linkingPath.setAttribute("d", wbLinkPathD(tool, start, { x: mx, y: my }));

    // Anchor hints follow whichever card, text box, sticky or shape the
    // pointer is over, so the drop target's own snap points are visible
    // before release.
    const hover = wbLinkCandidateAt(mx, my, d._linkKind || "node", d.id);
    if (hover) wbShowAnchorHints(hover[0], hover[1], wbNearestAnchor(hover[0], hover[1], mx, my));
    else wbShowAnchorHints(d._linkKind || "node", d, d.linkSourceAnchor);
    //: Which kind of connection the release will make, said before it is
    //: made (MINDMAP_PLAN §13c; `wbMapLinkCue`).
    const cue = wbMapLinkCue(d, hover ? hover[1] : null);
    d.linkingPath.classList.toggle("wb-link-preview-crosslink", cue === "cross-link");
  } else {
    // Pre-existing gap, not introduced this session, caught while adding
    // snap-to-grid here: event.dx/dy are raw screen pixels, the
    // link-drawing branch just above already divides by the zoom scale for
    // the same reason. Without it, a card dragged while zoomed moved faster
    // than the cursor when zoomed out and slower when zoomed in, and snap
    // would round a wrongly-scaled delta.
    const step = wbTouchSlopStep(d._gesture, event);
    if (!step) return;
    if (d._bulkOrigin === undefined) {
      d._bulkOrigin = wbDragIsBulkMove("node", d.id)
        ? wbCaptureBulkMoveOrigin(wbMultiKey("node", d.id))
        : null;
    }
    // Real bug, found live while testing click-to-select on a card: this
    // used to run in `dragStart`, unconditionally, on *every* pointerdown, 
    // including a plain click with zero movement. `.raise()` reappends the
    // node as its parent's last child (for z-order while actively
    // dragging), and doing that mid-gesture is enough to make the browser
    // never synthesize the following "click" event at all: confirmed by
    // instrumenting both the card's own click handler and the container's
    // "empty canvas" one and seeing *neither* fire, while an ordinary
    // sketch (whose own drag "start" never calls `.raise()`) selected
    // correctly the same way. Moved here, into `dragging`, which: unlike
    // `dragStart`, only ever runs after real movement has already
    // happened, so a plain click's click event is never touched.
    //: Once per gesture, not once per move (INBOX 114): `raise()` reappends
    //: the card even when it is already last, which invalidates layout on
    //: every pointer event for nothing.
    if (!d._raised) {
      d3.select(this).raise();
      d._raised = true;
    }
    const transform = d3.zoomTransform(wbInstances.container());
    d._rawX = (d._rawX ?? d.x) + step.dx / transform.k;
    d._rawY = (d._rawY ?? d.y) + step.dy / transform.k;
    // Asked for directly: Alt held during a drag temporarily releases the
    // grid lock, the same convention Figma/Illustrator use, a per-call
    // bypass rather than touching the snap toggle itself.
    const bypassSnap = event.sourceEvent?.altKey;
    //: **Snapped by how far it moved, not by where it is** (the owner:
    //: "dragging a objects doesnt stay on the mouse and goes off to the side
    //: of where my mouse was on the object when I started dragging it").
    //: Rounding the absolute position means an item that was not already on a
    //: grid line jumps up to half a cell the instant the drag begins and then
    //: stays that far from the cursor for the rest of it: the item is under
    //: your pointer when you press and beside it when you move. Rounding the
    //: *delta* keeps the grab point exactly where you took hold of it and
    //: still moves in whole grid steps, and for the ordinary case (an item
    //: that is already on the grid, because it was placed or dragged with
    //: snap on) the two are the same number.
    //: Shift keeps the move on one axis (see `wbAxisLock`).
    const lock = wbAxisLock(d._rawX - d._dragOriginX, d._rawY - d._dragOriginY, event.sourceEvent?.shiftKey);
    d.x = d._dragOriginX + (lock === "y" ? 0 : wbSnap(d._rawX - d._dragOriginX, bypassSnap));
    d.y = d._dragOriginY + (lock === "x" ? 0 : wbSnap(d._rawY - d._dragOriginY, bypassSnap));
    // Smart alignment guides: asked for directly ("draw.io and Microsoft
    // PowerPoint have... dotted alignment rule guides"). Same Alt bypass as
    // grid-snap just above: one modifier, "no snap assistance", not two.
    if (!bypassSnap) {
      const w = d.width || WB_CARD_DEFAULT_SIZE.w, h = d.height || WB_CARD_DEFAULT_SIZE.h;
      const group = wbBulkGroupBox(d, "node");
      const own = wbRotatedBounds(d.x, d.y, w, h, wbItemRotation("node", d));
      const { dx, dy, guideLines } = wbAlignmentGuides(
        wbDragExcludeKeys(d, "node"),
        group ? group.x : own.x,
        group ? group.y : own.y,
        group ? group.w : own.w,
        group ? group.h : own.h,
        wbAlignTol()
      );
      if (lock !== "y") d.x += dx;
      if (lock !== "x") d.y += dy;
      wbShowAlignmentGuides(guideLines);
    } else {
      wbClearAlignmentGuides();
    }
    d3.select(this).style("transform", wbItemTransform(d));
    wbQueueSelectionBar();
    // The rest of the selection first, so a line from this card to another
    // selected one is drawn to where that one is now (see `wbApplyBulkMove`).
    if (d._bulkOrigin) wbApplyBulkMove(d._bulkOrigin, d.x - d._dragOriginX, d.y - d._dragOriginY);
    // Update this card's own link lines directly rather than a full
    // wbScheduleRender(), see wbUpdateLinkedSketches's own comment for why
    // that was the "glitchy and slow to update" report.
    wbUpdateLinkedSketches(d.id, d._linkedSketches);
  }
}

// The Whiteboards sub-tab's own two controls. This DOMContentLoaded
// listener used to also hold the #library-subtabs switcher and the
// Documents/Media sub-tabs' refresh/search/upload wiring: none of that is
// whiteboard's own code (it switches between and wires OTHER Library
// sub-tabs), and it has moved to library.js, which is the Library's actual
// home now (ROADMAP.md §88.3 flagged this as "an accident worth fixing
// while splitting"). Only its listeners survive here, unchanged.
onDomReady(() => {
  //: "Whiteboard" says Board whatever kind was made last (INBOX 733: it
  //: opened on Mind map after a map), and the canvas is shown by the dialog's
  //: answer, never before it.
  //: The empty tab's New mind map (decision 38): the gallery on its Mind
  //: map tab. Bound here, not in navigation.js's empty-state table, because
  //: the empty state is drawn by this file, and the boot scripts are capped.
  $("library-boards-new-map")?.addEventListener("click", () => wbNewUntitledBoard("map"));
  $("wb-boards-new")?.addEventListener("click", () => wbNewUntitledBoard());
  //: Import (§5 item 17). The button opens the hidden input, the input does
  //: the work: the app's own file-picking pattern (`pickJsonFile`,
  //: `importMarkdown`), so a file arrives the same way here as everywhere
  //: else. Wired on the input's `change` rather than assigned as `onchange`
  //: inside the click handler, because a second click would then rebind it and
  //: `tests/test_frontend_handlers.py` exists to catch exactly that shape.
  //: The third way to start a map, beside New mind map and Import outline
  //: (§5 item 15). In the same row because it is the same kind of action:
  //: "start a map", from notes that already exist rather than from an empty
  //: canvas or from a file.
  $("wb-boards-generate")?.addEventListener("click", () => wbGenerateMapFromNotes());
  $("wb-boards-import")?.addEventListener("click", () => {
    $("wb-import-map-file")?.click();
  });
  $("wb-import-map-file")?.addEventListener("change", (event) => wbImportOutlineFile(event));
  //: **Import by drop** (MINDMAP_PLAN §12.2 item 10): an outline file let go
  //: anywhere on the boards landing imports as the Import button's picker
  //: would. Only a drag that carries a file is taken, so a card dragged
  //: inside the gallery keeps its own handling.
  const landing = $("wb-boards-landing");
  const carriesFile = (e) => [...(e.dataTransfer?.items || [])].some((i) => i.kind === "file");
  landing?.addEventListener("dragover", (e) => {
    if (!carriesFile(e)) return;
    e.preventDefault();
    e.dataTransfer.dropEffect = "copy";
  });
  landing?.addEventListener("drop", (e) => {
    const file = e.dataTransfer?.files?.[0];
    if (!file) return;
    e.preventDefault();
    if (!/\.(opml|xml|mm|xmind|md|markdown|txt)$/i.test(file.name)) {
      toast("Drop an outline to import it: OPML, FreeMind, XMind, Markdown or plain text.", "info");
      return;
    }
    wbImportOutlineFile({ target: { files: [file], value: "" } });
  });
});
onSurface("board", () => $("wb-back-to-boards")?.addEventListener("click", wbShowBoardsLanding));

// The Whiteboards tab has two views sharing one subtab: a boards gallery
// (the landing view) and the actual canvas, asked for directly, replacing
// two separate doors onto the whiteboard (a bare canvas tab defaulting to
// whatever board was last open, plus a picker tab) with one. Canvas init
// is lazy and idempotent (`wbInitialized` guards it), so switching between
// the two views repeatedly costs nothing after the first time.
function wbShowCanvasView() {
  surfaceBuild("board");
  $("wb-boards-landing")?.classList.add("hidden");
  const view = $("wb-canvas-view");
  //: Whiteboards and mind maps both draw here. Fade in once the board has
  //: had its first frames, as the graph does, so the shapes are not seen
  //: arriving mid-layout (owner, 2026-10-12).
  view?.classList.add("wb-entering");
  view?.classList.remove("hidden");
  setTimeout(initWhiteboard, 50);
  setTimeout(() => view?.classList.remove("wb-entering"), 250);
}

function wbShowBoardsLanding() {
  //: A document's board panel (documents-board.js) answers this by closing itself: the board list is not what that page wants.
  if (!document.dispatchEvent(new CustomEvent("wb-leave", { cancelable: true }))) return;
  wbRememberBoardView();
  // First, because the boards list lives inside the element full screen
  // pins to the viewport, see `wbLeaveFullscreen` for what that looked
  // like when it was left on.
  wbLeaveFullscreen();
  $("wb-canvas-view")?.classList.add("hidden");
  $("wb-boards-landing")?.classList.remove("hidden");
  renderLibraryBoardsGallery();
  if (typeof scheduleUndoBar === "function") scheduleUndoBar();
}

//: Whether the board still has a use for an Escape (a selection, a tool, a menu, a find bar, a gesture, presenting): a document's
//: board panel (documents-board.js) closes only on the Escape the board did not need.
wbShowBoardsLanding.wantsEscape = () => {
  if (wbSelectedItem || wbMultiSelection.size > 0 || wbPresent) return true;
  if (window.currentTool && window.currentTool !== "select") return true;
  if (wbCtxMenuEl && !wbCtxMenuEl.classList.contains("hidden")) return true;
  if (document.getElementById("wb-search-bar")?.classList.contains("hidden") === false) return true;
  return Boolean(document.querySelector(".wb-marquee, .wb-lasso"));
};

//: Leaving the canvas has to leave full screen with it.
//:
//: Reported: "if i am still in whiteboard fullscreen and press the back to
//: boards button, the ui is broken." It was: `wb-fullscreen` pins
//: `#library-view-whiteboard` to `position: fixed; inset: 0` at z-index
//: 1000, and the *boards list* lives inside that same element, so going
//: back left the list covering the entire window, over the app header, the
//: Library sub-tabs and everything else, with no visible way out because the
//: control that turns it off is on the canvas you just left.
//:
//: Called from every exit rather than only from the back button: the board
//: picker, a board card and the Library sub-tabs can all take you off the
//: canvas too, and each would have had the same bug.
function wbLeaveFullscreen() {
  document.getElementById("library-view-whiteboard")?.classList.remove("wb-fullscreen");
  const button = document.getElementById("wb-fullscreen");
  if (button) {
    button.classList.remove("is-on");
    button.title = "Full screen (Esc to leave)";
    const icon = button.querySelector("i");
    if (icon) icon.className = "ph ph-arrows-out";
  }
}

//: Everything the board just left may still have a frame or a timer in
//: flight (audit 1028 B31): a reveal of the old selection scrolled the new
//: board, a moving flag stuck on. They are cancelled and their guards reset;
//: an unsaved nudge is written out, not dropped.
function wbCancelBoardTimers() {
  const frames = [wbClampSyncFrame, wbZoomFrame, wbCullFrame, wbSelectionBarFrame, wbRenderFrame];
  for (const id of frames) if (id) cancelAnimationFrame(id);
  wbClampSyncFrame = null;
  wbZoomFrame = 0;
  wbZoomPending = null;
  wbCullFrame = 0;
  wbSelectionBarFrame = 0;
  wbRenderFrame = 0;
  wbRenderQueued = false;
  for (const id of [wbRevealTimer, wbStickyDates.timer, wbAddGate.panBarTimer, wbMarkMoving.timer]) clearTimeout(id);
  wbRevealTimer = 0;
  wbStickyDates.timer = 0;
  wbAddGate.panBarTimer = 0;
  wbMarkMoving.timer = 0;
  wbMapCache.cancelAll();
  document.getElementById("wb-canvas-view")?.classList.remove("wb-moving");
  return wbFlushNudge();
}

// Jump to the real whiteboard canvas with a specific board loaded.
async function openWhiteboardBoard(boardId, opts = null) {
  //: A board restored with the page gets here mid-bundle; its timers and Library side are later files (INBOX 1530 f, #222).
  await ensureModule("boards");
  //: Opening a board is the page board's; an embed that was live gives its globals back first (L-whiteboard-53).
  wbInstances.activate(wbInstances.page);
  wbRememberBoardView();
  //: `stay`: the caller has put `#library-view-whiteboard` where the board is wanted (a document's board panel, documents-board.js).
  if (!opts?.stay) {
    openWhiteboardBoard.at = performance.now(); // read by boards-gallery.js `show`: its landing must not hide this board
    switchTab("library");
    //: Not pressed when it is already the chosen sub-tab: that press draws the boards list on a promise, which landed after
    //: `wbShowCanvasView` below and hid the board just opened (a second open from a board, seen in wbtrash660.js).
    const sub = document.querySelector('#library-subtabs button[data-target="library-view-whiteboard"]');
    if (!sub?.classList.contains("active")) sub?.click();
  }
  wbShowCanvasView();
  const nudgeSaved = wbCancelBoardTimers();
  wbLinkParseCache.clear(); // the next board's sketches are other ids
  //: **What the last board's renders left behind is dropped here** (audit 1028 B39:
  //: render state lived at module level with no reset). A frame queued for the old
  //: board is called off, and the element, size, colour and overview caches are
  //: emptied, so nothing measured on one board answers for the next.
  if (wbRenderFrame) cancelAnimationFrame(wbRenderFrame);
  wbRenderFrame = 0;
  wbRenderQueued = false;
  wbItemElCache.clear();
  wbItemElIndex.count = -1;
  wbClearMapNodeSizeCache();
  Object.assign(wbBoardBgCache, { sig: "", pass: false });
  wbNavState.stale = true;
  await new Promise((resolve) => setTimeout(resolve, 60));
  await nudgeSaved;
  window.currentBoardId = boardId ?? null;
  wbUpdateUndoRedoButtons();
  // Anything a previous board's selection drag left behind goes now. The
  // rectangle lives in `#wb-zoom-group`, which the render joins by data and
  // never empties, so without this a stray one followed you from board to
  // board and read as "a permanent selection box on my mindmap".
  wbClearSelectionOverlays();
  await fetchWhiteboardState();
  wbScheduleRender();
  await wbMigrateBackground();
  wbApplyBackground();
  //: Linked library copies whose source changed since the board was last open are brought up to date (library-more.js).
  wbFmtState.libraryMore?.copies.refresh();
  //: Bound frames (L-whiteboard-12): a card whose note changed elsewhere moves to its column.
  if (boardId != null && (wbState.objects || []).some((o) => o.kind === "frame" && o.data?.binds)) {
    apiJson(`/whiteboard/boards/${boardId}/binds/sync`, { method: "POST" }).then((got) => got?.moved?.length && fetchWhiteboardState().then(wbScheduleRender))
      .catch(() => toast("The bound frames could not check their cards; they are checked again when the board opens.", "info"));
  }
  renderWbGestureHints();
  //: Rendered now rather than on the next frame, because the framing below
  //: measures the nodes it is about to fit (a map node is `height: auto`, so
  //: its real size only exists once it is in the document).
  if (wbIsMap()) renderWhiteboardNow();
  wbRestoreOrFrameBoard(boardId ?? null, Boolean(opts?.restore));
  //: **A board is a place, so opening one is a navigation.** Asked as part of
  //: "is everythign wired to the nav history and universal undo/redo": it was
  //: not. `switchTab("library")` above records "library", and then opening
  //: board after board recorded nothing at all, so Back from the fourth board
  //: you looked at left the Library entirely rather than returning to the
  //: third. Documents, graph focus and chat conversations all already record
  //: their own identity this way (`doc:{id}`, `focus:{id}`, `conv:{id}`); this
  //: is the same key for the same reason.
  if (typeof recordTabVisit === "function" && !opts?.stay) {
    //: `mapBoardById` (note-cards.js) is the one board index every surface shares.
    const boardTitle = boardId ? mapBoardById(boardId)?.title : "";
    recordTabVisit("library", boardId ? `board:${boardId}` : "library-view-whiteboard", boardTitle || "");
  }
}

//: Where "concept maps are unlearnable" is actually answered.
//:
//: The map creates well, a root card, selected, and a toast naming Tab and
//: Enter. Then the toast goes, and the board says nothing at all about the
//: three gestures that *are* the feature. Everything else here is discoverable
//: by pointing at it; these are keys, and a key you were told about once is a
//: key you do not have.
//:
//: Two rules, both from the capture box's own hint: teach at the moment it
//: applies, and never nag. So it shows while the board is still small enough
//: to be starting (a map you have built out has taught you these already), and
//: dismissing it is permanent.
const WB_GESTURES_DISMISSED = "wbGesturesDismissed";
//: Up to this many cards still counts as "just started". Four is a root and
//: three branches: by then you have either used Tab or you are doing
//: something else with the board.
const WB_GESTURE_CARD_LIMIT = 4;

//: **Only while a card is selected, and never on a mind map** (the map UX
//: remainder, OPEN.md: "the keyboard hint strip sits over the canvas across
//: the bottom and covers content"). Measured before: on a map it counted
//: note cards, of which a map has none, so it stood over the bottom of every
//: new map (it said "the selected card" with nothing selected) until someone
//: found its x. Two things now teach the same keys at the moment they apply:
//: a selected topic's ring prints "Tab adds a child, Enter one beside, C
//: folds, Delete removes", and the rail's ? lists every key. So on a map the
//: strip is the third copy and goes; on a board it shows only while exactly
//: one note card is selected, which is the only time Tab and Enter do
//: anything, and never over the card it is about.
//: Read from storage once: this runs on every selection change.
let wbGesturesDismissed = null;

function renderWbGestureHints() {
  const strip = document.getElementById("wb-gestures");
  if (!strip) return;
  if (wbGesturesDismissed === null) {
    try {
      wbGesturesDismissed = prefs.get(WB_GESTURES_DISMISSED, null) === "1";
    } catch {
      //: A browser with storage blocked shows the hint every time, which is the
      //: safe direction to fail in: an extra reminder beats a silent feature.
      wbGesturesDismissed = false;
    }
  }
  const cards = (wbState && wbState.nodes ? wbState.nodes.length : 0);
  const card = !wbIsMap() && wbMultiSelection.size === 0 && wbSelectedItem?.kind === "node"
    ? wbInstances.query(`.node-card[data-id="${wbSelectedItem.id}"]`)
    : null;
  const wanted = Boolean(card) && !wbGesturesDismissed && cards <= WB_GESTURE_CARD_LIMIT;
  strip.classList.toggle("hidden", !wanted);
  if (!wanted) return;
  const a = strip.getBoundingClientRect();
  const b = card.getBoundingClientRect();
  const over = a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top;
  if (over) strip.classList.add("hidden");
}
window.renderWbGestureHints = renderWbGestureHints;

onSurface("board", () => {
  document.getElementById("wb-gestures-dismiss")?.addEventListener("click", () => {
    try {
      prefs.set(WB_GESTURES_DISMISSED, "1");
    } catch {
      /* nothing to persist to, hiding it for this session is still correct */
    }
    wbGesturesDismissed = true;
    document.getElementById("wb-gestures")?.classList.add("hidden");
  });
});

/** Full screen for the board, asked for directly ("the whiteboard
 *  definately needs a fullscreen mode because it feels too squished").
 *
 *  Measured before building: the canvas is 1376x676 inside a 1440x900
 *  window, so a quarter of the height is the app header, the Library
 *  sub-tab bar and the status bar. None of those help while drawing.
 *
 *  The class goes on `#library-view-whiteboard`, not on `#wb-canvas-view`.
 *  That looks like the wrong element and is not: `#wb-canvas-view` is a
 *  wrapper whose children are all absolutely positioned, so it measures
 *  **0px tall**: giving it `position: fixed; inset: 0` would size it, but
 *  the board would then be sized by a parent that had not been, which is
 *  the shape of bug this file already has a comment about further down.
 *  `#library-view-whiteboard` is the element that actually carries the
 *  board's height today, so it is the one to promote.
 *
 *  Escape leaves, matching every other full-screen surface in the app.
 */
function toggleWhiteboardFullscreen(force) {
  const host = document.getElementById("library-view-whiteboard");
  if (!host) return;
  // Only a real boolean forces a state; anything else (notably a DOM event
  // arriving from a listener registered by reference) means "toggle". Belt
  // and braces with the arrow at the call site, this one is what makes the
  // function safe to pass around at all.
  const on =
    typeof force === "boolean" ? force : !host.classList.contains("wb-fullscreen");
  host.classList.toggle("wb-fullscreen", on);
  const button = document.getElementById("wb-fullscreen");
  if (button) {
    button.classList.toggle("is-on", on);
    button.title = on ? "Leave full screen (Esc)" : "Full screen (Esc to leave)";
    const icon = button.querySelector("i");
    if (icon) icon.className = on ? "ph ph-arrows-in" : "ph ph-arrows-out";
  }
  // d3's zoom reads the container's size when it clamps a pan, and the
  // floating panels are positioned against it, neither notices a class
  // change on an ancestor on its own.
  window.dispatchEvent(new Event("resize"));
}

// Escape leaves full screen. Capture phase and a check that we are actually
// in it, so this never swallows an Escape meant for a dialog opened *over*
// the board (the properties panel's own inputs, a confirm), those are the
// common case and closing the whole board instead would be maddening.
document.addEventListener("keydown", (event) => {
  if (event.key !== "Escape") return;
  const host = document.getElementById("library-view-whiteboard");
  if (!host || !host.classList.contains("wb-fullscreen")) return;
  //: A document's board panel is the board's own window, so its overlay is not a dialog over the board.
  if (document.querySelector(".modal-overlay:not(.hidden):not(.doc-board-overlay), .lightbox")) return;
  toggleWhiteboardFullscreen(false);
});

// whiteboard-present.js: whiteboard-present.js: presenting a board's frames: the slide walk, the laser po (moved out, L286).

let wbPresent = null;


//: The gestures that are one Undo step each, read off what they changed
//: (`wbRecordGesture`). Wrapped by name so every caller, the keys, the ring,
//: the menus, gets the recorded one. A gesture inside another runs plain.
//: `wbMapTransplant` keeps its own entry (it knows where a drag began), so
//: what it calls is not recorded twice.
const WB_RECORDED = [
  "wbMapSetTheme", "wbMapClearEveryTopic", "wbMapSetNumbered", "wbMapExpandAll", "wbMapFoldToLevel", "wbMapAddChild",
  "wbMapAddRootAt", "wbMapAddReference", "wbMapDuplicateTopic", "wbMapClearToOneTopic",
  "wbMapToggleCollapse", "wbMapCopyBranch", "wbMapRemoveKeepingBranch", "wbMapSever",
  "wbMapReverseCrossLink", "wbMapCrossLinkToBranch", "wbMapCutCrossLink", "wbMapReverseEdge",
  "wbMapSetLayout", "wbMapInsertBetween", "wbMapOutdent", "wbMapMoveAmongSiblings", "wbMapSortChildren",
  "wbMapTidy", "wbGroupSelection", "wbUngroupSelection",
  "wbPasteCopiedStyle", "wbMapUseLookForLevel", "wbArrangeMindMap", "wbMindMapAddCard", "wbBucketFillSketch", "wbFitToText",
];
for (const name of WB_RECORDED) {
  if (wbRecordedNames.has(name)) continue; //: Already bound through `wbRecorded` in its own file.
  const plain = window[name];
  //: `Object.assign` carries a gesture's helper properties (`wbMapFoldToLevel.open`, `.sync`) across.
  if (typeof plain === "function") window[name] = Object.assign((...args) => wbRecordGesture(plain, args), plain);
}
if (typeof window.wbMapTransplant === "function" && !window.wbMapTransplant.depthOnly) {
  window.wbMapTransplant = wbRecordedDepth(window.wbMapTransplant);
}

// ---- from selection.js (search-boot-1005): pickNotesDialog, addBoardToNote ----
// Moved whole. Every use is in this file, so it is not needed before this file loads.

//: **Several notes at once**, which `pickLibraryItemDialog` deliberately
//: cannot do: "make a map of these notes" is a list you assemble, so the rows
//: are the Attach picker's (`notePickerRow`: tile, name over its facts, a
//: check ring) and the dialog closes on its one filled button. The ticks live
//: in `chosen`, not the DOM, so a note stays chosen when a search hides its
//: row. Resolves with `{id, label}`s in the order they were ticked, or null
//: when dismissed; the button stays off until one row is on.
function pickNotesDialog(message, { confirmLabel = "Continue", limit = 40 } = {}) {
  return new Promise((resolve) => {
    const list = document.createElement("ul");
    list.className = "note-picker-list entry-pick-list";
    list.setAttribute("aria-label", "Your notes");
    const shell = pickerDialog({ title: message, placeholder: "Search your notes…", searchLabel: message, list });
    const chosen = new Map();
    const count = document.createElement("span");
    count.className = "muted";
    const confirm = smallButton(confirmLabel, confirmLabel, () => {
      if (chosen.size) shell.close([...chosen.entries()].map(([id, label]) => ({ id, label })));
    }, false);
    confirm.classList.add("accent");
    const cancel = smallButton("Cancel", "Cancel", () => shell.close(null));
    const foot = document.createElement("div");
    foot.className = "row space-dialog-actions";
    foot.append(count, cancel, confirm);

    const refreshCount = () => {
      count.textContent = chosen.size
        ? `${nounCount(chosen.size, "note")} chosen${chosen.size >= limit ? ` (the most is ${limit})` : ""}`
        : "Pick the notes to build from.";
      confirm.disabled = chosen.size === 0;
    };
    const shape = {
      label: (row) => noteLabel(row, 200),
      icon: () => "ph:note",
      meta: notePickerShape("notes").meta,
      isOn: (row) => chosen.has(row.id),
      add: (row) => {
        if (chosen.size >= limit) return false;
        chosen.set(row.id, noteLabel(row, 70));
      },
      remove: (row) => chosen.delete(row.id),
      full: `That is the most this can use at once: ${limit} notes.`,
    };
    const paint = () => {
      const term = shell.search.value.trim();
      const rows = (typeof allEntries !== "undefined" ? allEntries : [])
        .filter((entry) => !entry.is_draft && !entry.is_deleted && !entry.is_board && !entry.is_private)
        .filter((entry) => !term || noteLabel(entry, 200).toLowerCase().includes(term.toLowerCase()))
        .slice(0, 60);
      if (!rows.length) {
        const empty = pickerEmpty("notes", term, "ph:note", LIBRARY_PICK_SOURCES[0].hint);
        return pickerListState(list, empty.text, empty);
      }
      list.replaceChildren(
        ...rows.map((row) => {
          const li = notePickerRow(shape, row);
          li.classList.add("entry-pick-check");
          li.querySelector(".note-picker-box").addEventListener("change", refreshCount);
          return li;
        })
      );
      notePickerRoving(list, 0);
    };
    //: The keys: Down from the field enters the list, Up and Down walk it
    //: (Up from the first row goes back), Space ticks, Enter confirms.
    shell.search.addEventListener("keydown", (event) => {
      if (event.key !== "ArrowDown") return;
      event.preventDefault();
      list.querySelector(".note-picker-box")?.focus();
    });
    list.addEventListener("keydown", (event) => {
      const boxes = [...list.querySelectorAll(".note-picker-box")];
      const at = boxes.indexOf(document.activeElement);
      if (at < 0) return;
      if (event.key === "Enter") {
        event.preventDefault();
        return confirm.click();
      }
      const to = { ArrowDown: at + 1, ArrowUp: at - 1, Home: 0, End: boxes.length - 1 }[event.key];
      if (to === undefined) return;
      event.preventDefault();
      if (to < 0) return shell.search.focus();
      notePickerRoving(list, Math.min(to, boxes.length - 1))[Math.min(to, boxes.length - 1)].focus();
    });
    shell.search.addEventListener("input", paint);
    paint();
    refreshCount();
    shell.open(resolve, { foot });
  });
}

//: **The board's own way into a note** (INBOX 309), through
//: `appendSelectionToNote` rather than a second write path (one undo). The
//: index is invalidated first: a board made in the last eight seconds would
//: otherwise paint as a tombstone (`loadMapBoardIndex`'s `force`).
async function addBoardToNote(board) {
  if (!board || board.id == null) {
    toast("The default board has no name to put in a note. Make a board first.");
    return;
  }
  const isMap = board.type !== "board";
  await appendSelectionToNote(boardEmbedMarkdown(board), {
    jump: false,
    what: isMap ? "that map" : "that board",
    message: `Add \u201c${board.title || (isMap ? "this map" : "this board")}\u201d to which note?`,
  });
  if (typeof loadMapBoardIndex === "function") loadMapBoardIndex(true);
}

// `backdropIsDark` is about what the stroke composites *against*, which is
// not the same question as which theme is on. The pad's strokes land in their
// own transparent canvas stacked over a separate paper canvas, so the
// backdrop a canvas blend sees is the other strokes and never the paper: the
// pad passes false in both themes. The board's paths blend against the board
// itself, so it passes the resolved mode.
function highlighterBlend(backdropIsDark) {
  return backdropIsDark ? HIGHLIGHTER_STYLE.blendOnDark : HIGHLIGHTER_STYLE.blendOnLight;
}
