// library-ocr-regions.js: OCR regions: draw, select and the region popover, out of library.js (L-world-class-914 size cap).
// Classic script, loaded right before library.js, so top-level order is unchanged.

//: A whole page's panel carries a button that moves that page's reading to the bin (undoable), so each stored page
//: can be deleted from the panel that shows it.
function ocrPageDeleteButton(region) {
  const remove = document.createElement("button");
  remove.type = "button";
  remove.className = "ghost small icon-button danger ocr-region-delete";
  setLabel(remove, "ph:trash");
  remove.title = `Delete the reading of page ${region.page + 1}`;
  remove.setAttribute("aria-label", remove.title);
  remove.addEventListener("click", async (event) => {
    event.stopPropagation();
    const image = ocrWorkspaceCurrent;
    if (!image) return;
    remove.disabled = true;
    try {
      const page = region.page;
      const again = () => ocrBinPage(image, page);
      const binnedId = await again();
      ocrOfferBinUndo(image, `Delete the reading of page ${page + 1}`, `Reading of page ${page + 1} moved to the bin.`, binnedId, again);
      await ocrLoadPage(image, ocrWorkspacePage);
    } catch (error) {
      remove.disabled = false;
      toast(error.message || voiceLine("failed", "delete that reading"), true);
    }
  });
  return remove;
}

//: The box toggle's name, and why it is off, read on a press (library-ocr-edit.js) where touch and keyboard reach it.
function ocrBoxToggleWords(positioned) {
  if (positioned) return ["Draw a box around each block", ""];
  return [
    "This reading has no page positions",
    `This reading has no page positions. Only ${ocrLocalName()} returns where each block sits: a vision model gives back the words and not the places.`,
  ];
}

