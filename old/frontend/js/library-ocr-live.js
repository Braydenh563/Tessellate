//: The picture-reading workspace's state, addresses and live-text layer: painting the words and boxes of a read as it streams in, and the regions and other readings the workspace lists. First of the `libraryOcr` bundle's files (lazy-entries.js), so the Library list does not carry it; every call is inside a function.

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
  //: What is on the text side: the answer it was drawn from, whether any page
  //: of the file has words, and whether the page on screen does (`canUse`).
  reading: { body: null, has: false, page: 0, canUse: false },
  //: What the next drawing of the page says first ([words, tone, action]):
  //: how the read that led to it ended.
  readNote: null,
  //: Fit's two meanings, "width" and "page", and the page last brought into view.
  fitMode: "width",
  revealed: "",
  //: A correction changed a card behind the workspace; drawn on the way out.
  galleryStale: false,
  //: Pages whose reading was just deleted or stopped: opening one again does
  //: not read it unasked, or the reading was back before the toast faded.
  setAside: new Set(),
  //: The regions address the page on screen was drawn from.
  asked: "",
  //: The file and page to reopen if the workspace is closed over a read.
  lastOpened: null,
  //: A page answered while the whole-page box was being typed in.
  waiting: false,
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

function ocrRegionsUrl(image, page = 0) {
  const base = image._isAttachment
    ? `/files/${image.id}/ocr-regions`
    : `/media/${image.id}/ocr-regions`;
  //: **`auto` says whether a first look may run Tesseract** (the owner,
  //: 2026-09-21). The workspace's reader select is the answer: if the person
  //: has chosen the vision model, opening a page must not quietly transcribe
  //: it with the other reader, and an edited reading must not be replaced by
  //: one nobody asked for. A page that already has stored regions is served
  //: from the store either way, so this only governs the first read.
  const reader = document.getElementById("ocr-reader")?.value || "";
  const local = reader === "tesseract" || reader === "rapidocr";
  const auto = local && !ocrUi.setAside.has(`${ocrRailKey(image)}:${page}`) ? "1" : "0";
  //: The engine picked reads the first look too (INBOX 717).
  return `${base}?page=${page}&auto=${auto}${local ? `&engine=${reader}` : ""}`;
}

//: The rendered picture of one page, an image is itself the page, a PDF has
//: to be rasterised, and the endpoints for that already exist for the file
//: viewer and the Files tile.
//: `thumb` is the rail's picture: a quarter of the width, drawn in ~7 ms where
//: the page is ~116 ms, so twenty-four of them never queue ahead of the page
//: you asked for (measured, attach-1026 O1).
function ocrPageImageUrl(image, page = 0, thumb = false) {
  if (!ocrIsPdf(image)) return image._src || mediaSrc(image.url);
  return mediaSrc(
    (image._isAttachment
      ? `/files/${image.id}/pdf-page/${page}`
      : `/media/pdf-page/${encodeURIComponent((image.url || "").split("/").pop())}/${page}`)
      + (thumb ? "?thumb=1" : "")
  );
}

//: Abandon the read on the file currently on the stage, and say so.
//: Returns whether there was one to stop, so the caller can stay quiet when
//: the read finished between the button appearing and the click landing.
function ocrStopRead() {
  const record = ocrReadInFlight(ocrWorkspaceCurrent);
  if (!record || !record.controller) return false;
  //: Not looked at again by itself, unless it has a reading: that one stays, boxes and all (it said "hasn't been read" over its own text).
  if (!ocrUi.reading.canUse) ocrUi.setAside.add(`${ocrRailKey(ocrWorkspaceCurrent)}:${ocrWorkspacePage}`);
  record.controller.abort();
  return true;
}

//: One tab stop in a list of rows: the current one is 0, the rest -1.
function ocrRoveSync(container, selector) {
  if (!container) return;
  const rows = [...container.querySelectorAll(selector)].filter((row) => !row.classList.contains("hidden"));
  const current = rows.find((row) => row === document.activeElement)
    || rows.find((row) => row.classList.contains("is-active"))
    || rows[0];
  for (const row of rows) row.tabIndex = row === current ? 0 : -1;
}

//: The section last selected, by page and index, so a re-read or a page turn
//: that rebuilds the list puts the selection back (INBOX 717).

