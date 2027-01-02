// settings.js: the settings modal, the logs console, and appearance (theme,
// accent, curated palettes, saved looks, the background art preview).
// Split out of app.js (§88.3; HISTORY.md has the split's full account).
//
// Load order: everything here that reaches into another file is a runtime
// call inside a function or a listener, never a parse-time reference. The
// exception is `applyAppearance()` (with `startBgArt()`) and
// `renderBrandLogo()`, called at the very end of this file: they read
// functions defined here, so from app.js's top level they threw. The head's
// pre-paint script already applied the saved look, so the later call
// changes nothing a person can see.
//
// Deliberately left in app.js: `applyPalette()`, the brand emblem, the
// UI-state mirroring (`watchMirroredUiKeys`) with `LOOK_KEYS`, and the AI
// status pill (app-shell chrome with callers everywhere). The other Settings
// sections render inside the modal this file drives, from wherever their
// code lives.

//: Every section id, and a new one is invisible until it is in this list, 
//: `showSettingsSection` un-hides by iterating it, so a section left out is
//: rendered, in the DOM, and never shown. Found by driving it: the Extras
//: panel had five rows in it and a nav button that appeared to do nothing.
const SETTINGS_SECTIONS = ["models", "searchindex", "preferences", "personas", "skills", "tools", "memory", "websearch", "general", "appearance", "templates", "shortcuts", "account", "privacy", "extras", "filing", "tasks", "data", "logs", "help", "about"];

// Which settings section is on screen. The Background tasks list polls while
// it is open, and needs to know that it is.
let currentSettingsSection = "general";

//: **Every pane opens with its own name** (the owner's de-vibecoding pass:
//: seven panes began with a title and eleven began mid-thought, with a
//: description, a status line or a group's small label). The ones without a
//: head get the nav's own label as the same heading the others use
//: (a `.dock.settings-pane-title`, styled in 07-whiteboard-misc.css), made
//: once and kept, so the word in the list and the word over the pane can
//: never disagree.
//: **Arrow keys walk the pane list**, the way a sidebar of sections moves
//: in every settings window people know: Up and Down go to the previous and
//: next pane and open it, Home and End to the first and last. Tab still
//: leaves the list for the pane, so nothing a keyboard user relied on moves.
document.getElementById("settings-nav")?.addEventListener("keydown", (event) => {
  //: Page Up and Page Down still read the pane from the list (INBOX 426 u's
  //: reading keys, now that a click leaves the focus here: INBOX 467).
  if ((event.key === "PageDown" || event.key === "PageUp") && document.activeElement?.closest("#settings-nav")) {
    const scroller = settingsScroller(currentSettingsSection);
    if (scroller) {
      event.preventDefault();
      scroller.scrollBy({ top: (event.key === "PageDown" ? 1 : -1) * scroller.clientHeight * 0.9 });
    }
    return;
  }
  if (!["ArrowDown", "ArrowUp", "Home", "End"].includes(event.key)) return;
  const buttons = [...document.querySelectorAll("#settings-nav button[data-section]")]
    .filter((b) => b.getClientRects().length);
  const at = buttons.indexOf(document.activeElement);
  if (at < 0) return;
  event.preventDefault();
  const next =
    event.key === "Home" ? 0
      : event.key === "End" ? buttons.length - 1
        : Math.max(0, Math.min(buttons.length - 1, at + (event.key === "ArrowDown" ? 1 : -1)));
  buttons[next].focus();
  //: Walking the list keeps the focus in it (the next arrow has to land on the
  //: next entry); only choosing one by Enter, Space or the pointer hands the
  //: focus on to the section's heading (`focusSettingsHeading`).
  settingsNavWalking = true;
  buttons[next].click();
  settingsNavWalking = false;
});
let settingsNavWalking = false;

function settingsScroller(name) {
  const host = $(`settings-${name}`)?.parentElement;
  if (host?._scroller?.contains(host) && host._scrollerAt === innerWidth) return host._scroller;
  for (let el = host; el; el = el.parentElement) {
    const overflow = getComputedStyle(el).overflowY;
    if (overflow === "auto" || overflow === "scroll") {
      host._scroller = el;
      host._scrollerAt = innerWidth;
      //: Where it sits, read in its own scroll event (layout is clean there), so a pane switch
      //: resets it only when it has moved: writing `scrollTop` on every open laid out the
      //: just-shown window inside the press (79 ms style and 17 layout at 4x, L-general-1108).
      if (!el._topWatched) {
        el._topWatched = true;
        el.addEventListener("scroll", () => { el._top = el.scrollTop; }, { passive: true });
      }
      return el;
    }
  }
  return null;
}

//: **A picked row keeps a row of room** (INBOX 1696 e, the owner: a row picked
//: "right at the bottom in the settings sidebar and other sidebars" should
//: "scroll a little down to give comfortable room for the selected item unless
//: it is the last item"). Measured before at 1440x560: the Settings nav's
//: bottom row stayed 12px under the edge (and 1440x260, a notes sidebar row
//: 3.3px above it). The row is brought to its own height inside its sidebar's edge (half the
//: sidebar at most), with the box's own `scrollTop`, never `scrollIntoView`,
//: which walks every ancestor; the last and first rows stop at the end, as
//: the scroll clamps. A property of menus.js's `nearestScrollParent`, not a
//: name in the shared scope (tests/test_global_scope_ratchet.py), and here, a
//: boot script past the gzip budget's eager set (tests/test_static_compression.py:
//: notes-list.js had 1 byte to spare). DESIGN.md, the row-room recipe.
nearestScrollParent.reveal = function revealRow(row, box = row && nearestScrollParent(row), smooth = false) {
  if (!row?.isConnected || !box) return 0;
  //: A list the page itself scrolls has no sidebar edge to keep room at.
  if (box === document.documentElement) return row.scrollIntoView({ block: "nearest" }), 0;
  //: The edge seen: a sidebar taller than the window ends at the window.
  const rect = box.getBoundingClientRect();
  //: Nor under what stands over its top (`scroll-padding`: the Settings list's own search field).
  const have = { top: Math.max(rect.top + (parseFloat(getComputedStyle(box).scrollPaddingTop) || 0), 0), bottom: Math.min(rect.bottom, innerHeight) };
  const at = row.getBoundingClientRect();
  if (have.bottom <= have.top || !at.height) return 0;
  const room = Math.min(at.height, Math.max(0, (have.bottom - have.top - at.height) / 2));
  const delta = at.bottom > have.bottom - room ? at.bottom - have.bottom + room : at.top < have.top + room ? at.top - have.top - room : 0;
  //: Whole pixels away from the row, as `scrollTop` rounds.
  if (Math.abs(delta) >= 1) box.scrollTo({ top: box.scrollTop + (delta > 0 ? Math.ceil(delta) : Math.floor(delta)), behavior: smooth ? "smooth" : "auto" });
  return delta;
};
//: A row just added takes the focus (when a field is given) and is brought into view; every add-row list calls this one.
nearestScrollParent.revealAdded = function revealAdded(row, field = null) {
  field?.focus();
  nearestScrollParent.reveal(row);
};
//: The notes sidebar: a pick (a press, or Enter, which presses) redraws the list inside the row's own click
//: (`renderSidebar`), so on the way back up the redrawn current row is brought in.
onSurface("notes", () => {
  //: In the next frame, as the Settings nav's is: straight after the redraw it laid the window out inside the press (96ms at 4x CPU).
  $("category-list")?.addEventListener("click", (event) => { const list = event.currentTarget; afterFrames(() => nearestScrollParent.reveal(list.querySelector('li[aria-current="true"]')), 1); });
});

//: The list's rows for the pane shown, written first, on the page the press left clean: moving the Tab stop off the
//: focused button asks whether it can still take focus, which lays the page out (57 to 157ms in the click at 4x when
//: it came after the pane's writes).
showSettingsSection.markNav = (name) => {
  for (const button of document.querySelectorAll("#settings-nav button")) {
    const on = button.dataset.section === name;
    button.classList.toggle("active", on);
    //: One Tab stop for the list, on the open page; the arrows walk the rest (L-ui-modernisation-3122).
    button.tabIndex = on ? 0 : -1;
    button.ariaCurrent = on ? "page" : null;
  }
};

//: Where the section being left stands, read before the switch writes anything.
showSettingsSection.leaves = (name) => {
  const [leaving, coming] = [currentSettingsSection, name].map((section) => document.getElementById(`settings-${section}`));
  if (leaving && leaving !== coming && !leaving.classList.contains("hidden") && !coming?.dataset.arrived) pageArrives.stay(leaving, true);
};
//: A scroller never looked for has not been scrolled since: it is found after the frame, as its walk up reads the style
//: of a window the press has just opened (67 ms at 4x).
showSettingsSection.toTop = (name) => {
  const scroller = $(`settings-${name}`)?.parentElement?._scroller;
  if (!scroller) afterFrames(() => setTimeout(() => settingsScroller(name)), 1);
  if (scroller?._top) {
    scroller.scrollTop = 0;
    scroller._top = 0;
  }
};
//: The section Settings was closed on is not a page being left: it stood in the opening window until the one asked for
//: had come, and holding it there laid the window out inside the press.
showSettingsSection.closedOn = (section) => {
  if (section !== currentSettingsSection) document.getElementById(`settings-${currentSettingsSection}`)?.classList.add("hidden");
};
//: `settle`: the first match of a settings search (`showFirstSettingsMatch`) paints the pane first; what is not on its face (the back/forward
//: entry, the job-run lines) runs two frames on, if that pane is still the one shown; the pane's selects are enhanced before its first frame, so none shows native (L-ui-modernisation-455).
function showSettingsSection(name, settle = false) {
  showSettingsSection.leaves(name);
  showSettingsSection.markNav(name);
  //: Each pane is a surface of its own, built on its first visit (L675).
  surfaceBuild(`settings-${name}`);
  //: The pane's controls leave the form state the browser saves into each history entry: `pushState` (the
  //: switch's own `recordTabVisit`) walks every control in the document on the click's frame, 13 to 15 ms
  //: at 4x for Settings' 580 (L-ui-modernisation-1366). The panes are filled by script, so a restore was never wanted.
  for (const control of $(`settings-${name}`)?.querySelectorAll("input:not([autocomplete]):not([type=password]), select:not([autocomplete]), textarea:not([autocomplete])") || []) control.setAttribute("autocomplete", "off");
  //: The companion's one-time nudge (avatars.js) may show when Appearance
  //: is first opened.
  if (name === "appearance") nameMarkBuddyHint(true);
  //: Help's tour buttons are drawn by tour.js, a lazy bundle.
  if (name === "help") renderTourReplay();
  //: Help's topics (about 2,100 nodes, from the Guide's own table, settings-find.js) are
  //: drawn when Help is shown or Settings is searched (filterSettings), not on every open; `?.` covers a bundle that failed to load.
  if (name === "help") window.renderHelpTopics?.(true);
  const arrival = pageArrives.part($(`settings-${name}`), SETTINGS_SECTIONS.map((section) => `settings-${section}`));
  //: Reported: reopening Settings lands on Models "but the scroll doesn't
  //: reset", so the first section opened halfway down. The section's own
  //: scrolling ancestor goes back to the top whenever the section changes.
  showSettingsSection.toTop(name);
  document.dispatchEvent(new Event("settings-section-shown")); // the jump row marks the top again (`paneTabsFollow`)
  currentSettingsSection = name;
  if (name === "about") window.loadChangelog?.(); // the 1 MB changelog is fetched with About, not every open (L-general-161)
  // Part of the same back/forward stack every tab and sub-tab already lives
  // in (app.js's tabHistory): asked for directly. Safe to call on every
  // section switch, restores included: recordTabVisit no-ops both when
  // nothing actually changed and while a back/forward move is in progress
  // (tabHistory.navigating), the same guard showNotesSection already relies
  // on for Notes' own sub-tabs.
  if (!settle) recordTabVisit("settings", name);
  for (const section of SETTINGS_SECTIONS) {
    $(`settings-${section}`).classList.toggle("hidden", section !== name);
  }
  enhanceAllSelects($(`settings-${name}`));
  ensureSettingsPaneTitle($(`settings-${name}`), name);
  ensureSettingsFoldAll($(`settings-${name}`));
  window.echoSettingsPaneTitle?.(name);
  window.watchPaneHead?.($(`settings-${name}`));
  //: Loaded on the first open of Settings (settings-find.js).
  if (typeof settingsSectionOpened === "function") settingsSectionOpened(name);
  //: The chosen pane's row keeps a row of room in the sidebar (INBOX 1696 e).
  //: A frame on: the section was just switched, and this walk's style reads (`nearestScrollParent`) plus two
  //: rects laid the window out inside the press (54ms style and 14 layout at 4x, INBOX 1111).
  if (!$("settings-search").value) afterFrames(() => nearestScrollParent.reveal(document.querySelector(`#settings-nav button[data-section="${name}"]`)), 1);
  updatePeekAvailability(name);
  //: The pane already in front has no arrival, and is filled all the same: an Undo there left the old value in its field.
  if (!arrival) fillSettingsSection(name);
  arrival?.ready(fillSettingsSection(name));
  //: The "Last run" lines on this section's controls, and the Background jobs
  //: overview (INBOX 438): one fetch fills every line on the page.
  if (!settle) return refreshJobRuns();
  afterFrames(() => {
    if (currentSettingsSection !== name) return;
    recordTabVisit("settings", name);
    refreshJobRuns();
  }, 2);
}


// Peek fades the settings panel so a colour change is visible on the page
// behind it. Two details make it work: the fade is on the BACKGROUND via
// color-mix rather than element opacity (opacity would fade the swatches and
// controls too, making the thing you are judging harder to see), and it clears
// itself whenever the panel is closed or you leave Appearance, a settings
// panel left semi-transparent on the Logs screen just looks broken.
function setSettingsPeek(on) {
  const modal = $("settings-modal");
  const button = $("settings-peek");
  modal.classList.toggle("peeking", !!on);
  // A button that toggles has to *say* it is pressed, the class on the modal
  // is the visible half, and `aria-pressed` is the half a screen reader hears.
  if (button) {
    button.setAttribute("aria-pressed", String(!!on));
    button.classList.toggle("is-on", !!on);
  }
}

