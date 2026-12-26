// navigation-scroll.js: notes sub-tabs and scroll-to-top, out of navigation.js (L-world-class-914 size cap).
// Classic script, loaded right after navigation.js, so top-level order is unchanged.

function initNotesSubtabs() {
  const strip = document.getElementById("notes-subtabs");
  if (!strip || strip.dataset.ready) return;
  strip.dataset.ready = "1";
  strip.addEventListener("click", (event) => {
    const section = event.target.closest("button[data-section]")?.dataset.section;
    if (section) showNotesSection(section);
    //: With a keyboard, Capture opens ready to type: left on the tab, the first words ran single-key shortcuts.
    //: Not on touch, where it would raise the on-screen keyboard over the form.
    //: In the next frame, whose layout it is: in the press it laid the page out twice (317ms at 4x, L-general-4818).
    if (section === "capture" && matchMedia("(pointer: fine)").matches) afterFrames(() => activeNotesSection() === "capture" && focusCaptureBox({ unlessTyping: true }), 1);
  });
  strip.addEventListener("keydown", (event) => {
    const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
    if (!step) return;
    event.preventDefault();
    const order = [...strip.querySelectorAll("button[data-section]")].map((b) => b.dataset.section);
    const index = order.indexOf(activeNotesSection());
    showNotesSection(order[(index + step + order.length) % order.length], { focus: true });
  });
  showNotesSection(activeNotesSection());
}

//: The Library's strip: one Tab stop (the selected tab), the arrows, Home and End move between tabs like the top bar (L-general-882).
//: The strip is markup of a lazy surface, so both listeners sit on the document; a click, however it came (`.click()` from a link included), moves the stop to its tab.
document.addEventListener("click", (event) => {
  const strip = event.target.closest?.("#library-subtabs"), hit = event.target.closest('[role="tab"]');
  if (strip && hit) strip.querySelectorAll('[role="tab"]').forEach((b) => (b.tabIndex = b === hit ? 0 : -1));
}, true);
document.addEventListener("keydown", (event) => {
  const strip = event.target.closest?.("#library-subtabs");
  const all = strip ? [...strip.querySelectorAll('[role="tab"]')] : [];
  const at = all.indexOf(document.activeElement);
  const to = { ArrowRight: at + 1, ArrowLeft: at - 1, Home: 0, End: all.length - 1 }[event.key];
  if (at < 0 || to === undefined) return;
  event.preventDefault();
  const next = all[(to + all.length) % all.length];
  next.click();
  next.focus();
});

// The Notes tab's bin, activity and tag panels are gone (§36G).
//
// Each of them had a second implementation in the Library, the same list,
// the same controls: and the bin's two could disagree about what was in it,
// because each fetched its own. Three surfaces, three render functions, three
// blocks of markup and a `showPanel` that hid whichever two you were not
// looking at, all replaced by a filter chip on a screen built for exactly
// this. The last thing the panel could do that the Library could not was show
// a binned note in full; `openBinnedNote` above is that, and it is the reason
// this could finally go.
//
// This is the first surface this project has *removed* rather than added.

// The element that actually scrolls (§36A). The window no longer does, the
// visible .tab-page is its own scroll container, so the scrollbar starts below
// the top bar instead of running behind it.
function scrollingPage() {
  return document.querySelector(".tab-page:not(.hidden)");
}

