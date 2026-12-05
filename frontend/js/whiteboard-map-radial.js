// whiteboard-map-radial.js: the tidy scope, cross-link looks, the radial ring, stamps, topic styles, line style, branch structures and boundaries.
// Split out of whiteboard-map.js (L-world-class-914): plain top-level functions in the shared global scope, called at run time only; nothing here runs at load.

// Whole-map when a root gained a child: a new top-level branch changes where
// every other branch has to sit, so tidying only the new one would leave it
// sitting on top of its neighbour.
function wbMapTidyBranchScope(parentId) {
  if (WB_MAP_COLUMN_LAYOUTS.has(wbMapLayout())) return null;
  const index = wbMapIndex();
  //: A structured branch that grows moves whatever sits beside its box.
  if (index.nodes.some((o) => o.data?.branch_layout)) return null;
  const parent = parentId != null ? index.byId.get(parentId) : null;
  return parent && parent.parent_id != null ? parent.parent_id : null;
}

//: The board top bar's map controls: a "Map" chip that says what this board
//: is, the layout picker, and Tidy. All three are hidden on an ordinary
//: whiteboard rather than disabled, a control that can never apply here is
//: not a control you want to read past on every other board.
//:
//: The chip is `.library-chip`, which is the app's own filter-chip recipe
//: (DESIGN.md, "the interactive filter chip"), not a badge invented for the
//: canvas.
//: The whiteboard tools a map has no use for, by the tool name the dock
//: button carries. Freehand, the highlighter, the eraser and the fill paint on
//: a surface a map does not have; the six shapes, the sticky, the free text
//: box and the image place things a tree cannot hold, since everything on a
//: map is a node with a parent. Kept as a set rather than read off the hidden
//: sections, because this also has to answer "was the tool that is *currently*
//: selected one of these" after a board-to-map switch.
const WB_BOARD_ONLY_TOOLS = new Set([
  "draw", "highlighter", "eraser", "bucket",
  "line", "arrow", "rect", "circle", "triangle", "diamond",
  "sticky", "text", "frame",
]);

//: Which dock sections a map shows (MINDMAP_PLAN.md §12.0).
//:
//: The owner: "even though it is built off the whiteboard, it isnt the white
//: board and they needs to stay relatively separate with the mindmap having
//: controls specific to it, but the mindmap can keep important and usable
//: parts of the whiteboard." So this is a split, not a second dock: the
//: sections that only make sense on a board are marked in the markup, the
//: map's own sections are marked the other way, and the shared three (move,
//: connect, edit) carry no marker at all and are never touched here.
//: **The rail says which of the map's two connections its Connect tools
//: make** (MINDMAP_PLAN §13c). §13.3 measured the exact place the owner's
//: "there are two types of connections" is *felt*: the Connect section's two
//: buttons are the only things on screen with the word Connect on them, and
//: both make a **cross-link**. Nothing on the rail makes a branch, because a
//: branch is Tab, Enter, the ring or the node's own `+`. The words are the
//: cheapest possible fix and the one the plan asked for: on a map the tools
//: say cross-link and the section says what the other kind is and where it
//: comes from. On a board there is only one kind of link, so the board's own
//: words are left exactly as they were.
const WB_CONNECT_WORDS = {
  map: {
    section: ["Cross-link", "Join two branches without changing the tree. A branch itself is Tab, or the topic's own +"],
    "link-straight": ["Cross-link (C)", "Cross-link (C): drag from one topic to another. It is drawn in this map's own line style, dashed, and joins two branches without changing the tree"],
    "link-curved": ["Cross-link (C)", "Cross-link (C): drag from one topic to another"],
  },
  board: {
    section: ["Connect", "Join two things together"],
    "link-straight": ["Straight link (C)", "Straight link (C): drag from one card to another"],
    "link-curved": ["Curved link (Shift+C)", "Curved link (Shift+C): drag from one card to another"],
  },
};

function wbMapCrossLinkLook(parsed) {
  const ends = wbMapCrossLinkLook.ends(parsed);
  if (!ends) return null;
  const { source, target } = ends;
  if (!wbMapCrossLinkMemo) {
    const index = wbMapIndex();
    wbMapCrossLinkMemo = { index, colors: wbMapNodeColors(index), layout: wbMapLayout(), looks: new Map() };
    queueMicrotask(() => { wbMapCrossLinkMemo = null; });
  }
  const { index, colors, layout } = wbMapCrossLinkMemo;
  //: **Found once per link per pass** (W30 D26). One render asked for the same link's look three times
  //: (the path, the hand-drawn check, the label), 300 links at 4x CPU were about 640 ms of it. Keyed on
  //: everything the drawing reads from its two ends, so a node moved between two asks in one task is
  //: never answered with the old line; a branch laid out as a block (`_bl`) is not kept at all.
  const sz = (item) => (item._block ? null : wbMapNodeSize(item));
  const sourceBox = sz(source);
  const targetBox = sz(target);
  const kept = !source._bl && !target._bl && target._blTop == null && !source._block && !target._block;
  const stamp = kept
    ? `${parsed.type}|${source.id}|${target.id}|${source.x},${source.y},${source.parent_id}|${target.x},${target.y},${target.parent_id}|${sourceBox.w}x${sourceBox.h}|${targetBox.w}x${targetBox.h}|${parsed.bend ? `${parsed.bend.x},${parsed.bend.y}` : ""}|${JSON.stringify(parsed.sourceAnchor || 0)}${JSON.stringify(parsed.targetAnchor || 0)}`
    : "";
  const held = stamp ? wbMapCrossLinkMemo.looks.get(stamp) : undefined;
  if (held !== undefined) return held;
  const found = wbMapCrossLinkLook.built(parsed, source, target, index, colors, layout);
  if (stamp) wbMapCrossLinkMemo.looks.set(stamp, found);
  return found;
}

