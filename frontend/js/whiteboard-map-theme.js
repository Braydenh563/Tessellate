// whiteboard-map-theme.js: the recorded-command registry, topic kinds and icons, spacing, themes, the render cache, levels, focus, stats and the theme dialog.
// Split out of whiteboard-map.js (L-world-class-914): plain top-level functions in the shared global scope, called at run time only; nothing here runs at load.

//: **One registry for the Undo-recorded gestures** (L-whiteboard-49). A gesture is bound as
//: `const f = wbRecorded("f", async function f() {...})` and exported, so a call from inside
//: its own wrapped file and a call through `window` are the same function: both run through
//: `wbRecordGesture` (whiteboard.js, reached at call time only; a gesture inside another runs
//: plain there). `Object.assign` carries helper properties (`wbMapFoldToLevel.open`, `.sync`).
//: whiteboard.js's `WB_RECORDED` loop skips a name registered here.
const wbRecordedNames = new Set();

function wbRecorded(name, fn) {
  wbRecordedNames.add(name);
  return Object.assign((...args) => wbRecordGesture(fn, args), fn);
}

//: The depth-only twin, for `wbMapTransplant`: it records its own entry, so what it calls runs plain.
function wbRecordedDepth(fn) {
  return Object.assign(async (...args) => {
    wbStacks.depth += 1;
    try {
      return await fn(...args);
    } finally {
      wbStacks.depth -= 1;
    }
  }, fn, { depthOnly: true });
}

//: The object kinds that are map nodes. `topic` is text that lives only on
//: the map; the other four are pointers at library items, drawn with that
//: item's own icon and its *resolved* title, never a copy of it, since a
//: copied title goes stale the moment the note behind it is renamed (§9.2).
const WB_MAP_KINDS = new Set(["topic", "note", "document", "file", "link"]);

const WB_MAP_REFERENCE_KINDS = new Set(["note", "document", "file", "link"]);

//: The Phosphor icon per kind, matching what the same item already shows in
//: the Library: a node has to read as the same object in both places, and
//: picking a second icon for a document here is exactly how it stops doing so.
const WB_MAP_ICONS = {
  topic: "ph-circle",
  ...Object.fromEntries(["note", "document", "file", "link", "goal", "reminder", "recording", "contact", "board", "map", "upload"].map((kind) => [kind, thingIcon.glyph(kind)])),
};

//: How far apart `wbMapTidy` puts things: the gap between two siblings on the
//: breadth axis, and between one depth and the next. Deliberately *not*
//: `MAP_ROW`/`MAP_COL` from routes_whiteboard.py: those are where the server
//: drops a node when nobody said, which only has to be "not on top of its
//: parent"; a tidy layout measures real node sizes and needs only the gap.
//: The calm look's (decision 49): siblings close enough to read as one list,
//: and `apart` more between two families, so the space says what belongs
//: together where a box used to.
const WB_MAP_GAPS = Object.freeze({
  boxed: Object.freeze({ breadth: 26, depth: 76, apart: 0 }),
  calm: Object.freeze({ breadth: 8, depth: 56, apart: 16 }),
});

//: **The map's spacing** (theme `spacing`; the owner, 2026-10-10: "the
//: spacing is really close to the other things and bunched up"): Compact,
//: normal (no value) or Roomy, the tidy's two gaps scaled. Read as two
//: names below so every reader of a gap takes the map's.
const WB_MAP_SPACING = Object.freeze({ compact: 0.6, roomy: 1.6 });

function wbMapSpacing() {
  return (wbIsMap() && WB_MAP_SPACING[wbMapTheme().spacing]) || 1;
}

wbMapSpacing.gap = (which) => Math.round(WB_MAP_GAPS[wbMapLevelLooks.calm() ? "calm" : "boxed"][which] * wbMapSpacing());

function wbMapGapBreadth() {
  return wbMapSpacing.gap("breadth");
}

function wbMapGapDepth() {
  return wbMapSpacing.gap("depth");
}

//: The gap between two topics side by side in a tidy (`wbTidyDistance`): more
//: between main branches, and between topics of two parents.
wbMapSpacing.between = () => {
  const near = wbMapSpacing.gap("breadth");
  const far = near + wbMapSpacing.gap("apart");
  return (a, b) => (a.parent !== b.parent || a.depth <= 1 ? far : near);
};

//: A node's size when it is not in the DOM, collapsed away, or being laid
//: out before its first paint. Matches `wbMapCreateNode`'s own defaults, so a
//: tidy run immediately after a Tab does not jump when the node then renders.
const WB_MAP_NODE_W = 200;

const WB_MAP_NODE_H = 56;

function wbIsMap() {
  return window.wbMapState?.type === "map";
}

function wbMapLayout() {
  return window.wbMapState?.layout || "free";
}

