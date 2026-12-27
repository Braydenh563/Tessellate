// whiteboard-map-dialogs.js: the theme dialog rows, the stats list, map views, templates and first hint, the topic index, order keys, colours, fills and labels.
// Split out of whiteboard-map.js (L-world-class-914): plain top-level functions in the shared global scope, called at run time only; nothing here runs at load.

//: **The map's look, in the Format panel** (MINDMAP_PLAN 12.6; it was a window over the map it changed). Every door that
//: says "How this map looks" opens the panel here; `wbMapThemeDialog.sync` is the panel's own read (`wbFormatSync`).
//: Every control saves as it is changed; there is no OK, since what you want is to watch the map change beside it.
function wbMapThemeDialog() {
  if (!wbIsMap()) {
    toast("A theme is a map's: this board is a free canvas.");
    return;
  }
  wbFormatOpen(null, { focus: false });
  const host = document.getElementById("wb-map-look");
  host?.scrollIntoView({ block: "start" });
  [...(host?.querySelectorAll(".select-opener, select") || [])].find((el) => el.getClientRects().length)?.focus({ preventScroll: true });
}

//: Whose look the Topics rows write: the whole map's, or one level's (decision 40). Kept while the panel is.
wbMapThemeDialog.scope = "map";

//: Drawn again only when the theme said something new (an Undo, a saved look, another map), with the focus put back on
//: the same control.
wbMapThemeDialog.sync = function () {
  const host = document.getElementById("wb-map-look");
  if (!host) return;
  host.hidden = !wbIsMap();
  if (host.hidden) return;
  const now = JSON.stringify([window.currentBoardId, wbMapTheme(), wbMapLayout(), wbMapThemeDialog.scope]);
  if (host.dataset.drawn === now) return;
  host.dataset.drawn = now;
  const controls = () => [...host.querySelectorAll("button, input, .select-opener")];
  const at = controls().indexOf(document.activeElement);
  wbMapThemeDialog.fill(host);
  if (at >= 0) wbMapCache.defer(() => controls()[at]?.focus({ preventScroll: true }));
};

//: A group of the panel: its head, then its rows.
wbMapThemeDialog.group = function (icon, label, rows) {
  const block = document.createElement("div");
  block.className = "wb-fmt-group";
  const head = document.createElement("h4");
  head.className = "wb-fmt-head";
  const mark = document.createElement("i");
  mark.className = `ph ph-${icon}`;
  mark.setAttribute("aria-hidden", "true");
  const words = document.createElement("span");
  words.textContent = label;
  head.append(mark, words);
  block.append(head, ...rows);
  return block;
};

//: A row of the panel: a name, and its control in the control track. A `div`, not a `label`: `enhanceSelect` leaves the
//: real `<select>` at 1px beside its own opener, so a label would send the click to the half nobody can see.
wbMapThemeDialog.row = function (label, ...controls) {
  const row = document.createElement("div");
  row.className = "wb-fmt-row";
  const name = document.createElement("span");
  name.className = "wb-fmt-label";
  name.textContent = label;
  row.append(name, ...controls);
  return row;
};

wbMapThemeDialog.select = function (label, options, value, onChange) {
  const select = document.createElement("select");
  select.setAttribute("aria-label", label);
  for (const [key, words] of options) {
    const option = document.createElement("option");
    option.value = key;
    option.textContent = words;
    select.appendChild(option);
  }
  select.value = value;
  select.addEventListener("change", () => onChange(select.value));
  return select;
};

wbMapThemeDialog.fill = function (host) {
  const { group, row, select, scope } = wbMapThemeDialog;
  const whole = (fields) => fields.map(wbMapThemeRow);
  const [look, topics, lines] = WB_MAP_THEME_GROUPS;
  const forWhom = row("For", select("Which topics these set",
    [["map", "Every topic"], ["0", "The centre"], ["1", "Main branches"], ["2", "Sub-topics"]], scope, (value) => {
      wbMapThemeDialog.scope = value;
      wbMapThemeDialog.sync();
    }));
  const reset = smallButton(
    "ph:arrow-counter-clockwise Bring every topic back to the map",
    "Drop the look set on each topic one at a time, so they all follow this map",
    () => wbMapClearEveryTopic()
  );
  reset.classList.add("ghost", "wb-map-look-reset");
  host.replaceChildren(
    group(look.icon, look.label, [...wbMapThemeDialog.saved(), ...whole(look.fields)]),
    group(topics.icon, topics.label, [forWhom, ...(scope === "map" ? whole(topics.fields) : wbMapThemeLevelRows(Number(scope))), reset]),
    group(lines.icon, lines.label, whole(lines.fields)),
  );
};

