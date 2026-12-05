// library-ocr-readers.js: OCR readers: which engine reads and how it is named, out of library.js (L-world-class-914 size cap).
// Classic script, loaded right before library.js, so top-level order is unchanged.

async function ocrLoadReadersNow() {
  const select = $("ocr-reader");
  if (!select) return;
  try {
    ocrReaders = await apiJson("/ocr-readers");
  } catch {
    //: An unreachable status endpoint must not disable reading: leave both
    //: options enabled and let the read itself report what went wrong.
    ocrReaders = {
      vision: true,
      tesseract: true,
      vision_model: "",
      vision_reason: "",
      ocr: false,
      ocr_model: "",
      ocr_reason: "",
    };
  }
  const vision = select.querySelector('option[value="vision"]');
  const second = select.querySelector('option[value="ocr"]');
  const tess = select.querySelector('option[value="tesseract"]');
  if (vision) {
    //: "document reader", not "vision model": this option is
    //: `resolve_ocr_model`, which prefers a model built to transcribe a page
    //: (GLM-OCR, DeepSeek-OCR, PaddleOCR-VL) and only falls back to a general
    //: vision model. Calling it "vision model" is what produced the report, 
    //: "my ocr model shows as a vision model", because the label named the
    //: wrong one of the two things it could be.
    vision.textContent = ocrReaders.vision_model
      ? `AI document reader (${ocrReaders.vision_model})`
      : "AI document reader";
    vision.disabled = ocrReaders.vision === false;
    vision.title = ocrReaders.vision_reason || "";
  }
  if (second) {
    //: **Hidden unless there is a genuine second choice.** The backend only
    //: fills `ocr_model` when `resolve_vision_model` returns something
    //: *different* from the default reader, on the common machine with one
    //: vision model installed, both resolvers return it, and offering the same
    //: model twice under two names is a worse picker than offering it once.
    const has = Boolean(ocrReaders.ocr && ocrReaders.ocr_model);
    second.hidden = !has;
    second.disabled = !has;
    second.textContent = has
      ? `AI vision model (${shortModelName(ocrReaders.ocr_model)})`
      : "AI vision model";
    second.title = has ? ocrReaders.ocr_model : "";
    second.title = has
      ? "The general vision model, rather than the dedicated page reader. Worth "
        + "trying when a page is a photograph or a diagram more than a document."
      : ocrReaders.ocr_reason || "";
  }
  if (tess) {
    //: Tesseract itself now (INBOX 717): RapidOCR has its own option, so this
    //: one no longer turns into "RapidOCR" when Tesseract is missing.
    const ready = ocrCan("tesseract");
    tess.disabled = !ready;
    tess.textContent = ready ? "Tesseract (fast, on-page positions)" : "Tesseract (not installed)";
    tess.title = ready
      ? "No model needed, on this computer, and it says where each block sits."
      : "Not ready yet. Install Tesseract from this menu.";
  }
  //: **RapidOCR, a choice** (INBOX 717, the owner: "does the ocr worspace give
  //: rapidocr as an alternative??"). Installed: its trade-off in one line.
  //: Not: named as missing, with the one way to get it under the picker
  //: (Settings, Packages at its row), rather than an option that cannot act.
  const rapid = select.querySelector('option[value="rapidocr"]');
  const rapidReady = ocrCan("rapidocr");
  if (rapid) {
    rapid.disabled = !rapidReady;
    rapid.textContent = rapidReady ? "RapidOCR (English and Chinese, nothing else to install)" : "RapidOCR, not installed";
    rapid.title = rapidReady
      ? "Reads on this computer with no model and nothing else to install. Its models read English and Chinese, so the language setting does not apply."
      : "Install RapidOCR in Settings, Packages.";
  }
  $("ocr-rapidocr-missing")?.classList.toggle("hidden", rapidReady || !ocrReaders.engine);
  //: Nothing can read text (no Tesseract, no RapidOCR, no vision model): the one
  //: optional-package notice (extra-notice.js), "the quickest way", with Install
  //: that turns to Undo once pressed, closable. `needed: false` keeps it only
  //: for an install pressed here, so its Undo outlives the first repaint.
  const ocrHead = $("ocr-workspace")?.querySelector(".ocr-head");
  if (ocrHead && ocrReaders.engine && !ocrCan("tesseract")) {
    extraNoticeMount(ocrHead, "rapidocr", { fresh: true, needed: !ocrReaders.vision && !ocrReaders.ocr });
  } else {
    ocrHead?.querySelector(":scope > .extra-notice")?.remove();
  }
  //: The engine's own line (ocr-engine.js, lazy): ready or not, which
  //: language, and the one Install. Handed the answer just fetched, so opening
  //: the window is one request, and told to reload this picker when it changes
  //: the engine (an install finished, a language chosen).
  if (ocrReaders.engine) {
    ocrEngineMount($("ocr-engine"), {
      readers: ocrReaders,
      popover: true,
      onChange: () => ocrLoadReaders(),
      onPaint: (state) => {
        ocrUi.installing = Boolean(state?.installing);
        ocrSyncReaderButton();
      },
    });
  }
  //: Fall to whichever one works rather than leaving a disabled option
  //: selected, which reads as "this is what will happen" and is not.
  //: The reader chosen last time, when it can still read (INBOX 717); with
  //: nothing remembered, the automatic pick below, as before.
  const remembered = prefs.get(OCR_READER_KEY, "");
  const option = remembered ? select.querySelector(`option[value="${remembered}"]`) : null;
  if (option && !option.disabled && !option.hidden && !ocrUi.readerPicked) select.value = remembered;
  ocrUi.readerPicked = true;
  if (select.selectedOptions[0]?.disabled || select.selectedOptions[0]?.hidden) {
    select.value = ocrCan("tesseract") && !ocrReaders.vision
      ? "tesseract"
      : rapidReady && !ocrReaders.vision ? "rapidocr" : "vision";
  }
  //: No repaint call is needed: `enhanceSelect` (sheets-selects.js) watches each select
  //: with `MutationObserver(rebuild, {childList: true, subtree: true})`, and
  //: assigning `option.textContent` replaces the option's text node: a
  //: childList mutation: so the app's own dropdown rebuilds itself. Written
  //: down because `disabled` alone would *not* have been seen (no
  //: `attributes: true`), which is why every branch above sets the label too.
  ocrSyncReaderButton();
}

