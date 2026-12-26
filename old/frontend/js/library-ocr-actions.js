// **What can be done with a page**, in the OCR workspace: read it, describe it,
// copy it, ask about it, keep it, take the reading away.
//
// Written once as plain functions and offered from one place each: the actions
// of every visit are buttons in the tool row, in the order of the work, and
// everything else is a row of its one kebab. There were two bars and two
// kebabs, with hidden buttons that only the second kebab pressed.
(() => {
  const pageOnStage = () => ({ image: ocrWorkspaceCurrent, page: ocrWorkspacePage });
  const isShowing = (image) => !$("ocr-workspace").classList.contains("hidden")
    && Boolean(ocrWorkspaceCurrent) && ocrRailKey(ocrWorkspaceCurrent) === ocrRailKey(image);
  const nameOf = (image) => (image ? pictureName(image) : "this image");

  // --- where the actions stand --------------------------------------------------

  //: **The next step is the filled one, and it stands last.** Before a page is
  //: read that is Read, with nothing to copy or save beside it; after, it is
  //: Save, and Read steps back to its reader. On a phone the same four are the
  //: thumb bar, with their words. Buttons are moved, never drawn twice, and
  //: only when the order is not already right.
  function ocrArrangeActions() {
    const dock = document.querySelector("#ocr-dock > .dock-actions");
    const bar = $("ocr-phone-bar");
    if (!dock) return;
    const read = Boolean(ocrUi.reading.canUse);
    const work = read
      ? ["ocr-read-split", "ocr-copy-all", "ocr-to-chat", "ocr-save-split"]
      : ["ocr-copy-all", "ocr-to-chat", "ocr-save-split", "ocr-read-split"];
    const tools = ["ocr-help-toggle", "ocr-tools-more"];
    const first = work.slice(0, 3);
    const inDock = bar ? ["ocr-reader-menu", ...tools] : ["ocr-reader-menu", ...first, ...tools, work[3]];
    const focused = document.activeElement;
    for (const [host, ids] of [[dock, inDock], [bar, bar ? work : []]]) {
      if (!host || ids.every((id, i) => host.children[i]?.id === id)) continue;
      host.append(...ids.map((id) => $(id)));
    }
    if (focused !== document.activeElement && focused?.isConnected) focused.focus({ preventScroll: true });
  }

  //: `read`: the page on screen has its text, so keeping it is the next step.
  //: `any`: some page of the document has, so there is something to use. A
  //: split button is one control, so its caret takes its button's fill.
  function ocrStageRead(read, any = read) {
    ocrUi.reading.canUse = read;
    stagePrimary("ocr-read-page", "ocr-to-note", read);
    for (const id of ["ocr-copy-all", "ocr-to-chat", "ocr-save-split"]) $(id)?.classList.toggle("hidden", !any);
    syncSaveMenu();
    document.querySelector("#ocr-read-menu-slot .split-button-caret")?.classList.toggle("ghost", read);
    document.querySelector("#ocr-save-menu-slot .split-button-caret")?.classList.toggle("ghost", !read);
    ocrArrangeActions();
    ocrScheduleFitDock();
  }

  //: A caret beside a split button's press: the kebab recipe, dressed as the
  //: button's other half.
  function ocrSplitCaret(slot, items, { id, label, title, ghost }) {
    const hadFocus = slot.contains(document.activeElement);
    const wrap = kebabMenu(items, label);
    const opener = wrap.querySelector(":scope > button");
    opener.id = id;
    opener.classList.remove("icon-only");
    opener.classList.toggle("ghost", ghost);
    opener.classList.add("split-button-caret");
    setLabel(opener, "ph:caret-down");
    opener.title = title;
    opener.setAttribute("aria-label", label);
    slot.replaceChildren(wrap);
    if (hadFocus) opener.focus();
  }

  function syncSaveMenu() {
    const slot = $("ocr-save-menu-slot");
    if (!slot || slot.firstChild) return;
    ocrSplitCaret(slot, [
      { label: "ph:note Save as a new note", title: "With the picture and a link to the file", run: ocrSaveNote },
      { label: "ph:file-text Save as a document", title: "For a long text you will write on", run: ocrSaveDocument },
      { label: "ph:note Add to an existing note", title: "Add the text to a note you already have", run: ocrAppendToNote },
    ], { id: "ocr-save-menu", label: "More ways to save", title: "Save somewhere else", ghost: false });
  }

  // --- the one kebab --------------------------------------------------------------

  function readingRows(image) {
    const { body, has } = ocrUi.reading;
    const isText = !image || ocrIsTextFile(image);
    if (isText) return [];
    const pdf = ocrIsPdf(image);
    const mine = has && ocrPageRegions().some((region) => (region.text || "").trim());
    const rows = [
      {
        label: "ph:selection Read one part of the page", title: "Outline a part of the picture",
        description: "Draw a rectangle on the picture, then read or describe just that part", group: "read",
        run: () => ocrMarkRegion(true),
      },
      {
        label: `ph:sparkle ${pdf ? "Describe this page" : "Describe this image"}`,
        title: pdf ? "Describe its figures and charts" : "Describe it with the vision model", group: "read",
        run: ocrDescribe,
      },
      mine
        ? { label: "ph:pencil-simple Edit all the text", title: "The whole page as one text", group: "text", run: () => ocrOpenEdit() }
        : { label: "ph:keyboard Type or paste the text", title: "Write the page's text by hand", group: "text", run: () => ocrOpenEdit(true) },
    ];
    if (has && !pdf) rows.push({ label: "ph:broom Clean up repeated lines", title: "Take out lines read twice by mistake", group: "text", run: ocrCleanUp });
    if (mine && body?.source === "tesseract" && ocrPageRegions().some((region) => region.original != null)) {
      rows.push({ label: "ph:arrow-counter-clockwise Undo my corrections", title: "Put back what the reader wrote", group: "text", run: ocrRevertPage });
    }
    return rows;
  }

  //: Whatever the row had no room for.
  function foldedRows() {
    const isFolded = (id) => $(id)?.classList.contains("is-folded") && !$(id).classList.contains("hidden");
    const rows = [];
    if (isFolded("ocr-regions")) {
      const regions = $("ocr-regions");
      const on = regions.getAttribute("aria-pressed") === "true";
      rows.push({
        label: on ? "ph:bounding-box Hide the regions" : "ph:bounding-box Show the regions", title: regions.title,
        disabled: regions.getAttribute("aria-disabled") === "true", group: "view", run: () => regions.click(),
      });
    }
    if (isFolded("ocr-zoom")) {
      const fit = $("ocr-zoom-fit");
      rows.push(
        { label: "ph:plus Zoom in", title: "Zoom in (+)", group: "view", run: () => ocrStepZoom(1) },
        { label: "ph:minus Zoom out", title: "Zoom out (-)", group: "view", run: () => ocrStepZoom(-1) },
        { label: `ph:${fit.getAttribute("aria-label") === "Fit the width" ? "arrows-horizontal" : "arrows-in"} ${fit.getAttribute("aria-label")}`, title: fit.title, group: "view", run: ocrToggleFit }
      );
    }
    if (isFolded("ocr-view")) {
      const scrolling = $("ocr-view").querySelector('[data-ocr-view="scroll"]')?.getAttribute("aria-pressed") === "true";
      const go = (mode) => () => ocrSetViewMode(mode, ocrWorkspaceCurrent, { asked: true });
      rows.push(scrolling
        ? { label: "ph:file One page at a time", group: "view", run: go("page") }
        : { label: "ph:scroll Scroll through every page", group: "view", run: go("scroll") });
    }
    return rows;
  }

  //: **The dock's ⋯** (kebabMenu). Rebuilt only when what it would hold
  //: changes, so an open menu or a focused opener is not thrown away by a zoom
  //: step; when it is rebuilt with the focus on it, the focus moves over.
  function ocrSyncToolsMenu() {
    const slot = $("ocr-tools-more");
    if (!slot) return;
    const image = ocrWorkspaceCurrent;
    const items = [
      ...readingRows(image),
      ...foldedRows(),
      {
        label: "ph:gear Manage readers in Settings", title: "Manage readers and models",
        description: "Install or remove a reader, add a reading language, and choose the reading models, in Settings", group: "manage",
        run: ocrOpenReaderSettings,
      },
    ];
    if (ocrUi.reading.has && !ocrIsTextFile(image) && ocrPageRegions().length) {
      items.push({ label: "ph:trash Delete this reading", title: "Move this reading to the bin", danger: true, group: "delete", run: ocrDeleteReading });
    }
    const key = items.map((item) => `${item.label}|${item.disabled ? 1 : 0}`).join("/");
    if (key === ocrUi.toolsMenuKey && slot.firstChild) return;
    ocrUi.toolsMenuKey = key;
    const hadFocus = slot.contains(document.activeElement);
    slot.replaceChildren(kebabMenu(items, "More for this page"));
    if (hadFocus) slot.querySelector(":scope > .menu-wrap > button")?.focus();
  }

  // --- reading --------------------------------------------------------------------

  //: What a read says when the app cannot be reached: the page's own words, not
  //: the banner's "Retrying…", which is about the connection and not this read.
  const readFailed = (error, what) => (serverUnreachable
    ? `Tessellate could not be reached, so ${what} was not read.`
    : error.message || `${what[0].toUpperCase()}${what.slice(1)} could not be read.`);

  //: How a read ends is said where the person is: in the pane while this file
  //: is open in it, in a toast with the way back when it is not.
  function said(image, words, { failed = false, retry = null, keep = false } = {}) {
    if (isShowing(image)) {
      const line = [words, failed ? "error" : "", failed && retry ? ["ph:arrow-clockwise Try again", "Try that again", retry] : null];
      //: A read that has just settled draws its page again: said there too.
      if (keep) ocrUi.readNote = line;
      ocrSay(...line);
      return;
    }
    if (failed) toast(words, true, { action: ["Open the page", () => openOcrWorkspace(image, [], ocrUi.lastOpened?.page || 0)] });
    else toastAction(words, "Open it", () => openOcrWorkspace(image, [], ocrUi.lastOpened?.page || 0));
  }

  //: A button that goes busy loses the focus to the page: this puts it back.
  function holdFocus(button) {
    const had = document.activeElement === button;
    return () => had && document.activeElement === document.body && button.focus({ preventScroll: true });
  }

  //: Said on the page itself, with the way back: a read replaced words someone had put right.
  function sayReplaced(words) {
    ocrUi.readNote = [words, "", ["ph:arrow-u-up-left Undo", "Put the earlier text back", () => performUndoNow()]];
  }

  //: Every read goes through here: which reader can run, the line that says it
  //: is running, Stop, and how it ended. `ask(reader, signal)` is the request;
  //: the page is drawn again by `trackOcrRead` when it settles.
  async function runRead(image, what, ask, retry) {
    const button = $("ocr-read-page");
    const chosen = await ocrChooseReader();
    if (!chosen.reader) {
      ocrSay(chosen.said, "warn");
      return null;
    }
    await ocrFlushCorrections();
    const who = ocrReaderNameFor(chosen.reader);
    const label = `Reading ${what} with ${who}…`;
    ocrSay(label, "busy");
    const refocus = holdFocus(button);
    const corrected = ocrPageRegions().some((region) => region.original != null);
    $("ocr-empty").classList.add("hidden"); // it would say "nothing read yet" under that line
    setBusy(button, true);
    const controller = new AbortController();
    try {
      const answer = await trackOcrRead(image, label, ask(chosen.reader, controller.signal), controller);
      if (chosen.said) toast(chosen.said, "info");
      return { answer, who, reader: chosen.reader, corrected };
    } catch (error) {
      if (error?.name === "AbortError") said(image, ocrUi.reading.has ? "Stopped. The reading from before is kept." : "Stopped before anything was read.", { keep: true });
      else said(image, readFailed(error, what), { failed: true, retry, keep: true });
      return null;
    } finally {
      setBusy(button, false);
      refocus();
      //: The Library's rows say what has been read, a stopped read's pages too: now, or on the way out.
      if (isShowing(image)) ocrUi.galleryStale = true;
      else renderLibraryImagesGallery();
    }
  }

  async function ocrReadImage(image) {
    const before = { ocr: ocrFieldText("ocr"), "vision-ocr": ocrFieldText("vision-ocr") };
    const beforeModel = image.vision_ocr_model || "";
    const was = ocrPageAsItWas();
    const done = await runRead(image, nameOf(image), (reader, signal) =>
      analyseMediaRow(image, ocrIsLocal(reader) ? "ocr" : "vision-ocr", { force: true, ...(ocrIsLocal(reader) ? { engine: reader } : {}) }, signal),
    () => ocrReadImage(image));
    if (!done) return;
    const kind = ocrIsLocal(done.reader) ? "ocr" : "vision-ocr";
    const row = done.answer;
    const after = ((kind === "ocr" ? row?.ocr_text : row?.vision_ocr_text) || "").trim();
    //: `before` is what the page last loaded with: a correction made since is only in `was` (it had no way back).
    if (done.corrected || after !== before[kind].trim()) {
      //: The reading that was there had boxes or corrections of its own, which
      //: its text alone does not bring back.
      const label = `Read with ${done.who}`;
      const redo = ocrTextWriter(image, kind, after, false, row?.vision_ocr_model || "");
      if (was && (done.corrected || (was.source !== "reading" && kind === "ocr"))) ocrPushPageUndo(label, image, 0, was, redo);
      else pushUndo(label, ocrTextWriter(image, kind, before[kind], false, beforeModel), redo);
    }
    if (!isShowing(image)) said(image, after ? `Read ${nameOf(image)} with ${done.who}.` : `No text was found in ${nameOf(image)}.`);
    else if (done.corrected) sayReplaced(`Read again with ${done.who}. Your corrections were replaced.`);
  }

  async function readPdfPage(image, page) {
    const url = (reader) => `${ocrBase(image)}/ocr-page-read?page=${page}&reader=${reader}`;
    const done = await runRead(image, `page ${page + 1}`, (reader, signal) => apiJson(url(reader), { method: "POST", signal }),
      () => readPdfPage(image, page));
    if (!done) return;
    const body = done.answer;
    const found = Boolean((body.text || "").trim());
    //: The reading this one replaced went to the bin; Undo puts it back.
    if (found && body.binned_id) {
      const held = { id: body.binned_id };
      pushUndo(`Read page ${page + 1} again`, async () => {
        await apiJson(`/reading-bin/${held.id}/restore`, { method: "POST" });
        await ocrRepaintReading(image);
      }, async () => {
        held.id = (await apiJson(url(done.reader), { method: "POST" })).binned_id;
        await ocrRepaintReading(image);
      });
    }
    if (!isShowing(image)) said(image, found ? `Read page ${page + 1} of ${nameOf(image)}.` : body.message || "Nothing was read.");
    else if (!found && body.message) ocrUi.readNote = [body.message];
    else if (done.corrected && body.binned_id) sayReplaced(`Read again with ${done.who}. Your corrections to this page were replaced.`);
  }

  function ocrReadPage(event) {
    const { image, page } = pageOnStage();
    if (!image || ocrRefusedPress(event.currentTarget)) return undefined;
    return ocrIsPdf(image) ? readPdfPage(image, page) : ocrReadImage(image);
  }

  //: Called from Read's menu (every page, or the range `ocrAskRange` asked for).
  async function ocrReadRange(spec) {
    const { image } = pageOnStage();
    if (!image) return;
    const pages = String(spec || "all").trim() || "all";
    const url = (reader) => `${ocrBase(image)}/ocr-range-read?pages=${encodeURIComponent(pages)}&reader=${reader}`;
    const done = await runRead(image, pages === "all" ? "every page" : `pages ${pages}`, (reader, signal) =>
      apiJson(url(reader), { method: "POST", signal }),
    () => ocrReadRange(pages));
    if (!done) return;
    //: Pages read before went to the bin as these were stored, a page someone
    //: corrected among them: one Undo puts them all back.
    const heldIn = (answer) => (answer.pages || []).map((page) => page.binned_id).filter(Boolean);
    let held = heldIn(done.answer);
    if (held.length) {
      pushUndo(`Read ${nounCount(held.length, "page")} again`, async () => {
        for (const id of held) await apiJson(`/reading-bin/${id}/restore`, { method: "POST" });
        await ocrRepaintReading(image);
      }, async () => {
        held = heldIn(await apiJson(url(done.reader), { method: "POST" }));
        await ocrRepaintReading(image);
      });
    }
    const count = (done.answer.pages || []).filter((page) => (page.text || "").trim()).length;
    const words = count ? `Read ${nounCount(count, "page")} of ${nameOf(image)}.` : done.answer.message || "Nothing was read on those pages.";
    if (!isShowing(image)) said(image, words);
    else if (held.length) sayReplaced(`${words} ${held.length === 1 ? "The page" : `The ${held.length}`} read before ${held.length === 1 ? "was" : "were"} replaced.`);
    else ocrUi.readNote = [words];
  }

  //: Stop in the Activity panel ends a long read between two pages, but its
  //: request answers only then: the pages already stored are shown now.
  window.addEventListener("activity-stopped", (event) => {
    const { image, page } = pageOnStage();
    if (event.detail?.kind === "ocr-range" && ocrReadInFlight(image)) ocrLoadPage(image, page);
  });

  async function ocrDescribe() {
    const { image, page } = pageOnStage();
    if (!image) return;
    const pdf = ocrIsPdf(image);
    const what = pdf ? `page ${page + 1}` : nameOf(image);
    ocrSay(`Describing ${what} with ${shortModelName(ocrReaders.vision_model) || "the vision model"}…`, "busy");
    try {
      //: A document is described a page at a time, with a prompt about its
      //: figures; a picture has one description, on its own row.
      const ask = pdf
        ? apiJson(`${ocrBase(image)}/page-caption?page=${page}`, { method: "POST" })
        : analyseMediaRow(image, "caption", { force: true });
      const answer = await libraryBackgroundRun(`Describing ${what}`, "ph:sparkle", ask);
      if (!pdf && typeof answer?.caption === "string") image.caption = answer.caption;
      renderLibraryImagesGallery();
      if (isShowing(image)) await ocrLoadPage(image, ocrWorkspacePage);
      if (answer?.caption) said(image, isShowing(image) ? "" : `Described ${what}.`);
      else said(image, answer?.message || "The model had nothing to say about that.");
    } catch (error) {
      said(image, error.message || "That could not be described.", { failed: true, retry: ocrDescribe });
    }
  }

  // --- taking a reading away ------------------------------------------------------

  async function binWithUndo(image, page, label, message, remove, button) {
    if (button) button.disabled = true;
    try {
      await ocrFlushCorrections();
      const binnedId = await remove();
      renderLibraryImagesGallery();
      ocrOfferBinUndo(image, label, message, binnedId, remove, page);
      await ocrLoadPage(image, ocrWorkspacePage);
    } catch (error) {
      if (button) button.disabled = false;
      toast(error.message || voiceLine("failed", "delete that reading"), true);
    }
  }

  const ocrDeletePage = (page, button) => {
    const { image } = pageOnStage();
    return binWithUndo(image, page, `Delete the reading of page ${page + 1}`, `Reading of page ${page + 1} moved to the bin.`, () => ocrBinPage(image, page), button);
  };

  //: No confirm: it goes to the bin, and Undo brings it back.
  function ocrDeleteReading() {
    const { image, page } = pageOnStage();
    if (ocrIsPdf(image)) return ocrDeletePage(page);
    //: The field the sections on screen came from; the chosen reader may be
    //: another one, whose reading is not what is being looked at.
    const shown = ocrWorkspaceReadings.find((r) => r.in_regions)?.source;
    const local = shown ? shown === "tesseract" : ocrIsLocal(ocrReader());
    return binWithUndo(image, 0, "Delete the reading of this image", "Reading moved to the bin.", () => ocrBinField(image, local ? "ocr" : "vision-ocr"));
  }

  async function ocrCleanUp() {
    try {
      await ocrFlushCorrections();
      await ocrCleanLoops(ocrWorkspaceCurrent);
    } catch (error) {
      toast(error.message || voiceLine("failed", "clean up that reading"), true);
    }
  }

  // --- using the text -------------------------------------------------------------

  //: **The reading rides with the next message as the composer's chip** (INBOX
  //: 717): writing the page into the chat box closed this window over a box
  //: full of someone else's words. `kind: "reading"` names it by file and page.
  async function ocrAskChat() {
    const text = ocrAllText();
    if (!text) return toast("There is nothing to ask about yet. Read the page first.", "info");
    const { image, page } = pageOnStage();
    const where = ocrIsPdf(image) ? `${nameOf(image)}, page ${page + 1}` : nameOf(image);
    if (!(await mayAskAbout((image.url || image._src || "").split("?")[0]))) return;
    closeOcrWorkspace();
    const agentOn = await attachSelectionContext({
      quiet: true, kind: "reading", title: where, text: text.length > 8000 ? `${text.slice(0, 8000)}…` : text,
      line: 0, column: 0, start: 0, end: 0, before: "", after: "", surfaceId: "",
    });
    return toast(`The text of ${where} is attached to your next chat message${agentOn ? ", and Agent mode is on" : ""}. Type your question.`);
  }

  //: The pages on screen that have words, each with its number.
  function pagesRead(image) {
    const pages = new Map();
    for (const region of ocrWorkspaceRegions) {
      const text = (region.text || "").trim();
      if (!text) continue;
      const page = ocrRegionPage(region, ocrUi.reading.body);
      pages.set(page, [...(pages.get(page) || []), region.kind === "heading" ? `### ${text.replace(/\s*\n\s*/g, " ")}` : text]);
    }
    return ocrIsPdf(image) ? pages : new Map([[0, [...pages.values()].flat()]]);
  }

  //: What is kept: the text, the picture it came from (a transcription with
  //: no picture of what was transcribed cannot be checked later) and a link
  //: back to the file. Only the path of the picture, never its query string;
  //: a PDF page is drawn on request, so its address is the page's.
  function keepable() {
    const { image } = pageOnStage();
    const name = nameOf(image);
    const pdf = ocrIsPdf(image);
    const pages = [...pagesRead(image)];
    const single = pages.length === 1;
    const at = pages[0]?.[0] || 0;
    const picture = !pdf ? (image.url || image._src || "").split("?")[0]
      : image._isAttachment ? `/files/${image.id}/pdf-page/${at}` : `/media/pdf-page/${encodeURIComponent((image.url || "").split("/").pop())}/${at}`;
    const address = image.id ? routeHashFor(image._isAttachment ? "file" : "image", image.id) : "";
    const where = pdf && single ? `${name}, page ${at + 1}` : name;
    const title = `Text from ${where}`;
    //: The page is in the link's words: they are what `openUpload` opens it at.
    const label = where.replace(/[[\]]/g, "");
    const parts = [];
    if (address) parts.push(`From [${label}](${address})`);
    if (single && picture && !ocrIsTextFile(image)) parts.push(`![${label}](${picture})`);
    for (const [page, texts] of pages) parts.push(...(single ? [] : [`## Page ${page + 1}`]), ...texts);
    return { title, content: parts.join("\n\n"), from_file: picture };
  }

  async function keep(run) {
    if (!ocrAllText()) return toast("There is nothing to save yet.", "info");
    const main = $("ocr-to-note");
    const refocus = holdFocus(main);
    setBusy(main, true, "Saving…");
    try {
      await ocrFlushCorrections();
      await run(keepable());
    } catch (error) {
      ocrSay(error.status ? `Not saved. ${error.message}` : "Not saved: Tessellate can't be reached. Save again once it is back.", "error");
    } finally {
      setBusy(main, false);
      refocus();
    }
    return undefined;
  }

  //: **Saved is said for as long as it is true**: once the toast had gone
  //: nothing told a page already kept from one that was not, and a second press
  //: made a second note. `kept` is the text that was saved; any change to it,
  //: or undoing the save, takes the line away.
  let kept = null;

  async function keptAs(what, pushed, open) {
    const now = { text: ocrAllText(), key: ocrRailKey(ocrWorkspaceCurrent), what, open };
    kept = now;
    ocrSyncKept();
    const action = await pushed; // a promise while the undo kit is still to load
    const { undo, redo } = action;
    const says = (run, value) => async () => (await run(), (kept = value), ocrSyncKept());
    Object.assign(action, { undo: says(undo, null), redo: says(redo, now) });
  }

  const isKept = () => Boolean(kept) && kept.key === ocrRailKey(ocrWorkspaceCurrent) && kept.text === ocrAllText();

  //: A second press on text already saved opens the way to it, not a second copy.
  const once = (what, save) => () => (isKept() && kept.what === what ? toastAction(`Already saved as a ${what}.`, "Open it", kept.open) : save());

  function ocrSyncKept() {
    const shown = isKept();
    const button = $("ocr-kept");
    button.classList.toggle("hidden", !shown);
    if (!shown) return;
    setLabel(button, `ph:check Saved as a ${kept.what}`);
    button.title = `Open the ${kept.what}`;
  }

  //: The workspace stays open: the next page is usually wanted too, and the
  //: toast has the way to what was made.
  const ocrSaveNote = once("note", () => keep(async ({ title, content, from_file }) => {
    const created = await apiJson("/entries", { method: "POST", body: JSON.stringify({ content: `# ${title}\n\n${content}`, defer_filing: true, from_file }) });
    const open = () => (closeOcrWorkspace(), flashEntry(created.id));
    keptAs("note", pushEntryCreateUndo(created, "Saved a picture's text as a note"), open);
    refreshEntries([created.id]).catch(() => {});
    toastAction("Saved as a note.", "Open it", open, { go: { open: "entry", id: created.id } });
  }));

  const ocrSaveDocument = once("document", () => keep(async ({ title, content, from_file }) => {
    const doc = await apiJson("/documents", { method: "POST", body: JSON.stringify({ title, content: `# ${title}\n\n${content}\n`, from_file }) });
    const open = () => {
      closeOcrWorkspace();
      switchTab("documents");
      openDocument(doc.id);
    };
    keptAs("document", pushUndo("Saved a picture's text as a document", () => api(`/documents/${doc.id}`, { method: "DELETE" }), () => api(`/documents/${doc.id}/restore`, { method: "POST" })), open);
    toastAction("Saved as a document.", "Open it", open, { go: { open: "doc", id: doc.id } });
  }));

  const ocrAppendToNote = () => keep(({ content, from_file }) => appendSelectionToNote(content, {
    from: from_file,
    jump: false, what: "the text", message: `Add the text of ${nameOf(ocrWorkspaceCurrent)} to which note?`,
  }));

  async function saveEdit(event) {
    const button = event.currentTarget;
    setBusy(button, true, "Saving…");
    try {
      await ocrSaveWhole($("ocr-edit-box").value);
    } catch (error) {
      toast(error.message || voiceLine("failed", "save that"), true);
    } finally {
      setBusy(button, false);
    }
  }

  function cancelEdit() {
    if (ocrUi.waiting) {
      ocrCloseEdit();
      ocrLoadPage(ocrWorkspaceCurrent, ocrWorkspacePage);
      return;
    }
    const { body, has, canUse } = ocrUi.reading;
    ocrCloseEdit();
    ocrStageRead(canUse, has);
    ocrPaintEmpty(body, canUse);
    $("ocr-find-row").classList.toggle("hidden", !has);
    $("ocr-region-list").focus({ preventScroll: true });
  }

  function ocrWireActions() {
    const press = (id, run) => $(id)?.addEventListener("click", run);
    press("ocr-read-page", ocrReadPage);
    press("ocr-stop-read", ocrStopRead);
    press("ocr-copy-all", (event) => copyToClipboard(ocrAllText(), event.currentTarget));
    press("ocr-to-chat", ocrAskChat);
    press("ocr-to-note", ocrSaveNote);
    press("ocr-kept", () => kept?.open());
    press("ocr-edit-cancel", cancelEdit);
    press("ocr-edit-save", saveEdit);
  }

  Object.assign(window, { ocrArrangeActions, ocrDeletePage, ocrReadRange, ocrSplitCaret, ocrStageRead, ocrSyncKept, ocrSyncToolsMenu, ocrWireActions });
})();
