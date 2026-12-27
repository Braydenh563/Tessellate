// capture-ask-more.js: the capture box's document chips, tag suggestions and reset, the Ask box's stop, retry, copy and new chat, the
// answer foot, the highlight of a note, reminder or category, and the Ask history badge (out of capture-ask.js; L-general-153).
// Bundle `captureAskMore` (lazy-entries.js): each is an `installStandIns` stand-in, so the first gesture that reaches one brings
// this file. capture-ask.js keeps every `let` and `const` another file reads, the surface blocks and the functions whose
// value a caller reads at once (`withTitle`, `announce`, `liveMarkdownRenderer`, `noteTemplateText`, `noteSurfaceIfAny`, `captureNeedsWords`).

async function loadCaptureDocuments() {
  //: To the end, not the first page: the picker exists to file this note
  //: under *any* document, and a document past the server's page would be
  //: invisible with nothing on screen saying so (`archive/agent-remaining/
  //: list-paging.md`). `apiPagedList` is one request at any realistic size.
  //: A failed read keeps the list already held (null) rather than emptying the picker.
  renderCaptureDocuments(await apiPagedList("/documents", 200).catch(() => null));
  const options = new Event("filing-options"); //: its listener answers with what it draws, as `drawn`
  document.dispatchEvent(options);
  return options.drawn;
}

// Ask for a title and start an empty document. Shared by the capture box and
// the note card's "Add to a document", so both offer the same thing.
async function createDocumentNamed(suggestion = "", fromNoteId = null) {
  const asking = promptDialog("Title for the new document", suggestion, { confirmLabel: "Create" });
  //: Create with nothing typed closed the dialog and said nothing (dog2 item
  //: 15); `required` makes it say so (promptDialog checks the field's validity).
  document.querySelector(".prompt-card input").required = true;
  const title = await asking;
  if (!title) return null;
  try {
    const doc = await apiJson("/documents", {
      method: "POST",
      body: JSON.stringify({ title, content: "", from_note_id: fromNoteId }),
    });
    offerCreateUndo(doc);
    return doc; // the documents tab refetches on switch, so nothing to sync
  } catch (error) {
    toast(error.message, true);
    return null;
  }
}

function renderCaptureDocuments(documents) {
  if (documents) {
    captureDocumentList = documents;
    captureDocumentTitles = new Map(documents.map((d) => [String(d.id), d.title]));
  }
  const box = $("entry-document-chips");
  box.replaceChildren();
  for (const id of captureDocuments) {
    const chipEl = chip(`ph:file-text ${captureDocumentTitles.get(String(id)) || id} ph:x`, "tag", () => {
      captureDocuments.delete(id);
      renderCaptureDocuments();
    });
    chipEl.title = "Do not attach this note";
    chipEl.setAttribute("aria-description", "Don't attach this note to that document after all");
    box.appendChild(chipEl);
  }
  renderCaptureDocumentAdder();
}

