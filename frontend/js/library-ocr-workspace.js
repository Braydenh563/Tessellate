// library-ocr-workspace.js: the OCR workspace: rail, sizing, pane and PDF render, out of library.js (L-world-class-914 size cap).
// Classic script, loaded right before library.js, so top-level order is unchanged.

//: **Which list the rail is showing.** "pages" is only reachable while a PDF
//: is open; the other two are always available, which is the point.
let ocrRailMode = "images";

//: Build the switch above the rail. Rebuilt on every rail render because the
//: counts change with the notebook and the "Pages" segment only exists while
//: a paged document is open.
function ocrRenderRailSwitch(current) {
  const host = $("ocr-rail-switch");
  if (!host) return;
  const siblings = ocrSiblingCache || [];
  const segments = [
    {
      id: "images",
      label: "Images",
      count: siblings.filter((row) => row._isImage).length,
      title: "Every picture in the notebook",
    },
    {
      id: "files",
      label: "Files",
      count: siblings.filter((row) => !row._isImage && ocrCanOpen(row)).length,
      title: "Every document the reader can open",
    },
  ];
  //: **Pages is the open file's** (the owner: "pages should only show if a
  //: file is selected and open/being viewed on the ocr workspace"). Decided by
  //: the file on screen, never the caller's argument (a sibling list that
  //: resolved after the view moved on passed the PDF it was opened with), and
  //: by the count recorded for that file, never the last count set.
  const viewing = ocrWorkspaceCurrent;
  const paged = Boolean(viewing) && ocrIsPdf(viewing) && !ocrIsTextFile(viewing)
    && ocrPagesKnown && ocrUi.pagesFor === ocrRailKey(viewing) && ocrWorkspacePages > 1;
  //: Only beside Files (the owner: "if im on files and go back to imags, the
  //: pages is still there"): Pages is the open file's own view, so the Images
  //: list does not carry it even while that file stays in the viewer.
  if (paged && ocrRailMode !== "images") {
    segments.push({
      id: "pages",
      label: "Pages",
      count: ocrWorkspacePages,
      title: "The document's pages", description: "The pages of the document you are reading",
    });
  }
  const outline = viewing ? ocrUi.outlines.get(ocrRailKey(viewing)) || [] : [];
  if (outline.length && ocrRailMode !== "images") {
    segments.push({ id: "contents", label: "Contents", count: outline.length, title: "The document's own headings" });
  }
  host.replaceChildren();
  //: One segment is not a choice. Hidden rather than rendered inert, for the
  //: same reason the box-overlay toggle is disabled when there is nothing to
  //: show: a control that cannot do anything teaches that the feature is
  //: broken.
  //: Always shown: the switch is how the reader moves between everything
  //: in the space, so an empty side reads as "no files yet" (disabled, 0)
  //: rather than as a control that comes and goes.
  //: A one-page document offers no Pages segment, so "pages" mode would
  //: leave the rail empty and no tab lit (measured): fall back to Files.
  //: **Only once the count is known** (INBOX 717, measured): the sibling list
  //: usually arrives before the page count, so a three-page PDF opened with
  //: the rail on Files and its own pages one press away, and `ocrBuildPageRail`
  //: then returned early because the mode was no longer "pages".
  const pending = Boolean(viewing) && ocrIsPdf(viewing) && !ocrPagesKnown;
  if ((ocrRailMode === "pages" && !paged && !pending) || (ocrRailMode === "contents" && !outline.length)) {
    ocrRailMode = viewing?._isImage ? "images" : "files";
  }
  const usable = segments;
  host.classList.remove("hidden");
  for (const segment of usable) {
    const button = document.createElement("button");
    button.disabled = segment.count === 0;
    button.type = "button";
    button.className = "ocr-rail-tab";
    button.dataset.mode = segment.id;
    button.setAttribute("role", "tab");
    const active = segment.id === ocrRailMode;
    button.classList.toggle("is-active", active);
    button.setAttribute("aria-selected", String(active));
    button.setAttribute("aria-controls", "ocr-rail");
    button.title = segment.title;
    if (segment.description) button.setAttribute("aria-description", segment.description);
    const name = document.createElement("span");
    name.textContent = segment.label;
    const count = document.createElement("span");
    count.className = "ocr-rail-tab-count";
    count.textContent = String(segment.count);
    button.append(name, count);
    button.addEventListener("click", () => {
      ocrRailMode = segment.id;
      ocrRenderRail(ocrWorkspaceCurrent || current);
      host.querySelector(".is-active")?.focus(); // the strip was drawn again under the press
    });
    host.appendChild(button);
  }
}

