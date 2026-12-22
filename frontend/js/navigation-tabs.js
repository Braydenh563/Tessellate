// navigation-tabs.js: tab switching and skeletons, out of navigation.js (L-world-class-914 size cap).
// Classic script, loaded right after navigation.js, so top-level order is unchanged.

//: The one wait with no shape to draw (DESIGN.md, "Loading, one family"): the ring and what is coming, centred in
//: the area it stands in, after a beat so a fast load never flashes it. A list with a known shape uses showSkeletons.
function loadingLine(label, tag = "p") {
  const el = document.createElement(tag);
  el.className = "loading-line";
  el.setAttribute("role", "status");
  //: Words a task after insertion: a live region announces a change, not a node born full (1374).
  setTimeout(() => setLabel(el, `ph:spin ${label}`), 0);
  return el;
}

//: **The arriving page takes focus after the frame** (L-general-1107, 1111: `focus()` settles style and layout, and inside
//: `switchTab` that was the whole arriving page, 49 + 22ms at 4x on a Notes jump from Tasks): checked then, since a field
//: focused meanwhile keeps it and a tab left meanwhile is not pulled back.
function focusArrivingPage(name) {
  afterFrames(() => setTimeout(() => {
    if (prefs.get("activeTab", null) !== name || (document.activeElement && document.activeElement !== document.body)) return;
    document.getElementById(`tab-${name}`)?.focus({ preventScroll: true });
  }), 1);
}

