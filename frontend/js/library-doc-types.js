// library-doc-types.js: the document type table, its filter menu and size text, out of library.js (L-world-class-914 size cap).
// Classic script, loaded right before library.js, so top-level order is unchanged.

// library.js: the Library tab, split out of app.js and whiteboard.js
// (§88.3 of the app.js split plan; documents.js was the first file, this
// is the second).
//
// Loaded after app.js and after whiteboard.js, see index.html's <script>
// ordering comment for why the whiteboard-relative order is load-bearing
// here in a way documents.js's own split never had to care about: this
// file's own bottom section (the sub-tab switcher) calls
// wbShowBoardsLanding() when the Whiteboard sub-tab is chosen, and
// whiteboard.js's own boards-gallery code (openWhiteboardBoard) clicks the
// Library's #library-subtabs whiteboard button to jump back, both calls
// are made from inside event-listener closures, never at parse time, so
// neither direction is actually load-bearing; loading after whiteboard.js
// simply keeps this file, like documents.js before it, as one of the later,
// smaller scripts rather than forcing whiteboard.js to move.
//
// Every Library call site sits inside a function or listener body, so this split left no bare top-level call behind (the documents.js hazard).
//
// What moved, and from where:
//
//  - app.js:19272-20114: the Library's core module (§4, §36F): the item
//    list, filters, sort, selection, cards, bulk actions' helpers, and
//    "reading a binned note in full" (§36G, openBinnedNote/closeBinnedReader
//    and the #binned-overlay reader). The binned-note reader is included
//    deliberately, settling a question this split raised: it is called
//    from nowhere but this file's own openLibraryItem(), and its overlay
//    exists only to serve the Library's Bin filter chip, it is Library's
//    own code that happened to get its own §-number and its own "---"
//    comment banner, not a separate feature.
//  - app.js:4866-4904: flashLibraryItem(), the "View in bin" deep link a
//    skill's undo-row uses (BACKLOG §22). It lived far from the rest of the
//    Library's code (next to changeRow(), an agent-result renderer) because
//    its *caller* is a Notes/agent feature, but its *body* is nothing but
//    Library internals (libraryKind, renderLibraryFilters, renderLibrary,
//    #library-grid), the same shape documents.js's own split judged by:
//    what a function's body touches, not where its caller happens to sit.
//  - app.js:24022-24031 and 24391-24533: the Library's own wiring: the
//    "+ New Skill" button on the AI Skills sub-tab, and the main view's
//    search/sort/view-toggle/bulk-action/bin-empty/refresh controls.
//  - app.js:26717-26899: the AI Skills sub-tab's dashboard
//    (renderSkillsDashboard, renderSkillLogs) and the `switchTab` override
//    that calls them whenever the Library tab is opened. That override is
//    moved **verbatim, not folded into switchTab's own `if (name ===
//    "library")` branch** in app.js (which already exists, and already
//    calls loadLibrary()), merging the two would be a real behaviour
//    change (one code path instead of two) riding along with a split, which
//    the split's own rules forbid. The wrapper has since been removed: the
//    AI Skills page renders from its own sub-tab handler (`librarySubtabs`).
//  - whiteboard.js:82-91: two `Set()`s (the image gallery's expanded-caption
//    set, since folded into `openRowReadings`, and libraryDocsSelection) that
//    whiteboard.js declared alongside its own
//    per-card state purely because nothing else existed yet; both are read
//    and written only inside code that moved here too.
//  - whiteboard.js:5515-5706: the Library's Documents sub-tab
//    (renderLibraryDocuments, its selection bar, its bulk-delete).
//  - whiteboard.js:5874-6191: the Library's Image Gallery sub-tab
//    (renderLibraryImagesGallery, filterLibraryImagesGallery).
//  - whiteboard.js:5710-5813 (of the original file), **the fix ROADMAP.md
//    §88.3 called "an accident worth fixing while splitting"**: the
//    `#library-subtabs` button switcher (deciding which library-view-*
//    section is visible) and the library-docs-*/library-images-* refresh,
//    search and upload listeners. These were never whiteboard's own code: 
//    they switch between the Library's Documents/Skills/Whiteboard/Media
//    sub-tabs and wire the Documents/Media sub-tabs' own controls: they
//    just landed in whiteboard.js's DOMContentLoaded listener because the
//    Whiteboard sub-tab's own two listeners (wb-boards-new,
//    wb-back-to-boards) were written in the same block right after them.
//    Those two *are* whiteboard's own code and stayed in whiteboard.js, in
//    a DOMContentLoaded listener of their own, see that file's comment.
//    This file's own copy of the switcher still calls wbShowBoardsLanding()
//    (whiteboard.js) and renderLibraryImagesGallery()/renderLibraryDocuments()
//    (this file) exactly as before; only the listener's *location* changed.

//: A dock's title says what the tab above it cannot: how many (unslop 1103, 15).
//: The sub-tab already names the thing, so "Documents" under "Documents" was an echo.
//: A property of nounCount, not a global of its own (tests/test_global_scope_ratchet.py),
//: and here, not in prefs.js: only the Library's docks call it (the boot scripts' gzip total).
//: `of` is the whole when a search or a filter has narrowed it: "3 of 20 documents". With none it is the plain name:
//: the empty state under it says there are none (DESIGN.md, Page anatomy 5).
nounCount.dock = function (dock, n, one, many = `${one}s`, of = n) {
  const title = document.querySelector(`:is(.dock[data-dock-name="${dock}"] .dock-identity, div > [data-of="${dock}"]) > h2`);
  if (!title) return;
  title.textContent = n < of ? `${n} of ${nounCount(of, one, many)}` : n ? nounCount(n, one, many) : many[0].toUpperCase() + many.slice(1);
  if (n < of) announce(title.textContent, { settle: 600, once: true });
};

