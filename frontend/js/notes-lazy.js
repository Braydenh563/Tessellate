// notes-lazy.js: Notes list pieces moved out of notes-list.js (audit 1029
// N9) to pay for the windowed list in the gzip budget
// (tests/test_static_compression.py). A row's expand chevron (reached only by
// a click) and the bell's weekly untagged and review nudges (after the
// notebook loads). No caller reads a return value, so stand-ins
// (`notesLazy`, lazy-entries.js) fetch this file on first use. The empty-filter hint and the
// engine query's bar moved here (audit 1031, gzip budget): both draw after a render.

//: Every "edit this note" goes through here, so a form with changes is
//: never swapped for another note's without asking.
async function openNoteEditor(id, { focusTags = false } = {}) {
  const prevEditing = appState.get("note");
  const formWasOpen = prevEditing !== null;
  if (prevEditing !== id) {
    if (formWasOpen && noteFormDirty) {
      await ensureModule("notePanels");
      if (!(await noteFormMayClose({ opening: true }))) return false;
    }
    noteFormDirty = false;
    noteFormDraft = null;
    //: The copy kept on this device goes with a form the person closed over (note-edit-panels.js); a kept copy
    //: nobody has opened yet stays, and its note's form restores it (L-general-461).
    if (formWasOpen && typeof forgetNoteEditLocally === "function") forgetNoteEditLocally();
  }
  //: From another tab, Notes comes first: a form drawn while its tab is hidden cannot take the caret (it stayed on <body>).
  if ($("tab-notes").classList.contains("hidden")) {
    switchTab("notes");
    showNotesSection("browse");
  }
  setEditingNote(id);
  //: On a phone the note page (`openNotePage`, phone-shell.js) covers the list the form is drawn into: it closes first.
  notePageClose?.();
  //: The caret goes into the form (WCAG 2.4.3); it was left on <body>.
  if (focusTags) focusTagsAfterRender = id;
  else focusBodyAfterRender = id;
  //: The swap (notes-list-late.js) comes with the cards it swaps.
  if (!globalThis.entryItem || !swapNoteRows(prevEditing, id)) await renderEntries();
  //: Filtered out, on another tab or not in this list yet: brought here as a link to it is, or the form is where nobody sees it.
  //: Asked by class, not by `offsetParent`: that laid the redrawn list out at once (83 of a 285ms step at 4x, L-general-3212).
  if (noteRowFor(id)?.closest(".hidden, details:not([open])") !== null) {
    await refreshEntries([id]);
    await flashEntry(id);
  }
  requestAnimationFrame(() => scrollEditingEntryIntoView(id));
  return true;
}

//: **The whole note behind a list row** (INBOX 1525, audit 1031 BK10). The list holds each note's first 300 characters
//: (`content_truncated`), so an open, an edit or a save reads the text here first. Callers use the object this returns,
//: never the row they held: a list refresh can replace that row with a clipped one while this is asked. The row in
//: `allEntries` at the answer is filled in place, so every holder of it sees the text. A whole row is returned as it is.
//: Asks in one tick go as one request (a board's clipped cards); `GET /entries/{id}` reaches what `?ids=` leaves out
//: (archived notes, which document backlinks list). Rejects when the note is gone or unreachable.
function fullEntry(id) {
  const row = allEntries.find((e) => e.id === id);
  if (row && !row.content_truncated) return Promise.resolve(row);
  const asks = (fullEntry.asks ||= new Map());
  if (!asks.has(id)) {
    if (!asks.size) queueMicrotask(fullEntry.send);
    const ask = {};
    ask.promise = new Promise((resolve, reject) => Object.assign(ask, { resolve, reject }));
    asks.set(id, ask);
  }
  return asks.get(id).promise;
}

fullEntry.send = async () => {
  const asks = fullEntry.asks;
  fullEntry.asks = new Map();
  const ids = [...asks.keys()];
  const got = new Map();
  for (let at = 0; ids.length > 1 && at < ids.length; at += 200) {
    //: A failed batch is not an empty answer: each id is then read on its own below, and one that fails rejects.
    try {
      for (const whole of await apiJson(`/entries?ids=${ids.slice(at, at + 200)}&boards=include`)) got.set(whole.id, whole);
    } catch {}
  }
  await Promise.all(ids.map(async (id) => {
    try {
      const whole = got.get(id) || (await apiJson(`/entries/${id}`));
      const now = allEntries.find((e) => e.id === id);
      asks.get(id).resolve(now ? Object.assign(now, whole) : whole);
    } catch (error) {
      asks.get(id).reject(error?.message ? error : new Error("This note is no longer here."));
    }
  }));
};

