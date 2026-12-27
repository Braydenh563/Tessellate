// The blended design's Graph (design/blend/system.md, "Graph"): two ways to see one notebook. **Land** is the Dashboard's own
// tiles, one a note, each subject one piece of ground that never moves, so a place learned there is a place known here;
// **Free** is the app's map, where the links pull the notes about. Both open a note in the same panel at the side, and both
// are looked through from the box. Comes with the Graph's own files (`LAZY_MODULES.graph`); the map, its panel, its traces
// and its menus are the app's.
(() => {
  const NAMED = 50; // a tile this large, from middle to corner, has room for its note's name
  const MOST = 3000; // tiles; past it a tile stands for a few
  const state = {
    free: prefs.get("graph-way", "land") === "free",
    links: prefs.get("graph-land-links", "0") === "1",
    fresh: prefs.get("graph-land-new", "0") === "1",
    notes: [], byId: new Map(), joined: new Map(), at: new Map(), at1: { k: 1, x: 0, y: 0 },
    land: null, drawn: "", over: null, on: null, home: { x: 0, y: 0 }, marks: [], named: new Map(), lit: null,
  };
  const paired = matchMedia("(min-width: 1100px)"); // the side column stands beside the ground
  const card = $("graph-card");
  const popup = $("graph-popup");
  const elsewhere = () => Boolean(graphFocusModeId) || Boolean(window.graphPeople?.on);
  const isLand = () => !state.free && !elsewhere();
  const words = blend.el("div", "blend-words blend-ways");
  const ground = blend.el("div", "blend-ground");
  const svg = blend.svg("svg", { tabindex: 0, role: "application" });
  const names = blend.el("div", "blend-ground-names");
  const tip = blend.el("div", "blend-ground-tip", blend.el("b", ""), blend.el("span", ""));
  names.ariaHidden = tip.ariaHidden = "true"; // the svg says it: `say`
  ground.append(svg, names, tip);
  const subject = (n) => (n.category && n.category !== "Uncategorised" ? n.category : "Unfiled");
  const hex = (name) => {
    const mark = blend.el("i", "blend-hex");
    mark.style.setProperty("--subject", categoryDotColour(name));
    return mark;
  };

  // --- what there is -----------------------------------------------------------------------------------------------------
  //: The map's own answer, before its filters: every note, and what joins them. Oldest first, as the Dashboard lays them.
  const keep = ({ nodes, edges }) => {
    if (elsewhere()) return;
    const mine = nodes.filter((n) => !n.isGroup && GraphCanvasKit.gcIsNote(n));
    state.notes = mine.map((n) => ({ id: n.id, name: n.preview || "Untitled note", subject: subject(n), at: parseServerTime(n.created_at), node: n })).sort((a, b) => a.at - b.at);
    state.byId = new Map(state.notes.map((n) => [n.id, n]));
    state.joined = new Map(state.notes.map((n) => [n.id, new Set()]));
    state.count = 0;
    for (const e of edges || []) {
      const [a, b] = [e.source?.id ?? e.source, e.target?.id ?? e.target];
      if (e.kind === "similar" || e.kind === "map" || a === b || !state.byId.has(a) || !state.byId.has(b)) continue;
      state.count += 1;
      state.joined.get(a).add(b);
      state.joined.get(b).add(a);
    }
    state.stamp = `${state.count} ${state.notes.map((n) => `${n.id}${n.subject}${n.name}`).join("|")}`;
    draw();
    aside();
    beside();
  };
  const near = (id) => [...(state.joined.get(id) || [])].map((x) => state.byId.get(x)).filter(Boolean);

  // --- the land ----------------------------------------------------------------------------------------------------------
  const zoom = d3.zoom().clickDistance(6).wheelDelta(zoomWheelDelta).on("zoom", (e) => moved(e.transform));
  const view = d3.select(svg);
  //: What the page stands on keeps clear of the words above it and the signs at its foot.
  const inset = () => (blend.wide.matches ? { x: blend.two.matches ? 64 : 32, r: 32, y: 8, b: 72 } : { x: 12, r: 12, y: 8, b: 8 });
  const seen = (t) => t.notes.some((n) => !graphHiddenCategories.has(n.node.category) && !($("graph-hide-orphans")?.checked && !state.joined.get(n.id).size));
  const draw = () => {
    const [W, H] = [ground.clientWidth, ground.clientHeight];
    if (!isLand() || !W || H < 80) return;
    const stamp = `${W} ${H} ${state.links} ${state.stamp} ${[...graphHiddenCategories].join()} ${$("graph-hide-orphans")?.checked} ${resolvedTheme()}`;
    if (stamp === state.drawn) return mark();
    state.drawn = stamp;
    const m = inset();
    const land = (state.land = blend.land(state.notes, W - m.x - m.r, H - m.y - m.b, { most: MOST, small: 5 }));
    Object.assign(state, { W, H, home: { x: m.x, y: m.y }, marks: [], at: new Map() });
    for (const t of land.tiles) for (const n of t.notes) state.at.set(n.id, t);
    svg.replaceChildren();
    svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
    svg.setAttribute("aria-label", `${counted()}, a tile each, gathered by subject. Arrow keys move, Enter opens, plus and minus zoom, 0 shows it all.`);
    state.tiles = blend.svg("g", {}, svg);
    blend.land.draw(state.tiles, land);
    for (const t of land.tiles) (t.gone = !seen(t)), t.shape.classList.toggle("is-gone", t.gone);
    if (state.links) blend.svg("path", { class: "blend-joins is-all", d: every() }, state.tiles);
    state.joins = blend.svg("path", { class: "blend-joins" }, svg);
    state.dots = blend.svg("g", { class: "blend-ground-dots" }, svg);
    state.words = blend.svg("g", { class: "blend-ground-subjects" }, svg);
    const shown = { ...land, patches: land.patches.filter((p) => p.own.some((t) => !t.gone)) };
    blend.land.write(state.words, blend.land.names(shown, { W: W - m.x - m.r, H: H - m.y - m.b, size: W < 500 ? 15 : blend.land.is.name }), toSubject);
    names.replaceChildren();
    state.named.clear();
    zoom.extent([[0, 0], [W, H]]).translateExtent([[-W / 4, -H / 4], [W * 1.25, H * 1.25]]).scaleExtent([1, Math.max(3, 96 / land.r)]);
    hands(land);
    mark();
    moved(d3.zoomTransform(svg));
  };
  const every = () => {
    let d = "";
    for (const [id, to] of state.joined) for (const other of to) {
      const [a, b] = [state.at.get(id), state.at.get(other)];
      if (id < other && a !== b && seen(a) && seen(b)) d += blend.land.curve(a, b);
    }
    return d;
  };
  //: Where a tile is on the page now.
  const spot = (t) => ({ x: (t.x + state.home.x) * state.at1.k + state.at1.x, y: (t.y + state.home.y) * state.at1.k + state.at1.y });
  //: The ground moves under the hand; its names keep their size, and give way to the notes' own once a tile can hold one.
  const moved = (at1) => {
    state.at1 = at1;
    if (!state.land) return;
    const { k, x, y } = at1;
    const { home, land } = state;
    state.tiles.setAttribute("transform", `translate(${x} ${y}) scale(${k}) translate(${home.x} ${home.y})`);
    for (const word of state.words.children) {
      const [first, last] = [word.firstChild, word.lastChild];
      const [bx, by] = [Number(first.getAttribute("x")), (Number(first.getAttribute("y")) + Number(last.getAttribute("y"))) / 2];
      word.setAttribute("transform", `translate(${((k - 1) * bx + k * home.x + x).toFixed(1)} ${((k - 1) * by + k * home.y + y).toFixed(1)})`);
    }
    const close = land.r * k >= NAMED;
    const was = ground.classList.contains("is-close");
    if (ground.classList.toggle("is-close", close) !== was) tip.classList.remove("is-shown");
    write(close ? land.r * k : 0);
    thread();
    for (const [id, least] of [["graph-zoom-out", k <= 1.001], ["graph-zoom-in", k >= zoom.scaleExtent()[1] - 0.001]]) $(id).setAttribute("aria-disabled", String(least));
  };
  const write = (size) => {
    const now = new Set();
    if (size) for (const t of state.land.tiles) {
      const p = spot(t);
      if (t.gone || p.x < -size || p.y < -size || p.x > state.W + size || p.y > state.H + size) continue;
      now.add(t);
      let word = state.named.get(t);
      if (!word) names.append((word = blend.el("span", "", blend.el("b", "", t.note.name)))), word.classList.toggle("is-on", t === state.on), state.named.set(t, word);
      word.style.cssText = `width:${(size * 1.5).toFixed(1)}px;translate:${p.x.toFixed(1)}px ${p.y.toFixed(1)}px`;
    }
    for (const [t, word] of state.named) if (!now.has(t)) word.remove(), state.named.delete(t);
  };
  //: The lines from the note in hand to those it is joined to, or a path being traced.
  const path = () => {
    const on = state.on || state.over;
    if (graphTrace?.nodes) return graphTrace.nodes.map((n) => state.at.get(n.id)).filter(Boolean).slice(1).map((t, i) => [state.at.get(graphTrace.nodes[i].id), t]).filter(([a]) => a);
    return on ? [...new Set(on.notes.flatMap((n) => near(n.id)).map((n) => state.at.get(n.id)))].filter((t) => t && t !== on && !t.gone).map((t) => [on, t]) : [];
  };
  const thread = () => {
    const pairs = state.pairs || [];
    state.joins.setAttribute("d", pairs.map(([a, b]) => blend.land.curve(spot(a), spot(b))).join(""));
    const ends = [...new Set(pairs.flat().concat(state.on || []))];
    while (state.dots.children.length > ends.length) state.dots.lastChild.remove();
    ends.forEach((t, i) => {
      const dot = state.dots.children[i] || blend.svg("circle", {}, state.dots);
      const p = spot(t);
      const first = t === (state.on || state.over);
      for (const [key, value] of Object.entries({ cx: p.x.toFixed(1), cy: p.y.toFixed(1), r: Math.min(first ? 5 : 4.5, state.land.r * state.at1.k * 0.3).toFixed(1), class: t === state.on ? "is-on" : "" })) dot.setAttribute(key, value);
    });
    if (state.over) tipAt();
  };
  //: What each tile is just now: the one open, the ones it is joined to, the ones a search or a trace lights.
  const mark = () => {
    if (!state.land) return;
    for (const [el, cls] of state.marks) el.classList.remove(cls);
    state.marks = [];
    const put = (el, cls) => el && (el.classList.add(cls), state.marks.push([el, cls]));
    state.on = popup.classList.contains("hidden") && !state.peek ? null : state.at.get(Number(state.peek || graphPopupId)) || null;
    state.pairs = path();
    for (const t of state.pairs.flat()) t !== state.on && put(t.shape, "is-near");
    if (state.on) put(state.on.shape, "is-on"), put(state.on.shape.parentElement, "is-home"), put(state.named.get(state.on), "is-on");
    if (state.over) put(state.over.shape, "is-over");
    for (const end of [traceFromNode, traceToNode]) if (traceModeActive && end) put(state.at.get(end.id)?.shape, "is-near");
    if (state.lit) for (const id of state.lit) put(state.at.get(id)?.shape, "is-lit");
    ground.classList.toggle("is-finding", Boolean(state.lit));
    ground.classList.toggle("shows-new", state.fresh);
    thread();
  };
  const tipAt = () => {
    const p = spot(state.over);
    const up = state.land.r * state.at1.k + 8;
    const under = p.y - up < 64;
    tip.classList.toggle("is-under", under);
    tip.style.translate = `${Math.max(tip.offsetWidth / 2 + 8, Math.min(state.W - tip.offsetWidth / 2 - 8, p.x)).toFixed(0)}px ${(under ? p.y + up : p.y - up).toFixed(0)}px`;
  };
  const say = (t) => {
    const to = near(t.note.id).length;
    const more = t.notes.length - 1;
    return [t.note.subject, to ? `joined to ${to}` : "not joined to anything", more && `and ${more} more on this tile`].filter(Boolean).join(", ");
  };
  const over = (t, keyed) => {
    if (t === state.over) return;
    state.over = t;
    if (t) (tip.firstChild.textContent = t.note.name), (tip.lastChild.textContent = say(t));
    const own = t && state.named.get(t)?.firstChild;
    tip.classList.toggle("is-shown", Boolean(t) && (t !== state.on || keyed) && !(own && own.scrollHeight <= own.clientHeight + 1));
    mark();
    if (keyed && t) into(t), announce(`${t.note.name}. ${say(t)}.`);
  };
  //: A tile off the edge is brought in, and no further than it needs.
  const into = (t, pad = 60) => {
    const p = spot(t);
    const need = (v, size) => (v < pad ? pad - v : v > size - pad ? size - pad - v : 0);
    const [dx, dy] = [need(p.x, state.W - (blend.wide.matches && !paired.matches && !popup.classList.contains("hidden") ? popup.offsetWidth : 0)), need(p.y, state.H)];
    if (dx || dy) graphGlide(view, zoom, "translateBy", [dx / state.at1.k, dy / state.at1.k], 200);
  };
  const raw = (t) => gcTab.byId?.get(t.note.id) || t.note.node;
  const press = (t, e) => {
    const p = spot(t);
    tip.classList.remove("is-shown");
    const box = svg.getBoundingClientRect();
    const at = { clientX: e?.clientX ?? box.x + p.x, clientY: e?.clientY ?? box.y + p.y, shiftKey: false, stopPropagation() {} };
    GraphCanvasKit.gcClickNode(at, raw(t));
  };
  //: The same hands as the Dashboard's tiles, told where the ground has been moved to.
  let hands = (land) => {
    const held = { tiles: [] };
    hands = (next) => (held.tiles = next.tiles.filter((t) => !t.gone));
    hands(land);
    blend.floor.hands(svg, {
      get tiles() { return held.tiles; },
      get r() { return state.land.r; },
      from: (x, y) => [(x - state.at1.x) / state.at1.k - state.home.x, (y - state.at1.y) / state.at1.k - state.home.y],
      pick: over, patch: () => {}, picked: () => state.over, open: press,
      first: () => state.on,
    });
    svg.addEventListener("click", (e) => {
      if (!e.target.closest(".blend-tile, .blend-patch-name") && state.on) state.peek ? peek(null) : closeGraphPopup();
    });
    svg.addEventListener("contextmenu", (e) => {
      e.preventDefault();
      if (state.over) GraphCanvasKit.gcShowNodeMenu(raw(state.over), e.clientX, e.clientY);
      else GraphCanvasKit.gcShowGroundMenu(e);
    });
    svg.addEventListener("keydown", (e) => {
      const step = { "+": 1.3, "=": 1.3, "-": 1 / 1.3 }[e.key];
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      if (step) graphZoomBy(step);
      else if (e.key === "0") graphFitWhole();
      else if (e.key === "Escape" && state.on) closeGraphPopup();
      else return;
      e.preventDefault();
    });
    view.call(zoom).on("dblclick.zoom", null);
  };
  //: Going to a subject brings its ground up to the size its notes' names can be read at, or as near as the page allows.
  const toSubject = (name) => {
    if (!isLand()) {
      const own = gcTab.nodes.filter((n) => subject(n) === name && Number.isFinite(n.x));
      if (own.length) fitGraphToView(graphSvg, graphZoom, own, graphDims.w, graphDims.h);
      return;
    }
    const own = state.land.patches.find((p) => p.name === name)?.own;
    if (!own) return;
    const [xs, ys] = [own.map((t) => t.x + state.home.x), own.map((t) => t.y + state.home.y)];
    const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
    const room = 2.4 * state.land.r;
    const k = Math.max(1, Math.min(zoom.scaleExtent()[1], (state.W * 0.92) / (x1 - x0 + room), (state.H * 0.86) / (y1 - y0 + room), (NAMED + 14) / state.land.r));
    graphGlide(view, zoom, "transform", [d3.zoomIdentity.translate(state.W / 2, state.H / 2).scale(k).translate(-(x0 + x1) / 2, -(y0 + y1) / 2)], 420);
    announce(`${name}, ${nounCount(own.length, "tile")}.`);
  };

  // --- one way or the other ----------------------------------------------------------------------------------------------
  const counted = () => `${nounCount(state.notes.length, "note")}, ${nounCount(state.count || 0, "link")}`;
  const way = (free) => {
    if (!free && window.graphPeople?.on) graphPeople.set(false);
    if (!free && graphFocusModeId) $("graph-focus-exit").click();
    if (state.free !== free) {
      state.free = free;
      prefs.set("graph-way", free ? "free" : "land");
    }
    sync();
  };
  for (const [key, word] of [["land", "Land"], ["free", "Free"]]) {
    const b = blend.button("", word, () => way(key === "free"));
    b.firstChild.remove();
    b.dataset.way = key;
    b.title = key === "land" ? "Every note, by subject" : "Notes pulled together by links";
    words.append(b);
  }
  const sync = () => {
    const land = isLand();
    card.dataset.way = land ? "land" : "free";
    for (const b of words.children) b.ariaPressed = String(b.dataset.way === card.dataset.way);
    $("graph-box").tabIndex = land ? -1 : 0;
    $("graph-options-toggle").setAttribute("aria-haspopup", land ? "menu" : "dialog");
    layout().classList.toggle("is-off", land);
    tip.classList.remove("is-shown");
    if (land) (state.drawn = ""), draw(); else if (GraphCanvasKit.gcZoomLimits && gcTab.svg) GraphCanvasKit.gcZoomLimits(d3.zoomTransform(gcTab.svg.node()).k);
  };
  const layout = () => $("graph-layout").closest(".select-shell") || $("graph-layout");
  const flip = (id) => {
    const box = $(id);
    box.checked = !box.checked;
    box.dispatchEvent(new Event("change", { bubbles: true }));
  };
  const shows = (opener) => blend.menu(opener, (item, line) => {
    const pick = (word, on, click) => item(`ph ph-${on ? "check" : "none"}`, word, { on, click });
    const own = (key, pref) => () => ((state[key] = !state[key]), prefs.set(pref, state[key] ? "1" : "0"), (state.drawn = ""), draw());
    pick("Every link", state.links, own("links", "graph-land-links"));
    pick("Notes with no links", !$("graph-hide-orphans").checked, () => flip("graph-hide-orphans"));
    pick("What is new", state.fresh, own("fresh", "graph-land-new"));
    line();
    for (const p of [...(state.land?.patches || [])].sort((a, b) => b.notes.length - a.notes.length)) {
      const key = p.notes[0].node.category;
      pick(p.name, !graphHiddenCategories.has(key), () => (graphHiddenCategories.has(key) ? graphHiddenCategories.delete(key) : graphHiddenCategories.add(key), renderGraph(), draw()));
    }
    line();
    item("ph ph-users", "People, in Free", { click: () => (way(true), graphPeople.set(true)) });
    item("ph ph-sliders-horizontal", "More ways to draw it", { click: () => (way(true), $("graph-options-toggle").click()) });
  });

  // --- the side of the page ----------------------------------------------------------------------------------------------
  //: With nothing chosen the side says what the ground is made of; each row goes there.
  const side = blend.el("aside", "blend-graph-side");
  side.ariaLabel = "What is on the graph";
  const row = (mark_, word, count, act) => {
    const b = blend.el("button", "blend-graph-row", mark_, blend.el("span", "", word), count);
    b.type = "button";
    b.addEventListener("click", act);
    return b;
  };
  const toNote = (note) => {
    const t = state.at.get(note.id);
    if (isLand() && t) return into(t, 120), press(t);
    const node = gcTab.byId?.get(note.id);
    if (!node) return;
    graphPanToNode(node);
    openGraphPopup({ ...graphNodeScreenPoint(node), stopPropagation() {} }, node);
  };
  const toRow = (n, count = "") => Object.assign(row(hex(n.subject), n.name, typeof count === "number" ? "" : count, () => toNote(n)), { className: "blend-graph-row is-note" });
  const aside = () => {
    //: While something is being looked for, the side is what was found. (A path being traced has the side to itself.)
    if (state.lit && !graphTrace) {
      const found = state.notes.filter((n) => state.lit.has(n.id)).reverse();
      side.replaceChildren(blend.el("h2", "", found.length ? `${nounCount(found.length, "note")} found` : "Nothing found"), ...found.slice(0, 60).map(toRow));
      return foot();
    }
    const tally = new Map();
    for (const n of state.notes) tally.set(n.subject, (tally.get(n.subject) || 0) + 1);
    const most = [...state.notes].map((n) => [n, state.joined.get(n.id).size]).filter(([, c]) => c > 1).sort((a, b) => b[1] - a[1]).slice(0, 5);
    side.replaceChildren(
      blend.el("h2", "", counted()),
      ...[...tally].sort((a, b) => b[1] - a[1]).map(([name, count]) => row(hex(name), name, blend.el("small", "", String(count)), () => toSubject(name))),
      ...(most.length ? [blend.el("h3", "", "Most joined"), ...most.map(([n, count]) => toRow(n, blend.el("small", "", String(count))))] : []),
    );
    foot();
  };
  //: The open note's own list: what it is joined to, each a press away.
  const joined = blend.el("section", "blend-joined");
  const beside = () => {
    const note = state.byId.get(Number(graphPopupId));
    if (note) popup.style.setProperty("--subject", categoryDotColour(note.subject));
    const list = note ? near(note.id) : [];
    joined.hidden = !list.length;
    joined.replaceChildren(blend.el("h3", "", "Joined to"), ...list.map(toRow));
  };
  //: **A phone keeps the ground.** A press names the note at the foot; its name opens the panel, Open opens the note.
  const under = blend.el("div", "blend-graph-foot");
  const peek = (id) => {
    state.peek = id;
    foot();
    mark();
  };
  const foot = () => {
    const note = state.peek && state.byId.get(state.peek);
    under.classList.toggle("has-note", Boolean(note));
    if (!note) return under.replaceChildren(blend.el("p", "", counted()));
    const to = near(note.id).length;
    const about = row(hex(note.subject), "", "", () => {
      const node = raw(state.at.get(note.id));
      peek(null);
      openGraphPopup.whole({ clientX: 0, clientY: innerHeight / 2, stopPropagation() {} }, node);
    });
    about.children[1].append(blend.el("b", "", note.name), blend.el("small", "", to ? `Joined to ${nounCount(to, "note")}` : note.subject));
    about.ariaLabel = `${note.name}, details`;
    under.replaceChildren(about, blend.button("", "Open", () => blend.open(note), "blend-graph-open"));
  };

  // --- the app's own, told about the land -------------------------------------------------------------------------------
  /* eslint-disable no-func-assign */
  const filled = window.graphFill;
  window.graphFill = (data) => {
    const whole = filled(data);
    keep(whole || data);
    return whole;
  };
  const zoomed = graphZoomBy;
  graphZoomBy = (factor) => (isLand() ? graphGlide(view, zoom, "scaleBy", [factor], 200) : zoomed(factor));
  const fitted = window.graphFitWhole;
  window.graphFitWhole = (...rest) => (isLand() ? graphGlide(view, zoom, "transform", [d3.zoomIdentity], 300) : fitted(...rest));
  const panned = graphPanToNode;
  graphPanToNode = (node) => {
    const t = isLand() && state.at.get(node.id);
    if (t) into(t, 120); else panned(node);
  };
  const lit = applyGraphHighlight;
  applyGraphHighlight = (cheap) => {
    lit(cheap);
    const query = $("graph-search").value.trim().toLowerCase();
    state.lit = query ? new Set(state.notes.filter((n) => graphNodeMatches(n.node, query)).map((n) => n.id)) : graphHighlightIds ? new Set(graphHighlightIds) : graphTrace ? new Set(graphTrace.ids) : null;
    const now = state.lit && [...state.lit].join();
    if (now !== state.found) (state.found = now), aside();
    if (isLand()) mark();
  };
  //: Each stop wears its subject; a route is told by its length, and why a stop follows is said in words.
  const read = renderTraceReadout;
  renderTraceReadout = (route) => {
    read(route);
    const said = $("graph-trace-result");
    [...said.querySelectorAll(".graph-trace-path > .graph-trace-note")].forEach((b, i) => b.style.setProperty("--subject", categoryDotColour(route.nodes[i]?.category || "Unfiled")));
    for (const chip of said.querySelectorAll(".graph-trace-route-chip")) {
      const word = chip.lastChild;
      chip.ariaLabel = word.textContent;
      word.textContent = word.textContent.split(" · ")[1];
    }
    for (const why of said.querySelectorAll(".graph-trace-connector-label")) why.textContent = why.textContent.replace(/ \+(\d+)$/, (_, n) => `, and ${nounCount(Number(n), "more reason")}`);
  };
  const traced = drawTrace;
  drawTrace = () => (traced(), applyGraphHighlight(true));
  //: The panel stands at the side of the page, (a phone: at its foot), so it is never placed, dragged or sized.
  placeGraphPopup = () => {
    popup.classList.remove("graph-popup-sheet", "graph-popup-away");
    for (const key of ["left", "top", "width", "height", "maxHeight"]) popup.style[key] = "";
  };
  const opened = openGraphPopup;
  openGraphPopup = (event, node) => (!blend.wide.matches && state.byId.has(node.id) && popup.classList.contains("hidden") ? peek(node.id) : opened(event, node));
  openGraphPopup.whole = opened;
  const acts = graphPopupActionList;
  graphPopupActionList = (entry) => acts(entry).map((a) => (a.key === "trace" && a.word === "Trace from here" ? { ...a, short: "Trace a path" } : a));
  renderGraphPopupActions.shown = ["open", "trace"];
  const went = window.focusGraphNode;
  window.focusGraphNode = (node, ...rest) => {
    const t = isLand() && state.at.get(node.id);
    if (!t) return went(node, ...rest);
    into(t, 120);
    over(t, true);
  };
  /* eslint-enable no-func-assign */

  let wire = () => {
    wire = () => {};
    $("graph-zoom").before(ground);
    card.append(side);
    $("graph-box").after(under);
    popup.append(joined);
    card.append($("graph-trace")); // a path reads down the side, step by step
    $("graph-trace").querySelector(".graph-trace-label").lastChild.data = "Trace a path";
    $("graph-view-section").prepend(...["graph-of", "graph-people-group"].map((id) => $(id).closest(".select-shell") || $(id)));
    const fit = $("graph-zoom-fit");
    fit.replaceChildren(blend.el("span", "", "Fit"));
    blend.watch(popup, { attributes: true, attributeFilter: ["class", "data-note-id"] }, () => (beside(), isLand() && mark(), state.on && into(state.on)));
    popup.querySelector(".graph-popup-head").addEventListener("pointerdown", (e) => e.stopImmediatePropagation(), true);
    $("graph-options-toggle").addEventListener("click", (e) => {
      if (!isLand()) return;
      e.stopImmediatePropagation();
      shows(e.currentTarget);
    }, true);
    //: The keys go back to the ground, not to the map under it.
    $("graph-box").addEventListener("focus", (e) => isLand() && e.target === $("graph-box") && (e.stopImmediatePropagation(), svg.focus({ preventScroll: true })), true);
    //: What only the map can draw is asked for on the map.
    $("graph-tour3d").addEventListener("click", () => way(true), true);
    $("graph-layout").addEventListener("change", () => state.free || way(true));
    new ResizeObserver(() => resizeNextFrame({ write: draw })).observe(ground);
    blend.watch(document.documentElement, { attributes: true, attributeFilter: ["data-mode"] }, () => isLand() && draw());
    blend.one.here.graph = ["Light these on the graph", (text) => {
      const field = $("graph-search");
      field.value = text;
      field.dispatchEvent(new Event("input", { bubbles: true }));
    }];
  };
  blend.graph = {
    arrive() {
      wire();
      if (!state.stamp && graphLate.fullNodes?.length) keep({ nodes: graphLate.fullNodes, edges: gcTab.edges });
      blend.shell.place();
      sync();
    },
    place(here) {
      const row_ = blend.wide.matches ? here.querySelector(":scope > .is-here") : words;
      if (blend.wide.matches) row_.prepend(words); else $("tab-graph").prepend(words);
      row_.append(blend.borrow(layout()), blend.borrow($("graph-options-toggle")));
      $("graph-options-toggle").querySelector(".graph-options-word").textContent = "Show";
    },
  };
})();
