// dashboard.js: widgets, masonry, the generative art (split out of app.js).
// Everything here calls app.js globals only at run time, inside functions,
// so load order matters only the other way: app.js reaches in from its own
// functions (refreshActiveTab, switchTab, the appearance code). Two split
// hazards, both a bare top-level reference resolving before this file loads:
// the features-close wiring moved here beside its functions, and
// ai-tools.js's applyPalette calls refreshArtForTheme unguarded, which holds
// because applyAppearance now runs from settings.js's tail, after this file.
// Left in app.js: tickClocks (Reminders uses it too), the tab-bar overflow
// fade, safeMdSlice/notePreviewText/renderEmblem (shared), the Settings
// appearance and persona code, and the AI Skills page.

// --- dashboard (Wave D) -----------------------------------------------------------

let dashEditMode = false;
//: After a reorder the grid reflows under the pointer; without a pause the
//: next dragover moved the card straight back (release: "a complete mess").
let dashDragLockUntil = 0;

let dragWidget = null; // widget name being dragged

// Widget registry: name → title + async renderer that fills a body div.
// `description` is a one-line, plain-text (no ph: marker) summary shown only
// in the widget picker modal, the on-dashboard header just uses `title`.
const DASH_WIDGETS = {
  stats: { title: "ph:chart-bar Stats", description: "Note count, tags, categories and other totals at a glance.", render: (...args) => renderStatsWidget(...args) },
  streak: { title: "ph:flame Streak", description: "How many days in a row you've added or edited a note.", render: (...args) => renderStreakWidget(...args) },
  art: { title: "ph:palette Notebook constellation", description: "A generative starfield: one cluster per category, sized by note count.", render: renderArtWidget },
  //: The key stays `pinned`, it is a stored widget id, and renaming it would
  //: silently drop the widget off every dashboard that has it turned on. Only
  //: what a person reads changes, which is the half that was inconsistent:
  //: the sidebar and the note cards call this Favourites.
  pinned: { title: "ph:star Favourites", description: "Notes you've starred, so they're always one click away.", render: (...args) => renderPinnedWidget(...args) },
  "recent-notes": { title: "ph:clock Recently added", description: "The last few notes you created, newest first.", render: (...args) => renderRecentNotesWidget(...args) },
  //: WORLD_CLASS_PLAN B1's strip: the event feed (`GET /events`) had no
  //: reader. Not a second "Recently added": that one lists what you wrote,
  //: this one what *happened*, including what Atlas or a skill changed on
  //: your behalf, which is the one thing no other widget can say.
  activity: { title: "ph:pulse Recent activity", description: "What changed in your notebook lately, and whether you, Atlas or a skill changed it.", render: (...args) => renderActivityWidget(...args) },
  //: WORLD_CLASS_PLAN I1's morning card over `GET /night/latest`.
  night: { title: "ph:moon-stars While you were away", description: "What Atlas worked out reading your notes on its own, with each finding to open or dismiss, and one pair of old notes you never linked.", render: renderNightWidget },
  //: L591: the backup schedule and its last success, off by default like the other status cards (dash-day.js).
  backups: { title: "ph:shield-check Backups", description: "When the last backup was taken, whether the daily one worked, and when the next is due.", render: renderBackupsWidget },
  "most-used": { title: "ph:flame Most used", description: "The notes you open and ask about most often.", render: (...args) => renderMostUsedWidget(...args) },
  //: WORLD_CLASS_PLAN section 17 rows 5 and 1: the owner's "most-accessed
  //: information" for this month (`GET /most-opened`, a day-by-day open log),
  //: and the filings waiting for a person (`GET /review-queue`).
  "most-opened": { title: "ph:eye Most opened this month", description: "The ten notes you opened most in the last thirty days.", render: (...args) => renderMostOpenedWidget(...args) },
  cards: { title: "ph:cards Cards due", description: "How many review cards are due, with the way into the review.", render: null }, // drawn by dashboard-cards.js, no new global name
  review: { title: "ph:checks Filings to check", description: "Notes Atlas was unsure where to file, and notes left Uncategorised, to accept or move.", render: (...args) => renderReviewWidget(...args) },
  "most-linked": { title: "ph:link Most-linked notes", description: "The notes with the most connections, the hubs of your notebook.", render: (...args) => renderMostLinkedWidget(...args) },
  "top-tags": { title: "ph:tag Top tags", description: "Your most-used tags, ranked by how many notes carry them.", render: (...args) => renderTopTagsWidget(...args) },
  questions: { title: "ph:chat-circle Recent questions", description: "The questions you've recently asked the notebook's chat.", render: (...args) => renderQuestionsWidget(...args) },
  "on-this-day": { title: "ph:calendar-blank On this day", description: "What you wrote on this date in earlier months and years.", render: (...args) => renderOnThisDayWidget(...args) },
  digest: { title: "ph:newspaper Digest", description: "Your day from the notes: what is due, open questions, what changed and quiet topics; Atlas writes the week on request.", render: (...args) => renderDigestWidget(...args) },
  capture: { title: "ph:pencil-simple Quick capture", description: "The Notes tab's take-a-note bar: a note, a to-do list or a drawing, without leaving the dashboard.", render: (...args) => renderQuickCaptureWidget(...args) },
  //: The owner, 2026-12-05: goals "could maybe do with a dashboard widget". Open goals with their progress.
  goals: { title: "ph:target Goals", description: "Your open goals, each with how many steps are done.", render: null }, // drawn by dashboard-cards.js, no new global name
  reminders: { title: "ph:alarm Reminders", description: "Upcoming and overdue reminders, soonest first.", render: (...args) => renderRemindersWidget(...args) },
  focus: { title: "ph:timer Focus timer", description: "A focus timer with breaks, a chime at the end and today's minutes.", render: (...args) => renderFocusTimerWidget(...args) },
  heatmap: { title: "ph:calendar-check Activity heatmap", description: "A calendar-style heatmap of note activity over the past months.", render: (...args) => renderHeatmapWidget(...args) },
  "tag-cloud": { title: "ph:cloud Tag cloud", description: "All your tags sized by how often they're used.", render: (...args) => renderTagCloudWidget(...args) },
  categories: { title: "ph:folders Categories", description: "Every category with its note count, click to filter.", render: (...args) => renderCategoriesWidget(...args) },
  mix: { title: "ph:chart-pie Category mix", description: "What share of your notes each category holds, as a pie; a slice opens its notes.", render: (body) => renderCategoriesWidget(body, true) },
  //: The key stays `random`, it is a stored widget id and renaming it would
  //: drop the widget off every dashboard that has it turned on. What it does
  //: changed (WORLD_CLASS_PLAN 15, I4): over ten notes it shows the three
  //: notes furthest out of reach, ranked by age, links and opens, with the
  //: reason on each card; under ten it still shuffles, because "the three
  //: most faded" out of five notes is the same three for ever.
  random: { title: "ph:dice-five Rediscover", description: "The notes slipping out of reach: old, unlinked and unopened, with the reason for each.", render: (...args) => renderRandomNoteWidget(...args) },
  //: **Four surfaces the dashboard could not see at all.**
  //:
  //: Every widget above this line reads notes. But a notebook here is also
  //: boards, documents, and the state a note is *in*, and the dashboard is
  //: the one screen meant to answer "what is going on in here", so a feature
  //: with no widget is a feature the dashboard is blind to. Audited against
  //: the tab bar rather than brainstormed: Boards & maps, Documents, and the
  //: two things about notes that nothing surfaced (which ones still have work
  //: left in them, and which ones are stranded).
  boards: { title: "ph:squares-four Boards & maps", description: "The board or map with the most on it, drawn large at its own shape, then the next four.", render: (...args) => renderBoardsWidget(...args) },
  documents: { title: "ph:file-text Recent documents", description: "The documents you last edited, newest first.", render: (...args) => renderDocumentsWidget(...args) },
  //: The Library sub-tab this reads was renamed Links -> Bookmarks (INBOX
  //: 430: "links" read as note-to-note links to anyone who hadn't opened
  //: the tab), and this widget is the other half of the same fix: the
  //: dashboard could see recent notes, documents and boards already, but
  //: nothing about the one Library surface that isn't a note or a file.
  bookmarks: { title: "ph:bookmark-simple Bookmarks", description: "Your recently saved bookmarks, pinned ones first.", render: (...args) => renderBookmarksWidget(...args) },
  unfinished: { title: "ph:check-square-offset Unfinished", description: "Notes with checklist items you haven't ticked off yet.", render: (...args) => renderUnfinishedWidget(...args) },
  orphans: { title: "ph:link-break Loose ends", description: "How much of your notebook is connected to anything, and the oldest notes that aren't.", render: renderOrphanNotesWidget },
  //: Deliberately a doorway rather than a live reading. Every other widget
  //: here answers from data already loaded; this one's answer costs a model
  //: pass over pairs of notes, so rendering the dashboard must not start one.
  tensions: { title: "ph:scales Tensions", description: "Find where your notes contradict each other, a decision reversed, a date that moved, a view you changed.", render: (...args) => renderTensionsWidget(...args) },
  //: **What a notebook can tell you that a to-do list cannot:** whether you
  //: are actually writing. Answered entirely from `allEntries`, which is
  //: already loaded, no request, no model. (Its sibling idea, what you
  //: were thinking about on this date in earlier years, turned out to
  //: already exist as `on-this-day` above under a different key; reported
  //: directly as two identical widgets in the picker, "on-this-day" kept
  //: since it was the original and removing `onthisday` here needed no
  //: layout migration: `dashLayout()` already drops any saved id that
  //: isn't in this object.)
  //: Brief 89 (statistics row 2): Screen Time's weekly report, drawn by
  //: statistics.js, which also holds the page it opens.
  week: { title: "ph:calendar-dots This week", description: "Notes made, words written and reminders done this week, against last week, and one feature you have not used lately.", render: (body) => renderWeekWidget(body) },
  pace: { title: "ph:chart-line-up Writing pace", description: "How many words you have written each day this fortnight.", render: (...args) => renderPaceWidget(...args) },
};

//: Widgets that are the wrong shape in one column, so they start in two.
//:
//: The owner: "the heatmap on the dashboard is a little small." Measured at
//: 1440x900, and it is arithmetic rather than taste: the widget column is
//: 306px, a year is 53 columns of squares, and at a 3px gap the gaps alone
//: eat 156px of the 306, leaving **2.8px per cell**. A year of activity is
//: supposed to be a shape you read at a glance and that is a texture. In a
//: full-width section the same grid gets 1408px and its cells hit the 12px
//: cap, which is the size GitHub's own is drawn at.
//:
//: Applied only when the saved layout widens *nothing*, so it is a default
//: rather than an override: the moment anyone presses "Wide" or "Narrow" on
//: any widget, their list wins and this is never consulted again.
//: The constellation starts wide (the owner's own layout, 2026-10-12); its
//: Narrow button is checked by `tests/test_dashboard_default_wide.py`.
const DASH_DEFAULT_WIDE = ["art"];

//: **What a dashboard nobody has arranged shows** (INBOX 393: "I lose trust
//: in ... applications with poor ui design"). Every widget used to be on by
//: default: measured, 23 cards on a fresh dashboard, most of them empty-state
//: sentences on a new notebook. Then eleven; the owner, 2026-12-21
//: (L-ui-modernisation-511), cut it to four: the constellation across the top
//: (`DASH_DEFAULT_WIDE`), then today's digest, what is recent and what is due
//: in one row. The rest are one press away under Widgets. Only a layout that
//: has never been saved is affected; any saved choice, hidden or shown, wins.
const DASH_DEFAULT_SHOWN = ["art", "digest", "recent-notes", "reminders"];

//: Widgets added after the dashboard shipped that start switched off. The
//: owner asked for a dashboard with less on it (INBOX 270), so a new widget is
//: offered in the picker rather than appended to every existing dashboard.
//: Applied only while a saved layout has never seen the widget: once anybody
//: adds it, or saves a layout with it hidden, the saved layout decides.
const DASH_OPT_IN = ["activity", "night", "week", "backups", "goals", "cards"];