//: **The picked documents are chips; the control that adds one is an adder.**
//:
//: Reported by the owner (INBOX 116) as "the add to document combobox not
//: changing", and it was not a bug in the handler: the handler wrote
//: `event.target.value = ""` on every pick *on purpose*, because a note can
//: go onto several documents and the select could only ever show one. So the
//: box snapped back to "None" the instant you chose something and the choice
//: appeared as a chip beside it. A select that refuses to hold the value you
//: just gave it reads as broken however correct its reasons are.
//:
//: The decision (recorded in UI_MODERNISATION_PLAN, "Decisions made"): a
//: thing you pick and it *acts* is a menu, and the recipe for a menu behind a
//: worded button is `labelledMenu` (DESIGN.md's recipe index). That is also
//: the shape "Attach" and "From library" already have on this same row, so
//: the three now read as one family of adders rather than one dropdown and
//: two buttons.
//:
//: Rebuilt rather than mutated on every render: the menu's contents depend on
//: which documents are already chips, and a five-item list is cheaper to
//: rebuild than to diff.
function renderCaptureDocumentAdder() {
  const slot = $("entry-document-adder");
  if (!slot) return;
  const items = [];
  for (const doc of captureDocumentList) {
    if (captureDocuments.has(doc.id)) continue;
    //: A menu past five rows is grouped (DESIGN.md, kebabMenu): the documents,
    //: then the one way to make another.
    items.push({
      ...makeMenuItem(`ph:file-text ${doc.title}`, `Attach this note to “${doc.title}”`, () => {
        captureDocuments.add(doc.id);
        renderCaptureDocuments();
      }),
      group: "Documents",
    });
  }
  // Asked for: "the add to document should have the option for a new document
  // as well". Wanting to file a note under something that does not exist yet
  // is the normal case at the start of a project, and leaving to make the
  // document loses the note you were in the middle of writing.
  items.push({
    ...makeMenuItem("ph:plus New document…", "Start a document and attach this note to it", async () => {
      const doc = await createDocumentNamed($("entry-content").value.trim().slice(0, 60));
      if (!doc) return;
      captureDocuments.add(doc.id);
      await loadCaptureDocuments(); // so the new one is in the list to remove
    }),
    group: "New",
  });
  const adder = labelledMenu("ph:file-plus Add to document", items, "Add to document", "ghost");
  slot.replaceChildren(adder);
}

//: The text and the caret for Use this template: the clipboard read only
//: when the template asks for it, an unreadable one (refused, empty, no
//: permission) filled as nothing and said once. A field is asked through
//: `promptDialog`; cancelling (or leaving empty) any one cancels the use (null).
async function noteTemplateForUse(template) {
  const raw = String(template?.content || "");
  const fields = {};
  //: Each label once, in the order it first appears: `${Who}` twice is one question.
  const labels = [...new Set([...raw.matchAll(/\$\{([^}]+)\}/g)].map((hit) => hit[1].trim()).filter(Boolean))];
  for (const label of labels) {
    const answer = await promptDialog(label, "", { confirmLabel: "Use" });
    if (!answer) return null; // the dialog answers "" for Cancel, so an empty answer is a cancel too
    fields[label] = answer;
  }
  let clipboard = "";
  if (raw.includes("{{clipboard}}")) {
    try {
      clipboard = (await navigator.clipboard.readText()) || "";
    } catch {
      toast(voiceLine("failed", "read the clipboard") + " That part of the template is empty.", "info");
    }
  }
  const full = noteTemplateText(raw, clipboard, fields);
  const caret = full.indexOf(NOTE_TEMPLATE_CURSOR);
  return { text: full.replaceAll(NOTE_TEMPLATE_CURSOR, ""), caret };
}

function openDocumentFromNote(documentId) {
  switchTab("documents");
  // The tab's own loader races us otherwise, and opens the last document.
  setTimeout(() => openDocument(documentId), 150);
}

// Shared by saveEntry and saveEntryAsDraft: clear the capture box and every
// field that goes with it once the content has actually been saved
// somewhere. Pulled out rather than left duplicated, both paths need
// exactly this, and it drifting between two copies is how one of them ends
// up leaving a stale category or template selected after a save.
//: **"Keep writing" means the caret is still there** (INBOX 432). The Save
//: button took the focus and kept it, so the next thought typed after a save
//: went nowhere: measured, the box stayed empty and its placeholder showed.
//: The editor view when one is mounted, the textarea otherwise.
//: `unlessTyping`, for a caret nobody asked for (the tab opening, frames after the press): a field of the form you
//: are already in keeps it, or the tags you type land in the note.
function focusCaptureBox({ unlessTyping = false } = {}) {
  if (unlessTyping && document.activeElement?.closest?.("#capture :is(input, select, textarea, [contenteditable])")) return;
  const box = $("entry-content");
  const surface = noteSurfaceIfAny(box);
  if (surface) surface.focus();
  else box?.focus();
}