async function switchTab(name) {
  if (!(await confirmLeavingUnsavedWork(name))) return;
  surfaceBuild(name);
  SURFACES.idleArm();
  infoOff(); refreshAiGreeting.closeLook(name); //: the hero's look panel previews the dashboard
  usageCount(`tab:${name}`);
  // Profiled directly: leaving the Graph tab left `graphSimulation` running (only `.stop()`-ed before a rebuild), so its
  // tick handler cost main-thread time on every other tab until alpha decayed. Under 6x CPU throttling on a 120-note
  // graph, Dashboard busy time measured 21% before opening Graph, 58% right after leaving it, back to ~20% only ~12s
  // later: easily misread as "the app feels slow". Stopping on leave is safe: `renderGraph()` makes a fresh simulation.
  const leavingGraph = prefs.get("activeTab", null) === "graph" && name !== "graph";
  //: Leaving Notes forgets the last card clicked (L709): it is the open note only while you are there.
  //: `getElementById`, not `$`: an unbuilt Notes surface has no card to forget, and `$` would build it (1,092 elements) on a Documents open.
  if (name !== "notes") delete document.getElementById("entry-list")?.dataset.lastCard;
  //: **An open document is parked, not closed, by a move to another top tab** (L-documents-184, the owner: boards and maps
  //: stay open on the Library and a document did not). The editor, its caret, scroll and draft stay where they are (the page is only
  //: hidden; `confirmLeavingUnsavedWork` saved it), and the Library tab press brings it back (phone-shell.js).
  const from = prefs.get("activeTab", null);
  if (name === "library" || name === "documents") window.docParked = false;
  else if (from === "documents") window.docParked = typeof docIsOpen === "function" && docIsOpen();
  if (from === "documents" && name !== "documents") window.docViewSize?.release(); //: the full screen the editor took is given back on leaving it (L-documents-258)
  recordTabVisit(name, switchTab.sectionOnScreen(name));
  //: The next 400ms belong to the page arriving (INBOX 580): the companion's
  //: paced animations hold still through them (`nameMarkBuddyTempo`), so the
  //: main thread's frames go to the new page.
  window.uiSettlingUntil = performance.now() + 400;
  revealTab(name);
  //: A tab with its own accent (Settings, Appearance) recolours as it opens, and the one it leaves goes back (L-ui-modernisation-508).
  if (prefs.has("accent-tabs")) applyEffectiveAccent();
  //: **A switch from the keyboard's blind side starts the Tab walk in the page** (L-ui-modernisation-609): with focus on
  //: the body (a chord, the palette, a back press) the first Tab began in the chrome, 22 to 23 stops before the page.
  //: The page itself (`tabindex="-1"`, no ring: `.tab-page:focus-visible`) takes it; a press on a tab button keeps its own.
  if (!document.activeElement || document.activeElement === document.body) focusArrivingPage(name);
  //: L-general-689: a screen reader hears which page it landed on; the tab press moves no focus, so nothing else says it.
  const tabLabel = document.querySelector(`#tab-bar [data-tab="${name}"]`)?.textContent.trim();
  if (tabLabel && from !== name) announce(`${tabLabel} page`, { settle: 250 });
  if (leavingGraph) {
    //: `typeof` first: leaving Graph before its bundle has arrived (a press on
    //: another tab inside the fetch) reads a name graph.js declares, and a
    //: bare read of an undeclared name throws (`graphcoldlayout.js`). With
    //: no bundle there is no simulation to stop.
    if (typeof graphSimulation !== "undefined") graphSimulation?.stop();
    // The canvas renderer's simulation is in a Worker, so there is no
    // `graphSimulation` to stop: the same "a cooling layout must not go on
    // running in a tab nobody is looking at" rule needs its own message.
    window.gcStop?.();
    // Full screen is a state of the map, not of the app, and it now hides the
    // top bar and the status bar with it. Leaving the tab while it is on (the
    // command palette and the keyboard shortcuts still work with the chrome
    // hidden) would otherwise land somebody on another tab with no tab bar to
    // get back with.
    if ($("graph-card")?.classList.contains("graph-fullscreen")) toggleGraphFullscreen();
  }
  //: The constellation stays up: it stops drawing out of view by itself (dash-art.js `sight`), and a return redraws nothing.
  // The Library's Images/Files sub-tab polls `/media` every six seconds
  // (library.js), and only another Library *sub-tab* stopped it: leaving the
  // Library itself left it fetching on every other tab until the person came
  // back (INBOX 424 d). Stopped on leaving; restarted on return when that sub-tab is still the one showing.
  if (typeof stopLibraryImagesPoll === "function") {
    if (name !== "library") stopLibraryImagesPoll();
    else if ($("library-view-media") && !$("library-view-media").classList.contains("hidden")) startLibraryImagesPoll();
  }
  //: **The page is revealed first and its data loaded second, with the tab's
  //: own code fetched in between** (WORLD_CLASS_PLAN A1). Everything above
  //: this line is DOM and it stays synchronous, so a tab press still paints
  //: the new page in the same frame it was pressed in; everything below calls
  //: into the file that draws the tab, which for Graph, Library and Documents
  //: may not have been fetched yet. `ensureModule` resolves immediately once
  //: a bundle is in, so this costs one microtask on every visit after the
  //: first. Callers do not await this function (a tab press is not something
  //: to wait on), and the three that do need the tab's code on the next line
  //: say so: the back/forward restore, `#conv-browse-all`, and
  //: `refreshActiveTab`.
  const lazy = TAB_MODULES[name];
  //: **The page is inert until its code is in.** The tab is drawn from
  //: index.html, so between the reveal above and the bundle's arrival every
  //: control on it is on screen and live while the functions its listeners
  //: call (here, wiring.js) do not exist yet: measured on a held-back bundle,
  //: changing the graph's layout threw "setGraphPhysicsEnabled is not
  //: defined", and the zoom buttons, the options' switches and the fit button
  //: read graph.js's state the same way (`scratchpad/ui-sweeps/graphcoldlayout.js`).
  //: `inert` closes the window for every control at once, pointer and
  //: keyboard, rather than one guard per listener; it is set only on the
  //: first visit, so a later switch to a tab that holds focus does not blur it.
  const lazyPage = lazy && !lazyTabsReady.has(lazy) ? $(`tab-${name}`) : null;
  if (lazyPage) {
    lazyPage.inert = true;
    tabPlaceholder(lazyPage, true);
  }
  try {
    if (lazy) await ensureModule(lazy);
  } catch (error) {
    if (lazyPage) tabPlaceholder(lazyPage, false);
    throw error;
  } finally {
    if (lazyPage) lazyPage.inert = false;
  }
  if (lazy) lazyTabsReady.add(lazy);
  let drawing = null;
  if (name === "chat") {
    //: The composer paints first (CHAT_PLAN 8 row 6): the welcome and the
    //: starter chips cost 60 to 120 ms of layout at 390 and were drawn
    //: before the frame that showed the box you came to type in.
    //: The focus too (INBOX 1534: in the press it forced 100 to 140ms of style at 4x).
    requestAnimationFrame(() => setTimeout(() => {
      if (prefs.get("activeTab", null) !== "chat") return;
      //: **The composer takes the caret, but not the focus ring, on arrival.**
      //: Reported as "chat panel shadow". Measured on a freshly loaded Chat tab
      //: (`scratchpad/ui-sweeps/chatshadow.js`): `.chat-dock` computed
      //: `box-shadow: rgba(79,109,245,0.14) 0 0 0 3px` with an accent-mixed
      //: border, and `dockFocusWithin: true` with `#chat-input` as the active
      //: element, all before anyone had touched anything. It is not a shadow,
      //: it is `.chat-dock:focus-within`'s accent ring, and the focus that
      //: lights it is the one below, not the reader's. So every visit to Chat
      //: opened with a permanent blue halo round the composer, the loudest
      //: thing on the screen and the only element in the app that rings itself
      //: on load.
      //:
      //: The focus stays (arriving able to type is the point of it); the ring
      //: waits until the focus is the reader's own. `chatDockArmRing` below
      //: takes the marker back off at the first key, the first press inside the
      //: dock, or the moment focus leaves it, so a deliberate click into the
      //: composer rings exactly as it did.
      chatDockSuppressRing();
      $("chat-input").focus({ preventScroll: true });
      // Nothing in a hidden tab can be measured, so the composer's fit is done
      // here rather than at startup, the window may well have changed size
      // since the last time this tab was visible.
      refitComposer();
      renderChatEmptyState(); // welcome placeholder when the thread is empty
      loadChatSuggestions();
    }));
  }
  //: A return to the tab refreshes what is drawn in place (INBOX 602).
  if (name === "dashboard") whenScriptsLoaded().then(() => renderDashboard({ refresh: true }));
  if (name === "graph") {
    // A fresh visit to the tab frames the whole map; the filter/slider
    // changes that call renderGraph() again while already on this tab
    // leave whatever the user last panned or zoomed to alone (graph.js).
    graphAutoFitDone = false;
    const layout = graphLayout();
    const layoutSelect = $("graph-layout");
    if (layoutSelect) layoutSelect.value = layout;
    
    // Same for what the colours mean (and, INBOX 430, what the sizes mean): a
    // saved setting the control does not show is a control that lies about the
    // map beside it.
    for (const id of ["graph-colour", "graph-size"]) {
      const saved = prefs.get(id, null);
      const select = $(id);
      if (saved && select && [...select.options].some((o) => o.value === saved)) select.value = saved;
    }
    // Match the saved layout on arrival, not only on change, otherwise a
    // notebook left on Tree comes back with two live-looking dead sliders.
    setGraphPhysicsEnabled(graphLayout());
    setGraphOptionsOpen(prefs.get("graph-options-open", null) === "1");
    setTracePanelOpen(prefs.get("graph-trace-open", null) === "1");
    renderGraph.visit = true; // a return to the tab keeps a settled map (L-general-505)
    drawing = renderGraph();
  }
  if (name === "timeline") openTimelineTab();
  if (name === "documents") {
    drawing = loadDocuments();
    renderDocStorage();
  }
  if (name === "library") drawing = loadLibrary();
  if (name === "reminders") {
    refreshReminderDefaults();
    loadReminders();
  }
  //: The first visit's placeholder gives way once the tab has drawn, or
  //: after 800ms whatever it is doing (`tabPlaceholder`).
  if (lazyPage) Promise.race([drawing, new Promise((r) => setTimeout(r, 800))]).finally(() => tabPlaceholder(lazyPage, false));
}
//: The address names what the tab shows, not only the tab (L-whiteboard-112): a board left open on the Library
//: came back as '#/library', so a reload dropped to the All list.
switchTab.sectionOnScreen = (name) => {
  const shown = (id) => document.getElementById(id) && !document.getElementById(id).classList.contains("hidden");
  return name === "library" && window.currentBoardId && shown("wb-canvas-view") && shown("library-view-whiteboard") ? `board:${window.currentBoardId}` : null;
};