//: **The popup tools as widgets** (INBOX 1558, the owner: "cant add the timer,
//: calculator, converter, stopwatch etc"). A widget draws the tool itself, not
//: a button that opens it: the Clock and the Calculator mount into the body
//: through the popup's own build (`host`). A `POPUP_TOOLS` entry (settings-panes.js)
//: names its widget; a kind no tool names is not listed (tests/test_popup_widgets_1558.py).
{
  const POPUP_WIDGETS = {
    clock: { title: "ph:timer Clock", description: "Timers, a stopwatch and an alarm, drawn here. They keep running when you leave the page.", module: "utilities", mount: (body) => openClockPanel.inline("timer", body) },
    //: One tab each, with no strip (INBOX 1617): a Stopwatch and an Alarm of their own beside the Clock, over the same running clocks and the same reminders.
    stopwatch: { title: "ph:timer Stopwatch", description: "A stopwatch with Start, Pause, Lap and Reset, and the laps listed. It keeps running when you leave the page.", module: "utilities", mount: (body) => openClockPanel.inline("stopwatch", body, { only: true }) },
    alarm: { title: "ph:bell-ringing Alarm", description: "A time of day and a label. It is an ordinary reminder, so it rings with the reminder sound and notification and is kept.", module: "utilities", mount: (body) => openClockPanel.inline("alarm", body, { only: true }) },
    convert: { title: "ph:ruler Convert", description: "Units, currency and time zones: an amount and two units, or a time and two places, worked out here with no model.", module: "replyKit", mount: (body) => openCalculator.inline(body, "convert", { only: true }) },
    calculator: { title: "ph:calculator Calculator", description: "Sums, percentages and the scientific keys, worked out here with no model; units are the Convert widget.", module: "replyKit", mount: (body) => openCalculator.inline(body, "work", { only: true }) },
  };
  for (const [id, kind] of Object.entries(POPUP_WIDGETS)) {
    if (!POPUP_TOOLS.some((tool) => tool.widget === id)) continue;
    DASH_WIDGETS[id] = { title: kind.title, description: kind.description, render: (body) => ensureModule(kind.module).then(() => kind.mount(body)) };
    DASH_OPT_IN.push(id);
  }
}

//: **Home adapts** (L-general-2323): widgets and the starting tab follow what gets used (routes_adapt.py, `/adapt/home`).
//: The learned order is asked for once a load, so cards never jump mid-session, and is shown, not saved: a save
//: (a move, a resize) makes the saved order the screen's again. A moved widget is locked where it was put.
const dashHome = {
  rank: null,
  asked: null,
  counted: new Set(),
  tabNames: () => [...document.querySelectorAll('[id^="tab-btn-"]')].map((b) => b.id.slice(8)),
  ask() {
    dashHome.asked ||= apiJson("/adapt/home/view", {
      method: "POST",
      noHistory: true,
      body: JSON.stringify({ widgets: dashLayout().order, tabs: dashHome.tabNames() }),
    }).catch(() => null);
    return dashHome.asked;
  },
  async load() {
    const view = await dashHome.ask();
    if (view && !dashHome.spent) dashHome.rank = view.order;
  },
  order(names) {
    if (!dashHome.rank) return names;
    const at = (n) => (dashHome.rank.includes(n) ? dashHome.rank.indexOf(n) : dashHome.rank.length);
    return [...names].sort((a, b) => at(a) - at(b));
  },
  send(path, body) {
    apiJson(path, { method: "POST", noHistory: true, body: JSON.stringify(body) }).catch(() => null);
  },
  lock(name, order) {
    const index = order.indexOf(name);
    if (index >= 0) dashHome.send("/adapt/home/lock", { name, index });
  },
  //: One widget counts once a load: ten presses in a card are one use of it.
  used(name) {
    if (dashHome.counted.has(name)) return;
    dashHome.counted.add(name);
    dashHome.send("/adapt/home/use", { kind: "widget", name });
  },
  forget() {
    dashHome.rank = dashHome.asked = null;
    dashHome.spent = false;
  },
};
document.addEventListener("click", (event) => {
  const tab = event.target.closest?.('[id^="tab-btn-"]');
  if (tab) return dashHome.send("/adapt/home/use", { kind: "tab", name: tab.id.slice(8) });
  const widget = event.target.closest?.("#dash-grid .dash-body")?.closest(".dash-widget");
  if (widget) dashHome.used(widget.dataset.widget);
}, true);

function dashLayout() {
  const saved = (prefsCache && prefsCache.dashboard_layout) || {};
  //: Empty lists count as never arranged: the preference's own default is
  //: `{order: [], hidden: []}`, and Reset writes the same, so Reset returns to
  //: this set too.
  const fresh = !saved.order?.length && !saved.hidden?.length;
  //: The opt-in "Notes by category" donut was a second Category mix
  //: (L-ui-modernisation-267): a layout that showed it shows Category mix.
  const pieOn = (saved.order || []).includes("pie") && !(saved.hidden || []).includes("pie");
  const order = [...new Set((fresh ? DASH_DEFAULT_SHOWN : saved.order || []).map((n) => (n === "pie" ? "mix" : n)))];
  const hidden = fresh
    ? Object.keys(DASH_WIDGETS).filter((n) => !DASH_DEFAULT_SHOWN.includes(n))
    : (saved.hidden || []).filter((n) => n !== "pie" && !(pieOn && n === "mix"));
  for (const name of Object.keys(DASH_WIDGETS)) {
    if (!order.includes(name)) {
      order.push(name); // new widgets append
      if (DASH_OPT_IN.includes(name) && !hidden.includes(name)) hidden.push(name);
    }
  }
  // Older layouts stored this as {name: "wide"}, fold those in so a saved
  // layout still works.
  const legacyWide = Object.keys(saved.sizes || {}).filter((n) => saved.sizes[n] === "wide");
  return {
    order: dashHome.order(order.filter((n) => DASH_WIDGETS[n])),
    hidden,
    //: `narrow` is what someone set back to one column. Without it, Narrow on
    //: the heatmap (the only default wide widget) saved an empty `wide`, which
    //: reads as "never chosen" and put the default straight back.
    wide: (saved.wide?.length
      ? saved.wide
      : (legacyWide.length ? legacyWide : DASH_DEFAULT_WIDE.filter((n) => DASH_WIDGETS[n])))
      .filter((n) => !(saved.narrow || []).includes(n)),
    narrow: [...(saved.narrow || [])],
    columns: { ...saved.columns },
  };
}

async function saveDashLayout(layout) {
  const before = prefsCache?.dashboard_layout || { order: [], hidden: [], wide: [], sizes: {} };
  const was = prefsCache;
  dashHome.rank = null;
  dashHome.spent = true;
  prefsCache = await apiJson("/preferences", {
    method: "PUT",
    noHistory: true,
    body: JSON.stringify({ dashboard_layout: layout }),
  }).catch(() => prefsCache);
  //: The dashboard's layout is a step on the stack (L696): Ctrl+Z puts it back.
  if (prefsCache !== was && JSON.stringify(before) !== JSON.stringify(layout)) {
    pushRequestUndo("Dashboard layout", "/preferences", "PUT", { dashboard_layout: before }, { dashboard_layout: layout }, async () => {
      prefsCache = await apiJson("/preferences").catch(() => prefsCache);
      renderDashboard();
    });
  }
}

// Add/remove and wide/narrow, factored out of the inline "Edit layout" grid
// so the widget-picker modal (dash-widgets-dialog) can flip the same
// `dashboard_layout` preference instead of growing a second copy of this
// logic. Both surfaces call these, then re-render themselves.
async function toggleDashWidgetHidden(name) {
  const next = dashLayout();
  next.hidden = next.hidden.includes(name)
    ? next.hidden.filter((n) => n !== name)
    : [...next.hidden, name];
  await saveDashLayout(next);
}

async function toggleDashWidgetWide(name) {
  const next = dashLayout();
  const narrowing = next.wide.includes(name);
  next.wide = narrowing ? next.wide.filter((n) => n !== name) : [...next.wide, name];
  next.narrow = narrowing ? [...next.narrow.filter((n) => n !== name), name] : next.narrow.filter((n) => n !== name);
  await saveDashLayout(next);
}
// --- dashboard welcome banner ------------------------------------------------
// A few phrasings per time of day so the greeting feels alive. The choice is
// keyed to the day + time-block, so it changes occasionally rather than
// flickering on every re-render.
const GREETINGS = {
  morning: ["Good morning", "Morning", "Rise and shine", "A fresh start"],
  afternoon: ["Good afternoon", "Afternoon", "Hope today's going well"],
  evening: ["Good evening", "Evening", "Winding down"],
  night: ["Still up", "Working late", "Burning the midnight oil"],
};

function greetingBlock(hour) {
  if (hour < 5) return "night";
  if (hour < 12) return "morning";
  if (hour < 18) return "afternoon";
  if (hour < 23) return "evening";
  return "night";
}

// The local fallback phrase, used until (or instead of) an AI-written one.
function fallbackGreetingPhrase(now = new Date()) {
  const options = GREETINGS[greetingBlock(now.getHours())];
  // Same greeting for a whole block on a given day, then it moves on.
  const daySlot = Math.floor(now.getTime() / 86400000) + now.getHours();
  return options[daySlot % options.length];
}

//: A name longer than this is cut at a word with an ellipsis in the greeting (X25).
const GREETING_NAME_MAX = 40;

// The name always comes from preferences, never from the model, so it can't
// be mangled or hallucinated, and editing it takes effect immediately. The
// terminal mark goes on last so the result reads as a proper sentence:
// "Rise and shine" + ", Sam" + "." → "Rise and shine, Sam." A cached "!" from
// before the server stopped sending one reads as a full stop (INBOX 472).
function withDisplayName(phrase, punctuation = ".", appendName = true) {
  const full = ((prefsCache && prefsCache.display_name) || "").trim();
  const name = clipText(full, GREETING_NAME_MAX);
  const mark = punctuation === "?" ? "?" : ".";
  // Also sentence-cased here, so an older cached greeting written by the model
  // in lowercase corrects itself on the next render.
  const opener = phrase ? phrase.charAt(0).toUpperCase() + phrase.slice(1) : phrase;
  // Don't append when the server says the greeting already handles the name, 
  // either the model wove it in, or this one is deliberately nameless. The
  // text check is a belt-and-braces guard against a stale cache.
  const already =
    !appendName ||
    (full && new RegExp(`\\b${full.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\b`, "i").test(opener));
  if (!name || already) return `${opener}${mark}`;
  return `${opener}, ${name}${mark}`;
}

function dashboardGreetingText(now = new Date()) {
  //: Name-free until the server says this greeting takes it (`ai/address.py`).
  return withDisplayName(fallbackGreetingPhrase(now), ".", false);
}

// A cached AI greeting, refreshed once per time-block per day so it changes
// occasionally rather than on every render (and doesn't hammer the model).
function greetingCacheSlot(now = new Date()) {
  // Refreshed hourly, so the banner keeps changing through the day instead of
  // repeating the same line for a whole morning. The name is part of the slot
  // too: renaming yourself in Settings invalidates the cached greeting so the
  // AI writes a fresh one addressed to the new name.
  const name = ((prefsCache && prefsCache.display_name) || "").trim();
  //: And how much of a notebook there is (none, a few, many): a line composed
  //: for an empty one ("Your first note is waiting") was kept for the hour
  //: after three notes were written (blind test 2026-10-31).
  const notes = typeof allEntries === "undefined" ? 0 : Math.min(allEntries.length, 3);
  return `${now.toDateString()}|${now.getHours()}|${name}|${notes}`;
}

function cachedGreetingPhrase(now = new Date()) {
  try {
    const cached = prefs.json("greetingCache", null);
    if (cached && cached.slot === greetingCacheSlot(now) && cached.phrase) {
      return {
        phrase: cached.phrase,
        punctuation: cached.punctuation || ".",
        appendName: cached.appendName !== false,
      };
    }
  } catch {
    /* a corrupt cache just means we fetch a fresh one */
  }
  return null;
}