//: `left` is what was typed while the save was away (`heldOffline.left`, capture-save.js): it stays, as the next note.
function resetCaptureForm(contentBox, titleBox, left = {}) {
  contentBox.value = left.content || "";
  if (titleBox) titleBox.value = left.title || "";
  renderEntryAttachmentChips();
  autoGrow(contentBox); // the box shrinks back with its content
  // It's saved for real now: the words, the title and the tags.
  for (const [, key] of noteBoxPrivate.draft) prefs.words(key, "", false);
  if (!left.content && !left.title) createNoteSafely.lock?.reset(); //: the next note, already begun under the lock, keeps it
  $("entry-count").textContent = "0 words";
  $("entry-tags").value = left.tags || "";
  $("entry-category").value = "";
  captureDocuments.clear();
  renderCaptureDocuments();
  clearCaptureTagSuggestions();
  $("capture").dispatchEvent(new Event("reset")); //: new guesses for the next note (capture-guess.js)
  // NOT cleared here: `captureStagedFiles`. `saveEntry` hands the list to
  // `uploadStagedFiles`, which takes ownership of it and empties it itself.
  // Clearing here as well would race that and silently drop the attachments
  // on every save: the composer resets before the uploads finish, by
  // design. `saveEntryAsDraft` clears it explicitly instead, below.
  renderCaptureFiles();
  if (!left.content) return;
  contentBox.setSelectionRange(left.content.length, left.content.length);
  contentBox.dispatchEvent(new Event("input", { bubbles: true })); // counted, and kept as the draft
}

// **Tag suggestions while composing, not just after saving.** Reported
// directly: "the ai and application doesnt suggest tags either before
// creating a new note or after". `/entries/suggest-tags` needs only the
// draft's text and title (INBOX 781: the same engine as the note card's and
// Tag and file with Atlas), so it runs on the Capture box, debounced.
let captureTagSuggestTimer = null;
let captureTagSuggestSeq = 0; // invalidated on every keystroke, a slow reply
// to an earlier, shorter draft must never overwrite what a newer one asked for.

function clearCaptureTagSuggestions() {
  captureTagSuggestSeq++;
  clearTimeout(captureTagSuggestTimer);
  const row = $("entry-tag-suggestions");
  row.replaceChildren();
  row.classList.add("hidden");
}

//: The filing is not offered here: the offers row under the box is the one
//: filing hint (quickadd.js, `lexical_filing.filing_call`, INBOX 1583), where a
//: chip of this row's own said "File under Hobbies" beside "File in Hobbies".
function renderCaptureTagSuggestions(tags, reasons) {
  const row = $("entry-tag-suggestions");
  row.replaceChildren();
  if (!tags.length) {
    row.classList.add("hidden");
    return;
  }
  const label = document.createElement("span");
  label.className = "muted";
  label.textContent = "Suggested:";
  row.appendChild(label);
  for (const tag of tags) {
    const tagChip = chip(`ph:plus ${tag}`, "tag", () => {
      const box = $("entry-tags");
      const have = box.value.split(",").map((t) => t.trim()).filter(Boolean);
      if (!have.includes(tag)) box.value = [...have, tag].join(", ");
      box.dispatchEvent(new Event("input")); // kept with the draft
      tagChip.remove();
      if (!row.querySelector(".chip")) row.classList.add("hidden");
    });
    tagChip.title = reasons?.[tag] || `Add the "${tag}" tag`;
    row.appendChild(tagChip);
  }
  row.classList.remove("hidden");
}

function scheduleCaptureTagSuggestions() {
  clearTimeout(captureTagSuggestTimer);
  const content = $("entry-content").value.trim();
  // Not worth a round trip for a fragment this short, nothing useful to
  // label yet, and it would just relabel itself a few keystrokes later.
  if (content.length < 20) {
    clearCaptureTagSuggestions();
    return;
  }
  captureTagSuggestTimer = setTimeout(async () => {
    const seq = ++captureTagSuggestSeq;
    const tags = $("entry-tags").value.split(",").map((t) => t.trim()).filter(Boolean);
    const draft = JSON.stringify({ content, tags, title: $("entry-title")?.value || "" });
    const result = await apiJson("/entries/suggest-tags", { method: "POST", body: draft }).catch(() => ({}));
    if (seq !== captureTagSuggestSeq) return; // superseded by a later keystroke
    renderCaptureTagSuggestions(result.suggested_tags || [], result.suggested_tag_reasons);
  }, 1200);
}

