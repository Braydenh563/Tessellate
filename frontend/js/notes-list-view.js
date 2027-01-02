// notes-list-view.js: notes list view modes and expand rows, out of notes-list.js (L-world-class-914 size cap).
// Classic script, loaded right after notes-list.js, so top-level order is unchanged.

//: Rows or cards.
//:
//: **Cards is the default, by direct instruction**, "maybe make the cards
//: notes view default", after rows shipped as the default first. Rows
//: exist because a two-line note was a 111px card plus a 10px gap, so a
//: 900px window showed five notes; they fit twelve. But density is not the
//: only thing a list of notes is for, and a card shows the note rather than
//: a clipped line of it. Both are one click apart, and a row expands in
//: place (see `row-expanded` below), so the compact view is no longer a
//: view that *withholds* things.
//:
//: **The choice is remembered**, also asked for directly. localStorage
//: rather than a server preference: it is a property of this screen on this
//: machine, the same family as the expanded/collapsed sets above, and a
//: round trip to change how a list looks would be the wrong trade. Read as
//: "rows only if rows was explicitly chosen", so a profile that has never
//: touched the toggle gets cards.
//:
//: **Three views** (the owner 2026-12-13: "I wanted it as an additional view"): rows, Cards (one column of whole
//: notes, the default) and the gallery (`gallery`, the masonry of notes-list-view-late.js, L-ui-modernisation-414).
//: The gallery is a card view: everything that asks "cards?" asks `notesViewMode !== "rows"`. The switcher's
//: buttons are `#notes-view-<mode>`, so the markup names the views and the code walks them.
let notesViewMode = ["rows", "gallery"].includes(prefs.get("notesViewMode", null)) ? prefs.get("notesViewMode", null) : "cards";

function applyNotesViewMode() {
  const list = $("entry-list");
  if (list) list.classList.toggle("is-rows", notesViewMode === "rows");
  for (const button of document.querySelectorAll(".notes-view-toggle > button[id^='notes-view-']")) {
    button.classList.toggle("active", button.id === `notes-view-${notesViewMode}`);
    button.setAttribute("aria-pressed", button.id === `notes-view-${notesViewMode}`);
  }
  updateExpandAllButton();
}

//: **Expand / collapse every row in the list you are looking at.** Asked for
//: directly ("on the collapsed note view mode there should be an expand
//: and/or collapse all button"). One button rather than two, because the
//: only two states it can be in each have exactly one useful next move.
//:
//: It reads the rendered `<li>`s rather than recomputing which notes are
//: visible. Filtering, sorting, threading and pagination all decide that
//: between them, and a second implementation of "which notes are on screen"
//: is a second thing to keep in step, the DOM already holds the answer.
//: The window's own order when it holds the list: rows in a run have no element.
function listedNoteIds() {
  const list = document.getElementById("entry-list");
  if (list && noteWindow.win && noteWindow.list === list) return noteWindow.win.keys(list);
  return [...document.querySelectorAll("#entry-list > li[data-id]")].map((li) => Number(li.dataset.id));
}

function updateExpandAllButton() {
  const button = $("notes-expand-all");
  if (!button) return;
  // Cards view opens every note by definition, so the control would say
  // nothing there.
  button.classList.toggle("hidden", notesViewMode !== "rows");
  if (notesViewMode !== "rows") return;
  const ids = listedNoteIds();
  const anyCollapsed = ids.some((id) => !expandedRows.has(id));
  setLabel(
    button,
    anyCollapsed ? "ph:arrows-out-line-vertical Expand all" : "ph:arrows-in-line-vertical Collapse all"
  );
  button.title = anyCollapsed
    ? "Open every note in this list"
    : "Close every note back to a single line";
  button.setAttribute("aria-label", button.title);
  button.disabled = ids.length === 0;
}

function toggleExpandAllRows() {
  const ids = listedNoteIds();
  if (!ids.length) return;
  const anyCollapsed = ids.some((id) => !expandedRows.has(id));
  for (const id of ids) {
    if (anyCollapsed) expandedRows.add(id);
    else expandedRows.delete(id);
  }
  renderEntries();
}

function setNotesViewMode(mode) {
  notesViewMode = ["rows", "gallery"].includes(mode) ? mode : "cards";
  prefs.set("notesViewMode", notesViewMode);
  applyNotesViewMode();
  //: Redrawn, not restyled: the gallery places every card, and a shell's height is the other view's.
  renderEntries();
}

//: Which rows the reader has opened out. Asked for directly: "I think the
//: compact cards need to be expandable to show all the note details and
//: features."
//:
//: A row is a summary, it clips the body to one line and hides images, file
//: cards and link chips, which is what makes twelve of them fit. That is the
//: right default and the wrong dead end: wanting to *see* one of them should
//: not mean switching the whole list to cards and losing your place. An
//: expanded row drops back to the full card layout in place, so one note can
//: be open inside an otherwise compact list.
//:
//: Not persisted, deliberately. It is a reading position, not a preference, 
//: coming back to a list with six notes arbitrarily open would be worse than
//: coming back to a tidy one.
const expandedRows = new Set();