// Ask the AI for this block's greeting. Silent by design: any failure simply
// leaves the handwritten fallback on screen. `forced` skips the cache check, 
// used by the Settings "Regenerate" button (asked for directly) so a click
// gets a genuinely new line instead of the one already cached for this hour.
//: Regenerate steps along the composer's frames for the day (L-chat-291): each press asks for
//: the next one, so with no model two presses never show the same line. Kept on the
//: function, not as a new shared global name.
async function refreshAiGreeting(forced = false) {
  const now = new Date();
  if (!forced && cachedGreetingPhrase(now)) return refreshAiGreeting.paintFact(); // still fresh for this block
  const block = greetingBlock(now.getHours());
  const rotate = forced ? (refreshAiGreeting.rotation = (refreshAiGreeting.rotation || 0) + 1) : 0;
  const body = await apiJson(`/insights/greeting?block=${block}&rotate=${rotate}`, { silent: true }).catch(
    () => null
  );
  const phrase = body && body.greeting;
  if (!phrase) return false;
  const punctuation = (body && body.punctuation) || ".";
  const appendName = !(body && body.append_name === false);
  prefs.set(
    "greetingCache",
    JSON.stringify({ slot: greetingCacheSlot(now), phrase, punctuation, appendName, fact: body.fact?.text || "" })
  );
  const el = $("dash-greeting");
  if (el) el.textContent = withDisplayName(phrase, punctuation, appendName);
  return refreshAiGreeting.paintFact(), true;
}

//: The stopper `startMinuteTicker` (shell-reminders.js) hands back, not a timer id: a
//: chained timeout has a new id every tick, so an id could not cancel it.
let dashClockTimer = null;

function stopDashClock() {
  if (dashClockTimer) dashClockTimer();
  dashClockTimer = null;
}

function startDashClock() {
  stopDashClock();
  // Nothing to tick for while nobody can see it. The repaint on return is
  // what makes stopping safe: resuming on the next tick would leave the time
  // it stopped at on screen for up to a second, which on a clock is the one
  // place a person notices.
  if (document.hidden) return;
  //: One wake a minute, on the minute, rather than sixty: this paints HH:MM,
  //: so 59 of every 60 runs wrote the string already on screen. See
  //: `startMinuteTicker` in shell-reminders.js for why it is a wall-clock-aligned
  //: timeout chain and not a 60,000 ms interval (INBOX 266, item 7).
  dashClockTimer = startMinuteTicker(paintDashClock);
}

document.addEventListener("visibilitychange", () => {
  // Only while the dashboard is actually drawn: `paintDashClock` returns at
  // once when its two elements are not in the page, but a ticker started
  // on every tab would still be a ticker.
  if (!$("dash-clock-time")) return;
  if (document.hidden) {
    stopDashClock();
    return;
  }
  paintDashClock();
  startDashClock();
});

function paintDashClock() {
  const timeEl = $("dash-clock-time");
  const dateEl = $("dash-clock-date");
  if (!timeEl || !dateEl) return;
  const now = new Date();
  timeEl.textContent = now.toLocaleTimeString([], {
    hour: "numeric",
    minute: "2-digit",
    ...clockOptions(),
  });
  dateEl.textContent = now.toLocaleDateString([], {
    weekday: "long",
    day: "numeric",
    month: "long",
  });
  //: The sub line rotates (INBOX 1300) once its bucket has passed, not within a minute of a draw (L-general-516: six reads 6 s after boot's).
  if (dashLine.bucket && dashLineDraw() !== dashLine.bucket && Date.now() - dashLine.at > 60000) renderDashSubmessage().catch(() => {});
}

// A short line about the notebook, note count, plus whatever's most
// worth surfacing right now (due reminders, then a capture streak).
//: **One `/insights/stats` per moment, not one per widget.** Seven widgets
//: each asked for it on their own, so a boot fetched it five times at about
//: 200 ms each (measured 2026-09-13). The first caller's promise is shared
//: for two seconds; a widget that renders later than that asks afresh.
//:
//: The body called *itself* when this was written, which no test could see and
//: no probe reported as an error: the recursion blew the stack on the first
//: call, every one of the seven call sites has a `.catch`, and the widgets that
//: read stats simply drew their empty state. What gave it away was the boot
//: fetch log, where `/insights/stats` did not appear at all, having gone from
//: five requests to none rather than to one.
let dashStatsInflight = null;
let dashStatsAt = 0;
function fetchDashStats() {
  const now = Date.now();
  if (dashStatsInflight && now - dashStatsAt < 2000) return dashStatsInflight;
  dashStatsAt = now;
  //: A deadline (INBOX 513, the owner: Stats, Streak and the constellation
  //: "stuck loading"): three widgets wait on this one request, so a request
  //: that never answered left all three on "Loading…" for good. It fails
  //: instead, each card offers Retry, and the next call asks again.
  const pending = apiJson("/insights/stats", { timeoutMs: 15000 });
  dashStatsInflight = pending;
  pending.catch(() => {
    if (dashStatsInflight === pending) dashStatsInflight = null;
  });
  return pending;
}

//: **One `/graph` per moment, not one per widget**, the same shape and the
//: same reason as `fetchDashStats` above. Three widgets read the edge list
//: (most-linked, orphan notes, tensions) and all three render in the same
//: pass, so the `cacheMs` two of them passed could never help: a read cache
//: is only a cache once a response has come back, and these three requests
//: were in flight together. Measured at boot: three `/graph` builds, which is
//: the most expensive endpoint on the dashboard's list.
let dashGraphInflight = null;
let dashGraphAt = 0;
//: The map reads through here too, `fresh` (L-graph-58): it joins a read in flight, never one that has landed.
function fetchDashGraph(fresh = false) {
  if (dashGraphInflight && (dashGraphInflight === fetchDashGraph.pending || (!fresh && Date.now() - dashGraphAt < 2000))) return dashGraphInflight;
  dashGraphAt = Date.now();
  //: `slim=1`, the map's own read (GRAPH_PLAN, a slimmer node): the widgets read only each link's
  //: two ends, and one shape means one cached build after a change serves the dashboard and the map alike.
  const read = (dashGraphInflight = fetchDashGraph.pending = apiJson("/graph?slim=1", { silent: true }));
  read.catch(() => {}).finally(() => fetchDashGraph.pending === read && (fetchDashGraph.pending = null));
  return read;
}

//: The notebook, for the four widgets that want the whole of it.
//:
//: `entriesEverLoaded`, not `allEntries.length`: an empty list is an answer,
//: and reading it as "not loaded yet" meant a notebook with nothing in it
//: fetched the whole of `/entries` again per widget per render, boot included,
//: to be told the same thing (WORLD_CLASS_PLAN A2). A new notebook is exactly
//: the one where the empty state is what the person is looking at.
//:
//: Before the notes list has its first page, the store's `notes` slice is
//: waited for (F12) rather than `/entries` fetched a second time: at boot the
//: dashboard and the notes list both asked for the same thousand rows. A load
//: that never lands (`appState.when`'s timeout gives null) still falls back.
async function dashEntries() {
  if (entriesEverLoaded) return allEntries;
  const notes = await appState.when("notes", 8000);
  return notes || apiJson("/entries?preview=300&limit=1000", { cacheMs: 4000 });
}

//: **The sub line is composed and rotates** (INBOX 1300, the owner: "Maybe the
//: sub text below the greeting can rotate or change around a bit??"). The
//: draw is the three-minute bucket the clock is in, so a repaint inside it
//: keeps the words and the next bucket (a later visit, or the minute tick
//: noticing) takes another; it swaps text with no animation, so reduced
//: motion needs nothing. `dashTodayLine` is in dash-day.js (lazy).
const DASH_LINE_MS = 180000;
const dashLine = { bucket: 0 };
const dashLineDraw = () => Math.floor(Date.now() / DASH_LINE_MS);

async function renderDashSubmessage() {
  const el = $("dash-submessage");
  if (!el) return;
  //: "Client work: 12 notes, 2 documents, 1 board" for the open space, from
  //: `GET /spaces/{id}/summary`.
  const dashSpaceLine = async (id) => {
    if (!spacesCache.length) await loadSpaces().catch(() => {});
    const name = spacesCache.find((s) => s.id === id)?.name;
    if (!name) return null;
    const counts = await apiJson(`/spaces/${encodeURIComponent(id)}/summary`, { silent: true });
    const part = (n, one) => `${n} ${one}${n === 1 ? "" : "s"}`;
    const held = [part(counts.notes || 0, "note"), part(counts.documents || 0, "document")];
    if (counts.boards) held.push(part(counts.boards, "board"));
    return `${name}: ${held.join(", ")}`;
  };
  dashLine.bucket = dashLineDraw(), (dashLine.at = Date.now());
  //: A space's own line (L-world-class-22): its name and what it holds, one
  //: fact in this line (no new box, so the first widget stays where it was).
  //: Not in "All spaces", which is no one space.
  const spaceId = activeSpaceId();
  const spaceLine = spaceId === SPACE_ALL ? Promise.resolve(null) : dashSpaceLine(spaceId).catch(() => null);
  const [stats, reminders, patterns, composed, space, goals] = await Promise.all([
    fetchDashStats().catch(() => null),
    // To the end: `/reminders` is `due_at` ascending, so a first page of
    // old, ticked-off rows would hide everything upcoming from this count
    // (`archive/agent-remaining/list-paging.md`); `openReminders` (store.js)
    // shares the one fetch across the widgets that need it.
    openReminders().catch(() => []),
    //: The Patterns line (CHAT_PLAN decision 32), its short form here and
    //: the measured sentence on hover; Tidy shows it whole.
    apiJson("/insights/patterns", { silent: true }).catch(() => null),
    dashTodayLine(dashLine.bucket).catch(() => ""),
    spaceLine,
    //: `cacheMs`: the glance and the Goals widget ask the same at the same draw (L-general-516).
    apiJson("/goals?kind=goal&state=open", { silent: true, cacheMs: 4000 }).then((data) => data?.goals || []).catch(() => null), // null: no goal days counted, the reminders still are
  ]);
  const bits = [];
  if (space) bits.push(["space", space]);
  const n = stats && noteEngine.shownTotal(stats.total_entries); // the status bar's number (L-general-470)
  if (n === 0 && !space) bits.push(["first", "Write your first note."]);
  else if (composed) bits.push(["notes", composed]);
  else if (stats && !space) bits.push(["notes", `You have ${nounCount(n, "note")}`]);
  //: One count for every surface that says it (ai/due_summary.py, audit 2 G3).
  const counted = dashGlanceFacts({ reminders, goals }).find((f) => f.id === "due");
  if (counted.today + counted.overdue) bits.push(["reminders", counted.say]);
  else if (counted.later) bits.push(["reminders", `${nounCount(counted.later, "reminder")} coming up`]);
  if (stats && stats.per_day) {
    const streak = dashStreak(stats.per_day);
    if (streak > 1) bits.push(["streak", `${streak}-day capture streak`]);
    //: Atlas celebrates a streak of three days or more, once a day at most
    //: (atlas.js, `atlasStreak`), and the companion cheers once when it grows
    //: (avatars.js). Here since INBOX 436 took the stat strip that used to
    //: carry both calls off the first screen: this line reads the same figure.
    atlasStreak(streak);
    nameMarkBuddyStreak(streak, stats.total_entries);
  }
  //: A different pattern each day, not always the first (the owner, 2026-10-26:
  //: "I keep seeing this one pattern and nothing else").
  const found = patterns?.patterns || [];
  const pattern = found[Math.floor(Date.now() / 86400000) % (found.length || 1)];
  if (pattern) bits.push(["patterns", "Pattern: ", pattern.text]);
  //: One span per fact, its separator inside it, so a view can fold one fact
  //: away whole: the Focused hero's glance says what is due (INBOX 675), and
  //: hides the reminders fact here rather than saying it twice.
  el.replaceChildren(
    ...bits.map(([kind, text, whole], i) => {
      const bit = document.createElement("span");
      bit.className = "dash-sub-bit";
      bit.dataset.bit = kind;
      bit.textContent = (i ? " · " : "") + (i < bits.length - 1 ? text.replace(/(?<!\.)\.$/, "") : text); //: no ". · Pattern" (owner 2026-12-13)
      if (whole) bit.title = whole;
      //: B84: its words open its notes; its ⋯ asks if it is right (dash-day.js).
      if (kind === "patterns") dashPatternBit(bit, pattern);
      if (kind === "first") refreshAiGreeting.firstNote(bit);
      return bit;
    })
  );
}

