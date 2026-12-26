// notes-list-load.js: notes list paging and entry loading, out of notes-list.js (L-world-class-914 size cap).
// Classic script, loaded right after notes-list.js, so top-level order is unchanged.

function skeletonRemember(container) {
  //: Filled while its page is put away (the chats, at the opening): measured when it is first on screen.
  if (!container.getClientRects().length) {
    const later = {
      read: () => container.offsetHeight,
      write(height) {
        if (!height) return;
        observeSize.stop(container, later);
        setTimeout(skeletonRemember, 200, container);
      },
    };
    return void observeSize(container, later);
  }
  //: Cards dealt into columns are walked column by column: a whole column is no card.
  const dealt = [...container.querySelectorAll(":scope > .library-col")];
  //: Rows run down the page, so the walk stops at the first one below the fold: every row read the whole list's layout (INBOX 1426 L6).
  const shown = [];
  for (const run of dealt.length ? dealt : [container]) {
    for (const el of run.children) {
      if (el.matches(".skeleton, .empty-state")) continue;
      if (el.getBoundingClientRect().top >= innerHeight) break;
      skeletonRemember.boxes(el, shown);
    }
  }
  const seen = prefs.json("skeleton-seen", {});
  if (!shown.length) {
    //: Nothing here, and it says so: the next visit in this space gets no placeholders for rows that are not coming.
    if (!container.parentElement?.querySelector(".empty-state:not(.hidden, .is-failed)")) return;
    (seen[skeletonRemember.at(container)] ||= [])[3] = activeSpaceId();
    return prefs.setJSON("skeleton-seen", seen);
  }
  //: From where the list begins unscrolled (the Timeline opens scrolled to today), and how far down its page that is:
  //: what arrives above a list with its rows (a row of chips) puts the rows lower.
  const box = container.getBoundingClientRect();
  const top = box.top + skeletonRemember.scrolled(container) + container.clientTop;
  const left = box.left + container.clientLeft;
  const inList = (r) => [r.left - left, Math.max(0, r.top - top), r.width, r.bottom - Math.max(top, r.top)].map(Math.round);
  const at = shown.slice(0, 30).map(inList).filter(([, , , height]) => height > 0);
  seen[skeletonRemember.at(container)] = [at.length, at, skeletonRemember.lead(container)];
  prefs.setJSON("skeleton-seen", seen);
  //: A picture still coming is not yet its tile's height: measured again when it is in.
  if ([...container.querySelectorAll("img")].some((img) => !img.complete && img.getBoundingClientRect().top < innerHeight)) {
    container.addEventListener("load", () => setTimeout(skeletonRemember, 200, container), { capture: true, once: true });
  }
}

skeletonRemember.scrolled = (el) => {
  let by = 0;
  for (let p = el.parentElement; p; p = p.parentElement) by += p.scrollTop;
  return by;
};
skeletonRemember.lead = (container) => {
  const page = container.closest("[id^='library-view-'], .settings-section, .tab-page, .modal-card");
  const from = (el) => el.getBoundingClientRect().top + skeletonRemember.scrolled(el);
  return page ? Math.round(from(container) - from(page)) : 0;
};

//: What one child of a list shows: itself, or, where it paints nothing and is a wrapper (a day, a group, a grid in
//: columns), the cards in it.
skeletonRemember.boxes = (el, into) => {
  const rect = el.getBoundingClientRect();
  if (!rect.height || rect.bottom <= 0 || rect.top >= innerHeight) return;
  const painted = (node) => {
    const look = getComputedStyle(node);
    return look.backgroundColor !== "rgba(0, 0, 0, 0)" || look.boxShadow !== "none" || parseFloat(look.borderTopWidth) > 0;
  };
  const tall = rect.height > 300; //: a wrapper this tall holds cards of any width
  const cards = painted(el) ? [] : [...el.querySelectorAll(":scope > *, :scope > * > *")].filter((c) =>
    (c.offsetWidth >= rect.width * 0.9 || (tall && c.offsetWidth > 48)) && c.offsetHeight > 24 && painted(c));
  if (cards.length < (tall ? 1 : 2)) return void into.push(rect); //: one card in a short box is a part of it (a picture over its name)
  //: Its heading stands too, and a card inside a card is the one card.
  const first = cards[0].getBoundingClientRect().top;
  if (first - rect.top >= 8) into.push({ left: rect.left, top: rect.top, width: rect.width, bottom: first });
  for (const card of cards) {
    const box = card.getBoundingClientRect();
    if (!cards.includes(card.parentElement) && box.top < innerHeight) into.push(box);
  }
};

//: A list has a shape for each way it is drawn: each width and density, cards or rows, and each Library sub-tab.
skeletonRemember.at = (container) =>
  [container.id, innerWidth, prefs.get("density"), prefs.get("libraryView"), prefs.get("library-links-view"), prefs.get("library-media-view"),
    prefs.get("timeline-view"), container.closest("#tab-library") && document.querySelector("#library-subtabs [aria-selected='true']")?.id].join("|");

