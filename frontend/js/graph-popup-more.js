// graph-popup-more.js: popup placement, drag, topic, props and actions.
// Split out of graph.js (L-world-class-914): plain top-level functions in the shared global scope, called at run time only; nothing here runs at load.

function placeGraphPopup() {
  const popup = $("graph-popup");
  watchGraphPopupSize(popup, placeGraphPopup);
  if (!graphPopupAnchor || popup.classList.contains("hidden")) return;
  //: **Not while its edge is being dragged** (INBOX 1630, "the bottom spazams
  //: as I resize"): the size is the pointer's alone for that gesture. Placing
  //: it too rewrote the cap and the follow spot on every resize frame, and the
  //: two disagreed. Once let go, a panel the person sized stays where it is.
  if (popup.classList.contains("panel-moving")) {
    graphLate.sizing = true;
    return;
  }
  if (graphLate.sizing) {
    graphLate.sizing = false;
    graphLate.popupDragged = true;
  }
  const { box, room, floor } = graphPanelRoom();
  //: **On a phone the panel is a sheet, and JS has to be the one to say so**
  //: (GRAPH_PLAN Phase 6). The position is inline `left`/`top` written here,
  //: which no stylesheet rule can override without `!important`, so a media
  //: query alone could style the sheet and never place it. The band is the
  //: app's own 600px one, spelled the same way as in the stylesheet.
  if (window.matchMedia("(max-width: 599.98px)").matches) {
    popup.classList.add("graph-popup-sheet");
    // A peek (45% of the map) until the grow button opens it to three quarters (L-graph-1810: 55 to 61% of the screen on open).
    const grow = $("graph-popup-grow"), full = graphLate.sheetFull;
    grow.setAttribute("aria-expanded", String(full));
    grow.title = full ? "Show less" : "Show more";
    grow.setAttribute("aria-label", grow.title);
    grow.firstElementChild.className = `ph ph-caret-${full ? "down" : "up"}`;
    popup.style.maxHeight = `${Math.max(160, Math.round(room * (full ? 0.75 : 0.45)))}px`;
    popup.style.left = "0px";
    const sheet = popup.getBoundingClientRect();
    popup.style.top = `${Math.max(0, Math.round(room - sheet.height))}px`;
    return;
  }
  popup.classList.remove("graph-popup-sheet");
  // Never taller than the room it has, beyond that its body scrolls inside
  // it and the action dock stays pinned at its foot (the CSS's sticky row).
  const body = popup.querySelector(".graph-popup-body");
  popup.style.maxHeight = `${graphPopupCap(room, graphLate.popupDragged, popup.offsetHeight + body.scrollHeight - body.clientHeight)}px`;
  //: Its own size, not its growing box (`ui-grow`): see placeGraphNewNote.
  const size = { width: popup.offsetWidth, height: popup.offsetHeight };
  const maxLeft = Math.max(8, box.width - size.width - 8);
  const maxTop = Math.max(floor + 8, room - size.height - 8);
  let spot = null;
  if (graphLate.popupDragged) {
    //: Where the person put it: only kept inside the map when the map or
    //: the popup changes size.
    spot = { left: parseFloat(popup.style.left) || 8, top: parseFloat(popup.style.top) || 8 };
    spot.left = Math.min(Math.max(spot.left, 0), Math.max(0, box.width - size.width));
    spot.top = Math.min(Math.max(spot.top, floor), Math.max(floor, room - size.height));
  } else {
    spot = graphPopupFollowSpot(box, room, size, floor);
  }
  if (!spot) {
    spot = {
      left: Math.min(Math.max(graphPopupAnchor.x - box.left + 12, 8), maxLeft),
      top: Math.min(Math.max(graphPopupAnchor.y - box.top + 12, floor + 8), maxTop),
    };
  }
  const left = `${Math.round(spot.left)}px`;
  const top = `${Math.round(spot.top)}px`;
  if (popup.style.left !== left) popup.style.left = left;
  if (popup.style.top !== top) popup.style.top = top;
}

