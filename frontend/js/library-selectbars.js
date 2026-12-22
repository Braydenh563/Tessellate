// library-selectbars.js: the multi-select bars for boards, links and contents, and the boards' bulk verbs, out of library.js (L-world-class-914 size cap).
// Classic script, loaded right after library.js, so top-level order is unchanged.

// The Library's own sub-tab switcher, plus the Documents/Media sub-tabs'
// refresh, search and upload controls, moved here from whiteboard.js's
// DOMContentLoaded listener (see this file's header). Still wrapped in its
// own DOMContentLoaded, matching where it came from; every other file in
// this split registers its top-level listeners as bare statements instead
// (safe because every <script> here loads after body content), but there
// was no reason to change that shape while moving it.
onDomReady(() => onSurface("library", () => {
  const librarySubtabs = document.getElementById("library-subtabs");
  //: Skills and Bookmarks keep a minute, until anything is written (L-general-506: 4 requests and +507 listeners, 1 and +709, a visit).
  const LIBRARY_SECTION_FRESH_MS = 5000, LIBRARY_SECTION_KEEP = { "library-view-skills": 60_000, "library-view-links": 60_000 };
  const librarySectionShownAt = {};
  document.addEventListener("notebook-written", () => { for (const id in librarySectionShownAt) delete librarySectionShownAt[id]; });
  if (librarySubtabs) {
    const buttons = librarySubtabs.querySelectorAll("button");
    // "library-view-documents" is the *All* view, it kept its id when it was
    // renamed, because the id is referenced from several places and a rename
    // buys nothing. "library-view-docs" is the new documents-only section.
    // "library-view-drafts" is gone: drafts became a chip in the All view's
    // filter row (see LIBRARY_KINDS in app.js and _drafts() in
    // routes_library.py).
    const sections = [
      "library-view-documents", "library-view-docs", "library-view-skills",
      "library-view-whiteboard", "library-view-media", "library-view-links",
      "library-view-contents", "library-view-recordings", "library-view-contacts",
    ];

    buttons.forEach(btn => {
      btn.addEventListener("click", () => {
        buttons.forEach(b => {
          b.classList.remove("active");
          b.setAttribute("aria-selected", "false");
        });
        btn.classList.add("active");
        btn.setAttribute("aria-selected", "true");

        const targetId = btn.getAttribute("data-target");
        // Same {tab, section} shape showNotesSection already records, 
        // ROADMAP.md §88.1 item 7 / live-list item 13: Library's own
        // sub-tabs were the one gap in "back/forward handles sub-tabs too"
        // that was already scoped and located, not newly discovered here.
        //: Images and Files are one view in two kinds: the kind is part of
        //: the step, or Back to Files opened Images (the first button with
        //: that target) and the address could not tell the two apart.
        const kind = btn.dataset.mediaKind;
        if (typeof recordTabVisit === "function") recordTabVisit("library", kind ? `${targetId}:${kind}` : targetId);
        sections.forEach(id => {
          const el = document.getElementById(id);
          if (el) {
            if (id === targetId) {
              el.classList.remove("hidden");
            } else {
              el.classList.add("hidden");
            }
          }
        });

        //: **A sub-tab shown a moment ago is not fetched again** (the owner: "it can be a bit glitchy and
        //: flashy switching somewhat fast through the library subtabs"): every press re-fetched and rebuilt
        //: its section, and presses faster than a fetch stacked two rebuilds. Within a few seconds the
        //: section is shown as it was; after that, or from any path that changes its data, it renders.
        const now = Date.now();
        const fresh = now - (librarySectionShownAt[targetId] || 0) < (LIBRARY_SECTION_KEEP[targetId] || LIBRARY_SECTION_FRESH_MS);
        //: The minute-long keeps do not slide, so a list visited often is still asked within a minute.
        if (!fresh || !LIBRARY_SECTION_KEEP[targetId]) librarySectionShownAt[targetId] = now;
        if (targetId === "library-view-media") {
          setLibraryMediaKind(btn.dataset.mediaKind);
          //: Images and Files share one grid: with the cache in hand the new
          //: kind is drawn in this same frame and the fetch only redraws when
          //: the answer differs, so the other kind's tiles (or placeholders)
          //: never show under this heading (INBOX 852).
          if (libraryImagesLoaded) {
            filterLibraryImagesGallery();
            renderLibraryImagesGallery({ ifUnchanged: "skip" });
          } else {
            renderLibraryImagesGallery();
          }
          startLibraryImagesPoll();
        } else if (fresh) {
          stopLibraryImagesPoll();
        } else {
          stopLibraryImagesPoll();
          if (targetId === "library-view-whiteboard") {
            // Lands on the boards gallery, not straight onto a canvas, one
            // door onto the whiteboard, asked for directly, replacing the
            // old always-opens-the-last-board behaviour.
            //: Placeholders before the boards' own bundle (about 900 KB)
            //: arrives: until then the sub-tab was blank (qa-1005). Drawn
            //: every time, not behind a probe for the bundle: the gallery
            //: replaces them with its own on its first paint either way.
            showSkeletons($("library-boards-grid"), 4);
            //: The list and the miniature drawer are asked for now, beside the
            //: bundle, not after it: the gallery's own fetch used to leave only
            //: once every board file had run, and the drawer once the list was
            //: back (INBOX 1772). `renderLibraryBoardsGallery` takes this once.
            window.libraryBoardsPrefetch = {
              at: Date.now(),
              list: apiPagedList("/whiteboard/boards", 200, { silent: true }).catch(() => null),
            };
            ensureModule("mapPreview");
            //: The cards are drawn by the small gallery file, not by the board code, so they
            //: do not wait for 2.3 MB to be fetched and run (INBOX 1772); `show` says the rest.
            ensureModule("boardsGallery").then((ok) => ok ? renderLibraryBoardsGallery.show() : lazyLoadFailed());
          } else if (targetId === "library-view-docs") {
            renderLibraryDocuments();
          } else if (targetId === "library-view-skills") {
            // Here rather than in a `switchTab` wrapper: these are two
            // network-backed renders and they belong to *this* sub-tab, not
            // to every visit to the Library.
            renderSkillsDashboard();
            renderSkillLogs();
          } else if (targetId === "library-view-links") {
            renderBookmarks();
          } else if (targetId === "library-view-contents") {
            renderContents();
          } else if (targetId === "library-view-recordings") {
            //: The list's shape is on screen with the bar (L-chat-723): the request and the lazy module come after it,
            //: and `renderRecordings` swaps the skeleton for the rows or the empty card.
            showSkeletons($("recordings-list"), 3, "li");
            ensureModule("meetings").then(() => renderRecordings());
          }
        }
      });
    });
  }
  $("library-images-refresh")?.addEventListener("click", () => renderLibraryImagesGallery());
  $("library-media-bulk-delete")?.addEventListener("click", bulkDeleteLibraryMedia);
  $("library-media-clear-selection")?.addEventListener("click", clearLibraryMediaSelection);
  //: Debounced like the Library's own search: every keystroke rebuilt every
  //: card (INBOX 424, measured 498ms over seven keys at 4x throttle), so a
  //: word typed at speed now rebuilds once, when the typing pauses.
  let libraryImagesSearchTimer = null;
  $("library-images-search")?.addEventListener("input", () => {
    clearTimeout(libraryImagesSearchTimer);
    libraryImagesSearchTimer = setTimeout(filterLibraryImagesGallery, 150);
  });
  $("library-docs-refresh")?.addEventListener("click", renderLibraryDocuments);
  $("library-docs-new")?.addEventListener("click", () => libraryNewDocument());
  //: **Import a file as a document** (BACKLOG section 99, "an upload documents
  //: option in the documents tab in the library"). `POST /documents/import`
  //: extracts a Word file, PDF, spreadsheet, Markdown or code file to text
  //: and stores it as an ordinary Document, so it opens in the same editor as
  //: one written here; the original bytes are not kept, which the route's own
  //: docstring explains. The menu closes first so the file picker is not
  //: opening over an open menu.
  $("library-docs-import")?.addEventListener("click", () => {
    const menu = $("library-docs-more-menu");
    if (menu) menu.open = false;
    $("library-docs-import-input")?.click();
  });
  $("library-docs-import-input")?.addEventListener("change", (event) =>
    importLibraryDocuments([...event.target.files]).finally(() => {
      event.target.value = "";
    })
  );
  //: A search is a request (`GET /documents?q=`: title and content, server-side), so it waits for the shared pause: 25 keys were 25 requests (L-general-512).
  $("library-docs-search")?.addEventListener("input", debounced(() => {
    libraryDocsCurrentPage = 1; // a new search can move a document off whatever page it was on
    renderLibraryDocuments();
  }));
  const docsPageSizeSelect = $("library-docs-page-size");
  if (docsPageSizeSelect) {
    docsPageSizeSelect.value = libraryDocsPageSize;
    docsPageSizeSelect.addEventListener("change", (e) => {
      libraryDocsPageSize = e.target.value;
      prefs.set("library-docs-page-size", libraryDocsPageSize);
      libraryDocsCurrentPage = 1;
      renderLibraryDocuments();
    });
  }
  $("library-docs-page-prev")?.addEventListener("click", () => {
    if (libraryDocsCurrentPage <= 1) return;
    libraryDocsCurrentPage -= 1;
    renderLibraryDocuments();
  });
  $("library-docs-page-next")?.addEventListener("click", () => {
    libraryDocsCurrentPage += 1; // clamped back down inside renderLibraryDocuments if this overshoots
    renderLibraryDocuments();
  });
  const libraryPageSizeSelect = $("library-page-size");
  if (libraryPageSizeSelect) {
    libraryPageSizeSelect.value = libraryPageSize;
    libraryPageSizeSelect.addEventListener("change", (e) => {
      libraryPageSize = e.target.value;
      prefs.set("library-page-size", libraryPageSize);
      libraryCurrentPage = 1;
      renderLibrary();
    });
  }
  $("library-page-prev")?.addEventListener("click", () => {
    if (libraryCurrentPage <= 1) return;
    libraryCurrentPage -= 1;
    renderLibrary();
  });
  $("library-page-next")?.addEventListener("click", () => {
    libraryCurrentPage += 1; // clamped back down inside renderLibrary if this overshoots
    renderLibrary();
  });
  $("library-images-upload")?.addEventListener("click", () => $("library-images-upload-input").click());
  $("library-images-upload-input")?.addEventListener("change", async (event) => {
    const input = event.target;
    const files = [...input.files];
    input.value = ""; // so picking the same file twice still fires "change"
    if (!files.length) return;
    let uploaded = 0;
    //: A file is taken on either tab and listed on its own one, so the toast says where it went.
    let elsewhere = 0;
    const other = libraryMediaKind === "files" ? "Images" : "Files";
    for (const file of files) {
      const form = new FormData();
      form.append("file", file);
      // Asked for directly: OCR/captioning/vision-OCR must not run on a
      // staged upload that never gets saved into a note, document or sent
      // chat message: but the Library's own "Upload images" button has no
      // separate staging step at all, so this upload IS the commit
      // (routes_files.py's upload_media, and core/media_process.py's own
      // docstring, name this exact case).
      form.append("direct", "true");
      try {
        //: `api.upload` (F5): a FormData body keeps the browser's multipart
        //: type, and the request carries `X-Workspace-ID`, which is not
        //: decoration: a new row takes its space from it, and this upload,
        //: hand-rolled without it, once landed in "default" rather than the
        //: space being worked in. A refusal throws the server's sentence.
        const made = await (await api.upload("/media/upload", form)).json().catch(() => null);
        pushUploadUndo(`Uploaded “${file.name}”`, "/media", made, renderLibraryImagesGallery);
        uploaded++;
        if ((file.type.startsWith("image/") || isImageUrl(file.name)) === (libraryMediaKind === "files")) elsewhere++;
      } catch (error) {
        toast(`${file.name}: ${error.message}`, true);
      }
    }
    if (uploaded > 0) {
      const said = uploaded === 1 ? "Uploaded." : `Uploaded ${uploaded} files.`;
      const where = uploaded === 1 ? "It is" : elsewhere === uploaded ? "They are" : `${elsewhere} ${elsewhere === 1 ? "is" : "are"}`;
      if (!elsewhere) toast(said);
      else toast(`${said} ${where} under ${other}.`, false, { action: ["Open", () => $(`library-subtab-${other.toLowerCase()}`).click()] });
      renderLibraryImagesGallery();
    }
  });
  $("bookmark-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const urlInput = $("bookmark-url-input");
    const titleInput = $("bookmark-title-input");
    const groupInput = $("bookmark-group-input");
    const tagsInput = $("bookmark-tags-input");
    const url = urlInput.value.trim();
    if (!url) return;
    try {
      const created = await apiJson("/bookmarks", {
        method: "POST",
        body: JSON.stringify({
          //: The person's own Save: the server may fetch the icon (with the web on); API saves do not.
          fetch: true,
          url,
          title: titleInput.value.trim(),
          group_name: groupInput.value.trim(),
          tags: (tagsInput?.value || "").split(","),
          note: ($("bookmark-note-input")?.value || "").trim(),
        }),
      });
      urlInput.value = "";
      titleInput.value = "";
      groupInput.value = "";
      if (tagsInput) tagsInput.value = "";
      if ($("bookmark-note-input")) $("bookmark-note-input").value = "";
      urlInput.focus();
      if (!created.duplicate_of && created.id != null) {
        let liveId = created.id;
        const body = { url, title: created.title || "", group_name: created.group_name || "", tags: created.tags || [], note: created.note || "" };
        pushUndo(
          `Added the bookmark “${clipText(created.title || url, 40)}”`,
          async () => {
            await apiJson(`/bookmarks/${liveId}`, { method: "DELETE" });
            await renderBookmarks();
          },
          async () => {
            const again = await apiJson("/bookmarks", { method: "POST", body: JSON.stringify(body) });
            liveId = again.id ?? liveId;
            await renderBookmarks();
          }
        );
      }
      if (created.duplicate_of) {
        toast(voiceLine("done", `Saved: you already had this bookmark (${created.title || created.url})`));
      }
      renderBookmarks();
      LinkShelf.afterSave();
    } catch (error) {
      toast(error.message, true);
    }
  });
  //: The add form folds away again the way a popover does: Escape from any
  //: of its fields, or Done, and the focus goes back to the button that
  //: opened it rather than to the top of the page.
  const foldBookmarkForm = () => {
    $("bookmark-form")?.classList.add("hidden");
    $("bookmark-add")?.focus();
  };
  $("bookmark-form-done")?.addEventListener("click", foldBookmarkForm);
  $("bookmark-form")?.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    event.preventDefault();
    event.stopPropagation();
    foldBookmarkForm();
  });
  keepLibraryScroll();
  //: The empty state's own Create: the dock's button, pressed, so the two can
  //: never offer different things (`updateLibraryCreateButton` decides what
  //: that is per kind).
  $("library-empty-create")?.addEventListener("click", () => $("library-new-doc")?.click());
  $("library-empty-clear")?.addEventListener("click", () => {
    const search = $("library-search");
    if (!search) return;
    search.value = "";
    search.dispatchEvent(new Event("input", { bubbles: true }));
    search.focus();
  });
  //: Typing filters in memory, so a debounce is only for the repaint of a
  //: long list: 30 rows is free, 900 is not.
  let bookmarkSearchTimer = null;
  $("bookmark-search")?.addEventListener("input", () => {
    clearTimeout(bookmarkSearchTimer);
    bookmarkSearchTimer = setTimeout(filterBookmarks, 120);
  });
  $("bookmark-no-match-clear")?.addEventListener("click", () => {
    const search = $("bookmark-search");
    if (search) search.value = "";
    bookmarkScope.group = null;
    bookmarkScope.tag = null;
    bookmarkScope.dupes = false;
    bookmarkStateFilter = "all";
    renderBookmarkGroupChips();
    filterBookmarks();
    search?.focus();
  });
  $("bookmark-group-new")?.addEventListener("click", () => LinkShelf.newFolder());
  $("bookmark-group-manage")?.addEventListener("click", () => manageBookmarkGroups());
  $("bookmark-import")?.addEventListener("click", () => $("bookmark-import-file")?.click());
  $("bookmark-import-file")?.addEventListener("change", (event) => {
    const input = event.target;
    renderBookmarks.file.load(input.files?.[0]).finally(() => { input.value = ""; });
  });
  $("bookmark-export")?.addEventListener("click", () => renderBookmarks.file.save());
  $("contents-refresh")?.addEventListener("click", () => renderContents());
  const contentsGroup = $("contents-group");
  if (contentsGroup) {
    contentsGroup.value = contentsMode;
    contentsGroup.addEventListener("change", () => {
      contentsMode = CONTENTS_GROUPS.includes(contentsGroup.value) ? contentsGroup.value : "category";
      try {
        prefs.set(CONTENTS_GROUP_KEY, contentsMode);
      } catch {
        // A blocked storage only forgets the choice.
      }
      renderContents();
    });
  }
  //: Debounced like every other search box in this file: the index rebuilds
  //: from `allEntries` in memory, but a 400-note rebuild on each keystroke is
  //: still work the typist can feel.
  let contentsFilterTimer = null;
  $("contents-filter")?.addEventListener("input", () => {
    clearTimeout(contentsFilterTimer);
    contentsFilterTimer = setTimeout(renderContents, 150);
  });
}));

