// dashboard-widgets.js: dashboard widget list and layout, out of dashboard.js (L-world-class-914 size cap).
// Classic script, loaded right after dashboard.js, so top-level order is unchanged.

//: What a drawn dashboard was drawn from, for the warm visit's change check.
renderDashboard.seen = (shape) => {
  let stamp = "";
  for (const e of allEntries) if ((e.edited_at || "") > stamp) stamp = e.edited_at;
  return `${activeSpaceId()}|${allEntries.length}|${stamp}|${shape}`;
};
//: **A warm visit with nothing new keeps what it drew** (L-general-504: 16
//: requests, the greeting, menus and every widget body rebuilt on each
//: visit). A write (`notebook-written` empties `drawn`), a note changed
//: elsewhere (the notes' stamp), another space or layout, or a minute gone
//: draws it again.
renderDashboard.fresh = () => {
  const grid = $("dash-grid");
  const last = renderDashboard.drawn;
  return !!last && !!grid.querySelector(".dash-widget") && !grid.classList.contains("dash-filling")
    && last.seen === renderDashboard.seen(dashGridShape(dashLayout())) && Date.now() - last.at < 60_000;
};
document.addEventListener("notebook-written", () => { renderDashboard.drawn = null; });
//: **The grid's width is a sizing too** (L-ui-modernisation-477). The cards' own placements (`grid-column: 4 / span 1`, a
//: row start) make implicit tracks, so a window resized from 1440 to 390 kept four columns of 28px widgets, and 2560 to
//: 1440 kept five. The grid's box is on the sizing job with the cards; a new width lets the cards' placements go for
//: the read (the write places them all again), and a report of the grid's height alone, the sizing's own doing, asks
//: for nothing. The layout's saved `columns` are only read.
sizeDashWidgets.letGo = (grid, cards) => {
  if (grid.clientWidth !== sizeDashWidgets.width) for (const card of cards) card.style.gridArea = "";
  sizeDashWidgets.width = grid.clientWidth;
  return cards;
};
sizeDashWidgets.held = (entries, grid) =>
  Boolean(entries?.length) && entries.every((entry) => entry.target === grid) && grid.clientWidth === sizeDashWidgets.width;

//: A dashboard nobody is looking at asks for nothing (L-general-520: five reads, stats, reminders, patterns,
//: today-line and goals, landed after a press on another tab, from a render still in its widget loop). `render`
//: stops before it starts and between two slices; the grid stays `dash-filling`, so the return (`switchTab`
//: asks for a refresh) draws it whole.
//: Home adapts (dash-home.js): the learned order, asked for before the first draw.
renderDashboard.home = async () => (await lazyScript("/js/dash-home.js")) && dashLayout.home.load();
//: A widget that paints category colours waits for them, though never past what the page itself waits.
renderDashboard.coloured = async () => {
  let late;
  await Promise.race([loadCategories.first, new Promise((resolve) => { late = setTimeout(resolve, PAGE_LATE_MS); })]);
  clearTimeout(late);
  renderDashboard.coloured.painted = true;
};
renderDashboard.away = () => $("tab-dashboard")?.classList.contains("hidden") === true;