//: Does a tidy move anything: a laid-out map, or a Free one with a branch
//: that has its own structure (`wbMapStructuredPositions`).
function wbMapLaysOut() {
  return wbMapLayout() !== "free" || (wbState.objects || []).some((o) => o.data?.branch_layout);
}

//: **The map's own look** (MINDMAP_PLAN.md §13e). Ten of the eleven things a
//: topic can be given are set here once for the whole map, and a topic that
//: was never told otherwise follows. `{}` for every map that has never been
//: themed, which is every map made before this existed, so the fast path out
//: of `wbMapThemedData` is the one an unthemed map takes.
//: One frozen empty object rather than a fresh `{}` per call, and a `for
//: ... in` rather than `Object.keys` below, for one reason: this is called
//: once per node and three or four times per edge on every render and every
//: drag frame, and 13a's whole finding was that the drag's cost was per-member
//: work nobody noticed writing. An allocation per edge per frame is exactly
//: that shape.
const WB_MAP_NO_THEME = Object.freeze({});

function wbMapTheme() {
  return window.wbMapState?.theme || WB_MAP_NO_THEME;
}

//: One node's data with the map's theme underneath it: what this topic
//: actually draws, as opposed to what it was told.
//:
//: **The node always wins, and `false` is a value.** This is the whole of the
//: theme's safety: a field the topic carries is left alone, so a map-wide
//: change can never overwrite a choice somebody made. `null`, `undefined` and
//: `""` all mean "nothing was chosen here" (`wbMapSetNodeStyle` writes `null`
//: to unset, and every select in the strip stores `""` as no value at all),
//: while an explicit `false` is somebody saying "not on this one" against a
//: theme that says on: the same three-state `edge_arrow` has always used.
//:
//: Resolved on every read rather than written onto the nodes, which is what
//: makes changing the theme one request instead of one per topic, and what
//: makes it reversible.
function wbMapThemedData(node) {
  const data = node?.data || {};
  const theme = wbMapTheme();
  const look = wbMapLevelLook(node);
  const branch = node?._cross ? null : wbMapCache.lineById.get(node?.id);
  let merged = branch ? wbMapThemedData.lineUnder(data, branch) : null;
  //: The level next (decision 40): its own look, else its preset's. Then
  //: the map-wide theme, for a field neither the topic nor its level set.
  for (const field in look) {
    const own = (merged || data)[field];
    if (own !== undefined && own !== null && own !== "") continue;
    if (!merged) merged = { ...data };
    merged[field] = look[field];
  }
  for (const field in theme) {
    if (WB_MAP_THEME_META.has(field)) continue;
    const own = (merged || data)[field];
    if (own !== undefined && own !== null && own !== "") continue;
    if (!merged) merged = { ...data };
    merged[field] = theme[field];
  }
  return merged || data;
}

//: The branch's line (`branch_line`, L-mindmap-8501) under a topic that says nothing of its own; null when it adds nothing.
wbMapThemedData.lineUnder = (data, branch) => {
  let merged = null;
  for (const field in branch) {
    const own = data[field];
    if ((own !== undefined && own !== null && own !== "") || (field === "edge_line" && data.edge_dashed)) continue;
    if (!merged) merged = { ...data };
    merged[field] = branch[field];
  }
  return merged;
};

//: What this topic would draw for one field if it said nothing: its level's,
//: the map's, or `undefined` for the app's own. The strip's write handlers
//: ask, so that choosing what the topic already draws stores nothing rather
//: than pinning it (`edge_arrow`'s rule, applied to the rest of the strip).
//: `node` defaults to the selected topic, which is the strip's own subject.
function wbMapThemeDefault(field, node = wbSelectedMapNode()) {
  const look = wbMapLevelLook(node);
  if (look[field] !== undefined) return look[field];
  //: A core topic's blank shape is the ellipse, so its strip offers
  //: "As the map draws (ellipse)" and the Rounded pin, as a level's does.
  if (field === "shape" && node?.data?.core) return "ellipse";
  return WB_MAP_THEME_META.has(field) ? undefined : wbMapTheme()[field];
}

//: The two theme keys that are not a look a topic can take: the preset's name
//: and the per-level overrides. Never merged onto a topic's data.
const WB_MAP_THEME_META = new Set(["hierarchy", "levels", "spacing", "rainbow", "legend"]);

//: **Which hierarchy and palette a theme draws** (decision 49): calm for a map
//: given no look; a theme that says anything and names neither was made while
//: Classic was what silence meant, so it keeps Classic. `map_look_names`
//: (wb_model.py) is the server's copy.
wbMapLevelLooks.names = (theme) => {
  let said = false;
  for (const _ in theme) {
    said = true;
    break;
  }
  const hierarchy = theme.hierarchy || (said ? "classic" : "calm");
  return { hierarchy, palette: theme.palette || (hierarchy === "calm" ? "calm" : "classic") };
};

