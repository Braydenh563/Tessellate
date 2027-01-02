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
    return window.graphPeople?.hidden(edge) || (edge.kind === "link" && graphHiddenLinkKinds.has(edge.link_type || "untyped"));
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
          const pair = `${key}: ${wikiLinks.name(value)}`;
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
  //: Arrow-key roving, and the one row that folds behind "N more" (graph-canvas-key.js).
  function graphLegendWire(legend) {
    graphLegendRove(legend);
    edgeFadeWire(legend);
    GC.gcLegendFoldWire(legend);
  }

  const gcLegendWord = (item) => item.querySelector(".legend-name")?.textContent;

  function graphLegendRove(legend) {
    const items = [...(legend?.querySelectorAll(".legend-toggle") || [])];
    //: A press on an entry draws the key again: the keyboard stays on the entry it pressed, not back at the page's start.
    const held = items.find((item) => gcLegendWord(item) === legend.dataset.held) || null;
    items.forEach((item) => (item.tabIndex = item === (held || items[0]) ? 0 : -1));
    if (held && document.activeElement === document.body) held.focus({ preventScroll: true });
    if (legend) delete legend.dataset.held;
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

  //: One entry's dot, name and how many notes it stands for. The one-row key keeps the counts it always said
  //: (a topic's, a group's); the open key has room for a category's too (graph-lazy.css).
  function gcLegendFill(item, dotColour, name, count, said = true, mark = null) {
    const told = count === undefined && /^(.+) \((\d+)\)$/.exec(name); // a cluster's "Name (17)": the number stands in the counts' column
    if (told) [, name, count] = told;
    const span = (className, text = "") => Object.assign(document.createElement("span"), { className, textContent: text });
    const dot = span("legend-dot");
    dot.style.background = dotColour;
    item.dataset.ink = dotColour; // read by the key's line and an exported picture: a category's row has a mark, no dot
    item.append(mark || dot, span("legend-name", name));
    if (count !== undefined) item.append(" ", span(`legend-count${said ? " is-said" : ""}`, String(count)));
  }

  //: How many notes each value of the rule holds.
  function gcLegendCounts(data, colourMode) {
    const counts = new Map();
    for (const n of data.nodes) if (!n.isGroup) counts.set(gcRuleKey(colourMode, n), (counts.get(gcRuleKey(colourMode, n)) || 0) + 1);
    return counts;
  }

  //: One entry for each value of a rule that is not a category's or a group's, pressed to hide or show its notes.
  function gcLegendRule(legend, data, colourMode, ruleColour, counts) {
    for (const key of gcRuleDomain(colourMode, data)) {
      const token = `${colourMode}:${key}`, word = gcKeyName(colourMode, key);
      const off = graphHiddenKeys.has(token);
      const item = document.createElement("button");
      item.className = "legend-item legend-toggle";
      item.title = off ? `Show ${word} again` : `Hide ${word} from the map`;
      item.classList.toggle("legend-off", off);
      item.setAttribute("aria-pressed", String(!off));
      gcLegendFill(item, ruleColour(key), word, counts.get(key) || 0, false);
      item.addEventListener("click", () => {
        if (graphHiddenKeys.has(token)) graphHiddenKeys.delete(token);
        else graphHiddenKeys.add(token);
        renderGraph();
      });
      legend.appendChild(item);
    }
  }

  //: Only these categories left on the map (a Matrix's square, pressed); the key leads with the way back. False for none.
  function gcShowOnly(kept) {
    if (!kept) return false;
    gcTab.shownOnly = { pair: kept.pair, was: [...graphHiddenCategories] };
    for (const { category } of gcTab.nodes) if (!kept.has(category)) graphHiddenCategories.add(category);
    gcTab.tree?.unpoint?.();
    renderGraph();
    announce(`Showing only ${[...kept].map((name) => name || "Unfiled").join(" and ")}. Escape, or Show all in the key, brings the rest back.`);
    return true;
  }

  //: Out of that square again (Escape, the browser's Back): the categories shown before it. False when nothing was opened.
  function gcShowBack() {
    const from = gcTab.shownOnly;
    gcTab.shownOnly = null;
    if (!from || !graphHiddenCategories.size) return false;
    graphHiddenCategories.clear();
    from.was.forEach((name) => graphHiddenCategories.add(name));
    renderGraph();
    announce("Every category that was shown is back.");
    return true;
  }

  //: What leads the key whatever the rule: the way back for hidden notes, then the reader's own groups.
  function gcLegendLead(legend, groups, s) {
    const back = (held, text, title) => {
      if (!held.size) return;
      const button = Object.assign(document.createElement("button"), { className: "legend-item legend-toggle legend-back", title, textContent: text });
      button.addEventListener("click", () => {
        held.clear();
        if (held === graphHiddenCategories) gcTab.shownOnly = null;
        renderGraph();
      });
      legend.appendChild(button);
    };
    back(s.hiddenIds, `${s.hiddenIds.size} hidden on this map. Show`, "Show the notes hidden from this map again");
    back(graphHiddenCategories, `${nounCount(graphHiddenCategories.size, "category", "categories")} hidden. Show all`, "Show every category on the map again");
    // Groups lead the legend whatever the rule: they paint over it.
    groups.forEach((group, index) => {
      const off = Boolean(group.hiddenOnMap);
      const item = document.createElement("button");
      item.className = "legend-item legend-toggle legend-group";
      item.title = off ? `Show the notes matching “${group.query}” again` : `Hide the notes matching “${group.query}”`;
      item.classList.toggle("legend-off", off);
      item.setAttribute("aria-pressed", String(!off));
      gcLegendFill(item, graphGroupColour(index), group.query, [...graphGroupOf.values()].filter((i) => i === index).length);
      item.addEventListener("click", () => {
        const next = graphGroups();
        if (next[index]) next[index].hiddenOnMap = !next[index].hiddenOnMap;
        graphSetGroups(next);
      });
      legend.appendChild(item);
    });
  }

  //: A company or tag the people are grouped by has no category's mark.
  const gcCategoryMark = (category) => (window.graphPeople?.on ? null : categoryMark(category));

  function graphRenderLegend(data, colourMode, colour, clusterColour, ruleColour = null, groups = [], s = gcTab) {
    const legend = document.getElementById("graph-legend");
    if (!legend) return;
    if (legend.contains(document.activeElement)) legend.dataset.held = gcLegendWord(document.activeElement) || "";
    legend.replaceChildren();
    gcLegendLead(legend, groups, s);
    if (window.graphPeople?.legend(legend, gcLegendFill)) return;
    const counts = gcLegendCounts(data, colourMode);
    if (ruleColour && !["category", "cluster", "topic"].includes(colourMode)) {
      gcLegendRule(legend, data, colourMode, ruleColour, counts);
      return;
    }
    const entry = (title, dotColour, text, onClick, off, count, said, mark = null) => {
      const item = document.createElement("button");
      item.className = "legend-item legend-toggle";
      item.title = title;
      if (off !== undefined) {
        item.classList.toggle("legend-off", off);
        item.setAttribute("aria-pressed", String(!off));
      }
      gcLegendFill(item, dotColour, text, count, said, mark);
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
          `${nounCount(cluster.size, "note")} linked or sharing a tag, around “${cluster.core.preview}”` +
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
      return;
    }
    //: The categories on the map first: with ten hidden, the two that are not were past the fold.
    const isOff = (category) => graphHiddenCategories.has(category);
    for (const category of [...data.categories].sort((a, b) => isOff(a) - isOff(b))) {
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
        off,
        counts.get(category) || 0,
        false,
        gcCategoryMark(category)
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
    if (window.graphPeople?.on) {
      line.textContent = graphPeople.stats(shown);
      return;
    }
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
        ? nounCount(graphStructure.clusters.length, "cluster") +
          (graphStructure.small_clusters ? ` + ${nounCount(graphStructure.small_clusters, "pair")}` : "") +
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
  }

  //: The stats line again after a filter the render did not run for (the time slider).
  function graphRestat(s = GC.s) {
    if (s.statsShown) graphRenderStats(s.statsShown, s.statsColour, s.statsLayout, s);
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
    "graph-similarity": "No similarity lines yet: they need search by meaning.",
    "graph-entities": "No people or things found in your notes yet.",
    "graph-documents": "No documents are linked to a note yet.",
    "graph-maps": "No boards are linked to a note yet.",
    "graph-attachments": "No files or pictures are on your notes yet.",
    "graph-goals": "No goals point to anything on the map yet.",
    "graph-reminders": "No reminders are joined to anything on the map yet.",
    "graph-bookmarks": "No bookmarks are joined to anything on the map yet.",
    "graph-recordings": "No recordings are joined to anything on the map yet.",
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
    const rgb = skin ? hexRgb(colour) : null;
    if (!rgb) return colour;
    const ink = skin === "sea" ? hexRgb(GC.s.gcTokens.ink) || [63, 44, 23] : [255, 255, 255];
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

  Object.assign(GC, { gcShowBack, gcShowOnly, gcSitsTogether, gcLinkKindHidden, gcRenderFilterChips, gcRuleKey, gcRuleScale, gcSkinColour, graphLegendRove, graphLegendWire, graphRenderLegend, graphRenderStats, graphRestat, graphShowSwitched, graphSyncTimeSlider });
})();
