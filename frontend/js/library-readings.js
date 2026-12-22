// library-readings.js: the lightbox items and file reading summary, out of library.js (L-world-class-914 size cap).
// Classic script, loaded right before library.js, so top-level order is unchanged.

//: The gallery's rows in the shape `openLightbox` wants.
//:
//: Extracted from the tile's own click handler when Phase 7.5 gave the Files
//: row a second way in ("Open reading"). Two copies of this mapping would be
//: two chances for the two doors to open subtly different dialogs, and the
//: comments below are precisely the kind of hard-won detail that gets copied
//: once and then diverges.
function libraryLightboxItems(images) {
  return images.map((i) => ({
    filename: i.original_name,
    getUrl: () => mediaSrc(i.url),
    // The one caller with a real *MediaUpload* row, so the lightbox's
    // id-gated actions (rename/describe/OCR/delete) only ever appear
    // here: every other caller has a url and nothing else, and a
    // button guaranteed to 404 is worse than no button. `i._isAttachment`
    // (Attachment rows this gallery also lists now, see
    // renderLibraryImagesGallery) is the same case: `i.id` is real,
    // but it names a row in a different table with none of those
    // actions, so it must stay unset here for exactly the reason this
    // comment already gives.
    id: i._isAttachment ? undefined : i.id,
    // Asked for directly: "if clicking on an image to view expand it in
    // the lightbox…can the captions and ocr accompany it somehow??"
    // The tile is the one place these are too small to read.
    caption: i.caption || "",
    //: Both readings, from app.js's one reader of a media row: a picture that
    //: has been read twice shows the second reading under the first, the way
    //: this file's own card fold already does. See `lightboxReadingsFor`.
    ...lightboxReadingsFor(i),
    addedAt: i.created_at || "",
    busy: MediaBusy.keyOf(i),
    takenAt: i.date_taken || "",
    lat: i.gps_lat,
    lon: i.gps_lon,
  }));
}

//: **Which rows are holding a reading open.** Reported on 2026-09-09, against
//: both media sub-tabs, after the poll's own signature check had already
//: landed: "the text extracted from this file disclosure closes itself when
//: the reader scrolls to the bottom of the text", and the same for "text in
//: this image" on the Images tab.
//:
//: Measured rather than reasoned. With the disclosure open and the list
//: scrolled to 240, a caption written in the background (which is what the
//: six-second poll exists to notice) rebuilt every tile: 9 rebuilds, and the
//: fold came back closed, because nothing remembered it. The signature check
//: only ever covered the case where nothing changed; a poll that finds a real
//: change still rebuilds, and then the fold a reader is holding open is gone.
//: Six seconds is also about how long it takes to reach the bottom of a page
//: of text, which is why the report reads as "when I scroll to the bottom".
//:
//: It carries the Images tab's on-demand reading panel too (see
//: `revealReading`), which is mounted rather than folded and needs the same
//: memory for the same reason.
//:
//: Keyed by `mediaRowKey`, not by `image.id`: an `Attachment` and a
//: `MediaUpload` have separate id sequences and both kinds are rendered into
//: this one grid, so `id` alone names two different rows.
const openRowReadings = new Set();

//: How far down its own text each open reading was scrolled. Restoring the
//: fold without this puts the reader back at line 1 of sixty, which is the
//: same complaint one step further in ("it keeps ... scrolling me back to the
//: top"). Written on the reading's own scroll, read back on the next build.
const readingScrollTops = new Map();

