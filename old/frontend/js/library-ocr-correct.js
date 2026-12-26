// **A correction keeps itself.** Typing in a section of the reading saves it a
// moment after the last key, at once when the page is turned, the workspace is
// closed or the window hidden, and says so in the line over the text. Until
// 2026-12 the words typed there lived on the screen only: closing the
// workspace threw them away without a word.
(() => {
  const PAUSE_MS = 900;

  //: `pending` is one page's worth of changes: section number -> what it was
  //: when it was last saved and what it is now. `chain` keeps saves in order.
  //: `fresh` is what was typed since the page on screen was asked for: saved or
  //: not, an answer on its way may not have it.
  const state = { fresh: new Map(), pending: null, timer: 0, chain: Promise.resolve(), failed: false, action: null, actionKey: "" };

  const sayState = (words, failed = false) => {
    const line = $("ocr-saved");
    if (!line) return;
    line.textContent = words;
    line.classList.toggle("is-error", failed);
    $("ocr-save-retry").classList.toggle("hidden", !failed);
  };

  function sendCorrection(image, page, payload) {
    return apiJson(`${ocrBase(image)}/ocr-correction`, { method: "PUT", body: JSON.stringify({ page, ...payload }), silent: true });
  }

  const sectionsOf = (edits, side) => ({ sections: [...edits].map(([index, edit]) => ({ index, text: edit[side] })) });

  const isOnStage = (image, page) => !$("ocr-workspace").classList.contains("hidden")
    && ocrWorkspaceCurrent && ocrRailKey(ocrWorkspaceCurrent) === ocrRailKey(image) && ocrWorkspacePage === page;

  //: The Library's own copy of the reading, so its cards and its search say
  //: what the workspace now says; the gallery is redrawn on the way out.
  function keepOnRow(image, out) {
    if (ocrIsPdf(image)) return;
    const vision = out.source === "edited-vision" || (out.source === "reading" && Boolean(image.vision_ocr_text));
    image[vision ? "vision_ocr_text" : "ocr_text"] = out.regions.map((region) => region.text).filter(Boolean).join("\n\n");
    ocrUi.galleryStale = true;
  }

  //: What the server made of it (whose words each section now holds), without
  //: a redraw: the caret is in one of these sections.
  function adopt(image, page, out) {
    keepOnRow(image, out);
    if (!isOnStage(image, page)) return;
    const saved = new Map(out.regions.map((region) => [region.index, region]));
    for (const region of ocrPageRegions()) {
      const now = saved.get(region.at ?? region.index);
      if (!now || (region.original ?? null) === (now.original ?? null)) continue;
      region.original = now.original;
      ocrSyncSection(region);
    }
    ocrUi.reading.body.source = out.source;
    ocrPaintSource();
    ocrSyncChecks();
    ocrSyncToolsMenu();
  }

  function pushEditsUndo(label, image, page, edits) {
    return pushUndo(label, async () => {
      keepOnRow(image, await sendCorrection(image, page, sectionsOf(edits, "before")));
      await ocrRepaintReading(image);
    }, async () => {
      keepOnRow(image, await sendCorrection(image, page, sectionsOf(edits, "after")));
      await ocrRepaintReading(image);
    });
  }

  //: One step on the undo stack for one stretch of typing in one section, not
  //: one for every pause in it.
  function rememberUndo({ image, page, edits }) {
    const key = `${ocrRailKey(image)}:${page}:${[...edits.keys()].join()}`;
    if (state.action && state.actionKey === key && undoStack.at(-1) === state.action) {
      for (const [index, edit] of edits) state.action.edits.get(index).after = edit.after;
      return;
    }
    const kept = new Map([...edits].map(([index, edit]) => [index, { ...edit }]));
    state.actionKey = key;
    state.action = pushEditsUndo("Correct a reading", image, page, kept);
    state.action.edits = kept;
  }

  async function saveCorrection(job) {
    sayState("Saving…");
    try {
      const out = await sendCorrection(job.image, job.page, sectionsOf(job.edits, "after"));
      state.failed = false;
      toast.over("ocr-corrections");
      sayState(state.pending ? "Saving…" : "Saved");
      rememberUndo(job);
      adopt(job.image, job.page, out);
    } catch (error) {
      //: Read again since, by another window: the numbers no longer mean these
      //: sections, so trying again could only write to the wrong ones.
      if (error.status === 409) {
        sayState("");
        ocrSay(`${error.message} What you typed is still here to copy.`, "error");
        return;
      }
      putBack(job);
      state.failed = true;
      sayState(navigator.onLine ? "Not saved" : "Not saved: you're offline", true);
    }
  }

  //: What could not be saved waits with anything typed since; the older
  //: "before" is the one Undo needs.
  function putBack(job) {
    if (!state.pending) {
      state.pending = job;
      return;
    }
    if (state.pending.image !== job.image || state.pending.page !== job.page) return;
    for (const [index, edit] of job.edits) {
      const newer = state.pending.edits.get(index);
      state.pending.edits.set(index, newer ? { before: edit.before, after: newer.after } : edit);
    }
  }

  //: Saves what is waiting now, and answers when nothing is on its way: a page
  //: asked for again must not come back with the words before the correction.
  function flush() {
    clearTimeout(state.timer);
    const job = state.pending;
    if (job) {
      state.pending = null;
      state.chain = state.chain.then(() => saveCorrection(job));
    }
    return state.chain;
  }

  //: The same, with the whole-page box: text typed there and not yet saved is
  //: saved too when the page under it is about to change.
  function ocrFlushCorrections() {
    if (!ocrEditIsOpen()) return flush();
    return ocrSaveWhole($("ocr-edit-box").value).catch((error) => toast(error.message || voiceLine("failed", "save that"), true));
  }

  //: A page has just been drawn: what each section holds now is what the next
  //: change is measured from, and what was typed while it was on its way goes
  //: back over the words the server sent.
  function ocrReadyEdits(regions) {
    for (const region of regions) {
      const typed = state.fresh.get(region.at ?? region.index);
      if (typed !== undefined && typed !== region.text) {
        region.original ??= region.text;
        region.text = typed;
      }
      region.kept = region.text;
    }
    if (!state.pending && !state.fresh.size) sayState("");
  }

  function ocrNoteEdit(region) {
    const image = ocrWorkspaceCurrent;
    const page = ocrWorkspacePage;
    if (!state.pending || state.pending.image !== image || state.pending.page !== page) {
      if (state.pending) flush();
      state.pending = { image, page, edits: new Map() };
    }
    const index = region.at ?? region.index;
    const { edits } = state.pending;
    edits.set(index, { before: edits.get(index)?.before ?? region.kept, after: region.text });
    region.kept = region.text;
    state.fresh.set(index, region.text);
    sayState("Saving…");
    clearTimeout(state.timer);
    state.timer = setTimeout(flush, PAUSE_MS);
  }

  async function rewrite(regions, label) {
    const image = ocrWorkspaceCurrent;
    const page = ocrWorkspacePage;
    await flush();
    const edits = new Map(regions.map((region) => [region.at ?? region.index, { before: region.text, after: region.original }]));
    try {
      const out = await sendCorrection(image, page, sectionsOf(edits, "after"));
      keepOnRow(image, out);
      pushEditsUndo(label, image, page, edits);
      await ocrRepaintReading(image);
      sayState("Saved");
    } catch (error) {
      toast(error.message || voiceLine("failed", "put that back"), true);
    }
  }

  const ocrRevertSection = (region) => rewrite([region], "Put back what the reader wrote");
  const ocrRevertPage = () => rewrite(ocrPageRegions().filter((region) => region.original != null), "Undo the corrections on a page");

  //: The page exactly as it is now, boxes and all: what Undo sends back after
  //: something replaced it whole.
  function ocrPageAsItWas() {
    const { body, has } = ocrUi.reading;
    if (!has || !body) return null;
    return structuredClone({
      width: body.width || 0, height: body.height || 0, source: body.source, original: body.original || "", message: "",
      regions: ocrPageRegions().map((region) => ({ ...region, index: region.at ?? region.index, whole: undefined, page: undefined })),
    });
  }

  function ocrPushPageUndo(label, image, page, was, redo) {
    pushUndo(label, async () => {
      keepOnRow(image, await sendCorrection(image, page, was ? { was } : { text: "" }));
      await ocrRepaintReading(image);
    }, redo);
  }

  //: The whole page from the edit box. The same number of sections is the same
  //: sections corrected, so they keep their places on the picture; anything
  //: else replaces the page's text, and its places with it.
  async function ocrSaveWhole(text) {
    const image = ocrWorkspaceCurrent;
    const page = ocrWorkspacePage;
    await flush();
    const mine = ocrPageRegions();
    const was = ocrPageAsItWas();
    const parts = text.split(/\n[ \t]*\n/).map((part) => part.trim()).filter(Boolean);
    const payload = mine.length && parts.length === mine.length
      ? { sections: mine.map((region, i) => ({ index: region.at ?? region.index, text: parts[i] })).filter((s, i) => s.text !== mine[i].text) }
      : { text };
    if (payload.sections && !payload.sections.length) return ocrCloseEdit();
    const box = $("ocr-edit-box");
    box.dataset.was = box.value;
    try {
      keepOnRow(image, await sendCorrection(image, page, payload));
    } catch (error) {
      box.dataset.was = "\u0000";
      throw error;
    }
    ocrPushPageUndo(was ? "Edit a reading" : "Type a page's text", image, page, was, async () => {
      keepOnRow(image, await sendCorrection(image, page, payload));
      await ocrRepaintReading(image);
    });
    ocrCloseEdit();
    await ocrRepaintReading(image);
    sayState("Saved");
    return undefined;
  }

  //: The page is about to be asked for: everything typed so far is saved first,
  //: so the answer has it, and only what is typed from here on is held.
  async function ocrSettleCorrections() {
    await ocrFlushCorrections();
    if (!state.pending) state.fresh.clear();
  }

  //: Text in the whole-page box that is not saved yet.
  function ocrEditIsOpen() {
    const box = $("ocr-edit-box");
    return Boolean(box) && !$("ocr-edit-panel").classList.contains("hidden") && box.value !== box.dataset.was;
  }

  //: On the way out: what is typed is saved, and what could not be is said
  //: where it can still be answered.
  function ocrLeaveCorrections(image) {
    ocrFlushCorrections().then(() => {
      if (!state.failed || !state.pending) return;
      toastAction(`Your corrections to ${image ? pictureName(image) : "this reading"} are not saved.`, "Try again", () => ocrLeaveCorrections(image), { sticky: true, about: "ocr-corrections" });
    });
    if (!ocrUi.galleryStale) return;
    ocrUi.galleryStale = false;
    renderLibraryImagesGallery();
  }

  function ocrWireCorrect() {
    $("ocr-region-list").addEventListener("focusout", (event) => {
      if (state.pending && !event.relatedTarget?.closest?.("#ocr-region-list")) flush();
    });
    $("ocr-save-retry").addEventListener("click", flush);
    document.addEventListener("server-back", () => state.failed && flush());
    window.addEventListener("online", () => state.failed && flush()); // the banner's own check may never have noticed
    document.addEventListener("visibilitychange", () => document.hidden && flush());
  }

  Object.assign(window, { ocrEditIsOpen, ocrFlushCorrections, ocrLeaveCorrections, ocrNoteEdit, ocrPageAsItWas, ocrPushPageUndo, ocrReadyEdits, ocrRevertPage, ocrRevertSection, ocrSaveWhole, ocrSettleCorrections, ocrWireCorrect });
})();
