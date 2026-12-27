// sidebar-resize.js: the resizable sidebars (drag or keyboard, remembered per sidebar), the sheet mode a
// phone gives them, and the web panel's own edge. Split out of sheets-selects.js (L-world-class-914): one
// wrapped script, so what only these call stays out of the shared scope; its three exports are below.


// --- resizable sidebars ----------------------------------------------------------
// Both sidebars were a fixed 230px. In the chat list that left about four
// characters of a conversation's name visible, which is no name at all, and
// how much room a sidebar deserves depends on your screen and your titles,
// not on a number picked once.
//
// Drag the edge to resize. The width is remembered per sidebar, and there's a
// keyboard path because a mouse-only control is one that some people simply
// cannot use.

(() => {
  const SIDEBAR_MIN = 170;
  const SIDEBAR_MAX = 520;
  // Per-sidebar starting widths. The chat list carries the most text per row, 
  // a title, then a date/turns/tokens line, so it starts wider than a list of
  // one-word category names.
  const SIDEBAR_DEFAULTS = { "chat-sidebar": 300, sidebar: 260, "doc-sidebar": 260, "skills-sidebar": 300 };
  //: Unsized widths grow with the text (L-general-3132); a dragged one stays in pixels.
  const textScale = () => Math.max(1, prefs.rootPx() / 16);
  const sidebarDefault = (id) => Math.round((SIDEBAR_DEFAULTS[id] || 260) * textScale());

  function sidebarWidth(id) {
    const saved = Number(prefs.get(`sidebarWidth:${id}`));
    //: The bare default counts as unsized: every load used to save it, so nobody's was.
    return saved >= SIDEBAR_MIN && saved !== SIDEBAR_DEFAULTS[id] ? saved : sidebarDefault(id);
  }

  // Below this the layout stacks into one column and there is no column to size.
  //
  // **Moved from 720 to 820** (UI_MODERNISATION_PLAN.md Phase 9, band 3: an
  // iPad in portrait is 768 or 810 CSS px). The number has to move here and in
  // the stylesheet together, and this is the half that is easy to forget:
  // `applySidebarWidth` writes an inline `grid-template-columns` when the
  // layout is *not* stacked, and an inline style beats a media query, so a CSS
  // breakpoint at 820 with this constant left at 720 would have left every
  // width from 721 to 819 silently two-column with a stylesheet that said
  // otherwise. Verified at 721, 780 and 819 after the move.
  const STACKED_LAYOUT = "(max-width: 819.98px)";

  //: **A fold ends the peek under the pointer** (L-documents-1548): the toggle sits inside the aside, so a pointer
  //: resting on it after the click matched `:hover` at once and the 260px flyout stood over the title it had just
  //: made room for. The aside takes no pointer for the moment (`.sidebar-peek-held`), so the page under it is the
  //: hover target; the first move of 8px or more gives the hover peek back.
  function holdPeekOff(aside, event) {
    aside.classList.add("sidebar-peek-held");
    const release = (move) => {
      if (Math.hypot(move.clientX - event.clientX, move.clientY - event.clientY) < 8) return;
      aside.classList.remove("sidebar-peek-held");
      document.removeEventListener("pointermove", release);
    };
    document.addEventListener("pointermove", release);
  }

  function layoutIsStacked() {
    return window.matchMedia(STACKED_LAYOUT).matches;
  }

  //: The most of the window a sidebar may take. Reported directly: "the ui
  //: needs to seemlessly adapt and perfect itself on any resolution and not
  //: just be squashed but still fit somehow."
  //:
  //: Measured before this existed: the sidebar was its saved pixel width at
  //: *every* viewport: 260px at 1920 (14% of the window, fine) and 260px at
  //: 820 (32%, leaving the notes column 459px). The sidebar never gave up a
  //: pixel, so the content absorbed the entire difference. That is the
  //: "squashed but still fit somehow" feeling, and its cause is a stored
  //: absolute width applied to a relative space.
  //:
  //: A stylesheet `clamp()` cannot fix it: the width is written as an inline
  //: `grid-template-columns` on the parent (below), and an inline style beats
  //: every rule. So the cap belongs here, where the number is decided.
  const SIDEBAR_VIEWPORT_SHARE = 0.24;

  //: The iPad-landscape band (UI_MODERNISATION_PLAN.md Phase 9, 820-1100).
  //:
  //: The share above is a ratio, and a ratio alone gets this band wrong in
  //: both directions: 24% of 1024 is 246px, which is a desktop sidebar on a
  //: tablet, and 24% of 820 is 197px, which is a different sidebar again on
  //: the same device held the other way. A band is supposed to look like one
  //: design, so this one names an absolute ceiling instead: 12rem, the width
  //: at which a category name and a conversation title still read.
  //:
  //: It has to live here rather than in the stylesheet. The sidebar's width is
  //: written as an inline `grid-template-columns` on the parent (see
  //: applySidebarWidth below), and an inline style beats every rule in every
  //: file, media query or not. A `clamp()` in CSS would have looked correct,
  //: passed review, and done nothing at all.
  const SIDEBAR_TABLET_MAX = 192;
  const SIDEBAR_TABLET_BAND = "(min-width: 820px) and (max-width: 1099.98px)";

  //: What the sidebar may actually occupy right now, the user's own width
  //: where there is room for it, less where there is not, never below the
  //: floor a category name needs to stay readable.
  function sidebarFittedWidth(saved) {
    const cap = Math.max(SIDEBAR_MIN, Math.round(window.innerWidth * Math.min(0.34, SIDEBAR_VIEWPORT_SHARE * textScale())));
    const banded = window.matchMedia(SIDEBAR_TABLET_BAND).matches ? Math.min(cap, SIDEBAR_TABLET_MAX) : cap;
    //: The saved width is at 16px text; larger text widens it with the names in it (L-general-3132).
    return Math.min(Math.round(saved * textScale()), banded);
  }

  //: The skill logs sidebar sits *after* `main` in `.skills-split`
  //: (INBOX 430), where every other resizable sidebar sits before it in its
  //: own grid: a template written "column, then 1fr" put the width where the
  //: content should stretch and the content where the sidebar should sit,
  //: which is why this set exists rather than reading DOM order at call time
  //: (an aside mid-resize is not necessarily still where it started).
  const RIGHT_SIDE_SIDEBARS = new Set(["skills-sidebar"]);

  function applySidebarWidth(aside, width, { remember = true } = {}) {
    const clamped = Math.min(Math.max(Math.round(width), SIDEBAR_MIN), SIDEBAR_MAX);
    // **The user's choice is stored, the fitted width is applied**, and the
    // split matters: storing the fitted one would mean dragging a window
    // narrow permanently shrank a preference the user set on a wide screen,
    // with no way to notice it had happened. Widening the window restores it.
    // `remember: false` is for the re-fit on resize, which is the app
    // reacting rather than the user choosing.
    //: The unsized width is kept as none, so it goes on following the text size.
    if (remember) prefs.set(`sidebarWidth:${aside.id}`, clamped === sidebarDefault(aside.id) ? "" : `${clamped}`);
    aside.style.setProperty("--saved-width", `${clamped}px`);
    //: The documents list as focus mode's side panel is not a grid column, so
    //: its width is the page's own property (INBOX 1408): one number, the one
    //: the windowed editor's grip sets, held to 40vw as the stylesheet holds it.
    if (aside.id === "doc-sidebar") aside.closest("#tab-documents")?.style.setProperty("--doc-focus-sidebar-w", `min(${clamped}px, 40vw)`);

    if (layoutIsStacked()) {
      aside.parentElement.style.removeProperty("grid-template-columns");
      return clamped;
    }

    const onRight = RIGHT_SIDE_SIDEBARS.has(aside.id);
    const rail = "48px";
    const fitted = `${sidebarFittedWidth(clamped)}px`;
    //: `--saved-width` is what the peek opens to, so beside a grid it is the fitted width the sidebar
    //: has when pinned open, not the stored choice: the chats peek came out 358 against an open 346
    //: at 1440 (owner bug 6 on #257). Stacked layouts keep the clamped choice set above.
    aside.style.setProperty("--saved-width", fitted);
    if (aside.classList.contains("sidebar-collapsed")) {
      aside.parentElement.style.gridTemplateColumns = onRight
        ? `minmax(0, 1fr) ${rail}`
        : `${rail} minmax(0, 1fr)`;
    } else {
      aside.parentElement.style.gridTemplateColumns = onRight
        ? `minmax(0, 1fr) ${fitted}`
        : `${fitted} minmax(0, 1fr)`;
    }
    return clamped;
  }

  //: Re-fit every sidebar as the window changes size, not only when it crosses
  //: the one stacking breakpoint below. Without this the cap above would apply
  //: at load and then go stale the moment anyone resized a window, which is
  //: the normal way a desktop app is used, and exactly the case the report was
  //: about. `remember: false`: this is not the user choosing a width.
  //: A job in the one resize phase (prefs.js `onViewportResize`, L-ui-modernisation-399): a write with no layout
  //: read of its own, run once a frame after every job's reads. It was a 120ms timer, 83 to 136ms a run of eight
  //: resizes on Notes at 4x, dirtying the layout the next listener's read then forced.
  onViewportResize({
    write: () => {
      for (const id of ["sidebar", "chat-sidebar", "doc-sidebar", "skills-sidebar"]) {
        const aside = $(id);
        if (aside?.dataset.resizable) {
          applySidebarWidth(aside, sidebarWidth(id), { remember: false });
        }
      }
    },
  });

  // Rotating a phone, or dragging a desktop window narrow, crosses the
  // threshold without reloading: so re-decide then too.
  // Rotating a phone, or dragging a desktop window narrow, crosses a band
  // boundary without reloading, so both boundaries re-decide the width. The
  // tablet band is listed with the stacking one because forgetting it is
  // exactly the failure the band exists to prevent: an iPad turned from
  // portrait to landscape would come back with the portrait sheet's width.
  for (const query of [STACKED_LAYOUT, SIDEBAR_TABLET_BAND]) {
    window.matchMedia(query).addEventListener("change", () => {
      applySidebarSheetMode(layoutIsStacked());
      for (const id of SIDEBAR_IDS) {
        const aside = document.getElementById(id);
        if (aside?.dataset.resizable) {
          applySidebarWidth(aside, sidebarWidth(id), { remember: false });
        }
      }
    });
  }

  // --- the sidebars, as sheets (Phase 9, bands 3 and 4) -------------------------
  // Stacked, a sidebar used to sit *above* the content: at 390 the Notes
  // categories card was 48px of chrome before the first note and the chat list
  // was 99px before the first message, and on a tablet in portrait it is worse
  // because there is more of it. A panel you are not using should not cost the
  // panel you are using any height at all.
  //
  // So below 820 the three sidebars leave the flow and become sheets that slide
  // in from the left, over the content, with a rail left showing that carries
  // the collapse toggle they already have. No new control, no new gesture: the
  // button that opens and closes a sidebar on a desktop opens and closes the
  // sheet on a tablet.
  //
  // The state is a class of its own rather than a reuse of `.sidebar-collapsed`,
  // and the reason is worth writing down. `.sidebar-collapsed` means something
  // specific on a desktop, a 48px rail with a hover-peek, and it carries
  // `width: 48px !important` plus a `:hover` rule at higher specificity that
  // re-expands it. Reusing it here would mean fighting two `!important`
  // declarations from a later block, and a touch-hold would have triggered the
  // hover-peek. Instead the desktop classes are taken off while stacked and put
  // back on the way out, so none of those rules apply and there is nothing to
  // fight.
  const SIDEBAR_IDS = ["sidebar", "chat-sidebar", "doc-sidebar", "skills-sidebar"];

  function eachSidebar(fn) {
    for (const id of SIDEBAR_IDS) {
      const aside = document.getElementById(id);
      if (aside) fn(aside, id);
    }
  }

  //: **A parked sidebar cannot be reached** (AI16, SH19: the off-canvas chat and
  //: category sheets stayed in the Tab order and the accessibility tree, their
  //: rows and a button 84 px past the viewport). Below 600 a sidebar that is not
  //: open is `inert`; above it the sidebar is a rail. Every open and close goes
  //: through `setSidebarSheet`, so no observer has to watch the class.
  const SIDEBAR_PHONE = "(max-width: 599.98px)";
  function syncSidebarInert() {
    const phone = window.matchMedia(SIDEBAR_PHONE).matches;
    eachSidebar((aside) => { aside.inert = phone && !aside.classList.contains("sidebar-sheet-open"); });
  }
  function setSidebarSheet(aside, open) {
    aside.classList.toggle("sidebar-sheet-open", open);
    //: The page's own button hides under the drawer by this class: a `body:has()` is matched again on every DOM change.
    document.body.classList.toggle("sidebar-drawer-open", Boolean(document.querySelector(".sidebar-sheet-open")));
    syncSidebarInert();
    //: Over a phone's page it is a dialog: it says so, and the focus goes in, not left on the button it covers.
    const dialog = open && window.matchMedia(SIDEBAR_PHONE).matches;
    if (!dialog && aside.getAttribute("role") !== "dialog") return open;
    const say = { role: "dialog", "aria-modal": "true", "aria-label": SIDEBAR_RAIL_NAMES[aside.id] };
    for (const [name, value] of Object.entries(say)) dialog ? aside.setAttribute(name, value) : aside.removeAttribute(name);
    //: What it covers cannot be tabbed to; a tap there still closes it (the press lands on the layout).
    for (const under of aside.parentElement.children) {
      if (under === aside || under.inert === dialog) continue;
      if (dialog) under.dataset.underSheet = "";
      else if (!("underSheet" in under.dataset)) continue;
      else delete under.dataset.underSheet;
      under.inert = dialog;
    }
    if (dialog) aside.querySelector(".sidebar-collapse-toggle")?.focus({ preventScroll: true });
    return open;
  }

  function applySidebarSheetMode(stacked) {
    eachSidebar((aside) => {
      if (stacked) {
        // Remember the desktop state exactly once, so a second call inside the
        // band cannot record "not collapsed" over the user's real preference.
        const entering = aside.dataset.deskCollapsed === undefined;
        if (entering) {
          aside.dataset.deskCollapsed = aside.classList.contains("sidebar-collapsed") ? "1" : "";
        }
        aside.classList.remove("sidebar-collapsed");
        aside.parentElement?.classList.remove("layout-sidebar-collapsed");
        // A sheet opens closed. Arriving with the content already covered is
        // the failure a sheet exists to avoid. Only on arrival: every surface
        // build re-runs this (initResizableSidebars' wire), and a late build
        // (the documents surface on a slow runner) shut a sheet the user had
        // just opened, so phonedocs.js failed on CI about half the runs.
        if (entering) setSidebarSheet(aside, false);
      } else {
        setSidebarSheet(aside, false);
        if (aside.dataset.deskCollapsed) {
          aside.classList.add("sidebar-collapsed");
          aside.parentElement?.classList.add("layout-sidebar-collapsed");
        }
        delete aside.dataset.deskCollapsed;
      }
    });
  }

  // --- the dismissal every sheet keeps, wherever it is built -------------------
  // UI_MODERNISATION_PLAN.md Phase 11. `openSheet` builds a modal bottom sheet
  // out of nothing and owns its own listeners for the life of that one overlay.
  // The two sheets that predate it are a different object: an element that is
  // already on the page and *becomes* a sheet inside a band (the three sidebars
  // below 600, the graph's popup at the bottom of the map). Those cannot be built
  // by `openSheet` without losing what each was built for, and the reason is
  // written in DESIGN.md's index rather than rediscovered: the sidebar sheet
  // keeps a rail on screen with its own opener on it, which is the way back, and
  // the graph's is deliberately not modal, because the map it came from has to
  // stay visible for the sheet to have an origin.
  //
  // What they must share is the *dismissal*, which is the half a hand-built sheet
  // always gets wrong: Escape, a press outside, and the focus going back to the
  // control that opened it. This is that half, in one place, so a third in-place
  // sheet inherits all three rather than inventing them.
  //
  // Captured, both of them, which is the one behavioural change this extraction
  // makes: the sidebar sheet's Escape was a bubbling listener, so any handler
  // bound further down the page that stops an Escape took it first. `openSheet`
  // has always captured for exactly that reason.
  //
  // What a row opened over the sheet (its ⋯ actions, a question, a picker, the notice with Undo) is not the page behind:
  // a press in it, or its own Escape, used to shut the list under it and leave the focus nowhere.
  function wireInPlaceSheetDismissal({ find, close }) {
    const over = ".modal-overlay, .sheet-overlay, .action-menu, dialog";
    const covered = () => [...document.querySelectorAll(over)].some((el) => el.checkVisibility({ visibilityProperty: true }) && !el.matches(".sheet-leaving")); // a shut Settings keeps its box
    document.addEventListener("keydown", (event) => {
      if (event.key !== "Escape") return;
      const open = find();
      if (!open || covered()) return;
      event.stopPropagation();
      //: The first Escape clears a search with words in it: the browser cleared it as the list shut and said no `input`.
      const field = event.target;
      if (field.type === "search" && field.value) {
        field.value = "";
        return field.dispatchEvent(new Event("input"));
      }
      close(open);
    }, true);
    document.addEventListener("pointerdown", (event) => {
      const open = find();
      if (!open || open.contains(event.target) || event.target.closest(`${over}, #toast-box`)) return;
      close(open);
    }, true);
  }

  // Escape closes an open sheet, and a tap on the content behind it does too.
  // Both are what a sheet means; without them the only way back is the rail,
  // which is the half of the panel the sheet is covering.
  function initSidebarSheetDismissal() {
    wireInPlaceSheetDismissal({
      find: () => document.querySelector(".sidebar-sheet-open"),
      close: (open) => {
        setSidebarSheet(open, false);
        //: The rail's own button is the opener, so focus goes back to it: the
        //: same contract `openSheet`'s `returnFocus` keeps.
        const opener = open.querySelector(".sidebar-collapse-toggle");
        opener?.setAttribute("aria-expanded", "false");
        opener?.focus();
        //: Below 600 that toggle is off the page with the shut sheet, and the head's `.phone-sidebar-opener` stands for it.
        const phoneOpener = open.id
          ? document.querySelector(`.phone-sidebar-opener[aria-controls="${CSS.escape(open.id)}"]`)
          : null;
        if (phoneOpener) {
          phoneOpener.setAttribute("aria-expanded", "false");
          phoneOpener.focus(); // off the page above 600, where this does nothing
        }
      },
    });
  }

  //: The name a folded sidebar shows on its rail (see makeSidebarResizable).
  const SIDEBAR_RAIL_NAMES = {
    sidebar: "Categories",
    "chat-sidebar": "Chats",
    "doc-sidebar": "Documents",
    "skills-sidebar": "Skill logs",
  };

  //: A resize grip says its value (WCAG 4.1.2: a focusable separator requires
  //: `aria-valuenow`). Read by an observer, so every way of resizing reports it.
  //: `max` is a number, or a function where the room beside the panel decides it.
  function trackSeparatorValue(handle, panel, min, max, axis = "width") {
    handle.setAttribute("aria-valuemin", min);
    //: A horizontal separator (the code editor's output panel) reports its height.
    const tall = axis === "height";
    const size = () => (tall ? panel.getBoundingClientRect().height : panel.getBoundingClientRect().width);
    //: At setup the most is not asked for: the function reads a box.
    const write = (px, most = Math.round(max.call?.() ?? max)) => {
      const now = Math.round(px);
      if (!now) return; // hidden or folded away: keep the last real value
      handle.setAttribute("aria-valuemax", most);
      handle.setAttribute("aria-valuenow", Math.min(Math.max(now, min), most));
      handle.setAttribute("aria-valuetext", `${now} pixels ${tall ? "tall" : "wide"}`);
    };
    //: The observer's first delivery reports the width before the first paint, so the grip's setup reads no box (a read there forced a layout of the whole page, 110 ms on the Documents cold open, L-documents-106).
    if (typeof ResizeObserver !== "function") write(size() || min);
    else {
      write(min, max.call ? min : max);
      new ResizeObserver((entries) => {
        const box = entries[entries.length - 1].borderBoxSize?.[0];
        write((tall ? box?.blockSize : box?.inlineSize) ?? size());
      }).observe(panel);
    }
  }

  //: One grip drag, for every grip (sidebars, the web panel, the notes rail, the
  //: diagram split, the prose panel, the code run panel): `move` takes each
  //: pointermove, `after` runs once at the end. A drag whose release never
  //: arrived (over a webview edge, a blur, the grip redrawn under the press)
  //: once left `body.resizing-sidebar` and the move listener live, the cursor
  //: stuck on col-resize (INBOX 1921 q, 1922 k). So: one drag at a time, the
  //: grip captures the pointer, and it ends on release, cancel, lost capture,
  //: blur, Escape, the grip leaving the page, or a move with no button held.
  trackSeparatorValue.drag = (move, after, event) => {
    trackSeparatorValue.drag.end?.();
    const grip = event?.currentTarget;
    try { grip?.setPointerCapture(event.pointerId); } catch { /* a synthetic press has no live pointer */ }
    document.body.classList.add("resizing-sidebar");
    const step = (e) => (e.buttons === 0 || (grip && !grip.isConnected) ? end() : move(e));
    //: Escape ends the drag and goes no further: it also closed the ER builder underneath (L-ui-modernisation-502).
    const esc = (e) => {
      if (e.key !== "Escape") return;
      e.stopPropagation();
      e.preventDefault();
      end();
    };
    const ENDS = ["pointerup", "pointercancel", "blur"];
    const end = () => {
      trackSeparatorValue.drag.end = null;
      document.body.classList.remove("resizing-sidebar");
      window.removeEventListener("pointermove", step);
      for (const kind of ENDS) window.removeEventListener(kind, end);
      window.removeEventListener("keydown", esc, true);
      grip?.removeEventListener("lostpointercapture", end);
      after?.();
    };
    trackSeparatorValue.drag.end = end;
    window.addEventListener("pointermove", step);
    for (const kind of ENDS) window.addEventListener(kind, end);
    window.addEventListener("keydown", esc, true);
    grip?.addEventListener("lostpointercapture", end);
  };

  function makeSidebarResizable(aside) {
    if (!aside || aside.dataset.resizable) return;
    aside.dataset.resizable = "1";
    applySidebarWidth(aside, sidebarWidth(aside.id));

    const handle = document.createElement("div");
    handle.className = "sidebar-resize";
    // A real slider: screen readers announce it, and arrows resize it.
    handle.setAttribute("role", "separator");
    handle.setAttribute("aria-orientation", "vertical");
    handle.setAttribute("tabindex", "0");
    handle.setAttribute("aria-label", "Resize the sidebar: arrow keys, or drag");
    aside.appendChild(handle);
    trackSeparatorValue(handle, aside, SIDEBAR_MIN, SIDEBAR_MAX);

    const collapseBtn = document.createElement("button");
    collapseBtn.className = "sidebar-collapse-toggle";
    // Sentence case (DESIGN.md copy rules), and a name that is not the
    // whitespace between the three icons (INBOX 424).
    collapseBtn.type = "button";
    collapseBtn.title = "Hide or show the sidebar";
    collapseBtn.setAttribute("aria-label", "Hide or show the sidebar");
    //: A region toggle says whether its region is open (L-ui-modernisation-351); the first click replays a saved fold.
    collapseBtn.setAttribute("aria-expanded", "true");
    collapseBtn.setAttribute("aria-controls", aside.id);
    //: A flex button, so the markup carries no whitespace between its icons.
    collapseBtn.innerHTML = `<svg class="icon-expanded" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M9 3v18"/></svg><svg class="icon-collapsed" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M15 3v18"/></svg><i class="ph ph-push-pin icon-peek" aria-hidden="true"></i>`;
    //: The peek's icon is a pin, "keep it open": it was drawn as a bell, the
    //: notifications glyph (INBOX 432).
    collapseBtn.addEventListener("click", (event) => {
      // Stacked, this same button is the sheet's opener. The desktop classes
      // are not applied in that band (applySidebarSheetMode takes them off), so
      // toggling them here would put back exactly the rules the sheet was built
      // to avoid fighting.
      if (layoutIsStacked()) {
        const open = setSidebarSheet(aside, !aside.classList.contains("sidebar-sheet-open"));
        collapseBtn.setAttribute("aria-expanded", open);
        return;
      }
      const width = sidebarWidth(aside.id); // read before the fold: its text size settled the folded page (86ms at 4x)
      const folded = aside.classList.toggle("sidebar-collapsed");
      collapseBtn.setAttribute("aria-expanded", String(!folded));
      if (folded && event.detail > 0) holdPeekOff(aside, event);
      aside.parentElement.classList.toggle("layout-sidebar-collapsed", folded);
      //: Remembered, like its width (INBOX 432: a reload unfolded it).
      try {
        prefs.set(`sidebarCollapsed:${aside.id}`, folded ? "1" : "0");
      } catch {
        /* storage blocked: this session only */
      }

      // The grid column, for whichever side this sidebar is on (INBOX 430):
      // routed through applySidebarWidth so the left/right branch lives in one
      // place rather than being re-decided here, which is how a right-side
      // sidebar's collapse used to put its rail column on the wrong edge.
      applySidebarWidth(aside, width, { remember: false });
    });
    // First in flow so it can stick with Notes' sticky head (INBOX 1311).
    if (aside.id === "sidebar") aside.prepend(collapseBtn);
    else aside.appendChild(collapseBtn);
    let foldedBefore = false;
    try {
      foldedBefore = prefs.get(`sidebarCollapsed:${aside.id}`, null) === "1";
    } catch {
      /* storage blocked */
    }
    if (foldedBefore && !layoutIsStacked() && !aside.classList.contains("sidebar-collapsed")) collapseBtn.click();
    //: A panel with nothing in it yet rests folded (L-ui-modernisation-6966); the reader's own press is remembered and wins.
    aside.restFolded = (folded) => {
      const key = `sidebarCollapsed:${aside.id}`;
      if (layoutIsStacked() || prefs.get(key, null) !== null || aside.classList.contains("sidebar-collapsed") === folded) return;
      collapseBtn.click();
      prefs.remove(key);
    };

    //: What a folded sidebar shows (INBOX 425, the owner: the collapsed
    //: sidebars were "white plain"). A 48px column with one button in it read
    //: as an empty panel rather than as the sidebar, put away. Its name, set
    //: sideways under the button, says which sidebar it is and is a second way
    //: to open it; the same recipe as the skill logs' folded column.
    const railName = SIDEBAR_RAIL_NAMES[aside.id];
    if (railName) {
      const rail = document.createElement("button");
      rail.type = "button";
      rail.className = "sidebar-rail-name";
      rail.textContent = railName;
      rail.title = `Show ${railName.toLowerCase()}`;
      rail.tabIndex = -1; // the toggle above is the keyboard's way in
      rail.addEventListener("click", () => collapseBtn.click());
      aside.appendChild(rail);
    }

    //: A right-side sidebar's handle sits on its *left* edge (the one
    //: touching `main`, see the CSS override next to `.sidebar-resize`), so
    //: the same rightward drag that widens a left-side sidebar narrows one on
    //: the right: the pointer is moving away from the content either way, but
    //: which direction "away" is depends on which side the content is on.
    const onRight = RIGHT_SIDE_SIDEBARS.has(aside.id);
    const startDrag = (event) => {
      event.preventDefault();
      const startX = event.clientX;
      const startWidth = aside.getBoundingClientRect().width;
      trackSeparatorValue.drag((e) => {
        const delta = e.clientX - startX;
        applySidebarWidth(aside, startWidth + (onRight ? -delta : delta));
      }, null, event);
    };
    handle.addEventListener("pointerdown", startDrag);

    handle.addEventListener("keydown", (event) => {
      const step = event.shiftKey ? 40 : 12;
      const current = aside.getBoundingClientRect().width;
      // Same reasoning as the drag: Left/Right name a screen direction, and
      // which way that grows a right-side sidebar is the mirror of a left one.
      const grow = onRight ? "ArrowLeft" : "ArrowRight";
      const shrink = onRight ? "ArrowRight" : "ArrowLeft";
      if (event.key === shrink) {
        event.preventDefault();
        applySidebarWidth(aside, current - step);
      } else if (event.key === grow) {
        event.preventDefault();
        applySidebarWidth(aside, current + step);
      } else if (event.key === "Home") {
        event.preventDefault();
        applySidebarWidth(aside, sidebarDefault(aside.id)); // back to the default
      }
    });
    // Double-click the handle to reset, the convention everywhere else.
    handle.addEventListener("dblclick", () =>
      applySidebarWidth(aside, sidebarDefault(aside.id))
    );
  }

  function initResizableSidebars() {
    //: Not `$`: a sidebar inside a surface template is wired when its pane is built.
    const wire = () => {
      eachSidebar(makeSidebarResizable);
      applySidebarSheetMode(layoutIsStacked());
      syncSidebarInert();
    };
    wire();
    //: Notes too (owner bug 5 on #257): its sidebar is in the notes surface, so it was wired only by a
    //: later pass, about 10 s after the first Notes open, with no collapse toggle until then and its
    //: width jumping from the stylesheet's 245 to the stored 260.
    for (const name of ["notes", "documents", "chat", "library"]) onSurface(name, wire);
    onSurface("chat", () => makeWebPanelResizable($("web-panel")));
    window.matchMedia(SIDEBAR_PHONE).addEventListener("change", syncSidebarInert);
    initSidebarSheetDismissal();
  }

  // The Notes sidebar used to mirror `main`'s height into its own `min-height`
  // via a ResizeObserver watching `main`. That's exactly backwards for a grid
  // row with `align-items: stretch`: setting the sidebar's height taller grows
  // the shared row, which stretches `main` to fill it, which re-fires the
  // observer with a bigger `main.offsetHeight`, an unbounded feedback loop
  // (reported as the sidebar "continuously expanding"). The chat sidebar never
  // needed this: it just sets `height: 100%` and lets the grid resolve it (see
  // `#chat-sidebar` in style.css). Removed here too: `.layout`'s own
  // `align-items: stretch` plus the `min-height: var(--page-sticky-h)` floor in
  // style.css already produces the right height with no JS and nothing to loop.

  // The web panel (§36G) isn't a grid column like the three sidebars above, it
  // is a flex sibling of #chat-main inside <main>, sized by `flex-basis:
  // clamp(19rem, 30%, 26rem)` (see style.css). That clamp is a considered
  // default, not a placeholder, it keeps the column readable without a drag , 
  // so unlike the sidebars, this only overrides it once the user actually asks
  // to, and "reset" removes the inline style entirely rather than reapplying a
  // remembered default. Below WEB_PANEL_NARROW the panel takes the whole of
  // <main> (see the media query in style.css); an inline flex-basis would beat
  // that stylesheet rule regardless of the media query; so it stays suppressed
  // there and comes back once the window is wide enough again.
  const WEB_PANEL_MIN = 280;
  const WEB_PANEL_MAX = 900;
  const WEB_PANEL_NARROW = "(max-width: 1100px)";

  function webPanelIsNarrow() {
    return window.matchMedia(WEB_PANEL_NARROW).matches;
  }

  //: The widest the panel may be is also bounded by the conversation beside
  //: it. `innerWidth * 0.6` alone let the panel take 864px of a 1440 window
  //: whose <main> is about 1,100px, which left the chat 210px wide with its
  //: composer folded into a column (measured, `scratchpad/ui-sweeps/webpanel.js`).
  const WEB_PANEL_CHAT_MIN = 360;

  function webPanelMaxWidth(panel) {
    const main = panel.parentElement;
    const room = main ? main.getBoundingClientRect().width - WEB_PANEL_CHAT_MIN : Infinity;
    return Math.max(WEB_PANEL_MIN, Math.min(WEB_PANEL_MAX, window.innerWidth * 0.6, room));
  }

  function applyWebPanelWidth(panel, width) {
    const clamped = Math.min(Math.max(Math.round(width), WEB_PANEL_MIN), webPanelMaxWidth(panel));
    try {
      prefs.set("webPanelWidth", String(clamped));
    } catch {
      /* blocked storage: the width holds for this session */
    }
    if (webPanelIsNarrow()) {
      panel.style.removeProperty("flex");
      panel.style.removeProperty("width");
    } else {
      // 0 0 prevents flex shrinkage so the drag math stays pixel-perfect
      panel.style.flex = `0 0 ${clamped}px`;
      panel.style.width = `${clamped}px`;
    }
    return clamped;
  }

  function resetWebPanelWidth(panel) {
    prefs.remove("webPanelWidth");
    panel.style.removeProperty("flex");
    panel.style.removeProperty("width");
  }

  window.matchMedia(WEB_PANEL_NARROW).addEventListener("change", () => {
    const panel = $("web-panel");
    if (!panel?.dataset.resizable) return;
    const saved = Number(prefs.get("webPanelWidth"));
    if (Number.isFinite(saved) && saved >= WEB_PANEL_MIN && !webPanelIsNarrow()) {
      panel.style.flex = `0 0 ${saved}px`;
      panel.style.width = `${saved}px`;
    } else {
      panel.style.removeProperty("flex");
      panel.style.removeProperty("width");
    }
  });

  function makeWebPanelResizable(panel) {
    if (!panel || panel.dataset.resizable) return;
    panel.dataset.resizable = "1";

    const saved = Number(prefs.get("webPanelWidth"));
    if (Number.isFinite(saved) && saved >= WEB_PANEL_MIN) applyWebPanelWidth(panel, saved);

    const handle = document.createElement("div");
    handle.className = "sidebar-resize web-panel-resize";
    handle.setAttribute("role", "separator");
    handle.setAttribute("aria-orientation", "vertical");
    handle.setAttribute("tabindex", "0");
    handle.setAttribute("aria-label", "Resize the web panel, arrow keys, or drag");
    panel.appendChild(handle);
    trackSeparatorValue(handle, panel, WEB_PANEL_MIN, () => webPanelMaxWidth(panel));

    const startDrag = (event) => {
      event.preventDefault();
      const startX = event.clientX;
      const startWidth = panel.getBoundingClientRect().width;
      // The panel sits to the *right* of the conversation, so dragging the
      // handle left (a negative clientX delta) is what widens it, the mirror
      // image of the sidebars, whose handle is on their trailing (right) edge.
      trackSeparatorValue.drag((e) => applyWebPanelWidth(panel, startWidth - (e.clientX - startX)), null, event);
    };
    handle.addEventListener("pointerdown", startDrag);

    handle.addEventListener("keydown", (event) => {
      const step = event.shiftKey ? 40 : 12;
      const current = panel.getBoundingClientRect().width;
      // Same mirrored direction as the drag: ArrowLeft widens, ArrowRight narrows.
      if (event.key === "ArrowLeft") {
        event.preventDefault();
        applyWebPanelWidth(panel, current + step);
      } else if (event.key === "ArrowRight") {
        event.preventDefault();
        applyWebPanelWidth(panel, current - step);
      } else if (event.key === "Home") {
        event.preventDefault();
        resetWebPanelWidth(panel);
      }
    });
    handle.addEventListener("dblclick", () => resetWebPanelWidth(panel));
  }

  Object.assign(window, { initResizableSidebars, setSidebarSheet, trackSeparatorValue, webPanelIsNarrow });
})();
