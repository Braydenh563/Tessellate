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

//: **A page arrives as one piece** (docs/DESIGN.md; the owner, 2026-12-22: "it like shows panel at a time starting with
//: the top. it needs to be smoother and more professional and handled for every page load"). The one rule, for a tab, a
//: section inside one, the dashboard behind the lock screen and a dialog; no page has its own:
//:   - a page already drawn is shown at once and refreshes in place (null is returned: there is nothing to hold);
//:   - a first visit is laid out in its own box, unseen, while the page being left stays on screen, for up to
//:     PAGE_HOLD_MS; drawn by then, it is shown whole in one fade, and nobody saw it load;
//:   - not drawn by then, its outline takes its place (`tabPlaceholder`) and the whole page replaces that, once;
//:   - past PAGE_LATE_MS what is drawn is shown, and a panel still waiting keeps its place with its own skeleton and
//:     fades in alone (`clearSkeletons`).
//: Drawn means the promises given to `wait` are done and no list inside is still holding skeletons: `showSkeletons` and
//: `clearSkeletons` report to it, so a loader that uses them needs nothing more.
lazyScript("/js/page-ahead.js"); //: ready before the password is: the first page's reads leave with it
const PAGE_HOLD_MS = 300;
const PAGE_LATE_MS = 1500;
pageArrives.live = new Set();
//: Work for later (a warm of the next page's code) starts when no page is on its way: beside one, it is what makes it late.
pageArrives.waiting = [];
pageArrives.after = (run) => (pageArrives.live.size ? pageArrives.waiting.push(run) : (window.requestIdleCallback || setTimeout)(run));
//: A line that lands while its page's outline is up is written as the page comes, not under the eyes of someone reading it.
pageArrives.with = (el, run) => { const a = pageArrives.over(el); if (a) a.last.push(run); else run(); };
//: Capture takes the caret as it is shown: its editor's 25 files, run then, kept the page back 100 ms and more.
pageArrives.module = async (el, bundle) => {
  if (pageArrives.over(el)) await new Promise((go) => pageArrives.after(go));
  return ensureModule(bundle);
};
pageArrives.over = (el) => { for (const a of pageArrives.live) if (a.to.contains(el)) return a; };
//: **What a page is whole without, but moves for** (a card's counts, a filing's offer, a dock's number): the page waits for it
//: while the one being left is still up, and never lets it bring the outline on.
pageArrives.soon = (el, work) => {
  const a = pageArrives.over(el);
  if (a?.held) a.wait(Promise.race([work, new Promise((late) => setTimeout(late, a.until - performance.now() - 60))]));
  return work;
};
//: A page that is one thing (the graph: `wait`'s `sole`) has nothing else to show: its outline stays, four times as long at most.
pageArrives.late = (a, timers, whole) => (a.sole && a.owed && performance.now() < a.until + 4 * PAGE_LATE_MS ? timers.push(setTimeout(pageArrives.late, PAGE_HOLD_MS, a, timers, whole)) : whole());
//: A window comes with the dim behind it: the dim alone was a grey screen for a third of a second.
pageArrives.veil = (to) => (to.parentElement.matches(".modal-overlay") ? to.parentElement : to);
//: The one fade a page comes in by, the first time and every time back: a parked page (`.hidden` keeps it laid out) has no `@starting-style`.
pageArrives.fade = (to) => {
  if (!to || to.parentElement.closest(".page-in")) return; //: a section of a page that is fading in comes with it
  to.classList.add("page-in");
  clearTimeout(to.pageIn);
  to.pageIn = setTimeout(() => to.classList.remove("page-in"), 400);
};
pageArrives.ahead = { end() {} }; //: page-ahead.js brings the rule
//: The page being left is held where it stands (a section: cut to what its page was showing of it). `ahead`: only read, by a
//: press that writes before it leaves. Read after its writes, the box laid the page out again (157 of 207 ms in the owner's log).
pageArrives.box = (page, box) => { for (const side of ["top", "left", "width", "height"]) page.style.setProperty(`--stay-${side}`, `${box[side]}px`); };
pageArrives.stay = (from, ahead = false) => {
  if (from.classList.contains("page-staying")) return;
  const [box, page = box] = from.stands || [from.getBoundingClientRect(), from.closest(".tab-page, .modal-content")?.getBoundingClientRect()];
  if (ahead) {
    from.stands = [box, page];
    queueMicrotask(() => delete from.stands);
    return;
  }
  pageArrives.box(from, box);
  from.style.setProperty("--stay-cut", `${Math.max(0, page.top - box.top)}px -100vw ${Math.max(0, box.bottom - page.bottom)}px`);
  from.classList.add("page-staying");
};
//: What stands beside a section being left (the Notes column) is held with it, and goes with it.
pageArrives.beside = (from, el) => { for (const a of pageArrives.live) if (a.held && a.from === from) (a.also ||= new Set()).add(el), pageArrives.stay(el); };
//: The page being left stands where it is. `data-beside` names what stands by it for good (the note beside the list):
//: both read where they are, then both held.
pageArrives.hold = ({ from }) => {
  if (!from) return;
  const by = from.dataset.beside, beside = by && document.getElementById(by);
  if (beside) pageArrives.stay(beside, true);
  pageArrives.stay(from);
  if (beside) pageArrives.beside(from, beside);
};
//: The press reveals a page and the next task draws it: with the code and the data already in, both ran as one (a first
//: Graph was 113ms of script in the press at 4x CPU). A window out of sight has no frames to wait for.
pageArrives.seen = (a) => (a?.from && !document.hidden ? new Promise((go) => afterFrames(() => setTimeout(go), 1)) : null);
//: Whether `el` is in a page being left that is still on screen: it is not to change.
pageArrives.holds = (el) => [...pageArrives.live].some((a) => a.held && a.from?.contains(el));
function pageArrives(to, from = null, { hold = PAGE_HOLD_MS, shown = null } = {}) {
  const around = pageArrives.over(to);
  if (around) return around.keep(), around; //: a section of a page that is itself arriving comes with it
  if (from === to || (!from && !shown && !to.closest(".hidden"))) return null; //: on screen already
  const began = performance.now(), again = !!to.dataset.arrived;
  const inside = []; //: what a section of this page is still waiting for: the page waits for it instead
  for (const other of pageArrives.live) {
    if (to.contains(other.to)) inside.push(...other.works);
    if (!to.contains(other.to) && other.to !== from && !(from && other.from === from) && !other.shown) continue;
    //: Another page was asked for meanwhile: it takes over what still covers the window (the curtain, or the page before).
    if (other.shown && !again) [hold, shown, other.shown] = [Math.max(0, other.until - began), other.shown, null];
    if (other.held && other.from) [from, other.from] = [other.from, null];
    other.end(other.to === from && !again);
  }
  if (again) return pageArrives.fade(from && to), null;
  const parts = new Set([to]);
  const a = { to, from, held: true, shown, until: began + hold, owed: 1, lists: new Set(), works: [], last: [] };
  pageArrives.live.add(a);
  pageArrives.hold(a);
  //: The caller hides it after this, in the same task; it goes when the new page comes (`leave`).
  a.keep = () => queueMicrotask(() => a.held && a.from?.classList.remove("hidden"));
  a.keep();
  const veil = pageArrives.veil(to);
  veil.classList.add("page-arriving");
  const leave = () => {
    if (!a.held) return;
    a.held = false;
    a.from?.classList.replace("page-staying", "hidden");
    for (const el of a.also || []) el.classList.remove("page-staying");
    veil.classList.remove("page-arriving");
    a.shown?.();
    a.shown = null;
  };
  a.end = (outlined = false) => {
    for (const timer of timers) clearTimeout(timer);
    pageArrives.live.delete(a);
    for (const run of a.last) run();
    leave();
    if (!pageArrives.live.size) pageArrives.waiting.splice(0).forEach(pageArrives.after);
    if (!outlined) window.tabPlaceholder?.(to, false);
  };
  //: The outline is up from here, so the page is no longer a surprise: it is one more change, never a run of them.
  const outline = async () => {
    await lazyScript("/js/page-outline.js");
    if (!a.held || !pageArrives.live.has(a)) return;
    window.tabPlaceholder?.(to, true);
    leave();
  };
  const whole = () => {
    if (!pageArrives.live.has(a)) return;
    const held = a.held;
    a.end();
    for (const part of parts) part.dataset.arrived = "1";
    if (held && a.from) pageArrives.fade(to);
  };
  const timers = [setTimeout(outline, hold), setTimeout(() => pageArrives.late(a, timers, whole), Math.max(hold, 0) + PAGE_LATE_MS - PAGE_HOLD_MS)];
  const drawn = () => !a.owed && ![...a.lists].some((el) => el.isConnected && !el.closest(".hidden") && el.querySelector(":scope > .skeleton"));
  //: Asked after the frame, where the page is laid out already: asked as its loader ended, it laid the page out once more.
  const pictured = () => !pageArrives.pictures?.(to, a.held ? a.until : a.until + 3 * PAGE_HOLD_MS);
  //: Looked at a frame on and again after it: a loader that goes from one list to the next is still loading.
  a.look = () => {
    if (a.owed || !pageArrives.live.has(a)) return;
    if (drawn()) afterFrames(() => setTimeout(() => (drawn() && pictured() ? whole() : a.look())), 1);
    else timers.push(setTimeout(a.look, 50)); //: a list that filled itself without `clearSkeletons`
  };
  a.wait = (work, sole) => {
    a.sole ||= sole;
    a.owed += 1;
    a.works.push(work);
    Promise.resolve(work).catch(() => {}).finally(() => { a.owed -= 1; a.look(); });
  };
  //: The loader has started everything it is going to: until this, nothing owed only means nothing asked for yet.
  a.ready = (work, el = to) => {
    parts.add(el);
    a.wait(work);
    if (el === to && !a.asked) a.owed -= a.asked = 1;
  };
  for (const work of inside) a.wait(work);
  return a;
}