// --- Multi-select for Boards, Links and Contents (asked for directly: "in
// many of the library subtabs… there is no way to multi select") ----------
//
// The Documents and Files/Images sub-tabs already had this, a tick per
// item, a count, a bulk Delete, because it shipped with them, bar and all,
// in index.html. These three sub-tabs did not, so the bar itself (same
// markup, same `.library-contextbar` class those two already use) is built
// here at runtime instead of pasting three more near-identical copies into
// index.html.
//
// One shared count/visibility sync, reused by all three selections below, 
// syncLibraryMediaSelectbar/syncLibraryDocsSelectbar above are this same
// six-line shape typed out twice already; a third and fourth copy is what
// this generalises instead of repeating again.
function syncSelectbarCount(idPrefix, n) {
  const bar = document.getElementById(`${idPrefix}-selectbar`);
  const count = document.getElementById(`${idPrefix}-selected-count`);
  if (!bar || !count) return;
  bar.classList.toggle("hidden", n === 0);
  count.textContent = `${n} selected`;
  document.getElementById(`${idPrefix}-grid`)?.classList.toggle("is-choosing", n > 0);
}

//: Builds one `.library-contextbar`, the same element `#library-docs-selectbar`
//: and `#library-media-selectbar` already are in index.html, so a sub-tab
//: that never had one gets the identical bar rather than a fourth visual
//: treatment for "items are selected".
//: **One "Select all" for every Library selection bar** (owner: "no select
//: all option??"). A bar names the list it governs (`data-select-all-for`),
//: and the button works through that list's own tick boxes, dispatching the
//: `change` each tick already listens for, so every list's own selection set
//: and count stay the single source of truth and no list needs its own
//: select-all code. It toggles: when everything shown is ticked it reads
//: "Select none". Only what is rendered is ticked, which on a paged list is
//: this page, the same thing a person can see and check before a delete.
const SELECT_ALL_TICKS = "input.doc-list-tick, input.library-card-tick, input.library-tile-tick";