onSurface("notes", () => {
  //: **The open note on card view is the last card clicked or focused**
  //: (L709, the owner 2026-11-12): it stays open until another card is
  //: clicked or Notes is left (`switchTab`), and search ranks its linked
  //: notes higher (`refreshNoteSearchWhy`).
  const list = $("entry-list");
  const remember = (event) => {
    const li = event.target.closest?.("li[data-id]");
    if (li && list?.contains(li)) list.dataset.lastCard = li.dataset.id;
  };
  list?.addEventListener("pointerdown", remember);
  list?.addEventListener("focusin", remember);
  $("notes-expand-all")?.addEventListener("click", toggleExpandAllRows);
  for (const button of document.querySelectorAll(".notes-view-toggle > button[id^='notes-view-']")) {
    button.addEventListener("click", () => setNotesViewMode(button.id.slice("notes-view-".length)));
  }
});
//: The capture bar's card is the lazy capture-card.js (INBOX 1479), fetched on the first focus or click.
//: Offline the file is not there (and the failed fetch is forgotten, app.js `lazyScript`), so the bar says
//: so once and points at the Capture section, whose box is in the page already.
//: Fetched a few seconds after boot too, while the server answers: the service worker keeps only what
//: the page has already asked for, so a card never opened before going offline would not be there.
setTimeout(() => navigator.connection?.saveData || (ensureModule("captureCard"), lazyScript("/js/attach-accept.js")), 4000);
//: **One bar, two places** (INBOX 1592): the Notes tab's bar is in index.html and is wired below; the
//: dashboard's Quick capture card wires a copy of its row (made in the lazy dashboard.js, off the boot budget). Either way the bar opens the one
//: composer (capture-card.js) and saves the one way. A card kept open by a redraw is handed to the new bar.
//: **The bar's attach button opens the file picker on the click itself** (L-chat-727, the owner: it "doesnt
//: work"). The card and its staging are lazy files, and once they had loaded the click's permission to open a
//: file dialog was spent, so the browser dropped the dialog silently. The picker is this small input; the
//: files it returns wait for the card (`addCaptureFiles`, capture-stage.js, takes only the kinds a note takes).
function captureBarPick(bar) {
  let input = bar.querySelector(".capture-bar-file");
  if (!input) {
    input = Object.assign(document.createElement("input"), { type: "file", multiple: true, hidden: true, tabIndex: -1, className: "capture-bar-file" });
    input.setAttribute("aria-hidden", "true");
    input.addEventListener("change", async () => {
      const files = [...input.files];
      input.value = "";
      const ready = await Promise.all([ensureModule("captureCard"), lazyScript("/js/attach-accept.js"), lazyScript("/js/capture-stage.js")]);
      if (!files.length || !ready.every(Boolean)) return;
      openCaptureCard(bar.querySelector(".capture-bar-input"), "focusin");
      mountCaptureStage();
      addCaptureFiles(files);
    });
    bar.appendChild(input);
  }
  input.accept = window.ATTACH_ACCEPT || "";
  input.click();
}
function captureBar(bar) {
  for (const type of ["focusin", "click", "input", "keydown"]) {
    bar.querySelector(".capture-bar-row").addEventListener(type, (event) => {
      //: Enter on the bar's field opens the card again after Close; no other key does.
      if (type === "keydown" && (event.key !== "Enter" || !event.target.classList.contains("capture-bar-input"))) return;
      //: **The mouse press focuses a button before its click** (the owner, 2026-12-22: Attach "just expands" the
      //: editor): a card opened on that focus covered the button, so the click was lost. A button acts on its click only.
      if (type === "focusin" && event.target.closest?.("button")) return;
      if (type === "focusin" && typeof captureCard !== "undefined" && captureCard.returning) return; // the card's own hand-back
      if (type === "click" && event.target.closest?.(".capture-bar-picture")) return captureBarPick(bar);
      if (type === "click" && event.target.closest?.("[data-empty-action]")) return;
      ensureModule("captureCard").then((loaded) => {
        if (loaded) openCaptureCard(event.target, event.type);
        else if (event.type !== "input") lazyLoadFailed("The capture bar");
      });
    });
  }
  //: `captureCard` exists once the card's file has loaded: before that no card can be open.
  if (typeof captureCard !== "undefined") captureCard.adopt(bar);
  return bar;
}
onSurface("notes", () => { if ($("capture-bar")) captureBar($("capture-bar")); });

//: **A map's topics live on their map** (audit 2026-10-05, UX-06). Each
//: topic a concept map's Tab or Enter makes is a note (`map_topic`), and a
//: map of forty put forty one-word rows at the top of All. They stay out of
//: All, the categories and Favourites, and come back for a search, which is
//: how a person looks for one; Drafts keeps its own row as before.
function noteListed(e) {
  return !e.is_draft && (!e.map_topic || Boolean(noteSearch));
}

function noteCountExcludingDrafts() {
  let n = 0;
  for (const e of allEntries) if (!e.is_draft) n += 1;
  return n;
}

//: **A tag chip filters by its tag** (INBOX 432: it was inert, and the one
//: way to see a tag's notes was typing `tag:` by hand). The box shows the
//: query, so the filter is visible and editable; the tag chips on the
//: dashboard use the same path.
function filterNotesByTag(tag) {
  filterNotesBy(/\s/.test(tag) ? `tag:"${tag}"` : `tag:${tag}`);
}

//: The Notes list filtered by one query, as the box would be typed.
function filterNotesBy(value) {
  $("note-search").value = value;
  noteSearch = value;
  $("save-search")?.classList.remove("hidden");
  draftsOnly = false;
  favouritesOnly = false;
  activeCategory = null;
  notesCurrentPage = 1;
  if (prefs.get("activeTab", null) !== "notes") switchTab("notes");
  showNotesSection("browse");
  renderSidebar();
  renderEntries();
}