function renderDashboardGreeting() {
  const el = $("dash-greeting");
  if (!el) return;
  // Paint instantly from the cache (or the handwritten fallback), then let an
  // AI-written phrase replace it in the background if one arrives.
  const cached = cachedGreetingPhrase();
  el.textContent = cached
    ? withDisplayName(cached.phrase, cached.punctuation, cached.appendName)
    : dashboardGreetingText();
  refreshAiGreeting().catch(() => {});
  renderNameNudge(el);
  // Drawn here rather than at startup: renderEmblem reads the current accent,
  // so it has to be redrawn when the dashboard repaints after a theme change.
  // It also can't be sized while the tab is display:none, p5 measures zero , 
  // which is why this sits in the dashboard's own render and not in init.
  paintDashEmblem();
  paintDashClock();
  // One ticking clock, however many times the dashboard re-renders, none at
  // all while the tab is hidden, and one wake a minute while it is not. It
  // paints HH:MM, so a hidden tab was waking the process once a second to
  // write the string that was already there, for as long as the app stayed
  // open (WORLD_CLASS_PLAN section 10, F6: "0 timers while hidden"), and a
  // visible one was doing the same 59 times out of 60.
  startDashClock();
  //: The opening curtain waits for these as well (`dashShown`): the line
  //: grows one row to four as its reads land, above the grid.
  window.dashHeroDrawn = Promise.allSettled([renderDashSubmessage(), renderDashGlance()]);
}

//: **The Focused hero's glance** (INBOX 675, the owner, with a screenshot at
//: about 2000px: "can you improve the dashboard hero section on the focused
//: view??"). The banner was a greeting at one end, the time at the other and
//: nothing between: the widest empty strip of it measured 60% of the hero at
//: 1024, 72% at 1440 and 78% at 1920 (`scratchpad/ui-sweeps/hero675.js`). A
//: hero earns that width by answering the question somebody opens a notebook
//: with, which is "what needs me today", so the other half of it is four
//: tiles: what is due today, today's meetings, the filings waiting and the
//: note you were last in.
//:
//: Always four, in one order, each with a calm state: tiles that come and go
//: with the day's data would move under the pointer and leave the empty
//: middle back on a quiet day. Every number is a read the dashboard already
//: makes (`openReminders`, `fetchDashStats`, `dashEntries`, all shared with
//: the widgets), so the glance costs no request and no model.
//:
//: Pure, so the arithmetic runs in node (tests/test_inbox_675_hero.py); `go`
//: is a token `renderDashGlance` turns into the press, not a closure.
function dashGlanceFacts({ reminders = [], goals = [], stats = null, entries = [], now = new Date() } = {}) {
  //: An open goal's target day counts as due that day (L-chat-281, `ai/goal_agenda.py` is its twin).
  const goalDays = (goals || []).filter((g) => g && g.kind !== "list" && !g.done_at && /^\d{4}-\d{2}-\d{2}$/.test(g.target_date || "")).map((g) => {
    const [y, m, d] = g.target_date.split("-").map(Number);
    return { text: g.title, due_at: new Date(y, m - 1, d).toISOString(), done: false };
  });
  reminders = [...(reminders || []), ...goalDays];
  const endOfDay = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1);
  const time = (d) => d.toLocaleTimeString([], { hour: "numeric", minute: "2-digit", ...clockOptions() });
  const byDue = (a, b) => new Date(a.due_at) - new Date(b.due_at);
  const open = (reminders || []).filter((r) => r && !r.done).sort(byDue);
  const today = open.filter((r) => new Date(r.due_at) < endOfDay);
  //: **The one count of due reminders** (ai/due_summary.py is its twin): due today
  //: when the day is today (a time earlier today is still today), overdue when it
  //: is before today, later otherwise. The sub line and this tile both read it.
  const startOfDay = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const counted = { today: 0, overdue: 0, later: 0 };
  for (const r of open) {
    const at = new Date(r.due_at);
    if (at < startOfDay) counted.overdue += 1;
    else if (at < endOfDay) counted.today += 1;
    else counted.later += 1;
  }
  const word = (n) => ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"][n] || String(n);
  const say = [[counted.today, "due today"], [counted.overdue, "overdue"]].filter(([n]) => n).map(([n, what]) => `${word(n)} ${what}`).join(", ");
  const overdue = counted.overdue;
  const next = open.find((r) => new Date(r.due_at) >= endOfDay);
  let dueHint = "No reminders set";
  if (today.length) {
    const first = today[0];
    const when = new Date(first.due_at);
    dueHint = when < startOfDay ? `${first.text}, overdue` : `${first.text} at ${time(when)}`;
  } else if (next) {
    dueHint = `Next: ${next.text}, ${new Date(next.due_at).toLocaleDateString([], { weekday: "long" })}`;
  }
  const due = {
    id: "due",
    icon: "ph:alarm",
    count: today.length,
    overdue,
    label: today.length ? say.charAt(0).toUpperCase() + say.slice(1) : "Nothing due today",
    ...counted,
    say: say.charAt(0).toUpperCase() + say.slice(1),
    hint: dueHint,
    go: "reminders",
  };

  //: A meeting is a note typed Meeting with a `date:` in its property block,
  //: the writer's wall clock (entry/meetings.py); today's are the ones whose
  //: date is today's, the next one the first still to start.
  const meetingsToday = [];
  for (const entry of entries || []) {
    const when = dashMeetingWhen(entry, now);
    if (when) meetingsToday.push({ entry, when });
  }
  meetingsToday.sort((a, b) => a.when - b.when);
  const upcoming = meetingsToday.find((m) => m.when >= now) || meetingsToday[meetingsToday.length - 1];
  const name = (entry) => (entry.title || "").trim() || "A meeting";
  const n = meetingsToday.length;
  const meetings = {
    id: "meetings",
    icon: "ph:users-three",
    count: n,
    label: n ? `${nounCount(n, "meeting")} today` : "No meetings today",
    hint: !n
      ? "Nothing on the calendar"
      : upcoming.when >= now
        ? `${name(upcoming.entry)} at ${time(upcoming.when)}`
        : `${name(upcoming.entry)} was at ${time(upcoming.when)}`,
    go: n ? { entry: upcoming.entry.id } : "meetings",
  };

  //: Null when the stats read failed: "Nothing to file" would be a claim.
  const waiting = stats && Number.isFinite(stats.to_review) ? stats.to_review : null;
  const review = {
    id: "review",
    icon: "ph:checks",
    count: waiting,
    label: waiting === null ? "Filings to check" : waiting ? `${waiting} to file` : "Nothing to file",
    hint: waiting ? "Atlas was unsure where these go" : waiting === 0 ? "Every note has a home" : "Open the list",
    go: "review",
  };

  const last = dashContinueNote(entries);
  const lastTitle = last
    ? (last.title || "").trim() || noteNamePlain(last.content) || "Your last note"
    : "";
  const resume = {
    id: "continue",
    icon: last ? "ph:arrow-u-up-left" : "ph:pencil-simple",
    count: null,
    label: last ? lastTitle : "No notes yet",
    hint: last ? "Pick up where you left off" : "Your first note starts here",
    go: last ? { entry: last.id } : "capture",
  };
  return [due, meetings, review, resume];
}

//: When a note is a meeting today: its `date:` as a local Date, or null. A
//: date with no time is the start of the day, so it sorts first.
function dashMeetingWhen(entry, now) {
  const content = (entry && entry.content) || "";
  if (!content.startsWith("---")) return null;
  const end = content.indexOf("\n---", 3);
  if (end < 0) return null;
  const block = content.slice(3, end);
  if (!/^type:\s*meeting\s*$/im.test(block)) return null;
  const found = /^date:\s*(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}):(\d{2}))?/m.exec(block);
  if (!found) return null;
  const [, y, mo, d, h = "0", mi = "0"] = found;
  if (Number(y) !== now.getFullYear() || Number(mo) !== now.getMonth() + 1 || Number(d) !== now.getDate()) return null;
  return new Date(Number(y), Number(mo) - 1, Number(d), Number(h), Number(mi));
}

//: Drawn at every view and shown at Focused only (the CSS): the reads are the
//: widgets' own, so drawing it costs nothing, and a switch of view needs no
//: render. Tiles are the tile recipe (`quickLinkButton`), toned for a card.
async function renderDashGlance() {
  const host = $("dash-glance");
  if (!host) return;
  //: The newest draw wins; its number is held on the host, not in a
  //: top-level `let` (the global-scope ratchet).
  const serial = String((Number(host.dataset.glanceDraw) || 0) + 1);
  host.dataset.glanceDraw = serial;
  //: Four placeholders first, so the hero holds its height while the reads
  //: land (INBOX 577's rule for this banner: no shift at boot).
  if (!host.childElementCount) {
    for (let i = 0; i < 4; i++) {
      const hold = document.createElement("span");
      hold.className = "quick-link dash-glance-hold";
      hold.setAttribute("aria-hidden", "true");
      host.append(hold);
    }
  }
  const [reminders, stats, entries, goals] = await Promise.all([
    openReminders().catch(() => []),
    fetchDashStats().catch(() => null),
    dashEntries().catch(() => []),
    apiJson("/goals?kind=goal&state=open", { cacheMs: 4000 }).then((data) => data?.goals || []).catch(() => null), // null: no goal days counted, the reminders still are
  ]);
  if (serial !== host.dataset.glanceDraw || !host.isConnected) return;
  const facts = dashGlanceFacts({ reminders, goals, stats, entries });
  const press = {
    reminders: () => switchTab("reminders"),
    meetings: () => showNotesFilter("tag:meeting"),
    review: () => showNotesFilter("is:review"),
    capture: () => startNewNote(),
  };
  host.replaceChildren(
    ...facts.map((fact) => {
      const run = typeof fact.go === "object" ? () => flashEntry(fact.go.entry) : press[fact.go];
      const tile = quickLinkButton({ icon: fact.icon, label: fact.label, hint: fact.hint, run });
      tile.classList.remove("quick-action");
      tile.dataset.glance = fact.id;
      tile.title = `${fact.label}. ${fact.hint}`;
      //: A trailing caret: the tile is a way somewhere, and in a wide tile
      //: it gives the far end something to say rather than an empty box.
      const go = document.createElement("i");
      go.className = "ph ph-caret-right dash-glance-go";
      go.setAttribute("aria-hidden", "true");
      tile.append(go);
      //: A tile with nothing in it is quieter than one with something, so
      //: the eye lands on what needs doing (and on overdue first).
      if (fact.count === 0) tile.classList.add("is-calm");
      if (fact.overdue) tile.classList.add("is-overdue");
      return tile;
    })
  );
}

{
  //: The hero's one action at Focused, where Quick access (whose first tile
  //: is the same New note) is folded away.
  const add = $("dash-hero-new");
  if (add) add.addEventListener("click", () => startNewNote());
}

// The greeting can address you by name, but the setting for it is one field
// among a dozen in Preferences, so for most people it is simply never found,
// and the greeting looks like it just doesn't do that (user-reported). One
// quiet offer beside the greeting, only while no name is set, and it stops
// asking the moment you either set one or dismiss it.
function renderNameNudge(greetingEl) {
  const existing = document.getElementById("dash-name-nudge");
  if (existing) existing.remove();
  const name = ((prefsCache && prefsCache.display_name) || "").trim();
  //: Not while the Get started card is, or is about to be, up: it carries the same
  //: offer and removes this one when it lands, which moved the page 32px.
  if (name || prefs.get("nameNudgeDismissed", null) === "1") return;
  if (!prefs.get("getStartedHidden", null) && !prefs.get("firstStepsHidden", null)) return;

  const wrap = document.createElement("span");
  wrap.id = "dash-name-nudge";
  wrap.className = "name-nudge";
  const add = document.createElement("button");
  add.type = "button";
  add.className = "ghost small";
  setLabel(add, "ph:hand-waving Add your name");
  add.title = "Let the greeting call you by name";
  add.addEventListener("click", async () => {
    await openSettingsModal("preferences");
    const field = $("pref-display-name");
    field.focus();
    field.select();
  });
  const dismiss = document.createElement("button");
  dismiss.type = "button";
  dismiss.className = "ghost small icon-only";
  setLabel(dismiss, "ph:x");
  dismiss.title = "Don't ask again";
  dismiss.setAttribute("aria-label", "Dismiss the name suggestion");
  dismiss.addEventListener("click", () => {
    prefs.set("nameNudgeDismissed", "1");
    wrap.remove();
  });
  wrap.append(add, dismiss);
  greetingEl.after(wrap);
}
// --- masonry packing for the dashboard ---------------------------------------
// CSS grid can't size rows to content per-column, so each card is given a row
// span matching its measured height. Short widgets then stack vertically
// inside a row instead of being stretched to match the tallest one.

