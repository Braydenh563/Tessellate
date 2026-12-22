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

//: --- Moved here from the deferred OCR files (L-ui-modernisation-2053): the list draws these before any reader opens. ---

//: Two tables share one rail, and their ids collide, see `_touched_items`
//: in ai/agent.py for the same hazard on the same two id spaces.
function ocrRailKey(image) {
  return `${image._isAttachment ? "file" : "media"}:${image.id}`;
}

//: The reader's list of every file, cleared by space-swap.js; library-ocr-pages.js fills it.
let ocrSiblingCache = null;

//: Which gallery tiles are ticked. Media, attachments and sketches live in
//: three different tables, so a selection is keyed by the row's own kind as
//: well as its id, `media:12` and `attachment:12` are different files.
const libraryMediaSelection = new Map();

//: **What the workspace has already read out of a file.**
//:
//: A vision model's reading wins over Tesseract's when both exist: the
//: workspace prefers it everywhere else too (`ocrStoredPageReads`), and a
//: reading list that disagreed with the reader about which text is current
//: would be worse than no list.
function mediaReading(row) {
  return (row?.vision_ocr_text || row?.ocr_text || "").trim();
}

function mediaHasBeenRead(row) {
  return mediaReading(row).length > 0;
}

//: The badge on a file tile. Two states, and the read one carries a number:
//: "Read" alone says a job finished, while "Read · 1,240 words" says what came
//: out of it: which is the thing you are deciding on when you are looking for
//: the scan that actually had the text in it.
function mediaReadingBadge(row) {
  const badge = document.createElement("span");
  const reading = mediaReading(row);
  if (!reading) {
    badge.className = "chip item-label library-read-badge is-unread";
    chipWords(badge, "Not read");
    badge.title = "Nothing transcribed yet";
    badge.setAttribute("aria-description", "Nothing has been transcribed from this yet");
    return badge;
  }
  const words = wordCount(reading);
  badge.className = "chip item-label library-read-badge is-read is-ok";
  chipWords(badge, `Read · ${words.toLocaleString()} words`);
  badge.title = "Open the reader";
  badge.setAttribute("aria-description", "Open the reader to see it beside the page");
  return badge;
}

//: **A document's reading, said in one line** (UI_MODERNISATION_PLAN Phase
//: 7.5). Asked for directly, twice: "the card format is difficult with files as
//: they can be quite long and large, a single image or ocr caption doesnt fit
//: them", and then "the files sub-tab has to show more than a row can hold."
//:
//: The row used to render the whole transcription and clamp it, measured on a
//: three-page reading at 1440, the paragraph was cut mid-glyph two lines in,
//: with a "Show more" that turned one row into a wall. A clamped paragraph is
//: the worst of both: too little to read, too much to skim.
//:
//: So: the first sentence, and then the two numbers a person is actually
//: deciding on when they scan this list, how much of the document has been
//: read, and how much text came out of it.
function mediaReadingSummary(row) {
  const reading = mediaReading(row);
  if (!reading) return null;
  const words = wordCount(reading);
  //: First sentence, or the first line if the reading has no sentence in it, 
  //: a table of figures, a slide title, a scan of a form. Capped, because a
  //: "sentence" in a bad transcription can run for a paragraph, and the cap is
  //: what keeps this to one line at every width.
  const firstLine = reading.split("\n").map((line) => line.trim()).find(Boolean) || reading;
  //: Deliberately not a `[…]+` run anchored at the end, that is the
  //: polynomial-backtracking shape CodeQL has already caught in this repo. A
  //: plain search for the first sentence end, then a slice.
  const stop = firstLine.search(/[.!?](\s|$)/);
  let sentence = stop > 0 ? firstLine.slice(0, stop + 1) : firstLine;
  if (sentence.length > 120) sentence = `${sentence.slice(0, 119).trimEnd()}…`;
  const facts = [];
  //: `pages_read` comes from the server (`_page_read_count_map`), so a
  //: document read page by page can say so. 0 for an image and for a file
  //: whose reading is one whole-file blob, where "pages read" would be a
  //: number about nothing.
  //: "14 pages", not "14 pages read": the line sits under a control that
  //: already says "Text extracted from this file", so "read" was the same
  //: claim twice, and the owner wrote the shorter one out in the report
  //: (INBOX 279).
  const pages = Number(row?.pages_read) || 0;
  if (pages) facts.push(nounCount(pages, "page"));
  facts.push(`${words.toLocaleString()} word${words === 1 ? "" : "s"}`);
  return { sentence, facts, words, pages };
}