function libraryVisibleRows() {
  //: `is:draft` in the box reaches the drafts the other views leave out.
  const wantsDrafts = Boolean(noteSearch) && /(^|\s)is:drafts?(\s|$)/i.test(noteSearch);
  let visible = draftsOnly || wantsDrafts
    ? allEntries.filter((e) => e.is_draft)
    : favouritesOnly
      ? allEntries.filter((e) => e.pinned && noteListed(e))
      : activeCategory
        ? allEntries.filter((e) => inCategory(e, activeCategory) && noteListed(e))
        : allEntries.filter(noteListed);
  const matched = visible.filter(matchesSearch);
  //: UX-04: no match, and /search corrected a typo: show what it found.
  noteSearchCorrectionShown = false;
  const fix = noteSearchCorrection;
  if (!matched.length && fix && fix.asked === noteSearch && fix.ids.size) {
    noteSearchCorrectionShown = true;
    return visible.filter((e) => fix.ids.has(e.id));
  }
  return matched;
}

//: Ids on screen before this render, or null outside the second after one.
let rowEnterIds = null;
let rowEnterTimer = 0;

//: **A page that arrives adds its rows; it does not redraw the list** (perf3
//: item 1). The rows now drawn, in order and as the same note objects, are a
//: prefix of what the list should show: the rest is what is appended. Null
//: when anything else is true (a note changed, the order moved, a thread
//: joined, the view mode turned, a held note or a skeleton is in the list),
//: and the list is rebuilt as before. Nothing is appended for no new rows: a
//: redraw asked for with nothing new is a note that changed in place.
function noteListGrownBy(list, ordered) {
  const was = noteWindow.items;
  if (!was?.length || !noteWindow.win || noteWindow.list !== list || noteWindow.mode !== notesViewMode) return null;
  if (ordered.length <= was.length || list.childElementCount !== was.length) return null;
  if (list.lastElementChild.dataset.id !== String(was[was.length - 1][0].id)) return null;
  for (let i = 0; i < was.length; i++) if (was[i][0] !== ordered[i][0] || was[i][1] !== ordered[i][1]) return null;
  return ordered.slice(was.length);
}

//: What the list was holding, which its rebuild builds again, and an empty list.
function resetNoteList(list) {
  //: **A row that arrives after the first render fades in** (ledger 1538). The
  //: list redraws whole, so what was on screen is remembered by id and a card
  //: whose id was not there is marked (`entryItem` reads `rowEnterIds`). The
  //: first render, and a render after the list was empty, mark nothing.
  rowEnterIds = new Set(listedNoteIds().map(String));
  //: The rows built now are where the reader is: the redraw builds them again. Not for other words in the search box with the
  //: page at its top: that is another list, drawn a screenful first and the rest two a frame, as a first draw is.
  const other = resetNoteList.words !== noteSearch && !scrollEdgeLastState.get(notesScroller(list));
  resetNoteList.words = noteSearch;
  const keep = new Set(other ? [] : [...list.querySelectorAll(":scope > li[data-id]:not(.row-shell)")].map((li) => Number(li.dataset.id)));
  for (const id of [noteEngine.jumpId, appState.get("note")]) if (id != null) keep.add(id);
  clearTimeout(rowEnterTimer);
  rowEnterTimer = setTimeout(() => { rowEnterIds = null; }, 1000);
  noteWindow.screenful();
  list.removeAttribute("aria-busy"); //: its rows are here: a list already up when they came stayed "loading" to a screen reader
  list.replaceChildren();
  return keep;
}

//: The filter words outlive a reload in this tab (audit 1031 N44), read here at load
//: because the first render runs before the later wiring files and would forget them.
try {
  noteSearch = noteEngine.remembered = sessionStorage.getItem("note-filter") || "";
} catch {
  /* storage blocked: an empty box, as before */
}
onSurface("notes", () => {
  $("note-search").value = noteSearch;
  $("save-search").classList.toggle("hidden", !noteSearch);
});
function rememberNoteFilter(words) {
  if (words === noteEngine.remembered) return;
  noteEngine.remembered = words;
  try {
    //: What is looked for in a private space is not written down readable.
    if (words && !spacesCache.find((space) => space.id === activeSpaceId())?.is_private) sessionStorage.setItem("note-filter", words);
    else sessionStorage.removeItem("note-filter");
  } catch {
    /* storage blocked: this page only */
  }
}

//: **A typed query hands back the rows the last one drew** (L-general-509). Each key rebuilt every
//: row on screen (`entryItem`, 25 to 56 ms a paint at 4x); a row for the same note object, depth and
//: the state below is put back with its query's parts drawn again (`li.repaint`: the marked words,
//: the reason and review lines). Only a redraw for the query (`renderEntries.again`: the box, the index's answer, a
//: corrected spelling) reuses: any other is a change a row may not show yet, so it builds afresh; the flag is cleared after the draw
//: (one that returns early or only grows never reaches here), and the map is dropped after the first chunk, so rows
//: built later on scroll or unfold are built afresh. Properties: the scope ratchet's cap.
noteWindow.reuseBegin = () => {
  const state = [notesViewMode, selectMode, [...selectedIds], [...expandedRows], [...expandedNotes], linkSource, inlineAction?.id, appState.get("note")].join("|");
  noteWindow.reuse = renderEntries.typed && noteWindow.state === state ? noteWindow.rows : null;
  renderEntries.typed = false;
  noteWindow.state = state;
  noteWindow.rows = new Map();
};
renderEntries.again = () => {
  renderEntries.typed = true;
  renderEntries();
  renderEntries.typed = false;
};
noteWindow.reused = (entry, depth, build) => {
  const was = noteWindow.reuse?.get(entry.id);
  const li = was && was.entry === entry && was.depth === depth && !was.li.isConnected && was.li.repaint ? (was.li.repaint(), was.li) : build();
  noteWindow.rows?.set(entry.id, { li, entry, depth });
  return li;
};