//: A theme patch with the two names said outright, so a first change to a calm
//: map ("Pill" for its boxes) does not read as an older look and turn it
//: Classic. A patch that names one itself, or that leaves no theme, is as sent.
wbMapLevelLooks.patch = (theme, patch) => {
  //: A line style said now replaces an older map's own "dashed", or taking it off would bring that back.
  if ("edge_line" in patch) patch = { ...patch, edge_dashed: null };
  const next = { ...theme, ...patch };
  if (!Object.values(next).some((value) => value !== null && value !== false && value !== "")) return patch;
  const names = wbMapLevelLooks.names(theme);
  const out = { ...patch };
  for (const key of ["hierarchy", "palette"]) {
    if (!(key in patch) && !theme[key]) out[key] = names[key];
  }
  return out;
};

//: **The presets** (decisions 39 and 49), one look per level: 0 the centre, 1 a
//: main branch, 2 everything deeper and a floating topic. Sizes in px for the
//: reason `font_size` already is one: they compose with the strip's own S, L
//: and XL.
const WB_MAP_HIERARCHIES = Object.freeze({
  //: What a map draws until it is given a look: one filled topic, its main
  //: branches tinted, and words on a line below them (`[data-look="calm"]`).
  calm: Object.freeze([
    Object.freeze({ font_size: 20, bold: true, shape: "rounded", fill: "solid", spine: "none" }),
    Object.freeze({ font_size: 16, bold: true, fill: "tint" }),
    Object.freeze({ shape: "none" }),
  ]),
  classic: Object.freeze([
    Object.freeze({ font_size: 22, bold: true, shape: "pill", fill: "solid", spine: "none" }),
    Object.freeze({ font_size: 17, bold: true, fill: "tint", edge_width: "thick" }),
    Object.freeze({}),
  ]),
  //: Coggle's: the centre as Classic, then text sitting on its line.
  outline: Object.freeze([
    Object.freeze({ font_size: 22, bold: true, shape: "pill", fill: "solid", spine: "none" }),
    Object.freeze({ font_size: 17, bold: true, shape: "none", edge_width: "thick" }),
    Object.freeze({ shape: "none" }),
  ]),
  //: XMind's: a filled box per level, lighter with each step down.
  boxed: Object.freeze([
    Object.freeze({ font_size: 22, bold: true, shape: "rect", fill: "solid", spine: "none" }),
    Object.freeze({ font_size: 16, bold: true, fill: "solid", spine: "none", edge_width: "thick" }),
    Object.freeze({ fill: "tint" }),
  ]),
  flat: Object.freeze([WB_MAP_NO_THEME, WB_MAP_NO_THEME, WB_MAP_NO_THEME]),
});

//: The map's mutable state, one object (the global-scope ratchet).
//: `levelById`: each topic's level, from the render's one walk (`wbMapLevels`);
//: a topic not in it (made since the last render) takes no level look until the
//: next. `looksFor` and `looks`: the looks per level for the open map's theme,
//: allocated once per theme rather than once per read (13a: read per topic and
//: per edge on every drag frame). `accentInk`: the ink for the accent, read once
//: per accent (`wbMapAccentInk` keys it), since a computed-style read per topic
//: inside the paint loop would force a style recalculation per topic.
//: `defer`/`cancelAll`: the map's one-shot timers and frames (a rename's focus, the typed-ahead
//: editor, the study bar's focus), kept so a board switch cancels what the old map left in
//: flight (`wbCancelBoardTimers`, audit 1028 B32). `frames` 0 is a timer, n a frame n deep.
//: `lineById`: the line fields a topic takes from the nearest `branch_line` at or
//: above it, empty on a map with none; `twigs`: the topics three or more steps out.
const wbMapCache = {
  levelById: new Map(), lineById: new Map(), twigs: new Set(), looksFor: null, looks: null, calm: false, boxed: null, accentInk: null, accentFor: null,
  pending: new Set(),
  defer(fn, frames = 0) {
    let id = 0;
    const cancel = () => (frames ? cancelAnimationFrame(id) : clearTimeout(id));
    const run = () => {
      this.pending.delete(cancel);
      fn();
    };
    const step = (left) => {
      id = requestAnimationFrame(left > 1 ? () => step(left - 1) : run);
    };
    if (frames) step(frames);
    else id = setTimeout(run);
    this.pending.add(cancel);
  },
  cancelAll() {
    for (const cancel of this.pending) cancel();
    this.pending.clear();
  },
};