async function renderDashboard({ refresh = false } = {}) {
  // The saved layout lives in preferences, after a page reload this can run
  // before startApp has fetched them. `loadPreferences` (settings-panes.js) is the shared
  // reader: the cache if it is filled, otherwise the request already in flight,
  // which on a cold start is startApp's own. It used to be a second
  // `GET /preferences` here, and the dashboard is the first tab, so a cold
  // start made it every time (WORLD_CLASS_PLAN A2).
  //: The catalogue (app-features.js) loads beside the preferences, for Quick access.
  lazyScript("/js/app-features.js");
  await loadPreferences().catch(() => null);
  await renderDashboard.home();
  if (refresh && renderDashboard.fresh()) return;
  if (renderDashboard.away()) return void (renderDashboard.drawn = null);
  if (dashEditMode) await lazyScript("/js/dash-edit.js");
  const dashYield = mountWidgetBody.yield;
  renderDashboardGreeting();
  //: Three tasks, not one (L-world-class-354): the greeting, the menus and
  //: the grid were 74 ms of one 119 ms boot microtask at 4x CPU. The grid
  //: below is rebuilt without a pause from `replaceChildren` on, so two
  //: renders that overlap here still leave one set of cards.
  await dashYield();
  //: Each of the four is 14 to 17 ms at 4x CPU, so a task each (L-world-class-363: together 56 ms).
  renderQuickLinks();
  await dashYield();
  renderDashMore();
  await dashYield();
  wireDashDensity();
  await dashYield();
  renderFirstStepsLazy();
  await dashYield();
  const grid = $("dash-grid");
  const layout = dashLayout();
  sizeDashWidgets.pins = { ...layout.columns };
  const shape = dashGridShape(layout);
  //: Not while a full draw is still filling: its settle is what shows the grid.
  renderDashboard.drawn = { seen: renderDashboard.seen(shape), at: Date.now() };
  renderDashboard.load = _entriesLoadGeneration;
  if (refresh && grid.dataset.shape === shape && grid.querySelector(".dash-widget") && !grid.classList.contains("dash-filling")) {
    refreshDashWidgets(grid);
    return;
  }
  grid.dataset.shape = shape;
  //: The render that last emptied the grid owns it: an older one that wakes from a yield in the widget loop stops there.
  const gen = (renderDashboard.gen = (renderDashboard.gen || 0) + 1);
  grid.replaceChildren();
  //: Unseen while its widgets draw and their spans settle, then faded in
  //: whole (`dashSettled` below; `.dash-filling`, 07-whiteboard-misc.css).
  grid.classList.add("dash-filling");
  $("dash-editbar").classList.toggle("hidden", !dashEditMode); // only while editing
  const drawing = [];

  // A brand-new notebook filled this grid with a dozen cards each politely
  // saying it had nothing to show. Every message was fine on its own; together
  // they made a working app look broken on the day someone starts using it.
  // No widgets until there is anything to show, which is the first note; the
  // first steps above the grid say what to do instead (`renderFirstStepsLazy`).
  // `entriesEverLoaded` and not just the length: before the first GET /entries
  // comes back these are indistinguishable, and guessing "empty" paints the
  // brand-new-notebook card over a notebook full of notes.
  //: The one widget that needs no notes stays (unslop 1103, 20): the first screen was
  //: 349px of nothing under the steps, and Quick capture is the first thing to do.
  const bare = entriesEverLoaded && !allEntries.length && !dashEditMode;
  const offPage = renderDashboard.putAway(layout, bare);

  //: A task boundary every DASH_SLICE_MS of widgets (L-world-class-363: the loop was one 85 ms task at 4x CPU).
  const DASH_SLICE_MS = 12;
  let sliceStart = performance.now();
  for (const name of layout.order) {
    if (offPage.includes(name)) continue;
    if (bare && name !== "capture") continue;
    if (performance.now() - sliceStart > DASH_SLICE_MS) {
      await dashYield();
      if (gen !== renderDashboard.gen) return;
      if (renderDashboard.away()) return void (renderDashboard.drawn = null);
      sliceStart = performance.now();
    }

    const widget = DASH_WIDGETS[name];
    const card = document.createElement("section");
    card.className =
      "card dash-widget" + (layout.wide.includes(name) ? " wide" : "");
    card.dataset.widget = name;

    renderDashboard.head(card, widget, name);

    const body = document.createElement("div");
    body.className = "dash-body";
    card.appendChild(body);
    // Promise.resolve() so a synchronous renderer can't break the whole
    // dashboard loop, and a throwing one only spoils its own card.
    drawing.push(mountWidgetBody(widget, body));

    if (dashEditMode) renderDashboard.draggable(card, name, grid);
    grid.appendChild(card);
  }
  //: Every widget put away: the page says so, with the way to put one back.
  if (!bare && !drawing.length) dashEmpty(grid, "No widgets on your dashboard.", { label: "ph:squares-four Widgets", run: "widgets" });
  grid.ondragover = dashEditMode ? renderDashboard.dragOverGrid : null;
  // Pack them once the cards exist; the observer keeps it right as the
  // async widget bodies fill in.
  grid.classList.remove("spans-ready");
  watchDashWidgets();
  //: **When the widgets have drawn** (INBOX 577): each fills after its own
  //: fetch and the grid's spans follow their heights, so the first seconds
  //: of a full dashboard moved its cards about (layout shift 0.12 seen
  //: after the opening curtain had lifted, smooth1005-boot.js on 300 notes).
  //: The opening curtain waits for this (`curtainShell`), 1.2s at most.
  //: Every visit, not only the first: a switch back to the dashboard redrew
  //: the widgets the same way, in view (0.26 on 300 notes, measured).
  const late = new Promise((resolve) => setTimeout(function dashSettleTimeout() { resolve(); }, PAGE_LATE_MS));
  const settled = (window.dashSettled = Promise.race([Promise.allSettled(drawing), late]));
  //: Placed a frame on (INBOX 1591): it reads the grid's box, and read here it laid the whole
  //: page out inside the script that delivered the notes (46ms at 4x); in the frame callback
  //: that layout is the one the frame was going to do anyway. Two frames on, the settle takes
  //: it down, so it is always up before then.
  let outline = null;
  //: What the opening curtain waits for (`curtainShell`): the widgets, and
  //: the hero line and first steps above the grid, which landed after the
  //: curtain lifted in 1 of 16 boots and moved the page 0.053 in view
  //: (L-world-class-879). The same end for all of them: what is later still
  //: fills in its own place.
  window.dashShown = Promise.race([Promise.allSettled([settled, window.dashHeroDrawn, dashLine.steps]), late]);
  //: Not before the page's own outline goes, and then at once: that one can end first (it waits its own while, from an
  //: earlier start), and under the greeting there was nothing until the widgets came (owner, 2026-12-23).
  const mine = () => window.dashSettled === settled && gen === renderDashboard.gen;
  afterFrames(() => pageArrives.with(grid, () => {
    if (mine() && grid.classList.contains("dash-filling")) outline = dashFillingSkeleton(grid, drawing.length);
  }), 1);
  settled.then(() => afterFrames(() => {
    //: A newer draw that emptied the grid shows it itself; one that stopped part way leaves it for the return.
    if (!mine()) return void dashFillingSkeletonDone(outline);
    sizeDashWidgets();
    grid.classList.remove("dash-filling");
    dashFillingSkeletonDone(outline);
  }));
}
//: Every placed card's column (0-based) as its style holds it: the drag starts from these, and the drop saves them,
//: so a drop moves only the card that was dragged (L-general-445: no card moves by itself).
renderDashboard.columnsNow = function dashColumnsNow(grid) {
  const columns = {};
  for (const card of grid.querySelectorAll(".dash-widget")) {
    const col = Number.parseInt(card.style.gridColumn, 10);
    if (col > 0) columns[card.dataset.widget] = col - 1;
  }
  return columns;
};