//: **One job on the shared observer** (`observeSize`, prefs.js; the owner's log: `dashboard.js ResizeObserverCallback
//: 107ms (forced layout 106ms)`): its own observer reported after the other jobs had written and paid for them; as a
//: job its reads (`sizeDashWidgets.read`, the outline's `follow.read`) run before any write.
const dashSizeJob = { follow: null, above: [], cards: [] };

//: **Three passes, not one per card** (INBOX 400). Written per card, the
//: loop set a card's span, read its height and set it again, so every card
//: after the first read a layout the previous card had just dirtied: one
//: forced layout of the whole page per widget. Profiled on a switch to the
//: dashboard (`f2-prof.js`), that was 14.7ms of a 22ms switch. Every card's
//: height depends on its own content and the column width alone, never on
//: another card's span, so all of them can be released first, measured
//: together against one layout, and set together.
//: **A 1px row unit and no row gap** (unslop 1103, 3). The unit was 8px with a
//: 16px row gap, so a span could only grow in 24px steps and stacked cards sat
//: 18 to 36px apart where side-by-side ones sit 16 (33, 18.2, 28.1, 33.2 ...
//: measured). The gap between stacked cards is now the card gap, added to the
//: height before it is rounded up to a whole pixel: 16 to 17px, always.
function sizeDashWidgetSpan(height, rowUnit, rowGap, cardGap) {
  return `span ${Math.max(1, Math.ceil((height + cardGap + rowGap) / (rowUnit + rowGap)))}`;
}

//: **Sizing is a read and a write** (`sizeDashWidgets.read`, then this with its plan, in the job's write phase; bare, it reads at once).
function sizeDashWidgets(plan = sizeDashWidgets.read()) {
  if (!plan) return;
  const { grid, cards, heights, rowUnit, rowGap, cardGap, cols } = plan;
  //: A card keeps its column (owner 2026-12-07): `row dense` re-packed every card on any height change.
  const spans = cards.map((card) => Math.min(cols, card.classList.contains("wide") ? 2 : 1));
  //: Columns come from the saved layout alone (L-general-445); heights only stack cards inside their column. A card
  //: keeps the column it was dragged or moved to (`columns`, owner 2026-12-13); one that does not fit (fewer
  //: columns, a phone) and one never moved take the least loaded column in saved order.
  const pins = sizeDashWidgets.pins || {};
  const pinOf = (i) => {
    const col = pins[cards[i].dataset.widget];
    return Number.isInteger(col) && col >= 0 && col + spans[i] <= cols ? col : -1;
  };
  const shape = `${cols}|${cards.map((card, i) => `${card.dataset.widget}:${spans[i]}:${pinOf(i)}`).join(",")}`;
  const placed = sizeDashWidgets.placed;
  let columnOf = placed.get(shape) || new Map();
  placed.delete(shape);
  if (!columnOf.size) {
    const load = new Array(cols).fill(0);
    cards.forEach((card, i) => {
      const loadAt = (c) => Math.max(...load.slice(c, c + spans[i]));
      let col = pinOf(i);
      if (col < 0) for (let c = (col = 0) + 1; c + spans[i] <= cols; c++) if (loadAt(c) < loadAt(col)) col = c;
      columnOf.set(card.dataset.widget, col);
      load.fill(loadAt(col) + 1, col, col + spans[i]);
    });
  }
  placed.set(shape, columnOf);
  if (placed.size > 8) placed.delete(placed.keys().next().value);
  const tops = new Array(cols).fill(0);
  cards.forEach((card, i) => {
    if (!heights[i]) return; // not drawn (0px): no place
    const span = spans[i];
    const col = columnOf.get(card.dataset.widget);
    const top = Math.max(...tops.slice(col, col + span));
    card.style.gridColumn = `${col + 1} / span ${span}`;
    card.style.gridRowStart = String(top + 1);
    card.style.gridRowEnd = sizeDashWidgetSpan(heights[i], rowUnit, rowGap, cardGap);
    const rows = Number(card.style.gridRowEnd.slice(5)); // the style we just wrote: no layout read
    tops.fill(top + rows, col, col + span);
  });
  grid.classList.add("spans-ready");
}

sizeDashWidgets.heights = new WeakMap();
sizeDashWidgets.placed = new Map();
sizeDashWidgets.pins = {}; // the layout's `columns`, a copy a drag can change

//: The reads of a sizing: every card's height and the grid's metrics, nothing written. Null while there is nothing to place.
sizeDashWidgets.read = function sizeDashWidgetsRead() {
  const grid = $("dash-grid");
  //: Never while hidden (dashcls-1031: a hidden grid measured every card 0px, layout shift 0.34); the
  //: class test avoids the visibility API's whole-page style flush (129 ms at 4x, W25 D7, INBOX 1741).
  if (!grid || grid.closest(".hidden")) return null;
  const cards = sizeDashWidgets.letGo(grid, [...grid.querySelectorAll(".dash-widget")]);
  //: One layout a call, reads before writes (INBOX 1591, 85ms forced layout); `align-items: start` makes a
  //: card its content height at any span. Observer-reported heights are used as is (L-world-class-620:
  //: the rect read cost 49 to 307 ms at 4x on 500 notes); only unreported cards are read.
  const known = sizeDashWidgets.heights;
  const heights = cards.map((card) => known.get(card) ?? card.getBoundingClientRect().height);
  if (!heights.some(Boolean)) return null;
  const styles = getComputedStyle(grid);
  const rowUnit = Number.parseFloat(styles.getPropertyValue("grid-auto-rows")) || 1;
  const rowGap = Number.parseFloat(styles.rowGap) || 0;
  const cardGap = Number.parseFloat(styles.columnGap) || 16;
  const cols = Math.max(1, styles.gridTemplateColumns.split(" ").filter(Boolean).length);
  return { grid, cards, heights, rowUnit, rowGap, cardGap, cols };
};

// Widget bodies fill in asynchronously, so re-measure whenever one changes
// size rather than only once at render time.
function watchDashWidgets() {
  const grid = $("dash-grid");
  for (const card of dashSizeJob.cards) observeSize.stop(card, dashSizeJob);
  dashSizeJob.cards = [];
  if (!grid || typeof ResizeObserver === "undefined") {
    sizeDashWidgets();
    return;
  }
  //: The sizes arrive with the entries, after the frame's layout, so sizing reads nothing back (L-world-class-620).
  dashSizeJob.read = (entries) => {
    for (const entry of entries || []) {
      if (entry.target.classList.contains("dash-widget")) sizeDashWidgets.heights.set(entry.target, entry.borderBoxSize?.[0]?.blockSize ?? entry.contentRect.height);
    }
    //: Not behind the veil (INBOX 1741): the grid is hidden while its cards fill and `renderDashboard`'s settle
    //: sizes it once as it lifts; a pass per fill was 5 or 6 forced layouts at boot.
    return { follow: dashSizeJob.follow?.read(), plan: sizeDashWidgets.held(entries, grid) || grid.classList.contains("dash-filling") ? null : sizeDashWidgets.read() };
  };
  dashSizeJob.write = ({ follow, plan }) => {
    dashSizeJob.follow?.write(follow);
    sizeDashWidgets(plan);
  };
  //: Observing fires once for every card, so the first sizing is the observer's, a frame on,
  //: with the widgets drawn rather than empty: sizing here as well was a whole-page layout
  //: (46 + 25ms at 4x) inside the response that delivered the notes.
  for (const card of [...grid.querySelectorAll(".dash-widget"), grid]) {
    dashSizeJob.cards.push(card);
    observeSize(card, dashSizeJob);
  }
}

// --- the dashboard's menu: everything one press away (INBOX 436) -------------
//
// Six bands (462px at 1440, `scratchpad/ui-sweeps/dash436.js`) stood above the first widget; the search and
// Start something stay, Jump to, Run a skill and the layout bar are the menu's groups (`dashMoreItems`), and
// the stat tiles' figures moved to the hero line, the status bar and three widgets.
//
// Anything targeting the Notes tab must name its sub-tab: the tab remembers the last of capture, ask and
// browse (an audit found New note failing from two of the three).
//
//: **"Ask" goes where a question can be answered today** (INBOX 266 part 1). With no model the Chat
//: composer is disabled (`data-needs-model`), and "Ask AI" landed on a greyed box with no caret
//: (`scratchpad/ui-sweeps/clicks.js`). So the door picks Chat when a model is up and Notes, Ask (keyword
//: search, no model) when not, and focuses after `switchTab` has awaited the tab's module.
async function openAskFromDashboard() {
  const offline = aiIsOff();
  await switchTab(offline ? "notes" : "chat");
  if (offline) {
    showNotesSection("ask");
    $("question")?.focus();
  } else {
    $("chat-input")?.focus();
  }
}

//: **Quick access's default five** (they were the "Start something" tiles):
//: what you can begin from here, each a verb with a line saying what happens.
//: The first of them carries the highlight (`quickTintKey`). The `id`s are what the stored list
//: (`dashboard_quick_access`) holds; the person's own choices are added from
//: the command palette's catalogue (`quickCatalogue`), never typed in here.
const QUICK_ACCESS_MAX = 8;
const QUICK_START = [
  {
    id: "new-note",
    icon: "ph:pencil-simple",
    label: "New note",
    hint: "Atlas files it for you",
    run: () => startNewNote(),
  },
  {
    id: "ask-ai",
    icon: "ph:chat-circle",
    label: "Ask your notes",
    hint: "Answered from your notes",
    run: () => openAskFromDashboard(),
  },
  { id: "sketch", icon: "ph:palette", label: "Sketch", hint: "Draw, then keep it as a note", run: () => openSketch() },
  {
    id: "remind-me",
    icon: "ph:alarm",
    label: "Remind me",
    hint: "Say when, in plain words",
    //: Awaited: `switchTab` finishes drawing the tab first, and a same-turn
    //: `focus()` landed on a page not yet shown (the caret stayed on the body).
    run: async () => {
      await switchTab("reminders");
      $("reminder-magic").focus();
    },
  },
  //: **A meeting, not a recorder** (INBOX 644: "tucked away"). This tile
  //: opened the recorder, a dialog whose one control is Record, so the
  //: everyday case, notes typed in a meeting, was five clicks through a
  //: template. It starts a meeting note now; recording is inside it. The id
  //: stays, so a saved Quick access keeps its tile.
  {
    id: "meeting-notes",
    icon: "ph:users-three",
    label: "New meeting",
    hint: "Agenda, notes, action items",
    run: () => openNewMeeting(),
  },
];

//: What the tab bar cannot do: open the features browser and the command
//: palette (findable only by already knowing Ctrl+K; a row is how you learn
//: a shortcut). Every tab is one click away in the tab bar.
const QUICK_GO = [
  { icon: "ph:toolbox", label: "Tools & features", hint: "Everything the app can do, searchable", run: () => openFeatures() },
  { icon: "ph:command", label: "Commands", hint: "The command palette (Ctrl+K)", run: () => openPalette() },
];

//: How many recently-run skills get a row in the menu. Two: a skill you ran
//: once last month is not quick access to anything.
const QUICK_SKILL_SLOTS = 2;

//: Skills that have actually been run, most recent first. Written by
//: `startSkill`, so it covers both the dropdown and a run the agent started
//: itself (§33): if the model keeps reaching for a skill, that is evidence it
//: belongs on the dashboard too.
const RECENT_SKILLS_KEY = "recentSkills";

//: When each of them was last run, name to ISO timestamp. A second key rather
//: than a richer `recentSkills`, and that is deliberate: the list is written
//: by three call sites and read by two, and a profile that has run a skill
//: already has an array of plain strings on disk. Changing that shape in
//: place means a migration, and the last time this list changed shape without
//: one it left a `null` in every affected profile that broke the whole
//: dashboard on load (see `noteSkillRun`). A separate map has no old shape to
//: be wrong about: a name that is missing from it simply has no time to show.
const SKILL_RUN_TIMES_KEY = "recentSkillTimes";

function skillRunTimes() {
  try {
    const stored = prefs.json(SKILL_RUN_TIMES_KEY, {});
    return stored && typeof stored === "object" && !Array.isArray(stored) ? stored : {};
  } catch {
    return {};
  }
}