//: **The reader button: a dot, a name, a caret** (INBOX 717). The dot is the
//: state of the reader the next press of Read would use, which is what the
//: owner's "Tesseract 5.5.3 is ready" badge said from a row of its own: green
//: when it can read, amber when it cannot (the popover says why and offers
//: Install), pulsing while Tesseract installs. The title and the aria-label
//: carry the same facts in words, for a pointer and for a screen reader.
function ocrSyncReaderButton() {
  const dot = $("ocr-engine-dot");
  const name = $("ocr-reader-name");
  const summary = document.querySelector("#ocr-reader-menu > summary");
  if (!dot || !name || !summary) return;
  const reader = ocrReader();
  const engine = ocrReaders.engine || {};
  //: Told by ocr-engine.js (lazy) on every paint, through `onPaint`.
  const installing = ocrUi.installing;
  const can = ocrCan(reader);
  const word = reader === "tesseract" ? "Tesseract" : reader === "rapidocr" ? "RapidOCR"
    : reader === "ocr" ? "Vision model" : "Document reader";
  name.textContent = word;
  const busy = installing && reader === "tesseract";
  dot.classList.toggle("is-busy", busy);
  dot.classList.toggle("is-ok", !busy && Boolean(can));
  dot.classList.toggle("is-warn", !busy && !can);
  let state;
  if (busy) {
    state = "Tesseract is installing.";
  } else if (reader === "tesseract") {
    const version = engine.version ? ` ${engine.version}` : "";
    const named = (engine.languages || []).find((l) => l.code === engine.language);
    const language = engine.language ? (named ? named.name : engine.language) : "";
    state = can
      ? `Tesseract${version} is ready${language ? `, reading ${language}` : ""}.`
      : `Tesseract can't read yet. ${engine.reason || ""}`.trim();
  } else if (reader === "rapidocr") {
    state = can
      ? "RapidOCR is ready. It reads English and Chinese; the language setting does not apply."
      : "RapidOCR isn't installed. Install it from this menu.";
  } else {
    const model = reader === "ocr" ? ocrReaders.ocr_model : ocrReaders.vision_model;
    const why = (reader === "ocr" ? ocrReaders.ocr_reason : ocrReaders.vision_reason) || "Start an AI model in Settings.";
    state = can ? `${shortModelName(model) || "The document reader"} is ready.` : `The document reader can't read yet. ${why}`;
  }
  summary.title = `${state} Press to change the reader${reader === "tesseract" ? " or its language" : ""}.`;
  summary.setAttribute("aria-label", `Reader: ${word}. ${state}`);
  ocrSyncCanRead();
  ocrScheduleFitDock();
}