//: The saved filters' chips, and the one write both they and "Save search" make (settings-wiring.js keeps the reader).
function renderSavedSearches() {
  const box = document.getElementById("saved-searches");
  if (!box) return;
  const saved = savedSearches();
  box.replaceChildren();
  box.classList.toggle("hidden", !saved.length);
  for (const item of saved) {
    const chipEl = document.createElement("span");
    chipEl.className = "chip saved-search";
    const apply = document.createElement("button");
    apply.type = "button";
    apply.className = "saved-search-apply";
    setLabel(apply, `ph:star ${item.name}`);
    apply.title = `Filter: ${item.query}`;
    apply.addEventListener("click", () => {
      $("note-search").value = item.query;
      noteSearch = item.query;
      renderEntries();
      refreshNoteSearchWhy();
      announce(`Applied the saved filter "${item.name}".`);
    });
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "saved-search-remove";
    setLabel(remove, "ph:x");
    remove.title = `Forget “${item.name}”`;
    remove.setAttribute("aria-label", remove.title);
    remove.addEventListener("click", async () => {
      const next = savedSearches().filter((s) => s.name !== item.name);
      await persistSavedSearches(next);
      toast(`Forgot “${item.name}”.`);
    });
    chipEl.append(apply, remove);
    box.appendChild(chipEl);
  }
}

async function persistSavedSearches(next) {
  prefsCache = await apiJson("/preferences", {
    method: "PUT",
    body: JSON.stringify({ saved_searches: next }),
  });
  renderSavedSearches();
}

//: "Save filter" in the search bar's menu (`saved_searches`, settings-wiring.js draws them).
async function saveCurrentSearch() {
  const query = $("note-search").value.trim();
  if (!query) return;
  const name = await promptDialog("Name this filter", query.slice(0, 40), { confirmLabel: "Save filter" });
  if (!name) return;
  // Re-saving an existing name updates it rather than adding a duplicate you
  // then have to hunt down and remove.
  const next = savedSearches().filter((s) => s.name !== name);
  next.push({ name, query });
  await persistSavedSearches(next);
  toast(voiceLine("done", `Saved “${name}”`));
}


