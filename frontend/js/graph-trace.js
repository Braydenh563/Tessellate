// graph-trace.js: trace routes, link drops, colour and size rules and groups.
// Split out of graph.js (L-world-class-914): plain top-level functions in the shared global scope, called at run time only; nothing here runs at load.

// The panel as a readout: what is chosen, what the next click does, and the
// two corrections worth having.
function renderTraceState() {
  const holder = $("graph-trace-ends");
  if (!holder) return;
  holder.replaceChildren();

  const chip = (node, role, which) => {
    const span = document.createElement("span");
    span.className = "trace-chip" + (node ? " is-set" : " is-empty");
    span.dataset.end = which;
    const label = document.createElement("span");
    label.className = "trace-chip-label";
    label.textContent = node ? traceLabel(node) : role;
    span.append(label);
    if (node) {
      span.title = node.preview || "";
      //: The chip clears itself: the att-chip remove recipe (att-chip.js), a
      //: quiet X that reddens on hover, named for the note it takes back.
      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "att-chip-x";
      setLabel(remove, "ph:x");
      remove.title = `Unpick “${traceLabel(node)}”`;
      remove.setAttribute("aria-label", remove.title);
      remove.addEventListener("click", () => unpickTraceEnd(which));
      span.append(remove);
    }
    return span;
  };

  //: The vendored set, not a typed arrow: this sits between two chips as a
  //: mark, which is where an icon belongs, and a typed one drew at the system
  //: face beside chips built from Phosphor.
  const arrow = document.createElement("i");
  arrow.className = "ph ph-arrow-right graph-trace-arrow";
  arrow.setAttribute("aria-hidden", "true");
  holder.append(chip(traceFromNode, "click a note to start", "from"), arrow,
                chip(traceToNode, "then click where to end", "to"));

  if (traceFromNode && traceToNode) {
    const swap = document.createElement("button");
    swap.type = "button";
    swap.className = "ghost small";
    setLabel(swap, "ph:arrows-left-right Swap");
    swap.title = "Trace the other way round";
    swap.addEventListener("click", () => {
      [traceFromNode, traceToNode] = [traceToNode, traceFromNode];
      renderTraceState();
      runTrace();
    });
    holder.appendChild(swap);
  }
  if (traceFromNode) {
    const back = document.createElement("button");
    back.type = "button";
    back.className = "ghost small";
    setLabel(back, "ph:arrow-counter-clockwise Undo");
    back.title = "Unpick the last note";
    back.addEventListener("click", () => {
      // One step back, not a reset. Mis-clicking the second note should not
      // cost you the first one.
      unpickTraceEnd(traceToNode ? "to" : "from");
    });
    holder.appendChild(back);
  }
}

// Kept for the note context menu, which offers "trace from here".
function setTraceEnd(which, noteId) {
  setTracePanelOpen(true);
  const node = (graphNodesRef || []).find((n) => String(n.id) === String(noteId));
  if (!node) {
    showTraceMessage("That note isn't on the map right now, clear filters and try again.");
    return;
  }
  if (which === "from") traceFromNode = node;
  else traceToNode = node;
  renderTraceState();
  drawTrace();
  if (traceFromNode && traceToNode) runTrace();
  else showTraceMessage(traceHint());
}

//: Escape on the map takes back the last picked end while Trace is on (the
//: owner, 2026-11-30: the start could not be deselected). The end goes first,
//: then the start, so two Escapes undo two clicks; with nothing picked it
//: returns false and the map's own Escape (leave the map) runs.
function traceEscape() {
  if (!traceModeActive || (!traceFromNode && !traceToNode)) return false;
  const which = traceToNode ? "to" : "from";
  unpickTraceEnd(which);
  announce(which === "to" ? "Unpicked the end." : "Unpicked the start.");
  return true;
}

function showTraceMessage(text) {
  const box = $("graph-trace-result");
  if (!box) return;
  box.replaceChildren(document.createTextNode(text));
  box.classList.remove("hidden");
  box.classList.add("is-empty");
}