// --- back-to-top button -----------------------------------------------------------
// Shown on every tab except the graph, where the page itself doesn't scroll
// and the button would just sit on top of the map.
//
// Chat, Notes and Library are special cases, not exclusions: `.tab-page`
// itself never scrolls on any of the three, each uses a flex column with a
// nested real scroll container instead (`#tab-chat`/`#tab-notes
// > .layout > .tab-main`, see 04-chat-dock-appearance.css; `#tab-library`'s
// active `.library-view-section`, see 07-whiteboard-misc.css), so a button
// watching `.tab-page.scrollTop` would see 0 forever and never show, and
// clicking it would scroll an element that never moves. Reported as "the
// back-to-top button doesn't appear in all places it should (like the
// Library)" twice: Notes was fixed first, but the *actual* top-level
// Library tab (Documents/AI Skills/Whiteboards/Image Gallery) turned out to
// have the identical shape and was still missing it. One lookup table, one
// target per tab, rather than a growing pile of hardcoded special cases.
//
// **Chat is excluded too, but for the opposite reason (INBOX 34).** This
// button used to flip into a "jump to the newest message" arrow there,
// reading the same distance-from-bottom `#chat-jump-latest` (the pill
// above the composer) already does. Reported and reproduced: both showed
// at once on a brand-new chat with nothing to scroll, because starting one
// clears `#chat-messages` without firing the scroll/resize event this
// button's own `update()` waits for, leaving whichever state the *previous*
// conversation left it in. Decision: one control in chat, the pill (it is
// already wired to `syncChatJumpLatest`, called right after that clear);
// this button simply never shows there any more rather than needing to be
// kept in sync with a second copy of the same "scrolled away" logic.
const NO_SCROLL_TOP_TABS = new Set(["graph", "chat"]);
const NESTED_SCROLL_TABS = {
  chat: () => $("chat-messages"),
  notes: () => document.querySelector("#tab-notes .layout > .tab-main"),
  // The Whiteboards sub-view pans rather than scrolls (like Graph), so it
  // deliberately returns nothing here, scrollTopTargetEl() then falls
  // back to scrollingPage(), whose scrollTop is always 0 on this tab,
  // which is exactly what keeps the button correctly hidden there.
  //: The open document's own scroller: the editor's `.cm-scroller`, else the preview, else the
  //: textarea fallback, whichever is on screen (the split view has two; the editor leads).
  documents: () => {
    for (const sel of ["#doc-editor .cm-scroller", "#doc-preview", "#doc-content"]) {
      const el = document.querySelector(sel);
      if (el && el.getClientRects().length && el.scrollHeight > el.clientHeight) return el;
    }
    return null;
  },
  library: () => {
    const visible = document.querySelector("#tab-library .library-view-section:not(.hidden)");
    return visible && visible.id !== "library-view-whiteboard" ? visible : null;
  },
};
let scrollTopUpdate;

function scrollTopTargetEl() {
  const tab = prefs.get("activeTab", null) || "dashboard";
  return NESTED_SCROLL_TABS[tab]?.() || scrollingPage();
}

// A content panel can be narrower than the viewport and sit behind its own
// real scrollbar, which a fixed CSS `right` offset doesn't know to clear, 
// and the panel's own box can run taller than the viewport, which a fixed
// CSS `bottom` offset doesn't know to stay above. Reported, more than once
// and on more than one tab (first Library, then screenshotted on Notes'
// "Your notes" and "Ask" sub-tabs): the button overlapping the scrollbar and
// the content beside it, or sitting below the visible fold. Computed here
// instead of in CSS, from the *actual scroll target*'s live
// `getBoundingClientRect()`, the same one `scrollTopTargetEl()` already
// resolves per tab: for every tab but Chat (reparented into `.chat-dock`
// and positioned by its own CSS instead), clamped so the button can never
// end up outside the visible viewport no matter how tall the panel's box
// actually is.
//: On a phone the page's floating New button (`.dock-fab`, z 44) is fixed over
//: the list's foot, at the same right edge, and sat on the half of this button
//: that the panel's own bottom left under it (measured at 390 on Notes: the
//: arrow at y 710 to 754, the fab at 730 to 774, `elementFromPoint` at its
//: centre answered the fab). The button goes one step above the fab instead.
const DOCK_FABS = document.getElementsByClassName("dock-fab");
function aboveDockFab() {
  if (!matchMedia("(max-width: 599.98px)").matches) return 0;
  for (const fab of DOCK_FABS) {
    const r = fab.getBoundingClientRect();
    if (r.width && r.height) return innerHeight - r.top + spacingPx("--space-3", 8);
  }
  return 0;
}