//: **A topic's parts that start hidden, made on first use** (L-mindmap-13).
//: `wbMapCache.part(node, name)` returns the part, creating it in its place
//: when missing; `part(node, name, false)` only looks and may return null,
//: which is what a reader or a "hide it" does. Order is the old build order,
//: so a part made late lands where it always sat. Handlers read the id from
//: the element at the press (a state fetch replaces the datum they were built
//: with, `wbMapLiveDatum`). Buttons stop `pointerdown` so pressing one is not
//: the first frame of a node drag; the picture does not (it is the body).
wbMapCache.order = {
  body: ["task", "markers", "icon", "picture", "number", "text", "progress", "note", "link"],
  card: ["body", "callout", "tags", "count", "collapse", "grip", "actions"],
};

wbMapCache.cls = {
  task: "wb-map-task", markers: "wb-map-markers", icon: "wb-map-node-icon", picture: "wb-map-node-picture",
  number: "wb-map-number", text: "wb-map-text", progress: "wb-map-progress", note: "wb-map-note",
  link: "wb-map-link", body: "wb-map-node-body", callout: "wb-map-callout", tags: "wb-map-tags",
  count: "wb-map-count", collapse: "wb-map-collapse", grip: "wb-map-resize-grip", actions: "wb-map-actions",
};

//: **Two ways to grow the map, in one row**: `+` makes a topic, the second button one that points at something kept
//: (also in the topic's menu). Five of a plain topic's eight elements, so made when it is pointed at, focused or selected.
wbMapCache.growButtons = function (row, id, stop) {
  for (const [cls, title, label, ph, act] of [
    ["wb-map-add", "Add a child (Tab)", "Add a child topic", "plus", wbMapAddChild],
    ["wb-map-ref", "Add a child from the library…", "Add a child that points at anything you keep", "link-simple", wbMapAddReference],
  ]) {
    const b = document.createElement("button");
    b.type = "button";
    b.className = `ghost small icon-only ${cls}`;
    b.title = title;
    b.setAttribute("aria-label", label);
    b.addEventListener("pointerdown", stop);
    b.addEventListener("click", (event) => { event.stopPropagation(); act(id()); });
    const i = document.createElement("i");
    i.className = `ph ph-${ph}`;
    i.setAttribute("aria-hidden", "true");
    b.append(i);
    row.append(b);
  }
};

wbMapCache.make = function (node, name) {
  const id = () => Number(node.dataset.id);
  const live = () => wbMapLiveDatum({ id: id() });
  const stop = (event) => event.stopPropagation();
  const add = (tag, extra) => {
    const e = document.createElement(tag);
    e.className = this.cls[name];
    e.hidden = true;
    for (const [k, v] of Object.entries(extra || {})) e.setAttribute(k, v);
    return e;
  };
  const glyph = (e, ph) => {
    const i = document.createElement("i");
    i.className = `ph ph-${ph}`;
    i.setAttribute("aria-hidden", "true");
    e.append(i);
    return e;
  };
  const button = (extra) => add("button", { type: "button", ...extra });
  let e;
  switch (name) {
    case "actions":
      e = add("div");
      e.hidden = false;
      this.growButtons(e, id, stop);
      return e;
    case "task":
      e = glyph(button({ role: "checkbox" }), "square");
      e.addEventListener("pointerdown", stop);
      e.addEventListener("dblclick", stop);
      e.addEventListener("click", (event) => { event.stopPropagation(); wbMapToggleTaskDone(id()); });
      return e;
    case "markers": return add("span");
    case "icon": return add("i", { "aria-hidden": "true" });
    case "picture": return add("img", { alt: "", "aria-hidden": "true", draggable: "false" });
    case "number": return add("span", { "aria-hidden": "true" });
    case "progress": return add("span");
    case "note":
      e = glyph(button({ "aria-haspopup": "dialog", "aria-expanded": "false" }), "notepad");
      e.addEventListener("pointerdown", stop);
      e.addEventListener("dblclick", stop);
      e.addEventListener("click", (event) => { event.stopPropagation(); wbMapOpenNote(id(), e); });
      return e;
    case "link":
      e = glyph(button(), "link");
      e.addEventListener("pointerdown", stop);
      e.addEventListener("click", (event) => { event.stopPropagation(); wbMapOpenLink(live()); });
      return e;
    case "callout":
      e = add("div");
      e.addEventListener("dblclick", (event) => { event.stopPropagation(); wbMapEditCallout(live()); });
      return e;
    case "tags":
      e = add("div");
      e.addEventListener("pointerdown", (event) => {
        if (event.target.closest(".wb-map-stamp")) event.stopPropagation();
      });
      e.addEventListener("click", (event) => {
        const stamp = event.target.closest(".wb-map-stamp");
        if (!stamp) return;
        event.stopPropagation();
        wbMapStampSet(live(), stamp.dataset.stamp, "toggle");
      });
      e.addEventListener("dblclick", (event) => {
        event.stopPropagation();
        if (!event.target.closest(".wb-map-stamp")) wbMapEditLabels(live());
      });
      return e;
    case "count":
      e = button();
      e.addEventListener("pointerdown", stop);
      e.addEventListener("click", (event) => { event.stopPropagation(); wbMapToggleCollapse(id()); });
      return e;
    case "collapse":
      e = glyph(button(), "caret-down");
      e.className = `ghost small icon-only ${this.cls.collapse}`;
      e.addEventListener("pointerdown", stop);
      e.addEventListener("click", (event) => { event.stopPropagation(); wbMapToggleCollapse(id()); });
      return e;
    case "grip":
      //: The one resize grip, on the topic's bottom right corner (INBOX 610);
      //: shown by CSS on hover and selection, so it is made by those.
      e = button({
        title: "Drag to resize this topic",
        "aria-description": "Drag to resize this topic. Hold Shift to scale its text with it",
        "aria-label": "Resize this topic",
      });
      e.hidden = false;
      e.addEventListener("pointerdown", (event) => {
        event.stopPropagation();
        event.preventDefault();
        wbMapStartResizeDrag(e, event, live());
      });
      return e;
    default:
      return null;
  }
};