function clearSkeletons(container) {
  if (!container) return;
  const asked = container.ariaBusy;
  container.removeAttribute("aria-busy");
  const held = container.querySelectorAll(":scope > .skeleton");
  for (const el of held) el.remove();
  //: Placeholders that were placed had the list hold their room.
  if (held[0]?.style.position) container.style.position = container.style.minWidth = container.style.minHeight = "";
  //: The caller draws its rows right after this; they are measured a second on, settled (a card off the first
  //: frame still has its stand-in height) and off a clean page (K1; no observer or frame loop, L-general-652).
  if (asked && container.id) {
    const idle = window.requestIdleCallback;
    setTimeout(() => (idle ? requestIdleCallback(() => skeletonRemember(container), { timeout: 1500 }) : skeletonRemember(container)), 1000);
  }
  const arrival = pageArrives.over(container);
  if (arrival) return void arrival.look(); //: still unseen: it comes with its page
  //: **A late panel fades in alone, as one piece** (docs/DESIGN.md, "A page arrives as one piece"): no row after row.
  //: Only on this first swap, played on the rows its caller has drawn by the next frame: a class on the panel restyled
  //: every row in it when it came off (L-general-2783). A widget's refresh swaps in with no fade: its old picture was on screen.
  if (held.length && !container.classList.contains("dash-body-next")) {
    afterFrames(() => { for (const row of container.children) row.animate([{ opacity: 0 }, {}], uiTiming("base")); }, 1);
  }
}

// A page of the plain list. Smaller than the backend's own default
// (`ENTRIES_PAGE_SIZE = 200` in routes_entries.py, still the cap a caller
// gets by asking for nothing) on purpose, WORLD_CLASS_PLAN A2: the boot
// request for the whole notebook was the slowest fetch a cold start made, 258
// ms measured, and everything it carried past the first screenful was paid for
// before anything drew. The loop below renders each page as it lands, so this
// is the size of the first paint, not of the list: a notebook larger than this
// still ends up exactly as complete, one page later.
const ENTRIES_PAGE_SIZE = 200;
//: **The first page is one screenful** (L-ui-modernisation-336): 200 rows were 0.58 s and 290 kB at 4x CPU
//: before anything drew, and the 46 rows a window keeps are all a first paint shows. The rest waits for an
//: idle moment (`notesListIdle`), so the tab's first frames are the list's alone.
const ENTRIES_FIRST_PAGE = 50;
const notesListIdle = () => new Promise((done) => (window.requestIdleCallback ? requestIdleCallback(done, { timeout: 1500 }) : setTimeout(done, 0)));

//: **A note's filter words, folded once** (L-ui-modernisation-336): each keystroke lowercased every
//: note's text, tags and categories again. Kept per row object and rebuilt when what it was folded
//: from changes; `warmNoteFilterIndex` folds the list at idle after a load, before the first key.
const _noteFolds = new WeakMap();
function noteFold(entry) {
  const key = `${entry.is_private ? 1 : 0}\u0001${(entry.tags || []).join("\u0001")}\u0002${entry.category || ""}\u0001${(entry.also_in || []).join("\u0001")}`;
  const kept = _noteFolds.get(entry);
  if (kept && kept.of === entry.content && kept.key === key) return kept; // the text is compared, never joined: 2,000 notes a draw
  const content = entry.is_private ? "" : foldText(entry.content || "");
  const tags = (entry.tags || []).map(foldText);
  const category = foldText([entry.category, ...(entry.also_in || [])].join("\n"));
  const fold = { key, of: entry.content, content, tags, category, haystack: `${content} ${tags.join(" ")}` };
  _noteFolds.set(entry, fold);
  return fold;
}
noteFold.links = (entry) => entry.links_total || entry.links?.length || 0; // a light row says how many, not which
function warmNoteFilterIndex(rows) {
  for (const entry of rows || []) noteFold(entry);
}

//: How long the list may go without showing a newly arrived page while the
//: background paging runs. Short enough that a big notebook still visibly
//: fills in, long enough that twenty-one pages are a handful of repaints
//: rather than twenty-one.
const ENTRIES_PROGRESS_MS = 250;
let _entriesProgressTimer = null;

function paintEntriesProgress(list = true) {
  clearTimeout(_entriesProgressTimer);
  _entriesProgressTimer = null;
  renderStatusBar(); // the notebook's size changed, and the bar reads it here
  //: A list nobody can see is not painted (perf-1031 item 1: six repaints,
  //: 1.4 s at 4x, behind the Dashboard on a reload). `revealTab`
  //: (navigation.js) draws it once, when the Notes tab is shown.
  if (list) renderEntriesWhenShown(list === "append");
}

//: The repaint a background change asks for (a page arriving, the spaces or
//: the map index answering): drawn now if the tab is up, once on reveal if not.
//: The debt is `data-stale` on the list itself, so it is no module state.
//: One draw owed after a row's menu closes (or its row goes), whichever draws were asked meanwhile.
//: A menu closes on a press or a key, so those are when it is looked at again (no observer: the
//: wake-source ratchet, tests/test_frontend_wake_sources.py).
renderEntries.afterMenu = function (opener, appendOnly) {
  const owed = renderEntries.afterMenu.owed;
  if (owed) { owed.appendOnly &&= appendOnly; return owed.done; }
  const state = { appendOnly };
  state.done = new Promise((resolve) => {
    const look = () => setTimeout(() => {
      if (opener.isConnected && opener.getAttribute("aria-expanded") === "true") return;
      for (const kind of ["pointerup", "keyup", "click"]) document.removeEventListener(kind, look, true);
      renderEntries.afterMenu.owed = null;
      resolve(renderEntries(state.appendOnly));
    }, 0);
    for (const kind of ["pointerup", "keyup", "click"]) document.addEventListener(kind, look, true);
  });
  renderEntries.afterMenu.owed = state;
  return state.done;
};

function renderEntriesWhenShown(appendOnly = false) {
  if ($("tab-notes").classList.contains("hidden")) {
    const list = document.getElementById("entry-list");
    if (list) list.dataset.stale = "1";
  } else renderEntries(appendOnly);
}
onSurface("notes", () => { $("entry-list").dataset.stale = "1"; fillCategoryOptions($("entry-category"), null); });

