// library-ocr-pages.js: OCR document readings, page captions and page loads, out of library.js (L-world-class-914 size cap).
// Classic script, loaded right before library.js, so top-level order is unchanged.

//: **What the app knows about this document, page by page, in page order.**
//:
//: Reported (INBOX 314), verbatim: *"I could scroll through the pages and the
//: ocr extracted text would scroll and if I clicked on a specific text setcion,
//: it would go to that page scroll wise on the pdf. but now I can only view the
//: extracted text on a single page"*.
//:
//: Both halves of that were already built, and both were unreachable for the
//: reader he was using. The panel is page-linked through each row's
//: `data-page` (`ocrWireRegionJump` takes you to it, `ocrRevealRegionsForPage`
//: follows the page you scroll to), but the list it worked on was built one of
//: two ways: the stored reading of *every* page, which is what he remembers,
//: **or** the regions of the page on screen, whenever the reader returned any.
//: Tesseract returns some for every page, so the second branch always won,
//: every row in the list belonged to the page already in front of him, there
//: was nothing to scroll, and a click could only ever ask for the page it was
//: already on. Measured before the change with a fake reader standing in for
//: Tesseract (`scratchpad/ui-sweeps/ocrscroll.js`): scrolled to page 4 of 6,
//: the panel held 3 rows, all of page 4, and no row of any other page to click.
//:
//: So it is one list rather than a choice between two: every page the app has
//: something for, in order, and where that page is the one on screen its own
//: sections stand in for the summary, so the boxes on the picture keep their
//: rows. A page has something when it has been read, described, or looked at
//: with an optical reader (`regions_text`, see `PageRead.regions`).
function ocrDocumentReading(body, storedPages, storedMessage) {
  const here = Number(body.page) || 0;
  //: Only a *positioned* reading of the page on screen replaces that page's
  //: summary. A reading-derived list has no boxes and is already what the
  //: stored panel for that page says, so letting it in would list the page
  //: twice.
  const live = body.source === "tesseract" ? body.regions || [] : [];
  const byPage = new Map();
  for (const entry of storedPages) byPage.set(Number(entry.page) || 0, entry);
  const pages = [...new Set([...byPage.keys(), ...(live.length ? [here] : [])])].sort(
    (a, b) => a - b
  );
  if (!pages.length) return body;
  const regions = [];
  for (const number of pages) {
    if (number === here && live.length) {
      for (const region of live) {
        //: `whole: false`: these are sections of a page, which is what lets
        //: the row keep its section number and its box.
        regions.push({ ...region, page: number, whole: false });
      }
      continue;
    }
    const entry = byPage.get(number);
    regions.push({
      kind: "text",
      //: The page's own reading first: a transcription somebody asked for is
      //: a better answer than what an optical reader saw in passing, and only
      //: one of the two can be shown on one row.
      text: (entry.text || "").trim() || (entry.regions_text || "").trim(),
      confidence: 0,
      //: **No rectangle, rather than a rectangle round the whole page.** This
      //: list is drawn over the page on screen, and a full-page box belonging
      //: to page 2 would land on page 4's picture: a wrong answer where a
      //: missing one is the truth.
      box: null,
      caption: (entry.caption || "").trim(),
      caption_model: entry.caption_model || "",
      page: number,
      whole: true,
    });
  }
  //: Renumbered across the whole list: `index` is what a box, its row, the
  //: find filter and an edit all key off each other by, so two rows may not
  //: share one.
  regions.forEach((region, index) => {
    region.index = index;
  });
  return {
    ...body,
    regions,
    //: The badge is about the page on screen, which is the only page anything
    //: was measured on.
    source: live.length ? "tesseract" : "stored-text",
    message: live.length ? body.message || "" : storedMessage || body.message || "",
    pages: body.pages || ocrWorkspacePages,
    page: here,
  };
}

