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

//: d3 listens for fingers only where an element has `ontouchstart` or a touch screen was counted as it bound: one plugged in
//: later, or a remote session's, could not pinch or drag here (L-world-class-1018).
Element.prototype.ontouchstart ??= null;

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
//: A tool that owns the drag, so no item takes it: a brush draws, the lasso loops, the hand moves the view (audit b2).
const wbToolTakesDrag = () => WB_BRUSH_TOOLS.has(window.currentTool) || window.currentTool === "lasso" || window.currentTool === "pan";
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
  //: The companion holds still from the press, not the first frame (avatars.js, `nameMarkBuddyBoardMoves`). No semicolon in the
  //: chain: tests/test_wb_instances.py reads it to the first one, to check an embed's copy carries every listener.
  .on("start.companionstill", () => { if (charactersLoaded) window.nameMarkBuddyBoardMoves?.() })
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
  //: The companion's board mark ends with the gesture, not a timer from its last frame (avatars-travel.js, L-mindmap-35).
  if (charactersLoaded) window.nameMarkBuddyBoardMoves?.(true);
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
//: So is a board change still on this tab (the outbox, L-general-6552).
window.addEventListener("beforeunload", (event) => ((wbGesture?.move && !wbGesture.cancelled) || window.wbInstances?.outbox.size) && event.preventDefault());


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
    //: Its box as the next frame lays it out, not a layout forced now (L-mindmap-49: 11ms of a 200-topic
    //: pick-up at 4x); until then nothing is over it.
    wbTrash.rect = { left: Infinity, right: -Infinity, top: Infinity, bottom: -Infinity };
    new IntersectionObserver(([entry], io) => { io.disconnect(); if (wbTrash.rect) wbTrash.rect = entry.boundingClientRect; }).observe(el);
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
window.addEventListener("pointercancel", () => { if (!wbTrash.el) return; if (!wbTrash.drop) wbTrashHide(); }, true);
//: Any drag whose end returns before its own `wbTrashTake` and
//: `wbEndGesture` would leave the target up and the move live until the next
//: drag (INBOX 1405), so after every release, once the drags' own end
//: handlers have run, a move still carried is let go and the target hidden.
window.addEventListener("pointerup", () => setTimeout(() => {
  if (wbGesture?.move) wbGesture = null;
  //: Until a drag has made the target there is nothing to hide, and a press while the board loads comes before the file that hides it.
  if (wbTrash.el) wbTrashHide();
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


//: The pieces of one render, by job. Properties of the function so they add no names to the shared scope.
renderWhiteboard.parts = {};
//: **A large board or map opens in steps** (L-whiteboard-2131: one 620ms task at 4x on 250 topics).
//: While `collect` is set, a render's later steps (measure, lines, chrome) are held instead of
//: run; a render arriving in a wait runs them first, so none is lost. The canvas is hidden
//: (still laid out, so it measures) until what is on screen is whole.
//: **Past `above` items the building is split too** (L-whiteboard-180), `size` items a task, the
//: ones in the window first: a board is shown once its window is drawn and builds the rest behind
//: it; a map waits for every topic (no frame shows topics without their lines). Items not built
//: yet are `held` out of every render, and the first press, key or wheel builds them (`finish`)
//: before anything reads the board.
renderWhiteboard.parts.phases = {
  collect: false,
  pending: [],
  from: 80,
  above: 150,
  size: 40,
  held: null,
  //: Frames and uncovers a board still hidden; null once it has.
  show: null,
  opening: null,
  //: A board is on its way to `open`: a scheduled draw before it drew all of it in one task, then `open` drew it again.
  coming: null,
  drawn(kind, list) {
    return this.held ? list.filter((item) => !this.held.has(`${kind}:${item.id}`)) : list;
  },
  step(run) {
    if (this.collect) this.pending.push(run);
    else run();
  },
  rest() {
    if (!this.collect) while (this.pending.length) this.pending.shift()();
  },
  //: **A big open holds the cull** (`wbCullHeld`, as an animated fit does): until the camera is its last one
  //: (242 topics hidden and shown again: a 90ms pass at 4x) and, on a board, until what it built has been painted
  //: once: a card never drawn has no size to be remembered by (`contain-intrinsic-size: auto`), and one hidden
  //: first measured 44px for its connectors.
  release(mine) {
    if (mine && wbCullHeld === mine) wbCullHeld = 0;
  },
  //: Another board is on its way, or this one is being opened again.
  drop() {
    this.release(this.opening);
    this.opening = this.held = this.show = null;
    this.pending.length = 0; // the last open's steps, if it was still opening: the next draw replaces what they were for
  },
  finish() {
    if (!this.held) return this.rest(); // a big map may still owe lines
    this.held = null;
    renderWhiteboardNow();
    this.show?.();
    if (!wbIsMap()) this.settle();
  },
  async settle() {
    const mine = this.opening;
    await this.painted();
    if (this.opening !== mine || this.held) return;
    this.release(mine);
    wbScheduleCull();
  },
  //: The items with no element yet, as `kind:id`: those in the window, and the others.
  plan() {
    const box = wbInstances.container();
    const t = d3.zoomTransform(box);
    const [x0, y0] = t.invert([0, 0]);
    const [x1, y1] = t.invert([box.clientWidth, box.clientHeight]);
    const near = [], far = [];
    for (const [kind, list] of Object.entries(WB_LIST_BY_KIND)) {
      for (const item of wbState[list] || []) {
        if (wbItemElement(kind, item.id)) continue;
        const b = wbItemBBox(kind, item); // null for a connector, which goes first: either end may be in the window
        (!b || (b.maxX >= x0 && b.minX <= x1 && b.maxY >= y0 && b.minY <= y1) ? near : far).push(`${kind}:${item.id}`);
      }
    }
    return { near, far };
  },
  //: A frame is painted between two slices, so each one's styles are worked out in its own.
  painted() {
    return new Promise((done) => {
      const hidden = setTimeout(done, 100); // no frame comes in a tab nobody is looking at
      afterFrames(() => {
        clearTimeout(hidden);
        setTimeout(done, 0);
      }, 1);
    });
  },
  async slices(mine) {
    const { near, far } = this.plan();
    const order = near.concat(far);
    const held = (this.held = new Set(order));
    const map = wbIsMap();
    wbCullHeld = mine;
    for (let at = 0; this.held === held && at < order.length; at += this.size) {
      for (const key of order.slice(at, at + this.size)) held.delete(key);
      this.collect = map; // a map's measure and lines are for the whole of it, drawn once at the end
      try {
        renderWhiteboardNow();
      } finally {
        this.collect = false;
      }
      if (map) this.pending.length = 0;
      if (at + this.size >= near.length) this.show?.();
      await this.painted();
      if (this.opening !== mine) return;
      if (!wbInstances.container().clientWidth) this.finish(); // left behind: there is no window to draw first
    }
    if (this.held !== held) return; // `finish` settled it
    this.held = null;
    if (!map) this.settle();
  },
  //: Draws the board `fetchWhiteboardState` just read. `frame` places the camera and `shown` hears that the board
  //: is uncovered. Answers "framed" when `frame` has been used, "gone" when another open took over.
  async open(frame, shown) {
    this.coming = null;
    this.drop();
    const mine = (this.opening = {});
    const box = wbInstances.container();
    box.classList.remove("wb-drawing"); // a slower open this one replaced
    const items = Object.values(WB_LIST_BY_KIND).reduce((n, list) => n + (wbState[list] || []).length, 0);
    const big = items > this.above;
    if (!big && (wbState.objects || []).length < this.from) return void renderWhiteboardNow();
    //: Hidden by a class (opacity and a cover), never `visibility`: that is inherited, so dropping it restyled every
    //: element on the board a second time.
    box.classList.add("wb-drawing");
    const staged = big && !wbIsMap();
    try {
      if (staged) {
        frame(); // the camera first, so the window is known; again with the drawn sizes, as the board is uncovered
        this.show = () => {
          this.show = null;
          frame();
          box.classList.remove("wb-drawing");
          //: The opening line goes with the cover (`fetchWhiteboardState.opening` put both there).
          const view = $("wb-canvas-view");
          view.classList.remove("wb-opening");
          view.querySelector(":scope > .wb-opening-line")?.remove();
          shown?.();
        };
      }
      if (big) await this.slices(mine);
      if (this.opening !== mine) return "gone";
      if (staged) return "framed";
      this.collect = true;
      try {
        renderWhiteboardNow();
      } finally {
        this.collect = false;
      }
      for (let step = 0; this.pending.length; step += 1) {
        await new Promise((resolve) => setTimeout(resolve, 0));
        this.pending.shift()?.();
        //: A big map's lines, from the boxes the first step measured, a slice a task; the next step finds them drawn.
        while (big && step === 0 && this.pending.length && wbRenderMapEdges({ most: this.size })) await this.painted();
      }
      await new Promise((resolve) => setTimeout(resolve, 0));
    } finally {
      if (this.opening === mine) box.classList.remove("wb-drawing");
      if (!staged) this.release(mine); // a map's framing, next, culls
    }
    return this.opening === mine ? undefined : "gone";
  },
};
//: Capture, so the board is whole before any handler reads it: selection, undo, export, search, present, keys,
//: and the thumbnail drawn when the page is hidden.
for (const type of ["pointerdown", "keydown", "click", "contextmenu", "wheel", "dragenter", "beforeprint", "visibilitychange"]) {
  window.addEventListener(type, () => renderWhiteboard.parts.phases.finish(), { capture: true, passive: true });
}

//: Card resize: asked for directly ("resizing... cards"). `width`/`height`
//: are nullable (unset means "auto", the CSS-sized default every card used
//: before this existed); a resize sets them explicitly for the first time.
//: Shares `resizeDrag`'s own maths (see `renderWbObjects`) rather than a
//: second copy: the two differ only in which element/datum they close
//: over, so it's built inline here with the same shape.
renderWhiteboard.parts.nodeResizeDrag = function nodeResizeDrag(handle) {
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
      const box = wbResizeBox({ x: startX, y: startY, w: startW, h: startH, turn: d.rotation || 0 }, handle, rawDX, rawDY,
        event.sourceEvent.shiftKey, event.sourceEvent.altKey, WB_OBJECT_MIN_SIZE);
      let width = box.w, height = box.h, x = box.x, y = box.y;
      //: Guided, never preset (INBOX 825 item 2): a neighbour's edge, width
      //: or height, the grid, or the text's own height; Alt, Shift and a turned card hold them off.
      if (!d.rotation && !event.sourceEvent.shiftKey && !event.sourceEvent.altKey) {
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
};

//: Rotation: asked for directly, more than once ("rotations", "anchor
//: points, rotations, resizing, cropping"). A single handle above the
//: item's own top-centre, the same convention every drawing app uses;
//: `getBoundingClientRect()`'s centre stays correct even mid-rotation
//: (an axis-aligned box's centre coincides with the true rotation centre
//: regardless of how far the box itself has turned), so this needs no
//: zoom/pan math the way position drags do, only the *angle* to the
//: cursor matters, and angle is unaffected by uniform scale/pan.
renderWhiteboard.parts.nodeRotateDrag = function nodeRotateDrag() {
  return d3.drag()
    .on("start", (event, d) => {
      event.sourceEvent.stopPropagation();
      d._rotateUndoBefore = WB_KIND_INFO.node.payload(d);
      //: The links touching it, found once: a turn moves their endpoints
      //: as much as a move does, and without this they stayed where the
      //: unturned box had them until the next move (INBOX 647).
      d._linkedSketches = wbLinkedSketchesFor(d.id, "node");
      d._gesture = wbBeginGesture(() => wbRestoreBox("node", d, d._rotateUndoBefore));
    })
    .on("drag", (event, d) => {
      if (d._gesture?.cancelled) return;
      const el = wbInstances.query(`.node-card[data-id="${d.id}"]`);
      if (!el) return;
      const rect = el.getBoundingClientRect();
      d.rotation = wbAngleFromCenterDeg(
        rect.left + rect.width / 2, rect.top + rect.height / 2,
        event.sourceEvent.clientX, event.sourceEvent.clientY,
        event.sourceEvent.shiftKey
      );
      el.style.transform = wbItemTransform(d);
      if (d._linkedSketches?.length) wbUpdateLinkedSketches(d.id, d._linkedSketches);
      wbQueueSelectionBar();
    })
    .on("end", async (event, d) => {
      const before = d._rotateUndoBefore;
      delete d._rotateUndoBefore;
      delete d._linkedSketches;
      const cancelled = wbEndGesture(d._gesture);
      delete d._gesture;
      //: A press that turned nothing (each half of a double-click is one)
      //: saves nothing and leaves no undo step to press through.
      if (cancelled || (before && (before.rotation || 0) === (d.rotation || 0))) return;
      await wbSaveNode(d);
      if (before) wbPushUndo({ action: "move", kind: "node", id: d.id, before });
    });
};

//: A card's own drag; the filter keeps every drawing tool out of its way.
renderWhiteboard.parts.wbNodeDrag = function wbNodeDrag() {
  return d3.drag()
    .clickDistance(WB_CLICK_SLOP)
    // Reported directly: drawing over a note "just moves the note
    // instead" of drawing on it. Cards sit in `#wb-html-layer`, a sibling
    // painted on top of `#wb-svg-layer`, a pointerdown that lands on a
    // card never reaches the SVG layer's own draw listener at all, and
    // this drag (bound directly to the card) intercepted it first
    // regardless of which tool was active. Filtering it out here, rather
    // than only inside the start/drag handlers below, stops d3 from
    // capturing the gesture in the first place, so the same pointerdown
    // is free to bubble to `containerEl`'s brush listener instead.
    // A resize handle (below) owns its own drag, same reasoning as
    // `objDrag`'s own filter, and a real bug this filter's absence caused:
    // without the exclusion, this card-level drag also engaged for the
    // exact same pointerdown, and whichever one's gesture-tracking the
    // browser resolved first silently won, so a resize handle drag never
    // visibly resized anything.
    // `currentTool !== "lasso"`: reported directly ("the lasso tool
    // doesn't work properly"), a lasso loop is meant to start from
    // anywhere, including right at a card's own edge, but this filter
    // (unlike the lasso's own pointerdown listener) never excluded the
    // lasso tool the way it already excludes the brush tools, so a lasso
    // gesture begun on top of a card silently moved the card instead of
    // ever reaching the lasso's own draw logic.
    // `.wb-card-more`: the Show more/less toggle added below, without this
    // exclusion its pointerdown started a card drag the same way a resize
    // handle's did before it was excluded (see that comment above), so the
    // click never registered and the toggle silently did nothing.
    .filter((event) => !wbIsSecondTouch(event) && !wbToolTakesDrag() && !event.ctrlKey && !event.button && !event.target.closest(".wb-resize-handle, .wb-rotate-handle, .wb-card-more, .wb-card-open, .att-chip"))
    .on("start", dragStart)
    .on("drag", dragging)
    .on("end", dragEndNode);
};

// Reported directly: "when I attach notes to a whiteboard I want to see
// the WHOLE note, not a cut-off version". This used to hard-truncate to
// 100 plain-text characters with no way back to the rest, worse than the
// Notes list's own long-note handling, which this now matches: render the
// full note through the app's real markdown renderer (not textContent: 
// a note can have headings, code, links), clamp it only past a height cap,
// and give it the same "Show more"/"Show less" control and wording as
// `.entry-more`, keyed by this whiteboard node's id in `wbExpandedNodes`
// (not the note's own id: the same note can sit on the board twice).
//: A card that is showing its whole note sizes to the note, with the stored
//: height kept as a floor so collapsing puts the box back exactly where the
//: person left it and an expanded card never becomes *smaller* than the one
//: they sized by hand. `height: ""` rather than `auto` so the element falls
//: back to the stylesheet's own rule rather than to a second hard value.
renderWhiteboard.parts.wbCardExpandHeight = function wbCardExpandHeight(el, d) {
  if (!el) return;
  const stored = d.height ? `${d.height}px` : "";
  if (wbExpandedNodes.has(d.id)) {
    el.style.height = "";
    el.style.minHeight = stored;
  } else {
    el.style.height = stored;
    el.style.minHeight = "";
  }
};

//: **A note on a board says so, and opens** (L-whiteboard-127): the note's icon as a link-looking button.
//: Pressed or reached by Enter it opens the note with a way back; the drag filter in `wbNodeDrag` leaves it be.
renderWhiteboard.parts.wbCardOpen = function wbCardOpen(card, d) {
  card.append("button")
    .attr("type", "button")
    .attr("class", "ghost small icon-button wb-card-open")
    .attr("title", "Open the note")
    .attr("aria-label", "Open the note")
    .each(function () { setLabel(this, "ph:note"); })
    .on("click", (event) => { event.stopPropagation(); wbMapOpenReference.card(d.id); });
};

//: A new card's note, drawn through the markdown renderer with its Show more control.
renderWhiteboard.parts.wbBuildCard = function wbBuildCard(d, entriesById) {
  const card = d3.select(this);
  renderWhiteboard.parts.wbCardOpen.call(this, card, d);
  const entry = entriesById.get(String(d.entry_id));
  this.dataset.note = String(d.entry_id);
  this.dataset.private = String(Boolean(entry?.is_private));
  if (!entry) {
    // **"Loading…" with nothing loading.** `entriesById` is built from
    // `allEntries`, the app's in-memory note list, so a card whose note
    // was created *after* the last `loadEntries()` said "Loading…"
    // forever, because nothing here ever fetched it. Every path that
    // creates a note and immediately places it now refreshes that list
    // first (`wbMindMapAddCard`), which is the real
    // fix; this branch is the honest fallback for the case that remains:
    // a card pointing at a note that has actually been deleted.
    card.append("div").attr("class", "wb-card-content muted").node().textContent =
      d.note?.content || "This note is no longer here"; // a card waiting with its note reads the note's words (L-whiteboard-118)
    return;
  }
  // A sketch's actual content is a file attachment, not text, never
  // reflected here before (§89 item 10): thumb_attachment_id/thumb_url
  // covers that, entry.attachments covers a note with a real attached
  // image. Same priority libraryCard() (library.js) already uses. A
  // pasted/dropped image living as inline markdown in entry.content is
  // NOT handled here: that already renders through renderMarkdown below,
  // and would be shown twice if it were.
  const firstImageAttachment = (entry.attachments || []).find((a) => a.is_image);
  const thumbSrc = entry.thumb_attachment_id
    ? mediaSrc(`/files/${entry.thumb_attachment_id}`)
    : entry.thumb_url && !isRemoteImage(entry.thumb_url)
    ? mediaSrc(entry.thumb_url)
    : firstImageAttachment
    ? mediaSrc(`/files/${firstImageAttachment.id}`)
    : null;
  if (thumbSrc) {
    card.append("img").attr("class", "wb-card-thumb").attr("src", thumbSrc).attr("alt", "").attr("loading", "lazy");
  }
  const contentEl = card.append("div").attr("class", "wb-card-content").node();
  const text = stripFrontmatter(entry.content) || entry.preview || "";
  if (!text) {
    // The thumbnail or the files ARE the content here: "Empty note" beside them would read as a bug.
    if (!renderWbLibrary.cardFiles(this, entry) && !thumbSrc) contentEl.textContent = "Empty note";
    return;
  }
  //: The note's own files are named to the drawer, as on its card in Notes: `[[quotes.csv]]` offered to create a note.
  const draw = (words) => {
    renderMarkdown(contentEl, words);
    renderNoteInline.files = entry.attachments;
    wikiLinks.layer(contentEl);
    renderNoteInline.files = null;
  };
  draw(text);
  //: A clipped row (first 300 characters) is drawn again with the whole note once it arrives.
  if (entry.content_truncated) fullEntry(entry.id).then((whole) => {
    if (!contentEl.isConnected || contentEl.querySelector("textarea")) return;
    contentEl.replaceChildren();
    draw(stripFrontmatter(whole.content));
    wbScheduleCardClampSync();
  }, () => {});
  //: **Whether a note needs a "Show more" is a question about the box, not
  //: about the note.** This used to ask `text.length > LONG_NOTE_CHARS ||
  //: lines > LONG_NOTE_LINES`, the Notes list's own rule, and returned
  //: early for anything under it. But the Notes list shows a note in a
  //: column as tall as the page, while a board card is exactly as tall as
  //: the person dragged it to, so the two questions have different
  //: answers: measured, a 324-character note (well under the 500-character
  //: threshold) in a 320x120 card laid out 215px of text, 112px of it
  //: below the card's own bottom edge, with no clamp and no way to ask for
  //: the rest. That is INBOX 238's "the text goes out of the panel
  //: border".
  //:
  //: So the toggle is built for every note that has text, and
  //: `wbSyncCardClamps` below hides it again on the cards where everything
  //: already fits. Hidden rather than absent because the answer changes
  //: whenever the card is resized, and a button that has to be created on
  //: a resize is a button that will be missing after one.
  const expanded = () => wbExpandedNodes.has(d.id);
  contentEl.classList.toggle("wb-card-content-clamped", !expanded());
  const toggle = card.append("button")
    .attr("type", "button")
    .attr("class", "entry-more wb-card-more")
    .attr("hidden", "")
    .text(expanded() ? "Show less" : "Show more");
  renderWbLibrary.cardFiles(this, entry);
  toggle.on("click", (event) => {
    event.stopPropagation();
    if (expanded()) wbExpandedNodes.delete(d.id);
    else wbExpandedNodes.add(d.id);
    contentEl.classList.toggle("wb-card-content-clamped", !expanded());
    toggle.text(expanded() ? "Show less" : "Show more");
    //: The box has to grow with what is now inside it. Reported with a
    //: screenshot of a poem running three paragraphs out through the
    //: bottom edge of its own card: a placed note carries a stored
    //: `height`, written below as an inline style, and "Show more" only
    //: ever unclamped the text, so the extra lines were laid out beyond a
    //: box that still measured what it did when the text was clipped.
    //: Applied to this card directly as well as in the merge below,
    //: because nothing redraws the board on a toggle.
    renderWhiteboard.parts.wbCardExpandHeight(this.closest(".wb-node") || card.node(), d);
    //: Collapsing brings the clip back, which can make the toggle itself
    //: unnecessary (a note that fits the box it was collapsed into), so
    //: the answer is recomputed rather than assumed to still hold.
    wbSyncCardClamps();
    wbSaveExpandedNodes();
  });
};

//: Handles arm lazily (wbArmHandles), so a card carries none until it is pointed at.
renderWhiteboard.parts.wbArmCardHandles = function wbArmCardHandles() {
  const card = d3.select(this);
  wbArmHandles(this, () => {
    for (const handle of ["nw", "n", "ne", "e", "se", "s", "sw", "w"]) {
      card.append("div")
        .attr("class", "wb-resize-handle")
        .attr("data-handle", handle)
        .attr("role", "img")
        .attr("aria-label", wbNameHandle.label(handle))
        //: The same title the object handles carry, for the same reason: the
        //: double-click-to-fit gesture had nothing on screen saying it existed.
        .attr("title", "Drag to resize: Shift keeps the proportions, double-click fits the card to its note")
        .call(renderWhiteboard.parts.nodeResizeDrag(handle));
    }
    card.append("div")
      .attr("class", "wb-rotate-handle")
      .attr("role", "img")
      .attr("aria-label", "Rotate handle")
      .attr("title", "Drag to rotate: Shift snaps to 15°, double-click stands it upright")
      .call(renderWhiteboard.parts.nodeRotateDrag());
  });
};

//: Every card, new or kept: position, size, stack order and the eight-line cap.
renderWhiteboard.parts.wbUpdateCards = function wbUpdateCards(nodeSelection, nodeEnter, stackRank) {
  nodeSelection.merge(nodeEnter)
    .style("transform", wbItemTransform)
    .style("width", (d) => (d.width ? `${d.width}px` : ""))
    //: An expanded card is sized by its text, not by the height it was saved
    //: at (see `wbCardExpandHeight`), so a redraw does not clip it again.
    .style("height", (d) => (d.height && !wbExpandedNodes.has(d.id) ? `${d.height}px` : ""))
    .style("min-height", (d) => (d.height && wbExpandedNodes.has(d.id) ? `${d.height}px` : ""))
    .style("z-index", (d) => stackRank.get(`node:${d.id}`))
    //: The eight-line cap is for the card that has never been resized and so
    //: has no height of its own to clip against. A card with a stored height
    //: does, and applying both would clamp a 700px card to eight lines and
    //: leave the rest of it empty under a "Show more" hiding nothing.
    .each(function (d) {
      this.querySelector(".wb-card-content")
        ?.classList.toggle("wb-card-content-capped", !d.height);
    });
};

//: **A private note's words are never drawn on a board or written out of one**, the vault
//: open or not (owner, 2026-12-22): a board is shown, projected and sent to people. Every
//: card, export and search reads its note through these two.
function wbBoardNote(entry) {
  return entry?.is_private ? { id: entry.id, is_private: true, content: "Private note", title: "Private note" } : entry;
}

function wbBoardNotes() {
  return new Map((typeof allEntries !== "undefined" ? allEntries : []).map((e) => [String(e.id), wbBoardNote(e)]));
}

//: A card's words are built once; one whose note has changed privacy since is built again.
renderWhiteboard.parts.wbDropStaleCards = function wbDropStaleCards(notes) {
  for (const card of wbInstances.queryAll("#wb-html-layer .wb-card.node-card")) {
    if (Boolean(notes.get(card.dataset.note)?.is_private) !== (card.dataset.private === "true")) card.remove();
  }
};

//: A note sealed or unsealed while a board is loaded: its title leaves what is held, and the
//: board is drawn again, since a return to the tab draws nothing.
renderWhiteboard.parts.wbForgetPrivate = function wbForgetPrivate(notes) {
  const sealed = new Set((notes || []).filter((e) => e.is_private).map((e) => e.id));
  const key = [...sealed].sort().join();
  if (key === renderWhiteboard.parts.sealedKey) return;
  const first = renderWhiteboard.parts.sealedKey === undefined;
  renderWhiteboard.parts.sealedKey = key;
  for (const obj of wbState.objects) {
    if (obj.kind !== "note" || !sealed.has(obj.data?.ref_id)) continue;
    obj.data.content = "";
    window.wbMapState?.labels?.delete(obj.id);
  }
  if (!first && (wbState.nodes.length || wbState.objects.length)) renderWhiteboard();
};
appState.subscribe("notes", renderWhiteboard.parts.wbForgetPrivate);

//: A render places every topic from its data; a dragged branch's layer would carry them a
//: second time, so it is undone first (the first line below).
function renderWhiteboard() {
  if (wbMapDragLayer.live) wbMapDragLayer.close();
  wbPruneSelection();
  wbMapDragLayer.release();
  renderWhiteboard.parts.phases.rest();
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
  const entriesById = wbBoardNotes();

  renderWhiteboard.parts.wbSyncEmptyHint();

  // Render Sketches (SVG)
  const svgGroup = d3.select(wbInstances.layer("wb-zoom-group"));
  //: Every stroke's group wherever its band put it (decision 43); a new one
  //: is made in the base layer and `wbPlaceSketchBands` moves it.
  const sketchSelection = svgGroup.selectAll(() => wbInstances.queryAll("#wb-zoom-group > g.sketch-group, #wb-html-layer > svg.wb-sketch-band > g.sketch-group"))
    .data(renderWhiteboard.parts.phases.drawn("sketch", (wbState.sketches || []).filter(wbSketchIsDrawable)), d => d.id);
    

  const sketchDrag = renderWhiteboard.parts.wbSketchDrag();

  const sketchEnter = renderWhiteboard.parts.wbEnterSketches(sketchSelection, sketchDrag);


  const sketchUpdate = sketchEnter.merge(sketchSelection);

  renderWhiteboard.parts.wbClassSketches(sketchUpdate);

  const { strokePaintKey, linkEnds, late } = renderWhiteboard.parts.wbSketchPaintKeys();
  sketchUpdate.each(function (d) { renderWhiteboard.parts.wbPaintSketch.call(this, d, strokePaintKey, linkEnds); });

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
  renderWhiteboard.parts.wbDropStaleCards(entriesById);
  const nodeSelection = canvas.selectAll(".wb-card.node-card")
    .data(renderWhiteboard.parts.phases.drawn("node", wbState.nodes), d => d.id);

  //: A card built after an earlier slice's objects goes before them, the order one draw leaves.
  const firstObject = renderWhiteboard.parts.phases.held ? canvas.node().querySelector(":scope > .wb-object") : null;

  const nodeEnter = nodeSelection.enter()
    .insert("div", function () { return this._next || firstObject; })
    .attr("class", (d) => `wb-card node-card${wbInstances.outbox.pending(d) ? " wb-unsaved" : ""}`) // faded until sent (L-whiteboard-109)
    .attr("data-id", (d) => d.id)
    .attr("data-note-id", (d) => d.entry_id)
    .style("transform", wbItemTransform)
    .style("width", (d) => (d.width ? `${d.width}px` : ""))
    .style("height", (d) => (d.height ? `${d.height}px` : ""))
    .style("z-index", (d) => stackRank.get(`node:${d.id}`))
    .call(renderWhiteboard.parts.wbNodeDrag())
    .on("click", (event, d) => {
      // ROADMAP row 0(b), asked for directly: with the Hand active, a plain
      // click on something switches to Select and selects it. A pan is a
      // drag; a click that moved nothing is a choice of *this*, and every
      // whiteboard app (Miro, FigJam, tldraw) reads it that way.
      if (window.currentTool === "select" || window.currentTool === "pan") {
        event.stopPropagation();
        if (window.currentTool === "pan") wbSelectToolRef?.("select");
        wbHandleItemClick("node", d.id, event);
        return;
      }
      // Same fix as the sketch group above: a single eraser click, no drag,
      // now erases the one card clicked instead of needing movement to
      // trigger a mouseenter.
      if (window.currentTool === "delete" || window.currentTool === "eraser") wbDeleteNode(d);
    })
    .on("pointerenter", (event, d) => {
      if (window.currentTool === "eraser" && wbErasing) wbDeleteNode(d);
    });
      
  nodeEnter.each(function (d) { renderWhiteboard.parts.wbBuildCard.call(this, d, entriesById); });

  nodeEnter.each(renderWhiteboard.parts.wbArmCardHandles);

  wbWireContextMenu(nodeEnter, "node");

  renderWhiteboard.parts.wbUpdateCards(nodeSelection, nodeEnter, stackRank);

  nodeSelection.exit().remove();

  //: After the heights above are on the elements, not before: the question
  //: each card is being asked is whether its text fits the box this render
  //: just gave it.
  wbScheduleCardClampSync();

  renderWbObjects(canvas, stackRank);
  renderWhiteboard.parts.phases.step(() => {
    renderWhiteboard.parts.wbSettleLinks(late, sketchGroups, painted);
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
  });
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
      d._bulkOrigin = wbDragIsBulkMove.starts("node", d.id, event.sourceEvent)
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
  $("library-boards-new-board")?.addEventListener("click", () => wbNewUntitledBoard());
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
//: The toast rule in 07-whiteboard-misc.css reads `body.wb-canvas-open`, not `body:has(#wb-canvas-view:not(.hidden))`: a body-wide
//: `:has()` is re-checked on every DOM change (tests/test_css_body_has.py). Whoever shows or hides the canvas view calls this.
function wbCanvasOpenClass(view) {
  if (!document.body.classList.toggle("wb-canvas-open", Boolean(view) && !view.classList.contains("hidden"))) SURFACES.idleArm();
}

function wbShowCanvasView(opening = false) {
  surfaceBuild("board");
  const landing = $("wb-boards-landing");
  const view = $("wb-canvas-view");
  //: Whiteboards and mind maps both draw here, and arrive as any page does (`pageArrives`): shown once the board has had
  //: its first frames, so the shapes are not seen arriving mid-layout (owner, 2026-10-12). `opening`: the caller waits for the board it opens,
  //: and the canvas's own first read (the scratch board, then the picker's list) is not waited for.
  const arrival = view && (pageArrives.over(view) || pageArrives(view, landing?.classList.contains("hidden") ? null : landing));
  landing?.classList.add("hidden");
  view?.classList.remove("hidden");
  wbCanvasOpenClass(view);
  const begun = new Promise((done) => setTimeout(() => done(initWhiteboard()), 50));
  arrival?.ready(opening ? null : begun, view);
  return arrival;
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
  wbCanvasOpenClass($("wb-canvas-view"));
  const landing = $("wb-boards-landing");
  if (landing?.classList.contains("hidden")) pageArrives.fade(landing);
  landing?.classList.remove("hidden");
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
  await ensureModule("boards").then(() => window.wbFloats?.settle());
  //: Opening a board is the page board's; an embed that was live gives its globals back first (L-whiteboard-53).
  wbInstances.activate(wbInstances.page);
  //: A presentation ends with its board: it puts back the camera it took, which would land on the next board.
  wbStopPresenting();
  wbRememberBoardView();
  //: `stay`: the caller has put `#library-view-whiteboard` where the board is wanted (a document's board panel, documents-board.js).
  if (!opts?.stay) {
    openWhiteboardBoard.at = performance.now(); // read by boards-gallery.js `show`: its landing must not hide this board
    //: Another board than the last one open has not been seen: it arrives, with its page when that is not on screen.
    if ((boardId ?? null) !== (window.currentBoardId ?? null)) {
      delete $("wb-canvas-view")?.dataset.arrived;
      if ($("tab-library").classList.contains("hidden")) delete $("tab-library").dataset.arrived;
    }
    //: From another page the board is the one step: the list drawn under it on the way was recorded too, so Back
    //: went to the list and not to the page the board was opened from (L-general-10653).
    const walking = tabHistory.navigating;
    if (document.body.dataset.tab !== "library") tabHistory.navigating = true;
    switchTab("library");
    //: Not pressed when it is already the chosen sub-tab: that press draws the boards list on a promise, which landed after
    //: `wbShowCanvasView` below and hid the board just opened (a second open from a board, seen in wbtrash660.js).
    const sub = document.querySelector('#library-subtabs button[data-target="library-view-whiteboard"]');
    if (!sub?.classList.contains("active")) sub?.click();
    tabHistory.navigating = walking;
  }
  const arrival = wbShowCanvasView(true);
  const listed = {};
  let drawn = false;
  let showNow;
  //: A large board is on screen before its open is over (`phases.open`), and its page arrives then.
  const onScreen = new Promise((resolve) => (showNow = resolve));
  const opening = fetchWhiteboardState.opening(boardId ?? null, opts?.board, async () => {
    const nudgeSaved = wbCancelBoardTimers();
    wbLinkParseCache.clear(); // the next board's sketches are other ids
    //: **What the last board's renders left behind is dropped here** (audit 1028 B39).
    //: A frame queued for the old board is called off, and the element, size, colour and
    //: overview caches are emptied, so nothing measured on one board answers for the next.
    if (wbRenderFrame) cancelAnimationFrame(wbRenderFrame);
    wbRenderFrame = 0;
    wbRenderQueued = false;
    wbItemElCache.clear();
    wbItemElIndex.count = -1;
    wbClearMapNodeSizeCache();
    Object.assign(wbBoardBgCache, { sig: "", pass: false });
    wbNavState.stale = true;
    //: Asked now, before the settle, and answered during it (`fetchWhiteboardState`).
    //: Not for the board already open: its unsaved nudge is written first.
    const id = boardId ?? null;
    //: The board and its tree together, and the board with the press when an address named it (`tabFirstRead`): one after
    //: another they were three round trips before anything was drawn.
    const asked = id !== (window.currentBoardId ?? null);
    const state = asked ? tabFirstRead.take(`board:${id}`, () => apiJson(id ? `/whiteboard/?board_id=${id}` : "/whiteboard/")) : null;
    const tree = asked && id ? apiJson(`/whiteboard/boards/${id}/tree`, { silent: true }) : null;
    for (const read of [state, tree]) read?.catch(() => {});
    await new Promise((resolve) => setTimeout(resolve, 60));
    await nudgeSaved;
    window.currentBoardId = boardId ?? null;
    wbUpdateUndoRedoButtons();
    // Anything a previous board's selection drag left behind goes now. The
    // rectangle lives in `#wb-zoom-group`, which the render joins by data and
    // never empties, so without this a stray one followed you from board to
    // board and read as "a permanent selection box on my mindmap".
    wbClearSelectionOverlays();
    await fetchWhiteboardState({ state, tree, stateFor: id, list: listed });
    //: The board is gone (L-whiteboard-111): the fetch went back to the list, so this open records nothing.
    if (id && window.currentBoardId == null) return;
    await wbMigrateBackground();
    wbApplyBackground();
    //: Linked library copies whose source changed since the board was last open are brought up to date (library-more.js).
    wbLibCopiesWarm();
    //: Bound frames (L-whiteboard-12): a card whose note changed elsewhere moves to its column.
    if (boardId != null && (wbState.objects || []).some((o) => o.kind === "frame" && o.data?.binds)) {
      apiJson(`/whiteboard/boards/${boardId}/binds/sync`, { method: "POST" }).then((got) => got?.moved?.length && fetchWhiteboardState().then(wbScheduleRender))
        .catch(() => toast("The bound frames could not check their cards; they are checked again when the board opens.", "info"));
    }
    renderWbGestureHints();
    wbFmtState.look?.sync();
    //: Rendered now rather than on the next frame, because the framing below
    //: measures the nodes it is about to fit (a map node is `height: auto`, so
    //: its real size only exists once it is in the document).
    const frame = () => wbRestoreOrFrameBoard(boardId ?? null, Boolean(opts?.restore));
    const got = await renderWhiteboard.parts.phases.open(frame, showNow);
    if (got === "gone") return;
    if (wbIsMap()) await wbMapTidyFresh({ onlyStacked: true });
    if (got !== "framed") frame();
    drawn = true;
  });
  arrival?.wait(Promise.race([opening, onScreen]));
  await opening;
  //: After the board is on screen: the picker's list is a round trip nothing on the canvas reads, and the board stood
  //: hidden under its opening line until it was back.
  if (drawn) {
    await listed.wait;
    //: **A board is a place, so opening one is a navigation**: without this, Back from the fourth board left the
    //: Library instead of returning to the third (the same key documents, graph focus and chats record).
    if (typeof recordTabVisit === "function" && !opts?.stay) {
      //: `mapBoardById` (note-cards.js) is the one board index every surface shares.
      const boardTitle = boardId ? mapBoardById(boardId)?.title : "";
      recordTabVisit("library", boardId ? `board:${boardId}` : "library-view-whiteboard", boardTitle || "");
    }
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
  appFullscreen.morph(() => toggleWhiteboardFullscreen(false));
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
  "wbMapTidy", "wbMapUseLookForLevel",
];
//: A gesture in a file that loads after this one (group, ungroup, paste style, arrange and add to a mind map, bucket
//: fill, fit to text) is not on `window` yet when this loop runs: it binds itself through `wbRecorded` in its own file.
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
      meta: openNotePicker.shape("notes").meta,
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
        const empty = pickerEmpty("notes", term, "ph:note", NOTE_PICK_HINT);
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
      openNotePicker.roving(list, 0);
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
      openNotePicker.roving(list, Math.min(to, boxes.length - 1))[Math.min(to, boxes.length - 1)].focus();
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
    from: board.id, // a private board's name is its own words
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