//: `scroll: false`: the choice was made in the text, which is in view already.
function ocrSelectRegion(index, { scroll = true } = {}) {
  const chosen = document.querySelector(`#ocr-region-list .ocr-region[data-index="${Number(index)}"]`);
  ocrUi.activeRegion = chosen ? { index: Number(index), page: chosen.dataset.page } : null;
  for (const box of document.querySelectorAll("#ocr-boxes .ocr-box")) {
    box.classList.toggle("is-active", Number(box.dataset.index) === index);
  }
  for (const row of document.querySelectorAll("#ocr-region-list .ocr-region")) {
    const active = Number(row.dataset.index) === index;
    row.classList.toggle("is-active", active);
    //: `nearest`, not `start`: a row already fully on screen should not jerk
    //: the list when you click its box.
    if (active && scroll) row.scrollIntoView({ block: "nearest" });
  }
  ocrRoveSync($("ocr-boxes"), ".ocr-box");
}

//: **Every stored reading of a picture, as the lightbox shows them** (INBOX
//: 421 e: "the text in the lightbox doesnt even appear in the ocr
//: workspace"). The sections come from one reading at most (`in_regions` on
//: the server's `readings`); any other one is listed under the message,
//: labelled by its reader, with its own delete, so the lightbox and this
//: panel never disagree about what was read. Which field the sections came
//: from is kept for Delete reading, which clears that one.
let ocrWorkspaceReadings = [];
//: The fold also reads `GET /files/readings`, as the lightbox does: stored rows replace a reading's text or add one the answer lacked.
function ocrRenderOtherReadings(body, stored) {
  const box = $("ocr-other-readings");
  ocrWorkspaceReadings = (body?.readings || []).map((r) => ({ ...r }));
  //: Stored while this page was being asked for (an upload reads itself): the
  //: sections came from the same reader, so it is not another reading.
  const shown = { reading: "vision", "edited-vision": "vision", tesseract: "tesseract", "edited-tesseract": "tesseract" }[body?.source];
  for (const [kind, source] of [["vision", "vision"], ["ocr", "tesseract"]]) {
    const row = (stored || []).find((r) => r.kind === kind && !r.page && (r.text || "").trim());
    const have = ocrWorkspaceReadings.find((r) => r.source === source);
    if (row && have) have.text = row.text;
    else if (row) ocrWorkspaceReadings.push({ source, in_regions: source === shown, text: row.text, label: kind === "ocr" ? "Read on this computer" : `Read by ${row.model || "a vision model"}` });
  }
  const image = ocrWorkspaceCurrent;
  if (!stored && image?.id) {
    apiJson(`/files/readings?source=${image._isAttachment ? "attachment" : "upload"}&id=${image.id}`).then((rows) => {
      if (ocrWorkspaceCurrent === image && Array.isArray(rows)) ocrRenderOtherReadings(body, rows);
    }).catch(() => {});
  }
  if (!box) return;
  box.replaceChildren();
  const others = ocrWorkspaceReadings.filter((r) => !r.in_regions && (r.text || "").trim());
  for (const reading of others) {
    const item = document.createElement("section");
    item.className = "ocr-other-reading";
    item.dataset.source = reading.source;
    const head = document.createElement("div");
    head.className = "ocr-other-reading-head";
    const label = document.createElement("span");
    label.className = "ocr-other-reading-label";
    label.textContent = ocrWorkspaceReadings.some((r) => r.in_regions) ? `Also: ${reading.label}` : reading.label;
    //: "Clean up repeated lines" (INBOX 423f), the same route as the
    //: workspace's own menu row: no reader branch needed here, the route cleans whichever of the media item's fields actually
    //: hold a loop, this reading's own or not.
    const clean = document.createElement("button");
    clean.type = "button";
    clean.className = "ghost small icon-only ocr-other-reading-clean";
    clean.title = "Clean up repeated lines in this reading";
    clean.setAttribute("aria-label", `Clean up repeated lines (${reading.label})`);
    setLabel(clean, "ph:broom");
    clean.addEventListener("click", async (event) => {
      const button = event.currentTarget;
      const image = ocrWorkspaceCurrent;
      if (!image) return;
      button.disabled = true;
      try {
        await ocrCleanLoops(image);
      } catch (error) {
        toast(error.message || voiceLine("failed", "clean up that reading"), true);
      } finally {
        button.disabled = false;
      }
    });
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "ghost small icon-only danger ocr-other-reading-delete";
    remove.title = "Delete this reading";
    remove.setAttribute("aria-label", `Delete this reading (${reading.label})`);
    setLabel(remove, "ph:trash");
    remove.addEventListener("click", async (event) => {
      const button = event.currentTarget;
      const image = ocrWorkspaceCurrent;
      if (!image) return;
      button.disabled = true;
      try {
        const again = () => ocrBinField(image, reading.source === "tesseract" ? "ocr" : "vision-ocr");
        const binnedId = await again();
        renderLibraryImagesGallery();
        ocrOfferBinUndo(image, `Delete a reading (${reading.label})`, "Reading moved to the bin.", binnedId, again);
        await ocrLoadPage(image, ocrWorkspacePage);
      } catch (error) {
        toast(error.message || voiceLine("failed", "delete that reading"), true);
      } finally {
        button.disabled = false;
      }
    });
    head.append(label, clean, remove);
    const text = document.createElement("p");
    text.className = "ocr-other-reading-text";
    text.textContent = reading.text;
    item.append(head, text);
    box.appendChild(item);
  }
  box.classList.toggle("hidden", !others.length);
}