//: Bring the currently-open edit form into view within its nearest scrolling
//: ancestor, without moving the page scroll position. Called after
//: `renderEntries()` rebuilds the list from scratch, which resets the notes
//: pane's scroll to the top: the editing note might then be off screen.
//: Nearest-scroller pattern per DESIGN.md: `scrollIntoView` walks every
//: ancestor to the page, including the page itself, which is not what we want.
//: Followed for a moment: the editor mounts after the form is drawn, so the first frame's height is short, and
//: the stuck foot then sat on the formatting bar (audit 1222 b3: 19px at 1440x900, the whole bar at 1024x768).
function scrollEditingEntryIntoView(id) {
  const li = noteRowFor(id);
  if (!li) return;
  const reveal = () => {
    let node = li.parentElement;
    while (node && node !== document.body) {
      if (nearestScrollParent.scrolls(node) && node.scrollHeight > node.clientHeight + 1) {
        const liTop = li.getBoundingClientRect().top;
        const nodeTop = node.getBoundingClientRect().top;
        const liBottom = liTop + li.offsetHeight;
        const nodeBottom = nodeTop + node.clientHeight;
        //: A card taller than the list shows its foot: at its own place it covers nothing, where stuck it covers
        //: the bar (720x450). Not when the caret was sent to a field near the top (the tags).
        const tall = li.offsetHeight > node.clientHeight && !document.activeElement?.matches("input");
        if (liTop < nodeTop && !tall) {
          node.scrollTop += liTop - nodeTop - 8;
        } else if (tall || liBottom > nodeBottom) {
          node.scrollTop += liBottom - nodeBottom + 8;
        }
        return;
      }
      node = node.parentElement;
    }
    // Fallback: page-level scroll, only if no scrolling ancestor found.
    const rect = li.getBoundingClientRect();
    if (rect.top < 0) window.scrollBy(0, rect.top - 8);
  };
  const grown = { write: reveal };
  observeSize(li, grown);
  //: Rows built above it after that scroll move it without resizing it (L-general-3133).
  whenRowStill(id, reveal);
  setTimeout(() => observeSize.stop(li, grown), 3000);
}

// Which page (1-based) a note lands on in the Notes list's *current*
// filter/sort: the arithmetic half of BACKLOG §77 item 2. "All notes" (no
// pagination) always answers page 1, since there is only one. Returns null
// for a note the current filters would hide entirely (a category filter
// excluding it, say): a page number for a note that isn't in the list
// would be a lie, not an answer.
function resolveNotePage(id) {
  if (notesPageSize === "all") return 1;
  const order = orderedNotesForCurrentView();
  const index = order.findIndex(([entry]) => entry.id === id);
  if (index === -1) return null;
  return Math.floor(index / Number(notesPageSize)) + 1;
}

//: **The scroll waits for the card to stop moving** (L-general-2951): a gallery packs, and packs again beside the
//: Connections column, over the frames after a draw, and a scroll aimed before that lands where the card was.
function whenRowStill(id, then, last = null, still = 0, left = 45) {
  requestAnimationFrame(() => {
    const card = noteRowFor(id);
    const at = card ? card.offsetTop : null;
    const held = at === last ? still + 1 : 0;
    if (!card || held >= 5 || !left) return then(card);
    whenRowStill(id, then, at, held, left - 1);
  });
}

