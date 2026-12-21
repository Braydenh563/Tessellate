// library-ocr-tools.js: OCR tools menu, zoom and the per-stage read, and the image tile's OCR steps (`ocrStageRead.tile`), out of library.js (L-world-class-914 size cap, L624).
// Classic script, loaded right before library.js, so top-level order is unchanged.

//: Watched, because the card follows the window and a phone turns sideways.
//: One fit per frame: a drag of the window edge fires dozens of these.
function ocrWatchDock() {
  const dock = $("ocr-dock");
  if (!dock || ocrUi.dockObserver || typeof ResizeObserver === "undefined") return;
  ocrUi.dockObserver = new ResizeObserver((entries) => {
    const entry = entries[entries.length - 1];
    ocrUi.dockWidth = entry.borderBoxSize?.[0]?.inlineSize ?? entry.contentRect.width;
    ocrScheduleFitDock();
  });
  ocrUi.dockObserver.observe(dock);
}

//: **The dock's ⋯** (kebabMenu): Manage the readers in Settings, and a row for
//: each control the row has folded away, in its own group. Rebuilt only when
//: what it would hold changes, so an open menu or a focused opener is not
//: thrown away by a zoom step; when it is rebuilt with the focus on it, the
//: focus moves to the new opener.
function ocrSyncToolsMenu() {
  const slot = $("ocr-tools-more");
  const dock = $("ocr-dock");
  if (!slot || !dock) return;
  const isFolded = (el) => Boolean(el && el.classList.contains("is-folded") && !el.classList.contains("hidden"));
  const view = $("ocr-view");
  const zoom = $("ocr-zoom");
  const regions = $("ocr-regions");
  const items = [];
  if (isFolded(regions)) {
    const on = regions.getAttribute("aria-pressed") === "true";
    const off = regions.getAttribute("aria-disabled") === "true";
    items.push({
      label: on ? "ph:bounding-box Hide the regions" : "ph:bounding-box Show the regions",
      title: regions.title,
      disabled: off,
      group: "view",
      run: () => regions.click(),
    });
  }
  if (isFolded(zoom)) {
    items.push(
      { label: "ph:plus Zoom in", title: "Zoom in (+)", group: "zoom", run: () => ocrStepZoom(1) },
      { label: "ph:minus Zoom out", title: "Zoom out (-)", group: "zoom", run: () => ocrStepZoom(-1) },
      ocrZoom === null
        ? { label: "ph:magnifying-glass Show at 100%", title: "The page at its own size on paper", group: "zoom", run: () => ocrSetZoom(1) }
        : { label: "ph:arrows-in Fit the whole page", title: "Fit the whole page (0)", group: "zoom", run: () => ocrSetZoom(null) }
    );
  }
  if (isFolded(view)) {
    const scrolling = view.querySelector('[data-ocr-view="scroll"]')?.getAttribute("aria-pressed") === "true";
    items.push(
      scrolling
        ? { label: "ph:file One page at a time", group: "layout", run: () => ocrSetViewMode("page", ocrWorkspaceCurrent, { asked: true }) }
        : { label: "ph:scroll Scroll through every page", group: "layout", run: () => ocrSetViewMode("scroll", ocrWorkspaceCurrent, { asked: true }) }
    );
  }
  items.push({
    label: "ph:gear Manage readers in Settings",
    title: "Manage readers and models", description: "Install, reinstall or remove Tesseract, and choose the reading models, in Settings",
    group: "manage",
    run: () => ocrOpenReaderSettings(),
  });
  const key = items.map((item) => `${item.label}|${item.disabled ? 1 : 0}`).join("/");
  if (key === ocrUi.toolsMenuKey && slot.firstChild) return;
  ocrUi.toolsMenuKey = key;
  const hadFocus = slot.contains(document.activeElement);
  slot.replaceChildren(kebabMenu(items, "More tools: Settings, and anything folded away"));
  if (hadFocus) slot.querySelector(":scope > .menu-wrap > button")?.focus();
}

//: Manage, where it lived on the engine line: Settings, Packages, at the
//: Tesseract row, through the reveal recipe (its stand-in loads the piece).
function ocrOpenReaderSettings() {
  return revealFeature("extra-row", "ocr");
}