//: **Live Text in place** (WORLD_CLASS_PLAN 28.4 row 7; Apple's Live Text,
//: the bar): each word an optical reader boxed (`extract_regions`' `words`)
//: is laid over the picture where it sits, as transparent text, so a drag
//: across the page selects the words themselves and Ctrl+C copies them in
//: reading order. The layer takes no press of its own: a drag that starts
//: off the words still reaches `#ocr-select` and outlines a region. Sizes are
//: fractions of the page and the type is `cqh` of the layer, so a zoom moves
//: nothing; each word is stretched to its box once, after it is drawn.
function ocrPaintLiveText(regions) {
  const layer = $("ocr-live-text");
  if (!layer) return;
  const wanted = [];
  for (const region of regions) {
    for (const [index, word] of (region.words || []).entries()) {
      wanted.push({
        key: `${region.index}:${index}`,
        sig: `${word.text}|${word.x}|${word.y}|${word.w}|${word.h}`,
        region: region.index,
        index,
        word,
      });
    }
  }
  //: Patched, not rebuilt (attach-1026 O3): a repaint of an unchanged page
  //: removed and re-added every word, which is the blink.
  const changed = ocrKeepNodes(
    layer,
    wanted,
    (item) => {
      const span = document.createElement("span");
      span.className = "ocr-live-word";
      ocrSetLiveWord(span, item);
      return span;
    },
    (span, item) => {
      //: Its box moved or its text changed: it is measured again.
      delete span.dataset.fitted;
      ocrSetLiveWord(span, item);
    }
  );
  layer.classList.toggle("hidden", !layer.childElementCount);
  if (changed) requestAnimationFrame(ocrFitLiveText);
}

function ocrSetLiveWord(span, { region, index, word }) {
  span.textContent = word.text;
  span.dataset.region = String(region);
  span.dataset.word = String(index);
  span.style.left = `${word.x * 100}%`;
  span.style.top = `${word.y * 100}%`;
  span.style.width = `${word.w * 100}%`;
  span.style.height = `${word.h * 100}%`;
  span.style.setProperty("--word-h", String(word.h));
}

//: **Keep the nodes of what did not change** (attach-1026 O3, the owner: "rendering
//: the regions on pdfs is a little flashy and on and off"). An overlay layer
//: is the answer to a list of wanted `{key, sig}` items: a node whose key and
//: signature are unchanged is left alone, a changed one is patched, a new one
//: is built, and only the ones no longer wanted are removed. Returns whether
//: anything was added or patched. The nodes are remembered per layer here,
//: not read back from the DOM, so a layer someone cleared by hand is rebuilt.
const ocrKept = new WeakMap();

function ocrKeepNodes(layer, wanted, build, patch) {
  const old = ocrKept.get(layer) || new Map();
  const next = new Map();
  let changed = false;
  for (const item of wanted) {
    let entry = old.get(item.key);
    old.delete(item.key);
    if (entry && entry.node.parentNode !== layer) entry = null;
    if (!entry) {
      entry = { node: build(item), sig: item.sig };
      layer.appendChild(entry.node);
      changed = true;
    } else if (entry.sig !== item.sig) {
      patch(entry.node, item);
      entry.sig = item.sig;
      changed = true;
    }
    next.set(item.key, entry);
  }
  for (const { node } of old.values()) node.remove();
  //: Order is part of the answer (the Live Text copy reads it): a node built
  //: in the middle of the list is moved there, and a list already in order
  //: costs one comparison per node.
  let place = 0;
  for (const { node } of next.values()) {
    if (layer.children[place] !== node) layer.insertBefore(node, layer.children[place] || null);
    place += 1;
  }
  ocrKept.set(layer, next);
  return changed;
}

