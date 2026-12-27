// Tessellate: the graph canvas, the render (graph-canvas.js and its siblings).
//
// `renderGraphCanvas`, the empty states and how new notes are seeded.

(() => {
  const GC = window.GraphCanvasKit;
  const { GC_ADD_ALPHA, gcAdditionHolds, gcAutoFitDone, gcCachedPositions, gcDupTitles, gcEnsureCanvas, gcForceReturn, gcHubSpokeMin, gcIsNote, gcLegendEdgeKey, gcLegendSizeKey, gcLinkKindHidden, gcMarkLeaving, gcPruneSimilarity, gcRadius, gcReadTokens, gcRenderFilterChips, gcRequestDraw, gcResize, gcRuleKey, gcRuleScale, gcSelectionChanged, gcSetAutoFitDone, gcShape, gcSimilarityCutoff, gcSpawnWorker, gcStartWorker, gcStop, gcTab, gcTreeFrameNodes, gcTweenFromPrior, gcWorkerParams, gcWorldFor, graphLegendWire, graphRenderLegend, graphRenderStats, graphRestat, graphSyncTimeSlider } = GC;

  // --- the render ------------------------------------------------------------------

  //: Which named group each note of the Map of meaning stands in, by id; null off the map.
  function gcMapTopics(tree) {
    if (!tree?.map) return null;
    const of = new Map();
    for (const group of tree.clusters || []) for (const id of group.ids || []) of.set(String(id), group.id);
    return of;
  }

  //: The group a note stands in for the quiet bridge (`gcEdgeLook`): its topic on the Map of meaning, else its
  //: category in every Force shape; null in a tree. Lifted out of `renderGraphCanvas` for the branch cap.
  function gcBridgeCat(s, node, mapTopic) {
    if (mapTopic) return mapTopic.get(String(node.id)) ?? null;
    return !s.tree && gcIsNote(node) ? node.category || "" : null;
  }

  //: The Canvas 2D renderer, behind the same `renderGraph()` entry, on the same
  //: data, with the same ids and the same dock controls. Everything from the
  //: fetch down to the stats line is the SVG renderer's own sequence: what
  //: changes is that the drawing is a canvas and the simulation is a worker.
  //: **Which empty state, and why it is empty** (tests/test_graph_empty_filtered.py).
  //: `filtered` is absent for a notebook with nothing to map, and carries the
  //: render's own data when there were notes and the map's filters took every
  //: one off: the legend (a category or a rule key), a group switched off,
  //: notes hidden from the node menu, or Hide unlinked on a notebook with no
  //: links. That second case used to draw "Nothing to map yet" and offer to
  //: capture a note, over a full notebook. It names what is doing the hiding,
  //: because the controls are in three different places (the legend, the node
  //: menu, the options panel), and offers the one action that undoes them all.
  function gcShowEmpty(show, filtered = null) {
    const empty = document.getElementById("graph-empty");
    if (!empty) return;
    empty.style.display = show ? "grid" : "none";
    empty.classList.toggle("hidden", !show);
    const isFiltered = Boolean(show && filtered);
    const people = Boolean(window.graphPeople?.on);
    //: Nothing to map means nothing to key or zoom (graph-lazy.css, `.graph-bare`); a map the filters emptied keeps both, they are how it comes back.
    document.getElementById("tab-graph")?.classList.toggle("graph-bare", Boolean(show && !filtered));
    document.getElementById("graph-empty-fresh")?.classList.toggle("hidden", isFiltered || people);
    document.getElementById("graph-empty-people")?.classList.toggle("hidden", isFiltered || !people);
    document.getElementById("graph-empty-filtered")?.classList.toggle("hidden", !isFiltered);
    //: This page's markup comes after the boot's drawing of the app's mark: its slot stayed an empty box.
    const mark = document.getElementById("graph-empty-emblem");
    if (show && mark && !mark.querySelector(".emblem-art")) renderEmblemWhenShown(mark, 52, true);
    if (isFiltered) gcWhyEmpty(filtered, people);
  }

  //: What hid them all, and of what.
  function gcWhyEmpty({ data, s, groups }, people) {
    const reasons = [];
    if (graphHiddenCategories.size || graphHiddenKeys.size) reasons.push("the legend");
    if ((groups || []).some((g) => g && g.hiddenOnMap)) reasons.push("a group");
    if (s.hiddenIds.size) reasons.push(`${s.hiddenIds.size} ${s.hiddenIds.size === 1 ? "note" : "notes"} you hid from the node menu`);
    if (document.getElementById("graph-hide-orphans")?.checked) reasons.push("Hide unlinked");
    const count = data.nodes.filter((n) => !n.isGroup).length;
    const [one, many] = people ? ["person", "people"] : ["note", "notes"];
    const what = count === 1 ? `Your one ${one} is` : `All ${count} ${many} are`;
    const title = document.querySelector("#graph-empty-filtered .empty-title");
    if (title) title.textContent = `Every ${one} is hidden`;
    const why = document.getElementById("graph-empty-filtered-why");
    if (why) {
      why.textContent = reasons.length
        ? `${what} filtered out by ${reasons.join(", ").replace(/, ([^,]*)$/, " and $1")}.`
        : `${what} filtered out by the map's settings.`;
    }
  }

  function gcColourStart(data) {
    window.graphPeople?.prepare(data);
    graphColourMode.first(data.nodes);
  }

  //: The notes' line, ring and size keys say nothing about people: the ways are the key there.
  function gcLegendKeys(data) {
    if (window.graphPeople?.on) return;
    gcLegendEdgeKey(data);
    gcLegendSizeKey();
  }

  //: The notes Hide unlinked takes off, and the switch says how many (1031 GR8: 141 of 506 went with
  //: nothing on the control to say so). Lifted out of `renderGraphCanvas` for the size cap.
  function gcHideOrphans(visibleNodes, visibleEdges) {
    //: Someone nobody is linked to is still someone you know: Hide unlinked is the notes' own.
    if (window.graphPeople?.on) return graphPeople.arrange(visibleNodes, visibleEdges);
    const hideOrphans = document.getElementById("graph-hide-orphans");
    const connected = new Set();
    for (const edge of visibleEdges) {
      connected.add(edge.source);
      connected.add(edge.target);
    }
    const loose = visibleNodes.filter((n) => !connected.has(n.id));
    gcOrphansLabel(hideOrphans, loose.filter((n) => !n.isGroup).length);
    return hideOrphans && hideOrphans.checked ? visibleNodes.filter((n) => connected.has(n.id)) : visibleNodes;
  }

  //: "Hide 141 unlinked notes", or the plain words when there are none.
  function gcOrphansLabel(box, count) {
    const word = box?.closest("label")?.querySelector("span");
    if (word) word.textContent = count ? `Hide ${nounCount(count, "unlinked note")}` : "Hide unlinked";
  }

  //: Undo every filter that can take a note off the map, and nothing else: the
  //: layout, the colour rule, the physics and the Show switches are how the map
  //: looks, not which notes are on it, and Reset to defaults already exists for
  //: those. One render at the end, whatever was on.
  function gcShowEveryNote(s = gcTab) {
    graphHiddenCategories.clear();
    graphHiddenKeys.clear();
    s.hiddenIds.clear();
    const orphans = document.getElementById("graph-hide-orphans");
    if (orphans) orphans.checked = false;
    const groups = graphGroups();
    if (groups.some((g) => g && g.hiddenOnMap)) {
      for (const g of groups) if (g) g.hiddenOnMap = false;
      // Renders the map itself.
      graphSetGroups(groups);
      return;
    }
    renderGraph();
  }

  document.getElementById("graph-empty-show-all")?.addEventListener("click", () => gcShowEveryNote());

  //: **A note new to a placed map starts beside what it is linked to** (Brief
  //: 100 (a): "new ones grow in"). It started on the centre spiral, so a note
  //: added, or a category shown again, flew in from the middle of the map
  //: through everything between. Now it starts at the middle of its placed
  //: neighbours, else of its placed category, a few units off so two do not
  //: coincide, and fades in there (`node._born`); only a note with neither
  //: keeps the spiral.
  function gcSeedBesideNeighbours(s, nodes) {
    if (!nodes.some((n) => Number.isFinite(n.x)) || nodes.every((n) => Number.isFinite(n.x))) return;
    const byCategory = new Map();
    for (const node of nodes) {
      if (!Number.isFinite(node.x)) continue;
      const sum = byCategory.get(node.category) || { x: 0, y: 0, n: 0 };
      sum.x += node.x;
      sum.y += node.y;
      sum.n += 1;
      byCategory.set(node.category, sum);
    }
    nodes.forEach((node, index) => {
      if (Number.isFinite(node.x)) return;
      let x = 0, y = 0, n = 0;
      for (const id of s.adj.get(node.id) || []) {
        const mate = s.byId.get(id);
        if (!mate || !Number.isFinite(mate.x)) continue;
        x += mate.x;
        y += mate.y;
        n += 1;
      }
      const home = n ? { x: x / n, y: y / n } : byCategory.get(node.category);
      if (!home || (!n && !home.n)) return;
      const cx = n ? home.x : home.x / home.n;
      const cy = n ? home.y : home.y / home.n;
      const angle = index * 2.399963;
      node.x = cx + 12 * Math.cos(angle);
      node.y = cy + 12 * Math.sin(angle);
    });
  }

  //: **A note with no position yet is placed here, not in the worker.**
  //: d3-force assigns its phyllotaxis spiral inside `forceSimulation`, which
  //: means the main thread has no positions at all until the first tick comes
  //: back: so the frame drawn the instant the payload arrives would be an
  //: empty canvas, and the gate's "first frame after data" would be timing a
  //: blank. The same spiral is laid down here (identical constants, so the
  //: worker keeps these rather than re-placing anything) and the first frame
  //: is a real picture of the notebook that then relaxes into its layout.
  //: Lifted out of `renderGraphCanvas` for the size cap; a tree layout never calls it.
  function gcSeedSpiral(s, nodes, width, height) {
    const centreX = width / 2;
    const centreY = height / 2;
    const goldenAngle = Math.PI * (3 - Math.sqrt(5));
    gcSeedBesideNeighbours(s, nodes);
    nodes.forEach((node, index) => {
      if (Number.isFinite(node.x) && Number.isFinite(node.y)) return;
      const radius = 10 * Math.sqrt(0.5 + index);
      const angle = index * goldenAngle;
      node.x = centreX + radius * Math.cos(angle);
      node.y = centreY + radius * Math.sin(angle);
    });
  }

//: Whether any line is straight, kept with the array it describes: the landmark pass asked
//: each of 2,000 notes every hover frame (L-graph-37, 44 ms self at 4x CPU).
function gcKeepStraight(s, nodes) {
  s.straightFor = nodes;
  s.straightAll = nodes.some((node) => node._straight);
}

  //: The room a shape is laid out in: Tessellation and Treemap leave the minimap's corner free (L-graph-1501), a tree
  //: picks its columns for the part of the map its fit frames it in (`frameTree`).
  function gcLayoutRoom(s, width, height) {
    if (s.layoutKind === "treemap" || s.layoutKind === "tessellation") return [GC.gcTreemapWidth(width, height, GC.gcFitInsets(s, false)), height];
    if (s.layoutKind !== "tree") return [width, height];
    const ins = GC.gcFitInsets(s, true);
    return [Math.max(1, width - ins.left - ins.right), Math.max(1, height - ins.top - ins.bottom)];
  }

  //: **The Tree takes the minimap's column when that shows it whole** (L-graph-6400: 75 notes at 1280x800 ran 25
  //: off the map beside a 186 px column, and fit without it). Laid out with it open first, so it opens again when there
  //: is room; a camera the person set is left as it is.
  function gcTreeFoldingMinimap(s, build) {
    if (s.layoutKind === "tree" && s.userZoomed) return build();
    const autoFold = (on) => document.getElementById("graph-minimap")?._autoFold?.(on);
    autoFold(false);
    const tree = build();
    if (s.layoutKind !== "tree" || !tree || tree.whole !== false || !autoFold(true)) return tree;
    const folded = build();
    if (folded.whole) return folded;
    autoFold(false);
    return tree;
  }

  //: A layout switch holds the busy line to its own end (`renderGraphCanvas.held`); a fetch's clearing leaves it.
  function gcStatsIdle(stats) {
    if (stats && !stats.dataset.layoutBusy) stats.removeAttribute("aria-busy");
  }

  //: A render the busy line is held over: set ahead of the work, and past the fetch's own clearing, until the drawing has landed.
  renderGraphCanvas.held = async () => {
    const stats = document.getElementById("graph-stats");
    if (stats) {
      stats.dataset.layoutBusy = "1";
      stats.setAttribute("aria-busy", "true");
    }
    try {
      await renderGraph();
    } finally {
      if (stats) {
        delete stats.dataset.layoutBusy;
        gcStatsIdle(stats);
      }
    }
  };

  //: What each note is drawn as: its links, size, colour, cluster and whether it is a hub.
  function gcDressNodes(s, nodes, visibleEdges, adj) {
    //: **A dot's size counts the notebook's links, not the lines drawn**
    //: (INBOX 1300 C37, the owner on the treemap: "the nodes are all the same
    //: size, should they be different??"). A treemap draws no lines, so every
    //: note counted 0 and drew at 5px. The other layouts draw their links (a
    //: tree also draws its filing), so they keep the drawn count.
    const linkDegree = new Map();
    if (s.tree && s.tree.treemap) {
      for (const edge of visibleEdges) {
        for (const end of [edge.source, edge.target]) {
          const id = end && end.id != null ? end.id : end;
          linkDegree.set(id, (linkDegree.get(id) || 0) + 1);
        }
      }
    }
    const degreeOf = (node) => (linkDegree.size ? linkDegree.get(node.id) || 0 : (adj.get(node.id) || { size: 0 }).size);
    let maxDegree = 0;
    for (const node of nodes) if (!node.isGroup) maxDegree = Math.max(maxDegree, degreeOf(node));
    //: Which category's cluster a note stands in, in the Clusters shape; null
    //: otherwise. Read by `gcBowPoint` and the line pass: a line between
    //: clusters is straight and quiet. `_straight`: every line is drawn
    //: straight, in every shape but Organic (INBOX 693, the owner: curved lines
    //: crossing "through the middle of the hub"; the worker's `clearCurve`).
    const [shape, mapTopic] = [s.tree ? null : gcShape(s), gcMapTopics(s.tree)];
    for (const node of nodes) {
      node._links = degreeOf(node);
      node.r = gcRadius(node, node._links, maxDegree);
      //: A treemap cell is only so big: the dot stays inside it.
      if (node.cell) node.r = Math.min(node.r, Math.max(2.5, Math.min(node.cell.w, node.cell.h) * 0.36));
      node.colour = s.colourOf(node);
      node._cluster = shape === "clusters" ? node.category || "" : null;
      //: Which category a note stands in for the quiet bridge (`gcEdgeLook`), in every Force shape, not
      //: only Clusters (INBOX 1300 C41); on the Map of meaning its group (L-graph-86, `gcLineGrid`).
      node._bridgeCat = gcBridgeCat(s, node, mapTopic);
      node._straight = Boolean(shape) && shape !== "organic";
    }
    const hubMin = gcHubSpokeMin(nodes.filter((node) => !node.isGroup).map((node) => node._links));
    for (const node of nodes) node._hub = !s.tree && !node.isGroup && node._links >= hubMin;
  }

  //: Glided back to where the map was, framed on where it is going.
  function gcGlideBack(s, nodes, prior, frame) {
    if (frame) {
      s.fittedOnce = true;
      gcSetAutoFitDone(s, true);
      fitGraphToView(s.svg, s.zoom, nodes, s.dims.w, s.dims.h);
    }
    gcTweenFromPrior(s, nodes, prior);
  }

  async function renderGraphCanvas(s = gcTab) {
    const visit = renderGraphCanvas.visit; // asked by the tab show alone (`renderGraph`), consumed by this render
    renderGraphCanvas.visit = false;
    if (!gcEnsureCanvas(s)) return;
    const sequence = ++s.renderSeq;
    //: **Whether this render frames the map is decided now, before the first
    //: await** (the owner, 2026-10-10: "I went onto the radial view and it put
    //: me on a random corner", "same with the tree"). A layout switch clears
    //: the fit flag and calls this; while `/graph` is fetched, the force layout
    //: it is replacing is still cooling, and its first tick under alpha 0.08
    //: read the cleared flag as its own settle fit, framed the old force
    //: positions and set the flag again. The radial then arrived with the flag
    //: set, skipped `frameTree`, and sat under the force camera: measured on 60
    //: notes, the radial's centre 541px left and 247px up of the view's at the
    //: force's k 0.79. Captured here, the old simulation can spend the flag
    //: and this render still frames what it draws.
    const reframe = !gcAutoFitDone(s);
    const wantEntities = document.getElementById("graph-entities")
      ? document.getElementById("graph-entities").checked
      : false;
    const wantDocuments = document.getElementById("graph-documents")
      ? document.getElementById("graph-documents").checked
      : false;
    const wantMaps = !!document.getElementById("graph-maps")?.checked;
    graphSyncFocusChip();
    void wantEntities, wantDocuments, wantMaps;
    if (!s.shown) GC.gcArriving(s, true);
    const endpoint = graphEndpoint();
    s.refitPending = reframe && Boolean(s.shown); // `gcRefitForPanels`; cleared once the read is back
    //: A failed read is not an empty graph. Reported class of bug: the map
    //: drew "Nothing to map yet" over a notebook full of linked notes because
    //: the only thing distinguishing the two was a null this returned silently.
    //: See `surfaceFailed` in navigation.js. The plain map joins the dashboard's read in flight, as a copy (a render rewrites edge ends; L-graph-58).
    //: A reload of a map already shown that takes a while says so: a thin
    //: line under the count from 400 ms (audit 1029 G30). The first visit
    //: has its glow (`gcArriving`).
    const stats = s.shown ? document.getElementById("graph-stats") : null;
    const slow = stats && setTimeout(() => stats.setAttribute("aria-busy", "true"), 400);
    gcSpawnWorker(s);
    const data = await (endpoint === "/graph?slim=1" ? tabFirstRead.take("graph", () => fetchDashGraph(true)).then(structuredClone) : apiJson(endpoint)).then((read) => graphFill(read)).catch(() => null);
    clearTimeout(slow);
    gcStatsIdle(stats);
    s.refitPending = false;
    if (!data) {
      GC.gcArriving(s, false);
      surfaceFailed(document.getElementById("graph-empty"), "your map", renderGraph);
      //: And the overview goes with the map it summarises, exactly as it does
      //: when there is nothing to map.
      graphMinimapShown(false);
      return;
    }
    surfaceRecovered(document.getElementById("graph-empty"));
    // A slow answer that has been overtaken by a newer render must not paint
    // over it. The SVG path had the same race and answered it by clearing the
    // SVG; a canvas has nothing to clear, so the sequence number is the guard.
    if (sequence !== s.renderSeq) return;
    //: Read at once only when this visit could be kept (L-general-505); otherwise after the first frame.
    const visitKey = visit && s.visitKey ? gcVisitKey(s, data) : null;
    if (visit && gcVisitHolds(s, visitKey)) return gcKeepVisit(s, reframe);
    s.visitKey = null;
    s.timing = { dataAt: performance.now(), firstFrame: 0, lastFrame: 0, frames: 0 };
    // A fresh visit to the tab (`graphAutoFitDone` cleared by switchTab) is also
    // a fresh camera: forget that the last visit's viewer had zoomed somewhere.
    if (reframe) {
      gcSetAutoFitDone(s, false);
      s.userZoomed = false;
    }
    //: The read's own task has parsed and copied it: what follows starts a task of its own.
    await gcYield();
    if (sequence !== s.renderSeq) return;

    //: Both reads before the first write below: apart, each paid its own style pass.
    gcReadTokens(s);
    gcResize(s);
    gcShowEmpty(data.nodes.length === 0);
    if (!data.nodes.length) GC.gcArriving(s, false);
    //: The minimap goes with the map: an overview of nothing is a grey
    //: rectangle in a corner.
    graphMinimapShown(data.nodes.length > 0);

    const colour = categoryDotColour;
    const clusterColour = d3.scaleOrdinal(graphCalmScheme(12, 5));
    gcColourStart(data);
    const colourMode = graphColourMode();
    graphStructure = colourMode === "cluster" || colourMode === "topic"
      ? await apiJson(`/graph/structure${colourMode === "topic" ? "?topics=1" : ""}`).catch(() => null)
      : null;
    if (sequence !== s.renderSeq) return;
    // GRAPH_PLAN Phase 3: the colour follows a rule, and a group (a saved
    // search) paints over the rule for the notes it matches.
    const groups = await graphResolveGroups();
    if (sequence !== s.renderSeq) return;
    const ruleColour = gcRuleScale(colourMode, data);
    s.topicColour = clusterColour;
    s.colourOf = (node) => {
      if (node.type === "unresolved" || node.type === "private") return GC.s.gcTokens.muted;
      const groupIndex = graphGroupOf.get(node.id);
      if (groupIndex !== undefined && !node.isGroup) return graphGroupColour(groupIndex);
      const own = window.graphPeople?.nodeColour(node);
      if (own) return own;
      if (node.isGroup) return colour(node.category);
      if (colourMode === "category") return colour(node.category);
      if (colourMode === "cluster" || colourMode === "topic") {
        if (!graphStructure) return colour(node.category);
        const cluster = (colourMode === "topic" ? graphStructure.topic_of || {} : graphStructure.cluster_of)[String(node.id)];
        return cluster === undefined ? GC.s.gcTokens.muted : clusterColour(String(cluster));
      }
      return ruleColour(gcRuleKey(colourMode, node));
    };
    graphRenderLegend(data, colourMode, colour, clusterColour, ruleColour, groups, s);
    graphLegendWire(document.getElementById("graph-legend"));
    gcLegendKeys(data);
    gcSelectionChanged(s);
    await gcYield();
    if (sequence !== s.renderSeq) return;

    const ruleHides = !["category", "cluster", "topic"].includes(colourMode);
    let visibleNodes = data.nodes.filter(
      (n) =>
        !graphHiddenCategories.has(n.category) &&
        !s.hiddenIds.has(n.id) &&
        !(ruleHides && graphHiddenKeys.has(`${colourMode}:${gcRuleKey(colourMode, n)}`)) &&
        !(graphGroupOf.has(n.id) && groups[graphGroupOf.get(n.id)]?.hiddenOnMap)
    );
    const kept = new Set(visibleNodes.map((n) => n.id));
    //: Pruned here, before anything else reads the edges, so the springs, a
    //: note's degree (its size), the stats line and the drawing all see the
    //: same backbone (INBOX 412; see `gcPruneSimilarity`). After the hidden
    //: notes are taken out, so a note hidden from the map does not use up
    //: one of its neighbour's two lines.
    gcRenderFilterChips(data);
    const visibleEdges = gcPruneSimilarity(
      data.edges.filter((e) => kept.has(e.source) && kept.has(e.target) && !gcLinkKindHidden(e)),
      { threshold: gcSimilarityCutoff() }
    );
    s.simRange = gcSimRange(visibleEdges);
    visibleNodes = gcHideOrphans(visibleNodes, visibleEdges);
    if (!visibleNodes.length) {
      //: Filtered only when the data had notes: an empty notebook reaches this
      //: branch too, and said "All 0 notes are filtered out" (INBOX 472).
      gcShowEmpty(true, data.nodes.length ? { data, s, groups } : null);
      graphRenderStats({ nodes: [], edges: [] }, colourMode, graphLayout(), s);
      //: And the overview goes with the map, as it does for an empty notebook:
      //: it would otherwise go on drawing the last visit's dots beside a
      //: message saying there is nothing on the map.
      graphMinimapShown(false);
      s.nodes = [];
      s.edges = [];
      s.restEdges = [];
      s.adj = new Map();
      s.byId = new Map();
      graphNodesRef = s.nodes;
      gcStop(s);
      gcRequestDraw(s);
      return;
    }

    const [width, height] = [s.dims.w, s.dims.h];
    s.layoutKind = graphLayout();
    const build = (room) =>
      s.layoutKind === "force"
        ? null
        : layoutHierarchy(visibleNodes.map((n) => ({ ...n })), s.layoutKind, ...room, gcTess.info(visibleEdges, visibleNodes, graphSizeMode.share(s.layoutKind)), gcWorkerParams(s));
    //: **Held aside and handed to `s` with its own nodes and lines** (L-graph-6551: a tree on `s` over the last map's
    //: lines, for the two yields below, had the running force map's minimap write "MNaN,NaNCNaN,NaN").
    const tree = gcTreeFoldingMinimap(s, () => build(gcLayoutRoom(s, width, height)));
    //: The Map of meaning draws its links faintly, nearest by meaning under them; Matrix, Timeline and Subway (`useLinks`) the notebook's own, in their own shape.
    if (tree?.map || tree?.useLinks) {
      tree.links = tree.useLinks ? visibleEdges.map((e) => ({ ...e })) : graphLate.mapLinks(visibleEdges, new Set(visibleNodes.map((n) => n.id)));
    }

    // A note already on screen keeps the spot it had settled into, so a legend
    // toggle or a slider change does not replay the whole "explode outward"
    // animation. Same inheritance the SVG renderer does, and for the same
    // reported reason.
    const prior = new Map((graphNodesRef || []).map((n) => [n.id, { x: n.x, y: n.y }]));
    // GRAPH_PLAN Phase 5, "positions on a saved view" (INBOX 275's neighbour
    // row). One-shot: consumed here so a second `renderGraphCanvas()` from the
    // same `graphApplyView` call (it fires once per control it restores:
    // layout, colour, physics, entities...) does not re-seed on top of a
    // layout that has already moved on; every render after this one just
    // inherits the result forward through `prior`, above, the same as any
    // other re-render already does. Only meaningful for force: a tree/radial/
    // arc layout is recomputed deterministically below and never reads this.
    const restoring = Boolean(graphPendingViewPositions) && s.layoutKind === "force";
    //: **Leaving focus puts the map back as it was** (L-graph-17, gsweep
    //: 2026-11-12: back to the whole map, notes moved up to 472 px, mean 216,
    //: because the focus view's few notes were the only prior). The whole
    //: map's spots are kept on the way in and held like a saved view's on the
    //: way out.
    const focusing = Boolean(graphFocusModeId) && s.layoutKind === "force";
    if (focusing && !s.focusAt && prior.size) {
      s.focusAt = Object.fromEntries([...prior].filter(([, at]) => Number.isFinite(at.x) && Number.isFinite(at.y)));
    }
    //: And coming back to Force from another layout or shape, the same way (`gcForceReturn`).
    const returning = gcForceReturn(s, prior);
    const drawn = { kind: s.layoutKind, shape: tree ? null : gcShape(s) };
    const back = !focusing && s.focusAt && prior.size ? s.focusAt : returning?.at || null;
    if (!focusing) s.focusAt = null;
    const viewPositions =
      graphPendingViewPositions || back || (s.layoutKind === "force" && !prior.size ? gcCachedPositions(s) : null);
    const fromCache = Boolean(viewPositions) && viewPositions !== graphPendingViewPositions && viewPositions !== back;
    graphPendingViewPositions = null;
    // Decision made, 2026-09-21 (GRAPH_PLAN): a restored arrangement holds, it
    // does not re-settle. A note the view captured gets exactly its saved
    // spot; a note added *since* the view was saved has no saved spot, and is
    // the only reason the simulation may reheat at all on this render (passed
    // to `gcStartWorker` below).
    const unplacedByView = viewPositions ? visibleNodes.some((n) => !viewPositions[n.id]) : false;
    // Ids seeded from a saved view but not genuinely pinned: frozen only for
    // the length of the settle the unplaced notes above force, then released
    // (`gcStartWorker`'s "end" handling, below) the same way a drag freezes
    // every other note on the map and thaws it on release. A real pin
    // (`graph_pin_x`/`graph_pin_y`, notebook content) is never in this list:
    // its `fx`/`fy` below is permanent and owned by that block already.
    const seededUnpinnedIds = [];
    const nodes = tree
      ? tree.nodes
      : visibleNodes.map((n) => {
          const was = returning ? null : prior.get(n.id);
          const built = was && Number.isFinite(was.x) ? { ...n, ...was } : { ...n };
          const saved = viewPositions && viewPositions[n.id];
          if (saved) {
            built.x = saved.x;
            built.y = saved.y;
          }
          if (built.graph_pin_x != null && built.graph_pin_y != null) {
            built.fx = built.graph_pin_x;
            built.fy = built.graph_pin_y;
          } else if (saved && unplacedByView) {
            seededUnpinnedIds.push(built.id);
          }
          return built;
        });
    const edges = tree ? tree.links : visibleEdges.map((e) => ({ ...e }));
    await gcYield();
    if (sequence !== s.renderSeq) return;
    //: Built aside and handed to `s` with the nodes below, so a hover between the tasks reads one map.
    const { byId, adj } = gcIndex(nodes, edges, tree?.tess?.near);
    //: What the two below read of the map being made.
    const next = { tree, size: s.size, layoutKind: s.layoutKind, colourOf: s.colourOf };
    gcDressNodes(next, nodes, visibleEdges, adj);
    //: Seeded on the indexes built aside (`gcSeedBesideNeighbours` reads only `adj` and `byId`).
    if (!tree) gcSeedSpiral({ adj, byId }, nodes, width, height);
    //: The Force map is drawn, and pulled together, by its main lines; `adj`, a dot's size and the counts keep every link.
    const lines = GC.gcDrawnLines(edges, byId, next);
    await gcYield();
    if (sequence !== s.renderSeq) return;
    s.byId = byId;
    s.adj = adj;
    if (s.size === "full") graphSyncFocusChip();
    //: Titles (and title plus category) that two notes or more share: `gcLabelText` adds where each is.
    gcDupTitles(s, nodes);
    // Everything the worker could still be about is now gone: whatever it says
    // next is about the previous node array and is dropped on arrival.
    //: From the map that was there (`gcTweenFromPrior`): a computed layout
    //: glides across; on the force layout the worker carries the notes, and
    //: only a note new to the picture is marked to fade in.
    if (!tree && prior.size) gcTweenFromPrior(s, nodes, prior, false);
    gcMarkLeaving(s, graphNodesRef, nodes);
    s.epoch += 1;
    s.tree = tree;
    s.nodes = nodes;
    s.drawn = drawn;
    gcKeepStraight(s, nodes);
    s.edges = lines.main;
    s.restEdges = lines.rest;
    graphNodesRef = nodes;
    graphAdjacency = s.adj;
    s.quadtreeDirty = true;

    initGraphViews();
    //: The new map is whole on `s` here; the layout starts in a task of its own.
    await gcYield();
    if (sequence !== s.renderSeq) return;

    if (s.tree) {
      gcStop(s);
      //: The positions a tree leaves behind are the tree's, not a force
      //: layout's, so nothing may be held from them afterwards.
      s.settledSig = null;
      GC.gcFillRoom(s, width, height); // a camera the person set stays, and the notes still keep to the map's room
      if (gcTreeRefits(s, reframe)) {
        gcSetAutoFitDone(s, true);
        //: From the default camera (the first frame of a page load) the
        //: framing is instant, as the force layout's first fit is (INBOX 738):
        //: a glide from k 1 to an arc's 0.31 is the zoomed-in start reported.
        const untouched = !s.transform || (s.transform.k === 1 && s.transform.x === 0 && s.transform.y === 0);
        frameTree(s.svg, s.zoom, gcTreeFrameNodes(s.tree, nodes), width, height, s.tree.radial, s.tree.arc, untouched);
      }
      //: After the frame, which is set on where the notes are going.
      gcTweenFromPrior(s, nodes, prior);
    } else {
      const heldForAdd = gcAdditionHolds(s, nodes, prior, viewPositions);
      //: The stale simulation could still have spent the flag during the
      //: awaits above (it is only cut off by the epoch bump, just now).
      if (reframe) gcSetAutoFitDone(s, false);
      gcStartWorker(nodes, lines.main, gcWorldFor(nodes.length, width, height, 120), s, {
        alpha: heldForAdd ? GC_ADD_ALPHA : viewPositions && !unplacedByView ? 0 : 1,
        freezeIds: heldForAdd || seededUnpinnedIds,
        restore: restoring,
        addition: Boolean(heldForAdd),
        //: Every note is where the last layout left it: see the hold in
        //: `gcStartWorker`. A saved view's own seeding is its own decision.
        holdIfSettled: !viewPositions && !returning && visibleNodes.every((n) => Number.isFinite(prior.get(n.id)?.x)),
      });
      if (fromCache && !unplacedByView && reframe) gcFrameSaved(s, nodes);
      if (returning?.at) gcGlideBack(s, nodes, prior, reframe && !unplacedByView);
    }
    await gcYield();
    if (sequence !== s.renderSeq) return;

    graphRenderStats({ nodes: visibleNodes, edges: visibleEdges }, colourMode, s.layoutKind, s);
    graphSyncTimeSlider(data, (cutoff) => {
      //: Not a frame for a cut-off that did not change (a tab return re-syncs the slider at its end: one of
      //: the full frames of the second after it, L-graph-20 G29).
      if ((s.timeCutoff ?? null) === (cutoff ?? null) && s.timeCutoff !== undefined) return;
      s.timeCutoff = cutoff;
      graphRestat(s);
      gcRequestDraw(s);
    });
    fillTracePickers(nodes);
    drawTrace();
    applyGraphHighlight();
    initGraphKeyboard();
    s.visitKey = visitKey;
    gcRequestDraw(s);
    gcAfterFirstFrame(s, sequence, data, visitKey);
  }

  //: **The data step is four tasks, not one** (L-graph-80: 230 to 330 ms in one task at 4x CPU on
  //: 2,000 notes). `scheduler.yield` keeps this render's place ahead of other queued work.
  function gcYield() {
    return globalThis.scheduler?.yield ? scheduler.yield() : new Promise((resolve) => setTimeout(resolve, 0));
  }

  //: Which note is linked to which, and the lines' ends resolved to the node objects once, here, rather than on every frame.
  //: `near`: the Tessellation view draws no lines, so its neighbours are the notebook's links (`gcTess.info`):
  //: a hovered cell lights the cells it links to, and the arrow keys walk them (L-graph-131).
  function gcIndex(nodes, edges, near = null) {
    const byId = new Map(nodes.map((n) => [n.id, n]));
    const adj = new Map(nodes.map((n) => [n.id, new Set()]));
    for (const edge of edges) {
      const from = edge.source && edge.source.id != null ? edge.source.id : edge.source;
      const to = edge.target && edge.target.id != null ? edge.target.id : edge.target;
      if (adj.has(from)) adj.get(from).add(to);
      if (adj.has(to)) adj.get(to).add(from);
      edge.source = byId.get(from) || edge.source;
      edge.target = byId.get(to) || edge.target;
      edge._path2d = null;
    }
    for (const [id, set] of near || []) if (adj.has(id)) for (const other of set) if (adj.has(other)) adj.get(id).add(other);
    return { byId, adj };
  }

  //: After the first frame, when the page is idle: the minimap's first wiring and its full paint (about
  //: 40 ms each at 4x CPU on 2,000 notes), and the visit key, a JSON text of the whole read (L-graph-80).
  //: A full paint, because this is exactly the moment the dots are wrong: a different set of notes, at
  //: different places. A pan only ever moves the rectangle (`graphMinimapFrame`), and the force layout's
  //: own repaint rides the worker's ticks, which a computed layout does not have at all.
  function gcAfterFirstFrame(s, sequence, data, visitKey) {
    const later = () => {
      if (sequence !== s.renderSeq) return;
      //: Its first wiring paints it (the corner it is in); after that, the paint is ours.
      const wired = document.getElementById("graph-minimap-svg")?._wired;
      initGraphMinimap();
      if (wired) graphMinimapPaint();
      //: Its own idle moment: a minimap paint and the key together were one 90 ms task.
      idle(() => sequence === s.renderSeq && !visitKey && (s.visitKey = gcVisitKey(s, data)));
    };
    const idle = (fn) => (globalThis.requestIdleCallback ? requestIdleCallback(fn, { timeout: 2000 }) : setTimeout(fn, 200));
    idle(later);
  }

  //: **A first open from the kept positions is framed before the worker answers** (L-graph-84). Every note
  //: has its settled spot (`gcCachedPositions`), so the layout starts at rest and the worker's first answer
  //: is these very spots, so the framing need not wait a round trip for it (at 4x CPU on 2,000 notes the
  //: first visible frame is still about 1.1 s, held by the first draws, L-graph-81). The fit is computed
  //: from the saved layout before the first paint (INBOX 738), instantly while hidden, and the frame that
  //: balances it reveals the map (`gcRevealAfterBalance`). Marked done, so
  //: the worker's tick and end do not frame it again. Only a canvas that has shown nothing yet.
  function gcFrameSaved(s, nodes) {
    if (s.canvas?.style.opacity !== "0") return false;
    s.fittedOnce = true;
    gcSetAutoFitDone(s, true);
    fitGraphToView(s.svg, s.zoom, nodes, s.dims.w, s.dims.h, true);
    GC.gcRevealAfterBalance(s);
    return true;
  }

  //: The score range of the drawn similarity lines (the legend's key), lifted for the size cap.
  function gcSimRange(edges) {
    const scores = edges.filter((e) => e.kind === "similar" && typeof e.score === "number").map((e) => e.score);
    return scores.length ? [Math.min(...scores), Math.max(...scores)] : null;
  }

  //: **A visit to a map at rest is not a new layout** (L-general-505). What the render turns into
  //: pixels: the read, every control in the tab (a filter, a size or colour rule, the shown kinds) and the
  //: notes hidden by hand. The read still comes back (the notebook may have changed); only the layout
  //: and the rebuild are skipped when this text is the one the picture was drawn from.
  function gcVisitKey(s, data) {
    const fields = [...document.querySelectorAll("#tab-graph input, #tab-graph select")].map((el) =>
      el.type === "checkbox" || el.type === "radio" ? el.checked : el.value
    );
    return JSON.stringify([data, fields, [...graphHiddenCategories], [...graphHiddenKeys], [...s.hiddenIds], graphFocusModeId, (data.categories || []).map((name) => categoryColour(name, null))]);
  }

  //: Held only for a force map that came to rest on these very inputs (`settledSig` is the worker's own
  //: proof); a computed layout, one still moving and a saved-search colouring render in full as before.
  //: Not for cluster and topic colours (read from `/graph/structure` after the key), nor age (the clock),
  //: nor a box that changed size while hidden (its world and framing are the old size's), nor a map not yet
  //: revealed (it still carries the arriving glow).
  function gcVisitHolds(s, key) {
    if (!s.shown || ["cluster", "topic", "age"].includes(graphColourMode()) || gcBoxResized(s)) return false;
    return Boolean(key && s.visitKey === key && s.settledSig && s.settledSig === s.layoutSig && !s.layoutRunning && !s.tree && s.nodes.length && !graphGroups().length);
  }

  //: **A slider change refits a tree, radial or arc the person has not moved** (the owner, 2026-12-13:
  //: "the arc view doesnt fit properly again"). Their notes are placed by rule, so Spread or Gravity is a
  //: new picture; the old camera stayed, and Spread 50 to 80 on 41 notes ran the arc's right end to
  //: x 2780 on a 1982px map. A camera the person moved stays where they put it.
  function gcTreeRefits(s, reframe) {
    const shape = `${prefs.get("graph-spread", "50")}/${prefs.get("graph-gravity", "50")}`;
    const was = s.treeShape;
    s.treeShape = shape;
    return reframe || !gcAutoFitDone(s) || (!s.userZoomed && was !== undefined && was !== shape);
  }

  //: A folded or hidden box (no size) keeps the canvas it had, as `gcResize` does.
  function gcBoxResized(s) {
    const box = document.getElementById(s.boxId);
    if (!box || !box.clientWidth || !box.clientHeight) return false;
    return box.clientWidth !== s.dims.w || box.clientHeight !== s.dims.h || (window.devicePixelRatio || 1) !== s.dpr;
  }

  //: The keep: the size and tokens a shown tab needs read again, the camera framed only if the reader had
  //: zoomed away (a visit frames the whole map). No worker tick, so no first-tick hop; a draw only when the
  //: box changed size or the camera moved (the canvas keeps its pixels while the tab is hidden).
  function gcKeepVisit(s, reframe) {
    gcReadTokens(s);
    let moved = gcResize(s);
    if (reframe) {
      gcSetAutoFitDone(s, true);
      if (s.userZoomed) {
        s.userZoomed = false;
        moved = true;
        fitGraphToView(s.svg, s.zoom, s.nodes, s.dims.w, s.dims.h);
      }
    }
    if (moved) gcRequestDraw(s);
  }

  Object.assign(GC, { renderGraphCanvas });
  Object.assign(window, { renderGraphCanvas });
})();