//: A sub-tab's section, beside the sections that share its place; none while its page is not the one on screen.
pageArrives.part = (to, ids) => (!to || to.closest(".tab-page.hidden") ? null : pageArrives(to, ids.map((id) => document.getElementById(id)).find((el) => el && !el.classList.contains("hidden"))));

//: **The arriving page takes focus after the frame** (L-general-1107, 1111: `focus()` settles style and layout, and inside
//: `switchTab` that was the whole arriving page, 49 + 22ms at 4x on a Notes jump from Tasks): checked then, since a field
//: focused meanwhile keeps it and a tab left meanwhile is not pulled back.
function focusArrivingPage(name) {
  afterFrames(() => setTimeout(() => {
    if (prefs.get("activeTab") !== name || (document.activeElement && document.activeElement !== document.body)) return;
    document.getElementById(`tab-${name}`)?.focus({ preventScroll: true });
  }), 1);
}

//: **A tab's data is asked for with the press** on its first visit, beside the code that draws it and not after it:
//: the loader takes the answer once (`take`). It waits in `apiJson`'s own cache, so a write throws it away there too: one left
//: untaken was handed out as the list much later, and a file made meanwhile was missing from it and from the open tabs.
function tabFirstRead(name) {
  const read = name === "graph" ? fetchDashGraph(true) : name === "documents" ? apiPagedList("/documents", DOCUMENTS_PAGE_SIZE) : name === "library" ? apiJson("/library", { cacheMs: 60_000 }) : name.startsWith("board:") && apiJson(`/whiteboard/?board_id=${name.slice(6)}`);
  if (!read) return;
  read.catch(() => {});
  _apiCache.set(`first:${name}`, read);
}
tabFirstRead.peek = (name) => _apiCache.get(`first:${name}`);
tabFirstRead.take = (name, ask) => {
  const read = tabFirstRead.peek(name);
  _apiCache.delete(`first:${name}`);
  return read || ask?.();
};