//: The caret in the open form before a redraw: null, or the form itself to put back.
//: **Words being typed keep their form through a redraw**: a new one took the caret a moment late, and a key pressed in
//: between was lost (one letter in 36 redraws at 20 ms a key). Only on the text it was opened on: a note changed
//: since is drawn afresh, and the new form's body takes the caret where it was (a new box's own is at its end).
noteWindow.typing = (held, id) => {
  const li = id !== null && held?.closest?.(`#entry-list > li[data-id="${id}"]`);
  if (!li || !(held.matches(".note-edit-box") || held.closest(".note-surface"))) return null;
  const box = li.querySelector(".note-edit-box");
  const { selectionStart, selectionEnd } = box;
  renderEditForm.caret = (shown, to) => shown === id && to.setSelectionRange(selectionStart, selectionEnd);
  if (!noteFormDirty || noteFormDraft?.id !== id || noteFormDraft.base !== allEntries.find((e) => e.id === id)?.content_hash) {
    focusBodyAfterRender = id;
    return null;
  }
  const tops = [held, held.closest(".cm-scroller")].filter(Boolean).map((el) => [el, el.scrollTop]);
  return {
    li,
    row: (entry) => entry.id === id && li,
    back() {
      held.focus({ preventScroll: true });
      if (held === box) box.setSelectionRange(selectionStart, selectionEnd);
      for (const [el, top] of tops) el.scrollTop = top;
    },
  };
};

//: `appendOnly` (a page arriving into a long list) draws nothing unless the rows can be added.
function noteListScope() {
  if (draftsOnly) return "Drafts";
  if (favouritesOnly) return "Favourites";
  if (activeCategory) return `${activeCategory} notes`;
  return noteSearch === "tag:meeting" ? "Meetings" : "All notes";
}