wbMapThemeDialog.saved = function () {
  //: **Saved looks** (L-mindmap-1): the whole theme under a name, kept in `prefs` like the rest of what the board remembers about looking (a look is a preference, not a map's content, so it needs no migration and follows the device). Applying one is a single theme patch, so it is one Undo step; keys the saved look never set are cleared so the map ends up exactly as saved. The server drops anything it does not know, so a look from a newer build degrades instead of failing.
  const looksKey = "wb-map-saved-looks";
  const readLooks = () => prefs.json(looksKey, {});
  const looksSelect = document.createElement("select");
  looksSelect.setAttribute("aria-label", "Apply a saved look to this map");
  const fillLooks = (picked = "") => {
    const saved = Object.keys(readLooks());
    looksSelect.replaceChildren(...[["", "Choose one to apply"], ...saved.map((n) => [n, n])].map(([value, label]) => {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = label;
      return option;
    }));
    looksSelect.value = saved.includes(picked) ? picked : "";
    //: Nothing saved: one button, and no empty list beside it.
    chooseRow.hidden = !saved.length;
    keepRow.firstElementChild.textContent = saved.length ? "" : "Saved looks";
    forgetLook.hidden = !looksSelect.value;
  };
  const saveLook = smallButton("ph:floppy-disk Save look", "Keep this map's look under a name, to apply to another map", async () => {
    const name = String((await promptDialog("What should this look be called?", "", { confirmLabel: "Save the look" })) ?? "").trim().slice(0, 40);
    if (!name) return;
    const saved = readLooks(), LOOKS_MAX = 20;
    if (!(name in saved) && Object.keys(saved).length >= LOOKS_MAX) {
      toast(`There is room for ${LOOKS_MAX} saved looks. Forget one first.`, "info");
      return;
    }
    saved[name] = JSON.parse(JSON.stringify(wbMapTheme()));
    if (!prefs.setJSON(looksKey, saved)) { toast("This browser would not keep the look.", "info"); return; }
    fillLooks(name);
    toast(voiceLine("done", `Saved the look “${name}”`));
  });
  const forgetLook = smallButton("ph:trash Forget", "Remove the chosen saved look (maps that use it keep their look)", () => {
    const saved = readLooks();
    const name = looksSelect.value;
    if (!(name in saved)) return;
    delete saved[name];
    prefs.setJSON(looksKey, saved);
    fillLooks();
  });
  looksSelect.addEventListener("change", async () => {
    forgetLook.hidden = !looksSelect.value;
    const look = readLooks()[looksSelect.value];
    if (!look) return;
    const patch = Object.fromEntries(Object.keys(wbMapTheme()).map((key) => [key, null]));
    if (await wbMapSetTheme({ ...patch, ...look })) {
      wbMapThemeDialog.scope = "map";
      wbMapThemeDialog.sync();
      toast(voiceLine("done", `Applied the look “${looksSelect.value}”`));
    }
  });
  const keep = document.createElement("span");
  keep.className = "wb-fmt-buttons";
  keep.append(saveLook, forgetLook);
  const chooseRow = wbMapThemeDialog.row("Saved looks", looksSelect);
  const keepRow = wbMapThemeDialog.row("", keep);
  fillLooks();
  return [chooseRow, keepRow];
};

//: **One level's own look** (decision 40): the seven fields a level can set,
//: each a select whose blank row is what the hierarchy draws there, so a
//: level that says nothing is never mistaken for one that says "none".
const WB_MAP_LEVEL_ROWS = [
  { key: "font_size", label: "Size", number: true, options: [["12", "S"], ["14", "M"], ["17", "L"], ["22", "XL"], ["28", "XXL"]] },
  { key: "bold", label: "Bold", bool: true },
  { key: "italic", label: "Italic", bool: true },
  { key: "shape", label: "Box", options: [["rounded", "Rounded"], ["pill", "Pill"], ["rect", "Box"], ["ellipse", "Ellipse"], ["circle", "Circle"], ["hexagon", "Hexagon"], ["diamond", "Diamond"], ["cloud", "Cloud"], ["chevron", "Chevron"], ["underline", "Underline"], ["none", "Plain"]] },
  { key: "spine", label: "Edge bar", options: [["solid", "Solid bar"], ["dashed", "Dashed bar"], ["none", "No bar"]] },
  { key: "fill", label: "Fill", options: [["solid", "Solid colour"], ["tint", "Tinted"], ["none", "No fill"]] },
  { key: "edge_width", label: "Line into it", options: [["thin", "Thin line"], ["normal", "Line"], ["thick", "Thick line"]] },
  { key: "effect", label: "Effect", options: [["shadow", "Shadow"], ["glow", "Glow"], ["none", "No effect"]] },
];