function ocrRenderRegions(body) {
  ocrRenderOtherReadings(body);
  const boxes = $("ocr-boxes");
  const list = $("ocr-region-list");
  const message = $("ocr-message");
  const source = $("ocr-source");
  list.replaceChildren();
  ocrWorkspaceRegions = body.regions || [];
  ocrPaintLiveText(body.source === "tesseract" ? ocrWorkspaceRegions : []);
  //: **A control that cannot act must not sit there looking live**, the same
  //: rule the Stop-reading button and the box-overlay toggle already follow.
  //: Shown only once there is something on screen to remove.
  //: Reported: "the delete this reading button doesnt work". It was gated on
  //: *regions*, which only Tesseract produces, a vision-model reading (the
  //: only kind this project actually uses) has text and no boxes, so the
  //: button never appeared for it. Gated on there being a reading at all.
  //: `body.pages` is a page *count* on the regions response and a list of
  //: readings on a stored-range response, `.some` on the number threw and
  //: took the whole page load down with it ("(body.pages || []).some is not
  //: a function" in the reader's status line, found by measurement).
  const hasReading = body.source !== "text-file" && (ocrWorkspaceRegions.length > 0
    || ocrWorkspaceReadings.some((r) => r.in_regions)
    || Boolean((body.text || "").trim())
    || (Array.isArray(body.pages) && body.pages.some((page) => (page?.text || "").trim())));
  $("ocr-delete-reading")?.classList.toggle("hidden", !hasReading);
  //: **"Clean up repeated lines"** (INBOX 423f). Cleans the whole media row's
  //: stored fields (`vision_ocr_text`/`ocr_text`), not a PDF's per-page
  //: `PageRead` rows, so it is offered only for the single-file reading a
  //: picture or a text file has, the same case "Delete this reading" reaches
  //: through `analyseMediaRow` rather than the page-reads route for.
  $("ocr-clean-loops")?.classList.toggle("hidden", !hasReading || ocrIsPdf(ocrWorkspaceCurrent));
  //: **Redo, made discoverable rather than merely possible.** Reported
  //: directly: "there's also no way to delete or redo ocr text extractions."
  //: Clicking "Read this page"/"Read this image" always re-reads and replaces
  //: the stored answer: `PageRead`'s own docstring: "re-reading a page
  //: replaces its row rather than appending", but nothing on the button said
  //: so, and a control that behaves differently from what it looks like it
  //: does is not discoverable just because it technically works. The label
  //: stays put (tests and habit both key off it); only the tooltip changes,
  //: once there is something on screen for it to describe replacing. Set
  //: here rather than in `ocrLoadPage` because that function calls this one
  //: to actually paint the page, reading `ocrWorkspaceRegions` before this
  //: line runs would still hold the *previous* page's count.
  const readBtn = $("ocr-read-page");
  if (readBtn) {
    readBtn.title = ocrWorkspaceRegions.length
      ? "Read again: replaces the reading shown here"
      : "Transcribe what you are looking at";
    readBtn.removeAttribute("aria-disabled");
    ocrSyncCanRead();
  }
  //: **Re-running is on demand, and the button says which it is** (INBOX 443
  //: (3)). "Read this image" over a reading that is already there is the same
  //: press as "Read again", and the person has to know it replaces the text
  //: (and any edit). Nothing re-runs by itself: changing the reader or the
  //: language only changes what the next press does.
  const readLabel = $("ocr-read-page-label");
  if (readLabel && hasReading && body.source !== "text-file") {
    readLabel.textContent = ocrIsPdf(ocrWorkspaceCurrent) ? "Read this page again" : "Read again";
  }
  //: Editing is for a reading of one picture. A PDF's pages are separate
  //: stored readings with no one field to write back to, so it is not offered
  //: there rather than offered and then refused.
  ocrSyncMoreMenu(hasReading && !ocrIsPdf(ocrWorkspaceCurrent), hasReading);
  ocrCloseEdit();
  //: **One filled action, and it is the next step** (INBOX 717, WORLD_CLASS_
  //: PLAN 1.2). Before anything is read, Read is; once there is text, Save as
  //: note is, and Read (now "Read again") steps back to a ghost.
  ocrStageRead(hasReading || body.source === "text-file");

  //: The badge is not decoration: a single whole-page region drawn from
  //: stored text is a *fallback*, and letting it look like something the
  //: reader found there would be a lie about where the text is.
  const labels = {
    tesseract: `ph:scan Read by ${ocrLocalName()}`,
    //: A reading corrected by hand wins over a fresh derivation (the server
    //: stores the sections under these sources, see `_set_edited_reading`).
    "edited-tesseract": "ph:pencil-simple Edited by you",
    "edited-vision": "ph:pencil-simple Edited by you",
    //: **"reading" is not a fallback badge any more, and it must not read as
    //: one.** It used to be "stored-text": one region covering the whole page,
    //: which really was a stand-in. Now the reading is split into its own
    //: typed blocks in order (`ocr.regions_from_reading`), real sections,
    //: real structure, just no rectangles, so the badge says what is true of
    //: it rather than apologising for what it lacks. The missing half is in
    //: the message underneath, worded by whether Tesseract is actually
    //: installed (INBOX 423d): install it, or switch the reader to it.
    reading: "ph:list-bullets Sections from the reading",
    //: Kept only so an older cached response does not render as "Nothing read
    //: yet", which would be wrong in the most alarming direction. Nothing
    //: emits it.
    "stored-text": "ph:text-align-left Stored text, no page positions",
    "text-file": "ph:file-text The file's own text",
    none: "ph:warning Nothing read yet",
  };
  setLabel(source, labels[body.source] || labels.none);
  //: Which model did it, the one Settings chose, named on the result so a
  //: wrong or missing model is visible here rather than only in Settings
  //: (asked for: readings "need to use the right models that are set in
  //: settings… properly manageable").
  if (body.source === "reading" || body.source === "vision") {
    //: The reader that wrote the text on screen, from the stored reading the
    //: server marked as the source of these sections, not the picker's
    //: current choice: the picker may name the other engine by now.
    const shown = ocrWorkspaceReadings.find((r) => r.in_regions);
    const by = shown
      ? shown.source === "tesseract"
        ? ocrLocalName()
        : shortModelName(String(shown.label || "").replace(/^Read by /, "")) || ocrReaderName()
      : ocrReaderName();
    source.appendChild(document.createTextNode(` · ${by}`));
    source.title = `Read by ${by}. Change the reader above, or the model in Settings.`;
  } else if (body.source === "tesseract") {
    const name = ocrReaderNameFor("tesseract");
    const local = ocrLocalName();
    source.appendChild(document.createTextNode(` · ${local === "Tesseract" ? name.replace(/^Tesseract ?/, "") || "default language" : local}`));
    source.title = local === "Tesseract"
      ? `Read by ${name}. Change the language in the line below the toolbar.`
      : `Read by ${local}.`;
  }
  source.hidden = false;
  source.classList.toggle("ocr-source-weak", body.source !== "tesseract");
  message.textContent = body.message && (hasReading || !ocrReaders.engine || ocrCan("any")) ? body.message : "";
  message.classList.toggle("hidden", !message.textContent);

  const positioned = body.source === "tesseract";
  //: **"I dont think that the regions works."** It did: there was simply
  //: nothing for it to show. Boxes are the positions the reader returned, and
  //: only Tesseract returns any: a vision model gives back the words on the
  //: page and nothing about where they sit (`ocr-page-read` renders its answer
  //: as one whole-page region on purpose, and says so in its own message). So
  //: on every vision or stored-text reading the toggle flipped a layer that
  //: was empty, which from the outside is indistinguishable from broken.
  //:
  //: A control that cannot do anything must say so rather than sit there
  //: looking live. Disabled, with the reason in its tooltip and the reader
  //: that *would* produce them named, which is also the honest argument for
  //: Tesseract still existing here.
  //: A toggle button now (INBOX 717), `aria-disabled` rather than `disabled`
  //: so the reason in its title still shows on hover and it stays in the tab
  //: order for a screen reader to hear why.
  const boxToggle = $("ocr-regions");
  if (boxToggle) {
    boxToggle.setAttribute("aria-disabled", String(!positioned));
    [boxToggle.title, boxToggle.dataset.why] = ocrBoxToggleWords(positioned);
    //: The layer follows the toggle even after a re-read, or a page read
    //: with boxes turned off would come back with them on.
    $("ocr-boxes").classList.toggle("is-hidden", positioned && boxToggle.getAttribute("aria-pressed") !== "true");
    ocrSyncToolsMenu();
  }
  const boxed = [];
  for (const region of ocrWorkspaceRegions) {
    //: `positioned` says the *reading* has boxes; `region.box` says this block
    //: does. They are the same thing today and were not always, a payload
    //: from before `box` became nullable, or a future reader that boxes some
    //: blocks and not others, would crash on `region.box.x` here. One extra
    //: check, and the list rows below still render for every block either way.
    if (positioned && region.box) boxed.push(region);

    const row = document.createElement("li");
    row.className = "ocr-region";
    row.dataset.index = String(region.index);
    //: Reachable by the keyboard (INBOX 717): one tab stop for the list, then
    //: the arrows (`ocrRoveKeys`); Enter does what a click does.
    row.tabIndex = -1;
    //: **The two panes are one document, read from either side.** Asked for
    //: directly: "each page I am on it aoto scrolls to the extracted text in
    //: the pannel for extracted text on the right, and if I click on a
    //: specific text section of extracted text in the right panel it should
    //: auto scroll me to that page on the file."
    //:
    //: This half is the click: the row records which page it came from, and
    //: `ocrWireRegionJump` (below) turns that into a page change. The other
    //: half is `ocrRevealRegionsForPage`, called wherever the page changes.
    row.dataset.page = String(ocrRegionPage(region, body));
    const head = document.createElement("div");
    head.className = "row ocr-region-head";
    //: **Where this block came from, on the row itself.** Asked for: "make it
    //: so extracted text is visually linked to the page or section it was
    //: extracted from". Two halves: *which section* is the number, and
    //: *which page* is the badge, and both are true whether or not anything
    //: measured a rectangle, which is the whole reason the reading-derived
    //: regions are worth having.
    const where = document.createElement("span");
    where.className = "chip ocr-region-where";
    //: A stored page reading carries its own page; a live region belongs to
    //: the page on screen. Reported: every stored panel said "p1" because
    //: this only ever read `body.page`.
    const ownPage = Number.isInteger(region.page) ? region.page : Number(body.page) || 0;
    const pageNumber = ownPage + 1;
    const pageCount = Number(body.pages) || 1;
    //: **Whole page, or a section of one.** This used to be read off `page`
    //: being present, which was true only because a section never carried
    //: one. It does now (`ocrDocumentReading` lists every page the app knows
    //: about, and the sections of the page on screen sit among them), so the
    //: row says which of the two it is rather than leaving it to be guessed.
    const wholePage = region.whole === true;
    if (wholePage) {
      // A stored reading is one panel per page: say the page, not "§1".
      where.textContent = `Page ${pageNumber}`;
      where.title = `The reading of page ${pageNumber}`;
    } else {
      where.textContent =
        pageCount > 1
          ? `p${pageNumber} \u00b7 \u00a7${region.index + 1}`
          : `\u00a7${region.index + 1}`;
      where.title =
        pageCount > 1
          ? `Section ${region.index + 1} of page ${pageNumber}`
          : `Section ${region.index + 1} of this page`;
    }
    head.appendChild(where);

    const kind = document.createElement("span");
    kind.className = `chip ocr-region-kind ocr-region-kind-${region.kind}`;
    //: Five kinds now, not two. Tesseract still only ever says heading/text;
    //: a reading also distinguishes lists, tables and code from prose, read
    //: off the block's own shape. An unknown kind falls back to "Text" rather
    //: than rendering `undefined`, which is the shape this repo keeps paying
    //: for elsewhere.
    chipWords(kind, { heading: "Heading", list: "List", table: "Table", code: "Code", text: "Text" }[region.kind] || "Text");
    head.appendChild(kind);
    if (region.confidence) {
      //: Confidence is the one number that tells you whether to trust a row,
      //: so it sits on the row rather than in a tooltip. Rounded to a whole
      //: percent: a reading is not 87.3% right.
      const conf = document.createElement("span");
      conf.className = "muted text-sm ocr-region-conf";
      conf.textContent = `${Math.round(region.confidence)}%`;
      conf.title = "How sure the reader was of this block";
      head.appendChild(conf);
    }
    const copy = document.createElement("button");
    copy.type = "button";
    //: **Top right, always.** Asked for: "move the copy text button to the top
    //: right in the text box". It looked like it already was, but the thing
    //: pushing it right was `.ocr-region-conf`'s own `margin-left: auto`, and
    //: only Tesseract returns a confidence. Every vision and stored-text
    //: reading therefore had no confidence row, nothing claimed the free
    //: space, and the copy button sat jammed against the "Text" chip on the
    //: left. The margin belongs on the thing that must be at the right.
    copy.className = "ghost small icon-button ocr-region-copy";
    setLabel(copy, "ph:copy");
    copy.title = "Copy this region's text";
    copy.setAttribute("aria-label", copy.title);
    copy.addEventListener("click", (event) => {
      event.stopPropagation();
      copyToClipboard(region.text, event.currentTarget);
    });
    head.appendChild(copy);
    //: **Delete this panel.** Asked for: "select on what was read and delete
    //: each extracted text panel as the delete this reading button doesn't
    //: do anything." That button deletes the reading of the page on
    //: *screen*, and with the panels for every stored page listed together
    //: the one you are looking at is usually not that page, so the delete
    //: landed on a page with nothing to delete and nothing changed. Each
    //: stored panel now removes its own page's reading.
    //: An image's reading is one panel; its delete is the header's delete.
    if (!wholePage && ocrWorkspaceCurrent && !ocrIsPdf(ocrWorkspaceCurrent)
        && body.source !== "text-file" && (region.text || "").trim()) {
      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "ghost small icon-button danger ocr-region-delete";
      setLabel(remove, "ph:trash");
      remove.title = "Delete this reading";
      remove.setAttribute("aria-label", remove.title);
      remove.addEventListener("click", (event) => {
        event.stopPropagation();
        $("ocr-delete-reading")?.click();
      });
      head.appendChild(remove);
    }
    //: Its own page's reading, deletable from the panel that shows it. Gated
    //: on the row being a whole page rather than on the badge: the badge says
    //: where the *page on screen* was read from, and the other pages in the
    //: list are stored readings whatever it says.
    if (wholePage && (region.text || "").trim()) head.appendChild(ocrPageDeleteButton(region));
    const text = document.createElement("p");
    text.className = "ocr-region-text";
    //: **A page can now have a description and no reading** (Phase 7.3), which
    //: is a state this paragraph had never had to render: an empty
    //: `contenteditable` box under a filled description reads as a reading that
    //: was lost rather than one that was never asked for. Said plainly, and not
    //: editable: typing into it would file invented text as a transcription,
    //: which is the failure `VisionOcrBody.text` exists to let people *undo*.
    const hasText = Boolean((region.text || "").trim());
    text.textContent = hasText ? region.text : "Not transcribed yet.";
    text.classList.toggle("ocr-region-text-empty", !hasText);
    //: **A misread line is fixable where you can see it.** Every reader gets
    //: words wrong: Tesseract on a bad scan, a vision model inventing a line
    //: that was not there (the failure `VisionOcrBody.text` already exists to
    //: let you correct on a *whole* image). Until now the workspace's answer
    //: to a wrong line was "copy it all out and fix it somewhere else".
    //:
    //: `contenteditable` on the one element holding that region's words, and
    //: the edit is written back into `ocrWorkspaceRegions`, which is what
    //: "Copy all", "Save as note" and "Ask about this" all read from, so a
    //: correction reaches every one of them without any of them knowing.
    //: Not persisted to the file's stored reading, and it must not silently
    //: be: this is a working copy of one page, and quietly overwriting the
    //: file's own transcription from a click in a preview would be the app
    //: deciding something it was not asked to decide.
    text.contentEditable = hasText ? "plaintext-only" : "false";
    text.spellcheck = false;
    text.title = hasText
      ? "Click to correct what was read"
      : "Nothing has been transcribed from this page yet, use Read this page";
    text.addEventListener("input", () => {
      const found = ocrWorkspaceRegions.find((item) => item.index === region.index);
      if (found) found.text = text.textContent;
    });
    //: A click in the text is a caret, not a region selection, without this
    //: the row's own handler steals the click and the caret never lands.
    text.addEventListener("click", (event) => event.stopPropagation());
    row.append(head, text);
    //: **The page's description, under the page's reading** (Phase 7.3, "a
    //: place to show it… per page, not one line under a thumbnail"). What the
    //: figures on this page *show* is a different claim from what the page
    //: *says*, so it is a separate, labelled block rather than more text
    //: appended to the transcription, the exact confusion the Library tile's
    //: own labelled fields were built to fix ("I feel the image captions and
    //: ocr extractions should be separated and labeled").
    //:
    //: Not editable, unlike the reading above it: a transcription can be
    //: *wrong* about what the page says and a person can fix it, while a
    //: description is one model's reading of a figure, re-describing it is
    //: the correction, and `Describe this page` is one click away.
    if ((region.caption || "").trim()) {
      const figures = document.createElement("p");
      figures.className = "ocr-region-caption";
      const label = document.createElement("span");
      label.className = "chip ocr-region-caption-label";
      const who = shortModelName(region.caption_model || "");
      chipWords(label, who ? `Figures · ${who}` : "Figures");
      label.title = region.caption_model
        ? `Described by ${region.caption_model}`
        : "What this page's figures, charts and diagrams show";
      //: `sentence`, not `body`, `body` is this function's own parameter, and
      //: shadowing it here would silently rebind it for everything below.
      const sentence = document.createElement("span");
      sentence.textContent = region.caption;
      figures.append(label, sentence);
      row.appendChild(figures);
    }
    row.addEventListener("click", () => ocrSelectRegion(region.index));
    ocrWireRegionJump(row);
    list.appendChild(row);
  }
  if (!ocrWorkspaceRegions.length && !body.message) {
    message.textContent = "No text was found on this page.";
    message.classList.remove("hidden");
  }
  //: The empty state replaces the server's "nothing read yet" sentence, which
  //: it says better; any other message (a reason, an error) stays under it.
  ocrPaintEmpty(body, hasReading);
  if ($("ocr-empty") && !$("ocr-empty").classList.contains("hidden")) {
    if (/^Nothing has been read/.test(message.textContent)) {
      message.textContent = "";
      message.classList.add("hidden");
    }
    //: The head's "Nothing read yet" badge says the same thing louder, in a
    //: warning's colours, over a state that is not a fault.
    source.hidden = true;
  }
  ocrPaintBoxes(boxed);
  const activeBox = ocrUi.activeRegion ? String(ocrUi.activeRegion.index) : "";
  for (const box of boxes.children) box.classList.toggle("is-active", box.dataset.index === activeBox);
  if (ocrUi.activeRegion) {
    const again = list.querySelector(
      `.ocr-region[data-index="${ocrUi.activeRegion.index}"][data-page="${ocrUi.activeRegion.page}"]`
    );
    again?.classList.add("is-active");
  }
  ocrRoveSync(list, ".ocr-region");
  //: A find that survives a re-read: the rows were just rebuilt, so the filter
  //: has to be re-applied or a typed query silently stops filtering the moment
  //: a page is re-read, which is precisely when a reader is looking for it.
  ocrApplyFind();
}

