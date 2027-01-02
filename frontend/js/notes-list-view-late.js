// notes-list-view-late.js: functions of notes-list-view.js that only lazy files call (L-general-153: boot bytes in functions nothing runs before a gesture).
// Moved out for the boot gzip budget; listed first in every bundle (lazy-entries.js, app.js) that carries one of their callers.

//: **The rows are reachable by keyboard** (INBOX 432: a Tab walk reached
//: only their ⋯ buttons). Each row is one tab stop that Enter or Space
//: chooses, and the arrows walk the list, as a sidebar does in every
//: notes app.
function wireSidebarRowKeys(li) {
  li.tabIndex = 0;
  //: A row says what it is (L-ui-modernisation-327: a screen reader read "list item"). A tree item, not an
  //: option, because a row can hold its own ⋯ menu button, which an option may not.
  li.setAttribute("role", "treeitem");
  li.addEventListener("keydown", (event) => {
    if (event.target !== li) return;
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      li.click();
      requestAnimationFrame(() => $("category-list").querySelector('li[aria-current="true"]')?.focus());
    } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      const next = event.key === "ArrowDown" ? li.nextElementSibling : li.previousElementSibling;
      next?.focus();
    } else if (event.key === "Home" || event.key === "End") {
      event.preventDefault();
      const rows = li.parentElement.children;
      rows[event.key === "Home" ? 0 : rows.length - 1]?.focus();
    } else if (event.key === "ArrowRight") {
      const menu = li.querySelector(".category-actions button");
      if (menu) {
        event.preventDefault();
        menu.focus();
      }
    }
  });
  //: And back: Left or Escape on the row's ⋯ returns to its row.
  li.addEventListener("keydown", (event) => {
    if (event.target === li || !event.target.closest?.(".category-actions")) return;
    if (event.key === "ArrowLeft" || (event.key === "Escape" && event.target.getAttribute("aria-expanded") !== "true")) {
      event.preventDefault();
      li.focus();
    }
  });
}

function categoryMenuItems(meta, { inPanel = false } = {}) {
  const inIt = (e) => noteListed(e) && (e.category === meta.name || (e.also_in || []).includes(meta.name));
  const out = (how) => ensureModule("skills").then(() => downloadBlob.rows(how, allEntries.filter(inIt), meta.name));
  const items = [
    { label: "ph:pencil-simple Rename…", title: `Rename ${meta.name}`, run: () => renameCategory(meta, meta.name) },
    { label: "ph:palette Colour and icon…", title: `Choose how ${meta.name} looks`, run: () => openCategoryLook([meta]) },
    { label: "ph:arrows-merge Merge into…", title: `Merge ${meta.name} into another`, run: () => mergeCategoryFromPanel(meta) },
    { label: "ph:arrows-split Split…", title: `Split ${meta.name} in two`, run: () => splitCategoryFromPanel(meta) },
    { label: "ph:download-simple Download .md", title: "Save its notes as markdown files", group: "out", run: () => out("md") },
    { label: "ph:printer Print or save as PDF", title: "Print its notes, or save a PDF", group: "out", run: () => out("print") },
    { label: "ph:globe Save as a web page", title: "One page that opens in any browser", group: "out", run: () => out("web") },
    { label: "ph:trash Delete…", title: `Delete ${meta.name}; its notes are kept`, danger: true, group: "danger", run: () => deleteCategoryFromPanel(meta) },
    { label: "ph:sliders-horizontal Manage categories", title: "Open the panel with every category", group: "all", run: () => openManageCategories(meta.name) },
  ];
  //: Inside the panel itself, "Manage categories" opened a second copy over
  //: the first (reported at release).
  return inPanel ? items.filter((item) => item.group !== "all") : items;
}

//: **Dragging a note onto a category** in the sidebar moves it there, with
//: the same undo. What is dragged is the note's category label (its chip in
//: the card's meta line, `text/x-memorymap-note`): the card itself is not
//: draggable, because a draggable card would steal every text selection
//: made in it.
function wireCategoryDropTarget(li, category) {
  li.addEventListener("dragover", (event) => {
    if (!event.dataTransfer?.types?.includes("text/x-memorymap-note")) return;
    event.preventDefault();
    li.classList.add("is-drop-target");
  });
  li.addEventListener("dragleave", () => li.classList.remove("is-drop-target"));
  li.addEventListener("drop", async (event) => {
    li.classList.remove("is-drop-target");
    const id = Number(event.dataTransfer?.getData("text/x-memorymap-note"));
    if (!id) return;
    event.preventDefault();
    await moveNotesToCategory([id], category);
  });
}