wbMapCache.part = function (node, name, create = true) {
  if (!node) return null;
  const inBody = this.order.body.includes(name);
  const host = inBody ? node.querySelector(":scope > .wb-map-node-body") : node;
  if (!host) return null;
  const found = host.querySelector(`:scope > .${this.cls[name]}`);
  if (found || !create) return found;
  const e = this.make(node, name);
  if (!e) return null;
  const list = inBody ? this.order.body : this.order.card;
  for (let i = list.indexOf(name) + 1; i < list.length; i++) {
    const next = host.querySelector(`:scope > .${this.cls[list[i]]}`);
    if (next) {
      host.insertBefore(e, next);
      return e;
    }
  }
  host.append(e);
  return e;
};

//: A map topic was pointed at, focused or selected: its buttons are made now. A board's reference card has no tree.
wbMapCache.reach = function (node) {
  if (node.classList.contains("wb-map-node") && wbIsMap()) this.part(node, "actions");
};

//: **The level of every topic** (decision 38). The first root is the centre,
//: as is any root with topics under it; a root with nothing under it is a
//: floating topic and draws as a sub-topic. Its children are main branches;
//: everything below is level 2.
function wbMapLevels(index) {
  const levels = new Map();
  const lines = new Map();
  const twigs = new Set();
  index.roots.forEach((root, i) => {
    const kids = index.childrenOf.get(root.id) || [];
    const top = i === 0 || kids.length ? 0 : 2;
    const walk = (node, depth, above) => {
      if (levels.has(node.id)) return;
      levels.set(node.id, Math.min(2, depth));
      if (depth > 2) twigs.add(node.id);
      const line = node.data?.branch_line ? { ...above, ...wbMapLineWords(node.data.branch_line) } : above;
      if (line) lines.set(node.id, line);
      for (const child of index.childrenOf.get(node.id) || []) walk(child, depth + 1, line);
    };
    walk(root, top, null);
  });
  wbMapCache.levelById = levels;
  wbMapCache.lineById = lines;
  wbMapCache.twigs = twigs;
  return levels;
}

//: The four fields a line has, and `branch_line`'s words as those fields.
wbMapLineWords.names = Object.freeze({
  edge_line: ["tapered", "even", "dotted", "dashed", "double", "hand"],
  edge_style: ["curve", "elbow", "straight"],
  edge_width: ["thin", "normal", "thick"],
  edge_arrow: ["on", "off"],
});

function wbMapLineWords(said) {
  const out = {};
  for (const word of String(said || "").split(" ")) {
    for (const field in wbMapLineWords.names) if (wbMapLineWords.names[field].includes(word)) out[field] = word;
  }
  return out;
}

function wbMapLevelOf(node) {
  return node ? wbMapCache.levelById.get(node.id) : undefined;
}

function wbMapLevelLooks() {
  const theme = wbMapTheme();
  if (wbMapCache.looksFor === theme && wbMapCache.looks) return wbMapCache.looks;
  const name = wbMapLevelLooks.names(theme).hierarchy;
  const preset = WB_MAP_HIERARCHIES[name];
  const own = theme.levels || {};
  wbMapCache.calm = name === "calm";
  wbMapCache.looks = preset.map((look, level) => {
    const mine = own[String(level)];
    //: "Pill" for the whole map is a box for the plain topics too.
    if (wbMapCache.calm && level === 2 && theme.shape) look = WB_MAP_NO_THEME;
    return mine && Object.keys(mine).length ? Object.freeze({ ...look, ...mine }) : look;
  });
  const { shape: _plain, ...boxed } = wbMapCache.looks[2];
  wbMapCache.boxed = Object.freeze(boxed);
  wbMapCache.looksFor = theme;
  return wbMapCache.looks;
}