function shownTicksIn(list) {
  return [...list.querySelectorAll(SELECT_ALL_TICKS)].filter((t) => t.getClientRects().length);
}

function syncSelectAllLabels() {
  for (const button of document.querySelectorAll("button[data-select-all-for]")) {
    const list = document.getElementById(button.dataset.selectAllFor);
    const ticks = list ? shownTicksIn(list) : [];
    const all = ticks.length > 0 && ticks.every((t) => t.checked);
    setLabel(button, all ? "ph:x-square Select none" : "ph:checks Select all");
  }
}

document.addEventListener("click", (event) => {
  const button = event.target.closest?.("button[data-select-all-for]");
  if (!button) return;
  const list = document.getElementById(button.dataset.selectAllFor);
  if (!list) return;
  const ticks = shownTicksIn(list);
  const want = ticks.some((t) => !t.checked);
  for (const tick of ticks) {
    if (tick.checked === want) continue;
    tick.checked = want;
    tick.dispatchEvent(new Event("change"));
  }
  syncSelectAllLabels();
});
document.addEventListener("change", (event) => {
  if (event.target.matches?.(SELECT_ALL_TICKS)) syncSelectAllLabels();
});

function createLibrarySelectbar(idPrefix, ariaLabel, listId = null) {
  const bar = document.createElement("div");
  bar.id = `${idPrefix}-selectbar`;
  //: `selectbar` is the recipe's sticky half (DESIGN.md, "A bar of actions
  //: for the things you have selected"): every bar that appears with a
  //: selection stays at the top of its scroller while the selection lasts.
  bar.className = "library-contextbar selectbar hidden";
  bar.setAttribute("role", "group");
  bar.setAttribute("aria-label", ariaLabel);
  const count = document.createElement("span");
  count.id = `${idPrefix}-selected-count`;
  count.className = "library-selected-count";
  const selAll = document.createElement("button");
  selAll.className = "ghost small";
  selAll.type = "button";
  selAll.title = "Tick everything shown, or untick it all";
  if (listId) selAll.dataset.selectAllFor = listId;
  setLabel(selAll, "ph:checks Select all");
  const end = document.createElement("span");
  end.className = "library-contextbar-end";
  const del = document.createElement("button");
  del.id = `${idPrefix}-bulk-delete`;
  del.className = "ghost small";
  del.type = "button";
  setLabel(del, "ph:trash Delete");
  const clear = document.createElement("button");
  clear.id = `${idPrefix}-clear-selection`;
  clear.className = "ghost small";
  clear.type = "button";
  clear.textContent = "Done";
  end.append(del, clear);
  bar.append(count, selAll, end);
  return bar;
}

