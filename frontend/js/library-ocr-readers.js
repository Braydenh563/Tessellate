// library-ocr-readers.js: OCR readers: which engine reads and how it is named, out of library.js (L-world-class-914 size cap).
// Classic script, loaded right before library.js, so top-level order is unchanged.
(() => {
  async function ocrLoadReadersNow(path) {
    const select = $("ocr-reader");
    if (!select) return;
    try {
      ocrReaders = await apiJson(path);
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
        ? "General vision model: try photos"
        : ocrReaders.ocr_reason || "";
    }
    if (tess) {
      //: Tesseract itself now (INBOX 717): RapidOCR has its own option, so this
      //: one no longer turns into "RapidOCR" when Tesseract is missing.
      const ready = ocrCan("tesseract");
      tess.disabled = !ready;
      tess.textContent = ready ? "Tesseract (fast, on-page positions)" : "Tesseract (not installed)";
      tess.title = ready
        ? "No model; says where each block sits"
        : "Not ready: install Tesseract here";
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
        ? "No model; English and Chinese only"
        : "Install RapidOCR in Settings, Packages.";
    }
    $("ocr-rapidocr-missing")?.classList.toggle("hidden", rapidReady || !ocrReaders.engine);
    //: Nothing can read text (no Tesseract, no RapidOCR, no vision model): the one
    //: optional-package notice (extra-notice.js), "the quickest way", with Install
    //: that turns to Undo once pressed, closable. `needed: false` keeps it only
    //: for an install pressed here, so its Undo outlives the first repaint. With no reader at all the empty state
    //: is the one notice (its line and Install), so this banner is not drawn on top of it (L-general-883).
    const ocrHead = $("ocr-workspace")?.querySelector(".ocr-head");
    if (ocrHead && ocrReaders.engine && !ocrCan("tesseract")) {
      extraNoticeMount(ocrHead, "rapidocr", { fresh: true, needed: false });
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
    ocrFirstLook();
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
    mark($("ocr-region-describe"), !ocrCan("vision"), whyDescribe);
    //: The empty page says it in words too, and offers the install, until a
    //: reader arrives (audit 1029 X21).
    const empty = $("ocr-empty");
    if (!empty || empty.classList.contains("hidden") || Boolean($("ocr-empty-install")) === !any) return;
    ocrPaintEmpty(ocrUi.reading.body, ocrUi.reading.canUse);
  }

  //: The press of a control `ocrSyncCanRead` turned off: its reason, and the
  //: reader menu opened on the installs. True when it was off.
  function ocrRefusedPress(button) {
    if (button?.getAttribute("aria-disabled") !== "true") return false;
    const menu = $("ocr-reader-menu");
    //: On the page, for a PDF's Read and a picture's alike (L529). The empty
    //: page that names the missing reader has said it, and the menu says how.
    if (!$("ocr-empty").querySelector("#ocr-empty-install") || button.id === "ocr-region-describe") ocrSay(button.title, "warn");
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
    //: "any": something can read, so "not read yet" has a next step; with none, the empty state is the one notice (L-general-883).
    if (reader === "any") return ["tesseract", "rapidocr", "vision", "ocr"].some(ocrCan);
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
    //: Once for each page arrived at: a save or an undo draws the same page
    //: again, and must leave the text where it was being read.
    const at = `${ocrRailKey(ocrWorkspaceCurrent)}:${page}`;
    if (!first || ocrUi.revealed === at) return;
    ocrUi.revealed = at;
    ocrRegionScrollLock = true;
    //: In the next frame, not here: the list was rebuilt a moment ago, so a
    //: scroll now lays the whole dialog out inside this script (33 to 44 ms at
    //: 4x on 300 notes with 60 sections); the frame lays it out once anyway.
    const heading = first.previousElementSibling;
    ocrUi.revealPending = heading?.matches(".ocr-page-break") ? heading : first;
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
    for (const heading of document.querySelectorAll("#ocr-region-list .ocr-page-break")) {
      heading.classList.toggle("hidden", Boolean(query) && !document.querySelector(`#ocr-region-list .ocr-region[data-page="${heading.dataset.page}"]:not(.hidden)`));
    }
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

  Object.assign(window, { ocrApplyFind, ocrCan, ocrChooseReader, ocrFindShowCurrent, ocrFindStep, ocrIsLocal, ocrLoadReadersNow, ocrLocalName, ocrReader, ocrReaderName, ocrReaderNameFor, ocrRefusedPress, ocrRegionPage, ocrRevealRegionsForPage, ocrSyncCanRead, ocrSyncReaderButton, ocrWireRegionJump });
})();