function updatePeekAvailability(section) {
  const button = $("settings-peek");
  const appearance = section === "appearance";
  if (button) button.classList.toggle("hidden", !appearance);
  if (!appearance) setSettingsPeek(false);
}

//: `learned` and `adapt` were panes: saved chats and bookmarks still say so, and the name is now a group's id (L-ui-modernisation-2868).
function settingsLanding(section, scrollToId) {
  //: No panel is out, so a line that says one is goes, however it came to be left (the owner, 2026-12-23).
  if (!document.body.classList.contains("appearance-open")) {
    document.querySelector(".appearance-popped")?.remove();
    $("settings-appearance")?.classList.remove("appearance-popped-out");
  }
  const named = $(`settings-${section}`);
  return scrollToId || (named?.matches("details") ? named.id : null);
}

//: **Popped out, Appearance answers its own links** (L-ui-modernisation-19): a help
//: badge or the companion's menu landed on the window's "open in its own panel" note,
//: not on the control. The panel holds the control, so the panel is where it lands.
async function answerFromAppearancePanel(scrollToId) {
  const found = scrollToId && $(scrollToId);
  if (found && (await ensureModule("settingsUi"))) openSettingRow({ el: found, section: "appearance" });
  else document.querySelector(".appearance-panel button[aria-current]")?.focus();
}

// `scrollToId`: a quick-access link into one setting buried in a long
// section (e.g. "Search relevance" in Search and index, from the Dashboard, the Ask
// sub-tab, or Chat) needs to land on that control, not just the top of
// Preferences: otherwise it's a link to "somewhere in here, scroll and
// find it yourself", which is what it was before this existed.
async function openSettingsModal(section = "general", scrollToId = null) {
  //: The body is fetched on the first open (L-world-class-760), begun at the gear; an open that comes first (palette,
  //: link, key) waits here, before the build would read it with a blocking request (L-general-161).
  if (SURFACES.pending("settings")) await SURFACES.load("settings");
  //: Built first: the control lookups below read the lazy body (settings-body.js).
  surfaceBuild("settings");
  if (scrollToId && window.openAppearancePanel?.reveal?.($(scrollToId))) return; // a setting the panel holds is shown there
  //: **The control names its own section** (INBOX 444). A caller that passes
  //: both used to be right only until the control moved: Search relevance went
  //: from General to Search and index and every link to it opened a section
  //: that no longer held it. The control is the truth, so the section is read
  //: from where it sits now, and the one the caller named is only the answer
  //: when the control is not in the markup at all.
  overlayReturnFocus = document.activeElement;
  window.uiSettlingUntil = performance.now() + 400;
  scrollToId = settingsLanding(section, scrollToId);
  if (scrollToId) {
    const holder = $(scrollToId)?.closest(".settings-section");
    if (holder?.id.startsWith("settings-")) section = holder.id.slice("settings-".length);
  }
  if (!SETTINGS_SECTIONS.includes(section)) section = "general"; // a name no pane has opened an empty window
  const popped = document.body.classList.contains("appearance-open");
  if (popped && section === "appearance") return answerFromAppearancePanel(scrollToId);
  surfaceBuild("settings");
  //: **The window's own listeners arrive before the window does** (the gzip budget, settings-controls.js). Only the
  //: first open waits, so a later caller still finds the window open straight after the call. The wait is for the whole
  //: module: a constant from its first file let an open during the load call `.refresh`, which its last file sets.
  if (!ensureModule.ready.has("settingsControls") && !(await ensureModule("settingsControls"))) return lazyLoadFailed("Settings");
  window.uiSettlingUntil = performance.now() + 400; // again: a first open's files outlast the first mark, and the companion's reaction read the window half built (60 to 90ms at 4x)
  showSettingsSection.closedOn(section);
  const arrival = pageArrives($("settings-modal").querySelector(".modal-card, .card"));
  $("settings-modal").classList.remove("hidden");
  $("settings-modal").dispatchEvent(new Event("panel-open", { bubbles: true })); // minimised: the pill gives it back (panel-movable.js)
  document.body.classList.add("settings-open");
  for (const select of $("settings-modal").querySelectorAll("select")) if (!select.closest(".settings-section")) enhanceSelect(select);
  //: Your face in the head (`#settings-profile-btn`) redrawn on every open:
  //: reported still showing an older look (the owner at release) and not
  //: reproduced, so whatever path changed the look without a repaint, the
  //: window never opens on a stale one. After a drawn frame: a new face's measure paid the window's restyle (L264).
  afterFrames(() => setTimeout(paintUserMarks), 1);
  //: A frame on: focusing a button in a window just un-hidden lays the whole window out inside
  //: the press (60ms style + 12 layout at 4x), and the reads after it laid out a second time.
  afterFrames(() => $("settings-close").focus(), 1);
  //: What a pane shows that can change while the window is closed is read per pane, now for a built pane and
  //: at its build for the rest (settings-controls.js; L675: reading it here built About, Data and Appearance).
  openSettingsModal.refresh?.();
  //: The setting search's results, each long section's index and the model
  //: cards arrive with the first open (lazy-entries.js `LAZY_MODULES.settingsUi`);
  //: every call into them is behind a `typeof` guard.
  await ensureModule("settingsUi");
  //: The search rows are read in idle slots from here, so the first key finds them (settings-find.js).
  window.settingRowsScan?.warmSoon?.(1500);
  onSurface("settings-help", () => window.helpPage?.credits());
  showSettingsSection(section);
  arrival?.ready();
  const models = openSettingsModal.models();
  if (scrollToId) {
    //: **The landing waits for what its own section draws, not for the models**: it scrolled once `/models/suggested`
    //: had answered, so on a slow computer the page moved under a press already begun and the press was lost
    //: (Account, Forget PIN on a Mac; 1.5 s late here with that answer held 1.5 s).
    await openSettingsModal.drawnFor(section, models);
    requestAnimationFrame(() => settingLandOn(scrollToId));
  }
  await models;
}
//: The jump of a deep link, once its section is on screen.
function settingLandOn(id) {
  const found = $(id);
  if (!found) return;
  //: A deep link into a folded group opens the fold first (a closed
  //: `details.settings-fold` has no box, so the jump below would be
  //: skipped and the link would land on the section's top).
  for (let fold = found.closest("details"); fold; fold = fold.parentElement?.closest("details")) fold.open = true;
  window.toolGroupOpen?.(found);
  // **Scroll to what the user can see.** `enhanceSelect` replaces every
  // `<select>` with an opener button and keeps the native one as a 1x1
  // transparent box, so a deep link scrolled to nothing visible and flashed
  // an invisible element. `.select-shell` wraps both: it is the target; a
  // select never enhanced has no shell and is its own target.
  const target = found.closest(".select-shell") || found;
  // No layout box (a setting gated on a missing backend is hidden outright):
  // the section still opens, where the explanation lives; scroll and flash are skipped.
  if (!target.getClientRects().length) return;
  //: **The ring is `flashRevealed`'s now** (app.js), the one every
  //: catalogue row lands with. This used to add `flash` alone, which
  //: draws only on an element that already carries `flash-target`: the
  //: one caller whose group did (Search relevance) got a ring, and a deep
  //: link to anything else scrolled and drew nothing. Measured while
  //: making the Tools and features rows land on their settings.
  flashRevealed(target);
  // The helper takes the ring off again (a static outline under reduced motion would stay).
}

//: What a link's landing waits for: the Models pane is drawn by the models' answer, any other by its own reads.
openSettingsModal.drawnFor = (section, models) => (section === "models" ? models : openSettingsModal.drawn);
openSettingsModal.models = async () => {
  if (!suggestedCatalog) {
    suggestedCatalog = await apiJson("/models/suggested").catch(() => null);
  }
  //: The Models pane opens on the page's own "Checking the models…" and
  //: `renderSettings` only ran once the refresh below answered, so a status
  //: already known (the poll has run since boot) is painted at once, and one
  //: not yet known gets the pane's placeholders, which `renderSettings` takes
  //: off when it has an answer.
  if (modelStatus) renderSettings();
  else showSkeletons($("models-skeleton"), 2);
  refreshModelStatus();
};

//: **"Learned: manage"** (WORLD_CLASS_PLAN I9): the small link every invention's
//: own surface carries (the morning card, a margin card, the question list,
//: Rediscover) into Settings, Learned from your notes, kept to `kind` when the surface
//: has one, so a wrong fact is fixed where it is met. The list is already
//: filtered by `#learned-kind`; setting it and firing `change` is all it takes.
openSettingsModal.learnedLink = function learnedLink(kind = "") {
  return smallButton("ph:sliders-horizontal Learned: manage", "Open what Atlas learned, to fix or remove a fact", async () => {
    await openSettingsModal("learned");
    const filter = $("learned-kind");
    if (!filter) return;
    filter.value = kind;
    filter.dispatchEvent(new Event("change", { bubbles: true }));
  });
};

function closeSettingsModal() {
  //: The address and the title go back to the tab under it (router.js).
  ensureModule("quickNote").then(() => routerSettle());
  const search = $("settings-search");
  //: Only a box that was typed in needs putting back (perf audit 1108 P12: the empty pass was a 396 ms task at 4x).
  if (search?.value) {
    search.value = "";
    filterSettings("");
  }
  // Always cleared on the way out. A panel that reopens semi-transparent
  // reads as a rendering bug, not as a setting anyone chose.
  setSettingsPeek(false);
  //: A select's list escapes to <body> while it is open, so it does not go
  //: away with the window: closing Settings with one open left the list
  //: floating over the page (measured, scratchpad/ui-sweeps/menus.js).
  closeActionMenus();
  //: Focus first, then hide (INBOX 1726: 123ms, 105 forced layout at 4x): the reads find a clean page.
  focusBackTo(overlayReturnFocus, "#settings-btn");
  overlayReturnFocus = null;
  //: The page is arriving as it is when Settings opens (L-general-1106): the companion's timers read after this hide
  //: (`getAnimations` flushes all style), and held 105ms of it at 4x on the Dashboard; they wait out the window.
  window.uiSettlingUntil = performance.now() + 400;
  $("settings-modal").classList.add("hidden");
  document.body.classList.remove("settings-open");
}

// --- logs viewer (Wave A) ---------------------------------------------------------

// The ring buffer discards its oldest record silently once it is full, which
// makes a busy hour and a quiet one look identical: 200 rows either way, with
// no way to tell whether the top row is the start of the story or the middle.
// That is worst in exactly the case the viewer exists for, chasing something
// that keeps failing, where the repetition is what pushed the first occurrence
// out of the window.
// --- the log console (§1) -------------------------------------------------
//
// Asked for directly: this screen should read "like the terminal running in
// the background, with key errors flagged", not a list you refresh by hand.
//
// One array holds both sources so a single screen answers "what just
// happened". The server's records arrive on a stream; the browser's are
// already in memory. They are merged and sorted by time, because a browser
// error and the request that caused it are the same event seen from two ends,
// and reading them apart is what made this screen hard to use.

const LOG_LEVEL_RANK = { DEBUG: 0, LOG: 0, INFO: 1, WARN: 2, WARNING: 2, ERROR: 3, CRITICAL: 4 };

let logRecords = [];
let logStreamAbort = null;
let logStreamCursor = 0;
let logStreamRetry = null;
let logFollowPinned = true; // false once the user scrolls up to read something
let logErrorsSinceOpened = 0;
let logScreenOpen = false;
// "List" (structured rows, foldable tracebacks) or "Terminal" (raw lines,
// styled like a real console, see .log-terminal). Same persistence pattern
// as timeline-view: a per-browser display preference, not
// something worth round-tripping through /preferences.
let logView = prefs.get("logView", null) === "terminal" ? "terminal" : "list";

function logLevelRank(level) {
  return LOG_LEVEL_RANK[String(level || "").toUpperCase()] ?? 1;
}

// What the list holds; the buffers themselves are smaller. Here, not in settings-log.js: the boot error recorder sorts before that file loads.
const MAX_LOG_ROWS = 1000;
function sortLogRecords() {
  // Stable on equal timestamps, so records logged in the same millisecond keep
  // the order they arrived rather than shuffling on every repaint.
  logRecords.sort((a, b) => (a.time < b.time ? -1 : a.time > b.time ? 1 : 0));
  if (logRecords.length > MAX_LOG_ROWS) {
    logRecords = logRecords.slice(-MAX_LOG_ROWS);
  }
}

function renderActiveLogView() {
  if (logView === "terminal") renderLogTerminal();
  else renderLogList();
}

// Errors that have arrived since the screen was last opened, shown on the nav
// item so a failure in the background is noticed without going looking.
function bumpLogErrorBadge(record) {
  if (logScreenOpen || logLevelRank(record.level) < 3) return;
  logErrorsSinceOpened += 1;
  renderLogErrorBadge();
}

function renderLogErrorBadge() {
  const link = document.querySelector('#settings-nav button[data-section="logs"]');
  if (!link) return;
  let badge = link.querySelector(".log-error-badge");
  if (!logErrorsSinceOpened) {
    badge?.remove();
    return;
  }
  if (!badge) {
    badge = document.createElement("span");
    badge.className = "log-error-badge";
    // Clicking the badge opens the Logs screen already filtered to errors.
    // Set synchronously so it is in place before renderLogs() draws: the
    // badge is the only place a failure announces itself, so it should also
    // be the shortest way to the failure itself.
    badge.addEventListener("click", () => {
      $("log-source").value = "all";
      $("log-level").value = "error";
      $("log-filter").value = "";
    });
    link.appendChild(badge);
  }
  badge.textContent = logErrorsSinceOpened > 99 ? "99+" : String(logErrorsSinceOpened);
  badge.title = `${nounCount(logErrorsSinceOpened, "error")} since last look: press`;
}

// --- theme ----------------------------------------------------------------------