async function switchTab(name) {
  if (!(await confirmLeavingUnsavedWork(name))) return;
  //: Boards are a page of the Library, with no tab of their own: "Open the whiteboard" still says the old name.
  if (name === "whiteboard") return switchTab("library").then(() => document.querySelector('#library-subtabs [data-target="library-view-whiteboard"]')?.click());
  //: What lies over the tab goes, or the page asked for opens behind it (L-general-12000).
  document.dispatchEvent(new Event("tab-leave"));
  surfaceBuild(name);
  SURFACES.idleArm();
  infoOff(); refreshAiGreeting.closeLook(name); //: the hero's look panel previews the dashboard
  usageCount(`tab:${name}`);
  // Profiled directly: leaving the Graph tab left `graphSimulation` running (only `.stop()`-ed before a rebuild), so its
  // tick handler cost main-thread time on every other tab until alpha decayed. Under 6x CPU throttling on a 120-note
  // graph, Dashboard busy time measured 21% before opening Graph, 58% right after leaving it, back to ~20% only ~12s
  // later: easily misread as "the app feels slow". Stopping on leave is safe: `renderGraph()` makes a fresh simulation.
  const leavingGraph = prefs.get("activeTab") === "graph" && name !== "graph";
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
  setTimeout(switchTab.nameNotesStep);
  //: The next 400ms belong to the page arriving (INBOX 580): the companion's
  //: paced animations hold still through them (`nameMarkBuddyTempo`), so the
  //: main thread's frames go to the new page.
  window.uiSettlingUntil = performance.now() + 400;
  const arrival = pageArrives($(`tab-${name}`), from && from !== name ? $(`tab-${from}`) : null);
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
  if (leavingGraph) switchTab.leaveGraph();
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
  if (lazyPage) (lazyPage.inert = true, tabFirstRead(name));
  try {
    if (lazy) await ensureModule(lazy);
  } catch (error) {
    arrival?.end();
    throw error;
  } finally {
    if (lazyPage) lazyPage.inert = false;
  }
  if (lazy) lazyTabsReady.add(lazy);
  await pageArrives.seen(arrival);
  let drawing = null;
  if (name === "chat") {
    //: The composer paints first (CHAT_PLAN 8 row 6): the welcome and the
    //: starter chips cost 60 to 120 ms of layout at 390 and were drawn
    //: before the frame that showed the box you came to type in.
    //: The focus too (INBOX 1534: in the press it forced 100 to 140ms of style at 4x).
    drawing = new Promise((drawn) => requestAnimationFrame(() => setTimeout(() => {
      if (prefs.get("activeTab") !== "chat") return drawn();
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
      //: A task of its own: with the focus it was one of 77 to 146 ms at 4x.
      setTimeout(() => {
        // Nothing in a hidden tab can be measured, so the composer's fit is done
        // here rather than at startup, the window may well have changed size
        // since the last time this tab was visible.
        refitComposer();
        renderChatEmptyState(); // welcome placeholder when the thread is empty
        drawn(loadChatSuggestions());
      });
    })));
  }
  //: A return to the tab refreshes what is drawn in place (INBOX 602).
  if (name === "dashboard") drawing = whenScriptsLoaded().then(() => renderDashboard({ refresh: true })).then(() => window.dashShown);
  if (name === "graph") drawing = switchTab.graph();
  if (name === "timeline") drawing = openTimelineTab();
  if (name === "notes") drawing = renderNotesRail.arrive();
  if (name === "documents") {
    drawing = loadDocuments();
    renderDocStorage();
  }
  if (name === "library") drawing = loadLibrary();
  if (name === "reminders") {
    refreshReminderDefaults();
    loadReminders.view("list");
    drawing = loadReminders();
  }
  arrival?.ready(drawing);
}

