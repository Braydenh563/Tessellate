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
  for (const [cls, title, label, icon, act] of [
    ["wb-map-add", "Add a child (Tab)", "Add a child topic", "ph ph-plus", wbMapAddChild],
    ["wb-map-ref", "Add a child from the library…", "Add a child that points at a note, document, file or link", "ph ph-link-simple", wbMapAddReference],
  ]) {
    actions.append("button")
      .attr("type", "button")
      .attr("class", `ghost small icon-only ${cls}`)
      .attr("title", title)
      .attr("aria-label", label)
      .on("pointerdown", stopDrag)
      .on("click", (event) => {
        event.stopPropagation();
        act(d.id);
      })
      .append("i").attr("class", icon).attr("aria-hidden", "true");
  }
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
  } else if ((event.ctrlKey || event.metaKey) && !event.shiftKey && !event.altKey && event.key.toLowerCase() === "z") {
    //: **Ctrl+Z on a topic just added, nothing typed, takes the topic away**
    //: (undo sweep 2026-11-30: the field had no history, so the press did
    //: nothing and the add could only be undone after Escape). Typed text
    //: keeps the browser's own undo.
    const live = (wbState.objects || []).find((o) => o.id === id);
    if (live?._fresh && wbEditedText(this).replace(/\s+$/, "") === live.data.content) {
      event.preventDefault();
      this.blur();
      wbUndo();
    }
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
//:
//: **Read before the render writes, off the root** (L-ui-modernisation-61):
//: read from the first topic's paint, with every topic just inserted, it
//: restyled the whole board (13,022 elements, 180ms opening 500 topics)
//: and the size pass restyled it all again. `renderWbObjects` asks first,
//: while the page is clean; every `--accent` is set on the root.
function wbMapAccentInk() {
  const root = document.documentElement;
  let sig = window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "d" : "l";
  for (const attr of root.attributes) sig += `|${attr.name}=${attr.value}`;
  if (wbMapCache.accentInk == null || wbMapCache.accentFor !== sig) {
    wbMapCache.accentInk = wbCoreInkFor(getComputedStyle(root).getPropertyValue("--accent").trim()) || "";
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
  const ink = colour ? wbCoreInkFor(colour) : wbMapAccentInk();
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
  const origin = keys.length ? wbCaptureBulkMoveOrigin(null, keys) : null;
  if (origin) origin.branchOf = d.id;
  return origin;
}

//: **A dragged branch is one layer** (L-mindmap-17). Every topic of it moved
//: by its own transform and every line inside it was rebuilt each step
//: (`wbMapRibbonD`, 27ms a step at 200 topics), though the whole branch moves
//: by one delta: measured by mapperf.js, 92ms of main-thread CPU a step at 200
//: topics against a 17ms budget. So the topics go into one element and the
//: lines with both ends in the branch into one SVG group, each carrying the
//: drag's translate, and a link with both ends inside is translated too. What
//: is still drawn per step is what crosses the branch's edge: the grabbed
//: topic's line up to its parent, and links to topics outside.
//:
//: The layer is undone by `wbMapDragLayer.close` at the drop and before any
//: render, so nothing else ever sees a topic outside `#wb-html-layer`'s own
//: children for longer than a gesture.
//:
//: **The smaller side is the one moved** (L-mindmap-18). Moving an element
//: restyles it and everything in it, about 50us an element on this app's
//: stylesheet, so lifting a 500-topic branch into the layer cost 200 to 350ms
//: on the first step (mapperf.js, CDP ThreadTime). When the branch is most
//: of the board it stays put: the board layer and the edge group carry the
//: drag's translate, and the topics and lines outside the branch go into a
//: layer that carries the opposite one. Whatever else the board layer holds
//: (pins, an editor) is held still by its own `translate`, so it is never
//: moved. The mid-line `+` layer rides with the branch: its buttons are
//: invisible until hovered and the drop's render places them again, and a
//: translate on it re-layerized its thousand buttons, 20 to 34ms a step.
//: Below `stayAt` members either side costs a few milliseconds, and lifting
//: keeps the branch above every topic it passes.
//: One shared name for the three steps (the global-scope ratchet).
const wbMapDragLayer = {
  live: null,
  stayAt: 32,

  open(origin, d, grabbedEl) {
    const html = wbInstances.query("#wb-html-layer");
    const edgeGroup = wbInstances.query("#wb-zoom-group .wb-map-edges");
    if (!origin || origin.layer || !html || !edgeGroup || !grabbedEl) return null;
    const ids = new Set([d.id]);
    for (const entry of origin.values()) if (entry.kind === "object") ids.add(entry.id);
    const inside = (edge) => ids.has(edge.parent.id) && ids.has(edge.child.id);
    const ends = (parsed) => (parsed.sourceKind === "object" && ids.has(parsed.sourceId)) && (parsed.targetKind === "object" && ids.has(parsed.targetId));
    //: The members in the order the layer holds them, so they go back in it.
    const itemOf = new Map([[grabbedEl, d]]);
    for (const entry of origin.values()) if (entry.el) itemOf.set(entry.el, entry.item);
    const all = [...html.children];
    const els = all.filter((el) => itemOf.has(el));
    const stay = els.length >= wbMapDragLayer.stayAt && all.length - els.length < els.length;
    const el = document.createElement("div");
    el.setAttribute("class", "wb-map-drag-layer");
    const edges = document.createElementNS("http://www.w3.org/2000/svg", "g");
    edges.setAttribute("class", "wb-map-drag-edges");
    const item = (child) => child.classList.contains("wb-object") || child.classList.contains("wb-card");
    const carried = stay ? all.filter((child) => !itemOf.has(child) && item(child)) : els;
    const home = carried.map((member) => [member, member.nextSibling, itemOf.get(member)]);
    //: Above every topic it passes, as the one grabbed topic was by its raise:
    //: the ranks are inline (`stackRank`), so this reads no layout. Staying,
    //: the still layer goes first at rank 0, under every member.
    el.style.zIndex = stay ? "0" : String(Math.max(0, ...all.map((child) => Number(child.style.zIndex) || 0)) + 1);
    for (const member of carried) el.appendChild(member);
    html.insertBefore(el, stay ? html.firstChild : null);
    //: Each line and link once, however many members listed it.
    const innerEdges = new Map();
    const innerLinks = new Map();
    const sort = (list, keep) => list.filter((item) => {
      if (item.parent ? !inside(item) : !ends(item.parsed)) return true;
      if (item.parent) innerEdges.set(item.el, item);
      else innerLinks.set(item.sketch.id, item);
      return keep;
    });
    d._mapEdges = sort(d._mapEdges || [], false);
    d._linkedSketches = sort(d._linkedSketches || [], false);
    for (const entry of origin.values()) {
      if (entry.mapEdges) entry.mapEdges = sort(entry.mapEdges, false);
      if (entry.linked) entry.linked = sort(entry.linked, false);
    }
    //: A line the capture made rigid (both topics moving) is an inside line:
    //: the layer carries it. Rewritten per move as well, its `d` was 25 to
    //: 29ms of every step of a 500-topic branch (mapperf drag median 12 to 72ms).
    for (const rigid of origin.rigidEdges || []) if (inside(rigid.edge)) innerEdges.set(rigid.edge.el, rigid.edge);
    origin.rigidEdges = (origin.rigidEdges || []).filter((rigid) => !inside(rigid.edge));
    //: So is a rigid link inside: the layer translates its group, and `holdLinks` draws it after the drop.
    //: Left rigid too, the drop's save rewrote all 300 paths in the drop frame (mapperf 25.2 to 57.8ms).
    origin.rigidLinks = (origin.rigidLinks || []).filter((rigid) => !innerLinks.has(rigid.pair.sketch.id));
    const innerWraps = new Set([...innerEdges.values()].map((edge) => edge.el.parentNode).filter(Boolean));
    const wraps = stay ? [...edgeGroup.children].filter((wrap) => !innerWraps.has(wrap)) : [...innerWraps];
    for (const wrap of wraps) edges.appendChild(wrap);
    edgeGroup.appendChild(edges);
    //: A link's group, found once (the same lookup `wbUpdateLinkedSketches`
    //: keeps), in one pass over the groups: a query per link was a walk of
    //: the document each, 300 of them for a branch carrying 300 links.
    const links = [...innerLinks.values()];
    const groups = new Map();
    if (links.some((pair) => !pair.el?.isConnected)) {
      for (const group of wbInstances.queryAll(".sketch-group[data-id]")) if (!groups.has(group.dataset.id)) groups.set(group.dataset.id, group);
    }
    for (const pair of links) if (!pair.el?.isConnected) pair.el = groups.get(String(pair.sketch.id)) || null;
    //: The branch's sizes as the pick-up measured them: a move resizes no
    //: topic, and the pointerup empties the cache before the drop draws the
    //: inside lines, which then measured every topic again (a query and a
    //: forced layout each, 30 to 57ms of a 50-topic drop).
    const sizes = new Map();
    for (const id of ids) {
      const size = wbMapNodeSizeCache?.get(id);
      if (size) sizes.set(id, size);
    }
    origin.layer = {
      el, edges, home, innerEdges: [...innerEdges.values()], links, grabbed: d, sizes,
      stay: stay ? {
        html, edgeGroup, members: els.map((member) => [member, itemOf.get(member)]),
        fixed: all.filter((child) => !itemOf.has(child) && !item(child) && !child.classList.contains("wb-map-plus-layer")),
      } : null,
    };
    wbMapDragLayer.live = origin;
    return origin.layer;
  },

  //: One step of the drag: a few writes, whatever the branch's size.
  move(layer, dx, dy) {
    const sign = layer.stay ? -1 : 1;
    layer.dx = dx;
    layer.dy = dy;
    layer.el.style.transform = `translate(${sign * dx}px, ${sign * dy}px)`;
    layer.edges.setAttribute("transform", `translate(${sign * dx} ${sign * dy})`);
    if (layer.stay) {
      //: The board layer's own transform is the zoom's, so the drag rides on
      //: the separate `translate` property, which applies outside it: in
      //: screen pixels, so scaled by the zoom.
      const k = d3.zoomTransform(wbInstances.container()).k || 1;
      layer.stay.html.style.translate = `${dx * k}px ${dy * k}px`;
      layer.stay.edgeGroup.setAttribute("transform", `translate(${dx} ${dy})`);
      for (const still of layer.stay.fixed) still.style.translate = `${-dx}px ${-dy}px`;
    }
    for (const pair of layer.links) pair.el?.setAttribute("transform", `translate(${dx} ${dy})`);
  },

  //: Whether a topic is outside the cull's ground both where it is and `dx, dy` back.
  offScreenBoth(item, dx, dy) {
    const w = item.width || WB_CARD_DEFAULT_SIZE.w;
    const h = item.height || WB_CARD_DEFAULT_SIZE.h;
    return wbCullNow.outside(wbCullNow.drawn, item.x, item.y, w, h) && wbCullNow.outside(wbCullNow.drawn, item.x - dx, item.y - dy, w, h);
  },

  //: Let go (or a render is about to run): every topic back where it was in
  //: the layer, carrying its own transform at its new place, and every inside
  //: line and link drawn once there, untranslated.
  close(origin = wbMapDragLayer.live) {
    const layer = origin?.layer;
    if (wbMapDragLayer.live === origin) wbMapDragLayer.live = null;
    if (!layer) return;
    origin.layer = null;
    const html = layer.el.parentNode;
    if (layer.stay) {
      layer.stay.html.style.translate = "";
      layer.stay.edgeGroup.removeAttribute("transform");
      for (const still of layer.stay.fixed) still.style.translate = "";
      for (const [member, item] of layer.stay.members) {
        //: **A topic off screen where it was and where it lands stays put until the cull shows it**
        //: (mapperf 500: writing all 499 transforms restyled every topic, 75ms of the drop's
        //: frame). It is hidden (`wb-culled`) and nowhere on screen either way; the cull places
        //: it as it comes on (`_wbPlaceLater`), and a render places every topic anyway.
        if (member.classList.contains("wb-culled") && wbMapDragLayer.offScreenBoth(item, layer.dx || 0, layer.dy || 0)) {
          member._wbPlaceLater = true;
          continue;
        }
        member.style.transform = wbItemTransform(item);
      }
    }
    for (let i = layer.home.length - 1; i >= 0; i -= 1) {
      const [member, next, item] = layer.home[i];
      if (!layer.stay) member.style.transform = wbItemTransform(item);
      if (html) html.insertBefore(member, next && next.parentNode === html ? next : null);
    }
    layer.el.remove();
    const edgeGroup = layer.edges.parentNode;
    for (const wrap of [...layer.edges.children]) edgeGroup?.appendChild(wrap);
    layer.edges.remove();
    const redrawEdges = wbMapDragLayer.holdEdges(layer);
    if (layer.sizes.size) {
      if (!wbMapNodeSizeCache) wbMapNodeSizeCache = new Map();
      for (const [id, size] of layer.sizes) if (!wbMapNodeSizeCache.has(id)) wbMapNodeSizeCache.set(id, size);
    }
    if (redrawEdges.length) wbUpdateMapEdges(redrawEdges, { onScreen: true });
    const redraw = wbMapDragLayer.holdLinks(layer);
    for (const pair of redraw) pair.el?.removeAttribute("transform");
    if (redraw.length) wbUpdateLinkedSketches(layer.grabbed.id, redraw);
  },

  //: **A link the whole drop carried keeps its translate** (L-mindmap-25: redrawing the 300 links
  //: inside a 500-topic branch was 45 to 80ms of its drop frame, mapperf). Both its ends moved by
  //: the drop's one delta, so the line it would be drawn as is the one it shows, moved by that
  //: delta: a map cross-link's drawing reads only its two ends' boxes, and a whole-tenth delta
  //: moves every number its ribbon prints by exactly that much. Bent, waypointed or carrying a
  //: connector's end, or a delta off the tenth, it is drawn now. A held link is drawn from its data
  //: when the page is next idle, by the next writer of its path (`wbUpdateLinkedSketches`, a
  //: render), or before anything reads it (a press, a key, the export). Returns the ones to draw.
  held: new Map(),
  holdLinks(layer) {
    const dx = layer.dx || 0;
    const dy = layer.dy || 0;
    const tenth = (v) => Math.abs(v * 10 - Math.round(v * 10)) < 1e-6;
    if ((!dx && !dy) || !tenth(dx) || !tenth(dy) || !layer.links.length) return layer.links;
    const edgy = (wbState.sketches || []).some((s) => typeof s.data === "string" && (s.data.includes('"sourceEdge"') || s.data.includes('"targetEdge"')));
    const redraw = [];
    for (const pair of layer.links) {
      const parsed = pair.parsed;
      const plain = pair.el?.isConnected && !(parsed.bend && (parsed.bend.x || parsed.bend.y)) && !parsed.points?.length && wbMapCrossLinkLook.ends(parsed);
      if (plain && !(edgy && wbFmtState.linkEdge?.dependents(pair.sketch.id).length)) wbMapDragLayer.held.set(pair.el, pair);
      else redraw.push(pair);
    }
    //: Not before the drop's own frame is painted: an idle slice there landed in it (mapperf 500, 84 to 98ms).
    //: One frame deep, through `wbMapCache.defer` so a board switch cancels it (audit 1028 B32): an idle
    //: wait asked inside the drop's frame starts after that frame is painted. One frame, not a loop.
    //: The press and key listeners go on now: a second grab inside the wait must draw first (review of c4fc07107).
    if (wbMapDragLayer.held.size || wbMapDragLayer.heldEdges) {
      wbMapDragLayer.arm();
      wbMapCache.defer(() => wbMapDragLayer.settleLater(), 1);
    }
    return redraw;
  },

  //: **The lines inside the branch keep the drop's translate too** (L-mindmap-20). Each inside line's wrap
  //: carries the delta as a `transform`, which is the line the redraw would make; `settleEdges` draws them
  //: from the data a few at a time when the page is idle, or all at once before anything reads them (a
  //: press, a key, the export, a render), as the held links. A delta off the tenth, or a branch under
  //: `stayAt`, draws at once.
  heldEdges: null,
  holdEdges(layer) {
    const dx = layer.dx || 0;
    const dy = layer.dy || 0;
    const tenth = (v) => Math.abs(v * 10 - Math.round(v * 10)) < 1e-6;
    if ((!dx && !dy) || !tenth(dx) || !tenth(dy) || layer.innerEdges.length < wbMapDragLayer.stayAt) return layer.innerEdges;
    wbMapDragLayer.settleEdges();
    const held = [];
    for (const edge of layer.innerEdges) {
      edge.el.parentNode?.setAttribute("transform", `translate(${dx} ${dy})`);
      held.push(edge);
    }
    wbMapDragLayer.heldEdges = held;
    wbMapDragLayer.arm();
    wbMapCache.defer(() => wbMapDragLayer.settleLater(), 1);
    return [];
  },

  //: Draws held lines, taking each one's translate off as it is drawn; with an idle `deadline`, as many as its time allows.
  settleEdges(deadline = null) {
    const held = wbMapDragLayer.heldEdges;
    if (!held) return;
    while (held.length) {
      if (deadline && !deadline.didTimeout && deadline.timeRemaining() < 2) return wbMapDragLayer.settleLater();
      const edge = held.pop();
      wbUpdateMapEdges([edge], { onScreen: true });
      edge.el.parentNode?.removeAttribute("transform");
    }
    wbMapDragLayer.heldEdges = null;
  },

  //: Draws the held links now; with an idle `deadline`, as many as its time allows.
  settle(deadline = null) {
    wbMapDragLayer.settleEdges(deadline);
    for (const pair of wbMapDragLayer.held.values()) {
      //: A wait that timed out has no time left by definition; it draws the rest rather than ask again.
      if (deadline && !deadline.didTimeout && deadline.timeRemaining() < 2) return wbMapDragLayer.settleLater();
      wbUpdateLinkedSketches(null, [pair]);
    }
  },

  //: The render writes every link's path itself, so it only takes the translates off first.
  release() {
    wbMapDragLayer.settleEdges();
    for (const el of wbMapDragLayer.held.keys()) el.removeAttribute("transform");
    wbMapDragLayer.held.clear();
  },

  arm() {
    if (!wbMapDragLayer.armed) {
      wbMapDragLayer.armed = true;
      for (const type of ["pointerdown", "keydown"]) document.addEventListener(type, () => wbMapDragLayer.settle(), true);
    }
  },

  settleLater() {
    const later = window.requestIdleCallback || ((fn) => wbMapCache.defer(fn));
    later((deadline) => wbMapDragLayer.settle(deadline), { timeout: 1000 });
  },
};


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