function renderEntries(appendOnly = false) {
  if (!$("tab-notes").classList.contains("hidden") && ($("entry-list").dataset.stale || window.notesSidebarOwed)) renderSidebar();
  //: A card is drawn by `entryItem` (entry-card.js: lazy, for the boot gzip ratchet), fetched
  //: when the app goes idle. A draw asked before it is in waits for it and happens once, whole,
  //: and the promise this returns settles after it (false when the file never came): a caller that
  //: reads a card straight after the draw (`flashEntry`) awaits it.
  if (!window.entryItem) {
    renderEntries.waiting ||= ensureModule("entryCard").then(async (ok) => {
      renderEntries.waiting = null;
      //: `ok` is true for a file that arrived but threw (a broken body served 200): without the
      //: name the draw would ask again at once and never yield, so that is a failure too.
      if (!ok || !window.entryItem) {
        lazyLoadFailed("Notes");
        return false;
      }
      await renderEntries();
      return true;
    });
    return renderEntries.waiting;
  }
  //: **A draw waits for what it would take from under the hand**: a row's open menu (its ⋯ is in the row: a save landing
  //: just after Make private took the menu being read), and a box or button still pressed, whose click was lost with it
  //: (L-general-6362: the card's box "now and then does not take a press").
  const underHand = () => document.querySelector('#entry-list > li [aria-haspopup="menu"][aria-expanded="true"], #entry-list > li :is(input, button):active');
  if (underHand()) return renderEntries.afterHeld(appendOnly, underHand);
  const list = $("entry-list");
  rememberNoteFilter(noteSearch);
  //: In the Meetings list the add row also starts one; the empty state's button left once there was a meeting.
  $("capture-bar-meeting").classList.toggle("hidden", noteSearch !== "tag:meeting");
  // Drafts stay out of All/category views entirely, user-reported: they
  // should only show up in the Drafts filter until saved as a real note.
  const visible = libraryVisibleRows();
  renderEntries.sortName(visible);
  // Flat for a search or non-default sort, threaded for newest: one ordering
  // with `resolveNotePage`, so a jump's page is the page that renders.
  const ordered = paginateNotesForDisplay(orderedNotesForCurrentView(visible));
  const grown = noteListGrownBy(list, ordered);
  if (appendOnly && !grown) return;
  delete list.dataset.stale;
  closeNotePageIfGone();
  noteEngine.shown = visible;
  notesRailSync();
  // A cleared box clears its reasons here rather than at each of the five
  // places that can clear the box: a reason for a query nobody typed is
  // worse than no reason at all.
  if (!noteSearch && noteSearchWhy.size) noteSearchWhy.clear();
  const noMatch = $("no-match-message");
  //: A redraw rebuilds the open edit form, and the caret in it went with the old one: filing's refresh
  //: just after a capture left the form with nothing focused and its editor never mounted (notes.spec.js:61
  //: on CI, noteeditrerender.js). The new form's body takes the caret back. Only the body: the tag
  //: field and the buttons are put back by `restoreNoteControl`, and a late re-focus of the tag field
  //: reopened its list (notes.spec.js:132).
  const held = document.activeElement;
  const editing = appState.get("note"); // the note slice replaced the `editingId` global (store.js)
  let typing = noteWindow.typing(held, grown ? null : editing);
  //: Any other control of a row (the tag field, a button) is put back by the draw itself, not by its callers: a page of a
  //: full read painted while the person was typing a tag, after the read had looked for the focus (L-general-746).
  //: `Number`: with no form open both were null, and nothing was ever put back (Ctrl+A in Select left the page focused).
  const carried = !grown && !typing && focusBodyAfterRender !== Number(editing) ? heldNoteControl() : null;
  const keep = grown ? null : resetNoteList(list);
  // Re-applied on every render, not just on a click: `replaceChildren`
  // above leaves the class alone, but a later render that rebuilt the <ul>
  // itself would not: and this failing silently would look like the
  // toggle not working rather than a class being dropped.
  applyNotesViewMode();
  //: Held notes first (quick-note.js); loads it only when one is held.
  if (!grown && prefs.get("noteOutbox", null)) renderPendingNoteRows();

  //: **A selection is of what is on screen** (INBOX 432). Ticking five notes
  //: and then choosing a category left "5 selected" over two visible rows,
  //: and Tag or Delete then acted on all five, three of them out of sight.
  //: Notes leave the selection when the view leaves them. Only on the Notes
  //: tab: the Timeline ticks into the same set (TIMELINE_PLAN decision 6).
  if (selectMode && selectedIds.size && prefs.get("activeTab", null) === "notes") {
    const shown = new Set(visible.map((e) => e.id));
    let dropped = 0;
    for (const id of [...selectedIds]) if (!shown.has(id)) { selectedIds.delete(id); dropped++; }
    if (dropped) updateBatchCount();
  }

  // "Notes" everywhere else on this tab ("Your notes", "notebook", the
  // status-bar note count): this heading used to say "entries" (the API's
  // internal name, /entries), the one place on the tab that didn't match
  // (Part C terminology audit).
  const scope = noteListScope();
  // Say how many matched out of how many there are. Without it a filter that
  // hides most of the notebook looks identical to a notebook that's nearly
  // empty, and there's no signal that a filter is even active.
  const inView = draftsOnly ? (e) => e.is_draft : favouritesOnly ? (e) => e.pinned && noteListed(e)
    : activeCategory ? (e) => inCategory(e, activeCategory) && noteListed(e) : noteListed;
  const total = allEntries.filter(inView).length;
  //: Meaning search holds only its answer in `allEntries`: the notebook's size is what it was before.
  const outOf = noteSemanticLoaded() && noteEngine.fullTotal ? noteEngine.fullTotal : total;
  $("entries-heading-label").textContent =
    noteSearchCorrectionShown
      ? `${scope}: showing results for “${noteSearchCorrection.corrected}”`
      : noteSearch && visible.length !== outOf
        ? `${scope}: ${visible.length} of ${outOf}`
        : scope;
  liveQueryBar(visible);
  //: The count after a load or a filter, said once to a screen reader (audit 1028 S92).
  if (prefs.get("activeTab", null) === "notes") announce(`${scope}: ${nounCount(visible.length, "note")}`, { settle: 600, once: true });
  // Distinguish "empty notebook" from "filter matched nothing".
  //: A meaning-search answer with no rows is "nothing matched", never an empty notebook (L-ui-modernisation-324).
  const notebookEmpty = allEntries.length === 0 && !noteSemanticLoaded();
  $("empty-message").classList.toggle("hidden", !notebookEmpty);
  $("browse").classList.toggle("is-notebook-empty", notebookEmpty);
  noMatch.classList.toggle("hidden", notebookEmpty || visible.length > 0);
  noMatchHint(noMatch);

  //: Cards past one column is a gallery placed by script (notes-list-view-late.js, L-ui-modernisation-414), set
  //: before the draw: the window measures its first rows at the width the view gives them.
  noteWindow.masonry?.sync(list);
  if (!grown) noteWindow.reuseBegin();
  renderWindowed(
    list,
    ordered,
    ([entry, depth]) => {
      const li = typing?.row(entry) || noteWindow.reused(entry, depth, () => entryItem(entry, { actions: true, linksShown: notesViewMode !== "rows" ? (matchMedia("(max-width: 599.98px)").matches ? 1 : 2) : 0, host: list }));
      if (depth > 0) {
        li.classList.add("thread-child");
        li.style.marginLeft = `${Math.min(depth, 4) * 1.4}rem`;
      }
      return li;
    },
    {
      keep,
      grown,
      afterChunk: () => {
        noteWindow.reuse = null;
        applyEntryListTabOrder(list);
        if (noteEngine.landOnFirst) noteEngine.landOnFirstNote(list);
        ensureCardCounts(list, _entriesLoadGeneration);
        // Expand-all reads the rendered rows, and `applyNotesViewMode` runs
        // at the *top* of this function, when the list is empty: refreshed
        // here, once the rows exist.
        updateExpandAllButton();
      },
      settled: () => ensureCardCounts(list, _entriesLoadGeneration),
    }
  );
  if (typing?.li.isConnected) typing.back();
  else restoreNoteControl(carried);
  typing = null; // a row built later, on scroll or once the form is closed, is a new one
}

//: Favourites lead under either date order, and the order's own name says so (L-ui-modernisation-3251).
renderEntries.sortName = (visible) => {
  const starred = visible.some((entry) => entry.pinned);
  for (const option of $("note-sort").options) {
    if (option.value !== "newest" && option.value !== "oldest") continue;
    const plain = `${option.value[0].toUpperCase()}${option.value.slice(1)} first`;
    option.textContent = starred ? `Favourites, then ${option.value}` : plain;
  }
};

// --- note-list keyboard navigation (ROADMAP Tier 3 §30a / BACKLOG §16) ------------
// Named directly as "the one interaction pattern used constantly enough that
// its absence would be felt every session, not just noticed in an audit."
// A roving tabindex: only one <li> is ever a Tab stop, so the list is one
// stop in the page's tab order rather than one per note, matching the
// standard listbox/grid keyboard pattern.
// `li[data-id]`, not `list.children`: the incremental renderer parks a
// zero-height sentinel `<li>` at the end of the list to know when to paint the
// next chunk, and it is not a note. Left in `children` it would join the
// roving tabindex and the arrow-key walk below, so ArrowDown at the bottom of
// the list would focus an invisible element and appear to do nothing.
//: A run (L-world-class-873) stands in the walk for the rows it holds: `noteWindow.fill` opens it.
const entryListItems = (list) => Array.from(list.querySelectorAll(":scope > li[data-id], :scope > li.row-run"));