function positionScrollTopForNested(button, tab) {
  // Chat reparents it into .chat-dock (the MutationObserver below), where that
  // container's CSS positions it: inline right/bottom would fight that.
  // Anchored to the scrolling panel, not the window, on every tab: a flat offset from the window's edge put the button
  // on the panel's own scrollbar and the line of text beside it (Notes' "Your notes" and "Ask", reported).
  const panel = tab === "chat" || button.parentElement?.id === "doc-statusbar" ? null : scrollTopTargetEl();
  const rect = panel?.getBoundingClientRect();
  if (!rect) {
    button.style.right = button.style.bottom = "";
    return;
  }
  const margin = 24; // 1.5rem

  // Measured live: 0 for an overlay scrollbar, 15 to 17px for one that takes room (getBoundingClientRect leaves it in).
  const scrollbarClearance = panel.offsetWidth - panel.clientWidth;

  // A right-side element the panel's own edge doesn't already account for, 
  // today only the AI Skills sidebar, sitting *inside* Library's own panel
  // rather than beside it. Notes' sidebar is on the *left*, so it never
  // needs this branch; most panels don't have one at all.
  const rightPanel = document.querySelector("#library-view-skills:not(.hidden) #skills-sidebar");
  const edge = rightPanel ? rightPanel.getBoundingClientRect().left : rect.right;
  //: A document's arrow stands in the margin beside its text (`docArrowRight`, documents-scroll-status.js).
  const right = `${window.docArrowRight?.(edge) || Math.max(margin, innerWidth - edge + margin + scrollbarClearance)}px`;
  if (button.style.right !== right) button.style.right = right;

  const bottom = `${Math.max(margin, innerHeight - Math.min(rect.bottom, innerHeight) + margin, aboveDockFab())}px`;
  //: Only when it moved: an inline-style write invalidates style even when
  //: the value is the same, and this runs on every scroll frame.
  if (button.style.bottom !== bottom) button.style.bottom = bottom;
}

//: **The back-to-top button must never sit on top of a Save button.**
//: Reported with a screenshot of the capture form: the floating button
//: landed over the one irreversible action on the screen, so the control you
//: reached for was not the one you got.
//:
//: This is a geometric test rather than a bigger `bottom` offset, and that is
//: deliberate. The button is `position: fixed` at the bottom-right of the
//: viewport while a form's footer can be at any scroll position and any
//: width, so "raise it by 3rem" is a value that happens to work at the width
//: it was measured at and silently stops working at the next one. Asking, on
//: every scroll and resize, whether the two boxes actually intersect is the
//: only version of this that is a guarantee.
//:
//: Touching counts as covering: the clearance below is the same step the rest
//: of the app puts between two adjacent controls, because the point is that
//: the floating button and the form's Save must never read as one cluster.
//:
//: Only *primary* buttons count. A form footer also holds ghost buttons
//: (Discard, Undo, Extract notes), and hiding the back-to-top control every
//: time one of those drifted underneath would make it flicker in and out on
//: pages that have no problem at all.
//: **Scopes first, then their buttons, and only the scopes on screen.** This
//: runs on every scroll frame while the button shows, and it used to be one
//: descendant selector over the whole document: every button in the app was
//: matched against six scopes, including the hundreds inside the Settings
//: dialog, which is in the DOM and hidden nearly all the time. Traced over a
//: 30-step wheel scroll at 1184x760: this callback was 185ms on the Library
//: and 203ms on Notes, the largest script cost of the scroll. A scope that is
//: not rendered (`getClientRects()` is empty) is skipped before any of its
//: buttons are looked at. And the scopes are found by id and by live
//: class collections, never by a selector: a `querySelectorAll` of the six
//: scopes alone measured 1.5ms a call over the app's 10,700 elements, where
//: the collections below are kept up to date by the engine and cost nothing
//: to walk (15 elements).
const FORM_PRIMARY_SCOPE_IDS = ["capture", "writing-room", "ask"];
const FORM_PRIMARY_SCOPE_CLASSES = ["doc-ai-card", "extract-card", "modal-card", "note-edit-foot"].map((name) =>
  document.getElementsByClassName(name)
);
const FORM_PRIMARY_BUTTON = "button:not(.ghost):not(.icon-only):not(.linklike)";

function formPrimaryButtons() {
  const out = [];
  const take = (scope) => {
    //: Seen, not only boxed: closed, the Settings window is `visibility: hidden`, and its 400 buttons kept the arrow away.
    if (scope?.checkVisibility({ visibilityProperty: true })) out.push(...scope.querySelectorAll(FORM_PRIMARY_BUTTON));
  };
  for (const id of FORM_PRIMARY_SCOPE_IDS) take($(id));
  for (const list of FORM_PRIMARY_SCOPE_CLASSES) for (const scope of list) take(scope);
  return out;
}

