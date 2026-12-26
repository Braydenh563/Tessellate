// graph-search.js: the graph search box, its phrase filter and the highlight it paints.
// Split out of graph-render.js (file-size bar): plain top-level code in the shared global scope; loads straight after it.

//: row): "connected to Harbor", "untouched since June", "tagged work",
//: "pinned" light the notes they leave, read and resolved by the server
//: (`GET /read/filter`, ai/filters.py; this file reads no words itself). The
//: words left over still match the preview. A box with no filter in it
//: (`ids` null) is the plain search it always was.
//: `words`: the notes holding the words on the meaning layer (L628: request
//: words dropped, a slip folded), lit beside the literal match.
const graphPhrase = { q: "", ids: null, rest: "", words: null, waiting: false, timer: 0 };

//: The server is asked after a pause, not per key: the plain words are matched
//: in the page at once, and a phrase that is a filter replaces them when the
//: answer comes. `waiting` is true from the first key to the answer, so the
//: count does not say "No matches" for the half-typed filter it is about to read.
function graphReadPhrase(query) {
  if (graphPhrase.q === query) return;
  graphPhrase.q = query;
  graphPhrase.ids = null;
  graphPhrase.words = null;
  clearTimeout(graphPhrase.timer);
  graphPhrase.waiting = Boolean(query);
  if (!query) return;
  graphPhrase.timer = setTimeout(() => {
    apiJson("/read/filter?q=" + encodeURIComponent(query) + `&tz_offset_minutes=${-new Date().getTimezoneOffset()}`, { silent: true })
      .then((got) => {
        if (graphPhrase.q !== query) return;
        graphPhrase.waiting = false;
        if (got.ids) {
          graphPhrase.ids = new Set(got.ids);
          graphPhrase.rest = (got.rest || "").toLowerCase();
        }
        if (got.word_ids) graphPhrase.words = new Set(got.word_ids);
        applyGraphHighlight(true);
      })
      .catch(() => {
        if (graphPhrase.q === query) graphPhrase.waiting = false;
      });
  }, SEARCH_PAUSE_MS); //: the one search pause (prefs.js `debounced`): 25 keys at 200 ms were 25 requests (L-general-512)
}

//: **The search's matches, found once per change** (audit 1029 G10). The
//: canvas used to lowercase a note's preview every time it asked "does this
//: one match?": several times a note, and once per line end, every frame. Now
//: it asks a set. The key is the node array, the query and what the server
//: said about a phrase, so a hover or a pan reuses the last answer untouched.
const graphSearch = { nodes: null, size: 0, query: "", phrase: null, rest: "", words: null, ids: null, list: [], at: -1, current: null };

//: A note's lowercase name, kept on the node and made again only when the
//: preview itself changed (an edit, a rename): the label index.
function graphPreviewLower(node) {
  if (node._lcOf !== node.preview) {
    node._lcOf = node.preview;
    node._lc = String(node.preview || "").toLowerCase();
  }
  return node._lc;
}

function graphNodeMatches(node, query) {
  //: In its words, or the word is one of its tags (audit b3: `thesis` found half of what `#thesis` did).
  const holds = (word) => graphPreviewLower(node).includes(word) || (node.tags || []).some((tag) => String(tag).toLowerCase() === word);
  const held = graphPhrase.q === query && Boolean(graphPhrase.words?.has(node.id));
  if (graphPhrase.ids && graphPhrase.q === query) {
    return graphPhrase.ids.has(node.id) && (!graphPhrase.rest || held || holds(graphPhrase.rest));
  }
  return !query || held || holds(query);
}

//: The notes `query` lights: `list` newest first (the order Enter walks them
//: in) and `ids` as a set, null for an empty box. A group is a heading over
//: notes, not a note, so it is never one. A new answer starts the walk again.
function graphSearchFor(nodes, query) {
  const g = graphSearch;
  const phrase = graphPhrase.q === query ? graphPhrase.ids : null;
  const words = graphPhrase.q === query ? graphPhrase.words : null;
  if (g.nodes === nodes && g.size === nodes.length && g.query === query && g.phrase === phrase && g.rest === graphPhrase.rest && g.words === words) return g;
  Object.assign(g, { nodes, size: nodes.length, query, phrase, rest: graphPhrase.rest, words, at: -1, current: null });
  g.list = query ? nodes.filter((n) => !n.isGroup && graphNodeMatches(n, query)) : [];
  g.list.sort((a, b) => String(b.created_at || "").localeCompare(String(a.created_at || "")) || a.id - b.id);
  g.ids = query ? new Set(g.list.map((n) => n.id)) : null;
  return g;
}