function clearTrace({ quiet = false } = {}) {
  graphTrace = null;
  graphTraceRoutes = [];
  graphTraceIndex = 0;
  traceFromNode = null;
  traceToNode = null;
  if (traceModeActive && !quiet) {
    // This looked up a "graph-trace-status" element, which does not exist, 
    // the readout is #graph-trace-result, and showTraceMessage is how you
    // write to it. The lookup was guarded by `if (status)`, so the prompt
    // simply never appeared and trace mode began with no instructions.
    showTraceMessage("Click a starting note");
  } else {
    const box = $("graph-trace-result");
    if (box) {
      box.replaceChildren();
      box.classList.add("hidden");
      box.classList.remove("is-empty");
    }
  }
  // Both branches still have to repaint: clearing the readout without
  // redrawing leaves the old highlighted path drawn on the map.
  drawTrace();
  applyGraphHighlight();
}

//: The layers the map shows are stops on a route too (L-graph-14): the same
//: Show switches that widen `/graph` widen the trace, and an end that is a
//: `document:N` / `entity:N` node needs its layer on or the server refuses it.
async function runTrace() {
  function graphPathLayerQuery() {
    const on = (id) => Boolean(document.getElementById(id)?.checked);
    const ends = [traceFromNode, traceToNode].map((n) => String(n?.id ?? ""));
    const documents = on("graph-documents") || ends.some((id) => id.startsWith("document:"));
    const entities = on("graph-entities") || ends.some((id) => id.startsWith("entity:"));
    return `${documents ? "&documents=true" : ""}${entities ? "&entities=true" : ""}`;
  }
  if (!traceFromNode || !traceToNode) {
    showTraceMessage("Pick two notes to trace between.");
    return;
  }
  // Trace used to read two <select> values into local `from`/`to`. It became
  // click-two-notes-on-the-map, the selects went away, and these three
  // references to `from`/`to` were left behind pointing at nothing, so the
  // moment you picked a second note, Trace threw a ReferenceError and did
  // nothing at all, with the failure visible only in the console.
  const from = traceFromNode.id;
  const to = traceToNode.id;
  if (from === to) {
    showTraceMessage("Those are the same note, pick two different ones.");
    return;
  }
  showTraceMessage("Tracing…");
  const result = await apiJson(
    `/graph/path?source=${encodeURIComponent(from)}&target=${encodeURIComponent(to)}${graphPathLayerQuery()}`
  ).catch(() => null);
  if (!result) {
    showTraceMessage("Couldn't trace that: the server didn't answer.");
    return;
  }
  if (!result.found) {
    graphTrace = null;
    // The server's reason, verbatim. "No path" on its own is the kind of
    // answer that makes people assume the feature is broken; what they need is
    // which of the three possible causes it was.
    showTraceMessage(result.reason || "No path between those two notes.");
    drawTrace();
    applyGraphHighlight();
    return;
  }
  //: `routes` is always present and always has the best route first when the
  //: server says `found`, but an older server (or a cached response from one)
  //: would not send it, and a readout that renders nothing is worse than one
  //: with a single route in it. Fall back to the top-level shape, which every
  //: version has sent.
  graphTraceRoutes = Array.isArray(result.routes) && result.routes.length
    ? result.routes
    : [{ hops: result.hops, nodes: result.nodes, steps: result.steps }];
  graphTraceIndex = 0;
  selectTraceRoute(0, { redraw: false });
  drawTrace();
  applyGraphHighlight();
  fitTraceToView();
}

//: **The view frames the route** (the owner, 2026-11-30: after a trace the
//: path could sit off screen or under the panel that names it). Every route's
//: notes are framed, not only the chosen one's: the alternates are drawn and a
//: person picks between them, so one pushed off the edge is no choice. Clear of
//: the open panels: `fitGraphToView` reads their rectangles (`gcFitInsets`). A
//: glide, and none when motion is reduced (`graphGlideMs`). Run after the
//: readout is drawn, so the panel it measures is the one the person sees.
function fitTraceToView() {
  const s = typeof gcTab !== "undefined" ? gcTab : null;
  if (!s?.svg || !s.zoom || !s.byId || !s.dims) return;
  const seen = new Set(graphTraceRoutes.flatMap((route) => (route.nodes || []).map((n) => n.id)));
  const framed = [...seen].map((id) => s.byId.get(id)).filter((n) => n && Number.isFinite(n.x) && Number.isFinite(n.y));
  if (framed.length) fitGraphToView(s.svg, s.zoom, framed, s.dims.w, s.dims.h);
}

