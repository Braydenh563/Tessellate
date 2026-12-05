// whiteboard-view.js: board state, selection overlays, card clamps and coordinate helpers.
// Split out of whiteboard.js (L-world-class-914): plain top-level functions in the shared global scope, called at run time only; nothing here runs at load.

//: Paste and hover-lock bookkeeping, one name in the shared scope.
const wbBoardState = { pasteArrived: false, lockHintSaid: false, wheel: { at: -1e9, pad: false }, lane: null };

//: A two-finger trackpad scroll pans (both axes); a pinch (ctrlKey, which
//: browsers synthesise for it) and a mouse wheel zoom. The decision is made
//: per gesture, not per event (INBOX 1327): a vertical-only frame of a
//: two-finger scroll has no deltaX, and judging frames alone made the board
//: flip between panning and zooming mid-gesture. A gesture is a run of wheel
//: events less than 200ms apart; one trackpad-looking event (a sideways part,
//: or small or fractional pixel deltas, where a wheel notch is a steady 50px
//: or more) makes the rest of it a pan. Fed once per event by both the d3
//: filter and the board's own wheel listener, so the latch is advanced once
//: per event timestamp.
function wbTrackpadPan(event) {
  if (event.ctrlKey || event.metaKey || event.deltaMode !== 0) return false;
  const g = wbBoardState.wheel;
  const now = event.timeStamp || 0;
  if (g.at !== now) {
    if (now - g.at > 200 || now < g.at) g.pad = false;
    g.at = now;
    const dy = Math.abs(event.deltaY);
    //: A mouse notch is a whole multiple of 120 in `wheelDeltaY` whatever the
    //: display scale (the owner, 2026-10-19: the wheel scrolled instead of
    //: zooming; at a fractional Windows scale a notch's deltaY is fractional,
    //: which read as a trackpad). Trackpads report arbitrary values there.
    const raw = Math.abs(event.wheelDeltaY || 0);
    const notch = raw > 0 && raw % 120 === 0 && event.deltaX === 0;
    if (!notch && (event.deltaX !== 0 || (dy > 0 && (dy < 50 || dy % 1 !== 0)))) g.pad = true;
  }
  return g.pad;
}

//: **The companion's press is the companion's** (INBOX 1432, the owner:
//: "when I move the companion the board pans a bit with it as well"). While
//: it is held nothing pans the board, and anything that tries is written to
//: the log with its source, once a press: Chromium here never panned, so the
//: owner's next log names the path.
function wbCompanionHeld(event, why) {
  //: No companion before the faces are in (`charactersLoaded`, lazy-entries.js).
  if (!charactersLoaded || !nmb.grabbed) return false;
  if (nmb.grabbed !== "logged") {
    nmb.grabbed = "logged";
    const line = `board pan refused while the companion was held: ${why} ${event?.type || "code"} ${event?.pointerType || ""} buttons=${event?.buttons ?? ""} on ${event?.target?.tagName || ""}`;
    //: The lag log reaches the server's terminal, which is what the owner pastes.
    if (typeof lagNote === "function") lagNote("companion", 0, line);
    else recordBrowserLog("WARN", [line]);
  }
  return true;
}

//: Nothing on the board under this point: not a card, a drawn shape (a link
//: is not one, its hit band is canvas), an object or a handle. One test for
//: the touch pan above and the area select in initWhiteboard, which must
//: agree about what a press on nothing is.
function wbIsBareCanvas(target) {
  return !target?.closest?.(
    ".node-card, .sketch-group:not(.wb-link-sketch), .wb-object,"
    + " .wb-sketch-handle-group, .wb-resize-handle",
  );
}

//: Whether the view is where the last "Fit to screen" put it (INBOX 792):
//: the destination, and until when the fit's own animation is running.
const wbFit = { on: false, target: null, until: 0, padding: 64 };

// ROADMAP.md Tier 2 §11 / reported directly: "multi-select, holding down
// shift, area select... missing". A set of `"kind:id"` strings, alongside
// (not replacing) `wbSelectedItem`, a lone selection still goes through
// the single-item path (it's what the sketch resize handles and copy/paste
// are built around, and both only ever make sense for exactly one item);
// this is populated only once a second item joins, via shift-click or a
// marquee drag.
const wbMultiSelection = new Set();

//: Remove any marquee/lasso rectangle still on the canvas, wherever it came
//: from. Safe to call at any time: with no drag in flight there is nothing
//: to find. Deliberately a DOM sweep rather than "remove the element I am
//: holding", the leak this fixes was precisely an element nothing was
//: holding any more.
//: Returns whether a drag was actually in flight, which is what Escape needs
//: to know: taking back a drag is all the key does then.
function wbClearSelectionOverlays() {
  const inFlight = Boolean(wbCancelSelectionDragRef?.());
  for (const stray of document.querySelectorAll(".wb-marquee, .wb-lasso")) stray.remove();
  if (!wbLinkDragActive) wbClearAnchorHints();
  return inFlight;
}