//: **The description shows as soon as the picture opens, not after the read**
//: (INBOX 803, the owner: "if that image already has a description or
//: caption, it doesnt show until the image's ocr is read"). An image carries
//: its caption on the row it was opened with, so there is nothing to wait for;
//: a document page's comes with its stored reading (`ocrFillPageCaptions`),
//: which is asked for beside the slow read and not after it.
function ocrPaintCaption(image) {
  const captionEl = $("ocr-caption");
  if (!captionEl) return;
  //: A page's own description, not the file's: `image.caption` is one
  //: sentence about a whole document, which describes none of its pages.
  //: `ocrPageCaptions` is filled from the same `page-reads` response the
  //: stored panels below are built from.
  const isImage = !ocrIsPdf(image);
  const cap = isImage
    ? (image.caption || "").trim()
    : (ocrPageCaptions.get(ocrWorkspacePage)?.caption || "").trim();
  const who = isImage
    ? ""
    : shortModelName(ocrPageCaptions.get(ocrWorkspacePage)?.caption_model || "");
  captionEl.textContent = cap
    ? (who ? `Figures on this page (${who}): ${cap}` : `Description: ${cap}`)
    : "";
  captionEl.classList.toggle("hidden", !cap);
}

//: Each page's description out of a stored page-reads answer, keyed by page,
//: so the caption line above names the page on screen while the panels below
//: name their own.
function ocrFillPageCaptions(stored) {
  for (const entry of stored?.pages || []) {
    if ((entry.caption || "").trim()) {
      ocrPageCaptions.set(Number(entry.page) || 0, {
        caption: entry.caption.trim(),
        caption_model: entry.caption_model || "",
      });
    }
  }
}

//: **Which load is the latest** (attach-1026 O1/O2). Every `ocrLoadPage` takes a
//: number and an abort handle; an answer that comes back for an older one
//: neither paints nor holds the next up, and its request is cancelled. The
//: check used to be on the file alone, so page 3's slow answer landed on page
//: 4 of the same document.
let ocrLoadSeq = 0;
let ocrLoadAbort = null;
//: Page counts by file, from `pdf-info` (a header read, ~0.1 ms) or a regions
//: answer, so a file seen once opens with its count, its pill and its rail at
//: the click and never waits on a reader to learn how long it is.
const ocrPageCounts = new Map();

async function ocrKnownPages(image, signal) {
  const key = ocrRailKey(image);
  //: The outline comes with `pdf-info` only, so a count the regions answer
  //: recorded first does not stand in for it.
  if (ocrPageCounts.has(key) && ocrUi.outlines.has(key)) return ocrPageCounts.get(key);
  const url = image._isAttachment
    ? `/files/${image.id}/pdf-info`
    : `/media/pdf-info/${encodeURIComponent((image.url || "").split("/").pop())}`;
  try {
    let info = await apiJson(url, { silent: true, signal });
    if (info?.locked) {
      info = await askPdfPassword(url.replace("/pdf-info", "/pdf-unlock"));
      //: The page was asked for before the password (the picture goes first,
      //: for speed) and failed; asked again now that it opens.
      const shown = $("ocr-image");
      if (info?.available && shown && ocrWorkspaceCurrent === image) shown.src = ocrPageImageUrl(image, ocrWorkspacePage);
    }
    const pages = info?.available ? Number(info.pages) || 0 : 0;
    if (pages > 0) ocrPageCounts.set(key, pages);
    if (info) ocrUi.outlines.set(key, info.outline || []);
    return pages;
  } catch {
    //: Not knowing yet is not a failure: the regions answer carries the count.
    return 0;
  }
}

//: The lit item in the rail follows the page at once, before anything is asked.
function ocrRailActive(image) {
  if (ocrRailMode === "contents") return ocrRenderRail(image);
  const activeKey = ocrIsPdf(image) ? `page:${ocrWorkspacePage}` : ocrRailKey(image);
  for (const thumb of document.querySelectorAll("#ocr-rail .ocr-rail-item")) {
    const active = thumb.dataset.key === activeKey;
    thumb.classList.toggle("is-active", active);
    thumb.setAttribute("aria-current", active ? "true" : "false");
  }
  ocrRoveSync($("ocr-rail"), ".ocr-rail-item");
}

//: A document's length, applied: the page rail, the pill, and the continuous
//: layout the person chose, all from the count alone.
function ocrApplyPageCount(image, count, continuous) {
  ocrBuildPageRail(image, count);
  if (ocrWorkspacePage >= ocrWorkspacePages) {
    //: A page past the end (a stale number from the lightbox) lands on the last.
    ocrWorkspacePage = ocrWorkspacePages - 1;
    if (!continuous) $("ocr-image").src = ocrPageImageUrl(image, ocrWorkspacePage);
  }
  ocrRailActive(image);
  ocrSyncPager(image, true);
  if (ocrViewMode === "scroll" && !continuous) {
    ocrSetViewMode("scroll", image);
  }
}