//: `--space-3` is declared in rem and wrapped in the density multiplier, so
//: it cannot be read as a pixel count directly. Resolving it through a real
//: element is what makes the clearance track the density setting instead of
//: freezing at one multiplier's value.
//: Cached, because the probe below is a body append: every call forced a
//: whole-document style recalc and layout, and the back-to-top button asked
//: on every scroll frame (traced: 1,732-element recalcs per frame on Notes).
//: A spacing token only moves with the root's text size, density or look,
//: all of which are attributes or inline style on <html>, or with a resize.
const spacingPxCache = new Map();
onViewportResize({ write: () => spacingPxCache.clear() });
//: Only the attributes that can move a spacing token: `data-scrolling` is set on <html> by every scroll gesture, and
//: an unfiltered observer emptied the cache then, so each gesture paid a probe layout (L-general-163).
new MutationObserver(() => spacingPxCache.clear()).observe(document.documentElement, {
  attributes: true,
  attributeFilter: ["style", "class", "data-density", "data-font", "data-simple", "data-mode", "data-chrome", "data-perf"],
});

function spacingPx(name, fallback) {
  if (!spacingPxCache.has(name)) spacingPxCache.set(name, measureSpacingPx(name, fallback));
  return spacingPxCache.get(name);
}

function measureSpacingPx(name, fallback) {
  const probe = document.createElement("div");
  probe.style.cssText = `position:absolute;visibility:hidden;width:var(${name})`;
  document.body.append(probe);
  const px = probe.getBoundingClientRect().width;
  probe.remove();
  return px > 0 ? px : fallback;
}

function coversAFormPrimary(button) {
  const f = button.getBoundingClientRect();
  if (!f.width || !f.height) return false;
  const pad = spacingPx("--space-3", 8);
  for (const el of formPrimaryButtons()) {
    const s = el.getBoundingClientRect();
    if (!s.width || !s.height) continue;
    //: Off-screen footers cannot be covered, and skipping them keeps this to
    //: a handful of rect reads per scroll event.
    if (s.bottom < 0 || s.top > innerHeight) continue;
    if (f.right >= s.left - pad && f.left <= s.right + pad && f.bottom >= s.top - pad && f.top <= s.bottom + pad) return true;
  }
  return false;
}