//: "No matches", "1 match", "134 matches": the count beside the box (G11).
function graphSearchCountText(n) {
  return n ? nounCount(n, "match", "matches") : "No matches";
}

//: "2 of 4" once Enter has stepped onto a match (L-graph-70: the position was only announced).
graphSearch.listMax = 100;
graphSearch.positionText = (at, n) => (at >= 0 && at < n ? `${at + 1} of ${n}` : graphSearchCountText(n));

//: Matches the filters took off the map (L-graph-70): the legend, a group, Hide unlinked or a note
//: hidden from the menu leave the node list the search reads, so they are looked for in the whole
//: answer (`graphLate.fullNodes`, kept by `graphFill`); a note past the time slider is in the list
//: but not drawn. Found again only when the match set, the map or the cut-off changes.
graphSearch.hiddenCount = (found) => {
  const s = typeof gcTab !== "undefined" ? gcTab : null;
  const key = [found.list, graphLate.fullNodes, s?.timeCutoff ?? null, s?.nodes];
  if (found.hiddenKey && key.every((part, i) => part === found.hiddenKey[i])) return found.hidden;
  let n = 0;
  if (found.ids) {
    for (const node of graphLate.fullNodes || []) if (!node.isGroup && !found.ids.has(node.id) && !s?.byId.has(node.id) && graphNodeMatches(node, found.query)) n++;
    if (s?.timeCutoff != null) for (const node of found.list) if (new Date(node.created_at || Date.now()).getTime() > s.timeCutoff) n++;
  }
  Object.assign(found, { hiddenKey: key, hidden: n });
  return n;
};

graphSearch.hiddenText = (n) => (n ? `${nounCount(n, "match", "matches")} hidden by a filter` : "");

//: The set for what is in the box now, and the count said beside it. The count
//: stays empty while a phrase that may be a filter is still being read.
function graphSearchRefresh(query) {
  const found = graphSearchFor((typeof gcTab !== "undefined" && gcTab.nodes) || graphNodesRef || [], query);
  const box = $("graph-search-count");
  const text = !query || (graphPhrase.waiting && !found.list.length) ? "" : graphSearch.positionText(found.at, found.list.length);
  if (box && box.textContent !== text) {
    //: The word apart from the number: a phone's bar draws "4" and reads "4 matches" aloud.
    const [, number, word] = text.match(/^(\d+)( .+)$/) || [null, text, ""];
    const said = document.createElement("span");
    said.className = "graph-search-word";
    said.textContent = word;
    box.replaceChildren(number, said);
  }
  const hiddenBox = $("graph-search-hidden");
  const hiddenText = !query || graphPhrase.waiting ? "" : graphSearch.hiddenText(graphSearch.hiddenCount(found));
  if (hiddenBox && hiddenBox.textContent !== hiddenText) hiddenBox.textContent = hiddenText;
  //: The matches as a visually hidden list (L-world-class-901): the map is a
  //: canvas, so a screen reader gets the notes it lights from here. Rebuilt only
  //: when the match set changes (`found.list` is a new array whenever it is
  //: recomputed), empty and `hidden` with no search.
  const list = $("graph-search-list");
  const items = query ? found.list : [];
  if (list && list._src !== items) {
    list._src = items;
    //: **The first `graphSearch.listMax`, newest first** (L-graph-97): "note 1" at 2,000 notes made ~1,100
    //: items per key, 160 ms of layout in a list nobody sees; the count beside the box still says the total.
    list.replaceChildren(
      ...items.slice(0, graphSearch.listMax).map((n) => {
        const li = document.createElement("li");
        li.dataset.id = String(n.id);
        li.textContent = n.preview || "Untitled note";
        return li;
      })
    );
    list.hidden = !items.length;
  }
  return found;
}