//: **A heavy tab's first visit shows its shape, not its raw insides**
//: (INBOX 580, the owner: "features like the graph etc need to be more
//: smooth in transitions and cheap to hide the ugly loading glitches").
//: Graph, Library and Documents fetch their own code the first time
//: (`TAB_MODULES`), and until it and their first draw are in, the page was
//: its bare markup: measured (`scratchpad/ui-sweeps/smooth1005-tabs.js`,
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
//: page), all `.skeleton` pieces, and past `TAB_SKELETON_NAME_MS` a ring and
//: the surface's name ("Opening the graph…") say it is on its way.
//: Inline styles through the CSSOM (the CSP allows those) because the boot
//: stylesheets are at their cap; every length is a token.
const TAB_SKELETON_NAME_MS = 400;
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
};

function tabSkeletonPiece(style, bars = true) {
  const el = document.createElement("div");
  el.className = "skeleton";
  el.setAttribute("aria-hidden", "true");
  Object.assign(el.style, { margin: "0", height: "auto", minHeight: "0" }, style);
  //: The title and text bars `.skeleton` draws are right on a tile or a row
  //: and wrong on a canvas, a dock or a wrapper: there they are the "line".
  if (!bars) el.style.setProperty("--sk-bar", "transparent");
  return el;
}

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
    const spec = TAB_SKELETONS[page.id.replace(/^tab-/, "")];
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
    if (!spec) {
      ph.classList.add("skeleton");
      ph.setAttribute("aria-hidden", "true");
    } else {
      Object.assign(ph.style, { display: "grid", gridTemplateRows: spec.rows, gap: "var(--space-4)" });
      ph.appendChild(tabSkeletonDock());
      spec.build((style, bars) => ph.appendChild(tabSkeletonPiece(style, bars)));
      //: The loading family's line (`loadingLine`, DESIGN.md "Loading, one family"), on a pill so the words
      //: read over the outline, and its fade held to TAB_SKELETON_NAME_MS: the outline first, then the name.
      const status = loadingLine(`Opening ${spec.name}…`);
      status.classList.add("tab-ph-status");
      //: Centred in the last row, the list's own area (L-ui-modernisation-1368): it sat in the dock row, a
      //: bar under the top bar (`inset-inline` on a grid child shrank it to 545px at the left, 1440).
      Object.assign(status.style, { position: "absolute", inset: "0", gridColumn: "1 / -1", gridRow: "-2 / -1", justifySelf: "center", alignSelf: "center", minBlockSize: "0", padding: "var(--space-3) var(--space-5)", background: "var(--card)", border: "1px solid var(--border)", borderRadius: "var(--radius-pill)", pointerEvents: "none", animationDelay: `${TAB_SKELETON_NAME_MS}ms` });
      ph.appendChild(status);
    }
    //: Named, so the page's class changes restyle these and not the whole pane (07-whiteboard-misc.css, `.tab-part`).
    for (const part of page.children) part.classList.add("tab-part");
    page.prepend(ph);
    page.classList.add("tab-loading");
    page.setAttribute("aria-busy", "true");
    return;
  }
  if (!ph) return;
  page.removeAttribute("aria-busy");
  page.classList.replace("tab-loading", "tab-revealing");
  ph.classList.add("tab-placeholder-leaving");
  setTimeout(() => {
    ph.remove();
    page.classList.remove("tab-revealing");
  }, 260);
}