async function ocrLoadPage(image, page = 0, opts = {}) {
  const seq = (ocrLoadSeq += 1);
  ocrLoadAbort?.abort();
  const ctl = new AbortController();
  ocrLoadAbort = ctl;
  //: Another page of the same file keeps its reading on screen until the new
  //: answer replaces it (INBOX 717, measured: turning a page of a stored
  //: three-page reading emptied the pane for 11 of 91 frames, and the list's
  //: scroll position went with it). A different file starts empty.
  const sameFile = Boolean(ocrWorkspaceCurrent) && ocrRailKey(ocrWorkspaceCurrent) === ocrRailKey(image);
  //: The same page of the same file (a re-read, an edit, a delete settling):
  //: its boxes and words stay up until the new answer patches them.
  const samePage = sameFile && ocrWorkspacePage === Math.max(0, page);
  ocrWorkspaceCurrent = image;
  ocrWorkspacePage = Math.max(0, page);
  //: Whatever page descriptions are on screen belong to the *previous* load.
  //: Cleared here rather than where they are filled, because the two early
  //: returns below (a text file, a failed request) never reach that point and
  //: would leave another document's figures described under this one's page.
  ocrPageCaptions.clear();
  //: Before any request: an image's caption is already on the row, and a
  //: different file's description must not stay up while this one loads.
  ocrPaintCaption(image);
  //: A document's descriptions arrive with its stored reading, a quick read
  //: of the database, asked for here beside the slow regions request below
  //: rather than behind it. A failure is left to the awaited call below.
  const storedAsked = ocrIsPdf(image) && !ocrIsTextFile(image) ? ocrStoredPageReads(image, ctl.signal) : null;
  storedAsked?.then((early) => {
    if (ocrWorkspaceCurrent !== image || ocrWorkspacePage !== Math.max(0, page)) return;
    ocrFillPageCaptions(early);
    ocrPaintCaption(image);
  }, () => {});
  //: A rectangle is drawn on *a page*, so changing page has to take it with
  //: it: the fractions would otherwise be reinterpreted against a different
  //: picture and the offer would read a part of the wrong page.
  ocrClearRegionSelection();
  //: What to reopen, if this window is closed while a read is still running.
  ocrLastOpened = { image, page: ocrWorkspacePage };
  //: Which file this is. Four surfaces can open this dialog, and a header
  //: reading only "Text on the page" made you close it to find out what was
  //: in it.
  const fileLabel = $("ocr-file");
  if (fileLabel) {
    fileLabel.textContent = image.original_name || image.filename || "";
    fileLabel.hidden = !fileLabel.textContent;
    fileLabel.title = fileLabel.textContent;
  }
  const img = $("ocr-image");
  //: `_src` is an already-resolved url from a caller that has one (the
  //: lightbox); `url` is the raw path every gallery row carries and goes
  //: through `mediaSrc` here.
  //: `ocrPageImageUrl` keeps that rule and adds the PDF case, where the
  //: picture of the page is rendered rather than stored.
  const continuous =
    ocrViewMode === "scroll" && !$("ocr-scroll")?.classList.contains("hidden");
  if (continuous) {
    //: The pictures are all already on screen in this mode, so the only thing
    //: a page change moves is the region overlay, which must live inside the
    //: stage it is measured against, or every box lands on the wrong page.
    const target = document.querySelector(
      `#ocr-scroll .ocr-stage[data-page="${ocrWorkspacePage}"]`
    );
    //: Both overlays, not just the boxes: the region-select layer is measured
    //: against the stage it sits in, so leaving it behind would have a drag on
    //: page 6 outlining part of page 1.
    ocrMoveOverlays(target);
    if (!opts.fromScroll) ocrScrollToPage(ocrWorkspacePage);
  } else if (!ocrIsTextFile(image)) {
    //: **A text file has no picture of a page, so none is asked for.** The
    //: branch further down renders a .md, a .txt or a .docx as text and hides
    //: this `<img>`, but the `src` was set first, to the file's own url, and a
    //: browser handed markdown to decode as an image raises `error`: which is
    //: how a text file used to delete `#ocr-image` from the document (see
    //: `replaceMissingMedia` in app.js, which no longer lets it). Skipping the
    //: assignment removes the request as well as the error.
    img.src = ocrPageImageUrl(image, ocrWorkspacePage);
    img.alt = ocrIsPdf(image)
      ? `Page ${ocrWorkspacePage + 1} of ${image.original_name}`
      : `Page: ${image.original_name}`;
  }
  //: The lit rail item and the pill move in this frame, before any request is
  //: answered (they used to wait for the regions, 3110 ms behind 24 rail
  //: renders, measured): the label shows the count this file is known to
  //: have, or the last one while a new file's is asked for just below.
  ocrRailActive(image);
  ocrSyncPager(image, true);
  //: A read started elsewhere and still running is the *first* thing this
  //: window has to say, otherwise reopening mid-read shows an empty page and
  //: reads as "it stopped when I closed the window", which is exactly what
  //: was reported.
  const running = ocrReadInFlight(image);
  if (running || !sameFile) {
    $("ocr-message").textContent = running
      ? `${running.label}: this keeps running if you close this window.`
      : "Reading the page…";
    $("ocr-message").classList.remove("hidden");
  }
  if (!samePage) {
    ocrPaintBoxes([]);
    ocrPaintLiveText([]);
  }
  if (!sameFile) $("ocr-region-list").replaceChildren();
  //: **The read button is not a PDF button.** Asked for directly: *"make it not
  //: just reading text on the page but truly ... an all encompassing text and
  //: image ocr workspace, dont limit the feature."* It was hidden outright for
  //: an image, so the one surface in the app built for reading a picture had no
  //: way to read the picture, you had to close it, find the tile in the
  //: gallery and use that row's own menu.
  $("ocr-read-page")?.classList.remove("hidden");
  const readLabel = $("ocr-read-page-label");
  if (readLabel) readLabel.textContent = ocrIsPdf(image) ? "Read this page" : "Read this image";
  //: Read's menu lives or dies with the per-page button, both are PDF-only,
  //: and a "read pages 1-5" choice beside a photograph would be a lie.
  ocrSyncReadMenu(image);

  //: **A text file needs no model at all.** Its words are already words, so
  //: the reader shows them straight away, same panes, same Copy / Ask /
  //: Save as note, and the read controls hidden because there is nothing to
  //: transcribe. This is what makes the workspace a reader for *every* file
  //: rather than only the two kinds a vision model is needed for.
  if (ocrIsTextFile(image)) {
    $("ocr-read-page")?.classList.add("hidden");
    $("ocr-describe")?.classList.add("hidden");
    ocrPaintBoxes([]);
    ocrPaintLiveText([]);
    $("ocr-stage")?.classList.add("ocr-stage-text");
    try {
      const file = await ocrFetchFileText(image);
      //: The view moved on while this was fetched: its answer is not for it.
      if (seq !== ocrLoadSeq) return;
      const paragraphs = (file.text || "").split(/\n{2,}/).map((t) => t.trim()).filter(Boolean);
      ocrRenderRegions({
        regions: (paragraphs.length ? paragraphs : ["(This file is empty.)"]).map((text, index) => ({
          index, kind: "text", text, confidence: 0, box: { x: 0, y: 0, w: 1, h: 1 },
        })),
        source: "text-file",
        message: file.source === "converted"
          ? "Converted to text: no model was needed."
          : "Read straight from the file, no model was needed.",
        pages: 1,
        page: 0,
      });
      const stage = $("ocr-stage");
      if (stage) {
        //: The page picture belongs to a scan, not to a text file, hidden
        //: by class on the stage so it stays hidden through a re-render.
        stage.querySelector("img")?.classList.add("hidden");
        let pre = stage.querySelector(".ocr-text-view");
        if (!pre) {
          pre = document.createElement("pre");
          pre.className = "ocr-text-view";
          stage.appendChild(pre);
        }
        pre.textContent = file.text || "";
        $("ocr-image")?.classList.add("hidden");
      }
    } catch (error) {
      $("ocr-message").textContent = error.message || "That file could not be read.";
      $("ocr-message").classList.remove("hidden");
    }
    ocrSyncPager(image);
    return;
  }
  $("ocr-read-page")?.classList.remove("hidden");
  $("ocr-stage")?.classList.remove("ocr-stage-text");
  $("ocr-image")?.classList.remove("hidden");
  $("ocr-stage")?.querySelector(".ocr-text-view")?.remove();
  //: **The length first, the reader after.** The page count comes from
  //: `pdf-info`, not from the regions answer that an optical reader may take
  //: seconds over (the owner: "I think it waits for rapid ocr or tesserract to
  //: read the whole document first before loading the other pages"). The
  //: rail, the pill and the layout need nothing else.
  if (ocrIsPdf(image)) {
    const count = await ocrKnownPages(image, ctl.signal);
    if (seq !== ocrLoadSeq) return;
    if (count) ocrApplyPageCount(image, count, continuous);
  }
  try {
    const body = await apiJson(ocrRegionsUrl(image, ocrWorkspacePage), { signal: ctl.signal });
    //: **What was already read wins over "nothing read yet".** Reported
    //: twice: "ai read the pages 1-3 in my pdf as I put it, but no text
    //: appeared in any of the extracted text areas?? notifications appeared
    //: saying the pages were read but nothing happened after that."
    //:
    //: The second sentence was the diagnosis. A page read is announced as a
    //: background task precisely so this window can be closed while it runs, 
    //: and the result only ever existed in the response and in the DOM that
    //: response painted. Reopening the document re-ran the *regions* request,
    //: which knows nothing about page reads, and painted an empty pane over a
    //: reading that had genuinely happened.
    //:
    //: `GET …/page-reads` returns every page of this document the app has
    //: stored (see the `PageRead` model), in the same envelope a range read
    //: returns, so it goes straight through the same renderer. Asked for
    //: after the regions call and preferred over it only when it has
    //: something: a Tesseract reading with real box positions is a better
    //: answer than stored text, and this must not overwrite it.
    const stored = ocrIsPdf(image) ? await (storedAsked || ocrStoredPageReads(image)) : null;
    //: Another file or page was opened while this loaded (a PDF, then at once
    //: an image): painting this answer would put the PDF's reading and its
    //: Pages rail under the image, or page 3's under page 4.
    if (seq !== ocrLoadSeq) return;
    //: **Per-page descriptions, from the same response** (Phase 7.3). A page's
    //: reading and its description live on one `PageRead` row, so one request
    //: carries both; keeping them in a map keyed by page is what lets the
    //: caption line above name the page on screen while the panels below name
    //: their own. (Cleared at the top of `ocrLoadPage`, not here: an image
    //: never reaches this branch and would otherwise keep showing the last
    //: document's page 3.)
    ocrFillPageCaptions(stored);
    const storedPages = (stored?.pages || []).filter(
      //: A page that has only been *described* still belongs in this list, 
      //: it is something the app knows about that page, and leaving it out
      //: meant a described-but-unread page rendered as "nothing read yet"
      //: with its description nowhere on screen.
      //: `regions_text` is the third kind of thing known about a page: what an
      //: optical reader saw while the page was on screen (see
      //: `PageRead.regions`). It is what puts a scan being read by Tesseract
      //: into this list at all.
      (p) => (p.text || "").trim() || (p.caption || "").trim() || (p.regions_text || "").trim()
    );
    //: **A document's reading is the whole document's**, not only the page in
    //: front of you. See `ocrDocumentReading`, and INBOX 314.
    ocrRenderRegions(
      ocrIsPdf(image)
        ? ocrDocumentReading(body, storedPages, stored?.message || "")
        : body
    );
    //: An image's description lives here too, so caption and reading are
    //: managed side by side (reported: "a lot of disconnect between files and
    //: images regarding ocr and image captioning").
    const isImage = !ocrIsPdf(image);
    //: **Describe works for a document too now** (Phase 7.3). It used to be
    //: images-only, which is why a slide deck full of charts had no way to be
    //: described at all: the file-level caption route refuses a PDF, and the
    //: one surface built for reading documents hid the button.
    $("ocr-describe")?.classList.remove("hidden");
    const describeLabel = $("ocr-describe-label");
    if (describeLabel) {
      describeLabel.textContent = isImage ? "Describe" : "Describe this page";
    }
    const describeBtn = $("ocr-describe");
    if (describeBtn) {
      describeBtn.title = isImage
        ? "Describe this image with the vision model (writes its caption)"
        : "Describe the figures, charts and diagrams on this page";
    }
    //: Describe is a row of the reading's ⋯ (INBOX 717): offered now it shows.
    ocrSyncMoreMenu();
    ocrPaintCaption(image);
    if (ocrIsPdf(image)) ocrBuildPageRail(image, body.pages || 1);
    ocrNoRendererLink();
    ocrSyncPager(image);
    //: The mode can only be honoured once the page count is known, a
    //: continuous view of a document whose length is still unknown would
    //: build one page and call it the document.
    if (ocrIsPdf(image) && ocrViewMode === "scroll" && !continuous) {
      ocrSetViewMode("scroll", image);
    }
    //: The in-flight line wins over the "nothing read yet" message the
    //: backend sends: both are true, and only one of them is about to change.
    if (ocrReadInFlight(image)) {
      $("ocr-message").textContent = `${ocrReadInFlight(image).label}: this keeps running if you close this window.`;
      $("ocr-message").classList.remove("hidden");
    }
  } catch (error) {
    //: A load that was replaced says nothing: the newer one owns the message.
    if (seq !== ocrLoadSeq || error?.name === "AbortError") return;
    $("ocr-message").textContent = error.message || "That page could not be read.";
  }
}