// --- outline a region, read just that (UI_MODERNISATION_PLAN Phase 7.4) -----
//
// Asked as a question, and it is a good one: *"can there be a way for the user
// to manually outline and single out regions on a pdf or similar document and
// then the ai will read what is in those regions?? like maybe the user can
// outline a graph or diagram on a pdf slide and then the user cna get the
// image or ocr model to analyse and caption that thing."*
//
// The pieces were all already here, a page raster on screen, a percentage-
// positioned overlay measured against it, two readers and a describe prompt.
// What was missing is the gesture: drag on the page, and the rectangle you
// drew becomes the thing that gets read.
//
// **The rectangle is kept in fractions of the stage, not in pixels**, exactly
// as `.ocr-box` positions are (core/ocr.py returns fractions for the same
// reason): the pane resizes, the zoom changes, and a pixel rectangle would
// drift off the thing it was drawn around. Fractions also convert to *source*
// pixels for the crop with one multiplication by `naturalWidth`.

//: The rectangle currently drawn, in fractions of the page, or null.
let ocrRegionRect = null;
//: The pointer drag in progress: where it started (fractions) and which
//: element captured the pointer, so a drag that leaves the stage still ends.
let ocrRegionDrag = null;

//: **How small is a mis-click.** Measured against the running app: a plain
//: click on the page reports a 0-2px "drag", and treating that as a region
//: would pop the offer open every time somebody clicked the page to focus it.
//: In fractions rather than pixels so it means the same thing at every zoom.
const OCR_REGION_MIN = 0.01;