//: Whether a link is drawn by the map (both ends topics on a map), without drawing it.
wbMapCrossLinkLook.ends = function (parsed) {
  if (!wbIsMap() || !parsed?.type?.startsWith("link-")) return null;
  const source = wbLinkItem(parsed.sourceKind || "node", parsed.sourceId);
  const target = wbLinkItem(parsed.targetKind || "node", parsed.targetId);
  return source && target && WB_MAP_KINDS.has(source.kind) && WB_MAP_KINDS.has(target.kind) ? { source, target } : null;
};

wbMapCrossLinkLook.built = function (parsed, source, target, index, colors, layout) {
  //: A leaf has no colour of its own (null in the map): it wears its
  //: branch's, so the nearest coloured ancestor is the one its line has.
  //: A root has none at all, so a link from one takes the target's branch,
  //: and failing both, the accent an uncoloured map line already draws in.
  const branchColour = (from) => {
    for (let at = from, hops = 0; at && hops < 64; hops++) {
      const own = colors.get(at.id);
      if (own) return own;
      at = at.parent_id != null ? index.byId.get(at.parent_id) : null;
    }
    return "";
  };
  const colour = branchColour(source) || branchColour(target) || currentAccentHex();
  //: Bent by hand: the board's own bent curve, still in the branch's colour
  //: and weight, since a bend is the one shape the map's lines cannot hold.
  if (parsed.bend && (parsed.bend.x || parsed.bend.y)) {
    const ends = wbResolveLinkEndpoints(parsed);
    if (!ends) return null;
    const line = wbLinkPathD("link-curved", ends.source, ends.target, null, 3, parsed.bend);
    return { line, d: line, ribbon: false, colour, width: 3 };
  }
  const style = wbMapTheme().edge_style || "curve";
  //: An end dropped on one of a topic's side ports keeps that side (K31):
  //: a board anchor is two fractions of the box, and a port on an edge's
  //: middle names the side the map's own pinned ends use.
  const sideOf = (f) => (!f ? null : f.y <= 0 ? "top" : f.y >= 1 ? "bottom" : f.x <= 0 ? "left" : f.x >= 1 ? "right" : null);
  const ghost = {
    ...target,
    data: { edge_style: style, edge_from: sideOf(parsed.sourceAnchor), edge_to: sideOf(parsed.targetAnchor) },
  };
  const line = wbMapEdgePathD(source, ghost, layout);
  const ribbon = wbMapEdgeIsRibbon(ghost);
  return {
    line,
    d: ribbon ? wbMapRibbonD(source, ghost, layout) : line,
    ribbon,
    colour,
    width: 3 * wbMapEdgeWeight(ghost),
  };
};

//: Where a drawn line starts and ends, read off its own path: the first
//: `M x y` and the last pair of numbers, which is the end point in every
//: command the map's lines use (L, C, and the elbow's run of Ls). The link's
//: handles sit here, so on a map they are on the line that is drawn rather
//: than on the board's anchor the link was first dropped on.
function wbPathEnds(d) {
  const nums = String(d).match(/-?\d*\.?\d+(?:e-?\d+)?/gi)?.map(Number) || [];
  if (nums.length < 4) return null;
  return {
    source: { x: nums[0], y: nums[1] },
    target: { x: nums[nums.length - 2], y: nums[nums.length - 1] },
  };
}

function wbMapCrossLinkType() {
  const style = window.wbMapState?.theme?.edge_style || "curve";
  return style === "straight" ? "link-straight" : "link-curved";
}

const WB_MAP_LINK_GLYPH = {
  curve: "M4 20 C4 11 20 13 20 4",
  straight: "M4 20 L20 4",
  elbow: "M4 20 L12 20 L12 4 L20 4",
};

function wbSyncMapLinkGlyph(button, isMap) {
  const svg = button?.querySelector("svg");
  if (!svg) return;
  let glyph = svg.querySelector("path.wb-map-link-glyph");
  for (const child of svg.children) {
    if (child !== glyph) child.classList.toggle("hidden", isMap);
  }
  if (!isMap) {
    glyph?.remove();
    return;
  }
  if (!glyph) {
    glyph = document.createElementNS("http://www.w3.org/2000/svg", "path");
    glyph.setAttribute("class", "wb-map-link-glyph");
    glyph.setAttribute("stroke-dasharray", "3 3");
    svg.appendChild(glyph);
  }
  glyph.setAttribute("d", WB_MAP_LINK_GLYPH[window.wbMapState?.theme?.edge_style] || WB_MAP_LINK_GLYPH.curve);
}