//: [{ext, label, line_comment, block_comment, indent, previewable}], server
//: order preserved: the picker's order is a decision (see filetypes.py) and
//: sorting it here would quietly undo it. Here, not in documents.js: the
//: Library's list (library.js alone, `libraryList`) names a code file's lines
//: and kind before the editors load, and documents.js reads it after.
let docFileTypes = [];
//: The table, fetched once a session is unlocked (documents.js
//: `loadDocFileTypes` says why not at load); a failed fetch asks again next time.
async function loadDocTypeTable() {
  if (docFileTypes.length) return;
  const body = await apiJson("/documents/file-types", { silent: true }).catch(() => null);
  docFileTypes = (body && body.types) || [];
}

//: **One picker for a file's type, drawn in three places** (INBOX 1482, the
//: owner's screenshots of a type button in a document's foot opening a list
//: grouped Documents, Data, Code, each row with its glyph). `docTypeMenu` is a
//: `kebabMenu` of the served table (`group` and `icon` come from filetypes.py),
//: with the group names drawn as headings and a filter field, because
//: thirty-odd rows are found by typing; the foot's button
//: (`#doc-type-slot`) changes the open document's type and New's caret
//: (`#doc-new-type-slot`) starts a blank file of one, and so does the Library's
//: New document caret (`#library-docs-new-slot`); the picker sits beside the
//: table here because library.js is the file the Library loads alone.
//: Never a second list.
function docTypeItems(onPick) {
  return docFileTypes.map((type) => ({
    label: `ph:${type.icon || "file-code"} ${type.label}`,
    title:
      type.ext === "md"
        ? "Markdown (.md): the rich editor"
        : type.ext === "mmd"
          ? "Diagram (.mmd): the builder"
          : `${type.label} (.${type.ext})`,
    group: type.group || "Code",
    run: () => onPick(type.ext),
  }));
}

//: The hairlines `kebabMenu` draws between groups become a heading over each
//: group here (rows and headings are one-to-one with the table, in its order).
function docTypeHeadings(menu) {
  menu.querySelectorAll(":scope > .menu-sep").forEach((rule) => rule.remove());
  let last = null;
  menu.querySelectorAll(":scope > .menu-item").forEach((row, i) => {
    const type = docFileTypes[i];
    row.dataset.docType = type.ext;
    row.dataset.group = type.group || "Code";
    if (row.dataset.group === last) return;
    last = row.dataset.group;
    const heading = document.createElement("div");
    heading.className = "menu-heading";
    heading.setAttribute("role", "presentation");
    heading.dataset.group = last;
    heading.textContent = last;
    row.before(heading);
  });
}

//: A heading with every row under it filtered out goes too.
function docTypeHeadingsFit(menu) {
  const shown = new Set();
  for (const row of menu.querySelectorAll(":scope > .menu-item:not([hidden])")) shown.add(row.dataset.group);
  for (const heading of menu.querySelectorAll(":scope > .menu-heading")) heading.hidden = !shown.has(heading.dataset.group);
}

function docTypeFilterKey(event, menu) {
  if (event.key === "Enter") {
    event.preventDefault();
    menu.querySelector(":scope > .menu-item:not([hidden])")?.click();
  } else if (event.key === "Home" || event.key === "End") {
    //: The menu's own Home and End walk the rows; in the field they move the caret.
    event.stopPropagation();
  }
}

//: Typing narrows the list through `listFilter`, the app's one filter field
//: (it hides rows and says when none match; Escape clears it first). The field
//: takes the focus when the menu opens (not on a phone, where that would raise
//: the keyboard over the list) and a letter typed on a row goes to it; the
//: arrows leave the field for the rows through the menu's own keys.
function docTypeFilter(menu, opener) {
  const filter = listFilter(menu, { label: "Filter types", threshold: 0, rows: ":scope > .menu-item", inside: true });
  const { input, refresh } = filter;
  input.addEventListener("input", () => docTypeHeadingsFit(menu));
  input.addEventListener("keydown", (event) => docTypeFilterKey(event, menu));
  menu.addEventListener("keydown", (event) => {
    if (event.target !== input && event.key.length === 1 && !event.ctrlKey && !event.metaKey && !event.altKey) input.focus();
  });
  opener.addEventListener("click", () => {
    if (input.value) {
      input.value = "";
      refresh();
      docTypeHeadingsFit(menu);
    }
    if (window.matchMedia("(hover: hover)").matches) input.focus();
  });
}

function docTypeMenu(onPick, ariaLabel) {
  const wrap = kebabMenu(docTypeItems(onPick), ariaLabel);
  const menu = wrap.querySelector(":scope > .action-menu");
  const opener = wrap.querySelector(":scope > button");
  docTypeHeadings(menu);
  docTypeFilter(menu, opener);
  return { wrap, menu, opener };
}

