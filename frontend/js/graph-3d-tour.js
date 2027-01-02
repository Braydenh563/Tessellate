// graph-3d-tour.js: the tour of the Galaxy and the Brain, and the same view in words for a screen reader (L-graph-2803).
// Loaded with them (`graph3d`). The tour stops at the best linked notes, two from a category at most, and turns the view to
// each; it goes on by itself unless motion is off, and a hand on the map holds it. The list says what the picture does.
(() => {
  const GC = window.GraphCanvasKit;
  const { gcTab: s, gcStill } = GC;
  const STOPS = 12;
  const EACH = 2; // from one category, so the tour shows more than the biggest one
  const STAY_MS = 6000;
  const LISTED = 50;
  let solid = null;
  let tour = null; // {stops: [id], at, held, timer}
  let bar = null;
  let words = null;

  const make = (tag, props = {}, ...inside) => {
    const el = Object.assign(document.createElement(tag), props);
    el.append(...inside);
    return el;
  };
  const icon = (name) => {
    const el = make("i", { className: `ph ph-${name}` });
    el.setAttribute("aria-hidden", "true");
    return el;
  };
  const say = (button, name, glyph) => {
    button.title = name;
    button.setAttribute("aria-label", name);
    button.replaceChildren(icon(glyph));
  };
  const linksOf = (node) => s.adj.get(node.id)?.size || 0;
  const about = (node) => `${node.preview || "Untitled"}, ${node.category || "Unfiled"}, ${nounCount(linksOf(node), "link")}`;
  const day = (ms) => new Date(ms).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
  //: What the scene shows of a note besides its links, in words.
  const FACT = { city: (n) => `${n.words ? `, ${nounCount(n.words, "word")}` : ""}, changed ${day(n.at2)}`, spiral: (n) => `, written ${day(n.at)}`, ocean: (n) => `, changed ${day(n.at2)}` };
  const row3d = (node) => about(node) + (FACT[solid.kind]?.(solid.told[node._i3]) || "");
  const seen = (node) => node && GC.gcVisibleAtTime(node, s);

  // --- the view in words ---------------------------------------------------------
  function list() {
    if (!words) {
      words = make("section", { className: "visually-hidden" });
      words.setAttribute("aria-label", "The map as a list");
      words.dataset.holdsNotebook = "";
      document.getElementById("graph-box").after(words);
    }
    const best = solid.best.map((i) => s.nodes[i]).filter(seen);
    const kinds = new Set(best.map((node) => node.category));
    const head = make("p", { textContent: `${window.Graph3d.key.line(solid)} ${nounCount(best.length, "note")} in ${nounCount(kinds.size, "category", "categories")}.` });
    const rows = make("ol", {}, ...best.slice(0, LISTED).map((node) => make("li", { textContent: row3d(node) })));
    const rest = best.length - LISTED;
    words.replaceChildren(head, rows, ...(rest > 0 ? [make("p", { textContent: `And ${nounCount(rest, "note")} more. Search finds any of them.` })] : []));
  }

  // --- the tour -------------------------------------------------------------------
  function stops() {
    const from = new Map();
    const out = [];
    for (const i of solid.best) {
      const node = s.nodes[i];
      const taken = from.get(node.category) || 0;
      if (taken >= EACH || !seen(node) || !GC.gcIsNote(node)) continue;
      from.set(node.category, taken + 1);
      out.push(node.id);
      if (out.length === STOPS) break;
    }
    return out;
  }
  function build() {
    const button = (name, glyph, run) => {
      const el = make("button", { type: "button", className: "ghost small icon-only" });
      say(el, name, glyph);
      el.addEventListener("click", run);
      return el;
    };
    bar = make("div", { className: "dock graph-tour-dock hidden" });
    bar.setAttribute("role", "toolbar");
    bar.setAttribute("aria-label", "Tour of the map");
    bar.count = make("span", { className: "dock-chip" });
    bar.name = make("button", { type: "button", className: "ghost small graph-tour-name", title: "Read this note" }, make("span"));
    bar.name.firstChild.dataset.holdsNotebook = "";
    bar.name.addEventListener("click", (event) => {
      const node = s.byId.get(tour?.stops[tour.at]);
      hold(true);
      if (node) GC.gcClickNode({ ...graphNodeScreenPoint(node), stopPropagation: () => event.stopPropagation() }, node, s);
    });
    bar.hold = button("Pause", "pause", () => hold(!tour.held));
    bar.append(bar.count, bar.name, button("Previous note", "caret-left", () => step(-1)), bar.hold, button("Next note", "caret-right", () => step(1)), button("End the tour", "x", () => stop(true)));
    document.getElementById("graph-selection-dock").after(bar);
    const card = document.getElementById("graph-card");
    card.addEventListener("keydown", (event) => {
      if (!tour || event.key !== "Escape" || (typeof graphPopupId !== "undefined" && graphPopupId !== null)) return;
      event.stopPropagation();
      stop(true);
    }, true);
    for (const kind of ["pointerdown", "wheel"]) s.canvas.addEventListener(kind, () => tour && hold(true), { passive: true });
  }
  function next() {
    clearTimeout(tour.timer);
    if (!tour.held) tour.timer = setTimeout(() => (tour.at + 1 < tour.stops.length ? step(1) : hold(true)), STAY_MS);
  }
  function hold(on) {
    if (!tour) return;
    tour.held = on || gcStill();
    say(bar.hold, tour.held ? "Go on" : "Pause", tour.held ? "play" : "pause");
    bar.hold.hidden = gcStill();
    next();
  }
  function step(by) {
    tour.at = (tour.at + by + tour.stops.length) % tour.stops.length;
    const node = s.byId.get(tour.stops[tour.at]);
    if (!node) return stop();
    solid.guest = node.id;
    solid.look(node, 1.5);
    bar.count.textContent = `${tour.at + 1} of ${tour.stops.length}`;
    bar.name.firstChild.textContent = node.preview || "Untitled";
    announce(`${tour.at + 1} of ${tour.stops.length}: ${about(node)}.`);
    next();
  }
  function start() {
    const ids = solid ? stops() : [];
    if (!ids.length) return announce("There are no notes to tour.");
    if (!bar) build();
    closeGraphPopup();
    tour = { stops: ids, at: -1, held: gcStill(), timer: 0 };
    bar.classList.remove("hidden");
    document.getElementById("graph-card").classList.add("graph-touring");
    hold(gcStill());
    step(1);
    bar.name.focus({ preventScroll: true });
  }
  function stop(back = false) {
    if (!tour) return;
    clearTimeout(tour.timer);
    tour = null;
    bar.classList.add("hidden");
    document.getElementById("graph-card").classList.remove("graph-touring");
    if (solid) {
      solid.guest = null;
      if (back) solid.frame();
    }
    if (back) document.getElementById("graph-box").focus({ preventScroll: true });
  }

  const row = () => document.getElementById("graph-tour3d");
  window.Graph3d.tour = {
    start,
    //: A scene was drawn, or what it shows changed: its list is said anew, and a tour goes on from the same note.
    settle(next) {
      solid = next;
      row().hidden = false;
      window.Graph3d.key.settle(solid);
      list();
      if (!tour) return;
      const id = tour.stops[tour.at];
      tour.stops = stops();
      tour.at = tour.stops.indexOf(id);
      if (tour.at < 0) stop();
      else solid.guest = id;
    },
    leave() {
      stop();
      solid = null;
      row().hidden = true;
      window.Graph3d.key.leave();
      words?.replaceChildren();
    },
  };
  row().addEventListener("click", start);
  //: The lock empties the list and the note's name (`data-holds-notebook`): the tour ends there, or its next stop said the
  //: next note under the lock, and the list comes back with the notebook.
  document.addEventListener("lockscreen", () => {
    if (!document.getElementById("lock-overlay").classList.contains("hidden")) stop();
    else if (solid) list();
  });
})();