//: **A PDF the page renderer cannot draw** (BACKLOG "Start of the next PR": the
//: "m o" chord opened on a PDF with nothing selected and a blank viewer). The
//: server's sentence already says which package; this adds the way to it, as a
//: button in the same notice.
function ocrNoRendererLink() {
  const message = $("ocr-message");
  if (!message.textContent.includes("Settings, Packages") || message.querySelector("button")) return;
  message.append(" ", smallButton("ph:package Open Settings, Packages", "Install the PDF pages package", () => openSettingsModal("extras")));
}

//: One rail item per page of a document, built from the page count the region
//: response carries rather than from a second request. Thumbnails are the same
//: rendered-page endpoint at rail size, `loading="lazy"` so a 200-page scan
//: does not render 200 pages to show three.
function ocrBuildPageRail(image, pages) {
  ocrWorkspacePages = Math.max(1, pages || 1);
  if (pages > 0) ocrPageCounts.set(ocrRailKey(image), ocrWorkspacePages);
  ocrPagesKnown = true;
  ocrUi.pagesFor = ocrRailKey(image);
  const rail = $("ocr-rail");
  if (!rail) return;
  //: The switch above the rail gains its "Pages" segment only once the page
  //: count is known, which is here, the region response is the one thing that
  //: carries it. Redrawn on every page load so the count is right.
  ocrRenderRailSwitch(image);
  //: **The rail belongs to whichever list is selected.** Without this, opening
  //: a page of a PDF while the switch says "Images" would silently replace the
  //: sibling list with pages and leave the switch claiming otherwise, the
  //: state and the control disagreeing, which is the shape that makes a
  //: feature feel broken rather than merely limited.
  //: A one-page document has no Pages list, so the switch has fallen back to
  //: Files or Images: the rail shows that list, this file lit, rather than
  //: staying empty (measured with no page renderer: Files 1, rail 0 items).
  if (ocrRailMode === "contents") return ocrRenderRail(image);
  if (ocrRailMode !== "pages") {
    if (!rail.children.length) ocrRenderRail(image);
    return;
  }
  if (rail.dataset.pagesFor === `${ocrRailKey(image)}:${ocrWorkspacePages}`) {
    for (const thumb of rail.querySelectorAll(".ocr-rail-item")) {
      const active = thumb.dataset.key === `page:${ocrWorkspacePage}`;
      thumb.classList.toggle("is-active", active);
      thumb.setAttribute("aria-current", active ? "true" : "false");
    }
    return;
  }
  rail.dataset.pagesFor = `${ocrRailKey(image)}:${ocrWorkspacePages}`;
  rail.replaceChildren();
  for (let index = 0; index < ocrWorkspacePages; index += 1) {
    const item = document.createElement("button");
    item.type = "button";
    item.className = "ocr-rail-item";
    item.dataset.key = `page:${index}`;
    const thumb = document.createElement("img");
    thumb.src = ocrPageImageUrl(image, index, true);
    thumb.alt = "";
    thumb.loading = "lazy";
    const name = document.createElement("span");
    name.className = "ocr-rail-name";
    name.textContent = `Page ${index + 1}`;
    item.append(thumb, name);
    item.title = `Page ${index + 1} of ${ocrWorkspacePages}`;
    item.classList.toggle("is-active", index === ocrWorkspacePage);
    item.addEventListener("click", () => ocrLoadPage(image, index));
    rail.appendChild(item);
  }
  rail.classList.toggle("hidden", ocrWorkspacePages < 2);
  ocrRoveSync(rail, ".ocr-rail-item");
}