//: The type of a code file (the one `docSizeText` names by its lines), or null for prose and diagrams: the Library draws it
//: with the type's own glyph and its first lines as written (L-documents-165).
loadDocTypeTable.codeKind = function (doc) {
  const kind = doc.file_type && doc.file_type !== "mmd" ? docFileTypes.find((t) => t.ext === doc.file_type) : null;
  return kind && !kind.previewable ? kind : null;
};

//: How big a list row says a document is: a code file's lines, a prose
//: document's words (1031 CE8: "19 words" for a script). Both lists use it.
function docSizeText(doc, withKind = false) {
  //: A diagram's words are Mermaid keywords; the row says what it is instead (R11).
  if (doc.file_type === "mmd") return "Diagram";
  const kind = docFileTypes.find((t) => t.ext === doc.file_type);
  if (kind && !kind.previewable && typeof doc.lines === "number") return withKind ? `${nounCount(doc.lines, "line")} · ${kind.label}` : nounCount(doc.lines, "line");
  return typeof doc.words === "number" ? nounCount(doc.words, "word") : "";
}

// --- incremental list rendering (ROADMAP §85.4 items 3 and 4; moved here from
// notes-list.js when the Notes list was windowed, audit 1029 N9, so the
// Library is its one caller) ---------------
//
// **The problem this solves, measured rather than assumed.** Four of this
// app's lists: the Notes list, the Library grid, the Timeline, the log
// console: built one DOM node per record for the *entire* collection, with
// no cap and no windowing. At 1,501 notes `renderEntries()` took ~533ms, and
// it re-runs on every search keystroke, sort change, filter and save.
//
// **Why chunk-on-scroll rather than true virtualisation.** Real
// virtualisation (absolute positioning against a scroll offset) needs to know
// each row's height before it renders one. Every list here has variable
// heights: a note card grows with its text, its tags, its attachments and
// whether its inline actions are open, so a virtualiser would either need
// measurement passes that cost what it saves, or fixed heights the design
// does not have. Rendering in chunks as the end of the list approaches keeps
// the DOM proportional to what has been *scrolled past* rather than to the
// notebook, needs no height information at all, and leaves the list one
// continuous scroll rather than turning it into pages, which is the
// distinction BACKLOG §77 draws and deliberately asks for.
//
// **The honest trade:** the browser's own Ctrl+F cannot find text in a chunk
// that has not rendered yet. That is a real loss, and it is why `initial` is
// generous rather than minimal, a screenful and change is always present , 
// and why it is applied to lists that have their own search box sitting
// directly above them. It is not applied anywhere that the browser's find is
// the only way through.
//
// `root: null` (the viewport) rather than the scroll container: an element
// inside the scrolled-away part of a *nested* scroller is not intersecting
// the viewport either, so one observer is correct for both a page-level and a
// container-level scroll, without having to find which one this list is in.
const listWindows = new WeakMap();

function renderIncrementally(container, items, buildItem, options = {}) {
  //: `budgetMs` (opt-in, libtl-0926): build for at most that long a frame and
  //: carry on next frame while the sentinel is still near, instead of forty
  //: items in one go. The Library's forty cards measured 42 to 83ms a chunk
  //: on a thousand-note seed, six frames dropped each time a chunk landed
  //: mid-scroll. The observer alone cannot drive this, because it only
  //: fires when the sentinel's intersection *changes*: a sentinel that is
  //: still near after a small chunk never fires again. So `near` keeps the
  //: observer's last answer and the pump runs on frames until it goes false.
  const { initial = 60, chunk = 40, afterChunk, budgetMs = 0 } = options;

  // Tear down the previous run first. Without this a re-render (a keystroke in
  // the search box) leaves the old observer alive, still holding the old
  // items, still appending them into a container that has moved on, the
  // "listener added without removal" shape, and the reason this is a
  // WeakMap rather than a local.
  listWindows.get(container)?.disconnect();
  listWindows.delete(container);

  const paint = (from, to) => {
    const fragment = document.createDocumentFragment();
    for (let i = from; i < to; i++) fragment.appendChild(buildItem(items[i], i));
    container.appendChild(fragment);
  };

  paint(0, Math.min(initial, items.length));
  afterChunk?.();
  if (items.length <= initial) return;

  let rendered = initial;
  // A zero-height marker after the last painted item. It is the *list's* own
  // last child rather than a sibling of the container, so it moves down as
  // chunks land and it inherits whatever scroller the list is in.
  const sentinel = document.createElement("li");
  sentinel.className = "list-window-sentinel";
  sentinel.setAttribute("aria-hidden", "true");
  container.appendChild(sentinel);

  let near = false;
  let pumping = 0;
  let done = false;
  const buildNext = () => {
    const next = Math.min(rendered + chunk, items.length);
    const started = performance.now();
    // Insert *before* the sentinel so it stays last and keeps observing.
    const fragment = document.createDocumentFragment();
    let i = rendered;
    for (; i < next; i++) {
      if (budgetMs && i > rendered && performance.now() - started > budgetMs) break;
      fragment.appendChild(buildItem(items[i], i));
    }
    container.insertBefore(fragment, sentinel);
    rendered = i;
    afterChunk?.();
    if (rendered >= items.length) {
      done = true;
      observer.disconnect();
      listWindows.delete(container);
      sentinel.remove();
    }
  };
  const pump = () => {
    pumping = 0;
    if (done || !near || listWindows.get(container) !== observer) return;
    buildNext();
    if (!done && near) pumping = requestAnimationFrame(pump);
  };
  const observer = new IntersectionObserver(
    (entries) => {
      near = entries.some((entry) => entry.isIntersecting);
      if (!near) return;
      if (!budgetMs) {
        buildNext();
        return;
      }
      if (!pumping) pump();
    },
    // Start the next chunk while the sentinel is still a screen away, so the
    // list refills before the user reaches the bottom rather than after.
    { root: null, rootMargin: "600px 0px" }
  );
  observer.observe(sentinel);
  listWindows.set(container, observer);
}