//: **Past this many rows a page that is not the last repaints the count, not
//: the list** (perf-1031 item 3). `renderEntries` rebuilds every row, so a
//: notebook of 2,000 notes repainted it about eight times as pages arrived:
//: 37 frames over 50 ms and 5.7 s blocked at 4x, the last at 910 ms. The first
//: page and the last still paint the list; a short list still grows by steps.
const ENTRIES_PROGRESS_LIST_MAX = 600;

function scheduleEntriesProgress() {
  if (_entriesProgressTimer !== null) return;
  //: A repaint costs more as the list grows (27 to 46ms over eight at 2,000 notes), so the gap grows with it.
  const gap = ENTRIES_PROGRESS_MS * Math.max(1, allEntries.length / 800);
  _entriesProgressTimer = setTimeout(paintEntriesProgress, gap, allEntries.length <= ENTRIES_PROGRESS_LIST_MAX ? true : "append");
}

//: **A big notebook lifts the opening curtain after its first page** (L-general-990, the owner's call on
//: L-general-765): at 5,000 notes the splash used to wait for every page (five requests, about a second more);
//: now it waits for the first and the dashboard is drawn again when the last lands. A notebook of up to
//: 1,200 loads in two requests and keeps the one lift.
const entriesEarly = { at: 1200, lifted: false, promise: Promise.resolve(), resolve() {} };
//: What boot waits on: the whole load, or the first page of a big notebook, whichever settles first.
function entriesFirstPage(whole) {
  return Promise.race([whole, entriesEarly.promise]);
}

async function loadEntries() {
  entriesEarly.resolve();
  entriesEarly.promise = new Promise((resolve) => { entriesEarly.resolve = resolve; });
  const mine = { promise: entriesEarly.promise, resolve: entriesEarly.resolve };
  //: Wrapped: a throw left the skeletons, then "Your notebook is empty", a claim a failed GET is no basis for
  //: (`surfaceFailed`); kept for a Notes that is not built yet, which opened as an empty notebook.
  const held = heldNoteControl();
  const result = await loadSurface(document.getElementById("empty-message"), "your notes", _loadEntries).finally(() => mine.resolve());
  loadEntries.failed = result === null;
  if (loadEntries.failed) {
    SURFACES.fill("empty-message", (el) => loadEntries.failed && surfaceFailed(el, "your notes", loadEntries));
    renderSidebar(); // its counts go: "All 0" said the notebook was empty
  }
  restoreNoteControl(held);
  return result;
}

async function _loadEntries() {
  const generation = ++_entriesLoadGeneration;
  entriesComplete = false;
  referenceCountsCache.clear();
  reminderCountsCache.clear();
  noteTopicsCache.clear();
  noteEngine.body.q = noteEngine.body.pending = "";
  showEntrySkeletons();

  const semanticDown = noteEngine.semanticDown;
  noteEngine.semanticDown = false; // one fall back, the next load asks the engine again
  const isSemantic = document.getElementById("semantic-search-toggle")?.checked && !semanticDown;
  //: The Semantic toggle asks the engine, in notes-lazy.js (`loadSemanticEntries`).
  if (isSemantic && noteSearch) return loadSemanticEntries(noteSearch, generation);

  // Paginated: GET /entries used to return the whole notebook in one
  // response, which is fine at a few hundred notes and a real risk of
  // timing out (or just feeling broken) at the size a "just works" notebook
  // reaches after years of use. The first page paints immediately, for
  // most notebooks that's everything, indistinguishable from before, and
  // any further pages fill in the background, so nothing downstream of
  // allEntries (search, keyboard nav, the sidebar, tag suggestions) had to
  // change: it still ends up exactly as complete as it always was.
  let offset = 0;
  let total = Infinity; // discovered from the first response's X-Total-Count
  //: Any repaint this load still owes. Cleared by `paintEntriesProgress`, so
  //: the immediate paint on the last page cannot be followed by a stale
  //: throttled one a moment later.
  clearTimeout(_entriesProgressTimer);
  _entriesProgressTimer = null;
  let first = true;
  //: The next page by the server's cursor (WORLD_CLASS_PLAN B7), not by
  //: offset: a note saved while page one is on screen would push a row of
  //: page one onto page two as well, and the list would show it twice.
  let cursor = "";
  let light = "";
  while (offset < total) {
    const after = cursor ? `&cursor=${encodeURIComponent(cursor)}` : "";
    //: **The rest in one request, not page by page** (perf audit 1108 P10: 500 notes were three `/entries` fetches
    //: of 200, 1.1 to 1.4 s each on a loaded host). The first page stays small for the first paint; the first
    //: response's total says how much is left, so one more request (up to the server's own page, 1000) fetches
    //: it. A notebook past 1,200 still pages, in thousands.
    const want = first ? ENTRIES_FIRST_PAGE : Math.min(1000, Math.max(ENTRIES_PAGE_SIZE, total - offset));
    if (!first) await notesListIdle();
    if (generation !== _entriesLoadGeneration) return; // superseded while it waited
    //: The rows behind the first page leave their links and offers out (`light`, half the answer): a card reads its own (`answerFilingOffer.rest`).
    const response = await api(`/entries?limit=${want}${after}&preview=300${light}`);
    const page = await response.json();
    if (generation !== _entriesLoadGeneration) return; // superseded mid-load

    allEntries = first ? page : allEntries.concat(page);
    entriesEverLoaded = true;
    publishNotes(allEntries);
    offset += page.length;
    cursor = response.headers.get("X-Next-Cursor") || "";
    const reported = Number(response.headers.get("X-Total-Count"));
    total = !cursor ? offset : Number.isFinite(reported) ? reported : allEntries.length;
    if (first && total > entriesEarly.at) {
      entriesEarly.lifted = true;
      entriesEarly.resolve();
    }

    ensureMapChipsFor(page, generation);
    //: **Twenty-one pages used to mean twenty-one full re-renders.**
    //: `renderEntries()` costs 79 ms on a four thousand note list (measured
    //: at 1440x900), and the loop called it for every page, so a notebook
    //: that pages twenty-one times spent about 1.7 s of main thread redrawing
    //: a list that nobody had asked to change. The first page is what the
    //: reader is actually looking at; the pages after it are background.
    //:
    //: So the first page and the last one paint at once, the ones in between
    //: are throttled. The list still visibly grows, which is the point of
    //: painting during the load at all, it just grows in steps of a quarter
    //: second rather than in twenty-one full repaints.
    const lastPage = offset >= total || page.length === 0;
    if (first || lastPage) paintEntriesProgress();
    else scheduleEntriesProgress();
    if (first || offset >= total) {
      renderSidebar();
      // Categories the AI has filed notes into since the last load need
      // their ids fetched before rename/delete can work on them.
      // Deliberately not awaited: the list renders now and the controls
      // light up a moment later. Once a load, at its first page: the list is
      // the server's, not the pages', and the last page asked again, so boot
      // fetched it twice (L-world-class-874).
      if (first) loadCategories();
      if (lastPage) noteEngine.refreshTotal();
      fillCategoryOptions(document.getElementById("entry-category"), null);
    }
    first = false;
    light = "&light=1";
    if (page.length === 0) break; // safety: never loop forever on a stale total
  }
  if (generation === _entriesLoadGeneration) entriesComplete = true;
  //: The page that lifted early filled in under the curtain's lift: the dashboard, drawn from the first page, catches up with the whole.
  if (entriesEarly.lifted && generation === _entriesLoadGeneration) {
    entriesEarly.lifted = false;
    if (document.body.dataset.tab === "dashboard") renderDashboard.grown();
  }
  notesListIdle().then(() => warmNoteFilterIndex(allEntries));
  nudgeUntaggedNotes();
  nudgeReviewQueue();
}