//: Two tables share one rail, and their ids collide, see `_touched_items`
//: in ai/agent.py for the same hazard on the same two id spaces.
function ocrRailKey(image) {
  return `${image._isAttachment ? "file" : "media"}:${image.id}`;
}

//: **Closing the window must not lose the reading.**
//:
//: Reported twice: *"I start document ocr, but then I close the workspace and
//: the ocr workspace goes as well so I cant access it again."* The read itself
//: has survived since `trackOcrRead` shipped: a POST keeps going and writes
//: its result whatever the browser does, but there was no door back in, which
//: from the outside is the same thing as losing it.
//:
//: So the close is a function rather than a class toggle: it remembers what
//: was open, and when a read is still running it leaves a notice on screen
//: with the way back. `toastAction` rather than a plain toast for exactly that
//: reason: a notice with no button is the thing that was already there.
let ocrLastOpened = null;

function closeOcrWorkspace() {
  const overlay = $("ocr-workspace");
  if (!overlay) return;
  overlay.classList.add("hidden");
  focusBackTo(overlay.ocrOpener, "#tab-bar [aria-selected='true']");
  overlay.ocrOpener = null;
  //: A popover kept open would be open again on the next visit, over a
  //: different file.
  for (const open of overlay.querySelectorAll("details[open]")) open.open = false;
  closeHelpPopovers();
  const running = ocrReadInFlight(ocrWorkspaceCurrent);
  if (!running || !ocrLastOpened) return;
  const { image, page } = ocrLastOpened;
  toastAction(`${running.label}: it keeps going.`, "Reopen", () => {
    openOcrWorkspace(image, []);
    if (page) setTimeout(() => ocrLoadPage(image, page), 150);
  });
}

