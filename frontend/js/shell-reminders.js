// shell-reminders.js: the clock and welcome, the scroll edge, the phone bar's
// recede, the Reminders tab. Moved out of app.js on 2026-09-26 as one
// contiguous range (INBOX 426 cc, docs/roadmap/agent-remaining/appjs-split.md).
// A classic script sharing app.js's globals, loaded in app.js's old order;
// nothing in an earlier file calls into it while the page loads
// (scratchpad/appjs-map.js --check).

// --- live clock + dashboard welcome ------------------------------------------------
// One ticker updates every visible .live-clock (reminders tab + dashboard),
// so the current time is always on screen, the reminders tab used to give
// no sense of "now" at all (user-reported).
function tickClocks() {
  const now = new Date();
  const time = now.toLocaleTimeString([], { hour: "numeric", minute: "2-digit", ...clockOptions() });
  for (const el of document.querySelectorAll(".live-clock")) {
    const t = el.querySelector(".clock-time");
    if (t) t.textContent = time;
  }
}
//: **Clocks wake once a minute, aligned to the wall clock** (INBOX 266 (7);
//: WORLD_CLASS_PLAN 10, F6): stopped while the tab is hidden and repainted on
//: return; a `setTimeout` chain to :00.25 of the next minute rather than a
//: 60s interval, which would run up to a minute behind. One helper for the
//: three clocks (header, Dashboard, status bar). Measured, `idle.js`.
const MINUTE_TICK_MARGIN_MS = 250;

//: **One chain for every minute-level painter** (audit 1028 S38): the three
//: clocks and the reminder check used to chain their own timeouts, four wakes
//: a minute for one minute of work. They share this one; the stopper takes a
//: painter off, and the last one off clears the timer.
const minuteTickers = new Set();
let minuteHandle = null;

function armMinuteTick() {
  if (minuteHandle !== null) return;
  const wait = 60000 - (Date.now() % 60000) + MINUTE_TICK_MARGIN_MS;
  //: Named, not an arrow: `scratchpad/ui-sweeps/idle.js` counts wakes by
  //: `fn.name`, and a census of anonymous callbacks cannot tell anyone
  //: which one to look at.
  minuteHandle = setTimeout(function minuteTick() {
    minuteHandle = null;
    for (const paint of [...minuteTickers]) {
      try {
        paint();
      } catch (error) {
        console.error(error);
      }
    }
    if (minuteTickers.size) armMinuteTick();
  }, wait);
}

function startMinuteTicker(paint) {
  paint();
  minuteTickers.add(paint);
  armMinuteTick();
  //: The caller keeps the stopper rather than an id: the chain's timeout has
  //: a different id after every tick.
  return () => {
    minuteTickers.delete(paint);
    if (!minuteTickers.size && minuteHandle !== null) {
      clearTimeout(minuteHandle);
      minuteHandle = null;
    }
  };
}

let clockTimer = null;

function startClockTicker() {
  if (clockTimer === null) clockTimer = startMinuteTicker(tickClocks);
}

function stopClockTicker() {
  if (clockTimer !== null) {
    clockTimer();
    clockTimer = null;
  }
}

document.addEventListener("visibilitychange", () => {
  if (document.hidden) {
    stopClockTicker();
  } else {
    tickClocks();
    startClockTicker();
  }
});

//: **The first paint waits for ICU, set up in a worker** (L-world-class-354, 624): the page's first Intl call
//: is 73 to 281 ms of ICU set-up at 4x CPU, whichever formatter comes first, and its caches are the process's,
//: so intl-warm.js makes that call off the main thread and the clocks paint when it answers (the first
//: `toLocaleTimeString` here is then 0 to 3 ms). The timer is the paint for a page with no worker, or one that
//: never answers; `startClockTicker` paints once whichever comes first.
try {
  const warm = new Worker(`/js/intl-warm.js${lazyAssetStamp("/js/intl-warm.js")}`);
  warm.onmessage = warm.onerror = () => {
    warm.terminate();
    startClockTicker();
  };
} catch {
  // No worker (CSP or an old engine): the timer below paints.
}
setTimeout(function firstClockPaint() {
  startClockTicker();
}, 2000);

onViewportResize({ write: () => {
  //: Guarded with `typeof` (88bfe5341 removed it, 87139afcf put it back, and
  //: tests/test_boot_guards_late_scripts.py pins it):
  //: `sizeDashWidgets` lives in dashboard.js, which loads after this file,
  //: and the desktop window resizes itself while the scripts are still being
  //: fetched (pywebview shows the window, then sizes it to the saved
  //: geometry). A resize in that gap ran this handler before dashboard.js had
  //: executed, and the owner's log had it: "Uncaught ReferenceError:
  //: sizeDashWidgets is not defined (app.js:22128)". The grid is not on
  //: screen yet at that moment anyway, so skipping the call loses nothing;
  //: dashboard.js sizes its own widgets when it renders.
  if ($("dash-grid") && typeof sizeDashWidgets === "function") sizeDashWidgets();
  // A dragged composer height is only valid for the window it was dragged in.
  if (typeof refitComposer === "function") refitComposer();
} });

// Fade a tab-strip edge only while there is something hidden beyond it.
//
// This was a media query, which is the wrong test: whether the tabs overflow
// depends on how long the AI status pill's text currently is and whether the
// wordmark is showing, not only on the window width. So a fixed breakpoint
// faded a tab bar that fitted perfectly, and left a scrolling one at other
// widths looking as though "Reminders" had been clipped: which is exactly
// the complaint the fade exists to prevent. Measuring is both simpler and
// correct at every width.
//
// Measuring *overflow* was still not enough, and it was reported: "the
// reminders tab in the top bar is partially faded out on the right." A bar
// scrolled to its end has nothing further right, but the old single class
// kept fading anyway: so the last tab was permanently dimmed, which reads as
// a disabled control. The question each edge answers is "is there more THIS
// way", so each edge gets its own class and the answer is recomputed on
// scroll as well as on resize.
// How much room the tab strip has if it stays on the header's own row.
//
// Measured from the header's other children rather than guessed from a
// breakpoint, for the same reason the fade is: whether the tabs fit depends on
// the wordmark, the status pill's current text and which header buttons are
// showing, none of which a width range knows about.
function tabRowSpace() {
  const header = $("top-bar");
  const bar = $("tab-bar");
  if (!header || !bar) return 0;
  const style = getComputedStyle(header);
  const gap = parseFloat(style.columnGap || style.gap) || 0;
  const padding =
    (parseFloat(style.paddingLeft) || 0) + (parseFloat(style.paddingRight) || 0);
  let others = 0;
  let siblings = 0;
  for (const child of header.children) {
    //: An item with no box takes no flex gap: the header's `display: none`
    //: h1 was charged one, 7.2px the strip never lost (844x390, L466).
    if (child === bar || !child.getClientRects().length) continue;
    others += child.getBoundingClientRect().width;
    siblings += 1;
  }
  return header.clientWidth - padding - others - gap * siblings;
}

//: **The room to centre the strip on the window** (INBOX 430, the owner: the
//: top bar "isn't centred at smaller widths", the tabs sat left beside the
//: space switcher while the buttons sat right). Twice the narrower of the two
//: halves: from the window's centre to the nearer group, less a gap. Measured
//: from the groups' own edges, which do not move whichever way the strip is
//: drawn (absolutely placed, filling the gap, or on its own row), so the
//: answer cannot feed itself.
function tabCentreSpace() {
  const header = $("top-bar");
  const bar = $("tab-bar");
  if (!header || !bar) return 0;
  const style = getComputedStyle(header);
  const gap = parseFloat(style.columnGap || style.gap) || 0;
  const box = header.getBoundingClientRect();
  const centre = box.left + box.width / 2;
  let left = box.left + (parseFloat(style.paddingLeft) || 0);
  let right = box.right - (parseFloat(style.paddingRight) || 0);
  for (const child of header.children) {
    if (child === bar || child.classList.contains("hidden")) continue;
    const r = child.getBoundingClientRect();
    if (!r.width) continue;
    if (r.left + r.width / 2 < centre) left = Math.max(left, r.right);
    else right = Math.min(right, r.left);
  }
  return 2 * (Math.min(centre - left, right - centre) - gap);
}

// What the tab strip actually needs, summed from the buttons rather than read
// off the strip's own box.
//
// **This is the fix for a reported bug, and the distinction is the whole
// bug.** The wrap test used `bar.scrollWidth`, which is `max(content,
// clientWidth)`, and the wrapped rule gives the strip `flex-basis: 100%`. So
// the moment it wrapped, its scrollWidth became the *width of the header*,
// which is by definition larger than the room beside the header's other
// children, and the test that decided wrapping was measuring its own output.
// It could not oscillate, as the old comment said. It latched, which is worse:
// one transient narrow moment, a drag of the window edge, a font arriving
// late: and the header stayed two rows tall for the rest of the session.
// Measured: at 900px it wraps and scrollWidth reads 868; widened to 2000px it
// reads 1952 and stays wrapped at 102px tall, where a fresh load at the same
// width renders one row at 60px. That is "the top bar keeps switching and
// permanently changing layout", exactly.
//
// The buttons are `flex: 0 0 auto`, so their widths are the same whichever row
// the strip is on. That is what makes this measurement independent of the
// state it is being used to decide.
function tabContentWidth() {
  const bar = $("tab-bar");
  if (!bar) return 0;
  const style = getComputedStyle(bar);
  const gap = parseFloat(style.columnGap || style.gap) || 0;
  const padding =
    (parseFloat(style.paddingLeft) || 0) + (parseFloat(style.paddingRight) || 0);
  let total = 0;
  let count = 0;
  for (const child of bar.children) {
    //: Tabs only (INBOX 539): the sliding `.tab-glide` is a child too and
    //: takes the active tab's width, so counting it made the strip's need
    //: depend on which tab was selected (485px on Timeline, 470 on Notes at
    //: 1024) and the strip jumped 29px between centred and not.
    if (child.classList.contains("hidden") || !child.matches("[data-tab]")) continue;
    total += child.getBoundingClientRect().width;
    count += 1;
  }
  return total + padding + gap * Math.max(0, count - 1);
}

//: Strip modes in order of preference: "centred" on the window, "gap"
//: (centred between the two groups), "wrapped" (a row of its own). State-free.
function tabBarMode(needed, space, centreSpace) {
  const need = Math.ceil(needed);
  if (need > Math.floor(space)) return "wrapped";
  return need <= Math.floor(centreSpace) ? "centred" : "gap";
}