//: **An undragged popup stands beside its own node** (INBOX 1413), on the
//: right, else the left, else under or over it, so it never covers the node it
//: is about; it follows the node as the map pans, zooms and settles
//: (`gcDraw` calls `placeGraphPopup` once a frame, so it costs nothing when
//: nothing moves) and is hidden (not closed) while the node is out of view.
function graphPopupFollowSpot(box, room, size, floor = 0) {
  const popup = $("graph-popup");
  const s = typeof gcTab !== "undefined" ? gcTab : null;
  const node = s && s.byId && graphPopupId != null ? s.byId.get(graphPopupId) : null;
  if (!node || !Number.isFinite(node.x) || !s.canvas || s.size !== "full") return null;
  const c = s.canvas.getBoundingClientRect();
  const t = s.transform;
  const sx = c.left - box.left + node.x * t.k + t.x;
  const sy = c.top - box.top + node.y * t.k + t.y;
  const r = Math.max(4, (node.r || 6) * t.k);
  const gone = sx < 0 || sy < 0 || sx > box.width || sy > room;
  popup.classList.toggle("graph-popup-away", gone);
  const gap = 12;
  const w = size.width;
  const h = size.height;
  const clampX = (v) => Math.min(Math.max(v, 8), Math.max(8, box.width - w - 8));
  const clampY = (v) => Math.min(Math.max(v, floor + 8), Math.max(floor + 8, room - h - 8));
  const tries = [
    [sx + r + gap, sy - 20],
    [sx - r - gap - w, sy - 20],
    [sx - w / 2, sy + r + gap],
    [sx - w / 2, sy - r - gap - h],
  ];
  const clear = (x, y) => x + w < sx - r || x > sx + r || y + h < sy - r || y > sy + r;
  //: The floating chrome that stays put (minimap, zoom strip, legend) is kept clear too: a card
  //: on the right edge sat over the zoom buttons (graph gsweep, 2250 px2 at 1440x900).
  const chrome = ["graph-minimap", "graph-zoom", "graph-legend"].map((id) => $(id)).filter((el) => el && el.offsetParent !== null)
    .map((el) => el.getBoundingClientRect()).filter((q) => q.width > 0 && q.height > 0)
    .map((q) => ({ l: q.left - box.left, t: q.top - box.top, r: q.right - box.left, b: q.bottom - box.top }));
  const free = (x, y) => chrome.every((q) => x + w <= q.l || x >= q.r || y + h <= q.t || y >= q.b);
  //: A layout that stands its notes in rows with their names (Timeline, Arc, Subway): the card takes the
  //: side that covers the fewest of them, so a row's last notes stay in sight (owner, 2026-12-22).
  if (s.tree?.rowNames) {
    const ox = c.left - box.left + t.x, oy = c.top - box.top + t.y;
    const hides = (x, y) => {
      const l = (x - ox) / t.k, tp = (y - oy) / t.k, rt = (x + w - ox) / t.k, b = (y + h - oy) / t.k;
      const under = (q) => q.right > l && q.left < rt && q.bottom > tp && q.top < b;
      return s.nodes.filter((n) => n.x > l && n.x < rt && n.y > tp && n.y < b).length + (s.labelBoxes || []).filter(under).length;
    };
    const cost = new Map(tries.map((at) => {
      const x = clampX(at[0]), y = clampY(at[1]);
      return [at, hides(x, y) + (clear(x, y) ? 0 : 1e6) + (free(x, y) ? 0 : 1e3)];
    }));
    tries.sort((a, b) => cost.get(a) - cost.get(b));
    return { left: clampX(tries[0][0]), top: clampY(tries[0][1]) };
  }
  let best = null;
  let clearOnly = null;
  for (const [x, y] of tries) {
    const spot = { left: clampX(x), top: clampY(y) };
    if (clear(spot.left, spot.top)) {
      if (free(spot.left, spot.top)) return spot;
      clearOnly = clearOnly || spot;
    }
    best = best || spot;
  }
  return clearOnly || best;
}

//: The head drags the popup (pointer and touch); the buttons and fields keep
//: their own clicks. Once moved it stays put, inside the map, until closed.
function graphPopupDragStart(ev) {
  const popup = $("graph-popup");
  graphLate.popupTravelled = false;
  if (ev.button > 0 || ev.target.closest("button, input, textarea, a")) return;
  if (popup.classList.contains("graph-popup-sheet")) return;
  const at = popup.getBoundingClientRect();
  graphLate.popupDrag = { id: ev.pointerId, dx: ev.clientX - at.left, dy: ev.clientY - at.top };
  try { ev.currentTarget.setPointerCapture(ev.pointerId); } catch (e) { /* synthetic events */ }
  popup.classList.add("graph-popup-dragging");
  ev.preventDefault();
}

function graphPopupDragMove(ev) {
  const d = graphLate.popupDrag;
  if (!d || d.id !== ev.pointerId) return;
  const popup = $("graph-popup");
  const { box, room, floor } = graphPanelRoom();
  const size = popup.getBoundingClientRect();
  const left = Math.min(Math.max(ev.clientX - d.dx - box.left, 0), Math.max(0, box.width - size.width));
  const top = Math.min(Math.max(ev.clientY - d.dy - box.top, floor), Math.max(floor, room - size.height));
  graphLate.popupTravelled = true;
  graphLate.popupDragged = true;
  popup.classList.remove("graph-popup-away");
  popup.style.left = `${Math.round(left)}px`;
  popup.style.top = `${Math.round(top)}px`;
}

function graphPopupDragEnd(ev) {
  const d = graphLate.popupDrag;
  if (!d || d.id !== ev.pointerId) return;
  graphLate.popupDrag = null;
  $("graph-popup").classList.remove("graph-popup-dragging");
}