//: Fill the rail for whichever mode is selected. "pages" is left to
//: `ocrLoadPage`, which is the only thing that knows the page count.
function ocrRenderRail(current) {
  const rail = $("ocr-rail");
  if (!rail) return;
  ocrRenderRailSwitch(current);
  if (ocrRailMode === "pages") return; // the page rail is built elsewhere
  //: The outline panel (28.4 row 8): the PDF's bookmarks, indented by level,
  //: each a press to its page; the lit one is the last heading at or before it.
  const outlineRail = (image) => {
    const outline = (image && ocrUi.outlines.get(ocrRailKey(image))) || [];
    rail.dataset.pagesFor = "";
    rail.replaceChildren();
    const lit = outline.reduce((at, entry, index) => (entry.page <= ocrWorkspacePage ? index : at), -1);
    outline.forEach((entry, index) => {
      const item = document.createElement("button");
      item.type = "button";
      item.className = "ocr-rail-item ocr-outline-item";
      item.dataset.key = `outline:${index}`;
      item.dataset.level = String(Math.min(Number(entry.level) || 0, 3));
      const name = document.createElement("span");
      name.className = "ocr-rail-name";
      name.textContent = entry.title;
      item.append(name);
      item.title = `${entry.title}, page ${entry.page + 1}`;
      item.classList.toggle("is-active", index === lit);
      item.setAttribute("aria-current", index === lit ? "true" : "false");
      item.addEventListener("click", () => ocrLoadPage(image, entry.page));
      rail.appendChild(item);
    });
    rail.classList.remove("hidden");
    ocrRoveSync(rail, ".ocr-rail-item");
  };
  if (ocrRailMode === "contents") return outlineRail(ocrWorkspaceCurrent || current);
  const siblings = (ocrSiblingCache || []).filter(
    (row) => ocrCanOpen(row) && (ocrRailMode === "images" ? row._isImage : !row._isImage)
  );
  ocrWorkspaceImages = siblings;
  rail.dataset.pagesFor = "";
  rail.replaceChildren();
  const currentKey = current ? ocrRailKey(current) : "";
  for (const row of siblings) {
    const item = document.createElement("button");
    item.type = "button";
    item.className = "ocr-rail-item";
    item.dataset.key = ocrRailKey(row);
    item.classList.toggle("is-active", item.dataset.key === currentKey);
    if (row._isImage) {
      const thumb = document.createElement("img");
      thumb.src = mediaSrc(row.url);
      thumb.alt = "";
      thumb.loading = "lazy";
      item.appendChild(thumb);
    } else {
      //: A PDF has no thumbnail to fetch without rasterising it, and a broken
      //: `<img>` in a rail reads as a missing file rather than as a document.
      const glyph = document.createElement("span");
      glyph.className = "ocr-rail-glyph";
      //: The icon says what the file is, every non-image was a PDF glyph,
      //: so a .csv and a .docx both claimed to be PDFs in the rail.
      setLabel(glyph, ocrIsPdf(row) ? "ph:file-pdf" : ocrIsTextFile(row) ? "ph:file-text" : "ph:file");
      item.appendChild(glyph);
    }
    const name = document.createElement("span");
    name.className = "ocr-rail-name";
    name.textContent = pictureName(row);
    item.appendChild(name);
    item.title = pictureName(row);
    item.addEventListener("click", () => ocrOpenSibling(row));
    rail.appendChild(item);
  }
  rail.classList.toggle("hidden", !siblings.length);
  ocrRoveSync(rail, ".ocr-rail-item");
}

//: Opening a *different* thing from the rail, as opposed to a different page
//: of the same thing. A PDF resets the paging state and takes the page rail;
//: an image keeps the sibling rail it was picked from.
function ocrOpenSibling(row) {
  if (ocrIsPdf(row)) {
    ocrWorkspacePage = 0;
    //: A file seen before shows its length in the pill at the click.
    ocrWorkspacePages = ocrPageCounts.get(ocrRailKey(row)) || 1;
    ocrPagesKnown = false;
    ocrRailMode = "pages";
    ocrTearDownScroll();
    ocrLoadPage(row, 0);
    return;
  }
  //: Reported: "when clicking on images, it doesn't even go onto them and
  //: just stays on the file I was on." Opening an image from a document that
  //: was in continuous mode hit `ocrLoadPage`'s continuous branch: which
  //: only moves the region overlay between the pages already on screen and
  //: never sets the image, so the PDF's pages stayed put. An image is one
  //: page: leave the document's scroll stages and paging behind first.
  ocrTearDownScroll();
  ocrWorkspacePage = 0;
  ocrWorkspacePages = 1;
  ocrPagesKnown = false;
  //: A picture or a text file has no pages: the rail goes back to its list.
  if (ocrRailMode === "pages") ocrRailMode = row._isImage ? "images" : "files";
  ocrLoadPage(row);
  ocrRenderRail(row);
}

