// library-docs-images.js: the Documents list render, its select bar and the images poll, out of library.js (L-world-class-914 size cap).
// Classic script, loaded right before library.js, so top-level order is unchanged.

//: One element with a class and (optionally) text: a document row is a dozen of them. The row and its
//: thumbnail left `renderLibraryDocuments` (0de63553), whose local `mk` they still called.
libraryDocsScroll.el = (tag, cls, text) => {
  const node = document.createElement(tag);
  node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
};

libraryDocsScroll.item = function (doc) {
  const mk = libraryDocsScroll.el;
    const item = document.createElement("li");
    // Reported: "can't rename, multi select, or delete documents in the
    // library subtab" - this row used to be nothing but the Open button
    // below. The tick and the ⋯ menu give it the same three actions a
    // document's card already has in the "All" library view: and,
    // reported again after the first pass, the same *placement*:
    // `libraryCard()`'s article-not-button shape (a button cannot contain
    // another button, which the tick and the kebab both are), the tick
    // sitting inline in the header row, the kebab absolutely positioned
    // and hover/focus-revealed rather than two more permanent controls
    // squeezed in as flex siblings.
    //: Not a button by role (INBOX 433): the title opens it, stretched over
    //: the row (`cardOpener` below), so the tick and the ⋯ are not
    //: controls inside a control.
    const open = document.createElement("article");
    open.className = "doc-list-item";
    Object.assign(open.dataset, { obj: `document:${doc.id}`, objTitle: doc.title || "Untitled" });
    // switchTab first, then open. Reported as "the documents subtab document
    // cards don't even do anything": openDocument() loaded the document
    // correctly, but the Documents *page* stayed hidden behind the Library
    // tab, so from the outside the click did nothing at all.
    const openDoc = () => { switchTab("documents"); openDocument(doc.id); };
    open.addEventListener("click", openDoc);

    const top = mk("div", "doc-list-top");
    const tick = Object.assign(mk("input", "doc-list-tick"), { type: "checkbox" });
    tick.checked = libraryDocsSelection.has(doc.id);
    tick.setAttribute("aria-label", `Select "${doc.title || "Untitled"}"`);
    tick.addEventListener("click", (event) => event.stopPropagation());
    tick.addEventListener("change", () => {
      libraryDocsSelection[tick.checked ? "add" : "delete"](doc.id);
      syncLibraryDocsSelectbar();
    });
    const icon = mk("span", "doc-list-icon");
    const codeKind = loadDocTypeTable.codeKind(doc);
    setLabel(icon, codeKind ? `ph:${codeKind.icon}` : "ph:file-text");
    icon.setAttribute("aria-hidden", "true");
    top.append(tick, icon);

    const body = mk("span", "doc-list-body");
    const title = mk("span", "doc-list-title", doc.title || "Untitled");
    const meta = mk("span", "muted doc-list-meta");
    // Words and when it was last touched, the two facts that tell you which
    // of five similarly-named drafts is the one you meant.
    //: A code file is its lines and its type ("6 lines · JavaScript"), not
    //: its words (1031 CE8; `docSizeText` is the one rule).
    const words = docSizeText(doc, true);
    //: Two spans, so Rows can stand each in a column of its own; the dot between them is the stylesheet's.
    const when = doc.updated_at ? relativeTime(doc.updated_at) : "";
    meta.append(...[words && mk("span", "doc-list-size", words), when && mk("span", "doc-list-when", when)].filter(Boolean));
    //: Named for what the row shows (kind, size, when), as the Library cards are.
    cardOpener(title, openDoc, `${doc.title || "Untitled"}${words ? `, ${words}` : ""}${when ? `, ${when}` : ""}`);
    body.append(title, meta);
    if (!doc.preview) open.classList.add("doc-list-bare");

    // The document's own opening, which is the thing that actually tells four
    // similarly-named drafts apart: a title, a word count and a date do not.
    // Asked for directly: the Documents sub-tab is "boring and should probably
    // have previews". Served by the list endpoint as a flattened 240-character
    // snippet (`routes_documents._preview`) rather than by shipping every
    // document's full text to draw a list.
    //: What follows the title, not the title again: a document's body starts
    //: with its own "# Title" line, so the snippet began with the title the
    //: row prints in bold one line up (`libraryTitleAndPreview`).
    //: A code file's lines are shown as written, its title is a filename (L-documents-165).
    const docPreview = codeKind ? doc.preview || "" : libraryTitleAndPreview(doc.title || "", doc.preview || "", false).preview;
    //: **A page, not a line of grey text** (INBOX 1325, L-documents-54): the heading and the opening lines on a small page,
    //: drawn from the summary the list already has (nothing stored, nothing fetched); `.doc-list-page` in library-lazy.css.
    const page = libraryDocsScroll.thumb(doc, docPreview, Boolean(codeKind));
    if (docPreview) body.append(mk("span", codeKind ? "doc-list-preview doc-list-preview-code" : "doc-list-preview", docPreview));

    // Same three actions `libraryActions()` gives a document's card in the
    // "All" view: kept as its own copy rather than calling that function
    // directly, because its `reload` is hard-coded to `loadLibrary()` (the
    // "All" view's own data), which would leave this list showing a document
    // that was just renamed or deleted until something else refreshed it.
    const menu = kebabMenu(withLibraryCopyActions([
        // **A read-only showcase, not the editor.** Asked for directly:
        // "make a way to view documents in the documents tab in the
        // lightbox." The row's own click already opens the full editor, 
        // this is the quick-look alternative, matching what the lightbox
        // already does for an uploaded PDF or a note attachment. A native
        // document needs no extraction (`GET /documents/{id}` already
        // returns the whole body), so `item.kind`/`item.text` are set
        // straight from the response and `showDocument` (app.js) skips
        // its own fetch entirely when it sees them already filled in.
        makeMenuItem("ph:eye Preview", "View this document without opening the editor", async () => {
          let full;
          try {
            full = await apiJson(`/documents/${doc.id}`);
          } catch (error) {
            toast(error.message || voiceLine("failed", "open that document"), true);
            return;
          }
          openLightbox([{
            filename: full.title || "Untitled",
            id: full.id,
            //: What tells the lightbox this preview has an editor to open
            //:, see `openDocBtn` there. Separate from `id`, which the
            //: lightbox also uses for attachments and uploads.
            documentId: full.id,
            kind: full.file_type === "md" ? "markdown" : "code",
            text: full.content || "",
            addedAt: full.updated_at || "",
            // No file on /media to fetch a URL from, Save reads this
            // directly, the same route the kebab's own "Download .md"
            // item already uses.
            getUrl: () => `/documents/${full.id}/export.md`,
          }], 0);
        }),
        makeMenuItem("ph:pencil-simple Rename", "Rename this document", async () => {
          const next = await promptDialog("Rename this document", doc.title || "", { required: true });
          if (!next) return;
          await renameDocumentWithUndo(doc, next).catch((e) => toast(e.message, true));
          renderLibraryDocuments();
        }),
        ...(window.docSubpagesPiece?.menuItems(doc) || []),
        makeMenuItem("ph:download-simple Download .md", "Save a copy as a markdown file", () => {
          downloadFromApi(`/documents/${doc.id}/export.md`, "document.md");
        }),
        makeMenuItem("ph:trash Delete", "Delete this document", async () => {
          //: The fourth and last door onto the same delete. All four now go
          //: through `deleteDocumentWithUndo`, a delete that is recoverable
          //: from one menu and permanent from another is worse than one that
          //: is permanent everywhere, because it teaches a rule that is false.
          if ((await deleteDocumentWithUndo(doc, true).catch((e) => toast(e.message, true))) === false) return;
          libraryDocsSelection.delete(doc.id);
          renderLibraryDocuments();
        }),
    ], "document", doc.title, doc.id), `Actions for "${doc.title || "Untitled"}"`);
    menu.classList.add("doc-list-menu");
    menu.addEventListener("click", (event) => event.stopPropagation());
    // **Reported: "the documents popup menu in the library subtab gets cut
    // off."** `.library-view-section` (07-whiteboard-misc.css) is
    // `overflow-y: auto`, and `.action-menu`, the shared kebab menu
    // `kebabMenu()` builds: is `position: absolute`, so it is clipped by
    // The escape-to-<body> fix this list needed (it is clipped by
    // `#library-view-media`/`#tab-library` the same way
    // `.library-image-menu-list` was) now lives inside `kebabMenu()` itself,
    // so there is no call here: wiring it twice installs two
    // MutationObservers on one menu, which do the same reparent twice.

    open.append(top, page, body, menu);
    libraryDocsScroll.tree?.decorate(item, open, doc, renderLibraryDocuments);
    item.appendChild(open);
    return item;
};
//: The page thumbnail of a document row, split from `libraryDocsScroll.item`.
libraryDocsScroll.thumb = (doc, docPreview, code = false) => {
  const mk = libraryDocsScroll.el;
  const page = document.createElement("span");
  page.className = "doc-list-page";
  page.setAttribute("aria-hidden", "true");
  const leaf = mk("span", "doc-list-page-leaf");
  const leafLines = mk("span", code ? "doc-list-page-lines doc-list-page-lines-code" : "doc-list-page-lines");
  //: The title is on the card already, so the page is the words alone; a page with none says so.
  leafLines.textContent = docPreview || "Nothing written yet";
  leaf.append(leafLines);
  page.append(leaf);
  //: The document's first picture is the page's cover (L-documents-80): the summary names it, the image loads lazily, and a broken one leaves the text page.
  if (doc.cover) {
    const cover = mk("img", "doc-list-page-cover");
    cover.loading = "lazy";
    cover.decoding = "async";
    cover.alt = "";
    cover.addEventListener("error", () => cover.remove());
    cover.src = doc.cover;
    page.append(cover);
  }
  return page;
};