//: Also reachable without closing anything: any surface that knows a read is
//: in flight can offer the way back through this.
function reopenOcrWorkspace() {
  if (!ocrLastOpened) return false;
  openOcrWorkspace(ocrLastOpened.image, []);
  if (ocrLastOpened.page) {
    setTimeout(() => ocrLoadPage(ocrLastOpened.image, ocrLastOpened.page), 150);
  }
  return true;
}
window.reopenOcrWorkspace = reopenOcrWorkspace;

//: **The way in that does not start from a file.**
//:
//: Reported: *"I want an easier and more accessible way to access the ocr
//: workspace as a proper and more central feature."* Every door the reader had
//: (the Files row's own button, the image card's kebab, the lightbox's "Read
//: text with AI" and its kebab) starts from a file you have already found, so
//: there was no answer at all to "I want to read something". The decision, in
//: UI_MODERNISATION_PLAN.md ("how the page reader is reached"), is the one the
//: meeting recorder's identically worded report already produced: the command
//: palette and the Tools & features browser, which are this app's two answers
//: to "reachable from anywhere", and no fifth per-file door.
//:
//: It opens on a file rather than on a picker because the reader's own rail is
//: already a list of every image and file in the notebook (`ocrLoadSiblings`),
//: so a chooser in front of it would be a second copy of the list behind it.
//: The order is the one that is right most often: what you were last reading,
//: then the newest thing you could read, then an honest empty state.
async function openPageReader() {
  //: The file you last had open in the reader, if this session has had one.
  //: `reopenOcrWorkspace` also restores the page you were on, which is the
  //: whole reason to prefer it over re-picking the same file from the cache.
  if (reopenOcrWorkspace()) return true;
  const rows = await ocrLoadSiblings().catch(() => []);
  //: The same extension test the lightbox's own menu row uses to decide
  //: whether the reader can open a thing at all. A `.docx` in the notebook is
  //: a file the reader has no raster for, and offering it here would be a door
  //: onto an empty stage.
  const readable = (rows || []).filter((row) =>
    /\.(png|jpe?g|gif|webp|bmp|pdf)$/i.test(row.original_name || row.filename || "")
  );
  if (!readable.length) {
    //: Not a dead end: the Files sub-tab is where a file gets into the
    //: notebook, so the empty case ends where the next step is.
    toast("Nothing to read yet. Add a PDF or a picture and it opens here.");
    switchTab("library");
    document.querySelector('#library-subtabs button[data-media-kind="files"]')?.click();
    return false;
  }
  //: `ocrSiblingCache` keeps `/media` then `/files/gallery` in the order each
  //: route returns them, which is the order the Library's own lists show:
  //: newest first. So this is the newest document you have, and a picture only
  //: if you have no documents at all: "read this for me" is asked about a scan
  //: far more often than about a photograph, and whichever this picks, every
  //: other file is one click away on the rail beside it.
  const target = readable.find((row) => ocrIsPdf(row)) || readable[0];
  openOcrWorkspace(target, readable);
  return true;
}