function toggleRowExpanded(id) {
  const open = toggleRowExpanded.flip(id);
  const li = noteRowFor(id);
  if (!li) return renderEntries();
  //: **In place, and animated** (INBOX 676, the owner: "the dropdown and
  //: collapse should be a smooth animation adn not sudden and janky"). This
  //: was a full list redraw: a new row in one frame (49.6 to 237.8px) and a
  //: new chevron, so its glyph could not turn. The row is the same DOM open
  //: or closed (CSS hides what a closed row does not show), so the class
  //: alone is the change. **It moves on the compositor** (the motion pass,
  //: 2026-12-21; it animated `height`, about 21 layouts a press): the row
  //: takes its new size at once, an opening row is revealed by a `clip-path`
  //: that runs from its old bottom edge down, and the rows below slide from
  //: where they were by `translate`. It starts from where the row *looks* to
  //: end, read before the previous animation is cancelled, so a second press
  //: mid-way turns back from there instead of snapping; what the change
  //: reveals fades in over the same time. `uiTiming("slow")` is 0 with
  //: Interface animations off, and then nothing animates.
  const running = li.getAnimations().find((a) => a.id === "row");
  const p = running && li.rowSpan ? running.effect.getComputedTiming().progress : null;
  const from = p != null ? li.rowSpan.from + (li.rowSpan.to - li.rowSpan.from) * p : li.getBoundingClientRect().height;
  const parts = [...li.querySelectorAll(":scope > :not(.row-expand, .entry-title)")];
  const seen = parts.map((el) => (el.getAnimations().length ? +getComputedStyle(el).opacity : 0));
  const below = [];
  for (let n = li.nextElementSibling; n && below.length < 40; n = n.nextElementSibling) below.push(n);
  for (const el of [li, ...parts, ...below]) for (const a of el.getAnimations()) if (a.id === "row") a.cancel();
  const { duration, easing } = uiTiming("slow");
  //: A closing row is measured shut and then held open while it closes, so it
  //: mirrors the opening (a clip from its bottom edge up, the rows below
  //: sliding with it) and takes its closed layout in the frame the motion ends.
  li.classList.toggle("row-expanded", open);
  //: An opened-out row shows the whole note: its card fills itself in place (`fillWhole`, entry-card.js), so its
  //: Show more stays bound to the text it shows and a list redraw does not cut the opening short (INBOX 1525 review).
  if (open) li.querySelector(".entry-content")?.fillWhole?.();
  const to = li.getBoundingClientRect().height;
  const held = !open && duration && Math.abs(to - from) > 1;
  if (held) li.classList.add("row-expanded");
  const tall = held ? li.getBoundingClientRect().height : to;
  toggleRowExpanded.label(li, open);
  if (duration && Math.abs(to - from) > 1) {
    li.rowSpan = { from, to };
    // The clip keeps a 16px outset at the top and sides for the row's shadow
    // and focus ring, none at the bottom: its bottom edge sits where the row
    // looks to end, so it moves exactly with the rows below (same distance,
    // same curve), and the row's own bottom border never shows through them.
    // `tall` is the row's laid-out height: the open one while it closes.
    const edge = "-16px";
    const timing = { id: "row", duration, easing, fill: held ? "forwards" : "auto" };
    const clip = li.animate({ clipPath: [`inset(${edge} ${edge} ${tall - from}px ${edge})`, `inset(${edge} ${edge} ${tall - to}px ${edge})`] }, timing);
    const fold = window.innerHeight + Math.abs(to - from);
    for (const n of below) {
      if (n.getBoundingClientRect().top > fold) break;
      n.animate({ translate: [`0 ${from - tall}px`, `0 ${to - tall}px`] }, timing);
    }
    // A closing row's content stays drawn and the clip closes over it (fading it
    // too left an empty band mid-way: its one-line title shows only once shut).
    parts.forEach((el, i) => el.animate({ opacity: [seen[i], 1] }, timing));
    if (held) clip.onfinish = () => {
      if (expandedRows.has(id)) return;
      li.classList.remove("row-expanded");
      for (const el of [li, ...parts, ...below]) for (const x of el.getAnimations()) if (x.id === "row") x.cancel();
    };
  }
  scheduleNotesRail();
  updateExpandAllButton();
}
//: The open set and the rail's subject, flipped; returns whether the row is now open. Kept on the
//: function, as `label` is, so the split adds no shared-scope name (complexity ratchet, 25).
toggleRowExpanded.flip = function flipRowExpanded(id) {
  const open = !expandedRows.has(id);
  if (open) {
    expandedRows.add(id);
    notesRailId = id;
    return true;
  }
  expandedRows.delete(id);
  //: Closing the note the rail is about closes the rail's subject with it:
  //: a column describing a note nobody has open is the chrome-with-nothing
  //: the local map already learned not to be.
  if (notesRailId === id) notesRailId = null;
  return false;
};
toggleRowExpanded.label = function labelRowExpand(li, open) {
  const button = li.querySelector(":scope > .row-expand");
  if (!button) return;
  button.title = open ? "Show less of this note" : "Show the whole note here";
  button.setAttribute("aria-label", button.title);
  button.setAttribute("aria-expanded", String(open));
};

//: Only with a model running (`modelStatus` is the status poll's, status.js).
function reviewNudgeWanted() {
  return typeof modelStatus !== "undefined" && modelStatus?.model_ready === true;
}

//: The bell says so once a week, past a handful, as it does for untagged.
async function nudgeReviewQueue() {
  //: "Atlas was unsure" is about a model's choices: with none running, the
  //: queue is only notes nobody has filed yet, and the line would be untrue
  //: (blind test 2026-10-31).
  if (!reviewNudgeWanted()) return;
  const queue = await apiJson("/review-queue?limit=1", { silent: true, cacheMs: 60000 }).catch(() => null);
  if (!queue || queue.count < UNTAGGED_NUDGE_MIN || (await adaptPace.quiet())) return;
  const now = new Date();
  const week = Math.floor((now - new Date(now.getFullYear(), 0, 1)) / (7 * 86400000));
  recordNotification({
    kind: "assist",
    title: `${queue.count} filings to check`,
    detail: "Atlas was unsure where these belong. Accept each, or move it.",
    key: `review:${now.getFullYear()}-${week}`,
    action: { tab: "notes", filter: "is:review" },
  });
}