//: **Nothing can read: the AI controls say so before they are pressed**
//: (WORLD_CLASS_PLAN 28.4 row 5; DESIGN.md: a control that does not apply now
//: is `aria-disabled` and its press says why, never a dead button). With no
//: engine and no model, Read and the region's Read and Describe carry the
//: reason in their title, and a press opens the reader menu, where the
//: installs are.
function ocrSyncCanRead() {
  const any = ["tesseract", "rapidocr", "vision", "ocr"].some((reader) => ocrCan(reader));
  const why = "Nothing can read yet: install RapidOCR or Tesseract from the reader menu, or start an AI model in Settings.";
  const whyDescribe = "Describing needs an AI model: start one in Settings.";
  const mark = (button, off, reason) => {
    if (!button) return;
    if (off) {
      if (button.getAttribute("aria-disabled") !== "true") button.dataset.ocrTitle = button.title || "";
      button.setAttribute("aria-disabled", "true");
      button.title = reason;
    } else if (button.getAttribute("aria-disabled") === "true") {
      button.removeAttribute("aria-disabled");
      button.title = button.dataset.ocrTitle || "";
    }
  };
  mark($("ocr-read-page"), !any, why);
  mark($("ocr-region-read"), !any, why);
  //: The reason is words on the page too, not only a tooltip: the empty reading's line says it until a reader arrives (audit 1029 X21).
  const line = $("ocr-empty")?.querySelector(".ocr-empty-line");
  if (line) line.textContent = any ? ocrEmptyLine() : why;
  mark($("ocr-region-describe"), !ocrCan("vision"), whyDescribe);
}

//: The press of a control `ocrSyncCanRead` turned off: its reason, and the
//: reader menu opened on the installs. True when it was off.
function ocrRefusedPress(button) {
  if (button?.getAttribute("aria-disabled") !== "true") return false;
  toast(button.title, "info");
  //: On the page as well as in the toast: a PDF page's Read came here and left
  //: the message line empty while a picture's press filled it (L529).
  $("ocr-message").textContent = button.title;
  $("ocr-message").classList.remove("hidden");
  const menu = $("ocr-reader-menu");
  //: After this press has bubbled to the document: navigation.js closes every
  //: `details.dock-menu` the press landed outside of, which shut this one the
  //: instant it opened (ocrflow.js, 2026-10-11).
  if (menu && button.id !== "ocr-region-describe") setTimeout(() => { menu.open = true; }, 0);
  return true;
}

function ocrReader() {
  const value = $("ocr-reader")?.value;
  return value === "tesseract" || value === "ocr" || value === "rapidocr" ? value : "vision";
}

//: The two local engines are local readers alike: no model, a stored reading
//: under the id "tesseract", the `ocr` analyse kind for a picture.
function ocrIsLocal(reader) {
  return reader === "tesseract" || reader === "rapidocr";
}