// The chain in words, under the strip. The map shows the shape; this says what
// each step *is*, which the map cannot, a line between two notes looks the
// same whether you drew it or they merely share a tag.
// Redesigned twice (ROADMAP.md item 5). The first redesign this session
// put one row per note plus one row per connector, stacked vertically, 
// reported back immediately as "crushes the graph, takes up most of the
// page", because it was never actually looked at running: a path of even
// four or five hops is eight-plus rows tall in a box that sits in normal
// document flow directly above the canvas, so it pushed the whole map
// down out of view. This version goes back to a single horizontal,
// wrapping strip: the note chips and the arrow-plus-reason connectors
// between them all flow and wrap together like a sentence, the same
// footprint the *original* pre-redesign version had, but with the notes
// as visually distinct chips and a real arrow glyph instead of an em-dash,
// and `.graph-trace-path`'s own `max-height` + scroll (below, in the CSS)
// as a hard floor under how tall this can ever get, so no path length can
// repeat this mistake even if the wrapping math is ever wrong again.
//: Switch which of the routes is being read. Everything downstream: 
//: `graphTrace`, the readout, the highlighted nodes, which overlay line is
//: solid: hangs off `graphTraceIndex`, so this is the one place that changes
//: and the four surfaces cannot disagree about which route is selected.
function selectTraceRoute(index, { redraw = true } = {}) {
  if (!graphTraceRoutes.length) return;
  graphTraceIndex = Math.max(0, Math.min(index, graphTraceRoutes.length - 1));
  const route = graphTraceRoutes[graphTraceIndex];
  graphTrace = {
    ids: route.nodes.map((n) => n.id),
    steps: route.steps,
    nodes: route.nodes,
  };
  renderTraceReadout({ ...route, hops: route.steps.length });
  if (redraw) {
    drawTrace();
    applyGraphHighlight();
    fitTraceToView();
  }
}

//: The shapes "Generate story from path" can make.
//:
//: It was one hard-coded prompt, "write a cohesive, publishable narrative" , 
//: which is one good answer to a question with several. Asked to "improve and
//: extend the generate story from path feature": the path is a chain of
//: *reasons*, and what you want built out of it depends entirely on why you
//: traced it. An explainer, a timeline and an argument are three different
//: documents from the same five notes, and picking between them is one click
//: rather than a re-prompt in the chat.
//:
//: `ask` is written to be joined onto the shared preamble in `storyPrompt`, so
//: the part that says "use the connections, follow the order" is stated once
//: and every shape inherits it. A shape that restated it would be a shape that
//: could drift from it.
const TRACE_STORY_SHAPES = [
  {
    id: "story",
    label: "A narrative",
    icon: "ph:book-open-text",
    hint: "publishable prose that ties the notes together",
    ask: "Write a cohesive, publishable narrative weaving these thoughts together.",
  },
  {
    id: "explain",
    label: "An explainer",
    icon: "ph:lightbulb",
    hint: "how these connect, in plain language",
    ask:
      "Explain in plain language how these notes connect, as a short essay a " +
      "colleague could follow without knowing the background.",
  },
  {
    id: "timeline",
    label: "A timeline",
    icon: "ph:clock-counter-clockwise",
    hint: "how the thinking developed, in order",
    ask:
      "Lay these out as a timeline of how the thinking developed: what came " +
      "first, what it led to, and what changed along the way.",
  },
  {
    id: "argument",
    label: "An argument",
    icon: "ph:scales",
    hint: "claim, evidence, caveats",
    ask:
      "Build the argument these notes add up to. State the claim, give the " +
      "evidence from the notes, then the caveats and what would change it.",
  },
  {
    id: "teach",
    label: "Teaching notes",
    icon: "ph:graduation-cap",
    hint: "what to learn first, then next, and why",
    ask:
      "Turn this into teaching notes: what someone should learn first, what " +
      "next, and why each step depends on the one before it.",
  },
  {
    id: "brief",
    label: "A short brief",
    icon: "ph:note",
    hint: "one paragraph, twenty seconds to read",
    ask:
      "Write one tight paragraph a busy colleague could read in twenty " +
      "seconds and come away knowing how these connect.",
  },
];

