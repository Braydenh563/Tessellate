// library-ocr-reads.js: OCR read tracking and the reading summaries, out of library.js (L-world-class-914 size cap).
// Classic script, loaded right before library.js, so top-level order is unchanged.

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
  const auto = reader === "tesseract" || reader === "rapidocr" ? "1" : "0";
  //: RapidOCR by name reads the first look too (INBOX 717).
  return `${base}?page=${page}&auto=${auto}${reader === "rapidocr" ? "&engine=rapidocr" : ""}`;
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

//: **A reading outlives the window that started it.**
//:
//: Reported: *"I begin generating ocr for a document, I close the lightbox,
//: the ocr workspace is gone and its back to what it was, it should have
//: stayed open and should be openable if an active ocr reading is going on."*
//:
//: The request itself never stopped, a POST keeps going and writes its result
//: whatever the browser does next, but the only evidence it existed lived
//: inside the window that started it. This is the piece that outlives that
//: window: a map of file key → the read in flight, which the workspace reads
//: on open (so reopening mid-read shows the read, not an empty page) and which
//: any surface can consult to offer a way back in.
const ocrActiveReads = new Map();

//: **A model pass on a file is a background process, and says so where the
//: others do** (INBOX 111: "'Describe with AI' and the OCR passes should show
//: as background processes"). Reading a page or describing a picture is a
//: blocking model call that can take a minute; before this it was a disabled
//: button and a toast, so leaving the dialog (or the tab) lost every trace
//: that anything was running, and the only way to know it had finished was to
//: come back and look.
//:
//: The activity panel is the app's one answer to "what is this thing doing",
//: and it already carries the server's own jobs (`backgroundRunRows` in
//: app.js). These are client-started rather than polled, so they open and
//: close their own row around the promise.
//:
//: Guarded on the functions rather than assumed: app.js loads first and these
//: are globals, but a desktop shell running a cached `index.html` against a
//: fresh `app.js` is a thing that has happened here, and a missing panel must
//: cost a caption, not throw inside one.
function libraryBackgroundRun(name, icon, promise) {
  const run = typeof addAgentRun === "function"
    ? addAgentRun({ kind: "job", name, icon })
    : null;
  const close = (state) => {
    if (run && typeof endAgentRun === "function") endAgentRun(run, { state });
  };
  Promise.resolve(promise).then(() => close("done"), () => close("failed"));
  return promise;
}

function trackOcrRead(image, label, promise, controller = null) {
  //: The panel row wraps the promise the caller already has, so every read
  //: that goes through this funnel (the workspace, the gallery menu, a page
  //: read) is listed without a second call site to keep in step.
  libraryBackgroundRun(label.replace(/…$/, ""), "ph:scan", promise);
  const key = ocrRailKey(image);
  //: `controller` is what makes the read stoppable. Asked for directly:
  //: "also let the user be able to stop the readings." A page read is a
  //: blocking model call with nothing to interrupt server-side between
  //: tokens, so Stop abandons the *request*, the person pressing it wants
  //: their workspace back, not a guarantee about the model's own thread.
  const record = { label, started: Date.now(), promise, controller };
  ocrActiveReads.set(key, record);
  ocrSyncStopButton();
  const settle = () => {
    if (ocrActiveReads.get(key) === record) ocrActiveReads.delete(key);
    ocrSyncStopButton();
    //: Re-render only if this file is still the one on the stage. The
    //: workspace may have been closed, reopened on another page, or never
    //: opened at all: none of which should make a finished read throw.
    if (ocrWorkspaceCurrent && ocrRailKey(ocrWorkspaceCurrent) === key) {
      const overlay = $("ocr-workspace");
      if (overlay && !overlay.classList.contains("hidden")) {
        ocrLoadPage(ocrWorkspaceCurrent, ocrWorkspacePage);
      }
    }
  };
  Promise.resolve(promise).then(settle, settle);
  return promise;
}

function ocrReadInFlight(image) {
  return image ? ocrActiveReads.get(ocrRailKey(image)) || null : null;
}

//: Abandon the read on the file currently on the stage, and say so.
//: Returns whether there was one to stop, so the caller can stay quiet when
//: the read finished between the button appearing and the click landing.
function ocrStopRead() {
  const record = ocrReadInFlight(ocrWorkspaceCurrent);
  if (!record || !record.controller) return false;
  record.controller.abort();
  return true;
}

//: The Stop button exists only while something is running. A control that is
//: always there but does nothing most of the time is the affordance problem
//: this app keeps fixing elsewhere.
function ocrSyncStopButton() {
  const button = document.getElementById("ocr-stop-read");
  if (!button) return;
  const record = ocrReadInFlight(ocrWorkspaceCurrent);
  button.classList.toggle("hidden", !record || !record.controller);
}

//: The section last selected, by page and index, so a re-read or a page turn
//: that rebuilds the list puts the selection back (INBOX 717).

function ocrSelectRegion(index) {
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
    if (active) row.scrollIntoView({ block: "nearest" });
  }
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
  for (const [kind, source] of [["vision", "vision"], ["ocr", "tesseract"]]) {
    const row = (stored || []).find((r) => r.kind === kind && !r.page && (r.text || "").trim());
    const have = ocrWorkspaceReadings.find((r) => r.source === source);
    if (row && have) have.text = row.text;
    else if (row) ocrWorkspaceReadings.push({ source, text: row.text, label: kind === "ocr" ? "Read with Tesseract OCR" : `Read by ${row.model || "a vision model"}` });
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
    //: "Clean up repeated lines" (INBOX 423f), same reasoning and route as
    //: the workspace's own `ocr-clean-loops` button: no reader branch needed
    //: here, the route cleans whichever of the media item's fields actually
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
      box.addEventListener("click", () => ocrSelectRegion(Number(box.dataset.index)));
      ocrSetBox(box, region);
      return box;
    },
    (box, { region }) => ocrSetBox(box, region)
  );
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