//: **Whether a reader can run now.** Tesseract is Tesseract itself (both of
//: its halves), not the automatic pick that falls to RapidOCR, now that
//: RapidOCR is a choice of its own (INBOX 717): one option, one engine.
function ocrCan(reader) {
  const engine = ocrReaders.engine;
  if (reader === "tesseract") return engine ? Boolean(engine.binary && engine.package) : Boolean(ocrReaders.tesseract);
  if (reader === "rapidocr") return Boolean(engine?.rapidocr);
  return reader === "ocr" ? Boolean(ocrReaders.ocr) : Boolean(ocrReaders.vision);
}

//: The local reader's name: Tesseract, or RapidOCR where Tesseract is not
//: ready (`ocr.engine`, op4-1005). "tesseract" stays the reader's id.
function ocrLocalName() {
  return ocrReaders.engine?.engine_name || "Tesseract";
}

function ocrReaderNameFor(reader) {
  if (reader === "rapidocr") return "RapidOCR";
  if (reader === "tesseract") {
    const code = ocrReaders.engine?.language;
    const named = (ocrReaders.engine?.languages || []).find((l) => l.code === code);
    return code ? `Tesseract (${named ? named.name : code})` : "Tesseract";
  }
  if (reader === "ocr") return shortModelName(ocrReaders.ocr_model) || "the vision model";
  return shortModelName(ocrReaders.vision_model) || "the document reader";
}

function ocrReaderName() {
  return ocrReaderNameFor(ocrReader());
}

//: **Which reader will actually run** (INBOX 443 (3), the owner: "when no OCR
//: engine is available, fall back to the vision model if one is configured,
//: and say which engine read the text"). The picker is the person's choice,
//: but a choice that cannot run used to be sent anyway: Tesseract chosen with
//: the program missing came back as an empty 200 and a toast saying the image
//: was read. Now the other engine takes it, the picker is moved to show who
//: really read, and the message names both. With neither, `reader` is "" and
//: `said` is what to do.
async function ocrChooseReader() {
  await ocrReadersLoading;
  const asked = ocrReader();
  const can = ocrCan;
  if (can(asked)) return { reader: asked, said: "" };
  //: A local reader falls to the other local one first, then to a model.
  const order = ocrIsLocal(asked)
    ? [asked === "tesseract" ? "rapidocr" : "tesseract", "vision", "ocr"]
    : ["tesseract", "rapidocr", "vision", "ocr"];
  const other = order.find((reader) => reader !== asked && can(reader));
  if (!other) {
    return {
      reader: "",
      said: ocrReaders.engine && !ocrReaders.engine.ready
        ? "Nothing can read this yet. Install Tesseract from the reader menu, or start an AI model in Settings."
        : "Nothing can read this right now. Start an AI model in Settings, or pick another reader.",
    };
  }
  const select = $("ocr-reader");
  if (select) select.value = other;
  const why = ocrIsLocal(asked) ? "isn't installed" : "isn't available";
  return { reader: other, said: `${ocrReaderNameFor(asked)} ${why}, so ${ocrReaderNameFor(other)} read this.` };
}

//: **Find, over the reading.** The point of transcribing a page is that its
//: words become searchable; until now the result was a list you scrolled with
//: your eyes. Filters the region rows and says how many matched, so an empty
//: result is a statement rather than a blank pane.
//: Which page a region belongs to. A whole-page reading carries `region.page`;
//: a Tesseract box carries none and belongs to whichever page was read, which
//: the response records as `body.page`.
function ocrRegionPage(region, body) {
  if (Number.isInteger(region.page)) return region.page;
  return Number(body && body.page) || 0;
}

//: Panel -> page. Click anywhere in a section that is not already a control
//: (its Copy and Delete buttons stop propagation of their own) and the page
//: pane goes to the page that section was read from.
function ocrWireRegionJump(row) {
  row.addEventListener("click", (event) => {
    if (event.target.closest("button, a, input, textarea")) return;
    const page = Number(row.dataset.page);
    const image = ocrWorkspaceCurrent;
    if (!image || !Number.isInteger(page) || page === ocrWorkspacePage) return;
    if (page < 0 || page >= ocrWorkspacePages) return;
    ocrLoadPage(image, page);
  });
}