//: **A list that stands is not drawn again for one note** (L-general-3602): the same notes in the same order as when it was
//: last drawn, so only the opened row is (and the one before it, when it had its words marked). Drawing the list
//: again was a 235 ms task of a press on a Library card at 4x CPU. False when the list has to be drawn.
flashEntry.inPlace = (id, before) => {
  const list = $("entry-list");
  const { win, items } = noteWindow;
  if (!win || !window.entryItem || before.stale || noteWindow.list !== list || noteWindow.mode !== notesViewMode) return false;
  if (before.words || noteSearch || before.of !== noteListScope() || appState.get("note") !== null) return false;
  const now = paginateNotesForDisplay(orderedNotesForCurrentView());
  if (now.length !== items.length || now.some(([entry, depth], i) => entry !== items[i][0] || depth !== items[i][1])) return false;
  if (list.querySelector(':scope > li [aria-haspopup="menu"][aria-expanded="true"]')) return false; //: `renderEntries` waits for it
  if (before.marked?.terms?.length && before.marked.id !== id) win.again(before.marked.id);
  if (!win.again(id)) return false;
  delete list.dataset.stale; //: written by the sidebar, which is owed on its own (`renderSidebar`: the tab is not up yet)
  ensureCardCounts(list, _entriesLoadGeneration);
  return true;
};