//: After a page turn: the heading is scrolled to the top of the view and the first row takes focus (L-general-472).
noteEngine.landOnFirstNote = function (list) {
  const run = entryListItems(list)[0];
  if (!run) return;
  noteEngine.landOnFirst = false;
  const first = noteWindow.fill(run); // a page that arrives as a collapsed run is opened at its first row
  list.closest(".tab-main")?.scrollTo({ top: 0, behavior: "auto" }); // the heading is sticky, so scrollIntoView did not move
  if (!first.hasAttribute("tabindex")) first.tabIndex = -1;
  first.focus({ preventScroll: true });
};

function applyEntryListTabOrder(list) {
  const items = entryListItems(list);
  const current = document.activeElement;
  // Re-renders happen constantly (search-as-you-type, sort, edits): if the
  // previously-focused note is still present, keep it as the one Tab stop
  // instead of silently resetting focus back to the top of the list.
  const holder = current && items.find((li) => li === current || li.contains(current));
  entryListSetStop(items, holder || items[0] || null);
}

//: **A category's colour, from one function.** The one the person chose
//: (Manage categories, Colour; `categoryMeta`, just below, carries it as a palette key or a
//: `#rrggbb`), else `automatic`, which each surface passes in because they
//: have always drawn their own: a hash of the name into the ten hues the
//: graph's legend uses for a dot, the place in the sorted list for a graph
//: node. Every dot, chip, node and legend swatch asks here, so a choice
//: shows everywhere at once. A dot carries it, never the text, so the name
//: stays at full contrast. The twelve hues are the swatches the picker draws
//: and each reads at 3:1 or better as a dot on the lightest and darkest
//: surface of both themes (tests/test_category_colour.py computes it);
//: routes_categories.py holds the same keys.
const CATEGORY_PALETTE = {
  red: "#da5252", orange: "#ba6d36", amber: "#9e7c17", lime: "#6d8a14", green: "#15952b", teal: "#159172",
  cyan: "#178ca3", blue: "#387fe3", indigo: "#6a74ea", violet: "#9b63e9", magenta: "#d332e2", pink: "#ce5591",
};
//: **The automatic colours** (L-graph-1806; the owner's 41-note map showed three near-identical
//: blues, a muddy gold and two olives from a fixed list of twelve). A ring of any size: one OKLCH lightness,
//: 0.60, the one that clears 3:1 on every ground of both themes; one chroma, 0.16, less only where sRGB cannot
//: reach it; hues from 135 (green) round to 62 (orange), skipping the band where a hue this dark is olive or
//: mustard; spaced 30% by angle and 70% by how far apart they look (OKLab distance), so cyan, where the gamut is
//: thin, gets more degrees. A category takes the place its own id names (`categoryAutoDot`), so nothing that
//: happens to another category moves it; Uncategorised, a lack of one, is grey; a name with no row (a note type)
//: hashes into the ring of twelve. tests/test_category_colour.py runs it.
const categoryRing = (() => {
  const L = 0.6, C = 0.16, FROM = 135, SPAN = 287, BAND = 73, ANGLE = 0.3;
  const rgb = (a, b) => {
    const l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3, m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3;
    const s = (L - 0.0894841775 * a - 1.291485548 * b) ** 3;
    return [4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
      -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s];
  };
  const fits = (v) => v.every((x) => x >= -1e-4 && x <= 1 + 1e-4);
  //: The most chroma up to C that sRGB holds at this hue, as an OKLab point.
  const point = (hue) => {
    const [cos, sin] = [Math.cos(hue * Math.PI / 180), Math.sin(hue * Math.PI / 180)];
    let lo = 0, hi = C;
    if (fits(rgb(C * cos, C * sin))) lo = C;
    else for (let i = 0; i < 16; i++) { const mid = (lo + hi) / 2; if (fits(rgb(mid * cos, mid * sin))) lo = mid; else hi = mid; }
    return [lo * cos, lo * sin];
  };
  const hex = ([a, b]) => "#" + rgb(a, b).map((x) => {
    const v = Math.min(1, Math.max(0, x));
    return Math.round(255 * (v <= 0.0031308 ? 12.92 * v : 1.055 * v ** (1 / 2.4) - 0.055)).toString(16).padStart(2, "0");
  }).join("");
  const points = Array.from({ length: SPAN + 1 }, (_, i) => point(FROM + i));
  const far = (p, q) => Math.hypot(p[0] - q[0], p[1] - q[1]);
  const run = [0];
  for (let i = 1; i <= SPAN; i++) run.push(run[i - 1] + far(points[i - 1], points[i]));
  const total = run[SPAN];
  //: Where each degree sits on the blended scale, 0 to 1, and the width of the skipped band on it.
  const at = run.map((r, i) => ANGLE * i / SPAN + (1 - ANGLE) * r / total);
  const gap = ANGLE * BAND / SPAN + (1 - ANGLE) * far(points[SPAN], points[0]) / total;
  const rings = new Map();
  return (n) => {
    if (!rings.has(n)) {
      //: Evenly along the scale, as far apart as fits: the last hue stops at 62 when the band is
      //: already wider than one step, or the ring closes across the band when it is not.
      const step = Math.min(1 / Math.max(n - 1, 1), (1 + gap) / n);
      let k = 0;
      rings.set(n, Array.from({ length: n }, (_, i) => {
        while (k < SPAN && at[k + 1] - i * step < i * step - at[k]) k++;
        return hex(points[k]);
      }));
    }
    return rings.get(n);
  };
})();
//: The server's `place` (0 up, the lowest free in its space) picks from the ring of 24, ordered farthest-first by
//: OKLab distance, so the first eight places are 0.09 apart or more.
const CATEGORY_PLACES = [3, 17, 10, 23, 14, 20, 7, 0, 12, 5, 21, 9, 15, 16, 13, 22, 19, 11, 1, 8, 18, 2, 4, 6];
const categoryAutoDot = (name) => {
  const CATEGORY_NONE_DOT = "#7b8189"; // the ring's lightness, all but no chroma
  if (name === "Uncategorised") return CATEGORY_NONE_DOT;
  const place = categoryMeta.get(name)?.place;
  if (place != null) return categoryRing(CATEGORY_PLACES.length)[CATEGORY_PLACES[place % CATEGORY_PLACES.length]];
  return categoryRing(12)[Array.from(`${name}`).reduce((h, c) => h * 31 + c.charCodeAt() >>> 0, 0) % 12];
};
function categoryColour(name, automatic = null) {
  const chosen = categoryMeta.get(name)?.colour;
  if (chosen) return Object.hasOwn(CATEGORY_PALETTE, chosen) ? CATEGORY_PALETTE[chosen] : chosen;
  return automatic;
}
const categoryDotColour = (name) => categoryColour(name, categoryAutoDot(name));
//: **The one painter of a category's mark** (owner, 2026-12-22: "not just colours but icons"; DESIGN.md, "A
//: category's mark"): its icon in its colour, or its colour dot when it has none. `el` is the mark itself
//: (`.category-mark`) or a chip holding the name, which gets one in front. The element remembers whose it is, so
//: `loadCategories` repaints a colour or an icon chosen while it is on screen. An emoji is drawn from `data-emoji`,
//: never as text: a chip's words stay the category's name.
function paintCategoryDot(el, name, { icon = "", colour = "" } = categoryMeta.get(name) || {}) {
  let mark = el.matches(".category-mark") ? el : el.querySelector(":scope > .category-mark");
  if (!mark) {
    mark = Object.assign(document.createElement("i"), { className: "category-mark", ariaHidden: "true" });
    el.prepend(mark);
  }
  el.dataset.categoryDot = name;
  el.style.setProperty("--category-dot", colour ? CATEGORY_PALETTE[colour] || colour : categoryDotColour(name));
  const glyph = /^ph-[a-z0-9-]+$/.test(icon || "") ? icon : "";
  mark.classList.remove(...(mark.dataset.categoryIcon || "").split(" ").filter(Boolean));
  const added = [glyph, glyph && "ph", icon && "has-category-icon"].filter((c) => c && !mark.classList.contains(c));
  mark.classList.add(...added);
  mark.dataset.categoryIcon = added.join(" ");
  mark.dataset.emoji = glyph ? "" : icon || "";
}
//: A mark for a place that writes the name itself (a menu row, a table cell, a line of facts).
function categoryMark(name, className = "") {
  const mark = document.createElement("i");
  mark.className = `category-mark ${className}`.trim();
  mark.setAttribute("aria-hidden", "true");
  paintCategoryDot(mark, name);
  return mark;
}