function wbSyncConnectWords(isMap) {
  const words = WB_CONNECT_WORDS[isMap ? "map" : "board"];
  //: Found by its role in the rail, not by its label: the label is what this
  //: function rewrites, so a lookup by `aria-label="Connect"` found nothing
  //: once a map had renamed it, and a board opened after a map kept the map's
  //: words.
  const section = document.querySelector("#wb-tool-group [data-tool=\"link-straight\"]")?.closest(".wb-tool-section");
  if (section) {
    const label = section.querySelector(".wb-tool-section-label");
    if (label) {
      label.textContent = words.section[0];
      label.title = words.section[1];
    }
    //: The group's own accessible name as well as the word in it: the label
    //: is `1x1` on screen (the rail's sections are named for a screen reader,
    //: not drawn), so the `aria-label` is what a screen reader actually says
    //: here and leaving it as "Connect" would keep the old vocabulary in the
    //: one place it is read aloud.
    section.setAttribute("aria-label", words.section[0]);
  }
  for (const tool of ["link-straight", "link-curved"]) {
    const button = document.querySelector(`#wb-tool-group [data-tool="${tool}"]`);
    if (!button) continue;
    button.setAttribute("aria-label", words[tool][0]);
    button.title = words[tool][1];
  }
  const straight = document.querySelector('#wb-tool-group [data-tool="link-straight"]');
  const curved = document.querySelector('#wb-tool-group [data-tool="link-curved"]');
  if (curved) curved.hidden = isMap;
  wbSyncMapLinkGlyph(straight, isMap);
}

function wbOpenMapRadial(node) {
  //: The ring lives in the page board's view (L-whiteboard-60): in an embed the plain menu opens instead.
  if (!wbInstances.onPage) return false;
  const ring = document.getElementById("wb-map-radial");
  const container = wbInstances.container();
  const host = document.getElementById("library-view-whiteboard");
  if (!ring || !container || !host || !node) return false;
  const box = wbItemBBox("object", node);
  if (!box) return false;
  // The node's centre in the view's own coordinates, through the live zoom
  // transform: the same route `wbUpdateSelectionBar` takes, because a ring
  // placed from the pointer instead would sit off-centre on every node whose
  // edge you happened to right-click.
  const t = d3.zoomTransform(container);
  const rect = container.getBoundingClientRect();
  const hostRect = host.getBoundingClientRect();
  const cx = rect.left - hostRect.left + t.applyX((box.minX + box.maxX) / 2);
  const cy = rect.top - hostRect.top + t.applyY((box.minY + box.maxY) / 2);
  wbMapRadialFor = node.id;
  //: The node's box on screen, not on the board: the slots are a fixed size in
  //: px whatever the zoom, so what the ring has to clear is what the node
  //: measures at the zoom in force.
  const shift = wbPlaceMapRadial(ring, host, cx, cy, {
    w: (box.maxX - box.minX) * t.k,
    h: (box.maxY - box.minY) * t.k,
  });
  //: **The topic goes with its ring.** A ring slid in from an edge is a ring
  //: whose hole no longer holds its topic, and the hole is the point of a pie
  //: (measured on a map's first topic, under the top bar: slid 118px down,
  //: the topic was behind the Add child sector). So the board pans by the
  //: same amount, once, and the topic is in the middle of the hole wherever
  //: it was on screen. Not animated: the ring is already drawn at the end
  //: position, and a board easing towards it would be a topic sliding
  //: through its own ring.
  if (shift && (shift.dx || shift.dy)) {
    d3.select(container).call(wbZoom.translateBy, shift.dx / t.k, shift.dy / t.k);
  }
  wbSyncMapRadialAlt(false);
  const collapse = document.getElementById("wb-radial-collapse");
  if (collapse) {
    const folded = Boolean(node.data?.collapsed);
    const label = folded ? "Open this branch again (C)" : "Fold this branch away (C)";
    collapse.title = label;
    collapse.setAttribute("aria-label", label);
    const name = collapse.querySelector(".wb-map-radial-name");
    if (name) name.textContent = folded ? "Unfold" : "Fold";
    //: A leaf has nothing to fold. Disabled rather than gone: a ring whose
    //: slots move about with the node under them is a ring nobody can learn.
    collapse.disabled = (wbMapIndex().childrenOf.get(node.id) || []).length === 0;
    const glyph = collapse.querySelector("i");
    if (glyph) glyph.className = `ph ph-caret-circle-${folded ? "right" : "down"}`;
  }
  wbMarkMapRadialNode(node.id);
  wbUpdateSelectionBar();
  return true;
}

//: The node an open ring acts on, or null. Every slot goes through this so a
//: ring whose node has since been deleted closes instead of throwing.
function wbMapRadialNode() {
  if (wbMapRadialFor == null) return null;
  const node = (wbState.objects || []).find((o) => o.id === wbMapRadialFor);
  if (!node || !WB_MAP_KINDS.has(node.kind)) {
    wbCloseMapRadial();
    return null;
  }
  return node;
}

