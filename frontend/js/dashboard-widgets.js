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
//: The grid once the draw that is filling it has taken its veil down (its settle reads `dashSettled`, which a refresh
//: in place moves); null when the person has left the page, which is then drawn afresh on their return.
renderDashboard.filled = async () => {
  const grid = $("dash-grid");
  while (grid.classList.contains("dash-filling")) await new Promise((done) => afterFrames(done, 1));
  return renderDashboard.away() ? (renderDashboard.drawn = null) : grid;
};
//: A category's colour moved: the widgets that paint one, not the page. The categories land while the first draw fills,
//: and the whole page was drawn again for it.
renderDashboard.recolour = async () => {
  const grid = await renderDashboard.filled();
  if (grid) refreshDashWidgets(grid, (widget) => widget.colours);
};
//: **The rest of a big notebook lands under a page drawn from its first notes** (`entriesEarly`): the whole page was
//: drawn a second time, every read with it. The widgets that read the list draw again, each in its place; the rest
//: asked the server and stay. A draw that has not reached its grid reads the whole list by itself. A page drawn
//: before this load (a space switch, an unlock) is drawn whole. Not one written to since: every start saves something
//: of its own (a preference, a count), and a small notebook's page waits for the next visit then too.
renderDashboard.grown = async () => {
  const grid = await renderDashboard.filled();
  if (!grid) return;
  const cards = grid.querySelector(".dash-widget");
  if (cards && (renderDashboard.load !== _entriesLoadGeneration || dashEditMode)) return renderDashboard();
  renderDashGlance();
  renderDashMore();
  if (!cards) return;
  if (renderDashboard.drawn) renderDashboard.drawn.seen = renderDashboard.seen(dashGridShape(dashLayout()));
  if (dashGraphInflight) dashGraphAt = Date.now(); // the links it read are this load's: not asked for again
  refreshDashWidgets(grid, (widget) => widget.whole);
};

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
    const hidden = offPage.includes(name);
    if (hidden && !dashEditMode) continue;
    if (bare && name !== "capture") continue;
    if (performance.now() - sliceStart > DASH_SLICE_MS) {
      await dashYield();
      if (gen !== renderDashboard.gen) return;
      if (renderDashboard.away()) return void (renderDashboard.drawn = null);
      sliceStart = performance.now();
    }

    const widget = DASH_WIDGETS[name];
    const isWide = layout.wide.includes(name);
    const card = document.createElement("section");
    card.className =
      "card dash-widget" + (hidden ? " dash-hidden" : "") + (isWide ? " wide" : "");
    card.dataset.widget = name;

    renderDashboard.head(card, widget, { name, hidden, layout, isWide });

    const body = document.createElement("div");
    body.className = "dash-body";
    card.appendChild(body);
    if (!hidden) {
      // Promise.resolve() so a synchronous renderer can't break the whole
      // dashboard loop, and a throwing one only spoils its own card.
      drawing.push(mountWidgetBody(widget, body));
    }

    if (dashEditMode) renderDashboard.draggable(card, name, grid);
    grid.appendChild(card);
  }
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
  const settled = (window.dashSettled = Promise.race([Promise.allSettled(drawing), new Promise((resolve) => setTimeout(function dashSettleTimeout() { resolve(); }, 1200))]));
  //: Placed a frame on (INBOX 1591): it reads the grid's box, and read here it laid the whole
  //: page out inside the script that delivered the notes (46ms at 4x); in the frame callback
  //: that layout is the one the frame was going to do anyway. Two frames on, the settle takes
  //: it down, so it is always up before then.
  let outline = null;
  //: What the opening curtain waits for (`curtainShell`): the widgets, and
  //: the hero line and first steps above the grid, which landed after the
  //: curtain lifted in 1 of 16 boots and moved the page 0.053 in view
  //: (L-world-class-879). Each has its own end: `settled` its 1.2 s, the
  //: curtain its cap.
  window.dashShown = Promise.allSettled([settled, window.dashHeroDrawn, dashLine.steps]);
  afterFrames(() => {
    if (window.dashSettled === settled && grid.classList.contains("dash-filling")) outline = dashFillingSkeleton(grid, drawing.length);
  }, 1);
  settled.then(() => afterFrames(() => {
    if (window.dashSettled !== settled) return;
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
    const lost = !document.activeElement || document.activeElement === document.body;
    if (lost) $("dash-grid").querySelector(`[data-widget="${name}"] .dash-edit-actions ${control}`)?.focus({ preventScroll: true });
  }, 2);
};
//: One widget card's head: the title and, while editing, the layout controls (kebab, remove, drag handle); split from `renderDashboard`.
renderDashboard.head = (card, widget, { name, hidden, layout, isWide }) => {
  const header = document.createElement("div");
  header.className = "row space-between";
  const title = document.createElement("h2");
  setLabel(title, widget.title);
  header.appendChild(title);
  if (dashEditMode) {
    const controls = document.createElement("span");
    //: **One line, whatever the zoom** (owner, 2026-11-11: "make sure the
    //: wrapping and ui issues arent an issue anywhere else from zoom or
    //: resolution"). Remove, Wide, Move earlier, Move later and Drag sat
    //: side by side at 293px, so 34 of 35 heads wrapped at 1366 (32px head
    //: became 66) and the row ran 5px past the card. The row-actions
    //: recipe (DESIGN.md): the first action stays, the rest fold into the
    //: head's ⋯, and Remove and the grip are their glyphs (with the words
    //: "Remove", 10 of 35 titles were cut at 1366), so the title gives way
    //: with an ellipsis only when long (`.dash-edit-actions`,
    //: 01-forms-settings.css).
    controls.className = "entry-actions dash-edit-actions";
    title.title = title.textContent.trim();
    // There used to be two width buttons here, side by side: one writing
    // to `wide` and one to the legacy `sizes` map. dashLayout() only falls
    // back to `sizes` when `wide` is empty, so the legacy button appeared to
    // work exactly once and then silently stopped. One control, one place
    // it's stored.
    controls.appendChild(
      smallButton(hidden ? "ph:plus" : "ph:x", hidden ? "Add this widget to the dashboard" : "Remove this widget from the dashboard", async () => {
        await toggleDashWidgetHidden(name);
        renderDashboard.andFocus(name, "button");
      })
    );
    //: **Reordering without a mouse.** HTML5 drag-and-drop is unreachable
    //: by keyboard, unusable with a screen reader and awkward on a
    //: trackpad, so Move earlier and Move later do the same job from the
    //: head's ⋯, and are the faster way to move one widget three places up.
    if (!hidden) {
      const at = layout.order.indexOf(name);
      const move = (delta) => async () => {
        const order = [...layout.order];
        const to = at + delta;
        if (to < 0 || to >= order.length) return;
        order.splice(to, 0, ...order.splice(at, 1));
        await saveDashLayout(dashLayout.home.lock(name, { ...dashLayout(), order }));
        //: Focus follows the widget, so a second press moves the same card
        //: again rather than whatever landed under the pointer.
        renderDashboard.andFocus(name);
      };
      const items = [
        {
          label: isWide ? "ph:rows Narrow" : "ph:arrows-out-line-horizontal Wide",
          title: isWide ? "Show in one column" : "Span two columns",
          run: async () => {
            await toggleDashWidgetWide(name);
            renderDashboard.andFocus(name);
          },
        },
      ];
      //: Across columns without a mouse (owner 2026-12-13): the card's column as placed, one either way, saved with
      //: every other card's so nothing else moves. At an edge or in one column it stays, and says so.
      const across = (delta) => async () => {
        const grid = $("dash-grid");
        const columns = renderDashboard.columnsNow(grid);
        const cols = getComputedStyle(grid).gridTemplateColumns.split(" ").filter(Boolean).length;
        const to = (columns[name] ?? 0) + delta;
        if (to < 0 || to + (isWide ? 2 : 1) > cols) return void toast("No column that way");
        await saveDashLayout(dashLayout.home.lock(name, { ...dashLayout(), columns: { ...columns, [name]: to } }));
        renderDashboard.andFocus(name);
      };
      items.push(
        { label: "ph:arrow-left Move left", title: "Move to the left column", description: "Move this widget to the column on its left", run: across(-1) },
        { label: "ph:arrow-right Move right", title: "Move to the right column", description: "Move this widget to the column on its right", run: across(1) },
      );
      if (at > 0) items.push({ label: "ph:arrow-up Move earlier", title: "Move this widget earlier", run: move(-1) });
      if (at < layout.order.length - 1) items.push({ label: "ph:arrow-down Move later", title: "Move this widget later", run: move(1) });
      controls.appendChild(kebabMenu(items, "Widget layout options"));
    }
    const handle = document.createElement("span");
    handle.className = "drag-handle";
    handle.title = "Drag to move";
    const grip = document.createElement("i");
    grip.className = "ph ph-dots-six-vertical";
    grip.setAttribute("aria-hidden", "true");
    handle.append(grip);
    controls.appendChild(handle);
    header.appendChild(controls);
  }
  card.appendChild(header);
};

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
  if (!count || !host || host !== grid.parentElement) return null;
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