// --- the Library (§4, §36F) ---------------------------------------------------
//
// The one surface for finding something you made before. It **replaces** the
// Documents tab's list and the chat sidebar's list rather than joining them, 
// a library that duplicates two lists that already exist is a third place to
// look, which is worse than no library. The tab bar is the same length it was.
//
// A library is for *finding*, which is a different job from the Notes tab's
// "work with what I have", so it is built differently: bigger units, more
// metadata per unit, and sort and filter at the top as controls rather than at
// the side as an afterthought.
//
// The list itself is assembled by the server (GET /library): see
// routes_library.py for why. Filtering and sorting are **not**: they have to
// feel instant as you type, so the client owns them and holds the whole list.

//: The last payload from GET /library, so typing in the search box re-filters
//: what is already here instead of asking the server on every keystroke.
let libraryItems = [];
let libraryCounts = {};
let libraryOverview = {};
//: What the Everything chip counts, kept so a search can say "12 of 238" (L-ui-modernisation-356).
let libraryEverything = 0;
let libraryKind = "all";

//: The Library kinds stored as documents: renamed, deleted and restored by
//: the document routes (a diagram 1546 D5, a quiz or deck L-chat-285).
function libraryIsDoc(kind) {
  return ["document", "diagram", "quiz", "deck"].includes(kind);
}

//: The kinds the server cut at its per-kind page (`truncated` in GET
//: /library), and the full payload as it came, so a search can swap in the
//: server's own matches for those kinds and clearing it can put the page
//: back. INBOX 424: at 400 notes a search for the oldest one said "Nothing
//: matching", because the client filtered a list that never held it.
let libraryTruncated = {};
//: What the last draw showed, and when (see loadLibrary).
let librarySignature = "", libraryDrawnAt = 0;
//: Which `renderLibrary` call is the newest (see its `updateDOM`).
let libraryRenderGen = 0, libraryBaseItems = [], libraryServerQuery = "";

//: Same pattern as Notes' and the Library Documents sub-tab's own paging: 
//: "all" (the default) leaves renderIncrementally's chunked scroll untouched;
//: a number slices the already-filtered/sorted list to one flat page instead.
let libraryPageSize = prefs.get("library-page-size", null) || "all";
let libraryCurrentPage = 1;

//: Order matters: it is the order of the chips. "All" first because it is the
//: default and the one you come back to, then by how often you would reach for
//: the kind: a document is something you sat down to write, a binned note is
//: something you threw away.
//: `subtab: true` marks a kind with a sub-tab of its own: it is filtered there,
//: so All does not offer its chip too (WORLD_CLASS 424 o; Files 6 and Boards 1
//: sat beside the Files and Boards & maps sub-tabs). It shows while selected.
const LIBRARY_KINDS = [
  { key: "all", icon: "ph:books", label: "Everything" },
  { key: "note", icon: thingIcon("note"), label: "Notes" },
  { key: "document", icon: thingIcon("document"), label: "Documents", subtab: true },
  { key: "chat", icon: thingIcon("chat"), label: "Chats" },
  { key: "file", icon: thingIcon("file"), label: "Files", subtab: true },
  //: Pictures, recordings and saved links, found by their caption, OCR text, transcript or note
  //: (L-general-178): the sub-tabs list them whole; these are the kinds a search of this box returns.
  { key: "image", icon: thingIcon("image"), label: "Images", subtab: true },
  { key: "recording", icon: thingIcon("recording"), label: "Recordings", subtab: true },
  { key: "link", icon: thingIcon("link"), label: "Links", subtab: true },
  { key: "contact", icon: thingIcon("contact"), label: "Contacts", subtab: true },
  { key: "tag", icon: "ph:tag", label: "Tags" },
  //: A board and a mind map are `Entry` rows carrying `is_board`
  //: (MINDMAP_PLAN §4 chose option B), so "Everything" listed them with a
  //: note's pencil and the Notes chip counted them. Reported on 2026-09-09:
  //: "in the all library subtab, the mindmap I made called bubble tea shows
  //: as a note". The server tells them apart now (`_entry_kind`); these two
  //: rows are what let this view draw and count them as what they are. Same
  //: icons the Boards and maps sub-tab uses, so one thing has one glyph
  //: wherever it appears.
  { key: "board", icon: thingIcon("board"), label: "Boards", subtab: true },
  { key: "map", icon: thingIcon("map"), label: "Mind maps", subtab: true },
  //: A Mermaid diagram is a document of the `mmd` type (1546 D5); the server lists it as
  //: its own kind, and it opens in the Documents editor like any document.
  { key: "diagram", icon: thingIcon("diagram"), label: "Diagrams" },
  //: A quiz or flashcard deck Chat keeps (L-chat-285, CHAT_PLAN decision 82): a
  //: marked document, opened by taking it again in Chat.
  { key: "quiz", icon: "ph:exam", label: "Quizzes", one: "quiz" },
  { key: "deck", icon: "ph:cards", label: "Flashcards", one: "flashcard deck", many: "flashcard decks" },
  // Drafts used to be a Library sub-tab of its own. It is a *filter over
  // notes*, not a separate kind of thing, and it only sat up there because
  // this chip row did not exist when it was added, so it moved here, which
  // is also where someone looking for "notes I have not finished" would
  // reasonably expect to find it.
  { key: "draft", icon: "ph:pencil-simple-line", label: "Drafts" },
  // Not a real kind, item.kind is still "note" for these, same as every
  // other tagged note. A meeting note is finished, unlike a draft, so it
  // stays reachable from "Everything" too; this chip is a client-side tag
  // filter (renderLibrary()'s own special case for libraryKind === "meeting"),
  // and its count below is computed the same way rather than read from the
  // server's per-kind counts, which only exist for real kinds.
  { key: "meeting", icon: thingIcon("meeting"), label: "Meetings" },
  //: The passages you marked with ==highlight==, each with its note
  //: (BACKLOG 109.4). Not a kind of thing you made: like Activity it is out
  //: of "Everything" (a passage is a part of a note that is already listed).
  { key: "highlight", icon: "ph:highlighter", label: "Highlights" },
  // "archived" is the bin's own internal kind (see routes_library.py's
  // _archive()), this app's real archive uses "shelved" specifically so
  // the two are never confused at the code level, even though the words
  // read almost the same to a user.
  { key: "shelved", icon: "ph:archive", label: "Archived", one: "archived item", many: "archived items" },
  { key: "archived", icon: "ph:trash", label: "Bin", one: "item in the bin", many: "items in the bin" },
  { key: "activity", icon: "ph:scroll", label: "Activity", one: "action", many: "actions" },
];