//: The stage the select layer is currently inside, the single stage in
//: one-page mode, or the current page's own stage in continuous mode. The page
//: picture is its `<img>`, which is what the crop is taken from.
function ocrSelectStage() {
  return $("ocr-select")?.parentElement || null;
}

function ocrSelectImage() {
  return ocrSelectStage()?.querySelector("img") || null;
}

//: Keep the overlays together. `#ocr-boxes` is moved into the current
//: page's stage in continuous mode (see `ocrLoadPage`); the select layer has
//: to follow it or a drag would be measured against a stage that is not on
//: screen: and `ocrTearDownScroll` has to bring them home again. Live Text
//: goes too (OPEN 1068): it is the current page's words, and it stayed on the
//: single-page stage, so the scroll layout had none.
function ocrMoveOverlays(target) {
  if (!target) return;
  for (const id of ["ocr-select", "ocr-boxes", "ocr-live-text"]) {
    const layer = $(id);
    if (layer && layer.parentElement !== target) target.appendChild(layer);
  }
}

function ocrClearRegionSelection() {
  ocrRegionRect = null;
  ocrRegionDrag = null;
  $("ocr-select")?.replaceChildren();
  $("ocr-region-popover")?.classList.add("hidden");
}

//: Draw (or redraw) the marquee for `ocrRegionRect`. Percentages against the
//: select layer, which is `inset: 0` on the stage: the same geometry every
//: region box already uses, so the two cannot disagree about where the page is.
function ocrPaintRegionRect() {
  const layer = $("ocr-select");
  if (!layer) return;
  layer.replaceChildren();
  if (!ocrRegionRect) return;
  const marquee = document.createElement("div");
  marquee.className = "ocr-marquee";
  marquee.style.left = `${ocrRegionRect.x * 100}%`;
  marquee.style.top = `${ocrRegionRect.y * 100}%`;
  marquee.style.width = `${ocrRegionRect.w * 100}%`;
  marquee.style.height = `${ocrRegionRect.h * 100}%`;
  layer.appendChild(marquee);
}