//: Sub-pages (D14): the tree, its kebab rows, `/subpage` and the breadcrumb, lazy (documents-subpages.js). Fetched as
//: this file loads, so an editor opened without the list still draws its parents.
lazyScript("/js/documents-subpages.js");
async function renderLibraryDocuments() {
  const list = document.getElementById("library-docs-list");
  const empty = document.getElementById("library-docs-empty");
  const noMatch = document.getElementById("library-docs-no-match");
  if (!list) return;
  const needle = (document.getElementById("library-docs-search")?.value || "")
    .trim()
    .toLowerCase();

  let docs = [];
  let scrolled = false;
  list.nextElementSibling?.classList.contains("library-docs-more") && list.nextElementSibling.remove();
  showSkeletons(list, 4, "li");
  renderLibraryView();
  //: The type table names a code card's kind; the library can open before
  //: the Documents tab has asked for it.
  await loadDocTypeTable();
  await lazyScript("/js/documents-subpages.js");
  libraryDocsNewMount();
  try {
    // `q` searches title *and* content server-side (routes_documents.py): 
    // client-side filtering alone could only ever match a title, since a
    // document's body is never sent to the browser in the list view.
    //
    //: Read to the end rather than one page (`apiPagedList`, documents.js).
    //: `GET /documents` returns a page now (INBOX 117), and this list sorts
    //: and pages *client-side* below: on one page of the server's rows,
    //: sorting oldest-first would show the oldest of the newest two hundred
    //: and call it the oldest, and the pager would offer pages that do not
    //: exist. With `q` given the server counts the matches, not the table,
    //: so the loop ends on the size of the search.
    //: With nothing narrowing it (no search, no property, newest first, no page
    //: size), one page and the rest on scroll; any narrowing reads it all.
    libraryDocsScroll.gen++;
    scrolled = !needle && !libraryDocsProperty && libraryDocSort() === "newest" && libraryDocsPageSize === "all" && !libraryDocsScroll.all;
    if (scrolled) {
      const first = await api(`/documents?limit=${libraryDocsScroll.page}`);
      docs = await first.json();
      Object.assign(libraryDocsScroll, { cursor: first.headers.get("X-Next-Cursor"), total: Number(first.headers.get("X-Total-Count")) || docs.length });
      //: A tree needs the whole list (a closed parent hides its children), so a page with a sub-page reads the rest.
      if (docs.some((d) => d.parent_id != null)) {
        scrolled = false;
        libraryDocsScroll.cursor = null;
        docs = await apiPagedList("/documents", DOCUMENTS_PAGE_SIZE);
      }
    } else {
      libraryDocsScroll.cursor = null;
      docs = await apiPagedList(needle ? `/documents?q=${encodeURIComponent(needle)}` : "/documents", DOCUMENTS_PAGE_SIZE);
    }
  } catch {
    list.replaceChildren();
    return surfaceFailed(empty, "your documents", renderLibraryDocuments);
  } finally {
    clearSkeletons(list);
  }
  surfaceRecovered(empty);
  //: Every document, before any filter or page: the first reorder stores this (obj-reorder.js).
  if (!needle) {
    libraryDocsAll = docs;
    if (!scrolled) libraryDocsScroll.total = docs.length;
  } else if (!libraryDocsAll.length) seedLibraryDocsAll();

  //: The property filter's options come from what the *search* left, so the
  //: control offers the properties of the documents on screen rather than of
  //: a list the reader has already narrowed past. Drawn before the rows are
  //: filtered by it, because it is what decides whether the current choice is
  //: still on offer at all.
  renderLibraryDocsPropertyFilter(docs);
  const propertyFiltered = Boolean(libraryDocsProperty);
  if (propertyFiltered) docs = docs.filter(libraryDocsMatchesProperty);
  nounCount.dock("library-docs", scrolled ? libraryDocsScroll.total : docs.length, "document", undefined, libraryDocsScroll.total || docs.length);

  // A reload can drop a document that was ticked (deleted, or filtered out
  // by a new search) - drop it from the selection too, or the bar's count
  // would go on including a row that no longer exists.
  const liveIds = new Set(docs.map((d) => d.id));
  for (const id of [...libraryDocsSelection]) {
    if (!liveIds.has(id)) libraryDocsSelection.delete(id);
  }

  list.replaceChildren();
  const isFilteredEmpty = (Boolean(needle) || propertyFiltered) && !docs.length;
  empty?.classList.toggle("hidden", docs.length > 0 || isFilteredEmpty);
  //: One New document at a time: the empty state's own button is the action
  //: while there is nothing, so the head's copy steps aside (audit 1028 U29).
  document.getElementById("library-docs-new")?.closest(".split-button")?.classList.toggle("hidden", !docs.length && !isFilteredEmpty);
  $("library-docs-new-diagram")?.classList.toggle("hidden", !docs.length && !isFilteredEmpty);
  noMatch?.classList.toggle("hidden", !isFilteredEmpty);
  if (isFilteredEmpty) renderLibraryDocuments.noMatch(noMatch, needle);

  // Sliced after the selection-cleanup above (which has to see every live
  // id, not just the current page) and before the render loop below.
  const pageBar = document.getElementById("library-docs-pagination");
  //: Before paging: see `LIBRARY_DOC_SORTS`. On a copy, because `docs` may be
  //: an array another reader holds.
  docs = [...docs].sort(LIBRARY_DOC_SORTS[libraryDocSort()]);
  //: The tree, collapsed by default (D14), only on the whole list: a search or a property shows its matches flat.
  const tree = !needle && !propertyFiltered ? window.docSubpagesPiece : null;
  libraryDocsScroll.tree = tree;
  if (tree) docs = tree.order(docs);
  if (libraryDocsPageSize === "all" || !docs.length) {
    pageBar?.classList.add("hidden");
  } else {
    const pageSize = Number(libraryDocsPageSize);
    const totalPages = Math.max(1, Math.ceil(docs.length / pageSize));
    libraryDocsCurrentPage = Math.min(Math.max(1, libraryDocsCurrentPage), totalPages);
    const start = (libraryDocsCurrentPage - 1) * pageSize;
    docs = docs.slice(start, start + pageSize);
    pageBar?.classList.remove("hidden");
    document.getElementById("library-docs-page-status").textContent =
      `Page ${libraryDocsCurrentPage} of ${totalPages}`;
    document.getElementById("library-docs-page-prev").disabled = libraryDocsCurrentPage <= 1;
    document.getElementById("library-docs-page-next").disabled = libraryDocsCurrentPage >= totalPages;
  }

  for (const doc of docs) list.appendChild(libraryDocsScroll.item(doc));
  if (scrolled) libraryDocsScroll.watch(list);
  syncLibraryDocsSelectbar();
}