//: The overview strip. Each tile is a *state worth knowing*, and each one goes
//: somewhere: the same test the status bar had to pass, for the same reason:
//: a number you cannot act on is decoration, and a management screen made of
//: decoration is a dashboard nobody opens twice.
//: What is ticked. Ids alone would collide, a tag's id 3 and a note's id 3 are
//: different things: so the key is kind + id, and it survives a re-render
//: because it is not read off the DOM.
let librarySelection = new Set();

const LIBRARY_VIEW_KEY = "libraryView";

//: A phone with no saved choice takes rows on every tab (a card is one to a screen's width there, L-whiteboard-102).
//: Every Rows/Cards switch is a `button[data-library-view]`; they share the one stored choice.
//: The blend starts everything in rows, read in order, and what has a face (`of`: boards, documents) as that, until one is chosen.
function libraryView(of = "") {
  const saved = prefs.get(LIBRARY_VIEW_KEY, null);
  if (saved == null && document.documentElement.dataset.design === "blend") return of ? "grid" : "list";
  if (saved == null && window.matchMedia("(max-width: 600px)").matches) return "list";
  return saved === "list" ? "list" : "grid";
}

function libraryKeyOf(item) {
  //: A picture is an attachment or an upload, two tables whose ids meet.
  return `${item.kind}:${item.source ? `${item.source}:` : ""}${item.id}`;
}

function renderLibraryView() {
  const current = libraryView();
  //: Both switches, because they share one stored preference: a Rows chosen
  //: on the Boards sub-tab has to come back pressed on the All sub-tab, or
  //: the two read as unrelated controls that happen to look the same.
  //: The Documents list follows the same choice, as one class on its list (the rows are the same elements).
  document.getElementById("library-docs-list")?.classList.toggle("library-docs-cards", libraryView("docs") === "grid");
  //: The two grids too, before their placeholders: those took the look of the last draw, or none, and changed shape as the
  //: rows came (owner, 2026-12-23: "a lot of skeleton loaders were wrong ... due to wrong or different view").
  document.getElementById("library-grid")?.classList.toggle("library-list", current === "list" || libraryKind === "activity");
  document.getElementById("library-boards-grid")?.classList.toggle("library-list", libraryView("boards") === "list");
  for (const button of document.querySelectorAll("button[data-library-view]")) {
    const active = button.dataset.libraryView === (button.closest("#library-view-whiteboard, #library-view-docs") ? libraryView("faces") : current);
    button.classList.toggle("active", active);
    button.setAttribute("aria-pressed", String(active));
  }
}

