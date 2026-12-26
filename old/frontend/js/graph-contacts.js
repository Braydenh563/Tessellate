// Tessellate: the contacts web (the owner: "what if I could see a web and how each contact is connected in
// different ways using the graph?"). No second engine: while the map's "What is mapped" choice reads Contacts,
// the graph asks `/graph/contacts` (people, and a line for each way two are linked, with the reason in words) and
// draws it with the same canvas, camera, search, key and card. This file is what differs about people.

(() => {
  const OFF_KEY = "graph-contact-ways-off";
  let on = false;
  let parked = []; // the other map's legend categories while this one is up
  let ways = []; // the ways the last answer holds: {way, label, people, slot}

  const byId = (id) => document.getElementById(id);
  const group = () => byId("graph-people-group")?.value || "";

  function offWays() {
    try {
      return new Set(JSON.parse(prefs.get(OFF_KEY, "[]")));
    } catch {
      return new Set();
    }
  }

  const colourOfWay = (way) => graphGroupColour(ways.find((w) => w.way === way)?.slot ?? 0);
  const contactsIn = (nodes) => nodes.filter((n) => n.type === "contact").length;

  //: Swap the map between notes and people. A legend's hidden categories belong to the map they were hidden on.
  function choose(value) {
    if (value === on) return false;
    on = value;
    const kept = [...graphHiddenCategories];
    graphHiddenCategories.clear();
    parked.forEach((name) => graphHiddenCategories.add(name));
    parked = kept;
    graphFocusModeId = null;
    graphHighlightIds = null;
    graphAutoFitDone = false;
    gcTab.userZoomed = false;
    byId("tab-graph")?.classList.toggle("graph-people", on);
    if (byId("graph-of")) byId("graph-of").value = on ? "contacts" : "notes";
    const search = byId("graph-search");
    if (search) search.placeholder = on ? "Highlight people" : "Highlight notes";
    return true;
  }

  function set(value) {
    if (choose(value)) renderGraph();
  }

  //: The lines the key has switched off.
  const hidden = (edge) => edge.kind === "contact" && offWays().has(edge.way);

  //: What was read, coloured: each line by its way, a shared trait's hub by the way it stands for.
  function prepare(data) {
    if (!on) return;
    ways = data.ways || [];
    for (const edge of data.edges) edge.colour = colourOfWay(edge.way);
  }

  const nodeColour = (node) => (node.type === "trait" ? colourOfWay(node.way) : null);

  //: After the filters: a hub with no line left goes, and two people linked several ways get a lane each, so the
  //: lines lie side by side and each can be pointed at. `also` is what else links the same two.
  function arrange(nodes, edges) {
    if (!on) return nodes;
    const pairs = new Map();
    for (const edge of edges) {
      const key = `${edge.source}|${edge.target}`;
      if (!pairs.has(key)) pairs.set(key, []);
      pairs.get(key).push(edge);
    }
    for (const lines of pairs.values()) {
      lines.forEach((edge, i) => {
        //: Never exactly 0 or 1, which would read as "no lane" (`gcBowPoint`).
        edge.lane = lines.length > 1 ? (i - (lines.length - 1) / 2) * 1.6 || 0.01 : 0;
        edge.also = lines.filter((other) => other !== edge).map((other) => other.why);
      });
    }
    const ends = new Set(edges.flatMap((e) => [e.source, e.target]));
    return nodes.filter((n) => n.type !== "trait" || ends.has(n.id));
  }

  //: The key's own entries: one for each way, its line's colour and how many people it joins. True when that is
  //: the whole key (with no grouping there is no category entry to add).
  function legend(into, fill) {
    if (!on) return false;
    const off = offWays();
    for (const { way, label, people } of ways) {
      const item = document.createElement("button");
      item.type = "button";
      item.className = "legend-item legend-toggle legend-way";
      const hiddenNow = off.has(way);
      item.classList.toggle("legend-off", hiddenNow);
      item.setAttribute("aria-pressed", String(!hiddenNow));
      item.title = `${hiddenNow ? "Show" : "Hide"} these lines`;
      item.dataset.way = way;
      const mark = document.createElement("span");
      mark.className = "legend-line legend-line-people";
      mark.style.borderTopColor = colourOfWay(way);
      fill(item, colourOfWay(way), label, people, true, mark);
      item.addEventListener("click", () => {
        const next = offWays();
        if (!next.delete(way)) next.add(way);
        prefs.set(OFF_KEY, JSON.stringify([...next]));
        renderGraph();
      });
      into.appendChild(item);
    }
    return !group();
  }

  const stats = (shown) => `${nounCount(contactsIn(shown.nodes), "person", "people")}, ${nounCount(shown.edges.length, "connection")}`;

  //: The hover card's words for a person or a hub.
  function card(node, facts) {
    //: What people are grouped by (a company, a tag), carried where a note carries its category.
    const { category: groupedAs } = node;
    facts.sub = node.type === "trait" ? "Shared by these people" : groupedAs === "People" ? "Contact" : groupedAs;
    facts.note = node.type === "trait" ? node.about : "";
    if (node.type === "contact") {
      facts.facts.push(["Connections", node._links ? String(node._links) : "None"]);
      facts.tags = (node.tags || []).slice(0, 6);
    }
    return facts;
  }

  //: A press: a person's page, or a hub's people lit.
  function open(node, s) {
    if (node.type === "contact") {
      openContact(node.contact_id);
      return;
    }
    graphHighlightIds = new Set([node.id, ...(s.adj.get(node.id)?.keys() || [])]);
    applyGraphHighlight();
  }

  //: Opens the map on the contacts web; with a contact, on that person and whoever they are joined to.
  async function show(contactId = null) {
    const changed = choose(true);
    const here = !byId("tab-graph")?.classList.contains("hidden");
    switchTab("graph");
    if (changed && here) renderGraph();
    if (contactId == null) return;
    const id = `contact:${contactId}`;
    const deadline = Date.now() + 4000;
    let node = null;
    while (Date.now() < deadline) {
      node = graphNodeById(id);
      if (node && Number.isFinite(node.x)) break;
      await new Promise((resolve) => setTimeout(resolve, 100));
    }
    if (!node || !Number.isFinite(node.x)) {
      toast("That person is not on the map right now: a filter may be hiding them.", "info");
      return;
    }
    graphHighlightIds = new Set([id, ...(gcTab.adj.get(id)?.keys() || [])]);
    applyGraphHighlight();
    focusGraphNode(node);
    graphGlide(graphSvg, graphZoom, "translateTo", [node.x, node.y], 400);
  }

  byId("graph-of")?.addEventListener("change", (event) => set(event.target.value === "contacts"));
  byId("graph-people-group")?.addEventListener("change", () => {
    graphHiddenCategories.clear();
    graphAutoFitDone = false;
    renderGraph();
  });
  byId("graph-empty-contact")?.addEventListener("click", () => openContactEditor());

  window.graphPeople = {
    get on() {
      return on;
    },
    get grouped() {
      return Boolean(group());
    },
    endpoint: () => `/graph/contacts?group=${encodeURIComponent(group())}`,
    set,
    show,
    hidden,
    prepare,
    nodeColour,
    arrange,
    legend,
    stats,
    card,
    open,
  };
})();