// --- Boards & maps: the one sub-tab of the three whose gallery is built by
// whiteboard.js (renderLibraryBoardsGallery), which this file does not own
// and does not edit. Its cards carry no id in the DOM, nothing needed one
// until now: so the tick is grafted on from here via a MutationObserver on
// the grid whiteboard.js already tears down and rebuilds on every render,
// rather than by changing what that function builds. -----------------------

//: Keyed by board id (never `null`, the default scratch board is not a real
//: Entry and cannot be deleted; see attachBoardTick).
const libraryBoardsSelection = new Map();

//: Each card carries the board it was drawn from (`card.wbBoard`, set by
//: `renderLibraryBoardsGallery`), so a tick is its card's board and nothing
//: is fetched. It used to fetch the whole list again on every render and
//: match by position: the second of two identical requests per visit
//: (INBOX 496, "it takes a while to load the boards and maps").
function syncLibraryBoardsTicks() {
  const grid = document.getElementById("library-boards-grid");
  if (!grid) return;
  const cards = [...grid.querySelectorAll(".library-board-card")].filter((card) => card.wbBoard);
  // A board ticked in an earlier render that is no longer drawn (deleted from
  // its own ⋯ menu, or from elsewhere) does not go on counting toward the bar.
  const liveIds = new Set(cards.map((card) => card.wbBoard.id).filter((id) => id !== null));
  for (const id of [...libraryBoardsSelection.keys()]) {
    if (!liveIds.has(id)) libraryBoardsSelection.delete(id);
  }
  for (const card of cards) attachBoardTick(card, card.wbBoard);
  syncSelectbarCount("library-boards", libraryBoardsSelection.size);
}