function buildFileReadingSummary(image, summary, images) {
  const holder = document.createElement("div");
  holder.className = "library-file-reading";
  if (!summary) {
    //: Not read yet is a state, not an absence, and the offer that goes with
    //: it is "read it", which the row's own strip already carries, so this
    //: says the state and stops.
    const empty = document.createElement("p");
    empty.className = "library-file-summary muted text-sm library-image-ocr-empty";
    empty.textContent = "Nothing has been read from this file yet";
    holder.appendChild(empty);
    return holder;
  }
  //: **One line of facts, the reading, one way in** (INBOX 279, the owner: "I
  //: want you to better redesign the content in the text extracted from this
  //: file dropdown in the files subtab").
  //:
  //: Measured at 1440 on a fourteen-page reading before this: opening the
  //: disclosure added 102.3px to the row and drew four ranks inside it, the
  //: first sentence (18px), the two numbers (18px), a full-width "Show the
  //: whole reading" bar (32.8px) and an "Open reading" button (28px). Two of
  //: those four are controls, and both of them answer the same question the
  //: fold above them has already been asked. What is missing from the list is
  //: the reading.
  //:
  //: So the block is the numbers, the reading, and one way to the page-by-page
  //: view. The first sentence goes because the reading itself is now on screen
  //: and starts with it; the inner disclosure goes because a fold inside a
  //: fold is the same gesture twice, and the whole point of the outer one is
  //: to be where the text is (reported once already: "a person who opens a
  //: 'Text extracted from this file' field expects to read the text there").
  const head = document.createElement("div");
  head.className = "library-file-reading-head";
  const meta = document.createElement("p");
  meta.className = "muted text-sm library-file-summary-meta";
  meta.textContent = summary.facts.join("  ·  ");
  const open = document.createElement("button");
  open.type = "button";
  open.className = "ghost small library-file-open-reading";
  setLabel(open, "ph:book-open-text Open reading");
  //: Distinct from the strip's "Open reader" beside it, and the titles have to
  //: say how: this opens the *document* with its reading under it (the
  //: lightbox), that opens the workspace where a page is read, corrected and
  //: re-read. Both were asked for; neither replaces the other.
  open.title = "Open the file with its reading";
  open.setAttribute("aria-description", "Open the file with its reading, page by page");
  open.addEventListener("click", (event) => {
    event.stopPropagation();
    //: The same items the tile's own click builds, so both doors open the same
    //: dialog: and `focusReading`, which scrolls the panel under the page
    //: into view and starts on the first page that has a reading. Without it
    //: the reading is below the fold on a tall document, which is the whole
    //: complaint this item is answering.
    openLightbox(libraryLightboxItems(images), images.indexOf(image), { focusReading: true });
  });
  //: **The whole reading, out of the app in one press** (the owner,
  //: 2026-09-21: "there should be a way to copy all extracted text in a
  //: document in the ocr workspace and files subtab"). The box below scrolls,
  //: so selecting a forty page reading by hand means dragging through a
  //: capped window, which is the gesture this replaces. It sits beside Open
  //: reading because both are what you do *with* the text once you have read
  //: the numbers above them, and it uses the app's own copy icon rather than
  //: a typed glyph (`tests/test_no_glyph_icons.py`).
  const copy = document.createElement("button");
  copy.type = "button";
  copy.className = "ghost small library-file-copy-reading";
  setLabel(copy, "ph:copy Copy text");
  copy.title = "Copy everything read from this file";
  copy.addEventListener("click", (event) => {
    event.stopPropagation();
    copyToClipboard(mediaReading(image).replace(/\f/g, ""), copy);
  });
  //: The two controls travel together on the right, with the facts on the
  //: left (the owner, 2026-09-21: "move the files tab row copy text button
  //: next to the open readinf button on the right"). The head is
  //: `space-between`, so three children put Copy in the middle of the row on
  //: its own, which reads as a third column rather than as one of a pair.
  const headActions = document.createElement("div");
  headActions.className = "row library-file-reading-actions";
  headActions.append(copy, open);
  head.append(meta, headActions);
  //: **A reading column, not a code box** (INBOX 827, L1). Body size and a 1.6
  //: line height in a measure a person reads, each page under its own "Page N"
  //: mark when the reading came page by page (the server joins pages with a form
  //: feed), up to half the window with a fade where more waits, and a find box
  //: once the text scrolls. The box is capped, so a forty-page scan is a scroll
  //: rather than a column that pushes every other row off the page.
  const fullText = document.createElement("div");
  fullText.className = "library-file-reading-text";
  fullText.tabIndex = 0;
  fullText.setAttribute("role", "region");
  fullText.setAttribute("aria-label", `Text read from ${image.original_name || "this file"}`);
  //: Untrimmed: a page nobody has read is an empty part, so the marks after it keep their numbers.
  const pages = (image.vision_ocr_text || image.ocr_text || "").split("\f").map((part) => part.trim());
  pages.forEach((pageText, index) => {
    if (!pageText) return;
    if (pages.length > 1) {
      const mark = document.createElement("p");
      mark.className = "library-file-page-mark";
      mark.textContent = `Page ${index + 1}`;
      fullText.appendChild(mark);
    }
    const body = document.createElement("p");
    body.className = "library-file-page-text";
    body.textContent = pageText;
    fullText.appendChild(body);
  });
  fullText.addEventListener("scroll", () => {
    readingScrollTops.set(mediaRowKey(image), fullText.scrollTop);
    fullText.classList.toggle("is-at-end", fullText.scrollTop + fullText.clientHeight >= fullText.scrollHeight - 2);
  });
  //: After layout, not now: this element is built before it is in the
  //: document, so it has no scroll height yet and `scrollTop` would be
  //: dropped on the floor. One frame is enough, the tile is appended
  //: synchronously in the same task.
  const savedScroll = readingScrollTops.get(mediaRowKey(image)) || 0;
  requestAnimationFrame(() => {
    if (savedScroll > 0) fullText.scrollTop = savedScroll;
    fullText.classList.toggle("is-at-end", fullText.scrollTop + fullText.clientHeight >= fullText.scrollHeight - 2);
    //: Find only earns its row when the text scrolls.
    if (fullText.scrollHeight > fullText.clientHeight + 1 && !holder.querySelector(".library-file-find")) {
      holder.insertBefore(LinkShelf.readingFind(fullText), fullText);
    }
  });
  fullText.addEventListener("click", (event) => event.stopPropagation());
  holder.append(head, fullText);
  return holder;
}