//: **The column under the pointer, then the place by height** (owner 2026-12-13: "I cant move widgets to the
//: other row??"). The rule this replaced reordered the list by the card under the pointer, and the columns, shared
//: out by count, put the card back where it was. The grid's, not each card's: the space under a short column
//: takes a drop too. In the column: before the first card whose middle is below the pointer, else after its last.
//: A short pause after each move while the grid settles (release: "a complete mess" without it).
renderDashboard.dragOver = function dashDragOverGrid(e, dragged, grid) {
  const now = performance.now();
  if (now < dashDragLockUntil) return;
  const pins = sizeDashWidgets.pins;
  const styles = getComputedStyle(grid);
  const widths = styles.gridTemplateColumns.split(" ").filter(Boolean).map(Number.parseFloat);
  const gap = Number.parseFloat(styles.columnGap) || 0;
  const span = Math.min(widths.length, dragged.classList.contains("wide") ? 2 : 1);
  let x = grid.getBoundingClientRect().left;
  let col = 0;
  for (; col < widths.length - 1 && e.clientX > x + widths[col] + gap / 2; col++) x += widths[col] + gap;
  col = Math.min(col, widths.length - span);
  const inColumn = [...grid.querySelectorAll(".dash-widget")].filter((card) => {
    const at = pins[card.dataset.widget];
    const width = Math.min(widths.length, card.classList.contains("wide") ? 2 : 1);
    return card !== dragged && at !== undefined && at < col + span && col < at + width;
  });
  const below = inColumn.find((card) => {
    const r = card.getBoundingClientRect();
    return e.clientY < r.top + r.height / 2;
  });
  const ref = below || (inColumn.length ? inColumn.at(-1).nextSibling : dragged.nextSibling);
  const name = dragged.dataset.widget;
  if (pins[name] === col && (ref === dragged || ref === dragged.nextSibling)) return;
  pins[name] = col;
  if (ref !== dragged && ref !== dragged.nextSibling) grid.insertBefore(dragged, ref);
  //: Cards are placed by `sizeDashWidgets`, not by the grid's own flow, so a new order is drawn by placing again.
  sizeDashWidgets();
  dashDragLockUntil = now + 220;
};

//: Drag to reorder (edit mode only): the drag starts from every card's column as placed, and the drop saves the
//: order and those columns, so only the dragged card moves (owner 2026-12-13, L-general-445).
renderDashboard.draggable = (card, name, grid) => {
  card.draggable = true;
  card.addEventListener("dragstart", () => {
    dragWidget = name;
    card.classList.add("dragging");
    sizeDashWidgets.pins = renderDashboard.columnsNow(grid);
  });
  card.addEventListener("dragend", async () => {
    card.classList.remove("dragging");
    dragWidget = null;
    const order = [...grid.querySelectorAll(".dash-widget")].map((el) => el.dataset.widget);
    await saveDashLayout(dashLayout.home.lock(name, { ...dashLayout(), order, columns: renderDashboard.columnsNow(grid) }));
  });
};
//: What stays off the page. On a bare notebook only what the person hid: Quick
//: capture is off in the default set, and there it is the one card to draw.
renderDashboard.putAway = (layout, bare) => (bare ? prefsCache?.dashboard_layout?.hidden || [] : layout.hidden);
//: One handler on the grid (a property, so a redraw does not add a second): a drop below a short column lands too.
renderDashboard.dragOverGrid = (e) => {
  e.preventDefault();
  const grid = e.currentTarget;
  const dragged = dragWidget && grid.querySelector(`[data-widget="${dragWidget}"]`);
  if (dragged) renderDashboard.dragOver(e, dragged, grid);
};
//: A redraw that gives the focus back to the card's own control: the grid is `visibility: hidden` until its widgets
//: settle, where nothing takes the focus, so it waits for that and not for a fixed time.
renderDashboard.andFocus = async (name, control = ".kebab-opener") => {
  await renderDashboard();
  await window.dashSettled;
  afterFrames(() => {
    const held = document.activeElement;
    if (held && held !== document.body && !held.matches(".pointer-menu-anchor")) return;
    const card = $("dash-grid").querySelector(name ? `[data-widget="${name}"]` : ".empty-state");
    (card?.querySelector(`.dash-edit-actions ${control}`) || renderDashboard.firstControl(card))?.focus({ preventScroll: true });
  }, 2);
};
renderDashboard.firstControl = (card) => card?.querySelector('button:not(:disabled), a[href], input, [tabindex="0"]') || null;
//: One widget card's head: the title and, while editing, the layout controls (`renderDashboard.tools`, dash-edit.js).
renderDashboard.head = (card, widget, name) => {
  const header = document.createElement("div");
  header.className = "row space-between";
  const title = document.createElement("h2");
  setLabel(title, widget.title);
  header.appendChild(title);
  if (dashEditMode) renderDashboard.tools(header, title, name);
  card.appendChild(header);
};
//: A right-click or a hold on a widget opens its menu (dash-edit.js, fetched by the first). Where the browser's own
//: menu is the right one it stays: a field, a link, a picture, words selected to copy.
renderDashboard.point = (event, x, y) => {
  const name = event.target.closest?.(".dash-widget")?.dataset.widget;
  if (!name || event.defaultPrevented || String(getSelection()).trim()) return;
  if (event.target.closest("input, textarea, select, a[href], .wiki-link, img, canvas, .action-menu")) return;
  event.preventDefault();
  lazyScript("/js/dash-edit.js").then((ok) => ok && renderDashboard.menu(name, x, y));
};
$("dash-grid").addEventListener("contextmenu", (event) => renderDashboard.point(event, event.clientX, event.clientY));
wireLongPress($("dash-grid"), (event, at) => renderDashboard.point(event, at.x, at.y));

