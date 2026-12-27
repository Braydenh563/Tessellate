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
//: `.wb-handle-frame`: a lone item's grips sit there, outside the item (L-whiteboard-121).
function wbIsBareCanvas(target) {
  return !target?.closest?.(
    ".node-card, .sketch-group:not(.wb-link-sketch), .wb-object,"
    + " .wb-sketch-handle-group, .wb-resize-handle, .wb-handle-frame",
  );
}

//: Whether the view is where the last "Fit everything" put it (INBOX 792):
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

//: The resize phase (prefs.js): the cache is dropped in the frame after a resize, before any layout read of the next.
onViewportResize({ write: wbClearCanvasRectCache });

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
  //: **Kept, not read each frame** (L-whiteboard-144): the read made the browser restyle inside this callback and
  //: again in the frame's own rendering step (two style passes a frame in a 250-topic trace at 4x, 3 to 8ms the first).
  const size = drag
    ? { width: drag.width, height: drag.height }
    : container ? wbZoomFrameWork.size(container) : null;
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

//: The canvas size, read once and kept; a resize reads it again in the shared size observer's read phase (prefs.js),
//: where layout is already clean, so no frame pays for the read. The observer's first report (on `observe`) must
//: refresh, never drop, what was kept: dropped, every zoom step read again (reads144.js). On the frame's own name,
//: so the shared scope does not grow.
wbZoomFrameWork.size = (container) => {
  const kept = wbZoomFrameWork.kept;
  if (kept && kept.el === container) return kept;
  const width = container.clientWidth;
  const height = container.clientHeight;
  //: A hidden board measures 0: read again next time, not kept.
  if (!width || !height || typeof ResizeObserver === "undefined") return { width, height };
  wbZoomFrameWork.sizeJob ||= {
    read: () => {
      const now = wbZoomFrameWork.kept;
      if (!now) return;
      now.width = now.el.clientWidth;
      now.height = now.el.clientHeight;
      if (!now.width || !now.height) wbZoomFrameWork.kept = null;
    },
  };
  if (kept) observeSize.stop(kept.el, wbZoomFrameWork.sizeJob);
  wbZoomFrameWork.kept = { el: container, width, height };
  observeSize(container, wbZoomFrameWork.sizeJob);
  return wbZoomFrameWork.kept;
};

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
    presets: [25, 50, 75, 100, 150, 200, 400, { label: "Fit everything", title: "Ctrl+0", run: () => wbZoomToFit() }, { label: "Zoom to the selection", title: "Shift+2", run: () => wbRunCommand("zoom-selection") }],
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
  ".wb-comment-ring",
  ".wb-resize-handle",
  ".wb-rotate-handle",
  ".wb-sketch-resize-handle",
  ".wb-link-endpoint-handle",
  ".wb-link-bend-handle",
  ".wb-link-waypoint-handle",
  ".wb-link-waypoint-add",
  ".wb-clone-grip",
  ".wb-handle-frame.wb-tiny",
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
  //: Their 44 px touch areas on a phone (L-whiteboard-138): listed as readers, but they take the value from the
  //: row or chevron they belong to, so `wbInvZoomRules` leaves them out of the sheet.
  ".wb-map-actions > button:not(#wb-map-actions-row)::after",
  ".wb-map-actions > button:not(#wb-map-actions-row).wb-map-add::after",
  ".wb-map-actions > button:not(#wb-map-actions-row).wb-map-ref::after",
  "#whiteboard-container .wb-map-node-mirrored:not([data-flow=down]) > .wb-map-actions > button:not(#wb-map-actions-row)::after",
  ".wb-embed .wb-map-node-mirrored:not([data-flow=down]) > .wb-map-actions > button:not(#wb-map-actions-row)::after",
  "#whiteboard-container .wb-map-node[data-flow=down] .wb-map-actions > button:not(#wb-map-actions-row)::after",
  ".wb-embed .wb-map-node[data-flow=down] .wb-map-actions > button:not(#wb-map-actions-row)::after",
  ".wb-map-collapse::after",
  ".wb-map-down .wb-map-collapse::after",
  ".wb-map-node[data-look=calm] > .wb-map-count",
  ".wb-map-node[data-look=calm] > .wb-map-count::after",
  ":is(#whiteboard-container, .wb-embed) .wb-map-node-mirrored > .wb-map-actions",
  ":is(#whiteboard-container, .wb-embed)[data-wb-zoom-far] .wb-map-node[data-look=calm]:not([data-flow=down]) > .wb-map-actions",
  ":is(#whiteboard-container, .wb-embed)[data-wb-zoom-far] .wb-map-node-mirrored[data-look=calm]:not([data-flow=down]) > .wb-map-actions",
  ":is(#whiteboard-container, .wb-embed)[data-wb-zoom-far] .wb-map-node.wb-map-leaf[data-look=calm]:not([data-flow=down]) > .wb-map-actions",
  ":is(#whiteboard-container, .wb-embed)[data-wb-zoom-far] .wb-map-node-mirrored.wb-map-leaf[data-look=calm]:not([data-flow=down]) > .wb-map-actions",
  //: A task box's and a note mark's reach (L-ui-modernisation-442).
  ".wb-map-task::after",
  ".wb-map-link::after",
  ".wb-map-note::after",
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
//: **Two frames, not one** (the owner, 2026-12-23: a slide's words "low quality"): the next frame's callback runs
//: before that frame is painted, so one frame put the hint back before any paint had gone without it.
function wbRefreshRaster(el) {
  const layers = ["wb-html-layer", "wb-svg-layer", "wb-overlay-layer"]
    .map((id) => el.querySelector(`#${id}, [data-wb-layer="${id}"]`)).filter(Boolean);
  for (const layer of layers) layer.style.willChange = "auto";
  requestAnimationFrame(() => requestAnimationFrame(() => {
    for (const layer of layers) layer.style.willChange = "";
  }));
}