//: `page` is the page to open at, zero-based: the viewer passes the one being
//: looked at. Without one a document opens where it was last left.
function openOcrWorkspace(image, images, page) {
  surfaceBuild("ocr");
  const overlay = $("ocr-workspace");
  if (!overlay) return;
  //: Clamped at 0 here rather than trusted: a caller with a stale page number
  //: (a document re-read since, a negative from an off-by-one) must land on a
  //: real page, and `ocrLoadPage` clamps the upper end against the count it
  //: learns from the region response.
  const startPage = Math.max(0, Number(page ?? ocrPageLeft(image)) || 0);
  ocrWorkspacePage = startPage;
  ocrWorkspacePages = 1;
  ocrPagesKnown = false;
  //: Answers about regions belong to the file they were asked about. They are
  //: not stored anywhere, so opening another document has to take them away
  //: rather than leave them looking like something known about the new one.
  $("ocr-region-results").replaceChildren();
  $("ocr-region-results").classList.add("hidden");
  ocrMarkRegion(false);
  ocrStartFiles();
  ocrClearRegionSelection();
  //: The remembered mode is *wanted*, not yet applied: whether it can be
  //: honoured depends on the page count, which only the region response
  //: knows. `ocrLoadPage` turns it on once that comes back. The teardown here
  //: deliberately does **not** go through `ocrSetViewMode("page")`, that
  //: writes the preference, and opening a document would quietly forget that
  //: you read in continuous mode.
  ocrTearDownScroll();
  ocrViewMode = ocrStoredViewMode();
  ocrSyncViewButtons();
  ocrWatchPane();
  //: Both answers change while the app runs, a model gets loaded, an extra
  //: gets installed: so the picker is rebuilt on every open, not at boot.
  ocrLoadReaders();
  $("ocr-find").value = "";
  const rail = $("ocr-rail");
  //: A document's rail is its *pages*; a gallery image's rail is the other
  //: images beside it. Two different lists in one strip, so the page rail is
  //: built from the region response (which knows the page count) and this
  //: sibling rail is built here.
  //: **The rail no longer depends on the caller.** Whatever list was passed
  //: seeds the cache so a gallery open still paints instantly, but the
  //: workspace then loads the rest itself, which is what makes it navigable
  //: when opened from the lightbox, from the reopen toast, or from a
  //: still-running read, all three of which passed nothing.
  //: Reported: "the images/pages selector disappears when on the images
  //: and only shows on files." The gallery seeded this cache with *its*
  //: list, images only, and the loader below then treated the cache as
  //: complete, so the Files count was 0 and the switch hid itself. The
  //: seed still paints the rail instantly; the full list always follows.
  const seeded = Array.isArray(images) && images.length && !ocrSiblingCache;
  if (seeded) ocrSiblingCache = images;
  ocrRailMode = ocrIsPdf(image) ? "pages" : image._isImage ? "images" : "files";
  rail.dataset.pagesFor = "";
  rail.replaceChildren();
  rail.classList.add("hidden");
  //: Below 600 the reader is the screen, not a dialog over it: the sheet
  //: recipe's `page` variant, stamped by `ocrPhonePage` in phone-shell.js, which is
  //: the only file allowed to write a variant class (DESIGN.md's "A sheet"
  //: row, `tests/test_ui_recipes.py`). Called before the overlay is shown so
  //: the first frame is already the right shape: a dialog that arrives as a
  //: card and becomes the page a frame later is a flash of the wrong thing.
  ocrPhonePage(window.matchMedia(PHONE_TABS).matches);
  //: Remembered for the close, which hands focus back to it (L-ui-modernisation-338).
  if (overlay.classList.contains("hidden")) overlay.ocrOpener = document.activeElement;
  overlay.classList.remove("hidden");
  //: Focus starts inside the window, on its first control, not on <body> (audit 1029 X21).
  $("ocr-close")?.focus({ preventScroll: true });
  //: The tool row is measured once it has a size (INBOX 717), and again
  //: whenever the card does.
  ocrWatchDock();
  ocrScheduleFitDock();
  if (ocrIsPdf(image)) {
    ocrWorkspaceImages = [];
    ocrLoadPage(image, startPage);
  } else {
    //: An image is one page; a `startPage` for it would be a number with
    //: nothing to point at.
    ocrLoadPage(image);
  }
  //: Fetched after the overlay is up and the first page is loading, so the
  //: rail filling in never delays the thing you actually opened. A failure
  //: leaves the rail empty, which is exactly where it started.
  ocrLoadSiblings({ force: Boolean(seeded) })
    .then(() => ocrRenderRail(image))
    .catch(() => {});
}

//: **The whole page, in a pane that is the wrong shape for it.** See the
//: matching CSS comment for why this is not `max-height: 100%`: the stage's
//: height is `auto`, so a percentage cap against it computes to none, and
//: `object-fit` would letterbox the picture inside the box the region overlay
//: is measured against. Setting the stage's *width* keeps the stage exactly
//: as big as the picture, which is what makes a percentage-positioned box
//: land on the words it names.
function ocrFitStage() {
  for (const [stage, img] of ocrVisibleStages()) ocrSizeStage(stage, img);
}

