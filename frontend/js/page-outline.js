// page-outline.js: what a page shows while it is still not drawn at PAGE_HOLD_MS (`pageArrives`, navigation-tabs.js): the outline of the
// page that is coming, in its own box. Fetched while the opening curtain is up (`curtainShell`), so it is in before any page needs it.

(() => {
  //: **A heavy tab's first visit shows its shape, not its raw insides**
  //: (INBOX 580, the owner: "features like the graph etc need to be more
  //: smooth in transitions and cheap to hide the ugly loading glitches").
  //: Graph, Library and Documents fetch their own code the first time
  //: (`TAB_MODULES`), and until it and their first draw are in, the page was
  //: its bare markup: measured (a frame sampler, now `scratchpad/ui-sweeps/pagearrive.js`,
  //: 1440) four frames with nothing of the page under any of nine points,
  //: 488 to 550ms before it was whole. Now the page's own controls wait
  //: hidden under one skeleton the size of the page, which fades as they
  //: fade in (`.tab-loading`, `.tab-revealing`, 07-whiteboard-misc.css).
  //:
  //: **The page's shape, and its name when it is slow** (INBOX 598, the owner:
  //: "the loading screen on features like the graph tab and library is a blank
  //: screen with a horizontal line in the middle ... might have people thinking
  //: it is broken"). The one skeleton was a page-sized box whose title bar and
  //: sheen were the only marks on it, held 2.4 to 3.3s on a cold bundle at 4x
  //: CPU (`scratchpad/ui-sweeps/loading598.js`). Now each lazy surface draws its
  //: own outline from `TAB_SKELETONS` (a dock, then the graph's canvas and its
  //: dots, the library's chips and tiles, the documents list and the open
  //: page), all `.skeleton` pieces, and with them a ring and
  //: the surface's name ("Opening the graph…") say it is on its way.
  //: Inline styles through the CSSOM (the CSP allows those) because the boot
  //: stylesheets are at their cap; every length is a token.
  const TAB_SKELETONS = {
    graph: { name: "the graph", rows: "auto 1fr", build: (add) => {
      const canvas = add({ position: "relative" }, false);
      //: A scatter of nodes where the map will be: fixed spots, so the shape
      //: does not jump between visits, sized like the graph's own dots.
      for (const [x, y, r] of [[22, 30, 1.1], [41, 52, 1.6], [58, 34, 0.9], [67, 61, 1.3], [35, 72, 0.8], [76, 24, 1], [50, 44, 0.7], [84, 58, 0.9]]) {
        canvas.appendChild(tabSkeletonBar({ position: "absolute", left: `${x}%`, top: `${y}%`, width: `${r}rem`, height: `${r}rem`, borderRadius: "50%" }));
      }
    } },
    library: { name: "the library", rows: "auto auto 1fr", build: (add) => {
      //: The filter chips, then the tiles.
      const chips = add({ display: "flex", gap: "var(--space-2)", background: "none", border: "0", animation: "none", overflow: "hidden" }, false);
      for (let i = 0; i < 6; i++) chips.appendChild(tabSkeletonBar({ flex: "0 0 auto", width: "5.5rem", height: "1.9rem", borderRadius: "var(--radius-pill)" }));
      const rows = prefs.get("libraryView", "") === "list";
      const tiles = add({ display: "grid", gridTemplateColumns: rows ? "1fr" : "repeat(auto-fill, minmax(min(17rem, 100%), 1fr))", gridAutoRows: rows ? "2.6rem" : "6.5rem", gap: "var(--space-4)", alignContent: "start", background: "none", border: "0", animation: "none" }, false);
      for (let i = 0; i < 12; i++) tiles.appendChild(tabSkeletonPiece({}));
    } },
    documents: { name: "documents", rows: "auto 1fr", build: (add) => {
      //: The documents list beside the open page; a phone has the list alone.
      const phone = matchMedia("(max-width: 599.98px)").matches;
      const area = add({ display: "grid", gridTemplateColumns: phone ? "1fr" : "min(18rem, 32%) 1fr", gap: "var(--space-4)", background: "none", border: "0", animation: "none" }, false);
      const list = document.createElement("div");
      for (let i = 0; i < 7; i++) list.appendChild(tabSkeletonPiece({ height: "3.2rem", marginBottom: "var(--space-2)" }));
      area.appendChild(list);
      if (!phone) area.appendChild(tabSkeletonPiece({}));
    } },
    reminders: { name: "reminders", rows: "1fr", build: (add) => {
      //: The add form's rail and the rows beside it; below 1100 the rows alone.
      const rail = matchMedia("(min-width: 1100px)").matches;
      const area = add({ display: "grid", gridTemplateColumns: rail ? "22rem 1fr" : "1fr", gap: "var(--space-4)", background: "none", border: "0", animation: "none" }, false);
      if (rail) area.appendChild(tabSkeletonPiece({ height: "14rem" }));
      const list = document.createElement("div");
      for (let i = 0; i < 6; i++) list.appendChild(tabSkeletonPiece({ height: "3.4rem", marginBottom: "var(--space-2)" }));
      area.appendChild(list);
    }, dock: false },
    //: The dashboard's head is the real one from the first frame (`live`, drawn by `known`), and its panels come under it.
    dashboard: { rows: "1fr", dock: false, live: [".dash-head", "#dash-submessage", "#dash-glance"],
      known: () => renderDashboardGreeting.known(),
      build: (add) => {
        const grid = add({ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(min(18rem, 100%), 1fr))", gridAutoRows: "12rem", gap: "var(--space-4)", alignContent: "start", overflow: "hidden", background: "none", border: "0", animation: "none" }, false);
        for (let i = 0; i < 6; i++) grid.appendChild(tabSkeletonPiece({}));
      } },
    notes: { name: "your notes", rows: "auto 1fr", build: (add) => tabSkeletonColumns(add, "(min-width: 820px)", "17rem", "4.6rem") },
    chat: { name: "the chat", rows: "1fr auto", dock: false, build: (add) => {
      //: The conversations beside the thread, its greeting and starters, and the composer at its foot.
      const thread = document.createElement("div");
      Object.assign(thread.style, { display: "grid", justifyItems: "center", alignContent: "center", gap: "var(--space-4)" });
      for (const [width, height] of [["3rem", "3rem"], ["min(16rem, 70%)", "1.4rem"], ["min(22rem, 85%)", "0.8rem"], ["min(26rem, 90%)", "2.4rem"], ["min(26rem, 90%)", "2.4rem"], ["min(26rem, 90%)", "2.4rem"]]) thread.appendChild(tabSkeletonBar({ width, height }));
      tabSkeletonColumns(add, "(min-width: 820px)", "17rem", "0").lastChild.replaceWith(thread);
      add({ height: "6rem" });
    } },
    "wb-canvas-view": { name: "the board", rows: "auto 1fr auto", build: (add) => {
      //: An open board: its bar, the empty canvas, the tools at its foot.
      add({ background: "none" }, false);
      add({ height: "3rem", width: "min(34rem, 90%)", justifySelf: "center" }, false);
    } },
    timeline: { name: "the timeline", rows: "auto 6rem 1fr", build: (add) => {
      add({});
      tabSkeletonColumns(add, "(min-width: 9999px)", "0", "3.4rem");
    } },
  };

  //: **A list never drawn yet takes its usual row** (L-general-6500, 6501): measured from the drawn lists at 1440 and 390
  //: (tests-e2e/specs/skeletons.spec.js). `[wide, narrow]`: height (0: to the window's foot), the least column (none: one),
  //: the gaps, where the first row starts (x, y), a heading over the rows, and how many where the caller's count is short.
  const ROW_SHAPES = {
    "goals-list": [{ h: 151, min: 480, gap: 8 }, { h: 199, gap: 8 }],
    "library-grid": [{ h: 94, min: 272, gap: 16, y: 32, n: 12 }, { h: 62, y: 44, n: 8 }],
    "library-docs-list": [{ h: 224, min: 272, gap: 16, x: 4, y: 4 }, { h: 77, x: 4, y: 4 }],
    "library-boards-grid": [{ h: 287, min: 272, gap: 16 }, { h: 62, y: 12 }],
    "contacts-list": [{ h: 62 }, { h: 62 }],
    "bookmark-list": [{ h: 60, y: 32 }, { h: 62, y: 44 }],
    "skills-dashboard-list": [{ head: 40, h: 126, min: 272, gap: 12, row: 13, y: 64 }, { head: 44, h: 140, gap: 12, y: 68 }],
    "contents-outline": [{ h: 0, min: 480, gap: 12, n: 2 }, { h: 0, n: 1 }],
    "account-facts": [{ h: 39, n: 5 }, { h: 39, n: 5 }],
    "persona-list": [{ h: 101 }, { h: 109 }],
    "skill-list": [{ h: 65, n: 6 }, { h: 118 }],
    "timeline-table-loading": [{ head: 33, h: 42, y: 33 }, { head: 46, h: 44, y: 46 }],
    "timeline-calendar-loading": [{ h: 0, n: 1 }, { h: 0, n: 1 }],
    "timeline-cal-loading": [{ h: 0, n: 1 }, { h: 0, n: 1 }],
    "timeline-feed": [{ h: 99, x: 6, y: 6, gap: 1 }, { h: 99, x: 6, y: 6, gap: 1 }],
    "reminder-groups": [{ head: 18, h: 59, y: 26 }, { head: 18, h: 59, y: 26 }],
    "tasks-list": [{ h: 119, gap: 8 }, { h: 147, gap: 8 }],
    "questions-list": [{ h: 90, gap: 8 }, { h: 90, gap: 8 }],
    "promises-sides": [{ h: 165, min: 450, gap: 13 }, { h: 237, gap: 13 }],
    "log-list": [{ h: 44, x: 8, y: 8 }, { h: 98, x: 8, y: 8 }],
    "chat-suggest": [{ h: 38, w: 608, min: 240, gap: 8, x: 4, y: 4 }, { h: 44, w: 320, gap: 6, x: 4, y: 4 }],
    "tool-list": [{ h: 39, gap: 4 }, { h: 53, gap: 4 }],
    "backup-list": [{ h: 96, n: 1 }, { h: 185, n: 1 }],
    "privacy-switches": [{ head: 61, h: 39, y: 61 }, { head: 109, h: 39, y: 109 }],
  };
  //: The new design's rows, where they are not those above.
  const BLEND_SHAPES = {
    "goals-list": [{ h: 139, gap: 24 }, { h: 183, gap: 24 }],
    "library-docs-list": [{ h: 219, min: 232, gap: 24, row: 32 }, { h: 173, min: 160, gap: 14, row: 28 }],
    "library-boards-grid": [{ h: 220, min: 232, gap: 24, row: 32 }, { h: 173, min: 160, gap: 14, row: 28 }],
    "timeline-feed": [{ h: 108, y: 8 }, { h: 99, x: 6, y: 6, gap: 1 }],
    "reminder-groups": [{ head: 26, h: 46, y: 34 }, { head: 26, h: 62, y: 34 }],
    "tasks-list": [{ h: 107, min: 480, gap: 64, row: 24 }, { h: 131, gap: 24 }],
    "log-list": [{ h: 54, x: 8, y: 8 }, { h: 129, x: 8, y: 8 }],
    "tool-list": [{ h: 71, gap: 4 }, { h: 82, gap: 4 }],
    "backup-list": [{ h: 122, n: 1 }, { h: 193, n: 1 }],
    "privacy-switches": [{ head: 84, h: 61, y: 84 }, { head: 109, h: 87, y: 109 }],
  };
  window.skeletonGuess = (list, count) => {
    const own = document.documentElement.dataset.design === "blend" && BLEND_SHAPES[list.id];
    const shape = (own || ROW_SHAPES[list.id])?.[innerWidth < 600 ? 1 : 0];
    if (!shape) return null; //: before any reading: each of the dashboard's cards laid the page out to learn it has no shape (72 ms at 4x)
    //: An empty list is not displayed (`:empty`), so a stand-in child gives it its width for the reading.
    const stand = !list.firstChild && list.appendChild(document.createElement("li"));
    //: A list as wide as what is in it (the chat's suggestions, centred) has no width of its own yet: `w`.
    const wide = shape.w ? Math.min(shape.w, list.parentElement.clientWidth) : list.clientWidth;
    if (stand) stand.remove();
    //: A list view of the Library's cards is another shape, and a list not laid out has no width to share.
    if (!wide || (innerWidth >= 600 && /^library-(grid|docs-list|boards-grid)$/.test(list.id) && window.libraryView?.() === "list")) return null;
    const { min, gap = 0, row = gap, x = 0, y = 0, head = 0, n = 0 } = shape;
    const across = min ? Math.max(1, Math.floor((wide + gap) / (min + gap))) : 1;
    const width = Math.round((wide - 2 * x - gap * (across - 1)) / across);
    const tall = shape.h || Math.max(innerHeight / 3, Math.round(innerHeight - list.getBoundingClientRect().top - 16));
    const boxes = head ? [[x, 0, wide - 2 * x, head]] : [];
    const many = shape.h ? Math.max(count, n) : n; //: one to the window's foot has no more under it (the calendar drew eight, 6,184px)
    for (let i = 0; i < many; i++) boxes.push([x + (i % across) * (width + gap), y + Math.floor(i / across) * (tall + row), width, tall]);
    return boxes;
  };

  //: A side column, when the window has room for one, and rows beside it.
  function tabSkeletonColumns(add, wide, side, row) {
    const two = matchMedia(wide).matches;
    const area = add({ display: "grid", gridTemplateColumns: two ? `${side} 1fr` : "1fr", gap: "var(--space-4)", overflow: "hidden", background: "none", border: "0", animation: "none" }, false);
    if (two) area.appendChild(tabSkeletonPiece({}));
    const list = document.createElement("div");
    if (row !== "0") for (let i = 0; i < Math.max(9, innerHeight / 60); i++) list.appendChild(tabSkeletonPiece({ height: row, marginBottom: "var(--space-2)" }));
    area.appendChild(list);
    return area;
  }

  //: **The boxes a page had, for the next time it opens** (every page, 2026-12-22: Reminders' outline began 47px under its
  //: page, and Images' twelve tiles stood where one empty card was): taken once it is whole and at rest, and again as the
  //: window is put away. By space and width, the last few. A first visit ever has the shape above.
  const ONE_CANVAS = ["tab-graph", "wb-canvas-view"]; //: the same shape always, drawn above
  const BOXES_KEPT = 6;
  const BOXES_MOST = 48;
  const SCREENS = 3; //: how far down a page its boxes go: one scrolled while it comes was bare under the first screen
  const BOX_TALL = 300; //: a box taller than this is drawn with what stands in it
  const BOX_LEAST = 48;
  //: Cards or rows, and how close together: a page drawn the other way is another shape (owner, 2026-12-23).
  const boxesAt = () => [activeSpaceId(), innerWidth, prefs.get("density", ""), window.libraryView?.(), prefs.get("library-links-view", "")].join("|");
  const specOf = (page) => TAB_SKELETONS[page.id.replace(/^tab-/, "")];
  //: The Library's sub-tabs and the Settings window's sections are each a page of their own shape.
  const boxesOf = (page) => {
    const part = page.id ? [...page.children].find((el) => el.id.startsWith("library-view-") && !el.classList.contains("hidden"))?.id : currentSettingsSection;
    return part ? `${page.id}/${part}` : page.id;
  };
  //: What is painted as a box of its own: a fill, a border or a shadow. Anything else is looked into, the outermost first,
  //: so a calendar's days never use up the count before the list beside it.
  function boxesIn(page, from, live) {
    const found = [], rows = [page], end = from.top + SCREENS * innerHeight;
    for (const el of rows) {
      for (const part of el.children) {
        const box = part.getBoundingClientRect();
        if (box.width < BOX_LEAST || box.height < BOX_LEAST / 2 || box.top > end || live?.some((name) => part.matches(name))) continue;
        const look = getComputedStyle(part);
        //: (A list's placeholder is see-through until its own short wait is over.)
        if (look.visibility !== "visible" || (look.opacity === "0" && !part.classList.contains("skeleton"))) continue;
        const boxed = look.backgroundColor !== "rgba(0, 0, 0, 0)" || look.boxShadow !== "none" || parseFloat(look.borderTopWidth) > 0;
        if (boxed && found.push([box.left - from.left, box.top - from.top, box.width, box.height].map(Math.round)) >= BOXES_MOST) return found;
        if (!boxed || box.height > BOX_TALL) rows.push(part);
      }
    }
    return found;
  }
  function rememberBoxes(page) {
    const spec = specOf(page);
    if (ONE_CANVAS.includes(page.id) || !page.isConnected || page.closest(".hidden") || page.querySelector(":scope > .tab-placeholder")) return;
    if (pageArrives.shape) return pageArrives.shape.keep(page); //: the new design's own (blend-wait.js)
    //: Half drawn is not its shape: the Dashboard with its grid still unseen kept the hero's boxes alone, and came back as them.
    if (page.querySelector(".dash-filling") || [...page.querySelectorAll(".skeleton")].some((el) => el.checkVisibility())) return;
    const live = spec?.live;
    const boxes = boxesIn(page, (live ? page.querySelector(live[0]) : page).getBoundingClientRect(), live);
    const kept = prefs.json("pageBoxes", {}), name = boxesOf(page);
    const mine = Object.entries(kept[name] || {}).filter(([at]) => at !== boxesAt()).slice(1 - BOXES_KEPT);
    kept[name] = Object.fromEntries([...mine, [boxesAt(), [(live || []).map((part) => page.querySelector(part)?.offsetHeight || 0), boxes]]]);
    prefs.setJSON("pageBoxes", kept);
  }
  document.addEventListener("visibilitychange", () => {
    const page = document.getElementById(`tab-${document.body.dataset.tab}`);
    if (document.hidden && page?.dataset.arrived) rememberBoxes(page);
  });

  //: The boxes, under the live part when there is one (at the height it will have with the lines still coming inside it);
  //: false when this width has none yet.
  function drawBoxes(ph, page, spec) {
    if (pageArrives.shape) return pageArrives.shape.draw(ph, page);
    let [heights = [], boxes = []] = prefs.json("pageBoxes", {})[boxesOf(page)]?.[boxesAt()] || [];
    //: A Settings section is in the page before what fills it: its first outline is its own boxes, not a guess of rows.
    //: So is a list's own placeholders, in the view it is about to be drawn in, where a guess was always rows.
    if (!boxes.length && (page.matches(".settings-section") || page.querySelector(".skeleton"))) boxes = boxesIn(page, page.getBoundingClientRect());
    standTall(page, Math.max(0, ...boxes.map(([, top, , tall]) => top + tall)));
    if (spec.live) drawLive(ph, page, spec, heights);
    else if (boxes.length) (ph.replaceChildren(), Object.assign(ph.style, { inset: "0", maxWidth: "none", gridTemplateRows: "1fr" })); //: the page's own corner
    for (const [left, top, width, tall] of boxes) {
      ph.appendChild(tabSkeletonPiece({ position: "absolute", left: `${left}px`, top: `${top}px`, width: `${width}px`, height: `${tall}px` }, false));
    }
    return !!boxes.length;
  }
  //: A section with no rows yet is as tall as its bar, and an outline laid over it was squashed into that (Goals, 2026-12-23):
  //: it stands as tall as its boxes, or down to the foot of the window.
  function standTall(page, tall) {
    if (page.matches(".tab-page, .settings-section")) return;
    const most = parseFloat(getComputedStyle(page).maxHeight) || Infinity; // a least height beats a greatest one: Settings stood 1095px on an 860px screen
    page.style.minBlockSize = `${Math.round(Math.min(most, tall || Math.max(0, innerHeight - page.getBoundingClientRect().top - 2 * prefs.rootPx())))}px`;
  }
  function drawLive(ph, page, spec, heights) {
    spec.live.forEach((part, i) => (page.querySelector(part).style.minHeight = heights[i] ? `${heights[i]}px` : ""));
    spec.known();
    const live = page.querySelector(spec.live[0]);
    live.classList.replace("tab-part", "tab-live");
    ph.style.paddingTop = `calc(${heights[0] || live.offsetHeight}px + var(--space-4))`;
  }

  //: A section inside a page (a Library sub-tab, Tasks, the Settings window) has a bar and rows; no name, its page is up.
  const SECTION_SKELETON = { rows: "auto 1fr", build: (add) => tabSkeletonColumns(add, "(min-width: 9999px)", "0", "3.4rem") };

  //: The `.skeleton` bar's own ink (02-chat-graph.css), for marks drawn inside
  //: a piece whose own bars are off.
  function tabSkeletonBar(style) {
    const ink = "color-mix(in srgb, var(--ink) 10%, transparent)";
    const el = document.createElement("div");
    el.setAttribute("aria-hidden", "true");
    Object.assign(el.style, { background: ink, borderRadius: "var(--radius-sm)" }, style);
    return el;
  }

  //: The dock every one of these pages opens with: its name, then its actions.
  //: A phone's dock is narrow, and its middle is where the named state goes,
  //: so it keeps one action and no name bar.
  function tabSkeletonDock() {
    const phone = matchMedia("(max-width: 599.98px)").matches;
    const dock = tabSkeletonPiece({ display: "flex", alignItems: "center", gap: "var(--space-3)", height: "calc(var(--target-min) + var(--space-4))", paddingInline: "var(--space-4)" }, false);
    if (!phone) dock.appendChild(tabSkeletonBar({ width: "min(9rem, 30%)", height: "0.8rem" }));
    dock.appendChild(tabSkeletonBar({ flex: "1", background: "none" }));
    for (let i = 0; i < (phone ? 1 : 3); i++) dock.appendChild(tabSkeletonBar({ width: "2rem", height: "2rem", borderRadius: "var(--radius-md)" }));
    return dock;
  }

  function tabPlaceholder(page, on) {
    let ph = page.querySelector(":scope > .tab-placeholder");
    if (on) {
      if (ph) return;
      //: The Library on its way to an open board has the board's shape, not its tiles'.
      const board = document.getElementById("wb-canvas-view");
      const shape = board?.getClientRects().length && page.contains(board) ? board.id : page.id.replace(/^tab-/, "");
      const spec = TAB_SKELETONS[shape] || SECTION_SKELETON;
      ph = document.createElement("div");
      ph.className = "tab-placeholder";
      //: **This was the "horizontal line in the middle".** The page is a flex
      //: column that centres its children, and an absolutely placed child of a
      //: flex box takes `align-self` from it: with both insets set it was not
      //: stretched between them but shrunk to its content (49px, the old box's
      //: two bars) and centred, 439px down a 799px page and wider than it
      //: (measured, 1440). Stretched both ways, and `width` back to auto from
      //: the page children's full width, it is the page's own box.
      ph.style.alignSelf = "stretch";
      ph.style.justifySelf = "stretch";
      ph.style.width = "auto";
      ph.setAttribute("aria-hidden", String(!spec.name));
      Object.assign(ph.style, { display: "grid", gridTemplateRows: spec.rows, gap: "var(--space-4)" });
      if (spec.dock !== false) ph.appendChild(tabSkeletonDock());
      //: Named, so the page's class changes restyle these and not the whole pane (07-whiteboard-misc.css, `.tab-part`).
      for (const part of page.children) part.classList.add("tab-part");
      if (!drawBoxes(ph, page, spec)) spec.build((style, bars) => ph.appendChild(tabSkeletonPiece(style, bars)));
      if (spec.name) {
        //: The loading family's line (`loadingLine`, DESIGN.md "Loading, one family"), on a pill so the words
        //: read over the outline, and there with it: 400 ms later it was one more arrival (2026-12-22).
        const status = loadingLine(`Opening ${spec.name}…`);
        status.classList.add("tab-ph-status");
        //: Centred in the last row, the list's own area (L-ui-modernisation-1368): it sat in the dock row, a
        //: bar under the top bar (`inset-inline` on a grid child shrank it to 545px at the left, 1440).
        Object.assign(status.style, { position: "absolute", inset: "0", gridColumn: "1 / -1", gridRow: "-2 / -1", justifySelf: "center", alignSelf: "center", minBlockSize: "0", padding: "var(--space-3) var(--space-5)", background: "var(--card)", border: "1px solid var(--border)", borderRadius: "var(--radius-pill)", pointerEvents: "none", animationDelay: "-80ms" });
        ph.appendChild(status);
      }
      //: The wait before it was the hold (`PAGE_HOLD_MS`), so it is there at once: `.skeleton`'s own delay left 267 blank ms.
      //: Started a little way in, so its first frame is already seen and not empty ground.
      for (const piece of ph.querySelectorAll(".skeleton")) piece.style.setProperty("animation-delay", "-80ms", "important");
      page.prepend(ph);
      page.classList.add("tab-loading");
      page.setAttribute("aria-busy", "true");
      return;
    }
    if (!ph) return pageArrives.after(() => rememberBoxes(page));
    page.removeAttribute("aria-busy");
    page.classList.replace("tab-loading", "tab-revealing");
    ph.classList.add("tab-placeholder-leaving");
    setTimeout(() => {
      ph.remove();
      page.classList.remove("tab-revealing");
      page.style.minBlockSize = "";
      page.querySelector(":scope > .tab-live")?.classList.remove("tab-live");
      for (const part of TAB_SKELETONS[page.id.replace(/^tab-/, "")]?.live || []) page.querySelector(part).style.minHeight = "";
      //: Not before: with its outline still over it a page was never remembered, and drew a guess the next time too.
      pageArrives.after(() => rememberBoxes(page));
    }, 260);
  }

  //: **Tab waits at the door of a page that is still coming**: its controls are laid out but not to be seen, and focus on one
  //: is lost (five pages, up to 111 of them, 2026-12-22). The page itself holds it (`tabindex="-1"`); the next Tab, once it is there, is
  //: its first control. Not `inert`: a loader that focuses its field while the page arrives would lose that.
  document.addEventListener("keydown", (event) => {
    if (event.key !== "Tab" || !pageArrives.live.size) return;
    setTimeout(() => {
      const at = document.activeElement, page = pageArrives.over(at)?.to.closest(".tab-page, [tabindex]");
      if (page && at !== page) page.focus({ preventScroll: true });
    });
  }, true);

  Object.assign(window, { tabPlaceholder });

  //: Asked by `pageArrives` (navigation-tabs.js): a picture in view that is still on its way comes with its page
  //: while the hold lasts, and with this outline a while longer, never past that. Here and not in a picker's file: that
  //: one was not loaded when a gallery opened, so nothing waited and each card came before its picture (L-general-4807).
  pageArrives.pictures = (to, until) => performance.now() < until && [...to.querySelectorAll("img")].some((img) =>
    !img.complete && img.checkVisibility() && img.getBoundingClientRect().top < innerHeight);
})();