renderLibraryDocuments.noMatch = function (host, needle) {
  //: Which of the two narrowings came up empty, by name: over a list narrowed
  //: twice, "no documents match" does not say which half to undo.
  const [key, value] = libraryDocsProperty.split(LIBRARY_DOC_PROP_SEP);
  const parts = [];
  if (needle) parts.push(`match \u201C${needle}\u201D`);
  if (libraryDocsProperty) parts.push(`have ${key} set to \u201C${value}\u201D`);
  nounCount.noMatch(host, `No documents ${parts.join(" and ")}`, "library-docs-search", libraryDocsProperty ? {
    line: "Nothing fits the search and the property together.",
    action: "Clear search and property",
    reset: () => { libraryDocsProperty = ""; },
  } : {});
};

function syncLibraryDocsSelectbar() {
  const bar = document.getElementById("library-docs-selectbar");
  const count = document.getElementById("library-docs-selected-count");
  if (!bar || !count) return;
  libraryMeta("menu", "document", () => [...libraryDocsSelection], async () => {
    libraryDocsSelection.clear();
    renderLibraryDocuments();
  }, bar);
  const n = libraryDocsSelection.size;
  bar.classList.toggle("hidden", n === 0);
  count.textContent = `${n} selected`;
}

onSurface("library", () => {
  $("library-docs-clear-selection")?.addEventListener("click", () => {
    libraryDocsSelection.clear();
    renderLibraryDocuments();
  });
});