//: Everything the strip and the radial can set on a node, in one list, so a
//: copy carries what the original wore and "reset to the branch" clears
//: exactly the same set. A key added to one and not the other is how a copy
//: quietly loses its colour.
//:
//: The line's own four (`edge_style`, `edge_dashed`, `edge_width`,
//: `edge_arrow`) belong here for the same reason its label always did: they
//: are written from the strip and the link ring onto the node, so a branch
//: copied without them comes out drawn differently from the one it was copied
//: from. The first two were missing until item 177 added the other two, which
//: is what made the gap worth closing rather than recording again: half a
//: line's look travelling with a copy is worse than none of it.
const WB_MAP_STYLE_KEYS = [
  "color", "bold", "italic", "font_size", "align", "icon", "link", "edge_label",
  "edge_label_dx", "edge_label_dy", "edge_label_size", "edge_label_bold", "edge_label_color", "edge_label_chip",
  "shape", "core", "spine", "fill", "effect", "edge_style", "edge_dashed", "edge_width", "edge_arrow",
  //: The waypoint on the line (§12.1 item 5's third) belongs with the other
  //: four for the same reason: it is written from the line itself onto the
  //: node, and a branch copied without it comes out drawn differently from the
  //: one it was copied from.
  "edge_bend", "edge_slide", "edge_from", "edge_to",
];

//: **Reaction stamps and votes** (Miro; MINDMAP_PLAN 14.4): six Phosphor
//: glyphs, not emoji, for decision 34's reason (an emoji is drawn
//: differently by every system), each with its count.
const WB_MAP_STAMPS = Object.freeze([
  ["up", "thumbs-up", "Vote"], ["heart", "heart", "Love it"], ["star", "star", "Star"],
  ["check", "check-circle", "Agree"], ["question", "question", "Question"], ["fire", "fire", "Hot"],
]);

//: **A stamp is a toggle per person** (INBOX 1493, "no wqay tp remove a stamp
//: vote"): a press adds yours, a second press takes yours back; `stamped` names
//: the stamps that are yours, each one counted in `stamps` too. A count from
//: before the toggle has no owner, so it comes down with the chip's menu:
//: Remove one ("one") or Clear all ("all"). Pure: returns the patch and the
//: words for the live region, or null when there is nothing to do.
function wbMapStampPatch(data, name, how) {
  const known = WB_MAP_STAMPS.find(([n]) => n === name);
  if (!known) return null;
  const stamps = { ...(data?.stamps || {}) };
  let mine = (Array.isArray(data?.stamped) ? data.stamped : []).filter((n) => stamps[n] > 0 && n !== name);
  const owned = Array.isArray(data?.stamped) && data.stamped.includes(name);
  const count = stamps[name] || 0;
  let said;
  if (how === "toggle" && owned) {
    stamps[name] = count - 1;
    said = `${known[2]}: yours taken back.`;
  } else if (how === "toggle") {
    if (count >= 999) return null;
    stamps[name] = count + 1;
    mine.push(name);
    said = `${known[2]}: yours added.`;
  } else if (!count) {
    return null;
  } else if (how === "one") {
    stamps[name] = count - 1;
    if (owned && stamps[name] > 0) mine.push(name);
    said = `${known[2]}: one removed.`;
  } else {
    delete stamps[name];
    said = `${known[2]}: cleared.`;
  }
  if (!(stamps[name] > 0)) delete stamps[name];
  return { stamps: Object.keys(stamps).length ? stamps : null, stamped: mine.length ? mine : null, said };
}

//: One press, one Undo step.
async function wbMapStampSet(node, name, how) {
  const patch = node ? wbMapStampPatch(node.data, name, how) : null;
  if (patch) await wbMapSetExtra(node, { stamps: patch.stamps, stamped: patch.stamped }, patch.said);
}

//: A topic's callout (canvasdepth2), read off its own data: content. The
//: card wraps (`data-extras`) only while it carries one, so every other topic
//: keeps the one row it has always been.
function wbMapPaintExtras(node, data) {
  const words = typeof data.callout === "string" ? data.callout.trim() : "";
  const callout = wbMapCache.part(node, "callout", Boolean(words));
  if (callout) {
    callout.hidden = !words;
    if (callout.textContent !== words) callout.textContent = words;
    callout.title = words ? "Callout: double-click to change it" : "";
  }
  const labels = Array.isArray(data.labels) ? data.labels.filter((l) => typeof l === "string" && l.trim()) : [];
  const stamps = WB_MAP_STAMPS.filter(([name]) => data.stamps?.[name] > 0);
  const tags = wbMapCache.part(node, "tags", labels.length > 0 || stamps.length > 0);
  if (tags) {
    tags.hidden = !labels.length && !stamps.length;
    const mine = Array.isArray(data.stamped) ? data.stamped : [];
    const key = `${labels.join("\u0000")}|${stamps.map(([name]) => `${name}${data.stamps[name]}${mine.includes(name) ? "m" : ""}`).join(",")}`;
    if (tags.dataset.key !== key) {
      tags.dataset.key = key;
      tags.replaceChildren(...labels.map((label) => {
        const chip = document.createElement("span");
        chip.className = "wb-map-tag";
        chip.textContent = label;
        return chip;
      }), ...stamps.map(([name, glyph, said]) => {
        const yours = mine.includes(name);
        const wrap = document.createElement("span");
        wrap.className = "wb-map-stamp-wrap";
        const chip = document.createElement("button");
        chip.type = "button";
        chip.className = "wb-map-stamp";
        chip.dataset.stamp = name;
        chip.setAttribute("aria-pressed", String(yours));
        chip.title = `${said}: ${yours ? "press to take yours back" : "press to add yours"}`;
        chip.setAttribute("aria-label", `${said}, ${data.stamps[name]}${yours ? ", yours included" : ""}. ${yours ? "Press to take yours back." : "Press to add yours."}`);
        const icon = document.createElement("i");
        icon.className = `ph ph-${glyph}`;
        icon.setAttribute("aria-hidden", "true");
        chip.append(icon, String(data.stamps[name]));
        const live = () => wbMapLiveDatum({ id: Number(node.dataset.id) });
        wrap.append(chip, kebabMenu([
          { label: "Remove one", title: "Takes one off the count", run: () => wbMapStampSet(live(), name, "one") },
          { label: "Clear all", title: "Every count of this stamp; Ctrl+Z brings them back", danger: true, run: () => wbMapStampSet(live(), name, "all") },
        ], `${said} stamp options`));
        return wrap;
      }));
    }
    tags.title = labels.length ? "Labels: double-click to change them" : "";
  }
  if (words || labels.length || stamps.length) node.dataset.extras = "";
  else delete node.dataset.extras;
}