// --- Timeline: moved to timeline.js --------------------------------------------
// The Timeline tab (§10B, TIMELINE_PLAN.md) lives in timeline.js, loaded at
// boot right after dashboard.js. Two things that sat inside its old line
// range stay here: `stripMarkdownPreview`, because `plainText` (earlier in
// this file) is built on it and is called app-wide, and the graph's layout picker
// listener, which is the graph's control. See timeline.js's header.

// The preview is the raw note text sliced to 120 chars server-side (§37J): 
// `**bold**` and `# a heading` showed their literal punctuation in the one
// place they're smallest and most cramped to read. Full `renderMarkdown`
// builds block-level DOM (headings, code blocks with a copy button) that
// doesn't make sense clamped to two lines inside a button, so this strips the
// syntax to plain words instead. The slice can land mid-token, `**bold te`
// with no closing `**`, so every rule here deletes delimiter characters
// outright rather than matching opening/closing pairs, which handles a
// truncated run the same way as a complete one.
function stripMarkdownPreview(text) {
  return previewBlocks(text)
    .replace(/^#{1,6}\s+/gm, "")
    .replace(/^>\s?/gm, "")
    .replace(/^[-*+]\s+/gm, "")
    .replace(/^\d+\.\s+/gm, "")
    .replace(/`{1,3}/g, "")
    .replace(/\*\*/g, "")
    .replace(/__/g, "")
    .replace(/~~/g, "")
    .replace(/[*_](?=\S)|(?<=\S)[*_]/g, "")
    .replace(/!?\[([^[\]\n|]*)(?:\|[^[\]\n]*)?\]\([^()\n]*\)?/g, "$1");
}

// --- Notes sub-tabs ---------------------------------------------------------------
// Four full-height cards stacked on one page meant scrolling past three forms
// you weren't using to reach your notes (roadmap §10). Folding each card
// helped, but it was mitigation: you still had four things to manage.
//
// The per-card collapse chevrons are retired here rather than kept alongside.
// Two mechanisms for hiding the same card is exactly the trap that had the
// Notes sections not collapsing at all a few sessions ago, one implementation
// quietly undoing the other.

const NOTES_SECTIONS = ["browse", "capture", "writing-room", "ask", "questions", "goals", "tasks", "promises"];
const NOTES_SECTION_STORE = "notesSection";

// --- a new session starts at the front of every tab ----------------------------
//
// Reported directly: "Ive had times where I log into the app, click on the
// notes tab, and the tab is selected on 'Writing room' instead of 'Your
// Notes' because that must have been what I was on last."
//
// **Which sub-tab you are on is not a preference; it is where you happen to
// be standing.** Reopening on the last *tab* is useful, you were working on
// something. Reopening three levels in, on a sub-tab you visited once a week
// ago, is not: it reads as the app being in a state you did not put it in,
// and the deeper the restore the more true that is. So a new session lands on
// each tab's front page.
//
// `sessionStorage`, not a timestamp or a login hook, and the distinction it
// draws is exactly the right one: it survives a reload (F5, or the desktop
// window reloading itself after an update) and is cleared when the tab or the
// app window closes. So "I refreshed" keeps your place and "I started the app
// again" does not.
//
// Only navigation is reset. `library-view`'s grid/list, the timeline's own
// bucket size, reminders' list/calendar and the document editor's Live/Source
// choice are display preferences someone deliberately set, and clearing those
// would be a different, and unwanted, change.
const SESSION_STARTED_KEY = "mm-session-started";
const NAVIGATION_KEYS = [NOTES_SECTION_STORE];

function resetNavigationForNewSession() {
  try {
    if (sessionStorage.getItem(SESSION_STARTED_KEY)) return false;
    sessionStorage.setItem(SESSION_STARTED_KEY, "1");
  } catch {
    // Storage can throw outright (a private window, a shell with site data
    // blocked). Not resetting is the safe answer, it leaves the previous
    // behaviour rather than resetting on every single navigation.
    return false;
  }
  for (const key of NAVIGATION_KEYS) prefs.remove(key);
  return true;
}

// Run at load, before anything can have navigated. One-shot per session: a
// reload inside the same session finds the marker and leaves your place
// alone, which is the distinction sessionStorage draws for free.
resetNavigationForNewSession();

function resetNavigationToDefaults() {
  //: Every tab but the one on screen, which is what was locked (audit b2).
  const here = document.body.dataset.tab;
  if (here !== "notes") for (const key of NAVIGATION_KEYS) prefs.remove(key);
  //: Not a visit: recorded, it rewrote the address the unlock reopens.
  const walking = tabHistory.navigating;
  tabHistory.navigating = true;
  // The Library's switcher keeps its state in the DOM, not in storage, so
  // click its default button: the real handler shows the right section.
  const allTab = document.querySelector(
    '#library-subtabs button[data-target="library-view-documents"]'
  );
  if (here !== "library" && allTab && !allTab.classList.contains("active")) allTab.click();
  //: `getElementById`, not `$`: `$` would build the Notes pane on every unlock (audit 1030 Y5).
  if (here !== "notes" && document.getElementById("notes-subtabs")?.dataset.ready) {
    showNotesSection("browse");
  }
  tabHistory.navigating = walking;
}

function activeNotesSection() {
  const saved = prefs.get(NOTES_SECTION_STORE, null);
  return NOTES_SECTIONS.includes(saved) ? saved : "browse";
}

//: After a reload the Ask box is empty: the answer this tab last asked comes back from
//: Ask history, sources and all (L-chat-554). Nothing is asked again. Called with the
//: question when an answer lands (ask-compose.js), and without one when Ask is shown.
async function askReloadAnswer(asked) {
  try {
    if (asked) return sessionStorage.setItem("ask-open-question", JSON.stringify({ q: asked, at: Date.now() }));
  } catch {
    return;
  }
  let kept = null;
  try { kept = JSON.parse(sessionStorage.getItem("ask-open-question") || "null"); } catch {}
  const question = kept?.q;
  //: Nor over a question typed or failed since (the box says it).
  const busy = () => $("ai-answer")?.textContent.trim() || $("question")?.value?.trim();
  if (!question || busy()) return;
  const body = await apiJson(`/ask-history?${new URLSearchParams({ q: question, limit: "5" })}`, { silent: true }).catch(() => null);
  //: Only a turn written for this ask: an answer that was never saved (a quiz reply, a private turn) must not
  //: bring back an older turn that asked the same words, which read "asked 13h ago" under a fresh answer
  //: (L-chat-694). A minute of slack for the clocks of the page and the server.
  const since = (kept.at || 0) - 60000;
  const turn = body?.turns?.find((row) => row.question === question && (parseServerTime(row.created_at)?.getTime() || 0) >= since);
  if (turn && !busy() && (await ensureModule("askHistory"))) viewAskHistoryTurn(turn.id);
}

//: **The pressed tab button's stop** (L-general-541; `revealTab`): its write while it held focus settled the
//: press's style inside the click (2 to 7ms of every press at 4x). Two frames on, at the companion's clean point: by then a pointer press has handed the focus to the page
//: (`focusTabPage`, queued first), and a write on a button without focus settles nothing. Read when it runs,
//: so a second press in between keeps the stop that press gave.
revealTab.tabStop = (button) => {
  afterFrames(() => {
    const write = () => { button.tabIndex = button.classList.contains("active") ? 0 : -1; };
    if (typeof nmb === "object") nmb.afterClean(write);
    else write();
  });
};

//: The sub-tabs whose code loads when they are first shown: each hears its own event, every time.
function showLazyNotesSection(name) {
  //: Each re-reads every time: the agent may have ticked a goal in Chat, a box ticked in a note shows in
  //: Tasks (L-general-992), and a note written since may have settled a promise.
  if (["goals", "tasks", "promises"].includes(name)) {
    ensureModule(`${name}View`).then((ok) => ok && document.dispatchEvent(new Event(`${name}:show`)));
  }
  //: A phone's strip holds four of the eight: one opened by a link or the palette comes into sight.
  const tab = document.querySelector(`#notes-subtabs [data-section="${name}"]`);
  if (tab) afterFrames(() => { tab.parentNode.scrollLeft = tab.offsetLeft - 40; });
}

function showNotesSection(name, { focus = false } = {}) {
  const wanted = NOTES_SECTIONS.includes(name) ? name : "browse";
  //: The strip first, while only it is restyled: a new tabindex on the focused (pressed) button makes Blink
  //: bring the style and layout up to date at once, and after the panels below had changed that was the
  //: whole Notes list (L-general-435: 30 to 72 ms of style and 15 to 33 ms of layout forced per press).
  let focusing = null;
  for (const button of document.querySelectorAll("#notes-subtabs button")) {
    const active = button.dataset.section === wanted;
    button.classList.toggle("active", active);
    button.setAttribute("aria-selected", active);
    // Roving tabindex: the strip is one tab stop, arrows move within it.
    button.tabIndex = active ? 0 : -1;
    if (active && focus) focusing = button;
  }
  //: Focus after every write (L-general-440): inside the loop it styled the page once per button.
  focusing?.focus();
  // The picker lists documents that may have been created since this page
  // loaded: a stale list is how "add to document" ends up offering nothing.
  if (name === "capture") {
    loadCaptureDocuments();
    extraNoticeMount($("xn-voice"), "voice");
    //: The strip's More, line numbers and fold buttons are mounted by the Library bundle, which
    //: waited for the box's first focus, so they were missing until the owner clicked in
    //: (L-ui-modernisation-305). Fetched on showing Capture, they are there at rest.
    ensureModule("library");
  }
  if (name === "writing-room") {
    draftSaveMenuInit();
    //: The split button's sheet is the Library's: without it Save and its caret stood apart until a box was clicked.
    ensureModule("library");
  } else if (name === "ask") askReloadAnswer();
  //: Questions (row 7) re-reads its list each time it is shown.
  if (name === "questions") {
    initQuestionsView();
    loadQuestions();
  }
  showLazyNotesSection(name);
  //: A sub-tab move is a history step, **only when Notes is the tab on screen** (INBOX 311): boot sets a
  //: hidden tab's default section twice (`initNotesSubtabs`, the first `loadEntries`), and recording those
  //: left `["notes:browse", "dashboard", "notes:browse"]` while the Dashboard was drawn, so Back went nowhere real.
  if ((prefs.get("activeTab", null) || "dashboard") === "notes") {
    recordTabVisit("notes", wanted);
  }
  //: A switch inside Notes cross-fades the panel (L414): marked on the page for the frame that
  //: shows it, since `@starting-style` cannot tell this from the page arriving (05-sidebars-themes.css).
  const page = $("tab-notes");
  if (page && !page.classList.contains("hidden") && $(wanted)?.classList.contains("hidden")) {
    page.classList.add("section-switch");
    setTimeout(() => page.classList.remove("section-switch"), 400);
  }
  //: A panel that was hidden and is on a Notes page already shown fades in; an
  //: arrival is the page's own fade (`@starting-style` cannot tell the two apart).
  const arriving = $(wanted);
  const wasHidden = !!arriving && arriving.classList.contains("hidden");
  const pageShown = !$("tab-notes")?.classList.contains("hidden") && !$("tab-notes")?.classList.contains("tab-loading");
  //: **The fade restarts without a read** (L-general-440, keydown on #notes-subtabs: the
  //: restart by a width read forced the panel's style and layout, 39 + 20 ms at 4x, then styled
  //: it again for the class). A panel loses the class as it is hidden, and an animation starts
  //: when a `display: none` element is shown wearing it, so the class goes on with the write.
  for (const id of NOTES_SECTIONS) {
    //: A section not wanted and not built yet stays unbuilt (`$` would build it): Questions, Goals, Tasks and Promises are templates.
    const card = id === wanted ? $(id) : document.getElementById(id);
    if (!card) continue;
    card.classList.toggle("hidden", id !== wanted);
    if (id !== wanted) card.classList.remove("section-arriving");
  }
  toastLift();
  if (wasHidden && pageShown) {
    //: Hidden until now, so no fade of its runs: the class starts one with no layout read to restart it
    //: (L-general-435: a width read and an animations query laid the list out twice, 57 to 106 ms forced per press).
    const settle = () => arriving.classList.remove("section-arriving");
    arriving.classList.add("section-arriving");
    arriving.addEventListener("animationend", settle, { once: true });
    //: Reduced motion runs no animation, so nothing may fire animationend; the timer settles it then.
    setTimeout(settle, 400);
  }
  prefs.set(NOTES_SECTION_STORE, wanted);
  //: Ask's answer and the draft carry static assistant heads (INBOX 471).
  paintAssistantHeads($(wanted) || document);
  //: The connections rail belongs to the list (notes-list.js): it leaves with
  //: Browse and comes back with it.
  scheduleNotesRail(wanted === "browse");
  // A textarea measured while its section is display:none reports
  // scrollHeight 0, so autoGrow collapsed the capture box to its minimum and
  // it only sprang open once clicked (user-reported). Re-measure now that the
  // section is actually visible. Only the section just shown changed.
  //: In the next frame, where the layout it reads is the one the frame draws, not a second one forced here.
  afterFrames(() => autoGrowVisible($(wanted) || document), 1);
}

//: **A plain paragraph of `renderMarkdown`**, moved here whole from its loop (its size and branch seeds only shrink) with two
//: additions (L-documents-260): `<p align="center">text</p>` is drawn as a paragraph with that `align` (only the four values, the
//: attribute is never copied from the text), and a link on its own line to an uploaded mp4 or webm is a `<video controls>` player.
//: On the function, not in the shared scope (its name count is capped).
renderMarkdown.paragraph = function (box, para) {
  //: A link on a line of its own is a card (CHAT_PLAN.md decision 12); inside a sentence it stays inline.
  const ln = para.length === 1 ? LONE_LINK.exec(para[0]) : null;
  if (ln) {
    const u = ln[2] || ln[3];
    if (isRenderableUrl(u)) {
      box.appendChild(linkCard(u, ln[1] || ""));
      return;
    }
  }
  const vid = para.length === 1 ? /^\s*\[([^\]]{0,300})\]\((\/media\/[^\s)]{1,300})\)\s*$/.exec(para[0]) : null;
  if (vid && window.imageLayout?.isVideo(vid[2])) {
    box.appendChild(imageLayout.video(vid[2], vid[1]));
    return;
  }
  const al = /^\s*<p align="(left|center|right|justify)">([\s\S]*)<\/p>\s*$/.exec(para.join("\n"));
  const p = document.createElement("p");
  if (al) {
    p.setAttribute("align", al[1]);
    para = al[2].trim().split("\n");
  }
  //: `<br>` (INBOX 172) and two spaces at a line's end (the signature block) break a line inside the paragraph.
  para.join(" ").replace(/ {2} /g, "<br>").split(/<br\s*\/?>/i).forEach((t, n) => {
    if (n) p.appendChild(document.createElement("br"));
    appendInline(p, t);
  });
  box.appendChild(p);
};