async function flashEntry(id, { terms = [], from = 0, search = "" } = {}) {
  lastOpenedEntryId = id;
  //: A link followed while searching, and the Back that returns (`search`,
  //: navigation.js), keep the search when the note is one of its results.
  const searched = noteSearch;
  const before = { of: noteListScope(), words: searched, marked: noteEngine.opened, stale: $("entry-list").dataset.stale };
  //: Cleared with the filter below, so the finder hands its words over: that note's card marks them.
  noteEngine.opened = { id, terms };
  switchTab("notes");
  // The Notes tab is split into sub-tabs, and the note list lives in "browse".
  // Without this the card is found and scrolled to while its whole section is
  // display:none: so jumping to a note from a search result, the graph, or a
  // wiki link silently did nothing (user-reported).
  showNotesSection("browse");
  //: A note has an address (`#/notes/12`, router.js): a closer look at the
  //: list, so it refines the Notes entry rather than adding a step, and its
  //: opening words are what the window title says.
  //: A link followed from one note to another (`from`) is a step, so Back returns to the first.
  let opened;
  const path = from && from !== id ? [from, id] : [id];
  for (const at of path) {
    opened = allEntries.find((e) => e.id === at);
    recordTabVisit("notes", `note:${at}`, opened ? noteLabel(opened, 60) : "", { refine: at === path[0] });
  }
  activeCategory = null;
  // A draft target needs the Drafts filter ON now that drafts are excluded
  // from every other view (user-reported): otherwise jumping to one from
  // Library's "Open" button would find nothing.
  draftsOnly = Boolean(opened?.is_draft);
  // Same reason as the line above and the search reset below: a note that is
  // not pinned is filtered out of Favourites, so jumping to one while that
  // filter is on would scroll to nothing.
  favouritesOnly = false;
  // Clear any active filter too: a note that doesn't match the current search
  // is filtered out of the list, so there'd be nothing to scroll to.
  if (search) noteSearch = search;
  const target = allEntries.find((e) => e.id === id);
  if (!((from || search) && target && (noteSemanticLoaded() || matchesSearch(target)))) noteSearch = "";
  const searchBox = $("note-search");
  if (searchBox) searchBox.value = noteSearch;
  //: Both ends of the link keep their words: Back to the note left behind, and Forward again, find them.
  const [left, here] = [tabHistory.stack[tabHistory.index - 1], tabHistory.stack[tabHistory.index]];
  if (from && searched && left?.section === `note:${from}`) left.search = searched;
  if (from && noteSearch && here?.section === `note:${id}`) here.search = noteSearch;
  // The reset above fixes the view, so `resolveNotePage` can name the target's page.
  const targetPage = resolveNotePage(id);
  if (targetPage) notesCurrentPage = targetPage;
  //: Opening is the whole note, not a clipped row (blind test 2026-10-31).
  expandedRows.add(id);
  renderSidebar();
  noteEngine.jumpId = id; // paint through the target: later rows only exist after a scroll
  //: Awaited: before entry-card.js is in the draw waits for it, and the target must still be
  //: the one painted through when it comes (a deep link `#/notes/12` on a fresh load).
  //: It stays the target until it is scrolled to: the window folds a built row far from the screen, and the flash,
  //: the edge and the focus then went to its empty shell.
  const arrived = () => { if (noteEngine.jumpId === id) noteEngine.jumpId = null; };
  try {
    if (!flashEntry.inPlace(id, before) && (await renderEntries()) === false) return arrived();
  } catch (error) {
    arrived();
    throw error;
  }
  //: The column first: opened by its timer it narrowed the list under a card already scrolled to (L-general-2951).
  renderNotesRail();
  whenRowStill(id, async (card) => {
    arrived();
    if (!card) {
      //: In the bin, not gone: its read-only page offers Restore (a reminder's or a link's "Open its note" said "No such note.").
      const binned = await apiJson(`/entries/${id}?deleted=true`, { silent: true }).then((e) => Boolean(e.deleted_at)).catch(() => false);
      if (binned) return ensureModule("libraryList").then(() => openBinnedNote(id));
      //: Not a note after all (audit 1031 N48): the address goes back to the list rather than naming a dead id, and the last "Showing note" line leaves the live region.
      recordTabVisit("notes", "browse", "", { refine: true });
      announce("");
      return toast("No such note.");
    }
    //: A long way is a jump, not a glide: the Notes list is windowed
    //: (notes-list.js), and every row built on the way draws at its own
    //: height, so a smooth scroll aimed at the card's first place ended
    //: thousands of pixels short on a phone. Then it is centred again once
    //: the rows round it are built.
    const reduced = reducedMotionWanted();
    const far = Math.abs(card.getBoundingClientRect().top) > 2 * window.innerHeight;
    card.scrollIntoView({ behavior: reduced || far ? "auto" : "smooth", block: "center" });
    if (reduced || far) whenRowStill(id, (row) => row?.scrollIntoView({ block: "center" }));
    // Restart the animation even when the same note is jumped to twice in a
    // row: without the reflow the class is already there and nothing replays.
    card.classList.remove("flash");
    void card.offsetWidth;
    card.classList.add("flash");
    //: The flash fades in 2.7s; this edge stays (L-graph-1813) until the next jump or a redraw of the list.
    card.closest?.(".entry-list")?.querySelectorAll("li.is-opened").forEach((row) => row.classList.remove("is-opened"));
    card.classList.add("is-opened");
    //: Focus lands on the note as a click leaves it (it was left on <body>), so
    //: the arrows, Enter and the Connections column read from it at once.
    //: Not with its editor open (a new meeting): the words are being typed there.
    if (!card.classList.contains("is-editing")) card.focus({ preventScroll: true });
    // Announce it too: a colour change alone tells a screen-reader user
    // nothing about where they've just been sent.
    // Just the note's own text: card.textContent would drag in the category
    // chip, every tag, and the confidence badge.
    const body = card.querySelector(".entry-content")?.textContent || "";
    announce(`Showing note: ${body.trim().slice(0, 80)}`);
    clearTimeout(flashEntry.timer);
    flashEntry.timer = setTimeout(() => card.classList.remove("flash"), 2700);
    //: Every way to a note comes here (search, a link, the palette, the
    //: Library, the timeline, the graph, chat): the companion reads along
    //: with a long one, or covers its eyes for a private one (avatars.js).
    nameMarkBuddyNoteOpened(id);
  });
}

// ROADMAP.md Tier 2 §13: changeRow's View button only ever reached notes and
// documents: reminders and categories had no navigation target at all, on
// top of having no backend id/name resolver. Same shape as flashEntry above.
//: **A source opens its note at the quoted line** (CHAT_PLAN 8 row 7): the
//: card in the list, flashed as before, with the cited span marked. `from`
//: is the passage, or the clicked card whose answer's marks know it; the
//: marking is in reveal-targets.js, out of the boot (the reveal bundle).
function openNoteAtPassage(id, from) {
  flashEntry(id);
  ensureModule("reveal").then(() => markNotePassage(id, from));
}