//: **The app notices what the person has not got round to** (INBOX 162).
//: Once the notebook is loaded, a bell entry counts the real notes with no
//: tag and offers the filtered list. Keyed by the ISO week, so it is said
//: once a week at most however often the list reloads, and only past a
//: handful: three untagged notes is a Tuesday, not a backlog.
const UNTAGGED_NUDGE_MIN = 5;

async function nudgeUntaggedNotes() {
  const untagged = allEntries.filter((e) => !e.is_board && !e.is_draft && !e.map_topic && !(e.tags || []).length);
  if (untagged.length < UNTAGGED_NUDGE_MIN || (await adaptPace.quiet())) return;
  const now = new Date();
  const week = Math.floor((now - new Date(now.getFullYear(), 0, 1)) / (7 * 86400000));
  recordNotification({
    kind: "assist",
    title: "Some notes have no tags", // no count: it stands all week, and the list it opens has today's
    detail: "Tags are how notes find each other. Open the list and add a few.",
    key: `untagged:${now.getFullYear()}-${week}`,
    action: { tab: "notes", filter: "is:untagged" },
  });
}

//: (Moved here from notes-list.js to pay for the paint gate in the gzip budget.)
// One call per settled query, not per keystroke: the caller debounces, and a
// reply that arrives after the box has moved on is dropped rather than
// painting reasons for a query nobody is looking at any more.
async function refreshNoteSearchWhy() {
  const asked = noteSearch;
  if (!asked) {
    noteSearchWhy.clear();
    return;
  }
  // What the person is looking at, when that is unambiguous: one note opened
  // out in the list is the app's own "open note", and it is what makes the
  // third signal (distance over the links) mean anything. Two open rows, or
  // none, is not a context, and passing a guess would put "linked to the open
  // note" on a note linked to something nobody is reading. On card view the
  // last card clicked or focused counts (L709, the owner 2026-11-12).
  const open =
    appState.get("note") || (expandedRows.size === 1 ? [...expandedRows][0] : null) || Number($("entry-list")?.dataset.lastCard) || null;
  let body;
  try {
    // 50 is the endpoint's own ceiling (`routes_search.MAX_LIMIT`): a search
    // box shows a page, not a notebook, and a note past the fiftieth best
    // match simply carries no reason chip rather than a wrong one.
    body = await apiJson(
      `/search?q=${encodeURIComponent(clipFor("search", asked))}&kind=note,board,map&limit=50` +
        (open ? `&entry_id=${open}` : "")
    );
  } catch {
    // The list is already rendered and already correct; the reasons are the
    // only thing missing, so a failed call leaves the notes alone.
    return;
  }
  //: A draw that is still waiting for the card file would paint without the reasons.
  await renderEntries.waiting;
  if (noteSearch !== asked) return;
  noteSearchWhy.clear();
  for (const hit of body?.hits || []) noteSearchWhy.set(hit.id, hit);
  noteSearchCorrection = body?.corrected
    ? { asked, corrected: body.corrected, ids: new Set((body.hits || []).map((hit) => hit.id)) }
    : null;
  //: **In place when the reasons change nothing but themselves** (perf-1031
  //: item 5). The list was rebuilt a second time per settled query only to
  //: draw the reason lines (180 ms each at 4x, 2,000 notes). A correction
  //: ("showing results for") lists other notes when nothing matched, or stops
  //: doing so; only then does the list redraw.
  const noRows = !$("entry-list").querySelector(":scope > li[data-id]");
  if (noteSearchCorrectionShown || (noteSearchCorrection && noRows)) renderEntries.again();
  else paintSearchWhy();
}