//: Every stage currently on screen, paired with its picture. One in one-page
//: mode; one per page in continuous mode, which is why sizing had to stop
//: being a function that knew there was exactly one `#ocr-stage`.
function ocrVisibleStages() {
  if (ocrViewMode === "scroll" && !$("ocr-scroll")?.classList.contains("hidden")) {
    return [...document.querySelectorAll("#ocr-scroll .ocr-stage")].map((stage) => [
      stage,
      stage.querySelector("img"),
    ]);
  }
  return [[$("ocr-stage"), $("ocr-image")]];
}

function ocrSizeStage(stage, img) {
  const pane = $("ocr-page-pane");
  if (!pane || !stage || !img) return;
  const naturalWidth = img.naturalWidth || 0;
  const naturalHeight = img.naturalHeight || 0;
  if (!naturalWidth || !naturalHeight) return;
  if (!pane.classList.contains("is-fit")) {
    //: Actual size means the page's own pixels. Left to CSS the stage
    //: shrink-to-fits the pane instead, measured: an 800px-wide scan came
    //: back 757px wide, which is neither fit nor actual.
    stage.style.width = `${naturalWidth}px`;
    return;
  }
  //: The pane's *content* box: its padding is not room the picture can use.
  const style = getComputedStyle(pane);
  const availableWidth =
    pane.clientWidth - Number.parseFloat(style.paddingLeft) - Number.parseFloat(style.paddingRight);
  const availableHeight =
    pane.clientHeight - Number.parseFloat(style.paddingTop) - Number.parseFloat(style.paddingBottom);
  if (availableWidth <= 0 || availableHeight <= 0) return;
  //: Never upscale: a small screenshot blown up to fill the pane is blurry
  //: and says nothing more than it did at its own size.
  //: The width by default: a page fitted whole into half a window is a page
  //: nobody can read (441px of 769 at 1440, measured).
  const tall = ocrUi.fitMode === "page" ? availableHeight / naturalHeight : 1;
  const scale = Math.min(availableWidth / naturalWidth, tall, 1);
  stage.style.width = `${Math.floor(naturalWidth * scale)}px`;
}

//: **The page rendered at a tenth of its size, and nothing in the source was
//: wrong.** Reported: *"fix ... the view of individual pages"*, with a
//: screenshot of a slide the size of a postage stamp in a pane ten times
//: bigger.
//:
//: Measured rather than reasoned about, because reading the code proved
//: nothing: every line of `ocrSizeStage` is right. At the moment the `<img>`
//: fires `load`, `#ocr-page-pane` measures **142px** wide; a beat later it
//: measures **769px**, and re-running the very same sizing code then produces
//: the correct 757px stage every time. The grid had not settled, and the fit
//: was computed against a pane that was about to stop existing at that size.
//: It was intermittent, four runs in a row wrong, two right, which is
//: exactly why "it looks fine here" kept closing it.
//:
//: A ResizeObserver is the fix that does not depend on winning the race: fit
//: is already a *mode* rather than a number in this file, so the honest
//: implementation is to re-fit whenever the box being fitted into changes
//: size. It covers the three other cases that had the same bug and were never
//: reported: the rail appearing when a second page is found (which narrows
//: this pane), the window resizing, and the dialog opening on a page whose
//: picture was already in cache.
let ocrPaneObserver = null;

function ocrWatchPane() {
  if (ocrPaneObserver || typeof ResizeObserver === "undefined") return;
  const pane = $("ocr-page-pane");
  if (!pane) return;
  ocrPaneObserver = new ResizeObserver(() => {
    if ($("ocr-workspace")?.classList.contains("hidden")) return;
    //: Only Fit depends on the pane's size. At a fixed zoom the stage is the
    //: page's own pixels and re-running this would fight the user's scroll.
    if (ocrZoom === null) ocrApplyZoom();
  });
  ocrPaneObserver.observe(pane);
}

//: **What "100%" means for a page that was rendered rather than photographed.**
//:
//: Reported: *"the document at 100% zoom is still zoomed in and I cant zoom
//: out."* Both halves were true. A PDF page is rasterised at
//: `pdfpages.RENDER_SCALE` (2.0: ~144 DPI, picked so a vision model can read
//: small type), so the PNG's own pixels are twice the page's nominal size and
//: "Actual size" was a 200% view wearing a 100% label. And the control was a
//: two-state segment, so there was no way down from it.
//:
//: An image is its own pixels and needs no correction; only a rendered page
//: does, which is why this is keyed on the file being a PDF rather than on a
//: number carried in the response.
const OCR_PDF_RENDER_SCALE = 2;
//: The steps the ± buttons walk. Wide at the bottom because reading a scan at
//: 50% is a real thing to want, and fine at the top because the point of
//: zooming into an OCR page is to check one word.
const OCR_ZOOM_STEPS = [0.25, 0.5, 0.75, 1, 1.25, 1.5, 2, 3, 4];
//: `null` means Fit: the mode, not a number, so resizing the window keeps
//: fitting rather than freezing at whatever fit happened to be.
let ocrZoom = null;