//: The boxes on the picture, patched the same way. A box is keyed by its
//: region's index and its signature is everything it shows.
function ocrPaintBoxes(regions) {
  const layer = $("ocr-boxes");
  if (!layer) return;
  const wanted = regions.map((region) => ({
    key: String(region.index),
    sig: `${region.kind}|${region.box.x}|${region.box.y}|${region.box.w}|${region.box.h}|${region.text}`,
    region,
  }));
  ocrKeepNodes(
    layer,
    wanted,
    ({ region }) => {
      const box = document.createElement("button");
      box.type = "button";
      box.dataset.index = String(region.index);
      //: By index, not by closure over the region: this node outlives the
      //: answer that built it.
      //: Pressed with a key, the focus goes to the words too: the next Tab went on from the picture.
      box.addEventListener("click", (event) => {
        ocrSelectRegion(Number(box.dataset.index));
        if (!event.detail) document.querySelector("#ocr-region-list .ocr-region.is-active .ocr-region-text")?.focus({ preventScroll: true });
      });
      ocrSetBox(box, region);
      return box;
    },
    (box, { region }) => ocrSetBox(box, region)
  );
  ocrRoveSync(layer, ".ocr-box");
}

function ocrSetBox(box, region) {
  box.className = `ocr-box ocr-box-${region.kind}`
    + (box.classList.contains("is-active") ? " is-active" : "")
    + (box.classList.contains("is-dimmed") ? " is-dimmed" : "");
  box.style.left = `${region.box.x * 100}%`;
  box.style.top = `${region.box.y * 100}%`;
  box.style.width = `${region.box.w * 100}%`;
  box.style.height = `${region.box.h * 100}%`;
  box.title = region.text.slice(0, 120);
  box.setAttribute("aria-label", `Region ${region.index + 1}: ${region.text.slice(0, 60)}`);
}

//: Each word stretched to its box: the ratio does not change with the zoom,
//: so a word measured once keeps it; one drawn while hidden is measured on
//: the next look (the page image's load).
function ocrFitLiveText() {
  const layer = $("ocr-live-text");
  if (!layer) return;
  const range = document.createRange();
  //: Reads then writes (INBOX 1415): a write between reads was a layout per word.
  const fits = [];
  for (const span of layer.querySelectorAll(".ocr-live-word:not([data-fitted])")) {
    range.selectNodeContents(span);
    const ink = range.getBoundingClientRect().width;
    const room = span.getBoundingClientRect().width;
    if (room && ink) fits.push([span, room / ink]);
  }
  for (const [span, ratio] of fits) {
    //: The stretch is of the whole span, so its own width is taken back by it:
    //: a short word in a wide box ran, and was pressed, past the page's edge.
    span.style.width = `${parseFloat(span.style.width) / ratio}%`;
    span.style.setProperty("--word-sx", String(ratio));
    span.dataset.fitted = "1";
  }
}

//: The selected words, in reading order, a line break between regions and
//: lines: the copy a person expects, which the browser's own serialisation of
//: absolutely placed spans does not give.
function ocrLiveTextSelection() {
  const selection = window.getSelection();
  const layer = $("ocr-live-text");
  if (!selection || selection.isCollapsed || !layer) return "";
  const words = [...layer.children].filter((span) => selection.containsNode(span, true));
  let out = "";
  let last = null;
  for (const span of words) {
    if (last) {
      const sameRegion = last.dataset.region === span.dataset.region;
      const lastBox = last.getBoundingClientRect();
      const box = span.getBoundingClientRect();
      const sameLine = sameRegion && Math.abs(box.top - lastBox.top) < lastBox.height / 2;
      out += sameLine ? " " : "\n";
    }
    out += span.textContent;
    last = span;
  }
  return out;
}

//: --- Moved here from the deferred OCR files (L-ui-modernisation-2053): the list draws these before any reader opens. ---