//: **A theme switch is one repaint, not a cross-fade and two canvas
//: rebuilds** (INBOX 202, the owner: "switching between light and dark mode
//: is realllly glitchy and takes a bit to load").
//:
//: Measured before this (`scratchpad/ui-sweeps/chrome202.js`,
//: `chrome202art.js`, headless at 1440x900): the click starts 24 CSS
//: transitions, on background-color and the four border colours, running
//: 120ms, 160ms and 200ms depending on which rule the surface got its
//: transition from. That is what "glitchy" describes: the app does not
//: change theme, it dissolves into the other one at three speeds at once,
//: while the 79 `backdrop-filter` surfaces re-composite over a ground that is
//: itself still moving.
//:
//: And the two generative canvases are torn down and rebuilt *inside the
//: click*: `startBgArt()` removes the p5 instance and its canvas and builds a
//: new sketch, and `refreshArtForTheme()` does the same to the dashboard
//: constellation. With the background art on, the click's own synchronous
//: work measured 10.9ms against 7.4ms with it off, and the canvas is visibly
//: absent while it is rebuilt, which is the "takes a bit to load" half.
//:
//: So: the colours are applied and their transitions finished before the first paint, which makes the
//: switch a single frame, and the canvas work is moved off the click to the
//: frame after the new colours have painted. Both rebuilds are coalesced, so
//: pressing the toggle five times rebuilds the art once rather than five
//: times.
const themeArtWait = { frame: 0, timer: 0 };

function repaintThemeAtOnce(apply) {
  apply(), document.dispatchEvent(new Event("appearance-changed")); // boards re-render on it (whiteboard-clipboard.js)
  //: No read here (L-general-502: a getComputedStyle flush was 50 to 227 ms forced at 4x). The new
  //: values start their transitions in the next frame's style pass; a ResizeObserver's
  //: report runs after that pass and before the paint, so the transitions are finished there and
  //: the frame paints the new colours in one step. L-general-537: this replaced a `theme-switching`
  //: class on the root (`* { transition: none }`) whose removal two frames later restyled every
  //: element a second time (1,645 elements, 92 ms at 4x); finishing touches only the few that
  //: transition.
  //: Not what moves: the switch that was pressed still slides.
  const MOVES = /^(transform|translate|rotate|scale|opacity)$/;
  const job = {
    read: () => document.getAnimations().filter((a) => a instanceof CSSTransition && !MOVES.test(a.transitionProperty)),
    write(started) {
      observeSize.stop(document.documentElement, job);
      for (const a of started) a.finish();
    },
  };
  observeSize(document.documentElement, job); // the shared observer (prefs.js): its report is that moment
}

function scheduleThemeArt() {
  cancelAnimationFrame(themeArtWait.frame);
  clearTimeout(themeArtWait.timer);
  //: The task after that frame: a frame's own callbacks run before it is painted, so the art held the new colours back.
  themeArtWait.frame = requestAnimationFrame(() => {
    themeArtWait.timer = setTimeout(() => {
      if (bgArtOn()) startBgArt();
      //: The dashboard constellation reads light-or-dark when it is built, so
      //: it is rebuilt too; it returns immediately when the dashboard is not on
      //: screen.
      refreshArtForTheme();
    });
  });
}