// Which attached-note cards are expanded past their clamp, keyed by node id
// (the whiteboard attachment, not the note itself), same "remember per card"
// shape as `expandedNotes` on the Notes list.
//
//: **Kept across sessions**, asked for directly: "the state of note objects
//: in the whiteboard and mindmap for if they are expanded or not should be
//: persistant" (INBOX 238). It was a session-only Set, so every reload
//: re-clamped a board someone had spent a minute opening the right cards on.
//:
//: In `localStorage`, which is where every other thing this board remembers
//: about how it is being *looked at* already lives: the grid and snap
//: settings, the alignment guide colours (the background is the board's now),
//: the navigator's open state, the map's perspective. Which cards are open
//: is that kind of fact, not part of the board's content, and keeping it
//: here needs no migration and no round trip on a click.
//:
//: One key rather than one per board: a node id is unique across boards, so
//: nothing is gained by splitting it, and a single list is what makes the
//: cap below able to bound the whole thing.
const WB_EXPANDED_KEY = "wb-expanded-nodes";

const wbExpandedNodes = new Set(
  (() => {
    try {
      const saved = prefs.json(WB_EXPANDED_KEY, []);
      return Array.isArray(saved) ? saved.filter((id) => Number.isFinite(id)) : [];
    } catch {
      //: A key someone edited by hand, or a storage a browser has switched
      //: off. Neither is worth failing the whole board's script over, and
      //: "every card opens clamped" is the same as the old behaviour.
      return [];
    }
  })()
);

function wbSaveExpandedNodes() {
  const WB_EXPANDED_MAX = 500;
  try {
    //: Newest last, so the slice keeps the cards most recently opened. A
    //: `Set` iterates in insertion order, which is what makes that true
    //: without tracking a timestamp per id.
    const ids = [...wbExpandedNodes].slice(-WB_EXPANDED_MAX);
    if (ids.length !== wbExpandedNodes.size) {
      wbExpandedNodes.clear();
      for (const id of ids) wbExpandedNodes.add(id);
    }
    prefs.set(WB_EXPANDED_KEY, JSON.stringify(ids));
  } catch {
    //: Storage full or blocked. The board still works; it just forgets.
  }
}

//: Show the "Show more" only on the cards that are actually hiding
//: something. Every read happens before every write, deliberately: a loop
//: that measured one card and then changed it would force the browser to
//: lay the whole board out again for the next measurement, which on a two
//: hundred card board is two hundred reflows instead of one.
//:
//: **An expanded card shows "Show less" only when it would hide something**
//: (INBOX 825, the owner: "idk why that show less button is there, all the
//: text is showing"). It used to keep its control whatever it measured, so a
//: card opened once and later sized to hold its text wore a "Show less" that
//: changed nothing. Collapsed, a card is as tall as its stored height, or
//: eight lines when it has none; so an expanded card needs the control only
//: when it stands taller than that (`wbCardMoreNeeded`, node-tested).
function wbSyncCardClamps() {
  const wanted = [];
  for (const card of wbInstances.queryAll(".node-card")) {
    //: A culled card keeps the toggle it had: asking its content for a
    //: height would lay out the very subtree the cull is there to skip.
    if (card.classList.contains("wb-culled")) continue;
    const content = card.querySelector(".wb-card-content");
    const toggle = card.querySelector(".wb-card-more");
    if (!content || !toggle) continue;
    const clamped = content.classList.contains("wb-card-content-clamped");
    wanted.push([toggle, wbCardMoreNeeded({
      clamped,
      scrollH: content.scrollHeight,
      clientH: content.clientHeight,
      //: The toggle's own row is not text: a card is measured without it.
      cardH: card.offsetHeight - (toggle.hidden ? 0 : toggle.offsetHeight),
      floorH: parseFloat(card.style.minHeight) || 0,
      capH: clamped ? 0 : wbNum(getComputedStyle(content).fontSize, 16) * 1.4 * 8,
    })]);
  }
  for (const [toggle, needed] of wanted) toggle.hidden = !needed;
}

function wbCardMoreNeeded({ clamped, scrollH, clientH, cardH, floorH, capH }) {
  if (clamped) return scrollH > clientH + 1;
  return floorH ? cardH > floorH + 1 : scrollH > capH + 1;
}

function wbScheduleCardClampSync() {
  if (wbClampSyncFrame !== null) return;
  wbClampSyncFrame = requestAnimationFrame(() => {
    wbClampSyncFrame = null;
    wbSyncCardClamps();
  });
}