onSurface("library", () => {
  $("library-docs-bulk-delete")?.addEventListener("click", async () => {
    const ids = [...libraryDocsSelection];
    if (!ids.length) return;
    const ok = await confirmDialog(
      `Delete ${nounCount(ids.length, "document")}? This cannot be undone.`
    );
    if (!ok) return;
    let deleted = 0;
    const gone = [];
    for (const id of ids) {
      try {
        await apiJson(`/documents/${id}`, { method: "DELETE" });
        deleted++;
        gone.push(id);
      } catch {
        // counted below, same as the "All" view's own bulk delete
      }
    }
    if (gone.length) {
      pushRoutePairUndo(
        `Deleted ${nounCount(gone.length, "document")}`,
        gone.map((id) => [`/documents/${id}/restore`, "POST"]),
        gone.map((id) => [`/documents/${id}`, "DELETE"]),
        () => renderLibraryDocuments()
      );
    }
    libraryDocsSelection.clear();
    if (deleted) toast(`Deleted ${nounCount(deleted, "document")}.`);
    const failed = ids.length - deleted;
    if (failed) toast(`${nounCount(failed, "document")} couldn't be deleted.`, true, { action: ["Reload the list", renderLibraryDocuments] });
    renderLibraryDocuments();
  });
});

// Every `/media/upload` has ever produced (note, document and whiteboard images share
// the endpoint): "images can be managed (delete, rename etc) in the gallery as well." A file whose bytes
// are gone (deleted from here, or off-disk by hand) leaves a broken-image
// glyph, same guard `libraryCard`'s own thumbnail already uses, but a
// note or whiteboard still referencing a *deleted* url gets its own
// placeholder instead of a broken glyph; see `renderInlineMarkdown`'s own
// image `error` handler and `wbRenderObjects`'s image-object one.
//: The last `GET /media` fetch, so the search box (below) can filter and
//: re-render without a round-trip on every keystroke, the same reasoning
//: the main Library search already uses against `libraryItems`.
let libraryImagesCache = [];