function noteSkillRun(name) {
  // **Refuse a nameless run rather than storing it.** This guard exists
  // because the absence of it cost the whole dashboard, and the failure is
  // worth recording in full because nothing about it is visible at this line.
  //
  // §88.0 fixed a call site that read `startSkill(skill.name)` where an object
  // was expected. While that bug was live, `skill` was a *string*, so
  // `skill.name` was `undefined`, and this function was called with it. That
  // alone would have been harmless, but `JSON.stringify` converts `undefined`
  // inside an array to **`null`**, so what landed in localStorage was a real
  // `null` element, not a missing one. Fixing the call site stopped new poison
  // and did nothing about the `null` already written, which persists across
  // every reload, forever, in any profile that ran a skill during that window.
  //
  // The damage then surfaced nowhere near here: `recentSkillLinks` below
  // reads that array on every dashboard render, and `withoutLeadingEmoji`
  // calls `.replace()` on the `null`. That throw propagated out of
  // the quick links -> `renderDashboard` -> `refreshActiveTab`, i.e. it
  // escaped *before* `grid.replaceChildren()` and the widget loop had run, so
  // the reported symptoms were "the dashboard widgets are completely broken"
  // and a toast reading "Couldn't load this tab: Cannot read properties of
  // null (reading 'replace')", two reports, one cause, neither of them
  // pointing at the skills feature that actually caused it.
  //
  // The shape CLAUDE.md names: a value that is invalid where it is *used*,
  // not where it is *set*, does its damage nowhere near the code at fault.
  if (typeof name !== "string" || !name) return;
  let recent = [];
  try {
    recent = prefs.json(RECENT_SKILLS_KEY, []);
  } catch {
    recent = [];
  }
  recent = [name, ...recent.filter((n) => n !== name)].slice(0, 8);
  prefs.set(RECENT_SKILLS_KEY, JSON.stringify(recent));
  // The time goes in beside it, pruned to the names still on the list so the
  // map cannot grow forever in a profile that tries a lot of skills.
  const times = skillRunTimes();
  times[name] = new Date().toISOString();
  for (const key of Object.keys(times)) {
    if (!recent.includes(key)) delete times[key];
  }
  prefs.set(SKILL_RUN_TIMES_KEY, JSON.stringify(times));
}

//: A skill's name usually starts with its own emoji, "stethoscope Notebook health
//: check", "tag Clean up my tags", and the quick-link then put Skill in front of
//: it, so those two chips wore two icons each while every other chip in the
//: row wore one. Reported as clutter, and it was: measured at 224px and 216px
//: against 107–169px for the fixed chips, i.e. the two least important buttons
//: in the row were the two widest.
//:
//: The Skill is the one that stays, because it carries what the row does not
//: otherwise say: this chip *runs* something rather than opening a page. The
//: skill's own emoji is still on it everywhere skills are listed.
const LEADING_EMOJI = /^(\p{Extended_Pictographic}(?:️|‍\p{Extended_Pictographic})*)\s*/u;

function withoutLeadingEmoji(name) {
  // `String(...)` rather than a bare `.replace`: this is the line that threw
  // for every profile carrying the poisoned `recentSkills` entry described in
  // `noteSkillRun`, and it took the whole dashboard down with it. The write
  // guard and the read filter below both prevent that now, so this coercion is
  // the third of three, but it is the cheapest, and it is the one standing
  // between any future bad value and another blank dashboard.
  const text = String(name ?? "");
  const stripped = text.replace(LEADING_EMOJI, "");
  // A skill named with nothing but an emoji would otherwise become a blank
  // chip; keeping the original is the lesser of the two.
  return stripped.trim() || text;
}

function recentSkillLinks() {
  let recent = [];
  try {
    recent = prefs.json(RECENT_SKILLS_KEY, []);
  } catch {
    return [];
  }
  if (!Array.isArray(recent)) return [];
  // **This filter is the repair, not just a guard.** The write side is fixed,
  // but a profile that ran a skill while the §88.0 bug was live already has a
  // `null` on disk and would keep crashing its own dashboard on every load
  // forever: a fix that only prevents new bad data would leave exactly the
  // people who hit the bug still broken. Rewriting the cleaned list back means
  // one load repairs the profile permanently.
  const clean = recent.filter((n) => typeof n === "string" && n);
  if (clean.length !== recent.length) {
    prefs.set(RECENT_SKILLS_KEY, JSON.stringify(clean));
  }
  const times = skillRunTimes();
  return clean.slice(0, QUICK_SKILL_SLOTS).map((name) => ({
    icon: "ph:lightning",
    label: withoutLeadingEmoji(name),
    // **What the row was missing**, INBOX 60: a skill pill said only its own
    // name, so the row could not answer "did I already run this today?",
    // which is the question you ask before spending a model call. The other
    // two groups carry a hint each and this one carried none.
    hint: times[name] ? `Last run ${relativeTime(times[name])}` : "Not run yet on this device",
    // The full name, unaltered, is what the button remembers itself by: the
    // use counter and `runSkill` both key off it, and stripping the emoji from
    // either would silently start a second tally or fail to find the skill.
    skillName: name,
    skill: true,
    run: () => {
      const known = allSkills().find((s) => s.name === name);
      // A skill can be deleted between runs. Sending the user to the picker is
      // more use than a button that fails.
      if (known) runSkill(known);
      else switchTab("chat");
    },
  }));
}

//: **How much of the dashboard is chrome, as the reader's choice.**
//:
//: INBOX 270, the owner: *"is there a way to declutter the dashboard a bit or
//: spread things out a bit?? idk it looks good but a lot is happening on it.
//: maybe something like the feed layout options with msn on microsoft bing??"*
//:
//: Measured from their screenshot at 1440 wide: five Start something tiles,
//: four Jump to pills, three skill chips, four stat tiles and a sparkline, and
//: then the "Your dashboard" heading. Six bands of chrome above the first
//: widget, which is the thing the page is named after.
//:
//: Three densities rather than a slider, the shape MSN's Feed layout uses and
//: the shape a person can hold in their head: Full is what shipped, Compact
//: folds the same things smaller, Focused shows the search and the widgets and
//: puts the rest one press away. **Nothing is deleted by any of them**: a
//: layout choice that removes a feature is a feature somebody cannot find
//: again, and this app has been told before what that costs.
//:
//: Per device, in `localStorage`, beside the layout itself rather than in
//: preferences: which density suits this screen is a fact about this screen.
const DASH_DENSITIES = ["full", "compact", "focused"];
const DASH_DENSITY_KEY = "dash-density";

function dashDensity() {
  const saved = prefs.get(DASH_DENSITY_KEY, null);
  return DASH_DENSITIES.includes(saved) ? saved : "full";
}

//: Whether the level was picked, as opposed to being the default.
function dashDensityChosen() {
  return DASH_DENSITIES.includes(prefs.get(DASH_DENSITY_KEY, null));
}

//: **The emblem is the hero's art, and art is what a density step spends**
//: (INBOX 279). The first cut of the three levels hid the mark outright at the
//: first step down and then kept a display-sized clock beside a greeting it had
//: cut to `--text-lg`, which is how the hero came to "lose a lot" at Compact
//: while Focused kept a bigger banner than Compact had.
//:
//: A size rather than a CSS rule because the mark is a p5 sketch drawn into a
//: canvas of that many pixels: scaling the holder would either leave a 46px box
//: around a 30px drawing or resample the canvas. 0 means the level does not
//: carry it at all, and the CSS hides the holder to match.
const DASH_EMBLEM_SIZE = { full: 46, compact: 30, focused: 0 };

//: **The dashboard has drawn its banner at least once.** Set by the render,
//: read by the density switch, because the switch used to ask whether a canvas
//: was already in the holder instead, and that question answers "no" for the
//: one case it exists to serve: Focused empties the holder, so switching back
//: to Full or Compact found no canvas, skipped the repaint, and the mark was
//: gone for good (the owner, 2026-09-21: "the animated logo is gone from the
//: dashboard, it should be in both the full and compact dashboard view and
//: shouldnt dissappear permanently").
let dashEmblemDrawn = false;

//: The dashboard's mark, when Appearance swaps the logo for a face: yours,
//: or the persona the greeting speaks as (the chat's own when it matches
//: Chat). Null keeps the logo. Here, not in avatars.js: the dashboard asks at
//: boot, before that file is in.
function dashboardMarkSeed() {
  const choice = appearancePref("dash-mark", "logo");
  if (choice === "me") return userMarkSeed();
  //: Atlas by name, whoever the greeting speaks as (the owner: "the
  //: dashboard mark should have atlas as an option as well"). "Greeting
  //: persona" only shows Atlas while Atlas is that persona.
  if (choice === "atlas") return "Atlas";
  if (choice === "persona") {
    return prefsCache?.dashboard_persona || document.getElementById("persona-select")?.value || personaDisplayName(prefsCache?.active_persona) || "Atlas";
  }
  return null;
}

function paintDashFace(holder, face, size) {
  //: The logo's sketch stops first: a p5 loop on a canvas no longer in the page still draws every frame.
  const sketch = typeof emblemInstances !== "undefined" ? emblemInstances.get(holder) : null;
  if (sketch) {
    sketch.remove();
    emblemInstances.delete(holder);
    emblemObservers?.get(holder)?.disconnect();
    emblemObservers?.delete(holder);
  }
  holder.replaceChildren(nameMarkLive(face, size));
}

function paintDashEmblem() {
  const holder = $("dash-hero-emblem");
  if (!holder) return;
  dashEmblemDrawn = true; paintDashEmblem.drawnFor = paintDashEmblem.key(); //: `applyDashDensity` redraws only when this moved (L-general-564)
  const size = DASH_EMBLEM_SIZE[dashDensity()] ?? DASH_EMBLEM_SIZE.full;
  //: A sketch drawn into a hidden holder measures zero (the holder is
  //: `display: none` at Focused), so the level that does not carry the mark
  //: does not draw one either; switching back re-enters through
  //: `applyDashDensity` below.
  if (!size) {
    holder.replaceChildren();
    return;
  }
  //: A face instead of the logo when Appearance asks (avatars.js, which may
  //: not be in yet: the face is drawn when it is).
  const face = dashboardMarkSeed();
  if (face) {
    afterCharacters(() => paintDashFace(holder, face, size));
    return;
  }
  holder.querySelector(".nm-live")?.remove();
  renderEmblem(holder, size, { animate: true });
}
paintDashEmblem.key = () => `${DASH_EMBLEM_SIZE[dashDensity()] ?? DASH_EMBLEM_SIZE.full}|${dashboardMarkSeed() || ""}`;

//: **The mark chooses itself where it is** (the owner: "I want to be able to
//: right click the dashboard widget and be able to change it between atlas,
//: my own avatar, the dashbaord persona avatar, or the animated app logo").
//: The same four choices as Appearance, Dashboard mark, and the same write:
//: the stored choice, the select kept in step, the mark redrawn. The menu is
//: the recipe's (`openMenuAtPoint`, markdown.js), with a hold as its twin on
//: touch (`wireLongPress`), like every right-click menu in the app.
const DASH_MARK_CHOICES = [
  ["logo", "The app's logo"],
  ["atlas", "Atlas"],
  ["me", "Your face"],
  ["persona", "The greeting's persona"],
];

function dashMarkMenu(x, y) {
  const now = appearancePref("dash-mark", "logo");
  const items = DASH_MARK_CHOICES.map(([value, label]) => ({
    label: `${now === value ? "ph:check" : "ph:dot-outline"} ${label}`,
    title: `Show ${label.toLowerCase()} here`,
    run: () => {
      try {
        prefs.set("dash-mark", value);
      } catch {
        // This session only.
      }
      const select = document.getElementById("dash-mark");
      if (select) select.value = value;
      paintDashEmblem();
    },
  }));
  openMenuAtPoint(items, "Dashboard mark", x, y);
}

{
  const holder = document.getElementById("dash-hero-emblem");
  if (holder) {
    //: A gesture with no visible control names itself (Settings, Appearance has the same choice).
    holder.title = "Right-click or hold to change this mark";
    holder.addEventListener("contextmenu", (event) => {
      event.preventDefault();
      dashMarkMenu(event.clientX, event.clientY);
    });
    wireLongPress(holder, (event, point) => dashMarkMenu(point.x, point.y));
  }
}