function initScrollTopButton() {
  const button = document.createElement("button");
  button.id = "scroll-top";
  button.className = "scroll-top";
  button.type = "button";
  setLabel(button, "ph:arrow-up");
  button.title = button.ariaLabel = "Back to top";
  button.addEventListener("click", () => {
    const target = scrollTopTargetEl();
    //: Not smooth in the document editor: CodeMirror re-measures the lines it draws as the view
    //: climbs and that cancels the glide part-way (measured: stopped at 1091 of 1720).
    const smooth = !reducedMotionWanted() && !target?.closest("#tab-documents");
    target?.scrollTo({ top: 0, behavior: smooth ? "smooth" : "auto" });
    // Send focus somewhere sensible rather than leaving it on a button that
    // is about to hide itself. `preventScroll`: a plain focus() on the page that
    // is the scroller (dashboard, timeline, reminders) cancels the smooth scroll
    // just started, so the press did nothing (measured: 580 before and after).
    //: The document editor keeps its caret and selection: the press never moves focus there.
    if (target?.closest("#tab-documents")) return;
    scrollingPage()?.focus({ preventScroll: true });
  });
  //: A pointer press keeps focus (and so the caret) where it was; the click still fires.
  button.addEventListener("mousedown", (e) => e.preventDefault());
  document.body.appendChild(button);

  let wasVisible = false;
  let followed = null;
  const scrolled = new WeakSet();
  const update = () => {
    const tab = prefs.get("activeTab", null) || "dashboard";
    const target = scrollTopTargetEl();
    //: Follows the scroller's own box: a panel opening under it moves its edge with no scroll (owner 2026-12-20).
    if (target !== followed) observeSize.stop(followed, sizeJob), observeSize((followed = target), sizeJob);
    //: A scroller that has sent no scroll event is at the top: the read would
    //: settle the page a press has just shown (101ms of style on a Library
    //: press at 4x, INBOX 1534). Chat never shows the button (`NO_SCROLL_TOP_TABS`),
    //: so it has no "jump to the newest" mode and measures no distance from the bottom.
    //: Nor does a tab that never shows it read at all: Chat's pane scrolls on every streamed block, and the read
    //: laid out the growing answer a second time a frame (3.5 s of a 12k-character stream at 4x, L-general-1561).
    const scrollTop = target && !NO_SCROLL_TOP_TABS.has(tab) && scrolled.has(target) ? target.scrollTop : 0;
    //: The dashboard shows it sooner (the owner: "no back to top button appears on the dashboard??"): its first widget sits
    //: at y=613 under the hero, so 400px was barely one screen in; 200px is chat's figure.
    //: A document shows it after half a screen: Read has no empty room at its foot as the editor has, so a list of under two
    //: screens could never be scrolled a whole one and the arrow never came (the owner, 2026-12-22).
    const after = tab === "documents" ? target?.clientHeight / 2 : tab === "dashboard" ? 200 : 400;
    const visible = scrollTop > after && !window.docReadingOn?.(target) && !coversAFormPrimary(button);
    button.classList.toggle("visible", visible);
    //: On a phone a document's arrow stands in the page's foot line, over no words (L-documents-3288).
    const foot = tab === "documents" && innerWidth < 600 && $("doc-statusbar");
    if (foot && foot.getClientRects().length) button.parentElement === foot || foot.append(button);
    else if (button.parentElement?.id === "doc-statusbar") document.body.append(button);
    //: INBOX 33: `--scroll-top-clearance` used to be unconditional
    //: `padding-bottom` on every scrolling list, so a short page (an empty
    //: Ask sub-tab, three notes on a fresh space) scrolled a hundred-odd
    //: pixels of nothing at its own bottom even though this button was
    //: nowhere near visible to need clearing. Read by 04-chat-dock-
    //: appearance.css and 07-whiteboard-misc.css, which now apply the
    //: clearance only while this class says the button is actually there
    //: to clear.
    document.body.classList.toggle("scroll-top-visible", visible);
    //: A hidden button has nowhere to be: its box is only measured while it
    //: shows, and once more on the frame it goes, so it hides where it was.
    if (visible || wasVisible) positionScrollTopForNested(button, tab);
    wasVisible = visible;
    if (visible) ensureModule("navLate").then(() => liftScrollTop());
  };
  // Capture, because scroll events do not bubble: the listener has to see them
  // on whichever .tab-page is currently the scroll container, and that changes
  // every time the user switches tab.
  //: **Once per frame, not once per scroll event** (INBOX 392's optimisation
  //: pass, the method that fixed the board's pan: trace, then remove the work
  //: nobody sees). A wheel or trackpad sends several scroll events a frame,
  //: and each ran this in full, layout reads included: traced at the desktop
  //: window, 77ms on the dashboard, 194ms on Notes and 267ms on the Library
  //: over a 30-step scroll.
  //: **After the frame's own layout, not before it** (the owner's lag log:
  //: 8 to 10 runs a second at 35 to 65ms on Notes). Run inside the frame
  //: callback, its first read of the scroller settled the layout the list's
  //: own scroll work had just dirtied, and the frame laid it out again; one
  //: timer later the layout is clean and the same reads cost nothing.
  let updateFrame = 0;
  const scheduleUpdate = () => {
    if (updateFrame) return;
    updateFrame = requestAnimationFrame(() =>
      setTimeout(() => {
        updateFrame = 0;
        update();
      })
    );
  };
  //: Only the scroller this button follows (INBOX 1465: 28 runs a second): a
  //: capture listener hears every scroller in the page, and a list, a rail or
  //: the timeline scrolling inside the tab has no bearing on the button.
  const sizeJob = { write: scheduleUpdate };
  //: The one it followed counts too: a short document opened after a long one leaves the editor with nothing to scroll, so
  //: it is no longer the target and its own return to the top was not heard (the arrow stayed over 14 lines).
  document.addEventListener("scroll", (e) => (e.target === followed || e.target === scrollTopTargetEl()) && (scrolled.add(e.target), scheduleUpdate()), { passive: true, capture: true });
  onViewportResize({ write: scheduleUpdate });
  update();
  //: Callers get the scheduled run (INBOX 1530 c): `revealTab` called this
  //: straight after flipping the tab classes, and its scroller reads forced
  //: the newly shown page's layout inside the click (12 to 24 ms of `openDoc`).
  return scheduleUpdate;
}