//: Page -> panel. Marks every section belonging to the page on screen and
//: brings the first of them into view, so changing page never leaves the
//: reading panel showing a different part of the document.
//:
//: `ocrRegionScrollLock` is the same guard `ocrScrollToPage` needs and for the
//: same reason: in continuous mode a programmatic scroll of one pane fires the
//: scroll listener of the other, and without it the two chase each other.
let ocrRegionScrollLock = false;

function ocrRevealRegionsForPage(page) {
  const list = $("ocr-region-list");
  if (!list || ocrRegionScrollLock) return;
  const rows = [...list.querySelectorAll(".ocr-region")];
  if (!rows.length) return;
  let first = null;
  for (const row of rows) {
    const mine = Number(row.dataset.page) === page;
    row.classList.toggle("is-current-page", mine);
    if (mine && !first && !row.classList.contains("hidden")) first = row;
  }
  if (!first) return;
  ocrRegionScrollLock = true;
  //: In the next frame, not here: the list was rebuilt a moment ago, so a
  //: scroll now lays the whole dialog out inside this script (33 to 44 ms at
  //: 4x on 300 notes with 60 sections); the frame lays it out once anyway.
  ocrUi.revealPending = first;
  ocrScheduleFitDock();
  setTimeout(() => {
    ocrRegionScrollLock = false;
  }, 300);
}

//: **Every match is marked in the text** (INBOX 853, the owner: "when
//: searching in the ocr workspace extracted text, I feel it should highlight
//: the key words"). The filter kept the rows that held the word and said
//: "3 of 8 rows"; now each occurrence in a region's words is a `<mark>` on
//: the app's one find-highlight recipe (`mark.global-find-hit`), the current
//: one stronger (`.global-find-current`) and scrolled into view, and the count
//: is of occurrences: "3 of 15". Enter and Shift+Enter, or the two buttons
//: beside the count, step through them. A region's words are editable, so the
//: marks are taken out by writing its text back (never while it is being
//: typed in: only the find box's own input, a step or a redraw gets here).
let ocrFindHits = [], ocrFindCurrent = -1;

function ocrFindMarkRegion(text, query) {
  if (text.querySelector("mark.global-find-hit")) text.textContent = text.textContent;
  if (!query || text.classList.contains("ocr-region-text-empty")) return [];
  const source = text.textContent;
  const lower = source.toLowerCase();
  const marks = [];
  const frag = document.createDocumentFragment();
  let at = 0;
  for (let hit = lower.indexOf(query); hit !== -1; hit = lower.indexOf(query, at)) {
    if (hit > at) frag.appendChild(document.createTextNode(source.slice(at, hit)));
    const mark = document.createElement("mark");
    mark.className = "global-find-hit";
    mark.textContent = source.slice(hit, hit + query.length);
    frag.appendChild(mark);
    marks.push(mark);
    at = hit + query.length;
  }
  if (!marks.length) return [];
  if (at < source.length) frag.appendChild(document.createTextNode(source.slice(at)));
  text.replaceChildren(frag);
  return marks;
}

function ocrApplyFind() {
  const query = ($("ocr-find")?.value || "").trim().toLowerCase();
  const rows = [...document.querySelectorAll("#ocr-region-list .ocr-region")];
  ocrFindHits = [];
  for (const row of rows) {
    const text = row.querySelector(".ocr-region-text");
    const marks = text ? ocrFindMarkRegion(text, query) : [];
    const match = !query || marks.length > 0;
    row.classList.toggle("hidden", !match);
    row.classList.toggle("is-found", Boolean(query) && match);
    ocrFindHits.push(...marks);
  }
  //: Stays on the match the person was at when the same word is still found
  //: (a redraw after a page load), else starts at the first.
  ocrFindCurrent = ocrFindHits.length ? 0 : -1;
  ocrFindShowCurrent(false);
  //: The boxes on the picture follow the filter, so "find" answers *where* as
  //: well as *what*: the one thing this workspace can do that a text search
  //: over a transcription cannot.
  for (const box of document.querySelectorAll("#ocr-boxes .ocr-box")) {
    const row = document.querySelector(
      `#ocr-region-list .ocr-region[data-index="${box.dataset.index}"]`
    );
    box.classList.toggle("is-dimmed", Boolean(query) && row?.classList.contains("hidden"));
  }
}