function applyDashDensity(value, { persist = true } = {}) {
  const density = DASH_DENSITIES.includes(value) ? value : "full";
  //: Stored only when chosen: the wiring's own first call used to write
  //: "full" for every install, which made the default look like a choice.
  if (persist) prefs.set(DASH_DENSITY_KEY, density);
  const page = document.getElementById("tab-dashboard");
  //: A data attribute on the page, and every rule keyed off it in CSS. The
  //: alternative, adding and removing classes on six elements from here, is
  //: how one of them ends up in the wrong state after a render that rebuilt
  //: it: the attribute survives, a class on a replaced node does not.
  //:
  //: **Full at the app's Compact density is the compact dashboard**
  //: (WORLD_CLASS_PLAN 22.1 item 2). The app's density is the instruction
  //: "less air everywhere", and on a window 700px tall or less it is Compact
  //: by default (`effectiveDensity`, settings.js): measured at 1093x614 the
  //: first widget started 32px under the fold with the hero, the Start
  //: something tiles and the stats at full size. Focused stays Focused.
  //: **Unless Full was picked and Compact is only the window's height**
  //: (INBOX 904 B12 and B64: "why does the quick access look so small on the
  //: full view", "sometimes loses its full form"). The View menu ticked Full
  //: while a window under 700px made the tiles 34px tall with no hint line.
  //: A choice always wins over Auto: an app density chosen in Appearance still
  //: folds Full, a short window alone no longer does once Full is chosen.
  const appCompact = document.documentElement.dataset.density === "compact";
  const appChosen = Boolean(prefs.get("density", null));
  if (page) page.dataset.density = density === "full" && appCompact && (appChosen || !dashDensityChosen()) ? "compact" : density;
  //: The mark is the one part of the banner CSS cannot resize (see
  //: `DASH_EMBLEM_SIZE`), so the level change redraws it, but only once the
  //: dashboard has drawn one: this function also runs at wiring time, before
  //: the first render, and drawing there would race the render's own call.
  if (page && dashEmblemDrawn && paintDashEmblem.drawnFor !== paintDashEmblem.key()) paintDashEmblem();
}

//: Once: the level is applied to the page before the first render reads it.
//: The choice itself is a row of the menu (`dashMoreItems`), which applies it
//: and rebuilds the menu so its tick moves.
function wireDashDensity() {
  if (wireDashDensity.done) return;
  wireDashDensity.done = true;
  applyDashDensity(dashDensity(), { persist: false });
}

//: **A tile's highlight** (INBOX 589, the owner: "only the new note link
//: widget is a different colour. should the one in the first position be
//: highlighted by default with the option to highlight the others other
//: colours too??"). The key a tile is painted with: a choice the person made
//: (`dashboard_quick_tints`, tile id to "accent", "none" or a
//: `CATEGORY_PALETTE` key; set from the tile's menu while arranging) wins;
//: without one, the first tile is the accent and the rest are plain. By
//: position, not by name: whatever is put first is where the eye starts, so
//: New note moved to third is no longer the row's suggestion. "" is plain.
function quickTintKey(id, index, tints) {
  const chosen = tints && typeof tints === "object" ? tints[id] : undefined;
  if (chosen === "none") return "";
  if (chosen === "accent" || Object.hasOwn(CATEGORY_PALETTE, chosen ?? "")) return chosen;
  return index === 0 ? "accent" : "";
}

//: A tint key as the colour CSS mixes from, and the colour its icon takes:
//: the accent's icon is `--accent-text` (the accent itself is a fill colour
//: and can sit under 3:1 on the card), a palette hue is its own icon, since
//: each of the twelve clears 3:1 as a mark on both themes' grounds.
function quickTintColours(key) {
  if (key === "accent") return ["var(--accent)", "var(--accent-text)"];
  const hex = CATEGORY_PALETTE[key];
  return [hex, hex];
}

function quickLinkButton(link, tint = "") {
  const button = document.createElement("button");
  button.className = "quick-link quick-action";
  if (tint) {
    const [fill, ink] = quickTintColours(tint);
    button.classList.add("quick-link-tinted");
    button.dataset.tint = tint;
    button.style.setProperty("--quick-tint", fill);
    button.style.setProperty("--quick-tint-ink", ink);
  }
  button.type = "button";
  // The label truncates in a narrow tile, so hovering finishes the sentence.
  button.title = link.hint || link.label;
  const icon = document.createElement("span");
  icon.className = "quick-link-icon";
  setLabel(icon, link.icon);
  icon.setAttribute("aria-hidden", "true");
  const text = document.createElement("span");
  text.className = "quick-link-text";
  const label = document.createElement("span");
  label.className = "quick-link-label";
  setLabel(label, link.label);
  const hint = document.createElement("span");
  hint.className = "quick-link-hint";
  setLabel(hint, link.hint);
  text.append(label, hint);
  button.append(icon, text);
  //: A tile whose code is fetched on the first press (the Diagram builder: the Library bundle and its own files, seconds on
  //: a slow machine) shows the working ring and takes no second press until it has opened (the owner, 2026-11-09).
  button.addEventListener("click", () => {
    const pending = link.run();
    if (typeof pending?.then !== "function") return;
    const ring = setTimeout(() => setBusy(button, true), 150);
    pending.then(null, () => {}).then(() => (clearTimeout(ring), setBusy(button, false)));
  });
  return button;
}

async function saveQuickAccess(ids) {
  const before = Array.isArray(prefsCache?.dashboard_quick_access) ? prefsCache.dashboard_quick_access : [];
  const was = prefsCache;
  prefsCache = await apiJson("/preferences", { method: "PUT", noHistory: true, body: JSON.stringify({ dashboard_quick_access: ids }) }).catch(() => prefsCache);
  if (prefsCache !== was && JSON.stringify(before) !== JSON.stringify(ids)) {
    pushRequestUndo("Quick access", "/preferences", "PUT", { dashboard_quick_access: before }, { dashboard_quick_access: ids }, async () => {
      prefsCache = await apiJson("/preferences").catch(() => prefsCache);
      renderQuickLinks();
    });
  }
}

function quickTints() {
  const tints = prefsCache?.dashboard_quick_tints;
  return tints && typeof tints === "object" ? tints : {};
}

async function saveQuickTints(tints) {
  const before = quickTints();
  const was = prefsCache;
  prefsCache = await apiJson("/preferences", { method: "PUT", noHistory: true, body: JSON.stringify({ dashboard_quick_tints: tints }) }).catch(() => prefsCache);
  if (prefsCache !== was && JSON.stringify(before) !== JSON.stringify(tints)) {
    pushRequestUndo("Quick access colours", "/preferences", "PUT", { dashboard_quick_tints: before }, { dashboard_quick_tints: tints }, async () => {
      prefsCache = await apiJson("/preferences").catch(() => prefsCache);
      renderQuickLinks();
    });
  }
}

//: True while the row is being arranged: the editing view and its picker are
//: quick-access.js (lazy: only a person who customises pays for it).
let quickEditing = false;

//: **The note you were last in**, the menu's Continue row (INBOX 60). Most
//: recently *touched*, where touching is opening or editing, and not created.
//: Reported: "the opens a note you opened or edited most recently button
//: doesnt update and just shows my latest note". It ranked on `updated_at`
//: alone, which only moves when the text changes, so reading an old note left
//: it pointing at whatever was newest. `last_opened_at` is stamped by
//: `GET /entries/{id}` beside the access count (routes_entries), and the row
//: takes whichever of the three is latest: null for every note nobody has
//: opened since the column existed, which is why this is a max and not a
//: preference.
function dashContinueNote(entries) {
  if (!Array.isArray(entries)) return null;
  const touched = (entry) => {
    const times = [entry.last_opened_at, entry.updated_at, entry.created_at]
      .map((value) => (value ? new Date(value).getTime() : 0))
      .filter((value) => Number.isFinite(value));
    return Math.max(0, ...times);
  };
  //: One pass for the latest, not a sort (L-world-class-354): the comparator parsed six dates per compare, 86ms
  //: at 4x CPU at dashboard boot on 5,000 notes (CPU profile). The first of equal times wins, as the stable sort did.
  let best = null;
  let bestTime = -1;
  for (const entry of entries) {
    if (!entry || entry.is_draft) continue;
    const time = touched(entry);
    if (time > bestTime) (best = entry), (bestTime = time);
  }
  return best;
}

const DASH_VIEW_LABELS = { full: "Full", compact: "Compact", focused: "Focused" };

//: **What the first screen used to spell out in bands, one press away.** Three
//: groups, drawn as hairlines (`kebabMenu`'s `group`): go back to the last
//: note, run a skill, find a feature. Fixed order, no use counter: a menu
//: whose rows move is a menu you re-read. Arranging the page is Customise.
function dashMoreItems(entries) {
  const row = (link, group) => ({ label: `${link.icon} ${link.label}`, title: link.hint || link.label, group, run: link.run });
  const items = [];
  const last = dashContinueNote(entries);
  if (last) {
    // Cut at a word with an ellipsis: a bare slice ended on "responds to the
    // blu", which reads as a typo rather than as more text.
    const preview = clipText(notePreviewText(last.content || "").replace(/\s+/g, " ").trim(), 30) || "your last note";
    items.push({
      label: `ph:arrow-u-up-left Continue: ${preview}`,
      title: "Open your latest note", description: "Opens the note you opened or edited most recently",
      group: "resume",
      run: () => flashEntry(last.id),
    });
  }
  const drafts = (entries || []).filter((entry) => entry && entry.is_draft && !entry.is_deleted);
  if (drafts.length) {
    items.push({
      label: `ph:pencil-simple-line Drafts: ${drafts.length} waiting`,
      title: "Notes saved as drafts", description: "Notes you saved as drafts, newest first, to finish later",
      group: "resume",
      run: () => openDrafts(),
    });
  }
  for (const link of recentSkillLinks()) {
    // The full name is in the title; the row says when it last ran, which is
    // the question asked before spending a model call (INBOX 60).
    items.push({ ...row(link, "skills"), title: `Run \u201c${link.skillName}\u201d in the chat. ${link.hint}` });
  }
  items.push({ label: "ph:lightning All skills\u2026", title: "Every skill, in the chat's skill picker", group: "skills", run: () => switchTab("chat") });
  for (const link of QUICK_GO) items.push(row(link, "find"));
  return items;
}

//: **Arranging the page is its own control, beside the ⋯** (INBOX 488, the
//: owner: "confusing to have the widget management stuff in the meatball menu
//: button above the meatball menu button which covers the quick access"). The
//: ⋯ is for doing (Continue, skills, Tools & features, Commands); Customise is
//: for arranging this page (view, widgets, layout and the Quick access row,
//: whose own ⋯ it replaces), so one menu no longer opens over the other.
//: Below 600 the view is not offered: a phone's Full is already compact.
function dashCustomiseItems() {
  const items = [];
  if (!window.matchMedia("(max-width: 599.98px)").matches) {
    //: What the page is showing, not what is stored: with no choice made, a
    //: short window shows Compact, and the tick used to say Full.
    const current = document.getElementById("tab-dashboard")?.dataset.density || dashDensity();
    items.push({
      label: "ph:layout View",
      group: "page",
      items: DASH_DENSITIES.map((value) => ({
        label: `${current === value ? "ph:check" : "ph:dot-outline"} ${DASH_VIEW_LABELS[value]}`,
        title: `Show the dashboard ${DASH_VIEW_LABELS[value].toLowerCase()}`,
        run: () => {
          applyDashDensity(value);
          renderDashMore();
        },
      })),
    });
  }
  items.push({ label: "ph:squares-four Widgets\u2026", title: "Add, remove or widen any widget", group: "page", run: () => $("dash-widgets-open").click() });
  items.push({
    label: dashEditMode ? "ph:check Done editing" : "ph:arrows-out-cardinal Edit layout",
    title: "Move, widen and remove widgets", description: "Move, widen and remove the widgets on this page",
    group: "page",
    run: () => $("dash-edit").click(),
  });
  //: The way back from Get started's Hide or Mark all as done (INBOX 1301 D3).
  if (prefs.get("getStartedHidden", null) === "1" || prefs.get("getStartedDone", null) === "1") {
    items.push({
      label: "ph:list-checks Show first steps",
      title: "Show the first steps card", description: "The first steps card and button, as they were",
      group: "page",
      run: () => lazyScript("/js/first-run.js").then(() => getStartedShow()),
    });
  }
  items.push({ label: "ph:pencil-simple Edit quick access", title: "Edit the Quick access tiles", description: "Add, remove and reorder the Quick access tiles", group: "quick", run: () => { quickEditing = true; renderQuickLinks(); } });
  //: The colours alone, keeping the tiles (INBOX 603, the owner: "reset the
  //: highlights on the quick access back to default or at least the first
  //: one being auto highlighted"). Only when one has been chosen.
  if (Object.keys(prefsCache?.dashboard_quick_tints || {}).length) {
    items.push({
      label: "ph:palette Reset highlights",
      title: "Reset the tile highlights", description: "No colours chosen: the first tile is highlighted again",
      group: "quick",
      run: async () => { await saveQuickTints({}); renderQuickLinks(); renderDashMore(); },
    });
  }
  items.push({
    label: "ph:arrow-counter-clockwise Reset quick access",
    title: "Reset the Quick access tiles", description: "Back to New note, Ask your notes, Sketch, Remind me and New meeting, the first highlighted",
    group: "quick",
    run: async () => { await saveQuickAccess([]); await saveQuickTints({}); renderQuickLinks(); },
  });
  return items;
}