//: The undo and redo stacks, the record depth and the id-remap memory live in whiteboard-undo.js behind `wbStacks`
//: (`.undo`, `.redo`, `.depth`, `.remapSeen`), so no other file shares a top-level `let` with it (L-whiteboard-52).
// Ids currently mid-DELETE. The eraser's mouseenter can fire again for the
// same still-on-screen item before its first DELETE round-trip resolves (a
// slow request, or the pointer wobbling back over it), without this a
// second call pushes a second undo entry and fires a second DELETE for
// something already gone, and the 404 catch then pops the *wrong* undo
// entry off the stack (whatever else was pushed in between).
//: A Set that can say when it is empty (audit B9): Undo and Redo wait on it, so
//: an Undo pressed while a DELETE is in flight cannot restore a row the server
//: then deletes, and a delete that fails has dropped its entry before Undo runs.
class WbPendingSet extends Set {
  #waiting = [];
  delete(key) {
    const had = super.delete(key);
    if (!this.size) for (const resolve of this.#waiting.splice(0)) resolve();
    return had;
  }
  settled() {
    return this.size ? new Promise((resolve) => this.#waiting.push(resolve)) : Promise.resolve();
  }
}

const wbDeleting = new WbPendingSet();

//: **Why the pan transform is on the two `<svg>` roots and not on the `<g>`
//: inside them** (INBOX 183: "the note objects are fine, but all shapes, lines
//: and connections lagg behind in position and arent synched").
//:
//: Two earlier passes moved these three transforms into one place and gave
//: them one `will-change`, and the report came back both times, because
//: `will-change: transform` on an SVG `<g>` promotes nothing: Chromium cannot
//: composite an element inside an SVG fragment, it paints the whole fragment
//: into whatever layer the `<svg>` root lives in. Measured through the CDP
//: layer tree on a live board (`scratchpad/ui-sweeps/panlayers.js`): a note
//: card was its own composited layer while `svg#wb-svg-layer`, which holds
//: every shape, line and stroke, was not in the layer list at all. So a pan
//: moved the cards on the compositor and re-rastered the shapes on the main
//: thread, and a frame can be presented with the card already moved and the
//: shape's new tiles not yet ready. That is the report, exactly: the notes are
//: fine and everything drawn lags.
//:
//: The transform therefore has to sit on an element that *can* be composited,
//: which is the `<svg>` root. The one thing that changes is clipping: a `<g>`
//: translated inside its viewport is clipped at the viewport, a translated
//: root takes its viewport with it, so the roots are `overflow: visible` and
//: the container's own `overflow: hidden` does the clipping instead. Probed
//: before it was written (`scratchpad/ui-sweeps/panprobe.js`): a rectangle
//: 2200px outside the viewport, panned in, paints (pixel 255,0,255 at its
//: centre) and hit-tests (`elementFromPoint` returns it).
//:
//: The consequence for every other reader: `#wb-svg-layer`'s bounding rect is
//: no longer the canvas origin, it moves with the pan. `wbCanvasOriginRect`
//: below is that origin, and it is the container's own box, which is the same
//: rectangle the SVG used to report and cannot ever move.
function wbApplyZoomTransform(t) {
  const css = `translate(${t.x}px, ${t.y}px) scale(${t.k})`;
  d3.select(wbInstances.layer("wb-html-layer")).style("transform", css);
  d3.select(wbInstances.layer("wb-svg-layer")).style("transform", css);
  d3.select(wbInstances.layer("wb-overlay-layer")).style("transform", css);
}

function wbClearCanvasRectCache() {
  wbCanvasRectCache = null;
  wbCanvasOriginCache = null;
}

function wbCanvasOriginRect() {
  if (wbCanvasRectCache) return wbCanvasRectCache;
  //: Null until the board's template is stamped (row 21): a window resize before
  //: the first board open must not throw (e2e editor-keys at 700 px).
  const rect = wbInstances.container()?.getBoundingClientRect() ?? null;
  wbCanvasRectCache = rect;
  return rect;
}

//: **The one conversion from a point on screen to a point on the board**
//: (INBOX 664: "Placing coordinates of templates on the mindmap and
//: whiteboard could be improved (little off from the cursor)"). Nine places
//: wrote `(clientX - rect.left - t.x) / t.k` by hand; they now all come here,
//: so a correction made once is made for every drop, paste and pointer.
//:
//: `origin` is where the layers' 0,0 sits on screen before the pan: the
//: container's border box, plus its border (the layers are placed in the
//: padding box), less any scroll of the container (an `overflow: hidden` box
//: can still be scrolled, by a `focus()` on something inside it), and
//: `scale` is any CSS transform an ancestor puts on the whole canvas, read as
//: the drawn width over the laid-out width. A device pixel ratio needs no
//: term: `clientX` and the rect are both in CSS pixels. Pure, so the node
//: test can hold it (tests/test_wb_drop_place.py).
function wbScreenToBoard(clientX, clientY, origin, t) {
  const s = origin.scale || 1;
  return [((clientX - origin.left) / s - t.x) / t.k, ((clientY - origin.top) / s - t.y) / t.k];
}

function wbCanvasOrigin() {
  if (wbCanvasOriginCache && wbCanvasRectCache) return wbCanvasOriginCache;
  const el = wbInstances.container();
  const rect = wbCanvasOriginRect();
  let scale = el.offsetWidth ? rect.width / el.offsetWidth : 1;
  //: `offsetWidth` is rounded to a whole pixel and the rect is not, so an
  //: unscaled canvas reads 0.9996 or so: only a real transform counts.
  if (!Number.isFinite(scale) || Math.abs(scale - 1) < 0.01) scale = 1;
  wbCanvasOriginCache = {
    left: rect.left + (el.clientLeft - el.scrollLeft) * scale,
    top: rect.top + (el.clientTop - el.scrollTop) * scale,
    scale,
  };
  return wbCanvasOriginCache;
}

//: The inverse, for a thing placed on screen at a board point (the paste
//: chip). Pure, with `wbScreenToBoard`, so one round trip holds both.
function wbBoardToScreen(x, y, origin, t) {
  const s = origin.scale || 1;
  return [origin.left + (x * t.k + t.x) * s, origin.top + (y * t.k + t.y) * s];
}

function wbClientToBoard(clientX, clientY) {
  return wbScreenToBoard(clientX, clientY, wbCanvasOrigin(), d3.zoomTransform(wbInstances.container()));
}

window.addEventListener("pointerdown", wbClearCanvasRectCache, true);

window.addEventListener("pointerup", wbClearCanvasRectCache, true);

window.addEventListener("pointercancel", wbClearCanvasRectCache, true);

window.addEventListener("resize", wbClearCanvasRectCache);

window.addEventListener("scroll", wbClearCanvasRectCache, true);

//: **The pan shield goes up on the first move of a pointer pan** (MINDMAP_PLAN
//: 13a-view; the rule and its reasons are on `.wb-pan-shield`). On the move,
//: not the press: a press that never moves is a click, and its click has to
//: land on whatever was under it rather than on the shield. A class on the
//: container is cheap here only because no rule for the container itself
//: reads it; the one rule that does styles the shield alone.
function wbStartPanShield(e) {
  const type = e.sourceEvent?.type;
  if (type !== "mousemove" && type !== "pointermove") return;
  const el = wbInstances.container();
  if (el && !el.classList.contains("wb-hand-pan")) el.classList.add("wb-hand-pan");
}

//: **No blur over moving pixels** (the owner, 2026-10-12: a trackpad pan of a
//: mind map "slow and laggy" with a tool panel showing). The panels over a
//: board are glass, and a backdrop blur samples what is under it, which moves
//: every pan frame: five panels re-blurred per frame, 85 frames in 2 s against
//: 117 with Glass off (tests/test_wb_pan_blur.py). The blur is dropped while
//: the board moves (`#wb-canvas-view.wb-moving`, library-lazy.css) and comes
//: back this long after the last pan or zoom step.
function wbMarkMoving() {
  //: Local, not a top-level name (the shared-scope ratchet, L634).
  const WB_MOVING_MS = 180;
  const view = document.getElementById("wb-canvas-view");
  if (view && !view.classList.contains("wb-moving")) view.classList.add("wb-moving");
  clearTimeout(wbMarkMoving.timer);
  wbMarkMoving.timer = setTimeout(() => view?.classList.remove("wb-moving"), WB_MOVING_MS);
}

//: Everything a pan or zoom costs beyond the transform itself, once a frame.
function wbZoomFrameWork() {
  wbZoomFrame = 0;
  const t = wbZoomPending;
  wbZoomPending = null;
  if (!t) return;
  //: **The canvas size is read once, before anything here writes** (INBOX
  //: 431). The grid writes three custom properties on the container and the
  //: cull toggles classes on the items it brings into view; a size read
  //: after either forced the browser to restyle the board inside this
  //: callback, and the overview read it last, after both. Traced on a
  //: 150-topic map at a 4x throttle, an overview drag spent 1.3s of its 4.7s
  //: in that forced restyle. Read first, the restyle happens once, in the
  //: frame's own rendering step.
  //:
  //: An overview drag measured the canvas at its press, and the canvas
  //: cannot change size while a pointer is held on the overview.
  const container = wbInstances.container();
  const drag = wbNavState.drag;
  const size = drag
    ? { width: drag.width, height: drag.height }
    : container ? { width: container.clientWidth, height: container.clientHeight } : null;
  wbSyncGridToTransform(t);
  wbFmtState.opts?.drawRulers(t);
  if (typeof nameMarkBuddyCanvasZoom === "function") nameMarkBuddyCanvasZoom(t.k);
  //: In the same frame as the transform it answers, so a topic panned into
  //: view is drawn on the frame it arrives in rather than one later.
  //:
  //: **A zoom step culls only when the window has left what was drawn**
  //: (L-mindmap-17). The cull draws half a window past every side, and a
  //: pinch step is about 1.18x, so most steps of a zoom show nothing the last
  //: cull did not already draw; culling each one anyway hid and showed edges
  //: at the margin every step (8 to 16ms a step at 500 topics). The full
  //: cull runs once when the zoom settles (`wbZoomSettle`). A pan culls every
  //: frame as before: it is what brings new ground into view.
  const scaling = t.k !== wbZoomSettle.k;
  wbZoomSettle.k = t.k;
  wbCullNow(t, size, scaling);
  if (scaling) wbZoomSettle();
  clearTimeout(wbAddGate.panBarTimer);
  wbAddGate.panBarTimer = 0;
  wbUpdateSelectionBar(true);
  //: The format bar of a topic or text box being edited rides the board
  //: with it (INBOX 817), in the same frame.
  if (typeof selectionBarState === "object" && (selectionBarState.textarea?.id === "wb-topic-edit" || selectionBarState.textarea?.id === "wb-text-edit")) selectionBarSync();
  // The overview's viewport rectangle is only true for one transform, so it
  // moves with every pan and zoom; the items in it do not, and are not
  // redrawn (`wbNavigatorUpdateViewport`). It returns immediately when the
  // overview is closed, which is the common case.
  wbNavigatorUpdateViewport(t, size);
  wbShowZoomLevel(t.k);
}

//: The zoom dock says the level (INBOX 1352 gap 5: three icons and no
//: number). Written only when the rounded percent changes, to an element
//: found once, so a pan costs nothing here.
function wbShowZoomLevel(k) {
  const pct = Math.round(k * 100);
  const zl = (wbShowZoomLevel.state ||= { pct: -1, el: null });
  if (pct === zl.pct) return;
  zl.pct = pct;
  zl.el ||= document.getElementById("wb-zoom-level");
  if (!zl.el) return;
  //: A typeable number with a dropdown (INBOX 1694 b, value-field.js), built on the first paint: Enter zooms about the centre.
  zl.field ||= valueField(zl.el, {
    value: pct,
    min: 10,
    max: 400,
    label: "Zoom percent",
    format: (v) => `${Math.round(v)}%`,
    presets: [25, 50, 75, 100, 150, 200, 400, { label: "Fit", run: () => wbZoomToFit() }],
    onCommit: (v) => {
      const container = wbInstances.container();
      if (container) d3.select(container).transition().duration(160).call(wbZoom.scaleTo, v / 100, wbZoomAnchor({ usePointer: false }));
    },
  });
  zl.field.set(pct);
  wbFmtState.effects?.refreshStatus();
}

//: Run a queued zoom frame now rather than on the next one: for a transform
//: set from inside an animation frame (the overview's drag), whose own frame
//: would otherwise land the grid, the cull and the rectangle one frame late.
function wbFlushZoomFrame() {
  if (!wbZoomFrame) return;
  cancelAnimationFrame(wbZoomFrame);
  wbZoomFrameWork();
}

//: **Only what is near the window is drawn** (MINDMAP_PLAN.md 13a-view,
//: INBOX 312). Every card, text box and topic on the board is a DOM element
//: under the layer the pan moves, and a topic is nineteen of them: a
//: 500-topic map is eleven thousand elements, and every restyle, hit test and
//: repaint of the layer walked all of them whether or not one was on screen.
//: Measured on that map, a tool switch restyled the board in 120ms; with the
//: topics off screen culled, 40ms.
//:
//: **`content-visibility: hidden`, not `display: none` and not detaching.**
//: A culled item keeps its box, so everything that measures an item (the
//: export, `wbItemBBox`, `wbMapSpillsOffCanvas`, a drag's drop target) reads
//: the same numbers it always did; `contain-intrinsic-size: auto` on the
//: items (07-whiteboard-misc.css) is what makes the height the one it last
//: drew at. Only what is inside it stops being styled, laid out, painted and
//: hit. `content-visibility: auto` was measured first and culled nothing
//: here: the browser's own on-screen test does not see through the pan's
//: transform, so all 500 topics stayed live.
//:
//: **What is never culled:** the selection, anything being dragged, and
//: anything holding focus, which is the text being typed into. Those are the
//: things a gesture is reaching for, and they can sit off screen: a new
//: topic opens its editor before the view has moved to it.
//:
//: The margin is half the window on every side, so a pan draws what it is
//: about to show a whole half-screen before it arrives, and the cull runs
//: once per pan frame, in the frame's own rAF.
const WB_CULL_MARGIN = 0.5;

function wbScheduleCull() {
  if (wbCullFrame) return;
  wbCullFrame = requestAnimationFrame(() => {
    wbCullFrame = 0;
    //: **The canvas size from the gesture's cached box, never a fresh read**
    //: (INBOX 445). A drag schedules this once a frame after it has written
    //: every moved item's transform and every moved line's `d`, so reading
    //: `clientWidth` here forced the browser to lay the board out again
    //: inside the callback: measured on a 61-topic branch drag, 1.9ms a
    //: frame, the largest single cost of the drag. `wbCanvasOriginRect` is
    //: measured once per gesture, and the canvas cannot change size while a
    //: pointer is down on it.
    const rect = wbCanvasOriginRect();
    if (rect) wbCullNow(undefined, { width: rect.width, height: rect.height });
  });
}

//: Run once a zoom has had no scale change for `wbZoomSettle.ms`: the
//: one full redraw a zoom gets (the cull here; the grips' true size in
//: `wbSyncGridToTransform`, which shares the wait).
function wbZoomSettle() {
  clearTimeout(wbZoomSettle.timer);
  wbZoomSettle.timer = setTimeout(() => wbCullNow(), wbZoomSettle.ms);
}
wbZoomSettle.ms = 250;

//: `unlessDrawn`: nothing to do when the window, at this transform, is inside
//: the ground the last cull drew (`wbCullNow.drawn`, board units).
function wbCullNow(transform, size, unlessDrawn = false) {
  if (wbCullHeld) return;
  const container = wbInstances.container();
  const layer = wbInstances.layer("wb-html-layer");
  if (!container || !layer) return;
  //: `size` when the caller has read it before writing anything this frame
  //: (`wbZoomFrameWork`); a read here otherwise.
  const w = size ? size.width : container.clientWidth;
  const h = size ? size.height : container.clientHeight;
  //: A hidden board (another tab, the boards gallery) has no window to cull
  //: against; leave it as it is rather than culling everything.
  if (!w || !h) return;
  const t = transform || d3.zoomTransform(container);
  const k = t.k || 1;
  const drawn = wbCullNow.drawn;
  if (unlessDrawn && drawn && -t.x / k >= drawn.x0 && (w - t.x) / k <= drawn.x1 && -t.y / k >= drawn.y0 && (h - t.y) / k <= drawn.y1) return;
  const mx = w * WB_CULL_MARGIN;
  const my = h * WB_CULL_MARGIN;
  const x0 = (-mx - t.x) / k;
  const x1 = (w + mx - t.x) / k;
  const y0 = (-my - t.y) / k;
  const y1 = (h + my - t.y) / k;
  wbCullNow.drawn = { x0, x1, y0, y1 };
  //: A box from what the datum says rather than from the element: reading
  //: a box would flush layout on every pan frame. Padded by half its larger
  //: side, so a rotated item's corners and a card taller than its stored
  //: height are both inside it.
  const outside = (x, y, bw, bh) => wbCullNow.outside(wbCullNow.drawn, x, y, bw, bh);
  const focused = document.activeElement;
  //: **Too small on screen for its grips, it drags** (L-whiteboard-15). The
  //: resize grips keep ten screen pixels at every zoom, so on a 500-box board
  //: at the fit zoom (0.23) a 42 by 16 px text box was mostly grip and a
  //: press on it resized nothing and moved nothing (wb500perf.js). Below
  //: this size the grips are absent (07-whiteboard-misc.css); zoom in, or
  //: the Format panel's size fields, to resize it.
  const WB_TINY_SCREEN_W = 40;
  const WB_TINY_SCREEN_H = 28;
  //: A dragged branch's topics sit in its layer for the gesture (`wbMapDragLayer.open`).
  const dragLayer = wbMapDragLayer.live?.layer?.el;
  for (const el of dragLayer ? [...layer.children, ...dragLayer.children] : layer.children) {
    const d = el.__data__;
    if (!d || typeof d.x !== "number") continue;
    //: Never on a map topic: it has no resize grips (`wbBuildObjectHandles` skips
    //: WB_MAP_KINDS), and a zoom past the size flipped the class on all 500
    //: topics of a map in one frame, 110 to 122ms of restyle at 4x (mapcpu).
    const tiny = !WB_MAP_KINDS.has(d.kind) && ((d.width || WB_CARD_DEFAULT_SIZE.w) * k < WB_TINY_SCREEN_W || (d.height || WB_CARD_DEFAULT_SIZE.h) * k < WB_TINY_SCREEN_H);
    //: Mid-zoom the marks wait for the settle's full cull: crossing the size flips hundreds of
    //: topics' grips on one step (mapperf 500, worst zoom 29 to 96ms).
    if (!unlessDrawn && el.classList.contains("wb-tiny") !== tiny) el.classList.toggle("wb-tiny", tiny);
    const keep =
      el.classList.contains("wb-selected") ||
      el.classList.contains("dragging") ||
      (focused && focused !== document.body && el.contains(focused));
    const bw = d.width || WB_CARD_DEFAULT_SIZE.w;
    const bh = d.height || WB_CARD_DEFAULT_SIZE.h;
    const cull = !keep && outside(d.x, d.y, bw, bh);
    if (el.classList.contains("wb-culled") === cull) continue;
    //: A topic a drop left where it was, off screen (`wbMapDragLayer.close`), is placed as it comes on.
    if (!cull && el._wbPlaceLater) {
      el._wbPlaceLater = false;
      el.style.transform = wbItemTransform(d);
    }
    el.classList.toggle("wb-culled", cull);
  }
  //: A map's tree lines, by the box of their two ends: a line with one end on
  //: screen is on screen. `display: none` is right for these: nothing ever
  //: measures a line's element, only its ends.
  const edges = wbInstances.query("#wb-zoom-group .wb-map-edges");
  const cache = edges?._wbMapEdges;
  if (cache instanceof Map && cache.size) {
    const byId = new Map((wbState.objects || []).map((o) => [o.id, o]));
    for (const [key, held] of cache) {
      const cut = key.indexOf(":");
      const a = byId.get(Number(key.slice(0, cut)));
      const b = byId.get(Number(key.slice(cut + 1)));
      if (!a || !b) continue;
      const left = Math.min(a.x, b.x);
      const top = Math.min(a.y, b.y);
      const right = Math.max(a.x + (a.width || 0), b.x + (b.width || 0));
      const bottom = Math.max(a.y + (a.height || 0), b.y + (b.height || 0));
      const cull = outside(left, top, right - left, bottom - top);
      if (held.wrap.classList.contains("wb-culled") === cull) continue;
      //: A line a drop left undrawn off screen is drawn as it comes on (`wbUpdateMapEdges`, `onScreen`).
      if (!cull && held.path._wbMoved) wbUpdateMapEdges.drawHeld([held.path]);
      held.wrap.classList.toggle("wb-culled", cull);
    }
  }
}

//: Whether a box lies outside the ground a cull drew (`wbCullNow.drawn`, board
//: units), padded by half its larger side, so a rotated item's corners and a
//: card taller than its stored height are both inside it. No ground: inside.
//: A property rather than a name of its own (the global-scope ratchet).
wbCullNow.outside = (drawn, x, y, bw, bh) => {
  if (!drawn) return false;
  const pad = Math.max(bw, bh) / 2;
  return x + bw + pad < drawn.x0 || x - pad > drawn.x1 || y + bh + pad < drawn.y0 || y - pad > drawn.y1;
};

window.addEventListener("resize", wbScheduleCull);

//: A card's default size before a resize ever sets `width`/`height`
//: explicitly: the CSS auto-size every card used before resize existed,
//: and the same figure this file's own drop-centring/link-anchor math has
//: assumed all along (see the drop handler and `dragStart`'s own comments).
const WB_CARD_DEFAULT_SIZE = { w: 250, h: 150 };

function wbSyncGridToTransform(transform) {
  const el = wbInstances.container();
  if (!el) return;
  const t = transform || d3.zoomTransform(el);
  el.style.setProperty("--wb-grid-size", `${WB_GRID_SPACING * t.k}px`);
  el.style.setProperty("--wb-grid-offset-x", `${t.x}px`);
  el.style.setProperty("--wb-grid-offset-y", `${t.y}px`);
  //: **And the inverse scale, for anything that must not grow with the board.**
  //: The grid is not the only thing that has to be told what the zoom is. A
  //: grip is a target for a finger rather than part of the drawing, and
  //: measured on a real board, every handle on this canvas was 20px across at
  //: 2x and 5px at 0.5x: the card handles ride `#wb-html-layer`'s CSS scale,
  //: and the sketch and link handles are SVG geometry inside `#wb-zoom-group`,
  //: so both kinds are multiplied by `k`. One `scale(1 / k)` on the handle
  //: cancels that exactly, which is what `--wb-inv-zoom` is for (see the grip
  //: rules in 07-whiteboard-misc.css).
  //:
  //: Published here, once per zoom frame, rather than read per element:
  //: `d3.zoomTransform` per handle would put work back into the pan path this
  //: file has twice been cleared of, and one custom property reaches all
  //: twenty-odd of them through inheritance.
  //: **Only when the scale has changed, and once the zoom has come to rest.**
  //: This one inherits (every grip reads it), so each write re-styles the
  //: whole board: traced on a 60-topic map, a ctrl-wheel zoom spent 1,448ms
  //: re-styling 1,713 elements per step. A pan does not change `k` and
  //: writes nothing; a zoom writes once, 120ms after its last step, so the
  //: grips ride the board's scale for the length of the gesture and snap to
  //: their true size when it stops.
  //: Per board (L-whiteboard-56): an embed keeps its own scale, value and timer.
  const inst = wbInstances.active;
  const inv = String(1 / (t.k || 1));
  clearTimeout(inst.invTimer);
  if (inst.invZoom === inv) return;
  //: **"Stops" is the zoom's settle, not a 120ms gap** (L-mindmap-17). One
  //: publish re-styles every grip on the board (2,000 at 500 topics, 70 to
  //: 180ms), and a slow pinch on a big map has steps more than 120ms apart,
  //: so the publish landed inside the gesture: mapperf's worst zoom step at
  //: 500 topics, 320ms, was one. It waits for the same quiet as the cull.
  inst.invTimer = setTimeout(() => wbPublishInvZoom(el, inv, inst), wbZoomSettle.ms);
}

//: **Written onto the grips, not inherited down the whole board** (INBOX
//: 431). Even once per zoom, the write above re-styled every element under
//: the container, because an inherited custom property changed at the top of
//: it: measured on a 150-topic map (4,212 elements) at a 4x throttle, 290ms
//: for one write, and the largest single frame of every fit, the overview's
//: included. A rule in a constructed sheet that names the grips sets the
//: property on them alone, so a change re-styles what matches it: 40ms on
//: the same map. A constructed sheet because the CSP refuses an injected
//: `<style>` (as `applyCustomCss` in settings.js found). The selectors are
//: every rule in 07-whiteboard-misc.css that reads the property, and
//: `tests/test_wb_navigator_cost.py` keeps the two lists the same.
const WB_INV_ZOOM_GRIPS = [
  ".wb-object-frame .wb-frame-title",
  ".wb-map-edge-end",
  ".wb-comment-pin",
  ".wb-lock-pin",
  ".wb-resize-handle",
  ".wb-rotate-handle",
  ".wb-sketch-resize-handle",
  ".wb-link-endpoint-handle",
  ".wb-link-bend-handle",
  ".wb-link-waypoint-handle",
  ".wb-link-waypoint-add",
  ".wb-clone-grip",
  ".wb-map-edge-handle",
  ".wb-map-resize-grip",
  ".wb-map-actions",
  //: Their small-zoom and downward-flow placements (L360) read it too.
  "#whiteboard-container[data-wb-zoom-far] .wb-map-actions",
  "#whiteboard-container .wb-map-node[data-flow=down] .wb-map-actions",
  ".wb-embed[data-wb-zoom-far] .wb-map-actions",
  ".wb-embed .wb-map-node[data-flow=down] .wb-map-actions",
  ".wb-map-collapse",
  ".wb-map-count",
  ".wb-sketch-rotate-handle",
  ".wb-rotate-handle-stem",
];

//: **The board's layers are rasterised again once a zoom has settled**
//: (INBOX 791, "labels look pixelated"). A layer promoted with `will-change:
//: transform` keeps the raster it was first painted at, and a compositor
//: that does not re-raster on a later scale change draws a link label, which
//: is SVG text, as a stretched bitmap. Dropping the hint for one frame and
//: restoring the sheet's own makes the next paint at the current scale; all
//: three go in the same frame so the pan pipelines stay together.
function wbRefreshRaster(el) {
  const layers = ["wb-html-layer", "wb-svg-layer", "wb-overlay-layer"]
    .map((id) => el.querySelector(`#${id}, [data-wb-layer="${id}"]`)).filter(Boolean);
  for (const layer of layers) layer.style.willChange = "auto";
  requestAnimationFrame(() => {
    for (const layer of layers) layer.style.willChange = "";
  });
}

function wbPublishInvZoom(el, inv, inst = wbInstances.page) {
  inst.invZoom = inv;
  wbRefreshRaster(el);
  //: Below half zoom a topic's link button goes (INBOX 816): `inv` is 1 / zoom.
  el.toggleAttribute("data-wb-zoom-far", Number(inv) > 2);
  //: The clone arrows stand a fixed number of screen pixels off their sides.
  wbLayoutCloneGrips();
  const supported =
    typeof CSSStyleSheet !== "undefined"
    && "replaceSync" in CSSStyleSheet.prototype
    && "adoptedStyleSheets" in Document.prototype;
  if (!supported) {
    el.style.setProperty("--wb-inv-zoom", inv);
    return;
  }
  if (!wbInvZoomSheet) {
    wbInvZoomSheet = new CSSStyleSheet();
    document.adoptedStyleSheets = [...document.adoptedStyleSheets, wbInvZoomSheet];
  }
  wbInvZoomSheet.replaceSync(wbInvZoomRules());
}

//: The page board's rule, then one per embed, scoped to its box: `:is()` takes
//: its most specific argument's weight (an id), so an embed's own scale wins
//: over the page's inside it (L-whiteboard-56).
function wbInvZoomRules() {
  //: **A topic's action row takes it only while it shows** (mapcpu 500 at 4x):
  //: every topic has one, `visibility: hidden` until the topic is pointed at,
  //: selected or focused (library-lazy.css), and naming the bare row re-styled
  //: all 500 rows and their buttons on each publish, the zoom's 60 to 80ms task.
  //: Named by those states, a publish re-styles the row on screen; a hidden row
  //: keeps the root's 1, which nothing sees.
  const WB_INV_ZOOM_SHOWN = [
    ".wb-map-node:is(:hover, .wb-selected, :focus-visible) .wb-map-actions",
    ".wb-map-actions:focus-within",
  ];
  const grips = [...WB_INV_ZOOM_GRIPS.filter((sel) => !sel.endsWith(".wb-map-actions")), ...WB_INV_ZOOM_SHOWN].join(", ");
  return wbInstances.list.map((inst) => (inst.container
    ? `[data-wb-embed="${inst.key}"] :is(${grips}) { --wb-inv-zoom: ${inst.invZoom}; }`
    : `${grips} { --wb-inv-zoom: ${inst.invZoom}; }`)).join("\n");
}

function wbGridType() {
  return prefs.get("wb-grid", null) || "none";
}

function wbSnapOn() {
  // Snapping without a visible grid is a mystery, not a feature, the
  // toggle stays honest by only applying while a grid is actually shown.
  return prefs.get("wb-snap", null) === "on" && wbGridType() !== "none";
}

//: Round a board coordinate to the nearest grid intersection, when snap is
//: on. A no-op otherwise, so every call site can use it unconditionally.
//: `bypass` (asked for directly: Alt held during a drag temporarily
//: releases the grid lock, the same convention Figma/Illustrator use) skips
//: the rounding for just this one call, without needing the snap toggle
//: itself touched.
//: Not a finite number is 0 (B33): NaN is invalid where used, not where set.
function wbSnap(value, bypass) {
  if (!Number.isFinite(value)) return 0;
  return wbSnapOn() && !bypass ? Math.round(value / WB_GRID_SPACING) * WB_GRID_SPACING : value;
}

//: Smart alignment guides while dragging (asked for directly: "the
//: recognisable popup alignment guides... draw.io and Microsoft
//: PowerPoint have... dotted alignment rule guides... subtly snap"). Scoped
//: to cards and objects as both the dragged item and the things it aligns
//: against: sketches are freehand strokes, not the kind of rectangular
//: "object" this pattern is normally drawn against in the apps it's
//: modelled on. Independent per axis: an X-axis snap and a Y-axis snap can
//: both fire on the same frame (a corner aligning with another item's
//: corner), each drawing its own guide line.
//: Screen pixels, not board units: `wbAlignTol` divides by the zoom, so the
//: pull is the same distance under the pointer at 20% and at 400%.
const WB_ALIGN_SNAP_PX = 6;

function wbAlignTol() {
  const container = wbInstances.container();
  const k = container ? d3.zoomTransform(container).k : 1;
  return WB_ALIGN_SNAP_PX / (k || 1);
}

//: A box's axis-aligned bounds once rotated about its centre, so a tilted
//: card or object aligns by the edges it shows. Pure (node-tested).
function wbRotatedBounds(x, y, w, h, deg) {
  if (!deg) return { x, y, w, h };
  const rad = (deg * Math.PI) / 180;
  const cos = Math.abs(Math.cos(rad)), sin = Math.abs(Math.sin(rad));
  const rw = w * cos + h * sin, rh = w * sin + h * cos;
  return { x: x + w / 2 - rw / 2, y: y + h / 2 - rh / 2, w: rw, h: rh };
}

// whiteboard-ctxmenu.js: whiteboard-ctxmenu.js: the right-click and long-press menu for a selection. (moved out, L286).
//: **One way to hold a pointer for a drag** (L271). The board's raw pointer
//: drags (marquee, placing a box, the selection drag, a port's connector,
//: the lasso, the navigator's frame) each took capture in its own try block
//: and ended on its own pair of window listeners. Capture keeps the moves and
//: the release coming when the pointer leaves the container; a synthetic
//: press (a test, an assistive tool) has no live pointer to capture, and the
//: window listeners still end it. Item drags stay on d3.drag, which captures
//: for itself, and the right-press gate stays on mouse events because that is
//: what d3.zoom listens to.
//: Held on `wbBoardState`, so the pair adds no name to the shared scope.
wbBoardState.capture = (el, pointerId) => {
  try {
    el.setPointerCapture(pointerId);
  } catch {
    /* no live pointer: the gesture's window listeners end it */
  }
};

//: A gesture taken away (the browser's pointercancel, a lost capture) ends
//: the same way a release would.
wbBoardState.onGestureLost = (end) => {
  window.addEventListener("pointercancel", end);
  window.addEventListener("lostpointercapture", end);
};