const WB_MAP_LEVEL_NAMES = ["the centre", "the main branches", "the sub-topics"];

function wbMapThemeLevelRows(level) {
  const theme = wbMapTheme();
  const name = wbMapLevelLooks.names(theme).hierarchy;
  const preset = WB_MAP_HIERARCHIES[name][level];
  const presetName = WB_MAP_THEME_GROUPS[0].fields.find((f) => f.key === "hierarchy").options.find(([v]) => v === name)[1];
  const own = theme.levels?.[String(level)] || {};
  const out = [];
  for (const field of WB_MAP_LEVEL_ROWS) {
    //: The centre has no line into it, so nothing to thicken.
    if (level === 0 && field.key === "edge_width") continue;
    const options = field.bool ? [["on", "On"], ["off", "Off"]] : field.options;
    const said = preset[field.key];
    const shown = said === undefined ? "default"
      : field.bool ? (said ? "on" : "off")
        : field.number ? wbMapSizeStepper.say(said)
          : (options.find(([v]) => v === String(said))?.[1] || String(said)).toLowerCase();
    const value = own[field.key];
    out.push(wbMapThemeDialog.row(field.label, wbMapThemeDialog.select(
      `${field.label}, for ${WB_MAP_LEVEL_NAMES[level]}`,
      [["", `${presetName}: ${shown}`], ...options],
      value === undefined ? "" : field.bool ? (value ? "on" : "off") : String(value),
      (raw) => wbMapSetLevelField(level, field.key, raw === "" ? null : field.bool ? raw === "on" : field.number ? Number(raw) : raw),
    )));
  }
  return out;
}

//: One field of one level's look, written as the whole `levels` set (the
//: server replaces it whole, so the Undo step that puts it back is exact).
function wbMapSetLevelField(level, field, value) {
  const levels = JSON.parse(JSON.stringify(wbMapTheme().levels || {}));
  const look = { ...(levels[String(level)] || {}) };
  if (value === null || value === undefined) delete look[field];
  else look[field] = value;
  if (Object.keys(look).length) levels[String(level)] = look;
  else delete levels[String(level)];
  return wbMapSetTheme({ levels: Object.keys(levels).length ? levels : null });
}

//: The row's "More colours": one colour chosen, written once when the picker shuts (so one Undo step).
wbMapThemeDialog.ownScheme = function (own) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "ghost small wb-map-own-scheme";
  button.textContent = "More colours";
  button.title = "Branch colours from one colour";
  button.addEventListener("click", async () => {
    if (!(await ensureModule("colourPicker"))) return;
    const opening = own || "#387fe3";
    let picked = opening;
    ColourPicker.open(button, {
      title: "Branch colours from one colour",
      value: opening,
      judge: { kind: "mark", mode: "both" },
      onChange: (hex) => (picked = hex),
      onClose: () => picked !== opening && wbMapSetTheme({ palette: picked }),
    });
  });
  return button;
};

