// whiteboard-map-node.js: a topic's inline text, its node build and paint, task tallies, numbers and branch drop targets.
// Split out of whiteboard-map.js (L-world-class-914): plain top-level functions in the shared global scope, called at run time only; nothing here runs at load.

function wbMapInlineText(el, raw) {
  if (!el) return;
  el.replaceChildren();
  //: **`$formula$` first** (L-mindmap-2), cut out before the bold, code and link grammar sees it, the way a note's inline text does: the same `INLINE_MATH_RE` rule (no space inside the dollars, "$5 and $10" stays money) and the same TeX-to-MathML drawing as the notes (`mdInlineMathElement`, which asks for the documents bundle itself if it has not loaded and redraws in place). Inline code needed nothing: `code` already draws as a code span above.
  const text = String(raw || "");
  const run = (chunk) => {
    for (const piece of String(chunk || "").split(WB_MAP_INLINE)) {
      if (!piece) continue;
      let tag = null;
      let inner = piece;
      const linked = /^\[([^\]\n]+)\]\(([^)\s]+)\)$/.exec(piece);
      //: A link whose address is not http, https or mailto stays the words it was typed as (L375): the same three schemes as a topic's own link, so a `javascript:` or `data:` address is never made live. The anchor carries the real address (a middle click and the status bar tell the truth), but a plain click only selects, as on any topic: it opens from Ctrl/Cmd or from a topic that was already selected before the press, through `window.open` with `noopener`, the way the Link door does.
      if (linked && WB_MAP_LINK_SCHEMES.test(linked[2])) {
        const anchor = document.createElement("a");
        anchor.className = "wb-map-inline-link";
        anchor.textContent = linked[1];
        anchor.href = linked[2];
        anchor.target = "_blank";
        anchor.rel = "noopener noreferrer";
        let wasSelected = false;
        anchor.addEventListener("pointerdown", () => { wasSelected = !!anchor.closest(".wb-selected"); });
        anchor.addEventListener("click", (ev) => {
          ev.preventDefault();
          if (el.isContentEditable) return;
          if (ev.ctrlKey || ev.metaKey || wasSelected) window.open(linked[2], "_blank", "noopener,noreferrer");
        });
        el.append(anchor);
        continue;
      }
      if (piece.length > 4 && piece.startsWith("**") && piece.endsWith("**")) {
        tag = "strong";
        inner = piece.slice(2, -2);
      } else if (piece.length > 2 && piece.startsWith("*") && piece.endsWith("*")) {
        tag = "em";
        inner = piece.slice(1, -1);
      } else if (piece.length > 2 && piece.startsWith("`") && piece.endsWith("`")) {
        tag = "code";
        inner = piece.slice(1, -1);
      }
      if (!tag) {
        el.append(document.createTextNode(piece));
        continue;
      }
      const marked = document.createElement(tag);
      marked.textContent = inner;
      el.append(marked);
    }
  };
  const math = typeof INLINE_MATH_RE === "undefined" || typeof mdInlineMathElement !== "function" ? null : new RegExp(INLINE_MATH_RE.source, "g");
  let cursor = 0;
  for (let hit = math?.exec(text); hit; hit = math.exec(text)) {
    run(text.slice(cursor, hit.index));
    el.append(mdInlineMathElement(hit[1].trim()));
    cursor = math.lastIndex;
  }
  run(text.slice(cursor));
}

//: **The topic's current object, not the one its handlers were built with.**
//: `wbBuildMapNode` runs once, when a node enters, and its handlers close over
//: that `d`; a state refresh (`fetchWhiteboardState`, an undo, a reload of the
//: board) replaces the object instances and d3 hands the node the new one, but
//: the closures keep the old. The resize grip then read a size the node no
//: longer had (found by `mapstrip.js`: a plain drag after "Back to the branch"
//: put the cleared 25px text size back, and saved the old object's data over
//: the new), and the link and reference doors opened the old target. Looked up
//: by id at the moment of use.
function wbMapLiveDatum(d) {
  return (wbState.objects || []).find((o) => o.id === d.id) || d;
}

