// library-ocr-tools.js: OCR tools menu, zoom and the per-stage read, out of library.js (L-world-class-914 size cap).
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
    title: "Install, reinstall or remove Tesseract, and choose the reading models, in Settings",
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
      title: "Read every page of the document, one after another",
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
  box.replaceChildren(icon, title, line, hint);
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

function ocrOpenEdit() {
  const box = $("ocr-edit-box");
  if (!box || !ocrWorkspaceRegions.length) return;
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