//: One way to set the zoom from anywhere (the strip, the keys, the menu).
function ocrSetZoom(level) {
  ocrZoom = level;
  ocrKeepCentre(() => ocrApplyZoom());
  ocrSyncZoomButtons();
}

//: **Read, and its menu** (INBOX 717): the press reads what is on screen; the
//: caret reads this page, every page, or a range asked for when it is wanted
//: (the bare "all" box that sat in the row, unlabelled, is gone). Shown for a
//: document only: a picture has one page and its Read needs no choice.
function ocrReadMenuItems() {
  const pages = ocrWorkspacePages;
  return [
    {
      label: "ph:file Read this page",
      title: `Read page ${ocrWorkspacePage + 1}, replacing any reading it has`,
      run: () => $("ocr-read-page")?.click(),
    },
    {
      label: pages > 1 ? `ph:files Read all ${pages} pages` : "ph:files Read every page",
      title: "Read every page, one by one", description: "Read every page of the document, one after another",
      run: () => ocrReadRange("all"),
    },
    {
      label: "ph:list-numbers Read pages…",
      title: "Choose the pages: 3, 1-5, or 1,4,7-9",
      run: () => ocrAskRange(),
    },
  ];
}

function ocrSyncReadMenu(image = ocrWorkspaceCurrent) {
  const slot = $("ocr-read-menu-slot");
  if (!slot) return;
  const pdf = Boolean(image) && ocrIsPdf(image) && !ocrIsTextFile(image);
  const key = pdf ? `${ocrWorkspacePages}:${ocrWorkspacePage}` : "";
  if (key === ocrUi.readMenuKey && (slot.firstChild || !pdf)) return;
  ocrUi.readMenuKey = key;
  if (!pdf) {
    slot.replaceChildren();
    return;
  }
  const hadFocus = slot.contains(document.activeElement);
  const wrap = kebabMenu(ocrReadMenuItems(), "More ways to read: every page, or a range");
  const opener = wrap.querySelector(":scope > button");
  if (opener) {
    opener.id = "ocr-read-menu";
    opener.classList.remove("icon-only");
    //: Filled or ghost with the half beside it (`ocrStageRead`).
    opener.classList.toggle("ghost", Boolean($("ocr-read-page")?.classList.contains("ghost")));
    opener.classList.add("split-button-caret");
    setLabel(opener, "ph:caret-down");
    opener.title = "Read every page, or a range";
    opener.setAttribute("aria-label", "More ways to read: every page, or a range");
  }
  slot.replaceChildren(wrap);
  if (hadFocus) opener?.focus();
}

//: The split button is one control, so its caret takes the same fill.
function ocrStageRead(read) {
  stagePrimary("ocr-read-page", "ocr-to-note", read);
  document.querySelector("#ocr-read-menu-slot .split-button-caret")?.classList.toggle("ghost", read);
  //: With nothing read the result actions have nothing to act on: drawn off, and a press says why (L-general-883).
  for (const id of ["ocr-copy-all", "ocr-to-chat", "ocr-to-note"]) {
    const button = $(id);
    if (!button) continue;
    if (!read) {
      if (button.getAttribute("aria-disabled") !== "true") button.dataset.ocrTitle = button.title || "";
      button.setAttribute("aria-disabled", "true");
      button.title = "Read the page first.";
    } else if (button.getAttribute("aria-disabled") === "true") {
      button.removeAttribute("aria-disabled");
      button.title = button.dataset.ocrTitle || "";
    }
  }
}

async function ocrAskRange() {
  const total = ocrWorkspacePages;
  const spec = await promptDialog(
    `Which pages? This document has ${total}. Type one page (3), a range (1-5) or a list (1,4,7-9).`,
    ocrUi.lastRange || `1-${total}`,
    { confirmLabel: "Read" }
  );
  if (spec === null || spec === undefined) return;
  const clean = String(spec).trim();
  if (!clean) return;
  ocrUi.lastRange = clean;
  ocrReadRange(clean);
}