//: What one topic's level draws, `{}` off a map or before its first render.
function wbMapLevelLook(node) {
  if (!node || !wbIsMap() || !WB_MAP_KINDS.has(node.kind)) return WB_MAP_NO_THEME;
  const level = wbMapLevelOf(node);
  if (level === undefined) return WB_MAP_NO_THEME;
  const look = wbMapLevelLooks()[level] || WB_MAP_NO_THEME;
  //: A plain topic given a fill, a bar, an effect or the core mark has a box to show it on.
  const own = node.data;
  const boxed = wbMapCache.calm && look.shape === "none" && own
    && (own.core || own.effect || (own.fill && own.fill !== "none") || (own.spine && own.spine !== "none"));
  return boxed ? wbMapCache.boxed : look;
}

//: Whether the open map draws the calm look (`data-look`, the ribbons, the gaps).
wbMapLevelLooks.calm = () => {
  if (!wbIsMap()) return false;
  wbMapLevelLooks();
  return wbMapCache.calm;
};

//: How far focus reaches by default. One step shows the node, its parent and
//: its children, which is the smallest view that still says where you are.
const WB_MAP_FOCUS_DEPTH = Object.freeze({ initial: 1, max: 6 });

//: Everything focus is hiding: every node more than `depth` steps from the
//: focused one, counting parents, children *and* cross-links.
//:
//: Cross-links count because a map's own answer to "what is near this" cannot
//: exclude the edges the user drew to say exactly that; and the walk is a
//: plain breadth-first one over an undirected view of the tree, because
//: "near" is not a direction.
function wbMapFocusHidden(index) {
  const hidden = new Set();
  if (!wbMapFocusState) return hidden;
  const start = index.byId.get(wbMapFocusState.id);
  if (!start) {
    // The focused node was deleted while focus was on. Clearing it here
    // rather than leaving an empty canvas: a view pinned to something that no
    // longer exists shows nothing and explains nothing.
    wbMapFocusState = null;
    return hidden;
  }
  const near = new Map([[start.id, 0]]);
  const queue = [start.id];
  const crossed = new Map();
  for (const link of window.wbMapState?.crossLinks || []) {
    if (!crossed.has(link.from_id)) crossed.set(link.from_id, []);
    if (!crossed.has(link.to_id)) crossed.set(link.to_id, []);
    crossed.get(link.from_id).push(link.to_id);
    crossed.get(link.to_id).push(link.from_id);
  }
  while (queue.length) {
    const id = queue.shift();
    const step = near.get(id);
    if (step >= wbMapFocusState.depth) continue;
    const node = index.byId.get(id);
    const neighbours = [
      ...(index.childrenOf.get(id) || []).map((child) => child.id),
      ...(node?.parent_id != null && index.byId.has(node.parent_id) ? [node.parent_id] : []),
      ...(crossed.get(id) || []),
    ];
    for (const next of neighbours) {
      if (near.has(next) || !index.byId.has(next)) continue;
      near.set(next, step + 1);
      queue.push(next);
    }
  }
  for (const node of index.nodes) {
    if (!near.has(node.id)) hidden.add(node.id);
  }
  return hidden;
}

//: Everything not on screen: a collapsed branch, and whatever focus is
//: holding back. One function so the renderer, the arrow keys and the edge
//: pass cannot disagree about what is visible, which is how a key once moved
//: the selection to a node nobody could see.
function wbMapConcealed(index) {
  // A copy, not the set `wbMapHidden` returned: adding focus's own hidden ids
  // to that one would be this function editing another function's answer.
  const concealed = new Set(wbMapHidden(index));
  for (const id of wbMapFocusHidden(index)) concealed.add(id);
  //: Study's hidden answers (decision 36), a view like focus.
  if (wbStudy.on) for (const id of wbStudy.hidden) concealed.add(id);
  //: Build up's not-yet-shown topics (INBOX 1774), the same kind of view.
  if (wbMapBuild.on) for (const id of wbMapBuild.hidden) concealed.add(id);
  return concealed;
}

function wbMapSetFocus(id, depth = WB_MAP_FOCUS_DEPTH.initial) {
  const index = wbMapIndex();
  if (!index.byId.has(id)) return;
  wbMapFocusState = { id, depth: Math.max(1, Math.min(WB_MAP_FOCUS_DEPTH.max, depth)) };
  wbSyncMapFocusChrome();
  renderWhiteboardNow();
}

function wbMapClearFocus() {
  if (!wbMapFocusState) return;
  wbMapFocusState = null;
  wbSyncMapFocusChrome();
  renderWhiteboardNow();
}