//: A property's value as a filter (the owner, 2026-10-10: "is it possible to
//: add and customise the metadata a little more??"): `prop:key=value`, the
//: key and the value quoted when they have a space (query.py's `_TOKEN`), a [[note]] by name.
function propQuery(key, value) {
  const v = wikiLinks.name(value).replace(/"/g, "");
  return `prop:${/\s/.test(key) ? `"${key}"` : key}=${/[\s=<>!]/.test(v) ? `"${v}"` : v}`;
}

//: **A list comes back as the rows that were on screen** (L-general-553): hidden with every row the window had built, 15
//: where 8 fit and 40 once it had been scrolled, its next arrival styled and laid out all of them before it could be shown.
//: The rows off screen keep their place and height and skip their contents (`contain-intrinsic-height`,
//: 01-forms-settings.css), and are let back two a frame once the list is seen. `grid` is a list no window keeps (the Library's
//: cards, `renderLibrary`): it says here itself that it was hidden or came back.
//: **Under the Settings window** they skip too, from the first press on a setting until it closes (`rest`, `back`;
//: L-general-8555): a new text size styled and laid out a page of cards nobody could see.
windowRows.lead = (info, stays, root, grid = null) => {
  const under = () => document.body.classList.contains("settings-open");
  const shown = () => (grid || root).checkVisibility();
  const rows = new Set(); //: `grid`'s
  const waiting = new Set();
  const away = new WeakSet(); //: the rows last seen off screen; one not reported yet is shown
  const show = (li) => (waiting.delete(li), li.style.removeProperty("content-visibility"));
  const eye = new IntersectionObserver((seen) => {
    if (!shown()) return grid && hide(rows);
    if (grid) wake();
    for (const { target, isIntersecting } of seen) {
      away[isIntersecting ? "delete" : "add"](target);
      if (isIntersecting) show(target);
      if (!target.isConnected) eye.unobserve(target);
    }
  }, { root, rootMargin: "120px 0px" });
  let built = rows; //: what `rest` hides: the window's own set, or `grid`'s
  function see(live) {
    if (!grid) built = live;
    for (const li of live) eye.observe(li), grid && rows.add(li);
  }
  function hide(live) {
    for (const li of live) {
      if (!away.has(li) || li.tabIndex === 0 || stays(li)) continue;
      li.style.contentVisibility = "hidden";
      waiting.add(li);
    }
  }
  let framed = false;
  function wake() {
    if (under()) return;
    for (const li of [...waiting].slice(0, 2)) show(li);
    if (framed || !waiting.size) return;
    framed = true;
    afterFrames(() => ((framed = false), shown() && wake()), 1);
  }
  const lead = { see, hide, show, wake, stop: () => (windowRows.lead.all.delete(lead), eye.disconnect()) };
  lead.rest = () => shown() && hide(built);
  windowRows.lead.all.add(lead);
  return lead;
};
windowRows.lead.all = new Set();
windowRows.lead.rest = () => document.body.classList.contains("settings-open") && windowRows.lead.all.forEach((lead) => lead.rest());
windowRows.lead.back = () => windowRows.lead.all.forEach((lead) => lead.wake());

//: **Cards is a gallery** (L-ui-modernisation-414, the owner 2026-12-12: "like the library view or smth ... a
//: more gallery view instead of stacked vertically"). Where the list holds two `CARD_MIN_REM` cards it becomes a
//: grid of 1px rows and script places every child (the dashboard's spans, dashboard.js `sizeDashWidgets`): a
//: thread, a note with the replies under it, is one group, and group g goes in column g mod n under what that
//: column holds. So the top row is the n newest and reading runs left to right, as in the Library ("Cards in
//: reading order", library-doc-types.js: CSS columns read down a column first). A card's column follows from its
//: place in the list alone, so a card that grows (a picture loading, a body filling in) moves only the cards
//: under it, never another column's (the dashboard's reshuffle, L-general-445). The window's shells sit where
//: their cards will be and a run spans every column over the rows its notes take, so the observer opens each
//: where it is. One column (a phone, a narrow window) and Rows are the plain list, untouched.
//: Three parts: the arithmetic, the placing, and what asks for a placing.
noteWindow.masonry = (() => {
  //: How many `min`-wide cards fit across `width` with `gap` between them (0 while the list is unmeasured).
  function count(width, min, gap) {
    return width > 0 && min > 0 ? Math.max(1, Math.floor((width + gap) / (min + gap))) : 0;
  }

  //: Pieces in list order (`[[height, depth], ...]` per child, a run's per note; null for one that takes no
  //: place) to `{ col, top, h }` in px: `col` 1-based, 0 for a run across every column.
  function plan(pieces, cols, gap) {
    const tops = new Array(cols).fill(0);
    let group = -1;
    return pieces.map((piece) => {
      if (!piece?.length) return null;
      let lo = Infinity;
      let hi = 0;
      let col = 0;
      for (const [h, depth] of piece) {
        if (!depth || group < 0) group++;
        col = group % cols;
        lo = Math.min(lo, tops[col]);
        tops[col] += Math.ceil(h) + gap;
        hi = Math.max(hi, tops[col] - gap);
      }
      return { col: piece.length === 1 ? col + 1 : 0, top: lo, h: Math.max(1, hi - lo) };
    });
  }
  const state = { list: null, box: null, cols: 1, fit: 0, gap: 0, heights: new WeakMap(), at: new WeakMap(), index: new Map(), indexed: null, watched: new Set(), due: false };
  return { count, plan, state };
})();

//: The placing: every child from the heights known now, with no layout read.
Object.assign(noteWindow.masonry, (() => {
  const { plan, state } = noteWindow.masonry;
  const CARD_GUESS = 132;

  //: The least card width (`CARD_MIN_REM`) in px, and the gap between cards (`--space-3`, the card's own margin in
  //: one column).
  function tokens(list) {
    const min = CARD_MIN_REM * prefs.rootPx();
    if (!list.style.columnGap) list.style.columnGap = "var(--space-3)";
    return { min, gap: Math.round(parseFloat(getComputedStyle(list).columnGap) || 8) };
  }

  //: What one child stands for: a run its notes, a lifted card (display none while dragged) nothing.
  function pieceOf(el, items, cursor, guess) {
    const known = noteWindow.heights;
    if (el.classList.contains("row-run")) {
      const part = [];
      const to = Math.min(items.length, cursor + (Number(el.dataset.run) || 0));
      for (let k = cursor; k < to; k++) part.push([known.get(items[k][0].id) || guess, items[k][1]]);
      return { piece: part, next: to };
    }
    const i = el.dataset.id ? state.index.get(Number(el.dataset.id)) : undefined;
    const next = i === undefined ? cursor : i + 1;
    if (el.style.display === "none") return { piece: null, next };
    const shell = el.classList.contains("row-shell");
    //: A card not yet measured takes its learned height: the observer reports it before the frame paints.
    const h = (!shell && (state.heights.get(el) || parseFloat(el.style.height))) || known.get(Number(el.dataset.id)) || guess;
    return { piece: [[h, i === undefined ? 0 : items[i][1]]], next };
  }

  function put(el, at, spacer) {
    const col = at.col ? String(at.col) : "1 / -1";
    const row = `${at.top + 1} / span ${Math.ceil(at.h)}`;
    if (el.style.gridColumn !== col) el.style.gridColumn = col;
    if (el.style.gridRow !== row) el.style.gridRow = row;
    if (spacer && el.style.height !== `${Math.ceil(at.h)}px`) el.style.height = `${Math.ceil(at.h)}px`;
    state.at.set(el, at.col);
  }

  function pack() {
    const list = state.list;
    if (!list?.isConnected || state.cols < 2) return;
    const items = (noteWindow.list === list && noteWindow.items) || [];
    if (state.indexed !== items) {
      state.index = new Map(items.map(([entry], i) => [entry.id, i]));
      state.indexed = items;
    }
    let sum = 0;
    for (const h of noteWindow.heights.values()) sum += h;
    const guess = noteWindow.heights.size >= 3 ? sum / noteWindow.heights.size : CARD_GUESS;
    const kids = [...list.children];
    const pieces = [];
    let cursor = 0;
    for (const el of kids) {
      const { piece, next } = pieceOf(el, items, cursor, guess);
      pieces.push(piece);
      cursor = next;
    }
    plan(pieces, state.cols, state.gap).forEach((at, n) => at && put(kids[n], at, kids[n].classList.contains("row-shell")));
  }

  //: The grid on or off. Off after it was on asks for a redraw: the shells and runs wear the gallery's heights.
  function set(cols) {
    const list = state.list;
    const was = state.cols;
    state.cols = cols >= 2 ? cols : 1;
    if (state.cols >= 2) {
      Object.assign(list.style, { display: "grid", gridTemplateColumns: `repeat(${state.cols}, minmax(0, 1fr))`, gridAutoRows: "1px", rowGap: "0", alignItems: "start" });
      pack();
      return false;
    }
    if (was < 2) return false;
    for (const name of ["display", "gridTemplateColumns", "gridAutoRows", "rowGap", "alignItems"]) list.style[name] = "";
    for (const el of list.children) {
      el.style.gridColumn = "";
      el.style.gridRow = "";
    }
    return true;
  }
  return { tokens, pack, set };
})());

//: What asks for a placing: two jobs in the one resize phase (prefs.js `observeSize`, DESIGN.md's recipe index),
//: whose reads run in the shared observer's report after the frame's layout, and `changed()`, which every writer
//: of the list's rows calls (the window's fills and folds, a card redrawn in place, a held note, the drag's gap):
//: no observer of the list's own, so it adds no wake source (tests/test_frontend_wake_sources.py).
Object.assign(noteWindow.masonry, (() => {
  const { count, state, tokens, pack, set } = noteWindow.masonry;
  const wanted = () => (notesViewMode === "gallery" ? state.fit : 1);
  //: A card's height, learned; the cards are placed again from what is known.
  const cardJob = {
    read(entries) {
      for (const entry of entries || []) {
        const h = entry.borderBoxSize?.[0]?.blockSize ?? entry.contentRect.height;
        if (h && !entry.target.classList.contains("row-shell")) state.heights.set(entry.target, h);
      }
    },
    write: () => pack(),
  };
  //: The Notes column's width: how many cards fit across it, and the grid on or off to match.
  const widthJob = {
    read() {
      const width = state.list?.isConnected ? state.list.clientWidth : 0;
      return width ? { width, ...tokens(state.list) } : null;
    },
    write(seen) {
      if (!seen) return pack();
      state.gap = seen.gap;
      state.fit = count(seen.width, seen.min, seen.gap);
      if (wanted() === state.cols) return pack();
      if (set(wanted())) resizeNextFrame({ write: () => renderEntries() });
    },
  };
  //: The rows watched follow the rows there are.
  function watch() {
    for (const el of state.watched) {
      if (el.parentElement === state.list) continue;
      observeSize.stop(el, cardJob);
      state.watched.delete(el);
    }
    for (const el of state.list?.children || []) {
      if (state.watched.has(el)) continue;
      observeSize(el, cardJob);
      state.watched.add(el);
    }
  }
  //: Once per task, after the writes that asked: a microtask, before the frame paints.
  function changed() {
    if (state.due || !state.list) return;
    state.due = true;
    queueMicrotask(() => {
      state.due = false;
      watch();
      pack();
    });
  }
  //: Before every draw of the list (`renderEntries`): the view's grid on or off, so the window measures its
  //: first rows at the width they will have.
  function sync(list) {
    if (typeof ResizeObserver !== "function") return;
    if (state.list !== list) {
      if (state.box) observeSize.stop(state.box, widthJob);
      //: The width is watched on the Notes column, the scroller, whose box never grows with the list: watching
      //: the list (or its parent) reported its height after every pack, a resize loop the browser warns about.
      Object.assign(state, { list, box: notesScroller(list) || list.parentElement, cols: 1, fit: 0 });
      observeSize(state.box, widthJob);
    }
    watch();
    set(wanted());
  }
  //: The column a child was placed in (0 for a run, undefined in one column): the arrow keys walk it.
  const colOf = (el) => (state.cols >= 2 ? state.at.get(el) : undefined);
  return { sync, changed, colOf };
})());