function toggleTheme() {
  const root = document.documentElement;
  // Current effective theme: explicit choice, else the OS preference.
  const current =
    root.dataset.theme ||
    (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  const next = current === "dark" ? "light" : "dark";
  prefs.set("theme", next); // remembered across restarts

  repaintThemeAtOnce(() => {
    root.dataset.theme = next;
    // Clear any custom background colour that would otherwise override the new theme
    prefs.remove("page-bg");
    prefs.remove("page-bg-dark");
    applyPageBackground(null);
    if (document.getElementById("page-bg-custom")) {
      document.getElementById("page-bg-custom").value = "#f5f7fb";
    }
    applyResolvedMode();
  });
  scheduleThemeArt();
  //: An open Appearance page says the mode too: left alone it showed the one before the press (L-ui-modernisation-6553).
  if (document.getElementById("theme-seg")?.checkVisibility() && typeof renderAppearance === "function") renderAppearance();
}

// --- Wave J: accent themes + generative background --------------------------------

// Simple accent presets. The colours themselves live in the CSS
// (:root[data-accent="…"]); this list just drives the swatch picker and
// gives the background art a hue to paint with.
const ACCENTS = [
  //: "indigo" is the stored name; it means the palette's own accent (Quiet's
  //: ink blue by default), so it is labelled Default (owner, 2026-10-12).
  { name: "indigo", label: "Default", swatch: "#4664f0" },
  { name: "emerald", label: "Emerald", swatch: "#0e9f6e" },
  { name: "rose", label: "Rose", swatch: "#ec4899" },
  { name: "amber", label: "Amber", swatch: "#d97706" },
  { name: "violet", label: "Violet", swatch: "#7c3aed" },
  { name: "teal", label: "Teal", swatch: "#0d9488" },
  { name: "sky", label: "Sky", swatch: "#0ea5e9" },
  { name: "lime", label: "Lime", swatch: "#65a30d" },
  { name: "crimson", label: "Crimson", swatch: "#dc2626" },
  { name: "fuchsia", label: "Fuchsia", swatch: "#c026d3" },
  { name: "slate", label: "Slate", swatch: "#475569" },
  { name: "sunset", label: "Sunset", swatch: "#f97316" },
  { name: "ocean", label: "Ocean", swatch: "#2563eb" },
  { name: "mint", label: "Mint", swatch: "#10b981" },
  { name: "grape", label: "Grape", swatch: "#9333ea" },
  //: Brief 95 (INBOX 858, "add more colour options"): nine more, chosen to
  //: fill the wheel's gaps (coral, gold, forest, navy, cyan, berry, olive,
  //: copper, lavender). Each is a fill; `accentTone` lifts or deepens it per
  //: mode, so none needs a CSS rule of its own.
  { name: "coral", label: "Coral", swatch: "#e8604c" },
  { name: "gold", label: "Gold", swatch: "#b8860b" },
  { name: "forest", label: "Forest", swatch: "#2f7d32" },
  { name: "navy", label: "Navy", swatch: "#1e3a8a" },
  { name: "cyan", label: "Cyan", swatch: "#0891b2" },
  { name: "berry", label: "Berry", swatch: "#be185d" },
  { name: "olive", label: "Olive", swatch: "#6b7a1f" },
  { name: "copper", label: "Copper", swatch: "#b4642d" },
  { name: "lavender", label: "Lavender", swatch: "#8b7cf6" },
];

function activeAccent() {
  // Goes through appearancePref so a theme's accent applies until you pick
  // one yourself, at which point yours wins.
  return appearancePref("accent");
}

// The colour the app is *actually* wearing right now. The generative art used
// to look this up from the ACCENTS list via localStorage, which only knows
// about the accent picker, so a curated palette changed every surface in the
// app except the two canvases, leaving them wearing the previous theme. The
// computed variable is the one source of truth once palettes can set it too.
//: Kept while what sets `--accent` stands: the root's palette, mode, theme and
//: accent, its inline accent, the custom CSS and the system scheme. Read fresh
//: it settled the style a press or a click had just dirtied (18 to 60ms at 4x,
//: INBOX 1534), and a class, the motion or the density says nothing about the
//: colour. Keyed on those values, not watched: a change made in this same task
//: is seen at once.
//: What decides every colour token, `more` naming the tokens set on the root itself.
currentAccentHex.system = matchMedia("(prefers-color-scheme: dark)");
currentAccentHex.worn = (...more) => {
  const root = document.documentElement;
  return [
    ...["palette", "mode", "theme", "accent", "contrast"].map((one) => root.dataset[one]),
    ...["--accent", ...more].map((one) => root.style.getPropertyValue(one)),
    prefs.get("custom-css", ""),
    currentAccentHex.system.matches,
    LOOK.turn,
  ].join("|");
};
function currentAccentHex() {
  const root = document.documentElement;
  const key = currentAccentHex.worn();
  if (currentAccentHex.kept?.key !== key) {
    currentAccentHex.kept = { key, value: getComputedStyle(root).getPropertyValue("--accent").trim() };
  }
  const computed = currentAccentHex.kept.value;
  if (computed) return computed;
  return (
    prefs.get("accent-custom", null) ||
    (ACCENTS.find((a) => a.name === activeAccent()) || ACCENTS[0]).swatch
  );
}


// Which accent the app actually wears, decided in one place.
//
// Two bugs came out of not having this. Both were reported as "with a theme
// selected, the individual colour controls can't be changed":
//
// 1. The accent swatches did nothing under any theme. `[data-accent]` rules
//    live at the top of the stylesheet and `[data-palette]` rules near the
//    bottom, both `:root[data-…]` and so both specificity (0,2,0): so the
//    palette won on source order alone, every time. Since every theme selects
//    a palette, picking an accent was visibly dead the moment a theme was on.
// 2. Clearing a manual accent left it applied. `applyAppearance` re-applied
//    every other setting but never the accent, so "clear my changes" removed
//    the stored value and the picker showed nothing selected while the app
//    carried on wearing the old colour.
//
// An explicit pick is written as an inline custom property, which beats any
// stylesheet rule and so beats the palette. No pick means no inline property,
// leaving the palette to supply the colour as it should. That is the
// documented layering, your change → theme → default, applied to colour.
// It owns `data-accent` as well as the inline property. Keeping the attribute
// in step matters even though the inline colour is what wins: the pre-paint
// script in index.html sets it from localStorage to avoid a flash, so a stale
// attribute survives a reload and re-colours the app from the stylesheet the
// moment the inline property is removed. That is what kept a cleared accent
// visible after "clear my changes".
function applyEffectiveAccent() {
  const root = document.documentElement;
  //: **A tab's own accent** (L-ui-modernisation-508): `accent-tabs` is `{tab: "#rrggbb"}`; the open tab's colour wins over the
  //: notebook's accent and goes through the same contrast-safe `accentTone` as a custom one.
  const tab = prefs.get("activeTab", null);
  const own = prefs.json("accent-tabs", {})[tab === "documents" ? "library" : tab];
  const custom = [own, prefs.get("accent-custom", null)].find((v) => v && hexRgb(v));
  // Only a *stored* accent is a deliberate choice; a theme never sets one.
  const chosen = prefs.get("accent", null);
  //: "indigo" is the stored name of Default, which is no accent: the palette's
  //: own shows (B57: picking Default after a colour painted the swatch's
  //: fallback #4664f0 inline over every palette).
  const preset = chosen && chosen !== "indigo" ? ACCENTS.find((a) => a.name === chosen) : null;
  if (preset) root.dataset.accent = preset.name;
  else delete root.dataset.accent;
  //: The opening wears the notebook's own pick, as picked: it takes only the hue (`--opening-hue`).
  root.style.setProperty("--opening-hue", prefs.get("accent-custom", null) || preset?.swatch || "");
  if (custom) return applyCustomAccent(custom); // a picked hex wins outright
  applyCustomAccent(preset ? preset.swatch : null);
}

// --- Wave O: expanded appearance controls -------------------------------------------
// Each preference is a data-attribute on <html> + a localStorage key, all
// applied before first paint by applyAppearance() so there's no flash.
const APPEARANCE_DEFAULTS = {
  fontsize: "normal",
  font: "system", // system | serif | mono
  density: "comfortable", // comfortable | compact | spacious
  "palette-dark": "", // another palette in dark mode; "" is the same one
  "palette-follow": "", // "day" or "season": the palette changes by itself (theme-boot.js `FOLLOWS`)
  "palette-own": "", // "#rrggbb/kind[/depth]": the colour your own palette is made from (own-palette.js)
  "note-font": "app", // app | serif | literata | readable | lexend | opendyslexic | mono: a note's own face (L-ui-modernisation-507)
  "code-font": "mono", // mono | courier: code's face, through `--mono`
  "read-leading": "normal", // tight | normal | roomy: a note's and a document's line height
  "read-measure": "standard", // narrow | standard | wide: how long a line of reading text runs
  glass: "on",
  // Performance mode (INBOX 49): "auto" turns it on for a small machine, 4
  // cores or 4 GB or fewer, and when the operating system asks for reduced
  // transparency; "on" and "off" are the person's own word. On, it takes the
  // glass blur and the animations off and runs the graph's physics at half
  // rate, whatever the three settings below say, without rewriting them, so
  // turning it back off restores exactly the look that was chosen.
  perf: "auto", // auto | on | off
  //: Motion (INBOX 1506): "follow" the system's reduced-motion request, "on" whatever it says, "off".
  //: Stored "auto" and "reduced" read as follow and off (`MOTION.choice`, theme-boot.js).
  motion: "follow",
  // Interface animations (the polish set): on plays them whatever reduced
  // motion says; off makes them instant (00-tokens-shell.css, `--ui-*`).
  "ui-motion": "on",
  // Background movement, separate from the interface-wide motion setting.
  // "auto" follows reduced-motion; "moving" is an explicit request that
  // overrides it; "still" never moves. This key was missing entirely, which
  // left the picker rendering blank (selectedIndex -1): so choosing "Moving"
  // looked like it did nothing, and there was no way at all to get the art
  // moving on a machine with reduced motion turned on.
  // "auto" follows the reduced-motion setting; "moving" is an explicit
  // request that overrides it; "still" never moves. This key was declared
  // twice, once here as "auto" and again below as "moving", after two
  // sessions fixed the same blank-picker bug independently. The later
  // declaration silently won, so the documented default was not the one
  // anybody got. One declaration, matching the <option> list and the hint
  // text that explains what "auto" means.
  "bg-motion": "auto", // auto | moving | still
  //: **Progress indicators, separate from everything above, and defaulting
  //: to "always" on purpose.** The background art's own key is the shape this
  //: copies; the *default* is what differs, and the reason is the whole point
  //: of the setting. Reported with a screenshot of a frozen "Thinking…":
  //: "the thinking and writing animation is completely broken, doesn't move."
  //: Reduced motion (the app's own Motion choice, Off, or the system's) had turned it into one static italic word, 
  //: which is also exactly what a hung app shows, so the setting had made the
  //: interface unable to tell the user whether anything was happening.
  //:
  //: Turning off "animations and transitions" is a statement about chrome. A
  //: spinner is not chrome. "always" keeps progress moving through this app's
  //: Motion choice, Off; the *operating system's* accessibility request is
  //: still obeyed (see `progressMotionWanted` in chat.js), and the indicator
  //: steps through a colour rather than freezing when it is.
  "progress-motion": "always", // always | auto | still
  //: The rotating word beside those same dots (chat.js's `wantsThinkingWords`,
  //: sheets-selects.js): on by default, since it is the feature being asked
  //: for. This table is only read for the Settings checkbox's own render;
  //: `wantsThinkingWords` reads `localStorage` directly.
  "show-thinking-words": "on", // on | off
  //: Generated faces (`nameMark`, avatars.js) blink and emote. Always by
  //: default (the owner: "I want the avatars animated by default"); only
  //: the faces on screen move (`watchNameMark`), so a long list costs what
  //: its visible rows cost. On hover and Off remain one click away.
  "avatar-motion": "always", // always | hover | off
  "avatar-follow": "on", // on | off
  "avatar-buddy": "off", // off | me | persona | atlas | custom
  //: How Atlas is drawn everywhere (atlas.js): the character, or the classic
  //: globe the owner asked to keep as a choice.
  "atlas-style": "character", // character | classic
  //: Which face the assistant's chat heads wear (chat-agent.js,
  //: `assistantAvatar`): Atlas, or the app's animated emblem. Atlas is what
  //: every head wore before the choice existed.
  "assistant-avatar": "atlas", // atlas | emblem
  //: Atlas's look (atlas.js, `atlasLook`). Auto, the default, follows Face
  //: looks (feminine there is a feminine Atlas, anything else masculine), and
  //: the select says so: it used to read Masculine while nothing was stored
  //: and Atlas was following Face looks anyway (OPEN.md, 0.3.3).
  "atlas-look": "auto", // auto | masculine | feminine
  "face-look": "mixed", // mixed (shown as Neutral) | masculine | feminine
  "dash-mark": "logo", // logo | atlas | me | persona
  // Half strength (was 90): a professional product has a quiet page
  // (UI_MODERNISATION_PLAN Phase 3). theme-boot.js and index.html carry the
  // same default: keep the three in step.
  "bg-intensity": "45",
  radius: "14", // global corner rounding, px
  // 14px, not 18. Blur radius is the exponential term in a backdrop-filter's
  // cost, and the published band worth staying inside is 8-15px. The slider
  // still reaches higher for anyone who wants it; this is what a fresh
  // profile gets. See `.glass` in css/03-dashboard-widgets.css for the
  // measured layer counts this multiplies across.
  "glass-blur": "14", // frosted-glass blur strength, px
  // Percent of a card's own base alpha that survives, separate dial from
  // blur strength above (how frosted vs. how clear). 100 renders identically
  // to before this setting existed.
  "glass-opacity": "100",
  // Off by default even while glass itself is on, a diagonal highlight is a
  // stronger visual statement than the blur/opacity dials above, worth
  // opting into rather than imposing. Turning glass on from off auto-sets
  // this to "on" (see #glass-toggle's own listener), so the full look shows
  // up without a second trip to Settings; the Shine dial at 0
  // afterward turns just the sheen back off without touching glass itself.
  "glass-sheen": "off",
  // Icon buttons in the same glass (css/glass-controls-lazy.css, fetched only
  // while this is on), and only while the glass look itself is on.
  "glass-controls": "off",
  // The flat looks' soft ground light (owner: "maybe it can be togglable").
  "page-wash": "on",
  //: A faint tile on the page ground (look-reach.js).
  "page-material": "none",
  // 0-100, how strong the sheen reads when it's on: its own dial, separate
  // from whether it's on at all.
  "glass-sheen-strength": "100",
  zoom: "100", // §37E: interface-wide scale, percent: multiplies the root font-size
  "bg-turn": "never", "bg-mix": "", "bg-hour": "look", "bg-pace": "calm", "bg-colours": "look", "bg-sky": "any", "bg-year": "now", "bg-face": "any", "bg-lean": "on",
  "bg-style": "aurora", // aurora | constellation | waves | bubbles | mesh | microbes | mycelium | dusk | ripples | fireflies | rain | wander | drift | contours | sand | marble
  palette: "default", // which curated colour set; themes select one
  // No accent by default: the palette supplies the colour until you pick one
  // yourself. Named here so appearancePref("accent") has a defined answer
  // rather than returning undefined and relying on a lookup miss.
  accent: "indigo",
  // Both of these arrived with their Settings controls and neither was listed
  // here, which is not a cosmetic omission, it took the borders and shadows
  // off the entire interface. `applyAppearance` writes them onto <html> as
  // custom properties, so a missing default became the literal strings
  // "undefined" and "NaN" on the root element. `border-style: undefined` is
  // invalid, so `border-style: var(--border-style) !important`, which is
  // `!important` and matches .card, input, textarea, select, .modal and
  // .sidebar: computed to `none` for all of them. `--shadow-intensity: NaN`
  // poisoned `--glass-shadow`'s rgba(), so every card's box-shadow computed to
  // `none` as well. The app rendered completely flat and borderless on a fresh
  // profile, and stayed that way until you happened to touch both controls.
  "border-style": "solid", // solid | dashed | none
  "shadow-intensity": "5", // percent; divided by 100 into --shadow-intensity
  // Matches the pre-paint script's own `pref("theme", "system")`. Without it
  // `applyThemeChoice(undefined)` took the else branch and stamped
  // `data-theme="undefined"` onto <html> on every fresh profile. The app still
  // looked right, because the palettes key off the resolved `data-mode`, but
  // it left a live element attribute that is neither "light", "dark" nor
  // absent, so any rule written as `:root:not([data-theme])` to mean "following
  // the system" would quietly never match.
  theme: "system", // light | dark | system
};

// --- curated visual themes ---------------------------------------------------------
// A theme is just a bundle of the same settings the individual controls write,
// so nothing here is a separate system that could drift from them. It sits as a
// LAYER between the app defaults and your own choices:
//
//     your manual change  →  the selected theme  →  the app default
//
// which is what makes "apply manual colour changes over a selected theme" work
// (user request). Picking a theme never erases a manual setting, and clearing a
// manual setting falls back to the theme rather than to the app default.
// A theme is a COMPLETE look: which colour palette to wear, plus the
// typography and shape that go with it. It deliberately does not carry colours
// of its own: main's palettes already own colour, with a matched light and
// dark set each, and a theme that also set `accent` would silently lose to
// them ([data-palette] rules come later in the stylesheet and win at equal
// specificity). One mechanism for colour, one for everything else.
//
// It sits as a LAYER between the app defaults and your own choices:
//
//     your manual change  →  the selected theme  →  the app default
//
// which is what makes "apply manual colour changes over a selected theme"
// work. Picking a theme never erases a manual setting, and clearing a manual
// setting falls back to the theme rather than to the app default.
const DEFAULT_THEME_PRESET = "utilitarian";

const THEME_PRESETS = {
  //: **Quiet utilitarian is the default look** (UI_MODERNISATION_PLAN
  //: decisions, 2026-09-23): used whenever no look has been chosen, see
  //: `activeThemePreset`. The old default is "Classic", kept exactly.
  //: No density of its own: it once set compact, which as the default
  //: scaled every spacing token to 0.75 across the app (owner: "the
  //: dashboard feels squished now"). Quiet is flat colour and small radii,
  //: not less room; density stays the reader's choice.
  utilitarian: {
    label: "Quiet utilitarian",
    values: { palette: "utilitarian", glass: "off", radius: "8" },
  },
  default: {
    label: "Classic",
    values: { palette: "default", glass: "on", radius: "14" },
  },
  paper: {
    label: "Editorial paper",
    values: { palette: "paper", glass: "off", radius: "4" },
  },
  mono: {
    label: "Technical mono",
    values: { palette: "mono", glass: "off", radius: "2", density: "compact" },
  },
  manuscript: {
    label: "Manuscript",
    values: {
      palette: "parchment", font: "serif", glass: "off",
      radius: "6", density: "spacious",
    },
  },
  terminal: {
    label: "Terminal",
    values: {
      palette: "carbon", font: "mono", glass: "off",
      radius: "2", density: "compact",
    },
  },
  study: {
    label: "Sage Study",
    values: { palette: "sage", font: "serif", glass: "on", radius: "16" },
  },
  abyss: {
    label: "Deep Ocean",
    values: {
      palette: "ocean", glass: "on", "glass-blur": "26", radius: "14",
    },
  },
  ember: {
    label: "Ember",
    values: { palette: "ember", glass: "on", radius: "12" },
  },
  orchid: {
    label: "Orchid",
    values: { palette: "plum", glass: "on", radius: "18" },
  },
  blueprint: {
    label: "Blueprint",
    values: {
      palette: "ocean", font: "mono", glass: "off",
      radius: "4", density: "compact",
    },
  },
  graphite: {
    label: "Graphite",
    values: { palette: "carbon", glass: "off", radius: "4" },
  },
  lagoon: {
    label: "Lagoon",
    values: { palette: "lagoon", glass: "on", radius: "14" },
  },
  //: Brief 95: two new looks, each on a palette of its own.
  midnight: {
    label: "Midnight",
    values: { palette: "midnight", glass: "on", radius: "12" },
  },
  rosewood: {
    label: "Rosewood",
    values: { palette: "rosewood", font: "serif", glass: "on", radius: "16" },
  },
  //: The twelve flat ones; what each sets is in theme-boot.js, which paints it first.
  fjord: {
    label: "Fjord", values: LOOK.themes.fjord },
  moss: {
    label: "Moss Garden", values: LOOK.themes.moss },
  pine: {
    label: "Pine Forest", values: LOOK.themes.pine },
  dusk: {
    label: "Dusk", values: LOOK.themes.dusk },
  cocoa: {
    label: "Cocoa", values: LOOK.themes.cocoa },
  onyx: {
    label: "Onyx", values: LOOK.themes.onyx },
  blossom: {
    label: "Blossom", values: LOOK.themes.blossom },
  heather: {
    label: "Heather", values: LOOK.themes.heather },
  clay: {
    label: "Clay", values: LOOK.themes.clay },
  newsprint: {
    label: "Newsprint", values: LOOK.themes.newsprint },
  seaglass: {
    label: "Seaglass", values: LOOK.themes.seaglass },
  aurora: {
    label: "Aurora", values: LOOK.themes.aurora },
  //: One look per kind of glass; the Settings note on each kind is in css/glass-material-lazy.css.
  ice: {
    label: "Ice", values: LOOK.themes.ice },
  smoke: {
    label: "Smoke", values: LOOK.themes.smoke },
  dew: {
    label: "Dew", values: LOOK.themes.dew },
  opal: {
    label: "Opal", values: LOOK.themes.opal },
};

//: A theme under the pointer in Settings (settings-controls.js previewTheme):
//: read before the manual layer, because a click would clear that layer.
const settingsLook = {
  quiet: 0,
  quietWords: "",
  themePreview: "",
  //: What a slider under the thumb says, before its release stores it (settings-controls-appearance.js).
  held: {},
  logFilterFromRun: false,
};
function activeThemePreset() {
  if (settingsLook.themePreview) return settingsLook.themePreview;
  //: No look chosen yet means the default look, not "no look": the default is
  //: a look like any other now (Quiet utilitarian), and theme-boot.js reads
  //: the same fallback so the first paint agrees.
  const name = prefs.get("themePreset", null) ?? DEFAULT_THEME_PRESET;
  return THEME_PRESETS[name] ? name : "";
}

// What the selected theme says about one setting, or undefined.
function themeValue(key) {
  const preset = THEME_PRESETS[activeThemePreset()];
  return preset ? preset.values[key] : undefined;
}

// The three layers, in order. `??` rather than `||` so a legitimate "0"
// (corner rounding) isn't treated as unset.
function appearancePref(key, fallback) {
  // `fallback` is the last resort, after the stored value, the active theme
  // and APPEARANCE_DEFAULTS. It exists because five call sites were already
  // passing one to a function that took a single parameter and dropped it on
  // the floor: so two settings resolved to `undefined` and wrote that word
  // into a CSS custom property. A defaulted parameter that is silently ignored
  // is worse than no parameter at all: it reads as a guarantee.
  //
  // The table is still the right place for a new setting's default. This just
  // means forgetting it degrades to the caller's intent rather than to
  // "undefined".
  return (
    settingsLook.held[key] ??
    (settingsLook.themePreview ? THEME_PRESETS[settingsLook.themePreview].values[key] : undefined) ??
    prefs.get(key, null) ?? themeValue(key) ?? APPEARANCE_DEFAULTS[key] ?? fallback
  );
}

// --- building a scheme from one colour ---------------------------------------
//
// Picking an accent is easy. Picking a page background that *goes* with it is
// the part people give up on and end up with a default they didn't choose: so
// the relationship is arithmetic rather than judgement: rotate the hue by a
// known amount, drop the saturation hard, and push the lightness to whichever
// end the current mode needs.
//
// Only two things are written: the accent and the page background. It would be
// easy to generate a dozen variables and much harder to undo, and both of
// these already have a Clear button and a place in the override layer that the
// rest of the appearance settings understand.

function hexToHsl(hex) {
  const [r, g, b] = (hexRgb(hex) || []).map((v) => v / 255);
  if (r === undefined) return null;
  const max = Math.max(r, g, b);
  const min = Math.min(r, g, b);
  const l = (max + min) / 2;
  if (max === min) return [0, 0, l * 100];
  const d = max - min;
  const s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
  let h;
  if (max === r) h = ((g - b) / d + (g < b ? 6 : 0)) / 6;
  else if (max === g) h = ((b - r) / d + 2) / 6;
  else h = ((r - g) / d + 4) / 6;
  return [h * 360, s * 100, l * 100];
}

function hslToHex(h, s, l) {
  const sat = Math.max(0, Math.min(100, s)) / 100;
  const light = Math.max(0, Math.min(100, l)) / 100;
  const hue = ((h % 360) + 360) % 360;
  const c = (1 - Math.abs(2 * light - 1)) * sat;
  const x = c * (1 - Math.abs(((hue / 60) % 2) - 1));
  const m = light - c / 2;
  const [r, g, b] =
    hue < 60 ? [c, x, 0] :
    hue < 120 ? [x, c, 0] :
    hue < 180 ? [0, c, x] :
    hue < 240 ? [0, x, c] :
    hue < 300 ? [x, 0, c] : [c, 0, x];
  const to = (v) => Math.round((v + m) * 255).toString(16).padStart(2, "0");
  return `#${to(r)}${to(g)}${to(b)}`;
}


// **A picked accent, made safe for the mode showing** (Brief 95, INBOX 858).
// The accent is a fill under `--on-accent` (white in light, near-black in
// dark), and one hex cannot be right in both: measured over the fifteen
// presets, the button text was under 4.5:1 on 14 of 30 preset and mode pairs
// (Mint 3.2:1 in light, Slate 2.5:1 in dark). `accentTone` keeps the hue and
// saturation and moves the lightness the least that clears 4.5:1 against the
// mode's ink, so a pick that already reads is returned as it is.
const ACCENT_MIN_RATIO = 4.5;

//: Relative luminance of an [r, g, b] triple; bg-art.js (lazy) uses it too.
function bgLuma(rgb) {
  const lin = (v) => { const c = v / 255; return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; };
  return 0.2126 * lin(rgb[0]) + 0.7152 * lin(rgb[1]) + 0.0722 * lin(rgb[2]);
}

function hexRatio(a, b) {
  const lum = (hex) => {
    const rgb = hexRgb(hex);
    return rgb ? bgLuma(rgb) : 0;
  };
  const [lo, hi] = [lum(a), lum(b)].sort((x, y) => x - y);
  return (hi + 0.05) / (lo + 0.05);
}

function accentInk(dark) {
  return dark ? "#0d1017" : "#ffffff";
}

//: The nearest shade of `hex` (same hue and saturation, least lightness change) that clears `min` against every ground;
//: `hex` itself when it already does, or when no shade can. The colour picker's judge asks it too.
function readableTone(hex, grounds, min = ACCENT_MIN_RATIO) {
  const reads = (tone) => grounds.every((ground) => hexRatio(tone, ground) >= min);
  const hsl = !reads(hex) && hexToHsl(hex);
  if (!hsl) return hex;
  const [h, s, l] = hsl;
  const at = (x) => reads(hslToHex(h, s, x));
  let best = hex, moved = 101;
  for (const end of [0, 100]) {
    // An end that reads is searched straight to (black's side in light, white's in dark); between two grounds neither
    // does, so the first step on the way that reads is found first. Then twelve halvings.
    let pass = end, fail = l;
    for (let i = 1; !at(pass) && i <= 100; i++) pass = l + ((end - l) * i) / 100;
    if (!at(pass)) continue;
    for (let i = 0; i < 12; i++) {
      const mid = (pass + fail) / 2;
      if (at(mid)) pass = mid;
      else fail = mid;
    }
    const far = Math.abs(pass - l);
    if (far < moved) [best, moved] = [hslToHex(h, s, pass), far];
  }
  return best;
}

//: **A person's own hex, drawn in either mode**: the nearest shade that reads on each mode's card (3:1 as a mark, 4.5
//: for words), chosen by `color-scheme`, so a change of mode repaints nothing. Stored values are never touched.
readableTone.both = (hex, min = 3) => `light-dark(${readableTone(hex, ["#ffffff"], min)}, ${readableTone(hex, ["#1d212e"], min)})`;

function accentTone(hex, dark) {
  return readableTone(hex, [accentInk(dark)]);
}

// A user-chosen accent overrides the preset palette via inline custom
// properties; clearing it falls back to the data-accent presets. The soft,
// surface, hover and text tones all follow from the mode-safe tone: soft
// and the blob here, the surface (the tone itself, so what you pick is what
// a button wears), and hover and text from it in the stylesheet
// (`--accent-surface-hover`, `--accent-text`).
function applyCustomAccent(hex) {
  const root = document.documentElement;
  const dark = root.dataset.mode === "dark";
  const tone = hexRgb(hex) ? accentTone(hex, dark) : null;
  const parts = hexRgb(tone)?.join(", ");
  if (!parts) {
    for (const name of ["--accent", "--accent-soft", "--accent-surface", "--blob-a"]) {
      root.style.removeProperty(name);
    }
    return;
  }
  root.style.setProperty("--accent", tone);
  root.style.setProperty("--accent-surface", tone);
  root.style.setProperty("--accent-soft", `rgba(${parts}, ${dark ? 0.18 : 0.14})`);
  root.style.setProperty("--blob-a", `rgba(${parts}, 0.30)`);
}

function applyPageBackground(hex) {
  const root = document.documentElement;
  if (hex && CSS.supports("background", hex)) root.style.setProperty("--page", hex);
  else root.style.removeProperty("--page");
}

// The custom page background for the mode that is actually showing.
//
// `page-bg-dark` is only set by the scheme builder, which knows both. A
// background picked by hand from the colour input stays one colour in both
// modes, which is what picking one colour means.
function currentPageBackground() {
  const dark = prefs.get("page-bg-dark", null);
  if (dark && resolvedTheme() === "dark") return dark;
  return appearancePref("page-bg");
}

// User CSS lives in one stylesheet we own, so applying and clearing is clean.
//
// A constructed stylesheet rather than a <style> tag, because the app now
// sends `style-src 'self'`, and an injected <style> is exactly what that
// refuses: this feature was the one thing the strict policy broke. Adopted
// sheets are not inline content, so they are unaffected, and this is what the
// API was added for. Keeping the tag would have meant 'unsafe-inline' on every
// page, which would also have re-permitted style injected through note text.
let userCssSheet = null;

function applyCustomCss(css) {
  const supported =
    typeof CSSStyleSheet !== "undefined" &&
    "replaceSync" in CSSStyleSheet.prototype &&
    "adoptedStyleSheets" in Document.prototype;
  if (!supported) return applyCustomCssLegacy(css);

  //: The same words again restyle nothing: swapping a sheet's rules restyles the page even when they are equal, and
  //: `applyAppearance` comes through here on every press.
  if (applyCustomCss.now === (css || "")) return;
  applyCustomCss.now = css || "";
  if (!userCssSheet) {
    userCssSheet = new CSSStyleSheet();
    document.adoptedStyleSheets = [...document.adoptedStyleSheets, userCssSheet];
  }
  try {
    // Invalid CSS throws here rather than being silently dropped, which is an
    // improvement: a <style> tag with a typo in it just did nothing.
    userCssSheet.replaceSync(css || "");
  } catch (err) {
    console.warn("Custom CSS was rejected:", err);
  }
}

// Only for a browser without constructable stylesheets (pre-2019 Chrome, or
// Safari before 16.4). Such a browser is old enough that it likely predates
// the CSP directive that makes this necessary in the first place.
function applyCustomCssLegacy(css) {
  let tag = document.getElementById("user-css");
  if (!tag) {
    tag = document.createElement("style");
    tag.id = "user-css";
    document.head.appendChild(tag);
  }
  tag.textContent = css || "";
}

// Applied once at startup (called from the pre-paint path) and on change.
// A machine that will feel every blurred layer: the two signals a browser
// gives without a permission prompt. `deviceMemory` is Chromium-only and
// capped at 8, so a missing value never counts as small on its own. Two
// cores, not four: a 4-thread laptop is common and runs the glass fine, and
// the owner wants the frosted art on by default, so only a machine that is
// small on memory or down to two threads is switched without being asked.
function smallMachine() {
  return (
    (navigator.deviceMemory && navigator.deviceMemory <= 4) ||
    (navigator.hardwareConcurrency && navigator.hardwareConcurrency <= 2)
  ) === true;
}

function lessTransparencyWanted() {
  return window.matchMedia("(prefers-reduced-transparency: reduce)").matches;
}

// What Performance mode resolves to right now. theme-boot.js repeats this
// reading for the first paint; keep the two in step.
function perfModeOn() {
  const pref = appearancePref("perf");
  if (pref === "on") return true;
  if (pref === "off") return false;
  return smallMachine() || lessTransparencyWanted();
}

//: **Height-aware density** (WORLD_CLASS_PLAN 22.1 item 2, the owner's
//: laptop: 1366x768 at 125%, 614px of window). With nothing chosen (Auto),
//: a window 700px tall or less is Compact and any other takes the look's own
//: density; a choice in Appearance always wins. theme-boot.js makes the same
//: call before first paint.
const DENSITY_SHORT = window.matchMedia("(max-height: 700px)");

function effectiveDensity() {
  const chosen = prefs.get("density", null);
  if (chosen) return chosen;
  return DENSITY_SHORT.matches ? "compact" : appearancePref("density");
}

//: A window that crosses 700px tall changes Auto's answer.
//: Its reads run after the frame that drew the resize (`resizeNextFrame`), not as the first reader of its restyle
//: (L-general-555: 111 to 116ms forced style on the graph at 4x CPU).
//: The density alone: the whole of `applyAppearance` applied the palette again, which built the dashboard's art
//: and the graph's colours anew for a window made shorter (47 to 116ms of forced style each time at 4x CPU).
DENSITY_SHORT.addEventListener("change", () => resizeNextFrame({ write() {
  if (!prefs.get("density", null)) {
    document.documentElement.dataset.density = effectiveDensity();
    applyDashDensity(dashDensity(), { persist: false });
  }
  settingsReadouts.auto?.();
} }));

//: **Where a label's icon sits: on its words' cap-height centre** (INBOX
//: 592, after 494 and 503). A flex row centres boxes, and a line of words'
//: box is centred on the font's ascent and descent, which is not where the
//: words are: in DejaVu Sans (the sandbox) that centre falls within 0.02em of
//: the capitals' middle, in Segoe UI (the owner's Windows) 0.064em above it,
//: because Segoe's ascent is tall. So a centred icon beside centred words
//: read right in every sweep here and high on Windows, and the per-family
//: drops written to correct it (0.05em in a chip, 0.1em in the status bar)
//: were calibrated against the wrong font. CSS has a unit for the cap height
//: and none for the ascent, so the gap is read once, here, from the font the
//: page is actually drawn in: a probe line with a zero-size box on its
//: baseline and one `1cap` tall. `--ph-cap-dy` is that gap in em of the
//: words, and `.ph-lead`/`.ph-trail` move by it (07-whiteboard-misc.css,
//: next to `.ph`). `translate` does nothing to an inline box, so an icon in
//: running text keeps its `vertical-align`, which is already on the
//: baseline and needs no font's metrics. Measured again when Settings
//: changes the font (`applyAppearance`, below). Here and not in app.js, whose
//: gzipped size is a ratchet; nothing calls it before this file loads.
//: Re-measured only when the font or the loaded faces change (INBOX 1415).
//: **Not before the first frame** (L-world-class-354): the probe's
//: getBoundingClientRect was the document's first full layout, forced inside
//: this file's eval (75 of its 99 ms at 4x CPU). Until the first frame has
//: painted a call does nothing; the frame's own layout is then done, and the
//: probe costs only itself.
const labelOptics = { key: "", booted: false, due: false };
function measureLabelOptics() {
  if (!labelOptics.booted || labelOptics.due) return;
  //: A frame on, never in the press: read at once it laid out the window the press was still changing (877 of a
  //: 2,237 ms "Reset 13 changes" at 4x CPU; the owner's took 1,896 ms, 2026-12-23). The key too: reading the fonts settles the style.
  labelOptics.due = true;
  afterFrames(labelOpticsProbe, 1);
}

function labelOpticsProbe() {
  labelOptics.due = false;
  const key = `${document.documentElement.dataset.font}${document.fonts?.size}${document.fonts?.status}`;
  if (key === labelOptics.key) return;
  labelOptics.key = key;
  const probe = document.createElement("div");
  probe.setAttribute("aria-hidden", "true");
  for (const [key, value] of [["position", "fixed"], ["top", "0"], ["left", "0"], ["visibility", "hidden"],
    ["fontSize", "100px"], ["lineHeight", "normal"], ["whiteSpace", "nowrap"], ["pointerEvents", "none"]]) probe.style[key] = value;
  const words = document.createTextNode("H");
  const mark = (height) => {
    const box = document.createElement("span");
    box.style.display = "inline-block";
    box.style.width = "0";
    box.style.height = height;
    box.style.verticalAlign = "baseline";
    return box;
  };
  const baseline = mark("0");
  const cap = mark("1cap");
  probe.append(words, baseline, cap);
  document.body.append(probe);
  const range = document.createRange();
  range.selectNodeContents(words);
  const line = range.getBoundingClientRect();
  const base = baseline.getBoundingClientRect().bottom;
  const capHeight = cap.getBoundingClientRect().height;
  probe.remove();
  // No `cap` unit (an old engine) or nothing laid out: leave the icons
  // box-centred, which is what they were before this.
  if (!(capHeight > 1) || !(line.height > 1)) return;
  const ascent = base - line.top;
  const descent = line.bottom - base;
  const dy = ((ascent - descent) / 2 - capHeight / 2) / 100;
  //: Into a rule on the icons that read it, not onto the root, which restyled the whole window a second time after a font change (3,062 elements, 204ms at 4x).
  if (!labelOptics.sheet) document.adoptedStyleSheets = [...document.adoptedStyleSheets, (labelOptics.sheet = new CSSStyleSheet())];
  labelOptics.sheet.replaceSync(`.ph-lead, .ph-trail, .dash-hint-item::before { --ph-cap-dy: ${Math.round(dy * 1000) / 1000} }`);
}

afterFrames(() => setTimeout(function labelOpticsFirst() {
  labelOptics.booted = true;
  measureLabelOptics();
}, 0), 1);
//: The event, not `document.fonts.ready`: reading that forces the page's style and layout (L-world-class-2442).
document.fonts?.addEventListener?.("loadingdone", measureLabelOptics);

//: Zoom alone, so a keypress writes one property (INBOX 1415).
function applyZoomVar() {
  document.documentElement.style.setProperty("--zoom", Number(appearancePref("zoom")) / 100);
}

function applyAppearance() {
  const root = document.documentElement;
  appName.refresh();
  root.dataset.fontsize = appearancePref("fontsize");
  root.dataset.font = appearancePref("font");
  measureLabelOptics();
  root.dataset.density = effectiveDensity();
  //: A stored value the lists do not offer reads as the middle one, never as an invalid token.
  for (const [key, field, list, at = 1] of [["read-leading", "readLeading", ["tight", "normal", "roomy"]], ["read-measure", "readMeasure", ["narrow", "standard", "wide"]],
    ["note-font", "noteFont", ["app", "serif", "literata", "readable", "lexend", "opendyslexic", "mono"], 0], ["code-font", "codeFont", ["mono", "courier"], 0]]) {
    root.dataset[field] = list.includes(appearancePref(key)) ? appearancePref(key) : list[at];
  }
  refreshArtForTheme.faces.chosen(root.dataset);
  //: Every code rule reads `var(--mono, <its stack>)`: Courier New is that one value, unset for the default.
  if (root.dataset.codeFont === "courier") root.style.setProperty("--mono", '"Courier New", Courier, "Liberation Mono", monospace');
  else root.style.removeProperty("--mono");
  //: The dashboard's own level follows the app's Compact (dashboard.js).
  applyDashDensity(dashDensity(), { persist: false });
  const perf = perfModeOn();
  root.dataset.perf = perf ? "on" : "off";
  // The preferences themselves are untouched: Performance mode overrides
  // what the page shows, not what the person chose.
  root.dataset.glass = perf ? "off" : appearancePref("glass");
  root.dataset.glassSheen = appearancePref("glass-sheen");
  root.dataset.glassControls = appearancePref("glass-controls");
  if (appearancePref("glass-controls") === "on") ensureModule("glassControls");
  if (root.dataset.glass === "on") ensureModule("glassBars");
  root.dataset.pageWash = appearancePref("page-wash");
  root.style.setProperty("--glass-sheen-strength", Number(appearancePref("glass-sheen-strength")) / 100);
  root.dataset.themePreset = activeThemePreset(), document.dispatchEvent(new Event("appearance-changed"));
  root.dataset.uiMotion = appearancePref("ui-motion");
  MOTION.apply(appearancePref("motion"), perf);
  //: The Capture box holds its line-number column from first paint when this is on.
  root.dataset.noteGutter = prefs.get("doc-gutter", null) === "1" ? "on" : "off";
  root.dataset.progressMotion = appearancePref("progress-motion");
  // The skeleton shimmer follows the OS reduced-motion setting unless "Always move" was chosen.
  root.toggleAttribute("data-progress-chosen", prefs.get("progress-motion", null) === "always");
  root.dataset.avatarMotion = appearancePref("avatar-motion");
  root.dataset.avatarFollow = appearancePref("avatar-follow");
  syncNameMarkBuddy();
  root.style.setProperty("--bg-art-opacity", Number(appearancePref("bg-intensity")) / 100);
  // Cards thin out slightly while the art is on, so it reads through the page
  // rather than only in the margins.
  root.dataset.bgArt = bgArtOn() ? "on" : "off";
  if (LOOK.material || appearancePref("page-material") !== "none") ensureModule("lookReach").then((ok) => ok && LOOK.material());
  root.style.setProperty("--radius", `${appearancePref("radius")}px`);
  root.style.setProperty("--glass-blur", `${appearancePref("glass-blur")}px`);
  root.style.setProperty("--glass-opacity", Number(appearancePref("glass-opacity")) / 100);
  //: Glass this clear leaves words straight on the picture: they get a soft edge (00-tokens-shell.css).
  root.dataset.glassClear = root.dataset.glass === "on" && Number(appearancePref("glass-opacity")) <= 30 ? "on" : "off";
  //: Much blur on a thinned pane is ground glass, which the dark draws paler (glass-bars-lazy.css).
  root.dataset.glassFrost = Number(appearancePref("glass-blur")) >= 16 && Number(appearancePref("glass-opacity")) < 90 ? "on" : "off";
  applyZoomVar();
  root.style.setProperty("--border-style", appearancePref("border-style", "solid"));
  // Belt and braces over the two fixes above. A custom property will happily
  // hold the string "NaN"; it is only invalid where it gets *used*, which here
  // is inside `--glass-shadow`'s rgba(), so a bad number silently removes
  // every shadow in the app rather than failing anywhere near this line.
  const shadow = Number(appearancePref("shadow-intensity", "5"));
  root.style.setProperty(
    "--shadow-intensity", String((Number.isFinite(shadow) ? shadow : 5) / 100)
  );
  applyResolvedMode();
  // remember=false: this runs on every startup, and recording the resolved
  // value would pin whatever the theme supplied as a manual override, after
  // which no other theme could ever change the palette again.
  applyPalette(activePalette(), false);
  // After the palette, never before: the accent has to be able to override
  // whatever colour the palette just supplied.
  applyEffectiveAccent();
  // A theme may set the page colour; your own pick overrides it.
  applyPageBackground(currentPageBackground());
  applyCustomCss(prefs.get("custom-css", null));
  followTurn();
}

function effectiveTheme() {
  // "system" is a real choice, so an explicit one is only overridden by a
  // manual pick; a theme supplies it when you haven't made one.
  return prefs.get("theme", null) ?? themeValue("theme") ?? "system";
}

// What the app is *actually* showing right now: "system" is a choice, not a
// colour. The curated palettes need the resolved answer, because under
// "System" there is no data-theme attribute for CSS to match on, and writing
// each palette twice, once in a prefers-color-scheme block, is exactly how two
// copies of a palette drift apart.
function resolvedTheme() {
  const choice = effectiveTheme();
  if (choice === "light" || choice === "dark") return choice;
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

// The theme button shows the mode you will GET, not the one you are in.
//
// Reported as "the toggle light/dark button doesn't change". It was a fixed
// half-filled circle in both modes, so the one control whose entire job is to
// say which way it will flip looked identical either way, and there was no
// way to tell from it whether pressing it would darken or lighten.
//
// Showing the destination rather than the current state is the convention
// worth following here: a sun means "press for light", and it is the thing you
// are choosing, not a redundant restatement of the background you can already
// see.
function renderThemeToggle() {
  const button = $("theme-btn");
  if (!button) return;
  const dark = resolvedTheme() === "dark";
  setLabel(button, dark ? "ph:sun" : "ph:moon");
  const swap = `Switch to ${dark ? "light" : "dark"} mode`;
  button.title = shortcutTitle(`${swap}. Right-click for Appearance`, "toggleTheme");
  button.setAttribute("aria-label", swap);
}

//: The hour or the season turning while the app is open: the new palette is worn, and the next one waited for.
function followTurn() {
  if (!appearancePref("palette-follow")) return clearTimeout(LOOK.clock);
  if (activePalette() !== (document.documentElement.dataset.palette || "default")) repaintThemeAtOnce(applyResolvedMode), scheduleThemeArt();
  LOOK.wait(followTurn);
}
//: A sleeping machine misses timers.
document.addEventListener("visibilitychange", () => document.hidden || followTurn());

function applyResolvedMode() {
  document.documentElement.dataset.mode = resolvedTheme();
  if (appearancePref("palette-dark") || appearancePref("palette-follow")) applyPalette(activePalette(), false);
  renderThemeToggle();
  //: A picked accent is toned per mode (`accentTone`), so it is re-toned here.
  applyEffectiveAccent();
  // Light and dark can want different custom backgrounds, and the stored one
  // is written inline: so it has to be re-picked here rather than left to the
  // stylesheet, which cannot outrank it.
  applyPageBackground(currentPageBackground());
  //: The emblem and an open Appearance page are drawn from the mode's own accent.
  renderBrandLogo(), LOOK.drawn?.();
}

// Follow the OS while the choice is "System", without a reload.
window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => {
  if (effectiveTheme() === "system") {
    //: Same one-frame repaint the toggle uses (INBOX 202): the OS changing
    //: mode under the app is the same event as the button, arriving by
    //: another route.
    repaintThemeAtOnce(applyResolvedMode);
    scheduleThemeArt();
  }
});

function applyThemeChoice(choice, remember = true) {
  if (remember) {
    if (choice === "system") prefs.remove("theme");
    else prefs.set("theme", choice);
  }
  //: The attribute that changes every colour in the app is set INSIDE the
  //: repaint (INBOX 202), not before it: set outside, the transitions it
  //: starts are already running by the time they are suppressed.
  repaintThemeAtOnce(() => {
    if (choice === "system") delete document.documentElement.dataset.theme;
    else document.documentElement.dataset.theme = choice;
    // A single hand-picked background is one colour in both modes, so it is
    // cleared when switching themes: it would override the new theme's native
    // background and the toggle would look broken. A scheme (`page-bg-dark`
    // set) is a pair made for both modes and stays: `applyResolvedMode`
    // picks the one for the mode now showing (audit 1028 S10).
    if (remember && !prefs.get("page-bg-dark", null)) {
      prefs.remove("page-bg");
      prefs.remove("page-bg-dark");
      applyPageBackground(null);
      if ($("page-bg-custom")) $("page-bg-custom").value = "#f5f7fb";
    }
    applyResolvedMode();
  });
  // The dashboard constellation reads light-or-dark when it is built, so it
  // has to be rebuilt too, the background art already was, which is why only
  // this one appeared stuck on the old mode. Both are off the click now
  // (INBOX 202), coalesced into one frame after the colours have landed.
  scheduleThemeArt();
}


// --- curated palettes -------------------------------------------------------------
// The palette is a look; Mode (light/dark/system) is a separate axis. Every
// palette defines both, so picking "Parchment" never also decides whether
// it's night. Swatch colours are duplicated here from the CSS on purpose: the
// preview has to show a palette that isn't currently applied, and a variable
// can only ever report the active one.
const PALETTES = [
  {
    id: "utilitarian",
    name: "Quiet",
    note: "The default. A warm grey ground, solid panels and one ink-blue accent.",
    light: { page: "#f4f3f1", card: "#ffffff", accent: "#2f5bd3", border: "rgba(28,28,26,0.12)" },
    dark: { page: "#161615", card: "#1e1e1c", accent: "#78a8ff", border: "rgba(236,235,232,0.12)" },
  },
  {
    id: "default",
    name: "Classic",
    note: "The original look: indigo glass over a soft gradient.",
    light: { page: "linear-gradient(135deg,#e9edfb,#f6f2ec 45%,#e6f1f2)", card: "rgba(255,255,255,0.75)", accent: "#4664f0", border: "rgba(31,36,48,0.12)" },
    dark: { page: "linear-gradient(135deg,#0e1017,#171a26 45%,#0f1720)", card: "rgba(29,33,46,0.85)", accent: "#8b9df8", border: "rgba(255,255,255,0.14)" },
  },
  {
    id: "paper",
    name: "Paper",
    note: "Off-white paper, black type and hairlines, one red-orange for actions.",
    light: { page: "#faf9f6", card: "#faf9f6", accent: "#c63d17", border: "rgba(17,17,17,0.18)" },
    dark: { page: "#141312", card: "#141312", accent: "#ff7a4d", border: "rgba(242,239,233,0.18)" },
  },
  {
    id: "mono",
    name: "Mono",
    note: "Cool graphite, monospace numbers and a green signal accent.",
    light: { page: "#eceff2", card: "#f8f9fa", accent: "#1a7f45", border: "rgba(21,25,30,0.15)" },
    dark: { page: "#0f1215", card: "#161a1f", accent: "#42d67f", border: "rgba(230,234,238,0.13)" },
  },
  {
    id: "parchment",
    name: "Parchment",
    note: "Paper and walnut ink. Made for long writing.",
    light: { page: "linear-gradient(135deg,#f6efe2,#f3e9d8 45%,#efe4d2)", card: "rgba(255,252,245,0.85)", accent: "#7d4a32", border: "rgba(63,51,30,0.16)" },
    dark: { page: "linear-gradient(135deg,#1b1710,#221c13 45%,#1a1611)", card: "rgba(43,36,25,0.85)", accent: "#d9a58a", border: "rgba(238,224,196,0.16)" },
  },
  {
    id: "sage",
    name: "Sage",
    note: "Quiet greens. The calmest of the set.",
    light: { page: "linear-gradient(135deg,#eaf1e9,#f2f5ee 45%,#e4eeea)", card: "rgba(253,255,252,0.85)", accent: "#2f7d54", border: "rgba(30,43,35,0.14)" },
    dark: { page: "linear-gradient(135deg,#0d1512,#121d17 45%,#0e1a16)", card: "rgba(25,38,31,0.85)", accent: "#6edaa6", border: "rgba(210,240,224,0.15)" },
  },
  {
    id: "ocean",
    name: "Ocean",
    note: "Cool teal and deep blue. Crisp rather than cosy.",
    light: { page: "linear-gradient(135deg,#e4f0f6,#eef6f8 45%,#dfeef2)", card: "rgba(252,254,255,0.85)", accent: "#0f7d99", border: "rgba(20,38,46,0.14)" },
    dark: { page: "linear-gradient(135deg,#08131a,#0d1e28 45%,#091a22)", card: "rgba(21,36,45,0.85)", accent: "#46c9e6", border: "rgba(200,238,250,0.15)" },
  },
  {
    id: "lagoon",
    name: "Lagoon",
    note: "Indigo ground with a teal accent, both colours, not blended.",
    light: { page: "linear-gradient(135deg,#e6f4f4,#e9f6f7 45%,#dfeff3)", card: "rgba(253,254,255,0.85)", accent: "#0a7f8c", border: "rgba(16,46,56,0.15)" },
    dark: { page: "linear-gradient(135deg,#0d1226,#131c3a 45%,#0b1a22)", card: "rgba(26,34,60,0.85)", accent: "#55dcd2", border: "rgba(186,216,236,0.16)" },
  },
  {
    id: "ember",
    name: "Ember",
    note: "Warm oranges. Best in the evening.",
    light: { page: "linear-gradient(135deg,#fbeee4,#f9efe6 45%,#f6e6e0)", card: "rgba(255,252,249,0.85)", accent: "#bc5622", border: "rgba(46,30,22,0.15)" },
    dark: { page: "linear-gradient(135deg,#17100c,#1f1511 45%,#1a0f0e)", card: "rgba(41,29,23,0.85)", accent: "#f5924f", border: "rgba(246,220,204,0.16)" },
  },
  {
    id: "plum",
    name: "Plum",
    note: "Deep violet and magenta. The most saturated.",
    light: { page: "linear-gradient(135deg,#f1e9f7,#f6eef8 45%,#ece6f6)", card: "rgba(254,252,255,0.85)", accent: "#8332ad", border: "rgba(38,26,46,0.14)" },
    dark: { page: "linear-gradient(135deg,#130d1a,#1c1226 45%,#170f20)", card: "rgba(35,26,45,0.85)", accent: "#c07df5", border: "rgba(232,212,250,0.16)" },
  },
  {
    id: "midnight",
    name: "Midnight",
    note: "Deep navy under a pale moon.",
    light: { page: "linear-gradient(135deg,#eef1f8,#f2f3f8 45%,#eceff6)", card: "rgba(255,255,255,0.85)", accent: "#3f4f8c", border: "rgba(20,28,51,0.15)" },
    dark: { page: "linear-gradient(135deg,#0a0f1f,#0f1630 45%,#0b1226)", card: "rgba(22,30,56,0.85)", accent: "#b9c8f5", border: "rgba(200,215,255,0.16)" },
  },
  {
    id: "rosewood",
    name: "Rosewood",
    note: "Dusty rose and wine. Warm without orange.",
    light: { page: "linear-gradient(135deg,#f8ecee,#faf1ef 45%,#f3e6ea)", card: "rgba(255,251,251,0.85)", accent: "#a3324f", border: "rgba(45,26,32,0.15)" },
    dark: { page: "linear-gradient(135deg,#170c10,#211218 45%,#1a0e14)", card: "rgba(44,26,33,0.85)", accent: "#f08aa6", border: "rgba(250,214,224,0.16)" },
  },
  {
    id: "carbon",
    name: "Carbon",
    note: "Near-monochrome. Colour only where it means something.",
    light: { page: "linear-gradient(135deg,#f2f3f5,#eceef1 45%,#e7e9ed)", card: "rgba(255,255,255,0.9)", accent: "#2b3441", border: "rgba(20,24,31,0.18)" },
    dark: { page: "linear-gradient(135deg,#0a0b0d,#101216 45%,#0c0e11)", card: "rgba(24,27,33,0.9)", accent: "#cdd5e0", border: "rgba(255,255,255,0.14)" },
  },
  {
    id: "fjord",
    name: "Fjord",
    note: "Slate water and low cloud.",
    light: { page: "#c8dde9", card: "#f8fafb", accent: "#35627c", border: "rgba(23,34,43,0.14)" },
    dark: { page: "#151b21", card: "#1d252d", accent: "#8fbdd6", border: "rgba(228,235,240,0.13)" },
  },
  {
    id: "moss",
    name: "Moss",
    note: "Lichen on a north wall.",
    light: { page: "#e4e7cd", card: "#f9faf5", accent: "#55691c", border: "rgba(32,36,26,0.14)" },
    dark: { page: "#161911", card: "#1f2318", accent: "#b5c96a", border: "rgba(233,236,223,0.13)" },
  },
  {
    id: "pine",
    name: "Pine",
    note: "Deep woods, one coral.",
    light: { page: "#cfe3d2", card: "#f9fbf9", accent: "#a9412b", border: "rgba(22,36,28,0.14)" },
    dark: { page: "#0b1b15", card: "#11271e", accent: "#ff9d84", border: "rgba(227,239,232,0.13)" },
  },
  {
    id: "dusk",
    name: "Dusk",
    note: "The blue hour and a rose.",
    light: { page: "#d2d8f8", card: "#fafafd", accent: "#a0416a", border: "rgba(30,33,48,0.14)" },
    dark: { page: "#161823", card: "#1f222f", accent: "#f29bb8", border: "rgba(232,233,242,0.13)" },
  },
  {
    id: "cocoa",
    name: "Cocoa",
    note: "Warm brown, cool mint.",
    light: { page: "#e1d7ca", card: "#fbf9f7", accent: "#14695a", border: "rgba(42,34,29,0.14)" },
    dark: { page: "#201611", card: "#2d201a", accent: "#74d6bf", border: "rgba(239,233,228,0.13)" },
  },
  {
    id: "onyx",
    name: "Onyx",
    note: "White by day, black at night.",
    light: { page: "#ffffff", card: "#ffffff", accent: "#1d4ed8", border: "rgba(11,11,12,0.16)" },
    dark: { page: "#000000", card: "#000000", accent: "#8ab4ff", border: "rgba(242,242,244,0.2)" },
  },
  {
    id: "blossom",
    name: "Blossom",
    note: "Petals on a plum branch.",
    light: { page: "#f8edf0", card: "#fffbfc", accent: "#b3265e", border: "rgba(43,26,34,0.14)" },
    dark: { page: "#1c1117", card: "#291a22", accent: "#ff9cc0", border: "rgba(243,230,236,0.13)" },
  },
  {
    id: "heather",
    name: "Heather",
    note: "Moor under a grey sky.",
    light: { page: "#e5d5ed", card: "#f9f8fb", accent: "#4c6b2f", border: "rgba(34,31,42,0.14)" },
    dark: { page: "#1a1820", card: "#24212c", accent: "#aecf86", border: "rgba(234,231,241,0.13)" },
  },
  {
    id: "clay",
    name: "Clay",
    note: "Unglazed pot, deep glaze.",
    light: { page: "#f1d4ca", card: "#fbf4f1", accent: "#1f6070", border: "rgba(45,30,25,0.14)" },
    dark: { page: "#241713", card: "#30201b", accent: "#86c9d8", border: "rgba(242,229,223,0.13)" },
  },
  {
    id: "newsprint",
    name: "Newsprint",
    note: "Black type, one red.",
    light: { page: "#dcdddf", card: "#efeff0", accent: "#a8182d", border: "rgba(8,8,10,0.14)" },
    dark: { page: "#1a1c1f", card: "#23262a", accent: "#ff8a8f", border: "rgba(239,239,240,0.13)" },
  },
  {
    id: "seaglass",
    name: "Seaglass",
    note: "Tumbled glass and sea plum.",
    light: { page: "#cfefeb", card: "#f6fcfa", accent: "#7a3a72", border: "rgba(19,38,35,0.14)" },
    dark: { page: "#0e1f1e", card: "#152a28", accent: "#e2a6d8", border: "rgba(226,240,236,0.13)" },
  },
  {
    id: "aurora",
    name: "Aurora",
    note: "Frost by day, green sky by night.",
    light: { page: "#e7fcf1", card: "#fbfdff", accent: "#0f6b57", border: "rgba(20,32,43,0.14)" },
    dark: { page: "#050d0b", card: "#0c1815", accent: "#6fe8c0", border: "rgba(228,242,238,0.13)" },
  },
];

function activePalette() {
  // Through appearancePref, so a theme supplies the palette until you pick one
  // yourself: at which point yours wins and stays won.
  const followed = LOOK.follow(appearancePref("palette-follow"));
  const saved = followed || (resolvedTheme() === "dark" && appearancePref("palette-dark")) || appearancePref("palette");
  //: "own" is the palette made from one colour or a picture (own-palette.js): there once a seed is kept.
  return PALETTES.some((p) => p.id === saved) || (saved === "own" && prefs.get("palette-own", null)) ? saved : "default";
}


// --- generative background ---------------------------------------------------------
//
// The styles and the runtime (mounting, pausing, the still capture) live in
// bg-art.js, which loads just before this file; this part decides whether
// the art runs, and moving or still, from the settings.

// A seeded style (microbes, mycelium) started before the preferences
// arrived, or before a rename, grew from the old name; regrow it from the
// one in Preferences now. A no-op for every other style and when nothing
// changed.
function bgArtRefreshSeed() {
  //: bg-art.js not fetched: nothing has been drawn from a seed.
  if (!window.bgArtSeedStale?.() || !bgArtOn()) return;
  startBgArt();
}

function bgArtOn() {
  return prefs.get("bgArt", null) === "on";
}

//: Another background now, or the shuffle's timer (`how`): the work is `BgArtKit.shuffle`, bg-art-scenes.js.
async function shuffleBackground(how = "next") {
  if (await ensureModule("bgArt")) window.BgArtKit.shuffle(how);
}

function stopBgArt() {
  //: Nothing to halt until bg-art.js has been fetched.
  if (typeof bgArtHalt === "function") bgArtHalt();
  startBgArt.drawn = null;
}

// Which generative background to paint, persisted like the other appearance prefs (more variety of art).
const BG_ART_STYLES = ["aurora", "constellation", "waves", "bubbles", "mesh", "microbes", "mycelium", "dusk", "ripples", "fireflies", "rain", "wander", "drift", "contours", "sand", "marble", "home", "lake", "night", "sky", "deep", "atlantis", "tiles", "meadow", "lanterns", "cave", "isles", "balloons", "library", "paper", "wash", "relief", "pond", "turning", "moon", "faces", "leaf", "windows", "year"];
//: The scenes with no edge in them: glass over one has nothing to blur (css/glass-material-lazy.css).
bgArtStyle.soft = ["aurora", "drift", "dusk", "fireflies", "mesh", "waves"];
// One source of truth for the chosen style: it once read a "bgArtStyle" key nothing writes (the picker saves "bg-style").
function bgArtStyle() {
  const saved = appearancePref("bg-style");
  return BG_ART_STYLES.includes(saved) ? saved : "aurora";
}

function startBgArt() {
  //: Off means off, whoever asks (INBOX 611, the owner: "I started the tour
  //: from the settings and it turned my generative bg art on except the
  //: setting is off"). Several callers restart the pictures after a change
  //: (the power saver, a theme, a resize) without asking whether the art is
  //: wanted, and this drew it over a notebook that had it switched off.
  if (!bgArtOn()) {
    stopBgArt();
    return;
  }
  document.documentElement.dataset.bgSoft = bgArtStyle.soft.includes(bgArtStyle());
  // Wanting a calm background isn't the same as wanting a calm interface, so
  // the art has its own setting. "Moving" is an explicit request and wins over
  // the reduced-motion hint: the hint exists to protect people from motion
  // they didn't ask for, and this is someone asking for it, in a control that
  // does nothing else. Without that override there was no way to get the art
  // moving at all on a machine with reduced motion on, which is exactly what
  // was reported.
  const bgMotion = appearancePref("bg-motion");
  // **"Moving" wins over the reduced-motion hint, and does not win over
  // Performance mode.** The hint exists to protect people from motion they
  // did not ask for, and this setting is someone asking for it, in a control
  // that does nothing else; without that override there was no way to get the
  // art moving at all on a machine with reduced motion on, which was
  // reported. Performance mode is a different kind of statement: not a
  // preference about motion but a judgement about what this machine can
  // afford to draw, and DESIGN.md rule 12 says every animation stops there
  // except the progress indicators. Measured at 1440x900 in headless
  // Chromium, the art costs between +17ms and +28ms a frame
  // (`scratchpad/ui-sweeps/bgart.js`), which makes it the single most
  // expensive thing Performance mode could switch off, and it was the one
  // thing that kept running.
  //: **Battery-efficient mode stops it too, and "moving" does not override
  //: that** (INBOX 260), for the same reason Performance mode is not
  //: overridden two lines up: both are statements about what this machine
  //: should be spending, not preferences about motion, and this art is the
  //: most expensive thing on the page to draw (+17ms to +28ms a frame,
  //: `scratchpad/ui-sweeps/bgart.js`). A person asking for less battery use
  //: is asking for exactly that saving.
  const reduceMotion =
    bgMotion === "still" ||
    perfModeOn() ||
    batteryModeOn() ||
    !Power.allows("art") ||
    (bgMotion !== "moving" && reducedMotionWanted());
  if (typeof bgArtRun !== "function") {
    ensureModule("bgArt").then((ok) => ok && startBgArt());
    return;
  }
  const bgStyle = (startBgArt.style = window.BgArtKit.turn(bgArtStyle(), BG_ART_STYLES, startBgArt));
  //: No p5: the art draws on its own canvas (bg-art.js) and mounts at once. Intensity drives how much is on screen.
  const intensity = Number(appearancePref("bg-intensity")) || 90;
  const run = {
    style: bgStyle,
    dark: document.documentElement.dataset.mode === "dark",
    accent: currentAccentHex(), // whatever colour the app is wearing, accent picker or curated palette
    // The intensity slider scales how much is on screen; each style decides its own population from one number.
    density: Math.max(0.25, intensity / 90),
    // The seeded styles (microbes, mycelium) grow their species from it.
    seedText: bgArtSeedText(),
    still: reduceMotion,
    requested: bgMotion === "moving",
    how: Object.fromEntries(["hour", "pace", "colours", "sky", "year", "face"].map((one) => [one, appearancePref(`bg-${one}`)])),
    restart: () => { if (bgArtOn()) startBgArt(); },
  };
  //: **A slider restyles; it never regenerates the picture** (the owner, 2026-12-01: every move of an Appearance slider
  //: rebuilt the background, 11 rebuilds for an 11-step drag). Every appearance change re-applies the palette, which
  //: asks for the art again; it is drawn anew only when what it is drawn from differs from what is on screen.
  //: Density is left out of what counts: it follows the intensity slider, whose release rebuilds on purpose (settings-controls.js).
  const { restart, density, ...drawnFrom } = run;
  const key = JSON.stringify(drawnFrom);
  if (key === startBgArt.drawn && document.querySelector(".bg-art-canvas")) return;
  startBgArt.drawn = key;
  bgArtRun(run);
}


$("theme-btn").addEventListener("click", toggleTheme);
$("theme-btn").addEventListener("contextmenu", (e) => { e.preventDefault(); openAppearancePanel(); });
// The OS setting can change while the app is open; "auto" follows it.
window.matchMedia("(prefers-reduced-transparency: reduce)").addEventListener("change", () => {
  applyAppearance();
  if (!$("settings-appearance").classList.contains("hidden")) renderAppearance();
});
//: The system's request changed under an open page: repaint what reads it.
document.addEventListener("motionchange", () => {
  applyAppearance();
  //: Both hints live with the Appearance pane (settings-appearance.js); there is nothing to repaint until Settings has been opened.
  window.renderBgMotionHint?.();
  window.renderProgressMotionHint?.();
  if (reducedMotionWanted()) stopBgArt();
  else if (bgArtOn()) startBgArt();
  renderBrandLogo();
});

// Settings modal (Wave A).
$("settings-btn").addEventListener("click", () => openSettingsModal());
//: The first sign Settings is about to open (the gear under the pointer, in focus or touched) fetches its body
//: (L-world-class-760), then builds it and brings the window's files, each in a task of its own, so the press finds them
//: done (L-ui-modernisation-6800). Opened any other way (the palette, a link, a key), `openSettingsModal` does each itself.
openSettingsModal.ahead = async () => {
  await SURFACES.load("settings");
  for (const step of [() => surfaceBuild("settings"), () => ensureModule("settingsControls"), () => openSettingsModal.section?.("general"), () => ensureModule("settingsUi")]) {
    await new Promise((next) => setTimeout(next));
    await step();
  }
};
for (const type of ["pointerover", "focusin", "touchstart"]) $("settings-btn").addEventListener(type, openSettingsModal.ahead, { passive: true, once: true });
$("settings-close").addEventListener("click", () => closeSettingsModal());
$("settings-peek").addEventListener("click", () => setSettingsPeek(!$("settings-modal").classList.contains("peeking")));

wireBackdropClose($("settings-modal"), () => closeSettingsModal()); // backdrop click

//: A group heading (INBOX 697) is in the loop too: a press on it opens its
//: group's first page rather than doing nothing.
for (const button of document.querySelectorAll("#settings-nav button, #settings-nav .nav-group-label")) {
  button.addEventListener("click", (event) => {
    const name = (button.dataset.section ? button : button.nextElementSibling.querySelector("[data-section]:not(.hidden)")).dataset.section;
    showSettingsSection(name);
    //: **A pointer click keeps the focus in the list** (INBOX 467, the owner:
    //: "I cant navigate on the settings navigation side bar with arrows"),
    //: so Up and Down walk on from the section clicked, as in every settings
    //: window's sidebar; a click in the pane gives the reading keys to the
    //: pane. Enter or Space (`detail` 0) still hands the focus to the
    //: section's heading, where a keyboard user reads on.
    if (!settingsNavWalking && event.detail === 0) focusSettingsHeading(name);
    else if (!settingsNavWalking) button.focus({ preventScroll: true });
  });
}
$("settings-search")?.addEventListener("input", (e) => filterSettings(e.target.value));
$("settings-search")?.addEventListener("keydown", (e) => {
  // Escape clears the filter rather than closing the whole panel, closing on
  // Escape while someone is mid-search loses both the search and their place.
  if (e.key === "Escape" && e.target.value) {
    e.stopPropagation();
    e.target.value = "";
    filterSettings("");
    return;
  }
  //: Down walks into the results; Enter opens the first one.
  if (e.key === "ArrowDown" && typeof settingResultsKey === "function" && settingResultsKey(e)) {
    e.preventDefault();
  } else if (e.key === "Enter") {
    document.querySelector("#settings-results .settings-result")?.click();
  }
});
// Cross-links between settings screens ("web search lives over there").
// Delegated, so a link added to the markup later needs no wiring.
$("settings-modal").addEventListener("click", (event) => {
  const link = event.target.closest("[data-goto-section]");
  if (!link) return;
  //: `data-goto-target` lands on one row of that section, scrolled to and
  //: flashed the way the catalogue's deep links are, rather than on its top.
  if (link.dataset.gotoTarget) openSettingsModal(link.dataset.gotoSection, link.dataset.gotoTarget);
  else showSettingsSection(link.dataset.gotoSection);
});
// Same idea, one step further: a Help topic about a *tab* (Reminders,
// Graph, Library…) should be able to send you there directly, not just to
// whatever Settings section happens to mention it, asked for directly,
// after the Settings-only links above shipped without this half. Closes
// the modal first: a tab switch happening behind it would be invisible.
//: On `document`, not the Settings modal: the Atlas chat now opens in a
//: sheet outside the modal (INBOX 224), and its answer badges ("Chat",
//: "Skills") were `[data-goto-tab]` buttons nothing listened to there
//: ("clicking the hyperlinked badges under atlas responses doesnt work").
//: The sheet closes first for the same reason the modal does: a tab switch
//: behind an overlay is invisible.
//: `[data-goto-section]` too, not only `[data-goto-tab]` (INBOX 234: "the web
//: search and skills hyperlinked badges in the atlas interface dont work",
//: while Chat did). A help answer's badge names either a tab, a Settings
//: section, or both, and the section-only ones were landing on nothing at all
//: outside the Settings modal. The modal's own links keep their own handler
//: above: matching them here as well would close and re-open the modal under
//: the pointer.
document.addEventListener("click", (event) => {
  const link = event.target.closest("[data-goto-tab], [data-goto-section]");
  if (!link) return;
  if (!link.dataset.gotoTab && link.closest("#settings-modal")) return;
  //: Whatever the link was clicked inside closes, not only Settings and the
  //: Atlas sheet: the popup agent, the sketch pad (INBOX 250, the owner: "the
  //: modal or other popup I clicked the link in should close"). The chord's
  //: closer already knows every overlay that can hold the keyboard.
  closeOverlaysForChord();
  if (link.dataset.gotoSection) {
    //: The row too (INBOX 430: the Guide's "a link that opens it" lands on
    //: the setting it named, not the top of its section).
    openSettingsModal(link.dataset.gotoSection, link.dataset.gotoTarget || null);
    return;
  }
  switchTab(link.dataset.gotoTab);
});

// Filters only re-draw what is already held, they never refetch, so changing
// one mid-incident cannot lose the records you were looking at.
//: **A finished task's log** (Background tasks' history, its Logs button):
//: Logs, with the filter set to the most particular words the row has, the
//: package or model in its brackets ("fastembed"), else the
//: model it names, else its label. A log line names what it worked on, not
//: the sentence the row says, so the brackets are tried first.
function taskLogButton(item) {
  return rowActions([{ label: "ph:scroll Logs", title: "Open the log, filtered to this run", run: () => openTaskLog(item) }], "Logs");
}

let logFilterDebounceTimeout;

// --- initial paint (relocated from app.js's own top-level wiring) ----------
//
// Both hazards this file's own header describes, fixed the same way: the
// call site moved here, after every function above it exists, instead of
// splitting definition from call site. Order preserved from app.js's
// original wiring (applyAppearance()/startBgArt() ran before renderBrandLogo()
// there too).
applyAppearance();

// Said once, on the machine it applies to: the app has just switched the
// glass and the animations off without being asked, and a person who set up
// their look on a bigger machine deserves to know where that went. Never
// repeated, and never shown when the mode was chosen by hand.
//: Shared with settings-health.js and settings-controls-appearance.js, so they stay here (the pane tools wrap).
let samplingState = null;
let samplingSaveTimer;

function noticePerfMode() {
  if (appearancePref("perf") !== "auto" || !perfModeOn()) return;
  if (prefs.get("perf-noticed", null) === "yes") return;
  if (typeof toastAction !== "function") return;
  prefs.set("perf-noticed", "yes");
  toastAction(
    "Performance mode is on for this computer: flat panels, no animations.",
    "Change",
    () => openSettingsModal("appearance", "perf-mode"),
    { go: { settings: "appearance", focus: "perf-mode" } }
  );
}
window.setTimeout(noticePerfMode, 8000);
if (bgArtOn()) startBgArt();
// The generative brand emblem, unique each visit (Wave O). p5 is loaded long
// before any of these split files (a vendor `<script>` tag, ahead of
// app.js's own): draw once everything this file owns is defined too.
renderBrandLogo();


// --- the Guide's name (the chat itself is help-chat.js, a lazy bundle; its title and line are there too) ----
//: The guide's name, read from here everywhere the interface says it
//: (CHAT_PLAN.md decision 15). `help_chat.GUIDE_NAME` is the same word on the
//: server, where the model is told it.
//: One name for the notebook's AI, spelt once (INBOX 225) in app.js, which
//: index.html loads first; the backend's `AI_NAME` in ai/__init__.py is the
//: same word. The guide is the same Atlas wearing its "about the app" hat.
const GUIDE_NAME = AI_NAME;

//: The header's '?' became the status bar's Guide slot with INBOX 207;
//: app.js binds that one, because the status bar is its markup and it can
//: reach this function through `window` by the time a click happens.
$("settings-guide-btn")?.addEventListener("click", () => openHelpChat());
//: The avatar in the Settings head is the way to the profile from every pane.
$("settings-profile-btn")?.addEventListener("click", () => showSettingsSection("preferences"));


// --- Last run of each job (INBOX 438) ------------------------------------------
//
// The owner: "there should be timestamps and success status for when various
// things were last ran like the search reindexing etc." The backend keeps one
// record per job kind (`core/jobruns.py`, `GET /jobs/last-runs`); this paints
// it. Every `[data-job-line="<kind>"]` in the page is filled from that one
// list, so a control gets its line by carrying the attribute and nothing else,
// and the Background jobs overview in Settings is the same lines in a column.
//
// One fetch serves them all. It runs when Settings changes section, after a
// button inside a block that has a line is pressed (a beat later, and again
// once the job has had time to finish), and every two seconds while any line
// on screen says "Running…". It stops by itself: no visible line, no timer.

let jobRunsList = null;
let jobRunsTimer = 0;
let jobRunsInFlight = false;

function jobDurationWords(ms) {
  if (typeof ms !== "number" || ms < 0) return "";
  if (ms < 1000) return "under a second";
  const seconds = ms / 1000;
  if (seconds < 60) return `${seconds < 10 ? seconds.toFixed(1) : Math.round(seconds)} s`;
  const minutes = Math.round(seconds / 60);
  return minutes < 60 ? `${minutes} min` : `${Math.floor(minutes / 60)} h ${minutes % 60} min`;
}

// The words of one job's line, and what it should look like. `bare` leaves off
// the "Last run" lead for the overview, where the row's own name leads.
function jobRunLine(run, bare) {
  if (!run || !run.ran) {
    // Beside a control a job that has never run has nothing to say; only the overview names it.
    const text = bare ? "Not run yet." : "";
    return { text, title: "", failed: false, running: false };
  }
  if (run.status === "running") {
    return {
      text: "ph:spin Running…",
      title: run.started_at ? `Started ${whenText(run.started_at)}` : "",
      failed: false,
      running: true,
    };
  }
  const when = relativeTime(run.finished_at || run.started_at) || "at an unknown time";
  const head = bare ? when.charAt(0).toUpperCase() + when.slice(1) : `Last run ${when}`;
  const stamp = whenText(run.finished_at || run.started_at);
  const took = jobDurationWords(run.duration_ms);
  const title = took ? `${stamp}, took ${took}` : stamp;
  if (run.status === "failed") {
    return { text: `${head} · failed: ${run.error || "no reason was recorded"}`, title, failed: true, running: false };
  }
  const word = { ok: "succeeded", cancelled: "stopped" }[run.status] || run.status;
  return {
    text: `${head} · ${word}${run.result ? ` · ${run.result}` : ""}${run.undone ? ", undone since" : ""}`,
    title,
    failed: false,
    running: false,
  };
}

function paintJobLine(el) {
  if (!jobRunsList) return;
  const run = jobRunsList.find((item) => item.kind === el.dataset.jobLine);
  const line = jobRunLine(run, el.dataset.jobBare === "1");
  // Skip a repaint that would say the same thing: a polite live region
  // re-reads whatever is replaced under it, and the timer fires every two
  // seconds for as long as a job runs.
  const signature = `${line.text}|${line.title}|${line.failed}`;
  if (el.dataset.jobSig === signature) return;
  el.dataset.jobSig = signature;
  el.dataset.jobRunning = line.running ? "1" : "";
  el.classList.toggle("error", line.failed);
  el.title = line.title;
  setLabel(el, line.text);
}

async function refreshJobRuns() {
  //: Not while locked: the 2 s poll outlived a lock and was refused with a
  //: 401 once or twice per lock (OPEN, forgotpw-1006). `lockNow` drops the
  //: token, so no token means no poll, and the timer is not re-armed.
  if (!authToken()) {
    clearTimeout(jobRunsTimer);
    return;
  }
  if (jobRunsInFlight) return;
  jobRunsInFlight = true;
  try {
    //: `cacheMs` 1000, under the 2 s poll: the Data pane's schedule line asks the same endpoint at the same open.
    const body = await apiJson("/jobs/last-runs", { silent: true, cacheMs: 1000 });
    jobRunsList = body.jobs || [];
  } catch {
    return; // a missing line is better than a toast over a status nicety
  } finally {
    jobRunsInFlight = false;
  }
  window.renderJobOverview?.(); // settings-sections.js, with the Settings bundle; the list is only in the page once Settings is open
  //: A live class list, not a document walk (13ms of a 4x switch); no layout read (L-ui-modernisation-505).
  const lines = [...document.getElementsByClassName("job-line")];
  for (const el of lines) paintJobLine(el);
  clearTimeout(jobRunsTimer);
  const running = lines.some((el) => el.dataset.jobRunning === "1" && el.checkVisibility());
  if (running && authToken()) jobRunsTimer = setTimeout(refreshJobRuns, 2000);
}


// After a button inside a block with a line is pressed, the line is asked
// again until it changes: it then shows "Running…" and keeps itself fresh, or
// shows the ending of something quick. **Until it changes, not twice**: a job
// can wait its turn on the pool's lane (measured 2026-11-29: a rebuild queued
// 9 s behind the start-up work, then ran in 9 ms), and the fixed 0.5 s and 3 s
// looks both read "not run yet", so the line never showed the run.
document.addEventListener("click", (event) => {
  const JOB_LINE_WATCH_MS = 30000;
  const button = event.target.closest && event.target.closest("button");
  if (!button) return;
  for (let node = button.parentElement; node && node !== document.body; node = node.parentElement) {
    const line = node.querySelector("[data-job-line]");
    if (line) {
      const before = line.textContent;
      const until = Date.now() + JOB_LINE_WATCH_MS;
      const look = async () => {
        await refreshJobRuns();
        if (line.isConnected && line.textContent === before && Date.now() < until) setTimeout(look, 1500);
      };
      setTimeout(look, 500);
      return;
    }
  }
});