//: One field of the whole map's look: a list of values, or its switches side by side.
function wbMapThemeRow(field) {
  const theme = wbMapTheme();
  if (field.kind === "select") {
    let options = field.options;
    //: What the lines draw when the map says nothing is the layout's (a logic chart's are elbows; K31).
    const drawn = field.key === "edge_style" && WB_MAP_LAYOUT_EDGE[wbMapLayout()];
    if (drawn) options = options.map(([value, words]) => [value === "" ? "curve" : value === drawn ? "" : value, words]);
    //: `null`, not `""`: the empty option is "this map says nothing", and the
    //: endpoint reads a null as the field being dropped from the theme.
    const value = String(wbMapLevelLooks.names(theme)[field.key] ?? theme[field.key] ?? (field.key === "edge_line" && theme.edge_dashed ? "dashed" : ""));
    //: A scheme of one's own is one colour, kept as its hex; the server makes the branches' colours from it.
    const own = field.key === "palette" && hexRgb.six(value) ? value : null;
    if (own) options = [...options, [own, "Your own"]];
    const select = wbMapThemeDialog.select(`${field.label}, for every topic on this map`, options, value,
      (raw) => wbMapSetTheme({ [field.key]: raw === "" ? null : field.number ? Number(raw) : raw }));
    return wbMapThemeDialog.row(field.label, select, ...(field.key === "palette" ? [wbMapThemeDialog.ownScheme(own)] : []));
  }
  const checks = document.createElement("span");
  checks.className = "wb-fmt-buttons";
  for (const { key, label } of field.checks) {
    const said = document.createElement("label");
    said.className = "wb-snap-label";
    const box = document.createElement("input");
    box.type = "checkbox";
    box.checked = Boolean(theme[key]);
    //: `null` rather than `false`: the theme is a sparse blob, and a map that
    //: says nothing about a field draws exactly as it did before any of this.
    box.addEventListener("change", () => wbMapSetTheme({ [key]: box.checked ? true : null }));
    const words = document.createElement("span");
    words.textContent = label;
    said.append(box, words);
    checks.appendChild(said);
  }
  return wbMapThemeDialog.row(field.label, checks);
}

function wbShowMapStats() {
  if (!wbIsMap()) {
    toast("Stats are about a map's tree: this board is a free canvas.");
    return;
  }
  const stats = wbMapStats(wbMapIndex());
  wbInfoDialog("What this map is made of", wbMapStatsList(stats));
}

//: The facts as a list: the dialog's body, and the sidebar's This map tab
//: (INBOX 596), one builder so the two never say different things.
//:
//: `brief` is the sidebar's: a word and its number per row, the whole sentence
//: as the row's title. Six bordered tiles there read as six things to press,
//: over the four that are.
function wbMapStatsList(stats, { brief = false } = {}) {
  const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
  const rows = [
    ["Topics", `${stats.nodes} (${stats.references} from the library, ${stats.topics} of their own)`, stats.nodes],
    ["Levels", `${plural(stats.depth, "level", "levels")} deep`, stats.depth],
    ["Biggest branch", stats.widest ? `${stats.widest.label} (${plural(stats.widest.kids, "topic", "topics")} under it)` : "None yet", stats.widest?.label || "None yet"],
    ["Cross-links", `${stats.crossLinks}`, stats.crossLinks],
    ["Categories", `${stats.categories}`, stats.categories],
    ["Folded", `${plural(stats.collapsed, "branch", "branches")}`, stats.collapsed],
  ];
  if (!brief) rows.splice(2, 0, ["Last topics", `${plural(stats.leaves, "topic", "topics")} with nothing under them`, stats.leaves]);
  if (stats.orphans) {
    rows.push(["Separate trees", `${plural(stats.orphans, "branch", "branches")} not hanging off the first one`, stats.orphans]);
  }
  const body = document.createElement("dl");
  body.className = `wb-map-stats${brief ? " is-brief" : ""}`;
  for (const [term, value, count] of rows) {
    //: The sidebar leaves out what the map has none of.
    if (brief && !count) continue;
    const name = document.createElement("dt");
    name.textContent = term;
    const said = document.createElement("dd");
    said.textContent = brief ? String(count) : value;
    if (brief) name.title = said.title = value;
    body.append(name, said);
  }
  return body;
}

//: A read-only dialog: a title, a block of content, one way out.
//:
//: `confirmDialog` is the app's dialog for a *question*, and its shape says
//: so: a sentence and two buttons, one of them destructive by default.
//: Reporting facts through it would put an OK and a Cancel under a table of
//: numbers, which asks the reader what they are agreeing to.
function wbInfoDialog(title, body) {
  const overlay = document.createElement("div");
  overlay.className = "modal-overlay confirm-overlay";
  overlay.setAttribute("role", "dialog");
  overlay.setAttribute("aria-modal", "true");
  overlay.setAttribute("aria-label", title);
  const card = document.createElement("div");
  card.className = "card modal-card space-dialog wb-info-card";
  const { close, open } = dialogLife(overlay);
  //: The head's X is the one way out (INBOX 548): a filled Close under a
  //: table of facts was a second, louder one.
  card.append(dialogHead(title, close), body);
  overlay.appendChild(card);
  open();
  //: The close, handed back: a dialog whose body holds an action that leads
  //: somewhere else (the map theme's "bring every topic back") has to be able
  //: to get out of the way first, because the confirmation it opens installs
  //: its own capture-phase Escape handler behind this one's.
  return close;
}