const chatTabNode = $("tab-chat");
if (chatTabNode) {
  new MutationObserver(() => {
    const btn = document.querySelector(".scroll-top");
    const dock = document.querySelector(".chat-dock");
    if (!btn || !dock) return;

    if (!chatTabNode.classList.contains("hidden")) {
      dock.append(btn);
    } else {
      document.body.append(btn);
    }
  }).observe(chatTabNode, { attributes: true, attributeFilter: ["class"] });
}

// Library used to relocate the button into #tab-library's own DOM subtree
// the same way Chat does, relying on CSS `position: absolute` there. Moved
// to a JS-computed `position: fixed` offset instead (positionScrollTopForNested,
// called from initScrollTopButton's own `update()`), reparenting the button
// is no longer needed, and not reparenting it also sidesteps a real CSS trap:
// if any ancestor between it and <body> ever gains a `transform`/`filter`/
// `backdrop-filter` (Library's glass-tier cards are exactly the kind of
// element that might), that ancestor silently becomes the containing block
// for `position: fixed` too, and the button would jump to being positioned
// relative to *that* instead of the viewport again.

// --- overlay focus-return, scroll lock, autogrow textareas -----------------
// SETTINGS_SECTIONS and the settings-modal shell itself moved to
// settings.js (§88.3 item 4). `overlayReturnFocus` stays: it is shared by
// every dialog in the app (the sketch pad, meeting recorder, improve-writing
// panel, onboarding, the command palette and more, grepped every call site
// before deciding, the same check the other three splits in this series
// describe doing), not owned by Settings, and it has to be defined here
// regardless since dashboard.js already reads and writes it as one of the
// app.js globals its own split's header names.

// Where to send focus back when a dialog closes (Wave L).
let overlayReturnFocus = null;

// --- page scroll lock while any overlay is open ---------------------------------
// Every dialog in the app is a `.modal-overlay` toggled by the `hidden` class,
// and the page behind kept scrolling under them, you'd reach for the settings
// scrollbar and move the notebook instead (user-reported). Rather than pairing
// a lock/unlock onto each of the seven open/close sites (and every one added
// later), one observer watches the overlays and derives the lock from whatever
// is actually visible. Overlays created on the fly, the image lightbox, are
// picked up by the same observer watching <body> for added nodes.
// `.lightbox` is the same idea under a different class (it's built at runtime
// rather than living in index.html), so it locks the page too.
const OVERLAY_SELECTOR = ".modal-overlay, .lightbox";

//: A dialog written in index.html (Connections, History) comes before every sheet `openSheet` appends, on the same
//: layer, so from a phone's note page it was painted under the page: nothing seemed to happen. The one just opened
//: goes to the end of the body, where it is drawn on top and Escape and Back find it first.
function liftOpenedDialogs() {
  for (const overlay of document.querySelectorAll(".modal-overlay:not([data-sheet])")) {
    const open = !overlay.classList.contains("hidden");
    if (open === "wasOpen" in overlay.dataset) continue;
    if (!open) {
      delete overlay.dataset.wasOpen;
      continue;
    }
    overlay.dataset.wasOpen = "";
    const under = [...document.querySelectorAll(".sheet-overlay[data-sheet]:not(.hidden)")].some(
      (sheet) => overlay.compareDocumentPosition(sheet) & Node.DOCUMENT_POSITION_FOLLOWING
    );
    if (!under) continue;
    const focused = document.activeElement;
    document.body.append(overlay);
    if (overlay.contains(focused)) focused.focus();
  }
}