//: Where the offer sits: under the rectangle when there is room below it,
//: above it when there is not. Measured against `#ocr-page-pane`, which is the
//: popover's positioned parent, so this stays right as the pane scrolls.
function ocrPlaceRegionPopover() {
  const popover = $("ocr-region-popover");
  const pane = $("ocr-page-pane");
  const layer = $("ocr-select");
  if (!popover || !pane || !layer || !ocrRegionRect) return;
  popover.classList.remove("hidden");
  const label = $("ocr-region-size");
  //: Written before the offer is measured: its width is part of what is measured.
  if (label) {
    //: What was outlined, in the page's own terms. A rectangle with no size
    //: on it is the same offer whether you grabbed one chart or the whole
    //: page, and the answer that comes back would not say which.
    label.textContent = `${Math.round(ocrRegionRect.w * 100)}% × ${Math.round(
      ocrRegionRect.h * 100
    )}% of page ${ocrWorkspacePage + 1}`;
  }
  //: Measured from the pane's left edge, not from wherever it stood last time.
  popover.style.left = "0px";
  const stage = layer.getBoundingClientRect();
  const box = pane.getBoundingClientRect();
  const size = popover.getBoundingClientRect();
  const bottom = stage.top + (ocrRegionRect.y + ocrRegionRect.h) * stage.height;
  const top = stage.top + ocrRegionRect.y * stage.height;
  //: `+ 8` is one gap between the rectangle and the offer; `--space-*` cannot
  //: be read from here, and a bare number in a *measurement* is not a token
  //: the design lint is about (it lints declarations in CSS, and this is a
  //: computed pixel offset, not a style rule).
  const gap = 8;
  const wantBelow = bottom + gap + size.height <= box.bottom;
  const y = wantBelow ? bottom + gap : Math.max(box.top + gap, top - gap - size.height);
  const centre = stage.left + (ocrRegionRect.x + ocrRegionRect.w / 2) * stage.width;
  //: Clamped the "pin to the margin" way round rather than the "hang off the
  //: edge" way: the same fix the selection kebab's own comment in app.js
  //: records, and for the same reason: when the panel is wider than the pane,
  //: `Math.min(Math.max(...))` puts it at a negative offset.
  const x = Math.max(
    box.left + gap,
    Math.min(centre - size.width / 2, box.right - size.width - gap)
  );
  //: `+ scrollLeft/scrollTop` because the offer is absolutely positioned inside
  //: `#ocr-page-pane`, which is itself a scroll container: `x`/`y` are viewport
  //: coordinates, and an absolute offset is measured from the pane's padding
  //: box *before* scrolling. Without these two terms the offer lands correctly
  //: only while the pane happens to be scrolled to the top.
  popover.style.left = `${Math.round(x - box.left + pane.scrollLeft)}px`;
  popover.style.top = `${Math.round(y - box.top + pane.scrollTop)}px`;
}

