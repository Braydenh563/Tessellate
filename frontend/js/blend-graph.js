// The blended design's Graph (design/blend/system.md, "Graph"): one notebook, seen many ways. **Land** is the Dashboard's own
// tiles, one a note, each subject one piece of ground that never moves, so a place learned there is a place known here. Tree,
// Timeline and seven more are the same tiles set out differently (blend-ways.js), and they walk from one to the next. Web and
// the scenes are the app's map. Every one opens a note in the same panel at the side, and is looked through
// from the box. Comes with the Graph's own files (`LAZY_MODULES.graph`); the map, its panel, its traces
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
  const key = $("graph-scene-key"); // what a scene shows: said at the side, where every view says it
  const over_map = key.parentElement;
  const elsewhere = () => Boolean(graphFocusModeId) || Boolean(window.graphPeople?.on);
  //: What only the map can draw (documents, people named, tags, a colouring of your own) brings the map's own drawing back.
  const beyond = () => Boolean(document.querySelector("#graph-toggle-group input:checked:not(#graph-hide-orphans), #graph-groups > :not(.empty-line)")) || $("graph-colour").value !== "category";
  const way = () => (state.free ? $("graph-layout").value : "land");
  const isLand = () => !elsewhere() && (!state.free || Boolean(blend.ways[way()] && !state.map && !beyond()));
  const words = blend.el("div", "blend-words blend-ways");
  const ground = blend.el("div", "blend-ground");
  const svg = blend.svg("svg", { tabindex: 0, role: "application" });
  const names = blend.el("div", "blend-ground-names");
  const tip = blend.el("div", "blend-ground-tip", blend.el("b", ""), blend.el("span", ""));
  names.ariaHidden = tip.ariaHidden = "true"; // the svg says it: `say`
  ground.append(svg, names, tip);
  const subject = (n) => n.category || "Uncategorised";
  const hex = (name) => {
    const mark = blend.el("i", "blend-hex");
    mark.style.setProperty("--subject", categoryDotColour(name));
    return mark;
  };

  // --- what there is -----------------------------------------------------------------------------------------------------
  //: The map's own answer, before its filters: every note, and what joins them. Oldest first, as the Dashboard lays them.
  const keep = ({ nodes, edges }) => {
    //: People have the side to themselves: who they are, the most joined first.
    const people = window.graphPeople?.on ? nodes.filter((n) => n.type === "contact") : null;
    const turned = Boolean(people) !== Boolean(state.people);
    state.people = people;
    state.ties = edges || [];
    if (people || turned) sync();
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
  const zoom = d3.zoom().clickDistance(6).wheelDelta(zoomWheelDelta).on("zoom", (e) => moved(e.transform)).on("end", () => tell());
  const view = d3.select(svg);
  //: What the page stands on keeps clear of the words above it and the signs at its foot.
  const inset = () => (way() !== "land" && blend.wide.matches ? { x: blend.two.matches ? 64 : 32, r: blend.two.matches ? 48 : 32, y: 16, b: 76 } : blend.wide.matches ? { x: blend.two.matches ? 64 : 32, r: 32, y: 20, b: 72 } : { x: 12, r: 12, y: 8, b: 8 });
  const stays = (n) => !graphHiddenCategories.has(n.node.category) && !($("graph-hide-orphans")?.checked && !state.joined.get(n.id).size) && gcVisibleAtTime(n.node);
  const seen = (t) => t.notes.some(stays);
  //: What a view has beside its tiles: its lines and grounds under them, its headings and marks over them.
  const dress = (land) => {
    for (const t of land.tiles) {
      t.gone = !seen(t);
      t.shape.classList.toggle("is-gone", t.gone);
      if (t.change) t.shape.classList.add("is-change"), (t.shape.style.strokeWidth = land.r * 0.3);
    }
    for (const [list, kind] of [[land.strokes, "line"], [land.cells, "cells"], [land.grounds, "field"]]) for (const { name, d, width } of list || []) {
      const shape = blend.svg("path", { class: `blend-way-${kind}`, d });
      if (name) shape.style.setProperty("--subject", categoryDotColour(name));
      if (width) shape.style.strokeWidth = width;
      state.tiles.prepend(shape);
    }
    if (land.lines) state.tiles.prepend(blend.svg("path", { class: "blend-way-lines", d: land.lines }));
    if (land.bridges || state.links) state.tiles.prepend(blend.svg("path", { class: "blend-joins is-all", d: land.bridges || every() }));
    ground.classList.toggle("is-small", Boolean(land.small));
    ground.classList.toggle("is-written", Boolean(land.over));
    ground.classList.toggle("is-filled", Boolean(land.frames));
    state.told = blend.svg("g", { class: "blend-way-words" }, state.tiles);
    for (const h of land.heads || []) {
      const word = blend.svg("text", { class: "blend-patch-name", x: h.x, y: h.y + h.size * 0.35, "font-size": h.size }, state.told);
      word.style.textAnchor = h.side;
      word.textContent = h.words;
      if (!h.name) continue;
      word.dataset.subject = h.name;
      word.addEventListener("click", () => toSubject(h.name));
    }
    for (const at of land.marks || []) blend.svg("text", { class: "blend-way-mark", x: at.x, y: at.y, "font-size": 14 }, state.told).textContent = at.words;
  };
  const draw = () => {
    const [W, H] = [ground.clientWidth, ground.clientHeight];
    if (!isLand() || !W || H < 80) return;
    const stamp = `${W} ${H} ${state.links} ${state.stamp} ${[...graphHiddenCategories].join()} ${$("graph-hide-orphans")?.checked} ${resolvedTheme()} ${way()} ${$("graph-orbits")?.value} ${way() === "map" && graphLate.projection?.at}`;
    if (stamp === state.drawn) return mark();
    state.drawn = stamp;
    const m = inset();
    const from = whence();
    const set = blend.ways[way()];
    const own = set ? state.notes.filter(stays) : state.notes;
    const land = (state.land = set && own.length ? set(own, W - m.x - m.r, H - m.y - m.b, { joined: state.joined }) : blend.land(own, W - m.x - m.r, H - m.y - m.b, { most: MOST, small: 5 }));
    const turned = state.shown !== way();
    Object.assign(state, { W, H, home: { x: m.x, y: m.y }, marks: [], at: new Map(), shown: way(), over: null });
    for (const t of land.tiles) for (const n of t.notes) state.at.set(n.id, t);
    svg.replaceChildren();
    svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
    svg.setAttribute("aria-label", `${counted()}, a tile each. ${told()} Arrow keys move, Enter opens, plus and minus zoom, 0 shows it all.`);
    state.tiles = blend.svg("g", {}, svg);
    blend.land.draw(state.tiles, land);
    dress(land);
    state.joins = blend.svg("path", { class: "blend-joins" }, svg);
    state.dots = blend.svg("g", { class: "blend-ground-dots" }, svg);
    state.words = blend.svg("g", { class: "blend-ground-subjects" }, svg);
    const shown = { ...land, patches: land.patches.filter((p) => p.own.some((t) => !t.gone)) };
    if (land.at) blend.land.write(state.words, blend.land.names(shown, { W: W - m.x - m.r, H: H - m.y - m.b, size: W < 500 ? 15 : blend.land.is.name }), toSubject);
    names.replaceChildren();
    state.named.clear();
    zoom.extent([[0, 0], [W, H]]).translateExtent([[-W / 4, -H / 4], [W * 1.25, H * 1.25]]).scaleExtent([1, Math.max(3, (land.told ? 40 : 96) / land.r)]);
    hands(land);
    mark();
    if (turned) view.call(zoom.transform, opened_(m, land));
    else moved(d3.zoomTransform(svg));
    tell();
    if (turned) walk(from);
    //: The page waits for the map's own drawing, which is not shown here: its outline lay over the finished tiles for 6.3 s.
    if (state.notes.length) GraphCanvasKit.gcArriving(gcTab, false);
  };
  //: The names beside the tiles, for a view that has them: those on the page, once they are large enough to read.
  const tell = () => {
    const { land, at1: { k } } = state;
    if (!land?.told) return;
    let left = 700;
    for (const t of land.tiles) {
      const l = t.label;
      const p = l && l.size * k >= 11 && left > 0 && spot(t);
      const on = p && p.x > -260 && p.x < state.W + 260 && p.y > -80 && p.y < state.H + 80;
      if (on) left -= 1;
      if (!on) t.word?.remove(), (t.word = null);
      else if (!t.word) {
        t.word = blend.svg("text", { class: "blend-way-name", "font-size": l.size, "text-anchor": l.side }, state.told);
        if (l.turn) t.word.setAttribute("transform", `rotate(${l.turn} ${l.x.toFixed(1)} ${l.y.toFixed(1)})`);
        l.lines.forEach((line, i) => (blend.svg("tspan", { x: l.x.toFixed(1), y: (l.y + l.size * (0.35 + i * 1.3)).toFixed(1) }, t.word).textContent = line));
      }
    }
    mark();
  };
  //: **The tiles walk.** Where each stood, on the page, whichever way it was drawn: these, or the map's dots.
  const whence = () => {
    const from = new Map();
    if (state.walking) state.walking.end();
    if (state.land && ground.offsetWidth && state.shown) {
      const { k, x, y } = state.at1;
      for (const t of state.land.tiles) {
        const own = ring(t.shape.getAttribute("points").split(/[ ,]+/).map(Number), 6).map((v, i) => (v + (i % 2 ? state.home.y : state.home.x)) * k + (i % 2 ? y : x));
        for (const n of t.notes) from.set(n.id, own);
      }
    }
    return from;
  };
  //: A shape told in `n` corners, set evenly along its edge from the top, so any shape can become any other.
  const ring = (flat, n) => {
    if (flat.length === n * 2) return flat;
    const own = d3.pairs([...flat, flat[0], flat[1]].reduce((all, v, i) => (i % 2 ? all.at(-1).push(v) : all.push([v]), all), []));
    const long = own.map(([a, b]) => Math.hypot(b[0] - a[0], b[1] - a[1]));
    const step = d3.sum(long) / n;
    return Array.from({ length: n }, (_, i) => {
      let left = i * step;
      let at = 0;
      while (at < own.length - 1 && left > long[at]) left -= long[at++];
      const [a, b] = own[at];
      const share = long[at] ? left / long[at] : 0;
      return [a[0] + (b[0] - a[0]) * share, a[1] + (b[1] - a[1]) * share];
    }).flat();
  };
  const walk = (from) => {
    const { land, home, at1 } = state;
    if (gcStill() || !from.size || land.tiles.length > 700) return;
    const steps = land.tiles.filter((t) => from.has(t.note.id)).map((t) => {
      const to = t.shape.getAttribute("points").split(/[ ,]+/).map(Number);
      return { t, to, was: ring(from.get(t.note.id), to.length / 2).map((v, i) => (v - (i % 2 ? at1.y : at1.x)) / at1.k - (i % 2 ? home.y : home.x)) };
    });
    ground.classList.add("is-walking");
    const began = performance.now();
    const place = (share) => {
      const s = share < 0.5 ? 4 * share ** 3 : 1 - (2 - 2 * share) ** 3 / 2;
      for (const { t, to, was } of steps) t.shape.setAttribute("points", share < 1 ? to.map((v, i) => (was[i] + (v - was[i]) * s).toFixed(1)).join(" ") : to.join(" "));
    };
    let ended = false;
    const step = () => {
      if (ended) return;
      const share = Math.min(1, Math.max(0, (performance.now() - began) / 480));
      place(share);
      if (share < 1) afterFrames(step, 1); else over_();
    };
    const over_ = () => ((ended = true), (state.walking = null), ground.classList.remove("is-walking"));
    state.walking = { end: over_ }; // stopped where it is, so the next walk starts from there
    place(0);
    afterFrames(step, 1);
  };
  //: Where a view opens: the whole, or its top left at the size it is read at.
  const opened_ = (m, { start = 1, x0 = 0 }) => d3.zoomIdentity.translate(m.x * (1 - start) - x0 * start, m.y * (1 - start)).scale(start);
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
    const close = !land.told && land.r * k >= NAMED;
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
    state.joins.setAttribute("d", pairs.map(([a, b]) => (state.land.curve || blend.land.curve)(spot(a), spot(b), state.at1.k)).join(""));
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
    for (const t of state.pairs.flat().concat(state.on || [], state.over || [])) put(t.word, t === state.on ? "is-on" : "is-near");
    if (state.on) put(state.on.shape, "is-on"), put(state.on.shape.parentElement, "is-home"), put(state.named.get(state.on), "is-on");
    if (state.over) put(state.over.shape, "is-over");
    for (const end of [traceFromNode, traceToNode]) if (traceModeActive && end) put(state.at.get(end.id)?.shape, "is-near");
    if (state.lit) for (const id of state.lit) put(state.at.get(id)?.shape, "is-lit"), put(state.at.get(id)?.word, "is-lit");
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
    tip.classList.toggle("is-shown", Boolean(t) && (t !== state.on || keyed) && !(own && own.scrollHeight <= own.clientHeight + 1) && !(t.word && t.word.textContent.length >= t.note.name.length - 4));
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
      get hit() { return state.land.hit; },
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
  const told = () => blend.ways.says[way()]?.() || "";
  const go = (free, layout_) => {
    if (!free && window.graphPeople?.on) graphPeople.set(false);
    if (!free && graphFocusModeId) $("graph-focus-exit").click();
    state.map = false;
    if (state.free !== free) {
      state.free = free;
      prefs.set("graph-way", free ? "free" : "land");
    }
    const picker = $("graph-layout");
    if (layout_ && picker.value !== layout_) {
      picker.value = layout_;
      picker.dispatchEvent(new Event("change", { bubbles: true }));
    }
    sync();
  };
  //: Every setting of the map's own drawing, on the view you are looking at.
  go.map = () => {
    state.free ||= true;
    prefs.set("graph-way", "free");
    sync();
  };
  //: The four most used stand as words; the rest are behind More, which says the one you are on.
  for (const [key, word, title] of [["land", "Land", "Every note where its subject is"], ["force", "Web", "Notes pulled together by links"], ["tree", "Tree", "Every name, in outline"], ["timeline", "Timeline", "Every note by its day"]]) {
    const b = blend.button("", word, () => (key === "land" ? go(false) : go(true, key)));
    b.firstChild.remove();
    b.dataset.way = key;
    b.title = title;
    b.classList.toggle("is-wide", key === "tree" || key === "timeline"); // a phone has them in More
    words.append(b);
  }
  const sync = () => {
    //: People are drawn by the map's own hand, whichever door they came in by (a contact's page opens them too).
    if (window.graphPeople?.on) state.free = true;
    const land = isLand();
    card.dataset.way = land ? "land" : "free";
    const now = way();
    for (const b of words.querySelectorAll("[data-way]")) b.ariaPressed = String(b.dataset.way === now);
    //: More holds what is not already a word beside it.
    for (const b of words.querySelectorAll("[data-way]")) {
      const option = $("graph-layout").querySelector(`[value="${b.dataset.way}"]`);
      if (option) option.hidden = blend.wide.matches || !b.classList.contains("is-wide");
    }
    layout().dataset.on = String(!words.querySelector(`[data-way="${now}"]${blend.wide.matches ? "" : ":not(.is-wide)"}`));
    $("graph-box").tabIndex = land ? -1 : 0;
    $("graph-options-toggle").setAttribute("aria-haspopup", land ? "menu" : "dialog");
    tip.classList.remove("is-shown");
    aside();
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
    item("ph ph-users", "People, in Web", { click: () => (go(true, "force"), graphPeople.set(true)) });
    item("ph ph-sliders-horizontal", "More ways to draw it", { click: () => ((state.map = true), go.map(), $("graph-options-toggle").click()) });
  }, "", "Show");

  // --- the map's own drawing, in the same hand ---------------------------------------------------------------------------
  //: Its dots are tiles, its names are in the writer's letter, and a subject lies on its own flat ground, as it does in Land.
  GraphCanvasKit.look = {
    dot(path, x, y, r) {
      const [size, wide_] = [r * 1.12, r * 0.97];
      path.moveTo(x, y - size);
      for (const [dx, dy] of [[1, -0.5], [1, 0.5], [0, 1], [-1, 0.5], [-1, -0.5]]) path.lineTo(x + dx * wide_, y + dy * size);
      path.closePath();
    },
    //: One ground a colour: round each of its notes, and along the lines between those that are joined.
    ground(ctx, s, clumps) {
      const { card: page } = GraphCanvasKit.s.gcTokens;
      const grounds = new Map();
      const of = (node) => {
        if (!grounds.has(node.colour)) grounds.set(node.colour, { around: new Path2D(), along: new Path2D(), n: 0 });
        return grounds.get(node.colour);
      };
      const wide_ = s.nodes.length > 400 ? 18 : 30;
      const here = (node) => node && clumps.get(node.id) && Number.isFinite(node.x) && gcVisibleAtTime(node, s);
      for (const node of s.nodes) if (here(node)) {
        const own = of(node);
        own.n += 1;
        own.around.moveTo(node.x + node.r + wide_, node.y);
        own.around.arc(node.x, node.y, node.r + wide_, 0, Math.PI * 2);
      }
      for (const { source: a, target: b } of s.edges) if (here(a) && here(b) && a.colour === b.colour) of(a).along.moveTo(a.x, a.y), of(a).along.lineTo(b.x, b.y);
      ctx.save();
      ctx.setLineDash([]);
      ctx.lineCap = "round";
      ctx.lineWidth = wide_ * 1.5;
      const share = d3.lab(page).l < 50 ? 0.22 : 0.14;
      for (const [colour, own] of [...grounds].sort((a, b) => b[1].n - a[1].n)) {
        ctx.fillStyle = ctx.strokeStyle = d3.interpolateRgb(page, colour)(share);
        ctx.fill(own.around);
        ctx.stroke(own.along);
      }
      ctx.restore();
    },
  };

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
      if (paired.matches) over_map.append(key);
      return foot();
    }
    if (state.people) {
      const ties = (n) => state.ties.filter((e) => [e.source, e.target].some((end) => (end?.id ?? end) === n.id)).length;
      side.replaceChildren(
        blend.el("h2", "", `${nounCount(state.people.length, "person", "people")}, ${nounCount(state.ties.length, "link")}`),
        blend.el("p", "", "Joined by a company, a tag or an email address they share."),
        ...state.people.map((n) => [n, ties(n)]).sort((x, y) => y[1] - x[1]).map(([n, count]) => row(hex("People"), n.preview, blend.el("small", "", String(count)), () => openContact(n.contact_id))),
      );
      return foot();
    }
    const tally = new Map();
    for (const n of state.notes) tally.set(n.subject, (tally.get(n.subject) || 0) + 1);
    const most = [...state.notes].map((n) => [n, state.joined.get(n.id).size]).filter(([, c]) => c > 1).sort((a, b) => b[1] - a[1]).slice(0, 5);
    side.replaceChildren(
      blend.el("h2", "", counted()),
      ...(paired.matches ? [key] : []),
      ...(told() ? [blend.el("p", "", told())] : []),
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
    under.classList.toggle("has-key", !note && !paired.matches && state.free && !blend.ways[way()] && way() !== "force");
    if (!note) return under.replaceChildren(blend.el("p", "", counted()), ...(paired.matches ? [] : [key]));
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
  graphLate.filled = (data) => data && keep(data);
  const zoomed = graphZoomBy;
  graphZoomBy = (factor) => (isLand() ? graphGlide(view, zoom, "scaleBy", [factor], 200) : zoomed(factor));
  //: What the map's own drawing has out of view is not what is on screen here.
  const said = GraphCanvasKit.gcSayPart;
  GraphCanvasKit.gcSayPart = (part) => said(part && !isLand());
  const fitted = graphFitWhole;
  graphFitWhole = (...rest) => (isLand() ? graphGlide(view, zoom, "transform", [d3.zoomIdentity], 300) : fitted(...rest));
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
    if (isLand()) draw(); // the map of meaning may have come since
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
  const went = focusGraphNode;
  focusGraphNode = (node, ...rest) => {
    const t = isLand() && state.at.get(node.id);
    if (!t) return went(node, ...rest);
    into(t, 120);
    over(t, true);
  };
  /* eslint-enable no-func-assign */

  let wire = () => {
    wire = () => {};
    $("graph-zoom").before(ground);
    $("graph-empty").append(blend.land.bare(480, 280, () => blend.one.open()));
    card.append(side);
    paired.addEventListener("change", aside);
    document.querySelector(".graph-legend-row").classList.remove("legend-collapsed"); // the scene's words went with it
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
    $("graph-tour3d").addEventListener("click", () => go(true), true);
    $("graph-layout").addEventListener("change", () => (state.free ? sync() : go(true)));
    blend.wide.addEventListener("change", sync); // the row of words is shorter on a phone
    //: Its help speaks of the tiles that are drawn here.
    const help = $("graph-help-panel");
    for (const line of help?.querySelectorAll("p, li") || []) line.lastChild.data = line.lastChild.data.replace(/\b(a bigger )?dot(s?)\b/g, "$1tile$2");
    for (const id of ["graph-toggle-group", "graph-colour"]) $(id).addEventListener("change", () => resizeNextFrame({ write: sync }));
    observeSize(ground, { write: draw }, true);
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
      if (!state.stamp && graphLate.fullNodes?.length) keep({ nodes: graphLate.fullNodes, edges: graphLate.fullEdges });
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