//: **What the gallery last drew**, so a poll that finds nothing new draws
//: nothing new. Reported on 2026-09-09, against both media sub-tabs: "when I
//: expand the ocr text in this image on the image cards in the images library
//: sub tab, it keeps auto closing and scrolling me back to the top", and "the
//: same happens on the text extracted from this file dropdown in the files
//: subtab". The six-second caption poll rebuilt every tile from scratch
//: whether or not anything had changed, so an open `<details>` was replaced
//: by a closed one and the grid's scroll offset went with it: a reader had
//: about six seconds to read a transcription before the app shut it.
//:
//: The signature is the fields a tile actually draws, not the whole payload:
//: `/media` carries timestamps and sizes that move without changing a pixel,
//: and comparing those would make this test always fail, which is the bug
//: again with extra steps.
let libraryImagesSignature = "";
//: INBOX 852: a render only paints if it is still the newest (a press that
//: lands while an older fetch is out would otherwise let the older answer
//: redraw the grid after the newer one), and a sub-tab switch repaints from
//: the cache at once when there is one, so the previous kind's tiles are never
//: on screen under the new heading while the fetch is out.
let libraryImagesGen = 0, libraryImagesLoaded = false;
function libraryImagesFingerprint(rows) {
  return JSON.stringify(
    (rows || []).map((row) => [
      row.url,
      row.name,
      row.caption || "",
      row.ocr_text || "",
      row.vision_ocr_text || "",
      row.usage_count ?? null,
    ]),
  );
}

// Captioning runs on a background thread after upload (routes_files.py): 
// the gallery only ever showed the caption once something re-fetched
// `/media`, and nothing did that on its own. Reported directly: a caption
// "doesn't work" at the time, then is there after reopening the app later, 
// it worked all along, the UI just never looked again. Runs only while the
// Image Gallery is the visible sub-tab (started/stopped by the sub-tab
// click handler below); skips a poll while a caption or rename field is
// mid-edit so a silent re-render can't wipe out unsaved typing.
//:
//: **Not a fixed six seconds.** Each look fetches every page of `/media` and
//: `/files/gallery`, and a caption may never come (no vision model). The
//: jobs stream (`/jobs/stream`, routes_tasks.py) does carry captions, but
//: only Settings, Running jobs opens it (chat-tasks.js), and a second held
//: stream for the gallery is more than this needs. So a hidden window is
//: not looked at, and each look that changed nothing doubles the wait, to a
//: minute; a change puts it back to six seconds.
let libraryImagesPollTimer = null;
function startLibraryImagesPoll() {
  stopLibraryImagesPoll();
  const poll = (libraryImagesPollTimer = { idle: 0 });
  const look = async () => {
    if (!document.hidden && !document.querySelector(".library-image-caption-input, .library-image-rename-input")) {
      const before = libraryImagesSignature;
      await renderLibraryImagesGallery({ ifUnchanged: "skip" });
      poll.idle = libraryImagesSignature === before ? poll.idle + 1 : 0;
    }
    if (libraryImagesPollTimer === poll) poll.id = setTimeout(look, Math.min(6000 * 2 ** poll.idle, 60000));
  };
  poll.id = setTimeout(look, 6000);
}
function stopLibraryImagesPoll() {
  clearTimeout(libraryImagesPollTimer?.id);
  libraryImagesPollTimer = null;
}

