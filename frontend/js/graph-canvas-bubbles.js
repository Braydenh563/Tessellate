// Tessellate: the graph canvas, one bubble per category when the map is zoomed out past reading a dot
// (GRAPH_PLAN, 2026-12-22; graph-canvas.js and its siblings).

(() => {
  const GC = window.GraphCanvasKit;
  const { gcCat, gcStill, gcTab } = GC;

  //: The share of the fitted scale the map is bubbles under: dots that small are texture. Zooming in past
  //: `GC_BUBBLE_LEAVE` brings the notes back; the gap keeps one wheel step from flickering between the two.
  const GC_BUBBLE_ENTER = 0.72;
  const GC_BUBBLE_LEAVE = 0.8;
  const GC_BUBBLE_READ = 7; //: The radius, in pixels, a middling dot has once a bubble is opened.
  const GC_BUBBLE_MIN_NOTES = 40;
  const GC_BUBBLE_FADE_MS = 160;

  function gcMiddleRadius(s) {
    if (s.middleR?.of === s.nodes) return s.middleR.r;
    const sizes = s.nodes.filter((n) => !n.isGroup).map((n) => n.r || 6).sort((a, b) => a - b);
    s.middleR = { of: s.nodes, r: sizes[sizes.length >> 1] || 6 };
    return s.middleR.r;
  }

  //: The scale at which the whole map just fits the room between the bars, with that room and the map's box.
  function gcWholeFit(s) {
    const { w, h } = s.dims;
    if (s.wholeFit?.of === s.nodes && s.wholeFit.w === w && s.wholeFit.h === h) return s.wholeFit;
    const box = { left: Infinity, right: -Infinity, top: Infinity, bottom: -Infinity };
    for (const n of s.nodes) {
      if (!Number.isFinite(n.x)) continue;
      box.left = Math.min(box.left, n.x); box.right = Math.max(box.right, n.x);
      box.top = Math.min(box.top, n.y); box.bottom = Math.max(box.bottom, n.y);
    }
    const inset = GC.gcFitInsets(s);
    const room = { w: w - inset.left - inset.right, h: h - inset.top - inset.bottom };
    const k = Math.min(1, (room.w * 0.92) / (box.right - box.left || 1), (room.h * 0.92) / (box.bottom - box.top || 1));
    return (s.wholeFit = { of: s.nodes, w, h, k, box, room });
  }

  //: **Zooming out goes past the bubbles, wherever the notes are now.** The floor was half of the fit measured
  //: before the layout came to rest, so at 2,000 notes the map stopped above the scale its bubbles start at.
  //: Measured again as a gesture starts; never so far that the whole map is a speck.
  const GC_ZOOM_OUT_SHARE = 0.6;
  function gcZoomFloor(s = gcTab) {
    if (s.size !== "full" || !s.zoom || !s.nodes.length) return;
    s.wholeFit = null;
    s.zoom.scaleExtent([Math.max(0.02, gcWholeFit(s).k * GC_ZOOM_OUT_SHARE), s.zoom.scaleExtent()[1]]);
  }

  //: Whether this frame is bubbles: the Force map at rest, with nothing on it that is about one note. A
  //: search, a trace, Focus, a selection, the keyboard's note and an open card each need the notes in sight.
  function gcBubblesWanted(s) {
    if (s.size !== "full" || s.layoutKind !== "force" || !s.userZoomed || s.fitCheck > 0 || s.revealAfterFit || s.layoutRunning) return false;
    if (s.dragNode || s.lasso || s.selected?.size || s.timeCutoff != null || graphFocusModeId || traceFromNode) return false;
    if (graphPopupId != null || graphKeyboardId != null || GC.gcEl("graph-bubbles")?.checked === false) return false;
    if (s.nodes.length < GC_BUBBLE_MIN_NOTES || GC.gcHighlight(s).active) return false;
    if ((s.transform?.k || 1) > gcWholeFit(s).k * (s.bubbles ? GC_BUBBLE_LEAVE : GC_BUBBLE_ENTER)) return false;
    return new Set(s.nodes.map((n) => n.category)).size > 1;
  }

  //: Where each bubble stands, in map units: its area is its share of the notes, its place its notes' own
  //: middle, drawn out to the box given and pushed clear of the others, so a category is found where it is.
  function gcBubblePlaces(groups, box, share = 0.3) {
    const total = groups.reduce((sum, g) => sum + g.count, 0) || 1;
    const w = box.right - box.left;
    const h = box.bottom - box.top;
    const least = Math.min(w, h) * 0.055;
    const cx = (box.left + box.right) / 2;
    const cy = (box.top + box.bottom) / 2;
    const spread = (key, middle, half) => {
      const far = Math.max(1, ...groups.map((g) => Math.abs(g[key] - middle)));
      for (const g of groups) g[key] = middle + ((g[key] - middle) / far) * Math.max(0, half);
    };
    for (const g of groups) g.r = Math.max(least, Math.sqrt((g.count / total) * w * h * share / Math.PI));
    const widest = Math.max(...groups.map((g) => g.r));
    spread("x", cx, w / 2 - widest);
    spread("y", cy, h / 2 - widest);
    const gap = (least * 0.21) / share;
    for (let step = 0; step < 240; step += 1) {
      let moved = 0;
      for (let i = 0; i < groups.length; i += 1)
        for (let j = i + 1; j < groups.length; j += 1) {
          const [a, b] = [groups[i], groups[j]];
          const dx = b.x - a.x || 0.01 * (j - i);
          const dy = b.y - a.y || 0.01;
          const far = Math.hypot(dx, dy);
          const over = a.r + b.r + gap - far;
          if (over <= 0) continue;
          moved += over;
          const share = over / far / 2;
          a.x -= dx * share; a.y -= dy * share;
          b.x += dx * share; b.y += dy * share;
        }
      for (const g of groups) {
        g.x = Math.min(box.right - g.r, Math.max(box.left + g.r, g.x));
        g.y = Math.min(box.bottom - g.r, Math.max(box.top + g.r, g.y));
      }
      if (moved < 0.5) break;
    }
    return groups;
  }

  //: The bubbles and the strongest ties between them: each category's two, by links in the notebook
  //: (`adj`, every link, whichever lines the notes' own map draws).
  function gcBubbles(s) {
    if (s.bubbleSet?.of === s.nodes) return s.bubbleSet;
    const by = new Map();
    for (const n of s.nodes) {
      if (n.isGroup || !Number.isFinite(n.x)) continue;
      const g = by.get(n.category) || { category: n.category, count: 0, x: 0, y: 0, ties: new Map() };
      g.count += 1; g.x += n.x; g.y += n.y;
      by.set(n.category, g);
      for (const id of s.adj.get(n.id) || []) {
        const to = s.byId.get(id)?.category;
        if (to !== undefined && to !== n.category) g.ties.set(to, (g.ties.get(to) || 0) + 1);
      }
    }
    const groups = [...by.values()].sort((a, b) => b.count - a.count);
    for (const g of groups) { g.x /= g.count; g.y /= g.count; }
    const ties = new Map();
    for (const g of groups)
      for (const [to, n] of [...g.ties].sort((a, b) => b[1] - a[1]).slice(0, 2))
        ties.set([g.category, to].sort().join("\n"), { a: g, b: by.get(to), n });
    //: The room in view as the bubbles come in, whatever the map's own shape: they are as large as fits.
    const { k, box, room } = gcWholeFit(s);
    const [w, h] = [room.w, room.h].map((side) => (side * 0.96) / (k * GC_BUBBLE_ENTER) / 2);
    const [x, y] = [(box.left + box.right) / 2, (box.top + box.bottom) / 2];
    gcBubblePlaces(groups, { left: x - w, right: x + w, top: y - h, bottom: y + h }, room.w < 600 ? 0.42 : 0.3);
    return (s.bubbleSet = { of: s.nodes, groups, ties: [...ties.values()] });
  }

  function gcBubbleAt(x, y, s = gcTab) {
    if (!s.bubbles) return null;
    return gcBubbles(s).groups.find((g) => Math.hypot(g.x - x, g.y - y) <= g.r) || null;
  }

  function gcBubbleText(ctx, g, k, tokens) {
    const name = g.category || "Unfiled";
    const size = Math.max(12, Math.min(20, g.r * k * 0.3));
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.font = `600 ${size / k}px ${tokens.font || "Inter, sans-serif"}`;
    const inside = ctx.measureText(name).width < g.r * 1.9;
    const y = inside ? g.y - (size * 0.55) / k : g.y + g.r + (size * 0.9) / k;
    ctx.lineJoin = "round";
    ctx.lineWidth = 3 / k;
    ctx.strokeStyle = tokens.card;
    const line = (text, at, colour) => {
      if (!inside) ctx.strokeText(text, g.x, at);
      ctx.fillStyle = colour;
      ctx.fillText(text, g.x, at);
    };
    line(name, y, tokens.ink);
    ctx.font = `400 ${12 / k}px ${tokens.font || "Inter, sans-serif"}`;
    line(nounCount(g.count, "note"), y + (size * 0.6 + 8) / k, tokens.ink);
  }

  function gcDrawBubbles(s, shown) {
    const { ctx } = s;
    const t = s.transform;
    const tokens = GC.s.gcTokens;
    const { groups, ties } = gcBubbles(s);
    ctx.save();
    ctx.setTransform(s.dpr * t.k, 0, 0, s.dpr * t.k, s.dpr * t.x, s.dpr * t.y);
    const most = Math.max(1, ...ties.map((tie) => tie.n));
    ctx.strokeStyle = tokens.muted;
    for (const { a, b, n } of ties) {
      const on = !s.hoverBubble || s.hoverBubble === a || s.hoverBubble === b;
      ctx.globalAlpha = shown * (on ? 0.4 : 0.12);
      ctx.lineWidth = (1 + 5 * (n / most)) / t.k;
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.lineTo(b.x, b.y);
      ctx.stroke();
    }
    for (const g of groups) {
      const colour = s.colourOf({ isGroup: true, category: g.category });
      ctx.beginPath();
      ctx.arc(g.x, g.y, g.r, 0, Math.PI * 2);
      ctx.globalAlpha = shown;
      ctx.fillStyle = tokens.card;
      ctx.fill();
      ctx.globalAlpha = shown * (s.hoverBubble === g ? 0.26 : 0.16);
      ctx.fillStyle = colour;
      ctx.fill();
      ctx.globalAlpha = shown;
      ctx.lineWidth = (s.hoverBubble === g ? 3 : 2) / t.k;
      ctx.strokeStyle = colour;
      ctx.stroke();
    }
    for (const g of groups) gcBubbleText(ctx, g, t.k, tokens);
    ctx.restore();
  }

  //: One bubble frame, and true, when the map is that far out. Coming in, what was drawn fades under them.
  function gcBubbleFrame(s) {
    if (s.paintMode) return false;
    const on = gcBubblesWanted(s);
    if (on !== Boolean(s.bubbles)) {
      s.bubbles = on;
      s.bubbleFrom = performance.now();
      s.hoverBubble = null;
      s.bubbleSet = s.wholeFit = null; //: Placed afresh each time out: the notes may have been moved since.
      if (on) {
        GC.gcHoverLayerHide(s);
        s.labelBoxes = [];
        s.hoveredId = null;
        GC.gcHoverChanged?.(null, s);
      } else s.canvas.classList.remove("graph-cat-hover");
    }
    if (!on) return false;
    s.baseKey = null;
    s.composed = false;
    const age = gcStill() ? 1 : Math.min(1, (performance.now() - s.bubbleFrom) / GC_BUBBLE_FADE_MS);
    s.ctx.save();
    s.ctx.setTransform(s.dpr, 0, 0, s.dpr, 0, 0);
    if (age >= 1) s.ctx.clearRect(0, 0, s.dims.w, s.dims.h);
    else {
      s.ctx.globalCompositeOperation = "destination-out";
      s.ctx.globalAlpha = 0.4;
      s.ctx.fillRect(0, 0, s.dims.w, s.dims.h);
    }
    s.ctx.restore();
    gcDrawBubbles(s, age);
    if (age < 1) GC.gcRequestDraw(s);
    return true;
  }

  //: The pointer's last move this frame, while the map is bubbles (`gcPointerHover` is the notes' own).
  function gcBubbleHover(s) {
    const event = s.pointerMove;
    s.pointerMove = null;
    if (!event || s.panning) return;
    const at = gcBubbleAt(...GC.gcWorldPoint(event, s), s);
    if (at === s.hoverBubble) return;
    s.hoverBubble = at;
    s.canvas.classList.toggle("graph-cat-hover", Boolean(at));
    s.canvas.title = at ? `Show the notes in ${at.category || "Unfiled"}` : "";
    GC.gcRequestDraw(s);
  }

  //: A press goes in to the category's own notes, near enough for them to be read.
  function gcBubbleOpen(g, s = gcTab) {
    const k = Math.max(gcWholeFit(s).k * 1.15, GC_BUBBLE_READ / gcMiddleRadius(s));
    const notes = s.nodes.filter((n) => n.category === g.category && Number.isFinite(n.x));
    const x = notes.reduce((sum, n) => sum + n.x, 0) / notes.length;
    const y = notes.reduce((sum, n) => sum + n.y, 0) / notes.length;
    const [w, h] = [(s.dims.w * 0.42) / k, (s.dims.h * 0.42) / k];
    gcCat.frame({ x0: x - w, x1: x + w, y0: y - h, y1: y + h }, s);
    announce(`${nounCount(g.count, "note")} in ${g.category || "Unfiled"}.`);
  }

  Object.assign(GC, { gcBubbleAt, gcBubbleFrame, gcBubbleHover, gcBubbleOpen, gcBubblePlaces, gcBubblesWanted, gcZoomFloor });
})();