//: The strip's reads, the first half of `syncTabOverflowFade`: the resize phase runs every job's reads before
//: any job's writes (prefs.js `onViewportResize`, L-ui-modernisation-396).
function tabBarRead() {
  const bar = $("tab-bar");
  // A tab you have to scroll to is a tab you will not find. When the strip
  // cannot fit beside the wordmark and the header buttons, it takes a row of
  // its own: where all seven fit with room to spare at any width the app is
  // usable at. Photographed on a 7-tab window: "Dashboard" clipped to "oard"
  // at the left edge, which no amount of edge-fading makes readable.
  const header = $("top-bar");
  // Below 600 the strip is not in the header at all: `dockTabBar` moves it
  // onto the body so `position: fixed` can reach the viewport past the
  // header's backdrop filter. The wrap question is then meaningless, and
  // leaving it to be asked kept `.tabs-wrapped` on a header that had nothing
  // to wrap: measured at 390 the top bar stood at 110px against 58px at 599
  // with identical contents.
  if (!bar || (header && bar.parentElement !== header)) return { bar, header, away: true };
  if (!header) return { bar, fade: edgeFadeRead(bar) };
  const needed = tabContentWidth();
  const space = tabRowSpace();
  //: A pure function of the measurements: the old hysteresis read its own
  //: previous class, so 1500 wrapped where 1440 centred depending on the
  //: resize order. No feedback to damp: none of the three numbers moves
  //: with the mode (topbarmode.js sweep).
  //: A phone on its side (under 500px tall) keeps one header row and lets
  //: the strip scroll under its edge fade: the second row measured 108px of a
  //: 390px screen (L-ui-modernisation-363).
  const low = window.innerHeight < 500 && window.matchMedia("(pointer: coarse)").matches;
  return { bar, header, low, mode: tabBarMode(needed, space, tabCentreSpace()), fade: edgeFadeRead(bar) };
}

function syncTabOverflowFade(seen = tabBarRead()) {
  const { bar, header, mode, low } = seen;
  if (!bar) return;
  if (seen.away) {
    header?.classList.remove("tabs-wrapped");
    bar.classList.remove("fade-start", "fade-end");
    return;
  }
  if (header) {
    const was = header.className;
    header.classList.toggle("tabs-wrapped", mode === "wrapped" && !low);
    header.classList.toggle("tabs-centred", mode === "centred");
    //: A changed mode moved the strip: its fade is read in the next frame's phase, where the layout is clean.
    if (header.className !== was) return resizeNextFrame(tabBarJob);
  }
  syncEdgeFade(bar, seen.fade);
}
const tabBarJob = { read: tabBarRead, write: syncTabOverflowFade };

// Selecting a tab brings it into view, so the fade is only over a tab you
// are not using. Its `scrollIntoView` shows in profiles as the tab switch's
// own layout flushed here; guarding or deferring it measured no faster.
function revealActiveTab() {
  //: A strip that fits (no fade at either end, as the last sync left it) has
  //: no tab out of view: asking left the whole new page's layout to be
  //: settled here, mid-click (the lag log: 80 to 218ms on every switch).
  const bar = $("tab-bar");
  if (!bar || !/(^|\s)fade-(start|end)(\s|$)/.test(bar.className)) return;
  document.querySelector("#tab-bar button.active")?.scrollIntoView?.({ block: "nearest", inline: "nearest" });
  syncTabOverflowFade();
}

onViewportResize(tabBarJob);
//: Once more when the webfont lands: the boot measurement sees fallback
//: glyphs, and a strip that fit in those can wrap or collide in the real face.
//: By the event, in the next frame's phase: reading `document.fonts.ready` makes the engine settle the page's style
//: and layout to answer (L-world-class-2442: the boot's first forced layout; tests/test_boot_forced_layout_2442.py).
document.fonts?.addEventListener?.("loadingdone", () => resizeNextFrame(tabBarJob));
//: And whenever a neighbour changes size: the space switcher gets its name
//: and the notification button appears after boot, each taking room the boot
//: measurement had counted as the strip's. Measured at 1240: the boot sync
//: left the strip unwrapped and 13px under the controls, and the same call
//: a moment later wrapped it (INBOX 195).
for (const child of $("top-bar")?.children || []) if (child.id !== "tab-bar") observeSize(child, tabBarJob);
$("tab-bar")?.addEventListener("scroll", () => syncTabOverflowFade());

//: **One sliding indicator for every strip** (the owner, 2026-10-04: "a
//: slight css sliding animation ... cheap but looks professional", and
//: 2026-10-05: "Also like the smooth slide across tabs"; 07-whiteboard-misc.css,
//: "one sliding indicator"). The top bar, the sub-tab strips, every
//: segmented control, the Settings sections and a pane's groups: the strip's
//: `::before` takes the chosen option's place and size at once (custom
//: properties), then a `transform` animation moves it from where it was
//: drawn, so a frame of the glide lays nothing out and a click mid-glide
//: carries on from there. Its length is `--ui-slow`, which Interface
//: animations sets to 0 when off; reduced motion does not stop it. A strip
//: is wired the first time the pointer or the focus reaches it (the top bar
//: at boot); a class, `aria-selected` or `aria-current` change moves it, and
//: a resize or the webfont re-places it.
const GLIDE_STRIPS = "#tab-bar, #settings-nav, .tabs-line, .segmented-control, .seg:not(.seg-multi):not(.wb-export-seg)";
const GLIDE_CHOSEN = ':scope > .active, :scope > [aria-selected="true"], :scope > [role="group"] > .active, :scope > :has(:checked)';
function glideStrip(strip) {
  if (!strip || strip.glide) return;
  let at, glided;
  //: Measured in the resize phase's reads, drawn in its writes (prefs.js `observeSize`, L-ui-modernisation-396).
  const measure = (move) => {
    const tab = strip.querySelector(GLIDE_CHOSEN);
    if (!tab || !tab.offsetWidth || strip.closest("#phone-tab-dock")) return null;
    const r = tab.getBoundingClientRect();
    const o = strip.getBoundingClientRect();
    const next = {
      tab,
      x: r.left - o.left - strip.clientLeft + strip.scrollLeft,
      y: r.top - o.top - strip.clientTop + strip.scrollTop,
      w: r.width,
      h: r.height,
    };
    if (at && ["x", "y", "w", "h"].every((k) => at[k] === next[k])) return false;
    //: Where the indicator is drawn this frame, mid-glide included: its
    //: resting box plus the running transform (origin top left).
    let from;
    if (move && at && at.tab !== tab) {
      const m = new DOMMatrix(getComputedStyle(strip, "::before").transform);
      from = { x: at.x + m.e, y: at.y + m.f, w: at.w * m.a, h: at.h * m.d };
    }
    //: Read and animated before the writes, in the observer's read phase: a pseudo-element `animate` settles
    //: style, and in the write phase that settle paid for the batch's other writers (L-general-568).
    if (from && window.KeyframeEffect && "pseudoElement" in KeyframeEffect.prototype) {
      const { duration, easing } = uiTiming("slow");
      glided?.cancel();
      if (duration) glided = strip.animate([{ transform: `translate(${from.x - next.x}px, ${from.y - next.y}px) scale(${from.w / next.w}, ${from.h / next.h})` }, { transform: "none" }], { duration, easing, pseudoElement: "::before" });
    }
    return next;
  };
  strip.glide = true;
  //: `childList` too (the owner, 2026-10-10: "There's overlap on these
  //: settings tabs in the sidebar"): a block opening or closing above the
  //: chosen row moves the row and not its size, so neither
  //: observer saw it and the fill stayed where the row had been (measured: 20
  //: px under it after an 18 px insert).
  //: Placed when the frame's layout is done, by the observer's own report: not
  //: in the mutation's microtask (it read the new page's layout before the
  //: click's work had finished: INBOX 1419) and not in a timer (it read a style
  //: pass dirtied by whatever the press had just shown, 93ms of the Library
  //: press at 4x: INBOX 1534). Observing the strip afresh reports it once,
  //: after layout, where the reads in `place` cost nothing.
  let glide;
  const sized = {
    read: () => measure(glide),
    write: (seen) => {
      glide = false;
      if (seen === false) return;
      if (!seen) {
        if (strip.classList.contains("has-glide")) strip.classList.remove("has-glide");
        at = null;
        return;
      }
      for (const k of ["x", "y", "w", "h"]) strip.style.setProperty(`--glide-${k}`, `${seen[k]}px`);
      if (!strip.classList.contains("has-glide")) strip.classList.add("has-glide");
      at = seen;
    },
  };
  const slide = () => {
    glide = true;
    observeSize(strip, sized);
  };
  //: The radio form (a dialog's mode strip) marks its choice on the input, which no attribute shows.
  strip.addEventListener("change", slide);
  new MutationObserver(slide).observe(strip, {
    attributes: true,
    attributeFilter: ["class", "aria-selected", "aria-current"],
    childList: true,
    subtree: true,
  });
  for (const box of [strip, ...strip.querySelectorAll("button")]) observeSize(box, sized);
  //: **Placed by the observer's first report, never here** (INBOX 1575; L-world-class-2442): it comes after
  //: layout and before paint, and again when a late webfont resizes a button. A read here paid the page's pending
  //: style and layout: 163ms of a `pointerover` on Notes, and the boot's at load, at 4x.
}
for (const type of ["pointerover", "focusin"]) {
  document.addEventListener(
    type,
    (event) => glideStrip(event.target.closest?.(GLIDE_STRIPS)),
    { passive: true, capture: true }
  );
}
glideStrip($("tab-bar"));

// Same edge-fade, generalised for every other `.edge-fade` strip (Notes
// sub-tabs, Library sub-tabs, the document sidebar's tabs): none of them
// wrap to their own row the way #tab-bar does, so this is just the fade
// half of syncTabOverflowFade, reused rather than duplicated. Its reads are a
// half of their own, for the resize phase (prefs.js, L-ui-modernisation-396).
function edgeFadeRead(bar) {
  //: Only a strip that scrolls is faded; the status bar, which cannot (its AI
  //: popup would clip), sheds the clock, LAN dot, then tray to fit (1672):
  //: a shedding reads as it writes, so it runs only when something overflows or is shed.
  const overflow = getComputedStyle(bar).overflowX;
  const hidden = overflow === "auto" || overflow === "scroll" ? bar.scrollWidth - bar.clientWidth : 0;
  const shed = bar.id === "status-bar" && (bar.scrollWidth > bar.clientWidth || !!bar.querySelector("#status-clock[hidden], #status-lan[hidden], #status-tray[hidden]"));
  const at = bar.matches(".scroll-row") && [bar.offsetTop + bar.clientHeight / 2, bar.offsetLeft, bar.offsetWidth];
  return { overflow, hidden, left: bar.scrollLeft, shed, at };
}
function syncEdgeFade(bar, seen = bar && edgeFadeRead(bar)) {
  if (!bar) return;
  const { overflow } = seen;
  if (seen.shed) {
    const shed = ["status-clock", "status-lan", "status-tray"].map($).filter(Boolean);
    for (const item of shed) item.hidden = false;
    if (overflow === "visible") for (const item of shed) if (bar.scrollWidth > bar.clientWidth && !item.classList.contains("hidden")) item.hidden = true;
    seen = edgeFadeRead(bar);
  }
  // 1px of slack at each end: sub-pixel layout makes scrollWidth exceed
  // clientWidth by a fraction on plenty of widths where nothing is cut off,
  // and a scroll offset lands on .5 of a pixel as often as not.
  const { hidden } = seen;
  bar.classList.toggle("fade-start", hidden > 1 && seen.left > 1);
  bar.classList.toggle("fade-end", hidden - seen.left > 1);
  //: scroll-row.js, the arrows, is fetched by the first row that overflows.
  if (bar.matches(".scroll-row")) {
    if (window.scrollRowArrows) scrollRowArrows(bar, hidden > 1, seen.at);
    else if (hidden > 1) lazyScript("/js/scroll-row.js").then(() => syncEdgeFade(bar));
  }
}