function syncScrollLock() {
  liftOpenedDialogs();
  const anyOpen = [...document.querySelectorAll(OVERLAY_SELECTOR)].some(
    (el) => !el.classList.contains("hidden") && el.isConnected
  );
  document.documentElement.classList.toggle("modal-open", anyOpen);
}

//: Moved from app.js for its gzip cap (INBOX 1573); the graph and the boards call it.
//: **A mouse wheel's ctrl+notch zooms by a notch, not by five times.** d3-zoom
//: multiplies a wheel delta by ten while ctrl is held, because a browser
//: reports a trackpad pinch as ctrl+wheel with deltas of a few pixels. A mouse
//: wheel notch with ctrl held sends 100 to 120 of them and so got 2^2.4, a
//: factor of 5.3: two notches took a map from 1x to its 4x ceiling
//: (maprender.md measured it; unreported, but the likeliest reading of a zoom
//: that "jumps" on a machine with a real mouse). The delta is clamped to 24
//: pixels while ctrl is held (a notch is then 1.4x; a pinch is a few pixels
//: an event and passes through unchanged), then scaled exactly as d3's own
//: default scales it, so a plain wheel and a pinch zoom as they did.
function zoomWheelDelta(event) {
  let pixels = event.deltaY * (event.deltaMode === 1 ? 25 : event.deltaMode ? 500 : 1);
  if (event.ctrlKey) pixels = Math.max(-24, Math.min(24, pixels));
  return -pixels * 0.002 * (event.ctrlKey ? 10 : 1);
}

onSurface("graph", () => {
  // Layout picker (§9). Stored, because which shape suits a notebook is a
  // property of the notebook rather than of one visit.
  $("graph-layout").addEventListener("change", async (event) => {
    prefs.set("graph-layout", event.target.value);
    //: The picker is drawn at boot and graph.js is not (`switchTab`'s `inert`
    //: covers a person's press; this covers a change made from script, a saved
    //: view or the palette, before the first visit). `setGraphPhysicsEnabled`
    //: and `renderGraph` are stand-ins that would load it anyway; the await is
    //: for `graphAutoFitDone`, a `let` in graph.js, which a bare assignment on a
    //: cold bundle would write to a stray global that graph.js's own binding
    //: then shadows, so the re-frame asked for here would be lost.
    await ensureModule("graph");
    setGraphPhysicsEnabled(event.target.value);
    // A different layout is a different shape (a radial ring is nothing like
    // a force-directed cloud): re-frame for it, unlike the filter/slider
    // changes that intentionally leave the camera alone.
    if (prefs.get("graph-autofit", null) !== "0") graphAutoFitDone = false;
    //: **The switch says it is working** (L-graph-2134): a big map's new shape is a second of main-thread work,
    //: and the picker gave no sign. The thin line under the count (`#graph-stats[aria-busy]`) is set now, ahead
    //: of the work, by the map's own code (`renderGraphCanvas.held`); without the bundle, the stand-in.
    await (window.renderGraphCanvas?.held || renderGraph)();
  });
});

//: Tab pages scrolled since `revealTab` last put them at the top; a scroll
//: event says so without reading any layout (a capture listener, since a
//: page's own scroll does not bubble). Kept on the function, not in the
//: shared scope (tests/test_global_scope_ratchet.py).
revealTab.scrolled = new WeakSet();
//: The page `revealTab` has just reset as it left: that reset's own scroll event is not a scroll.
revealTab.reset = null;
document.addEventListener("scroll", (event) => {
  if (!(event.target instanceof Element && event.target.classList.contains("tab-page"))) return;
  if (event.target === revealTab.reset) revealTab.reset = null;
  else revealTab.scrolled.add(event.target);
}, { capture: true, passive: true });

//: **A page goes to its top as it is left** (the owner's log: a tab button's onclick 63 to 116 ms forced): on arrival
//: the same `scrollTo` laid the whole arriving page out inside the press (60 ms a scrolled tab at 4x).
revealTab.toTop = () => {
  const page = scrollingPage();
  if (revealTab.reset === page) revealTab.reset = null;
  if (!page || !revealTab.scrolled.delete(page) || !page.scrollTop) return;
  revealTab.reset = page;
  page.scrollTo({ top: 0, behavior: "auto" });
};