//: The three panels, resynced together.
//:
//: Called from the render as well as from `wbSyncMapChrome`, because all three
//: describe the map as it is *now*: the template offer has to go the moment a
//: second node exists, the legend has to grow a row when a node arrives from a
//: category nothing else on the map is filed under, and the focus bar counts
//: nodes. Syncing them only on board load left the offer sitting over a map
//: someone had already started building.
//:
//: `index` is passed in where the caller already has one: `wbMapIndex` walks
//: every object, and the render has just done that.
function wbSyncMapViews(index = null) {
  wbSyncMapFocusChrome(index);
  wbRenderMapLegend(index);
  wbSyncMapTemplates(index);
  wbSyncMapEmpty(index);
}

//: The way back from an empty map.
//:
//: Reported: "if i delete all nodes in a mindmap, I cant make more nodes."
//: Measured on the running app before touching anything: a map with zero
//: nodes drew no node to press Tab against, no node to right-click, and the
//: template offer is dismissible for good per board, so a map someone had
//: cleared had no route to a first topic at all.
//:
//: Shown at zero nodes only. At one node the template offer takes over, which
//: is the richer thing to say at that moment, and the two would otherwise
//: stack over the same canvas.
function wbSyncMapEmpty(passed = null) {
  const panel = document.getElementById("wb-map-empty");
  if (!panel) return;
  const index = wbIsMap() ? passed || wbMapIndex() : null;
  //: Centred, so only over nothing: with a note's card, a line or a picture there, `board-floats.js`'s bar says it.
  panel.hidden = !index || index.nodes.length > 0 || Boolean(wbState.nodes?.length || wbState.sketches?.length || wbState.objects?.length);
}

function wbMapTemplatesDismissedKey(boardId) {
  return `wbMapTemplatesDone:${boardId}`;
}

//: Shown when the map is still just its root, which is exactly when a
//: starting shape is worth offering and never after.
function wbSyncMapTemplates(passed = null) {
  const panel = document.getElementById("wb-map-templates");
  if (!panel) return;
  const boardId = window.currentBoardId;
  let dismissed = false;
  try {
    dismissed = Boolean(boardId && prefs.get(wbMapTemplatesDismissedKey(boardId), null));
  } catch {
    dismissed = false;
  }
  const index = wbIsMap() ? passed || wbMapIndex() : null;
  // Not while focus is on: they share the strip under the top bar, and a map
  // being read one branch at a time is not a map anyone wants a starting shape
  // for. Nor on one that holds note cards: it has begun, and board-floats.js offers to join them.
  panel.hidden = !index || dismissed || Boolean(wbMapFocusState) || index.nodes.length !== 1 || wbState.nodes?.length > 0;
  //: Drawn only while offered: its tiles come from the library, which this fetches (L-whiteboard-2500).
  if (!panel.hidden) wbRenderMapTemplates();
  wbSyncMapFirstHint(index);
}

//: **The first-open hint, shown once for this browser** (MINDMAP_PLAN §12.5,
//: "the empty map says how to start"; the audit in `archive/agent-remaining/mindmap.md`
//: found six actions reachable only from a ring nobody meets by accident).
//:
//: The lifetime the decision asks for is "gone on the first topic added and
//: never shown again", which is a *browser* flag rather than the templates
//: card's own per-board one: the point of the sentence is to teach that a topic
//: carries a ring, and a person who has built a branch has learned it. So the
//: flag is written the moment any map is seen with more than its root, which is
//: the same event the templates offer withdraws on.
//:
//: Written on the way past rather than on a node-created event on purpose:
//: this runs on every map render, so a map built in another tab, imported from
//: an outline or grown by the agent retires the hint just as a Tab press does.
const WB_MAP_FIRST_HINT_KEY = "wbMapFirstHintDone";