function attachBoardTick(card, board) {
  const top = card.querySelector(".library-card-top");
  if (!top) return;
  const existing = top.querySelector(".library-card-tick");
  // The default board (id === null) isn't a note and can't be renamed or
  // deleted: renderLibraryBoardsGallery's own comment says so, right where
  // it skips giving it a ⋯ menu at all. No tick for the same reason an
  // activity row gets no tick in the "All" library view: a Delete that can
  // never do anything is worse than no checkbox.
  if (board.id === null) {
    existing?.remove();
    return;
  }
  if (existing) {
    existing.checked = libraryBoardsSelection.has(board.id);
    return;
  }
  const tick = document.createElement("input");
  tick.type = "checkbox";
  tick.className = "library-card-tick";
  tick.checked = libraryBoardsSelection.has(board.id);
  tick.setAttribute("aria-label", `Select "${board.title}"`);
  tick.addEventListener("click", (event) => event.stopPropagation());
  tick.addEventListener("change", () => {
    if (tick.checked) libraryBoardsSelection.set(board.id, board);
    else libraryBoardsSelection.delete(board.id);
    syncSelectbarCount("library-boards", libraryBoardsSelection.size);
  });
  top.insertBefore(tick, top.firstChild);
}

function clearLibraryBoardsSelection() {
  libraryBoardsSelection.clear();
  for (const tick of document.querySelectorAll("#library-boards-grid .library-card-tick")) {
    tick.checked = false;
  }
  syncSelectbarCount("library-boards", 0);
}

