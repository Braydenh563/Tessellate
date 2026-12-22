// The OCR workspace's own controls, wired once when its card is first built:
// closing, keys, files, zoom, find, and outlining a part of the picture.
// Loaded last of its files. What a control does lives with its subject.
(() => {
  const NARROW = "(max-width: 1099.98px)";
  const FILES_KEY = "tessellate.ocr.files";
  const isNarrow = () => window.matchMedia(NARROW).matches;
  const press = (id, run) => $(id)?.addEventListener("click", run);

  // --- the files and pages beside the picture ------------------------------------

  //: A column of its own where there is room for three, and its own choice is
  //: remembered; over the picture below that, closed until it is asked for and
  //: closed again by what was picked in it. It used to be hidden there with
  //: nothing to bring it back.
  function ocrShowFiles(open, { asked = false } = {}) {
    const button = $("ocr-files");
    document.querySelector("#ocr-workspace .ocr-panes")?.classList.toggle("is-files", open);
    button.setAttribute("aria-expanded", String(open));
    button.title = open ? "Hide the files and pages" : "Show the files and pages";
    if (!asked) return;
    if (!isNarrow()) prefs.set(FILES_KEY, open ? "open" : "closed");
    else if (open) $("ocr-rail").querySelector('.ocr-rail-item[tabindex="0"]')?.focus();
  }

  const ocrStartFiles = () => ocrShowFiles(!isNarrow() && prefs.get(FILES_KEY, "open") !== "closed");
  const isFilesOver = () => isNarrow() && $("ocr-files").getAttribute("aria-expanded") === "true";

  function wireFiles() {
    press("ocr-files", () => ocrShowFiles($("ocr-files").getAttribute("aria-expanded") !== "true", { asked: true }));
    $("ocr-rail").addEventListener("click", (event) => {
      if (event.target.closest(".ocr-rail-item") && isFilesOver()) ocrShowFiles(false);
    });
    $("ocr-page-pane").addEventListener("pointerdown", () => isFilesOver() && ocrShowFiles(false));
    window.matchMedia(NARROW).addEventListener("change", ocrStartFiles);
    ocrRoveKeys($("ocr-rail"), ".ocr-rail-item");
    ocrRoveKeys($("ocr-boxes"), ".ocr-box");
  }

  // --- outlining a part of the page ------------------------------------------------

  //: Asked for from the menu: the next drag draws, also where a finger would
  //: otherwise scroll and where a word would otherwise be picked up.
  function ocrMarkRegion(on) {
    const pane = $("ocr-page-pane");
    if (!pane || pane.classList.contains("is-marking") === on) return;
    pane.classList.toggle("is-marking", on);
    ocrSay(on ? "Drag over the part of the picture you want. Escape cancels." : "");
  }

  function wireMarking() {
    const layer = $("ocr-select");
    layer.addEventListener("pointerdown", (event) => {
      if (event.button !== 0 || ocrIsTextFile(ocrWorkspaceCurrent)) return;
      //: One finger scrolls the page, as it does everywhere else.
      if (event.pointerType === "touch" && !$("ocr-page-pane").classList.contains("is-marking")) return;
      const start = ocrRegionPoint(event);
      if (!start) return;
      event.preventDefault();
      ocrClearRegionSelection();
      ocrRegionDrag = start;
      //: So a drag that leaves the stage still ends.
      layer.setPointerCapture(event.pointerId);
    });
    layer.addEventListener("pointermove", (event) => {
      const now = ocrRegionDrag && ocrRegionPoint(event);
      if (!now) return;
      ocrRegionRect = {
        x: Math.min(ocrRegionDrag.x, now.x),
        y: Math.min(ocrRegionDrag.y, now.y),
        w: Math.abs(now.x - ocrRegionDrag.x),
        h: Math.abs(now.y - ocrRegionDrag.y),
      };
      ocrPaintRegionRect();
    });
    layer.addEventListener("pointerup", (event) => {
      if (!ocrRegionDrag) return;
      ocrRegionDrag = null;
      if (layer.hasPointerCapture(event.pointerId)) layer.releasePointerCapture(event.pointerId);
      //: A click is a drag of nearly nothing, not a part of the page.
      if (!ocrRegionRect || ocrRegionRect.w < OCR_REGION_MIN || ocrRegionRect.h < OCR_REGION_MIN) {
        ocrClearRegionSelection();
        return;
      }
      ocrMarkRegion(false);
      ocrPlaceRegionPopover();
    });
    //: The browser taking over for a scroll, or the window losing focus.
    layer.addEventListener("pointercancel", () => ocrClearRegionSelection());
    press("ocr-region-read", (event) => ocrRefusedPress(event.currentTarget) || ocrRunRegion("read"));
    press("ocr-region-describe", (event) => ocrRefusedPress(event.currentTarget) || ocrRunRegion("describe"));
    press("ocr-region-cancel", () => ocrClearRegionSelection());
    //: On the document: a copy is dispatched where the focus is, not where the
    //: selection started, and a drag that began on a word may end off the page.
    document.addEventListener("copy", (event) => {
      if (!$("ocr-live-text")?.contains(window.getSelection()?.anchorNode || null)) return;
      const text = ocrLiveTextSelection();
      if (!text) return;
      event.preventDefault();
      event.clipboardData.setData("text/plain", text);
    });
  }

  // --- zoom ------------------------------------------------------------------------

  const ocrWheel = { pending: null, hold: null, at: 0, x: 0, y: 0 };

  function wireZoom() {
    const pane = $("ocr-page-pane");
    press("ocr-zoom-level", () => ocrSetZoom(ocrZoom === 1 ? null : 1));
    press("ocr-zoom-fit", ocrToggleFit);
    press("ocr-zoom-in", () => ocrStepZoom(1));
    press("ocr-zoom-out", () => ocrStepZoom(-1));
    //: **A pinch zooms the page** (the owner, 2026-10-10; "tedious", 2026-12-22: 254 events from fit to 300%, 42 now).
    //: How far one event goes is the graph's and the boards' rule (`zoomWheelDelta`: a pinch by its size, a mouse notch
    //: x1.4). One zoom per frame (INBOX 1415), by a one-shot timer rather than a frame request (the wake-source ratchet).
    pane.addEventListener("wheel", (event) => {
      if (!event.ctrlKey) {
        ocrWheel.hold = null; // two fingers scroll the pane; the next pinch takes hold afresh
        return;
      }
      event.preventDefault();
      const { clientX: x, clientY: y } = event;
      if (event.timeStamp - ocrWheel.at > 250 || Math.hypot(x - ocrWheel.x, y - ocrWheel.y) > 2) ocrWheel.hold = null;
      ocrWheel.hold ||= ocrHold(x, y);
      Object.assign(ocrWheel, { at: event.timeStamp, x, y });
      const queued = ocrWheel.pending !== null;
      ocrWheel.pending = (ocrWheel.pending || 0) + zoomWheelDelta(event);
      if (queued) return;
      setTimeout(() => {
        const doublings = ocrWheel.pending;
        ocrWheel.pending = null;
        ocrZoomAbout(ocrShownZoom() * 2 ** doublings, ocrWheel.x, ocrWheel.y, ocrWheel.hold || undefined);
      }, 16);
    }, { passive: false });
    //: Fit and actual size, as in the picture viewer (a page already at its own size goes to twice). With a mouse, a
    //: double-click on a word still selects the word.
    pane.addEventListener("dblclick", (event) => {
      if (pane.classList.contains("is-marking") || event.target.closest(".ocr-region-popover")) return;
      if (event.target.closest(".ocr-live-word") && !event.sourceCapabilities?.firesTouchEvents) return;
      window.getSelection()?.removeAllRanges();
      if (ocrZoom !== null) ocrSetZoom(null);
      else ocrZoomAbout(Math.abs(ocrShownZoom() - 1) < 0.05 ? 2 : 1, event.clientX, event.clientY);
    });
    //: Two fingers on a touch screen: the level follows the distance between
    //: them, about their midpoint.
    const pinch = { from: 0, level: 1, hold: null };
    const spread = (touches) => Math.hypot(touches[0].clientX - touches[1].clientX, touches[0].clientY - touches[1].clientY);
    const middle = ([a, b]) => [(a.clientX + b.clientX) / 2, (a.clientY + b.clientY) / 2];
    pane.addEventListener("touchstart", (event) => {
      if (event.touches.length !== 2) return;
      Object.assign(pinch, { from: spread(event.touches), level: ocrShownZoom(), hold: ocrHold(...middle(event.touches)) });
      ocrClearRegionSelection();
    }, { passive: true });
    pane.addEventListener("touchmove", (event) => {
      if (event.touches.length !== 2 || !pinch.from) return;
      event.preventDefault();
      ocrZoomAbout(pinch.level * (spread(event.touches) / pinch.from), ...middle(event.touches), pinch.hold || undefined);
    }, { passive: false });
    pane.addEventListener("touchend", (event) => {
      if (event.touches.length < 2) pinch.from = 0;
    }, { passive: true });
    $("ocr-image").addEventListener("load", () => {
      ocrApplyZoom();
      ocrSyncZoomButtons();
      ocrFitLiveText();
    });
    onViewportResize({ write: () => !$("ocr-workspace")?.classList.contains("hidden") && ocrApplyZoom() }); // the one resize phase (prefs.js)
  }

  // --- the view, the reader, find ----------------------------------------------------

  function wireView() {
    for (const button of document.querySelectorAll("#ocr-view button")) {
      button.addEventListener("click", () => ocrSetViewMode(button.dataset.ocrView, ocrWorkspaceCurrent, { asked: true }));
    }
    press("ocr-prev-page", () => ocrStepPage(-1));
    press("ocr-next-page", () => ocrStepPage(1));
    press("ocr-regions", (event) => {
      const button = event.currentTarget;
      if (button.getAttribute("aria-disabled") === "true") {
        toast(button.dataset.why || button.title, "info");
        return;
      }
      const on = button.getAttribute("aria-pressed") !== "true";
      button.setAttribute("aria-pressed", String(on));
      $("ocr-boxes").classList.toggle("is-hidden", !on);
      ocrSyncToolsMenu();
    });
    //: RapidOCR's install is its Packages row's (one install flow per extra).
    press("ocr-rapidocr-install", () => {
      closeOcrWorkspace();
      revealFeature("extra-row", "rapidocr");
    });
    const said = () => ({
      rapidocr: `RapidOCR will read the page, no AI model needed, and it marks where each block sits. It reads ${ocrRapidReads()}.`,
      tesseract: "Tesseract will read the page, no model needed, and it marks where each block sits.",
    });
    $("ocr-reader").addEventListener("change", () => {
      ocrSyncReaderButton();
      //: Remembered (INBOX 717): the next file opens on the reader chosen here.
      prefs.set(OCR_READER_KEY, ocrReader());
      ocrSay(said()[ocrReader()] || "The vision model will read the page.");
    });
  }

  function wireFind() {
    const find = $("ocr-find");
    find.addEventListener("input", () => {
      ocrApplyFind();
      ocrSyncChecks(); // the marks replaced the words they underline
      ocrFindShowCurrent(true);
    });
    find.addEventListener("keydown", (event) => {
      if (event.key !== "Enter") return;
      event.preventDefault();
      ocrFindStep(event.shiftKey ? -1 : 1);
    });
    press("ocr-find-prev", () => ocrFindStep(-1));
    press("ocr-find-next", () => ocrFindStep(1));
  }

  // --- keys --------------------------------------------------------------------------

  //: **Escape closes the innermost thing first** (INBOX 717): the help, the
  //: reader popover, the files over the picture, the field or the text being
  //: typed in, a rectangle, and only then the window. Each answers true when
  //: it was the one; a menu's own keys close a menu (`wireMenuKeyboard`).
  const escapes = [
    () => Boolean(document.querySelector(".confirm-overlay, .action-menu:not(.hidden), .select-menu:not(.hidden)")) && "theirs",
    () => {
      if (!document.querySelector(".help-body.help-popover:not(.hidden)")) return false;
      closeHelpPopovers();
      $("ocr-help-toggle")?.focus();
      return true;
    },
    () => {
      const popover = $("ocr-workspace").querySelector("details[open]");
      if (!popover) return false;
      popover.open = false;
      popover.querySelector("summary")?.focus();
      return true;
    },
    () => {
      if (!isFilesOver()) return false;
      ocrShowFiles(false);
      $("ocr-files").focus();
      return true;
    },
    () => {
      const find = $("ocr-find");
      if (document.activeElement !== find || !find.value) return false;
      find.value = "";
      find.dispatchEvent(new Event("input"));
      return true;
    },
    () => {
      if (document.activeElement !== $("ocr-edit-box") || ocrEditIsOpen()) return false;
      $("ocr-edit-cancel").click();
      return true;
    },
    () => {
      const at = document.activeElement;
      if (!at?.matches("input, textarea, select") && !at?.isContentEditable) return false;
      //: With changes in the whole-page box, to its Save: they are not dropped by a key.
      const to = at.id === "ocr-edit-box" ? $("ocr-edit-save") : $("ocr-region-list");
      to.focus({ preventScroll: true });
      return true;
    },
    () => {
      if (!ocrRegionRect && !$("ocr-page-pane").classList.contains("is-marking")) return false;
      ocrClearRegionSelection();
      ocrMarkRegion(false);
      return true;
    },
    () => {
      closeOcrWorkspace();
      return true;
    },
  ];

  function escape(event) {
    let done = false;
    for (const step of escapes) if ((done = step())) break;
    if (done !== "theirs") event.preventDefault();
  }

  const pageKeys = {
    "+": () => ocrStepZoom(1),
    "=": () => ocrStepZoom(1),
    "-": () => ocrStepZoom(-1),
    0: () => ocrToggleFit(),
    ArrowLeft: () => ocrStepPage(-1),
    PageUp: () => ocrStepPage(-1),
    ArrowRight: () => ocrStepPage(1),
    PageDown: () => ocrStepPage(1),
    Home: () => ocrWorkspaceCurrent && ocrLoadPage(ocrWorkspaceCurrent, 0),
    End: () => ocrWorkspaceCurrent && ocrLoadPage(ocrWorkspaceCurrent, ocrWorkspacePages - 1),
  };

  function keyDown(event) {
    const overlay = $("ocr-workspace");
    if (!overlay || overlay.classList.contains("hidden")) return;
    if (event.key === "Escape") {
      escape(event);
      return;
    }
    if (event.key === "F8") {
      event.preventDefault();
      ocrNextCheck(event.shiftKey ? -1 : 1);
      return;
    }
    const chord = event.ctrlKey || event.metaKey; // Ctrl+F comes here through the app's own find (wiring.js)
    if (event.altKey || (chord && !"+=-0".includes(event.key))) return; // Ctrl with a zoom key zooms the page, not the app
    //: Never while typing or correcting (INBOX 717), nor in a menu's arrows.
    const at = document.activeElement;
    if (!chord && (at?.matches("input, textarea, select") || at?.isContentEditable)) return;
    if (event.target.closest?.(".action-menu, .dock-menu-list, .select-menu")) return;
    const run = pageKeys[event.key];
    if (!run) return;
    event.preventDefault();
    run();
  }

  //: **A pasted picture opens here** (a screenshot, most of the time): it is kept in the Library like any upload, so its
  //: reading is too, and undoing the paste takes it away again. Words on the clipboard are the text's, as everywhere.
  async function pasted(event) {
    if (event.defaultPrevented || $("ocr-workspace").classList.contains("hidden") || event.clipboardData?.getData("text/plain")) return;
    const file = [...(event.clipboardData?.files || [])].find((one) => /^image\/|^application\/pdf$/.test(one.type));
    if (!file) return;
    event.preventDefault();
    const form = new FormData();
    form.append("file", file);
    form.append("direct", "true");
    const button = $("ocr-read-page");
    setBusy(button, true, "Adding…");
    try {
      const made = await (await heldFilesKeep("uploads", file, () => api.upload("/media/upload", form))).json();
      pushUploadUndo(`Added “${file.name}”`, "/media", made, () => {
        if (ocrWorkspaceCurrent?.id === made.id && !ocrWorkspaceCurrent._isAttachment) closeOcrWorkspace();
        return ocrLoadSiblings({ force: true });
      });
      const row = { ...(await apiJson(`/media/meta/${encodeURIComponent(made.url.split("/").pop())}`)), _isImage: file.type.startsWith("image/") };
      await ocrLoadSiblings({ force: true });
      openOcrWorkspace(row, []);
    } catch (error) {
      toast(error.message || voiceLine("failed", "add that picture"), true);
    } finally {
      setBusy(button, false);
    }
  }

  Object.assign(window, { ocrMarkRegion, ocrStartFiles });

  onSurface("ocr", () => {
    press("ocr-close", () => closeOcrWorkspace());
    //: The backdrop closes, the card keeps working, as in every dialog.
    $("ocr-workspace").addEventListener("click", (event) => event.target === event.currentTarget && closeOcrWorkspace());
    document.addEventListener("keydown", keyDown);
    document.addEventListener("paste", pasted);
    wireFiles();
    wireView();
    wireFind();
    wireZoom();
    wireMarking();
    ocrWireLink();
    ocrWireCorrect();
    ocrWireActions();
  });
})();