function wbSyncMapFirstHint(index) {
  const hint = document.getElementById("wb-map-first-hint");
  if (!hint) return;
  let done = false;
  try {
    done = Boolean(prefs.get(WB_MAP_FIRST_HINT_KEY, null));
  } catch {
    // A browser that refuses storage shows the hint every time, which is the
    // gentler of the two failures: the alternative is never showing it.
    done = false;
  }
  if (!done && index && index.nodes.length > 1) {
    done = true;
    try {
      prefs.set(WB_MAP_FIRST_HINT_KEY, "1");
    } catch {
      // Same reason as above.
    }
  }
  hint.hidden = done;
}

function wbDismissMapTemplates() {
  try {
    if (window.currentBoardId) {
      prefs.set(wbMapTemplatesDismissedKey(window.currentBoardId), "1");
    }
  } catch {
    // Not remembering the dismissal is a smaller failure than refusing to
    // dismiss it, so this is deliberately silent.
  }
  wbSyncMapTemplates();
}

//: The board's map nodes as a tree, rebuilt from `wbState.objects`.
//:
//: **A node whose parent is not on this board is a root**, which is why this
//: is not a walk down from `parent_id == null`. Same rule as `_build_tree`
//: server-side, for the same reason (§9.1): a stale pointer would otherwise
//: make every node under it vanish from the canvas while still sitting in the
//: database, which is the worst way to lose something.
function wbMapIndex() {
  const nodes = (wbState.objects || []).filter((o) => WB_MAP_KINDS.has(o.kind));
  const byId = new Map(nodes.map((o) => [o.id, o]));
  const childrenOf = new Map();
  const roots = [];
  for (const obj of nodes) {
    const parent = obj.parent_id != null ? byId.get(obj.parent_id) : null;
    if (!parent || parent.id === obj.id) {
      roots.push(obj);
    } else {
      if (!childrenOf.has(parent.id)) childrenOf.set(parent.id, []);
      childrenOf.get(parent.id).push(obj);
    }
  }
  // Sibling order throughout (`wbMapBySiblingOrder`), never the object
  // array's, so two renders of an unchanged map are identical.
  for (const list of childrenOf.values()) list.sort(wbMapBySiblingOrder);
  roots.sort(wbMapBySiblingOrder);
  for (const obj of nodes) obj._leaf = !childrenOf.has(obj.id);
  const index = { nodes, byId, childrenOf, roots };
  wbMapMarkBranchLayouts(index);
  return index;
}

//: **A structure per branch** (XMind; MINDMAP_PLAN "canvasdepth, ranked" row
//: 1): each topic under one whose `data.branch_layout` is set carries that
//: layout as `_bl` and the topic that set it as `_blTop`, the nearest one
//: winning, so the line and bar code reads its own layout without a walk up
//: the tree per line. Transient, like `_fresh`; never saved.
function wbMapMarkBranchLayouts(index) {
  if (!index.nodes.some((o) => o.data?.branch_layout || o._bl)) return;
  const stack = index.roots.map((o) => [o, null, null]);
  while (stack.length) {
    const [node, bl, top] = stack.pop();
    node._bl = bl || undefined;
    node._blTop = top ?? undefined;
    const own = node.data?.branch_layout;
    for (const kid of index.childrenOf.get(node.id) || []) stack.push([kid, own || bl, own ? node.id : top]);
  }
}

//: **A topic's place among its siblings** (INBOX 445; MINDMAP_PLAN §12.0
//: names Ctrl+Shift+arrows for it). Siblings were sorted by id, which made
//: creation order the only order a branch could ever have: Enter on a middle
//: topic put the new one at the end, and nothing could move a topic up. The
//: key is `data.order` when a topic has been placed and its own id when it
//: has not, which is the order every map made before this already had, and
//: the server sorts by the same key (`_sibling_key` in routes_whiteboard.py),
//: so the tree, the exports and the agent's outline agree with the canvas.
function wbMapOrderKey(obj) {
  const order = obj?.data?.order;
  if (typeof order === "number" && Number.isFinite(order)) return order;
  //: A topic still waiting for its id (negative, `wbMapAddChild`) goes after
  //: every saved one, where its real id will put it: first, a new trunk was
  //: taken for the map's centre and drawn at 22px until a reload (undo sweep
  //: 2026-11-30, its Redo drew it as the floating topic it is).
  return obj.id < 0 ? 2 ** 52 - obj.id : obj.id;
}

function wbMapBySiblingOrder(a, b) {
  return wbMapOrderKey(a) - wbMapOrderKey(b) || a.id - b.id;
}