async function bulkDeleteLibraryBoards() {
  const boards = [...libraryBoardsSelection.values()];
  if (!boards.length) return;
  // Same wording renderLibraryBoardsGallery's own per-board Delete already
  // uses (whiteboard.js): a board goes through `DELETE /entries/{id}` same
  // as that single-item menu action, so the two must not promise different
  // things about whether it comes back.
  if (
    !(await confirmDialog(
      `Delete ${nounCount(boards.length, "board")}? They go to the bin.`
    ))
  ) {
    return;
  }
  let deleted = 0;
  for (const board of boards) {
    try {
      await apiJson(`/entries/${board.id}`, { method: "DELETE" });
      deleted++;
    } catch (err) {
      toast(err.message, true);
    }
  }
  libraryBoardsSelection.clear();
  //: A board is a note, so this was always the bin; now it says so and has
  //: Undo (INBOX 537).
  const binned = boards.slice(0, deleted).map((board) => board.id);
  const move = (bin) => async () => {
    for (const id of binned) await apiJson(bin ? `/entries/${id}` : `/entries/${id}/restore`, { method: bin ? "DELETE" : "POST" });
    if (typeof renderLibraryBoardsGallery === "function") renderLibraryBoardsGallery();
  };
  if (deleted) {
    const action = pushUndo(`Deleted ${deleted} boards`, move(false), move(true));
    toastAction(`Moved ${nounCount(deleted, "board")} to the bin.`, "Undo", async () => {
      settleUndoFromToast(action);
      await move(false)();
    });
  }
  const failed = boards.length - deleted;
  if (failed) toast(`${nounCount(failed, "board")} couldn't be deleted.`, true, { action: ["Reload the list", loadLibrary] });
  if (typeof renderLibraryBoardsGallery === "function") renderLibraryBoardsGallery();
}

