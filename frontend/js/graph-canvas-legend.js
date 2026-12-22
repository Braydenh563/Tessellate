// Tessellate: the graph canvas, legend and filters (graph-canvas.js and its siblings).
//
// The link-kind filter chips, the legend, the stats line, the layout chip and the
// time slider: the chrome around the drawing.

(() => {
  const GC = window.GraphCanvasKit;
  const { gcHideTopic, gcResetTopicEdits, gcShowTopic, gcTab } = GC;

  //: GRAPH_PLAN KG8: the kinds of link taken off the map (a link's
  //: `link_type`, "untyped" for none), kept between visits, and the property
  //: chip that lights its notes.
  const graphHiddenLinkKinds = new Set((() => {
    try {
      return prefs.json("graph-hidden-link-kinds", []);
    } catch {
      return [];
    }
  })());

  let gcPropLit = "";

  function gcLinkKindHidden(edge) {
    return edge.kind === "link" && graphHiddenLinkKinds.has(edge.link_type || "untyped");
  }

  //: A counted filter is a chip, not a button (INBOX 803: "No kind 31" drawn
  //: as a row of filled, bordered buttons, every kind being on by default).
  //: The tag chip's ground with its count after the words; a link kind turned
  //: off keeps its place struck through (the Read as row's toggle, quickadd),
  //: and a lit property takes the chosen row's accent edge.
  function gcFilterChip(label, count, pressed, title, onClick, { offWhenUnpressed = false } = {}) {
    const el = chip(label, "tag graph-filter-chip", onClick);
    el.setAttribute("aria-pressed", String(pressed));
    el.classList.toggle(offWhenUnpressed ? "is-off" : "is-lit", offWhenUnpressed ? !pressed : pressed);
    el.title = title;
    const n = document.createElement("span");
    n.className = "library-chip-count";
    n.textContent = String(count);
    el.append(n);
    return el;
  }

  //: The link kinds on the map, biggest first, as `[key, {label, n}]`. Empty when
  //: no link has a kind: one chip, "No kind 64", filters nothing a person can
  //: tell apart, so the row is not drawn (audit 1029 G22). Unless that
  //: kind was turned off earlier: its chip is the only way back.
  function gcLinkKindRows(edges, hidden = new Set()) {
    const byKind = new Map();
    for (const e of edges) {
      if (e.kind !== "link") continue;
      const key = e.link_type || "untyped";
      const row = byKind.get(key) || { label: key === "untyped" ? "No kind" : e.type_name || key, n: 0 };
      row.n++;
      byKind.set(key, row);
    }
    const rows = [...byKind].sort((a, b) => b[1].n - a[1].n);
    return rows.some(([key]) => key !== "untyped" || hidden.has(key)) ? rows : [];
  }

  function gcRenderFilterChips(data) {
    const kinds = document.getElementById("graph-link-kinds");
    const props = document.getElementById("graph-prop-chips");
    if (!kinds || !props) return;
    //: A saved view or a reset writes the pref; the Set follows it here, once a render.
    graphHiddenLinkKinds.clear();
    for (const key of prefs.json("graph-hidden-link-kinds", [])) graphHiddenLinkKinds.add(key);
    const rows = gcLinkKindRows(data.edges, graphHiddenLinkKinds);
    kinds.replaceChildren(...rows.map(([key, row]) => {
      const shown = !graphHiddenLinkKinds.has(key);
      return gcFilterChip(row.label, row.n, shown, shown ? `Hide the ${row.label} links` : `Draw the ${row.label} links again`, () => {
        if (graphHiddenLinkKinds.has(key)) graphHiddenLinkKinds.delete(key);
        else graphHiddenLinkKinds.add(key);
        try {
          prefs.set("graph-hidden-link-kinds", JSON.stringify([...graphHiddenLinkKinds]));
        } catch {
          /* storage blocked: the choice holds for this visit */
        }
        renderGraph();
      }, { offWhenUnpressed: true });
    }));
    const onMap = new Set(data.nodes.map((n) => n.id));
    const pairs = new Map();
    for (const e of typeof allEntries !== "undefined" ? allEntries : []) {
      if (!onMap.has(e.id)) continue;
      for (const [key, values] of Object.entries(e.properties || {})) {
        for (const value of values || []) {
          if (!value) continue;
          const pair = `${key}: ${String(value).replace(/^\[\[|\]\]$/g, "")}`;
          if (!pairs.has(pair)) pairs.set(pair, []);
          pairs.get(pair).push(e.id);
        }
      }
    }
    const top = [...pairs].sort((a, b) => b[1].length - a[1].length || a[0].localeCompare(b[0])).slice(0, 12);
    props.replaceChildren(...top.map(([pair, ids]) => gcFilterChip(pair, ids.length, gcPropLit === pair, `Light the notes with ${pair}`, () => {
      gcPropLit = gcPropLit === pair ? "" : pair;
      graphHighlightIds = gcPropLit ? new Set(ids) : null;
      applyGraphHighlight();
      gcRenderFilterChips(data);
    })));
    //: Nothing to choose is nothing on the panel: a head goes with its empty row.
    for (const row of [kinds, props])
      for (const part of [row, row.previousElementSibling]) part.classList.toggle("hidden", !row.childElementCount);
  }

  // --- the chrome around the drawing ------------------------------------------------
  //
  // The legend, the stats line and the time slider describe the data, not the
  // drawing.

  //: One entry per category (click to filter) or per cluster (click to
  //: spotlight). A legend whose dots do not match the colours on screen is worse
  //: than no legend, so which of the two it shows follows the colour mode.
  //: The key a rule reads off a node, and the order its legend lists them in.
  const GC_AGE_BUCKETS = ["Today", "This week", "This month", "This quarter", "Older"];

  //: A note with no `type:` property, under the "Note type" rule.
  const GC_NO_TYPE = "No type";

  function gcRuleKey(rule, node) {
    if (rule === "kind") return node.kind || "note";
    if (rule === "type") return node.note_type || GC_NO_TYPE;
    if (rule === "space") return node.space_id || "default";
    if (rule === "tag") return (node.tags && node.tags[0]) || "No tag";
    if (rule === "file") return node.has_file ? "Has a file" : "No file";
    //: WORLD_CLASS_PLAN D5: the note's type (KG4's `type:` property).
    if (rule === "type") return node.note_type || "No type";
    if (rule === "age") {
      const days = node.created_at ? (Date.now() - Date.parse(node.created_at)) / 86400000 : Infinity;
      if (days <= 1) return GC_AGE_BUCKETS[0];
      if (days <= 7) return GC_AGE_BUCKETS[1];
      if (days <= 30) return GC_AGE_BUCKETS[2];
      if (days <= 90) return GC_AGE_BUCKETS[3];
      return GC_AGE_BUCKETS[4];
    }
    return node.category;
  }

  //: The legend's words for a stored key (audit b3: "default", "note").
  function gcKeyName(rule, key) {
    if (rule === "space") return spacesCache.find((space) => space.id === key)?.name || "Default space";
    const text = String(key);
    return rule === "kind" ? text.charAt(0).toUpperCase() + text.slice(1) : text;
  }

  //: A topic is outlined only where the outline is mostly its own dots (audit b3: half the map under one tag).
  function gcSitsTogether(hull, members, nodes) {
    const inside = nodes.filter((n) => !n.isGroup && Number.isFinite(n.x) && d3.polygonContains(hull, [n.x, n.y])).length;
    return inside <= members * 2;
  }

  function gcRuleDomain(rule, data) {
    if (rule === "age") return GC_AGE_BUCKETS;
    if (rule === "file") return ["Has a file", "No file"];
    const keys = new Set(data.nodes.filter((n) => !n.isGroup).map((n) => gcRuleKey(rule, n)));
    return [...keys].sort((a, b) => String(a).localeCompare(String(b)));
  }

  function gcRuleScale(rule, data) {
    if (rule === "age") return d3.scaleOrdinal(GC_AGE_BUCKETS, ["#2f80ed", "#56a3f5", "#8ec2f7", "#c3dcf7", "#9aa1ad"]);
    if (rule === "file") return d3.scaleOrdinal(["Has a file", "No file"], ["#17bebb", "#9aa1ad"]);
    if (rule === "type") {
      //: A type's own colour (Note types, `type_colours` on the payload) wins,
      //: matched without case because a note's block may spell the name its
      //: own way; an untyped note is grey, like "No file"; any other type takes
      //: the colour its name hashes to (`categoryAutoDot`), the one the Colour
      //: sheet's preview shows as Automatic, so the two never disagree.
      //: Stored as a category palette key (the swatch picker's) or a hex.
      const hex = (c) => (Object.hasOwn(CATEGORY_PALETTE, c) ? CATEGORY_PALETTE[c] : c);
      const own = new Map(Object.entries(data.type_colours || {}).map(([name, c]) => [name.toLowerCase(), hex(c)]));
      return (key) => (key === GC_NO_TYPE ? "#9aa1ad" : own.get(String(key).toLowerCase()) || categoryAutoDot(key));
    }
    const domain = gcRuleDomain(rule, data);
    return d3.scaleOrdinal(domain, graphCalmScheme(domain.length));
  }

  //: One Tab stop for the legend's toggles (audit 1029 G20): seven buttons were
  //: seven stops before the map. The arrows, Home and End walk them.
  //: Arrow-key roving, and the phone's one sideways row saying what lies behind its edge (L-graph-2137).
  function graphLegendWire(legend) {
    graphLegendRove(legend);
    edgeFadeWire(legend);
    gcLegendFoldWire(legend);
  }

  //: **One quiet row, the rest behind "N more"** (owner, 2026-12-22: a map of 12 categories stood under two full rows
  //: of key). What wraps past the first row is folded: out of sight, off the Tab order, counted on the button. The
  //: open key grows upward over the map and the row's own box keeps its size, so the map is not framed again for it.
  //: A phone's row does not wrap (it scrolls sideways), so nothing folds there.
  const gcLegendFold = {
    read() {
      const items = [...document.querySelectorAll("#graph-legend > *")];
      const tops = items.map((item) => item.offsetTop);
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
    },
  };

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

  function graphLegendRove(legend) {
    const items = [...(legend?.querySelectorAll(".legend-toggle") || [])];
    items.forEach((item, index) => (item.tabIndex = index ? -1 : 0));
    if (!legend || legend.dataset.roved) return;
    legend.dataset.roved = "1";
    legend.addEventListener("keydown", (event) => {
      const list = [...legend.querySelectorAll(".legend-toggle:not(.legend-folded)")];
      const at = list.indexOf(document.activeElement);
      const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[event.key];
      const to = event.key === "Home" ? 0 : event.key === "End" ? list.length - 1 : at + step;
      if (at < 0 || !list[to] || (step === undefined && event.key !== "Home" && event.key !== "End")) return;
      event.preventDefault();
      list.forEach((item) => (item.tabIndex = item === list[to] ? 0 : -1));
      list[to].focus();
    });
  }

  function graphRenderLegend(data, colourMode, colour, clusterColour, ruleColour = null, groups = [], s = gcTab) {
    const legend = document.getElementById("graph-legend");
    if (!legend) return;
    legend.replaceChildren();
    if (s.hiddenIds.size) {
      const hidden = document.createElement("button");
      hidden.className = "legend-item legend-toggle legend-off";
      hidden.title = "Show the hidden notes again"; hidden.setAttribute("aria-description", "Show the notes hidden from this map again");
      hidden.textContent = `${s.hiddenIds.size} hidden on this map. Show`;
      hidden.addEventListener("click", () => {
        s.hiddenIds.clear();
        renderGraph();
      });
      legend.appendChild(hidden);
    }
    // Groups lead the legend whatever the rule: they paint over it.
    groups.forEach((group, index) => {
      const off = Boolean(group.hiddenOnMap);
      const item = document.createElement("button");
      item.className = "legend-item legend-toggle legend-group";
      item.title = off ? `Show the notes matching “${group.query}” again` : `Hide the notes matching “${group.query}”`;
      item.classList.toggle("legend-off", off);
      item.setAttribute("aria-pressed", String(!off));
      const dot = document.createElement("span");
      dot.className = "legend-dot";
      dot.style.background = graphGroupColour(index);
      const count = [...graphGroupOf.values()].filter((i) => i === index).length;
      item.append(dot, document.createTextNode(`${group.query} (${count})`));
      item.addEventListener("click", () => {
        const next = graphGroups();
        if (next[index]) next[index].hiddenOnMap = !next[index].hiddenOnMap;
        graphSetGroups(next);
      });
      legend.appendChild(item);
    });
    if (ruleColour && !["category", "cluster", "topic"].includes(colourMode)) {
      for (const key of gcRuleDomain(colourMode, data)) {
        const token = `${colourMode}:${key}`, word = gcKeyName(colourMode, key);
        const off = graphHiddenKeys.has(token);
        const item = document.createElement("button");
        item.className = "legend-item legend-toggle";
        item.title = off ? `Show ${word} again` : `Hide ${word} from the map`;
        item.classList.toggle("legend-off", off);
        item.setAttribute("aria-pressed", String(!off));
        const dot = document.createElement("span");
        dot.className = "legend-dot";
        dot.style.background = ruleColour(key);
        item.append(dot, document.createTextNode(word));
        item.addEventListener("click", () => {
          if (graphHiddenKeys.has(token)) graphHiddenKeys.delete(token);
          else graphHiddenKeys.add(token);
          renderGraph();
        });
        legend.appendChild(item);
      }
      return;
    }
    const entry = (title, dotColour, text, onClick, off, mark = null) => {
      const item = document.createElement("button");
      item.className = "legend-item legend-toggle";
      item.title = title;
      if (off !== undefined) {
        item.classList.toggle("legend-off", off);
        item.setAttribute("aria-pressed", String(!off));
      }
      const dot = Object.assign(document.createElement("span"), { className: "legend-dot" });
      dot.style.background = dotColour;
      item.dataset.ink = dotColour; // read by the key's line and an exported picture: a category's row has a mark, no dot
      item.append(mark || dot, document.createTextNode(text));
      item.addEventListener("click", onClick);
      legend.appendChild(item);
      return item;
    };
    //: GRAPH_PLAN KG6: a topic is named by what its notes share more than the
    //: notebook does; its entry says those terms and finds its notes.
    if (colourMode === "topic" && graphStructure?.topics) {
      for (const topic of graphStructure.topics) {
        const item = entry(
          nounCount(topic.size, "note") + (topic.terms.length ? `: ${topic.terms.map((t) => `${t.term} (${t.notes})`).join(", ")}` : ""),
          clusterColour(String(topic.id)),
          `${topic.name} (${topic.size})`,
          () => {
            graphHighlightIds = new Set(topic.ids);
            applyGraphHighlight();
            gcShowTopic(topic, clusterColour(String(topic.id)));
          }
        );
        item.dataset.topic = topic.id;
      }
      const edits = graphStructure.topic_edits;
      if (edits && edits.merges + edits.removed) {
        const reset = entry("Merges and removals you made are laid over the found topics; this brings the automatic grouping back", GC.s.gcTokens.muted, "Reset topic edits", gcResetTopicEdits);
        reset.dataset.action = "reset-topics";
      }
      return;
    }
    gcHideTopic();
    if (colourMode === "cluster" && graphStructure) {
      graphStructure.clusters.forEach((cluster, position) => {
        entry(
          `${nounCount(cluster.size, "note")} linked or sharing a tag, around "${cluster.core.preview}"` +
            (cluster.categories.length ? ` · ${cluster.categories.join(", ")}` : ""),
          clusterColour(String(position)),
          `${cluster.core.preview} (${cluster.size})`,
          () => {
            graphHighlightIds = new Set(cluster.ids);
            applyGraphHighlight();
          }
        );
      });
      if (graphStructure.orphan_count) {
        entry(
          "Notes with no link, no reply and no shared tag",
          GC.s.gcTokens.muted,
          `Unconnected (${graphStructure.orphan_count})`,
          () => {
            graphHighlightIds = new Set(graphStructure.orphans.map((n) => n.id));
            applyGraphHighlight();
          }
        );
      }
      if (graphHiddenCategories.size) {
        // The category filters still apply in this mode, they just have no
        // controls. Saying so beats a map quietly missing notes.
        const note = document.createElement("span");
        note.className = "legend-item";
        note.textContent = `${graphHiddenCategories.size} category filter${
          graphHiddenCategories.size === 1 ? "" : "s"
        } still on: switch to “By category” to change them`;
        legend.appendChild(note);
      }
      return;
    }
    for (const category of data.categories) {
      const off = graphHiddenCategories.has(category);
      entry(
        off ? `Show ${category} again` : `Hide ${category} from the map`,
        colour(category),
        category,
        () => {
          if (graphHiddenCategories.has(category)) graphHiddenCategories.delete(category);
          else graphHiddenCategories.add(category);
          renderGraph();
        },
        off, categoryMark(category)
      );
    }
    //: **The one kind of node the legend never named.** INBOX 183, the owner:
    //: "idk what entities are". `data.categories` is built from the notes before
    //: the entity nodes are appended (`routes_graph.py`), so an entity has
    //: always been drawn in a colour with nothing in the legend to explain it:
    //: an extra dot in an extra colour, on a map of notes, with no word attached
    //: to it anywhere on the screen. This is the same sentence the Show
    //: section's '?' gives and the same one a hovered entity node gives, so the
    //: three cannot drift, and the entry filters like any other because an
    //: entity node carries "Entity" as its category.
    if (!data.categories.includes(GC.GC_ENTITY_CATEGORY) && data.nodes.some((n) => n.type === "entity")) {
      const off = graphHiddenCategories.has(GC.GC_ENTITY_CATEGORY);
      entry(
        GC.GC_ENTITY_HELP,
        colour(GC.GC_ENTITY_CATEGORY),
        `${GC.GC_ENTITY_CATEGORY} (${data.nodes.filter((n) => n.type === "entity").length})`,
        () => {
          if (off) graphHiddenCategories.delete(GC.GC_ENTITY_CATEGORY);
          else graphHiddenCategories.add(GC.GC_ENTITY_CATEGORY);
          renderGraph();
        },
        off
      );
    }
  }

  //: **What the two kinds of line mean, said on the map** (INBOX 412). Only
  //: while similarity lines are on it: with links alone there is one kind of
  //: line and nothing to tell apart. A fact, not a toggle, so a `span` like the
  //: cluster mode's filter note rather than a `.legend-toggle` button; the
  //: longer sentence is the Show section's '?', and this entry's `title`.
  function gcLegendEdgeKey(data, s = gcTab) {
    const legend = document.getElementById("graph-legend");
    //: Three channels and no more (INBOX 693, the owner: "should links
    //: visualise differently or have a different style based on distance,
    //: similarity, type of link etc??"): solid for a link, dashed for a
    //: suggestion by meaning; thickness and strength for how sure (a closer
    //: match, a reason deduced with more confidence, `gcDraw`); faint for a
    //: line between two category clusters. The key shows the ones this map has.
    const similar = (data?.edges || []).some((e) => e.kind === "similar");
    const category = new Map((data?.nodes || []).map((n) => [n.id, n.category || ""]));
    const id = (end) => (end && typeof end === "object" ? end.id : end);
    const cross =
      !graphLayoutIsComputed() &&
      (data?.edges || []).some((e) => e.kind !== "similar" && category.get(id(e.source)) !== category.get(id(e.target)));
    if (!legend || !data || !(similar || cross)) return;
    const key = document.createElement("span");
    key.className = "legend-item legend-edge-key";
    key.title = "What the lines mean";
    key.setAttribute("aria-description",
      "Solid lines are links, thicker where the app is surer of a reason it found. Dashed lines join each note to its closest matches in meaning: darker is closer. " +
      "Faint lines run between two categories. Point at a note to see the scores.");
    const swatch = (kind, word) => {
      const line = document.createElement("span");
      line.className = `legend-line legend-line-${kind}`;
      line.setAttribute("aria-hidden", "true");
      key.append(line, document.createTextNode(`${word} `)); // the space parts them for a screen reader
      return line;
    };
    //: A link with a reason is drawn in the accent (`GC_EDGE_REASONED`), a plain one in --muted: each is
    //: keyed when the map has it, so a map of both never leaves one colour unexplained.
    const links = (data.edges || []).filter((e) => e.kind === "link");
    const reasoned = links.filter((e) => e.reason).length;
    if (reasoned < links.length || !links.length) {
      //: A link inside a category wears its colour (`edge._tint`), so the key's line runs through three of the map's
      //: own: a grey one read as the line between categories, which is the grey one on the map.
      const inks = [...legend.querySelectorAll(".legend-toggle[data-ink]")].slice(0, 3).map((row) => row.dataset.ink).filter(Boolean);
      const line = swatch("link", "Link");
      if (inks.length > 1) line.style.borderImage = `linear-gradient(90deg, ${inks.map((ink, i) => `${ink} ${(100 * i) / inks.length}% ${(100 * (i + 1)) / inks.length}%`).join(", ")}) 1`;
    }
    if (reasoned) swatch("reasoned", "Link with a reason");
    if (similar) swatch("similar", "Similar");
    if (cross) swatch("cross", "Between categories");
    legend.appendChild(key);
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
    const key = document.createElement("span");
    key.className = "legend-item legend-edge-key legend-size-key";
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
    legend.appendChild(key);
  }

  //: The ring a favourite wears (`gcDrawRings`, --warn), keyed while the map has one: it was a colour the legend never named.
  function gcLegendRingKey(data) {
    const legend = document.getElementById("graph-legend");
    if (!legend || !data?.nodes?.some((n) => n.pinned && !n.isGroup)) return;
    const key = document.createElement("span");
    key.className = "legend-item legend-edge-key";
    const ring = document.createElement("span");
    ring.className = "legend-dot";
    ring.style.background = "none";
    ring.style.boxShadow = `inset 0 0 0 2px ${GC.s.gcTokens.warn}`;
    ring.setAttribute("aria-hidden", "true");
    key.append(ring, document.createTextNode("Favourite"));
    legend.appendChild(key);
  }

  //: A plain-language readout of what is on screen. The counts are facts about
  //: this notebook and stay on the line; the sentence explaining how a layout
  //: works is the same every time you read it, so it is the line's tooltip.
  function graphRenderStats(shown, colourMode, layoutKind, s = GC.s) {
    const line = document.getElementById("graph-stats");
    if (!line) return;
    //: Kept so the time slider can say it again for the notes it leaves in
    //: (L-graph-42).
    s.statsShown = shown;
    s.statsColour = colourMode;
    s.statsLayout = layoutKind;
    //: The notebook's own notes and lines as the filters leave them. A computed
    //: layout draws its own filing lines, which are not links (L-graph-41),
    //: and a tag or entity dot is not a note.
    const notes = shown.nodes.filter((n) => GC.gcIsNote(n) && GC.gcVisibleAtTime(n, s));
    const keep = new Set(notes.map((n) => n.id));
    const edges = shown.edges.filter((e) => keep.has(e.source) && keep.has(e.target));
    const counts = { link: 0, thread: 0, similar: 0, map: 0 };
    for (const edge of edges) counts[edge.kind] = (counts[edge.kind] || 0) + 1;
    const noteCount = notes.length;
    const parts = [nounCount(noteCount, "note")];
    if (counts.link) parts.push(nounCount(counts.link, "link"));
    if (counts.thread) parts.push(nounCount(counts.thread, "thread"));
    if (counts.similar)
      parts.push(nounCount(counts.similar, "similarity line"));
    if (counts.map) parts.push(`${counts.map} on a mind map`);
    const shape =
      colourMode === "cluster" && graphStructure
        ? `${graphStructure.clusters.length} cluster${
            graphStructure.clusters.length === 1 ? "" : "s"
          }` +
          (graphStructure.small_clusters
            ? ` + ${graphStructure.small_clusters} pair${
                graphStructure.small_clusters === 1 ? "" : "s"
              }`
            : "") +
          `, ${graphStructure.orphan_count} connected to nothing.`
        : layoutKind === "tree"
          ? "filed left to right on solid lines; a dashed line runs to a reply."
          : layoutKind === "radial"
            ? "categories around the centre; replies branch off the note they answer."
            : layoutKind === "arc"
              ? "one line, filed left to right; arcs below show what answers what."
              : layoutKind === "treemap"
                ? "each category's area in proportion to its links."
                : layoutKind === "tessellation"
                  ? "every note a cell, bigger and deeper for more links, named when the name fits; categories are the framed regions."
                  : layoutKind === "map"
                    ? "placed by meaning: notes about the same thing sit together."
                    : (window.gcLayouts?.[layoutKind]?.line(s) ?? "");
    //: Notes with nothing joined to them draw as loose dots with no word on
    //: why (dog3-1026 row 17): say so, and say how to join two.
    const unlinked = noteCount > 0 && !edges.some((edge) => edge.kind === "link" || edge.kind === "thread");
    if (unlinked) parts.push("no links yet");
    const lead = document.createElement("strong");
    lead.textContent = parts[0];
    line.replaceChildren(lead, ...parts.slice(1).map((part) => ` · ${part}`));
    line.title = unlinked
      ? "No links yet: select two, press Link"
      : shape;
    graphSyncLayoutChip(layoutKind);
  }

  //: The stats line again after a filter the render did not run for (the time slider).
  function graphRestat(s = GC.s) {
    if (s.statsShown) graphRenderStats(s.statsShown, s.statsColour, s.statsLayout, s);
  }

  //: **The map says which layout it is in when it is not Force.** A saved Tree
  //: or Arc is static by design (no drag, no settling), which read as a broken
  //: graph to someone who had forgotten choosing it. The dock's chip names it
  //: and opens the Layout choice (the gear's panel, or the phone's sheet).
  function graphSyncLayoutChip(layoutKind) {
    const chip = document.getElementById("graph-layout-chip");
    if (!chip) return;
    const named = layoutKind && layoutKind !== "force";
    chip.classList.toggle("hidden", !named);
    if (named) setLabel(chip, `ph:tree-structure ${layoutKind[0].toUpperCase()}${layoutKind.slice(1)} layout`);
    if (chip._wired) return;
    chip._wired = true;
    chip.addEventListener("click", (event) => {
      event.stopPropagation();
      if (window.matchMedia(PHONE_TABS).matches) {
        if (!graphSheetClose) openGraphControlsSheet(chip);
      } else {
        setGraphOptionsOpen(true);
      }
      //: A timeout, not a frame: the wake-source ratchet counts frame loops, and
      //: this runs once after the panel or sheet is in place.
      setTimeout(() => focusSelect(document.getElementById("graph-layout")), 0);
    });
  }

  //: The time slider's bounds, recomputed every render. They used to be computed
  //: once behind a flag that never reset, so any note created after the first
  //: render sat beyond the slider's own "all time" end and stayed permanently
  //: hidden once the filter had run. The guard below keeps what the user was
  //: actually doing with it: parked at the end, or deliberately looking at an
  //: earlier cut-off.
  function graphSyncTimeSlider(data, apply) {
    const slider = document.getElementById("graph-time-slider");
    const label = document.getElementById("graph-time-label");
    if (!slider || !data.nodes.length) return;
    const stamps = data.nodes
      .map((n) => new Date(n.created_at || Date.now()).getTime())
      .filter(Number.isFinite);
    const min = stamps.length ? Math.min(...stamps) : Date.now();
    const max = stamps.length ? Math.max(...stamps) : Date.now();
    const previousMax = Number(slider.max);
    const wasAtEnd = !slider.dataset.graphInit || Number(slider.value) >= previousMax;
    slider.min = min;
    slider.max = max;
    slider.step = (max - min) / 100 || 1;
    slider.value = wasAtEnd ? max : Math.min(Number(slider.value), max);
    slider.dataset.graphInit = "1";
    //: Play had nothing to sweep when every note shares one date, and a press
    //: did nothing at all (gaudit 2026-11-12): it says so instead.
    const play = document.getElementById("graph-time-play");
    if (play) {
      play.disabled = !(max > min);
      if (play.disabled) { play.title = "Nothing to play: all dates the same"; play.setAttribute("aria-description", "Every note has the same date, so there is nothing to play through"); }
      else if (play.getAttribute("aria-pressed") !== "true") play.title = "Play through time";
    }
    const say = (value) => {
      if (!label) return;
      label.textContent =
        value >= max ? "All time" : `Up to ${new Date(value).toLocaleDateString()}`;
      //: The slider's value is milliseconds since 1970: its spoken value is the date.
      slider.setAttribute("aria-valuetext", label.textContent);
    };
    const set = (value) => {
      say(value);
      // `null` rather than the maximum when the slider is at its end: "no filter"
      // and "a cut-off that happens to be the newest note" are the same picture
      // but not the same state, and the debug surface reports which.
      apply(value >= max ? null : value);
    };
    slider.oninput = (event) => set(Number(event.target.value));
    say(Number(slider.value));
    set(Number(slider.value));
    GC.graphWireTimePlay(slider, set);
  }

  //: **A Show switch that had nothing to add says so** (L-graph-45): Similarity,
  //: Entities, Documents, Boards, Attachments and Unwritten links drew the same
  //: map and said nothing, which reads as a broken switch. Only a person's own
  //: click is judged; a saved view restoring the switches is not.
  const GRAPH_SHOW_NONE = {
    "graph-similarity": "No similarity lines yet: they need the meaning index.",
    "graph-entities": "No people or things found in your notes yet.",
    "graph-documents": "No documents are linked to a note yet.",
    "graph-maps": "No boards are linked to a note yet.",
    "graph-attachments": "No files or pictures are on your notes yet.",
    "graph-unresolved": "Every [[link]] already has a note.",
  };

  async function graphShowSwitched(event) {
    const box = event.currentTarget;
    const shown = () => `${gcTab.nodes.length}:${gcTab.edges.length}`;
    const before = shown();
    await renderGraph();
    if (event.isTrusted && box.checked && GRAPH_SHOW_NONE[box.id] && before === shown()) toast(GRAPH_SHOW_NONE[box.id], "info");
  }

  //: **Skins** (L-graph-117, 118; GRAPH_PLAN decision 4.5): Plain, Night sky (notes as stars, sized by how often
  //: each is opened) or Sea chart (ink on parchment). A skin sets the canvas tokens on the box (05-sidebars-themes.css),
  //: read as a theme change is; on the root, so the side pane's map wears it too. Night sky sets Size to Views once.
  function graphApplySkin() {
    const skin = $("graph-skin")?.value;
    if (skin === "sky" || skin === "sea") document.documentElement.dataset.graphSkin = skin;
    else delete document.documentElement.dataset.graphSkin;
    GC.gcThemeChanged();
  }
  //: A star's core is its colour two thirds toward white; a sea chart's mark its colour a third toward the ink.
  function gcSkinColour(colour, skin) {
    const rgb = skin ? GC.gcHexToRgb(colour) : null;
    if (!rgb) return colour;
    const ink = skin === "sea" ? GC.gcHexToRgb(GC.s.gcTokens.ink) || [63, 44, 23] : [255, 255, 255];
    const share = skin === "sea" ? 0.33 : 0.66;
    return `#${rgb.map((v, i) => Math.round(v + (ink[i] - v) * share).toString(16).padStart(2, "0")).join("")}`;
  }
  (() => {
    const skin = $("graph-skin");
    if (!skin) return;
    skin.value = ["sky", "sea"].includes(prefs.get("graph-skin", null)) ? prefs.get("graph-skin", null) : "plain";
    graphApplySkin();
    skin.addEventListener("change", () => {
      prefs.set("graph-skin", skin.value);
      const size = $("graph-size");
      if (skin.value === "sky" && size && !graphLate.applying && size.value !== "views") {
        size.value = "views";
        size.dispatchEvent(new Event("change", { bubbles: true }));
      }
      graphApplySkin();
    });
  })();

  Object.assign(GC, { gcSitsTogether, gcLegendEdgeKey, gcLegendRingKey, gcLegendSizeKey, gcLinkKindHidden, gcRenderFilterChips, gcRuleKey, gcRuleScale, gcSkinColour, graphLegendRove, graphLegendWire, graphRenderLegend, graphRenderStats, graphRestat, graphShowSwitched, graphSyncTimeSlider });
})();
