// graph-3d-key.js: what a scene shows, said on the map while it is up: its name, what a place in it means, one thing it
// shows of this notebook that a flat map does not (a press goes there), the tour, and the way back to the working map.
// Loaded with the scenes (`graph3d`). It goes and comes with the legend, which is this map's key as well.
(() => {
  const S = window.Graph3d;
  const GC = window.GraphCanvasKit;
  const { gcTab: s } = GC;
  const el = document.getElementById("graph-scene-key");
  const TURNED = "graph-scene-turned"; // how to move a scene is said until it has been done once
  const FOLDED = "graph-scene-key-folded";
  let solid = null;

  const make = (tag, props = {}, ...inside) => {
    const made = Object.assign(document.createElement(tag), props);
    made.append(...inside);
    return made;
  };
  const line = (view) => {
    const said = S.said[view.kind]({ tree: { solid: view } });
    return said[0].toUpperCase() + said.slice(1);
  };
  const day = (ms) => new Date(ms).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
  const named = (i) => s.nodes[i].preview || "Untitled";
  const most = (list, of) => list.reduce((best, i) => (best === undefined || of(i) > of(best) ? i : best), undefined);
  const biggest = (groups) => [...groups].reduce((best, one) => (one[1].length > best[1].length ? one : best));
  const grouped = (list, of) => {
    const groups = new Map();
    for (const i of list) groups.set(of(i), [...(groups.get(of(i)) || []), i]);
    return groups;
  };
  //: The stretch the spiral was busiest in: a month of the years it shows, a day of the weeks, an hour of the days.
  const stretches = () => ({
    year: { month: "long", year: "numeric" }, month: { day: "numeric", month: "short", year: "numeric" }, week: { weekday: "long", day: "numeric", month: "short" },
    day: { day: "numeric", month: "short", hour: "numeric", ...clockOptions() }, hour: { hour: "numeric", minute: "2-digit", ...clockOptions() },
  });

  //: One thing each scene shows of these notes: `[what it is, which, the notes]`, or nothing where there is nothing to say.
  const FOUND = {
    galaxy: (list, told) => (solid.by === "age"
      ? one("Newest", most(list, (i) => told[i].at))
      : one("Best linked", most(list, (i) => told[i].links), (i) => told[i].links && nounCount(told[i].links, "link"))),
    brain(list, told) {
      const [name, own] = biggest(grouped(list, (i) => told[i].category));
      return ["Biggest part", `${name || "Unfiled"}, ${nounCount(own.length, "note")}`, own];
    },
    islands(list, told) {
      const adrift = list.filter((i) => !told[i].links);
      return adrift.length
        ? ["On the water", nounCount(adrift.length, "unlinked note"), adrift]
        : one("Highest", most(list, (i) => told[i].links), (i) => nounCount(told[i].links, "link"));
    },
    city: (list, told) => one("Tallest", most(list, (i) => told[i].words), (i) => told[i].words && nounCount(told[i].words, "word")),
    spiral(list, told) {
      const words = stretches()[solid.stair];
      if (!words) return one("Latest", most(list, (i) => told[i].at));
      const [when, own] = biggest(grouped(list, (i) => new Date(told[i].at).toLocaleString(undefined, words)));
      if (own.length < 3) return one("Latest", most(list, (i) => told[i].at));
      return ["Busiest", `${when}, ${nounCount(own.length, "note")}`, own];
    },
    ocean: (list, told) => one("Deepest", most(list, (i) => -told[i].at2), (i) => `changed ${day(told[i].at2)}`),
  };
  //: One note and a number of it; no number (a notebook with no links has no best linked note), nothing to say.
  function one(what, i, number = () => day(solid.told[i].at)) {
    const said = i !== undefined && number(i);
    return said ? [what, `${named(i)}, ${said}`, [i]] : null;
  }

  //: The notes a finding lit, put out by a second press and with their scene; a highlight of anyone else's stays. True when
  //: there was one.
  let lit = null;
  function unlight() {
    const mine = lit && graphHighlightIds === lit;
    lit = null;
    if (!mine) return false;
    graphHighlightIds = null;
    applyGraphHighlight();
    return true;
  }

  function show([, , own]) {
    const notes = own.map((i) => s.nodes[i]);
    solid.guest = notes.length === 1 ? notes[0].id : null;
    if (notes.length === 1) return solid.look(notes[0], 1.5);
    if (unlight()) return;
    graphHighlightIds = lit = new Set(notes.map((node) => node.id));
    applyGraphHighlight();
    if (solid.kind === "islands") solid.frame();
    else solid.frame(false, notes);
  }
  function button(name, glyph, run, ...inside) {
    const icon = make("i", { className: `ph ph-${glyph} ph-lead` });
    icon.setAttribute("aria-hidden", "true");
    const made = make("button", { type: "button", className: "ghost small" }, icon, name, ...inside);
    made.addEventListener("click", run);
    return made;
  }
  //: Back to the layout this scene was opened from, by the picker itself, so everything that hears it hears this.
  function back() {
    const picker = document.getElementById("graph-layout");
    picker.value = enhanceSelect.groups.scenes.before();
    picker.dispatchEvent(new Event("change", { bubbles: true }));
    document.getElementById("graph-box").focus({ preventScroll: true });
  }
  const hint = () => (matchMedia("(pointer: coarse)").matches ? "Drag to turn, pinch to come nearer, tap a note to open it." : "Drag to turn, scroll to come nearer, press a note to open it.");

  let again = 0;
  function fill() {
    const at = [...el.querySelectorAll("button")].indexOf(document.activeElement);
    const picker = document.getElementById("graph-layout");
    const title = (value) => [...picker.options].find((option) => option.value === value).textContent;
    const list = solid.told.map((_, i) => i).filter((i) => GC.gcIsNote(s.nodes[i]) && GC.gcVisibleAtTime(s.nodes[i], s));
    const found = list.length ? FOUND[solid.kind](list, solid.told) : null;
    const row = make("div", { className: "graph-scene-key-acts" });
    if (found) {
      const what = make("span", { textContent: found[1] });
      what.className = "graph-scene-key-found";
      what.dataset.holdsNotebook = "";
      row.append(button(`${found[0]}: `, "crosshair", () => solid && show(found), what));
      row.firstChild.title = "Show it in the scene";
    }
    if (list.length) row.append(button("Tour", "play", () => S.tour.start()));
    const home = button(`Back to ${title(enhanceSelect.groups.scenes.before())}`, "arrow-u-up-left", back);
    home.classList.add("graph-scene-key-home");
    const more = make("div", { className: "graph-scene-key-more" }, make("p", { textContent: line(solid) }));
    if (!prefs.get(TURNED, null)) more.append(make("p", { className: "muted graph-scene-key-hint", textContent: hint() }));
    if (row.children.length) more.append(row);
    el.fold = button("", "caret-up", () => {
      prefs.set(FOLDED, el.classList.contains("folded") ? null : "1");
      fold(!el.classList.contains("folded"));
    });
    el.fold.classList.add("icon-only");
    el.replaceChildren(make("strong", { textContent: title(solid.kind) }), home, el.fold, more);
    fold(el.classList.contains("folded"));
    if (at >= 0) el.querySelectorAll("button")[at]?.focus({ preventScroll: true }); // filled again under a hand on the keys
  }
  //: Folded it is the scene's name, the way back and the way to open it.
  function fold(on) {
    el.classList.toggle("folded", on);
    el.fold.title = on ? "What this view shows" : "Fold this away";
    el.fold.setAttribute("aria-label", el.fold.title);
    el.fold.setAttribute("aria-expanded", String(!on));
    el.fold.firstChild.className = `ph ph-caret-${on ? "down" : "up"}`;
  }
  //: Shown with the legend and put away with it (the Legend row of the bar's menu).
  function place() {
    const away = !solid || document.querySelector(".graph-legend-row").classList.contains("legend-collapsed");
    el.classList.toggle("hidden", away);
  }

  S.key = {
    line,
    settle(next) {
      const other = solid?.kind !== next.kind;
      solid = next;
      if (other) unlight();
      if (other) el.classList.toggle("folded", prefs.get(FOLDED, null) === "1");
      fill();
      place();
      if (other && !s.userZoomed) solid.frame();
    },
    //: The time slider moved, or a note changed: what it found is found again once that has come to rest.
    changed() {
      clearTimeout(again);
      again = setTimeout(() => solid && fill(), 250);
    },
    //: Where the key stands on the map, while it is up.
    box() {
      if (el.classList.contains("hidden") || el.closest?.(".graph-overlay") === null) return null; // beside the map, or under it
      const [box, map] = [el.getBoundingClientRect(), s.canvas.getBoundingClientRect()];
      return { right: box.right - map.left, bottom: box.bottom - map.top, across: box.width > map.width * 0.6 };
    },
    //: How far down it reaches where it lies right across the map (a phone), for a fit to keep the scene under it.
    under() {
      const box = S.key.box();
      return box?.across ? Math.max(0, box.bottom) : 0;
    },
    //: A hand is turning the scene. How to do so is known then, and is not said again; and where the key lies right across
    //: the map it folds out of the way.
    turned() {
      if (S.key.under()) fold(true);
      if (prefs.get(TURNED, null)) return;
      prefs.set(TURNED, "1");
      el.querySelector(".graph-scene-key-hint")?.remove();
    },
    leave() {
      solid = null;
      unlight();
      place();
      el.replaceChildren();
    },
  };
  document.getElementById("graph-legend-toggle").addEventListener("click", () => queueMicrotask(place));
  //: The lock empties the note's name; it is said again when the notebook is back.
  document.addEventListener("lockscreen", () => {
    if (solid && document.getElementById("lock-overlay").classList.contains("hidden")) fill();
  });
})();