//: The siblings a topic sits among: its parent's children, or the roots.
function wbMapSiblingsOf(index, node) {
  return node.parent_id != null && index.byId.has(node.parent_id)
    ? index.childrenOf.get(node.parent_id) || []
    : index.roots;
}

//: A key between two neighbours' keys, for a topic placed between them;
//: either side may be missing (the first or the last place).
function wbMapKeyBetween(before, after) {
  if (before && after) return (wbMapOrderKey(before) + wbMapOrderKey(after)) / 2;
  if (before) return wbMapOrderKey(before) + 1;
  if (after) return wbMapOrderKey(after) - 1;
  return null;
}

//: Every node reachable from `id`, itself first, deepest last. Seen-guarded
//: for the ring case above; every walk in this section goes through it.
function wbMapSubtree(index, id) {
  const start = index.byId.get(id);
  if (!start) return [];
  const found = [start];
  const seen = new Set([id]);
  for (let i = 0; i < found.length; i += 1) {
    for (const child of index.childrenOf.get(found[i].id) || []) {
      if (seen.has(child.id)) continue;
      seen.add(child.id);
      found.push(child);
    }
  }
  return found;
}

//: Branch colour, which is Coggle's rule: a **first-level** topic takes the
//: next colour of the palette and every descendant inherits it, unless a node
//: carries its own `data.color`, which then becomes what *its* subtree
//: inherits, so recolouring a branch recolours the branch, not one box.
//:
//: The palette is the categorical scale the graph tab already colours its
//: clusters with (`d3.schemeTableau10`, graph.js ~1405), not a new list of
//: hex. Two surfaces colouring "one group of related things" differently is
//: this app's recurring failure, and a map branch and a graph cluster are the
//: same idea seen twice.
//:
//: Computed for the whole board in one walk rather than per node: a node's
//: colour depends on its ancestors, so a per-node lookup would walk the tree
//: once per node to learn what a single walk already knew.
function wbMapColors(index) {
  const palette = wbMapPalette();
  const rainbow = !!wbMapTheme().rainbow;
  //: **Rainbow every level**: the `slot`th colour of the palette that is not the
  //: parent's (`_rainbow_pick` in wb_preview.py is the thumbnail's copy).
  const rainbowPick = (slot, inherited) => {
    const choices = palette.filter((c) => c !== inherited);
    const from = choices.length ? choices : palette;
    return from[slot % from.length];
  };
  const colors = new Map();
  const seen = new Set();
  let branch = 0;
  //: **A branch is as old as its oldest topic** (the owner, 2026-10-10:
  //: "when I added a mindmap node in between, it changed the colour of the
  //: other nodes in the branch"): a topic inserted between a root and its
  //: child is the newest id on the map, and by its own id it went to the end
  //: of the palette, shifting every branch after it. The server's
  //: `_map_branch_colors` orders a root's children the same way.
  const oldest = new Map();
  //: A topic still waiting for its id holds a negative one (`wbMapAddChild`),
  //: and is the newest on the map, not the oldest: by its own number Tab on a
  //: root moved every later branch one colour along until the server answered
  //: (L-mindmap-13: 41 of 41 topics repainted).
  const idAge = (id) => (id < 0 ? Number.MAX_SAFE_INTEGER / 2 - id : id);
  const ageOf = (node) => {
    if (oldest.has(node.id)) return oldest.get(node.id);
    oldest.set(node.id, idAge(node.id));
    let min = idAge(node.id);
    for (const child of index.childrenOf.get(node.id) || []) min = Math.min(min, ageOf(child));
    oldest.set(node.id, min);
    return min;
  };
  const walk = (node, inherited, slot = 0, depth = 0) => {
    if (seen.has(node.id)) return;
    seen.add(node.id);
    const picked = !node.data?.color && rainbow && depth > 1 && palette.length ? rainbowPick(slot, inherited) : null;
    const own = node.data?.color || picked || inherited || null;
    colors.set(node.id, own);
    //: Creation order, not sibling order: a branch keeps its colour when it
    //: is moved up or down (INBOX 445), and the Library's thumbnail, which
    //: hands out `MAP_BRANCH_PALETTE` by id on the server, keeps agreeing.
    const kids = [...(index.childrenOf.get(node.id) || [])].sort((a, b) => ageOf(a) - ageOf(b) || idAge(a.id) - idAge(b.id));
    kids.forEach((child, at) => {
      // `inherited == null` is true for exactly one generation, the roots'
      // own children, which *are* the first-level topics. Starting the colours
      // at the root instead would give every branch on the map the same
      // colour, which is the one thing branch colour exists not to do.
      const next = child.data?.color
        || (inherited == null && palette.length ? palette[branch++ % palette.length] : own);
      walk(child, next, at, depth + 1);
    });
  };
  for (const root of [...index.roots].sort((a, b) => idAge(a.id) - idAge(b.id))) walk(root, null);
  return colors;
}