//: **The empty reading says what to do first** (INBOX 717). It used to be one
//: muted sentence from the server ("Nothing has been read off page 1 yet. Use
//: “Read this page” to transcribe it."), the same weight as every status line
//: in the pane. Now a short block: what is here, the one press that fills it,
//: and the gesture nobody found (drag on the page to read just one part).
function ocrPaintEmpty(body, hasReading) {
  const box = $("ocr-empty");
  if (!box) return;
  const empty = !hasReading && body.source !== "text-file" && !ocrReadInFlight(ocrWorkspaceCurrent)
    && !(body.regions || []).length;
  box.classList.toggle("hidden", !empty);
  if (!empty) {
    box.replaceChildren();
    return;
  }
  const icon = document.createElement("span");
  icon.className = "ocr-empty-icon";
  setLabel(icon, "ph:scan");
  icon.setAttribute("aria-hidden", "true");
  const title = document.createElement("p");
  title.className = "ocr-empty-title";
  title.textContent = "Nothing read yet";
  const line = document.createElement("p");
  line.className = "muted ocr-empty-line";
  line.textContent = ocrEmptyLine();
  const hint = document.createElement("p");
  hint.className = "muted ocr-empty-line";
  hint.textContent = "Or drag on the page to read or describe just one part.";
  //: A dead end with no engine is not one (L-ui-modernisation-337): the text can be typed or pasted, and the
  //: reader installed from here. The text is then saved as typed by hand.
  const actions = document.createElement("div");
  actions.className = "row ocr-empty-actions";
  const add = (id, label, run) => {
    const button = Object.assign(document.createElement("button"), { type: "button", className: "ghost small", id });
    setLabel(button, label);
    button.addEventListener("click", run);
    actions.append(button);
  };
  add("ocr-empty-type", "ph:keyboard Type or paste the text", () => ocrOpenEdit(true));
  if (!["tesseract", "rapidocr", "vision", "ocr"].some((reader) => ocrCan(reader))) {
    add("ocr-empty-install", "ph:download-simple Install a reader", () => (closeOcrWorkspace(), revealFeature("extra-row", "rapidocr")));
  }
  box.replaceChildren(icon, title, line, hint, actions);
  ocrReadersLoading.then(ocrSyncCanRead);
}

function ocrEmptyLine() {
  return ocrIsPdf(ocrWorkspaceCurrent)
    ? `Press Read this page to turn page ${ocrWorkspacePage + 1} into text, or open Read's menu for every page.`
    : "Press Read this image to turn it into text you can copy, search and save.";
}

//: **The rail and the reading walk with the arrow keys** (INBOX 717). One tab
//: stop each (a roving tabindex: the current row is 0, the rest -1), then Up
//: and Down move between rows, Home and End go to the ends, and Enter or
//: Space does what a click does. Delegated on the container, so rows rebuilt
//: on every read keep it without being wired again.
function ocrRoveSync(container, selector) {
  if (!container) return;
  const rows = [...container.querySelectorAll(selector)].filter((row) => !row.classList.contains("hidden"));
  const current = rows.find((row) => row === document.activeElement)
    || rows.find((row) => row.classList.contains("is-active"))
    || rows[0];
  for (const row of rows) row.tabIndex = row === current ? 0 : -1;
}

function ocrRoveKeys(container, selector, onMove) {
  if (!container) return;
  container.addEventListener("keydown", (event) => {
    if (!["ArrowDown", "ArrowUp", "Home", "End"].includes(event.key)) return;
    const from = event.target.closest(selector);
    //: Only when a row itself has the focus: the arrows belong to the caret
    //: inside a reading's text, and to the buttons' own menus.
    if (!from || event.target !== from) return;
    const rows = [...container.querySelectorAll(selector)].filter((row) => !row.classList.contains("hidden"));
    const at = rows.indexOf(from);
    if (at < 0) return;
    const to = event.key === "Home" ? 0
      : event.key === "End" ? rows.length - 1
        : Math.max(0, Math.min(rows.length - 1, at + (event.key === "ArrowDown" ? 1 : -1)));
    event.preventDefault();
    event.stopPropagation();
    if (to === at) return;
    for (const row of rows) row.tabIndex = -1;
    rows[to].tabIndex = 0;
    rows[to].focus();
    rows[to].scrollIntoView({ block: "nearest" });
    onMove?.(rows[to]);
  });
  container.addEventListener("focusin", (event) => {
    const row = event.target.closest(selector);
    if (row && event.target === row) ocrRoveSync(container, selector);
  });
}