//: The static half of a map node, built once as the node enters the DOM.
//:
//: **Only the parts every topic shows are built here** (L-mindmap-13): the
//: body, the words and the two add buttons. Every part that starts hidden (the
//: task box, markers, icon, picture, number, progress, note and link marks,
//: callout, labels, count badge, chevron and resize grip) is made by
//: `wbMapCache.part` the first time the paint pass or a hover has something
//: for it, in its old slot, with its old listeners. A plain topic was 25
//: elements of which 17 were hidden, and the first style recalculation of a
//: new topic (the Tab to typing path) walked all of them.
function wbBuildMapNode(el, d) {
  el.classed("wb-map-node", true);
  el.append("div").attr("class", "wb-map-node-body")
    .append("div").attr("class", "wb-map-text");
  const text = el.select(".wb-map-text");
  if (d.kind === "topic") {
    // A topic is renamed in place, through the same two functions a text box
    // uses: one edit path for the board, not two. A reference node has no
    // text of its own to edit: its label belongs to the note behind it, so
    // double-clicking one opens that note instead (below).
    text.on("dblclick", function (event) {
      event.stopPropagation();
      wbBeginTextEdit(this);
    });
    text.on("blur", function () {
      wbEndTextEdit(this);
      //: Trailing blank lines are not part of a name ("Central idea\n\n" was saved, sweep 1028b W16); Enter stays a new line (the owner, 2026-10-10).
      const edited = wbEditedText(this).replace(/\s+$/, "");
      //: **The topic as it is now, by the id the element wears** (INBOX 537):
      //: this closure's `d` is the row from when the node was built, and a
      //: state fetch or an Undo since replaced it; a rename saved through it
      //: wrote stale data, and one left open across an Undo renamed a topic
      //: that was not being edited (measured, `boardundo.js`).
      const live = this.isConnected
        ? (wbState.objects || []).find((o) => String(o.id) === this.closest(".wb-object")?.dataset.id)
        : null;
      if (!live) return;
      //: A rename is undoable like every other change to a topic, and only a
      //: real change is saved or recorded.
      if (live.data.content !== edited) {
        //: **A new topic's first name is part of making it** (audit FEAT-15):
        //: one Undo takes the topic away, as in XMind, rather than first
        //: renaming it back to "New topic". Only while its create is still
        //: the last step: anything done in between keeps the rename its own.
        //: The add is a recorded gesture, so its create is usually inside a
        //: batch with the tidy's moves.
        wbHistoryFor();
        const top = wbStacks.undo[wbStacks.undo.length - 1];
        const madeIt = (e) => e?.action === "create" && e.kind === "object" && e.id === live.id;
        if (!(live._fresh && (madeIt(top) || (top?.action === "batch" && top.entries.some(madeIt))))) {
          wbPushUndo({ action: "move", kind: "object", id: live.id, before: WB_KIND_INFO.object.payload(live) });
        }
        live.data = { ...live.data, content: edited };
        wbSaveObject(live);
      }
      delete live._fresh;
      // Back to the formatted view: `wbBeginTextEdit` put the raw source in
      // for editing, and without this the markers stay on screen as literal
      // asterisks until something else triggers a render.
      wbMapInlineText(this, live.data.content);
      //: **The keys stay on the map after a name is committed** (audit
      //: FEAT-16): the blur left focus on `<body>`, so a screen reader lost
      //: its place and announced nothing. Back to the canvas, which is where
      //: Tab and Enter already acted, and the name said. Only when nothing
      //: else took the focus: a press on another field keeps it.
      const label = wbMapLabel(live);
      wbMapCache.defer(() => {
        const at = document.activeElement;
        if (at && at !== document.body) return;
        wbInstances.container()?.focus({ preventScroll: true });
        wbAnnounce(label || "Untitled topic");
      });
    });
    text.on("keydown", function (event) {
      if (!this.isContentEditable) return;
      // While typing, Tab/Enter are text and the branch gestures must not
      // fire: the same `stopPropagation` the card editor above needs, and
      // for the same reason.
      event.stopPropagation();
      //: **Enter is a new line in the name** (the owner, 2026-10-10:
      //: "Pressing enter when typing on a mindmap node makes a new node
      //: instead of a new line"). A topic's name wraps (`pre-wrap`), so a
      //: second line is a real thing to want; plain Enter is the browser's
      //: own line break. The branch gestures stay one key away while typing,
      //: each committing the name first (the blur below saves it): Tab adds
      //: a child, Ctrl+Enter a sibling below, Shift+Enter a sibling above
      //: (the canvas's own Enter and Shift+Enter, MINDMAP_PLAN 3), and
      //: Escape, a press elsewhere or Ctrl+S's blur keep the name.
      const id = Number(this.closest(".wb-object")?.dataset.id);
      //: **Ctrl+Z on a topic just added, its name untouched, takes the topic
      //: away** (L-world-class-672): the editor holds focus and keeps the
      //: chord for its own history, which has nothing to undo yet, so the
      //: press did nothing. Once a letter is typed it is the field's again.
      const fresh = (wbState.objects || []).find((o) => o.id === id);
      if ((event.ctrlKey || event.metaKey) && !event.shiftKey && !event.altKey && event.key.toLowerCase() === "z" && fresh?._fresh && wbEditedText(this).replace(/\s+$/, "") === fresh.data.content) {
        event.preventDefault();
        this.blur();
        Promise.resolve(fresh._creating).then(() => wbUndo());
        return;
      }
      wbBuildMapNode.keys.call(this, event, id);
    });
    text.on("pointerdown", function (event) {
      if (this.isContentEditable) event.stopPropagation();
    });
  } else {
    el.on("dblclick", (event) => {
      event.stopPropagation();
      wbMapOpenReference(wbMapLiveDatum(d));
    });
  }

  const stopDrag = (event) => event.stopPropagation();
  //: **Two ways to grow the map, in one row.** `+` makes a topic; the second
  //: button makes a node that *points at* a real note, document, file or link
  //: (§5 item 11: the half §10.4 recorded as missing: "a reference node was
  //: never placed by hand", so the kind rendered and was unreachable outside
  //: the AI tools).
  //:
  //: A second button rather than a mode on `+`: the two are different acts,
  //: not two settings of one, and a `+` that sometimes opens a dialog is the
  //: "a second modal that only appears after you commit the first" shape
  //: CLAUDE.md records costing five reports on bookmark URLs. Both are also
  //: in the node's context menu, because a right-click is where people look
  //: for "what can I do with this" and these only appear on hover.
  //:
  //: A flex row rather than two absolutely-positioned buttons: two of them
  //: hand-placed off the same corner is how they come to overlap by a few
  //: pixels that a screenshot does not show, which this file has already had
  //: to fix twice for the count badge.
  const actions = el.append("div").attr("class", "wb-map-actions");
  actions.append("button")
    .attr("type", "button")
    .attr("class", "ghost small icon-only wb-map-add")
    .attr("title", "Add a child (Tab)")
    .attr("aria-label", "Add a child topic")
    .on("pointerdown", stopDrag)
    .on("click", (event) => {
      event.stopPropagation();
      wbMapAddChild(d.id);
    })
    .append("i").attr("class", "ph ph-plus").attr("aria-hidden", "true");
  actions.append("button")
    .attr("type", "button")
    .attr("class", "ghost small icon-only wb-map-ref")
    .attr("title", "Add a child from the library…")
    .attr("aria-label", "Add a child that points at a note, document, file or link")
    .on("pointerdown", stopDrag)
    .on("click", (event) => {
      event.stopPropagation();
      wbMapAddReference(d.id);
    })
    .append("i").attr("class", "ph ph-link-simple").attr("aria-hidden", "true");
}