//: Labels as one comma-separated answer; an empty answer from a topic that
//: has some keeps them (Escape is never destructive), removing is its row.
async function wbMapEditLabels(node) {
  if (!node) return;
  const current = Array.isArray(node.data?.labels) ? node.data.labels : [];
  const answer = String((await promptDialog("Labels for this topic, separated by commas (up to eight).", current.join(", "),
    { confirmLabel: current.length ? "Change the labels" : "Add the labels" })) ?? "");
  const next = [...new Set(answer.split(",").map((l) => l.trim().slice(0, 30)).filter(Boolean))].slice(0, 8);
  if (!next.length || next.join(",") === current.join(",")) return;
  await wbMapSetExtra(node, { labels: next }, current.length ? "Labels changed." : "Labels added.");
}

//: Add, change or (with an empty answer from a filled one) keep a callout;
//: removing is its own menu row, `wbMapEditLink`'s rule for Escape.
async function wbMapEditCallout(node) {
  if (!node) return;
  const current = String(node.data?.callout || "");
  const next = String((await promptDialog("What should the callout over this topic say?", current,
    { confirmLabel: current ? "Change the callout" : "Add the callout" })) ?? "").trim().slice(0, 200);
  if (!next || next === current) return;
  await wbMapSetExtra(node, { callout: next }, current ? "Callout changed." : "Callout added.");
}

//: A callout, labels or stamps changed: the field and the tidy that makes
//: room for the taller card are one Undo step.
async function wbMapSetExtra(node, patch, said) {
  await wbRecordGesture(async () => {
    await wbMapSetNodeStyle(node, patch);
    renderWhiteboardNow();
    if (wbMapLaysOut()) await wbMapTidy({ quiet: true });
  });
  renderWhiteboardNow();
  if (said) wbAnnounce(said);
}

//: What the line into a topic says. Stored on the child, which is the end of
//: a tree edge that has exactly one of them (see the schema's own comment),
//: and drawn by `wbRenderMapEdges`.
async function wbMapLabelEdge(id) {
  const index = wbMapIndex();
  const node = index.byId.get(id);
  if (!node) return;
  if (!index.byId.has(node.parent_id)) {
    toast("A trunk has no line into it to label.");
    return;
  }
  const current = node.data?.edge_label || "";
  const answer = await promptDialog(
    "What does the line into this topic say?",
    current,
    { confirmLabel: current ? "Change the label" : "Add the label" }
  );
  //: **An empty answer changes nothing.** `promptDialog` resolves `""` for
  //: Escape, Cancel and an empty field alike, so "empty removes it" would
  //: make Escape destructive. Removing is its own row in the node menu
  //: ("Take the label off the line"), the way Unlink is for a link.
  const text = String(answer ?? "").trim();
  if (!text) return;
  await wbMapSetNodeStyle(node, { edge_label: text.slice(0, 80) });
  renderWhiteboardNow();
}

//: "Back to the branch" (§12.0: "'Reset to branch' on any node"). Drops every
//: key the strip and the radial can set, in one list rather than one button
//: per property, which is what makes it usable as the way out of a node you
//: have over-decorated.
async function wbMapResetToBranch(id) {
  const node = (wbState.objects || []).find((o) => o.id === id);
  if (!node) return;
  const patch = {};
  for (const key of WB_MAP_STYLE_KEYS) patch[key] = null;
  await wbMapSetNodeStyle(node, patch);
  renderWhiteboardNow();
  //: What it goes back to depends on whether the map says anything (§13e):
  //: on a themed map a reset topic follows the map, and a toast that said
  //: "the branch's own look" over a topic that just took the map's would be
  //: describing the wrong thing.
  //: Every topic has a level now (§14), so what it goes back to is that.
  toast(Object.keys(wbMapTheme()).length
    ? "Back to following this map and its level."
    : "Back to its level's look and its branch's colour.");
}