//: Icon and type label for a non-image upload's tile. Deliberately reads
//: the *url* rather than a stored mime: `MediaUpload` has never carried one
//: (it stores a filename and nothing about content type), and the extension
//: is what the allowlist that let the file in already validated.
//: **What counts as an image**, in one place. The gallery tile code already
//: had this test inline (a PDF rendered as an `<img>` decodes to nothing and
//: the tile deletes itself, see `filterLibraryImagesGallery`), and the
//: Images/Files split needs exactly the same answer. Two copies of it would
//: be two chances for a `.heic` to be an image in one and a file in the other.
function isImageUrl(url) {
  //: Asked for directly: "make sure all image file types are sorted into the
  //: image gallery". The list was the eight this app's own upload input
  //: happened to accept, so anything arriving by another route, dragged from
  //: a phone export, attached to a note, restored from a backup, was an
  //: image the Files tab held. `.heic`/`.heif` are what a phone actually
  //: writes, `.tif`/`.tiff` what a scanner does, and `.jfif` is what some
  //: Windows tools still save a JPEG as. Widening the test is safe in the
  //: direction that matters: the gallery already deletes a tile whose `<img>`
  //: decodes to nothing (`filterLibraryImagesGallery`), so a browser that
  //: cannot render a HEIC drops it rather than showing a broken frame, while
  //: one that can shows it where it belongs.
  //:
  //: The extension is read up to a `?` or `#` rather than to the end of the
  //: string, because an Attachment's url can carry a cache-busting query and
  //: an anchored test called that a non-image. Written as a fixed alternation
  //: with a single optional group, not a `[…]+$` run, which is the
  //: polynomial-backtracking shape CodeQL has already caught in this repo.
  return /\.(png|jpe?g|jfif|gif|webp|avif|bmp|ico|svg|heic|heif|tiff?|apng)(?:[?#]|$)/i.test(
    url || "",
  );
}

//: **Preview art or type icon, the viewer's choice.** Asked for: "make it
//: togglable to change between filetype and previews".
//:
//: Persisted in `localStorage` rather than in preferences: it is a way of
//: looking at one list, like the notes rows/cards toggle beside it in the same
//: kind of control, not a setting about the notebook. It also costs no
//: round-trip, so the grid does not flicker into the wrong mode on load.
//:
//: Applied as a class on the grid and resolved entirely in CSS. The tiles
//: already contain both the page render and the glyph, the render simply
//: covers the glyph: so switching modes is a matter of whether the cover is
//: painted, and nothing has to be rebuilt, refetched or re-laid-out.
const LIBRARY_MEDIA_VIEW_KEY = "library-media-view";
let libraryMediaView = prefs.get(LIBRARY_MEDIA_VIEW_KEY, null) === "type" ? "type" : "preview";

function applyLibraryMediaView() {
  const grid = document.getElementById("library-images-grid");
  if (grid) grid.classList.toggle("show-file-types", libraryMediaView === "type");
  //: **Files are rows, images are tiles.** Asked for directly: "the card
  //: format is difficult with files as they can be quite long and large, a
  //: single image or ocr caption doesnt fit them." A tile is the right shape
  //: for a picture, whose content *is* the thumbnail; it is the wrong shape
  //: for a document, whose content is a name, a description, a size, a page
  //: count and a list of the notes it is used in, a card either truncates
  //: all of that or grows to a different height than its neighbours. The
  //: grid keeps one class and the CSS does the rest, so both sub-tabs keep
  //: rendering through the one builder.
  if (grid) grid.classList.toggle("library-file-rows", libraryMediaKind === "files");
  //: **Hidden on Images, where it would do nothing.** Reported: "the one in
  //: the image subtab doesnt do anything", correct, and it never could. The
  //: toggle chooses between a file's rendered first page and its type glyph,
  //: and an image tile is an `<img>` of the picture itself: it has no
  //: `.library-file-page` to hide and no glyph underneath to reveal. A control
  //: that is present and inert is worse than one that is absent, because it
  //: invites the click that teaches you it is broken.
  const viewToggle = document.querySelector(".library-media-view");
  viewToggle?.classList.toggle("hidden", libraryMediaKind !== "files");
  const preview = document.getElementById("library-media-view-preview");
  const type = document.getElementById("library-media-view-type");
  preview?.classList.toggle("active", libraryMediaView === "preview");
  preview?.setAttribute("aria-pressed", String(libraryMediaView === "preview"));
  type?.classList.toggle("active", libraryMediaView === "type");
  type?.setAttribute("aria-pressed", String(libraryMediaView === "type"));
}

function setLibraryMediaView(mode) {
  libraryMediaView = mode === "type" ? "type" : "preview";
  prefs.set(LIBRARY_MEDIA_VIEW_KEY, libraryMediaView);
  applyLibraryMediaView();
}

onDomReady(() => onSurface("library", () => {
  document
    .getElementById("library-media-view-preview")
    ?.addEventListener("click", () => setLibraryMediaView("preview"));
  document
    .getElementById("library-media-view-type")
    ?.addEventListener("click", () => setLibraryMediaView("type"));
  applyLibraryMediaView();
}));

//: Which of the two media sub-tabs is showing. Not persisted: it is a place
//: in the Library, and the sub-tab strip already says which one you are on.
let libraryMediaKind = "images";

const LIBRARY_MEDIA_COPY = {
  images: {
    title: "Images",
    icon: "ph ph-images-square ph-lead",
    emptyTitle: "No images yet",
    emptyBody: "Paste, drop, or attach one to a note and it shows up here.",
    search: "Search filenames, captions and text found in images…",
    searchName: "Search the images",
  },
  files: {
    title: "Files",
    icon: "ph ph-file-text ph-lead",
    emptyTitle: "No files yet",
    emptyBody:
      "Drop a PDF or a document into a note, or use Upload above, and it shows up here.",
    search: "Search filenames and text found in files…",
    searchName: "Search the files",
  },
};

function setLibraryMediaKind(kind) {
  libraryMediaKind = kind === "files" ? "files" : "images";
  //: The view toggle only means something on Files, so it appears and
  //: disappears with the sub-tab, see `applyLibraryMediaView`.
  applyLibraryMediaView();
  const copy = LIBRARY_MEDIA_COPY[libraryMediaKind];
  const title = $("library-media-title");
  if (title) title.textContent = copy.title;
  const icon = $("library-media-empty-icon");
  if (icon) icon.className = copy.icon;
  const emptyTitle = $("library-media-empty-title");
  if (emptyTitle) emptyTitle.textContent = copy.emptyTitle;
  const emptyBody = $("library-media-empty-body");
  if (emptyBody) emptyBody.textContent = copy.emptyBody;
  const search = $("library-images-search");
  //: The name too: Files shares this field and was announced as "Search
  //: the image gallery" (INBOX 479).
  if (search) {
    search.placeholder = copy.search;
    search.setAttribute("aria-label", copy.searchName);
  }
  // The upload button offers what this sub-tab is *for*. It still accepts
  // both: a person who picks a PDF on the Images tab gets the PDF, it just
  // appears under Files: because refusing a file the app can store would be
  // worse than filing it somewhere they then have to look.
  //: The read filter is a Files idea. An image is not "unread" in any sense a
  //: person means: dividing pictures by whether OCR happened to have run on
  //: them would be a control that answers a question nobody asked.
  const readFilter = $("library-media-read");
  if (readFilter) {
    readFilter.classList.toggle("hidden", libraryMediaKind !== "files");
    if (libraryMediaKind !== "files") readFilter.value = "all";
  }
  //: And the kind-of-picture filter is an Images idea: a PDF is neither a
  //: sketch nor an uploaded image in the sense that menu means.
  const originMenu = $("library-media-origin-menu");
  if (originMenu) {
    originMenu.classList.toggle("hidden", libraryMediaKind === "files");
    if (libraryMediaKind === "files") originMenu.open = false;
  }
  const input = $("library-images-upload-input");
  if (input) {
    input.accept =
      libraryMediaKind === "files"
        ? "application/pdf,text/plain,text/markdown,text/csv,application/json"
        : "image/png,image/jpeg,image/gif,image/webp,image/avif,image/bmp,image/x-icon,image/heic,image/heif,image/tiff,image/apng";
  }
}

//: **One way to jump to a stored file**, used by the palette, the graph and
//: the Connections dialog. It exists because the media view became *two*
//: sub-tabs: `querySelector('[data-target="library-view-media"]')` now
//: matches both and returns Images, so every one of those jumps would have
//: landed a PDF on the Images tab and shown "no match".
//:
//: The sub-tab is clicked rather than switched by hand for the same reason
//: those call sites already clicked it: the strip's own handler owns the
//: active class, the aria-selected state and the lazy render, and this app
//: has already learned once that re-implementing three of those is how they
//: drift.
function focusLibraryFile(name, url) {
  switchTab("library");
  const kind = isImageUrl(url) ? "images" : "files";
  document
    .querySelector(`#library-subtabs button[data-media-kind="${kind}"]`)
    ?.click();
  const search = $("library-images-search");
  if (search) {
    search.value = name || "";
    search.dispatchEvent(new Event("input", { bubbles: true }));
  }
}
window.focusLibraryFile = focusLibraryFile;

function mediaFileIcon(url) {
  const ext = url.split(".").pop().split(/[?#]/)[0].toLowerCase();
  const map = {
    pdf: "ph-file-pdf", doc: "ph-file-doc", docx: "ph-file-doc",
    xls: "ph-file-xls", xlsx: "ph-file-xls", csv: "ph-file-csv",
    ppt: "ph-file-ppt", pptx: "ph-file-ppt",
    txt: "ph-file-text", md: "ph-file-md", json: "ph-file-code",
    zip: "ph-file-archive",
  };
  return map[ext] || "ph-file";
}

//: The muted "TYPE · SIZE · pages · added" strip under a file's name. Every
//: part is omitted when it is not known rather than shown empty or as a zero,
//: since "0 B" and ", " are both claims this list cannot make honestly.
//: **One line of facts, dot separated, built once.** The Files rows had this
//: shape inline; the Links rows now want the same one (the owner, 2026-09-13:
//: "redesign the links cards/rows ... to make them look nicer and more
//: modern"), and a second copy of a loop that inserts separators is how two
//: lists end up disagreeing about what a separator is. `extraClass` because
//: the two lines sit in different layouts and the row needs a handle of its
//: own for the column it lives in.
function metaLine(parts, extraClass = "") {
  const line = document.createElement("div");
  line.className = extraClass ? `library-file-meta ${extraClass}` : "library-file-meta";
  for (const [index, part] of parts.filter(Boolean).entries()) {
    if (index) {
      const dot = document.createElement("span");
      dot.className = "library-file-meta-sep";
      dot.textContent = "·";
      line.appendChild(dot);
    }
    const span = document.createElement("span");
    span.textContent = part;
    line.appendChild(span);
  }
  return line;
}

function fileMetaLine(image, usage) {
  const parts = [];
  parts.push(mediaFileKind(image.original_name || image.url || ""));
  const size = formatFileSize(image.size_bytes);
  if (size) parts.push(size);
  if (image.page_count) parts.push(nounCount(image.page_count, "page"));
  parts.push(usage);
  return metaLine(parts);
}

//: What a person calls a link: the site it is on. A bookmark row showed the
//: whole address under its title, which on a real bookmark
//: ("…/a/very/long/path?with=a&query=string") is a line of machine text under
//: a line of human text, at the same rank. The host is what identifies a link
//: in every browser's own bookmark list, the rest of the address is still on
//: the row's tooltip and is what the title opens.
function bookmarkAddress(url) {
  const raw = String(url || "").trim();
  try {
    //: A bookmark may have been saved without a scheme ("example.com"), which
    //: `new URL` rejects rather than guesses at, so the guess is made here and
    //: the raw string is the answer if even that fails.
    const parsed = new URL(/^[a-z][a-z0-9+.-]*:/i.test(raw) ? raw : `https://${raw}`);
    const rest = `${parsed.pathname}${parsed.search}`;
    const host = parsed.host.replace(/^www\./, "");
    //: What "By site" groups on. A link with no host (mailto:, tel:, file:)
    //: would otherwise be a section named by its own address.
    const scheme = parsed.protocol.slice(0, -1);
    return {
      site: host || (scheme === "mailto" ? "Email" : scheme),
      host: host || raw,
      //: "/" is not a fact about a link, it is what every address ends up with
      //: when it names a site rather than a page.
      rest: rest === "/" ? "" : rest,
    };
  } catch {
    return { site: raw, host: raw, rest: "" };
  }
}

function mediaFileKind(url) {
  const ext = url.split(".").pop().split(/[?#]/)[0].toLowerCase();
  return (ext || "file").toUpperCase();
}

//: One call for "read this file with the models", whichever table the row
//: came from. A `MediaUpload` has three endpoints (`/media/{id}/caption`,
//: `/ocr`, `/vision-ocr`); an `Attachment` has one that takes the kind
//: (`/files/{id}/analyse`), because that side was built after it was clear
//: the three differ only in which column they write. The tile does not care:
//: it asks for a kind and gets the updated row back either way.
//:
//: Asked for directly: "the files tab needs vision model and ocr model
//: caption and text extraction… the text and analysis needs to be accessible
//: to the ai models and modifyable by the user."
// --- The OCR workspace (three panes) -------------------------------------
//
// Asked for with three screenshots of Baidu's Unlimited-OCR: "for the
// document ocr I want smth like this". The reading this app already did was
// a paragraph under a thumbnail, you could read it, but not *check* it:
// nothing said which part of the page a line came from, and a wrong line was
// a wall of text to re-type rather than a row to fix.
//
// The two halves that make it checkable are the overlay and the list, and
// they are one selection: clicking a box scrolls to its text, clicking a row
// highlights its box. Boxes are fractions of the image (core/ocr.py), so the
// overlay is a percentage-positioned layer over the `<img>` and stays right
// at any panel width, which is why nothing here reads `naturalWidth`.
//: **The tool row's own state** (INBOX 717), in one object rather than eight
//: top-level names (tests/test_global_scope_ratchet.py): the section last
//: selected, whether the remembered reader was applied, the reading menu's
//: last arguments, the row's fit frame and observer, the two menus' rebuild
//: keys, the last page range asked for, and whether Tesseract is installing.
const ocrUi = {
  activeRegion: null,
  readerPicked: false,
  more: { canEdit: false, canAdd: false },
  dockFrame: 0,
  dockObserver: null,
  //: The step the dock last fitted at, and for which width and content: an
  //: open at the same size starts there (WORLD_CLASS_PLAN 28.4 row 9).
  dockFit: { key: "", step: 0 },
  toolsMenuKey: "",
  lastRange: "",
  readMenuKey: "",
  installing: false,
  //: Which file `ocrWorkspacePages` was counted for (`ocrBuildPageRail`).
  pagesFor: "",
  //: A PDF's own bookmarks by file (`pdf-info`'s `outline`), the rail's Contents.
  outlines: new Map(),
};
let ocrWorkspaceImages = [], ocrWorkspaceCurrent = null, ocrWorkspaceRegions = [];
//: Which page of a multi-page document is on the stage, and how many there
//: are. 0/1 for an image, which is a one-page document with no rail.
let ocrWorkspacePage = 0, ocrWorkspacePages = 1;
//: **Whether that count is a fact or a placeholder.** `ocrWorkspacePages`
//: starts at 1 for a document of unknown length, which is indistinguishable
//: from a document that really has one page, and the two want opposite
//: answers: "scroll cannot be honoured yet, wait for the count" against
//: "scroll cannot be honoured at all, say so". Set when a region response
//: brings the count back.
let ocrPagesKnown = false;
//: page index -> `{caption, caption_model}` for the document on the stage.
//: Filled from the `page-reads` response (which carries a page's description
//: on the same row as its reading), cleared and refilled on every page load so
//: it can never describe the previous document's page 3.
const ocrPageCaptions = new Map();

function ocrIsPdf(image) {
  return Boolean(image) && /\.pdf$/i.test(image.original_name || image.filename || "");
}