function ocrNaturalScale() {
  return ocrIsPdf(ocrWorkspaceCurrent) ? OCR_PDF_RENDER_SCALE : 1;
}

function ocrApplyZoom() {
  const pane = $("ocr-page-pane");
  const stage = $("ocr-stage");
  const img = $("ocr-image");
  const label = $("ocr-zoom-level");
  if (!pane || !stage || !img) return;
  pane.classList.toggle("is-fit", ocrZoom === null);
  if (ocrZoom === null) {
    ocrFitStage();
    ocrUi.fitLevel = ocrShownZoom();
  }
  //: The page's own size on paper is the rendered width divided by the scale
  //: it was rendered at; the zoom multiplies *that*, so 100% is 100%. Applied
  //: to every stage on screen, which in continuous mode is every page.
  for (const [pageStage, pageImg] of ocrZoom === null ? [] : ocrVisibleStages()) {
    const natural = pageImg?.naturalWidth || 0;
    if (!pageStage || !natural) continue;
    pageStage.style.width = `${Math.round((natural / ocrNaturalScale()) * ocrZoom)}px`;
  }
  if (!label) return;
  //: Always the size the page really has: "Fit" said which button was pressed
  //: and not how large the print was.
  const percent = Math.round(ocrShownZoom() * 100);
  label.textContent = `${percent}%`;
  label.setAttribute("aria-label", `Zoom level: ${percent}%. Press ${percent === 100 ? "to fit the page" : "for 100%"}`);
}

//: The level on screen as a number: Fit is whatever Fit currently *is*, so a
//: step or a pinch from Fit starts where the picture is rather than at 100%.
function ocrShownZoom() {
  if (ocrZoom !== null) return ocrZoom;
  const [stage, img] = ocrVisibleStages()[0] || [];
  const shown = stage ? stage.getBoundingClientRect().width : 0;
  const paper = (img?.naturalWidth || 0) / ocrNaturalScale();
  return paper && shown ? shown / paper : 1;
}

//: **A pinch zooms about the fingers** (WORLD_CLASS_PLAN 28.4 row 3): the point of the page taken hold of stays under
//: (clientX, clientY), where the buttons keep the middle (`ocrKeepCentre`). The hold lasts the gesture: while the page is
//: smaller than its pane it is centred and cannot follow, and a point taken again each event drifted (137px on a 600 dpi plan).
function ocrHold(clientX, clientY) {
  const away = (box) => Math.max(box.top - clientY, clientY - box.bottom, 0);
  const [near] = ocrVisibleStages().map(([stage]) => ({ stage, box: stage.getBoundingClientRect() })).sort((a, b) => away(a.box) - away(b.box));
  if (!near?.box.width) return null;
  const { stage, box } = near;
  return { stage, fx: (clientX - box.left) / box.width, fy: (clientY - box.top) / box.height };
}

//: From the first step, or a fit smaller than that (a 600 dpi plan fits at 11%), to the last.
function ocrZoomAbout(level, clientX, clientY, hold = ocrHold(clientX, clientY)) {
  const pane = $("ocr-page-pane");
  if (!pane || !hold) return;
  ocrZoom = Math.min(OCR_ZOOM_STEPS.at(-1), Math.max(Math.min(OCR_ZOOM_STEPS[0], ocrUi.fitLevel || 1), level));
  ocrApplyZoom();
  const box = hold.stage.getBoundingClientRect();
  pane.scrollLeft += box.left + hold.fx * box.width - clientX;
  pane.scrollTop += box.top + hold.fy * box.height - clientY;
  ocrSyncZoomButtons();
}

function ocrStepZoom(direction) {
  ocrZoom = ocrShownZoom();
  const steps = OCR_ZOOM_STEPS;
  const next =
    direction > 0
      ? steps.find((step) => step > ocrZoom + 0.001)
      : [...steps].reverse().find((step) => step < ocrZoom - 0.001);
  ocrZoom = next ?? ocrZoom;
  ocrKeepCentre(() => ocrApplyZoom());
  ocrSyncZoomButtons();
}

//: **A zoom keeps what you were looking at in the middle** (INBOX 717,
//: measured: one step in from 200% moved the pane's centre from 50% of the
//: page to 33%, so the line being read slid off towards the bottom right).
//: The centre is kept as a fraction of the content and put back after the
//: page has its new size.
function ocrKeepCentre(apply) {
  const pane = $("ocr-page-pane");
  if (!pane) return apply();
  const x = (pane.scrollLeft + pane.clientWidth / 2) / Math.max(1, pane.scrollWidth);
  const y = (pane.scrollTop + pane.clientHeight / 2) / Math.max(1, pane.scrollHeight);
  apply();
  pane.scrollLeft = x * pane.scrollWidth - pane.clientWidth / 2;
  pane.scrollTop = y * pane.scrollHeight - pane.clientHeight / 2;
  return undefined;
}