onDomReady(() => onSurface("library", () => {
  // The bar goes right above the grid it governs, same placement the
  // Documents/Files sub-tabs' own bars have in index.html.
  const boardsGrid = document.getElementById("library-boards-grid");
  if (boardsGrid && !document.getElementById("library-boards-selectbar")) {
    const bar = createLibrarySelectbar("library-boards", "Actions for the selected boards", "library-boards-grid");
    boardsGrid.parentNode.insertBefore(bar, boardsGrid);
    document.getElementById("library-boards-bulk-delete").addEventListener("click", bulkDeleteLibraryBoards);
    document.getElementById("library-boards-clear-selection").addEventListener("click", clearLibraryBoardsSelection);
    // whiteboard.js calls `grid.replaceChildren()` then re-appends every
    // card on each render (a fresh board, a rename, the search box, "+ New
    // board"), this is the one hook available from outside that file that
    // fires exactly then, without this file calling into or duplicating
    // renderLibraryBoardsGallery's own logic.
    new MutationObserver(() => { syncLibraryBoardsTicks(); }).observe(boardsGrid, { childList: true });
  }

  const linksList = document.getElementById("bookmark-list");
  if (linksList && !document.getElementById("library-links-selectbar")) {
    const bar = createLibrarySelectbar("library-links", "Actions for the selected bookmarks", "bookmark-list");
    linksList.parentNode.insertBefore(bar, linksList);
    //: The verbs a pile of links wants besides Delete, in front of it (the
    //: bar's own order: the useful ones, then the destructive one, then Done).
    const linksEnd = bar.querySelector(".library-contextbar-end");
    const linksDelete = document.getElementById("library-links-bulk-delete");
    const linkVerb = (id, label, title, run) => {
      const button = document.createElement("button");
      button.id = id;
      button.type = "button";
      button.className = "ghost small";
      button.title = title;
      setLabel(button, label);
      button.addEventListener("click", run);
      linksEnd.insertBefore(button, linksDelete);
    };
    linkVerb("library-links-bulk-move", "ph:folder-simple Move to folder", "Put the ticked bookmarks in a folder", () => bulkMoveLibraryLinks());
    linkVerb("library-links-bulk-read", "ph:check-circle Mark read", "Mark the ticked bookmarks as read", () =>
      bulkUpdateLibraryLinks({ is_read: true }, (n) => `Marked ${nounCount(n, "bookmark")} as read.`));
    linkVerb("library-links-bulk-pin", "ph:push-pin Pin", "Pin the ticked bookmarks to the top", () =>
      bulkUpdateLibraryLinks({ pinned: true }, (n) => `Pinned ${nounCount(n, "bookmark")}.`));
    document.getElementById("library-links-bulk-delete").addEventListener("click", bulkDeleteLibraryLinks);
    document.getElementById("library-links-clear-selection").addEventListener("click", clearLibraryLinksSelection);
  }

  //: The Contents outline had a selection bar here. It went with its ticks, 
  //: see the note in the outline builder: a table of contents is for finding
  //: your place, not for bulk-editing. Nothing could reach the bar any more,
  //: and a set of actions for a selection that can never be made is worse
  //: than none.
}));

// --- Links (§30): a bookmark shelf for websites, alongside the notes and
// documents already linkable to each other via [[wiki links]] ------------

let bookmarksCache = [];
// The group and the tag the Links tab is narrowed to (null = all): one object, so a new filter adds no global name.
const bookmarkScope = { group: null, tag: null, dupes: false };
let bookmarkStateFilter = "all"; // "all" | "unread" | "pinned"
//: Sites folded away in the "By site" grouping, for this visit.
const bookmarkFoldedSites = new Set();

//: Which links are ticked, keyed by bookmark id, its own Map so a selection
//: here can never leak into another sub-tab's bulk delete, the same reasoning
//: mediaRowKey's own comment gives for libraryMediaSelection.
const libraryLinksSelection = new Map();

//: **Every page, not the first.** `GET /bookmarks` answers 200 links a page
//: (`BOOKMARKS_PAGE_SIZE`) and this list asked once, so the 201st link saved
//: was in the notebook and nowhere on this page: no search found it, because
//: the search filters what was fetched. Pages of the endpoint's maximum until
//: one comes back short.
async function fetchAllBookmarks() {
  const size = 1000;
  const all = [];
  for (let offset = 0; ; offset += size) {
    const page = await apiJson(`/bookmarks?limit=${size}&offset=${offset}`);
    all.push(...page);
    if (page.length < size) break;
  }
  return all;
}

async function renderBookmarks() {
  const list = $("bookmark-list");
  const empty = $("bookmark-empty");
  if (!list) return;
  showSkeletons(list, 4);
  try {
    bookmarksCache = await fetchAllBookmarks();
  } catch {
    list.replaceChildren();
    return surfaceFailed(empty, "your bookmarks", renderBookmarks);
  } finally {
    clearSkeletons(list);
  }
  surfaceRecovered(empty);
  // A reload can drop a link that was ticked (deleted from its own ⋯, or by
  // the bulk action just below), same prune renderLibraryDocuments does for
  // libraryDocsSelection, and for the same reason: otherwise the bar's count
  // goes on including a row that no longer exists.
  const liveLinkIds = new Set(bookmarksCache.map((b) => b.id));
  for (const id of [...libraryLinksSelection.keys()]) {
    if (!liveLinkIds.has(id)) libraryLinksSelection.delete(id);
  }
  empty.classList.toggle("hidden", bookmarksCache.length > 0);
  //: The empty state's Add a bookmark is the action while there is nothing (unslop 1103, 18); the dock's steps aside.
  $("bookmark-add")?.classList.toggle("hidden", !bookmarksCache.length);
  LinkShelf.applyView();
  renderBookmarkGroupChips();
  filterBookmarks();
  syncSelectbarCount("library-links", libraryLinksSelection.size);
}

function clearLibraryLinksSelection() {
  libraryLinksSelection.clear();
  renderBookmarks();
}