//: The preamble every shape shares. The connection reasons are the whole point
//:, a story built from the notes alone is a story about five unrelated things,
//: and the *reasons* are what the traced path actually discovered.
function storyPrompt(shape, route) {
  const reasons = route.steps.map((step) => step.how).join("; ");
  const alternatives =
    graphTraceRoutes.length > 1
      ? ` This is route ${graphTraceIndex + 1} of ${graphTraceRoutes.length} between the same two notes; write about this one.`
      : "";
  return (
    `${shape.ask} Follow the exact order the notes are attached in, and use ` +
    `the connection between each step (${reasons}) as part of what ties it ` +
    `together, not just the notes' own text.${alternatives}`
  );
}

//: "Generate from path" hands the chat the route's notes (a stop's string id is refused) and one link between
//: each pair, as Trace says it or "via entity “Paris”"; `ai/composer_walk.py` says each (L-graph-53).
function tracePathHandOff(route) {
  const noteIds = [];
  const pathSteps = [];
  let via = "";
  route.nodes.forEach((node, i) => {
    const step = route.steps[i - 1];
    if (typeof node.id !== "number") {
      if (!via) via = `via ${node.type} “${node.preview || ""}”`;
      return;
    }
    if (noteIds.length) pathSteps.push(via || (step && step.how) || "");
    noteIds.push(node.id);
    via = "";
  });
  return { noteIds, pathSteps };
}