//: **Re-read the notes a change touched, not the notebook** (audit
//: 2026-10-05, FE-05). Every save, delete, undo, link and filing completion
//: called `loadEntries()`, which pages through the whole notebook: measured at
//: 5,010 notes, 27 sequential requests, 5.3 MB of JSON and up to 1.1 s of
//: long tasks, per save. This asks for just these ids (`GET /entries?ids=`,
//: one request) and patches them into `allEntries`: a note the answer leaves
//: out has left the list (binned, archived, turned into a board), one it
//: carries is replaced or added, and the list is put back in the server's
//: order (pinned first, then newest). The answer's `X-Total-Count` is the
//: whole list's size, so a patched list that disagrees with it (something
//: else changed meanwhile) falls back to the full read. So does anything
//: this cannot patch: a load still paging in, a semantic search's result
//: list, more ids than one read takes. `loadEntries()` stays for unlock, the
//: refresh button, a space switch and every change whose notes are unknown.
const REFRESH_ENTRIES_MAX = 200; // `ENTRIES_BY_IDS_MAX` in routes_entries.py
let entriesComplete = false;

function entryListOrder(a, b) {
  if (Boolean(a.pinned) !== Boolean(b.pinned)) return a.pinned ? -1 : 1;
  const ac = String(a.created_at || "");
  const bc = String(b.created_at || "");
  if (ac !== bc) return ac < bc ? 1 : -1;
  return b.id - a.id;
}

function refreshEntries(ids) {
  return (historyQueue.drawing = refreshEntriesNow(ids)); // Undo waits for it (status.js)
}

async function refreshEntriesNow(ids) {
  const wanted = [...new Set((ids || []).map(Number).filter((id) => Number.isInteger(id) && id > 0))];
  //: The sidebar's Most used follows a write at once (OPEN: "keeps a binned
  //: note for up to 30 s"): the write emptied the read cache, so this is one
  //: fresh GET, not the 30 s copy.
  if (typeof loadMostUsed === "function") loadMostUsed().catch(() => {});
  const semantic = $("semantic-search-toggle")?.checked && noteSearch;
  if (!wanted.length || wanted.length > REFRESH_ENTRIES_MAX || !entriesComplete || semantic) {
    return loadEntries();
  }
  const generation = _entriesLoadGeneration;
  let rows;
  let total;
  const touched = new Set(wanted);
  //: A note being edited is read whole, the rest as a preview (a row with `content_truncated` holds a part: `fullEntry`).
  const read = (some) => api(`/entries?ids=${some.join(",")}${some.includes(appState.get("note")) ? "" : "&preview=300"}`);
  try {
    const response = await read(wanted);
    rows = await response.json();
    total = Number(response.headers.get("X-Total-Count"));
    const also = linkNeighbours(wanted, rows).slice(0, REFRESH_ENTRIES_MAX);
    if (also.length) {
      rows.push(...(await (await read(also)).json()));
      for (const id of also) touched.add(id);
    }
  } catch {
    return loadEntries(); // which says what went wrong, where the list is
  }
  if (generation !== _entriesLoadGeneration || !entriesComplete) return; // a full read took over
  const next = allEntries.filter((entry) => !touched.has(entry.id));
  next.push(...rows);
  next.sort(entryListOrder);
  if (Number.isFinite(total) && total !== next.length) return loadEntries();
  allEntries = next;
  publishNotes(allEntries);
  noteEngine.body.q = noteEngine.body.pending = "";
  for (const id of touched) {
    referenceCountsCache.delete(id);
    reminderCountsCache.delete(id);
  }
  //: The side rail keys its answer on the load generation, which a patch does
  //: not move: dropped so a changed link shows on the next paint.
  notesRailCache.clear();
  const railBody = $("notes-rail-body");
  if (railBody) delete railBody.dataset.key;
  ensureMapChipsFor(rows, generation);
  renderStatusBar();
  renderSidebar();
  const held = heldNoteControl();
  await renderEntries();
  restoreNoteControl(held);
  //: Categories the AI filed into since the last read need their ids.
  loadCategories();
  fillCategoryOptions(document.getElementById("entry-category"), null);
}