//: **Delete says Undo, not "Are you sure".** Every other delete in the
//: Library that can be taken back (a note to the bin, a document) offers Undo
//: on its toast; the links alone asked first and then could not return. A
//: bookmark has no bin, so Undo saves the same fields again (the id is new,
//: nothing refers to a link by id except a note's attached references, which
//: the delete route already removes). Pin and read state travel with it.
//: **Browser bookmarks in and out** (DOCUMENTS_PLAN L6; `repo/bookmarks_html.py` reads and writes the Netscape file every browser
//: uses). Import skips what is already saved and says how many it added; Undo takes exactly those away, Redo reads the file again.
//: Hung on `renderBookmarks` so the Library's global names stay where they were (the cap).
renderBookmarks.file = {
  async load(file) {
    if (!file) return;
    const html = await file.text();
    const run = () => apiJson("/bookmarks/import", { method: "POST", body: JSON.stringify({ html }) });
    let done;
    try {
      done = await run();
    } catch (err) {
      return toast(err.message, true);
    }
    if (!done.found) return toast("No links found in that file. Choose the bookmarks file your browser exported.", "info");
    let ids = done.ids;
    await renderBookmarks();
    if (!ids.length) return toast("Every link in that file is already saved.");
    const drop = async () => {
      for (const id of ids) await apiJson(`/bookmarks/${id}`, { method: "DELETE" }).catch((e) => toast(e.message, true));
      await renderBookmarks();
    };
    const action = pushUndo(`Imported ${nounCount(ids.length, "bookmark")}`, drop, async () => {
      ids = (await run()).ids;
      await renderBookmarks();
    });
    const notes = [done.duplicates && `${done.duplicates} already saved`, done.skipped && `${done.skipped} not web links`].filter(Boolean);
    toastAction(`${nounCount(ids.length, "bookmark")} added${notes.length ? ` (${notes.join(", ")})` : ""}.`, "Undo", async () => {
      settleUndoFromToast(action);
      await drop();
      toast("Import undone.");
    });
  },
  async save() {
    try {
      const response = await api("/bookmarks/export");
      if (!response.ok) throw new Error(`The server answered ${response.status}`);
      await saveFile("tessellate-bookmarks.html", await response.blob());
    } catch (e) {
      toast(voiceLine("failed", "export your bookmarks", e.message), true, { action: ["Try again", () => renderBookmarks.file.save()] });
    }
  },
};

async function deleteBookmarksWithUndo(links) {
  const kept = links.map((b) => ({
    url: b.url, title: b.title, note: b.note, group_name: b.group_name, tags: b.tags || [],
    pinned: Boolean(b.pinned), is_read: Boolean(b.is_read), icon: b.icon || "", color: b.color || "",
  }));
  let deleted = 0;
  for (const bookmark of links) {
    try {
      await apiJson(`/bookmarks/${bookmark.id}`, { method: "DELETE" });
      deleted++;
    } catch (err) {
      toast(err.message, true);
    }
  }
  libraryLinksSelection.clear();
  const failed = links.length - deleted;
  if (failed) toast(`${nounCount(failed, "bookmark")} couldn't be deleted.`, true, { action: ["Reload the list", renderBookmarks] });
  await renderBookmarks();
  if (!deleted) return;
  const restore = async () => {
    for (const body of kept) {
      await apiJson("/bookmarks", { method: "POST", body: JSON.stringify(body) }).catch((e) => toast(e.message, true));
    }
    await renderBookmarks();
  };
  const noun = deleted === 1 ? "bookmark" : "bookmarks";
  const action = pushUndo(`Deleted ${deleted} ${noun}`, restore, async () => {
    // Redo finds the links again by address: their ids changed on restore.
    const urls = new Set(kept.map((b) => b.url));
    for (const live of bookmarksCache.filter((b) => urls.has(b.url))) {
      await apiJson(`/bookmarks/${live.id}`, { method: "DELETE" }).catch((e) => toast(e.message, true));
    }
    await renderBookmarks();
  });
  toastAction(deleted === 1 ? "Bookmark deleted." : `${deleted} bookmarks deleted.`, "Undo", async () => {
    settleUndoFromToast(action);
    await restore();
    toast(deleted === 1 ? "Bookmark restored." : `${deleted} bookmarks restored.`);
  });
}

async function bulkDeleteLibraryLinks() {
  const links = [...libraryLinksSelection.values()];
  if (!links.length) return;
  await deleteBookmarksWithUndo(links);
}

//: Contacts (L-general-747): the list's shape shows with the press, then `renderContacts` (a stand-in until its bundle is here).
onDomReady(() => {
  $("library-subtab-contacts")?.addEventListener("click", () => (showSkeletons($("contacts-list"), 3, "li"), renderContacts()));
  $("contacts-search")?.addEventListener("input", debounced(() => renderContacts()));
});