function ocrFindShowCurrent(scroll) {
  const query = ($("ocr-find")?.value || "").trim();
  const count = $("ocr-find-count");
  for (const mark of ocrFindHits) mark.classList.remove("global-find-current");
  const current = ocrFindHits[ocrFindCurrent];
  if (count) {
    count.textContent = !query ? "" : current ? `${ocrFindCurrent + 1} of ${ocrFindHits.length}` : "No matches";
  }
  for (const id of ["ocr-find-prev", "ocr-find-next"]) {
    const button = $(id);
    if (button) button.disabled = ocrFindHits.length < 2;
    button?.classList.toggle("hidden", !query);
  }
  if (!current) return;
  current.classList.add("global-find-current");
  if (!scroll) return;
  //: The nearest scrolling ancestor's own scrollTop, not `scrollIntoView`,
  //: which walks every scroller up the page (DESIGN.md, a list that says
  //: where you are).
  let box = current.parentElement;
  while (box && !(box.scrollHeight > box.clientHeight && /auto|scroll/.test(getComputedStyle(box).overflowY))) {
    box = box.parentElement;
  }
  if (!box) return;
  const at = current.getBoundingClientRect();
  const frame = box.getBoundingClientRect();
  box.scrollTop += at.top - frame.top - (frame.height - at.height) / 2;
}

function ocrFindStep(delta) {
  if (!ocrFindHits.length) return;
  ocrFindCurrent = (ocrFindCurrent + delta + ocrFindHits.length) % ocrFindHits.length;
  ocrFindShowCurrent(true);
}