function renderTraceReadout(result) {
  const box = $("graph-trace-result");
  if (!box) return;
  box.classList.remove("hidden", "is-empty");
  const noteButton = (node) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "graph-trace-note";
    renderInlineMarkdown(button, node.preview, [], true);
    button.title = `Open this note (${node.category})`;
    button.addEventListener("click", () => flashEntry(node.id));
    return button;
  };
  const byId = new Map(result.nodes.map((n) => [n.id, n]));

  const header = document.createElement("div");
  header.className = "graph-trace-header";
  const summary = document.createElement("span");
  summary.className = "graph-trace-step";
  summary.textContent = nounCount(result.hops, "step");
  header.appendChild(summary);

  const path = document.createElement("div");
  path.className = "graph-trace-path";
  path.appendChild(noteButton(result.nodes[0]));
  for (const step of result.steps) {
    const connector = document.createElement("span");
    connector.className = "graph-trace-connector";
    //: GRAPH_PLAN KG8: every other reason the pair relates rides on the hop,
    //: counted on its label and spelt out on hover.
    const also = (step.also || []).map((g) => g.reason);
    connector.title = also.length ? `${step.how}\nAlso: ${also.join("; ")}` : step.how;
    //: The class already said icon; it is one now. A typed arrow drew at the
    //: system face inside a connector built from Phosphor everywhere else.
    const arrow = document.createElement("i");
    arrow.className = "ph ph-arrow-right graph-trace-arrow-icon";
    arrow.setAttribute("aria-hidden", "true");
    const how = document.createElement("span");
    how.className = "graph-trace-connector-label visually-hidden";
    how.textContent = also.length ? `${step.how} +${also.length}` : step.how;
    connector.append(arrow, how);
    path.append(connector, noteButton(byId.get(step.target)));
  }

  const pieces = [header, path];

  //: **The route switcher.** Only drawn when there is more than one route, so
  //: the common case, the two notes connect one way, is exactly the row it
  //: has always been rather than a row with a lonely "1 of 1" on it.
  //:
  //: Each chip carries the same `data-route` index the overlay lines do, which
  //: is what ties a chip to a coloured line on the map: chip 2 and the line
  //: drawn in colour 2 are the same route, and you can see that without
  //: clicking anything.
  if (graphTraceRoutes.length > 1) {
    const switcher = document.createElement("div");
    switcher.className = "graph-trace-routes";
    switcher.setAttribute("role", "tablist");
    switcher.setAttribute("aria-label", "Routes between these two notes");
    graphTraceRoutes.forEach((route, index) => {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "graph-trace-route-chip";
      chip.dataset.route = String(index);
      chip.setAttribute("role", "tab");
      const active = index === graphTraceIndex;
      chip.classList.toggle("is-active", active);
      chip.setAttribute("aria-selected", String(active));
      const swatch = document.createElement("span");
      swatch.className = "graph-trace-route-swatch";
      swatch.setAttribute("aria-hidden", "true");
      const label = document.createElement("span");
      const hops = route.steps.length;
      label.textContent = `Route ${index + 1} · ${nounCount(hops, "step")}`;
      chip.append(swatch, label);
      chip.title =
        index === 0
          ? "The shortest route: the one the map draws solid by default"
          : "Another way these two notes connect";
      chip.addEventListener("click", () => selectTraceRoute(index));
      switcher.appendChild(chip);
    });
    pieces.splice(1, 0, switcher);
  }

  // Story Mode: Synthesize the path into a narrative.
  //
  // Was three inline `.style.x =` assignments against `var(--primary)` /
  // `var(--primary-fg)`, tokens that don't exist in this design system (it's
  // `--accent`/`--on-accent`), and the CSP's `style-src: 'self'` (no
  // `unsafe-inline`) refuses an inline style attribute outright regardless,
  // which is what `.style.x =` sets under the hood. Both silently no-op, so
  // the button rendered as a bare `.graph-trace-note` with none of its
  // intended emphasis. A real class with real tokens, per DESIGN.md.
  //
  //: **And it is a menu now, not one button.** It sent a single hard-coded
  //: "write a publishable narrative" prompt, which is one good answer to a
  //: question that has several: the same five notes and the same chain of
  //: reasons make a different document depending on why you traced them.
  //: `TRACE_STORY_SHAPES` holds the six, `storyPrompt` states the shared part
  //: once, and the summary still runs the default (a narrative) on a plain
  //: click so the one-press path nobody has to learn is unchanged.
  const story = document.createElement("details");
  story.className = "doc-dock-menu doc-toolbar-menu graph-trace-story";
  //: `.doc-toolbar-menu` deliberately: it is what `clampToolbarMenu` keys on,
  //: so this menu gets the app's viewport-fixed placement, its flip-when-there-
  //: is-no-room and its re-place-on-scroll for free rather than growing a
  //: fourth opinion about where a dropdown goes.
  const storyOpener = document.createElement("summary");
  storyOpener.className = "graph-trace-note story-mode-btn";
  setLabel(storyOpener, "ph:sparkle Generate from path");
  storyOpener.title = "Build something from this path";
  storyOpener.setAttribute("aria-description", "Build something out of this path, using Atlas locally");
  const caret = document.createElement("i");
  caret.className = "ph ph-caret-down doc-toolbar-menu-caret";
  caret.setAttribute("aria-hidden", "true");
  storyOpener.appendChild(caret);
  const list = document.createElement("div");
  list.className = "doc-dock-menu-list";
  for (const shape of TRACE_STORY_SHAPES) {
    const item = document.createElement("button");
    item.type = "button";
    item.className = "doc-dock-menu-item";
    setLabel(item, `${shape.icon} ${shape.label}`);
    item.title = shape.hint;
    item.addEventListener("click", () => {
      story.open = false;
      const route = graphTraceRoutes[graphTraceIndex] || result;
      switchTab("chat");
      sendChatMessage(storyPrompt(shape, route), { ...tracePathHandOff(route), attachedNotesOnly: true });
    });
    list.appendChild(item);
  }
  story.append(storyOpener, list);
  header.appendChild(story);

  box.replaceChildren(...pieces);
}