async function loadLibrary() {
  //: Back on the tab with Contacts showing: a note written since may name one of them.
  if (ensureModule.ready.has("contacts") && $("contacts-list")?.offsetParent) renderContacts();
  const grid = document.getElementById("library-grid");
  //: The view switch shows the stored choice now, not after `/library`
  //: answers: it reads one local key. Drawn only at the end, the dock's
  //: Cards/Rows well sat with neither pressed for as long as the list took
  //: (qa-1005: past 6s on a loaded machine; dockgrammar621.js read it as a
  //: second segment style).
  renderLibraryView();
  showSkeletons(grid, libraryView() === "list" ? 8 : 3 * (prefs.has("libraryColumns") ? libraryColumnCount(grid) : 1)); //: never measured for: nobody sees a first page wait
  //: Asked together with the list: a code file's card is drawn from the type table (L-documents-165).
  //: Kept a minute (L-general-506): any write here empties `apiJson`'s cache, a
  //: change from another window or device does too (notes-sync.js).
  const [body] = await Promise.all([apiJson("/library", { cacheMs: 60_000 }).catch(() => null), loadDocTypeTable()]);
  clearSkeletons(grid);
  if (!body) {
    surfaceFailed(document.getElementById("library-empty"), "your library", loadLibrary);
    return;
  }
  surfaceRecovered(document.getElementById("library-empty"));
  //: **The same answer is not drawn twice** (INBOX 424 g, decided with its
  //: recorded recommendation): every visit to Library rebuilt every card
  //: (580ms of long tasks at 1x on a 400-note notebook) even when nothing
  //: had changed. When `/library` answers exactly what is on screen, drawn
  //: under five minutes ago, and nothing is selected, the cards stay as they
  //: are; relative dates are then at most five minutes old. A selection
  //: still forces the rebuild, since clearing it is what a reload is for.
  const signature = JSON.stringify(body);
  const fresh = Date.now() - libraryDrawnAt < 5 * 60 * 1000;
  if (signature === librarySignature && fresh && !librarySelection.size && $("library-grid")?.children.length) {
    return;
  }
  librarySignature = signature;
  libraryDrawnAt = Date.now();
  libraryItems = (body && body.items) || [];
  libraryBaseItems = libraryItems;
  libraryTruncated = (body && body.truncated) || {};
  libraryServerQuery = "";
  await refreshLibraryServerSearch();
  libraryCounts = (body && body.counts) || {};
  libraryOverview = (body && body.overview) || {};
  // A selection that survives a reload is a selection that can act on
  // something already deleted. Cleared here rather than merged, because the
  // safe half of "delete nine things" is knowing exactly which nine.
  librarySelection = new Set();
  renderLibraryOverview();
  renderLibraryFilters();
  renderLibraryView();
  //: A row action (rename, archive, delete) reloads the grid under the focused ⋯, which dropped focus to the page (dgmlive2 1108): the card last used, or the first, takes it back.
  const held = grid.contains(document.activeElement);
  renderLibrary({ quiet: true });
  if (held && !grid.contains(document.activeElement)) {
    ensureLibraryGridStop(grid);
    grid.querySelector(".library-card .card-open[tabindex='0']")?.focus({ preventScroll: true });
  }
}

/** The one line of the old overview strip that was not already on screen.
 *
 *  The strip used to be six stat tiles above the filter chips, 
 *  notes / documents / chats / tags / archived / in the bin, each showing a
 *  count and, on click, setting `libraryKind`. Six of the chips directly
 *  below it are the same six filters, with the same counts, doing the same
 *  thing. Measured: 61px of duplicate control, in a screen that already put
 *  344px of chrome above its first item, and reported as "half the screen
 *  is taken up by poor ui choices or structuring."
 *
 *  Removing the tiles loses nothing: every filter they offered is still one
 *  click away in the row underneath, still labelled, still counted. What the
 *  chips never carried is the prose, how much disk the attachments take and
 *  how much writing is in the documents, so that stays, as one quiet line.
 */
//: The dock's count follows the chip and the search: "12 of 238 items", "26 chats",
//: then the total again when both are cleared (L-ui-modernisation-356).
function libraryDockCount(shown, query) {
  const kind = LIBRARY_KINDS.find((k) => k.key === libraryKind);
  const whole = libraryDockCount.of(kind.key);
  const many = kind.key === "all" ? "items" : kind.many || kind.label.toLowerCase();
  const one = kind.key === "all" ? "item" : kind.one || many.replace(/s$/, "");
  nounCount.dock("library", query ? shown : whole, one, many, whole);
}

libraryDockCount.of = function (key) {
  if (key === "all") return libraryEverything;
  if (key === "meeting") return libraryItems.filter((i) => i.kind === "note" && (i.tags || []).includes("meeting")).length;
  return libraryCounts[key] || 0;
};

function renderLibraryOverview() {
  const box = $("library-overview");
  if (!box) return;
  box.replaceChildren();
  // One line of plain prose about the things that are not counts: how much
  // disk the attachments take, and how much writing is in the documents.
  const note = document.createElement("p");
  note.className = "muted library-overview-note";
  const parts = [];
  if (libraryOverview.attachment_bytes) {
    parts.push(`${libraryOverview.attachment_size} of attachments`);
  }
  if (libraryOverview.words) parts.push(`${libraryOverview.words.toLocaleString()} words in documents`);
  if (libraryOverview.private_notes) {
    parts.push(`${libraryOverview.private_notes} private (locked, never previewed here)`);
  }
  note.textContent = parts.join(" · ");
  if (parts.length) box.appendChild(note);
}