//: `typed`: nothing was read (no engine, or none run yet), so the pane opens empty to type or paste into (L-ui-modernisation-337).
function ocrOpenEdit(typed = false) {
  const box = $("ocr-edit-box");
  if (!box || (!typed && !ocrWorkspaceRegions.length)) return;
  box.value = ocrAllText();
  $("ocr-edit-panel")?.classList.remove("hidden");
  $("ocr-region-list")?.classList.add("hidden");
  stagePrimary("ocr-to-note", "ocr-edit-save", true);
  box.focus();
}

function ocrCloseEdit() {
  stagePrimary("ocr-to-note", "ocr-edit-save", false);
  $("ocr-edit-panel")?.classList.add("hidden");
  $("ocr-region-list")?.classList.remove("hidden");
}

function ocrAllText() {
  return ocrWorkspaceRegions.map((region) => region.text).join("\n\n").trim();
}

//: The Library tile's OCR and vision-OCR steps (the "Text in the image" field, its edit and run), split from
//: `filterLibraryImagesGallery.steps` in library.js (LEDGER L624, the 800-line bar) and spread into it there; a property
//: of this function, not a name of the shared scope. Methods keep `this`: they are copied onto `steps`, which calls them.
ocrStageRead.tile = {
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
        if (next === (image.ocr_text || "")) return cancel();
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
          setOcrState(image.ocr_text);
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
      ? `Read “${image.original_name}” page by page, beside the page itself`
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

// Folded in whole from library-ocr-dock.js (L-general-111: the boards pack's request count); nothing below runs before this file loads.
// the OCR workspace's tool row, folded to fit one line at every width.
// Moved out of library-ocr-readers.js whole for the size cap (L624); loads right after it, nothing runs at load.

// --- the tool row (INBOX 717) -------------------------------------------------
//
// The owner: "these arent aligned ... they also go onto two rows. the whole ocr
// workspace is just a bit iffy to use and interact with". One `.dock` now (see
// the markup): View, then Read. These are the pieces that make it one row at
// every width and say what each control does.

//: **Fold, never wrap or scroll.** The row is measured and its controls fold
//: by priority until it fits: first Regions gives up its word (`is-tight`),
//: then the controls marked `data-fold` go, lowest number first (page layout,
//: zoom, Regions), and last the reader button keeps only its dot
//: (`is-tightest`). Whatever folded is offered as rows of the ⋯ menu, so
//: nothing is out of reach at 390 that is on screen at 1440. Measured, not a
//: breakpoint, because the row's width depends on the reader's name, whether
//: the file is a document, and the zoom level's digits.
//: `is-terse` last (WORLD_CLASS_PLAN 28.4 row 4): at 320 the row was 10 px
//: too wide with everything folded, and Read sat past the edge; its icon goes.
const OCR_DOCK_STEPS = ["is-tight", 1, 2, 3, "is-tightest", "is-terse"];

function ocrDockFits(dock) {
  const box = dock.getBoundingClientRect();
  const style = getComputedStyle(dock);
  const inner = box.right - parseFloat(style.paddingRight || "0") - parseFloat(style.borderRightWidth || "0");
  const zones = [...dock.children].filter((zone) => zone.offsetParent !== null);
  for (let i = 0; i < zones.length; i += 1) {
    const rect = zones[i].getBoundingClientRect();
    if (rect.right > inner + 0.5) return false;
    if (i > 0 && rect.left < zones[i - 1].getBoundingClientRect().right - 0.5) return false;
    //: And one line: a zone (or the row) that wrapped has children on two.
    if (i > 0 && Math.abs(rect.top - zones[0].getBoundingClientRect().top) > 2) return false;
    const tops = [...zones[i].children].filter((el) => el.offsetParent !== null)
      .map((el) => el.getBoundingClientRect())
      .map((r) => r.top + r.height / 2);
    if (tops.length && Math.max(...tops) - Math.min(...tops) > 2) return false;
  }
  return true;
}

//: **One measure where there were six** (WORLD_CLASS_PLAN 28.4 row 9). Each
//: step is a style recalculation of the whole dialog, 30 to 90 ms apiece at
//: 390 under load (traced), and a phone needs every step: the open spent
//: 480 ms here, twice over. The step that fitted last time, for the same
//: width and the same words, is put back at once and checked once.
function ocrDockApply(dock, count) {
  const folded = [...dock.querySelectorAll("[data-fold]")];
  dock.classList.remove(...OCR_DOCK_STEPS.filter((step) => typeof step === "string"));
  for (const el of folded) el.classList.remove("is-folded");
  for (const step of OCR_DOCK_STEPS.slice(0, count)) {
    if (typeof step === "string") dock.classList.add(step);
    else for (const el of folded) if (Number(el.dataset.fold) === step) el.classList.add("is-folded");
  }
}

function ocrFitDock() {
  const dock = $("ocr-dock");
  if (!dock) return;
  //: The width the dock's own ResizeObserver last saw (0 while hidden): reading the
  //: box here laid the dialog out every frame something asked, 21 to 41 ms forced
  //: (the owner's lag log 2026-11-22). Read once, before the observer has spoken.
  const width = ocrUi.dockWidth ?? (dock.offsetParent === null ? 0 : dock.getBoundingClientRect().width);
  if (!width) return;
  cancelAnimationFrame(ocrUi.dockFrame);
  //: Width, words and which controls are shown (a document's layout pair
  //: comes and goes without changing a word).
  const shown = [...dock.querySelectorAll("button, details, select, input")]
    .filter((el) => !el.closest(".hidden, [hidden]")).length;
  const key = `${Math.round(width)}|${dock.textContent.length}|${shown}`;
  //: Fitted already at this width with these words: the row is as it was
  //: left (its own resize, from that fit, is what asked again).
  if (dock.dataset.fitKey === key) return;
  //: The fewest steps that fit, found by halving (folding more never makes
  //: the row wider): three measures for six steps, where walking them took
  //: up to six. All six applied is the floor, as it always was.
  const steps = OCR_DOCK_STEPS.length;
  const fits = (count) => {
    ocrDockApply(dock, count);
    return ocrDockFits(dock);
  };
  let lo = 0;
  let hi = steps;
  if (ocrUi.dockFit.key === key) {
    //: Same width, same words: the step that fitted is the answer, checked.
    if (fits(ocrUi.dockFit.step)) lo = hi = ocrUi.dockFit.step;
    else lo = ocrUi.dockFit.step + 1;
  }
  //: A wide row almost always fits unfolded: that is one measure (a style
  //: recalculation of the whole dialog, 10 to 20 ms at 4x on 300 notes)
  //: where halving from the middle took three. A narrow one starts in the
  //: middle as before.
  if (lo === 0 && hi === steps && width >= 720 && fits(0)) hi = 0;
  while (lo < hi) {
    const mid = Math.floor((lo + hi) / 2);
    if (fits(mid)) hi = mid;
    else lo = mid + 1;
  }
  const count = Math.min(lo, steps);
  ocrDockApply(dock, count);
  ocrUi.dockFit = { key, step: count };
  dock.dataset.fitKey = key;
  ocrSyncToolsMenu();
}

//: Several things ask for a fit as the dialog opens (the open, the readers'
//: answer, the dock's own resize): one per frame.
function ocrScheduleFitDock() {
  cancelAnimationFrame(ocrUi.dockFrame);
  ocrUi.dockFrame = requestAnimationFrame(() => {
    ocrFitDock();
    //: The row to bring into view, left by `ocrRevealRegionsForPage`.
    const row = ocrUi.revealPending;
    ocrUi.revealPending = null;
    if (row?.isConnected) row.scrollIntoView({ block: "nearest", behavior: "auto" });
  });
}