//: From a zoom, back to the fit it left; from a fit, the other one.
function ocrToggleFit() {
  if (ocrZoom === null) ocrUi.fitMode = ocrUi.fitMode === "page" ? "width" : "page";
  ocrSetZoom(null);
}

//: The strip describes one state, so it is painted from it rather than each
//: button tracking its own idea of what is showing. The level button's title
//: says what pressing it does from here, and Fit names the fit it goes to.
function ocrSyncZoomButtons() {
  const toPage = (ocrZoom === null) !== (ocrUi.fitMode === "page");
  const fit = $("ocr-zoom-fit");
  const name = toPage ? "Fit the whole page" : "Fit the width";
  fit.title = `${name} (0)`;
  fit.setAttribute("aria-label", name);
  fit.querySelector("i").className = toPage ? "ph ph-arrows-in" : "ph ph-arrows-horizontal";
  $("ocr-zoom-level").title = ocrZoom === 1 ? `${name} (0)` : "Show the page at 100%";
  ocrSyncToolsMenu();
  $("ocr-zoom-out").disabled = ocrZoom !== null && ocrZoom <= OCR_ZOOM_STEPS[0];
  $("ocr-zoom-in").disabled = ocrZoom !== null && ocrZoom >= OCR_ZOOM_STEPS.at(-1);
}

//: **One page at a time, or the whole document under your thumb.**
//:
//: Asked for directly: *"allow scrolling in documents between pages as well"*.
//: The rail has always been able to *jump* to a page; what it could not do is
//: let you move *through* a document, which is how anyone looks for the page
//: with the diagram on it. Both modes exist because both are right for
//: different work: one page is what you want while checking a transcription
//: line by line against the picture it came from, and a scroll is what you
//: want while looking for the page worth transcribing at all.
//:
//: The mode is remembered, because it is a preference about how you read
//: rather than a property of this document.
const OCR_VIEW_KEY = "tessellate.ocr.view";
//: The two keys had the product's old name (`memorymap.ocr.*`). A value stored
//: under it is copied once and the old key removed, here beside the only
//: reader of both, so a person's reader and view choice survive the rename.
(function ocrMigrateKeys() {
  for (const name of ["view", "reader"]) {
    try {
      const old = prefs.get(`memorymap.ocr.${name}`, null);
      if (old !== null && !prefs.has(`tessellate.ocr.${name}`)) prefs.set(`tessellate.ocr.${name}`, old);
      if (old !== null) prefs.remove(`memorymap.ocr.${name}`);
    } catch {
      //: Blocked storage: nothing to carry over.
    }
  }
})();
let ocrViewMode = "page";
//: Set while the code is doing the scrolling, so the observer that watches
//: which page is on screen does not answer its own scroll by scrolling again.
let ocrScrollSyncing = false, ocrScrollObserver = null;

function ocrStoredViewMode() {
  try {
    return prefs.get(OCR_VIEW_KEY, null) === "scroll" ? "scroll" : "page";
  } catch {
    //: A private window throws on localStorage. A remembered preference is
    //: worth nothing next to the dialog opening at all.
    return "page";
  }
}

//: Lit for the mode you are actually in, which is not always the mode you
//: asked for: see `ocrSetViewMode`. A segment showing "Scroll" over a single
//: page is the control lying about the app's state, and it is most of what
//: "even when on scroll mode I cant scroll" describes from the outside.
function ocrSyncViewButtons(effective = ocrViewMode) {
  for (const button of document.querySelectorAll("#ocr-view button")) {
    const on = button.dataset.ocrView === effective;
    button.classList.toggle("active", on);
    button.setAttribute("aria-pressed", String(on));
  }
}

//: `asked` is true only when a person pressed the segment. The same function
//: re-applies a *remembered* preference on every document that opens, and a
//: photograph explaining that it is not long enough to scroll is furniture.
function ocrSetViewMode(mode, image, opts = {}) {
  ocrViewMode = mode === "scroll" ? "scroll" : "page";
  try {
    prefs.set(OCR_VIEW_KEY, ocrViewMode);
  } catch {
    //: See ocrStoredViewMode: not remembering is not a failure worth showing.
  }
  const continuous = ocrViewMode === "scroll" && ocrIsPdf(image) && ocrWorkspacePages > 1;
  //: **A mode that cannot engage says so rather than quietly doing something
  //: else** (INBOX 314). Scroll used to fall back to one page in silence, and
  //: leave its own segment lit while it did, so the three reasons it can fail
  //: were indistinguishable from a broken scroll: the file is not a document,
  //: the document has one page, or the page count has not come back yet. Only
  //: the last is temporary, and `ocrLoadPage` turns the mode on the moment the
  //: count arrives, so the button stays lit through that one and the other two
  //: hand the light back to "One page".
  const pending = ocrViewMode === "scroll" && !ocrPagesKnown;
  ocrSyncViewButtons(continuous || pending ? ocrViewMode : "page");
  if (!continuous) {
    ocrTearDownScroll();
    ocrApplyZoom();
    //: A toast rather than `#ocr-message`: that line carries what the reader
    //: said about the page (often "nothing read yet", which is the more useful
    //: sentence, and sometimes the reason the request failed, which must not be
    //: painted over with a guess about page counts). This answers the press
    //: and goes away.
    if (opts.asked && !pending) {
      toast(
        ocrIsPdf(image)
          ? `Scrolling needs a document with more than one page, this one has ${ocrWorkspacePages}.`
          : "Scrolling through pages is for documents, this is a single image."
      );
    }
    return;
  }
  $("ocr-page-pane")?.classList.add("is-scroll");
  $("ocr-stage")?.classList.add("hidden");
  $("ocr-scroll")?.classList.remove("hidden");
  ocrBuildScrollPages(image);
}