//: Pointer position as a fraction of the stage, clamped to it: a drag that
//: leaves the page still ends on the page's edge rather than describing a
//: rectangle that is partly off it.
function ocrRegionPoint(event) {
  const layer = $("ocr-select");
  if (!layer) return null;
  const box = layer.getBoundingClientRect();
  if (!box.width || !box.height) return null;
  return {
    x: Math.min(1, Math.max(0, (event.clientX - box.left) / box.width)),
    y: Math.min(1, Math.max(0, (event.clientY - box.top) / box.height)),
  };
}

//: The crop, as a PNG blob, taken from the page raster at its own resolution.
//: `naturalWidth`, not the rendered width: the page is rasterised at 2x
//: (`pdfpages.RENDER_SCALE`) precisely so small type is legible to a model,
//: and cropping from the displayed size would throw that away before the model
//: ever saw it. Same-origin image, so the canvas is not tainted.
async function ocrRegionCrop() {
  const img = ocrSelectImage();
  if (!img || !ocrRegionRect || !img.naturalWidth) return null;
  const sx = Math.round(ocrRegionRect.x * img.naturalWidth);
  const sy = Math.round(ocrRegionRect.y * img.naturalHeight);
  const sw = Math.max(1, Math.round(ocrRegionRect.w * img.naturalWidth));
  const sh = Math.max(1, Math.round(ocrRegionRect.h * img.naturalHeight));
  const canvas = document.createElement("canvas");
  canvas.width = sw;
  canvas.height = sh;
  const context = canvas.getContext("2d");
  if (!context) return null;
  context.drawImage(img, sx, sy, sw, sh, 0, 0, sw, sh);
  return new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
}