//: Below half zoom a topic's link button goes (INBOX 816: `inv` is 1 / zoom), and as early as a map's own levels are
//: too close for both (28 screen pixels, 48 under a finger; a compact calm map's 34 board pixels, L-mindmap-10800). Under
//: 14 even the one + does not fit beside a topic with children.
function wbMarkZoomFar(el, inv = 1) {
  //: Compact only: at normal spacing the pair keeps its half-zoom rule.
  const gap = window.wbIsMap?.() && wbMapSpacing() < 1 ? wbMapSpacing.gap("depth") / inv : Infinity;
  el.toggleAttribute("data-wb-zoom-far", Number(inv) > 2 || gap < (window.matchMedia?.("(pointer: coarse)").matches ? 48 : 28));
  el.toggleAttribute("data-wb-map-tight", gap < 14);
}

//: A change of spacing moves no zoom, so the map's render asks again.
wbMarkZoomFar.again = () => {
  if (wbIsMap() && wbInstances.container()) wbMarkZoomFar(wbInstances.container(), wbInstances.page.invZoom);
};

function wbPublishInvZoom(el, inv, inst = wbInstances.page) {
  inst.invZoom = inv;
  wbRefreshRaster(el);
  wbMarkZoomFar(el, inv);
  //: The clone arrows stand a fixed number of screen pixels off their sides.
  wbLayoutCloneGrips();
  window.wbPaintCommentMarks?.zoomed?.();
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
  //: Which grips the selected topic's buttons lie over changes with the zoom.
  const held = window.wbIsMap?.() ? wbSelectedMapNode() : null;
  if (held) wbSyncMapEdgeHandles.under(held.id);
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
  //: A row's buttons, the chevron's touch area and the count's inherit from what they belong to, so naming them would re-style
  //: every hidden row's buttons too.
  const inherits = (sel) => sel.includes(".wb-map-actions") || /\.wb-map-(collapse|count)::/.test(sel);
  const all = [...WB_INV_ZOOM_GRIPS.filter((sel) => !inherits(sel)), ...WB_INV_ZOOM_SHOWN];
  const grips = all.join(", ");
  //: `:is()` drops a pseudo-element, so an embed names a `::after` outside it.
  const parts = all.filter((sel) => sel.includes("::"));
  return wbInstances.list.map((inst) => (inst.container
    ? `[data-wb-embed="${inst.key}"] :is(${grips})${parts.map((sel) => `, [data-wb-embed="${inst.key}"] ${sel}`).join("")} { --wb-inv-zoom: ${inst.invZoom}; }`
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