//: **One recipe for a strip that scrolls** (1031 UX6: the launch row held 760
//: px in 338, the Library filters 1,234, with no sign of it). Wired once: the
//: fade follows the scroll, and the tab you choose is brought into view
//: (read from the fade classes the last sync left, so a strip that fits costs
//: no layout, as `revealActiveTab` does). A strip a script builds calls this
//: itself; the markup's own are wired by the loop below.
function edgeFadeWire(bar) {
  if (!bar || bar.dataset.fadeWired) return;
  bar.dataset.fadeWired = "1";
  //: Told by the observer once the strip is laid out (and again when a hidden
  //: one shows or its content changes width), never measured here: a strip a
  //: script has just built read its width in the press that built it (21ms of
  //: style and 14 of layout on a Dashboard press at 4x, INBOX 1534).
  //: And the status bar's zones, which an item showing resizes.
  const seen = { read: () => edgeFadeRead(bar), write: (got) => syncEdgeFade(bar, got) };
  for (const box of [bar, ...bar.querySelectorAll("[data-status-zone]")]) observeSize(box, seen);
  bar.addEventListener("scroll", () => syncEdgeFade(bar));
  //: And the tab the keyboard reaches (L419): `focus()` leaves a half-shown
  //: tab where it is, its ring cut by the strip's edge. Both events, as
  //: Safari does not focus a pressed button.
  const reveal = (event) => {
    const pick = event.target.closest?.("button, [role=tab]");
    if (pick && bar.contains(pick) && /(^|\s)fade-(start|end)(\s|$)/.test(bar.className)) pick.scrollIntoView({ block: "nearest", inline: "nearest" });
  };
  for (const type of ["click", "focusin"]) bar.addEventListener(type, reveal);
}

// The observer in edgeFadeWire also fires when a hidden (0-width) strip becomes
// visible on tab switch, same as content changing width.
for (const bar of document.querySelectorAll(".edge-fade")) edgeFadeWire(bar);
onViewportResize({
  read: () => [...document.querySelectorAll(".edge-fade")].map((bar) => [bar, edgeFadeRead(bar)]),
  write: (bars) => bars.forEach(([bar, got]) => syncEdgeFade(bar, got)),
});

// --- the scroll edge effect (UI_MODERNISATION_PLAN Phase 10, INBOX 100) -----
//
// "Optimize for legibility when content scrolls beneath controls": the bar
// over a scrolling region fades a soft edge under itself while there is
// content passing behind it, and paints nothing at rest. DESIGN.md, "Taken
// from Liquid Glass and the HIG", rule 2.
//
// **One listener, and the bar is chosen by measurement rather than by name.**
// The obvious implementation is a rule per surface, and it is wrong on the
// first surface you try it on: Notes has three candidate bars stacked above
// its list (the top bar, the sub-tab strip, the dock) and only the *last* of
// them has scrolling content under it. A gradient under the other two lands
// on another bar, where it reads as a smudge rather than as depth. So this
// takes the region that actually scrolled, and marks the one bar whose bottom
// edge is sitting against that region's top.
//
// Nothing here knows which tab it is on, which is the point: a new surface
// with a dock over a scroller gets the effect with no new code, and a surface
// that puts its dock somewhere else gets nothing rather than getting it in
// the wrong place.

// Regions that have actually scrolled at least once. Switching tabs has to
// restore the effect on a page that was left mid-scroll, and re-scanning
// every element of a page for scrollability on each tab change is a lot of
// getComputedStyle for a cosmetic gradient. A scroll event is the cheapest
// possible way to learn which elements are worth asking about.
const scrollEdgeRegions = new Set();

//: What each region last told its bar. The bar over a region only changes
//: when the region crosses its top edge, so a scroll that stays below it
//: (nearly every frame of every scroll) has nothing to measure: without this
//: each frame read every bar's box, which traced at 34 to 87ms per scroll.
const scrollEdgeLastState = new WeakMap();

//: Which region made a bar opaque. Any scroller on the page runs
//: `markScrollEdge`, and it used to clear the flag from every bar that was not
//: its own: an inner pane (the answer, the matching records) scrolling for the
//: first time took the opaque ground off the sub-tab strip the page scroll had
//: just given it, and the strip went see-through over the Ask box (owner,
//: 2026-10-12). Only the region that set a bar may take it back.
const scrollEdgeOwner = new WeakMap();

function markScrollEdge(region, force = false) {
  // How close a bar's bottom edge has to be to the top of the scrolling region
  // to count as "the bar over it". A few pixels of margin between the two is
  // normal (`.dock` carries `margin-bottom: var(--space-4)`); half a control
  // height is not, and means the bar belongs to something else.
  const SCROLL_EDGE_GAP = 24;
  if (!region || typeof region.getBoundingClientRect !== "function") return;
  const wasScrolled = scrollEdgeLastState.get(region);
  const nowScrolled = region.scrollTop > 1;
  if (!force && wasScrolled === nowScrolled) return;
  scrollEdgeLastState.set(region, nowScrolled);
  // A menu, a dialog or a popover scrolls over the page, not under a bar.
  if (
    region.closest &&
    region.closest(".action-menu, .help-popover, .modal-overlay, #settings-modal, [role='menu']")
  ) {
    return;
  }
  scrollEdgeRegions.add(region);
  const scrolled = region.scrollTop > 1;
  const top = region.getBoundingClientRect().top;
  let best = null;
  let gap = Infinity;
  for (const bar of document.querySelectorAll("header#top-bar, .dock, .notes-subtabs, .library-subtabs")) {
    // A bar inside the region scrolls with the content; a bar wrapping it is
    // its container, not a lid over it.
    if (region.contains(bar) || bar.contains(region)) continue;
    const box = bar.getBoundingClientRect();
    if (!box.height) continue;
    const distance = top - box.bottom;
    if (distance < -1 || distance > SCROLL_EDGE_GAP) continue;
    if (distance < gap) {
      gap = distance;
      best = bar;
    }
  }
  for (const bar of document.querySelectorAll("[data-scrolled]")) {
    if (bar !== best && (scrollEdgeOwner.get(bar) || region) === region) bar.removeAttribute("data-scrolled");
  }
  if (best && scrolled) {
    best.setAttribute("data-scrolled", "1");
    scrollEdgeOwner.set(best, region);
  } else if (best) best.removeAttribute("data-scrolled");
  //: A sub-tab strip is sticky *inside* the region it lids (INBOX 529: "hard
  //: to see when scrolled down"), so the loop above skips it and it stayed
  //: see-through over the notes. It takes its surface the same way.
  for (const strip of region.querySelectorAll(".notes-subtabs, .library-subtabs, [data-dock-name=notes], [data-dock-name^=library]")) {
    if (scrolled) {
      strip.setAttribute("data-scrolled", "1");
      scrollEdgeOwner.set(strip, region);
    } else strip.removeAttribute("data-scrolled");
  }
}

// --- the phone's tab bar recedes on the way down (INBOX 104) ----------------
//
// DESIGN.md's Liquid Glass rule 10: the bar over a scrolling region gives its
// space back while you are reading and takes it again the moment you turn
// round. **Never hidden**, which is the half of the rule that is easy to lose:
// a bar that disappears is a navigation people hunt for, so what recedes is the
// caption, not the bar. 57.6px of bar with words becomes 44px of icons, which
// is still a full row of 44px targets.
//
// It rides on the scroll-edge listener above rather than bringing one of its
// own, which is that block's own warning taken seriously: one capture-phase
// listener, coalesced with `requestAnimationFrame`, choosing its target by
// measuring rather than by name. A per-surface listener here would be seven
// listeners reading layout on every scroll event on a phone.
//
// The page's reservation for the bar (`#status-bar`'s bottom margin, and
// `--page-viewport`) deliberately does *not* change with it. A fixed bar that
// shrinks while the space reserved for it shrinks too moves the content under
// it, which moves the scroll position, which fires the scroll event that
// shrank it: the reservation stays at the full height and the bar is simply
// shorter inside it.

//: Per region, because two lists on two tabs are two reading positions, and
//: coming back to one mid-page should not read as a scroll up.

function markTabBarRecede(region) {
  const dock = $("phone-tab-dock");
  if (!dock) return;
  //: The bar only exists in the phone band; above it there is nothing to
  //: recede, and an attribute left behind would be waiting for the next
  //: resize down.
  if (!window.matchMedia(PHONE_TABS).matches) {
    dock.removeAttribute("data-receded");
    return;
  }
  const top = region.scrollTop;
  const last = markTabBarRecede.lastTop.get(region);
  markTabBarRecede.lastTop.set(region, top);
  //: At the top of anything the bar is always whole. Arriving at the top of a
  //: list with the captions still folded away is the state nobody asked for,
  //: and it is the state a threshold alone leaves you in.
  if (top <= markTabBarRecede.RECEDE_PX) {
    dock.removeAttribute("data-receded");
    return;
  }
  //: The first scroll event a region ever sends has no previous reading, and
  //: zero is the honest one to compare it with: the event only exists because
  //: something moved, and a region starts at the top. Without this the first
  //: flick of a list is swallowed and the bar recedes on the second.
  const delta = top - (last ?? 0);
  //: Only a reader's own scroll folds the captions: Timeline scrolls itself to today as it opens, and
  //: arrived with five bare icons and nothing on screen naming the page.
  if (delta > 0 && performance.now() - markTabBarRecede.movedAt > 1500) return;
  //: A dead band in both directions, so a finger resting on a list does not
  //: flicker the bar between its two heights.
  if (delta > markTabBarRecede.RECEDE_PX) dock.setAttribute("data-receded", "1");
  else if (delta < -markTabBarRecede.RECEDE_PX) dock.removeAttribute("data-receded");
}
//: Kept on the function (shared-scope ratchet): the dead band in px, and each region's last reading.
markTabBarRecede.RECEDE_PX = 12;
markTabBarRecede.lastTop = new WeakMap();
//: When a finger or a wheel last moved.
markTabBarRecede.movedAt = -Infinity;
for (const kind of ["touchmove", "wheel"]) {
  document.addEventListener(kind, () => (markTabBarRecede.movedAt = performance.now()), { capture: true, passive: true });
}