// Arc layout puts every node on one shared baseline (`layoutHierarchy`'s
// `arc` branch: see `arcPath`), which is why *its* edges are curves in the
// first place: a straight line between two nodes on that baseline is just
// the baseline itself. The trace overlay drew a straight chord regardless of
// layout, so in Arc specifically the "highlighted path" sat exactly where
// the row of ordinary nodes already was, reported as connections being
// hard to see on non-tree layouts, and this is the layout where the overlay
// was not just hard to see but nearly the same line as no overlay at all.
//
// Taller than `arcPath`'s own curve (0.9 vs 0.6) so the highlighted route
// arches visibly clear of the row instead of tracking the same shape as the
// muted, thin edges underneath it, and unlike `arcPath`, which can assume
// `a.x < b.x` because a pre-order walk always visits a parent before its
// children, a traced path can run either direction through the hierarchy.
function tracePath(a, b) {
  if (Math.abs(b.x - a.x) < 0.5 && b.y !== a.y) {
    const half = Math.max(Math.abs(b.y - a.y) / 2, 1);
    return `M${a.x},${a.y}A${half * 0.9},${half} 0 0,${a.y <= b.y ? 0 : 1} ${b.x},${b.y}`;
  }
  const rx = Math.max(Math.abs(b.x - a.x) / 2, 1);
  const ry = rx * 0.9;
  const sweep = a.x <= b.x ? 1 : 0;
  return `M${a.x},${a.y}A${rx},${ry} 0 0,${sweep} ${b.x},${b.y}`;
}

// (Re)draw the overlay for the current trace. Segments whose notes are not on
// the map are dropped rather than drawn to nowhere, the readout above still
// names them.
function drawTrace() {
  // The overlay is painted from `graphTrace` / `graphTraceRoutes` inside the
  // frame (see `gcDrawTrace`), so redrawing it is a redraw request. Everything
  // above this line, running the search, filling the readout, the route chips,
  // is unchanged.
  gcRequestDraw();
}

function graphNodeUnder(dragged, event) {
  for (const other of graphNodesRef || []) {
    if (other === dragged || other.isGroup) continue;
    const dx = (other.x ?? 0) - event.x;
    const dy = (other.y ?? 0) - event.y;
    // Squared, not `Math.hypot`. This runs over every node on every pointer
    // event of a drag, so the square root is one transcendental call per note
    // per event for a comparison that does not need it.
    const reach = graphNodeRadius(other) + 14;
    if (dx * dx + dy * dy <= reach * reach) return other;
  }
  return null;
}

//: The kinds of connection a link can carry.
//:
//: **Mirrors `LINK_TYPES` in src/tessellate/core/database.py, and
//: `tests/test_link_types.py` fails the build if the two drift.** Duplicated
//: rather than fetched because this list is needed to draw a dialog before any
//: request has been made, and a picker that has to wait on the network to know
//: what it can offer is a picker that opens empty.
const GRAPH_LINK_TYPES = [
  ["related", "Related", "These belong together"],
  ["continues", "Continues", "This carries on from that"],
  ["context", "Extra context", "This explains or supports that"],
  ["supports", "Supports", "This is evidence for that"],
  ["contradicts", "Contradicts", "These disagree"],
  ["example_of", "Example of", "This is an instance of that"],
  ["supersedes", "Supersedes", "Replaces it"],
];