switchTab.leaveGraph = () => {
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
};
//: The address names what the tab shows, not only the tab (L-whiteboard-112): a board left open on the Library
//: came back as '#/library', so a reload dropped to the All list.
switchTab.sectionOnScreen = (name) => {
  const shown = (id) => document.getElementById(id) && !document.getElementById(id).classList.contains("hidden");
  return name === "library" && window.currentBoardId && shown("wb-canvas-view") && shown("library-view-whiteboard") ? `board:${window.currentBoardId}` : null;
};

//: A Notes arrival is recorded with no sub-tab, so that `switchTab(..); showNotesSection(..)` is one step. Left so, a
//: note opened from the form replaced it (`refine`), and Back went past the draft to the Dashboard. Once both have run,
//: the step is named for the sub-tab on screen.
switchTab.nameNotesStep = () => {
  const step = tabHistory.stack[tabHistory.index];
  if (tabHistory.navigating || step?.tab !== "notes" || step.section != null) return;
  step.section = activeNotesSection();
  paintTabHistory();
  routerOnVisit(step, false);
};

//: Every skeleton box, with the sheen that crosses it (`.skeleton-sheen`, 02-chat-graph.css).
function skeletonBox(tag) {
  const el = document.createElement(tag);
  el.className = "skeleton";
  el.setAttribute("aria-hidden", "true");
  el.appendChild(document.createElement("span")).className = "skeleton-sheen";
  return el;
}