window.openPageReader = openPageReader;

//: **Which list the rail is showing.** "pages" is only reachable while a PDF
//: is open; the other two are always available, which is the point.
let ocrRailMode = "images";

//: Every image and every readable file in the notebook, loaded by the
//: workspace itself.
//:
//: **Why this exists.** Reported: *"I cant always switch between viewing
//: files or images, and if I open it from the lightbox when viewing an image,
//: no other files or images show."* The rail was built from an `images`
//: argument, and three of `openOcrWorkspace`'s four call sites passed `[]`, 
//: the lightbox, the reopen toast, and `reopenOcrWorkspace`. So the workspace
//: was navigable only when it happened to be opened from the gallery grid,
//: and everywhere else it was a dead end with no error and nothing to click.
//: A view that can only be navigated when a particular caller remembers to
//: hand it a list is a view whose navigation does not exist.
//:
//: Reuses `/media` and `/files/gallery`, the same two the Library's own
//: gallery loads, with the same `_isImage`/`_isAttachment` flags set the same
//: way, because a second shape for the same rows is how the two ended up
//: disagreeing about what an attachment is once already.
let ocrSiblingCache = null;

async function ocrLoadSiblings({ force = false } = {}) {
  if (ocrSiblingCache && !force) return ocrSiblingCache;
  const [images, attachments] = await Promise.all([
    //: Every upload, not the first page of them: the rail this builds is
    //: the workspace's only navigation, and a file missing from it is a
    //: file the reader cannot reach at all. `GET /media` is paged (INBOX
    //: 117), so this asks until `X-Total-Count` is satisfied.
    apiPagedList("/media", MEDIA_PAGE_SIZE, { silent: true }).catch(() => []),
    apiPagedList("/files/gallery", 200, { silent: true }).catch(() => []),
  ]);
  for (const item of images || []) item._isImage = isImageUrl(item.url);
  for (const item of attachments || []) {
    item._isImage = (item.mime || "").startsWith("image/");
    item._isAttachment = true;
    item.ocr_text = item.ocr_text || "";
    item.caption = item.caption || "";
    item.vision_ocr_text = item.vision_ocr_text || "";
  }
  ocrSiblingCache = [...(images || []), ...(attachments || [])];
  return ocrSiblingCache;
}