function renderLibraryFilters() {
  const box = $("library-filters");
  if (!box) return;
  const refocus = nounCount.keepChip(box);
  box.replaceChildren();
  // Not `libraryItems.length`: activity is unconditionally excluded from
  // the "Everything" view itself (see renderLibrary()'s own comment on
  // why: it would be 93%+ log on a real notebook), so a count that
  // included it disagreed with what pressing the chip actually shows.
  const out = ["activity", "draft", "highlight", "shelved", ...($("library-show-binned")?.checked ? [] : ["archived"])];
  const everything = Object.entries(libraryCounts).reduce((sum, [key, n]) => sum + (out.includes(key) ? 0 : n), 0);
  libraryEverything = everything;
  for (const kind of LIBRARY_KINDS) {
    const count = libraryDockCount.of(kind.key);
    const button = document.createElement("button");
    button.type = "button";
    button.className =
      "library-chip" + (libraryKind === kind.key ? " active" : "");
    button.setAttribute("aria-pressed", String(libraryKind === kind.key));
    //: What the Recycle bin row in Tools and features rings (`recycle-bin`
    //: in app.js's REVEAL_TARGETS).
    button.dataset.kind = button.dataset.chip = kind.key;
    // Activity is not a kind of thing you made ("can the activity button be moved somewhere better"): it is left
    // out of "Everything"'s count above, so `library-chip-activity` puts it at the row's far end past a divider,
    // still one click away in the same bar.
    if (kind.key === "activity") {
      button.classList.add("library-chip-activity");
      button.title = "What you did, not a thing made";
      button.setAttribute("aria-description", "What you did: a record, not a kind of thing you made");
    }
    const icon = document.createElement("span");
    setLabel(icon, kind.icon);
    icon.setAttribute("aria-hidden", "true");
    const label = document.createElement("span");
    setLabel(label, kind.label);
    // The count is on the chip, not discovered by pressing it. A filter you
    // have to try before you learn it is empty is a filter that wastes a click
    // every time: and with five of them that is most of the toolbar.
    const badge = document.createElement("span");
    badge.className = "library-chip-count";
    badge.textContent = count;
    //: A new notebook has nothing made but already has log lines, so "Everything 0"
    //: sat beside "Activity 2" (first-run walk row 14). The record's count says
    //: nothing until there is something it is a record of.
    badge.hidden = kind.key === "activity" && everything === 0;
    button.append(icon, label, badge);
    //: **An empty kind is not offered** (the owner's de-vibecoding pass:
    //: thirteen chips over two rows at 1440, six of them reading 0). The
    //: count above already says a filter is empty before it is pressed; the
    //: next step is not drawing a filter that can only show nothing. Kept in
    //: the row (a class, not a removal) so the active chip, and a kind that
    //: fills while the tab is open, need no second code path; "Everything"
    //: and whichever chip is selected always show.
    //: Nor is a record of what was done beside nothing made: "Activity 2"
    //: by "Everything 0" on a new notebook (L-ui-modernisation-6).
    //: A real boolean: `classList.toggle(name, undefined)` flips instead of forcing, and
    //: `kind.subtab` is undefined on a plain kind, so every chip with items was hidden.
    button.classList.toggle(
      "is-empty",
      Boolean(((count === 0 || kind.subtab) || (kind.key === "activity" && !everything)) && kind.key !== "all" && libraryKind !== kind.key),
    );
    button.addEventListener("click", () => {
      libraryKind = kind.key;
      libraryCurrentPage = 1;
      renderLibraryFilters();
      //: The dock's Create first: the empty state copies its label.
      updateLibraryCreateButton();
      renderLibrary();
    });
    box.appendChild(button);
  }
  //: One chip is no choice: an empty notebook showed "Everything 0" alone over the empty state.
  box.classList.toggle("hidden", !box.querySelector(".library-chip:not(.is-empty):not(.active)"));
  refocus();
}

//: "Custom order" (obj-order.js, lazy): the order a drag or Alt+Arrow left. Until
//: that file has arrived every item ranks the same, so the list keeps the server's order.
function libraryCustomCmp(scope, keyOf) {
  return (a, b) => (window.objOrderRank ? objOrderRank(scope, keyOf(a)) - objOrderRank(scope, keyOf(b)) : 0);
}

//: A chip offers only the sorts that change it (L-ui-modernisation-3253).
librarySorted.offered = () => {
  const select = $("library-sort"), none = { tag: ["recent", "oldest"], activity: ["biggest"] }[libraryKind] || [];
  if (!select) return;
  for (const option of select.options) option.hidden = none.includes(option.value);
  const kept = prefs.get(LIBRARY_SORT_KEY, "recent");
  select.value = !none.includes(kept) ? kept : libraryKind === "tag" ? "biggest" : "recent";
};

function librarySorted(items) {
  librarySorted.offered();
  const sort = $("library-sort")?.value || "recent";
  const copy = [...items];
  if (sort === "az") {
    copy.sort((a, b) => a.title.localeCompare(b.title, undefined, { sensitivity: "base" }));
  } else if (sort === "biggest") {
    // By kind, words, turns or bytes: deliberately not normalised.
    copy.sort((a, b) => (b.size || 0) - (a.size || 0));
  } else {
    copy.sort((a, b) => {
      const cmp = String(a.updated_at).localeCompare(String(b.updated_at));
      return sort === "oldest" ? cmp : -cmp;
    });
  }
  return copy;
}