//: One skeleton piece, for a page's outline (page-outline.js) and the dashboard's own grid.
function tabSkeletonPiece(style, bars = true) {
  const el = skeletonBox("div");
  Object.assign(el.style, { margin: "0", height: "auto", minHeight: "0" }, style);
  //: The title and text bars `.skeleton` draws are right on a tile or a row
  //: and wrong on a canvas, a dock or a wrapper: there they are the "line".
  if (!bars) el.style.setProperty("--sk-bar", "transparent");
  return el;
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
  return previewBlocks(wikiLinks.said(text))
    //: A task's priority mark is its chip on the list, not words to read back (L-general-4703).
    .replace(/(?<=^|[ \t])!(high|low)\b[ \t]*/gi, "")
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

//: **The pressed tab button's stop** (L-general-541; `revealTab`): a write while it held focus settled the
//: press's style inside the click (2 to 7ms at 4x). Two frames on the page has the focus (`focusTabPage`, queued first).
//: Read when it runs, so a second press in between keeps its own stop.
revealTab.tabStop = (button) => {
  afterFrames(() => {
    const write = () => { button.tabIndex = button.classList.contains("active") ? 0 : -1; };
    if (typeof nmb === "object") nmb.afterClean(write);
    else write();
  });
};

//: The sub-tabs whose code loads when they are first shown: each hears its own event, every time.
function showLazyNotesSection(name) {
  let drawn = null;
  //: The picker lists documents that may have been made since the page loaded: a stale list offers nothing. It and the
  //: filing options are a row of their own at 390 (44px), so Capture arrives with them.
  if (name === "capture") drawn = loadCaptureDocuments();
  //: Questions (row 7) re-reads its list each time it is shown.
  if (name === "questions") {
    initQuestionsView();
    drawn = loadQuestions();
  }
  //: Each re-reads every time: the agent may have ticked a goal in Chat, a box ticked in a note shows in
  //: Tasks (L-general-992), and a note written since may have settled a promise.
  if (["goals", "tasks", "promises"].includes(name)) {
    const show = new Event(`${name}:show`); //: its listener answers with the read it began, as `drawn`
    drawn = ensureModule(`${name}View`).then((ok) => ok && document.dispatchEvent(show) && show.drawn);
  }
  //: A phone's strip holds four of the eight: one opened by a link or the palette comes into sight. One already in
  //: sight stays under the finger that pressed it: the strip slid up to 254px on every press.
  const tab = document.querySelector(`#notes-subtabs [data-section="${name}"]`);
  if (tab) afterFrames(() => {
    const strip = tab.parentNode, from = tab.offsetLeft - strip.scrollLeft;
    //: An arrow at the end stands over the strip: what is under it is not in sight. On touch it has no width.
    const under = strip.nextElementSibling?.nextElementSibling?.offsetWidth || 0;
    if (from < 0 || from + tab.offsetWidth > strip.clientWidth - under) strip.scrollLeft = tab.offsetLeft - Math.max(40, under + 8);
  });
  return drawn;
}

//: The section last shown, read again: the space or its lock changed what it may show (space-swap.js, private-spaces.js).
showLazyNotesSection.again = () => showLazyNotesSection(prefs.get(NOTES_SECTION_STORE, null));

showLazyNotesSection.arrives = (section, drawing) => {
  const arrival = drawing && pageArrives.part(section, NOTES_SECTIONS);
  arrival?.ready(drawing, section);
  return arrival;
};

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
  //: The strip's More, line numbers and fold buttons are mounted by the Library bundle, which waited for the box's first
  //: focus (L-ui-modernisation-305). Fetched on showing Capture, they are there at rest; after its page (`after`), as running
  //: it beside the page's own pickers kept them from coming in time.
  if (name === "capture") afterFrames(() => pageArrives.after(() => ensureModule("library")), 1);
  if (name === "writing-room") {
    draftSaveMenuInit();
    //: The split button's sheet is the Library's: without it Save and its caret stood apart until a box was clicked.
    ensureModule("library");
  } else if (name === "ask") askReloadAnswer();
  const drawing = showLazyNotesSection(name);
  //: A sub-tab move is a history step, **only when Notes is the tab on screen** (INBOX 311): boot sets a
  //: hidden tab's default section twice (`initNotesSubtabs`, the first `loadEntries`), and recording those
  //: left `["notes:browse", "dashboard", "notes:browse"]` while the Dashboard was drawn, so Back went nowhere real.
  if ((prefs.get("activeTab", null) || "dashboard") === "notes") {
    recordTabVisit("notes", wanted);
  }
  //: A panel that was hidden and is on a Notes page already shown fades in (L414); an arrival is the page's own fade.
  const arriving = $(wanted);
  const wasHidden = !!arriving && arriving.classList.contains("hidden");
  const pageShown = !$("tab-notes")?.classList.contains("hidden") && !$("tab-notes")?.classList.contains("tab-loading");
  //: A section that reads its list arrives as a page does (`pageArrives`), the first time.
  const fades = wasHidden && pageShown && !showLazyNotesSection.arrives(arriving, drawing);
  for (const id of NOTES_SECTIONS) {
    //: A section not wanted and not built yet stays unbuilt (`$` would build it): Questions, Goals, Tasks and Promises are templates.
    const card = id === wanted ? $(id) : document.getElementById(id);
    if (!card) continue;
    card.classList.toggle("hidden", id !== wanted);
  }
  toastLift();
  //: No read to restart it (L-general-440: a width read forced the panel's layout, 39 + 20 ms at 4x): an animation starts when
  //: a `display: none` element is shown wearing the class.
  if (fades) pageArrives.fade(arriving);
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

//: The bar's buttons are the one order of the main tabs (L-general-4506): index.html states the default, `tabOrder`
//: a person's own. Drawn here, before first paint; changed by tab-order.js, fetched just after it.
//: pure:start
//: Moves the bar's buttons into `order`. A tab the saved order has never seen (a new version's) travels behind its
//: present neighbour; a name this version lacks does nothing.
//: The first tab is where every load opens, so it stays first whatever was saved (the owner, 2026-12-24); the rest move.
const pinnedTabOrder = (home, order) => [home[0], ...order.filter((name) => name !== home[0])];

function drawTabOrder(bar, order) {
  for (const name of order) {
    let button = bar.querySelector(`[data-tab="${name}"]`);
    while (button) {
      const next = button.nextElementSibling;
      bar.append(button);
      button = next && !order.includes(next.dataset.tab) && next;
    }
  }
}
//: pure:end

const tabBarOrder = (() => {
  const bar = $("tab-bar");
  const names = () => Array.from(bar.children, (b) => b.dataset.tab);
  const home = names();
  const apply = (order = (prefs.get("tabOrder") || `${home}`).split(",")) => drawTabOrder(bar, pinnedTabOrder(home, order));
  apply();
  //: Fetched ahead of any press: a drag cannot wait for its own file.
  whenScriptsLoaded().then(() => setTimeout(() => lazyScript("/js/tab-order.js"), 3000));
  //: What the phone's More holds: its bar has four columns (10-responsive.css), and simple mode shows only four.
  return { home, names, apply, behind: () => (document.documentElement.dataset.simple === "on" ? [] : names().slice(4)) };
})();