//: Back to one page on the stage, touching no preference. Giving the boxes
//: layer back to the single stage is the part that matters: it is the element
//: every region is percentage-positioned against, so a `#ocr-boxes` left
//: inside a discarded scroll page would put every box on nothing at all.
function ocrTearDownScroll() {
  const stage = $("ocr-stage");
  const scroll = $("ocr-scroll");
  $("ocr-page-pane")?.classList.remove("is-scroll");
  stage?.classList.remove("hidden");
  scroll?.classList.add("hidden");
  ocrMoveOverlays(stage);
  if (scroll) {
    scroll.replaceChildren();
    scroll.dataset.pagesFor = "";
  }
  ocrScrollObserver?.disconnect();
  ocrScrollObserver = null;
}

//: One stage per page, built once per document. `loading="lazy"` is what keeps
//: this honest for a long scan: the pages below the fold are markup, not
//: requests, until you scroll to them.
function ocrBuildScrollPages(image) {
  const scroll = $("ocr-scroll");
  if (!scroll) return;
  const key = `${ocrRailKey(image)}:${ocrWorkspacePages}`;
  if (scroll.dataset.pagesFor !== key) {
    scroll.dataset.pagesFor = key;
    scroll.replaceChildren();
    for (let index = 0; index < ocrWorkspacePages; index += 1) {
      const stage = document.createElement("div");
      stage.className = "ocr-stage ocr-scroll-stage";
      stage.dataset.page = String(index);
      const img = document.createElement("img");
      img.src = ocrPageImageUrl(image, index);
      img.alt = `Page ${index + 1} of ${pictureName(image)}`;
      img.loading = index < 2 ? "eager" : "lazy";
      //: Each page sizes itself as it arrives: pages in one PDF are not
      //: required to be the same shape, and a fit computed from page 1 would
      //: be wrong for a landscape page 7.
      img.addEventListener("load", () => ocrSizeStage(stage, img));
      const tag = document.createElement("span");
      tag.className = "ocr-scroll-tag";
      tag.textContent = `Page ${index + 1}`;
      stage.append(img, tag);
      scroll.appendChild(stage);
    }
  }
  ocrWatchScroll(image);
  ocrApplyZoom();
  //: The boxes and words go with the page on screen, not stay behind on the
  //: hidden single stage until the next page change.
  ocrMoveOverlays(scroll.querySelector(`.ocr-stage[data-page="${ocrWorkspacePage}"]`));
  ocrScrollToPage(ocrWorkspacePage);
}

//: Which page you are looking at, decided by what is actually on screen rather
//: than by what was last clicked, the rail, the page counter and the regions
//: pane all follow the scroll.
function ocrWatchScroll(image) {
  ocrScrollObserver?.disconnect();
  const scroll = $("ocr-scroll");
  const pane = $("ocr-page-pane");
  if (!scroll || !pane || typeof IntersectionObserver === "undefined") return;
  ocrScrollObserver = new IntersectionObserver(
    (entries) => {
      if (ocrScrollSyncing) return;
      //: The most-visible page wins. A threshold alone flickers between two
      //: pages at a boundary; picking the largest intersection does not.
      let best = null;
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        if (!best || entry.intersectionRatio > best.intersectionRatio) best = entry;
      }
      if (!best) return;
      const page = Number(best.target.dataset.page);
      if (!Number.isInteger(page) || page === ocrWorkspacePage) return;
      ocrLoadPage(image, page, { fromScroll: true });
    },
    { root: pane, threshold: [0.25, 0.5, 0.75] }
  );
  for (const stage of scroll.querySelectorAll(".ocr-stage")) ocrScrollObserver.observe(stage);
}

function ocrScrollToPage(page) {
  const target = document.querySelector(`#ocr-scroll .ocr-stage[data-page="${page}"]`);
  if (!target) return;
  ocrScrollSyncing = true;
  target.scrollIntoView({ block: "start", behavior: "auto" });
  //: Long enough for the scroll to land and the observer to fire once on it.
  setTimeout(() => {
    ocrScrollSyncing = false;
  }, 300);
}