function paintSearchWhy() {
  const byId = new Map(allEntries.map((entry) => [entry.id, entry]));
  for (const li of $("entry-list").querySelectorAll(":scope > li[data-id]:not(.row-shell)")) {
    li.querySelector(":scope > .entry-why")?.remove();
    const badge = whyThisResultChip(byId.get(Number(li.dataset.id)) || {});
    if (!badge) continue;
    const line = document.createElement("div");
    line.className = "entry-why";
    line.append(badge);
    li.querySelector(":scope > .entry-meta")?.after(line);
  }
}

function emptyTitle(place, failed, was) {
  if (place === "Meetings") return "No meetings yet";
  if (place) return `Nothing in ${place} yet`;
  return failed ? "The search did not finish" : was;
}

//: An empty meetings list says how to fill it (L-general-12202).
function emptyMeetings(box) {
  box.querySelector(".muted").textContent = "Start one for an agenda and action items, or tag a note meeting.";
}

//: Which of the empty list's buttons stand: a meetings list offers one, a named place a note, a filter the way out.
function emptyButtons(box, meetings, place) {
  for (const button of box.querySelectorAll("button")) {
    const { emptyAction } = button.dataset;
    const show = meetings ? emptyAction === "meeting" || emptyAction === "clear-filter" : emptyAction !== "meeting" && (emptyAction === "capture") === Boolean(place);
    button.classList.toggle("hidden", !show);
  }
}

