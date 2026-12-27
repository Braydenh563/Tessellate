// toast-place.js: a toast never covers what is being worked with: the focused control, an open menu or popover, an
// open dialog's controls, Chat's composer or the last answer's buttons, a note's Save row, a phone's
// formatting bar or a surface's title and toolbar (L-documents-10904: a kept banner left Export under it)
// (L-ui-modernisation-2866, L-general-3360). Lazy: `toastLift` (status.js) fetches it with the first toast and asks on
// every toast, tab change and Notes section. `toastYield` still fades a toast when there is no free space at all.
(() => {
  const GAP = 8;
  //: What opens over the page and holds rows to press. A toast lay on a note's menu at 1024 and on the Timeline's Options at 390.
  const OPEN = ".action-menu:not(.hidden), .dock-menu[open] > .dock-menu-list, .select-menu:not(.hidden), .note-picker-panel:not(.hidden), .help-popover:not(.hidden)";
  const over = (a, b) => a[0] < b[2] && a[2] > b[0] && a[1] < b[3] && a[3] > b[1];

  //: Where the toast's top goes: the free place nearest its own, above or below what it covered.
  //: Rects are [left, top, right, bottom]; null leaves it where the page put it.
  function top([left, y, right, bottom], keep, [min, max], gap = GAP) {
    const height = bottom - y;
    const free = (at) => !keep.some((r) => over([left, at, right, at + height], r));
    if (free(y)) return null;
    const near = keep.flatMap((r) => [r[3] + gap, r[1] - gap - height]).filter((at) => at >= min && at + height <= max && free(at));
    return near.length ? Math.round(near.reduce((a, b) => (Math.abs(b - y) < Math.abs(a - y) ? b : a))) : null;
  }

  //: A page waiting laid out has boxes too (page-park.js): on a board a toast stepped over Chat's composer, unseen.
  const rect = (el) => {
    const r = el?.getClientRects().length && !el.closest?.(".tab-page.hidden") ? el.getBoundingClientRect() : null;
    return r && r.width && r.height ? [r.left, r.top, r.right, r.bottom] : null;
  };

  //: The control in use: a field, or the button just pressed. An editor is most of the page, so there it is the caret's
  //: line; a drawing area or a row landed on after a tap hides nothing a toast could cover.
  function focused() {
    const el = document.activeElement;
    if (el?.isContentEditable) {
      const caret = getSelection().rangeCount ? getSelection().getRangeAt(0).getBoundingClientRect() : null;
      if (caret?.height) return [0, caret.top, innerWidth, caret.bottom];
    }
    if (!el?.matches("textarea, select, input, button, a, summary, [contenteditable=true], [role=button]")) return null;
    const r = rect(el);
    return r && r[3] - r[1] < innerHeight / 2 ? r : null;
  }

  //: One skipped by `content-visibility` (Settings' rows below the fold) is not drawn, so it covers nothing; asked its
  //: rect it was laid out one at a time, 29 passes in one Appearance press (330ms at 4x).
  const drawn = (el) => el.checkVisibility?.({ contentVisibilityAuto: true }) ?? true;
  const all = (sel, root = document) => [...root.querySelectorAll(sel)].filter(drawn).map(rect);
  //: The open dialog, the last one opened: every control in it that is drawn.
  const dialog = () => [...document.querySelectorAll(".modal-overlay[aria-modal=true]:not(.hidden, [data-panel-min])")].pop() || null;

  //: An open note editor's Cancel and Save row, all of them where two are open.
  const editRows = () => all(".note-edit-foot");

  //: The page's own list, or the dialog's.
  function keepClear(modal) {
    if (modal) return [focused(), ...all(OPEN), ...all("button:not(.panel-grip), select, input, textarea, a", modal)];
    const page = document.querySelector(".tab-page:not(.hidden)");
    //: The named title first: a page's screen-reader heading is an h2 too, 1px square.
    const title = page?.querySelector("#chat-title, #doc-title") || [...(page?.querySelectorAll("h2") || [])].find((h) => h.offsetWidth > 1);
    const open = all(OPEN).filter(Boolean);
    //: Under an open menu the floating button only closes the menu, so there the toast may stand on it.
    return [focused(), ...open, ...(open.length ? [] : all(".dock-fab")), rect(title), ...(page ? all(".dock-actions", page) : []), rect(document.querySelector("#tab-chat .chat-dock")), rect([...document.querySelectorAll("#chat-messages .msg-actions")].pop()), rect(document.querySelector("#capture .capture-commit-row")), rect(document.getElementById("doc-phone-bar")), rect(document.querySelector(".blend-one")), ...editRows()];
  }

  //: **In Settings a notice stays by its corner.** The page there is one long column of controls: stepping over every one
  //: of them put it half way up the window (the owner, 2026-12-23). One step up is taken; past that only what cannot be
  //: scrolled clear of it counts: the window's own controls, the one in use and an open menu.
  function inSettings(modal, card, band, at) {
    const page = at !== null && modal?.id === "settings-modal" && modal.querySelector(".modal-content");
    if (!page || Math.abs(at - card[1]) <= card[3] - card[1] + 2 * GAP) return at;
    const fixed = [...modal.querySelectorAll("button:not(.panel-grip), select, input, textarea, a")].filter((el) => !page.contains(el));
    return top(card, [focused(), ...all(OPEN), ...fixed.filter(drawn).map(rect)].filter(Boolean), band);
  }

  //: **A toast that had to fade keeps its time**: it cannot be read or pressed, so its life starts when it is drawn again.
  function hold(box) {
    const yielding = box.classList?.contains("is-yielding");
    for (const note of box.children) {
      const faded = yielding || Boolean(note.classList?.contains("is-waiting"));
      if (!note.toastTimer || faded === Boolean(note.toastFaded)) continue;
      note.toastFaded = faded;
      clearTimeout(note.toastTimer);
      if (!faded) note.toastTimer = setTimeout(() => dismissToast(note), note.toastLife || TOAST_LIFE_MS);
    }
  }

  //: **Beside a floating panel, not on it.** With the panel's own switches under it a toast was ghosted there, its words
  //: lying over the panel's (the owner, 2026-12-23, the Appearance panel). No room to the left: it stays, and yields.
  //: The Guide is such a panel in an overlay's clothes: its card is what counts (the owner, 2026-12-26: a notice lay on its
  //: Send, and its close button could not be pressed).
  //: A minimised panel is hidden but keeps its box, so it no longer counts: the toast goes home to its corner.
  const panels = () => all("[role=dialog]:not(.modal-overlay, [aria-modal=true], .hidden, [data-panel-min]), .sheet-modeless:not(.hidden, [data-panel-min]) > .sheet-card").filter(Boolean);
  function beside(box, card, out) {
    const lefts = out.filter((r) => over(card, r)).map((r) => r[0]);
    const to = Math.min(...lefts) - GAP;
    if (!lefts.length || to - (card[2] - card[0]) < GAP) return card;
    box.dataset.placed = "side";
    box.style.right = `${innerWidth - to}px`;
    return card.map((v, i) => (i % 2 ? v : v - card[2] + to));
  }

  //: **The box is held by the edge its newest card is at**, so a stack opening behind it grows the other way and that card,
  //: with the button being aimed at, stays put. Held by its top, a card appended below was pushed down (d-04).
  function anchor(box, at) {
    const born = (el) => el?.toastBorn || 0;
    //: One card has no stack to open: it is held by its top, and a later one is placed again.
  const low = box.children.length > 1 && born(box.lastElementChild) >= Math.max(...[...box.children].map(born));
    box.dataset.placed = low ? "foot" : "head";
    box.style.top = low ? "auto" : `${at}px`;
    box.style.bottom = low ? `${innerHeight - at - box.getBoundingClientRect().height}px` : "auto";
  }

  function release(box) {
    const was = box.dataset.placed;
    if (!was) return;
    delete box.dataset.placed;
    for (const side of ["top", "right"]) box.style.removeProperty(side);
    //: A foot set by someone else (a surface's own lift) stays.
    if (was === "foot" || box.style.bottom === "auto") box.style.removeProperty("bottom");
  }

  //: **On a phone a sheet's Undo stands clear of its title, its close button and the row just changed** (m-04, m-21): above
  //: the sheet where it fits (`toastYield`), as every other notice; else on a blank part of it, at the foot of the window,
  //: or above the row where the row is there. At the foot of a short sheet it lay on Move to bin and Quit (L-ui-modernisation-12050).
  function overSheet(box) {
    const sheet = [...document.querySelectorAll("[data-sheet]:not(.hidden) > .sheet-card")].pop();
    const cards = [...box.children];
    if (innerWidth >= 600 || !sheet || !cards.some((c) => c.toastUndo) || !matchMedia("(hover: none)").matches) return false;
    const head = rect(sheet.querySelector(".sheet-head"));
    const row = rect(sheet.querySelector(".is-just")) || focused();
    const { left, height } = box.getBoundingClientRect();
    const foot = innerHeight - GAP;
    if (sheet.getBoundingClientRect().top >= height + 24) return false;
    const spot = [left, foot - height, innerWidth - left, foot];
    const keep = [head, row].filter(Boolean), band = [head ? head[3] : GAP, foot];
    const at = top(spot, [...keep, ...all("button, a, input, select, textarea", sheet).filter(Boolean)], band) ?? top(spot, keep, band) ?? spot[1];
    const low = at + height / 2 > innerHeight / 2;
    //: The newest nearest the edge the box is held by.
    const newest = cards.reduce((a, b) => ((b.toastBorn || 0) > (a.toastBorn || 0) ? b : a));
    if (!box.contains(document.activeElement) && newest !== (low ? box.lastElementChild : box.firstElementChild)) box[low ? "append" : "prepend"](newest);
    box.dataset.placed = low ? "foot" : "head";
    box.style.top = low ? "auto" : `${at}px`;
    box.style.bottom = low ? `${innerHeight - at - height}px` : "auto";
    return true;
  }

  //: A phone's notice held at the top is under the open sheet's title and Close, not on them, unless what is in use is
  //: there: for its whole life the sheet could not be closed by its own button.
  function underHead(box, modal) {
    const card = rect([...box.children].find((el) => el.getClientRects().length));
    const shut = rect(modal?.querySelector(".sheet-close") || modal?.querySelector("button")); // a headless page starts with its Back
    if (!card || !shut || !over(card, shut)) return;
    const to = shut[3] + GAP, used = focused();
    if (used && over([card[0], to, card[2], to + card[3] - card[1]], used)) return;
    box.dataset.placed = "head";
    box.style.top = `${to}px`;
    box.style.bottom = "auto";
  }

  //: **A phone's search page is all results**, with no room beside or above them: "3 reminders are due" stood on the first
  //: two for as long as the search was open (L-ui-modernisation-12050). A notice there waits, unseen and with its time
  //: held, until the search closes; so does one while a search field is typed in, on any page. An error or an Undo is about what was just pressed, so it still comes at once.
  function wait(box) {
    const page = document.getElementById("finder-overlay");
    const searching = (page && !page.classList.contains("hidden")) || document.activeElement?.type === "search";
    const on = innerWidth < 600 && Boolean(searching);
    for (const note of box.children) note.classList?.toggle("is-waiting", on && !note.toastUndo && !note.classList.contains("error"));
  }

  function place() {
    const box = document.getElementById("toast-box");
    //: A mouse resting on a toast is about to press it: it is not moved from under the pointer.
    if (!box || (box.matches?.(":hover") && matchMedia("(hover: hover)").matches)) return;
    release(box);
    wait(box);
    if (box.childElementCount && overSheet(box)) {
      window.toastYield?.();
      return hold(box);
    }
    //: A phone's sheet and the tour have their own rules (`toastYield`, `.is-above`); a native dialog has its own box (`toastHost`).
    const modal = dialog();
    const elsewhere = innerWidth < 600 ? modal || document.querySelector("dialog:modal, [data-sheet][role=dialog]") : !modal && document.querySelector("dialog:modal");
    const cards = elsewhere ? [] : [...box.children].map(rect).filter(Boolean);
    if (cards.length) {
      const out = panels();
      const card = beside(box, [0, 1, 2, 3].map((i) => (i < 2 ? Math.min : Math.max)(...cards.map((r) => r[i]))), out);
      const foot = modal ? [] : [...document.querySelectorAll("#status-bar, #bottom-tabs")].map(rect).filter(Boolean);
      const head = modal ? null : rect(document.querySelector("header"));
      const band = [head ? head[3] : GAP, Math.min(innerHeight - (modal ? GAP : 0), ...foot.map((r) => r[1]))];
      //: As wide as the page (a phone's sheet), the panel has no beside: the toast goes above it, where a look tried on
      //: keeps its Apply and Cancel.
      const on = modal ? [] : out.filter((r) => over(card, r));
      const at = on.length ? top(card, on, band) : inSettings(modal, card, band, top(card, keepClear(modal).filter(Boolean), band));
      if (at !== null) anchor(box, at - (card[1] - box.getBoundingClientRect().top));
    }
    window.toastYield?.();
    if (elsewhere) underHead(box, modal);
    hold(box);
  }

  //: Once the frame with the arriving card, or the page that just showed, is painted: read in a frame of its own beside what
  //: the page was drawing, the rects laid all of it out there (75ms of a first Notes at 4x CPU).
  let due = false;
  function soon() {
    if (due) return;
    due = true;
    afterFrames(() => setTimeout(() => {
      due = false;
      place();
    }), 1);
  }

  //: Focus on the toast's own button leaves it where it is.
  const asked = (event) => {
    const box = document.getElementById("toast-box");
    if (!box?.childElementCount || box.contains(event.target)) return;
    soon();
    //: Once more when a panel the press closed has faded out, or the toast stayed beside nothing.
    if (event.type === "click") setTimeout(soon, 400);
  };
  //: And focus that goes nowhere: a menu closing under its own Move to bin fires no focusin, and the toast that had
  //: stepped aside for the row stayed unseen, its Undo out of reach (blind test 2026-12-23, 390).
  document.addEventListener("focusout", (event) => !event.relatedTarget && asked(event));
  //: A menu opened by a press may leave the focus on its button, and a `details` says `toggle`, which does not bubble.
  for (const kind of ["focusin", "click", "toggle"]) document.addEventListener(kind, asked, kind === "toggle");

  //: **The key that reaches a toast** (L-general-3300): Tab writes a tab in an editor, so a toast's Undo could not be
  //: reached from the note being written. The `toast` shortcut lands on the newest toast's first button; the key again,
  //: Escape, or a press on it goes back to where the typing was.
  let from = null;
  const inToast = (el) => el?.closest?.("#toast-box, .toast-host");
  function back() {
    const to = from;
    from = null;
    if (to?.isConnected && inToast(document.activeElement)) to.focus({ preventScroll: true });
  }
  function go() {
    if (inToast(document.activeElement)) return back(), true;
    const note = [...document.querySelectorAll(".toast:not(.is-leaving)")].sort((a, b) => (b.toastBorn || 0) - (a.toastBorn || 0)).find((t) => t.getClientRects().length);
    const button = note?.querySelector(".toast-action, .toast-close");
    if (!button) return false;
    from = document.activeElement;
    button.focus({ preventScroll: true });
    return true;
  }
  document.addEventListener("click", (event) => from && inToast(event.target) && back());
  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || !inToast(event.target)) return;
    event.preventDefault();
    event.stopPropagation();
    back();
    const note = event.target.closest(".toast");
    if (note) dismissToast(note);
  }, true);
  addEventListener("resize", () => document.getElementById("toast-box")?.childElementCount && soon());
  window.toastPlace = Object.assign(soon, { top, go, wait });
})();
