// library-ocr-edit.js: OCR reading edit, text undo, bin and loop cleaning, out of library.js (L-world-class-914 size cap).
// Classic script, loaded right before library.js, so top-level order is unchanged.

//: The workspace's card is built on its first open (row 21); its wiring waits for it.
onSurface("ocr", () => {
  $("ocr-close")?.addEventListener("click", () => closeOcrWorkspace());
  $("ocr-workspace")?.addEventListener("click", (event) => {
    //: Click the backdrop to close, the card to keep working, the same rule
    //: every other overlay in this app follows.
    if (event.target === event.currentTarget) closeOcrWorkspace();
  });
  $("ocr-page-pane")?.classList.add("is-fit");
  //: Fit is a *mode* (null) and 100% is a number, so both go through the one
  //: state `ocrApplyZoom` paints from. The level is a button: from anything
  //: but 100% it shows the page at 100%, and at 100% it fits it again.
  $("ocr-zoom-level")?.addEventListener("click", () => ocrSetZoom(ocrZoom === 1 ? null : 1));
  $("ocr-zoom-fit")?.addEventListener("click", () => ocrSetZoom(null));
  //: RapidOCR's install is its Packages row's (one install flow per extra):
  //: this goes there, the row flashed, and the workspace asks again on reopen.
  $("ocr-rapidocr-install")?.addEventListener("click", () => {
    closeOcrWorkspace();
    revealFeature("extra-row", "rapidocr");
  });
  //: The arrows walk the rail's thumbnails and the reading's sections; Enter
  //: on a section goes to its page, the same as a click on it.
  ocrRoveKeys($("ocr-rail"), ".ocr-rail-item");
  ocrRoveKeys($("ocr-region-list"), ".ocr-region", (row) => ocrSelectRegion(Number(row.dataset.index)));
  $("ocr-region-list")?.addEventListener("keydown", (event) => {
    if (event.key !== "Enter" && event.key !== " ") return;
    const row = event.target.closest(".ocr-region");
    if (!row || event.target !== row) return;
    event.preventDefault();
    row.click();
  });
  for (const button of document.querySelectorAll("#ocr-view button")) {
    button.addEventListener("click", () => {
      ocrSetViewMode(button.dataset.ocrView, ocrWorkspaceCurrent, { asked: true });
    });
  }
  $("ocr-prev-page")?.addEventListener("click", () => ocrStepPage(-1));
  $("ocr-next-page")?.addEventListener("click", () => ocrStepPage(1));
  $("ocr-find")?.addEventListener("input", () => {
    ocrApplyFind();
    ocrFindShowCurrent(true);
  });
  $("ocr-find")?.addEventListener("keydown", (event) => {
    if (event.key !== "Enter") return;
    event.preventDefault();
    ocrFindStep(event.shiftKey ? -1 : 1);
  });
  $("ocr-find-prev")?.addEventListener("click", () => ocrFindStep(-1));
  $("ocr-find-next")?.addEventListener("click", () => ocrFindStep(1));
  //: A reader is a claim about *who read this*, so switching it clears the
  //: reading rather than leaving one reader's words under the other's name.
  $("ocr-reader")?.addEventListener("change", () => {
    ocrSyncReaderButton();
    //: Remembered (INBOX 717): the next file opens on the reader chosen here.
    //: Nothing remembered keeps the automatic pick (`ocrLoadReadersNow`).
    prefs.set(OCR_READER_KEY, ocrReader());
    const message = $("ocr-message");
    if (!message) return;
    message.textContent =
      ocrReader() === "rapidocr"
        ? "RapidOCR will read the page: no model, nothing else to install, English and Chinese, and it marks where each block sits."
        : ocrReader() === "tesseract"
          ? "Tesseract will read the page, no model needed, and it marks where each block sits."
          : "The vision model will read the page.";
    message.classList.remove("hidden");
  });
  //: **The reading has to be able to leave this window.** A transcription you
  //: can only re-read inside the dialog that produced it is a dead end; the
  //: two things anyone does with one are ask about it and keep it.
  //:
  //: **Ask about this page: a chip, never the page in the composer** (INBOX
  //: 717). The owner: "I pressed the comment button on the ocr workspace and
  //: idk what just happened". It wrote up to 4,000 characters of the page into
  //: the chat box, closed the window and switched tab, all at once, under the
  //: chat's "No model is connected" banner. Now the reading rides with the
  //: next message as the composer's context chip (`attachSelectionContext`,
  //: the same chip a selected passage gets, `kind: "reading"` so it is named
  //: by its file and page rather than by a line number), the box stays empty
  //: for the question, and a toast says what happened and how to undo it.
  $("ocr-to-chat")?.addEventListener("click", () => {
    const text = ocrAllText();
    if (!text) return toast("There is nothing to ask about yet. Read the page first.", "info");
    if (typeof attachSelectionContext !== "function") return toast("The chat isn't available right now.", "info");
    const name = ocrWorkspaceCurrent?.original_name || "this image";
    const pdf = ocrIsPdf(ocrWorkspaceCurrent);
    const where = pdf ? `${name}, page ${ocrWorkspacePage + 1}` : name;
    closeOcrWorkspace();
    const agentOn = attachSelectionContext({
      quiet: true,
      kind: "reading",
      title: where,
      text: text.length > 8000 ? `${text.slice(0, 8000)}…` : text,
      line: 0,
      column: 0,
      start: 0,
      end: 0,
      before: "",
      after: "",
      surfaceId: "",
    });
    toast(`The text of ${where} is attached to your next chat message${agentOn ? ", and Agent mode is on" : ""}. Type your question.`);
  });
  //: Arrow keys and Page Up/Down move between pages, which is what every
  //: document reader on the machine already does, a page rail you can only
  //: click is a reader you have to use with a mouse.
  document.addEventListener("keydown", (event) => {
    const overlay = $("ocr-workspace");
    if (!overlay || overlay.classList.contains("hidden")) return;
    //: Never while typing: the range box and the find box are both text
    //: fields inside this dialog, and Left/Right belong to the caret there.
    const tag = document.activeElement?.tagName;
    //: Escape closes the reader (measured: it did not): unless a confirm
    //: is up, which owns Escape, or a text field has focus, where Escape
    //: first drops out of the field. Ctrl+F goes to "Find in what was read"
    //: rather than the browser's own find, which cannot see this dialog's
    //: text any better than the page's.
    if (event.key === "Escape") {
      if (document.querySelector(".confirm-overlay")) return;
      //: **Escape closes the innermost thing first** (INBOX 717): the help,
      //: the reader popover or an open menu, and only then the window. A
      //: menu's own keys close it (`wireMenuKeyboard`); this only stands back.
      if (document.querySelector(".help-body.help-popover:not(.hidden)")) {
        event.preventDefault();
        closeHelpPopovers();
        $("ocr-help-toggle")?.focus();
        return;
      }
      const popover = overlay.querySelector("details[open]");
      if (popover) {
        event.preventDefault();
        popover.open = false;
        popover.querySelector("summary")?.focus();
        return;
      }
      if (document.querySelector(".action-menu:not(.hidden), .select-menu:not(.hidden)")) return;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") { document.activeElement.blur(); return; }
      //: **Escape cancels the rectangle before it closes the window.** Asked
      //: for by name in Phase 7.4 ("Escape cancels"), and it is also the only
      //: sane order: having outlined something by mistake, the key you reach
      //: for must undo the mistake rather than throw away the whole reading
      //: session it happened in.
      if (ocrRegionRect) {
        event.preventDefault();
        ocrClearRegionSelection();
        return;
      }
      event.preventDefault();
      closeOcrWorkspace();
      return;
    }
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "f") {
      event.preventDefault();
      $("ocr-find")?.focus();
      return;
    }
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
    //: **Never while correcting a reading** (INBOX 717): a section's text is
    //: `contenteditable`, and Left/Right there moved the caret *and* turned
    //: the page, so fixing one word threw the reading away mid-edit.
    if (document.activeElement?.isContentEditable) return;
    //: A menu or a popover in this window owns its own arrows.
    if (event.target.closest?.(".action-menu, .dock-menu-list, .select-menu")) return;
    //: Zoom keys, said in each button's title: + and - step, 0 fits.
    if (!event.ctrlKey && !event.metaKey && !event.altKey) {
      if (event.key === "+" || event.key === "=") {
        event.preventDefault();
        ocrStepZoom(1);
        return;
      }
      if (event.key === "-") {
        event.preventDefault();
        ocrStepZoom(-1);
        return;
      }
      if (event.key === "0") {
        event.preventDefault();
        ocrSetZoom(null);
        return;
      }
    }
    if (event.key === "ArrowLeft" || event.key === "PageUp") {
      event.preventDefault();
      ocrStepPage(-1);
    } else if (event.key === "ArrowRight" || event.key === "PageDown") {
      event.preventDefault();
      ocrStepPage(1);
    } else if (event.key === "Home") {
      event.preventDefault();
      if (ocrWorkspaceCurrent) ocrLoadPage(ocrWorkspaceCurrent, 0);
    } else if (event.key === "End") {
      event.preventDefault();
      if (ocrWorkspaceCurrent) ocrLoadPage(ocrWorkspaceCurrent, ocrWorkspacePages - 1);
    }
  });
  //: **Drag on the page to outline a region** (Phase 7.4). Pointer events, not
  //: mouse events: the same gesture then works with a stylus on a tablet,
  //: which is the device somebody reading a scanned page is most likely to be
  //: circling a chart on.
  //:
  //: `setPointerCapture` is what makes a drag that leaves the stage still end
  //:, without it, releasing the button over the reading pane leaves the app
  //: convinced a drag is still in progress.
  $("ocr-select")?.addEventListener("pointerdown", (event) => {
    //: Left button only, and never while a text file is showing, there is no
    //: page raster to crop from, so the offer would lead nowhere.
    if (event.button !== 0) return;
    if (ocrWorkspaceCurrent && ocrIsTextFile(ocrWorkspaceCurrent)) return;
    const start = ocrRegionPoint(event);
    if (!start) return;
    event.preventDefault();
    ocrClearRegionSelection();
    ocrRegionDrag = start;
    event.currentTarget.setPointerCapture(event.pointerId);
  });
  $("ocr-select")?.addEventListener("pointermove", (event) => {
    if (!ocrRegionDrag) return;
    const now = ocrRegionPoint(event);
    if (!now) return;
    ocrRegionRect = {
      x: Math.min(ocrRegionDrag.x, now.x),
      y: Math.min(ocrRegionDrag.y, now.y),
      w: Math.abs(now.x - ocrRegionDrag.x),
      h: Math.abs(now.y - ocrRegionDrag.y),
    };
    ocrPaintRegionRect();
  });
  $("ocr-select")?.addEventListener("pointerup", (event) => {
    if (!ocrRegionDrag) return;
    ocrRegionDrag = null;
    if (event.currentTarget.hasPointerCapture(event.pointerId)) {
      event.currentTarget.releasePointerCapture(event.pointerId);
    }
    //: A click is a drag of nearly nothing, and offering to read a 2px
    //: rectangle would make clicking the page feel broken.
    if (!ocrRegionRect || ocrRegionRect.w < OCR_REGION_MIN || ocrRegionRect.h < OCR_REGION_MIN) {
      ocrClearRegionSelection();
      return;
    }
    ocrPlaceRegionPopover();
  });
  //: A cancelled pointer (the browser taking over for a scroll gesture, the
  //: window losing focus) has to leave no half-drawn rectangle behind.
  $("ocr-select")?.addEventListener("pointercancel", () => ocrClearRegionSelection());
  //: On the document: a copy is dispatched where the focus is, not where the
  //: selection started, and a drag that began on a word may end off the page.
  document.addEventListener("copy", (event) => {
    if (!$("ocr-live-text")?.contains(window.getSelection()?.anchorNode || null)) return;
    const text = ocrLiveTextSelection();
    if (!text) return;
    event.preventDefault();
    event.clipboardData.setData("text/plain", text);
  });
  //: A press on a word that selects nothing is a press on its region, as a
  //: press on the region's box always was.
  $("ocr-live-text")?.addEventListener("click", (event) => {
    const word = event.target.closest?.(".ocr-live-word");
    if (word && window.getSelection()?.isCollapsed) ocrSelectRegion(Number(word.dataset.region));
  });
  $("ocr-region-read")?.addEventListener("click", (event) => ocrRefusedPress(event.currentTarget) || ocrRunRegion("read"));
  $("ocr-region-describe")?.addEventListener("click", (event) => ocrRefusedPress(event.currentTarget) || ocrRunRegion("describe"));
  $("ocr-region-cancel")?.addEventListener("click", () => ocrClearRegionSelection());
  $("ocr-zoom-in")?.addEventListener("click", () => ocrStepZoom(1));
  $("ocr-zoom-out")?.addEventListener("click", () => ocrStepZoom(-1));
  //: **A pinch zooms the page** (the owner, 2026-10-10: "I cant two finger
  //: trackpad zoom in or out on documents or images on the ocr workspace?").
  //: A trackpad pinch reaches the page as `wheel` events with `ctrlKey` and a
  //: few pixels each; a Ctrl+mouse notch is about 100, which is a factor of
  //: about 1.2, near one of the strip's steps. Continuous and about the
  //: pointer, so the window's own zoom never sees it.
  $("ocr-page-pane")?.addEventListener("wheel", (event) => {
    if (!event.ctrlKey) return;
    event.preventDefault();
    //: One zoom per frame (INBOX 1415), by a one-shot timer rather than a
    //: frame request (the wake-source ratchet).
    const queued = ocrWheel.pending;
    ocrWheel.pending = { deltaY: event.deltaY + (queued?.deltaY || 0), clientX: event.clientX, clientY: event.clientY };
    if (queued) return;
    setTimeout(() => {
      const event = ocrWheel.pending;
      ocrWheel.pending = null;
      const delta = Math.max(-100, Math.min(100, event.deltaY));
      ocrZoomAbout(ocrShownZoom() * Math.exp(-delta / 500), event.clientX, event.clientY);
    }, 16);
  }, { passive: false });
  //: Two fingers on a touch screen: the level follows the distance between
  //: them, about their midpoint. One finger still scrolls the page or draws
  //: a region, as before.
  const pinch = { from: 0, level: 1 };
  const spread = (touches) => Math.hypot(touches[0].clientX - touches[1].clientX, touches[0].clientY - touches[1].clientY);
  $("ocr-page-pane")?.addEventListener("touchstart", (event) => {
    if (event.touches.length !== 2) return;
    pinch.from = spread(event.touches);
    pinch.level = ocrShownZoom();
    ocrClearRegionSelection();
  }, { passive: true });
  $("ocr-page-pane")?.addEventListener("touchmove", (event) => {
    if (event.touches.length !== 2 || !pinch.from) return;
    event.preventDefault();
    const [a, b] = event.touches;
    ocrZoomAbout(pinch.level * (spread(event.touches) / pinch.from), (a.clientX + b.clientX) / 2, (a.clientY + b.clientY) / 2);
  }, { passive: false });
  $("ocr-page-pane")?.addEventListener("touchend", (event) => {
    if (event.touches.length < 2) pinch.from = 0;
  }, { passive: true });
  $("ocr-image")?.addEventListener("load", () => {
    ocrApplyZoom();
    ocrSyncZoomButtons();
    ocrFitLiveText();
  });
  onViewportResize({ write: () => !$("ocr-workspace")?.classList.contains("hidden") && ocrApplyZoom() }); // the one resize phase (prefs.js)
  $("ocr-regions")?.addEventListener("click", (event) => {
    const button = event.currentTarget;
    if (button.getAttribute("aria-disabled") === "true") {
      return toast(button.dataset.why || button.title, "info");
    }
    const on = button.getAttribute("aria-pressed") !== "true";
    button.setAttribute("aria-pressed", String(on));
    $("ocr-boxes").classList.toggle("is-hidden", !on);
    ocrSyncToolsMenu();
  });
  $("ocr-copy-all")?.addEventListener("click", (event) => {
    const text = ocrAllText();
    if (!text) return toast("There is nothing to copy yet.", "info");
    copyToClipboard(text, event.currentTarget);
  });
  //: **Delete, the half of "delete or redo" that redo did not already have.**
  //: Redo is just clicking "Read this page"/"Read this image" again: the
  //: backend replaces the stored reading rather than appending to it, but
  //: there was no way to remove a wrong reading without covering it with a
  //: better one. This removes it outright: the current PDF page's own stored
  //: reading (`PageRead`, via the new DELETE route), or a plain image's
  //: `ocr_text`/`vision_ocr_text` field, cleared through the same `analyse`
  //: endpoint the reader already uses to write it, sending `""` is the
  //: documented way to clear either field, not a new code path.
  $("ocr-describe")?.addEventListener("click", async (event) => {
    const image = ocrWorkspaceCurrent;
    if (!image) return;
    const button = event.currentTarget;
    button.disabled = true;
    $("ocr-message").textContent = ocrIsPdf(image)
      ? `Describing page ${ocrWorkspacePage + 1} with ${ocrReaders.vision_model || "the vision model"}…`
      : `Describing with ${ocrReaders.vision_model || "the vision model"}…`;
    $("ocr-message").classList.remove("hidden");
    try {
      //: **A document is described a page at a time** (Phase 7.3). Reported:
      //: "image captioning, how it is done and displayed needs to be refined
      //: for pdf documents and other similar documents. with graphs, images
      //: and diagrams in them." One caption on the file is the right shape for
      //: a photograph and describes none of a slide deck's twenty pages; the
      //: page-caption route writes `PageRead.caption` for the page on screen,
      //: with a prompt that asks about *figures* rather than "what does this
      //: image show" (ai/captioning.py's `PAGE_CAPTION_PROMPT`).
      if (ocrIsPdf(image)) {
        const base = image._isAttachment ? `/files/${image.id}` : `/media/${image.id}`;
        const described = await apiJson(
          `${base}/page-caption?page=${ocrWorkspacePage}`,
          { method: "POST" }
        );
        await ocrLoadPage(image, ocrWorkspacePage);
        //: The model can be reached, run, and still have nothing to say, 
        //: `message` carries that, and a "Description written." toast over it
        //: would be the app claiming work it did not do.
        toast(described?.caption ? `Page ${ocrWorkspacePage + 1} described.` : described?.message
          || "Nothing was written for that page.", described?.caption ? false : "info");
        return;
      }
      const updated = await libraryBackgroundRun(
        `Describing ${image.original_name || "this image"}`,
        "ph:sparkle",
        analyseMediaRow(image, "caption", { force: true })
      );
      if (updated && typeof updated.caption === "string") image.caption = updated.caption;
      renderLibraryImagesGallery();
      await ocrLoadPage(image, ocrWorkspacePage);
      toast("Description written.");
    } catch (error) {
      //: **The status line has to stop claiming work that failed.** Measured
      //: against the running app with no vision model installed: the toast said
      //: "The AI model isn't running" while the pane underneath still read
      //: "Describing page 1 with the vision model…", which is the app saying
      //: two different things about the same click. (The image path had the
      //: same gap; one `catch` now covers both.)
      $("ocr-message").textContent = error.message || "Couldn't describe that.";
      $("ocr-message").classList.remove("hidden");
      toast(error.message || voiceLine("failed", "describe that"), true);
    } finally {
      button.disabled = false;
    }
  });
  $("ocr-delete-reading")?.addEventListener("click", async (event) => {
    //: Read before the first `await`: the browser clears `currentTarget` once
    //: the click's dispatch ends, so after the confirm it was null, the
    //: handler threw, and the reading was never deleted (the owner's log,
    //: 2026-09-24: "Cannot set properties of null (setting 'disabled')").
    const button = event.currentTarget;
    const image = ocrWorkspaceCurrent;
    if (!image) return;
    const isPdf = ocrIsPdf(image);
    const what = isPdf ? `page ${ocrWorkspacePage + 1}` : "this image";
    //: No confirm: the reading goes to the bin and the toast's Undo (or
    //: Ctrl+Z) brings it back (WORLD_CLASS_PLAN 28.4 row 2).
    button.disabled = true;
    try {
      const page = ocrWorkspacePage;
      let remove;
      if (isPdf) {
        remove = () => ocrBinPage(image, page);
      } else {
        //: Same reader-to-field mapping `ocrReadImage` uses for the read
        //: itself, so delete clears the field the *current* reader would
        //: have written rather than guessing at the other one.
        //: The field the sections on screen came from, when the server said
        //: (`readings[].in_regions`, INBOX 421 e): with the reader set to the
        //: model and the sections split from a Tesseract reading, the reader
        //: alone named the wrong field and Delete removed nothing on screen.
        const shown = ocrWorkspaceReadings.find((r) => r.in_regions)?.source;
        const kind = shown
          ? (shown === "tesseract" ? "ocr" : "vision-ocr")
          : (ocrIsLocal(ocrReader()) ? "ocr" : "vision-ocr");
        remove = () => ocrBinField(image, kind);
      }
      const binnedId = await remove();
      //: The gallery tile behind this dialog now claims a reading that is
      //: gone: same repaint `ocrReadImage` triggers after writing one.
      renderLibraryImagesGallery();
      ocrOfferBinUndo(image, `Delete the reading of ${what}`, "Reading moved to the bin.", binnedId, remove);
      await ocrLoadPage(image, ocrWorkspacePage);
    } catch (error) {
      toast(error.message || voiceLine("failed", "delete that reading"), true);
    } finally {
      button.disabled = false;
    }
  });
  //: **"Clean up repeated lines"** (INBOX 423f): a stored reading with a
  //: degenerate loop in it ("Test, Test, Test, ...") stays looped forever
  //: otherwise, nothing re-reads a reading that is already on the row. Runs
  //: the server's own `cut_reading_loops` on the media item and repaints
  //: from the response, the same shape `ocrReadImage` already uses for a
  //: fresh read. No confirm dialog: unlike delete, nothing is lost, a
  //: reading with no loop simply comes back unchanged.
  $("ocr-clean-loops")?.addEventListener("click", async (event) => {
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
  //: **The document reader.** Tesseract cannot open a PDF at all
  //: (`core/ocr.py`'s OCR_SUFFIXES), and this project was told directly not to
  //: depend on it: *"I basically dont want to download tesseract and only
  //: want to use an ai vision learning and ocr model for images and scanned
  //: documents."* So the page you are looking at is rasterised server-side and
  //: handed to the local vision model, one page at a time: a reader who wants
  //: page 6 should not wait through five pages they have already checked.
  $("ocr-stop-read")?.addEventListener("click", () => {
    if (!ocrStopRead()) return;
    $("ocr-message").textContent = "Stopped. Nothing was written.";
    $("ocr-message").classList.remove("hidden");
  });

  $("ocr-read-page")?.addEventListener("click", async (event) => {
    const image = ocrWorkspaceCurrent;
    if (!image || ocrRefusedPress(event.currentTarget)) return;
    if (!ocrIsPdf(image)) return ocrReadImage(image, event.currentTarget);
    const button = event.currentTarget;
    const page = ocrWorkspacePage;
    const chosen = await ocrChooseReader();
    if (!chosen.reader) {
      $("ocr-message").textContent = chosen.said;
      $("ocr-message").classList.remove("hidden");
      toast(chosen.said, "info");
      return;
    }
    setBusy(button, true, "Reading…");
    const label = `Reading page ${page + 1} with ${ocrReaderNameFor(chosen.reader)}…`;
    $("ocr-message").textContent = label;
    $("ocr-message").classList.remove("hidden");
    //: Announced outside this window as well as in it, because the window can
    //: be closed while the model works and the read must still be findable.
    const progress = typeof toastProgress === "function" ? toastProgress(label) : null;
    const base = image._isAttachment ? `/files/${image.id}` : `/media/${image.id}`;
    try {
      const controller = new AbortController();
      const body = await trackOcrRead(
        image,
        label,
        apiJson(`${base}/ocr-page-read?page=${page}&reader=${chosen.reader}`, {
          method: "POST",
          signal: controller.signal,
        }),
        controller
      );
      const text = (body.text || "").trim();
      if (text) {
        //: Rendered like a `stored-text` reading, one region, no boxes , 
        //: because that is honestly what it is: a vision model returns the
        //: words on the page, not where they sit on it.
        ocrRenderRegions({
          regions: [
            { index: 0, kind: "text", text, confidence: 0, box: { x: 0, y: 0, w: 1, h: 1 } },
          ],
          source: "stored-text",
          message: `Read by ${shortModelName(body.model || ocrReaderNameFor(chosen.reader))}, text only, no page positions.${chosen.said ? ` ${chosen.said}` : ""}`,
          pages: ocrWorkspacePages,
          page,
        });
      } else {
        $("ocr-message").textContent = body.message || "Nothing was read on this page.";
        $("ocr-message").classList.remove("hidden");
      }
      progress?.done(text ? `Read page ${page + 1} of ${image.original_name}.` : body.message || "Nothing was read.");
    } catch (error) {
      //: A read the user stopped is not a failure and must not be reported
      //: as one: `ocrStopRead` has already written the "Stopped." line, and
      //: a red toast on top of it says the app broke when it obeyed.
      if (error?.name === "AbortError") {
        progress?.done("Reading stopped.");
        return;
      }
      $("ocr-message").textContent = error.message || "That page could not be read.";
      progress?.done(error.message || "That page could not be read.", { isError: true });
    } finally {
      setBusy(button, false);
    }
  });

  //: **Edit the reading** (INBOX 443 (3): "the result is editable and
  //: copyable"). A textarea over the sections; Save writes the one stored
  //: field the sections came from (the same choice Delete makes), and the
  //: server drops the stale rectangles, so the sections are re-split from the
  //: new text.
  $("ocr-edit-cancel")?.addEventListener("click", () => ocrCloseEdit());
  $("ocr-edit-save")?.addEventListener("click", async (event) => {
    const button = event.currentTarget;
    const image = ocrWorkspaceCurrent;
    const box = $("ocr-edit-box");
    if (!image || !box) return;
    const shown = ocrWorkspaceReadings.find((r) => r.in_regions)?.source;
    const kind = shown
      ? (shown === "tesseract" ? "ocr" : "vision-ocr")
      : (ocrIsLocal(ocrReader()) ? "ocr" : "vision-ocr");
    setBusy(button, true, "Saving…");
    try {
      const before = ocrFieldText(kind);
      const after = box.value;
      await analyseMediaRow(image, kind, { text: after, edited: true });
      renderLibraryImagesGallery();
      ocrOfferTextUndo(image, kind, "Edit the reading", !ocrWorkspaceRegions.length ? "Saved the text you typed." : "Saved your changes.", before, after, true);
      await ocrLoadPage(image, ocrWorkspacePage);
    } catch (error) {
      toast(error.message || voiceLine("failed", "save that"), true);
    } finally {
      setBusy(button, false);
    }
  });
  $("ocr-to-note")?.addEventListener("click", async () => {
    const text = ocrAllText();
    if (!text) return toast("There is nothing to save yet.", "info");
    try {
      //: The image goes with the text. A note holding a transcription with no
      //: picture of what was transcribed cannot be checked later, which is
      //: the same failure this whole workspace exists to fix.
      const name = ocrWorkspaceCurrent?.original_name || "image";
      //: **Only the path goes in the note.** Until 2026-09-24 a `_src` from
      //: the lightbox carried the session token as a query string, and
      //: writing that into a note's markdown stored the notebook's key in
      //: the notebook itself. No URL carries it now (the media cookie does
      //: the work, WORLD_CLASS_PLAN §12 S1), and the query string is still
      //: dropped, because a note should hold the address and nothing else.
      //: A PDF page has no stored url of its own, the picture is rendered on
      //: request: so the note points at the page endpoint instead, which
      //: renders the same page again whenever the note is opened.
      const raw = ocrIsPdf(ocrWorkspaceCurrent)
        ? (ocrWorkspaceCurrent._isAttachment
            ? `/files/${ocrWorkspaceCurrent.id}/pdf-page/${ocrWorkspacePage}`
            : `/media/pdf-page/${encodeURIComponent((ocrWorkspaceCurrent.url || "").split("/").pop())}/${ocrWorkspacePage}`)
        : ocrWorkspaceCurrent?.url || (ocrWorkspaceCurrent?._src || "").split("?")[0];
      const picture = raw ? `![${name}](${raw})\n\n` : "";
      const heading = ocrIsPdf(ocrWorkspaceCurrent)
        ? `# Text from ${name}, page ${ocrWorkspacePage + 1}`
        : `# Text from ${name}`;
      const body = `${heading}\n\n${picture}${text}`;
      const created = await apiJson("/entries", {
        method: "POST",
        body: JSON.stringify({ content: body, defer_filing: true }),
      });
      $("ocr-workspace").classList.add("hidden");
      announceSavedNote(created, "", { message: "Saved as a note.", undoLabel: "Saved a picture's text as a note" });
      flashEntry(created.id);
    } catch (error) {
      toast(error.message || voiceLine("failed", "save that note"), true);
    }
  });
});

//: **The five reading acts undo** (WORLD_CLASS_PLAN 28.4 row 2, rule 1):
//: saving an edit, deleting a reading, cleaning loops, a region read and a
//: fresh read (the one an engine install leads to) each go on the app's undo
//: stack with a toast whose Undo is the same entry (`offerUndo`). A text
//: change is undone by writing the text it replaced back through the same
//: route; a delete is undone from the bin it went to (`/reading-bin`).
function ocrBase(image) {
  return image._isAttachment ? `/files/${image.id}` : `/media/${image.id}`;
}

async function ocrRepaintReading(image) {
  renderLibraryImagesGallery();
  const open = !$("ocr-workspace")?.classList.contains("hidden");
  if (open && ocrWorkspaceCurrent && ocrWorkspaceCurrent.id === image.id) {
    await ocrLoadPage(ocrWorkspaceCurrent, ocrWorkspacePage);
  }
}

//: The text a reading field holds now, from the readings the workspace last
//: painted (`ocr-regions`' `readings`): "ocr" is Tesseract's, "vision-ocr"
//: the model's.
function ocrFieldText(kind) {
  const source = kind === "ocr" ? "tesseract" : "vision";
  return ocrWorkspaceReadings.find((r) => r.source === source)?.text || "";
}

//: `edited` is the redo's flag: an edit redone is still the person's
//: correction (`VisionOcrBody.edited`), and the reading it undoes to is not.
//: `model` (L517): a vision reading's reader, put back with its text by Undo
//: and Redo of a fresh read; undefined leaves the stored name alone.
function ocrTextWriter(image, kind, text, edited = false, model = undefined) {
  return async () => {
    const payload = edited ? { text, edited: true } : { text };
    if (kind === "vision-ocr" && model !== undefined) payload.model = model;
    await analyseMediaRow(image, kind, payload);
    await ocrRepaintReading(image);
  };
}

function ocrOfferTextUndo(image, kind, label, message, before, after, edited = false) {
  return offerUndo(label, message, ocrTextWriter(image, kind, before), ocrTextWriter(image, kind, after, edited));
}

//: A delete went to the bin as `binnedId`; Undo restores it from there and
//: Redo deletes it again (`remove` answers the new bin id).
function ocrOfferBinUndo(image, label, message, binnedId, remove) {
  const held = { id: binnedId };
  return offerUndo(
    label,
    message,
    async () => {
      if (held.id) await apiJson(`/reading-bin/${held.id}/restore`, { method: "POST" });
      await ocrRepaintReading(image);
    },
    async () => {
      held.id = await remove();
      await ocrRepaintReading(image);
    }
  );
}

async function ocrBinPage(image, page) {
  const body = await apiJson(`${ocrBase(image)}/page-reads/${page}`, { method: "DELETE" });
  return body?.binned_id || null;
}

async function ocrBinField(image, kind) {
  const source = kind === "ocr" ? "tesseract" : "vision";
  const body = await apiJson(`${ocrBase(image)}/readings/${source}`, { method: "DELETE" });
  return body?.binned_id || null;
}

//: "Clean up repeated lines", undoable: the two fields as they were go back
//: through the same text routes, whichever of them the clean changed.
async function ocrCleanLoops(image) {
  const before = { ocr: ocrFieldText("ocr"), "vision-ocr": ocrFieldText("vision-ocr") };
  const after = await apiJson(`${ocrBase(image)}/ocr-clean-loops`, { method: "POST" });
  const now = { ocr: (after?.ocr_text || "").trim(), "vision-ocr": (after?.vision_ocr_text || "").trim() };
  const changed = Object.keys(before).filter((kind) => before[kind].trim() !== now[kind]);
  renderLibraryImagesGallery();
  if (!changed.length) {
    toast("No repeated lines to clean up.");
  } else {
    const put = (texts) => async () => {
      for (const kind of changed) await ocrTextWriter(image, kind, texts[kind])();
    };
    offerUndo("Clean up repeated lines", "Cleaned up repeated lines.", put(before), put(now));
  }
  await ocrLoadPage(image, ocrWorkspacePage);
}

async function analyseMediaRow(image, kind, payload = {}) {
  if (image._isAttachment) {
    return apiJson(`/files/${image.id}/analyse`, {
      method: "POST",
      body: JSON.stringify({ kind: kind === "vision-ocr" ? "vision" : kind, ...payload }),
    });
  }
  return apiJson(`/media/${image.id}/${kind}`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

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