//: A change made on another device shows here (INBOX 881): the poll is notes-sync.js, started now as it was.
ensureModule("notesSync");

//: **What the note list needs to draw a `[[map]]` as a map chip**, fetched
//: once and only for a notebook that has one.
//:
//: `renderNoteInline` is synchronous and runs once per wiki link, so it cannot
//: fetch; the index has to be in memory before the render. It used to be
//: filled unconditionally at the top of `loadEntries`, which meant
//: `GET /whiteboard/boards?limit=200` on every cold start, 204 ms measured,
//: for a notebook that may contain no `[[` at all (WORLD_CLASS_PLAN A2). Now
//: the page that has just arrived is asked first, so a notebook with no wiki
//: links never asks for boards and one that has them asks once.
//:
//: The re-render is the half the old placement never had: fired and not
//: awaited, the index always landed *after* the render it was for, and the
//: chips stayed plain text until something else redrew the list. Guarded on
//: the load generation, because a newer `loadEntries` may have taken over
//: while this was in flight and its list is the one on screen.
//: **"In 2 documents · on 1 board · linked by 3 notes", on the card.**
//: INBOX 246's third gap: a card showed nothing until Connections was opened,
//: so a note on two boards and in three documents looked exactly like a
//: note nothing had ever touched. One muted chip on the card, opening
//: Connections, from one batched call per page (`/entries/reference-counts
//: ?ids=`): fifty cards asking `/references` each would be fifty scans per
//: render. Cleared with every reload (`_loadEntries`), which is also what
//: both attach panels call after a write, so a fresh attachment shows on
//: the next paint without a second cache to keep honest.
const referenceCountsCache = new Map();
const _referenceCountsInFlight = new Set();
const REFERENCE_COUNTS_BATCH = 60; // `REFERENCE_COUNT_IDS_MAX` in routes_entries.py
const REFERENCE_COUNT_PHRASES = [
  ["document", "in", "document", "documents"],
  ["board", "on", "board", "boards"],
  ["map", "on", "map", "maps"],
  ["note", "linked by", "note", "notes"],
];

function referenceCountText(counts) {
  const parts = [];
  for (const [kind, verb, one, many] of REFERENCE_COUNT_PHRASES) {
    const n = counts[kind] || 0;
    if (n) parts.push(`${verb} ${n} ${n === 1 ? one : many}`);
  }
  if (!parts.length) return "";
  // Read out loud as one line, sentence case on the first word only.
  const line = parts.join(" · ");
  return line[0].toUpperCase() + line.slice(1);
}

function referenceCountChip(entry, options = {}) {
  //: `facts` as well as `actions` (INBOX 297): what a note is joined to is
  //: true of the note wherever it is drawn, and this chip is DESIGN.md's
  //: "a fact on a facts line that is also the way in" rather than an action.
  if ((!options.actions && !options.facts) || entry.is_board || entry.is_draft) return null;
  const counts = referenceCountsCache.get(entry.id);
  if (!counts || !counts.total) return null;
  //: The link pills above the line already name every note that links here: said once, not counted again under them.
  const named = entry.links.filter((link) => link.direction === "in").length;
  const text = referenceCountText(counts.note > named ? counts : { ...counts, note: 0 });
  if (!text) return null;
  const refChip = chip(`ph:graph ${text}`, "refs", (event) => {
    event.stopPropagation();
    ensureModule("connections").then(() => openConnections("entries", entry.id, entry.title || noteNamePlain(entry.content, 80)));
  });
  refChip.title = "Open Connections";
  return refChip;
}

//: Called from the list's `afterChunk`, so it sees exactly the cards that
//: are in the DOM and asks for the ones the cache has not met. Cards are
//: patched in place rather than re-rendered: a re-render mid-chunking would
//: restart the incremental renderer that called this.
//: **What this note made you promise to do** (INBOX 309, the owner: "or to
//: link reminders to notes").
//:
//: The link itself was never missing: `Reminder.entry_id` has existed since
//: reminders did, the note card's own "Remind me" passes it, and the
//: `set_reminder` tool takes a `note_id`. One end of it was drawn and the
//: other was not: a reminder says which note it came from, and a note that
//: caused three reminders looked exactly like a note that caused none. So
//: this is the same answer INBOX 246 gave for boards and documents: one
//: muted chip on the card, from one batched count per page.
//:
//: **A chip on the facts line, not a section under the note.** The card is
//: already a title, a body and one line of facts about it, and a second
//: block under every note with a reminder would push the next note off the
//: screen for a fact that is usually one word long. It presses open the same
//: `.entry-links` row "Referenced by" and "Similar notes" use, which is also
//: what keeps it to one open panel per card.
const reminderCountsCache = new Map();
const _reminderCountsInFlight = new Set();

function reminderCountChip(entry, options = {}) {
  if ((!options.actions && !options.facts) || entry.is_board || entry.is_draft) return null;
  const count = reminderCountsCache.get(entry.id) || 0;
  if (!count) return null;
  const alarm = chip(`ph:alarm ${nounCount(count, "reminder")}`, "reminders", (event) => {
    event.stopPropagation();
    toggleNoteReminders(entry);
  });
  alarm.title = "What this note promised";
  return alarm;
}

