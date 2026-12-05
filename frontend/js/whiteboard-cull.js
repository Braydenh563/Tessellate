// whiteboard-cull.js: the board draws only what is near the window (content-visibility culling, the zoom settle).
// Split out of whiteboard-view.js (LEDGER L624, the 800-line bar); loads right after it, plain top-level
// functions called at run time; its one load-time line hooks the window's resize.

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