//: **While the grid fills unseen, its outline shows** (INBOX 596, the owner:
//: "some skeleton loaders are missing like on the dashboard"). The grid is
//: hidden until its widgets settle (`.dash-filling`, so the cards do not move
//: about in view), which left the page under the greeting empty for up to
//: 1.2s. In its place, cards of `.skeleton` in the grid's own columns, laid
//: over the same box, fading as the grid fades in. Inline styles through the
//: CSSOM because the boot stylesheets are at their cap.
function dashFillingSkeleton(grid, count) {
  document.querySelector(".dash-grid-skeleton")?.remove();
  //: Inside the page that scrolls (`#tab-dashboard` is positioned, 07-whiteboard-misc.css): with `body` as
  //: the host the outline stayed put while the page scrolled (L-ui-modernisation-402). No outline beats one
  //: left behind, so another host draws none.
  const host = grid.offsetParent;
  if (!count || !host || host !== grid.parentElement || pageArrives.over(grid)) return null; //: the page's own outline is up
  const cs = getComputedStyle(grid);
  const outline = document.createElement("div");
  outline.className = "dash-grid-skeleton";
  outline.setAttribute("aria-hidden", "true");
  const columns = Math.max(1, cs.gridTemplateColumns.split(" ").length);
  //: Every read before the first write: the append below dirties the layout, and `grid.offsetTop` read after it
  //: laid the page out a second time (86ms at 4x CPU on 1,200 notes, INBOX 1591). The outline is absolute, so
  //: the grid does not move for it.
  const top0 = grid.offsetTop;
  Object.assign(outline.style, {
    position: "absolute",
    left: `${grid.offsetLeft}px`,
    top: `${top0}px`,
    width: `${grid.offsetWidth}px`,
    maxHeight: `${Math.max(0, innerHeight - grid.getBoundingClientRect().top)}px`,
    overflow: "hidden",
    display: "grid",
    gridTemplateColumns: cs.gridTemplateColumns,
    gap: cs.rowGap === "normal" ? "var(--space-4)" : `${cs.rowGap} ${cs.columnGap}`,
    pointerEvents: "none",
    transition: "opacity var(--motion-base) var(--ease-out)",
  });
  for (let i = 0; i < Math.min(count, columns * 2); i++) outline.appendChild(tabSkeletonPiece({ height: "12rem" }));
  host.appendChild(outline);
  //: Follows the grid while it waits: Quick access and the greeting above it
  //: fill in after this is placed and push the grid down, which left the
  //: placeholder over them with their text showing through (owner,
  //: 2026-10-12). Cheap: two reads and two writes a frame for a second.
  //: By `translate`, which the compositor moves without a layout: writing
  //: `top` here counted as 0.077 of layout shift at boot.
  //: Followed by the grid's own ResizeObserver (`watchDashWidgets`, which also watches what sits above the grid
  //: while the outline is up; L701): its callback runs after the frame's layout, so reading `grid.offsetTop` there
  //: forces nothing. The 80 ms timer read it while the widgets filling in had dirtied the layout, 36 to 44 ms a
  //: read at 4x CPU on 500 notes (INBOX 1419 moved it after a paint; not enough).
  //: The skeleton's follow hangs off the observer (`follow`, and `above` for what it watches), so a new grid drops it.
  const job = dashSizeJob;
  job.follow = {
    read: () => (outline.isConnected ? grid.offsetTop - top0 : null),
    write: (shift) => {
      if (shift === null) return void (job.follow = null);
      if (shift !== undefined) outline.style.translate = `0 ${shift}px`;
    },
  };
  job.above = [];
  for (let el = grid.previousElementSibling; el; el = el.previousElementSibling) job.above.push(el);
  for (const el of job.above) observeSize(el, job);
  return outline;
}

