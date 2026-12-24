// **The text side of the OCR workspace**: what a page's reading is drawn as.
//
// It was one function of 400 lines that drew each section as a bordered card
// with a row of chips on it, so five short paragraphs filled the panel and the
// words were the quietest thing in it. A reading is one page of text: sections
// run on as paragraphs in the order the page has them, a heading looks like
// one, and what can be done to a section waits in the margin until it is
// pointed at. Same region dicts as the boxes over the picture, so the two
// sides cannot disagree about where a section is.
(() => {
  //: A reading whose sections say where they are on the page.
  const isPlaced = (source) => source === "tesseract";

  const isRead = (regions) => regions.some((region) => (region.text || "").trim());

  //: The sections of the page on the stage; a PDF's other pages are in the
  //: list too, each as one block.
  function ocrPageRegions() {
    return ocrWorkspaceRegions.filter((region) => !region.whole && ocrRegionPage(region, null) === ocrUi.reading.page);
  }

  function readerOf(body) {
    if (isPlaced(body.source)) return ocrLocalName();
    const shown = ocrWorkspaceReadings.find((r) => r.in_regions);
    if (!shown) return "";
    if (shown.source === "tesseract") return ocrLocalName();
    return shortModelName(String(shown.label || "").replace(/^Read by /, ""));
  }

  //: How sure the reader was of the page, a longer section counting for more;
  //: null when the reader does not say (a vision model).
  function pageConfidence() {
    let sum = 0;
    let weight = 0;
    for (const region of ocrPageRegions()) {
      const length = (region.text || "").length;
      if (!region.confidence || !length) continue;
      sum += region.confidence * length;
      weight += length;
    }
    return weight ? sum / weight : null;
  }

  //: Who read this and how sure they were, in one quiet line.
  function ocrPaintSource() {
    const source = $("ocr-source");
    const { body, has } = ocrUi.reading;
    if (!source || !body) return;
    const by = readerOf(body);
    const sure = pageConfidence();
    const edited = body.source.startsWith("edited") || ocrPageRegions().some((region) => region.original != null);
    const words = body.source === "text-file" ? ["The file's own text"]
      : [by ? `Read by ${by}` : "Text of this page",
        sure === null ? "" : `${Math.round(sure)}% sure`,
        edited ? "edited by you" : ""];
    source.textContent = words.filter(Boolean).join(" · ");
    source.title = sure === null ? "" : "How sure the reader was of this page";
    source.hidden = !has || !ocrPageRegions().length;
    ocrSyncKept();
  }

  //: The one line that is about this page and is not its text: the reader's own
  //: message, or what to do about a page it could barely make out.
  function paintMessage(body, has) {
    const sure = pageConfidence();
    const running = ocrReadInFlight(ocrWorkspaceCurrent);
    if (running) {
      ocrSay(running.label, "busy");
      return;
    }
    const { readNote } = ocrUi;
    ocrUi.readNote = null;
    if (readNote) {
      ocrSay(...readNote);
      return;
    }
    if (has && sure !== null && sure < OCR_SURE) {
      ocrSay(`The reader was only ${Math.round(sure)}% sure of this page. Check the underlined words, or try a clearer scan or another reader.`, "warn");
      return;
    }
    //: The empty state says these two itself, and what to do about them.
    const routine = /hasn't been read yet|^No text was found/.test(body.message || "");
    ocrSay(routine ? "" : body.message || "");
  }

  function paintRegionsButton(placed) {
    const button = $("ocr-regions");
    if (!button) return;
    button.setAttribute("aria-disabled", String(!placed));
    [button.title, button.dataset.why] = placed
      ? ["Draw a box around each block", ""]
      : ["This reading has no page positions",
        `This reading has no page positions. Only ${ocrLocalName()} returns where each block sits: a vision model gives back the words and not the places.`];
    $("ocr-boxes").classList.toggle("is-hidden", placed && button.getAttribute("aria-pressed") !== "true");
  }

  function iconButton(glyph, title, className, run) {
    const button = smallButton(glyph, title, (event) => {
      event.stopPropagation();
      run(event.currentTarget);
    });
    button.classList.add("icon-only", ...className.split(" "));
    button.setAttribute("aria-label", title);
    return button;
  }

  //: Where one page of a document ends and the next begins, drawn as a page's
  //: edge: its number, a line across, and taking its reading away.
  function pageBreak(page) {
    const row = document.createElement("li");
    row.className = "ocr-page-break";
    row.dataset.page = String(page);
    const jump = smallButton(`Page ${page + 1}`, `Show page ${page + 1}`, () => {
      if (page !== ocrWorkspacePage) ocrLoadPage(ocrWorkspaceCurrent, page);
    });
    jump.classList.add("ocr-page-break-name");
    row.append(jump, iconButton("ph:trash", `Delete the reading of page ${page + 1}`, "danger ocr-region-delete",
      (button) => ocrDeletePage(page, button)));
    return row;
  }

  function captionBlock(region) {
    const figures = document.createElement("p");
    figures.className = "ocr-region-caption";
    const who = shortModelName(region.caption_model || "");
    figures.textContent = `Figures${who ? ` (${who})` : ""}: ${region.caption}`;
    figures.title = region.caption_model ? `Described by ${region.caption_model}` : "What its figures and diagrams show";
    return figures;
  }

  //: Copy, and once the words have been changed, the reader's own back.
  function sectionTools(region, text) {
    const tools = document.createElement("div");
    tools.className = "ocr-region-tools";
    if (region.original != null && !region.whole) {
      tools.append(iconButton("ph:arrow-counter-clockwise", "Put back what the reader wrote", "ocr-region-revert",
        () => ocrRevertSection(region, text)));
    }
    tools.append(iconButton("ph:copy", "Copy this section", "ocr-region-copy", (button) => copyToClipboard(region.text, button)));
    return tools;
  }

  //: After a save: the tools and the "edited" mark of one section, without
  //: touching the words or the caret in them.
  function ocrSyncSection(region) {
    const row = document.querySelector(`#ocr-region-list .ocr-region[data-index="${region.index}"]`);
    if (!row) return;
    row.classList.toggle("is-edited", region.original != null);
    row.querySelector(".ocr-region-tools")?.replaceWith(sectionTools(region, row.querySelector(".ocr-region-text")));
  }

  function sectionText(region, page, editable) {
    const text = document.createElement("p");
    text.className = "ocr-region-text";
    text.textContent = region.text;
    text.contentEditable = editable ? "plaintext-only" : "false";
    text.spellcheck = false;
    text.tabIndex = -1;
    if (!editable) return text;
    text.setAttribute("role", "textbox");
    text.setAttribute("aria-multiline", "true");
    text.setAttribute("aria-description", "Type to correct it; it saves itself");
    text.setAttribute("aria-label", `Section ${(region.at ?? region.index) + 1} of page ${page + 1}`);
    text.addEventListener("input", () => {
      region.text = text.textContent;
      ocrNoteEdit(region);
    });
    return text;
  }

  function sectionRow(region, body) {
    const page = ocrRegionPage(region, body);
    const editable = !region.whole && body.source !== "text-file" && Boolean(ocrWorkspaceCurrent?.id);
    const row = document.createElement("li");
    row.className = "ocr-region";
    row.dataset.index = String(region.index);
    row.dataset.page = String(page);
    row.dataset.kind = region.kind || "text";
    row.classList.toggle("is-edited", region.original != null);
    row.classList.toggle("is-elsewhere", page !== ocrUi.reading.page);
    if (region.whole) row.title = `Go to page ${page + 1}`;
    const text = sectionText(region, page, editable);
    if (region.text) row.append(text, sectionTools(region, text));
    //: The page on screen has its description over the list already.
    if ((region.caption || "").trim() && page !== ocrUi.reading.page) row.appendChild(captionBlock(region));
    row.addEventListener("click", (event) => {
      if (!event.target.closest("button")) ocrSelectRegion(region.index, { scroll: false });
    });
    ocrWireRegionJump(row);
    return row;
  }

  function paintList(body) {
    const list = $("ocr-region-list");
    const several = new Set(ocrWorkspaceRegions.map((region) => ocrRegionPage(region, body))).size > 1;
    const rows = [];
    let last = -1;
    for (const region of ocrWorkspaceRegions) {
      const page = ocrRegionPage(region, body);
      if (several && page !== last) rows.push(pageBreak(page));
      last = page;
      rows.push(sectionRow(region, body));
    }
    list.replaceChildren(...rows);
    //: Turning a page and reading again rebuild the list; the section the
    //: reader had chosen stays chosen.
    const { activeRegion } = ocrUi;
    if (activeRegion) {
      list.querySelector(`.ocr-region[data-index="${activeRegion.index}"][data-page="${activeRegion.page}"]`)?.classList.add("is-active");
    }
    ocrRoveSync(list, '.ocr-region-text[contenteditable="plaintext-only"]');
  }

  function paintReadButton(has) {
    const button = $("ocr-read-page");
    if (!button) return;
    const pdf = ocrIsPdf(ocrWorkspaceCurrent);
    button.title = has ? "Read again and replace this reading" : "Transcribe what you are looking at";
    button.removeAttribute("aria-disabled");
    //: "again" is its own element: the phone's bar has room for "Read" alone.
    const again = Object.assign(document.createElement("span"), { className: "ocr-word-more", textContent: " again" });
    $("ocr-read-page-label").replaceChildren(...(has ? ["Read", again] : [pdf ? "Read this page" : "Read this image"]));
    ocrSyncCanRead();
  }

  //: Everything the text side shows, from one answer of the regions route.
  function ocrRenderRegions(body) {
    const putCaretBack = ocrHoldCaret();
    ocrWorkspaceRegions = body.regions || [];
    ocrRenderOtherReadings(body);
    const placed = isPlaced(body.source);
    const isFile = body.source === "text-file";
    const has = isRead(ocrWorkspaceRegions);
    ocrUi.reading = { body, has, page: Number(body.page) || 0, canUse: false };
    const mine = ocrPageRegions();
    const read = isRead(mine);
    ocrReadyEdits(mine);
    ocrPaintLiveText(placed ? mine : []);
    ocrCloseEdit();
    ocrStageRead(read, has);
    paintReadButton(read && !isFile);
    ocrPaintSource();
    paintMessage(body, has);
    paintRegionsButton(placed);
    paintList(body);
    ocrPaintEmpty(body, read);
    ocrPaintBoxes(placed ? mine.filter((region) => region.box) : []);
    const active = ocrUi.activeRegion ? String(ocrUi.activeRegion.index) : "";
    for (const box of $("ocr-boxes").children) box.classList.toggle("is-active", box.dataset.index === active);
    $("ocr-find-row")?.classList.toggle("hidden", !has);
    ocrMarkWord(null);
    ocrApplyFind();
    ocrSyncChecks();
    ocrSyncToolsMenu();
    putCaretBack();
  }

  //: The one place a sentence about the page is said: `busy` with a spinner,
  //: `warn` and `error` in their colours, "" for nothing to say. `action` is an
  //: optional [label, title, run] beside it.
  function ocrSay(words, tone = "", action = null) {
    const message = $("ocr-message");
    if (!message) return;
    message.className = `muted ocr-message${tone ? ` is-${tone}` : ""}`;
    message.classList.toggle("hidden", !words);
    setLabel(message, words ? (tone === "busy" ? `ph:spin ${words}` : words) : "");
    if (action) message.append(" ", smallButton(...action));
  }

  Object.assign(window, { ocrPageRegions, ocrPaintSource, ocrRenderRegions, ocrSay, ocrSyncSection });
})();