// Ask what kind of link this is before making it. Resolves to
// `{link_type, reason}`, or null when the user cancels.
//
// Asked for directly: dropping one note on another used to make a flat,
// unexplained link with no way back except an Undo toast you had to catch in
// time. Now the drop opens this, nothing is written until "Create link", and
// Cancel leaves the notebook untouched, which is the "ability to cancel the
// linkage" half of the request, and the reason this is a dialog rather than a
// toast offering to edit afterwards.
function askLinkDetails(from, to) {
  return new Promise((resolve) => {
    const overlay = document.createElement("div");
    overlay.className = "modal-overlay confirm-overlay";
    overlay.setAttribute("role", "dialog");
    overlay.setAttribute("aria-modal", "true");

    const card = document.createElement("div");
    card.className = "card modal-card link-kind-card";

    //: The dialog head (INBOX 548): it was a bare `h3`, the 12px eyebrow.
    card.appendChild(dialogHead("How are these connected?", () => close(null)));

    const pair = document.createElement("p");
    pair.className = "muted link-kind-pair";
    pair.textContent = `“${from.preview}” → “${to.preview}”`;
    card.appendChild(pair);

    // Direction matters for half the vocabulary, "continues" and "example of"
    // read backwards if the arrow is the other way round, so it is stated
    // above rather than left to be inferred from which node was dragged.
    const list = document.createElement("div");
    list.className = "link-kind-list";
    let chosen = "related";
    const buttons = [];
    for (const [value, label, hint] of GRAPH_LINK_TYPES) {
      const option = document.createElement("button");
      option.type = "button";
      option.className = "link-kind-option" + (value === chosen ? " active" : "");
      option.setAttribute("aria-pressed", String(value === chosen));
      const name = document.createElement("span");
      name.className = "link-kind-name";
      name.textContent = label;
      const why = document.createElement("span");
      why.className = "link-kind-hint";
      why.textContent = hint;
      option.append(name, why);
      option.addEventListener("click", () => {
        chosen = value;
        for (const other of buttons) {
          const on = other.dataset.value === value;
          other.classList.toggle("active", on);
          other.setAttribute("aria-pressed", String(on));
        }
      });
      option.dataset.value = value;
      buttons.push(option);
      list.appendChild(option);
    }
    card.appendChild(list);

    const reasonLabel = document.createElement("label");
    reasonLabel.className = "field";
    const reasonText = document.createElement("span");
    reasonText.textContent = "Why? (optional)";
    const reasonBox = document.createElement("input");
    reasonBox.type = "text";
    reasonBox.maxLength = 200;
    reasonBox.placeholder = "Left blank, Atlas will try to work it out";
    reasonLabel.append(reasonText, reasonBox);
    card.appendChild(reasonLabel);

    const row = document.createElement("div");
    row.className = "row confirm-actions";

    let settled = false;
    const close = (answer) => {
      if (settled) return;
      settled = true;
      document.removeEventListener("keydown", onKey, true);
      overlay.remove();
      returnFocus?.focus?.();
      resolve(answer);
    };
    const onKey = (event) => {
      if (event.key === "Escape") {
        event.stopPropagation();
        close(null);
      } else if (event.key === "Enter" && event.target.tagName === "INPUT") {
        event.stopPropagation();
        close({ link_type: chosen, reason: reasonBox.value.trim() || null });
      }
    };

    const returnFocus = document.activeElement;
    const cancel = document.createElement("button");
    cancel.type = "button";
    cancel.className = "ghost small";
    cancel.textContent = "Cancel";
    cancel.addEventListener("click", () => close(null));
    const create = document.createElement("button");
    create.type = "button";
    create.className = "small accent";
    create.textContent = "Create link";
    create.addEventListener("click", () =>
      close({ link_type: chosen, reason: reasonBox.value.trim() || null })
    );
    row.append(cancel, create);
    card.appendChild(row);
    overlay.appendChild(card);
    wireBackdropClose(overlay, () => close(null));
    document.addEventListener("keydown", onKey, true);
    document.body.appendChild(overlay);
    // Cancel takes focus, not Create: a stray Enter arriving with the dialog
    // must not be the thing that writes a link into the notebook.
    cancel.focus();
  });
}

async function linkByDrop(from, to) {
  // Already connected: say so rather than firing a request that will 400. The
  // adjacency map is what the map itself is drawn from, so this agrees with
  // what the user can see.
  if (graphAdjacency?.get(from.id)?.has(to.id)) {
    toast("Those two are already connected.");
    return;
  }
  const details = await askLinkDetails(from, to);
  if (!details) return; // cancelled: nothing is written

  const updated = await apiJson(`/entries/${from.id}/links`, {
    method: "POST",
    body: JSON.stringify({
      target_id: to.id,
      reason: details.reason,
      link_type: details.link_type,
    }),
  }).catch((error) => {
    toast(error.message, true);
    return null;
  });
  if (!updated) return;
  await loadEntries().catch(() => {});
  renderGraph();
  // The new link's own id, so Undo removes *this* link rather than whatever
  // link happens to join them, they may have been linked twice by different
  // routes, and guessing is how an undo deletes the wrong thing.
  const action = await pushLinkCreateUndo(
    from.id,
    to.id,
    updated,
    { target_id: to.id, reason: details.reason, link_type: details.link_type },
    "Linked two notes",
    renderGraph
  );
  toastAction(
    `Linked "${from.preview}" to "${to.preview}".`,
    "Undo",
    async () => {
      settleUndoFromToast(action);
      await action.undo();
      toast("Link removed.");
    }
  );
}