//: `cheap` is a change of the query alone: the scene the canvas painted is
//: still right, so the frame is composed from it (`gcDrawComposed`). Anything
//: else that lands here may have changed what the scene shows.
function applyGraphHighlight(cheap) {
  const query = $("graph-search").value.trim().toLowerCase();
  if (query) graphHighlightIds = null; // typing takes over the spotlight
  //: The server's read of a phrase answers with note ids: people are found by name and what they share.
  graphReadPhrase(window.graphPeople?.on ? "" : query);
  graphSearchRefresh(query);
  // Reported: no way to cancel the "≈ Similar" highlight - it only ever
  // reset as a side effect of something else (typing over it, or a full
  // refresh). Same shape as the focus chip: shown exactly while there's
  // something to clear, synced here since this is the one function every
  // path that sets or resets graphHighlightIds already runs through.
  $("graph-highlight-clear")?.classList.toggle("hidden", !graphHighlightIds);
  // The four-way spotlight (search, the "similar notes" set, a traced path,
  // the hover neighbourhood) is computed inside the canvas draw, from this
  // same state, see `gcHighlight`, so all this has to do is ask for a frame.
  gcRequestDraw(gcTab, cheap === true);
}

//: Typing re-reads the matches at once (about 0.6 ms at 2,000 notes) and asks
//: for a frame; `gcRequestDraw` keeps one frame queued, so a burst of keys is
//: one redraw. The pause that used to sit here made the first letters wait for
//: nothing: what is slow is the repaint, not the match (audit 1029 G10).
//: **At most one highlight a `GRAPH_SEARCH_GAP_MS`, the first at once** (perf
//: 1031 row 19, GR3: 2,000 notes at 4x, thirteen keys, one redraw per key). The
//: first letter still lands as it is typed; the letters after it wait for the
//: gap and the last of them is drawn, so a burst is two redraws, not one a key.
const GRAPH_SEARCH_GAP_MS = 180;

function graphSearchTyped() {
  const typed = graphSearchTyped;
  const wait = (typed.at || 0) + GRAPH_SEARCH_GAP_MS - performance.now();
  clearTimeout(typed.timer);
  if (wait <= 0) {
    typed.at = performance.now();
    applyGraphHighlight(true);
    return;
  }
  typed.timer = setTimeout(() => {
    typed.at = performance.now();
    applyGraphHighlight(true);
  }, wait);
}

$("graph-search").addEventListener("input", graphSearchTyped);

//: L-graph-112: a phone's toolbar leaves the box about 100 px, which cut "Highlight notes" short
//: (97 px of text beside the field's own padding). One word fits; the label read aloud is unchanged.
//: Wrapped: nothing else calls them (the global-name ratchet).
(() => {
  const graphSearchNarrow = window.matchMedia("(max-width: 600px)");
  function graphSearchPlaceholder() {
    $("graph-search").placeholder = graphSearchNarrow.matches ? "Find" : "Highlight notes";
  }
  graphSearchNarrow.addEventListener("change", graphSearchPlaceholder);
  graphSearchPlaceholder();
})();

//: GRAPH_PLAN 514: what each new control redraws. The kinds of node are a fetch (renderGraph),
//: the drawing ones a frame, the local ones a fetch of their own surface.
for (const id of ["graph-tags", "graph-attachments", "graph-goals", "graph-reminders", "graph-bookmarks", "graph-recordings", "graph-unresolved"]) $(id)?.addEventListener("change", (event) => GraphCanvasKit.graphShowSwitched(event));

//: **Saved graph views, by name** (L-chat-422), hung on `graphSearch` so the shared scope gains no name. Each view is kept
//: whole in this browser (`graphSavedViews`: every node's position is too long for the settings mirror's 400 characters a
//: key), so the names alone are mirrored to the server, where Chat and the agent find a view; Open applies it here.
graphSearch.mirrorViews = (views) => {
  let room = 2;
  const names = views.map((v) => String(v.name)).filter((name) => (room += JSON.stringify(name).length + 1) <= 380);
  if (prefs.get("graph-view-names", null) !== JSON.stringify(names)) prefs.set("graph-view-names", JSON.stringify(names));
  return views;
};

graphSearch.openView = async (name) => {
  await switchTab("graph");
  await ensureModule("graph").catch(() => {});
  const view = graphSavedViews().find((v) => v.name === name);
  return view ? graphApplyView(view) : toast("That view is not saved in this browser.");
};