// Meaning-matched note ids for the Library's current query, or null when the
// Semantic toggle is off (or the query is empty, or the search failed).
//
// **The design question this answers, which is why it came late.**
// The Library mixes notes, documents, chats, images and skills, and only
// *notes* have embeddings: nothing in this app has ever embedded a PDF, a
// conversation or an image. So "semantic search over the Library" has no
// single honest meaning, and the two tempting answers are both wrong: pretend
// everything is searched by meaning (it is not, and the results would quietly
// be keyword results for four of the five kinds), or refuse to offer it at all
// (which is what happened, and left the Library the one search box in the app
// with no meaning option).
//
// The answer taken: **meaning where there is meaning to search, words
// everywhere else, and say so on the control.** A note matches if the semantic
// search returned it *or* its words match; every other kind matches on words,
// exactly as before. Turning the toggle on can therefore only ever *add*
// results, never remove one, which is the property that makes it safe to
// leave on, and the reason the two filters are OR-ed rather than swapped.
//
// Asks `GET /search` (the retrieval engine), the same call the Notes tab's
// own toggle and Find anything make, so the three boxes agree on what a
// question finds. The hits are only read as a set of note ids here, so the
// index holding a binned or archived note (flagged) changes nothing: the
// filter below keeps only rows whose kind is still "note".
let librarySemanticIds = null, librarySemanticQuery = "";

async function refreshLibrarySemantic() {
  const query = ($("library-search")?.value || "").trim();
  const on = $("library-semantic-toggle")?.checked;
  if (!on || !query) {
    librarySemanticIds = null;
    librarySemanticQuery = "";
    return;
  }
  if (query === librarySemanticQuery) return; // already have this one
  //: An answer to words the box no longer holds is dropped, as the server search does.
  const stale = () => ($("library-search")?.value || "").trim() !== query;
  try {
    const found = await apiJson(`/search?q=${encodeURIComponent(clipFor("search", query))}&kind=note&limit=50`);
    if (stale()) return;
    librarySemanticIds = new Set((found.hits || []).map((hit) => hit.id));
    librarySemanticQuery = query;
  } catch {
    // No embedding backend, or the search failed: keyword-only, as the rest of the app falls back without the AI.
    if (stale()) return;
    librarySemanticIds = null;
    librarySemanticQuery = "";
  }
}

// **Cards in reading order.** The card grid was CSS column masonry
// (`column-width: 17rem`), which packs well and reads top to bottom one
// column at a time: under "Newest first" the second newest thing was the
// first card of the *second screenful* of column one, not the card beside the
// newest, and every tag (sorted last) landed in the rightmost column, which
// is how the seeded screen looked (four columns, the fourth all tags). The
// order a sort promises is left to right, then down, as in Finder, Photos and
// every gallery. So the cards are dealt across n columns in order, card i to
// column i mod n: the top row is exactly the n newest, the columns still pack
// their own cards with no row gaps (a note card is up to eight lines and a
// tag card is two, so a row-aligned grid would leave a hole under every tag),
// and the arrow keys can move by one card or by n.
//
// n comes from the grid's own width against the 17rem card the masonry used
// (`CARD_MIN_REM`, notes-list-view.js: Notes' Cards gallery counts by it too, L-ui-modernisation-414),
// so the count of columns at every width is what it was. One column in Rows,
// and below 600, where the phone band has always drawn a single column.
let libraryColumnsShown = 1, libraryColumnsObserver = null;

//: How many columns at least `min` px wide a grid holds: the count last measured at this window's width, kept, as the grid's own width,
//: read while the page is drawn, laid the arriving page out (30 to 69ms at 4x CPU). A grid's observer passes the width it
//: has and re-deals where the count kept is out of date (a sidebar folded meanwhile).
libraryColumnCount.kept = (name, grid, width, min, space) => {
  const at = `${window.innerWidth}|${prefs.rootPx()}`, [was, kept] = prefs.json(name, null) || [];
  if (!width && was === at) return kept;
  if (!(width ||= grid.clientWidth)) return 1;
  const gap = parseFloat(getComputedStyle(grid).columnGap) || space;
  const count = Math.max(1, Math.floor((width + gap) / (min + gap)));
  if (was !== at || kept !== count) prefs.setJSON(name, [at, count]);
  return count;
};

function libraryColumnCount(grid, width = 0) {
  if (libraryView() === "list" || window.innerWidth < 600) return 1;
  //: **A log is one column** (INBOX 426 z, image 89). An activity row is
  //: laid out as a line (when, what, the detail), and the masonry dealt
  //: those lines into 17rem columns: the time and the title took the width
  //: and the detail was left 11px, one letter to a line down the page.
  //: `grid-column: 1 / -1` was the old answer and means nothing to columns
  //: dealt by script, so the Activity chip deals one.
  if (libraryKind === "activity") return 1;
  const rem = prefs.rootPx();
  return libraryColumnCount.kept("libraryColumns", grid, width, CARD_MIN_REM * rem, 1.5 * rem);
}

// Re-deals the cards when the width changes the column count (a resize, the
// sidebar folding, the sub-tab becoming visible after measuring 0 wide), and
// only then: a resize that keeps the count moves nothing.
function watchLibraryColumns(grid) {
  if (libraryColumnsObserver || typeof ResizeObserver !== "function") return;
  // The re-deal waits a frame: rendering inside the callback resizes the
  // grid it observes, which the browser reports as "ResizeObserver loop
  // completed with undelivered notifications".
  // The count is read here, where the page is laid out: read in the frame, it
  // laid out the arriving page on every visit, to find the same count.
  const moved = () => grid.clientWidth && libraryColumnCount(grid, grid.clientWidth) !== libraryColumnsShown;
  libraryColumnsObserver = new ResizeObserver(() => {
    if (moved()) requestAnimationFrame(() => moved() && renderLibrary({ quiet: true }));
  });
  libraryColumnsObserver.observe(grid);
}