async function moveDashWidget(name, delta) {
  const layout = dashLayout();
  //: Reordered against the *visible* row order, not the full list: moving a
  //: widget "up" past three hidden ones looks like nothing happening.
  const visible = layout.order.filter((n) => !layout.hidden.includes(n));
  const from = visible.indexOf(name);
  const to = from + delta;
  if (from < 0 || to < 0 || to >= visible.length) return;
  visible.splice(to, 0, ...visible.splice(from, 1));
  //: Hidden widgets keep their relative places by being appended after: they
  //: are not on the dashboard, so their order is not something the user is
  //: looking at, and preserving it means un-hiding one puts it back where it
  //: was rather than at the end.
  layout.order = [...visible, ...layout.order.filter((n) => layout.hidden.includes(n))];
  await saveDashLayout(dashLayout.home.lock(name, layout));
  renderDashboard();
  renderDashWidgetsList($("dash-widgets-search").value);
}

function dashWidgetRow(name, layout, position = null) {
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
  //: of the widget and its state has to be readable without hovering, and the
  //: three verbs (up, down, add/remove) become one icon cluster at the row's
  //: end. Add/remove loses its word and keeps its name: `smallButton` puts the
  //: title on `aria-label`, so it is still announced, and the icon already
  //: carries the meaning (plus against x) that the word repeated.
  const controls = document.createElement("div");
  controls.className = "dash-widget-row-controls entry-actions";
  if (!hidden) {
    controls.appendChild(
      dashWidgetToggle(
        "ph:arrows-out-line-horizontal Wide",
        isWide ? "Spanning two columns: press to narrow" : "Span two columns",
        isWide,
        async () => {
          await toggleDashWidgetWide(name);
          renderDashboard();
          renderDashWidgetsList($("dash-widgets-search").value);
        },
      ),
    );
  }
  const cluster = document.createElement("div");
  cluster.className = "dash-widget-row-cluster";
  if (!hidden && position) {
    //: Only where they can do something: the first row's "up" and the last
    //: row's "down" are disabled rather than absent, so the control cluster
    //: keeps one width and the rows stay aligned down the list.
    const up = smallButton("ph:arrow-up", "Move up", () => moveDashWidget(name, -1));
    up.disabled = position.index === 0;
    const down = smallButton("ph:arrow-down", "Move down", () => moveDashWidget(name, 1));
    down.disabled = position.index === position.total - 1;
    for (const button of [up, down]) button.classList.add("icon-button");
    cluster.append(up, down);
  }
  const onOff = smallButton(
    hidden ? "ph:plus" : "ph:x",
    hidden ? "Add this widget to the dashboard" : "Remove this widget from the dashboard",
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
const DASH_WIDGET_GROUPS = {
  stats: "overview", streak: "overview", heatmap: "overview", pace: "overview", week: "overview",
  digest: "overview", art: "overview",
  pinned: "notes", random: "notes", categories: "notes", mix: "notes", "on-this-day": "notes",
  unfinished: "notes", orphans: "notes", tensions: "notes", boards: "notes",
  documents: "notes",
  capture: "doing", reminders: "doing", focus: "doing", questions: "doing",
};

const DASH_WIDGET_GROUP_LABELS = {
  overview: "How the notebook is going",
  notes: "Your notes and what is in them",
  doing: "Things to do here",
  other: "Everything else",
};

//: What the dashboard currently is, in one line, and the way back to the
//: default. A list of twenty-five toggles with no statement of the result is a
//: list you edit blind, and "reset" is the answer to the fear that stops
//: people trying any of them.
function dashWidgetsSummary(layout) {
  const row = document.createElement("div");
  row.className = "row space-between dash-widgets-summary";
  const count = layout.order.filter((name) => !layout.hidden.includes(name)).length;
  const total = Object.keys(DASH_WIDGETS).length;
  const line = document.createElement("span");
  line.className = "muted";
  line.textContent = `${count} of ${total} on your dashboard`;
  row.appendChild(line);
  const reset = smallButton(
    "ph:arrow-counter-clockwise Reset layout",
    "Put every widget back to the order and visibility it started with",
    async () => {
      const sure = await confirmDialog(
        "Reset the dashboard layout?\n\nEvery widget goes back to its original place, and the ones you removed come back. Nothing else changes.",
      );
      if (!sure) return;
      //: An empty layout is what `dashLayout()` reads as "no preference", so
      //: this is a reset rather than a second copy of the default order kept
      //: in a place that could drift from the real one.
      await saveDashLayout({ order: [], hidden: [], wide: [], sizes: {} });
      renderDashboard();
      renderDashWidgetsList($("dash-widgets-search")?.value || "");
    },
  );
  row.appendChild(reset);
  return row;
}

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
  container.appendChild(dashWidgetsSummary(layout));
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

  const addGroup = (label, list, ordered) => {
    if (!list.length) return;
    const heading = document.createElement("h4");
    heading.className = "dash-widgets-group-label";
    heading.textContent = `${label} (${list.length})`;
    container.appendChild(heading);
    list.forEach((name, index) => {
      //: Position is the *unfiltered* one: with a search term typed, "up"
      //: still means one place up the dashboard, not one place up the four
      //: rows that happen to match.
      const position = ordered
        ? { index: ordered.indexOf(name), total: ordered.length }
        : null;
      container.appendChild(dashWidgetRow(name, layout, position));
    });
  };
  //: The dashboard's own order, so the list reads top-to-bottom the way the
  //: page does: a picker that lists widgets in a different order from the
  //: thing it is editing makes "move up" unreadable.
  const onDashboard = layout.order.filter((n) => !layout.hidden.includes(n));
  addGroup(
    "On your dashboard",
    onDashboard.filter((n) => names.includes(n)),
    onDashboard,
  );
  //: **The rest, grouped by what they are for.** Thirteen hidden widgets in one
  //: flat list called "Available" is a wall: you scroll it once, take nothing
  //: in, and close the dialog. Four short groups are four decisions.
  const available = names.filter((n) => layout.hidden.includes(n));
  for (const [group, label] of Object.entries(DASH_WIDGET_GROUP_LABELS)) {
    addGroup(
      label,
      available.filter((n) => (DASH_WIDGET_GROUPS[n] || "other") === group),
      null,
    );
  }

  if (!names.length) {
    const empty = document.createElement("p");
    empty.className = "muted empty-line";
    empty.textContent = "No widgets match that search.";
    container.appendChild(empty);
  }
  back();
}

// --- Wave J: the notebook constellation ----------------------------------------------
//: **Its code is dash-art.js, fetched with the widget** (INBOX 1530 d, audit 1031
//: row 21): the sketch and its draw were boot bytes for one card.
//: `renderArtWidget` is a stand-in (lazy-entries.js); this does nothing
//: until it has drawn, because nothing is on screen to recolour.
function refreshArtForTheme() {
  window.dashArtRefresh?.();
  //: The graph's canvas reads the theme's tokens once, so it is told here too.
  window.gcThemeChanged?.();
}
//: A colour chosen while the dashboard is showing repaints it, after the frames
//: (INBOX 1516: asked by its class, not by `checkVisibility`, a layout flush
//: that was billed to the list's `loadCategories` continuation).
//: Not before the first draw (L603): categories load while the opening render is still
//: on its way, and that render reads the colours as it draws, so a second one only
//: threw the first away (every widget fetched and built twice, 80 ms apart at boot).
document.addEventListener("categorycolours", () => {
  if (!window.dashSettled) return;
  if (!$("tab-dashboard")?.classList.contains("hidden")) afterFrames(renderDashboard.recolour);
});


// Capture streak (Wave K): consecutive days up to today with at least
// one note, read from the same per-day series the stats strip uses.
//: **One streak rule for the whole dashboard, and it is the journal's.**
//: `daily_journal` (api/routes_entries.py) counts back from today and allows
//: today to be empty: nine days running and nothing yet this morning is a
//: streak of nine, not zero, or the number drops at every midnight and
//: comes back when you write, a counter that punishes the morning. The
//: greeting, the figures strip and the Streak widget each counted their own
//: and stopped at an empty today: measured at one in the morning after an
//: evening of 22 notes, "0 day streak" and "No streak yet" beside a journal
//: that said 1 (tests/test_dashboard_streak.py). `perDay` runs oldest to
//: newest, the last entry being today.
function dashStreak(perDay) {
  const days = perDay || [];
  let i = days.length - 1;
  if (i >= 0 && !(days[i] > 0)) i -= 1;
  let streak = 0;
  for (; i >= 0 && days[i] > 0; i -= 1) streak += 1;
  return streak;
}

//: Brief 89, and INBOX 1318 for Stats and Streak (the owner: "view the
//: status popup from the stats widget and other related widgets as well like
//: the streak"): each counting widget opens the Statistics page.
function dashStatsButton(id) {
  const button = smallButton("ph:chart-bar Statistics", "Open the Statistics page", () => openStatistics());
  button.id = id;
  return button;
}

async function renderStreakWidget(body) {
  const stats = await fetchDashStats();
  const perDay = stats.per_day || []; // oldest → newest, last = today

  const current = dashStreak(perDay);
  let longest = 0;
  let run = 0;
  for (const count of perDay) {
    run = count > 0 ? run + 1 : 0;
    longest = Math.max(longest, run);
  }

  const big = document.createElement("p");
  big.className = "dash-big";
  setLabel(big, current > 0 ? `ph:flame ${current}-day streak` : "No streak yet");
  body.appendChild(big);

  const sub = document.createElement("p");
  sub.className = "muted";
  if (current > 0) {
    //: A streak kept alive by yesterday says what keeps it going.
    const today = perDay.length ? perDay[perDay.length - 1] : 0;
    sub.textContent =
      `You've captured ${nounCount(current, "day")} running` +
      (today ? "" : ". Save a note today to keep it") +
      (longest > current ? ` · best in the last fortnight: ${longest}` : "");
  } else {
    sub.textContent = "Save a note today to start one.";
  }
  body.append(sub, dashStatsButton("streak-statistics"));
}