{
  const head = document.querySelector("#graph-popup .graph-popup-head");
  if (head) {
    head.addEventListener("pointerdown", graphPopupDragStart);
    head.addEventListener("pointermove", graphPopupDragMove);
    head.addEventListener("pointerup", graphPopupDragEnd);
    head.addEventListener("pointercancel", graphPopupDragEnd);
  }
}

//: The facts about a note, as **one muted line**.
//:
//: This was five chips plus up to six tag chips, every one the same weight,
//: so the panel opened with eleven equal marks above the note it was about.
//: Reported with a screenshot, INBOX 59.
//:
//: Category and confidence moved into the header where identity belongs; the
//: tags were already in the tags field, spelled a second way. What is left is
//: facts of one rank, joined by `·` on that same line of the head.
//: A note (or a document's node) found and framed on the map: the half of
//: `showNoteInGraph` (note-cards.js) that runs once the bundle is here.
async function graphShowNote(id, { document: isDocument = false, maps = false } = {}) {
  window.graphPeople?.set(false);
  if (isDocument || maps) {
    const box = isDocument ? $("graph-documents") : $("graph-maps");
    if (box && !box.checked) {
      box.checked = true;
      box.dispatchEvent(new Event("change", { bubbles: true }));
    }
  }
  const nodeId = isDocument ? `document:${id}` : id;
  const deadline = Date.now() + 4000;
  let node = null;
  while (Date.now() < deadline) {
    node = graphNodeById(nodeId);
    if (node && Number.isFinite(node.x)) break;
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  if (!node || !Number.isFinite(node.x)) {
    toast(`That ${isDocument ? "document" : "note"} is not on the graph right now: a filter or the view may be hiding it.`, "info");
    return;
  }
  focusGraphNode(node);
  if (typeof graphSvg !== "undefined" && graphSvg && typeof graphZoom !== "undefined" && graphZoom) {
    graphGlide(graphSvg, graphZoom, "translateTo", [node.x, node.y], 400);
  }
}

//: **A note's topic, in its panel** (the owner, 2026-10-10: "I still cant
//: edit topics in the graph or anywhere else"). One quiet row under the tags:
//: the name opens the topic on the map; the pencil renames it in place
//: (`gcRenameTopicInline`). A topic named for one of the note's tags has no
//: row: the same word stood twice, one line apart (owner, 2026-12-22). Read
//: from the map's own topics under the Topic colour rule, else asked for
//: (`/graph/topics/of`, which a rename keeps current).
async function renderGraphPopupTopic(entry) {
  const box = $("graph-popup-topic");
  if (!box) return;
  const show = (on) => [box, box.previousElementSibling].forEach((el) => el.classList.toggle("hidden", !on));
  show(false);
  box.replaceChildren();
  let topic = null;
  const mapped = graphStructure?.topics && graphStructure.topic_of?.[String(entry.id)];
  if (mapped !== undefined && mapped !== null && graphStructure?.topics) {
    topic = graphStructure.topics.find((t) => t.id === mapped) || null;
  } else {
    const row = await apiJson(`/graph/topics/of?ids=${entry.id}&members=1`, { silent: true }).catch(() => null);
    topic = row?.topics?.[String(entry.id)] || null;
  }
  if (!topic || graphPopupId !== entry.id) return;
  //: "personal" beside the word Topic, never "#personal" (L-graph-1812): a topic named for a tag read as a second tag.
  const name = String(topic.name).replace(/^#/, "");
  if (topicRepeatsTag(topic.name, entry.tags)) return;
  const mark = chip(name, "refs", () => showTopicInGraph(entry.id));
  mark.title = `In the topic ${topic.name}, ${nounCount(topic.size, "note")}. Show it on the map`;
  //: `members=1` above: a rename is stored by the topic's notes.
  const rename = smallButton("ph:pencil-simple", "Rename the topic", () => gcRenameTopicInline(topic, mark, rename));
  rename.classList.add("icon-only");
  box.append(mark, rename);
  show(true);
}

//: The map's topic for a note, the Topic colour rule switched on to find it
//: (topics are only read under it). Null after five seconds without one.
async function graphTopicFor(entryId) {
  const colour = $("graph-colour");
  if (colour && colour.value !== "topic") {
    colour.value = "topic";
    colour.dispatchEvent(new Event("change", { bubbles: true }));
  }
  const deadline = Date.now() + 5000;
  while (Date.now() < deadline) {
    const id = graphStructure?.topic_of?.[String(entryId)];
    const topic = id === undefined ? null : graphStructure.topics?.find((t) => t.id === id);
    if (topic && gcTab.nodes.some((node) => Number.isFinite(node.x)) && gcTab.alpha < 0.3) return topic;
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  return null;
}

//: A note's topic on the map: the Graph tab under the Topic colour rule, the
//: topic's notes lit, its card open, and the camera on its notes (a note
//: card's topic chip, `noteTopicChip`, and the panel's). `onGraph`: the tab is
//: already up (navigation.js restoring `#/graph/topic/<id>`, Chat's topic links).
async function showTopicInGraph(entryId, onGraph = false) {
  if (!onGraph) await switchTab("graph");
  const topic = await graphTopicFor(entryId);
  if (!topic) {
    toast("That note's topic is not on the graph right now: a filter or the view may be hiding it.", "info");
    return;
  }
  if (!(await closeGraphPopup())) return;
  gcOpenTopic(topic);
  const members = gcTopicMembers(topic);
  if (members.length) fitGraphToView(gcTab.svg, gcTab.zoom, members, gcTab.dims.w, gcTab.dims.h);
}

//: **What is known about the note, as the note shows it** (owner, 2026-12-22:
//: a filled badge, a bordered box and a loose button, three heights on two
//: rows). One label column and one value column: the tags (the edit form's own
//: chips, `tagChipsField`), the topic, then the `---` fields the note's card
//: draws (`notePropRows`), each value a press that lights the notes on the map
//: sharing it (`/entries/query`, the Notes filter's own question). Add property
//: is the last row and opens the sheet that adds and changes them.
function renderGraphPopupProps(entry) {
  const table = $("graph-popup-props");
  const store = $("graph-popup-tags");
  //: A changed tag waits for Save like a changed word: `input` tells the gate (`syncGraphPopupSave`).
  const tags = tagChipsField(store, {
    plus: true,
    changed: () => store.dispatchEvent(new Event("input", { bubbles: true })),
    done: () => graphPopupIsDirty() && saveGraphPopup(),
    open: async (tag) => {
      if (await closeGraphPopup()) filterNotesByTag(tag);
    },
  });
  $("graph-popup-tagrow").replaceChildren(tags.field);
  for (const row of [...table.children].slice(4)) row.remove(); // the four that stay: Tags and Topic
  notePropRows(table, Object.entries(entry.properties || {}), async (key, shown) => {
    const row = await apiJson(`/entries/query?q=${encodeURIComponent(propQuery(key, shown))}`, { silent: true }).catch(() => null);
    if (!row) return;
    graphHighlightIds = new Set(row.ids || []);
    applyGraphHighlight();
    toast(`${nounCount(graphHighlightIds.size, "note")} with ${key} ${shown}, lit on the map.`, "info");
  }, "Light");
  $("graph-popup-addprop").onclick = () => openNotePropertiesSheet(entry);
}

function renderGraphPopupInfo(entry) {
  const box = $("graph-popup-info");
  const links = (entry.links || []).length;
  const views = entry.access_count || 0;
  const parts = [
    //: "Created 3 Aug 2026", not "03/08/2026": a numeric date reads two ways, and the edit beside it says "7 Oct".
    `Created ${shortDate(entry.created_at)}`,
    nounCount(links, "link"),
    nounCount(views, "view"),
  ];
  //: When a person last changed it (INBOX 1300 C11, "see their values and
  //: dates"), as the hover card says it: `edited_at`, which the app's own
  //: writes do not move.
  if (entry.edited_at) parts.splice(1, 0, `Edited ${relativeTime(entry.edited_at)}`);
  //: **Star and "Favourite", not pin and "Pinned".** `entry.pinned` is one
  //: flag with one meaning, it floats a note to the top *and* collects it
  //: into the sidebar's Favourites row: and app.js's own note cards were
  //: renamed to say so. The graph and the dashboard were not, so the same
  //: flag had two names and two icons depending on which screen you were
  //: looking at. Found while fixing the star button's missing glyph. The
  //: toolbar's star now carries the state, so this line only says it for the
  //: reader who is scanning the text rather than the icons.
  if (entry.pinned) parts.push("Favourite");
  box.textContent = parts.map((part) => part.replace(/ /g, "\u00a0")).join(" · "); // a fact never breaks in two
}

// Everything you can do to this note from the map, as one toolbar row.
//
//: **Nine equal buttons in a 3x3 grid is a menu, not a toolbar.** Reported
//: with a screenshot (INBOX 59): Favourite, Grow, Focus, Similar, Link,
//: Trace, Remind, Open, Bin, all the same width, the same weight and the
//: same distance apart, so the one you almost always want (Open) took as
//: long to find as the one you almost never do (Bin), and the block was
//: taller than the note's own text.
//:
//: The grid is now one row of icon buttons in three groups, each group a
//: verb class, separated by a hairline rather than by a heading:
//:
//: - **read** (Open, Similar, Trace): go somewhere, change nothing.
//: - **shape** (Grow, Focus, Link, Remind): change the map or the note's
//:   place in it.
//: - **keep** (Favourite, then Bin after a gap): the note's own fate.
//:
//: Open is the single filled control, the DESIGN.md button ramp's "the one
//: action this surface is for" (test_dock_grammar's one-primary rule is
//: about docks; this panel follows the same rule by hand). Every other
//: button is tonal, and Bin is last, set apart, so the destructive one is
//: never the neighbour of the one you meant.
//:
//: The labels live in `title`/`aria-label` only. That is a real trade: the
//: previous pass added words to these cells *because* an unlabelled star
//: beside eight labelled buttons read as a failed render. In a row of nine
//: icons with no words anywhere, nothing is the odd one out, and the state
//: the words carried (Favourite vs Favourited, Trace vs Trace to) is in the
//: tooltip and in `aria-pressed`.
//: **On a phone the same nine actions are two words and a menu.** Reported
//: (INBOX 883, 884): "the buttons at the bottom of a note popup panel ...
//: all wrap onto like 3 different rows when on phone", and "i have no clue
//: what the buttons do as I cant hover over them and see a tooltip". Nine
//: bare icons are readable with a pointer (the tooltip says what each is) and
//: unreadable under a finger. Below 600, or on any device that cannot hover,
//: the row is Open and Link as labelled buttons (the note's two most-used
//: moves, the words in the button) and a ⋯ (`kebabMenu`) holding the rest as
//: labelled rows, so every action has a visible name and the strip is one
//: line. The list of actions is built once (`graphPopupActionList`) and drawn
//: either way, so the two shapes cannot disagree about what a note can do.
const GRAPH_POPUP_COMPACT = "(max-width: 599.98px), (hover: none)";

//: The two ends `linkByDrop` takes: an id and the words the dialog names the note by.
function graphLinkEnd(entry) {
  return { id: entry.id, preview: entry.title || clipText(notePreviewText(entry.content), 60) };
}

//: **Suggested links by meaning** (the editor's "Similar notes" chips): the nearest notes not
//: yet linked on this map, a chip each, at the end of the card's body until it is drawn again.
async function graphSuggestLinks(entry) {
  const related = await apiJson(`/entries/${entry.id}/related`).catch(() => null); // a failed read is not "none similar"
  if (!related) return void toast(voiceLine("failed", "load the similar notes"), true, { action: ["Try again", () => graphSuggestLinks(entry)] });
  const linked = graphAdjacency?.get(entry.id);
  const fresh = related.filter((other) => !linked?.has(other.id));
  if (!fresh.length) {
    toast(related.length ? "Every similar note is already linked." : meaningEngineMissing() ? "No suggestions: search by meaning is not ready. Set it up in Settings, Search and index." : "No similar notes to suggest.");
    return;
  }
  await ensureModule("notePanels");
  const body = document.querySelector("#graph-popup .graph-popup-body");
  body.querySelector(".graph-popup-suggest")?.remove();
  const strip = document.createElement("div");
  strip.className = "entry-links graph-popup-suggest";
  strip.setAttribute("aria-label", "Suggested links");
  const again = (id) => refreshEntries([entry.id, id]).catch(() => {}).then(() => renderGraph());
  for (const other of fresh.slice(0, 5)) strip.appendChild(similarNoteRow(entry, other, () => again(other.id)));
  body.append(strip);
  strip.scrollIntoView({ block: "nearest" });
}

//: The kinds of act on a note, in the order its menus list them: read it, link it, place it, keep it, the bin last.
const GRAPH_ACTION_GROUPS = ["read", "link", "map", "keep"];

function graphPopupActionList(entry) {
  const tracingFrom = Boolean(traceFromNode);
  const list = [
    {
      key: "open",
      group: "read",
      icon: "note",
      word: "Open",
      title: "Open this note in the Notes tab",
      primary: true,
      run: async () => {
        const id = entry.id;
        if (!(await closeGraphPopup())) return;
        flashEntry(id);
      },
    },
    {
      key: "similar",
      group: "read",
      icon: "approximate-equals",
      word: "Similar notes",
      title: "Highlight similar notes", description: "Highlight notes that mean something similar",
      run: () => graphPopupRuns.similar(entry),
    },
    // Two clicks, as Link is: this note is one end of the trace, the next one picked the other; the tooltip says which.
    {
      key: "trace",
      group: "read",
      icon: "path",
      word: tracingFrom ? "Trace to here" : "Trace from here",
      title: tracingFrom
        ? "Trace to here: find the connection"
        : "Trace from here: start a path",
      run: async () => {
        if (!(await closeGraphPopup())) return;
        setTraceEnd(tracingFrom ? "to" : "from", entry.id);
        if (!tracingFrom) toast("Now pick the other note, use Trace to here.");
      },
    },
    {
      key: "grow",
      group: "link",
      icon: "plant",
      word: "Grow a linked note",
      title: "Grow: add a new note linked to this one",
      run: (event) => openGraphNewNote(event, entry.id),
    },
  ];
  if (graphFocusModeId !== entry.id) {
    list.push({
      key: "focus",
      group: "map",
      icon: "target",
      word: "Focus on this note",
      short: "Focus",
      title: "Focus: this note and its neighbours", description: "Focus: show only this note and its neighbours",
      run: async () => {
        if (!(await closeGraphPopup(true))) return; //: The keyboard goes to the map, where Esc leaves Focus (L-graph-104).
        graphFocusModeId = (graphFocusNamed = { id: entry.id, title: entry.title || clipText(notePreviewText(entry.content), 60) }).id;
        recordTabVisit("graph", `focus:${entry.id}`);
        graphSyncFocusChip();
        renderGraph();
        toast("Focus mode on. Showing this note and its neighbours.");
      },
    });
  }
  //: Pin from the panel (INBOX 1400): the same toggle as a double-click on
  //: the dot (`gcTogglePin`), offered only while the note is on the drawn map.
  const mapNode = typeof gcTab !== "undefined" && gcTab.byId ? gcTab.byId.get(entry.id) : null;
  if (mapNode && !gcTab.tree) {
    const pinned = mapNode.fx != null;
    list.push({
      key: "pin",
      group: "map",
      icon: pinned ? "push-pin-slash" : "push-pin",
      word: pinned ? "Unpin" : "Pin in place",
      short: pinned ? "Unpin" : "Pin",
      title: pinned ? "Let this note move with the map again" : "Hold this note (double-click works too)",
      pressed: pinned,
      run: () => {
        gcTogglePin(mapNode);
        renderGraphPopupActions(entry);
      },
    });
  }
  list.push(
    {
      key: "link",
      group: "link",
      icon: "link",
      word: "Link on the map",
      short: "Link",
      title: "Link: start linking this note to another",
      run: async () => {
        if (!(await closeGraphPopup())) return;
        //: Waiting for a press on the map, as the Guide's "Start a link" does: with no source set it opened the
        //: note picker over the map it had just asked to be pressed.
        linkSource = "pick";
        beginOrCompleteLink(entry);
      },
    },
    //: The editor's two link ways a map lacked: pick the other note by name, and suggestions
    //: by meaning. Both end in the same how-are-they-connected dialog as a drag.
    {
      key: "linkto",
      group: "link",
      icon: "link-simple",
      word: "Link to…",
      title: "Link to a note you choose", description: "Link to a note you choose from your notes, and say how they connect",
      run: () => graphPopupRuns.linkto(entry),
    },
    {
      key: "suggest",
      group: "link",
      icon: "sparkle",
      word: "Suggest links",
      title: "Suggest similar notes to link", description: "Suggest notes that mean something similar, to link in one click",
      run: () => graphSuggestLinks(entry),
    },
    {
      key: "remind",
      group: "keep",
      icon: "alarm",
      word: "Remind me",
      title: "Remind me about this note",
      run: async () => {
        if (!(await closeGraphPopup())) return;
        await switchTab("reminders"); revealReminderMore();
        $("reminder-text").value = noteNamePlain.followUp(entry);
        setDue(defaultDueValue()); // keeps the visible date/time fields in step
        $("reminder-text").focus();
      },
    },
    {
      key: "favourite",
      group: "keep",
      icon: "star",
      word: entry.pinned ? "Remove from Favourites" : "Add to Favourites",
      title: entry.pinned ? "Remove from Favourites" : "Add to Favourites",
      pressed: Boolean(entry.pinned),
      run: () => graphPopupRuns.favourite(entry),
    },
    {
      key: "bin",
      group: "keep",
      icon: "trash",
      word: "Move to the bin",
      title: "Move this note to the bin",
      danger: true,
      run: () => graphPopupRuns.bin(entry),
    }
  );
  //: Show captions (K18, the board's pref): only a note that carries a saved (`/media/`) picture has a caption to show.
  if (graphPopupMediaRefs(entry).some((r) => r.image && r.url.startsWith("/media/"))) {
    const on = prefs.get("wb-show-captions", null) === "1";
    list.splice(list.findIndex((a) => a.key === "trace") + 1, 0, {
      key: "captions",
      group: "read",
      icon: "text-aa",
      word: on ? "Hide picture captions" : "Show picture captions",
      title: "Draw the caption under the picture", description: "Draw a saved picture's caption as one line under it, on boards, maps, graph popups and note cards",
      run: () => {
        prefs.set("wb-show-captions", on ? "0" : "1");
        if (typeof imageLayout === "function") imageLayout.paintCaptions();
        renderGraphPopupActions(entry);
      },
    });
  }
  return GRAPH_ACTION_GROUPS.flatMap((group) => list.filter((a) => a.group === group));
}

function renderGraphPopupActions(entry) {
  graphPopupActionsEntry = entry;
  const box = $("graph-popup-actions");
  box.replaceChildren();
  box.parentElement.querySelector(".graph-popup-suggest")?.remove();
  const list = graphPopupActionList(entry);
  const compact = window.matchMedia(GRAPH_POPUP_COMPACT).matches;
  box.classList.toggle("is-compact", compact);
  //: **Every action has a visible name, at every width** (INBOX 1400, the
  //: owner: "the popup panels could be improved", "access to the tools ...
  //: aren't really easy to understand"). The desktop row was nine bare icons
  //: in three groups, readable only by hovering each for its tooltip
  //: (`gp.js`: 11 of 12 buttons icon-only). Now the four moves a map is for
  //: are words, Open filled, then Focus, Pin and Link, and the ⋯
  //: (`kebabMenu`) holds the rest as labelled rows in their read, shape and
  //: keep groups; on a phone the words are Open and Link, the rest the ⋯,
  //: the shape INBOX 883 gave it.
  const shown = compact ? ["open", "link"] : ["open", "focus", "pin", "link"];
  const row = document.createElement("div");
  row.className = "graph-popup-tool-group graph-popup-tool-shown";
  for (const key of shown) {
    const a = list.find((x) => x.key === key);
    if (!a) continue;
    const b = smallButton(`ph:${a.icon} ${a.short || a.word}`, a.title, (event) => a.run(event), !a.primary);
    b.dataset.action = a.key;
    if (a.description) b.setAttribute("aria-description", a.description);
    if (a.primary) b.classList.add("graph-popup-tool-primary");
    if (a.pressed != null) b.setAttribute("aria-pressed", String(a.pressed));
    row.appendChild(b);
  }
  const rest = list.filter((x) => !shown.includes(x.key));
  row.appendChild(
    kebabMenu(
      rest.map((a) => ({
        label: `ph:${a.icon} ${a.word}`,
        title: a.title,
        description: a.description,
        run: () => a.run(null),
        danger: a.danger,
        group: a.group,
      })),
      "More note actions"
    )
  );
  box.appendChild(row);
}

//: A rotation or a resize can cross the compact line with a panel open: redraw the row for the width.
try {
  window.matchMedia(GRAPH_POPUP_COMPACT).addEventListener("change", () => {
    const open = graphPopupId !== null && !$("graph-popup").classList.contains("hidden");
    if (open && graphPopupActionsEntry) renderGraphPopupActions(graphPopupActionsEntry);
  });
} catch (e) {
  /* matchMedia is absent in some test shells; the row is drawn on open. */
}

//: The keyboard stays on the map: Esc, or Close from inside the popup, used to leave focus on <body> (audit 1029 G19).
async function closeGraphPopup(returnFocus = false) {
  if (!(await graphPopupMayLeave())) return false;
  const held = returnFocus || $("graph-popup").contains(document.activeElement), shown = graphPopupId;
  graphPopupId = null;
  graphLate.popupDragged = false;
  graphLate.sheetFull = false;
  if (typeof gcTab !== "undefined" && gcTab.canvas) gcRequestDraw(gcTab);
  $("graph-popup").classList.add("hidden");
  $("graph-popup").classList.remove("graph-popup-away");
  //: The keyboard goes back to the popup's note (L-graph-40): cleared first, the map's focus handler took the first note in the payload.
  graphKeyboardId ??= shown; //: opened with the pointer: the note it was showing
  const resume = graphKeyboardId;
  clearGraphKeyboardFocus();
  if (held && resume !== null) graphKeyboardId = resume;
  if (held) $("graph-box")?.focus({ preventScroll: true });
  return true;
}

//: **Keyboard focus ends when the keyboard leaves.** `focusGraphNode` is
//: reached only by the arrow and Tab navigation, and nothing ever unset
//: it: after one keyboard step the note kept its ring and its label for the
//: rest of the visit, including with Labels off (the owner, 2026-09-14:
//: "there's still a note label showing even when I have them off??"). The
//: focus clears when the map loses keyboard focus, when a pointer takes
//: over on the canvas, and when the popup closes.
function clearGraphKeyboardFocus() {
  if (graphKeyboardId === null && graphHoveredId === null) return;
  const wasHovered = graphHoveredId === graphKeyboardId;
  graphKeyboardId = null;
  if (wasHovered) graphHoveredId = null;
  applyGraphHighlight();
  gcRequestDraw();
}

//: **One guard for every way out of the popup** (audit G2: Escape, the X, a
//: click on the map and a click on another note all dropped unsaved typing).
//: The owner, 2026-11-11 (INBOX 1769): "I didnt even save it, I just clicked
//: off the popup and it saved ... it should have canceled unless I pressed
//: save". So leaving saves nothing: a dirty popup asks first, Discard changes
//: or Keep editing, and only the Save button writes. `closeGraphPopup` and
//: `openGraphPopup` (another note) both ask here first.
function graphPopupIsDirty() {
  if (graphPopupId === null || $("graph-popup").classList.contains("hidden")) return false;
  if (graphPopupClean.loading) return false;
  return (
    $("graph-popup-content").value !== graphPopupClean.content || $("graph-popup-tags").value !== graphPopupClean.tags
  );
}

//: True when the popup may go: nothing changed, or the person chose Discard
//: changes. Two ways out at once share the one card.
async function graphPopupMayLeave() {
  if (!graphPopupIsDirty()) return true;
  if (!graphLate.leaveAsk) {
    graphLate.leaveAsk = confirmDialog("Discard your changes to this note?", {
      confirmLabel: "Discard changes",
      cancelLabel: "Keep editing",
    }).finally(() => {
      graphLate.leaveAsk = null;
    });
  }
  const leave = await graphLate.leaveAsk;
  if (!leave) $("graph-popup-content")?.focus({ preventScroll: true });
  return leave;
}

async function saveGraphPopup() {
  if (graphPopupId === null) return;
  const id = graphPopupId;
  const status = $("graph-popup-status");
  const content = $("graph-popup-content").value;
  const tagsText = $("graph-popup-tags").value;
  const was = graphPopupClean;
  const tags = tagsText
    .split(",")
    .map((t) => t.trim())
    .filter(Boolean);
  status.classList.remove("error");
  setLabel(status, "ph:spin Saving…");
  try {
    const wasTags = String(was.tags || "").split(",").map((t) => t.trim()).filter(Boolean);
    //: **A save over a newer save asks first** (L-graph-33, deep audit
    //: 2026-12-06 graph #1): without `base_hash` the server could not tell,
    //: and another window's line was silently replaced. Same prompt as the
    //: note form: keep mine saves again over theirs, take theirs puts their
    //: text in the popup, Not now leaves the edit unsaved.
    let base = was.hash;
    let replaced = { content: was.content, tags: wasTags };
    let saved = null;
    for (;;) {
      try {
        saved = await apiJson(`/entries/${id}`, { method: "PUT", body: JSON.stringify({ content, tags, base_hash: base }) });
        break;
      } catch (error) {
        if (!isEditConflict(error)) throw error;
        const current = error.detail.current;
        const answer = await editConflictPrompt({ noun: "note", mine: content, theirs: current.content || "" });
        if (answer === "mine") {
          //: Undo gives back what this save replaces, which is now the other window's.
          base = current.content_hash;
          replaced = { content: current.content, tags: current.tags };
          continue;
        }
        if (graphPopupId === id) {
          status.textContent = "Not saved.";
          if (answer === "theirs") {
            $("graph-popup-content").value = current.content || "";
            graphPopupClean = { ...was, content: current.content || "", hash: current.content_hash };
            status.textContent = "Showing the other window's version.";
            syncGraphPopupSave();
            $("graph-popup-content").focus({ preventScroll: true }); // the Save button that asked has put itself away
          }
        }
        return;
      }
    }
    pushEntryPutUndo(id, "Edited a note on the map", replaced, { content, tags });
    if (typeof offerWikiRename === "function") offerWikiRename(id, saved);
    //: The popup may have moved on to another note while the request ran.
    if (graphPopupId === id) {
      status.textContent = "Saved.";
      //: What was just written is the new clean state, so the button puts
      //: itself away for the 600ms the panel stays up.
      graphPopupClean = { content, tags: tagsText, hash: saved.content_hash };
      syncGraphPopupSave();
    }
    await refreshEntries([id]).catch(() => {});
    renderGraph(); // content/tags may change what the map shows
    setTimeout(() => {
      if (graphPopupId === id) closeGraphPopup();
    }, 600);
  } catch (error) {
    status.textContent = error.message;
    status.classList.add("error");
  }
}

async function openGraphNewNote(event, linkFrom = null) {
  if (!(await closeGraphPopup())) return;
  //: Opened again over typed text (the map's New note while one is open): ask first.
  if (!(await graphNewMayLeave())) return;
  graphNewLinkFrom = linkFrom;
  const popup = $("graph-new");
  if (popup.classList.contains("hidden")) graphLate.newOpener = document.activeElement;
  $("graph-new-content").value = "";
  $("graph-new-note-title").value = "";
  $("graph-new-tags").value = "";
  $("graph-new-status").textContent = "";
  $("graph-new-status").classList.remove("error");
  setLabel($("graph-new-title"), linkFrom ? "ph:plus Connected note" : "ph:plus New note");
  $("graph-new-hint").classList.toggle("hidden", !linkFrom);
  popup.classList.remove("hidden");
  //: The lock is Capture's (quick-note.js): each opening starts as Settings' "New notes start private" says.
  ensureModule("quickNote").then(() => createNoteSafely.lock.sync($("graph-new-private")));
  graphLate.newAt = event ? { x: event.clientX, y: event.clientY } : null;
  placeGraphNewNote();
  watchGraphPopupSize(popup, placeGraphNewNote);
  $("graph-new-content").focus();
}