function dashFillingSkeletonDone(outline) {
  if (!outline) return;
  dashSizeJob.follow = null;
  for (const el of dashSizeJob.above) observeSize.stop(el, dashSizeJob);
  dashSizeJob.above = [];
  outline.style.opacity = "0";
  //: Hidden, not removed: taking out a child of `body`, where the outline was, restyled the whole page
  //: through its sibling rules (L603: 6,267 elements, 106ms at 1x, just after the first Notes press).
  //: The next fill removes it, when it shows another.
  setTimeout(() => { outline.style.display = "none"; }, 260);
}

// --- widget picker modal ------------------------------------------------------------
// A dedicated "Widgets" surface (roadmap §26) alongside the inline "Edit
// layout" mode: not a replacement for it. Both read/write the same
// `dashboard_layout` preference through dashLayout()/saveDashLayout() and the
// toggleDashWidget* helpers above; this modal just gives ~17 widgets a
// searchable, browsable list instead of only being reachable by scrolling
// the live grid in edit mode.

//: **A row here is a widget's *state*, not a pair of verbs.**
//:
//: Asked for: "the widgets menu and edit need a redesign". Three things were
//: wrong, and each is a semiotics problem rather than a styling one:
//:
//: 1. Wide was a **flip-label button**, it read "Wide" when narrow and
//:    "Narrow" when wide. A flip label says what pressing it will do and, at
//:    rest, says nothing about what the widget *is*; with nineteen rows you
//:    could not scan the list and see which ones span two columns. It is a
//:    two-state property, so it is now a toggle that stays pressed, with
//:    `aria-pressed` for anyone not looking at it.
//: 2. Remove sat at the same visual weight as Wide, so a destructive action
//:    and a reversible one looked identical. Remove keeps its own accent.
//: 3. **Order could only be changed by dragging the live grid**, unreachable
//:    by keyboard, and invisible from the one screen that lists every widget.
//:    Each row on the dashboard now carries move-up/move-down.
function dashWidgetToggle(label, title, pressed, onClick) {
  const button = smallButton(label, title, onClick);
  button.setAttribute("aria-pressed", String(pressed));
  button.classList.toggle("active", pressed);
  return button;
}

function dashWidgetRow(name, layout) {
  const widget = DASH_WIDGETS[name];
  const hidden = layout.hidden.includes(name);
  const isWide = layout.wide.includes(name);

  const row = document.createElement("div");
  row.className = "dash-widget-row";
  row.dataset.widget = name;

  const main = document.createElement("div");
  main.className = "dash-widget-row-main";
  const title = document.createElement("div");
  title.className = "dash-widget-row-title";
  setLabel(title, widget.title);
  main.appendChild(title);
  if (widget.description) {
    const desc = document.createElement("p");
    desc.className = "dash-widget-row-desc muted";
    desc.textContent = widget.description;
    main.appendChild(desc);
  }
  row.appendChild(main);

  //: **One toggle and one icon cluster, not four boxes.** Reported as one of
  //: two dialogs that are off the modal recipe. Measured before this, on a
  //: dialog listing twenty-four widgets: four controls a row, every one of
  //: them drawing its own resting tint, so the picker rendered 96 tinted
  //: boxes and read as a wall of buttons rather than as a list of widgets.
  //: That is the "everything is a button" complaint in one surface.
  //:
  //: The shape now: "Wide" stays a labelled toggle, because it is a property
  //: of the widget and its state has to be readable without hovering, and
  //: add/remove is a glyph at the row's end, named with its widget: 35
  //: buttons said "Add this widget to the dashboard" to a screen reader.
  //: **No Move up and Move down here**: the page has columns, so "down" sent
  //: a card sideways. Edit layout and a right-click move a card where it
  //: stands (dash-edit.js).
  const controls = document.createElement("div");
  controls.className = "dash-widget-row-controls entry-actions";
  const named = widget.title.replace(PH_LABEL, "").trim();
  //: In one column (a phone) wide is no wider, so it is not offered, as in the card's own menu.
  if (!hidden && getComputedStyle($("dash-grid")).gridTemplateColumns.trim().includes(" ")) {
    const wide = dashWidgetToggle(
      "ph:arrows-out-line-horizontal Wide",
      isWide ? `Wide: ${named} spans two columns, press to narrow` : `Wide: show ${named} across two columns`,
      isWide,
      async () => {
        await toggleDashWidgetWide(name);
        renderDashboard();
        renderDashWidgetsList($("dash-widgets-search").value);
      },
    );
    wide.setAttribute("aria-label", `Wide, ${named}`);
    controls.appendChild(wide);
  }
  const cluster = document.createElement("div");
  cluster.className = "dash-widget-row-cluster";
  const onOff = smallButton(
    hidden ? "ph:plus" : "ph:x",
    hidden ? `Add ${named}` : `Remove ${named}`,
    async () => {
      await toggleDashWidgetHidden(name);
      renderDashboard();
      renderDashWidgetsList($("dash-widgets-search").value);
    },
  );
  onOff.classList.add("icon-button");
  //: The one row that takes something away says so in the app's own danger
  //: colour, rather than looking like the reversible toggle beside it.
  if (!hidden) onOff.classList.add("danger");
  cluster.appendChild(onOff);
  controls.appendChild(cluster);
  row.appendChild(controls);
  return row;
}