//: The frame queued and the regions that scrolled in it (one object: shared-scope ratchet).
const scrollEdgeQueue = { frame: 0, pending: new Set() };
function onScrollEdge(event) {
  const region = event.target === document ? document.scrollingElement : event.target;
  if (!region || region.nodeType !== 1 || (scrollEdgeLastState.get(region) === true && performance.now() - (Number(region.dataset?.appScrollAt) || -1e9) < 250)) return;
  //: The same guard the edge effect uses: a menu, a dialog or a sheet scrolls *over* the page, and nothing
  //: under it reacts. Before the timer, not in it (INBOX 1696 f): a Settings section switch scrolls its pane,
  //: and the timer's scrollTop read paid the pane's pending style (274 ms at 4x CPU) for no change at all.
  if (region.closest(".action-menu, .help-popover, .modal-overlay, #settings-modal, [role='menu']")) return;
  //: Every region that scrolled in the frame, not the first: a note editor
  //: typing past its cap scrolls itself and the page together, and the page's
  //: turn was dropped, so the sub-tab strip stayed see-through over the card.
  scrollEdgeQueue.pending.add(region);
  if (scrollEdgeQueue.frame) return;
  // Coalesced to one measurement per frame: a scroll event fires far more
  // often than the screen repaints, and this one reads layout.
  //: After the frame's layout, a timer past it (see `scheduleUpdate`,
  //: navigation.js): in the frame, its scrollTop read was the forced layout.
  scrollEdgeQueue.frame = requestAnimationFrame(() => setTimeout(() => {
    scrollEdgeQueue.frame = 0;
    const regions = [...scrollEdgeQueue.pending];
    scrollEdgeQueue.pending.clear();
    for (const r of regions) {
      markScrollEdge(r);
      markTabBarRecede(r);
    }
  }));
}

// Capture, because scroll does not bubble: without it this would only ever
// hear about the document's own scrolling, which is the one thing this app
// does not do (the page is its own scroll container, see §36A).
document.addEventListener("scroll", onScrollEdge, { capture: true, passive: true });

//: **While a list scrolls, its rows change their hover look at once rather
//: than animating it.** Traced on Notes (a 30-step wheel scroll at
//: 1184x760): with the pointer resting over the list, every card that slid
//: under it ran its 120ms hover transition in and out, and a transition of a
//: card's border or shadow repaints and re-rasterises the whole card every
//: frame. A/B with the rows' transitions off: raster 940ms to 280ms, paint
//: 250ms to 100ms. Hover still shows (the row under the pointer still changes
//: its look); it only stops being animated during the scroll, and the
//: transitions are back 150ms after the last scroll event. One attribute on
//: <html>, set on the first event of a gesture and cleared once, so a scroll
//: costs two style invalidations, not one per frame.
let pageScrollingTimer = 0;
document.addEventListener(
  "scroll",
  (event) => {
    //: Settings holds none of those rows, and the attribute restyles every `li` in the page (`#entry-list > li`
    //: names the tag): a pane switch scrolls its pane to the top, a 38 to 73 ms frame at 4x CPU (2026-11-21).
    if (event.target.closest?.("#settings-modal")) return;
    //: Nor does the Timeline's feed: its 2,000 row shells are `li`s, so the flag cost 300 ms of style recalc over 15
    //: wheel ticks at 4x CPU (1,375 to 1,060), and its rows' hover fade is two properties on one row (L-general-160).
    if (event.target.id === "timeline-scroll") return;
    //: Nor does the chat pane: it scrolls on every streamed block (the pin), and the flag restyled every `li` in the page
    //: each time and woke the companion's picture redraw (L-chat-534; the transcript has no list rows to calm).
    if (event.target.id === "chat-messages") return;
    if (pageScrollingTimer) clearTimeout(pageScrollingTimer);
    else document.documentElement.setAttribute("data-scrolling", "");
    pageScrollingTimer = setTimeout(() => {
      pageScrollingTimer = 0;
      document.documentElement.removeAttribute("data-scrolling");
    }, 150);
  },
  { capture: true, passive: true }
);

function syncScrollEdges() {
  const page = document.querySelector(".tab-page:not(.hidden)");
  let handled = false;
  for (const region of scrollEdgeRegions) {
    if (!region.isConnected) {
      scrollEdgeRegions.delete(region);
      continue;
    }
    //: Only a region last seen scrolled is asked: a `scrollTop` read lays the page out, and on
    //: a tab change (this runs from the class mutation) that was 59ms of forced style plus
    //: 14ms of layout on the Dashboard at 4x, for regions that never scrolled (INBOX 1111).
    if (page && scrollEdgeLastState.get(region) && page.contains(region) && region.scrollTop > 1) {
      markScrollEdge(region, true);
      handled = true;
    }
  }
  if (handled) return;
  //: A hidden page keeps its strip's ground, or the strip came back see-through for a frame (the owner, 2026-12-13: flicker on return to Notes; 122ms clear, 135ms back).
  for (const bar of document.querySelectorAll("[data-scrolled]")) {
    if (!bar.closest(".tab-page.hidden")) bar.removeAttribute("data-scrolled");
  }
  //: And a tab you have just arrived on shows its bar whole, whatever the tab
  //: you left was scrolled to. `syncScrollEdges` already runs on a tab change
  //: and on a resize, which are the two moments this is true of.
  $("phone-tab-dock")?.removeAttribute("data-receded");
}

onViewportResize({ write: syncScrollEdges });

// A tab switch is a class change on the pages, not an event this file
// publishes, and observing it here keeps the whole effect in one block
// instead of adding a line to the tab machinery for a gradient.
if (typeof MutationObserver !== "undefined") {
  //: A frame on, after layout, not in the switch's microtask (INBOX 1667: a 38 to 65 ms forced layout).
  let scrollEdgeSync = 0;
  const scrollEdgeObserver = new MutationObserver(() => {
    if (scrollEdgeSync || !window.afterFrames) return;
    scrollEdgeSync = 1;
    afterFrames(() => setTimeout(() => {
      scrollEdgeSync = 0;
      syncScrollEdges();
    }), 1);
  });
  for (const page of document.querySelectorAll(".tab-page")) {
    scrollEdgeObserver.observe(page, { attributes: true, attributeFilter: ["class"] });
  }
}
// The pill's text arrives with the status polls and changes width, so the header is remeasured whenever it
// changes size: in the next frame's phase (`true`), not the observer's report, where deciding `.tabs-wrapped`
// resized what it watches and the desktop console printed "ResizeObserver loop completed with undelivered
// notifications", a wasted layout every resize and an error that looks like a fault.
for (const box of [$("tab-bar"), $("tab-bar")?.parentElement]) observeSize(box, tabBarJob, true);
//: The first sync is the next frame's too, not a read at load (L-world-class-2442).
resizeNextFrame(tabBarJob);

// One line of a note, as plain text, used wherever a preview genuinely
// can't be rendered markup (a `title` tooltip, an SVG export label, a
// whiteboard card's own text). The dashboard's label-sized widget lists
// (dashboard-cards.js) render real markdown instead, via `safeMdSlice` (dashboard-widgets.js) +
// `renderInlineMarkdown`'s `compact` mode, the same as every other
// label-sized surface in this app.
//: **A `[[link]]`'s visible words, without the syntax its target happens to
//: start with.** Reported: *"note links have inline md not rendered or
//: suppressed, when an ai mentions a note that starts with a note that has a
//: '# text' hashtag md heading, it will write the hashtag"*, with a screenshot
//: of `[[# Girl with bell]]` rendering as "# Girl with bell" in both the
//: editor and the preview.
//:
//: The `[[` picker inserts the target note's first line verbatim, `# ` and
//: all, and `resolveWikiTarget` deliberately keeps matching that form, because
//: every link already written in every existing note is in it. So the raw text
//: has to stay in the document and only the *label* is cleaned, which is what
//: this is: the same treatment `noteLabel` already gives a chat badge, for the
//: same reason (INBOX 35 and 40, "a badge is not a source view"), applied to
//: the other place a note's opening words are shown as a control.
//:
//: Falls back to the raw name rather than to an empty string: a link whose
//: text is nothing but markers is still a link somebody typed, and a button
//: with no words in it cannot be clicked on purpose.
function wikiLinkLabel(name) {
  //: An id-addressed board reads as its title, never as "board:12|House
  //: jobs". The raw form is an address, and an address on a chip is the
  //: same mistake as a url where a link's text should be.
  const ref = boardEmbedRef(name);
  if (ref) return ref.title || (ref.map ? "Mind map" : "Board");
  const clean = notePreviewText(wikiLinkShown(name)).replace(/\s+/g, " ").trim();
  return clean || name;
}