//: Reading a *picture*, as opposed to a page of a document. Deliberately the
//: same two endpoints the Images gallery's own row menu uses
//: (`analyseMediaRow`) rather than a third path: one place decides what a
//: vision read and a Tesseract read of an image mean, and a reading started
//: here has to appear on the gallery tile afterwards, which it does, because
//: it is written to the same column.
async function ocrReadImage(image, button) {
  const chosen = await ocrChooseReader();
  const reader = chosen.reader;
  if (!reader) {
    //: Said where the person is looking, with the way forward, instead of a
    //: success toast over an empty panel.
    $("ocr-message").textContent = chosen.said;
    $("ocr-message").classList.remove("hidden");
    toast(chosen.said, "info");
    return;
  }
  const label = `Reading ${image.original_name || "this image"} with ${ocrReaderNameFor(reader)}…`;
  setBusy(button, true, "Reading…");
  $("ocr-message").textContent = label;
  $("ocr-message").classList.remove("hidden");
  const progress = typeof toastProgress === "function" ? toastProgress(label) : null;
  try {
    const kind = ocrIsLocal(reader) ? "ocr" : "vision-ocr";
    const before = ocrFieldText(kind);
    const beforeModel = image.vision_ocr_model || "";
    const row = await trackOcrRead(
      image,
      label,
      analyseMediaRow(
        image,
        kind,
        ocrIsLocal(reader) ? { force: true, engine: reader } : { force: true }
      )
    );
    const after = ((kind === "ocr" ? row?.ocr_text : row?.vision_ocr_text) || "").trim();
    //: A fresh read replaces the reading that was there, the first read after
    //: an engine install included: undo puts the old one back.
    if (after !== before.trim()) {
      pushUndo(
        `Read with ${ocrReaderNameFor(reader)}`,
        ocrTextWriter(image, kind, before, false, beforeModel),
        ocrTextWriter(image, kind, after, false, row?.vision_ocr_model || ""),
      );
    }
    //: Re-read rather than render the response: the regions endpoint is the
    //: one thing that knows how to turn either reader's answer into boxes, and
    //: a second renderer here would drift from it.
    await ocrLoadPage(image, 0);
    //: Who read it, said on the result and not only in a toast that goes:
    //: appended to whatever the regions response said about the page.
    const by = `Read by ${ocrReaderNameFor(reader)}.${chosen.said ? ` ${chosen.said}` : ""}`;
    const message = $("ocr-message");
    message.textContent = [message.textContent.replace(/^This page hasn't been read yet.*$/, ""), by]
      .filter(Boolean)
      .join(" ");
    message.classList.remove("hidden");
    progress?.done(`Read ${image.original_name || "the image"} with ${ocrReaderNameFor(reader)}.`);
    //: The gallery behind this dialog is now stale, the tile it was opened
    //: from has a reading it is not showing. This is the same repaint the
    //: gallery's own row menu triggers after an analyse.
    renderLibraryImagesGallery();
  } catch (error) {
    $("ocr-message").textContent = error.message || "That image could not be read.";
    $("ocr-message").classList.remove("hidden");
    progress?.done(error.message || "That image could not be read.", { isError: true });
  } finally {
    setBusy(button, false);
  }
}

//: The ⋯ menu beside the reading's actions (INBOX 443 (3)): Edit the text,
//: and Add to an existing note, through the same picker and the same undo
//: "Add to a note" uses on a selection (selection.js). Rebuilt on every
//: render because a menu's items are fixed when it is built, and what is
//: possible depends on the reading on screen.
//: Called with no arguments (after `ocrLoadPage` has shown or hidden
//: Describe) it rebuilds from the last state it was given.
function ocrSyncMoreMenu(canEdit = ocrUi.more.canEdit, canAdd = ocrUi.more.canAdd) {
  ocrUi.more = { canEdit, canAdd };
  const slot = $("ocr-more");
  if (!slot) return;
  //: The reading's rarer actions (INBOX 717): kept as buttons in the markup,
  //: hidden (`.ocr-in-menu`), so their own show-and-hide rules and handlers
  //: stay where they were; a row is offered while its button would have been.
  const held = (id) => {
    const button = $(id);
    return button && !button.classList.contains("hidden") ? button : null;
  };
  const describe = held("ocr-describe");
  const clean = held("ocr-clean-loops");
  const remove = held("ocr-delete-reading");
  const extra = [];
  if (describe) {
    extra.push({
      label: `ph:sparkle ${$("ocr-describe-label")?.textContent || "Describe"}`,
      title: describe.title,
      group: "model",
      run: () => describe.click(),
    });
  }
  if (clean) extra.push({ label: "ph:broom Clean up repeated lines", title: clean.title, group: "fix", run: () => clean.click() });
  const tail = remove
    ? [{ label: "ph:trash Delete this reading", title: remove.title, danger: true, group: "delete", run: () => remove.click() }]
    : [];
  slot.replaceChildren(
    kebabMenu(
      [
        ...extra,
        {
          label: "ph:pencil-simple Edit the text",
          title: canEdit ? "Correct the text by hand" : "Nothing to edit yet, or this is a document read page by page",
          disabled: !canEdit,
          group: "text",
          run: () => ocrOpenEdit(),
        },
        {
          label: "ph:note-pencil Add to an existing note",
          title: "Add the text to a note you already have",
          disabled: !canAdd,
          group: "text",
          run: () => {
            appendSelectionToNote(ocrAllText(), {
              jump: false,
              what: "the text",
              message: `Add the text read from ${ocrWorkspaceCurrent?.original_name || "this image"} to which note?`,
            });
          },
        },
        ...tail,
      ],
      "More for this reading"
    )
  );
}

//: **Read a range, or the whole document.** Reported: the workspace could
//: read the page you were looking at and nothing else, so a ten-page scan
//: took ten clicks and ten waits.
//:
//: Renders one region per page rather than a single blob, so the reading
//: keeps the shape of the document: each page's text is separately
//: copyable, and "Save as note" writes them in order with their page
//: numbers instead of a wall of text nobody can navigate.
//: Draws the pages a range read has (the finished answer, or the stored readings when Stop lands first);
//: returns the pages that have text.
function ocrShowReadPages(body) {
  const withText = (body.pages || []).filter((page) => (page.text || "").trim());
  if (withText.length) {
    ocrRenderRegions({
      //: `kind: "heading"` on nothing here: these are pages, not layout
      //: blocks, and the label carries the page number because a reader
      //: scrolling twelve transcriptions needs to know which is which.
      regions: withText.map((page, index) => ({
        index,
        kind: "text",
        text: `Page ${page.page + 1}\n\n${page.text.trim()}`,
        confidence: 0,
        box: { x: 0, y: 0, w: 1, h: 1 },
      })),
      source: "stored-text",
      message: body.message || `Read ${withText.length} page(s): text only, no page positions.`,
      pages: ocrWorkspacePages,
      page: ocrWorkspacePage,
    });
  } else {
    $("ocr-message").textContent = body.message || "Nothing was read on those pages.";
    $("ocr-message").classList.remove("hidden");
  }
  return withText;
}

//: Stop in the Activity panel ends the read between two pages, but the request answers only then: the pages
//: already stored are shown now (L-world-class-353); the finished answer repaints the same pages after.
window.addEventListener("activity-stopped", async (event) => {
  const image = ocrWorkspaceCurrent;
  if (event.detail?.kind !== "ocr-range" || !ocrReadInFlight(image)) return;
  const base = image._isAttachment ? `/files/${image.id}` : `/media/${image.id}`;
  const body = await apiJson(`${base}/page-reads`, { silent: true }).catch(() => null);
  if (body && ocrReadInFlight(image)) ocrShowReadPages({ ...body, message: `Stopped. ${body.message || ""}`.trim() });
});

//: Called from Read's menu (every page, or the range `ocrAskRange` asked for).
async function ocrReadRange(spec) {
  const image = ocrWorkspaceCurrent;
  if (!image) return;
  //: The busy state goes on Read itself: the menu row that started this has
  //: closed, and the split button is what the eye goes back to.
  const button = $("ocr-read-page");
  spec = String(spec || "all").trim() || "all";
  const chosen = await ocrChooseReader();
  if (!chosen.reader) {
    $("ocr-message").textContent = chosen.said;
    $("ocr-message").classList.remove("hidden");
    toast(chosen.said, "info");
    return;
  }
  setBusy(button, true, "Reading…");
  const label =
    spec === "all"
      ? `Reading every page with ${ocrReaderNameFor(chosen.reader)}…`
      : `Reading pages ${spec} with ${ocrReaderNameFor(chosen.reader)}…`;
  $("ocr-message").textContent = label;
  $("ocr-message").classList.remove("hidden");
  const progress = typeof toastProgress === "function" ? toastProgress(label) : null;
  const base = image._isAttachment ? `/files/${image.id}` : `/media/${image.id}`;
  try {
    const controller = new AbortController();
    const body = await trackOcrRead(
      image,
      label,
      apiJson(
        `${base}/ocr-range-read?pages=${encodeURIComponent(spec)}&reader=${chosen.reader}`,
        { method: "POST", signal: controller.signal }
      ),
      controller
    );
    const withText = ocrShowReadPages(body);
    progress?.done(
      withText.length
        ? `Read ${withText.length} page(s) of ${image.original_name}.`
        : body.message || "Nothing was read."
    );
  } catch (error) {
    //: A read the user stopped is not a failure and must not be reported
    //: as one: `ocrStopRead` has already written the "Stopped." line, and
    //: a red toast on top of it says the app broke when it obeyed.
    if (error?.name === "AbortError") {
      progress?.done("Reading stopped.");
      return;
    }
    $("ocr-message").textContent = error.message || "Those pages could not be read.";
    progress?.done(error.message || "Those pages could not be read.", { isError: true });
  } finally {
    setBusy(button, false);
  }
}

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