//: Where you are, in words, beside the two controls that change it. A page
//: counter is not decoration in a document reader, without it "next page"
//: is a button with no idea how many times it can be pressed.
function ocrSyncPager(image, early = false) {
  //: Every path that changes the page ends here -- the pager buttons, the
  //: rail, and continuous scrolling -- which makes it the one place the
  //: reading panel has to be told to follow. See `ocrRevealRegionsForPage`.
  //: `early` is the call made at the click, before the new reading arrives:
  //: the label, arrows and layout move, the reading does not, because the
  //: reveal's scroll lock (300 ms) would otherwise swallow the real one that
  //: follows the rebuilt list (measured: ocr717 smooth, "the reading follows
  //: the page").
  if (!early) ocrRevealRegionsForPage(ocrWorkspacePage);
  const pager = $("ocr-pager");
  const label = $("ocr-page-label");
  const multi = ocrIsPdf(image) && ocrWorkspacePages > 1;
  if (pager) pager.hidden = !multi;
  if (label) label.textContent = `Page ${ocrWorkspacePage + 1} of ${ocrWorkspacePages}`;
  ocrSyncPageFields(multi);
  const previous = $("ocr-prev-page");
  const next = $("ocr-next-page");
  if (previous) previous.disabled = ocrWorkspacePage <= 0;
  if (next) next.disabled = ocrWorkspacePage >= ocrWorkspacePages - 1;
  $("ocr-view")?.classList.toggle("hidden", !multi);
  //: The layout pair comes and goes with the document, so the row is measured
  //: again, and the Read menu's page count follows the document.
  ocrSyncReadMenu(image);
  ocrScheduleFitDock();
}

//: **The page number, typed or picked, over the picture and over the text** (the owner, 2026-12-23: "select from a
//: dropdown or type a number to jump to that page and its ocr contents"). One turn of the page moves both panes, so
//: both fields ask the same thing. Built again only when the document's length changes: the list is the pages.
let ocrPageFields = { pages: 0, all: [] };

//: Every page up to fifty; past that a round step, because a list of six hundred is slower than typing the number.
function ocrPageChoices(pages) {
  const step = [1, 5, 10, 20, 50, 100].find((size) => pages / size <= 50) || Math.ceil(pages / 50);
  const at = Array.from({ length: Math.floor(pages / step) }, (_, i) => (i + 1) * step);
  return [...new Set([1, ...at, pages])].map((page) => ({ label: `Page ${page}`, value: page }));
}

function ocrSyncPageFields(multi) {
  const overText = $("ocr-text-page-field");
  if (!overText) return;
  overText.hidden = !multi;
  if (!multi) return;
  if (ocrPageFields.pages !== ocrWorkspacePages) {
    const pages = ocrWorkspacePages;
    const build = (host, label) =>
      valueField(host, {
        value: ocrWorkspacePage + 1,
        min: 1,
        max: pages,
        label,
        parse: (text) => Number(/\d+/.exec(text)?.[0] ?? NaN),
        format: (page) => `Page ${page} of ${pages}`,
        presets: ocrPageChoices(pages),
        onCommit: (page) => {
          if (page - 1 !== ocrWorkspacePage) ocrLoadPage(ocrWorkspaceCurrent, page - 1);
        },
      });
    ocrPageFields = { pages, all: [build($("ocr-page-field"), "Page of the file"), build(overText, "Page of the text")] };
  }
  for (const field of ocrPageFields.all) field.set(ocrWorkspacePage + 1);
}

function ocrStepPage(delta) {
  const image = ocrWorkspaceCurrent;
  if (!image || ocrWorkspacePages < 2) return;
  const next = ocrWorkspacePage + delta;
  if (next < 0 || next >= ocrWorkspacePages) return;
  ocrLoadPage(image, next);
}

//: **Which readers this machine actually has.** A picker whose second entry
//: always fails is worse than no picker, so the option is disabled and says
//: why rather than being offered and erroring. Refreshed on open because both
//: answers change while the app is running, a model gets loaded, an extra
//: gets installed.
let ocrReaders = {
  vision: false,
  tesseract: false,
  vision_model: "",
  vision_reason: "",
  ocr: false,
  ocr_model: "",
  ocr_reason: "",
};

//: The load in flight (or last done). A read asks the picker's answer, and a
//: click in the first moments after the window opens must wait for it rather
//: than read an empty one as "nothing is available".
let ocrReadersLoading = Promise.resolve();
//: Where the workspace remembers the reader (INBOX 717), and whether this
//: session has already applied it: a reader changed by hand is not overruled
//: by the memory on the next refresh of the list (an install finishing).
const OCR_READER_KEY = "tessellate.ocr.reader";

function ocrLoadReaders(settled = false) {
  ocrReadersLoading = ocrLoadReadersNow(settled ? "/ocr-readers?settled=1" : "/ocr-readers");
  //: `checking`: that was the last answer, with the server still looking (a hung model runner, 5 s): painted now, asked once more.
  ocrReadersLoading.then(() => {
    if (ocrReaders?.checking && !settled) ocrLoadReaders(true);
  });
  return ocrReadersLoading;
}