async function flashReminder(id, keepFilter = false) {
  switchTab("reminders");
  loadReminders.view?.("list");
  // The change that brought us here (setting or completing a reminder) may
  // not match whatever filter was last active, "open" is the default, and
  // completing one is exactly the case where it would just have vanished.
  // (`keepFilter`: the month beside the list names a row it can see is there.)
  if (!keepFilter) reminderFilter = "all";
  for (const b of $("reminder-filter").querySelectorAll("button")) {
    setActiveChoice(b, b.dataset.filter === reminderFilter);
  }
  await loadReminders();
  //: **The row is waited for, not assumed** (L-ui-modernisation-429, 425): a calendar click drew no mark
  //: when the list was still being replaced by a load the click had superseded, and the row was
  //: looked for once, in one frame. A few frames cover it; a reminder that is not in the list (a done
  //: one past the first page) is said, not silently skipped. The row then takes focus, so the
  //: person's place is the reminder rather than the page's body.
  let item = null;
  for (let tries = 0; tries < 12 && !item; tries++) {
    await new Promise((resolve) => requestAnimationFrame(resolve));
    item = document.querySelector(`#reminder-groups li[data-id="${id}"]`);
  }
  if (!item) return toast("That reminder is not in the list. Show more completed to find it.", "info");
  const reduced = reducedMotionWanted();
  item.scrollIntoView({ behavior: reduced ? "auto" : "smooth", block: "center" });
  item.classList.remove("flash");
  void item.offsetWidth;
  item.classList.add("flash");
  item.tabIndex = -1;
  item.focus({ preventScroll: true });
  announce(`Showing reminder: ${(item.textContent || "").trim().slice(0, 80)}`);
  clearTimeout(flashReminder.timer);
  flashReminder.timer = setTimeout(() => item.classList.remove("flash"), 2700);
}

//: **One reminder, goal, saved link or contact, opened as itself** (owner,
//: 2026-12-22): what its link, its record card and Find anything all do, by way
//: of `routeHashFor.openOne` (router.js, whose gzip cap is why it is out here).
//: Each goes to the item's own list first, so the address moves on and the same
//: link works a second time.
flashReminder.one = async (kind, key) => {
  const id = Number(key);
  if (kind === "reminder") return flashReminder(id);
  if (kind === "contact") {
    await openHistoryEntry({ tab: "library", section: "library-view-contacts" });
    return openContact(id);
  }
  const goal = kind === "goal";
  await openHistoryEntry(goal ? { tab: "notes", section: "goals" } : { tab: "library", section: "library-view-links" });
  const selector = goal ? `#goals-list [data-goal="${id}"]` : `#bookmark-list [data-bookmark-id="${id}"]`;
  let card = null;
  for (let tries = 0; tries < 30 && !card; tries++) {
    await new Promise((resolve) => setTimeout(resolve, 100));
    card = document.querySelector(selector);
  }
  if (!card) return toast(goal ? "That goal is not in this list. It may be under Done." : "That link is not in this list. Clear its search to find it.", "info");
  card.scrollIntoView({ block: "center" });
  card.classList.remove("flash");
  void card.offsetWidth;
  card.classList.add("flash", "flash-target");
};

// Categories have no single note to scroll to, "View" means "show me what's
// in it", the same job the sidebar's own category filter already does.
function flashCategory(name) {
  switchTab("notes");
  showNotesSection("browse");
  activeCategory = name;
  draftsOnly = false;
  noteSearch = "";
  const searchBox = $("note-search");
  if (searchBox) searchBox.value = "";
  renderSidebar();
  renderEntries();
}

function evidenceSwitchReset() {
  evidenceSwitchLoad = null;
  evidenceChecksKnown = null;
}