//: The Library tile's OCR and vision-OCR steps (the "Text in the image" field, its edit and run), split from
//: `filterLibraryImagesGallery.steps` in library.js (LEDGER L624, the 800-line bar) and spread into it there; a property
//: of this function, not a name of the shared scope. Methods keep `this`: they are copied onto `steps`, which calls them.
const ocrTileSteps = {
  ocrField(t) {
    const { image } = t;
    const ocrBtn = document.createElement("button");
    ocrBtn.type = "button";
    ocrBtn.className = "ghost small icon-button library-image-ocr-btn";
    setLabel(ocrBtn, "ph:scan");

    const ocrText = document.createElement("p");
    ocrText.className = "library-image-ocr muted text-sm";
    ocrText.tabIndex = 0;
    ocrText.setAttribute("role", "button");

    // Same clamp/toggle shape as captionText's above.
    const OCR_CLAMP_CHARS = 90;
    const ocrToggle = document.createElement("button");
    ocrToggle.type = "button";
    ocrToggle.className = "entry-more library-image-ocr-more hidden";
    const ocrClamped = () =>
      !libraryExpandedOcr.has(mediaRowKey(image)) && (image.ocr_text || "").length > OCR_CLAMP_CHARS;
    const syncOcrClamp = () => {
      ocrText.classList.toggle("library-image-ocr-clamped", ocrClamped());
      const needsToggle = (image.ocr_text || "").length > OCR_CLAMP_CHARS;
      ocrToggle.classList.toggle("hidden", !needsToggle);
      ocrToggle.textContent = libraryExpandedOcr.has(mediaRowKey(image)) ? "Show less" : "Show more";
    };
    ocrToggle.addEventListener("click", (event) => {
      event.stopPropagation();
      if (libraryExpandedOcr.has(mediaRowKey(image))) libraryExpandedOcr.delete(mediaRowKey(image));
      else libraryExpandedOcr.add(mediaRowKey(image));
      syncOcrClamp();
    });

    const setOcrState = (text) => {
      image.ocr_text = text || "";
      ocrText.textContent = text || "No text found: click to add";
      ocrText.classList.toggle("library-image-ocr-empty", !text);
      ocrText.title = text ? "Click to edit this text" : "Click to add text";
      ocrBtn.title = `Re-read the text in “${image.original_name}” without AI`;
      ocrBtn.setAttribute("aria-label", ocrBtn.title);
      syncOcrClamp();
      // The section around this paragraph decides whether to show itself from
      // the same value. Announced rather than called directly because the
      // wrapper is built further down, after every handler here is closed
      // over: a plain call would be a forward reference to a `const`.
      ocrText.dispatchEvent(new CustomEvent("mm:changed"));
    };
    setOcrState(image.ocr_text);
    Object.assign(t, { ocrBtn, ocrText, ocrToggle, setOcrState });
  },

  ocrEdit(t) {
    const { image, images, ocrBtn, ocrText, setOcrState } = t;
    const startEditingOcr = () => {
      if (ocrText.querySelector("textarea")) return; // already editing
      // Same reasoning as captionText's own clamp removal above: a <textarea>
      // squashed into a 2-line clamped box reads as "collapsed" while editing.
      ocrText.classList.remove("library-image-ocr-clamped");
      const box = document.createElement("textarea");
      box.className = "library-image-ocr-input";
      box.value = image.ocr_text || "";
      box.setAttribute("aria-label", `Extracted text for "${image.original_name}"`);
      box.maxLength = 10000;
      ocrText.replaceChildren(box);
      box.focus();
      box.select();
      autoGrow(box);
      box.addEventListener("input", () => autoGrow(box));

      let settled = false;
      const finish = (text) => {
        if (settled) return;
        settled = true;
        setOcrState(text);
      };
      const cancel = () => finish(image.ocr_text);
      const save = async () => {
        const next = box.value.trim();
        const saved = image.ocr_text || "";
        if (next === saved) return cancel();
        finish(next); // optimistic, corrected below if the server refuses it
        try {
          if (!next) {
            //: Emptying the box deletes the whole reading, so it goes to the bin like the workspace's Delete (L581).
            const binned = await ocrBinField(image, "ocr");
            ocrOfferBinUndo(image, "Delete the reading", "Reading moved to the bin.", binned, () => ocrBinField(image, "ocr"));
            return;
          }
          const updated = await analyseMediaRow(image, "ocr", { text: next });
          setOcrState(updated.ocr_text);
        } catch (error) {
          setOcrState(saved);
          toast(error.message || voiceLine("failed", "save that text"), true);
        }
      };
      box.addEventListener("keydown", (keyEvent) => {
        if (keyEvent.key === "Enter" && !keyEvent.shiftKey) {
          keyEvent.preventDefault();
          save();
        } else if (keyEvent.key === "Escape") {
          keyEvent.preventDefault();
          cancel();
        }
      });
      box.addEventListener("blur", save);
    };
    ocrText.addEventListener("click", startEditingOcr);
    ocrText.addEventListener("keydown", (event) => {
      if (event.target !== ocrText) return; // a space typed in the open field is the field's
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        startEditingOcr();
      }
    });

    // Reported directly: this button was always enabled, even on a machine
    // without the `tesseract` binary: the one dependency this app never
    // installs on its own (INSTALL.md): so pressing it just silently found
    // nothing, indistinguishable from "read the image and there was no
    // text". `/models/status`'s `tesseract_available` (routes_models.py, a
    // plain `shutil.which` check) is what makes that distinguishable.
    if (modelStatus && modelStatus.tesseract_available === false) {
      ocrBtn.disabled = true;
      ocrBtn.title = "Unavailable: no reader installed";
      ocrBtn.setAttribute("aria-description", "Unavailable: no OCR reader is installed. Install Tesseract or RapidOCR in Settings, Packages.");
      ocrBtn.setAttribute("aria-label", ocrBtn.title);
    }
    ocrBtn.addEventListener("click", async (event) => {
      event.stopPropagation();
      ocrBtn.disabled = true;
      const previousOcrText = ocrText.textContent;
      setLabel(ocrText, "ph:spin Reading text…");
      try {
        const updated = await analyseMediaRow(image, "ocr");
        setOcrState(updated.ocr_text);
      } catch (error) {
        ocrText.textContent = previousOcrText;
        toast(error.message || voiceLine("failed", "read the text in that image"), true);
      } finally {
        ocrBtn.disabled = modelStatus && modelStatus.tesseract_available === false;
      }
    });

    //: The workspace, beside the re-read button. Two different acts: `ph:scan`
    //: *re-reads* the image and replaces the paragraph below; this *opens*
    //: what was read, region by region, over the page it came from. Offered
    //: for images and for PDFs: a PDF page is rasterised server-side first
    //: (`_pdf_regions_for`), so the one window built for reading documents is
    //: no longer the one window a document cannot be opened in.
    const ocrOpenBtn = document.createElement("button");
    ocrOpenBtn.type = "button";
    ocrOpenBtn.className = "ghost small library-image-menu-item library-image-ocr-open";
    setLabel(ocrOpenBtn, "ph:selection-all See text on the page");
    ocrOpenBtn.title = ocrIsPdf(image)
      ? `Read “${image.original_name}” by page`
      : `See where each line sits on “${image.original_name}”`;
    ocrOpenBtn.addEventListener("click", (event) => {
      event.stopPropagation();
      openOcrWorkspace(image, images);
    });

    // A vision model's verbatim transcription of any text in the image, 
    // the "extractor mode" asked for directly, distinct from `ocr_text`
    // (Tesseract, automatic on upload, shown just above) and from
    // `captionText` above (a description, not a transcription). Runs
    // automatically on upload too (ai/vision_ocr.py, same as captioning), 
    // this button is the manual re-read. Unlike the caption there is
    // nothing to prompt someone to type by hand here, so it stays hidden
    // until a read has actually happened (automatic or manual).
    Object.assign(t, { ocrOpenBtn });
  },

  ocr(t) {
    this.ocrField(t);
    this.ocrEdit(t);
  },

  visionOcrField(t) {
    const { image, syncProvenance } = t;
    const visionOcrBtn = document.createElement("button");
    visionOcrBtn.type = "button";
    visionOcrBtn.className = "ghost small icon-button library-image-vision-ocr-btn";
    setLabel(visionOcrBtn, "ph:sparkle");

    const visionOcrText = document.createElement("p");
    // Not `hidden` any more, and it is the class that had to go rather than
    // the toggle: `setVisionOcrState` stopped hiding this paragraph when the
    // field became always-editable, but the element was still *born* hidden,
    // so a tile for an image nothing had read rendered the label with nothing
    // under it. Measured, not reasoned about, the field came back 17px tall.
    visionOcrText.className = "library-image-vision-ocr muted text-sm";
    // Editable for the same reason `ocrText` is, and it took a user report to
    // notice this one was not: a vision model transcribing a picture with no
    // text in it does not return nothing, it returns its best guess, the
    // report was four hallucinated Pokémon names under a picture of one, with
    // "no text in it and I cant remove or edit the text??". A *reading* the
    // app cannot correct is worse than no reading, because it is then filed
    // and searched as if it were what the page said.
    visionOcrText.tabIndex = 0;
    visionOcrText.setAttribute("role", "button");


    // Same clamp/toggle shape as captionText's/ocrText's above.
    const VISION_OCR_CLAMP_CHARS = 90;
    const visionOcrToggle = document.createElement("button");
    visionOcrToggle.type = "button";
    visionOcrToggle.className = "entry-more library-image-vision-ocr-more hidden";
    const visionOcrClamped = () =>
      !libraryExpandedVisionOcr.has(mediaRowKey(image)) &&
      (image.vision_ocr_text || "").length > VISION_OCR_CLAMP_CHARS;
    const syncVisionOcrClamp = () => {
      visionOcrText.classList.toggle("library-image-vision-ocr-clamped", visionOcrClamped());
      const needsToggle = (image.vision_ocr_text || "").length > VISION_OCR_CLAMP_CHARS;
      visionOcrToggle.classList.toggle("hidden", !needsToggle);
      visionOcrToggle.textContent = libraryExpandedVisionOcr.has(mediaRowKey(image))
        ? "Show less"
        : "Show more";
    };
    visionOcrToggle.addEventListener("click", (event) => {
      event.stopPropagation();
      if (libraryExpandedVisionOcr.has(mediaRowKey(image))) libraryExpandedVisionOcr.delete(mediaRowKey(image));
      else libraryExpandedVisionOcr.add(mediaRowKey(image));
      syncVisionOcrClamp();
    });

    const setVisionOcrState = (text, model) => {
      image.vision_ocr_text = text || "";
      image.vision_ocr_model = model || "";
      const hasRun = Boolean(model);
      // Always visible, never hidden-until-run: it is the one field on this
      // tile that can be typed into for an image no model has read, and a
      // field you cannot see is a field you cannot use. (It used to hide
      // itself until a read had happened, which left the *offline* OCR
      // empty-state as the only visible "text" box: the mix-up above.)
      visionOcrText.textContent =
        text || (hasRun ? "No legible text found, click to edit" : "No text yet, click to add");
      visionOcrText.classList.toggle("library-image-ocr-empty", !text);
      visionOcrText.title = text ? "Click to edit or clear this reading" : "Click to add text";
      visionOcrBtn.title = hasRun
        ? `Read the text in “${image.original_name}” again`
        : `Read any text in “${image.original_name}” with AI`;
      visionOcrBtn.setAttribute("aria-label", visionOcrBtn.title);
      syncVisionOcrClamp();
      //: "Read by X" used to be a pill of its own here; it is half of the
      //: card's one provenance line now.
      syncProvenance();
      //: The fold's summary line says whether this picture has any text in
      //: it at all, and that line is built further down, after every handler
      //: here has closed over its own state. Announced rather than called,
      //: for the reason `setOcrState`'s own `mm:changed` records.
      visionOcrText.dispatchEvent(new CustomEvent("mm:changed"));
    };
    setVisionOcrState(image.vision_ocr_text, image.vision_ocr_model);
    Object.assign(t, { setVisionOcrState, visionOcrBtn, visionOcrText, visionOcrToggle });
  },

  visionOcrEdit(t) {
    const { image, setVisionOcrState, visionOcrText } = t;
    // Click-to-edit, mirroring `startEditingOcr` above. Clearing the box is
    // the case that matters most and is why the empty string is sent rather
    // than skipped: an empty save clears the model badge too, server-side, so
    // a wrong reading can be deleted outright instead of only overwritten.
    const startEditingVisionOcr = () => {
      if (visionOcrText.querySelector("textarea")) return; // already editing
      visionOcrText.classList.remove("library-image-vision-ocr-clamped");
      const box = document.createElement("textarea");
      box.className = "library-image-ocr-input";
      box.value = image.vision_ocr_text || "";
      box.setAttribute("aria-label", `Text read from “${image.original_name}”`);
      box.maxLength = 10000;
      visionOcrText.replaceChildren(box);
      box.focus();
      box.select();
      autoGrow(box);
      box.addEventListener("input", () => autoGrow(box));

      let settled = false;
      const finish = (text, model) => {
        if (settled) return;
        settled = true;
        setVisionOcrState(text, model);
      };
      const cancel = () => finish(image.vision_ocr_text, image.vision_ocr_model);
      const save = async () => {
        const next = box.value.trim();
        if (next === (image.vision_ocr_text || "")) return cancel();
        const previousText = image.vision_ocr_text;
        const previousModel = image.vision_ocr_model;
        // Emptying it drops the badge with it: "read by <model>" is a claim
        // about text that no longer exists.
        finish(next, next ? previousModel : "");
        try {
          if (!next) {
            const binned = await ocrBinField(image, "vision-ocr");
            ocrOfferBinUndo(image, "Delete the reading", "Reading moved to the bin.", binned, () => ocrBinField(image, "vision-ocr"));
            return;
          }
          const updated = await analyseMediaRow(image, "vision-ocr", { text: next });
          setVisionOcrState(updated.vision_ocr_text, updated.vision_ocr_model);
        } catch (error) {
          setVisionOcrState(previousText, previousModel);
          toast(error.message || voiceLine("failed", "save that text"), true);
        }
      };
      box.addEventListener("keydown", (keyEvent) => {
        if (keyEvent.key === "Enter" && !keyEvent.shiftKey) {
          keyEvent.preventDefault();
          save();
        } else if (keyEvent.key === "Escape") {
          keyEvent.preventDefault();
          cancel();
        }
      });
      box.addEventListener("blur", save);
    };
    visionOcrText.addEventListener("click", startEditingVisionOcr);
    visionOcrText.addEventListener("keydown", (event) => {
      if (event.target !== visionOcrText) return; // a space typed in the open field is the field's
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        startEditingVisionOcr();
      }
    });
    Object.assign(t, { startEditingVisionOcr });
  },

  visionOcrRun(t) {
    const { image, setVisionOcrState, visionOcrBtn, visionOcrText } = t;
    visionOcrBtn.addEventListener("click", async (event) => {
      event.stopPropagation();
      //: Same reason as `ocrBtn`'s: the spinner has to be somewhere visible.
      t.revealReading();
      visionOcrBtn.disabled = true;
      setLabel(visionOcrText, "ph:spin Reading text…");
      try {
        // force: true: a manual click always re-reads, the same "the user
        // pressed the button" reasoning captionBtn's own force:true uses.
        const updated = await analyseMediaRow(image, "vision-ocr", { force: true });
        setVisionOcrState(updated.vision_ocr_text, updated.vision_ocr_model);
      } catch (error) {
        // Restores whatever was there before this click, including
        // re-hiding the box if this was the first-ever attempt and it
        // failed, rather than leaving an empty line visible forever.
        setVisionOcrState(image.vision_ocr_text, image.vision_ocr_model);
        toast(error.message || voiceLine("failed", "read the text in that image"), true);
      } finally {
        visionOcrBtn.disabled = false;
      }
    });

    // **One kebab, not five icons.** Reported directly: "it also seems like
    // there are two popup buttons on the images in the image library which do
    // the same thing??", and they nearly did. `ocrBtn` (ph:scan) and
    // `visionOcrBtn` (once ph:text-aa) are both "read the text in this image",
    // differing only in *which* reader, which an icon cannot say and a
    // tooltip only says once you have hovered both. A menu row has room for
    // words, so the two readers are told apart by name rather than by glyph.
    //
    //: **And it is the app's own kebab now, not a second implementation of
    //: one.** Reported three times, most recently with two screenshots side
    //: by side: "the images subtab dropdown menus are still different from the
    //: ones in the documents and all subtabs". They were: this menu was a
    //: `<details>` with its own list class, its own outside-click listener,
    //: its own reparent-to-body escape and its own 40-line placement
    //: function, while every other menu in the app is `kebabMenu()`. Two
    //: implementations of one control is exactly how two controls end up
    //: looking different, and no amount of matching the CSS by hand fixes the
    //: next difference. All of that is deleted; the five buttons keep their
    //: handlers and are driven from the shared menu's rows.
    //: **A copy of the file itself.** Asked for as "better function" on the
    //: Files rows (INBOX 115), and it was the one verb a file list has to
    //: have that this one did not: nothing in the Library could get a file
    //: back out of the notebook. The row already knows how to *read* a
    //: document and where it is *used*; it could not hand you the bytes.
    //:
    //: An `<a download>` clicked from script rather than a fetch: the two
    //: routes that serve these bytes already exist and already carry the
    //: right filename (`/files/{id}` answers with
    //: `Content-Disposition: attachment`), and `mediaSrc` puts the token on
    //: the url, which is how every other direct link to media in this app is
    //: authorised. `download` is what makes a `/media/{name}` row (served
    //: `inline`) save rather than open, and it is same-origin, so it is
    //: honoured.
  },

  visionOcr(t) {
    this.visionOcrField(t);
    this.visionOcrEdit(t);
    this.visionOcrRun(t);
  },
};
