// graph-scene-menu.js: the Layout picker's Scenes group, each choice a small picture of this notebook drawn in that
// scene (`Graph3d.picture`) over its name. In the `graph` bundle: the picker is on that tab alone, and the group must
// be in its grid the moment the menu opens. The rows stay the select menu's own options; only their look and their
// keys are this file's.
(() => {
  //: The pictures made for the map as it is, kept so a second opening draws nothing.
  const cache = new Map();
  let stamp = "";
  let paint = null; // the colour tokens they were painted with: a theme or accent change hands out a new object
  let run = 0; // the opening being drawn; a newer one, or a lock, ends the older

  const idle = (work) => (window.requestIdleCallback ? requestIdleCallback(work, { timeout: 600 }) : setTimeout(work, 60));
  const locked = () => !document.getElementById("lock-overlay").classList.contains("hidden");

  function current() {
    const kit = window.GraphCanvasKit;
    const map = kit?.gcTab;
    const now = [document.documentElement.dataset.theme, map?.epoch, map?.timeCutoff, map?.nodes?.length || 0].join("|");
    if (now !== stamp || kit?.s.gcTokens !== paint) cache.clear();
    stamp = now;
    paint = kit?.s.gcTokens;
  }

  function show(frame, canvas) {
    canvas.className = "scene-canvas";
    frame.replaceChildren(canvas);
  }

  //: One that cannot be drawn leaves its name to press, and the rest still come.
  function picture(kind, frame) {
    try {
      return window.Graph3d?.picture?.(kind, frame.clientWidth, frame.clientHeight);
    } catch (error) {
      console.warn(error);
      return null;
    }
  }

  //: One picture per idle moment, only while the menu is open: the menu is on the screen before the first is asked for.
  function draw(waiting, menu) {
    const mine = ++run;
    let made = false;
    const open = () => mine === run && !menu.classList.contains("hidden") && !locked();
    //: The pictures' own painter holds graphics memory; a scene on the map behind has another, and keeps it.
    const free = () => {
      if (made) window.Graph3d?.pictureDone?.();
    };
    const next = () => {
      if (!open()) return free();
      const [kind, frame] = waiting.shift() || [];
      if (!kind) return free();
      ensureModule("graph3d").then(() => {
        if (!open()) return free();
        current();
        const canvas = cache.get(kind) || picture(kind, frame);
        if (canvas) {
          made = true;
          cache.set(kind, canvas);
          show(frame, canvas);
        }
        idle(next);
      });
    };
    idle(next);
  }

  //: Left and right move by one, up and down by a row; past an edge the key lands on the menu's next option.
  function keys(event, grid, menu) {
    const tiles = [...grid.querySelectorAll("[role='option']")];
    const at = tiles.indexOf(event.target);
    const across = tiles.filter((tile) => tile.offsetTop === tiles[0].offsetTop).length;
    const step = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -across, ArrowDown: across }[event.key];
    if (at < 0 || !step || event.altKey || event.ctrlKey || event.metaKey) return;
    event.preventDefault();
    event.stopPropagation();
    let to = tiles[at + step];
    if (!to) {
      const all = [...menu.querySelectorAll("[role='option']")];
      to = all[(all.indexOf(tiles[step > 0 ? tiles.length - 1 : 0]) + Math.sign(step) + all.length) % all.length];
    }
    focusMenuItem(to, menu);
  }

  //: The working layout a scene was opened from, for the way back on the scene's key (graph-3d-key.js).
  const picker = document.getElementById("graph-layout");
  const flat = () => (graphLayout.scenes.includes(picker.value) ? null : picker.value);
  let before = flat() || "force";
  const seen = () => {
    //: The menu reads its options as it opens: a new scene is off it until it is asked for (`LOOK.offered`).
    for (const option of picker.options) if (graphLayout.scenes.includes(option.value)) option.hidden = !LOOK.offered("scene", option.value, picker.value);
    return (before = flat() || before);
  };
  picker.addEventListener("change", seen);

  //: Handed the group's label once its rows stand after it: they move into a box of their own that the label names.
  (enhanceSelect.groups ||= {}).scenes = (label, select, menu) => {
    seen(); // a layout set without a `change`, as a saved view does
    const box = document.createElement("div");
    box.className = "select-group scene-grid";
    box.setAttribute("role", "group");
    box.setAttribute("aria-label", label.textContent);
    label.setAttribute("aria-hidden", "true");
    const grouped = [label];
    while (grouped.at(-1).nextSibling) grouped.push(grouped.at(-1).nextSibling);
    box.append(...grouped);
    menu.append(box);
    box.addEventListener("keydown", (event) => keys(event, box, menu));
    current();
    const waiting = [];
    for (const row of box.querySelectorAll("[role='option']")) {
      const kind = row.dataset.value;
      const name = document.createElement("span");
      name.className = "scene-name";
      name.textContent = row.textContent;
      //: Its size is the sheet's, so a picture arriving moves nothing. A panel of the notebook's own words (the lock empties it).
      const frame = document.createElement("span");
      frame.className = "scene-picture";
      frame.setAttribute("aria-hidden", "true");
      frame.setAttribute("data-holds-notebook", "");
      const mark = document.createElement("i");
      mark.className = "ph ph-check-circle scene-mark";
      mark.setAttribute("aria-hidden", "true");
      row.replaceChildren(frame, name, mark);
      if (cache.has(kind)) show(frame, cache.get(kind));
      else waiting.push([kind, frame]);
    }
    //: After the caller has opened the menu, which is what "open" below reads.
    queueMicrotask(() => waiting.length && draw(waiting, menu));
  };

  //: The pictures are the notebook's: the lock drops them and shuts the menu that shows them.
  document.addEventListener("lockscreen", () => {
    if (!locked()) return;
    run += 1;
    cache.clear();
    for (const frame of document.querySelectorAll(".scene-picture")) frame.replaceChildren();
    if (document.querySelector(".scene-grid")?.closest(".select-menu:not(.hidden)")) closeActionMenus();
  });
  enhanceSelect.groups.scenes.before = seen;
})();