//: **What the Ask tab draws under an answer** (CHAT_PLAN Phase 3, decision 8:
//: "Ask = Chat in single-turn mode"). Three components, none of them written
//: for this surface: `renderRelatedElsewhere`, `chatSourcesPanel` and the
//: next-question strip are the Chat tab's, called here with the same object.
//:
//: Each gets its own container, which is the fix for a bug this restructuring
//: found: related items and grounding chips were both written into
//: `#ai-answer-grounding`, and `renderAnswerGrounding` opens with
//: `replaceChildren()`. The `related` event arrives before `grounding` on
//: every stream that has both, so "Elsewhere in your notebook" was built and
//: then deleted a moment later, on every answer, invisibly.
function clearAskAnswerFoot() {
  $("ask-answer-foot")?.classList.add("hidden");
  //: The last answer's "Only 2 of 6 sentences" notice goes with the rest of
  //: its foot. It sits beside the answer box, not in it, so emptying the box
  //: left it above the next question's thinking until that answer finished
  //: (the owner, INBOX 593: "the warning message appeared before the ai had
  //: even finished thinking").
  $("ai-answer")?.parentElement?.querySelector(":scope > .answer-support")?.remove();
  for (const id of ["ask-pre", "ask-notes", "ask-chart", "ask-answer-related"]) $(id)?.replaceChildren();
  $("ask-chart")?.classList.add("hidden");
  $("ask-answer-sources")?.replaceChildren();
  $("ask-why")?.replaceChildren();
  $("ask-why")?.classList.add("hidden");
  const strip = $("ask-followups");
  if (strip) {
    strip.replaceChildren();
    strip.classList.add("hidden");
  }
}

function stopAnswer() {
  if (askController) askController.abort();
}

function newChat() {
  stopAnswer();
  try { sessionStorage.removeItem("ask-open-question"); } catch {} // a reload keeps it new (`askReloadAnswer`)
  conversation = [];
  askTrail = [];
  askTrailPending = null;
  renderAskTrail();
  lastQuestion = "";
  clearAskAnswerFoot();
  $("chat-results").classList.add("hidden");
  $("ask-idle")?.classList.remove("hidden");
  if (document.activeElement === $("new-chat-btn")) $("question").focus(); // it hides under the keyboard
  $("new-chat-btn").classList.add("hidden");
  $("ask-status").textContent = "";
  $("question").value = "";
  const box = $("question");
  if (box.dataset.idlePlaceholder) box.placeholder = box.dataset.idlePlaceholder;
  loadSuggestions();
}

function retryAnswer() {
  if (lastQuestion) askQuestion(lastQuestion);
}

async function copyAnswer() {
  if (await copyToClipboard($("ai-answer").textContent, $("copy-btn"))) toast("Answer copied.");
}

async function loadSuggestions() {
  const box = document.getElementById("suggested-questions");
  // Only meaningful before the first answer of a conversation.
  if (!box || !document.getElementById("chat-results").classList.contains("hidden")) return;
  const picks = await apiJson("/chat/suggestions").catch(() => []);
  box.replaceChildren();
  box.classList.toggle("hidden", picks.length === 0);
  if (picks.length === 0) return;
  const label = document.createElement("span");
  label.className = "muted";
  label.textContent = "Try asking:";
  box.appendChild(label);
  for (const question of picks) {
    const chipEl = chip(question, "", () => askQuestion(question));
    box.appendChild(chipEl);
  }
}

async function loadAskHistoryBadge(cacheMs = 0) {
  const badge = document.getElementById("ask-history-badge");
  if (!badge) return;
  //: `cacheMs` at boot only, to share Get started's read (L-general-516: asked twice); a re-read after an answer asks.
  const stats = await apiJson("/ask-history/stats", { cacheMs }).catch(() => null);
  if (stats) askBadgeTotal = stats.total || 0;
  if (!stats || !stats.total) {
    badge.classList.add("hidden");
    return;
  }
  //: The first answer ticks Get started's third step even when the person
  //: left for the dashboard before it finished (E2E first-run, 2026-10-27).
  if (stats.total === 1) renderFirstStepsLazy();
  badge.textContent = stats.total > 99 ? "99+" : String(stats.total);
  badge.classList.remove("hidden");
}