//: **Which topics are filled**, `Map<id, boolean>`, in one walk for the same
//: reason `wbMapColors` is: a fill can come from any ancestor. The owner's
//: ask was "the option to fill an individual node or have it cascade to its
//: children as well", so `data.fill` is `self` (this topic alone), `branch`
//: (this topic and everything under it, including topics added later) or
//: `none` (one topic kept unfilled inside a filled branch; what is under it
//: still belongs to the branch, so the choice touches exactly the box it was
//: made on). No field is no choice: the topic follows its branch.
function wbMapFills(index) {
  const fills = new Map();
  const seen = new Set();
  const walk = (node, inherited) => {
    if (seen.has(node.id)) return;
    seen.add(node.id);
    const own = node.data?.fill;
    //: `solid` (a topic filled in its branch colour, §14) is this topic's
    //: alone; `self` and `branch` are the tint; `none` is an explicit no that
    //: beats a branch above it and a level's fill (`wbMapFillOf`); nothing
    //: said is `undefined`, which is where the level's fill comes in.
    fills.set(node.id, own === "solid" ? "solid"
      : own === "self" || own === "branch" ? "tint"
        : own === "none" ? false : inherited);
    const next = own === "branch" ? "tint" : inherited;
    for (const child of index.childrenOf.get(node.id) || []) walk(child, next);
  };
  for (const root of index.roots) walk(root, undefined);
  return fills;
}

//: The nodes a collapsed branch hides. The collapsed node itself stays, it
//: is the thing you click to get the branch back, and it carries the count
//: badge that says how much is behind it.
function wbMapHidden(index) {
  const hidden = new Set();
  for (const node of index.nodes) {
    if (!node.data?.collapsed) continue;
    for (const descendant of wbMapSubtree(index, node.id)) {
      if (descendant.id !== node.id) hidden.add(descendant.id);
    }
  }
  return hidden;
}

//: What a node is *called*. A topic says what it says; a reference node's
//: label was resolved server-side (`_reference_label`) and arrives in
//: `wbMapState.labels`, with `data.content` as the fallback covering the
//: moment between creating one and the next tree refresh.
function wbMapLabel(obj) {
  if (obj.kind === "topic") return obj.data?.content || "";
  //: A caption the person gave a reference node wins over the item's name
  //: (B38); without one the node still follows the item's name.
  if (obj.data?.caption) return obj.data.caption;
  //: Before the cached label: it may hold the title from before the note turned private.
  if (obj.kind === "note" && typeof allEntries !== "undefined" && allEntries.some((e) => e.id === obj.data?.ref_id && e.is_private)) return "Private note";
  const resolved = window.wbMapState?.labels?.get(obj.id);
  if (resolved) return resolved;
  return obj.data?.content || `${obj.kind} ${obj.data?.ref_id ?? ""}`.trim();
}

//: `**bold**`, `*italic*` and `` `code` `` inside a node's own text.
//:
//: **Built as DOM nodes, never as an HTML string.** A node's text is the one
//: thing on a map guaranteed to be arbitrary user input, and this app's own
//: rule (and its CSP) says the same thing twice: nothing user-written reaches
//: `innerHTML`. `document.createTextNode` cannot be escaped wrongly because
//: there is no escaping step to get wrong.
//:
//: Inline only. A node label is a phrase, not a document, the full markdown
//: pass (`renderMarkdown`, which a text box reaches through `data.md`) builds
//: paragraphs and headings, which inside a 56px box is a worse answer than no
//: formatting at all.
//:
//: Each alternative is anchored and bounded by a negated class, so there is no
//: nested quantifier for CodeQL's polynomial-ReDoS shape to find.
//: A fourth alternative reads `[text](address)` (L375). Same shape as the others (a negated class on each side, no nested quantifier).
const WB_MAP_INLINE = /(\*\*[^*\n]+\*\*|\*[^*\n]+\*|`[^`\n]+`|\[[^\]\n]+\]\([^)\s]+\))/;
