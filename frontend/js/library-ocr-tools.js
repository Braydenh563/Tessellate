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
