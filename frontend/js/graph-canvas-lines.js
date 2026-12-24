// Tessellate: the graph canvas, the main lines (L-general-718): the few links a picture needs,
// and the ones a pointed-at note adds back (graph-canvas.js and its siblings).

(() => {
  const GC = window.GraphCanvasKit;

  //: **A map this small is drawn whole.** Every line of it can be read, and leaving some out is a puzzle.
  const GC_LINES_ALL = 60;

  //: "main" or "all": the Lines row in Options. The Force map only; the other layouts draw links their own way.
  const gcLinesMode = () => (prefs.get("graph-lines", "main") === "all" ? "all" : "main");

  const endOf = (end) => (end && end.id != null ? end.id : end);

  //: A line that says something of its own: words someone gave it, a type, a reply, or a kind the person
  //: switched on in Show. The rest are plain links and the reasons the app worked out itself.
  function gcLineSpeaks(edge) {
    if (edge.kind !== "link") return true;
    return Boolean(edge.link_type) || Boolean(edge.reason && typeof edge.reason_confidence !== "number");
  }

  //: **A picture to read first** (the owner: "my graph looks really busy again"). Of the lines that say
  //: nothing of their own, only the ones that keep linked notes joined are drawn: a strongest-first spanning
  //: tree, a link inside a category before one that leaves it, then the surer one, then the older. So two notes
  //: joined in the notebook are still joined on the map, by the shortest true story. Returns `{ main, rest }`,
  //: `rest` being what a pointed-at note adds back; nothing is dropped from the notebook, the counts or Ask.
  function gcMainLines(edges, categoryOf, { mode = "main", all = GC_LINES_ALL } = {}) {
    if (mode === "all" || edges.length <= all) return { main: edges, rest: [] };
    const root = new Map();
    const find = (id) => {
      let at = id;
      while (root.has(at) && root.get(at) !== at) at = root.get(at);
      root.set(id, at);
      return at;
    };
    const join = (edge) => {
      const a = find(endOf(edge.source));
      const b = find(endOf(edge.target));
      if (a !== b) root.set(a, b);
      return a !== b;
    };
    const drawn = new Set();
    const plain = [];
    edges.forEach((edge, index) => {
      if (!gcLineSpeaks(edge)) return plain.push(index);
      drawn.add(index);
      //: A likeness is not a link: it does not stand in for one.
      if (edge.kind !== "similar") join(edge);
    });
    const inside = (edge) => (categoryOf(endOf(edge.source)) === categoryOf(endOf(edge.target)) ? 1 : 0);
    const sure = (edge) => (typeof edge.reason_confidence === "number" ? edge.reason_confidence : 0.5);
    const rank = new Map(plain.map((i) => [i, inside(edges[i]) * 2 + sure(edges[i])]));
    plain.sort((a, b) => rank.get(b) - rank.get(a) || a - b);
    for (const index of plain) if (join(edges[index])) drawn.add(index);
    return { main: edges.filter((_, i) => drawn.has(i)), rest: edges.filter((_, i) => !drawn.has(i)) };
  }

  //: What a render draws and what it holds back: the Force map's main lines, every line of any other layout.
  function gcDrawnLines(edges, byId, s) {
    if (s.tree) return { main: edges, rest: [] };
    return gcMainLines(edges, (id) => byId.get(id)?.category, { mode: gcLinesMode() });
  }

  //: The lines a hover strokes: the map's own and the ones it leaves out at rest.
  function gcAllLines(s) {
    if (!s.restEdges?.length) return s.edges;
    if (s.allLines?.of !== s.edges || s.allLines.rest !== s.restEdges)
      s.allLines = { of: s.edges, rest: s.restEdges, list: s.edges.concat(s.restEdges) };
    return s.allLines.list;
  }

  Object.assign(GC, { gcAllLines, gcDrawnLines, gcLinesMode, gcMainLines });
})();