// Two groups, "On your dashboard" and "Available", rather than a single
// list with a per-row status chip: with ~17 widgets, seeing at a glance how
// many are already on the dashboard is more useful than reading each row.
//: Which shelf each widget belongs on. A map here rather than a `group:` field
//: on all twenty-five entries: the catalogue's rows are already long, and a
//: widget's *group* is a fact about this list rather than about the widget.
//: Anything unlisted falls into "other", so a widget added later still appears
//:, silently vanishing from the picker is the one failure this must not have.
//: Every widget has a named shelf (tests/test_dash_edit_mode_1222.py): seventeen of the 39 stood under "Everything else".
const DASH_WIDGET_GROUPS = {
  stats: "overview", streak: "overview", heatmap: "overview", pace: "overview", week: "overview",
  digest: "overview", art: "overview", activity: "overview", night: "overview", backups: "overview",
  "recent-notes": "notes", pinned: "notes", random: "notes", "on-this-day": "notes", "most-opened": "notes",
  "most-linked": "notes", unfinished: "notes", orphans: "notes", tensions: "notes", boards: "notes",
  documents: "notes", bookmarks: "notes",
  categories: "sorted", mix: "sorted", "top-tags": "sorted", "tag-cloud": "sorted",
  capture: "doing", reminders: "doing", goals: "doing", questions: "doing", review: "doing", cards: "doing", today: "doing",
  "still-open": "doing", "most-used": "doing",
  focus: "tools", clock: "tools", stopwatch: "tools", alarm: "tools", convert: "tools", calculator: "tools",
};

const DASH_WIDGET_GROUP_LABELS = {
  overview: "How the notebook is going",
  notes: "Notes, documents and boards",
  sorted: "Categories and tags",
  doing: "Things to do",
  tools: "Clocks and calculators",
  other: "Everything else",
};

//: The way back to the default, on the line of the group it resets: "reset" is the answer to the fear that stops
//: people trying any of a list of toggles. The count beside it is the group's own.
function dashWidgetsReset() {
  return smallButton("ph:arrow-counter-clockwise Reset layout", "Put the widgets back as they started", dashWidgetsReset.ask);
}

//: An empty layout is what `dashLayout()` reads as "no preference", so everything ticked writes that rather than a
//: second copy of the default order kept in a place that could drift from the real one.
dashWidgetsReset.ask = async () => {
  const now = dashLayout();
  const first = dashLayout({});
  const shown = now.order.filter((name) => !now.hidden.includes(name));
  const same = (a, b) => [...a].sort().join() === [...b].sort().join();
  const named = (names) => names.map((name) => DASH_WIDGETS[name].title.replace(PH_LABEL, "").trim()).join(", ");
  const items = [];
  const hidden = now.hidden.filter((name) => DASH_WIDGETS[name]);
  if (!same(hidden, first.hidden)) {
    items.push({ key: "shown", label: "Which widgets are shown", detail: `Back to ${named(DASH_DEFAULT_SHOWN)}` });
  }
  if (now.locked.length || shown.join() !== first.order.filter((name) => shown.includes(name)).join()) {
    items.push({ key: "order", label: "Where widgets sit" });
  }
  if (now.narrow.length || !same(now.wide, first.wide)) items.push({ key: "width", label: "Widget widths" });
  const picked = await askReset("Reset the dashboard", items, { same: "The dashboard is already on its default layout." });
  if (!picked) return;
  const saved = prefsCache?.dashboard_layout || { order: [], hidden: [], wide: [], sizes: {} };
  let next = { order: [], hidden: [], wide: [], sizes: {} };
  if (picked.length < items.length) {
    const order = picked.includes("order");
    const width = picked.includes("width");
    next = {
      order: order ? first.order : now.order,
      hidden: picked.includes("shown") ? first.hidden : now.hidden,
      wide: width ? [] : now.wide,
      sizes: {},
      narrow: width ? [] : now.narrow,
      locked: order ? [] : now.locked,
      columns: order ? {} : now.columns,
    };
  }
  const put = async (layout) => {
    await saveDashLayout(layout);
    renderDashboard();
    renderDashWidgetsList($("dash-widgets-search")?.value || "");
  };
  await put(next);
  toast("The dashboard is reset.", false, { action: ["Undo", () => put(saved)] });
};

