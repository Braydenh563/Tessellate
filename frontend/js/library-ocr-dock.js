// library-ocr-dock.js: the OCR workspace's tool row, folded to fit one line at every width.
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