// name -> {id, count}. Needed because renaming and deleting work on ids,
// while the sidebar itself is built from the entries already in memory.
let categoryMeta = new Map();

async function loadCategories() {
  //: A read that failed keeps the categories already known: an empty map took every name out of the sidebar.
  const rows = await apiJson("/categories", { silent: true }).catch(() => null);
  loadCategories.failed = !rows;
  if (!rows) return loadCategories.landed?.();
  const was = categoryMeta;
  //: In All spaces two spaces can each have a "Work"; the server lists the
  //: bigger first, and the first is kept (INBOX 432: the empty one used to
  //: overwrite it, so the panel said "Work, 0 notes" and renamed the wrong
  //: one). The other is still there in its own space's view.
  categoryMeta = new Map();
  for (const row of rows) if (!categoryMeta.has(row.name)) categoryMeta.set(row.name, row);
  renderSidebar();
  //: Only when a colour moved: this runs after every category change, and the map and the dashboard
  //: redraw when told.
  const moved = (c) => ["place", "colour", "icon"].some((key) => (c[key] ?? null) !== (was.get(c.name)?.[key] ?? null));
  if (rows.some(moved)) {
    //: Every dot on screen repainted (an icon too), then the map and the dashboard told.
    for (const el of document.querySelectorAll("[data-category-dot]")) paintCategoryDot(el, el.dataset.categoryDot);
    document.dispatchEvent(new Event("categorycolours"));
  }
  loadCategories.landed?.();
}
//: Settles once the categories have been read, or could not be: what paints their colours waits for it.
loadCategories.first = new Promise((resolve) => { loadCategories.landed = resolve; });


function renderSidebar() {
  //: **Not for a tab nobody is on** (INBOX 1741, the owner's log: `notes-list.js Response.json.then 65ms`
  //: on the dashboard: the first page of notes drew the Notes tab's category list, 11 and 29ms in its two
  //: calls at 6x CPU, behind the page on screen). It is owed instead, with the list's own debt
  //: (`data-stale`), and drawn when the tab is shown (`renderEntries` pays it).
  //: Its own debt, apart from the list's: a page of notes arriving behind
  //: another tab draws the list and clears `data-stale`, and the category
  //: list it skipped stayed empty when the tab was opened (L499, 2026-11-21).
  if ($("tab-notes").classList.contains("hidden")) {
    const list = document.getElementById("entry-list");
    if (list) list.dataset.stale = "1";
    pageArrives.park?.owed(); //: page-park.js
    window.notesSidebarOwed = true;
    return;
  }
  window.notesSidebarOwed = false;
  return drawSidebar();
}

