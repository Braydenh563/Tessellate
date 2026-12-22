// library-ocr-regions.js: outlining a part of a page and reading just that, and the layers over the picture.
// Classic script, one of the `libraryOcr` files (lazy-entries.js).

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
  for (const id of ["ocr-select", "ocr-boxes", "ocr-live-text", "ocr-word-mark"]) {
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
    who.textContent = ocrIsLocal(model) ? ocrReaderNameFor(model) : shortModelName(model);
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
    ocrSay(chosen.said, "warn");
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
  ocrSay(label, "busy");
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
    ocrSay("");
  } catch (error) {
    ocrSay(error.message || "That part couldn't be read.", "error", ["ph:arrow-clockwise Try again", "Try this part again", () => {
      if (ocrWorkspaceCurrent !== image || ocrWorkspacePage !== page) return;
      ocrRegionRect = rect;
      ocrRunRegion(mode);
    }]);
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