//: A topic's branch keys while typing (Escape, Tab, Enter gestures), split from `wbBuildMapNode`; run with the text as `this`.
wbBuildMapNode.keys = function (event, id) {
  if (event.key === "Escape") {
    event.preventDefault();
    this.blur();
  } else if (event.key === "Tab" && !event.shiftKey && !event.ctrlKey && !event.altKey) {
    event.preventDefault();
    this.blur();
    if (id) wbMapAddChild(id);
  } else if (event.key === "Enter" && (event.ctrlKey || event.metaKey || event.shiftKey)) {
    event.preventDefault();
    this.blur();
    if (id) wbMapAddSibling(id, { above: event.shiftKey && !event.ctrlKey && !event.metaKey });
  }
};

//: **The ink a core node's label takes on its own fill** (INBOX 201: "I want
//: more and better ways to differentiate core idea nodes in the mindmap", and
//: MINDMAP_PLAN §12.5's decision that a core idea is told apart by shape,
//: weight and size at once).
//:
//: A core node is filled in its branch colour, so its label sits on a
//: saturated surface rather than on the card, and nothing in CSS can work out
//: which of black or white to write on `var(--wb-branch)`: `color-mix` cannot
//: branch on luminance, and a branch colour is a palette entry or anything the
//: colour picker was pointed at. So it is computed here, once per painted
//: node, by WCAG relative luminance.
//:
//: **Pure black and pure white, not the app's ink tokens.** The worst case is
//: a colour exactly at the crossover, where both candidates contrast equally:
//: with 0 and 1 that tie is 4.58:1, over the 4.5 bar, and every softer pair
//: drops it under (a `#0f1115` dark ink brings the same tie to 4.32:1, which
//: is a fail on some part of any palette). On a coloured fill this reads as
//: chart ink rather than as text on a page, which is what it is.
//:
//: The two themes need no second branch: the fill is the same palette entry in
//: both, so the contrast this returns holds in both.
const WB_CORE_INK_DARK = "#000000";