//: A press rebuilds the list and took its button away, so the focus fell to the page. It goes back to the same control of the
//: same widget; one added or removed has changed shelf, so the focus stays in place, on the row that follows.
renderDashboard.keepRow = (container) => {
  const pressed = document.activeElement;
  const row = container.contains(pressed) ? pressed.closest(".dash-widget-row") : null;
  if (!row) return container.contains(pressed) ? () => container.querySelector("button")?.focus() : () => {};
  const rows = [...container.querySelectorAll(".dash-widget-row")];
  const at = rows.indexOf(row);
  const near = [row, ...rows.slice(at + 1), ...rows.slice(0, at).reverse()].map((el) => el.dataset.widget);
  const verb = [...row.querySelectorAll("button")].indexOf(pressed);
  const wasOn = row.querySelectorAll("button").length;
  return () => {
    const now = new Map([...container.querySelectorAll(".dash-widget-row")].map((el) => [el.dataset.widget, el]));
    const same = now.get(near[0]);
    if (same?.querySelectorAll("button").length === wasOn) {
      const buttons = [...same.querySelectorAll("button")];
      return void (buttons[verb].disabled ? buttons.find((b, i) => i > 0 && !b.disabled) : buttons[verb]).focus();
    }
    const next = near.slice(1).find((name) => now.has(name));
    (now.get(next)?.querySelector(".dash-widget-row-cluster button:last-child") || $("dash-widgets-search")).focus({ preventScroll: true });
  };
};

function renderDashWidgetsList(filterText = "") {
  const container = $("dash-widgets-list");
  const back = renderDashboard.keepRow(container);
  container.replaceChildren();
  const layout = dashLayout();
  const q = filterText.trim().toLowerCase();
  const names = Object.keys(DASH_WIDGETS).filter((name) => {
    if (!q) return true;
    //: **The description is searched too.** Reported: "I just want a better
    //: menu and way to manage the widgets." With twenty-five of them, a filter
    //: that only matches titles means you have to already know a widget is
    //: called "Rediscover" to find the one that shows you an old note, which
    //: is exactly backwards, because the reason you are in this list is that
    //: you do not know what is in it.
    const widget = DASH_WIDGETS[name];
    const haystack = `${widget.title.replace(PH_LABEL, "")} ${widget.description || ""}`;
    return haystack.toLowerCase().includes(q);
  });

  const addGroup = (label, list, shown) => {
    if (!list.length && !shown) return;
    const heading = document.createElement("h4");
    heading.className = "dash-widgets-group-label";
    heading.textContent = `${label} (${list.length})`;
    if (shown) {
      const line = document.createElement("div");
      line.className = "row space-between";
      line.append(heading, dashWidgetsReset());
      container.appendChild(line);
      //: A notebook with no notes shows only the first steps and Quick capture, whatever is listed here.
      if (entriesEverLoaded && !allEntries.length && list.length) {
        const wait = document.createElement("p");
        wait.className = "muted dash-widget-row-desc";
        wait.textContent = "They appear once you have a note.";
        container.appendChild(wait);
      }
    } else container.appendChild(heading);
    container.append(...list.map((name) => dashWidgetRow(name, layout)));
  };
  //: The dashboard's own order, so the list reads top-to-bottom the way the
  //: page does.
  const onDashboard = layout.order.filter((n) => !layout.hidden.includes(n));
  addGroup(
    "On your dashboard",
    onDashboard.filter((n) => names.includes(n)),
    !onDashboard.length || onDashboard.some((n) => names.includes(n)),
  );
  //: **The rest, grouped by what they are for.** Thirteen hidden widgets in one
  //: flat list called "Available" is a wall: you scroll it once, take nothing
  //: in, and close the dialog. Four short groups are four decisions.
  const available = names.filter((n) => layout.hidden.includes(n));
  for (const [group, label] of Object.entries(DASH_WIDGET_GROUP_LABELS)) {
    addGroup(
      label,
      available.filter((n) => (DASH_WIDGET_GROUPS[n] || "other") === group),
      false,
    );
  }

  if (!names.length) {
    dashEmpty(container, `No widgets match “${filterText.trim()}”.`, null);
    container.lastChild.append(smallButton("Clear", "Clear the filter", () => {
      $("dash-widgets-search").value = "";
      renderDashWidgetsList();
      $("dash-widgets-search").focus();
    }));
  }
  back();
}