//: **What Copy style carries from a topic** (MINDMAP_PLAN.md decision 42):
//: how it is drawn, never what it is. Not the icon, the core mark, the link,
//: the line's label or its waypoint: a pasted look that renamed a topic's
//: icon or bent its line would be pasting content.
const WB_MAP_PASTE_STYLE_KEYS = [
  "color", "bold", "italic", "font_size", "align", "shape", "spine", "fill", "effect",
  "edge_style", "edge_dashed", "edge_width", "edge_arrow",
];

//: A topic's look as a patch: every key, `null` where it says nothing, so a
//: paste makes the target look the same rather than adding to what it had.
function wbMapTopicStyle(node) {
  const style = {};
  for (const key of WB_MAP_PASTE_STYLE_KEYS) {
    const value = node?.data?.[key];
    style[key] = value === undefined || value === "" ? null : value;
  }
  return style;
}

function wbCloseMapLinkRadial() {
  const ring = document.getElementById("wb-map-link-radial");
  if (!ring || ring.classList.contains("hidden")) return;
  if (ring.contains(document.activeElement)) wbInstances.container()?.focus({ preventScroll: true });
  ring.classList.add("hidden");
  wbMapLinkRadialFor = null;
  wbMapLinkRadialCross = null;
}

//: A cross-link, read from a sketch row: its parsed data plus both topics,
//: or null for a sketch that is not one (an ordinary board connector, a link
//: to a card, a line whose ends are gone). One reader, because every slot
//: below and the renderer's own dashed class all have to agree about what
//: counts as a cross-link.
function wbMapCrossLinkInfo(sketchId) {
  if (!wbIsMap()) return null;
  const sketch = (wbState.sketches || []).find((x) => x.id === sketchId);
  if (!sketch) return null;
  let data = null;
  try {
    data = JSON.parse(sketch.data);
  } catch {
    return null;
  }
  if (!data || !String(data.type || "").startsWith("link-")) return null;
  const index = wbMapIndex();
  const source = index.byId.get(data.sourceId);
  const target = index.byId.get(data.targetId);
  if (!source || !target) return null;
  return { sketch, data, source, target, index };
}

//: A waypoint handle shown or hidden, with the line's `<g>` that shows its ends.
function wbMapEdgeShown(handle, on) {
  handle.classList.toggle("is-shown", on);
  handle.parentNode.classList.toggle("is-shown", on);
}

//: **Which lines show their waypoint handle without being pointed at.**
//:
//: Two routes, and the second is not a luxury. Hover (the `<g>` wrapper, in
//: the stylesheet) is the one that always works, because it needs nothing
//: selected and so never has the map strip over it. This one is the other
//: half: the lines of the topic you have selected show their handles while it
//: is selected, which is the route a keyboard selection reaches and the one
//: that says the control exists at all. A cheap attribute toggle over elements
//: the render already built, so it can run on every selection change rather
//: than forcing a re-render.
//: **Only the handles that change are touched** (FEAT-02's 100ms gate): this
//: walked every handle on the map twice per add and toggled each one (12ms
//: at 301 topics). The handles shown are the selected topic's own lines, so
//: the ones to show are found by their ends, and the ones to hide are the
//: ones showing now.
function wbSyncMapEdgeHandles() {
  const group = wbInstances.query("#wb-zoom-group .wb-map-edges");
  if (!group) return;
  const selected = wbIsMap() && wbMultiSelection.size <= 1 ? wbSelectedMapNode() : null;
  const id = selected ? String(selected.id) : null;
  const want = new Set();
  const cache = group._wbMapEdges;
  if (id && cache instanceof Map) {
    for (const [key, held] of cache) {
      const cut = key.indexOf(":");
      if (key.slice(0, cut) !== id && key.slice(cut + 1) !== id) continue;
      const handle = held.wrap.querySelector(".wb-map-edge-handle") || wbRenderMapEdges.grips(held.wrap);
      if (handle) want.add(handle);
    }
  }
  //: The line's own `<g>` carries the class too: the two end grips are shown by
  //: it, where a `:has()` on the handle made every class write on the board
  //: re-match two hundred lines (OPEN 813).
  for (const handle of group.querySelectorAll(".wb-map-edge-handle.is-shown")) {
    if (!want.has(handle)) wbMapEdgeShown(handle, false);
  }
  for (const handle of want) if (!handle.classList.contains("is-shown")) wbMapEdgeShown(handle, true);
  //: **The selected topic's lines are drawn last** (K31): SVG takes the
  //: pointer in paint order, and a sibling line sharing a leg (an elbow's
  //: trunk, a stack of topics under one another) lay over this line's end
  //: grips, so they could be seen and not pressed. Moved only when not
  //: already at the end; the next render puts the tree order back first.
  const wraps = new Set([...want].map((handle) => handle.parentNode).filter(Boolean));
  let at = group.lastElementChild;
  let last = 0;
  while (at && wraps.has(at)) {
    last += 1;
    at = at.previousElementSibling;
  }
  if (last < wraps.size) for (const wrap of wraps) group.appendChild(wrap);
  //: **The selected topic's own lines lend their middle to its grips**
  //: (MINDMAP_PLAN 15, row 3): their mid-line `+` sat under the add row and
  //: the waypoint handle (`deepen72a.js`, 4 overlaps at 1440, 8 at 390), so a
  //: press there was a guess between three controls. Hover still finds it
  //: on every other line.
  const layer = wbInstances.query("#wb-html-layer .wb-map-plus-layer");
  if (!layer) return;
  const aside = new Set(id ? layer.querySelectorAll(`.wb-map-edge-plus[data-parent="${id}"], .wb-map-edge-plus[data-child="${id}"]`) : []);
  for (const plus of layer.querySelectorAll(".wb-map-edge-plus.is-aside")) {
    if (!aside.has(plus)) plus.classList.remove("is-aside");
  }
  for (const plus of aside) plus.classList.add("is-aside");
}