//: A file the workspace can actually open. Images always; otherwise only what
//: `ocrIsPdf` recognises: the rail is a list of things to read, and a row
//: that opens to an empty stage is worse than a shorter rail.
//: Files whose text the app can read without a model: everything
//: `GET /files/{id}/text` already handles (plain text, markdown, code, CSV,
//: and a converted .docx), plus any text-ish upload. Asked for: "make sure
//: all files are handled and viewable". A spreadsheet workbook (.xlsx) and
//: other binary formats still cannot be shown, there is no parser for them
//: in this app, and inventing one is not a UI change.
const OCR_TEXT_SUFFIXES = /\.(txt|md|markdown|csv|tsv|json|ya?ml|log|py|js|ts|html?|css|sql|sh|ini|toml|docx|rtf)$/i;

function ocrIsTextFile(row) {
  if (!row || row._isImage || ocrIsPdf(row)) return false;
  const name = row.original_name || row.filename || "";
  if (OCR_TEXT_SUFFIXES.test(name)) return true;
  return (row.mime || "").startsWith("text/");
}

function ocrCanOpen(row) {
  return Boolean(row && (row._isImage || ocrIsPdf(row) || ocrIsTextFile(row)));
}

//: Fetch a readable file's text. Attachments go through the endpoint that
//: already converts (`/files/{id}/text`); an upload is fetched raw, which
//: is right for the plain-text kinds `ocrIsTextFile` lets through.
async function ocrFetchFileText(row) {
  if (row._isAttachment) {
    const body = await apiJson(`/files/${row.id}/text`);
    return { text: body.text || "", kind: body.kind || "plain", source: body.source || "file" };
  }
  const res = await api(mediaSrc(row.url), { silent: true }).catch(() => {
    throw new Error("That file could not be read.");
  });
  return { text: await res.text(), kind: "plain", source: "file" };
}