//: GRAPH_PLAN Phase 3. The rule the colours follow; anything the select
//: does not offer collapses to category, so a stale saved view cannot ask
//: for a rule that no longer exists.
//: "type" is the note's type (D5, KG4's `type:` property), in the type's own
//: colour where Note types gives it one.
const GRAPH_COLOUR_RULES = ["category", "cluster", "topic", "kind", "type", "age", "space", "tag", "file"];

//: INBOX 430, View > Size: what a node's size says. Connections (the default)
//: is `4 + 2*sqrt(degree)`, GRAPH_PLAN §5 Phase 1; length is the note's words,
//: on a log scale so a 3,000-word note is not a moon beside a 30-word one;
//: recency halves every 30 days since it was last edited; none is one size.
//: Every rule stays in the same [4, 18] band, so the labels, the hit test and
//: the fit's padding need no second case.
const GRAPH_SIZE_RULES = ["connections", "length", "recency", "views", "none"]; //: views: times opened (L-graph-117), log scale to 50.

function graphSizeMode() {
  const value = document.getElementById("graph-size")?.value;
  return GRAPH_SIZE_RULES.includes(value) ? value : "connections";
}

function graphSizeRadius(node, degree, low = 4, high = 18, maxDegree = 0) {
  const mode = graphSizeMode();
  if (mode === "none") return 7;
  if (mode === "length") {
    const words = Math.max(0, Number(node.words) || 0);
    return low + (high - low) * Math.min(1, Math.log1p(words) / Math.log1p(2000));
  }
  if (mode === "views") return low + (high - low) * Math.min(1, Math.log1p(Math.max(0, Number(node.access_count) || 0)) / Math.log1p(50));
  if (mode === "recency") {
    const at = Date.parse(node.updated_at || node.created_at || "");
    const days = Number.isFinite(at) ? Math.max(0, (Date.now() - at) / 86400000) : Infinity;
    return low + (high - low) * Math.pow(0.5, days / 30);
  }
  //: 3.5 per root of a link, not 2: in a notebook of tens of notes the
  //: busiest hub has 5 or 6 links, and at 2 it drew barely 2px wider than a
  //: leaf (reported at release). 1 link 7.5, 4 links 11, 9 links 14.5.
  //: **Relative to this graph's busiest note** (the owner at release: "how
  //: come my graph doesn't look like that, there's not much size
  //: difference"): the README's notebook has hubs of ten links, a real one
  //: tops out at four, and on the fixed scale above 1 to 4 links is 7.5 to
  //: 11px. The busiest note now takes the full size and the rest their share
  //: of it (by root, as before), so the spread is the graph's own. Only from
  //: a busiest note of 3 links: below that every linked dot would draw huge.
  //: The curve is steep (share to the 1.5), not a root: with a root, half
  //: the busiest note's links drew at 70% of its size and the middle of a
  //: small notebook was all large dots ("clean and impressive" was the ask).
  //: A leaf stays about the fixed scale's size; only real hubs grow.
  const absolute = Math.max(low, Math.min(high, low + 3.5 * Math.sqrt(degree || 0)));
  if (!degree || maxDegree < 3) return absolute;
  const leaf = low + 2.5;
  return leaf + (high - leaf) * Math.pow(Math.min(1, degree / maxDegree), 1.5);
}

function graphColourMode() {
  const value = document.getElementById("graph-colour")?.value;
  return GRAPH_COLOUR_RULES.includes(value) ? value : "category";
}

// --- Groups: a saved search painted one colour (GRAPH_PLAN Phase 3) -------------
const GRAPH_GROUPS_KEY = "graph-groups";

const GRAPH_GROUP_COLOURS = ["#e4572e", "#17bebb", "#ffc914", "#76b041", "#a06cd5", "#f07ca2", "#2f80ed", "#8d6e63"];

function graphGroups() {
  try {
    const parsed = prefs.json(GRAPH_GROUPS_KEY, []);
    return Array.isArray(parsed) ? parsed.filter((g) => g && typeof g.query === "string" && g.query.trim()) : [];
  } catch {
    return [];
  }
}

function graphSetGroups(groups) {
  prefs.set(GRAPH_GROUPS_KEY, JSON.stringify(groups));
  graphRenderGroups();
  renderGraph();
}

function graphGroupColour(index) {
  return GRAPH_GROUP_COLOURS[index % GRAPH_GROUP_COLOURS.length];
}