function wbSyncMapChrome() {
  wbApplyMapFont();
  //: A note open on the board being left goes with it (decision 18).
  if (wbMapNoteState && !wbInstances.query(`.wb-object[data-id="${wbMapNoteState.id}"]`)) wbMapCloseNote();
  //: The map's line style can change here, and the cross-link tool draws it.
  if (wbIsMap()) wbSyncConnectWords(true);
  const isMap = wbIsMap();
  wbSyncToolSurfaces(isMap);
  wbSyncMapToolState();
  // A map that grows downward puts the branch spine on the node's top edge and
  // its chevron underneath: decided once here as a class on the view rather
  // than per node, since it is a property of the layout, not of any one node.
  document.getElementById("library-view-whiteboard")
    ?.classList.toggle("wb-map-down", isMap && wbMapLayout() === "tree-down");
  //: The switch says what it will do, not what the board is: a button whose
  //: label is the current state reads as a toggle that is already on, and this
  //: one changes the board rather than reporting it.
  const kind = document.getElementById("wb-board-kind-label");
  if (kind) kind.textContent = isMap ? "Turn into a whiteboard" : "Turn into a mind map";
  //: **The board menus a map has no use for** (MINDMAP_PLAN §12.5, INBOX 200:
  //: "what controls and tools are available and where"). The dock already
  //: hides thirteen board-only tools on a map (`wbSyncToolSurfaces`); the top
  //: bar was still offering the same things again as menus. Insert places a
  //: sticky, a text box, a shape or a bare note card, none of which a tree can
  //: hold (everything on a map is a node with a parent, which is what the map
  //: strip's own "Add from the library" makes). Arrange aligns, distributes
  //: and re-orders by hand, which is the layout's job on a map. Measured on a
  //: map of twelve topics before this: 60 controls reachable from the top bar,
  //: 21 of them board-only.
  //:
  //: Hidden, not disabled, for the reason the chip and the layout picker
  //: already are: a whole menu that can never apply here is not something to
  //: read past on every map.
  //:
  //: **Kept in the markup, and found through its button** (MINDMAP_PLAN
  //: decision 16). The two menus are not dead: the one top bar serves both
  //: kinds, and a board needs all 20 of their controls. And the wrap is
  //: found from the toggle, never from the menu, because an open menu that
  //: `escapeAndCapMenu` has moved to <body> is no longer inside its wrap:
  //: measured at 1280x520, Insert open on a board and a map opened without a
  //: click elsewhere (a view address, a keyboard path) left both toggles
  //: drawn on the map. The menu is closed and put home first, so the next
  //: board opens it from where it was built.
  for (const id of ["wb-insert-menu", "wb-arrange-menu"]) {
    const menu = document.getElementById(id);
    const toggle = document.querySelector(`.wb-topbar [aria-controls="${id}"]`);
    const wrap = toggle?.closest(".wb-board-menu-wrap");
    if (wrap) wrap.hidden = isMap;
    if (isMap && menu) {
      menu.classList.add("hidden");
      toggle?.setAttribute("aria-expanded", "false");
      restoreEscapedMenu(menu);
      menu.style.maxHeight = "";
    }
  }
  const chip = document.getElementById("wb-map-chip");
  const picker = document.getElementById("wb-map-layout");
  const tidy = document.getElementById("wb-map-tidy");
  if (chip) chip.hidden = !isMap;
  if (tidy) tidy.hidden = !isMap;
  if (picker) {
    picker.hidden = !isMap;
    picker.value = wbMapLayout();
  }
  wbSyncMapLinkStyle(isMap);
  //: Phase 5's own chrome. All of it is a *view* of the map, so it is synced
  //: from the same place the layout picker is rather than from wherever each
  //: happened to be changed: the failure this avoids is a control that reports
  //: a state the canvas disagrees with.
  const perspective = document.getElementById("wb-map-perspective");
  if (perspective) {
    perspective.value = wbMapPerspective();
    const row = perspective.closest(".wb-menu-row");
    if (row) row.hidden = !isMap;
  }
  const statsRow = document.getElementById("wb-map-stats-item");
  if (statsRow) statsRow.hidden = !isMap;
  const expandRow = document.getElementById("wb-map-expand-all");
  if (expandRow) expandRow.hidden = !isMap;
  const foldRow = document.getElementById("wb-map-fold-all");
  if (foldRow) foldRow.hidden = !isMap;
  const themeRow = document.getElementById("wb-map-theme-item");
  if (themeRow) themeRow.hidden = !isMap;
  //: The numbering switch (decision 17) says what the map does now.
  const numbered = document.getElementById("wb-map-numbered");
  if (numbered) {
    numbered.checked = Boolean(isMap && window.wbMapState?.numbered);
    const row = numbered.closest(".wb-menu-row");
    if (row) row.hidden = !isMap;
  }
  const dim = document.getElementById("wb-map-dim");
  if (dim) {
    dim.checked = Boolean(isMap && wbMapDim.on);
    const row = dim.closest(".wb-menu-row");
    if (row) row.hidden = !isMap;
  }
  //: The group itself as well as its rows: on a board it held nothing but
  //: its own heading, a group of zero rows drawn between two that have some.
  const mapSection = document.getElementById("wb-view-map-section");
  if (mapSection) mapSection.hidden = !isMap;
  if (!isMap && wbMapFocusState) wbMapFocusState = null;
  wbSyncMapViews();
}