//: One answer about one rectangle, in the pane where the reading already is.
//: Focused as it arrives, the request takes seconds and the reader has
//: usually looked away, so an answer that appears silently below the fold is
//: an answer nobody reads. `tabIndex = -1` rather than 0: it is a destination
//: for focus, not another stop on the way through the pane.
function ocrShowRegionResult({ mode, page, rect, text, model, message }) {
  const holder = $("ocr-region-results");
  if (!holder) return;
  holder.classList.remove("hidden");
  const card = document.createElement("article");
  card.className = "ocr-region-result";
  card.tabIndex = -1;
  const head = document.createElement("div");
  head.className = "row ocr-region-head";
  const where = document.createElement("span");
  where.className = "chip ocr-region-where";
  chipWords(where, `Page ${page + 1} · region`);
  where.title = `A ${Math.round(rect.w * 100)}% × ${Math.round(
    rect.h * 100
  )}% rectangle you outlined on page ${page + 1}`;
  const kind = document.createElement("span");
  kind.className = "chip ocr-region-kind";
  chipWords(kind, mode === "describe" ? "Description" : "Text");
  head.append(where, kind);
  if (model) {
    const who = document.createElement("span");
    who.className = "muted text-sm";
    who.textContent = shortModelName(model);
    who.title = model;
    head.appendChild(who);
  }
  const copy = document.createElement("button");
  copy.type = "button";
  copy.className = "ghost small icon-button ocr-region-copy";
  setLabel(copy, "ph:copy");
  copy.title = "Copy this answer";
  copy.setAttribute("aria-label", copy.title);
  copy.addEventListener("click", (event) => {
    event.stopPropagation();
    copyToClipboard(text || message || "", event.currentTarget);
  });
  head.appendChild(copy);
  const remove = document.createElement("button");
  remove.type = "button";
  remove.className = "ghost small icon-button danger ocr-region-delete";
  setLabel(remove, "ph:x");
  remove.title = "Dismiss this answer";
  remove.setAttribute("aria-label", remove.title);
  const take = () => {
    card.remove();
    holder.classList.toggle("hidden", !holder.childElementCount);
  };
  const put = () => {
    holder.prepend(card);
    holder.classList.remove("hidden");
  };
  remove.addEventListener("click", (event) => {
    event.stopPropagation();
    take();
    offerUndo("Dismiss a region's answer", "Answer dismissed.", put, take);
  });
  head.appendChild(remove);
  const body = document.createElement("p");
  body.className = "ocr-region-text";
  //: Nothing found is a real answer and is said as one, an empty card would
  //: read as a request that silently failed.
  body.textContent = text || message || "Nothing came back for that region.";
  body.classList.toggle("ocr-region-text-empty", !text);
  card.append(head, body);
  //: Newest first: the previous answers are still worth keeping (that is the
  //: point of outlining several things), but the one just asked for is the one
  //: being waited on.
  holder.prepend(card);
  card.focus();
  //: A region read stores nothing (`_read_region`): its answer is this card,
  //: so its undo takes the card away and redo puts it back.
  pushUndo(mode === "describe" ? "Describe a region" : "Read a region", take, put);
}