const WB_CORE_INK_LIGHT = "#ffffff";

function wbColourChannels(colour) {
  const value = String(colour || "").trim();
  const hex = value.match(/^#([0-9a-f]{3}|[0-9a-f]{6})$/i);
  if (hex) {
    const raw = hex[1];
    const wide = raw.length === 3 ? raw.split("").map((c) => c + c).join("") : raw;
    return [0, 2, 4].map((i) => parseInt(wide.slice(i, i + 2), 16));
  }
  const rgb = value.match(/rgba?\(([^)]+)\)/i);
  if (rgb) {
    const parts = rgb[1].split(",").map((n) => parseFloat(n));
    if (parts.length >= 3 && parts.every((n) => Number.isFinite(n))) return parts.slice(0, 3);
  }
  return null;
}

function wbRelativeLuminance(channels) {
  const [r, g, b] = channels.map((c) => {
    const v = Math.min(255, Math.max(0, c)) / 255;
    return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

//: **Read again only when the accent can have changed** (MINDMAP_PLAN 15,
//: row 4): once per render was a forced style recalculation of the whole tab
//: inside every add's paint (840 elements, the first of three per add at
//: 390). The accent comes from the root's own attributes (the theme, the
//: palette, Settings' custom colour on its style) and the system scheme, so
//: those, read without a style pass, say when to read it again.
function wbMapAccentInk(node) {
  const root = document.documentElement;
  let sig = window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "d" : "l";
  for (const attr of root.attributes) sig += `|${attr.name}=${attr.value}`;
  if (wbMapCache.accentInk == null || wbMapCache.accentFor !== sig) {
    wbMapCache.accentInk = wbCoreInkFor(getComputedStyle(node).getPropertyValue("--accent").trim()) || "";
    wbMapCache.accentFor = sig;
  }
  return wbMapCache.accentInk || null;
}

function wbCoreInkFor(colour) {
  const channels = wbColourChannels(colour);
  if (!channels) return null;
  const l = wbRelativeLuminance(channels);
  const onDark = (l + 0.05) / 0.05;
  const onLight = 1.05 / (l + 0.05);
  return onDark >= onLight ? WB_CORE_INK_DARK : WB_CORE_INK_LIGHT;
}

//: The ink itself when it reads on `bg` at 4.5:1, else the one that does.
function wbReadableInk(ink, bg, min = 4.5) {
  const a = wbColourChannels(ink), b = wbColourChannels(bg);
  if (!a || !b) return ink;
  const la = wbRelativeLuminance(a), lb = wbRelativeLuminance(b);
  const ratio = (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
  return ratio >= min ? ink : (wbCoreInkFor(bg) || ink);
}

//: The half that changes: label, branch colour, chevron, badge. Runs for
//: every visible map node on every render, so it does no work that the enter
//: selection could have done once.
function wbPaintMapNode(el, d, index, colors, fills) {
  const node = el.node();
  if (!node) return;
  const text = node.querySelector(".wb-map-text");
  // Never while it is being typed into: a render triggered by something else
  // moving on the board would otherwise replace the caret and the half-typed
  // word: the exact bug `objectUpdate` already avoids for a text box.
  if (text && document.activeElement !== text) {
    wbMapInlineText(text, wbMapLabel(d));
  }

  // A custom property rather than a colour on each part: the fill, the edge
  // and the branch's own edges all derive from one value in CSS, so a
  // recoloured branch cannot end up with a border of the old colour.
  // Set through CSSOM (`style.setProperty`), not a `style=` attribute: the
  // CSP rejects those outright, and thirty-five of them once shipped as
  // silently dead markup (CLAUDE.md).
  const colour = colors?.get(d.id);
  if (colour) node.style.setProperty("--wb-branch", colour);
  else node.style.removeProperty("--wb-branch");
  //: A core node is filled in that colour, so its label needs the ink that
  //: reads on it: see `wbCoreInkFor`. Written for every node rather than only
  //: the core ones, because a node marked core after this pass ran would
  //: otherwise take the previous node's ink until the next render.
  //: A topic with no branch colour (the centre) is filled in the accent, so
  //: its ink is worked out from that (§14: the centre is solid by default).
  const ink = colour ? wbCoreInkFor(colour) : wbMapAccentInk(node);
  if (ink) node.style.setProperty("--wb-core-ink", ink);
  else node.style.removeProperty("--wb-core-ink");

  const children = index?.childrenOf.get(d.id) || [];
  const collapsed = Boolean(d.data?.collapsed);
  const chevron = wbMapCache.part(node, "collapse", children.length > 0);
  if (chevron) {
    chevron.hidden = children.length === 0;
    chevron.title = collapsed ? "Expand this branch" : "Collapse this branch";
    chevron.setAttribute("aria-label", chevron.title);
    chevron.setAttribute("aria-expanded", collapsed ? "false" : "true");
    const icon = chevron.querySelector("i");
    if (icon) icon.className = collapsed ? "ph ph-caret-right" : "ph ph-caret-down";
  }
  // The whole subtree, not just the direct children: what the badge is
  // answering is "how much is folded away here", and a branch three deep
  // that reported "2" would be understating itself by an order of magnitude.
  const buried = collapsed && index ? wbMapSubtree(index, d.id).length - 1 : 0;
  const badge = wbMapCache.part(node, "count", buried > 0);
  if (badge) {
    badge.hidden = buried <= 0;
    badge.textContent = String(buried);
    const label = `Open the ${nounCount(buried, "topic")} folded in here`;
    badge.title = label;
    badge.setAttribute("aria-label", label);
  }
  el.classed("wb-map-collapsed", collapsed);
  el.classed("wb-map-pinned", Boolean(d.data?.pinned));
  //: The fill (`wbMapFills`): here rather than in `wbPaintMapNodeStyle`
  //: because it can come from an ancestor, which only the render's one walk
  //: of the tree knows.
  //: And a level's fill where neither said anything (decision 39):
  //: `wb-map-solid` is the branch colour with the ink that reads on it.
  const fill = wbMapFillOf(d, fills);
  el.classed("wb-map-filled", fill === "tint");
  el.classed("wb-map-solid", fill === "solid");
  //: Its level, for the stylesheet (padding and the spine a centre has none
  //: of) and for a sweep to read.
  const level = wbMapLevelOf(d);
  if (level === undefined) delete node.dataset.level;
  else node.dataset.level = String(level);
  //: **The spine is on the edge the parent is on** (MINDMAP_PLAN §13e). It is
  //: the left edge in every layout that grows right, the top edge downward
  //: (a class on the view, `wb-map-down`), and the *right* edge for a topic
  //: whose parent is to its right: a bar on the far side from the branch it
  //: belongs to points at nothing, which is the reason the downward case
  //: exists at all. Per node rather than per view, because both-sides has
  //: topics of both kinds on one map.
  const layout = d._bl || wbMapLayout();
  let mirrored = layout === "tree-left";
  if (layout === "tree-both" && index) {
    const parent = index.byId.get(d.parent_id);
    if (parent) mirrored = d.x + (d.width || WB_MAP_NODE_W) / 2 < parent.x + (parent.width || WB_MAP_NODE_W) / 2;
  }
  el.classed("wb-map-node-mirrored", Boolean(mirrored));
  const place = wbMapNumberOf(index, d.id);
  const number = wbMapCache.part(node, "number", Boolean(place));
  if (number) {
    number.hidden = !place;
    number.textContent = place;
  }
  const tally = index ? wbMapTaskTally(index).get(d.id) : null;
  const progress = wbMapCache.part(node, "progress", Boolean(tally));
  if (progress) {
    progress.hidden = !tally;
    if (tally) {
      progress.textContent = `${tally.done}/${tally.total}`;
      progress.title = `${tally.done} of ${nounCount(tally.total, "task")} under this topic are done`;
      progress.classList.toggle("wb-map-progress-complete", tally.done === tally.total);
    }
  }
  wbPaintMapNodeStyle(node, d);
}

//: **Every topic's count of the tasks under it** (decision 15), in one walk
//: of the tree per index rather than one walk per topic: the paint pass asks
//: for every visible node on every render, and a subtree walk each would be
//: the per-member cost 13a measured. Kept against the index object, which a
//: render builds once and drops afterwards.
const wbMapTaskTallies = new WeakMap();

function wbMapTaskTally(index) {
  let tallies = wbMapTaskTallies.get(index);
  if (tallies) return tallies;
  tallies = new Map();
  const visit = (node, seen) => {
    let done = 0;
    let total = 0;
    for (const child of index.childrenOf.get(node.id) || []) {
      if (seen.has(child.id)) continue;
      seen.add(child.id);
      const below = visit(child, seen);
      done += below.done;
      total += below.total;
      const task = child.data?.task;
      if (task === "open" || task === "done") {
        total += 1;
        if (task === "done") done += 1;
      }
    }
    if (total) tallies.set(node.id, { done, total });
    return { done, total };
  };
  const seen = new Set();
  for (const root of index.roots) {
    seen.add(root.id);
    visit(root, seen);
  }
  wbMapTaskTallies.set(index, tallies);
  return tallies;
}

//: **Every topic's place in the outline** (decision 17), `id -> "1.2"`, in
//: one walk per index for the reason the task tally is: the paint pass asks
//: for every visible node. A root has none, and each root counts from 1.
//: Sibling order is the index's (`wbMapBySiblingOrder`), which is the
//: server's `_sibling_key`, so the canvas and the exports agree.
const wbMapNumberCache = new WeakMap();

function wbMapNumbers(index) {
  let numbers = wbMapNumberCache.get(index);
  if (numbers) return numbers;
  numbers = new Map();
  const seen = new Set();
  const stack = (index.roots || []).map((root) => ["", root]);
  while (stack.length) {
    const [prefix, node] = stack.pop();
    if (seen.has(node.id)) continue;
    seen.add(node.id);
    const kids = index.childrenOf.get(node.id) || [];
    kids.forEach((child, i) => {
      const place = prefix ? `${prefix}.${i + 1}` : String(i + 1);
      if (!numbers.has(child.id)) numbers.set(child.id, place);
      stack.push([place, child]);
    });
  }
  wbMapNumberCache.set(index, numbers);
  return numbers;
}

//: This topic's number, or "" on a map that does not number its branches.
function wbMapNumberOf(index, id) {
  if (!index || !window.wbMapState?.numbered) return "";
  return wbMapNumbers(index).get(id) || "";
}

function wbMapOpenNote(id, anchor) {
  const node = (wbState.objects || []).find((o) => o.id === id);
  //: A note node (MINDMAP_PLAN 12.2 item 5, second half) opens the same shell on the
  //: notebook's own text; every other reference kind has no note of its own.
  const entryId = node?.kind === "note" && Number.isInteger(node.data?.ref_id) ? node.data.ref_id : null;
  if (!node || (WB_MAP_REFERENCE_KINDS.has(node.kind) && entryId == null)) return;
  //: The mark is a toggle: pressed again while its note is open, it closes
  //: (and saves) it, as the help popover's own '?' does.
  if (wbMapNoteState?.id === id) {
    wbMapCloseNote();
    return;
  }
  wbMapCloseNote();
  const target = anchor && anchor.isConnected && !anchor.hidden
    ? anchor
    : wbInstances.query(`.wb-object[data-id="${id}"]`);
  if (!target) return;
  const panel = document.createElement("div");
  panel.className = "help-popover wb-map-note-peek";
  panel.id = "wb-map-note-peek";
  panel.setAttribute("role", "dialog");
  const label = wbMapLabel(node) || "this topic";
  const said = entryId == null ? `The note behind ${label}` : `The text of ${label}`;
  panel.setAttribute("aria-label", said);
  const box = document.createElement("textarea");
  box.className = "wb-map-note-text";
  box.rows = 6;
  box.maxLength = entryId == null ? 10000 : 200000;
  box.value = typeof node.data?.note === "string" ? node.data.note : "";
  box.placeholder = "Write what this topic needs saying";
  box.setAttribute("aria-label", said);
  const hint = document.createElement("p");
  hint.className = "muted wb-map-note-hint";
  hint.textContent = entryId == null ? "Saved when you close it. Esc closes." : "Saved to the note when you close it. Esc closes.";
  panel.append(box, hint);
  //: Every key typed here is the note's: Tab, Enter and Delete are map
  //: gestures on the canvas, and Escape would also deselect the topic.
  panel.addEventListener("keydown", (event) => {
    event.stopPropagation();
    if (event.key === "Escape" || (event.key === "Enter" && (event.ctrlKey || event.metaKey))) {
      event.preventDefault();
      wbMapCloseNote({ restoreFocus: true });
    }
  });
  const outside = (event) => {
    if (panel.contains(event.target) || target.contains(event.target)) return;
    wbMapCloseNote();
  };
  document.addEventListener("pointerdown", outside, true);
  document.body.appendChild(panel);
  wbMapNoteState = { id, panel, anchor: target, outside, before: box.value, entryId, loaded: entryId == null };
  if (target.classList.contains("wb-map-note")) target.setAttribute("aria-expanded", "true");
  placeHelpPopover(panel, target);
  box.focus({ preventScroll: true });
  if (entryId != null) wbMapOpenNote.load(wbMapNoteState, box);
}

//: The whole branch's starting positions, in the shape `wbApplyBulkMove`
//: already understands. Reusing the marquee's own machinery rather than
//: writing a second mover: it already recomputes from a fixed baseline each
//: frame (rather than compounding a delta), and it already keeps each moved
//: node's tree edges and link sketches live, both of which this needs and
//: neither of which is obvious until they are missing.
function wbMapBranchDragOrigin(d, alone) {
  if (alone || !wbIsMap() || !WB_MAP_KINDS.has(d.kind)) return null;
  const index = wbMapIndex();
  const keys = wbMapSubtree(index, d.id)
    .filter((o) => o.id !== d.id)
    .map((o) => wbMultiKey("object", o.id));
  return keys.length ? wbCaptureBulkMoveOrigin(null, keys) : null;
}

//: The topic under the pointer that this branch could be dropped on, or null.
//:
//: **Geometry, not `elementFromPoint`.** The dragged node follows the pointer,
//: so it is the element under it for the whole gesture; the usual answer is to
//: turn its pointer events off mid-drag, which is a second state to get wrong.
//: The board already knows where everything is, so this asks it.
//:
//: A node's own descendants are excluded because dropping a branch inside
//: itself is the ring `/move` refuses, and an offer the server will reject is
//: worse than no offer.
function wbMapDropTargetAt(d, clientX, clientY) {
  const container = wbInstances.container();
  if (!container || !wbIsMap() || !WB_MAP_KINDS.has(d.kind)) return null;
  //: The one conversion every pointer read shares (`wbClientToBoard`): its
  //: origin is the per-gesture box, not a fresh measurement, since this runs
  //: on every frame of a branch drag after that frame wrote every moved
  //: edge's geometry, and it counts a scaled canvas as the hand-made sum did not.
  const [bx, by] = wbClientToBoard(clientX, clientY);
  const index = wbMapIndex();
  const forbidden = new Set(wbMapSubtree(index, d.id).map((o) => o.id));
  const hidden = wbMapConcealed(index);
  for (const node of index.nodes) {
    if (forbidden.has(node.id) || hidden.has(node.id)) continue;
    const size = wbMapNodeSize(node);
    if (bx >= node.x && bx <= node.x + size.w && by >= node.y && by <= node.y + size.h) {
      return node;
    }
  }
  return null;
}

//: **Reorder by dragging** (XMind, MindNode): a topic let go between two of
//: its siblings, in a layout that stacks them, takes that place, shown while
//: it is held by a line across the gap. The axis the siblings run along, per
//: layout; the rest (radial, Free, the column layouts) keep the drag a pin.
const WB_MAP_SLOT_AXIS = { "tree-right": "y", "tree-left": "y", "tree-both": "y", "logic-right": "y", "tree-down": "x", org: "x" };

//: The gap among its siblings the pointer is in, or null: off the siblings'
//: band, a trunk, or the place it already has.
function wbMapSiblingSlotAt(d, clientX, clientY) {
  if (!wbIsMap() || !WB_MAP_KINDS.has(d.kind)) return null;
  const index = wbMapIndex();
  const node = index.byId.get(d.id);
  const parent = node && index.byId.get(node.parent_id);
  const layout = node?._bl || wbMapLayout();
  const axis = WB_MAP_SLOT_AXIS[layout];
  if (!parent || !axis) return null;
  const [bx, by] = wbClientToBoard(clientX, clientY);
  const point = { x: bx, y: by };
  const box = (o) => ({ ...wbMapNodeSize(o), x: o.x, y: o.y });
  const hidden = wbMapConcealed(index);
  const pc = box(parent).x + box(parent).w / 2;
  const showing = wbMapSiblingsOf(index, node).filter((o) => !hidden.has(o.id));
  //: Both sides of a trunk are one list; the side the pointer is on is the one meant.
  const side = layout === "tree-both" ? showing.filter((o) => o.id === node.id || (o.x + box(o).w / 2 < pc) === (bx < pc)) : showing;
  const [along, size, cross, span] = axis === "y" ? ["y", "h", "x", "w"] : ["x", "w", "y", "h"];
  //: In the order they are drawn, which a laid-out branch shares with its keys.
  //: The dragged one counts from where it was picked up.
  const home = (o) => (o !== node ? o[along] : (along === "y" ? d._dragOriginY : d._dragOriginX) ?? o[along]);
  side.sort((p, q) => home(p) - home(q));
  const others = side.filter((o) => o.id !== node.id);
  if (!others.length) return null;
  const lo = Math.min(...others.map((o) => o[cross])), hi = Math.max(...others.map((o) => o[cross] + box(o)[span]));
  const first = others[0], last = others[others.length - 1];
  const reach = Math.max(...others.map((o) => box(o)[size]));
  if (point[cross] < lo - 24 || point[cross] > hi + 24) return null;
  if (point[along] < first[along] - reach || point[along] > last[along] + box(last)[size] + reach) return null;
  const at = others.filter((o) => o[along] + box(o)[size] / 2 < point[along]).length;
  const before = others[at - 1] || null, after = others[at] || null;
  const mine = side.indexOf(node);
  if ((side[mine - 1] || null) === before && (side[mine + 1] || null) === after) return null;
  const gap = before && after ? (before[along] + box(before)[size] + after[along]) / 2
    : before ? before[along] + box(before)[size] + 8 : after[along] - 8;
  const line = axis === "y" ? { x1: lo, y1: gap, x2: hi, y2: gap } : { x1: gap, y1: lo, x2: gap, y2: hi };
  return { parentId: parent.id, key: wbMapKeyBetween(before, after), line };
}

//: The line across the gap, in the overlay so it draws over the topics.
function wbMapShowSlotCue(slot) {
  let cue = document.getElementById("wb-map-slot-cue");
  if (!slot) {
    cue?.remove();
    return;
  }
  if (!cue) {
    cue = document.createElementNS("http://www.w3.org/2000/svg", "line");
    cue.id = "wb-map-slot-cue";
    cue.setAttribute("class", "wb-map-slot-cue");
    cue.setAttribute("pointer-events", "none");
    wbInstances.layer("wb-overlay-zoom-group")?.appendChild(cue);
  }
  for (const [k, v] of Object.entries(slot.line)) cue.setAttribute(k, String(v));
}

//: The drop: the topic takes the slot's key, loses a pin it had (it was
//: placed by the layout now), and the branch is laid out again, all one Undo
//: step from where the drag picked it up (`origins`).
async function wbMapDropAmongSiblings(d, slot, origins) {
  const index = wbMapIndex();
  const before = new Map(index.nodes.map((o) => [o.id, WB_KIND_INFO.object.payload(o)]));
  for (const [id, at] of origins) Object.assign(before.get(id) || {}, at);
  const { pinned: _pin, ...rest } = d.data || {};
  d.data = { ...rest, order: slot.key };
  await wbSaveObject(d);
  await wbMapTidy({ onlyBranch: wbMapTidyBranchScope(slot.parentId), quiet: true });
  renderWhiteboardNow();
  const entries = [];
  for (const obj of wbMapIndex().nodes) {
    const was = before.get(obj.id);
    if (was && (was.x !== obj.x || was.y !== obj.y || was.data !== obj.data)) entries.push({ action: "move", kind: "object", id: obj.id, before: was });
  }
  if (entries.length) wbPushUndo(entries.length === 1 ? entries[0] : { action: "batch", entries });
  wbAnnounce("Moved to that place among its siblings.");
}

function wbMapShowDropTarget(id) {
  if (wbMapDropTargetId === id) return;
  wbMapClearDropTarget();
  if (id == null) return;
  wbInstances.query(`.wb-object[data-id="${id}"]`)?.classList.add("wb-map-drop-target");
  wbMapDropTargetId = id;
}

function wbMapClearDropTarget() {
  wbMapShowSlotCue(null);
  if (wbMapDropTargetId == null) return;
  wbInstances.query(`.wb-object[data-id="${wbMapDropTargetId}"]`)
    ?.classList.remove("wb-map-drop-target");
  wbMapDropTargetId = null;
}