// --- Wave J: the notebook constellation ----------------------------------------------
//: **Its code is dash-art.js, fetched with the widget** (INBOX 1530 d, audit 1031
//: row 21): the sketch and its draw were boot bytes for one card.
//: `renderArtWidget` is a stand-in (lazy-entries.js); this does nothing
//: until it has drawn, because nothing is on screen to recolour.
function refreshArtForTheme() {
  //: The graph's canvas reads the theme's tokens once, so it is told here too.
  window.gcThemeChanged?.();
  //: Once a frame: a look is several settings, and each of them built the sky (twice for a font or the picture's strength).
  if (refreshArtForTheme.due) return;
  refreshArtForTheme.due = true;
  afterFrames(() => {
    refreshArtForTheme.due = false;
    window.dashArtRefresh?.();
  }, 1);
}
//: **The app's face** (L-general-4817). Those that do not come with the page are in a sheet fetched when one is chosen
//: (css/fonts-lazy.css). One changed, or arrived after a canvas had measured in the face before it: what draws its own
//: words (the graph, the constellation) or keeps their widths (map cards, a board's shapes) measures again.
refreshArtForTheme.faces = {
  changes: 0,
  chosen({ font, noteFont }) {
    if (/lexend|literata|opendyslexic/.test(font + noteFont)) lazyScript("/css/fonts-lazy.css");
    if (this.was && this.was !== font) this.changed();
    this.was = font;
  },
  changed() {
    this.changes += 1;
    refreshArtForTheme();
    document.dispatchEvent(new CustomEvent("appearance-changed", { detail: "face" }));
  },
};
document.fonts?.addEventListener?.("loadingdone", ({ fontfaces = [] }) => {
  const app = getComputedStyle(document.body).fontFamily;
  if (fontfaces.some(({ family }) => /Atkinson|Lexend|Literata|OpenDyslexic/.test(family) && app.includes(family.replace(/["']/g, "")))) refreshArtForTheme.faces.changed();
});
//: A colour chosen while the dashboard is showing repaints it, after the frames
//: (INBOX 1516: asked by its class, not by `checkVisibility`, a layout flush
//: that was billed to the list's `loadCategories` continuation).
//: Not before the first draw (L603): categories load while the opening render is still
//: on its way, and that render reads the colours as it draws, so a second one only
//: threw the first away (every widget fetched and built twice, 80 ms apart at boot).
//: Nor before a widget has painted one (`coloured`): an automatic colour is a place on a ring as long as the
//: categories are many, so the sky and the pies drawn ahead of them were all drawn again, on every start.
document.addEventListener("categorycolours", () => {
  if (!window.dashSettled || !renderDashboard.coloured.painted) return;
  if (!$("tab-dashboard")?.classList.contains("hidden")) afterFrames(renderDashboard.recolour);
});


//: Brief 89, and INBOX 1318 for Stats and Streak (the owner: "view the
//: status popup from the stats widget and other related widgets as well like
//: the streak"): each counting widget opens the Statistics page.
function dashStatsButton(id) {
  const button = smallButton("ph:chart-bar Statistics", "Open the Statistics page", () => openStatistics());
  button.id = id;
  return button;
}

//: One streak rule for the whole app, and it is the journal's: counted back from today, and today may still be empty,
//: or the number would drop at every midnight. The greeting's line reads the same figure.
async function renderStreakWidget(body) {
  const { as_of: now, all } = await dashFigures();
  const current = all.run_now?.value || 0;
  const longest = all.run?.value || 0;

  const big = document.createElement("p");
  big.className = "dash-big";
  big.textContent = current ? `${current}-day streak` : "No streak yet";
  body.appendChild(big);

  const sub = document.createElement("p");
  sub.className = "muted";
  //: A streak kept alive by yesterday says what keeps it going.
  const today = all.run_now?.opens.to === now.slice(0, 10);
  sub.textContent = current
    ? `You've written ${nounCount(current, "day")} running${today ? "" : ". Save a note today to keep it"}`
    : "Save a note today to start one";
  sub.textContent += longest > current ? `. Your longest is ${nounCount(longest, "day")}.` : ".";
  body.append(sub, dashStatsButton("streak-statistics"));
}

// A preview slice that never cuts through a markdown marker (longest first,
// `**` before `*`), prefers a sentence end inside the budget, and never
// returns nothing: a marker as the first character once made the row a bare
// "…"; the fallback is a plain slice with the markers stripped.
function safeMdSlice(text, maxChars) {
  if (text.length <= maxChars) return { text, truncated: false };

  // Look for a sentence end in the back half of the budget, so a very long
  // first sentence still gets cut at the budget rather than swallowing it.
  const window = text.slice(0, maxChars);
  const sentence = window.search(/[.!?…](?=\s|$)(?![^\s]*[.!?])/);
  let cut =
    sentence >= Math.floor(maxChars * 0.4) ? window.slice(0, sentence + 1) : window;

  for (const marker of ["**", "~~", "`", "*"]) {
    if ((cut.split(marker).length - 1) % 2 !== 1) continue;
    const balanced = cut.slice(0, cut.lastIndexOf(marker));
    // Only if it leaves something to show. Otherwise drop the markers and
    // keep the words.
    if (balanced.trim()) cut = balanced;
    else cut = cut.replace(/[*~`]/g, "");
    break;
  }
  if (!cut.trim()) cut = window.replace(/[*~`]/g, "");
  return { text: cut, truncated: cut.length < text.length };
}

//: "Today, 4:00 PM", "Tomorrow, 9:00 AM", "Friday, 9:00 AM" inside a week, then the day by its date.
function dashDueWords(iso, now = new Date(), end = null) {
  const due = parseServerTime(iso);
  if (!due) return "";
  const days = Math.round((new Date(due).setHours(0, 0, 0, 0) - new Date(now).setHours(0, 0, 0, 0)) / 86400000);
  //: A whole day's midnight is not a time it happens at (L-timeline-3166).
  const whole = end && reminderDueText.whole(due, parseServerTime(end));
  const time = whole ? "all day" : due.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit", ...clockOptions() });
  const named = { "-1": "Yesterday", 0: "Today", 1: "Tomorrow" }[days];
  const day = named || (days > 1 && days < 7 ? due.toLocaleDateString(undefined, { weekday: "long" }) : "");
  return day ? `${day}, ${time}` : whole ? reminderDueText.span(due, parseServerTime(end)) : reminderDueText(due);
}