//: Read or describe whatever is outlined. Everything about *what* to run lives
//: server-side (`_read_region`, routes_files.py); this decides which file, and
//: hands over exactly the pixels that were outlined.
async function ocrRunRegion(mode) {
  const image = ocrWorkspaceCurrent;
  if (!image || !ocrRegionRect) return;
  const rect = { ...ocrRegionRect };
  const page = ocrWorkspacePage;
  const buttons = [$("ocr-region-read"), $("ocr-region-describe")];
  //: A describe is always the vision model; a read goes to the reader the
  //: picker names, or to the one that can run when it cannot (see
  //: `ocrChooseReader`).
  const chosen = mode === "describe" ? { reader: ocrReader(), said: "" } : await ocrChooseReader();
  if (!chosen.reader) {
    $("ocr-message").textContent = chosen.said;
    $("ocr-message").classList.remove("hidden");
    toast(chosen.said, "info");
    return;
  }
  buttons.forEach((b) => b && (b.disabled = true));
  const blob = await ocrRegionCrop();
  if (!blob) {
    buttons.forEach((b) => b && (b.disabled = false));
    toast("That region couldn't be cut out of the page.", true, { action: ["Try again", () => ocrRunRegion(mode)] });
    return;
  }
  const form = new FormData();
  form.append("crop", blob, "region.png");
  form.append("page", String(page));
  form.append("mode", mode);
  form.append("reader", chosen.reader);
  const base = image._isAttachment ? `/files/${image.id}` : `/media/${image.id}`;
  const label = mode === "describe" ? "Describing that region…" : "Reading that region…";
  $("ocr-message").textContent = label;
  $("ocr-message").classList.remove("hidden");
  //: The rectangle goes as soon as the request is away. Asked for: "the
  //: rectangle is cleared after", and it is also what makes a second region
  //: drawable while the first is still being read.
  ocrClearRegionSelection();
  try {
    //: **The headers are replaced, not merged, and that is deliberate.**
    //: `api()` sends `Content-Type: application/json` by default, and a
    //: FormData body with that header has no multipart boundary, measured
    //: against the running app, the server answered 405 before any of this
    //: request's fields were ever looked at. Overriding `headers` drops that
    //: default so the browser writes its own boundary; the two headers the
    //: server actually needs are put back by hand. Same handling as every
    //: other FormData post in this app (`attachImageFiles` in chat-attach.js says so
    //: in its own comment).
    const answer = await apiJson(`${base}/region-read`, {
      method: "POST",
      headers: authHeaders(),
      body: form,
    });
    ocrShowRegionResult({
      mode: answer.mode || mode,
      page: Number.isInteger(answer.page) ? answer.page : page,
      rect,
      text: (answer.text || "").trim(),
      model: answer.model || "",
      message: answer.message || "",
    });
    $("ocr-message").classList.add("hidden");
  } catch (error) {
    $("ocr-message").textContent = error.message || "That region couldn't be read.";
    $("ocr-message").classList.remove("hidden");
    toast(error.message || "That region couldn't be read.", true);
  } finally {
    buttons.forEach((b) => b && (b.disabled = false));
  }
}

//: Everything this document has already had read off it, from the store the
//: read endpoints write to. Never throws: a document with no readings and a
//: backend that cannot answer are the same thing here, nothing to show.
async function ocrStoredPageReads(image, signal) {
  if (!image) return null;
  const base = image._isAttachment ? `/files/${image.id}` : `/media/${image.id}`;
  return apiJson(`${base}/page-reads`, signal ? { signal } : {}).catch(() => null);
}
