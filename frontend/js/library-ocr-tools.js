// library-ocr-tools.js: the OCR workspace's Read menu, its empty states, its row folding and the arrow keys of its lists (the kebab and the actions are library-ocr-actions.js).
// Classic script, loaded right before library.js, so top-level order is unchanged.
(() => {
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

  //: Manage, where it lived on the engine line: Settings, Packages, at the
  //: RapidOCR row, through the reveal recipe (its stand-in loads the piece).
  function ocrOpenReaderSettings() {
    return revealFeature("extra-row", "rapidocr");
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
    ocrSplitCaret(slot, ocrReadMenuItems(), {
      id: "ocr-read-menu", label: "More ways to read", title: "Read every page, or a range",
      ghost: Boolean($("ocr-read-page")?.classList.contains("ghost")),
    });
  }

  //: The first part of what was typed that names no page here, or nothing.
  function notAPage(spec, total) {
    const isPage = (number) => Number(number) >= 1 && Number(number) <= total;
    return spec.split(",").map((part) => part.trim()).find((part) => part && !(/^\d+(\s*-\s*\d+)?$/.test(part) && part.split("-").every(isPage)));
  }

  async function ocrAskRange(typed = "", wrong = "") {
    const total = ocrWorkspacePages;
    const spec = await promptDialog(
      `${wrong ? `“${wrong}” is not a page of it. ` : ""}Which pages? This document has ${total}. Type one page (3), a range (1-5) or a list (1,4,7-9).`,
      typed || ocrUi.lastRange || `1-${total}`,
      { confirmLabel: "Read", leave: null }
    );
    if (spec === null || spec === undefined) return;
    const clean = String(spec).trim();
    if (!clean) return;
    const bad = notAPage(clean, total);
    if (bad) {
      ocrAskRange(clean, bad); // asked again with what was typed, not half read
      return;
    }
    ocrUi.lastRange = clean;
    ocrReadRange(clean);
  }

  //: **A page with no text says why, and what to do about it** (INBOX 717). Three
  //: different things used to be said in one place, two of them at once ("No text
  //: was found" over "Nothing read yet"): nobody has read it, somebody looked and
  //: found nothing, and nothing installed can look.
  function ocrEmptyState(body) {
    const pdf = ocrIsPdf(ocrWorkspaceCurrent);
    const page = pdf ? `Page ${ocrWorkspacePage + 1}` : "This image";
    if (!ocrCan("any")) {
      return {
        glyph: "ph:download-simple", title: "No reader is installed",
        lines: [`A reader turns the picture into text on this computer. ${ocrReaders.engine?.fix === "install" || !ocrReaders.engine ? "RapidOCR is one press, with no other program" : ocrReaders.engine.reason.replace(/\.$/, "")}; no AI model is needed.`],
      };
    }
    if (body.source === "tesseract") {
      return {
        glyph: "ph:text-t-slash", title: "No text was found",
        lines: [`${ocrLocalName()} looked at ${pdf ? "this page" : "this image"} and found no words. Joined-up handwriting and faint print often need an AI vision model.`],
      };
    }
    return {
      glyph: "ph:scan", title: ocrUi.reading.has ? `${page} hasn't been read` : "Nothing read yet",
      lines: [
        `Press ${pdf ? "Read this page" : "Read this image"} to get text you can copy and save.`,
        pdf ? "The arrow beside it reads every page. Or drag on the picture to read just one part." : "Or drag on the picture to read or describe just one part.",
      ],
    };
  }

  function ocrPaintEmpty(body = ocrUi.reading.body, read = false) {
    const box = $("ocr-empty");
    if (!box) return;
    const empty = !read && Boolean(body) && body.source !== "text-file" && !ocrReadInFlight(ocrWorkspaceCurrent);
    box.classList.toggle("hidden", !empty);
    box.replaceChildren();
    if (!empty) return;
    //: Over the document's other pages it is a note about this one, not a page
    //: of its own.
    box.classList.toggle("is-compact", ocrUi.reading.has || Boolean($("ocr-region-results").childElementCount));
    const { glyph, title, lines } = ocrEmptyState(body);
    const add = (tag, className, words) => {
      const el = Object.assign(document.createElement(tag), { className });
      setLabel(el, words);
      box.append(el);
      return el;
    };
    add("span", "empty-icon", glyph).setAttribute("aria-hidden", "true");
    add("p", "empty-title", title);
    for (const line of lines) add("p", "", line);
    //: **A page can always be typed** (WORLD_CLASS_PLAN 28.4 row 9), and with
    //: nothing installed the way to a reader is offered here.
    const actions = add("div", "row empty-actions", "");
    const offer = (id, label, name, run) => {
      const button = Object.assign(smallButton(label, name, run), { id });
      actions.append(button);
    };
    if (!ocrCan("any")) {
      offer("ocr-empty-install", ocrReaders.engine?.fix && ocrReaders.engine.fix !== "install" ? "ph:package Open Packages" : "ph:download-simple Install a reader", "Open RapidOCR in Packages", () => (closeOcrWorkspace(), revealFeature("extra-row", "rapidocr")));
    } else if (body.source === "tesseract") {
      offer("ocr-empty-reader", "ph:swap Try another reader", "Choose which reader to use", () => {
        $("ocr-reader-menu").open = true;
        focusSelect($("ocr-reader"));
      });
    }
    offer("ocr-empty-type", "ph:keyboard Type or paste the text", "Write the page's text by hand", () => ocrOpenEdit(true));
  }

  //: **The rail and the reading walk with the arrow keys** (INBOX 717). One tab
  //: stop each (a roving tabindex: the current row is 0, the rest -1), then Up
  //: and Down move between rows, Home and End go to the ends, and Enter or
  //: Space does what a click does. Delegated on the container, so rows rebuilt
  //: on every read keep it without being wired again. `ocrRoveSync`
  //: (library-ocr-live.js) keeps the one stop.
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
    if (!box || (!typed && !ocrPageRegions().length)) return;
    box.value = ocrPageRegions().map((region) => region.text).join("\n\n").trim();
    //: What it opened with: anything else in it is a change to keep.
    box.dataset.was = box.value;
    for (const id of ["ocr-empty", "ocr-region-list", "ocr-find-row"]) $(id)?.classList.add("hidden");
    $("ocr-edit-panel")?.classList.remove("hidden");
    //: Saving the edit is the next step while the box is open, so it is the one
    //: filled button; closing gives that back (`ocrStageRead`).
    for (const button of document.querySelectorAll("#ocr-read-split .split-button-main, #ocr-save-split .split-button-main, .ocr-card .split-button-caret")) button.classList.add("ghost");
    stagePrimary("ocr-to-note", "ocr-edit-save", true);
    box.setSelectionRange(0, 0); // the top of the page, not the foot of its text
    box.focus();
  }

  function ocrCloseEdit() {
    stagePrimary("ocr-to-note", "ocr-edit-save", false);
    $("ocr-edit-panel")?.classList.add("hidden");
    $("ocr-region-list")?.classList.remove("hidden");
  }

  function ocrAllText() {
    return ocrWorkspaceRegions.map((region) => (region.text || "").trim()).filter(Boolean).join("\n\n");
  }

  // --- the tool row (INBOX 717) -------------------------------------------------
  //
  // The owner: "these arent aligned ... they also go onto two rows. the whole ocr
  // workspace is just a bit iffy to use and interact with". One `.dock` now (see
  // the markup): View, then Read. These are the pieces that make it one row at
  // every width and say what each control does.

  //: **Fold, never wrap or scroll.** The row is measured and its controls fold
  //: by priority until it fits: first Files and Regions give up their words
  //: (`is-tight`), then Copy and Ask (`is-tighter`), then the controls marked `data-fold` go, lowest number first (page layout,
  //: zoom, Regions), and last the reader button keeps only its dot
  //: (`is-tightest`). Whatever folded is offered as rows of the ⋯ menu, so
  //: nothing is out of reach at 390 that is on screen at 1440. Measured, not a
  //: breakpoint, because the row's width depends on the reader's name, whether
  //: the file is a document, and the zoom level's digits.
  //: `is-terse` last (WORLD_CLASS_PLAN 28.4 row 4): at 320 the row was 10 px
  //: too wide with everything folded, and Read sat past the edge; its icon goes.
  const OCR_DOCK_STEPS = ["is-tight", "is-tighter", 1, 2, 3, "is-tightest", "is-terse"];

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
      if (row?.isConnected) row.scrollIntoView({ block: "start", behavior: "auto" });
    });
  }

  Object.assign(window, { ocrAllText, ocrCloseEdit, ocrOpenEdit, ocrOpenReaderSettings, ocrPaintEmpty, ocrRoveKeys, ocrScheduleFitDock, ocrSetZoom, ocrSyncReadMenu, ocrWatchDock });
})();