//: In a category: filed there or put there by hand, or in one nested under it ("Uni/Biology" is in Uni, L-general-4622).
function inCategory(entry, name) {
  return [entry.category, ...(entry.also_in || [])].some((held) => held === name || held?.startsWith(`${name}/`));
}

function compareCategoryNames(a, b) {
  return String(a).localeCompare(String(b), undefined, { numeric: true, sensitivity: "base" });
}

// --- Manage categories ----------------------------------------------------------
//: **Manage categories** (INBOX 431 (e), the owner: "a better, easier and more
//: accessible and learnable way to [manually] edit categories like with
//: merging them, splitting them, moving notes between them etc. accessible
//: from the notes tab, and settings ... the user needs to be able to easily
//: do anything the ai can do"). One sheet (DESIGN.md's sheet recipe), opened
//: from the Categories head in the notes sidebar, from each category's ⋯
//: menu and from Settings: a row per category with its colour and count and
//: a ⋯ of Rename, Merge into, Split and Delete, and New category at the top.
//: Every change answers with the notes it moved (routes_categories.py), and
//: every change offers Undo, in a toast and on the global undo stack.
//: Notes also move by ticking them in the list and choosing Move to (the
//: batch bar), or by dragging a note's category label onto a category in
//: the sidebar.

//: A gallery card's least width in rem (L-ui-modernisation-414): Notes' Cards (notes-list-view-late.js) and the
//: Library (`libraryColumnCount`) each fit a column per card this wide, so the two galleries count alike.
const CARD_MIN_REM = 17;

// Loading skeletons (Wave I): shimmer placeholders instead of a blank
// list on the very first load, so a slow disk never looks broken.
function showEntrySkeletons() {
  const list = document.getElementById("entry-list");
  if (!list || list.children.length > 0) return; // only ever on a truly empty list
  showSkeletons(list, 3, "li");
  noteWindow.masonry?.changed();
}

//: The same placeholders for any list that fetches before it can draw
//: (INBOX 399 (4)): the Library's grid and the Timeline's feed showed a blank
//: card until their first response, which on a slow disk reads as an empty
//: notebook. Only into a list with nothing in it, so a refresh never covers
//: what is already there; the list's own render replaces them, and
//: `clearSkeletons` takes them out on a path that draws nothing (a failed
//: request). `aria-busy` tells a screen reader the list is on its way.
//: K1: a skeleton stands for what the last render drew in this container: a placeholder in each box a row or a card had
//: (kept per list and way of being drawn, `skeletonRemember`), so the swap moves nothing and a new design is followed
//: after one look at it. Before that look, `skeletonGuess` (page-outline.js) stands the list's usual row where it goes.
//: `work`, the load itself where the caller holds it: its end takes the placeholders out, whatever that end was. A caller
//: that awaits clears on every path (tests/test_skeletons_end_1222.py), and none outlives `showSkeletons.most`.
showSkeletons.most = 20_000;
showSkeletons.settled = 400;
function showSkeletons(container, count = 3, tag = "div", work = null) {
  if (!container || container.children.length > 0) return;
  if (container.parentElement?.querySelector(":scope > .empty-state:not(.hidden)")) return; //: it says there is nothing: rows over it pushed it down and back
  pageArrives.over(container)?.lists.add(container);
  const seen = container.id && prefs.json("skeleton-seen", {})[skeletonPlace.at(container)];
  const end = () => container.ariaBusy && clearSkeletons(container);
  container.setAttribute("aria-busy", "true");
  work?.then(end, end);
  if (seen?.[3] === activeSpaceId()) return; //: empty last time: its empty state comes with the answer
  const boxes = seen?.[1]?.length ? seen[1] : window.skeletonGuess?.(container, count);
  for (let i = 0; i < (boxes?.length || count); i++) {
    const el = skeletonBox(tag);
    if (boxes) {
      const [left, top, width, height] = boxes[i];
      Object.assign(el.style, { position: "absolute", left: `${left}px`, top: `${top}px`, width: `${width}px`, height: `${height}px`, margin: "0" });
    }
    container.appendChild(el);
  }
  //: Placed, they take no room of their own: the list holds it, so what is under it does not move either.
  if (boxes) {
    //: Both ways: a list centred by its parent shrinks to nothing round boxes that take no room.
    const reach = (from, size) => Math.max(...boxes.map((box) => box[from] + box[size]));
    Object.assign(container.style, { position: "relative", minWidth: `min(${reach(0, 2)}px, 100vw)`, minHeight: `${reach(1, 3)}px` });
  }
  const first = container.children[0];
  //: Lower by what is not above the list yet (read in the next frame, not in the press).
  if (boxes && seen?.[2]) {
    const lower = () => resizeNextFrame({
      read: () => (first.isConnected ? seen[2] - skeletonPlace.lead(container) : 0),
      write(by) {
        for (const el of container.querySelectorAll(":scope > .skeleton")) el.style.translate = by > 0 ? `0 ${by}px` : "";
      },
    });
    lower();
    //: Again once a late stylesheet has settled the heading above (Settings' own moves it 8px on a first open).
    setTimeout(lower, showSkeletons.settled);
  }
  setTimeout(() => first?.isConnected && end(), showSkeletons.most);
}