function wbMapStepFocus(by) {
  if (!wbMapFocusState) return;
  wbMapSetFocus(wbMapFocusState.id, wbMapFocusState.depth + by);
}

//: The focus bar: what is focused, how far it reaches, and the way out.
//:
//: Over the canvas rather than in the top bar, beside the gesture hints, for
//: two reasons: the bar is already fifteen controls wide, and a state this
//: strong (most of the map is not being drawn) has to be visible *where the
//: map is*, not in a strip above it that the eye has learned to skip.
function wbSyncMapFocusChrome(passed = null) {
  const bar = document.getElementById("wb-map-focus");
  if (!bar) return;
  if (!wbIsMap() || !wbMapFocusState) {
    bar.hidden = true;
    return;
  }
  const label = document.getElementById("wb-map-focus-label");
  const depth = document.getElementById("wb-map-focus-depth");
  const index = passed || wbMapIndex();
  const node = index.byId.get(wbMapFocusState.id);
  const name = node ? wbMapLabel(node) : "";
  if (label) label.textContent = name.length > 40 ? `${name.slice(0, 39)}…` : name;
  const shown = index.nodes.length - wbMapFocusHidden(index).size;
  if (depth) {
    depth.textContent = `${nounCount(wbMapFocusState.depth, "step")}, ${shown} of ${index.nodes.length} topics`;
  }
  bar.hidden = false;
}

//: **Map metrics** (§5 item 20), and only the honest ones. Node count, depth
//: and how much of the map stands for something real are facts about this
//: tree; "influence" and the rest of the centrality family need a graph with
//: cycles in it to mean anything, so the one graph measure here is the count
//: of cross-links, which is the thing that makes a map a network at all.
//:
//: An orphan branch is a root that is not the *first* root: a map has one
//: trunk by construction (the creation flow makes one), so a second root is
//: either deliberate or a node that lost its parent, and either way it is
//: worth being told about rather than left to be noticed.
function wbMapStats(index) {
  const facets = wbMapFacets();
  let deepest = 0;
  const depthOf = new Map();
  for (const root of index.roots) {
    const stack = [[root, 1]];
    while (stack.length) {
      const [node, depth] = stack.pop();
      if (depthOf.has(node.id)) continue;
      depthOf.set(node.id, depth);
      deepest = Math.max(deepest, depth);
      for (const child of index.childrenOf.get(node.id) || []) stack.push([child, depth + 1]);
    }
  }
  const references = index.nodes.filter((n) => WB_MAP_REFERENCE_KINDS.has(n.kind));
  const leaves = index.nodes.filter((n) => !(index.childrenOf.get(n.id) || []).length);
  const widest = index.nodes.reduce(
    (best, node) => {
      const kids = (index.childrenOf.get(node.id) || []).length;
      return kids > best.kids ? { node, kids } : best;
    },
    { node: null, kids: 0 }
  );
  const filed = new Set();
  for (const node of index.nodes) {
    const name = facets.get(node.id)?.category;
    if (name) filed.add(name);
  }
  return {
    nodes: index.nodes.length,
    topics: index.nodes.length - references.length,
    references: references.length,
    depth: deepest,
    roots: index.roots.length,
    orphans: Math.max(0, index.roots.length - 1),
    leaves: leaves.length,
    crossLinks: (window.wbMapState?.crossLinks || []).length,
    collapsed: index.nodes.filter((n) => n.data?.collapsed).length,
    categories: filed.size,
    widest: widest.node ? { label: wbMapLabel(widest.node), kids: widest.kids } : null,
  };
}

