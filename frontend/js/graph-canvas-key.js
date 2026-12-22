// Tessellate: the graph canvas, the map's key (graph-canvas-legend.js builds its entries).
//
// The one row that folds, the open key and the map's step aside for it, and the facts
// at the key's end: what each kind of line, a dot's size and a ring mean.

(() => {
  const GC = window.GraphCanvasKit;
  const { gcTab } = GC;

  //: **One quiet row, the rest behind "N more"** (owner, 2026-12-22: a map of 12 categories stood under two full rows
  //: of key). What wraps past the first row is folded: out of sight, off the Tab order, counted on the button. Open,
  //: the key is one surface over the map (`.graph-legend-key`) while the row's own box keeps its size, so nothing is
  //: framed again for it. The phone's key is the same one: its row was 1,525px of entries to swipe through (L-graph-2753).
  const gcLegendFold = {
    read() {
      const row = document.querySelector(".graph-legend-row");
      const open = row?.classList.contains("legend-open");
      row?.classList.remove("legend-open"); // where each chip lands in the one row
      const items = [...document.querySelectorAll("#graph-legend > :not(.legend-facts), .legend-facts > *")];
      const tops = items.map((item) => item.offsetTop);
      row?.classList.toggle("legend-open", Boolean(open));
      return items.map((item, i) => [item, tops[i] > tops[0] + 4]);
    },
    write(seen) {
      const more = document.getElementById("graph-legend-more");
      const row = more?.closest(".graph-legend-row");
      if (!row) return;
      const was = more.classList.contains("hidden");
      const folded = seen.filter(([, past]) => past).length;
      const open = row.classList.toggle("legend-open", folded > 0 && row.classList.contains("legend-open"));
      for (const [item, past] of seen) item.classList.toggle("legend-folded", past && !open);
      row.classList.toggle("legend-folds", folded > 0);
      more.classList.toggle("hidden", !folded);
      more.setAttribute("aria-expanded", String(open));
      setLabel(more, open ? "ph:caret-down Fewer" : `ph:caret-up ${folded} more`);
      //: The button's own width moves where the chips wrap: read once more after it comes or goes.
      if (was !== !folded) resizeNextFrame(gcLegendFold);
      more.title = open ? "Show one row of the key" : "Show the whole key";
      gcKeySlide(open);
    },
  };

  //: **How far up the map goes to clear the open key** (owner, 2026-12-22: it covered the notes behind it): the least
  //: that leaves the most notes in sight, so a map with room above slides clear and a full one gives up as few as it
  //: can. `dots` and both boxes are in the canvas's pixels.
  function gcKeyLift(dots, key, room) {
    const seen = dots.filter((d) => d.x + d.r > room.left && d.x - d.r < room.right && d.y - d.r >= room.top && d.y + d.r <= room.bottom);
    const under = seen.filter((d) => d.x + d.r > key.left && d.x - d.r < key.right && d.y + d.r > key.top);
    let best = { lift: 0, clear: -1, under: 0 };
    for (const lift of [0, ...under.map((d) => d.y + d.r - key.top)].sort((a, b) => a - b)) {
      const covered = under.filter((d) => d.y + d.r - lift > key.top + 0.01).length;
      const clear = seen.filter((d) => d.y - d.r - lift >= room.top - 0.01).length - covered;
      if (clear > best.clear || (clear === best.clear && covered < best.under)) best = { lift, clear, under: covered };
    }
    return best.lift;
  }

  //: The slide itself: `s.keyView` holds the view it left and the one it went to. The zoom never changes. A view the
  //: person panned or zoomed (`userZoomed`) is theirs, both ways; a map framed again under the open key (a resize, Fit)
  //: is slid again from its new frame when the camera rests (`gcKeyRest`).
  function gcKeySlide(open, s = gcTab) {
    if (s.size !== "full" || !s.zoom || !s.svg || !s.nodes?.length) return;
    const same = (a, b) => Math.hypot(a.x - b.x, a.y - b.y) < 1 && a.k === b.k;
    const held = s.keyView;
    if (!open) {
      s.keyView = null;
      if (held && !s.userZoomed && (held.going || same(s.transform, held.to))) graphGlide(s.svg, s.zoom, "transform", [held.from], GC_KEY_MS);
      return;
    }
    if (s.userZoomed || (held && (held.going || same(s.transform, held.to)))) return;
    const from = s.transform;
    const c = s.canvas.getBoundingClientRect();
    const box = document.querySelector(".graph-legend-key").getBoundingClientRect();
    const gap = GC.GC_FIT_GAP;
    const key = { left: box.left - c.left - gap, right: box.right - c.left + gap, top: box.top - c.top - gap };
    const at = (n) => (s.gliding && n._toX !== undefined ? { x: n._toX, y: n._toY } : n);
    const dots = s.nodes
      .filter((n) => !n.isGroup && Number.isFinite(n.x) && GC.gcVisibleAtTime(n, s))
      .map((n) => ({ x: at(n).x * from.k + from.x, y: at(n).y * from.k + from.y, r: (n.r || 6) * from.k }));
    const lift = gcKeyLift(dots, key, { left: 0, right: s.dims.w, top: Math.max(0, GC.gcFitInsets(s).top - gap), bottom: s.dims.h });
    const to = d3.zoomIdentity.translate(from.x, from.y - lift).scale(from.k);
    s.keyView = { from, to, going: lift > 0 };
    if (!lift) return;
    const view = s.keyView;
    graphGlide(s.svg, s.zoom, "transform", [to], GC_KEY_MS).on("end.key interrupt.key", () => (view.going = false));
  }

  const GC_KEY_MS = 260;

  function gcKeyRest(s) {
    if (s.keyView && !s.keyView.going && !s.gliding && !(s.fitCheck > 0)) gcKeySlide(true, s);
  }

  function gcLegendFoldWire(legend) {
    if (!legend) return;
    resizeNextFrame(gcLegendFold);
    const more = document.getElementById("graph-legend-more");
    if (!more || more.dataset.wired) return;
    more.dataset.wired = "1";
    const row = more.closest(".graph-legend-row");
    const flip = (open) => {
      row.classList.toggle("legend-open", open);
      gcLegendFold.write(gcLegendFold.read());
    };
    more.addEventListener("click", () => flip(!row.classList.contains("legend-open")));
    row.addEventListener("keydown", (event) => {
      if (event.key !== "Escape" || !row.classList.contains("legend-open")) return;
      event.stopPropagation();
      flip(false);
      more.focus();
    });
    observeSize(document.getElementById("graph-box"), gcLegendFold, true);
  }

  //: The facts at the key's end stand together: in the one row like any entry, in the open key as its last row.
  function gcKeyFact(className = "") {
    const legend = document.getElementById("graph-legend");
    if (!legend) return null;
    let facts = legend.querySelector(".legend-facts");
    if (!facts) legend.append((facts = Object.assign(document.createElement("div"), { className: "legend-facts" })));
    const key = Object.assign(document.createElement("span"), { className: `legend-item legend-edge-key${className}` });
    facts.append(key);
    return key;
  }

  //: The broken lines besides Similar, in the words of what draws them. Each swatch is the map's own line
  //: (`gcEdgeStyle`: its dash and its ink), so a kind that changes there changes here (2026-12-22: a reply's
  //: dashed line stood on the map and nothing named it).
  const GC_KEY_BROKEN = [
    ["thread", "Reply"],
    ["map", "On a board"],
    ["tagged", "Has the tag"],
    ["comention", "Named together"],
    ["unresolved", "Not written yet"],
  ];

  //: **What each kind of line means, said on the map** (INBOX 412, 693): solid for a link, dashed for a suggestion
  //: by meaning, faint between two category clusters, and every broken line by name. Only the ones this map has;
  //: with one plain kind there is nothing to tell apart. A fact, not a toggle; the longer sentence is its description.
  function gcLegendEdgeKey(data) {
    const legend = document.getElementById("graph-legend");
    const edges = data?.edges || [];
    const similar = edges.some((e) => e.kind === "similar");
    const category = new Map((data?.nodes || []).map((n) => [n.id, n.category || ""]));
    const id = (end) => (end && typeof end === "object" ? end.id : end);
    const cross = !graphLayoutIsComputed() && edges.some((e) => e.kind !== "similar" && category.get(id(e.source)) !== category.get(id(e.target)));
    const broken = GC_KEY_BROKEN.filter(([kind]) => edges.some((e) => e.kind === kind)).map(([kind, word]) => [{ kind }, word]);
    if (edges.some((e) => e.link_type === "contradicts")) broken.push([{ link_type: "contradicts" }, "Contradicts"]);
    if (!legend || !data || !(similar || cross || broken.length)) return;
    const key = gcKeyFact();
    key.title = "What the lines mean";
    key.setAttribute("aria-description",
      "Solid lines are links, thicker where the app is surer of a reason it found. Dashed accent lines join each note to its closest matches in meaning: darker is closer. " +
      "Faint lines run between two categories. Point at a note to see the scores.");
    const swatch = (kind, word) => {
      const line = document.createElement("span");
      line.className = `legend-line legend-line-${kind}`;
      line.setAttribute("aria-hidden", "true");
      const pair = Object.assign(document.createElement("span"), { className: "legend-pair" });
      pair.append(line, word);
      key.append(pair, " "); // the space parts them for a screen reader
      return line;
    };
    //: A link with a reason is drawn in the accent (`GC_EDGE_REASONED`), a plain one in --muted: each is
    //: keyed when the map has it, so a map of both never leaves one colour unexplained.
    const links = edges.filter((e) => e.kind === "link");
    const reasoned = links.filter((e) => e.reason).length;
    if (reasoned < links.length || !links.length) {
      //: A link inside a category wears its colour (`edge._tint`), so the key's line runs through three of the map's
      //: own: a grey one read as the line between categories, which is the grey one on the map.
      const inks = [...legend.querySelectorAll(".legend-toggle .legend-dot")].slice(0, 3).map((dot) => dot.style.background).filter(Boolean);
      const line = swatch("link", "Link");
      if (inks.length > 1) line.style.borderImage = `linear-gradient(90deg, ${inks.map((ink, i) => `${ink} ${(100 * i) / inks.length}% ${(100 * (i + 1)) / inks.length}%`).join(", ")}) 1`;
    }
    if (reasoned) swatch("reasoned", "Link with a reason");
    if (similar) swatch("similar", "Similar");
    for (const [edge, word] of broken) {
      const { dash, colour } = GC.gcEdgeStyle(edge);
      const ink = `var(--${{ accent: "accent", error: "error" }[colour] || "muted"})`;
      swatch("broken", word).style.borderImage = `repeating-linear-gradient(90deg, ${ink} 0 ${dash[0]}px, transparent ${dash[0]}px ${dash[0] + dash[1]}px) 1`;
    }
    if (cross) swatch("cross", "Between categories");
  }

  //: **What a dot's size means, said on the map** (INBOX 1300 C37, the owner:
  //: "the nodes are all the same size, should they be different??"; a question
  //: is a report that the map did not say). A fact, not a toggle, like the line
  //: key above: two dots and the Size rule's meaning. None says nothing.
  const GC_SIZE_KEY = {
    connections: "Bigger dot, more links",
    length: "Bigger dot, longer note",
    recency: "Bigger dot, edited more recently",
    views: "Bigger dot, opened more often",
  };

  function gcLegendSizeKey() {
    const legend = document.getElementById("graph-legend");
    //: In the Tessellation view the cell is the note (L-graph-131): its area (Cells) and its depth of colour follow links, whatever Size says.
    //: Asked of the picker, not the laid-out tree: the legend is built before the layout runs.
    const tess = graphLayout() === "tessellation";
    const words = tess ? (prefs.get("graph-tess-look", null) === "hexes" ? "Deeper cell, more links" : "Bigger, deeper cell, more links") : GC_SIZE_KEY[graphSizeMode()];
    if (!legend || !words) return;
    const key = gcKeyFact(" legend-size-key");
    if (!tess) { key.title = "Change what size means"; key.setAttribute("aria-description", "Change what size means under Size, in the graph's options"); }
    //: Styled here, not in boot CSS (at its byte cap): the muted ink, the
    //: first dot at six tenths of the second.
    for (const scale of [0.6, 1]) {
      const dot = document.createElement("span");
      dot.className = "legend-dot";
      dot.style.background = GC.s.gcTokens.muted;
      dot.style.transform = `scale(${scale})`;
      if (tess) dot.style.borderRadius = "2px";
      dot.setAttribute("aria-hidden", "true");
      key.appendChild(dot);
    }
    key.append(document.createTextNode(words));
  }

  //: The ring a favourite wears (`gcDrawRings`, --warn), keyed while the map has one: it was a colour the legend never named.
  function gcLegendRingKey(data) {
    const legend = document.getElementById("graph-legend");
    if (!legend || !data?.nodes?.some((n) => n.pinned && !n.isGroup)) return;
    const key = gcKeyFact();
    const ring = document.createElement("span");
    ring.className = "legend-dot";
    ring.style.background = "none";
    ring.style.boxShadow = `inset 0 0 0 2px ${GC.s.gcTokens.warn}`;
    ring.setAttribute("aria-hidden", "true");
    key.append(ring, document.createTextNode("Favourite"));
  }

  Object.assign(GC, { gcKeyRest, gcLegendEdgeKey, gcLegendFoldWire, gcLegendRingKey, gcLegendSizeKey });
})();