//: **The map's line style, beside its layout** (K31). The theme's own
//: `edge_style`, which the theme dialog's Branch line, Shape already wrote:
//: the owner, in Free, could not find it. Shown as what the lines draw,
//: so a logic chart's elbow (`WB_MAP_LAYOUT_EDGE`) reads as Elbow; picking
//: that default stores nothing. One Undo step (`wbMapSetTheme`).
function wbSyncMapLinkStyle(isMap = wbIsMap()) {
  const select = document.getElementById("wb-map-link-style");
  if (!select) return;
  select.hidden = !isMap;
  if (isMap) select.value = wbMapTheme().edge_style || WB_MAP_LAYOUT_EDGE[wbMapLayout()] || "curve";
}

function wbMapSetLinkStyle(value) {
  const fallback = WB_MAP_LAYOUT_EDGE[wbMapLayout()] || "curve";
  return wbMapSetTheme({ edge_style: value === fallback ? null : value });
}

//: A branch's own structure, by the words its menu uses (XMind's list).
const WB_MAP_BRANCH_STRUCTURES = Object.freeze([
  ["logic-right", "Logic chart"], ["tree-down", "Org chart"], ["tree-table", "Tree table"], ["timeline", "Timeline"],
  ["fishbone", "Fishbone"], ["tree-both", "Map, both sides"], ["tree-right", "Tree, to the right"],
  ["tree-left", "Tree, to the left"], ["radial", "Radial"],
]);

//: Give a branch its own structure, or `null` to follow the map again: the
//: field and the tidy it causes are one Undo step.
async function wbMapSetBranchLayout(node, value) {
  if (!node) return;
  await wbRecordGesture(async () => {
    await wbMapSetNodeStyle(node, { branch_layout: value });
    await wbMapTidy({ quiet: true });
  });
  renderWhiteboardNow();
  const name = WB_MAP_BRANCH_STRUCTURES.find(([v]) => v === value)?.[1];
  wbAnnounce(name ? `This branch is laid out as ${name.toLowerCase()}.` : "This branch follows the map's layout again.");
}

//: **Dragging a node pins it.** The other half of the tidy bargain above: a
//: position you chose by hand is a decision, and the next Tidy has to leave it
//: alone or the gesture is pointless. Called from the object drag's own end
//: handler, and only for a real move on a map, a click that happened to
//: register as a zero-length drag must not silently pin anything.
//:
//: **The pin is drawn on the one topic, not by a render** (L-mindmap-26). The
//: render it used to schedule redrew every line the drop had moved: at 500
//: topics 93ms, landing in the next gesture's first frame (mapperf.js, the
//: branch pick-up after a first node drag, 162.6ms). The pin is one class (a
//: dashed border, no size change), and the only other thing that render
//: placed was the moved topics' mid-line `+` buttons, placed here for those
//: topics alone. `origin` is the drag's bulk origin, the branch it carried.
async function wbMapPinOnDrag(d, origin = null) {
  if (!wbIsMap() || !WB_MAP_KINDS.has(d.kind) || d.data?.pinned) return;
  d.data = { ...d.data, pinned: true };
  await wbSaveObject(d);
  wbItemElement("object", d.id)?.classList.add("wb-map-pinned");
  const moved = new Set([d.id]);
  for (const entry of origin?.values?.() || []) if (entry.kind === "object") moved.add(entry.item.id);
  wbRenderMapEdges({ only: moved, plusesOnly: true });
}

const WB_MAP_BOUNDARY_PAD = 12;

const WB_MAP_BRACE_GAP = 10;

const WB_MAP_BRACE_W = 14;

//: The box round a topic and every topic under it that is showing.
function wbMapBranchBox(index, hidden, id) {
  let box = null;
  for (const node of wbMapSubtree(index, id)) {
    if (hidden.has(node.id)) continue;
    const size = wbMapNodeSize(node);
    const r = { minX: node.x, minY: node.y, maxX: node.x + size.w, maxY: node.y + size.h };
    box = box
      ? { minX: Math.min(box.minX, r.minX), minY: Math.min(box.minY, r.minY), maxX: Math.max(box.maxX, r.maxX), maxY: Math.max(box.maxY, r.maxY) }
      : r;
  }
  return box;
}
