// graph-render.js: groups, render, keyboard focus and fit to view.
// Split out of graph.js (L-world-class-914): wrapped whole, its exports called at run time only; nothing here runs at load.
(() => {
  //: Which notes each group paints, from the same search the Notes tab runs.
  //: Resolved per render so a group is a rule, not a snapshot. A failed search
  //: paints nothing rather than everything.
  async function graphResolveGroups() {
    const groups = graphGroups();
    const map = new Map();
    await Promise.all(
      groups.map(async (group, index) => {
        const reply = await apiJson(`/graph/match?q=${encodeURIComponent(group.query)}`).catch(() => null);
        for (const id of reply?.ids || []) {
          if (typeof id === "number" && !map.has(id)) map.set(id, index);
        }
      })
    );
    graphGroupOf = map;
    return groups;
  }

  function graphRenderGroups() {
    const list = document.getElementById("graph-groups");
    if (!list) return;
    list.replaceChildren();
    const groups = graphGroups();
    if (!groups.length) {
      const empty = document.createElement("p");
      empty.className = "muted empty-line";
      empty.textContent = "No groups yet.";
      list.appendChild(empty);
      return;
    }
    groups.forEach((group, index) => {
      const row = document.createElement("div");
      row.className = "graph-group-row";
      row.setAttribute("role", "listitem");
      const dot = document.createElement("span");
      dot.className = "legend-dot";
      dot.style.background = graphGroupColour(index);
      const name = document.createElement("span");
      name.className = "graph-group-name";
      name.textContent = group.query;
      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "ghost small icon-only";
      remove.title = `Remove the group “${group.query}”`;
      remove.setAttribute("aria-label", remove.title);
      setLabel(remove, "ph:x");
      remove.addEventListener("click", () => graphSetGroups(groups.filter((_, i) => i !== index)));
      row.append(dot, name, remove);
      list.appendChild(row);
    });
  }

  function initGraphGroups() {
    const add = document.getElementById("graph-group-add");
    const input = document.getElementById("graph-group-query");
    if (!add || !input || add._wired) return;
    add._wired = true;
    const submit = () => {
      const query = input.value.trim();
      if (!query) return;
      const groups = graphGroups();
      if (groups.some((g) => g.query.toLowerCase() === query.toLowerCase())) {
        toast("That group already exists.");
        return;
      }
      if (groups.length >= GRAPH_GROUP_COLOURS.length) {
        toast(`Up to ${GRAPH_GROUP_COLOURS.length} groups, so each keeps its own colour.`);
        return;
      }
      input.value = "";
      graphSetGroups([...groups, { query }]);
    };
    add.addEventListener("click", submit);
    input.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        submit();
      }
    });
    graphRenderGroups();
  }

  //: **A way back from "around one note"** (the owner at release: "I opened it
  //: in the graph and now I cant reset the graph. this is a massive usability
  //: and learnability issue"). The local map's expand button, and a node's
  //: "Focus" action, narrow the graph to the notes within two links of one
  //: note, and nothing on screen said so or undid it. This chip beside the
  //: dock's count says what the graph is showing and "Show all" restores it.
  //: **It names the note** (L-graph-32, the owner: "I cant even remember which note I focused on"): Around
  //: "title", the whole title in the tooltip, a click on the name centres the note. Its dot wears the open
  //: card's ring and its label (graph-canvas-frame.js `focusId`). This is the one way out: the dock's separate
  //: Exit focus button is gone.
  function graphFocusName() {
    const node = typeof gcTab !== "undefined" && gcTab.byId ? gcTab.byId.get(graphFocusModeId) : null;
    return node?.preview || (graphFocusNamed?.id === graphFocusModeId ? graphFocusNamed.title : "") || "";
  }

  function graphExitFocus() {
    graphFocusModeId = null;
    recordTabVisit("graph", null);
    graphSyncFocusChip();
    renderGraph();
    toast(voiceLine("done", "Left focus mode"));
  }

  function graphSyncFocusChip() {
    document.getElementById("graph-focus-section")?.classList.toggle("hidden", !graphFocusModeId);
    const stats = document.getElementById("graph-stats");
    if (!stats) return;
    let chip = document.getElementById("graph-focus-chip");
    if (!graphFocusModeId) {
      chip?.remove();
      return;
    }
    if (!chip) {
      chip = document.createElement("span");
      chip.id = "graph-focus-chip";
      chip.className = "graph-focus-chip";
      const name = document.createElement("button");
      name.type = "button";
      name.className = "ghost small graph-focus-name";
      name.addEventListener("click", () => {
        const node = typeof gcTab !== "undefined" && gcTab.byId ? gcTab.byId.get(graphFocusModeId) : null;
        if (node) graphPanToNode(node);
      });
      const exit = document.createElement("button");
      exit.type = "button";
      exit.id = "graph-focus-exit";
      exit.className = "ghost small";
      exit.title = "Show every note again";
      exit.setAttribute("aria-description", "The graph is showing only the notes near one note (Focus, in the gear, sets how far). Show every note again.");
      const icon = document.createElement("i");
      icon.className = "ph ph-x ph-lead";
      icon.setAttribute("aria-hidden", "true");
      exit.append(icon, " Show all");
      exit.addEventListener("click", graphExitFocus);
      chip.append(name, exit);
      stats.after(chip);
    }
    const title = graphFocusName();
    const name = chip.querySelector(".graph-focus-name");
    const text = title ? `Around “${title}”` : "Around one note";
    if (name.textContent !== text) name.textContent = text;
    name.title = title ? `${title}. Centre the map on this note.` : "Centre the map on this note.";
  }

  //: The categories' ring (`categoryRing`, notes-list-view.js) made for `n` groups, so a cluster, a topic or a
  //: rule's value is coloured like a category: one lightness, no pastel or olive. Tableau ten and Set3 at 78% put
  //: Set3's pale yellows and greys on the map, under 2:1 on the light ground (L-ui-modernisation-1369).
  //: Clusters and topics ask for every fifth hue of twelve (`stride`): in ring order, four topics in a
  //: row were four near-identical teals (audit c3).
  function graphCalmScheme(n = 12, stride = 1) {
    if (stride !== 1) return graphCalmScheme(n).map((_, i, ring) => ring[(i * stride) % ring.length]);
    return categoryRing(Math.min(Math.max(n, 6), 24));
  }

  async function renderGraph() {
    const visit = renderGraph.visit === true; // taken before any early return
    renderGraph.visit = false;
    //: A settings apply (Reset, Undo, a saved view) fires a change per control and renders once itself (L-graph-58).
    if (graphLate.applying) return;
    closeGraphLinkPeek();
    const canvas = document.getElementById("graph-canvas");
    if (!canvas) return;
    canvas.classList.remove("hidden");
    //: The first draw of a visit fades in once the layout has taken its first
    //: frames, instead of showing the nodes mid-shuffle (owner, 2026-10-12:
    //: "so it isnt so in your face"). A later redraw (a switch, a filter)
    //: keeps what is on screen.
    const first = !canvas.dataset.revealed;
    if (first) canvas.classList.add("graph-entering");
    try {
      if (graphLayout.scenes.includes(graphLayout())) await ensureModule("graph3d");
      renderGraphCanvas.visit = visit;
      return await renderGraphCanvas();
    } finally {
      if (first) {
        canvas.dataset.revealed = "1";
        setTimeout(() => canvas.classList.remove("graph-entering"), 60);
      }
    }
  }

  //: The local graph's query (GRAPH_PLAN 514 (1)): depth and the three
  //: switches, stored per surface ("focus" in the gear, "pane" beside a note).
  //: Boards ride the map's own Maps switch on both (L-graph-8).
  function graphLocalQuery(prefix, depth) {
    const on = (id) => prefs.get(`graph-${prefix}-${id}`, null) !== "0";
    const stored = Number(prefs.get(`graph-${prefix}-depth`, null));
    const hops = stored >= 1 && stored <= 5 ? stored : depth;
    return `depth=${hops}&incoming=${on("in")}&outgoing=${on("out")}&neighbours=${on("neighbours")}&include_maps=${Boolean(document.getElementById("graph-maps")?.checked)}`;
  }

  //: What the map asks for, from the Show switches; focus mode asks for one
  //: note's neighbourhood instead.
  function graphEndpoint() {
    const on = (id) => Boolean(document.getElementById(id)?.checked);
    if (window.graphPeople?.on) return graphPeople.endpoint();
    if (graphFocusModeId) {
      return `/graph/local/${graphFocusModeId}?${graphLocalQuery("focus", 2)}&similarity=${on("graph-similarity")}`;
    }
    const flags = [
      ["graph-similarity", "similarity"],
      ["graph-entities", "include_entities"],
      ["graph-documents", "include_documents"],
      ["graph-maps", "include_maps"],
      ["graph-tags", "include_tags"],
      ["graph-unresolved", "include_unresolved"],
      ["graph-attachments", "include_attachments"],
    ];
    //: L-general-5406: the kinds the app keeps beside notes, one switch each, in one list.
    const kept = ["goal", "reminder", "bookmark", "recording"].filter((kind) => on(`graph-${kind}s`));
    //: `slim=1`: the payload without the defaults (`graphFill`, below).
    return `/graph?${["slim=1", ...flags.filter(([id]) => on(id)).map(([, flag]) => `${flag}=true`), ...(kept.length ? [`kept=${kept}`] : [])].join("&")}`;
  }

  //: **The slim payload, filled back** (GRAPH_PLAN, a slimmer node). The map
  //: asks `/graph` with `slim=1`, and a note node comes without each key at its
  //: default (routes_graph.py, `_NOTE_DEFAULTS`) and a link without its three
  //: nulls: 3,145 KB at 5,000 notes before. Put back here, on arrival, so
  //: every reader after the fetch (the colour rules, the panel, the local
  //: pane's hand-over, the saved views) sees the shape it always read. A
  //: node that carries its keys (`/graph/local`, an entity, a tag) is left as
  //: it came.
  function graphFill(data) {
    //: The whole answer, before the legend and the other filters take notes off the map: the search counts what they hid (L-graph-70).
    graphLate.fullNodes = data?.nodes || [];
    graphLate.fullEdges = data?.edges || []; // the map's own are fewer: a filter, or a drawing still under way
    for (const n of graphLate.fullNodes) {
      if (n.kind && n.kind !== "note") continue;
      n.kind ??= "note";
      n.note_type ??= null;
      n.graph_pin_x ??= null;
      n.graph_pin_y ??= null;
      n.parent_id ??= null;
      n.has_file ??= false;
      n.pinned ??= false;
      n.map_ids ??= [];
      n.tags ??= [];
      n.access_count ??= 0;
      n.edited_at ??= null;
      n.updated_at ??= n.created_at;
      n.space_id ??= "default";
    }
    for (const e of data?.edges || []) {
      if (e.kind !== "link") continue;
      e.reason ??= null;
      e.reason_confidence ??= null;
      e.link_type ??= null;
      e.two_way ??= false;
    }
    if (data) graphLate.filled?.(data); // a design that draws the map its own way too
    return data;
  }

  function graphNodeById(id) {
    return (graphNodesRef || []).find((n) => n.id === id) || null;
  }

  // The nearest node roughly in `direction` from the current one. Scored by
  // distance, penalised by how far off the axis it sits, so "right" prefers a
  // node to the right over a nearer one that happens to be below.
  function graphNeighbourInDirection(from, direction) {
    const vectors = { right: [1, 0], left: [-1, 0], up: [0, -1], down: [0, 1] };
    const [dirX, dirY] = vectors[direction] || vectors.right;
    let best = null;
    let bestScore = Infinity;
    for (const node of graphNodesRef || []) {
      if (node === from) continue;
      const dx = node.x - from.x;
      const dy = node.y - from.y;
      const along = dx * dirX + dy * dirY;
      if (along <= 0) continue; // behind us
      const across = Math.abs(dx * dirY - dy * dirX);
      const score = along + across * 2.5;
      if (score < bestScore) {
        bestScore = score;
        best = node;
      }
    }
    return best;
  }

  //: Where the keys start: a Matrix's first row, any other map's first note.
  function graphFirstNode() {
    return gcTab.tree?.matrix?.notes?.[0] || graphNodesRef[0];
  }

  //: An arrow key in a Matrix: to the next square of it, the pair said. False in every other layout.
  function graphStepSquare(current, direction, by) {
    return graphOnSquare(gcTab.tree?.step?.(gcTab, current, direction, by), current);
  }

  function graphOnSquare(to, current) {
    if (!to) return false;
    if (to.node !== current) focusGraphNode(to.node, { announceIt: false, spot: to.spot });
    else gcRequestDraw(), graphKeepInView(to.spot);
    announce(to.words);
    return true;
  }

  //: N: a note's links one after another. The note they are of is kept while N alone moves the keys, or the second press
  //: would walk the first link's own links and the rest would never be reached. A Matrix goes along the row.
  function graphStepLink(current) {
    if (gcTab.tree?.walk && graphOnSquare(gcTab.tree.walk(gcTab, current), current)) return;
    const going = graphStepLink.at?.on === current.id && graphNodeById(graphStepLink.at.of);
    const of = going || current;
    const linked = [...(graphAdjacency?.get(of.id) || [])].map(graphNodeById).filter(Boolean);
    if (!linked.length) return void announce(gcTab.tree?.matrix?.mode === "groups" ? "This category has no links to another." : "This note has no connections.");
    const i = going ? (graphStepLink.at.i + 1) % linked.length : 0;
    graphStepLink.at = { of: of.id, on: linked[i].id, i };
    focusGraphNode(linked[i], { announceIt: false });
    announce(`${linked[i].preview}. Link ${i + 1} of ${linked.length} of ${of.preview}. Press Enter to open.`);
  }

  //: Enter, as a click: while Trace is on, pick the note or take it back; a Matrix's linked square opens its link; else
  //: by kind, so a category selects its notes.
  function graphEnterNode(current) {
    if (traceModeActive && !current.isGroup) {
      pickTraceEnd(current);
      return;
    }
    if (GraphCanvasKit.gcShowOnly(gcTab.tree?.opens?.(gcTab))) return;
    const link = gcTab.tree?.pairEdge?.(gcTab, current);
    if (link) {
      const { clientX, clientY } = graphNodeScreenPoint(current);
      openGraphLinkPeek(link, { clientX, clientY }, gcTab.nodes);
      return;
    }
    if (graphPopupShows(current)) closeGraphPopup(true);
    else GraphCanvasKit.gcClickNode({ ...graphNodeScreenPoint(current), stopPropagation() {} }, current, gcTab);
  }

  //: **The camera follows the keyboard** (L-graph-39, WCAG 2.4.11): zoomed in,
  //: six of six arrow moves left the focused note off the canvas. The least
  //: pan that brings it a margin inside the edge, and none while it is in view.
  //: The edge is the bars' and the key's, not the canvas's: a note under them is as lost.
  function graphKeepInView({ x, y }) {
    if (!graphSvg || !graphZoom || !Number.isFinite(x)) return;
    const t = d3.zoomTransform(graphSvg.node());
    const bars = GraphCanvasKit.gcFitInsets(gcTab, false);
    const head = gcTab.tree?.matrix?.head;
    const inside = (v, lo, hi) => (v < lo ? lo - v : v > hi ? hi - v : 0);
    const dx = inside(x * t.k + t.x, head ? head.L + 24 : 48 + bars.left, graphDims.w - 48 - bars.right);
    const dy = inside(y * t.k + t.y, head ? head.T + 24 : 48 + bars.top, graphDims.h - (head ? 24 : 48) - bars.bottom);
    if (dx || dy) graphGlide(graphSvg, graphZoom, "translateBy", [dx / t.k, dy / t.k], 150);
  }

  function focusGraphNode(node, { announceIt = true, spot = node } = {}) {
    if (!node) return;
    graphKeyboardId = node.id;
    // Reuse the hover spotlight: keyboard focus and pointer hover mean the same
    // thing here, and two highlight systems would fight each other.
    //: A grouped Matrix's rows are categories, lit by the grid: no one note of them is.
    graphHoveredId = gcTab.tree?.matrix?.mode === "groups" ? null : node.id;
    applyGraphHighlight();
    // The canvas renderer rings `graphKeyboardId` in the same pass as the hover
    // ring, so moving the keyboard focus is one more frame.
    gcRequestDraw();
    const solid = typeof gcTab !== "undefined" ? gcTab.tree?.solid : null;
    if (solid) solid.look(node);
    else graphKeepInView(spot);
    if (announceIt) {
      const links = graphAdjacency?.get(node.id)?.size || 0;
      announce(
        `${node.preview}. ${node.category}. ` +
          `${nounCount(links, "connection")}. Press Enter to open.`
      );
    }
  }

  // The popup positions itself from a click's coordinates, so a keyboard open
  // has to supply the equivalent point: where the node actually is on screen.
  function graphNodeScreenPoint(node) {
    const box = document.getElementById("graph-box");
    const rect = box ? box.getBoundingClientRect() : { left: 0, top: 0, width: 0, height: 0 };
    // Read from the zoom behaviour rather than by parsing a `transform`
    // attribute off a `<g>`. The old version did the latter, which only ever
    // worked on the SVG renderer and quietly mis-parsed a transform d3 had
    // written as a matrix; `d3.zoomTransform` is the same number on either
    // renderer because both attach the same `d3.zoom` to their own element.
    const transform = graphSvg && graphSvg.node() ? d3.zoomTransform(graphSvg.node()) : null;
    const scale = transform ? transform.k : 1;
    const tx = transform ? transform.x : 0;
    const ty = transform ? transform.y : 0;
    return {
      clientX: rect.left + tx + node.x * scale,
      clientY: rect.top + ty + node.y * scale,
    };
  }

  //: Zoom and pan keys of the map box, split from initGraphKeyboard (js_size_seed); true when the key was handled.
  function graphKeyboardZoomPan(event) {
    // Zoom and pan from the keyboard. Deliberately checked *before* the arrow
    // keys below, because Shift+arrow pans the view while a bare arrow moves
    // between notes: two different jobs on the same keys, which is the only
    // arrangement that leaves the plain arrows doing the thing this map is
    // mostly for. The characters are the ones every map on the web uses:
    // +/- to zoom, 0 to fit. `=` is listed with `+` because on a US layout
    // the plus is a shifted equals and nobody reaches for the shift.
    const zoomKeys = { "+": 1.3, "=": 1.3, "-": 1 / 1.3, _: 1 / 1.3 };
    if (Object.prototype.hasOwnProperty.call(zoomKeys, event.key) && graphSvg && graphZoom) {
      event.preventDefault();
      graphZoomBy(zoomKeys[event.key]);
      announce(zoomKeys[event.key] > 1 ? "Zoomed in." : "Zoomed out.");
      return true;
    }
    if (event.key === "0" && graphNodesRef.length) {
      event.preventDefault();
      graphFitWhole();
      announce("Fitted the whole map to view.");
      return true;
    }
    const panBy = { ArrowRight: [-80, 0], ArrowLeft: [80, 0], ArrowUp: [0, 80], ArrowDown: [0, -80] };
    if (event.shiftKey && panBy[event.key] && graphSvg && graphZoom) {
      event.preventDefault();
      const [dx, dy] = panBy[event.key];
      // translateBy works in the transform's own (pre-scale) units, so a
      // fixed step would move a hair at high zoom and half the map at low.
      // Dividing by k keeps the movement a constant number of screen pixels.
      const k = d3.zoomTransform(graphSvg.node()).k || 1;
      graphGlide(graphSvg, graphZoom, "translateBy", [dx / k, dy / k], 150);
      return true;
    }
    return false;
  }

  function initGraphKeyboard() {
    const box = document.getElementById("graph-box");
    if (!box || box.dataset.keyboardReady) return;
    box.dataset.keyboardReady = "1";
    box.tabIndex = 0;
    box.setAttribute("role", "application");
    box.setAttribute(
      "aria-label",
      "Map of your notes. Arrow keys move between notes, Shift with an arrow " +
        "pans the view, N steps through a note's links, plus and minus zoom, 0 fits the whole map, Enter opens " +
        "a note, Shift with Space selects it, Shift with F10 opens its menu, Escape leaves the map."
    );

    box.addEventListener("focus", (event) => {
      if (!graphNodesRef?.length) return;
      // **A pan is not a request to select a note.** Reported: "sometimes when
      // I scroll and pan on the graph, a random single separated and unlinked
      // note will highlight itself and show its label". Any press focuses this
      // box, and `focusGraphNode` sets the hover id too, so the canvas dimmed
      // every other note around the first one in the payload.
      //
      // `:focus-visible` is the browser's own answer to "did this focus come
      // from the keyboard": a Tab into the map should land on a note, a mouse
      // press should not, and a hand-rolled flag would have to learn the routes
      // in one bug at a time.
      if (!box.matches(":focus-visible")) return;
      //: Handed back by a panel, a menu or a dialog, the focus keeps the note it had and lights no other.
      const from = event.relatedTarget;
      const kept = graphNodeById(graphKeyboardId);
      if (!kept && (!from || from.closest(".graph-popup, .action-menu, .pointer-menu-host"))) return;
      focusGraphNode(kept || graphFirstNode());
    });
    box.addEventListener("blur", () => {
      graphHoveredId = null;
      if (gcTab.tree?.unpoint) gcTab.tree.unpoint(), gcRequestDraw();
      applyGraphHighlight();
    });

    box.addEventListener("keydown", (event) => {
      // The map's own shortcuts (arrows to move between notes, Enter/Space to
      // open one, N to step through links, +/-/0 to zoom) live on this box
      // because it's the thing with `role="application"`, but the note popup
      // and the "Grow the map" form are both DOM descendants of it too, so
      // every keystroke typed into their textareas/inputs bubbles up here as
      // well. Reported: typing in a just-grown note wouldn't take input and
      // kept reopening the note it was grown from, that was Space/Enter, on
      // every keystroke, being read as "open the currently keyboard-selected
      // node" instead of being typed. Any real text field wins outright.
      const typingTarget =
        ["INPUT", "TEXTAREA", "SELECT"].includes(event.target?.tagName) || event.target?.closest?.(".blend-ground") || //: the blend's own ground answers the same keys
        event.target?.isContentEditable;
      if (typingTarget) return;
      //: A button inside a popup (Private, Add to map) keeps its own Space and Enter (INBOX 1736: the map ate them to open a note).
      if (event.target?.closest?.(".graph-popup")) return;
      if (!graphNodesRef?.length) return;
      const current = graphNodeById(graphKeyboardId) || graphFirstNode();

      if (graphKeyboardZoomPan(event)) return;

      //: INBOX 1744: C steps through the Map's and Tessellation's categories
      //: (Shift+C back), Enter selects the lit one's notes, Escape lets it go.
      const regions = gcTab.tree && gcTab.tree.treemap;
      if ((event.key === "c" || event.key === "C") && !event.ctrlKey && !event.metaKey && !event.altKey && regions && regions.length) {
        event.preventDefault();
        const at = regions.findIndex((r) => r.category === gcTab.kbCat);
        const next = regions[(at + (event.shiftKey ? -1 : 1) + regions.length) % regions.length];
        gcTab.kbCat = next.category;
        gcRequestDraw(gcTab, true);
        announce(`${next.category || "Unfiled"}, ${nounCount(next.count, "note")}. Enter selects them, Escape leaves.`);
        return;
      }
      if (gcTab.kbCat != null && (event.key === "Enter" || event.key === " " || event.key === "Escape")) {
        event.preventDefault();
        const category = gcTab.kbCat;
        gcTab.kbCat = null;
        if (event.key !== "Escape") gcCat.select(category, gcTab, event.shiftKey);
        else gcRequestDraw(gcTab, true);
        return;
      }
      if (gcTab.kbCat != null) {
        gcTab.kbCat = null;
        gcRequestDraw(gcTab, true);
      }
      const directions = {
        ArrowRight: "right",
        ArrowLeft: "left",
        ArrowUp: "up",
        ArrowDown: "down",
      };
      // Alt+arrow is the app-wide Back/Forward shortcut (app.js's own
      // DEFAULT_SHORTCUTS): without this check, this box's own bare-arrow
      // "move to the neighbour note" handler ran first (it's the keydown
      // target while the map has focus) and consumed the keystroke with its
      // own preventDefault() before the global handler had anything clean
      // left to act on, so Alt+Left silently moved the graph selection
      // instead of navigating back. Bare arrows still work exactly as before.
      if (directions[event.key] && !event.altKey) {
        event.preventDefault();
        //: A Matrix is walked by its rows and columns, and the pair is said.
        if (graphStepSquare(current, directions[event.key])) return;
        const next = graphNeighbourInDirection(current, directions[event.key]);
        // No node that way is not an error, say so rather than silently
        // doing nothing, which reads as the keys not working.
        if (next) focusGraphNode(next);
        else announce("No note in that direction.");
        return;
      }
      //: A Matrix's rows can be hundreds: ten at a time, the first and the last.
      const far = { PageUp: ["up", 10], PageDown: ["down", 10], Home: ["up", Infinity], End: ["down", Infinity] }[event.key];
      if (far && !event.altKey && graphStepSquare(current, ...far)) return event.preventDefault();
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        graphEnterNode(current);
        return;
      }
      // Step through this note's own connections: the relationship the map is
      // actually for, which "nearest in a direction" doesn't follow.
      if (event.key === "n" || event.key === "N") {
        event.preventDefault();
        graphStepLink(current);
        return;
      }
      if (event.key === "Escape") {
        if (traceEscape()) {
          event.preventDefault();
          return;
        }
        if (GraphCanvasKit.gcClearSelection(gcTab)) return;
        //: One thing per press: a trace, a selection, Focus mode, then the map itself (L-graph-104).
        if (graphFocusModeId) {
          event.preventDefault();
          graphExitFocus();
        } else if (GraphCanvasKit.gcShowBack()) event.preventDefault();
        else box.blur();
      }
    });
  }

  //: **A fit fills the free part of the map** (INBOX 775, the owner: "it
  //: didnt zoom in or fit to my screen?? I pressed the fit button and it didnt
  //: do much"). The margin was 9% of the short side on every edge, and the
  //: overlays (the dock, the legend, the minimap, the zoom strip) sat inside
  //: it or over the notes; measured on 34 notes at 1440x900, the dots spanned
  //: 0.80 of the height. The overlays are now kept clear as insets
  //: (`gcFitInsets`), and the margin inside what is left is 1.5%.
  const GRAPH_FIT_MARGIN = 0.015;

  //: How far a fit zooms in at most. A map of three notes reaches it; past it
  //: a dot is a disc the size of a button.
  const GRAPH_FIT_MAX_ZOOM = 2.5;

  //: The readable floor of a dot-fit. A radial is read whole (`frameTree`, floor 0), so its balance may go down
  //: to the zoom range's own floor (L-graph-2135: at 2,000 notes the balance lifted it to 0.25, 11 of 2,011 in view).
  const GRAPH_FIT_FLOOR = 0.25;
  const GRAPH_WHOLE_FLOOR = 0.05;
  function gcFitFloor(s) {
    if (s.fitWhole) return GRAPH_WHOLE_FLOOR;
    if (GraphCanvasKit.gcGroupsOn(s)) return GRAPH_WHOLE_FLOOR; // named clouds are read whole, however small their dots
    return s.tree?.radial ? GRAPH_WHOLE_FLOOR : GRAPH_FIT_FLOOR;
  }

  //: The most of the free width or height the names' overhang may take on one
  //: side. Names are kept on the canvas where they are placed (`gcClampBox`),
  //: so past this a long name is moved in rather than the map shrunk for it:
  //: on a 390 phone, three names 190px wide had the balance pass zoom 34 notes
  //: from k 0.72 down to 0.28, a third of the width.
  const GRAPH_FIT_OVER_SHARE = 0.08;

  //: The camera that puts `box` (world units: minX, maxX, minY, maxY) in the
  //: middle of the free part of a `width` x `height` map. `insets` are the
  //: overlays' depth on each edge and `over` the drawing's overhang past the
  //: box (names), both in screen pixels, so neither scales with the zoom.
  //: The scale takes only the capped overhang (`GRAPH_FIT_OVER_SHARE`), but the frame is centred on
  //: the true one (L-graph-55: a 147 px name capped at 101 left 247 / 296 free at 1280x800), so a name
  //: too long to fit is clipped by the same amount on both sides, never on one. The
  //: floor is the fix for "zooms out like crazy": no single outlier can push
  //: the whole map below a still-readable scale.
  function graphFitFrame(box, width, height, insets = null, over = null, floor = GRAPH_FIT_FLOOR) {
    const edge = (o, side) => (o && Number.isFinite(o[side]) ? Math.max(0, o[side]) : 0);
    const freeW = Math.max(1, width - edge(insets, "left") - edge(insets, "right"));
    const freeH = Math.max(1, height - edge(insets, "top") - edge(insets, "bottom"));
    const hang = (side) => Math.min(edge(over, side), GRAPH_FIT_OVER_SHARE * (side === "left" || side === "right" ? freeW : freeH));
    const margin = Math.min(freeW, freeH) * GRAPH_FIT_MARGIN;
    const spanX = Math.max(box.maxX - box.minX, 1);
    const spanY = Math.max(box.maxY - box.minY, 1);
    const raw = Math.min(
      (freeW - 2 * margin - hang("left") - hang("right")) / spanX,
      (freeH - 2 * margin - hang("top") - hang("bottom")) / spanY
    );
    const k = Math.max(floor, Math.min(GRAPH_FIT_MAX_ZOOM, raw));
    const cx = edge(insets, "left") + freeW / 2;
    const cy = edge(insets, "top") + freeH / 2;
    return {
      k,
      x: cx - ((box.minX + box.maxX) * k + edge(over, "right") - edge(over, "left")) / 2,
      y: cy - ((box.minY + box.maxY) * k + edge(over, "bottom") - edge(over, "top")) / 2,
    };
  }

  //: A centred `fit` whose dots (`nodes`, radius `rad`) would sit under the minimap (`insets.corner`,
  //: `gcFitInsets`) is drawn in about its own centre until they clear, or framed below (or above) the
  //: minimap's band, whichever is larger; left and right stay even either way. A side column is the last
  //: resort, for a map neither clears.
  //: **Of `all` the notes, in view whole, there is nothing to clear**: the minimap is gone then
  //: (`graph-minimap-redundant`), and room kept for it shrank the map or stood it 40 px off its middle.
  function graphFitClear(fit, box, width, height, insets, over, nodes, rad, floor = GRAPH_FIT_FLOOR, all = false) {
    const c = insets?.corner;
    const inside = (at, lo, hi, room) => at + lo * fit.k >= 0 && at + hi * fit.k <= room;
    if (all && inside(fit.x, box.minX, box.maxX, width) && inside(fit.y, box.minY, box.maxY, height)) return fit;
    const hits = (f) => nodes.some((n) => {
      const x = f.x + n.x * f.k, y = f.y + n.y * f.k, r = rad(n) * f.k;
      return x + r > c.left && x - r < c.right && y + r > c.top && y - r < c.bottom;
    });
    if (!c || !nodes?.length || !hits(fit)) return fit;
    const sx = fit.x + fit.k * (box.minX + box.maxX) / 2, sy = fit.y + fit.k * (box.minY + box.maxY) / 2;
    let shrunk = null;
    for (let k = fit.k * 0.97; k >= floor && !shrunk; k *= 0.97) {
      const f = { k, x: sx - (k * (box.minX + box.maxX)) / 2, y: sy - (k * (box.minY + box.maxY)) / 2 };
      if (!hits(f)) shrunk = f;
    }
    const side = (s, depth) => graphFitFrame(box, width, height, { ...insets, [s]: Math.max(insets[s] || 0, depth) }, over, floor);
    const band = c.top < height - c.bottom ? side("top", c.bottom) : side("bottom", height - c.top);
    const best = [shrunk, hits(band) ? null : band].filter(Boolean).sort((a, b) => b.k - a.k)[0];
    return best || (c.left < width - c.right ? side("left", c.right) : side("right", width - c.left));
  }

  //: **A phone does not fit a crowd into a thumbnail** (L-graph-52, audit graph #20: at 500 and 2,000
  //: notes the fit stopped at the 0.25 floor, median dot 1.9 px, a tap a guess). On a coarse pointer
  //: with more than `GRAPH_PART_MIN` notes the whole-map fit frames the densest window that fills the
  //: screen at `GRAPH_PART_K` instead, and says so.
  //: **Fit asked for is the whole map** (audit 2026-12-22: at 390 the button left 354 of 500 notes off the
  //: screen): the map opens on its part, and the button, 0 and the menu's row bring every note in.
  const GRAPH_PART_MIN = 150;
  const GRAPH_PART_K = 0.9;
  //: Named clouds say something whole on a phone, so that map opens on all of it (graph-canvas-groups.js).
  const graphOpensOnPart = (small) => !GraphCanvasKit.gcGroupsOn(gcTab) && window.matchMedia?.(small)?.matches;
  function graphFitWhole() {
    if (!graphNodesRef?.length) return;
    gcTab.fitWhole = true;
    gcTab.tree?.solid?.upright();
    //: A tree laid out to be read a part at a time is laid out again to be seen whole (`treeWrap.layout`).
    if (gcTab.layoutKind === "tree" && gcTab.tree?.whole === false) {
      gcTab.userZoomed = false;
      GraphCanvasKit.gcSetAutoFitDone(gcTab, false);
      renderGraph();
      return;
    }
    if (gcTab.layoutRunning) gcTab.fitAgainAtEnd = true; //: Pressed while the notes still spread: framed once more at rest.
    fitGraphToView(graphSvg, graphZoom, graphNodesRef, graphDims.w, graphDims.h);
  }

  //: The dots' own extent, each with its radius, and an arc's rise over them.
  function graphDotBox(nodes) {
    const box = { minX: Infinity, maxX: -Infinity, minY: Infinity, maxY: -Infinity };
    for (const n of nodes) {
      const r = graphNodeRadius(n);
      box.minX = Math.min(box.minX, n.x - r);
      box.maxX = Math.max(box.maxX, n.x + r);
      box.minY = Math.min(box.minY, n.y - r);
      box.maxY = Math.max(box.maxY, n.y + r);
    }
    //: The Arc layout is one line of dots with its arcs rising above it, and the
    //: arcs are not nodes, so the box was a strip and the line sat mid-screen
    //: with the arcs cut off the top (owner, 2026-10-12: "it needs to fit a lot
    //: lower on the screen"). The widest arc stands about a third of the line's
    //: length over it; frame that too, so the line settles low and the arcs fit.
    if (graphLayout() === "arc" && nodes.length === (typeof gcTab !== "undefined" && gcTab.nodes ? gcTab.nodes.length : nodes.length)) {
      const links = (typeof gcTab !== "undefined" && gcTab.tree?.links) || [];
      box.minY -= Math.max(0, ...links.map((l) => ((l.target.x - l.source.x) / 2) * ARC_FIT.rise * (l.riseBy ?? 1))) || (box.maxX - box.minX) * 0.32;
    }
    return box;
  }

  function graphDensestBox(nodes, width, height, insets, partK) {
    const ww = (width - (insets?.left || 0) - (insets?.right || 0)) / partK;
    const hh = (height - (insets?.top || 0) - (insets?.bottom || 0)) / partK;
    const pts = nodes.filter((n) => Number.isFinite(n.x) && Number.isFinite(n.y));
    const step = Math.max(1, Math.floor(pts.length / 200));
    let best = null;
    for (let i = 0; i < pts.length; i += step) {
      let count = 0;
      for (const n of pts) if (Math.abs(n.x - pts[i].x) <= ww / 2 && Math.abs(n.y - pts[i].y) <= hh / 2) count++;
      if (!best || count > best.count) best = { count, x: pts[i].x, y: pts[i].y };
    }
    return best ? { minX: best.x - ww / 2, maxX: best.x + ww / 2, minY: best.y - hh / 2, maxY: best.y + hh / 2, count: best.count } : null;
  }

  // Zoom/pan so every node fits with a margin (Wave N).
  //: Zoom out stops at half the fitted map (audit a3: at 5%, forty notes were a 40 px knot under their names).
  //: The tab's map only, and its whole: a group's own fit would hold the floor above the rest.
  function graphZoomFloor(svg, zoomBehavior, fitK, shown = Infinity) {
    if (typeof gcTab === "undefined" || gcTab.svg !== svg || shown < gcTab.nodes.length) return;
    zoomBehavior.scaleExtent([Math.max(0.05, Math.min(fitK / 2, 1)), zoomBehavior.scaleExtent()[1]]);
  }

  //: **What the last balance measured, once there is one**: on the guess every refit glided out past the frame and
  //: the balance brought it back (0.675 to 0.635 to 0.675; the owner, 2026-12-23: "zooms out a little and goes back").
  function fitOverhang(whole, instant) {
    //: Room for a name beside a dot, in screen pixels, before the drawn names are measured (`gcBalanceFit`): names
    //: keep their size under a zoom.
    const name = 18;
    const last = whole ? gcTab.fitOver : null;
    if (!last || last.kind !== gcTab.layoutKind) return { left: name, right: name, top: name, bottom: name };
    last.used = !instant;
    return last.over;
  }

  function fitGraphToView(svg, zoomBehavior, nodes, width, height, instant = false) {
    if (!nodes.length) return;
    //: The minimap's box is drawn from where the notes stood at its last paint
    //: (throttled while a layout moves). A fit after a reshuffle or a settle
    //: repaints it, so its viewport rectangle is measured against these notes.
    graphMinimapQueuePaint();
    //: **A computed layout fits the way it first opened** (the owner,
    //: 2026-11-11, Tessellation: the fit "is too zoomed in and cuts off at the
    //: edges"). The button, 0 and the menu framed the dots, so a treemap's or a
    //: tessellation's headers and outer cells fell off the view; the whole map
    //: goes through `frameTree` and its rectangles. A subset (a group) still
    //: frames its own dots.
    const whole = typeof gcTab !== "undefined" && gcTab.svg === svg ? gcTab : null;
    if (GraphCanvasKit.gcFitSolid(whole, instant, nodes)) return void GraphCanvasKit.gcSayPart(false);
    if (whole?.tree && nodes.length >= whole.nodes.length) {
      frameTree(svg, zoomBehavior, gcTreeFrameNodes(whole.tree, whole.nodes), width, height, whole.tree.radial, whole.tree.arc, instant);
      return;
    }
    // Reported: fit-to-view "zooms out like crazy so you only see the generic
    // cluster blobs". It bounded only the node *centres*, and its scale had no
    // floor (`graphFitFrame` has one). The box is each dot's own extent; a
    // name's room is in screen pixels (`fitOverhang`), and the tab's
    // canvas then balances on the names it actually drew (`gcBalanceFit`).
    const box = graphDotBox(nodes);
    const tab = Boolean(whole);
    const all = tab && nodes.length === gcTab.nodes.length;
    //: Fitted to the whole map is a view a panel may refit (`gcRefitForPanels`);
    //: framed on some of it (a topic) is a place the person was taken to.
    if (tab) gcTab.userZoomed = !all;
    const insets = tab ? gcFitInsets(gcTab) : null;
    const over = fitOverhang(all, instant);
    const floor = tab ? gcFitFloor(gcTab) : GRAPH_FIT_FLOOR;
    let fit = graphFitFrame(box, width, height, insets, over, floor);
    if (all) GraphCanvasKit.gcZoomFloor(gcTab);
    const crowd = all && nodes.length > GRAPH_PART_MIN && !gcTab.fitWhole && graphOpensOnPart("(pointer: coarse)");
    const part = crowd && fit.k < GRAPH_PART_K * 0.5 ? graphDensestBox(nodes, width, height, insets, GRAPH_PART_K) : null;
    if (part) fit = graphFitFrame(part, width, height, insets, over);
    else fit = graphFitClear(fit, box, width, height, insets, over, nodes, graphNodeRadius, floor, all);
    if (all) GraphCanvasKit.gcSayPart(Boolean(part));
    const scale = fit.k;
    const tx = fit.x;
    const ty = fit.y;
    //: **A transform is never built out of a number that is not one.** This is
    //: the app's own producer of the zoom transform, and d3 stores what it is
    //: handed: one NaN here becomes a NaN `k`, `x` and `y` on the node, and
    //: every later reader of it (the minimap's viewport rectangle, the zoom
    //: strip, a saved view) reads NaN out again, for as long as the person
    //: stays on the tab. `Math.max(0.25, Math.min(2.5, NaN))` is NaN, so the
    //: clamps in `graphFitFrame` are not the guard they look like: `Math.min` and
    //: `Math.max` propagate NaN rather than clamping it away, which is how an
    //: undefined width or a node with no position reaches this line looking
    //: clamped. Skipping the fit leaves the camera where it is, which is what
    //: a fit that cannot be computed should do.
    if (!graphMinimapFinite(tx, ty, scale)) return;
    //: The glide to the fitted view is travel, so a reader who asked for less
    //: motion gets the framed map at once (INBOX 443 (1)): the fit lands twice
    //: while a layout settles, and two half-second pans are the most movement
    //: this tab makes on its own.
    const framed = d3.zoomIdentity.translate(tx, ty).scale(scale);
    //: Instant is applied now (see `frameTree`): a zero-length transition
    //: still lands a frame late.
    //: The tab's canvas then balances the fit on what it actually drew
    //: (`gcBalanceFit`): the pad above is a guess at the labels.
    const kindAtFit = typeof gcTab !== "undefined" ? gcTab.layoutKind : null;
    const balance = () => {
      //: The whole map only: a fit to some of it (a topic, `showTopicInGraph`)
      //: is framed on those notes, and balancing on all of them would undo it.
      //: And the layout it fitted: a force fit's glide ending after a switch to a tree layout balanced the
      //: new one on its own dots and moved it (L-graph-130: 1 switch in 35, k 0.741 to 0.765).
      if (typeof gcTab !== "undefined" && gcTab.svg === svg && nodes.length === gcTab.nodes.length && gcTab.layoutKind === kindAtFit) {
        gcTab.fitCheck = 2;
        gcRequestDraw(gcTab);
      }
    };
    if (instant) {
      svg.interrupt().call(zoomBehavior.transform, framed);
      balance();
    } else graphGlide(svg, zoomBehavior, "transform", [framed], 500).on("end", balance);
  }

  Object.assign(window, { graphFitWhole, graphResolveGroups, graphRenderGroups, initGraphGroups, graphSyncFocusChip, renderGraph, graphCalmScheme, graphLocalQuery, graphEndpoint, graphFill, graphNodeById, focusGraphNode, graphNodeScreenPoint, initGraphKeyboard, fitGraphToView, graphZoomFloor, gcFitFloor, graphFitFrame, graphFitClear });
})();