function noMatchHint(box) {
  const line = box.querySelector(".muted");
  //: A category or Favourites with nothing in it is not a filter that missed (L-general-4657).
  //: The sidebar's Meetings is a tag filter, and an empty one is not a filter that missed (L-general-12202).
  const meetings = noteSearch === "tag:meeting" && !activeCategory;
  const place = meetings ? "Meetings" : !noteSearch.trim() && (activeCategory || (favouritesOnly && "Favourites"));
  const title = box.querySelector(".empty-title");
  title.dataset.was ??= title.textContent;
  line.dataset.was ??= line.textContent;
  const parsed = noteSearch ? parseNoteQuery(noteSearch) : null;
  //: A search the server did not answer is not a search that found nothing.
  const failed = parsed && [noteEngine.body, parsed.engine.length ? noteEngine : null].some((slot) => slot?.failed && slot.q);
  title.textContent = emptyTitle(place, failed, title.dataset.was);
  emptyButtons(box, meetings, place);
  if (meetings) return emptyMeetings(box);
  const bad = parsed?.flags.find((flag) => !NOTE_FLAGS.includes(flag));
  //: Private notes are not searched by their words, so a words filter that finds nothing says how many were left out (L-general-473).
  const hidden = parsed && (parsed.words.length || parsed.phrases.length) ? allEntries.filter((e) => e.is_private).length : 0;
  const odd = parsed?.words.find((w) => /^[a-z][a-z-]{1,24}:[a-z0-9"]/.test(w) && !/^(https?|mailto|ftp|file|www|tel|sms|re|fwd):/.test(w));
  line.textContent = place
    ? "Add a note and it goes here."
    : failed
    ? "The app could not read every note just now. Change the words to try again."
    : odd
    ? `No filter reads ${odd}. Try tag:, cat:, title:, on:, before:, after:, has:, kind: or is:.`
    : bad
    ? `No filter named is:${bad}. Try ${new Intl.ListFormat("en-GB", { type: "disjunction" })
        .format(NOTE_FLAGS.filter((f) => !/^(pinned|favou?rites|favorite|starred|drafts)$/.test(f)).map((f) => `is:${f}`))}.`
    : parsed?.engine.length && noteEngine.notice ? noteEngine.notice
    : hidden ? `${line.dataset.was} Private notes are not searched (${hidden}). Try is:private.` : line.dataset.was;
}

//: KG7: a structural query's bar over the list: how many, and the same notes
//: as a table and on the graph.
function liveQueryBar(visible) {
  const list = $("entry-list");
  let bar = list.parentElement?.querySelector(":scope > .note-query-bar");
  const parsed = noteSearch ? parseNoteQuery(noteSearch) : null;
  const live = Boolean(parsed) && (parsed.structural.length > 0 || parsed.engine.length > 0);
  if (!live) {
    bar?.remove();
    return;
  }
  if (!bar) {
    bar = document.createElement("div");
    bar.className = "row note-query-bar";
    list.before(bar);
  }
  const ids = visible.map((e) => e.id);
  const count = document.createElement("span");
  count.className = "muted";
  //: Up to ten pages of 50 are read; past that it says so rather than
  //: letting the count pass for the whole of a larger answer.
  count.textContent = parsed.engine.length > 0 && noteEngine.capped
    ? `The first ${ids.length} notes that match this search. Add words to narrow it.`
    : `${nounCount(ids.length, "note")} match this search`;
  bar.replaceChildren(
    count,
    smallButton("ph:table Table", "These notes as a table, their properties as columns", () => openQueryTable(ids)),
    smallButton("ph:graph Show on graph", "Light these notes on the graph", () => showQueryOnGraph(ids)),
  );
}

//: The Semantic toggle's list (moved out of `_loadEntries` for the gzip budget; INBOX 1525): `asked` is the box text.
async function loadSemanticEntries(asked, generation) {
  //: **The Semantic toggle asks the engine** (`GET /search`), the one place
  //: words, meaning and the links are ranked together, rather than a second
  //: cosine-only list path (retired). The engine's page
  //: is at most 50 hits, so nothing here needs paging; the list is then read
  //: by id, which is also what keeps the bin, the archive and the boards out
  //: of it (the index holds them, flagged), and put in the engine's order.
  //: Meaning search not ready (a 503 while the engine warms up): the list falls back to the words and says so
  //: (L-ui-modernisation-324), instead of a list that read "Your notebook is empty" on 220 notes.
  let found;
  try {
    found = await apiJson(`/search?q=${encodeURIComponent(clipFor("search", asked))}&kind=note&limit=50`, { silent: true });
  } catch (error) {
    if (generation !== _entriesLoadGeneration) return;
    noteEngine.semanticDown = true;
    toast("Search by meaning is not ready yet, so this list matches your words.", "info");
    return _loadEntries();
  }
  //: The notebook's size before the list became the engine's answer, for "N of M".
  if (!noteSemanticLoaded()) noteEngine.fullTotal = allEntries.length;
  const order = (found.hits || []).map((hit) => hit.id);
  const rows = order.length ? await apiJson(`/entries?ids=${order.join(",")}&preview=300${NOTE_CARD_WHOLE}`) : [];
  if (generation !== _entriesLoadGeneration) return; // a newer load took over
  const byId = new Map(rows.map((row) => [row.id, row]));
  const results = order.filter((id) => byId.has(id)).map((id) => byId.get(id));
  noteEngine.semanticFor = asked;
  noteEngine.rank = new Map(results.map((row, place) => [row.id, place]));
  allEntries = results;
  entriesEverLoaded = true;
  publishNotes(allEntries);
  renderStatusBar();
  renderSidebar();
  loadCategories();
  renderEntries();
  ensureMapChipsFor(results, generation);
  fillCategoryOptions($("entry-category"), null);
}

//: Moved from chat-agent.js (gzip budget): its one caller is the button wired just below.
function undoDraft() {
  const previous = draftUndoStack.pop();
  if (!previous) return;
  //: The same entry the status bar holds, run from the pane's own button, so
  //: its redo knows what the pass had written.
  if (previous.action) {
    settleUndoFromToast(previous.action);
    previous.action.undo();
  } else putDraftBack(previous);
  $("draft-status").classList.remove("error");
  $("draft-status").textContent = "Went back to the previous version.";
  announce("Restored the draft from before the last AI change.");
}

//: The writing room's buttons (moved from wiring.js, gzip budget): wired when the Notes pane is built, which loads this file.
onSurface("notes", () => {
  $("draft-compose").addEventListener("click", composeDraft);
  $("draft-undo").addEventListener("click", undoDraft);
  $("draft-cancel").addEventListener("click", () => draftController?.abort());
  $("draft-save").addEventListener("click", () => saveDraftAsNote());

  $("draft-title").addEventListener("click", suggestDraftTitle);
  // Refine is Draft with an instruction in hand: the same pass, so it runs the
  // same function rather than a second copy of it that could drift.
  $("draft-refine").addEventListener("click", () => {
    if (!$("draft-instruction").value.trim()) {
      setDraftStatus("Say what to change, then refine.", true);
      $("draft-instruction").focus();
      return;
    }
    composeDraft();
  });
  $("draft-instruction").addEventListener("keydown", (event) => {
    if (event.key !== "Enter") return;
    event.preventDefault();
    $("draft-refine").click();
  });
  $("draft-copy").addEventListener("click", async (event) => {
    const text = $("draft-text").value.trim();
    if (!text) {
      setDraftStatus("There's no draft to copy yet.", true);
      return;
    }
    if (await copyToClipboard(text, event.currentTarget)) setDraftStatus("Draft copied.");
  });
  // `appendSelectionToNote` is the app's one "add this text to a note you
  // already have" path (the text-selection popup uses it): the same picker, the
  // same undo entry, the same flash on the note it landed in.
  $("draft-insert").addEventListener("click", () => {
    const text = $("draft-text").value.trim();
    if (!text) {
      setDraftStatus("There's no draft to insert yet.", true);
      return;
    }
    // The toast says it landed and offers the trip to it; the status line is
    // not written here because this returns before the picker has been
    // answered, and a line saying it was added is a lie until it was.
    appendSelectionToNote(text, { jump: false, from: [draftFromNote, draftNoteId, ...draftSources.map((s) => s.id)] });
  });
  $("draft-add-source").addEventListener("click", async () => {
    if (draftSources.length >= DRAFT_MAX_SOURCES) {
      setDraftStatus(`One draft can be written from up to ${DRAFT_MAX_SOURCES} notes.`, true);
      return;
    }
    const entry = await pickEntryDialog("Which note should Atlas write from?");
    if (!entry) return;
    addDraftSource(entry);
  });
  $("draft-continue-note").addEventListener("click", async () => {
    const entry = await pickEntryDialog("Which note should Atlas carry on?");
    if (!entry) return;
    if ($("draft-text").value.trim()) pushDraftUndo();
    $("draft-text").value = entry.content || "";
    draftNoteId = entry.id;
    draftNoteHash = entry.content_hash;
    if (entry.is_private) draftFromNote = entry.id;
    draftNoteLabel = clipText(entry.title || notePreviewText(entry.content) || "a note", 40);
    $("draft-kind").value = "continue";
    window.markDraftQuickstart?.("continue");
    renderDraftTarget();
    // The note as it stands is version one, so the way back to what it said
    // before Atlas touched it is the same chip row as every other pass.
    rememberDraftVersion($("draft-text").value);
    updateDraftCount();
    saveDraftLocally();
    setDraftStatus("That note is in the draft. Add a thought, then draft to carry it on.");
    $("draft-thoughts").focus();
  });
});

//: **A card or a category takes the mouse's usual presses** (L-general-4654, 4658): a double-click on a note's words
//: edits it, on a category renames it; Ctrl or Shift+click starts selecting with that note.
(() => {
  const noteCard = (event) => (event.target.closest?.("a, button, input, textarea, summary, .chip, img, .unlink") ? null : event.target.closest?.("#entry-list > li[data-id]"));
  const modified = (event) => event.ctrlKey || event.metaKey || event.shiftKey;
  //: Or the browser paints the text between two such clicks.
  document.addEventListener("mousedown", (event) => {
    if (event.button === 0 && modified(event) && noteCard(event)) event.preventDefault();
  });
  document.addEventListener("click", async (event) => {
    //: The first press on a category redraws the list, so no `dblclick` is raised: the second press says so itself.
    const row = event.detail === 2 && event.target.closest?.("#category-list > li");
    const rename = row && row.querySelector(".menu-wrap")?.rowMenu?.items.find((it) => /^ph:\S+ Rename\b/.test(it.label || ""));
    if (rename) return rename.run();
    const card = !selectMode && modified(event) && noteCard(event);
    if (!card) return;
    event.preventDefault();
    event.stopPropagation();
    const id = card.dataset.id;
    await enterSelectMode(); //: a stand-in until its file arrives
    //: Ticked through the set, not the box: the list redraws a frame later. It anchors a Shift+click's range.
    selectedIds.add(Number(id));
    rangeAnchor = card;
    updateBatchCount();
    renderEntries();
  }, true);
  document.addEventListener("dblclick", (event) => {
    const card = !selectMode && !modified(event) && noteCard(event);
    if (card?.querySelector(".entry-actions")) {
      window.getSelection()?.removeAllRanges();
      openNoteEditor(Number(card.dataset.id));
    }
  });
})();