//: Built at once from what is loaded, so the row never waits on a fetch and
//: the dock never shifts, then again when a cold start's notes arrive (the
//: Continue row is the only part that needs them).
let dashMoreSerial = 0;
async function renderDashMore() {
  const host = $("dash-more");
  if (!host) return;
  const serial = ++dashMoreSerial;
  const custom = $("dash-customise");
  if (custom) {
    const menu = kebabMenu(dashCustomiseItems(), "Customise the dashboard");
    const opener = menu.querySelector("button");
    //: The word in its own span so a phone can keep only the glyph.
    setLabel(opener, "ph:sliders-horizontal");
    const word = document.createElement("span");
    opener.querySelector("i")?.classList.add("ph-lead");
    word.className = "dock-word";
    word.textContent = "Customise";
    opener.append(word);
    opener.classList.remove("icon-only");
    opener.classList.add("ghost");
    custom.replaceChildren(menu);
  }
  const build = (entries) => host.replaceChildren(kebabMenu(dashMoreItems(entries), "More actions"));
  build(entriesEverLoaded ? allEntries : []);
  if (entriesEverLoaded) return;
  const entries = await dashEntries().catch(() => []);
  if (serial === dashMoreSerial && host.isConnected) build(entries);
}

//: The rows of "Tools and features" are `featureCatalog()` in app-features.js (lazy).

let featureAiTools = null; // fetched once per session

async function openFeatures() {
  overlayReturnFocus = document.activeElement;
  $("features-overlay").classList.remove("hidden");
  $("features-search").value = "";
  await lazyScript("/js/app-features.js");
  renderFeatures("");
  $("features-search").focus();
  if (featureAiTools === null) {
    featureAiTools = await apiJson("/chat/tools").catch(() => []);
    if (!$("features-overlay").classList.contains("hidden")) {
      renderFeatures($("features-search").value);
    }
  }
}

function closeFeatures() {
  $("features-overlay").classList.add("hidden");
  overlayReturnFocus?.focus?.();
  overlayReturnFocus = null;
}

//: **The first rows, then the rest as the list is scrolled to its end** (audit
//: 1031 Z11): drawing every row (212, 647 nodes) cost 76 ms of layout at 4x CPU
//: on each open and each keystroke; forty rows cost a fifth of that. The count
//: in the heading and the search still read the whole catalogue.
const FEATURES_FIRST_ROWS = 40;

function featureRow(item) {
  const row = document.createElement("button");
  row.type = "button";
  row.className = "feature-row";
  const name = document.createElement("span");
  name.className = "feature-name";
  setLabel(name, item.name);
  const desc = document.createElement("span");
  desc.className = "feature-desc muted";
  setLabel(desc, item.desc);
  row.append(name, desc);
  row.addEventListener("click", () => {
    closeFeatures();
    item.run();
  });
  return row;
}

function featuresPaint(list, steps) {
  list.moreObserver?.disconnect();
  let at = 0;
  const sentinel = document.createElement("div");
  sentinel.setAttribute("aria-hidden", "true");
  list.appendChild(sentinel);
  const observer = new IntersectionObserver((seen) => seen.some((e) => e.isIntersecting) && draw(FEATURES_FIRST_ROWS), { root: list, rootMargin: "400px 0px" });
  list.moreObserver = observer;
  const draw = (count) => {
    const part = document.createDocumentFragment();
    for (let rows = 0; at < steps.length && rows < count; at++) {
      const { heading, item } = steps[at];
      if (item) rows += 1;
      if (item) part.appendChild(featureRow(item));
      else {
        const h3 = document.createElement("h3");
        h3.className = "features-group";
        h3.textContent = heading;
        part.appendChild(h3);
      }
    }
    list.insertBefore(part, sentinel);
    if (at >= steps.length) {
      observer.disconnect();
      sentinel.remove();
    } else {
      //: Observed again, so a list still short of the sentinel asks for more.
      observer.unobserve(sentinel);
      observer.observe(sentinel);
    }
  };
  draw(FEATURES_FIRST_ROWS);
}

function renderFeatures(query) {
  const list = $("features-list");
  list.replaceChildren();
  const q = (query || "").trim().toLowerCase();
  const groups = featureCatalog();
  groups.push(featureCommandRows(groups));
  // The AI's own tools, straight from the backend registry.
  if (featureAiTools && featureAiTools.length) {
    groups.push({
      group: "What Atlas can do for you",
      items: featureAiTools.map((tool) => ({
        name: tool.name.replace(/_/g, " "),
        desc: tool.description + (tool.destructive ? " (asks you to confirm first)" : ""),
        //: The tool's own row in Settings, ringed, not the top of the pane.
        reveal: "ai-tool",
        arg: tool.name,
      })).map(catalogueRun),
    });
  }

  let shown = 0;
  const steps = [];
  for (const group of groups) {
    const matches = group.items.filter(
      (item) =>
        !q ||
        item.name.toLowerCase().includes(q) ||
        item.desc.toLowerCase().includes(q) ||
        (item.also || "").toLowerCase().includes(q) ||
        group.group.toLowerCase().includes(q)
    );
    if (!matches.length) continue;
    shown += matches.length;

    steps.push({ heading: group.group });
    for (const item of matches) steps.push({ item });
  }
  featuresPaint(list, steps);

  $("features-count").textContent = q
    ? `${shown} match${shown === 1 ? "" : "es"}`
    : `${shown} things Tessellate can do`;
  if (!shown) {
    const none = document.createElement("p");
    none.className = "muted empty-line";
    none.textContent = "Nothing matches that: try another word.";
    list.appendChild(none);
  }
}

//: **The first steps** (first-run.js, lazy; WORLD_CLASS_PLAN 25c): your
//: name, a first note and a first answer, ticked as each is done, and the
//: sample notebook. Above the grid rather than in it, so they stay past the
//: first note; a notebook that hid them, or finished them, never loads it.
function renderFirstStepsLazy() {
  const host = $("dash-first-steps");
  if (!host || !entriesEverLoaded) return;
  //: Hide Get started (INBOX 1301 D3) puts the menu away too: nothing to load.
  if (prefs.get("getStartedHidden", null) === "1") return void host.replaceChildren();
  const skip = dashEditMode || (allEntries.length && prefs.get("firstStepsHidden", null) === "1");
  //: The Get started menu beside Customise is drawn whether or not the card is.
  dashLine.steps = lazyScript("/js/first-run.js")
    .then((ok) => ok && renderFirstSteps(host, skip))
    .then(() => dashLine.menu);
}

//: A widget that throws, or never draws, says so and offers Retry (INBOX
//: 513): a render that never settled left its body loading for good. Promise.resolve() so a
//: synchronous renderer cannot break the dashboard loop.
const WIDGET_STALL_MS = 20000;


function mountWidgetBody(widget, body) {
  const failed = (message) => {
    if (!body.isConnected) return;
    const note = document.createElement("p");
    note.className = "muted";
    note.textContent = message;
    const retry = smallButton("ph:arrow-clockwise Retry", "Load this widget again", () => {
      body.replaceChildren();
      mountWidgetBody(widget, body);
    });
    body.replaceChildren(note, retry);
  };
  //: **Skeleton rows while it loads, never the word** (INBOX 596, the owner:
  //: "some skeleton loaders are missing like on the dashboard"). An empty
  //: body read "Loading…"; now it holds DESIGN.md's list skeleton
  //: (`showSkeletons`), which goes the moment the widget draws anything of
  //: its own, so a widget that fills in steps never shows both.
  showSkeletons(body, 2);
  const waiting = new MutationObserver(() => {
    if ([...body.children].some((el) => !el.classList.contains("skeleton"))) unskeleton();
  });
  const unskeleton = () => {
    waiting.disconnect();
    clearSkeletons(body);
  };
  waiting.observe(body, { childList: true });
  let settled = false;
  //: Cleared when the widget settles: a pending timer holds this closure, and
  //: through it the body, for the whole stall time (20 s) after the person has
  //: left (perf 1031 row 22: +630 detached nodes per Dashboard visit).
  let stall = 0;
  const done = () => {
    settled = true;
    clearTimeout(stall);
    unskeleton();
  };
  //: Each widget's fill starts in its own task (L701): behind a microtask, every render queued in a loop slice ran
  //: in that slice's continuation (56 ms at 4x on 500 notes).
  const drawn = mountWidgetBody.yield()
    .then(() => widget.render(body))
    .then(done)
    .catch(() => { done(); failed("Couldn't load this widget."); });
  stall = setTimeout(() => {
    if (!settled && !body.querySelector(":scope > :not(.skeleton)")) {
      unskeleton();
      failed("This is taking longer than it should.");
    }
  }, WIDGET_STALL_MS);
  return drawn;
}

//: A task boundary: `scheduler.yield` where the browser has it (the continuation runs ahead of other queued
//: tasks), else a 0 ms timer. A property, not a global, to hold the shared-scope name count (the grid loop uses it too).
mountWidgetBody.yield = () => (globalThis.scheduler?.yield ? scheduler.yield() : new Promise((resolve) => setTimeout(resolve, 0)));

//: **Back on the dashboard, the last picture stays** (INBOX 602, the owner:
//: "every time I go off the dashboard and go back on it, it is empty for a
//: second then loads"). A visit redrew the grid from nothing and hid it
//: until its widgets settled: 10 frames with no dashboard, 491 to 998ms
//: after the switch at 4x CPU (`scratchpad/ui-sweeps/loading598.js`). When
//: the layout is the one already drawn, each widget draws again into a body
//: laid out beside the old one at its width, unseen, and takes its place
//: when it is done; until then the old one is what shows.
function refreshDashWidgets(grid) {
  const drawing = [];
  for (const card of grid.querySelectorAll(".dash-widget:not(.dash-hidden)")) {
    const widget = DASH_WIDGETS[card.dataset.widget];
    for (const pending of card.querySelectorAll(":scope > .dash-body-next")) pending.remove(); // a refresh in flight (L-general-441)
    const old = card.querySelector(":scope > .dash-body");
    if (!widget || !old) continue;
    const next = document.createElement("div");
    next.className = "dash-body dash-body-next";
    Object.assign(next.style, { position: "absolute", top: "0", insetInline: "var(--card-pad-x)", visibility: "hidden", pointerEvents: "none" });
    card.style.position = "relative";
    card.appendChild(next);
    drawing.push(
      mountWidgetBody(widget, next).then(() => {
        if (!next.isConnected || !old.isConnected) return next.remove();
        next.removeAttribute("style");
        next.classList.remove("dash-body-next");
        card.style.position = "";
        old.replaceWith(next);
      })
    );
  }
  window.dashSettled = Promise.allSettled(drawing);
}

//: What the drawn grid was drawn from: a visit with the same answer refreshes
//: in place rather than starting again.
function dashGridShape(layout) {
  return JSON.stringify([layout.order, layout.hidden, layout.wide, layout.columns, dashEditMode, entriesEverLoaded && !allEntries.length]);
}
