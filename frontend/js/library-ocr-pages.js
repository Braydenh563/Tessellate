// library-ocr-pages.js: OCR document readings, page captions and page loads, out of library.js (L-world-class-914 size cap).
// Classic script, loaded right before library.js, so top-level order is unchanged.
(() => {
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
    //: The page on screen is listed by its own sections, with or without places
    //: on the picture: they are what a correction is written to, and one block
    //: for the whole page (its stored summary) could not be.
    const live = body.source === "none" ? [] : body.regions || [];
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
          //: the row keep its box; `at` is its number there, which is the one
          //: the server knows it by (`index` is renumbered below).
          regions.push({ ...region, page: number, whole: false, at: region.index });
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
      source: live.length ? body.source : "stored-text",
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

  //: Which file this is. Four surfaces can open this dialog, and a header
  //: reading only "Text on the page" made you close it to find out.
  function ocrShowFile(image) {
    const fileLabel = $("ocr-file");
    fileLabel.textContent = pictureName(image) || "Read text";
    fileLabel.title = fileLabel.textContent;
    const text = ocrIsTextFile(image);
    //: A text file has nothing to transcribe and no picture to look at.
    $("ocr-read-split").classList.toggle("hidden", text);
    $("ocr-reader-menu").classList.toggle("hidden", text);
    $("ocr-zoom").classList.toggle("hidden", text);
    $("ocr-regions").classList.toggle("hidden", text);
    $("ocr-image").classList.toggle("hidden", text);
    //: Its words are the file, so they stand once and take the whole width; anything but prose keeps its columns.
    const panes = $("ocr-page-pane").parentElement;
    panes.classList.toggle("is-words", text);
    panes.classList.toggle("is-code", text && !/\.(?:txt|md|markdown|rtf|docx?|odt|html?)$/i.test(image.original_name || image.filename || ""));
  }

  //: **What this page says while its text is on the way.** A read started
  //: elsewhere and still running comes first: reopening mid-read used to show an
  //: empty page, which reads as "it stopped when I closed the window".
  function ocrSayLoading(image, sameFile) {
    const running = ocrReadInFlight(image);
    if (running) ocrSay(`${running.label} It keeps going if you close this window.`, "busy");
    else if (!sameFile) ocrSay("Opening…", "busy");
    if (sameFile) return;
    //: Another file starts empty, down to who read the last one.
    ocrUi.reading = { body: null, has: false, page: ocrWorkspacePage, canUse: false };
    ocrUi.revealed = "";
    $("ocr-empty").classList.add("hidden");
    $("ocr-find-row").classList.add("hidden");
    ocrPaintSource();
  }

  //: The page's sections. A local reader looks at a page the first time it is
  //: opened, which takes seconds on a large scan: past a moment, it says so.
  async function ocrAskRegions(url, signal) {
    ocrUi.asked = url;
    const { canUse, page } = ocrUi.reading;
    const say = () => {
      if (signal.aborted || (canUse && page === ocrWorkspacePage)) return;
      $("ocr-empty").classList.add("hidden");
      ocrSay(`Looking for text on this page with ${ocrReaderName()}…`, "busy");
    };
    const slow = url.includes("auto=1") ? setTimeout(say, 700) : 0;
    try {
      return await apiJson(url, { signal });
    } finally {
      clearTimeout(slow);
    }
  }

  //: The first page of a visit is asked for before the readers are known, so
  //: it alone was not looked at by the reader that looks at every later one.
  //: Asked again only when the address has changed, so never twice over.
  function ocrFirstLook() {
    const image = ocrWorkspaceCurrent;
    //: Text the local reader took at upload has no places yet: looking gives it them (it said "switch to Tesseract" under Tesseract).
    const { body, canUse } = ocrUi.reading;
    const unplaced = body?.source === "reading" && Boolean(image?.ocr_text) && !image.vision_ocr_text;
    if (!image || !(unplaced || (body?.source === "none" && !canUse))) return;
    if (ocrReadInFlight(image) || ocrRegionsUrl(image, ocrWorkspacePage) === ocrUi.asked) return;
    if (ocrUi.setAside.has(`${ocrRailKey(image)}:${ocrWorkspacePage}`) || !ocrIsLocal(ocrReader())) return;
    ocrLoadPage(image, ocrWorkspacePage);
  }

  //: **A text file needs no model at all.** Its words are already words, so the
  //: reader shows them straight away: same panes, same Copy, Ask and Save. This
  //: is what makes the workspace a reader for *every* file.
  async function ocrLoadTextFile(image, seq) {
    const file = await ocrFetchFileText(image);
    //: The view moved on while this was fetched: its answer is not for it.
    if (seq !== ocrLoadSeq) return;
    const paragraphs = (file.text || "").split(/\n{2,}/).map((t) => t.trim()).filter(Boolean);
    ocrRenderRegions({
      regions: (paragraphs.length ? paragraphs : ["(This file is empty.)"]).map((text, index) => ({
        index, kind: "text", text, confidence: 0, box: null,
      })),
      source: "text-file",
      message: file.source === "converted" ? "Converted to text: no model was needed." : "",
      pages: 1,
      page: 0,
    });
    ocrSyncPager(image);
  }

  //: Every page of this document the app has something for: read, described, or
  //: seen by an optical reader while it was on screen (`regions_text`).
  function ocrPagesKept(stored) {
    return (stored?.pages || []).filter((p) => [p.text, p.caption, p.regions_text].some((words) => (words || "").trim()));
  }

  //: **Where each document was left**, the last forty: a long scan is read over
  //: several sittings, and each began at page 1.
  const PLACES_KEY = "tessellate.ocr.places";
  const places = () => {
    try {
      return new Map(JSON.parse(prefs.get(PLACES_KEY, "[]")));
    } catch {
      return new Map();
    }
  };

  function keepPlace(image, page) {
    const all = places();
    const key = ocrRailKey(image);
    if (!ocrIsPdf(image) || (all.get(key) || 0) === page) return;
    all.delete(key);
    if (page) all.set(key, page);
    prefs.set(PLACES_KEY, JSON.stringify([...all].slice(-40)));
  }

  const ocrPageLeft = (image) => (ocrIsPdf(image) && places().get(ocrRailKey(image))) || 0;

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
    //: What was typed on the page being left is on its way before the new one is
    //: asked for: its answer must not come back with the words before it.
    const kept = ocrFlushCorrections();
    ocrWorkspaceCurrent = image;
    ocrWorkspacePage = Math.max(0, page);
    //: The descriptions on screen belong to the *previous* load: cleared here,
    //: because a text file and a failed request never reach where they fill.
    ocrPageCaptions.clear();
    //: Before any request: an image's caption is already on the row, and a
    //: different file's description must not stay up while this one loads.
    ocrPaintCaption(image);
    //: A document's descriptions arrive with its stored reading, a quick read
    //: of the database, asked for here beside the slow regions request below
    //: rather than behind it. A failure is left to the awaited call below.
    const storedAsked = ocrIsPdf(image) ? kept.then(() => ocrStoredPageReads(image, ctl.signal)) : null;
    storedAsked?.then((early) => {
      if (seq !== ocrLoadSeq) return;
      ocrFillPageCaptions(early);
      ocrPaintCaption(image);
    }, () => {});
    //: A rectangle is drawn on *a page*, so changing page takes it along: its
    //: fractions would otherwise be a part of the wrong picture.
    ocrClearRegionSelection();
    //: What to reopen, if this window is closed while a read is still running.
    ocrUi.lastOpened = { image, page: ocrWorkspacePage };
    keepPlace(image, ocrWorkspacePage);
    ocrShowFile(image);
    const img = $("ocr-image");
    const continuous =
      ocrViewMode === "scroll" && !$("ocr-scroll")?.classList.contains("hidden");
    if (continuous) {
      //: The pictures are all on screen in this mode, so a page change moves
      //: the overlays only, into the stage they are measured against.
      ocrMoveOverlays(document.querySelector(`#ocr-scroll .ocr-stage[data-page="${ocrWorkspacePage}"]`));
      if (!opts.fromScroll) ocrScrollToPage(ocrWorkspacePage);
    } else if (!ocrIsTextFile(image)) {
      //: Never for a text file: a browser handed markdown to decode as an image
      //: raises `error`, which once deleted `#ocr-image` from the document (see
      //: `replaceMissingMedia` in app.js).
      img.src = ocrPageImageUrl(image, ocrWorkspacePage);
      img.alt = ocrIsPdf(image)
        ? `Page ${ocrWorkspacePage + 1} of ${pictureName(image)}`
        : `Page: ${pictureName(image)}`;
      if (!samePage) $("ocr-page-pane").scrollTo(0, 0);
    }
    //: The lit rail item and the pill move in this frame, before any request is
    //: answered (they used to wait for the regions, 3110 ms behind 24 rail
    //: renders, measured): the label shows the count this file is known to
    //: have, or the last one while a new file's is asked for just below.
    ocrRailActive(image);
    ocrSyncPager(image, true);
    ocrSayLoading(image, sameFile);
    if (!samePage) {
      ocrPaintBoxes([]);
      ocrPaintLiveText([]);
      ocrMarkWord(null);
    }
    if (!sameFile) $("ocr-region-list").replaceChildren();
    ocrSyncReadMenu(image);
    try {
      if (ocrIsTextFile(image)) {
        await ocrLoadTextFile(image, seq);
        return;
      }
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
      await kept;
      await ocrSettleCorrections();
      if (seq !== ocrLoadSeq) return;
      const body = await ocrAskRegions(ocrRegionsUrl(image, ocrWorkspacePage), ctl.signal);
      //: **What was already read wins over "nothing read yet".** Reported twice:
      //: "ai read the pages 1-3 in my pdf as I put it, but no text appeared in
      //: any of the extracted text areas?? notifications appeared saying the
      //: pages were read but nothing happened after that." The regions request
      //: knows nothing about page reads; `GET …/page-reads` returns all of them.
      const stored = await storedAsked;
      //: Another file or page was opened while this loaded (a PDF, then at once
      //: an image): painting this answer would put the PDF's reading and its
      //: Pages rail under the image, or page 3's under page 4.
      if (seq !== ocrLoadSeq) return;
      //: Someone is writing the whole page by hand: it is drawn when they save
      //: or cancel, not from under the box.
      ocrUi.waiting = samePage && ocrEditIsOpen();
      if (!ocrUi.waiting) ocrPaintReading(image, body, stored, continuous);
    } catch (error) {
      //: A load that was replaced says nothing: the newer one owns the message.
      if (seq !== ocrLoadSeq || error?.name === "AbortError") return;
      ocrSayNotOpened(image, error);
    }
  }

  //: A page that could not be opened. A read that failed for the same reason
  //: has said so already, with its own Try again: that line stays. When it was
  //: the server that was gone, the page opens by itself once it is back.
  function ocrSayNotOpened(image, error) {
    const again = () => ocrLoadPage(image, ocrWorkspacePage);
    if (ocrUi.readNote) ocrSay(...ocrUi.readNote);
    else ocrSay(error.message || "That page could not be opened.", "error", ["ph:arrow-clockwise Try again", "Open this page again", again]);
    if (serverUnreachable) {
      document.addEventListener("server-back", () => ocrWorkspaceCurrent?.id === image.id && again(), { once: true });
    }
  }

  function ocrPaintReading(image, body, stored, continuous) {
    //: A page's reading and its description live on one `PageRead` row, so one
    //: request carries both; keyed by page, the line above the text names the
    //: page on screen while the blocks under it name their own.
    ocrFillPageCaptions(stored);
    //: **A document's reading is the whole document's**, not only the page in
    //: front of you. See `ocrDocumentReading`, and INBOX 314.
    ocrRenderRegions(ocrIsPdf(image) ? ocrDocumentReading(body, ocrPagesKept(stored), stored?.message || "") : body);
    ocrPaintCaption(image);
    if (ocrIsPdf(image)) ocrBuildPageRail(image, body.pages || 1);
    ocrNoRendererLink();
    ocrSyncPager(image);
    //: The mode can only be honoured once the page count is known: before, it
    //: would build one page and call it the document.
    if (ocrIsPdf(image) && ocrViewMode === "scroll" && !continuous) ocrSetViewMode("scroll", image);
    ocrFirstLook();
  }

  //: **A PDF the page renderer cannot draw** (BACKLOG "Start of the next PR": the
  //: "m o" chord opened on a PDF with nothing selected and a blank viewer). The
  //: server's sentence already says which package; this adds the way to it, as a
  //: button in the same notice.
  function ocrNoRendererLink() {
    const message = $("ocr-message");
    const undrawn = message.textContent.includes("Settings, Packages");
    //: With no page to draw, its pane was an empty grey half: the notice and the text have the room.
    $("ocr-page-pane").parentElement.classList.toggle("is-words", undrawn);
    if (!undrawn || message.querySelector("button")) return;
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

  function closeOcrWorkspace() {
    const overlay = $("ocr-workspace");
    if (!overlay) return;
    ocrLeaveCorrections(ocrWorkspaceCurrent);
    overlay.classList.add("hidden");
    focusBackTo(overlay.ocrOpener, "#tab-bar [aria-selected='true']");
    overlay.ocrOpener = null;
    //: A popover kept open would be open again on the next visit, over a
    //: different file.
    for (const open of overlay.querySelectorAll("details[open]")) open.open = false;
    closeHelpPopovers();
    const running = ocrReadInFlight(ocrWorkspaceCurrent);
    if (!running || !ocrUi.lastOpened) return;
    const { image, page } = ocrUi.lastOpened;
    toastAction(`${running.label}: it keeps going.`, "Reopen", () => {
      openOcrWorkspace(image, [], page);
    });
  }

  //: Also reachable without closing anything: any surface that knows a read is
  //: in flight can offer the way back through this.
  function reopenOcrWorkspace() {
    if (!ocrUi.lastOpened) return false;
    openOcrWorkspace(ocrUi.lastOpened.image, [], ocrUi.lastOpened.page);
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

  Object.assign(window, { closeOcrWorkspace, ocrCanOpen, ocrFirstLook, ocrIsTextFile, ocrLoadPage, ocrLoadSiblings, ocrPageCounts, ocrPageLeft, openPageReader });
})();