//: **`[[Target|Shown]]`: the part before the first bar names the note, the
//: part after it is what is drawn.** The server reads it this way everywhere
//: (`manager.wiki_link_targets`, tests/test_wiki_links_alias.py); the page drew
//: the whole `Target|Shown` as the chip's words and looked for a note that
//: opens with the whole string (found by the deepflows sweep). A board
//: reference (`board:12|House jobs`) uses the bar for the board's title and is
//: read by `boardEmbedRef`, so it comes back whole from both.
//: Every reader of a note link takes its shape from here: `pattern` finds them (for `replace`, `matchAll` and `search`,
//: which leave its `lastIndex` alone), `shown` finds the words one is drawn with (after its first bar), `words` is a text with each link as those, `name` is one written
//: `[[name]]` without the brackets, and `embed` the name on a line that is only `![[name]]`.
const wikiLinks = {
  pattern: /\[\[([^[\]]{1,120})\]\]/g,
  shown: /\[\[(?:[^[\]|]{0,119}\|)?([^[\]]{1,120}?)\|?\]\]/g,
  words: (text) => wikiLinks.unpictured(text).replace(wikiLinks.shown, "$1"),
  //: A name says no picture: `![[harbour.png|360|left]] Harbour walk` is "Harbour walk", a picture alone its file (`manager_text.unpictured`).
  unpictured: (text) => {
    const put = (word) => text.replace(/!\[\[([^\]\n|#]{1,300}\.\w{2,5})(?:[|#][^\]\n]{0,200})?\]\]/g, word);
    return /[^\s#>*-]/.test(put(" ")) ? put(" ") : put("$1");
  },
  name: (value) => String(value).replace(/^\[\[|\]\]$/g, ""),
  embed: (line) => /^\s*!\[\[([^[\]]{1,120})\]\]\s*$/.exec(line)?.[1].trim(),
};

//: A `[[Note#Heading]]`'s heading, brought into view once open. Set here: notes-list.js loads before `wikiLinks`.
wikiLinks.showHeading = ({ kind, entry, heading }) => {
  const same = (text) => text.trim().toLowerCase() === heading.toLowerCase();
  if (kind === "note") return [...document.querySelectorAll(`[data-id="${entry.id}"] :is(h1,h2,h3,h4,h5,h6)`)].find((h) => same(h.textContent))?.scrollIntoView({ block: "center" });
  const lines = window.docText().split("\n");
  const at = lines.findIndex((line) => /^#{1,6}\s/.test(line) && same(line.replace(/^#+\s+/, "")));
  if (at < 0) return;
  const offset = lines.slice(0, at).join("\n").length + (at ? 1 : 0);
  window.docSurface().focus(), window.docSurface().setSelectionRange(offset, offset);
};

function wikiLinkTarget(name) {
  const text = String(name ?? "");
  if (boardEmbedRef(text)) return text;
  const bar = text.indexOf("|");
  return bar === -1 ? text : text.slice(0, bar).trim();
}

//: The words to draw: after the first bar, or the target when there is no
//: alias (or an empty one, `[[bread|]]`).
function wikiLinkShown(name) {
  const text = String(name ?? "");
  if (boardEmbedRef(text)) return text;
  const bar = text.indexOf("|");
  if (bar === -1) return text.replace(/(.)#\^[A-Za-z0-9-]+$/, "$1"); // a block's address is not words
  return text.slice(bar + 1).trim() || text.slice(0, bar).trim();
}

//: Text shortened for display: cut at the last whole word inside `limit`
//: with an ellipsis, never mid-word. A bare `.slice(0, n)` left labels such
//: as "responds to the blu" all over the app, which reads as a typo rather
//: than as "there is more". A single word longer than the limit is cut hard,
//: still with the ellipsis. Text that fits comes back unchanged.
function clipText(text, limit) {
  const full = String(text ?? "").trim();
  if (full.length <= limit) return full;
  const hard = full.slice(0, Math.max(1, limit - 1));
  const soft = hard.replace(/\s+\S*$/, "");
  return `${(soft.length >= limit / 2 ? soft : hard).replace(/[\s,.;:!?-]+$/, "")}…`;
}

//: GRAPH_PLAN KG4: a note's `---` properties block is never its words (the
//: server's `entry/properties.block_end`: line one, closed within 200 lines).
function stripFrontmatter(text) {
  const source = String(text || "");
  if (!/^---[ \t]*(\n|$)/.test(source)) return source;
  const lines = source.split("\n");
  let at = lines[0].length + 1;
  for (let i = 1; i < Math.min(lines.length, 201); i++) {
    if (/^---[ \t]*$/.test(lines[i])) return source.slice(at + lines[i].length + 1);
    at += lines[i].length + 1;
  }
  return source;
}

//: A ` ^drain` at the end of a line is an address (`[[Site visit#^drain]]` points at it), never words. A bare number is left
//: ("x ^2"), and so is a fence, where it is code. The server's twin is `plain_line._MD_BLOCK_ID`.
function stripBlockIds(text) {
  const source = String(text ?? "");
  if (!source.includes("^")) return source;
  let fenced = false;
  return source.split("\n").map((line) => {
    if (/^\s*(?:```|~~~)/.test(line)) fenced = !fenced;
    return fenced ? line : line.replace(/(^|[ \t])\^(?=[A-Za-z0-9-]{2,32}[ \t]*$)(?=\d*[A-Za-z])[A-Za-z0-9-]+[ \t]*$/, "");
  }).join("\n");
}

//: The part of a note a link's `#` names: `^id` its one block (a list item is a block), a heading its section, "" all of it.
//: Null when the note has no such part.
function noteSection(text, part = "") {
  const words = stripFrontmatter(text);
  if (!part) return stripBlockIds(words);
  const lines = words.split("\n");
  const level = (line) => /^(#{1,6})\s/.exec(line)?.[1].length || 0;
  if (part.startsWith("^")) {
    const at = lines.findIndex((line) => line.trimEnd().endsWith(` ${part}`) || line.trim() === part);
    if (at < 0) return null;
    //: An id on a line of its own names what stands above it (a list, a table).
    let end = at;
    if (lines[at].trim() === part) {
      while (end > 0 && !lines[end - 1].trim()) end -= 1;
      end -= 1;
    }
    let from = end;
    const own = lines[at].trim() !== part && /^\s*(?:[-*+]|\d+[.)])\s/.test(lines[at]);
    while (!own && from > 0 && lines[from - 1].trim() && !level(lines[from - 1])) from -= 1;
    return stripBlockIds(lines.slice(Math.max(0, from), end + 1).join("\n"));
  }
  const wanted = part.split("#").pop().trim().toLowerCase();
  const at = lines.findIndex((line) => level(line) && line.replace(/^#+\s+/, "").trim().toLowerCase() === wanted);
  if (at < 0) return null;
  const next = lines.findIndex((line, i) => i > at && level(line) && level(line) <= level(lines[at]));
  return stripBlockIds(lines.slice(at, next < 0 ? undefined : next).join("\n").trim());
}

//: What a one-line preview cannot draw (audit 1031 N38): a fence's own line,
//: a block formula, a table's divider row and its pipes, a task's box. One pass for both
//: preview helpers (`notePreviewText` here, `stripMarkdownPreview` in
//: navigation.js), so a table reads "a · b" in the timeline, the rail, the
//: dashboard and chat alike, and never as "| a | b | |---|---|".
function previewBlocks(text) {
  return stripBlockIds(text || "")
    .replace(/!?(\[\[[^\]\n|#]+)#\^[A-Za-z0-9-]+(?=[|\]])/g, "$1")
    .replace(/^(```|~~~)[^\n]*\n([\s\S]*?)(?:\n\1[^\n]*|(?![\s\S]))/gm, "$2")
    .replace(/\$\$[\s\S]*?\$\$/g, "formula")
    .replace(/^([ \t]*(?:[-*+]|\d+[.)])[ \t]+)\[[ xX]\][ \t]+/gm, "$1")
    .replace(/^[ \t]*\|?[ \t]*:?-{2,}:?[ \t]*(?:\|[ \t]*:?-{2,}:?[ \t]*)*\|?[ \t]*$/gm, "")
    .replace(/^[ \t]*\|(.*)\|[ \t]*$/gm, (_row, cells) => cells.split("|").map((cell) => cell.trim()).filter(Boolean).join(" · "));
}

function notePreviewText(content) {
  return footnoteMarks(wikiLinks.unpictured(previewBlocks(stripFrontmatter(content || ""))), true)
    .replace(/[\u202a-\u202e\u2066-\u2069]/g, "") // bidi controls reorder a label (N20)
    .replace(/^#{1,6}\s+/gm, "")
    .replace(wikiLinks.shown, "$1")
    .replace(
      new RegExp(INLINE_MD.source, "g"),
      // m[10]/m[12] are the image/link *URLs*, only checked for "which branch
      // matched", never shown; a preview shows the image's alt text (or a
      // placeholder, since alt is often empty) and a link's own text, not a
      // raw path nobody asked to read.
      //
      // **These indices were off by two and the previous comment named the
      // wrong groups.** Reported with a screenshot of the Contents page:
      // "Girl with bell undefined", "Leafeon Pokemon image test undefined", 
      // notes whose body ends in an image. The `++colour|text++` highlight
      // alternative was added to INLINE_MD after this replacer was written,
      // and it introduced two capture groups in the middle of the pattern, so
      // every index past it shifted by two. Nothing failed loudly: `??` walked
      // off the end of the branches it knew, the last one returned
      // `undefined`, and `String.replace` stringified that into the preview.
      //
      // It was wrong in three ways at once, and only one of them was visible:
      // an image previewed as "undefined", a link previewed as "undefined",
      // and `==red|highlighted==` previewed as "red", the colour name, because
      // m[4] is the optional colour group and was being read as the text.
      // Verified against the live pattern: g1 code, g2 bold, g3 strike,
      // g4 highlight colour, g5 highlight text, g6 ++colour, g7 ++text,
      // g8 italic, g9/g10 image alt+url, g11/g12 link text+url, g13/g14 run
      // attributes+words (a run previews as its words).
      (...m) =>
        m[1] ?? m[2] ?? m[3] ?? m[5] ?? m[7] ?? m[8] ??
        (m[10] !== undefined ? m[9] || "image" : m[14] !== undefined ? notePreviewText(m[14]) : m[11])
    );
}

// --- reminders tab (Wave D) --------------------------------------------------------

// (The session-scoped `notifiedReminderIds` set went with the dead poller
// above. §36C keeps announced ids in localStorage instead, so a reload does
// not re-announce everything already overdue, which a Set could not survive.)

let reminderFilter = "open"; // open | all | done

//: The Done section pages by cursor as the reader scrolls (L-world-class-68):
//: the open set is read whole (the tab badge, status bar and due timer count
//: it), the done rows a page at a time with `only_done`, so a notebook with
//: thousands of ticked-off reminders no longer fetches and draws them all.
const remindersDone = { page: 50, cursor: null, token: 0 };

//: The tab badge and the due timer follow the reminders slice (store.js), so
//: any read of it repaints them: a reminder just made or moved is the soonest
//: one, and the due timer follows.
appState.subscribe("reminders", (rows) => {
  armReminderTimer(rows);
  updateReminderBadge(rows);
  //: The bell's rows follow their reminders (reminder-follow.js, which then listens for itself).
  if (!window.followReminder && storedNotifications().some((row) => row.reminderId)) lazyScript("/js/reminder-follow.js").then(() => followReminder.look()).catch(() => {});
});

const reminderRows = windowRows.keyed();
//: Up to this many open, the last few done are drawn under them, so one late reminder is not the whole page.
const REMINDERS_SHORT = 5;

async function loadReminders() {
  //: A sentinel, not `[]`: "you have no reminders" and "the reminders could
  //: not be read" are different facts and only one of them is about the
  //: person. See `surfaceFailed`.
  //: Open whole always (badge, status bar and timer read it, and it is
  //: small); done one page (the last few under the Open filter, whose total
  //: keeps "Clear completed" and the empty state honest).
  const token = ++remindersDone.token;
  const wantDone = reminderFilter !== "open";
  //: Search (L-timeline-1723): the open list is already here, so it narrows in the page; the
  //: done list pages on the server, so it asks with `q` and its total counts the matches.
  const typed = ($("reminder-search")?.value || "").trim();
  const open = openReminders(0);
  //: A slip in the box ("pasport") is read as the word an open reminder has.
  const q = await loadReminders.spelled(typed, open);
  if (token !== remindersDone.token) return;
  remindersDone.q = q ? `&q=${encodeURIComponent(q)}` : "";
  //: Placeholders on the first load only (INBOX 454: flicking Open, All and
  //: Done flashed them in and out, because a filter with nothing in it is an
  //: empty list and every reload drew them into it). A reload keeps what is
  //: on screen until the answer replaces it.
  if (!loadReminders.loaded) showSkeletons($("reminder-groups"), 3);
  const [openRows, donePage, briefs] = await Promise.all([
    open.then((rows) => rows.filter((r) => loadReminders.matches(r, q))).catch(() => null), // "" matches all
    api(`/reminders?only_done=true&limit=${wantDone ? remindersDone.page : `${REMINDERS_SHORT}&newest=true`}${remindersDone.q}`)
      .then(async (r) => ({ rows: await r.json(), total: Number(r.headers.get("X-Total-Count")) || 0, cursor: r.headers.get("X-Next-Cursor") }))
      .catch(() => null),
    //: What the notes hold on whoever each names. An extra: without it the list is whole.
    apiJson("/reminders/briefs", { silent: true }).catch(() => null),
  ]);
  if (token !== remindersDone.token) return;
  clearSkeletons($("reminder-groups"));
  if (!openRows || !donePage) return surfaceFailed($("reminders-empty"), "your reminders", loadReminders);
  loadReminders.loaded = true;
  lazyScript("/js/birthdays.js").then((ok) => ok && birthdays.onReminders(reminderFilter !== "done" && !q));
  surfaceRecovered($("reminders-empty")), announce(`Reminders: ${nounCount(openRows.length, "open reminder")}`, { settle: 600, once: true });
  remindersDone.cursor = wantDone ? donePage.cursor : null;
  reminderCountsCache.clear();
  const groupsBox = $("reminder-groups");
  //: The focused row's key, kept across the redraw: a ticked reminder moves group and its row is rebuilt,
  //: which dropped focus to the page's body (L-ui-modernisation-359).
  const held = reminderFocusHeld(groupsBox);
  reminderRows.begin(`${reminderFilter}|${q}`, groupsBox);
  groupsBox.replaceChildren(...groupsBox.querySelectorAll("#dates-ahead")); // kept until it is read again, so the page does not jump
  //: Copies, as the open list is kept between loads; the brief is part of each row's signature.
  const reminders = [...(reminderFilter === "done" ? [] : openRows.map((r) => ({ ...r, brief: briefs?.[r.id] }))), ...(wantDone ? donePage.rows : [])];
  const everything = openRows.length + donePage.total;
  $("reminders-empty").classList.toggle("hidden", everything > 0 || !!q);
  $("reminder-clear-done").classList.toggle("hidden", !donePage.total || !wantDone); // with the done rows it clears

  const groups = loadReminders.group(reminders);
  loadReminders.say(groupsBox, typed, q, reminders);

  // Nothing in this filter, but reminders do exist elsewhere.
  if ((everything || q) && !reminders.length) {
    const none = document.createElement("p");
    none.className = "muted";
    none.textContent = loadReminders.none(q);
    groupsBox.appendChild(none);
  }

  if (!wantDone && !q && openRows.length <= REMINDERS_SHORT) groups["Done recently"] = donePage.rows;
  loadReminders.draw(groupsBox, groups, donePage.total);
  reminderRows.end(groupsBox);
  reminderFocusBack(groupsBox, held);
  lazyScript("/js/dates-ahead.js").then((ok) => ok && datesAhead.onReminders(reminderFilter !== "done" && !q));
}
//: Split out of `loadReminders` by job (complexity ratchet, 25), kept on it so the split adds no shared name.
//: Each reminder's group: done, past due, or by how many calendar days off it is (TIMELINE_PLAN decision 29;
//: one "Upcoming" held everything after today). Counted day by day, so a clock change moves nothing.
loadReminders.group = function groupReminders(reminders) {
  const now = new Date();
  const ends = [1, 2, 8].map((days) => new Date(now.getFullYear(), now.getMonth(), now.getDate() + days));
  const later = ["Today", "Tomorrow", "Next 7 days", "Later"];
  const groups = { Overdue: [], Today: [], Tomorrow: [], "Next 7 days": [], Later: [], Done: [] };
  for (const reminder of reminders) {
    const due = reminderDueText.over(reminder); // an event once it has ended, not while it is on
    if (reminder.done) groups.Done.push(reminder);
    else if (due < now) groups.Overdue.push(reminder);
    else groups[later[ends.filter((end) => new Date(reminder.due_at) >= end).length]].push(reminder);
  }
  return groups;
};
//: One heading and keyed list per non-empty group; Done counts the server's total, not the page on screen.
loadReminders.draw = function drawReminderGroups(groupsBox, groups, doneTotal) {
  for (const label of ["Overdue", "Today", "Tomorrow", "Next 7 days", "Later", "Done", "Done recently"]) {
    const items = groups[label] || [];
    if (!items.length) continue;
    const heading = document.createElement("h3");
    heading.className = `reminder-group-head${label === "Overdue" ? " group-overdue" : ""}`;
    const text = document.createElement("span");
    text.textContent = label;
    const count = document.createElement("span");
    count.className = "group-count";
    //: Done counts the server's total, not the page on screen.
    count.textContent = label === "Done" ? doneTotal : items.length;
    heading.append(text, ...(label === "Done recently" ? [] : [count])); // five of them is not a count of anything
    if (label === "Overdue") {
      const triage = smallButton("ph:funnel Sort out", "Keep, bin or reschedule each", () =>
        loadReminders.act("triage", items)
      );
      heading.appendChild(triage);
    }
    groupsBox.appendChild(heading);
    const ul = document.createElement("ul");
    ul.className = "entry-list";
    ul.dataset.group = label;
    //: Keyed by id (L462): an unchanged row is the node already drawn, so only a changed row is rebuilt.
    //: The signature carries what the row shows that the reminder does not: its group, its "in 5 minutes", the edit form.
    for (const reminder of items) {
      //: The row being edited is never rebuilt under the words being typed (every minute, or as it came due).
      const sig = editingReminderId === reminder.id ? "edit" : `${label}|${relativeWhen(reminder.due_at)}|${JSON.stringify(reminder)}`;
      ul.appendChild(reminderRows.row(reminder.id, sig, () => reminderItem(reminder, label)));
    }
    groupsBox.appendChild(ul);
    if (label === "Done") lazyScript("/js/reminder-edit.js").then(() => remindersDone.watch(ul));
  }
};

//: Which row holds focus, by id, its place in the list and whether it is the tick box.
function reminderFocusHeld(box) {
  const rows = [...box.querySelectorAll("li[data-id], li[data-conv-id]")];
  const row = document.activeElement?.closest?.("li[data-id], li[data-conv-id]");
  if (!row || !box.contains(row)) return null;
  return { el: document.activeElement, id: row.dataset.id ?? row.dataset.convId, index: rows.indexOf(row), tick: document.activeElement.matches('input[type="checkbox"]') };
}

//: Puts focus back on the same row's control, or the row now in its place when that one has left the list
//: (never its fading copy, `.row-leave`), or `add` when the list has none. The chat list uses both too.
function reminderFocusBack(box, held, add = "reminder-magic") {
  const gone = (el) => el.closest?.(".row-leave");
  const now = document.activeElement;
  if (!held || (now && now !== document.body && box.contains(now) && !gone(now))) return;
  if (held.el.isConnected && !gone(held.el)) return held.el.focus({ preventScroll: true });
  const rows = [...box.querySelectorAll("li:is([data-id], [data-conv-id]):not(.row-leave)")];
  const row = rows.find((li) => (li.dataset.id ?? li.dataset.convId) === held.id) || rows[Math.min(held.index, rows.length - 1)];
  ((row?.querySelector(held.tick ? 'input[type="checkbox"]' : 'button, input, select, [tabindex="0"]') || row) ?? $(add))?.focus({ preventScroll: true });
}

//: The same words as the server's `matches`: every word somewhere in the reminder.
loadReminders.words = (r) => [r.text, r.description, r.location, ...(r.people || []), r.target_title].filter(Boolean).join(" ").toLowerCase();
loadReminders.matches = function (r, q) {
  const hay = loadReminders.words(r);
  return q.toLowerCase().split(/\s+/).filter(Boolean).every((word) => hay.includes(word));
};
loadReminders.none = (q) => (q ? `No reminders match “${q}”.` : reminderFilter === "done" ? "Nothing completed yet." : "All clear: nothing open.");
loadReminders.say = (box, typed, q, rows) => window.meaningSay?.(box, q !== typed && rows.length && q);
//: `typed`, or it with its slips put right when it finds nothing open as typed (meaning.js).
loadReminders.spelled = async (typed, open) =>
  (typed && (await lazyScript("/js/meaning.js"), window.meaningSpelled?.(typed, (await open.catch(() => [])).map(loadReminders.words)))) || typed;

// A count of due-or-overdue reminders on the Reminders tab button, so you
// notice them from any tab.
function updateReminderBadge(reminders) {
  const button = $("tab-btn-reminders");
  if (!button) return;
  const now = new Date();
  const open = (reminders || []).filter((r) => !r.done);
  const due = open.filter((r) => reminderDueText.rings(r) <= now).length;
  // The status bar's reminder slot is fed from here rather than from its own
  // fetch: this function is the one place both callers of /reminders land, so
  // the bar and the tab badge cannot disagree and no second timer exists to
  // drift from the first.
  reminderCounts = { open: open.length, due };
  syncNotifBlocked(); // a first reminder brings its Allow line now
  renderStatusBar();
  syncPhoneMoreRuns();

  let badge = button.querySelector(".tab-badge");
  //: The name is the words on the tab, badge and all (UX7, label-content-name-mismatch).
  button.setAttribute("aria-label", due ? `Reminders ${due}` : "Reminders");
  if (!due) {
    badge?.remove();
    return;
  }
  if (!badge) {
    badge = document.createElement("span");
    badge.className = "tab-badge";
    button.appendChild(badge);
  }
  badge.textContent = ` ${due}`;
  badge.title = `${nounCount(due, "reminder")} due`;
}

let editingReminderId = null;

//: Lazy acts (reminder-triage.js) arrive as events, so the file adds no global names.
loadReminders.act = (name, detail) => lazyScript("/js/reminder-triage.js").then(() => document.dispatchEvent(new CustomEvent(`reminders:${name}`, { detail })));

//: A tick on a reminder, from its row or the home widget (L-general-4674): one act, one Undo.
loadReminders.tick = (reminder, checkbox) => lazyScript("/js/reminder-edit.js").then(() => loadReminders.ticked(reminder, checkbox));

//: The reminders whose time was assumed (quickadd.js `qaAssume`), by the time they were given: a time changed since is the person's own.
loadReminders.assumed = (reminder) => JSON.parse(prefs.get("assumedTimes") || "{}")[reminder.id] === reminder.due_at;

function reminderItem(reminder, label) {
  const li = document.createElement("li");
  li.dataset.id = reminder.id; // flashReminder's own hook, same shape as #entry-list's data-id
  li.dataset.swipeRight = reminder.done ? "Reopen" : "Done"; // the phone's swipe (initRowSwipe)
  if (label === "Overdue") li.classList.add("overdue");
  if (reminder.priority && reminder.priority !== "normal") {
    li.classList.add(`priority-${reminder.priority}`);
  }

  if (editingReminderId === reminder.id) {
    //: The form is its own lazy file (reminder-edit.js): only an edit needs it.
    lazyScript("/js/reminder-edit.js").then(() => li.replaceChildren(reminderEditForm(reminder)));
    return li;
  }

  const row = document.createElement("div");
  row.className = "entry-meta";

  const checkbox = document.createElement("input");
  checkbox.type = "checkbox";
  checkbox.checked = reminder.done;
  checkbox.title = reminder.done ? "Reopen" : "Mark done";
  checkbox.setAttribute("aria-label", `${checkbox.title}: ${reminder.text || "this reminder"}`);
  checkbox.addEventListener("change", () => loadReminders.tick(reminder, checkbox));
  row.appendChild(checkbox);

  const text = document.createElement("span");
  text.className = "reminder-text";
  text.textContent = reminder.text;

  const target = reminderTarget(reminder);
  const facts = reminderItem.facts(reminder, text, target, () => edit(), label);
  text.addEventListener("dblclick", () => edit()); // the words open Edit (L-general-4680)
  //: A finger has no double click: one tap opens it (L-timeline-3165). Picking rows takes the tap first.
  text.addEventListener("click", (event) => !event.ctrlKey && !event.metaKey && !event.target.closest("a, button") && matchMedia("(pointer: coarse)").matches && edit());
  const main = document.createElement("div");
  main.className = "reminder-main";
  main.append(text, facts);
  drawMentions(text);
  row.appendChild(main);
  if (reminder.moved) ensureModule("movedLines").then((ok) => ok && main.append(movedLines.reminder(reminder)));

  const actions = document.createElement("span");
  actions.className = "entry-actions";
  const late = (run) => () => lazyScript("/js/reminder-edit.js").then(run);
  const snooze = (when) => late(() => snoozeReminderTo(reminder, when()))();
  const inMinutes = (minutes) => () => new Date(Date.now() + minutes * 60 * 1000);
  const tomorrow = () => presetDate("tomorrow");
  const edit = () => {
    editingReminderId = reminder.id;
    loadReminders();
  };
  //: The mouse's short ways: the menu beside them has all three, so a row is two Tab stops and not five.
  const quick = (label, title, run) => {
    const button = smallButton(label, title, run);
    button.tabIndex = -1;
    button.classList.add("row-quick");
    button.setAttribute("aria-label", `${button.textContent.trim()} “${reminder.text}”`);
    actions.append(button);
  };
  if (!reminder.done) {
    quick("+1h", "Snooze one hour", () => snooze(inMinutes(60)));
    quick("ph:arrow-right Tomorrow", `Snooze to tomorrow ${presetDate.says()}`, () => snooze(tomorrow));
  }
  quick("ph:pencil-simple Edit", "Edit this reminder", edit);
  //: One menu holds every act (INBOX 393). The snoozes and Edit are on the row
  //: for a mouse and in here too: a finger's row has the ⋯ alone.
  const menuItems = [];
  if (target) menuItems.push({ label: target.label, run: target.open, group: "go" });
  if (!reminder.done) {
    menuItems.push(
      { label: `ph:clock-countdown Snooze ${presetDate.snooze()} minutes`, run: () => snooze(inMinutes(presetDate.snooze())), group: "snooze" },
      { label: "ph:clock-clockwise Snooze 1 hour", run: () => snooze(inMinutes(60)), group: "snooze" },
      { label: "ph:arrow-right Snooze to tomorrow", run: () => snooze(tomorrow), group: "snooze" }
    );
  }
  menuItems.push({ label: "ph:pencil-simple Edit", run: edit, group: "edit" });
  menuItems.push({ label: "ph:check-square-offset Select", title: "Pick several (Ctrl+click)", run: () => lazyScript("/js/row-select.js").then(() => document.dispatchEvent(new CustomEvent("rows:select", { detail: li }))), group: "edit" });
  menuItems.push(
    { label: "ph:copy-simple Duplicate", run: late(() => loadReminders.duplicate(reminder)), group: "edit" },
    { label: "ph:stack Move to space…", run: () => moveThingsToSpace("reminder", [reminder.id], loadReminders), group: "edit" },
    { label: "ph:chat-circle Ask Atlas about this", run: () => askAtlasAboutThing("reminder", reminder.text, reminder.private), group: "go" },
    { label: "ph:arrow-u-up-left Referenced by", run: () => referencedBy("reminder", reminder.id, reminder.text), group: "go" },
    { label: "ph:copy Copy text", run: async () => (await copyToClipboard(reminder.text)) && toast(voiceLine("done", "Copied")), group: "go" },
    //: One reminder as a calendar event (`GET /reminders/{id}/export.ics`,
    //: WORLD_CLASS_PLAN section 17 row 7): the way it reaches a phone's
    //: calendar without a server in the middle. Imported twice, it updates
    //: rather than duplicates, since the file's UID is the reminder's own.
    {
      label: "ph:calendar-plus Add to calendar (.ics)",
      run: () => downloadFromApi(`/reminders/${reminder.id}/export.ics`, `reminder-${reminder.id}.ics`),
      group: "go",
    },
    //: The same event on a provider's own add-event page, filled in. The
    //: server only builds the address (`GET /reminders/{id}/calendar-links`);
    //: nothing is sent anywhere until this press opens the page, and a
    //: private note's words are never in it. What a provider's page has no place for is said here, before the press;
    //: the calendar file above carries all of it.
    {
      label: `ph:google-logo Add to Google Calendar${/;(?:HOLIDAYS|NOTON)=/.test(reminder.recurring) ? " (days left out stay in)" : ""}`,
      run: late(() => snoozeReminderTo.calendarPage(reminder.id, "google")),
      group: "go",
    },
    {
      label: `ph:microsoft-outlook-logo Add to Outlook${reminder.repeat_words ? " (once, no repeat)" : ""}`,
      run: late(() => snoozeReminderTo.calendarPage(reminder.id, "outlook")),
      group: "go",
    },
    //: A deleted reminder goes to the recycle bin (WORLD_CLASS_PLAN 5 item
    //: 10); Undo restores the same reminder, its id and its target kept.
    //: Bin with Undo, in the lazy reminder-edit.js: only a press needs it.
    { label: "ph:trash Move to bin", run: late(() => loadReminders.binOne(reminder)), group: "remove", danger: true }
  );
  actions.appendChild(kebabMenu(menuItems, `Actions for the reminder “${reminder.text}”`));
  row.appendChild(actions);
  li.appendChild(row);
  return li;
}

//: **One line of facts under the words, in their own column**: when it is due first, since that
//: is what the list is read for, then the repeat, the early alert, the place and the note. The
//: date stood at the row's far end, 900px from its words, and gave way to the actions on hover.
reminderItem.facts = (reminder, text, target, edit, label) => {
  const facts = document.createElement("div");
  facts.className = "entry-links reminder-facts";
  const due = document.createElement("span");
  due.className = "entry-date";
  //: The day and clock, then how far off (dog2 item 8); an event's start and end, called one (L-general-4725).
  if (reminder.kind === "event") {
    const on = new Date(reminder.due_at) <= Date.now() && reminderDueText.over(reminder) >= Date.now() ? "on now" : relativeWhen(reminder.due_at);
    due.textContent = `Event, ${reminderDueText.span(reminder.due_at, reminder.end_at)} · ${on}`;
  } else due.textContent = `${reminderDueText(reminder.due_at)} · ${relativeWhen(reminder.due_at)}`;
  //: Under a heading that names the day, the clock (decision 29): the full date stays in the title.
  if (reminder.kind !== "event" && ["Today", "Tomorrow"].includes(label)) {
    due.title = reminderDueText(reminder.due_at);
    due.textContent = `${parseServerTime(reminder.due_at).toLocaleTimeString([], { hour: "numeric", minute: "2-digit", ...clockOptions() })}${label === "Today" ? ` · ${relativeWhen(reminder.due_at)}` : ""}`;
  }
  facts.appendChild(due);
  //: Either priority is words on the facts line, so neither is colour alone (uisweep-1011) and both are said one way.
  if (reminder.priority === "high" || reminder.priority === "low") {
    const level = chip(reminder.priority === "high" ? "High priority" : "Low priority", "tag");
    level.classList.add("chip-priority");
    level.title = "Set in Edit this reminder";
    facts.appendChild(level);
  }
  if (reminder.recurring && reminder.recurring !== "none") {
    const words = reminder.repeat_words || reminder.recurring;
    const repeat = chip(`Repeats ${words}`, "tag");
    facts.appendChild(repeat);
  }
  if (reminder.alert_words) {
    facts.appendChild(chip(`Alert ${reminder.alert_words}`, "tag"));
  }

  if (reminder.people?.length) facts.appendChild(chip(`With ${reminder.people.join(", ")}`, "tag"));
  if (reminder.location) facts.appendChild(chip(`At ${reminder.location}`, "tag"));
  if (target && (reminder.target_title || reminder.entry_preview)) {
    const noteChip = chip(`${target.word}: ${reminder.target_title || reminder.entry_preview}`, "link", target.open);
    noteChip.title = target.label.replace(/^ph:\S+ /, "");
    facts.appendChild(noteChip);
  }
  if (!reminder.done && reminder.brief) lazyScript("/js/reminder-notify.js").then((ok) => ok && announceReminders.chip(facts, reminder));
  if (!reminder.done && loadReminders.assumed(reminder)) facts.appendChild(chip("Time assumed · change", "link", () => edit()));
  return facts;
};

//: **What a reminder is about, and the way to it** (WORLD_CLASS_PLAN 1.3,
//: row 15). A reminder used to point at a note only, so a board's said "Open
//: its note" and flashed nothing in the Notes list; a document could not have
//: one. `target_kind` comes from the server, which knows a board from a note.
function reminderTarget(reminder) {
  const kind = reminder.target_kind || (reminder.entry_id ? "note" : null);
  if (kind === "document" && reminder.document_id) {
    return { icon: thingIcon("document"), word: "Document", label: `${thingIcon("document")} Open its document`, open: () => openThing("document", reminder.document_id) };
  }
  if ((kind === "board" || kind === "map") && reminder.entry_id) {
    const icon = thingIcon(kind);
    return { icon, word: kind === "map" ? "Map" : "Board", label: `${icon} Open its ${kind}`, open: () => openThing(kind, reminder.entry_id) };
  }
  if (kind === "note" && reminder.entry_id) {
    return { icon: thingIcon("note"), word: "Note", label: `${thingIcon("note")} Open its note`, open: () => openThing("note", reminder.entry_id) };
  }
  return null;
}

// Relative time that works both ways: "in 2 hours" (future) and "3 days ago"
// (past). relativeTime() only handles the past, which is wrong for reminders.
//: Through `parseServerTime`, like every other reader of a server time
//: (audit 2026-10-05, FE-16): the server keeps a zone-less `due_at` as UTC.
//: The one way a reminder's time is written, in its row and in every toast about it ("Tue, Dec 8, 8:43 AM"; L-ui-modernisation-361).
function reminderDueText(value) {
  const when = value instanceof Date ? value : parseServerTime(value);
  return clockOptions.day(when, { weekday: "short", day: "numeric", month: "short", hour: "numeric", minute: "2-digit", ...clockOptions() }) || "";
}

function relativeWhen(iso) {
  const when = parseServerTime(iso);
  if (!when) return "";
  const diff = when.getTime() - Date.now();
  const mins = Math.abs(diff) / 60000;
  if (mins < 0.75) return diff >= 0 ? "now" : "just now";
  if (mins < 60) return relativeSpan(diff / 60000, "minute");
  if (mins < 1440) return relativeSpan(diff / 3600000, "hour");
  return relativeDays(Math.round((new Date(when).setHours(0, 0, 0, 0) - new Date(Date.now()).setHours(0, 0, 0, 0)) / 86400000));
}

//: From a day away it is the calendar's days that are counted, never the hours: 10 on Monday was "in 1 day" on Saturday night.
function relativeDays(days) {
  const far = Math.abs(days);
  if (far < 7) return relativeSpan(days, "day", "auto");
  return far < 60 ? relativeSpan(days / 7, "week") : far < 345 ? relativeSpan(days / 30, "month") : relativeSpan(days / 365.25, "year");
}

//: "auto" is "tomorrow" and "yesterday" where "always" is "in 1 day".
function relativeSpan(amount, unit, numeric = "always") {
  return new Intl.RelativeTimeFormat("en", { numeric }).format(Math.round(amount), unit);
}

// Convert an ISO timestamp to the value a <input type=datetime-local> wants.
function toLocalInputValue(iso) {
  const d = new Date(iso);
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

// A named quick-due preset -> a concrete Date.
function presetDate(preset) {
  const d = new Date();
  d.setSeconds(0, 0);
  switch (preset) {
    case "30m":
      d.setMinutes(d.getMinutes() + 30);
      break;
    case "1h":
      d.setHours(d.getHours() + 1);
      break;
    case "3h":
      d.setHours(d.getHours() + 3);
      break;
    case "tonight":
      // If it's already past 7pm, "tonight" can only mean tomorrow evening.
      if (d.getHours() >= 19) d.setDate(d.getDate() + 1);
      d.setHours(19, 0, 0, 0);
      break;
    case "tomorrow":
      d.setDate(d.getDate() + 1);
      presetDate.usual(d);
      break;
    case "tomorrowpm":
      d.setDate(d.getDate() + 1);
      d.setHours(14, 0, 0, 0);
      break;
    case "weekend": {
      // The coming Saturday morning; on a Saturday or Sunday, the next one.
      const daysToSaturday = (6 - d.getDay() + 7) % 7 || 7;
      d.setDate(d.getDate() + daysToSaturday);
      d.setHours(10, 0, 0, 0);
      break;
    }
    case "nextweek":
      d.setDate(d.getDate() + 7);
      presetDate.usual(d);
      break;
    default:
      break;
  }
  return d;
}

//: **When reminders ring** (Settings, General; L-general-4740): the usual time ("09:00"), a day set to it,
//: a clock as a button says it ("9am", or "09:00" on a 24 hour one), the quick snooze's minutes, and when
//: quiet hours end (null outside them). The server's twin is core/ring_times.py.
presetDate.time = () => prefsCache?.reminder_time || "09:00";
presetDate.usual = (day) => (day.setHours(...presetDate.time().split(":").map(Number), 0, 0), day);
presetDate.says = (clock = presetDate.time()) => {
  if (!new Intl.DateTimeFormat([], { hour: "numeric", ...clockOptions() }).resolvedOptions().hour12) return clock;
  const [h, m] = clock.split(":").map(Number);
  return `${h % 12 || 12}${m ? `:${String(m).padStart(2, "0")}` : ""}${h < 12 ? "am" : "pm"}`;
};
//: The named times on a menu, null for the ones that say a length or a day.
presetDate.label = (name) => ({ tonight: `Tonight ${presetDate.says("19:00")}`, tomorrow: `Tomorrow ${presetDate.says()}`, tomorrowpm: `Tomorrow ${presetDate.says("14:00")}` })[name];
presetDate.snooze = () => prefsCache?.snooze_minutes || 10;
presetDate.quietEnd = (at = new Date()) => {
  const [from, until] = (prefsCache?.quiet_hours || "").split("-");
  if (!until || from === until) return null;
  const now = `${String(at.getHours()).padStart(2, "0")}:${String(at.getMinutes()).padStart(2, "0")}`;
  if (!(from < until ? now >= from && now < until : now >= from || now < until)) return null;
  const end = new Date(at);
  if (now >= until) end.setDate(end.getDate() + 1);
  end.setHours(...until.split(":").map(Number), 0, 0);
  return end;
};

// --- the due time, split across two fields ------------------------------------
// #reminder-due stays the single source of truth (every caller already writes
// it), and these two keep the visible date/time inputs in step with it. Going
// through one setter is what stops the hidden value and the fields drifting
// apart, which would show one time and save another.

function setDue(localValue) {
  $("reminder-due").value = localValue || "";
  syncPartsFromDue();
  updateDueReadout();
}

function syncPartsFromDue() {
  const raw = $("reminder-due").value;
  const [date, time] = raw.split("T");
  $("reminder-date").value = date || "";
  // datetime-local may carry seconds; the time field wants HH:MM.
  $("reminder-time").value = (time || "").slice(0, 5);
}

function syncDueFromParts() {
  const date = $("reminder-date").value;
  const time = $("reminder-time").value || presetDate.time();
  // A date with no time is still a usable intention; a time with no date
  // isn't, so that combination is left alone until a date is picked.
  $("reminder-due").value = date ? `${date}T${time}` : "";
  updateDueReadout();
}

// A plain-English echo of whatever is in the datetime field. The raw
// "27/07/2026 11:20 AM" is hard to sanity-check at a glance; "in about 3
// hours: Monday 27 July, 11:20" is not (user-reported).
function updateDueReadout() {
  const readout = $("reminder-due-readout");
  if (!readout) return;
  const raw = $("reminder-due").value;
  if (!raw) {
    readout.textContent = "No time set";
    readout.classList.add("muted");
    return;
  }
  const when = new Date(raw);
  if (Number.isNaN(when.getTime())) {
    readout.textContent = "That date doesn't look right";
    return;
  }
  const minutes = Math.round((when.getTime() - Date.now()) / 60000);
  const pretty = clockOptions.day(when, {
    weekday: "short",
    day: "numeric",
    month: "short",
    hour: "numeric",
    minute: "2-digit",
    ...clockOptions(),
  });
  let relative;
  if (minutes < 0) relative = "in the past";
  else if (minutes < 1) relative = "in under a minute";
  else if (minutes < 60) relative = `in ${minutes} min`;
  else if (minutes < 60 * 24) relative = `in about ${Math.round(minutes / 60)} h`;
  else {
    const days = Math.round(minutes / (60 * 24));
    relative = `in ${nounCount(days, "day")}`;
  }
  setLabel(readout, `ph:alarm ${relative}: ${pretty}`);
  readout.classList.toggle("error", minutes < 0);
}

// True when the compose form is untouched, nothing typed anywhere. Only then
// is it safe to move the due time out from under the user.
function reminderComposeIsPristine() {
  return (
    !$("reminder-text").value.trim() &&
    !$("reminder-magic").value.trim() &&
    $("reminder-priority").value === "normal" &&
    $("reminder-recurring").value === "none" && !$("reminder-is-event").checked
  );
}

// Re-seed the due time whenever the tab is opened on an untouched form, so it
// is always relative to now rather than to whenever the app happened to start
// (user request). A half-written reminder is never disturbed.
function refreshReminderDefaults() {
  if (!$("reminder-due").value || reminderComposeIsPristine()) {
    setDue(defaultDueValue());
  } else {
    syncPartsFromDue();
    updateDueReadout();
  }
}

// Magic Add (`magicAddReminder`) is quickadd.js's, with the chips.

// The old Wave O poller is gone: a stray setInterval beside the rewritten
// checkDueReminders ran it twice (double requests, a race on the announced
// ids). One poller now; it guards on authToken() (see checkDueReminders).

// Default due time for new reminders: tomorrow morning, 9am.
// The field starts at today's date and the current time, so the common case
// is a small nudge rather than re-typing the whole thing. It used to jump to
// 9am tomorrow, which was wrong far more often than it was right. Rounded up
// to the next five minutes so the default isn't already in the past by the
// time you press Add.
function defaultDueValue() {
  const due = new Date();
  due.setSeconds(0, 0);
  due.setMinutes(Math.ceil((due.getMinutes() + 1) / 5) * 5);
  return toLocalInputValue(due.toISOString());
}

onSurface("reminders", () => {
  lazyScript("/js/row-select.js"); // Ctrl or Shift+click picks several rows
});

//: In this boot file rather than app.js, whose gzipped size is a ratchet;
//: `initAuth` (spaces-find.js's last line) calls it after this file loads.
//: Answers whether the token is still live (false on a 401), so the boot
//: path can go to the lock screen before drawing a page whose every widget
//: would fail (the owner, INBOX 597: "after the loading screen, it goes to
//: this blank dashboard for a couple seconds then goes to the lock screen").
async function refreshMediaSession() {
  if (!authToken()) return false;
  try {
    //: Through `api` (tests/test_no_bare_fetch.py), silent so a 401 does
    //: not raise the lock screen itself: the boot path does that.
    await api("/auth/media-session", { method: "POST", silent: true });
    return true;
  } catch (error) {
    // Offline or the server is gone: the boot path says so on its own.
    return !error?.isLockout;
  }
}

// --- the opening curtain ---------------------------------------------------------
//: Here rather than in app.js, whose gzipped size is a ratchet
//: (tests/test_static_compression.py); `initAuth` (called at the end of
//: spaces-find.js) and the unlock are its only callers, both after this file.
//: **One curtain, lifted once** (INBOX 577, the owner: "loading up the app is
//: very laggy or visually slow. it is visually not clean and glitchy even
//: though it may not be"). Measured before (`scratchpad/ui-sweeps/
//: smooth1005-boot.js`, 1440x900): the splash cut to the shell the moment
//: `/auth/status` answered, and the shell then built itself in view: the
//: dashboard's greeting, clock and widgets arrived over the next 600ms and
//: pushed the page down twice (layout shift 0.025 after the unlock, 0.073
//: with sign-in off), while the companion played its entrance under the
//: lock screen and was simply there when it lifted.
//:
//: Now whatever covers the window when the app starts (the splash, or the
//: lock screen once the password is in) stays up while the first tab draws,
//: then fades once, over a finished page: the lock card says "Opening…" on
//: its button meanwhile. It is the shared arrival (`pageArrives`,
//: navigation-tabs.js) with the curtain in place of the page being left, and
//: it holds for PAGE_LATE_MS at most: a slow server shows the page's outline
//: whole, never a page filling in from the top (the owner, 2026-12-22).
//: The companion waits for the lift (`nameMarkBuddyCurtained`).
function curtainShell(ready) {
  const root = document.documentElement;
  root.classList.add("shell-curtain");
  lazyScript("/js/page-outline.js");
  const lift = () => {
    root.classList.remove("shell-curtain");
    hideBootSplash();
    liftLockScreen();
  };
  const page = $(`tab-${document.body.dataset.tab}`);
  delete page.dataset.arrived; //: an unlock after a lock draws it again
  const arrival = pageArrives(page, null, { hold: PAGE_LATE_MS, shown: lift });
  arrival.sole = true; //: its outline stays until the whole of it is there: a slow server showed an empty hero, then a panel at a time
  lazyScript("/js/page-ahead.js").then(() => {
    window.pageAhead?.(document.body.dataset.tab);
    //: The faces and the companion come once the page is up and still (lazy-entries.js).
    pageArrives.after(() => {
      loadCharactersIdle();
      notesListIdle().then(renderNotesRail.warm);
    });
  });
  //: And the dashboard, when it is the first tab (`dashShown`): its widgets, its hero line and its first steps (L-world-class-879).
  arrival.ready(Promise.resolve(ready).then(() => arrival.to.id === "tab-dashboard" && window.dashShown));
}

//: The lock screen after a password: it fades rather than vanishing, and
//: takes its `hidden` (which everything else reads as "unlocked") once the
//: fade is done. A prompt borrowing the overlay is not this.
function liftLockScreen() {
  const overlay = $("lock-overlay");
  setBusy($("lock-submit"), false);
  if (overlay.classList.contains("hidden") || overlay.dataset.mode === "prompt") return;
  overlay.classList.add("lock-leaving");
  const gone = () => {
    overlay.classList.remove("lock-leaving");
    // Not when it was asked for again meanwhile (a lock pressed during the fade).
    if (overlay.dataset.mode !== "prompt" && prefs.get("token", null)) overlay.classList.add("hidden");
  };
  setTimeout(gone, reducedMotionWanted() ? 0 : 220);
}
