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
      const tiles = add({ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(10rem, 1fr))", gridAutoRows: "9rem", gap: "var(--space-4)", alignContent: "start", background: "none", border: "0", animation: "none" }, false);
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
    reminders: { name: "reminders", rows: "auto 1fr", build: (add) => {
      //: The add form's rail and the rows beside it; below 1100 the rows alone.
      const rail = matchMedia("(min-width: 1100px)").matches;
      const area = add({ display: "grid", gridTemplateColumns: rail ? "22rem 1fr" : "1fr", gap: "var(--space-4)", background: "none", border: "0", animation: "none" }, false);
      if (rail) area.appendChild(tabSkeletonPiece({ height: "14rem" }));
      const list = document.createElement("div");
      for (let i = 0; i < 6; i++) list.appendChild(tabSkeletonPiece({ height: "3.4rem", marginBottom: "var(--space-2)" }));
      area.appendChild(list);
    } },
    //: The dashboard as it was last time: its head is the real one from the first frame (`live`, drawn by `known`), and under
    //: it each panel's own box (`panels`). A width it has not been seen at has the grid's own columns instead.
    dashboard: { rows: "1fr", dock: false, live: [".dash-head", "#dash-submessage", "#dash-glance"], panels: ".dash-quicklinks > *, #dash-first-steps > *, #dash-grid > .dash-widget",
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

  //: A side column, when the window has room for one, and rows beside it.
  function tabSkeletonColumns(add, wide, side, row) {
    const two = matchMedia(wide).matches;
    const area = add({ display: "grid", gridTemplateColumns: two ? `${side} 1fr` : "1fr", gap: "var(--space-4)", overflow: "hidden", background: "none", border: "0", animation: "none" }, false);
    if (two) area.appendChild(tabSkeletonPiece({}));
    const list = document.createElement("div");
    if (row !== "0") for (let i = 0; i < 9; i++) list.appendChild(tabSkeletonPiece({ height: row, marginBottom: "var(--space-2)" }));
    area.appendChild(list);
    return area;
  }

  //: **The boxes a page had, for the next time it opens**: taken once it is whole and at rest, and again as the window is
  //: put away (a layout can change meanwhile). By the window's width, the last few, from the live part's own corner.
  const BOXES_KEPT = 4;
  const boxesAt = () => `${innerWidth}`;
  function rememberBoxes(page) {
    const spec = TAB_SKELETONS[page.id.replace(/^tab-/, "")];
    const live = spec?.panels && !page.closest(".hidden") && !page.querySelector(":scope > .tab-placeholder") && page.querySelector(spec.live[0]);
    if (!live) return;
    const from = live.getBoundingClientRect();
    const boxes = [...page.querySelectorAll(spec.panels)].map((el) => el.getBoundingClientRect())
      .filter((box) => box.width && box.height && box.top - from.top < innerHeight)
      .map((box) => [box.left - from.left, box.top - from.top, box.width, box.height].map(Math.round));
    const kept = prefs.json("pageBoxes", {});
    const mine = Object.entries(kept[page.id] || {}).filter(([at]) => at !== boxesAt()).slice(1 - BOXES_KEPT);
    kept[page.id] = Object.fromEntries([...mine, [boxesAt(), [spec.live.map((part) => page.querySelector(part)?.offsetHeight || 0), boxes]]]);
    prefs.setJSON("pageBoxes", kept);
  }
  document.addEventListener("visibilitychange", () => {
    const page = document.hidden && document.getElementById(`tab-${document.body.dataset.tab}`);
    if (page?.dataset.arrived) rememberBoxes(page);
  });

  //: The live part, at the height it will have with the lines still coming inside it, and the boxes under it; false when
  //: this width has none yet.
  function drawBoxes(ph, page, spec) {
    const [heights = [], boxes] = prefs.json("pageBoxes", {})[page.id]?.[boxesAt()] || [];
    spec.live.forEach((part, i) => (page.querySelector(part).style.minHeight = heights[i] ? `${heights[i]}px` : ""));
    spec.known();
    const live = page.querySelector(spec.live[0]);
    live.classList.replace("tab-part", "tab-live");
    ph.style.paddingTop = `calc(${heights[0] || live.offsetHeight}px + var(--space-4))`;
    for (const [left, top, width, tall] of boxes || []) {
      ph.appendChild(tabSkeletonPiece({ position: "absolute", left: `${left}px`, top: `${top}px`, width: `${width}px`, height: `${tall}px` }));
    }
    return !!boxes?.length;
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
      if (!spec.live || !drawBoxes(ph, page, spec)) spec.build((style, bars) => ph.appendChild(tabSkeletonPiece(style, bars)));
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
    pageArrives.after(() => rememberBoxes(page));
    if (!ph) return;
    page.removeAttribute("aria-busy");
    page.classList.replace("tab-loading", "tab-revealing");
    ph.classList.add("tab-placeholder-leaving");
    setTimeout(() => {
      ph.remove();
      page.classList.remove("tab-revealing");
      page.querySelector(":scope > .tab-live")?.classList.remove("tab-live");
      for (const part of TAB_SKELETONS[page.id.replace(/^tab-/, "")]?.live || []) page.querySelector(part).style.minHeight = "";
    }, 260);
  }

  Object.assign(window, { tabPlaceholder });
})();