//: --- the map's own look (MINDMAP_PLAN.md §13e) -----------------------------
//:
//: The owner, INBOX 305: "the customisation features are lacking severely."
//: §13.4 measured what that meant and it was not the topic: a topic has
//: eleven fields, and the map as a whole had none, so every one of the eleven
//: was set one topic at a time and "Reset to branch" on a single node was the
//: only bulk operation of any kind.
//:
//: **Ten fields, and the question that chose them** is asked once of each:
//: does this describe *this topic*, or how *this map* draws topics? An icon,
//: a core mark, a picture, a link out, a line's label and a line's waypoint
//: are the first kind, and a map-wide default for any of them would be a bug
//: rather than a theme. The ten below are the second.
const WB_MAP_THEME_GROUPS = [
  //: The map's own two, which are not a topic's look at all (§13e's
  //: remainder): the palette its branches claim colours from, and the face
  //: its text is set in. Both are names; the server holds the colours.
  {
    label: "Map",
    icon: "palette",
    fields: [
      { key: "hierarchy", label: "Hierarchy", kind: "select", options: [
        ["calm", "Calm"], ["classic", "Classic"], ["outline", "Outline"], ["boxed", "Boxed"], ["flat", "Flat"],
      ] },
      { key: "palette", label: "Branch colours", kind: "select", options: [
        ["calm", "Calm"], ["classic", "Classic"], ["deep", "Deep"], ["soft", "Soft"], ["vivid", "Vivid"],
        ["bold", "Bold"], ["paired", "Paired"], ["bright", "Bright"], ["earth", "Earth"],
      ] },
      { key: "font", label: "Font", kind: "select", options: [
        ["", "Default"], ["serif", "Serif"], ["mono", "Monospace"], ["wide", "Wide sans"],
      ] },
      { key: "spacing", label: "Spacing", kind: "select", options: [
        ["", "Normal"], ["compact", "Compact"], ["roomy", "Roomy"],
      ] },
      { label: "Show", kind: "checks", checks: [{ key: "rainbow", label: "Colour every level" }, { key: "legend", label: "Legend" }] },
    ],
  },
  {
    label: "Topics",
    icon: "textbox",
    fields: [
      { key: "font_size", label: "Text size", kind: "select", number: true, options: [
        ["", "Default"], ["12", "S"], ["19", "L"], ["25", "XL"],
      ] },
      { key: "align", label: "Alignment", kind: "select", options: [
        ["", "Default"], ["left", "Left"], ["center", "Centre"], ["right", "Right"],
      ] },
      { label: "Text style", kind: "checks", checks: [{ key: "bold", label: "Bold" }, { key: "italic", label: "Italic" }] },
      { key: "shape", label: "Box", kind: "select", options: [
        ["", "Rounded"], ["pill", "Pill"], ["rect", "Box"],
        ["ellipse", "Ellipse"], ["circle", "Circle"], ["hexagon", "Hexagon"],
        ["diamond", "Diamond"], ["cloud", "Cloud"], ["chevron", "Chevron"],
        ["underline", "Underline"], ["none", "Plain"],
      ] },
      { key: "spine", label: "Edge bar", kind: "select", options: [
        ["", "No bar"], ["solid", "Solid bar"], ["dashed", "Dashed bar"],
      ] },
    ],
  },
  {
    label: "Lines",
    icon: "bezier-curve",
    fields: [
      { key: "edge_line", label: "Style", kind: "select", options: [
        ["", "As the shape draws"], ["tapered", "Tapered"], ["even", "Even"], ["dotted", "Dotted"],
        ["dashed", "Dashed"], ["double", "Double"], ["hand", "Hand-drawn"],
      ] },
      { key: "edge_style", label: "Shape", kind: "select", options: [
        ["", "Curved"], ["elbow", "Elbow"], ["straight", "Straight"],
      ] },
      { key: "edge_width", label: "Thickness", kind: "select", options: [
        ["", "Normal"], ["thin", "Thin"], ["thick", "Thick"],
      ] },
      { key: "edge_arrow", label: "Arrowhead", kind: "select", options: [
        ["", "As the line draws"], ["on", "Always"], ["off", "Never"],
      ] },
    ],
  },
];

//: **The add's render: the objects layer only, when that is all a new topic
//: changes** (L-mindmap-13). `renderWhiteboardNow` redrew the cards, the
//: sketches, the frames and the bounds for one new topic (76 of 121ms at 390,
//: 6x CPU, 41 topics). The join in `renderWbObjects` adds the one element and
//: its paint key skips every topic that did not change; the lines are drawn by
//: `wbRenderRelease` (`renderHold.edges`), the overview by the cull. The new
//: topic's `contenteditable` is written inside that pass (`renderHold.editId`),
//: before its measure read, so the editor's focus finds a clean tree. Anything
//: else (an expanded fold, a drawn line in the plan, a live search, the
//: outline taking the topic) and any throw is the whole render, as before.
wbMapCache.renderAdd = function (created, origin, expand) {
  const layer = wbInstances.layer("wb-html-layer");
  const searching = wbMapCache.searchLive?.() ?? false;
  const plain = origin ? [...origin.values()].every((entry) => entry.kind !== "sketch") : true;
  if (wbIsMap() && layer && !expand && plain && !searching && !wbOutlineState.adding && wbAddGate.renderHold) {
    try {
      wbItemElCache.clear();
      wbItemElIndex.count = -1;
      wbNavState.stale = true;
      wbAddGate.renderHold.editId = created.id;
      renderWbObjects(d3.select(layer));
      wbAddGate.renderHold.edges = true;
      wbScheduleCull();
      //: The board's count line, the overview and the outline follow a frame
      //: later: written now they would dirty the tree the editor's focus reads.
      wbMapCache.defer(() => {
        wbRenderNavigator();
        wbSyncBoardCount();
        wbMapAfterRender();
      }, 1);
      return true;
    } catch (error) {
      console.warn("map add: whole render instead", error);
    }
  }
  renderWhiteboardNow();
  return false;
};