// Folded in whole from library-media-select.js (L-general-111: the boards pack's request count); nothing below runs before this file loads.
// the Library's media rows: their keys, delete endpoints, and the select bar's
// bulk delete. Moved out of library.js whole for the size cap (L624); loads just before it, and nothing here runs at load.

function mediaRowKey(image) {
  const kind = image._isAttachment ? "attachment" : "media";
  return `${kind}:${image.id}`;
}

//: The one place that knows where each kind of row is deleted, so the tile's
//: own Delete and the bulk bar cannot drift apart.
function mediaRowDeleteEndpoint(image) {
  if (image._isAttachment) return `/files/${image.id}`;
  return `/media/${image.id}`;
}

//: A deleted Library file in the undo kit's shape (INBOX 898): the server kept
//: its row and bytes under `gone.undo_token`.
function libraryMediaBinItem(image, endpoint, gone) {
  return { del: [endpoint, "DELETE"], restore: `${image._isAttachment ? "/files" : "/media"}/restore`, token: gone.undo_token };
}

//: What shows the Library's files, drawn again after a delete's Undo or Redo.
const libraryMediaRepaint = (notesToo) => async () => {
  await renderLibraryImagesGallery();
  if (notesToo) loadEntries().catch(() => {});
};

function syncLibraryMediaSelectbar() {
  const bar = document.getElementById("library-media-selectbar");
  const count = document.getElementById("library-media-selected-count");
  if (!bar || !count) return;
  //: Only uploads carry the three; a file attached to a note is filed with its note.
  libraryMeta("menu", "media", () => [...libraryMediaSelection.values()].filter((row) => !row._isAttachment).map((row) => row.id), async () => {
    clearLibraryMediaSelection();
  }, bar);
  const n = libraryMediaSelection.size;
  bar.classList.toggle("hidden", n === 0);
  //: Not `body:has(#library-media-selectbar)`: it restyled every tile on any page change (INBOX 1716).
  document.body.classList.toggle("library-media-selecting", n > 0);
  count.textContent = `${n} selected`;
}

function clearLibraryMediaSelection() {
  libraryMediaSelection.clear();
  for (const tick of document.querySelectorAll(".library-tile-tick")) tick.checked = false;
  syncLibraryMediaSelectbar();
}

async function bulkDeleteLibraryMedia() {
  const rows = [...libraryMediaSelection.values()];
  if (!rows.length) return;
  const answer = await confirmDialog(
    `Delete ${rows.length} selected item${rows.length === 1 ? "" : "s"}?\n\n` +
      `${GO_TO_BIN.promise(rows.length)} Until then, any note or board still showing one has a "deleted" placeholder instead.`,
    {
      checkbox: {
        label: "Also remove them from the notes that show them",
        title: "Take the images out of the notes",
        description: "Takes the ![image](…) out of every note that embeds these files. Links to them are left alone.",
        checked: true,
      },
    },
  );
  if (!answer.ok) return;
  const kept = [];
  for (const image of rows) {
    const endpoint = `${mediaRowDeleteEndpoint(image)}${answer.checked ? "?strip_references=true" : ""}`;
    const gone = await apiJson(endpoint, { method: "DELETE" }).catch((err) =>
      toast(err.message, true)
    );
    if (!gone) continue; // refused, and said so: the tile and its tick stay
    kept.push(libraryMediaBinItem(image, endpoint, gone));
    libraryMediaSelection.delete(mediaRowKey(image));
    const idx = libraryImagesCache.indexOf(filterLibraryImagesGallery.live(image));
    if (idx !== -1) libraryImagesCache.splice(idx, 1);
  }
  pushTokenUndo(rows.length === 1 ? `Deleted “${rows[0].original_name}”` : `Deleted ${nounCount(kept.length, "file")}`, kept, libraryMediaRepaint(answer.checked),
    `Moved ${rows.length === 1 ? `“${rows[0].original_name}”` : nounCount(kept.length, "file")} to the bin.`, { also: GO_TO_BIN });
  syncLibraryMediaSelectbar();
  filterLibraryImagesGallery();
  if (answer.checked) loadEntries().catch(() => {});
}