//: **A note's topic, on its card** (the owner, 2026-10-10: "Should topics
//: from the graph be more integrated app wide??"). A topic is found by the
//: graph (`/graph/topics/of`, renames applied); the chip says which one this
//: note is in and opens the graph on it. Quiet like the counts: a fact about
//: the note, not a warning. A rename clears the cache (`gcSaveTopicName`).
const noteTopicsCache = new Map();
const _noteTopicsInFlight = new Set();

//: A topic the graph named after a tag repeats the tag chip already on the
//: card, so it is left off there; case, a leading # and separators do not count.
function topicRepeatsTag(name, tags) {
  const key = (text) => String(text || "").toLowerCase().replace(/^#/, "").replace(/[\s_-]+/g, " ").trim();
  const topic = key(name);
  return Boolean(topic) && (tags || []).some((tag) => key(tag) === topic);
}

function noteTopicChip(entry) {
  const topic = noteTopicsCache.get(entry.id);
  if (!topic || entry.is_board || entry.is_draft) return null;
  if (topicRepeatsTag(topic.name, entry.tags)) return null;
  const mark = chip(`ph:circles-three ${topic.name}`, "refs topic", async (event) => {
    event.stopPropagation();
    await switchTab("graph");
    showTopicInGraph(entry.id);
  });
  //: Why it is there: the topic is the cluster of notes this one is linked into,
  //: named by the words most of them share (INBOX 1620).
  const why = (topic.terms || []).length ? ` Named from the words ${topic.terms.join(", ")}, shared by the notes linked to this one.` : "";
  mark.title = `Topic ${topic.name}, ${nounCount(topic.size, "note")}`;
  mark.setAttribute("aria-description", `${why.trim()} To rename it, use the graph. A topic follows note links: remove the links to take this note out.`.trim());
  return mark;
}

//: **The count strips a card carries, as data.**
//:
//: They are the same mechanism twice over: read the ids on screen, ask once
//: for all of them, patch the chip onto the cards that are still there. The
//: reference counts had it first and the reminders would have been a second
//: copy of it, which is how the two would come to disagree about batching,
//: about a note deleted mid-flight, or about which generation of the list
//: they belong to. One walker, one table of what differs.
const CARD_COUNT_SOURCES = [
  {
    cache: referenceCountsCache,
    inFlight: _referenceCountsInFlight,
    path: (ids) => `/entries/reference-counts?ids=${ids}`,
    marker: ".chip.refs",
    //: A note the server did not answer for (deleted under us) is recorded
    //: as empty, not left unknown, or it would be asked for again on every
    //: chunk.
    empty: { total: 0 },
    chip: (entry) => referenceCountChip(entry, { actions: true }),
  },
  {
    cache: reminderCountsCache,
    inFlight: _reminderCountsInFlight,
    path: (ids) => `/reminders/counts?ids=${ids}`,
    marker: ".chip.reminders",
    empty: 0,
    chip: (entry) => reminderCountChip(entry, { actions: true }),
  },
  {
    cache: noteTopicsCache,
    inFlight: _noteTopicsInFlight,
    path: (ids) => `/graph/topics/of?ids=${ids}`,
    key: "topics",
    marker: ".chip.topic",
    empty: null,
    chip: noteTopicChip,
  },
  //: **A note's own open questions** (INBOX 745 (c): "there is no way to view
  //: the questions asked by notes ... from the notes themselves"): a count
  //: that opens Notes, Questions kept to this note.
  {
    cache: new Map(),
    inFlight: new Set(),
    path: (ids) => `/questions/counts?ids=${ids}`,
    marker: ".chip.questions",
    empty: 0,
    chip(entry) {
      const count = this.cache.get(entry.id);
      return count ? chip(`ph:question ${nounCount(count, "open question")}`, "questions", (event) => {
        event.stopPropagation();
        showNotesSection("questions");
        ensureModule("questionsView").then(() => questionsForNote(entry.id));
      }) : null;
    },
  },
];

//: One ask per burst (L-general-488): rows revealed a few at a time each called
//: this, so a page went out as a run of one-id requests. The walk now waits for
//: the end of the current task and reads every row on screen by then.
function ensureCardCounts(list, generation) {
  const waiting = ensureCardCounts.waiting || (ensureCardCounts.waiting = new Map());
  const had = waiting.has(list);
  waiting.set(list, generation);
  if (!had) queueMicrotask(() => {
    const latest = waiting.get(list);
    waiting.delete(list);
    for (const source of CARD_COUNT_SOURCES) ensureOneCardCount(list, latest, source);
  });
}

function ensureOneCardCount(list, generation, source) {
  const wanted = [];
  //: Notes only: a document or a recording in Matching records (`data-kind`) has another table's id.
  for (const li of list.querySelectorAll("li[data-id]:not(.row-shell):not([data-kind])")) {
    const id = Number(li.dataset.id);
    if (!id || source.cache.has(id) || source.inFlight.has(id)) continue;
    wanted.push(id);
    if (wanted.length >= REFERENCE_COUNTS_BATCH) break;
  }
  if (!wanted.length) return;
  for (const id of wanted) source.inFlight.add(id);
  pageArrives.soon(list, apiJson(source.path(wanted.join(",")), { silent: true })
    .then((answer) => {
      if (generation !== _entriesLoadGeneration) return;
      const counts = (answer && answer[source.key || "counts"]) || {};
      for (const id of wanted) {
        const given = counts[String(id)];
        source.cache.set(id, given === undefined || given === null ? source.empty : given);
      }
      //: Every chip in, then one fit: a fit reads widths (INBOX 1446).
      const fitted = [];
      for (const id of wanted) {
        const li = list.querySelector(`li[data-id="${id}"]`);
        const meta = li && li.querySelector(":scope > .entry-meta");
        if (!meta || meta.querySelector(source.marker)) continue;
        const entry = allEntries.find((e) => e.id === id);
        const built = entry && source.chip(entry);
        if (!built) continue;
        meta.insertBefore(built, meta.querySelector(":scope > .tag-add, :scope > .entry-date, :scope > .entry-meta-end"));
        fitted.push(meta);
      }
      fitNoteMetas(fitted);
      // The page may hold more than one batch; the next call finds the rest.
      if (list.querySelectorAll("li[data-id]:not(.row-shell):not([data-kind])").length > wanted.length) {
        ensureOneCardCount(list, generation, source);
      }
    })
    .catch(() => {})
    .finally(() => {
      for (const id of wanted) source.inFlight.delete(id);
    }));
}

function ensureMapChipsFor(page, generation) {
  if (mapBoardIndexCache) return; // one index per session, as it always was
  //: A clipped row holds 300 characters; the server says whether the whole text has a link.
  if (!page.some((entry) => entry.wiki_linked ?? String(entry.content || "").includes("[["))) return;
  //: The chips are on note rows, so the index waits for the Notes tab's first show (L-general-516).
  revealTab.onFirst("notes", () =>
    loadMapBoardIndex()
      .then(() => ensureMapChipsFor.landed?.(generation))
      .catch(() => {}));
}

// --- the connections rail (WORLD_CLASS_PLAN D2) --------------------------------
//: **What the open note is joined to, beside it, on a desktop.** The same
//: answer the card menu's Connections sheet gives (`openConnections`,
//: menus.js, which draws with the same `buildConnectionGroups`), kept in a
//: column that stays while you read, plus the one ranking that had nowhere to
//: be read beside a note: the forgotten notes close to it
//: (`GET /resurface/near`, INBOX 261).
//:
//: **When it is on screen.** Four things, all of them:
//:   - the window is at least NOTES_RAIL_MIN_WIDTH wide. Measured before it
//:     was built (1440x900, the default sidebar): the list's column is 1132px
//:     at 1440, 974 at 1280 and 795 at 1024, so a rail of about 17rem leaves
//:     the reading column above 600px from 1280 up and would take it to about
//:     500 at 1024. Below the number the note's own Connections sheet is the
//:     way in, as it has always been, and the stylesheet takes the column away
//:     at the same width so no frame drawn before this runs can show it;
//:   - the Notes tab is showing its list (Browse): the other three sections
//:     have no note open;
//:   - a note is open or selected: the one being edited, the row expanded
//:     last, the note a link or a search jumped to (`flashEntry`, which is
//:     what `lastOpenedEntryId` records), or the row the keyboard or a click
//:     is on (focus inside the list). Whichever of those happened last;
//:   - it has not been hidden. Hiding is remembered (NOTES_RAIL_KEY), because
//:     a column somebody has closed is a preference, and the More menu brings
//:     it back.
const NOTES_RAIL_MIN_WIDTH = 1280;
//: The narrowest the list may be with the rail beside it (WORLD_CLASS_PLAN
//: D2's gate: "the reading column keeps at least 600px").
const NOTES_RAIL_MIN_READING = 600;
const NOTES_RAIL_KEY = "notes-rail";
const notesRailWide = window.matchMedia(`(min-width: ${NOTES_RAIL_MIN_WIDTH}px)`);
let notesRailId = null;
let notesRailSeenEditing = null;
let notesRailSeenOpened = null;
let notesRailTimer = 0;
let notesRailSeq = 0;
//: Answers kept per note and per load of the notebook, so walking the list
//: with the arrow keys and back again asks the server once per note, and a
//: save (which bumps the generation) is never answered from before it.
const notesRailCache = new Map();

function notesRailHiddenByChoice() {
  try {
    return prefs.get(NOTES_RAIL_KEY, null) === "off";
  } catch {
    return false;
  }
}

//: Called at the top of every list render: an edit that has just begun and a
//: jump that has just landed are both things the render is the first to know
//: about, and neither has a hook of its own in this file.
function notesRailSync() {
  if (appState.get("note") != null && appState.get("note") !== notesRailSeenEditing) notesRailId = appState.get("note");
  notesRailSeenEditing = appState.get("note");
  const opened = typeof lastOpenedEntryId === "number" ? lastOpenedEntryId : null;
  if (opened != null && opened !== notesRailSeenOpened) notesRailId = opened;
  notesRailSeenOpened = opened;
  scheduleNotesRail();
}

//: A short wait, not a frame: arrow keys walk the list a row a keypress, and
//: the column should follow where the walk stops rather than fetch every row
//: it passes.
//: **A section switch (`browse` true or false) moves the column with Browse in its own write** (L-general-529).
//: Hidden by the render and shown by it 120 ms after the return, the list was drawn at 509 px, then at 354 px: two
//: refits of the held cards' details lines, 61 to 148 ms each at 4x CPU. The render then refreshes the column.
function scheduleNotesRail(browse) {
  const rail = browse === undefined ? null : $("notes-rail");
  if (rail && !browse && !rail.hidden) {
    pageArrives.beside($("browse"), rail);
    rail.hidden = true;
    rail.dataset.section = "1";
  } else if (rail && browse && rail.dataset.section) {
    delete rail.dataset.section;
    rail.hidden = false;
  }
  const handle = rail && renderNotesRail.handle;
  if (handle) handle.hidden = rail.hidden;
  clearTimeout(notesRailTimer);
  //: 120 ms only for a walk down the list: beside one just drawn it moves in the list's own write (a space switch: 0.101).
  const still = document.getElementById("notes-rail")?.hidden || !allEntries.length;
  //: Once the render it opens has drawn, before the frame; a page on its way waits for its column.
  const coming = still && notesRailId == null && pageArrives.over(document.getElementById("notes-rail"));
  if (still) queueMicrotask(coming ? () => coming.wait(renderNotesRail.arrive()) : renderNotesRail);
  else notesRailTimer = setTimeout(renderNotesRail, 120);
}

function notesRailWanted() {
  if (!notesRailWide.matches || notesRailHiddenByChoice()) return null;
  if ((prefs.get("activeTab", null) || "dashboard") !== "notes") return null;
  if ($("browse")?.classList.contains("hidden") || notesRailId == null) return null;
  return noteEngine.shown?.find((entry) => entry.id === notesRailId && !entry.is_draft);
}

function syncNotesRailToggle() {
  const toggle = $("notes-rail-toggle");
  if (!toggle) return;
  toggle.classList.toggle("hidden", !notesRailWide.matches);
  //: A setting, said as one (INBOX 432): "Hide connections" read as an
  //: action on a column that was not there when no note was open.
  const on = !notesRailHiddenByChoice();
  setLabel(toggle, `${on ? "ph:check-square" : "ph:square"} Connections beside the note you're reading`);
  toggle.setAttribute("aria-pressed", on);
}

async function renderNotesRail() {
  const rail = $("notes-rail");
  if (!rail) return;
  syncNotesRailToggle();
  //: **Leaving Notes leaves the column as it is** (L-general-527): hidden here, every return drew the list wide, then
  //: beside it: four layouts and three refits a show (178 to 573 ms at 4x).
  if ((prefs.get("activeTab", null) || "dashboard") !== "notes") return;
  if ($("browse")?.classList.contains("hidden")) return; // the same with Browse away
  if (pageArrives.holds($("browse"))) return; // or being left
  //: INBOX 571: the rail follows the note in view (notes-rail-spy.js).
  if (notesRailWide.matches) ensureModule("notesRail");
  const mark = typeof notesRailMark === "function" ? notesRailMark : () => {};
  const entry = notesRailWanted();
  if (!entry) {
    if (rail.contains(document.activeElement)) notesRailFocusSubject();
    rail.hidden = true;
    mark(null);
    return;
  }
  rail.hidden = false;
  //: The reading column comes first: a list under NOTES_RAIL_MIN_READING (a sidebar dragged wide) takes the rail's
  //: place for the Connections sheet (the observer in `onSurface("notes")` decides, after layout).
  delete rail.dataset.cramped;
  //: Observing delivers the list's size at once (and again whenever the rail's width or a sidebar drag moves it).
  renderNotesRail.ro?.observe($("entry-list"));
  const subject = $("notes-rail-subject");
  subject.textContent = entry.is_private ? "Private note" : entry.title || noteNamePlain(entry.content);
  subject.title = subject.textContent;
  mark(entry);
  const body = $("notes-rail-body");
  const key = `${entry.id}:${_entriesLoadGeneration}`;
  if (body.dataset.key === key) return (notesRailSeq++, body.removeAttribute("aria-busy")); // a draw for a note passed by is dropped, not drawn over this one
  if (body.dataset.asked === key && body.hasAttribute("aria-busy")) return renderNotesRail.asked; // the same draw is on its way
  body.setAttribute("aria-busy", "true");
  body.dataset.asked = key;
  //: The rows are drawn by connections.js (the sheet's own bundle), which also draws the answer (`drawNotesRail`).
  return (renderNotesRail.asked = ensureModule("connections").then(() => drawNotesRail(entry, key)));
}
//: **The column comes with the page** (`pageArrives`): picked by the spy it was there 600 ms after the list, and the list
//: it stands beside was drawn wide, then narrow. The first visit opens it on the first note, pinned as an opened one is.
//: So do the sidebar's folds: their carets made each heading 21px, then 40, and a section kept folded was seen open first.
renderNotesRail.arrive = async () => {
  //: A press draws a list gone stale two frames on (phone-shell.js): there is no note to open it on before that.
  if ($("entry-list").dataset.stale === "") await new Promise((drawn) => afterFrames(() => drawn()));
  if (notesRailId == null) notesRailId = noteEngine.shown?.find((entry) => !entry.is_draft)?.id ?? null;
  clearTimeout(notesRailTimer);
  return Promise.all([renderNotesRail(), renderNotesRail.warm()]);
};
//: Its code is in before the first visit (`curtainShell`).
renderNotesRail.warm = () => Promise.all((notesRailWide.matches && !notesRailHiddenByChoice() ? ["notesRail", "connections", "categories"] : ["categories"]).map((name) => ensureModule(name)));

//: Back to the note the column is about, in the list: where Escape and hiding
//: the column put the keyboard, so focus is never left on something that has
//: just gone.
function notesRailFocusSubject() {
  const li = noteRowFor(notesRailId);
  if (li) li.focus({ preventScroll: true });
}

//: The Connections sheet's "Open in the sidebar" (INBOX 784): the column
//: shown for that note, from wherever the sheet was opened.
function dockConnectionsInRail(id) {
  if ((prefs.get("activeTab", null) || "dashboard") !== "notes") switchTab("notes");
  notesRailId = id;
  setNotesRailHidden(false);
}

function setNotesRailHidden(hidden) {
  try {
    prefs.set(NOTES_RAIL_KEY, hidden ? "off" : "on");
  } catch {
    /* private mode: the choice lasts this visit */
  }
  renderNotesRail();
}

onSurface("notes", wireNotesRail);
