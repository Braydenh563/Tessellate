// timeline.js: the Timeline tab, the feed, the table view, the density
// scrubber, the kind chips and the daily page (split out of app.js, the
// fifth boot-time file after editor.js, dashboard.js and settings.js).
//
// Why now: `tests/test_static_compression.py` bounds the gzipped app.js as a
// smoke test against a runaway file, and it had been raised twice (600 KB,
// then 700 KB, then 750 KB); on 2026-09-23 it went red again at 750,706
// bytes. The test's own comment says a third raise should not be written and
// the split should be done instead (SESSION_BRIEFS Brief 33), so this is the
// split. Moved verbatim: every line below the header is the text app.js had
// between "// --- Timeline (§10B" and "// --- Notes sub-tabs", except the
// two pieces named under "stayed in app.js" at the end of this header.
//
// Loaded after app.js (see index.html's <script> ordering comment): every
// reference here into app.js globals ($, apiJson, switchTab, chip,
// smallButton, selectedIds, selectMode, parseServerTime, renderMarkdown,
// stripMarkdownPreview, showNotesSection, openLightbox, batchTag,
// batchDelete, exitSelectMode, and more) and into the lazy bundles
// (openDocument, openWhiteboardBoard, renderGraph, each behind app.js's
// LAZY_ENTRY_POINTS stand-ins) is either a runtime call inside a function body
// or an event-listener closure, or, for the handful of top-level statements
// in this file, a read of something app.js has already defined by the time
// this file runs:
//
// - the `const`/`let` initialisers (TIMELINE_KINDS and its two derived
//   tables, the page size, the feed's state, the scrubber's constants, the
//   table's columns and sort) use only literals and this file's own names;
// - the listener registrations at top level call app.js's `$` and pass
//   three app.js functions as bare references (`batchTag`, `batchDelete`,
//   `exitSelectMode` on the timeline's own batch bar), all function
//   declarations app.js has finished evaluating before this file starts.
//
// So nothing here reaches forward at parse time. The reverse direction was
// checked the way dashboard.js's and settings.js's splits checked it, by
// grepping every name this file declares against the rest of app.js and the
// other split files, and every hit is a runtime call:
//
// - `switchTab`'s "timeline" branch (`timelineScaleChoice`,
//   `syncTimelineViewSeg`, `renderTimeline`), run on a tab click;
// - `enterSelectMode`/`exitSelectMode` (`syncTimelineSelectUi`,
//   `paintTimeline`), run on a click;
// - `timelineSelectableRows` and the `timeline-batch-select-all` listener
//   (`timelineVisibleRows`, `paintTimeline`), both inside closures;
// - the shortcuts table's `todaysNote` (`openTodaysPage`), inside a closure;
// - documents.js (`dailyNoteTitle`) and library.js (`renderTimelineKinds`),
//   both lazy bundles that arrive long after this file.
//
// Unlike dashboard.js and settings.js, this split found no bare top-level
// line in app.js that had to move with the code it calls: app.js's boot path
// (`refreshActiveTab`, `initAuth`/`startApp`, `applyAppearance`) never
// touches the timeline, so there is no `typeof` guard and no relocated call.
//
// --- stayed in app.js, each for a concrete reason ---
//
// - `stripMarkdownPreview()` sat in the middle of this block, but it is
//   app.js's own helper: `plainText()` (chat-attach.js) is built on it, and
//   `plainText` is called from across the app and from the lazy bundles.
//   Moving it would have made a shared helper depend on a feature file.
//   This file calls it at runtime, like any other app.js helper.
// - The "Layout picker (§9)" `#graph-layout` listener was the last thing
//   before "// --- Notes sub-tabs" and so inside the line range, but it is
//   the graph's control, not the timeline's. Left in app.js where the graph
//   tab's other boot-resident wiring lives.
// - `timelineSelectableRows()` and its select-all listener were already
//   outside this block, beside the Notes list's own select-all (the two
//   share `toggleSelectAllRows`); left there.

// --- Timeline (§10B, TIMELINE_PLAN.md Phase 1) -------------------------------
//
// Asked for repeatedly, and with more shape each time: "I want a note timeline
// where I can see notes visually by what time they were made. Maybe I can even
// group them by events or related places etc."
//
// What this replaced, and why, because the shape that went is the shape a
// later change would otherwise reach for again (TIMELINE_PLAN.md §2, measured
// over 48 notes and six months): a **grid** of one column per bucket and one
// card per note, 8,800px wide against a 1,358px viewport with 79% of its cells
// empty, and a **line** view drawn in SVG, 14 text nodes for 48 notes, no
// titles, no keyboard stops, a hover popup as the only way to read anything.
// Both answered a question ("when were notes written") that a notebook's owner
// does not have. The question they do have is the one a journal answers: what
// was I doing then, and what came before and after it.
//
// So the timeline is a feed now: newest first, a `<section>` per bucket with a
// sticky header, a row per entry, the spine and the headers in CSS. Rows are
// real elements, which is what buys the titles, the tab stops, the text
// selection, the ellipsis and the app's own chip recipe without building any
// of them (TIMELINE_PLAN decision 3). The table view is the same rows in a
// `<table>` (Phase 2); both read from `timelineRow()` and from nothing else,
// so the two can never disagree about what a search matched.

//: **One row model** (TIMELINE_PLAN decision 2). Everything the feed, the
//: table, search, the filter and the count need, derived once per entry, with
//: the endpoint's wire names translated here and nowhere else.
//:
//: `space`, `words` and `links` are in the shape because the table's columns
//: are (decision 6) and `/timeline` does not send them yet: they read as
//: absent rather than as zero, so a column can say "not known" instead of
//: claiming a note has no links. The endpoint grows them with the table.
//: UX-02: a mentioned day (`date`, maybe `time`, no zone) as a local moment,
//: so it groups under its own day everywhere (routes_timeline.py says why).
function timelineRowMoment(entry) {
  const day = /^(\d{4})-(\d{2})-(\d{2})$/.exec(entry.date || "");
  if (day) {
    const [hour, minute] = /^\d{2}:\d{2}$/.test(entry.time || "")
      ? entry.time.split(":").map(Number)
      : [0, 0];
    return new Date(Number(day[1]), Number(day[2]) - 1, Number(day[3]), hour, minute);
  }
  return parseServerTime(entry.at) || new Date(entry.at);
}

const TIMELINE_ROW_FULL_DATE = new Intl.DateTimeFormat(undefined, { day: "numeric", month: "short", year: "numeric" });
//: The same without the year, for a date in the current one (unslop 1103, 23): the table's Date column took the width the titles needed. A property, not a global of its own.
TIMELINE_ROW_FULL_DATE.thisYear = new Intl.DateTimeFormat(undefined, { day: "numeric", month: "short" });

//: A written range as "3 Mar to 7 Mar" (decision 13): the year only when the
//: last day is not in this one. `until` is the server's "YYYY-MM-DD". A
//: property like `thisYear`, not a global of its own (the scope ratchet).
TIMELINE_ROW_FULL_DATE.span = function timelineSpanLabel(from, until) {
  const [y, m, d] = until.split("-").map(Number);
  const last = new Date(y, m - 1, d);
  const format = last.getFullYear() === new Date().getFullYear() && from.getFullYear() === last.getFullYear() ? TIMELINE_ROW_FULL_DATE.thisYear : TIMELINE_ROW_FULL_DATE;
  return `${format.format(from)} to ${format.format(last)}`;
};

//: What a row says under its title: a note's words, or what a note of a sketch or a recording alone holds.
//: A note standing on a day it names says so with the line that names it: its opening words are no reason to be there.
timelineRow.names = (entry) => {
  const line = stripMarkdownPreview(entry.names || "").replace(/\s+/g, " ").trim();
  const task = mdList.task(entry.names || "");
  return line && `${!task ? "Names this day" : task[1] === " " ? "To do by this day" : "Done, for this day"}: ${line}`;
};
timelineRow.snippet = function timelineSnippet(entry, rest, title) {
  if (entry.names) return timelineRow.names(entry);
  if (entry.holds && !noteSays(entry.preview, title)) return entry.holds;
  if (entry.kind === "note" || !entry.kind) return rest;
  const other = stripMarkdownPreview(entry.preview || "").replace(/\s+/g, " ").trim();
  return other.replace(/^#+\s*/, "") === title ? "" : other;
};

function timelineRow(entry) {
  // A board *is* an `Entry` (MINDMAP_PLAN.md §2) and `/timeline` has always
  // returned one, so without this a mind map reads as a note titled
  // "# My map". `loadMapBoardIndex()` is awaited before any row is built.
  const board = mapBoardById(entry.id);
  const flat = stripMarkdownPreview(entry.preview || "").trim();
  const cut = flat.indexOf("\n");
  const head = (cut === -1 ? flat : flat.slice(0, cut)).trim();
  const rest = cut === -1 ? "" : flat.slice(cut + 1).replace(/\s+/g, " ").trim();
  //: **The kind comes from the endpoint now** (TIMELINE_PLAN Phase 4). It used
  //: to be "board if the map index knows this id, note otherwise", which was
  //: the whole truth while the feed was Entry rows and is two of four kinds
  //: now. The map lookup stays because a board's *title* still comes from the
  //: map index rather than from its note text.
  const kind = entry.kind || (board ? "board" : "note");
  const title = entry.title || (board ? board.title : head) || "Untitled note";
  //: **A snippet says something the title does not.** For a board the preview
  //: is its note's own `# Title` line and for a reminder it is the reminder's
  //: text, so both rows repeated their title underneath it, the board's with
  //: the markdown hash still on it (measured: "R board" over "# R board").
  const snippet = timelineRow.snippet(entry, rest, title);
  return {
    id: entry.id,
    //: Identity across kinds: note 3 and document 3 are two different things,
    //: and this is what the feed keys its rows, its open row and its keyboard
    //: focus on. `id` is what a row opens.
    key: entry.key || `${kind}:${entry.id}`,
    kind,
    board,
    // The first line of a note is what a person calls it, heading or not.
    title,
    //: An event's row says where and with whom, in place of repeating its title.
    snippet: entry.event ? [entry.location, ...(entry.people || []).map((person) => person.name)].filter(Boolean).join(" · ") : snippet,
    when: timelineRowMoment(entry),
    whenIso: entry.at,
    allDay: Boolean(entry.all_day),
    writtenAt: entry.written_at,
    //: Said out loud, because the alternative is a timeline that looks like it
    //: has quietly moved someone's notes: "mentioned" means the row sits on a
    //: date the note *talks about*, and `phrase` is the words that did it.
    placedBy: entry.placed_by,
    //: The other days the note names (the row sits on the first): the calendar draws an "also on" chip there.
    alsoOn: entry.also_on || [],
    alsoNames: entry.also_names,
    //: The last day of a written range ("3 to 7 March"); the row sits on the first.
    until: entry.until || null,
    phrase: entry.phrase || "",
    //: True when a line past the title put it on this day: said in every density, not the full one alone.
    named: Boolean(entry.names),
    tags: Array.isArray(entry.tags) ? entry.tags : [],
    category: entry.category || "",
    space: entry.space ?? null,
    words: entry.words ?? null,
    links: entry.links ?? null,
    pinned: Boolean(entry.pinned),
    parentId: entry.parent_id ?? null,
    //: Kind-specific facts, carried rather than fetched: a reminder row says
    //: whether it is done, and a document row what kind of file it is.
    done: entry.done ?? null,
    url: entry.url || "",
    priority: entry.priority || "",
    fileType: entry.file_type || "",
    entryId: entry.entry_id ?? null,
    ...timelineEvent.facts(entry),
  };
}

//: **A daily note is a convention, not a table** (TIMELINE_PLAN Phase 4,
//: WORLD_CLASS_PLAN D6). Its first line is the day in ISO form, `# 2026-09-13`,
//: which means a journal entry is an ordinary note: it is searchable, it is in
//: the graph, it exports, and a notebook opened in another editor still has
//: it. A store for it would buy nothing and would have to be migrated. ISO
//: rather than "Friday 13 September" because the app has to be able to find
//: today's note without parsing a date in the reader's own language.
function dailyNoteTitle(bucketKey) {
  return bucketKey;
}

//: **The day's page may be a note or a document** (DOCUMENTS_PLAN section 14). `/timeline` has returned documents as
//: their own kind since Phase 4, so a document titled with the day was already in this feed; the day bucket just did
//: not believe it, and went on offering to start a second page for a day already begun. One day, one page, and which
//: store holds it is the writer's choice: the Documents tab's "Daily" template writes the same ISO title this function
//: reads, so the two surfaces agree by spelling rather than by a shared table.
//:
//: Boards are not in the set on purpose: a mind map named after a date is a map of that date, not the day's writing.
const TIMELINE_DAILY_KINDS = new Set(["note", "document"]);

function timelineDailyNote(bucketKey, rows) {
  const wanted = dailyNoteTitle(bucketKey);
  return rows.find((row) => TIMELINE_DAILY_KINDS.has(row.kind) && row.title.trim() === wanted) || null;
}


// The header a bucket wears. A day gets the words people use for it, which is
// what makes the feed read as a journal rather than as a list of dates; a
// month or a year is already unambiguous and gets its name.
function timelineBucketLabel(key, scale) {
  const day = new Date(`${key}T00:00:00`);
  if (Number.isNaN(day.getTime())) return key;
  if (scale === "year") return String(day.getFullYear());
  if (scale === "month") {
    return clockOptions.day(day, { month: "long", year: "numeric" });
  }
  //: The year only when it is another one, and its formatter kept: a feed drawn again made one a heading.
  if (scale === "week") return `Week of ${clockOptions.day(day, { day: "numeric", month: "short" })}`;
  const today = timelineBucketKey(new Date(), "day");
  const yesterday = new Date();
  yesterday.setDate(yesterday.getDate() - 1);
  if (key === today) return "Today";
  if (key === timelineBucketKey(yesterday, "day")) return "Yesterday";
  return clockOptions.day(day, { weekday: "short", day: "numeric", month: "short" });
}

//: **The four kinds a row can be** (TIMELINE_PLAN Phase 4, decision 9), the
//: label on their filter chip, and the glyph the row's marker wears. One table,
//: because the chips, the marker and the `kind=` the endpoint is asked for have
//: to agree, and three copies of a list of four is how they stop agreeing.
const TIMELINE_KINDS = [
  { key: "note", label: "Notes", glyph: thingIcon.glyph("note") },
  //: A map is a board too (its row says "Map" and opens it as one), so the
  //: kind names both rather than leaving a map under "Boards" alone.
  { key: "board", label: "Boards & maps", glyph: thingIcon.glyph("board") },
  { key: "document", label: "Documents", glyph: thingIcon.glyph("document") },
  { key: "reminder", label: "Reminders", glyph: thingIcon.glyph("reminder") },
  //: An open goal with a target day, on that day (L-timeline-15).
  { key: "goal", label: "Goals", glyph: thingIcon.glyph("goal") },
  //: A picture on the day its EXIF says it was taken; off until chosen, so a camera roll cannot bury the notes (L-general-727).
  { key: "photo", label: "Images", glyph: thingIcon.glyph("photo") },
];
const TIMELINE_KIND_GLYPHS = Object.fromEntries(
  TIMELINE_KINDS.map((kind) => [kind.key, kind.glyph])
);
//: The singular, for the table's Kind column: "Board", the word the filter and the sub-tab use ("Boards & maps",
//: L-ui-modernisation-493), not a second name for the same kind.
const TIMELINE_KIND_NAMES = {
  note: "Note",
  board: "Board",
  document: "Document",
  reminder: "Reminder",
  goal: "Goal",
  photo: "Image",
};
const TIMELINE_KINDS_STORE = "timeline-kinds";
//: Set the first time the reader picks kinds with Goals in the list: a choice stored before it
//: (four kinds) predates goals, so they come on for it instead of staying hidden by an old list.
const TIMELINE_KINDS_GOALS_SEEN = "timeline-kinds-goals";

//: All of them unless this browser has been told otherwise. Stored rather than
//: reset per visit: which kinds you read the journal for is a preference, and
//: re-ticking three chips on every visit to the tab is the kind of thing that
//: makes a filter not worth having.
function timelineKindChoice() {
  let chosen = null;
  try {
    chosen = prefs.json(TIMELINE_KINDS_STORE, null);
  } catch {
    chosen = null;
  }
  let goalsSeen = true;
  try {
    goalsSeen = prefs.get(TIMELINE_KINDS_GOALS_SEEN, "") === "1";
  } catch {
    goalsSeen = true;
  }
  const kept = Array.isArray(chosen)
    ? TIMELINE_KINDS.map((kind) => kind.key).filter((key) => chosen.includes(key) || (key === "goal" && !goalsSeen))
    : [];
  //: Never empty. A feed with every kind switched off is a blank tab whose
  //: cause is four chips the reader cannot see the state of from the rows, so
  //: the last one cannot be turned off (the chip disables itself, see below).
  return kept.length ? kept : TIMELINE_KINDS.map((kind) => kind.key).filter((key) => key !== "photo");
}

function timelineIsDailyNote(row) {
  return (
    TIMELINE_DAILY_KINDS.has(row.kind) &&
    row.title.trim() === dailyNoteTitle(timelineBucketKey(row.when, "day"))
  );
}

//: **One control, not four, and now one button rather than one well** (INBOX 186: "these buttons in the top of the
//: timeline dock are ugly and need a redesign/restructuring"; INBOX 214, the owner, of what replaced them: "is there
//: another better ui and ux way to visualise these buttons?? maybe make them in a dropdown or smth?? because they clash
//: with the ui at large zoom and they dont fit visually").
//:
//: The history is worth keeping because each step was right about the step before it. Four `.library-chip`s at four
//: different widths (121 / 102 / 162 / 158px at 1440) were the dock grammar's own counter-example: a chip is a filter
//: you can take *off*, and these four are always all four, never removable and never empty. A `.seg.seg-multi` well
//: fixed that: one ground, one height, `aria-pressed` per segment. What it could not fix is width. Four glyphs and four
//: words is 441px of a row that also holds a search box, a view switch and an Options menu, so at 150% browser zoom
//: (960 CSS px of window) it ran into them; and with all four on, which is the resting state, four accent fills say
//: nothing at all.
//:
//: A dropdown is one width at every zoom, and it can say in words what four fills could not: "Kinds: all", or "Kinds:
//: notes, boards". "Kinds" rather than "Show" because `#timeline-filter-clear`, two controls along, already says "Show:
//: <band>", and one dock row with two different "Show:"es is worse than either wording is good.
//:
//: The count stays in the row's tooltip and its accessible name rather than in the caption ("a filter you have to press
//: to find out is empty wastes the press"), and in a menu row there is now room for it on screen as well.
function renderTimelineKinds() {
  const box = $("timeline-kinds");
  if (!box) return;
  const chosen = timelineKindChoice();
  const counts = new Map();
  for (const row of timelineRows) counts.set(row.kind, (counts.get(row.kind) || 0) + 1);
  for (const kind of TIMELINE_KINDS) {
    const on = chosen.includes(kind.key);
    //: A `<label>` wrapping its own checkbox, which is what makes the row a
    //: 40px target rather than a 16px box with words beside it, and what lets
    //: the browser own the checked state. `.doc-dock-menu-check` is the class
    //: that keeps the menu open on a press: every other row in a dock menu
    //: does something and is finished, and a switch whose menu shuts on the
    //: click hides the only feedback it gives.
    //: Drawn once and written over after: a switch taken off the page under its own press reads as a press outside the
    //: menu, which shut it at every switch (L-timeline-11154), and the keyboard lost its place.
    let box_ = box.querySelector(`[data-timeline-kind="${kind.key}"]`);
    const row = box_?.closest("label") || document.createElement("label");
    const count = counts.get(kind.key);
    //: Only what is read so far is counted: said as such while the range has more.
    const said = `${count}${timelineNextCursor ? "+" : ""}`;
    const held = count === undefined ? "" : `, ${said} in view`;
    row.title = on
      ? `Stop showing ${kind.label.toLowerCase()}${held}`
      : `Show ${kind.label.toLowerCase()} in the timeline${held}`;
    if (!box_) {
      row.className = "menu-item doc-dock-menu-item doc-dock-menu-check checkbox-label";
      const icon = document.createElement("i");
      icon.className = `ph ${kind.glyph} ph-lead`;
      icon.setAttribute("aria-hidden", "true");
      box_ = document.createElement("input");
      box_.type = "checkbox";
      box_.dataset.timelineKind = kind.key;
      row.append(icon, document.createElement("span"), box_);
      box.appendChild(row);
    }
    const label = row.querySelector("span");
    label.textContent = kind.label;
    //: The count, on screen this time: a menu row has the width for it, which
    //: is the whole reason it was a tooltip in a 441px well.
    if (count !== undefined) {
      const many = document.createElement("span");
      many.className = "muted timeline-kind-count";
      many.textContent = ` ${said}`;
      label.appendChild(many);
    }
    box_.checked = on;
    //: The last one on cannot be turned off: see `timelineKindChoice`. A
    //: disabled checkbox rather than a hidden row, so the set stays four.
    box_.disabled = on && chosen.length === 1;
    if (box_.disabled) row.title = "At least one kind has to be shown";
  }
  syncTimelineKindsLabel(chosen);
}

//: **What the button says when the menu is shut**, which is the whole of what
//: a dropdown has to give back for the four fills it replaced. "all" when
//: nothing is filtered out, otherwise the kinds that are on, in the table's
//: order and in lower case, because this is a sentence fragment and not a set
//: of labels.
function syncTimelineKindsLabel(chosen = timelineKindChoice()) {
  const label = $("timeline-kinds-label");
  if (!label) return;
  const all = chosen.length === TIMELINE_KINDS.length;
  const words = TIMELINE_KINDS.filter((kind) => chosen.includes(kind.key)).map((kind) =>
    kind.label.toLowerCase()
  );
  //: The caption speaks only when it is filtering: images are off until chosen, so the usual set is the resting state,
  //: and "Kinds: all but images" on an untouched journal was 175px saying nothing had been chosen.
  const usual = !all && chosen.length === TIMELINE_KINDS.length - 1 && !chosen.includes("photo");
  //: How many, not which: four names took the search box from 450 to 186px. The names are the hover's and the menu's.
  label.textContent = all || usual ? "Kinds" : `${chosen.length} of ${TIMELINE_KINDS.length} kinds`;
  const button = $("timeline-kinds-btn");
  //: Room for the longest it can say, so the button and the views beside it never move (L-timeline-13101).
  label.dataset.widest = `${TIMELINE_KINDS.length} of ${TIMELINE_KINDS.length} kinds`;
  if (button) {
    //: A phone shows the funnel alone, so the filter in use is its colour too.
    button.classList.toggle("is-on", !(all || usual));
    button.title = all
      ? "Kinds shown: all"
      : `Kinds shown: ${words.join(", ")}`;
  }
}

//: A kind is a *server* filter (the rows are not loaded at all), so toggling
//: one refetches rather than repainting: the opposite of the band filter and
//: the search box, which both run over the array already in hand.
async function toggleTimelineKind(key) {
  const chosen = timelineKindChoice();
  const next = chosen.includes(key) ? chosen.filter((k) => k !== key) : [...chosen, key];
  if (!next.length) return;
  try {
    prefs.set(TIMELINE_KINDS_STORE, JSON.stringify(next));
    prefs.set(TIMELINE_KINDS_GOALS_SEEN, "1");
  } catch {
    /* a browser refusing storage still gets the filter for this visit */
  }
  renderTimelineKinds();
  await renderTimeline();
}

const TIMELINE_SCALES = ["day", "week", "month", "year"];
// Density follows the bucket, and nothing else decides it: a day's rows carry
// the snippet, a week's drop it, a month's and a year's are a title and a date
// in two columns. The names are the `data-density` values the CSS reads.
const TIMELINE_DENSITY = { day: "full", week: "compact", month: "dense", year: "dense" };

function timelineScaleChoice() {
  const saved = prefs.get("timeline-scale", null);
  return saved === "auto" || TIMELINE_SCALES.includes(saved) ? saved : "auto";
}

//: **Auto takes the finest scale whose headers earn their place**, counted on
//: the density strip (the whole range, not the loaded page, so a second page
//: never re-cuts the headers). A scale is taken at <= MAX_HEADERS headers and
//: either <= SMALL (one screen of them) or <= MAX_GAP of its calendar span
//: empty with a median of MIN_MEDIAN items per header. Measured, not guessed:
//: TIMELINE_PLAN "auto scale", `scratchpad/ui-sweeps/timelinetune.js`.
const TIMELINE_AUTO_MAX_HEADERS = 120;
const TIMELINE_AUTO_SMALL = 12;
const TIMELINE_AUTO_MAX_GAP = 0.6;
const TIMELINE_AUTO_MIN_MEDIAN = 2;

function timelineAutoScale(perDay) {
  const days = Object.keys(perDay).filter((d) => perDay[d] > 0).sort();
  if (!days.length) return "day";
  const at = (d) => new Date(`${d}T12:00:00`);
  for (const scale of ["day", "week", "month"]) {
    const per = new Map();
    for (const d of days) {
      const key = timelineBucketKey(at(d), scale);
      per.set(key, (per.get(key) || 0) + perDay[d]);
    }
    if (per.size > TIMELINE_AUTO_MAX_HEADERS) continue;
    if (scale === "month" || per.size <= TIMELINE_AUTO_SMALL) return scale;
    const keys = [...per.keys()].sort();
    const apart = Math.round((at(keys[keys.length - 1]) - at(keys[0])) / 864e5);
    const span = (scale === "day" ? apart : Math.round(apart / 7)) + 1;
    const counts = [...per.values()].sort((x, y) => x - y);
    if (1 - per.size / span <= TIMELINE_AUTO_MAX_GAP && counts[counts.length >> 1] >= TIMELINE_AUTO_MIN_MEDIAN) {
      return scale;
    }
  }
  // Only reached when the months alone are over the cap: a decade of them.
  return "year";
}

// Cached on the strip itself: search repaints on every keystroke.
let timelineAutoCache = { density: null, scale: "day" };

function timelineResolvedScale() {
  const chosen = $("timeline-scale").value || timelineScaleChoice();
  if (TIMELINE_SCALES.includes(chosen)) return chosen;
  if (Object.keys(timelineDensity).length) {
    if (timelineAutoCache.density !== timelineDensity) {
      timelineAutoCache = { density: timelineDensity, scale: timelineAutoScale(timelineDensity) };
    }
    return timelineAutoCache.scale;
  }
  // A range the endpoint sent no density for: the loaded rows stand in.
  const perDay = {};
  for (const row of timelineRows) {
    const key = timelineBucketKey(row.when, "day");
    perDay[key] = (perDay[key] || 0) + 1;
  }
  return timelineAutoScale(perDay);
}

//: The loaded range, as rows, plus the one row opened in place and the one
//: group filter that is on. Filter and sort run over this array (decision 2),
//: so the feed and the table cannot disagree.
//: One page of rows per request, and what the endpoint said came after it.
//: 300 is `PAGE_SIZE` in `routes_timeline.py`; the two are not enforced to
//: agree because neither has to, the endpoint is the one with the ceiling.
const TIMELINE_PAGE = 300;
//: The first page is smaller, so the click is answered sooner (TIMELINE_PLAN
//: 10 row 8): a hundred rows fill any window, and the rest of the usual 300
//: follow a frame after they paint, so search and the table hold the same
//: rows a moment later as they did before.
const TIMELINE_FIRST = 100;
//: The most the endpoint answers at once (`MAX_PAGE`).
const TIMELINE_MOST = 1000;
//: Which render a page belongs to: a page asked for before the range
//: changed is dropped, not appended to the new range's rows. `pagingFor`:
//: the render a page is being fetched for (0: none); a page in flight for a
//: superseded range must not stop the new range asking for its own. `total`:
//: how many rows the whole range holds (the first page's `total`), null until it lands.
//: `streak`: the strip's streak ask, kept per today (review 5907787263): walking the
//: strip asked for 366 days on every step. Asked again on a new day, a timeline load
//: (`fresh`), any write (`notebook-written`, from `api`) or a failed ask.
//: `landed`: the render whose first page is on screen, so no page is asked with the cursor of the one before it.
//: `asked`: what the search box says (`timelineSearch` in timeline-scrubber.js): its words, and the range said in them.
const timelineRenders = { n: 0, landed: 0, pagingFor: 0, total: null, streak: null, quiet: false, asked: null, range: "" };
document.addEventListener("notebook-written", () => {
  timelineRenders.streak = null;
  timelineRenders.shown = null;
  timelineRecall.day = ""; //: the year menu's counts and the memories are of the notes as they were
});
//: What a painted feed was asked for: the range, and the notes it was drawn over.
timelineRenders.key = () => {
  let stamp = "";
  for (const e of allEntries) if ((e.edited_at || "") > stamp) stamp = e.edited_at;
  return `${timelineQuery()}|${allEntries.length}|${stamp}`;
};
// Counts per day for the whole range (not just the loaded pages), which is
// what the scrubber draws.
let timelineDensity = {};
let timelineNextCursor = null;
let timelineRows = [];
// By id, so a row that continues another can name it without a scan per row:
// `find` per row is the shape that turns 1,500 rows into a million comparisons
// to draw one screen.
let timelineById = new Map();
let timelineGroupNames = [];
let timelineFilter = null;
let timelineOpenKey = null;

//: The range, as a query. One place, because the first page and every page
//: after it have to ask the same question: a cursor into a different range is
//: a cursor into nothing.
//: Whether a day is inside the range said in the search box (any day is, when none was).
timelineSpanAsked.holds = (key, said = timelineRenders.asked) => !said?.when || (key >= (said.since || "") && key <= (said.until || "9"));
//: The days the shown range holds, or null for one that runs up to today.
function timelineRangeDays() {
  const said = timelineRenders.asked;
  if (said?.when) return [said.since || "", said.until || "9"];
  const [first, last] = [$("timeline-start-date").value, $("timeline-end-date").value];
  return $("timeline-days").value === "custom" && first && last ? [first, last] : null;
}
//: Whether today is in it: a past year has no heading, strip or month for today (L-timeline-13100).
function timelineRangeHoldsToday(days = timelineRangeDays()) {
  const today = timelineBucketKey(new Date(), "day");
  return !days || (today >= days[0] && today <= days[1]);
}
timelineSpanAsked.utc = (key, time) => new Date(`${key}T${time}`).toISOString().slice(0, 19);
//: Two local days as the instants of their edges: the rows are stored in UTC. An end left open is asked to the far edge.
function timelineSpanAsked(first, last) {
  return `&start=${timelineSpanAsked.utc(first || "1970-01-02", "00:00:00")}&end=${timelineSpanAsked.utc(last || "2100-01-01", "23:59:59")}`;
}
function timelineQuery() {
  let url = `/timeline?scale=${$("timeline-scale").value === "auto" ? "day" : $("timeline-scale").value}`
    + `&group=${$("timeline-group").value}`;
  const daysVal = $("timeline-days").value;
  const said = timelineRenders.asked;
  if (said?.when) url += timelineSpanAsked(said.since, said.until);
  else if (daysVal === "custom") {
    const start = $("timeline-start-date").value;
    const end = $("timeline-end-date").value;
    if (start && end) {
      url += timelineSpanAsked(start, end);
    } else {
      url += `&days=365`; // Fallback if they haven't picked both dates yet
    }
  } else if (daysVal === "onthisday") {
    //: The reader's own date and day: the server shifts each stored instant
    //: by `tz` before comparing, so a note written at 23:30 UTC lands on the
    //: day it was here.
    const now = new Date();
    const md = `${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
    url += `&days=0&on=${md}&tz=${-now.getTimezoneOffset()}`;
  } else {
    url += `&days=${daysVal}`;
  }
  //: Only when it is narrowing something: a URL that always names all four
  //: kinds is a longer URL saying nothing, and the endpoint's own default is
  //: the same four.
  const kinds = timelineKindChoice();
  if (kinds.length < TIMELINE_KINDS.length || kinds.includes("photo")) url += `&kind=${kinds.join(",")}`;
  const words = timelineQuery.words();
  return words ? `${url}&q=${encodeURIComponent(words)}` : url;
}
//: The words in the box, less a range said in them (`timelineSearch`): what they find is the server's answer, Find's own (L-timeline-10650).
timelineQuery.words = () => timelineRenders.asked?.words || "";

//: A range with nothing in it is not a notebook with nothing in it: it says so, and the way out is the whole of it.
function timelineEmptySays(box) {
  const range = $("timeline-days");
  const elsewhere = range.value !== "0" && allEntries.length > 0;
  const onThisDay = range.value === "onthisday"; //: which leaves this month's out, so today's own notes are not "nothing"
  box.querySelector(".empty-title").textContent = onThisDay && elsewhere ? "Nothing on this day before" : elsewhere ? "Nothing in these days" : "Nothing here yet";
  box.querySelector("p.muted").textContent = onThisDay && elsewhere ? "Notes from today's date in earlier months and years appear here." : elsewhere ? "Your notes are from other days." : "Notes with a date, written or mentioned, will appear here.";
  box.querySelector('[data-empty-action="capture"]').classList.toggle("hidden", elsewhere);
  const all = box.querySelector("[data-timeline-all]");
  all.classList.toggle("hidden", !elsewhere);
  all.onclick = () => {
    range.value = "0";
    range.dispatchEvent(new Event("change", { bubbles: true }));
    const options = range.closest("details")?.querySelector("summary");
    (options?.checkVisibility() ? options : $("tab-timeline")).focus({ preventScroll: true });
  };
}

//: The body takes no room while the empty state or its failure shows: a class, not a `:has` (restyled the feed per row fill, L-general-160).
function timelineBodyEmpty(on) {
  $("timeline-empty").previousElementSibling?.classList.toggle("is-empty", on);
}

//: The table's and the calendar's own wait: neither is drawn before the answer, and placeholders cannot stand in a
//: table's `<tr>`s or a grid's cells, so a block stands above where they come (the feed's five cards were drawn for no
//: view but the feed).
function timelineViewWaiting(load) {
  const table = $("timeline-table");
  const mode = timelineViewMode();
  const drawn = mode === "table" ? $("timeline-table-body") : $("timeline-calendar");
  if (mode === "feed" || table.closest(".tab-page.hidden") || drawn.firstChild || $("timeline-empty")?.matches(":not(.hidden)")) return; //: under a failed load's words nothing is drawn over them
  const id = `timeline-${mode}-loading`;
  $(id)?.remove(); //: a newer load's, in place of the one it overtook
  const holder = Object.assign(document.createElement("div"), { id });
  $("timeline-feed").before(holder); //: before the feed, whose empty padding put them 30px under where the table comes
  showSkeletons(holder, 8, "div", load);
  load.finally(() => holder.remove());
}

//: Where the reader is, taken before a repaint of the same range; the call it returns puts them back.
function timelinePlace() {
  const box = $("timeline-scroll");
  const edge = box.getBoundingClientRect().top;
  const held = [...box.querySelectorAll(".timeline-row, .row-shell")].find((row) => row.getBoundingClientRect().bottom > edge + 1);
  const at = held && { key: held.dataset.key, top: held.getBoundingClientRect().top - edge };
  const opened = timelineOpenKey, focused = box.contains(document.activeElement) && document.activeElement.closest(".timeline-row")?.dataset.key;
  return () => {
    const model = opened && timelineById.get(opened);
    const row = model && timelineVisibleRows([model]).length ? timelineRowByKey(opened) : null;
    if (row && timelineViewMode() !== "calendar" && !timelineRowIsOpen(row)) toggleTimelineRow(row, model, { still: true });
    const back = at && timelineRowByKey(at.key);
    if (back) box.scrollTop += back.getBoundingClientRect().top - box.getBoundingClientRect().top - at.top;
    if (focused) timelineRowStop(timelineRowByKey(focused))?.focus({ preventScroll: true });
  };
}

//: Reads on from the pages scrolled to so far while `more` says so: up to a day the calendar opens the feed on.
async function timelineReadAll(more) {
  const render = timelineRenders.n;
  const wanted = () => render === timelineRenders.n && more() && timelineNextCursor;
  while (wanted()) {
    const held = timelineRows.length;
    if (timelineRenders.pagingFor === render) await new Promise((done) => setTimeout(done, 100));
    else {
      await timelineLoadMore(TIMELINE_PAGE);
      if (timelineRows.length === held) return;
    }
  }
}

//: A range that ends before today opens the strip and the calendar on the newest day it holds, not on this month.
function timelineOpenOnNewest() {
  const days = timelineRangeDays();
  const cal = window.timelineCal;
  if (timelineRangeHoldsToday(days)) {
    if (!timelineRenders.moved) return;
    //: Back in a range with today in it: the strip and the calendar come back with it.
    timelineRenders.moved = false;
    timelineStripEnd = null;
    if (cal) Object.assign(cal, { focus: timelineBucketKey(new Date(), "day"), stepped: false });
    return;
  }
  if (!timelineRows.length) return;
  timelineRenders.moved = true;
  const newest = timelineBucketKey(timelineRows[0].when, "day");
  const inside = (key) => key && key >= days[0] && key <= days[1];
  if (!inside(timelineStripEnd)) timelineStripEnd = newest;
  if (cal && (timelineRenders.asked || !inside(cal.focus))) Object.assign(cal, { focus: newest, stepped: false, said: timelineRenders.asked });
}

//: Whether the list still stands where its own render put it: nothing newer, no day pressed, searched for or opened since.
function timelineUnmoved(render) {
  return render === timelineRenders.n && timelineRenders.placed !== render && !timelineRenders.asked && timelineOpenKey === null;
}

//: A filter naming a category that is not in the new range would hide everything with no way to tell why. A search keeps it.
timelineRenders.dropFilter = () => {
  if (!timelineFilter || timelineQuery.words() || timelineFilterOnCalendar()) return;
  if (!timelineRows.some((row) => timelineRowGroups(row).includes(timelineFilter))) timelineFilter = null;
};

async function renderTimeline() {
  const render = (timelineRenders.n += 1);
  const range = `${timelineBucketKey(new Date(), "day")}|${timelineQuery()}`;
  //: The reader stays where they are when the range on screen is read again (a write, the way back from a note): the rows
  //: they had, the row at the top of the view and the open one. A new range starts at today, and a search keeps what is drawn until its answer.
  const quiet = timelineRenders.quiet || (timelineRenders.range === range && timelineRows.length > 0);
  timelineRenders.quiet = false;
  const again = quiet && quiet !== "search";
  const url = `${timelineQuery()}&limit=${again ? Math.min(TIMELINE_MOST, Math.max(TIMELINE_FIRST, timelineRows.length)) : TIMELINE_FIRST}`;
  const feed = $("timeline-feed");
  timelineRecall.hold(); //: the recall row's room is there under the placeholders, not opened when the rows come
  if (!quiet && !feed.closest(".hidden") && timelineViewMode() === "feed") showSkeletons(feed, 5); //: the view is applied with the data: a table is not drawn as feed rows
  const arrival = pageArrives.over(feed);
  if (arrival) [renderTimelineRecall(), renderTimelineDayStrip({ fresh: true })].forEach((work) => arrival.wait(work)); //: both with the page (the recall row moves the rows), not after it
  //: Which entries are maps is asked with the timeline, not before it: neither needs the other's answer.
  const load = Promise.all([apiJson(url).catch(() => null), loadMapBoardIndex()]);
  if (!quiet) timelineViewWaiting(load);
  const [body] = await load.catch(() => []); //: a load that fell over reads as one that failed
  //: A newer render started while this one waited (a range chosen after the tab's own, L483): its answer is painted, not this one.
  if (render !== timelineRenders.n) return;
  clearSkeletons(feed);
  //: A null here is a request that failed, not a notebook with nothing in it,
  //: and the two used to look identical on screen: "Nothing here yet" over
  //: a notebook full of dated notes. See `surfaceFailed`.
  if (!body) {
    timelineRenders.shown = null;
    timelineRenders.range = "";
    surfaceFailed($("timeline-empty"), "your timeline", renderTimeline);
    timelineBodyEmpty(true);
    //: The month and the week are the calendar's, not the answer's: a first load that failed left them blank.
    renderTimelineDayStrip({ fresh: true });
    return;
  }
  surfaceRecovered($("timeline-empty"));
  timelineBodyEmpty(false);
  const place = again ? timelinePlace() : null;
  timelineRenders.landed = render;
  timelineRenders.range = range;
  timelineDensity = body.density || {};
  timelineNextCursor = body.next_cursor || null;
  timelineRenders.total = Number.isFinite(body.total) ? body.total : null;
  timelineRenders.beside = () => thingKind.beside(timelineQuery.words(), body, body.everywhere - body.total);
  timelineRows = body.rows.map(timelineRow);
  // Newest first by the moment the row *sits* on, not by when it was typed.
  // Those differ for every note placed by what it mentions, and the old grid
  // ordered by one and bucketed by the other, so a note about next Friday
  // arrived in Friday's column behind notes written after it.
  timelineRows.sort((a, b) => b.when - a.when);
  timelineById = new Map(timelineRows.map((row) => [row.key, row]));
  timelineOpenKey = null;
  timelineRenders.dropFilter();
  fillTimelineBandOptions();
  renderTimelineKinds();
  if (!quiet) timelineOpenOnNewest();
  paintTimeline();
  timelineRecall.show();
  place?.();
  if (!quiet && timelineViewMode() !== "calendar") timelineRenders.asked ? ($("timeline-scroll").scrollTop = 0) : timelineScrollToToday();
  //: The rows are the answer to the click (TIMELINE_PLAN 10 row 8): they
  //: paint first, and the scrubber, the day strip and the recall row a
  //: frame later. Drawn in the same task they held the first frame back
  //: (a 51 ms task after the paint, measured from the dashboard).
  requestAnimationFrame(() =>
    setTimeout(() => {
      //: The strip, the recall row and the row gap's 0.3s ease all move Today.
      drawTimelineScrubber();
      if (quiet === "search") return timelineRecall.late();
      if (!arrival) renderTimelineDayStrip({ fresh: true });
      else $("timeline-days-later").disabled = timelineStripEnd >= timelineMonth.last(); // drawn before the rows said what is ahead
      if (!quiet) {
        setTimeout(() => {
          if (timelineUnmoved(render)) timelineScrollToToday();
        }, 700);
      }
      //: **The two reads nobody is waiting for come after the first screen**
      //: (perf 1031 row 53: seven requests on open, the second page of rows and
      //: the recall row's two among them). A second after the rows, so they are
      //: not in the tab's first seconds; scrolling pages on its own (`scroll`).
      timelineRecall.late();
    }, 0)
  );
}

//: **On this day and the years** (TIMELINE_PLAN 10 row 7). Two small reads
//: after the rows, never before them: today's date in earlier months and
//: years (the Time range's own `on=` rule, the dashboard widget's), and the
//: whole notebook's density summed by year. Asked once a day; a press runs
//: the range the dock already has, so the feed is the one list either way.
//: How long after the rows the recall row and the second page are asked.
const TIMELINE_LATE_MS = 1500;
const timelineRecall = { day: "", memories: [], years: {} };
//: **No one-chip jump** (LEDGER L479, L-general-7301). The chips arrive after the
//: rows, so the row pushed the list down by one chip. The day's answer
//: is remembered ("MM-DD:1" had chips, ":0" had none); a later open that day
//: holds the row's one-chip slot from the first frame, and the chips fill it.
//: Only the first open of a day can still move the list.
//: The time range On this day was pressed from; chosen in the menu, it goes back to the default year.
timelineRecall.before = "365";
timelineRecall.today = (now = new Date()) => `${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
//: The date strip's room, the same way: it takes 90px from the rows once it is drawn (L-timeline-10150), and whether it is
//: drawn is known only from the answer, so the last answer's is held.
timelineRecall.holdStrip = () => {
  const strip = $("timeline-scrubber"), held = prefs.get("timeline-strip", "");
  if (!held || timelineRows.length || !strip?.classList.contains("hidden")) return;
  strip.classList.remove("hidden");
  strip.classList.toggle("has-ticks", held === "ticks");
};
timelineRecall.hold = () => {
  timelineRecall.holdStrip();
  const row = $("timeline-recall");
  if (!row || row.children.length) return;
  const held = prefs.get("timeline-recall-day", "") === `${timelineRecall.today()}:1`;
  row.classList.toggle("is-held", held);
  row.classList.toggle("hidden", !held);
};
timelineRecall.late = () => setTimeout(() => {
  renderTimelineRecall();
  timelineLoadMore(TIMELINE_PAGE - TIMELINE_FIRST);
}, TIMELINE_LATE_MS);
//: The row's chips, and before them what a search has beyond this page: other kinds, other days, a kind switched off.
timelineRecall.show = (chips = [...$("timeline-recall").querySelectorAll(".library-chip")]) => {
  const row = $("timeline-recall");
  row.replaceChildren(...(timelineRenders.beside?.() || []), ...chips);
  if (row.children.length) row.classList.remove("hidden", "is-held");
  else if (!row.classList.contains("is-held")) row.classList.add("hidden");
};
async function renderTimelineRecall() {
  const now = new Date();
  const md = timelineRecall.today(now);
  if (timelineRecall.day !== md) {
    const [on, all] = await Promise.all([
      apiJson(`/timeline?days=0&on=${md}&tz=${-now.getTimezoneOffset()}&group=none&kind=note&limit=20`, { silent: true }).catch(() => null),
      apiJson("/timeline?days=0&group=none&limit=1", { silent: true }).catch(() => null),
    ]);
    if (!on || !all) return;
    timelineRecall.day = md;
    timelineRecall.memories = on.rows.map(timelineRow).filter((row) => row.when < now); //: a note dated ahead said "-3 months ago"
    timelineRecall.years = {};
    for (const [day, count] of Object.entries(all.density || {})) timelineRecall.years[day.slice(0, 4)] = (timelineRecall.years[day.slice(0, 4)] || 0) + count;
  }
  const row = $("timeline-recall");
  const range = (value, start, end) => () => {
    $("timeline-days").value = value;
    if (start) {
      $("timeline-start-date").value = start;
      $("timeline-end-date").value = end;
    }
    $("timeline-days").dispatchEvent(new Event("change", { bubbles: true }));
  };
  const button = (label, title, run) => {
    const one = document.createElement("button");
    one.type = "button";
    one.className = "library-chip";
    setLabel(one, label);
    one.title = title;
    one.addEventListener("click", run);
    return one;
  };
  const chips = [];
  const seen = new Set();
  for (const memory of timelineRecall.memories) {
    const years = now.getFullYear() - memory.when.getFullYear();
    const ago = years > 0 ? `${nounCount(years, "year")} ago` : `${now.getMonth() - memory.when.getMonth() + 12 * years} months ago`;
    if (seen.has(ago) || seen.size >= 3) continue;
    seen.add(ago);
    chips.push(button(`ph:clock-counter-clockwise On this day, ${ago}: ${clipText(memory.title, 30)}`, "Show what you wrote on this date in earlier months and years", () => {
      timelineRecall.before = $("timeline-days").value;
      range("onthisday")();
      renderTimelineRecall();
    }));
  }
  //: While it is on, the row is the way out: the chip stayed as it was, and pressing it, Today or another view all left one item.
  timelineRecall.leave = $("timeline-days").value === "onthisday" ? () => {
    range(timelineRecall.before)();
    renderTimelineRecall();
    return true;
  } : null;
  if (timelineRecall.leave) {
    const out = button("ph:x On this day", "Go back to the days you were reading", timelineRecall.leave);
    out.classList.add("active");
    out.setAttribute("aria-pressed", "true");
    chips.splice(0, chips.length, out);
  }
  syncTimelineYears(range);
  row.classList.remove("is-held");
  timelineRecall.show(chips);
  prefs.set("timeline-recall-day", `${md}:${chips.length ? 1 : 0}`);
}

//: **The years, in the strip's head** (INBOX 842: "that year button in the
//: timeline takes up a whole row on its own"). One select beside the month
//: picker, "2026 (42)" per year; it was a chip per year on a row under the
//: strip. Its resting value names the range in use, in the Time range menu's own
//: words, and goes back to the one the year was chosen from: "Any year" went to
//: Everything, 383 items where the page had opened on 270 (L-timeline-11152).
//: Hidden with no dated notes.
function syncTimelineYears(range) {
  const select = $("timeline-year");
  if (!select) return;
  const years = Object.entries(timelineRecall.years).sort();
  const days = $("timeline-days");
  const [from, to] = [$("timeline-start-date").value, $("timeline-end-date").value];
  const active = years.find(([year]) => days.value === "custom" && from === `${year}-01-01` && to === `${year}-12-31`)?.[0] || "";
  const rest = active ? timelineRecall.before : days.value;
  const named = (value) => days.querySelector(`option[value="${value}"]`).textContent;
  select.replaceChildren(
    new Option(named(rest), ""),
    ...(rest === "0" ? [] : [new Option(named("0"), "0")]),
    ...years.map(([year, count]) => new Option(`${year} (${count})`, year)),
  );
  select.value = active;
  select.classList.toggle("hidden", !years.length);
  select.closest(".select-shell")?.classList.toggle("hidden", !years.length);
  select.onchange = () => {
    const year = select.value.length === 4 && select.value;
    //: The range to go back to is a named one: a year chosen from On this day or from typed dates keeps the one before.
    if (year && !["custom", "onthisday"].includes(days.value)) timelineRecall.before = days.value;
    range(year ? "custom" : select.value || rest, year && `${year}-01-01`, `${year}-12-31`)();
  };
}

//: **A page at a time, as the reader reaches the end of the last one**
//: (TIMELINE_PLAN Phase 3). What this replaced was a hard cap of 1,500 rows
//: with nothing after it: a notebook past the cap lost its older notes off the
//: end of the view, silently. The cursor is the endpoint's own
//: (`created_at|id`, base64url), so a note saved while someone is reading
//: cannot shift the page under them.
//:
//: One request at a time per range, and the flag is cleared in a `finally`: a rejected
//: fetch that left it set would stop the feed paging for the rest of the
//: session, and the only symptom would be a timeline that ends early.
async function timelineLoadMore(limit = TIMELINE_PAGE) {
  const render = timelineRenders.n;
  if (!timelineNextCursor || timelineRenders.landed !== render || timelineRenders.pagingFor === render) return;
  timelineRenders.pagingFor = render;
  try {
    const url = `${timelineQuery()}&limit=${limit}&cursor=${encodeURIComponent(timelineNextCursor)}`;
    const body = await apiJson(url).catch(() => null);
    if (!body || render !== timelineRenders.n) return;
    timelineNextCursor = body.next_cursor || null;
    //: Only what is not here yet, for the list and for the drawing alike: a row a page repeats was left out of the one
    //: and drawn again by the other (L-timeline-11151).
    const fresh = body.rows.map(timelineRow).filter((row) => !timelineById.has(row.key) && timelineById.set(row.key, row));
    timelineRows.push(...fresh);
    timelineRows.sort((a, b) => b.when - a.when);
    // Appended rather than repainted: a repaint of every loaded row on every
    // page is what turns paging into a stutter, and the rows already on screen
    // have not changed. The table repaints, because its order is whatever
    // column it is sorted by and an append cannot know where a row belongs.
    //: The calendar draws neither: its own read fills it, and the feed's
    //: painter would write its count over the calendar's.
    if (timelineViewMode() === "table") paintTimeline();
    else if (timelineViewMode() === "feed") appendTimelineRows(fresh);
    drawTimelineScrubber();
  } finally {
    if (timelineRenders.pagingFor === render) timelineRenders.pagingFor = 0;
  }
}

//: **One header line for the feed, the grid and the table.** A page is not the
//: range: while `timelineNextCursor` says more follow, the count is against
//: the range's total ("40 of 1200 items"), or what is loaded and a plus when
//: the total is not known ("300+ items"), never a total it is not. "1 day", not
//: "1 days"; "1 item" only when nothing follows.
function timelineUnitText(n, unit) {
  return nounCount(n, unit);
}
//: Which kinds the items are (1031 SH15: "230 items" for 206 notes, the rest
//: reminders, maps and documents, said nothing). Only when there is more than
//: one kind. It is the count's hover and the Kinds menu's own column, not the
//: count itself: in the dock the bracket was 400px of a row the search box shares.
function timelineKindsText(rows) {
  const counts = new Map();
  //: A note on three of its days is one note, so its other days are said beside it.
  const again = new Map(), seen = new Set();
  for (const row of rows) {
    const id = `${row.kind}:${row.id}`, into = seen.has(id) ? again : counts;
    seen.add(id);
    into.set(row.kind, (into.get(row.kind) || 0) + 1);
  }
  if (counts.size < 2 && !again.size) return "";
  const word = (kind, n) => {
    const name = (TIMELINE_KIND_NAMES[kind] || "Note").toLowerCase();
    return nounCount(n, name);
  };
  const days = (kind) => (again.has(kind) ? ` (and ${nounCount(again.get(kind), "more day")} they name)` : "");
  return TIMELINE_KINDS.filter((k) => counts.has(k.key)).map((k) => word(k.key, counts.get(k.key)) + days(k.key)).join(", ");
}

//: A week across two months names both, and both years when it crosses the new year: "Dec to January 2027" left one out.
const timelineMonthsText = (from, to) => {
  const month = (day, year) => day.toLocaleDateString(undefined, year ? { month: "short", year: "numeric" } : { month: "short" });
  return `${month(from, from.getFullYear() !== to.getFullYear())} to ${month(to, true)}`;
};

function timelineCountLine(shown, loaded, tail) {
  //: Said as a figure when the first page told the range's total, and as a
  //: plus only when it did not (an older server, a failed count).
  const total = timelineRenders.total;
  const known = timelineNextCursor && total >= loaded && total > 0;
  const more = timelineNextCursor && !known ? "+" : "";
  const [some, all, whole] = [shown, loaded, total || 0].map((n) => n.toLocaleString());
  let count = shown === loaded ? `${some}${more}` : `${some} of ${all}${more}`;
  //: All of it, whatever is read so far: "300 of 460" read as a filter left on, and it changed while a person scrolled.
  if (known) count = shown === loaded ? whole : `${some} of ${all}`;
  const range = known && shown !== loaded ? ` (${whole} in the range)` : "";
  //: The days drawn so far say nothing of the range's: left off until the whole is in, or each page moved the search along.
  //: And under a search when the whole line had none.
  const said = (known || (timelineCountLine.bare && timelineRenders.asked)) && /^\d/.test(tail) ? "" : ` · ${tail}`;
  return `${count} item${(shown === loaded ? shown : loaded) === 1 && !more && !known ? "" : "s"}${range}${said}`;
}
//: The one place that writes the count: the figure is the dock's title (`.dock-chip > strong`), the kinds its hover; nothing counted, the page's name.
//: The dock keeps the whole line's width while something is searched for, so the box does not move under the typing.
timelineCountLine.write = (line, [, count, rest = ""] = line.match(/^(.*?)( · .*)?$/)) => {
  const { style, offsetWidth } = $("timeline-count").parentElement;
  if (!timelineRenders.asked) [style.minWidth, timelineCountLine.bare] = ["", !rest];
  else if (!style.minWidth) style.minWidth = `${offsetWidth}px`;
  $("timeline-count").replaceChildren(...[["strong", count || "Timeline"], ["span", rest]].map(([tag, textContent]) => Object.assign(document.createElement(tag), { textContent })));
};
timelineCountLine.show = (loaded, tail, rows) => {
  timelineCountLine.write(rows.length ? timelineCountLine(rows.length, loaded, tail) : "");
  const strong = $("timeline-count").firstChild;
  //: "17 of 18 items" was cut to "17 of 18 ..." on a phone: the noun goes, as a span the phone's bar already hides.
  const noun = strong.lastChild?.nodeType === Node.TEXT_NODE && strong.textContent.includes(" of ") && strong.lastChild.textContent.match(/ items?.*$/)?.[0];
  if (noun) strong.lastChild.textContent = strong.lastChild.textContent.slice(0, -noun.length), strong.append(Object.assign(document.createElement("span"), { textContent: noun }));
  $("timeline-count").dataset.kinds = timelineKindsText(rows);
};

//: **The feed is windowed** (`windowRows`, notes-list.js): a row is built only
//: near the reader, and a row far from them is a one-element shell holding its
//: place, so the DOM follows the screen and not the range (27,500 nodes at
//: 2,000 rows). `left` is how many of the first rows are built as they land,
//: a screenful and some, the rest come with the first look. `guess` is a
//: shell's height until its row has drawn once (`heights`, by key).
const TIMELINE_ROW_GUESS = { full: 64, compact: 44, dense: 42, table: 34 };
const TIMELINE_ROWS_BUILT_FIRST = 40;
//: `rows` is the L462 enter-only keyed list: a row that arrives after the first paint (same scale, filter and
//: search) fades in; the first paint and any scope change never do.
const timelineWindow = { win: null, heights: new Map(), density: "", left: 0, rows: windowRows.keyed(true) };

//: The table is windowed the same way (L491): 1,214 rows were 13,375 nodes and
//: a 246ms sort; its shells are `<tr>`s, its density "table".
//: Rows a frame builds at once while the feed scrolls (`rowWindowQueue`): one repaint per batch, not per two rows.
const TIMELINE_ROW_BATCH = 20;
function newTimelineWindow(density) {
  timelineWindow.win?.stop();
  if (timelineWindow.density !== density) timelineWindow.heights.clear();
  timelineWindow.density = density;
  timelineWindow.left = TIMELINE_ROWS_BUILT_FIRST;
  const table = density === "table";
  timelineWindow.win = windowRows($("timeline-scroll"), {
    heights: timelineWindow.heights,
    guess: TIMELINE_ROW_GUESS[density] || TIMELINE_ROW_GUESS.full,
    shell: table ? "tr" : "li",
    batch: TIMELINE_ROW_BATCH,
    keyOf: (row) => row.key,
    tag: (li, row) => { li.dataset.key = row.key; },
    build: table ? timelineTableRow : (row) => timelineWindow.rows.row(row.key, "", () => timelineRowElement(row, density)),
    stays: (li) => li.contains(document.activeElement) || timelineRowIsOpen(li),
  });
  return timelineWindow.win;
}

//: Every row of the feed, built or not: a hollow one is a shell with its key.
function timelineRowEls() {
  return [...$("timeline-scroll").querySelectorAll(".timeline-row, .row-shell")];
}

//: A row by key, built if it was a shell (focus needs a row that is drawn).
function timelineRowByKey(key) {
  if (!key) return null;
  //: The window's own map first (`rowFor`, L-world-class-873), the same lookup Notes uses.
  const row = timelineWindow.win?.rowFor(key) || $("timeline-scroll").querySelector(`:is(.timeline-row, .row-shell)[data-key="${CSS.escape(key)}"]`);
  return row && (timelineWindow.win?.fill(row) ?? row);
}

function timelineFocusFirstIn(section, options) {
  //: A feed section holds its rows; the table hands the row itself over.
  const first = section?.matches(".timeline-row, .row-shell") ? section : section?.querySelector(".timeline-row, .row-shell");
  timelineRowStop(timelineRowByKey(first?.dataset.key))?.focus(options);
}

//: The new page, into the feed as it stands: into the last bucket if it
//: continues it, into a new section if it does not. The rows go in as shells
//: (`windowRows`, notes-list.js), one element each, and the ones near the
//: reader are built a frame later, so a page of 300 is one pass and not sixty
//: rows a frame (it was measured at a 117ms frame built whole).
function appendTimelineRows(fresh) {
  const feed = $("timeline-feed");
  const scale = feed.dataset.scale || "day";
  const shownRows = timelineVisibleRows();
  timelineRowElement.markDays(shownRows);
  const visible = new Set(shownRows.map((row) => row.key));
  const win = timelineWindow.win || newTimelineWindow(feed.dataset.density || "full");
  //: A later page is not "arriving": its rows are seen before they build, so none fades (L462).
  timelineWindow.rows.end(feed, [...visible], true);
  const runs = [];
  for (const row of fresh) {
    if (!visible.has(row.key)) continue;
    const key = timelineBucketKey(row.when, scale);
    if (runs.at(-1)?.key === key) runs.at(-1).rows.push(row);
    else runs.push({ key, rows: [row] });
  }
  for (const run of runs) {
    const section = feed.lastElementChild;
    if (!section || section.dataset.bucket !== run.key) {
      //: The gap before a section a later page brings (L-timeline-1).
      const gap = section && timelineSpans.gapMarker(section.dataset.bucket, run.key, scale);
      if (gap) feed.appendChild(gap);
      feed.appendChild(timelineBucketSection(run, scale, feed.dataset.density, false));
      continue;
    }
    const list = section.querySelector(".timeline-rows");
    win.add(list, run.rows);
    const count = section.querySelector(".timeline-bucket-count");
    if (count) count.textContent = String(list.childElementCount);
  }
  applyTimelineRowTabOrder();
  timelineCountLine.show(timelineRows.length, timelineUnitText(feed.querySelectorAll(".timeline-bucket").length, scale), shownRows);
}

// What a row belongs to under the current grouping: the value the band filter
// matches against. Threads are named by the note they continue, which is the
// only name a thread has.
function timelineRowGroups(row) {
  const group = $("timeline-group").value;
  if (group === "tag") return row.tags.length ? row.tags : ["untagged"];
  if (group === "thread") return [row.parentId ? `note-${row.parentId}` : `note-${row.id}`];
  if (group === "none") return [];
  // "Uncategorised" is where notes land when a category goes away, and is the
  // name the rest of the app uses for it.
  return [row.category || "Uncategorised"];
}

// The band filter's options come from what is loaded, because a filter offering
// a category the range does not contain is a dead end. Built after every fetch
// and after a change of grouping; the current value survives if it is still
// there.
function fillTimelineBandOptions() {
  const select = $("timeline-band");
  const group = $("timeline-group").value;
  const section = $("timeline-band-section");
  section.classList.toggle("hidden", group === "none" || group === "thread");
  const counts = new Map();
  for (const row of timelineRows) {
    for (const name of timelineRowGroups(row)) counts.set(name, (counts.get(name) || 0) + 1);
  }
  const names = [...counts.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  timelineGroupNames = names.map(([name]) => name);
  select.replaceChildren();
  const all = document.createElement("option");
  all.value = "";
  all.textContent = "Everything";
  select.appendChild(all);
  for (const [name, count] of names) {
    const option = document.createElement("option");
    option.value = name;
    option.textContent = `${name} (${count})`;
    select.appendChild(option);
  }
  if (timelineFilter && !counts.has(timelineFilter)) {
    if (timelineQuery.words() || timelineFilterOnCalendar()) select.appendChild(new Option(timelineFilter, timelineFilter));
    else timelineFilter = null;
  }
  select.value = timelineFilter || "";
  syncTimelineFilterChip();
}

//: The calendar reads its own days, so a year's key can name a category the feed's range does not hold: that filter is
//: kept while the calendar shows it.
const timelineFilterOnCalendar = () => timelineViewMode() === "calendar" && window.timelineCal?.rows.some((row) => timelineRowGroups(row).includes(timelineFilter));

//: The one way the filter is set: the Options menu, the chip that clears it and the year's key (timeline-cal-year.js).
function timelineShowOnly(name) {
  timelineFilter = name || null;
  fillTimelineBandOptions();
  paintTimeline();
}

// The filter, said out loud above the list rather than only inside a
// menu nobody has open: the same shape Graph uses for "a state is on and here
// is the way out of it" (`#graph-highlight-clear`).
function syncTimelineFilterChip() {
  const clear = $("timeline-filter-clear");
  clear.classList.toggle("hidden", !timelineFilter);
  if (timelineFilter) {
    setLabel(clear, `ph:x Show: ${timelineFilter}`);
    clear.title = `Stop showing only ${timelineFilter}`;
  }
}

// The band filter, applied to the array (decision 2). It filters rather than dims: a dimmed row still takes its space,
// still answers Ctrl+F and still has to be read past. What the search box finds is not read here: the rows in hand are
// the server's answer to it (`timelineQuery.words`), whole texts and all, as Find has it.
function timelineVisibleRows(from = timelineRows, only = timelineFilter) {
  return only ? from.filter((row) => timelineRowGroups(row).includes(only)) : from;
}

//: The title over an empty list. "Shown here" only where Find holds some: a line that says why nothing was found is not that.
const timelineNothing = (words) => {
  const inFind = timelineRenders.beside?.().some((said) => said.matches(".things-in-find"));
  return words ? `Nothing ${inFind ? "shown here " : ""}matches \u201c${words}\u201d` : "Nothing matches";
};

//: Everything that is true of both views, in one place: which of them is
//: showing, the two empty states, and the rows they share. A view change, a
//: sort, a filter and a change of bucket all land here, and none of them
//: fetches anything (TIMELINE_PLAN decision 2); a search and a range do, first.
function paintTimeline() {
  //: Callers on other surfaces (skills.js's select mode) repaint this one too;
  //: a missing feed means there is nothing built to repaint (INBOX 492).
  if (!$("timeline-feed")) return;
  timelineForgetRows();
  const rows = timelineVisibleRows();
  const mode = timelineViewMode();
  const table = mode === "table";
  const calendar = mode === "calendar";
  //: The calendar reads its own period and says its own emptiness: a month
  //: with nothing in it is still a month to look at and drop a reminder on.
  const words = timelineQuery.words();
  const nothingLoaded = timelineRows.length === 0 && !calendar && !words;
  $("timeline-empty").classList.toggle("hidden", !nothingLoaded);
  if (nothingLoaded && !$("timeline-empty").classList.contains("is-failed")) timelineEmptySays($("timeline-empty"));
  //: With nothing loaded there is no day to jump back to: Today sat alone over the empty card (L-timeline-3160).
  $("timeline-jump-today").classList.toggle("hidden", nothingLoaded);
  timelineBodyEmpty(!calendar && rows.length === 0);
  $("timeline-no-match").querySelector(".empty-title").textContent = timelineNothing(words);
  $("timeline-no-match").classList.toggle("hidden", calendar || nothingLoaded || rows.length > 0);
  $("timeline-scroll").classList.toggle("hidden", !calendar && rows.length === 0);
  $("tab-timeline").classList.toggle("is-calendar", calendar);
  $("timeline-feed").classList.toggle("hidden", table || calendar);
  $("timeline-table").classList.toggle("hidden", !table);
  $("timeline-calendar").classList.toggle("hidden", !calendar);
  // Selecting rows is the table's affordance: the feed has no tick boxes, and
  // offering the mode where it cannot be used is a control that does nothing.
  $("timeline-select-btn").classList.toggle("hidden", !table);
  $("timeline-print").classList.toggle("hidden", !calendar);
  syncTimelineSelectUi();
  //: The mode not drawn is emptied, not only hidden. Crossing the phone
  //: breakpoint switches the mode, and the hidden feed kept its rows beside
  //: the table's: every `.timeline-row` query (the keyboard walk, the tab
  //: order, the sweeps) then counted both, measured as 113 rows read as 226.
  if (calendar || table) timelineWindow.win?.stop();
  if (calendar) {
    $("timeline-table-body").replaceChildren();
    $("timeline-feed").replaceChildren();
    timelineCalendarCall("paintTimelineCalendar");
  } else if (table) {
    $("timeline-calendar").replaceChildren();
    $("timeline-feed").replaceChildren();
    paintTimelineTable(rows);
  } else {
    $("timeline-calendar").replaceChildren();
    $("timeline-table-body").replaceChildren();
    paintTimelineFeed(rows);
  }
  pageAside.timeline?.sync(rows);
}

function paintTimelineFeed(rows, picked = null, week = null) {
  const feed = $("timeline-feed");
  //: A phone's calendar (`picked`: the day its list begins at; `week`: the days it draws, each of them) is always read by the day.
  const scale = picked ? "day" : timelineResolvedScale();
  const density = TIMELINE_DENSITY[scale];
  //: B56: Auto names the bucket it chose, as the other Auto options do.
  if (!picked) $("timeline-scale").options[0].textContent = `Auto (${scale} now)`;
  feed.dataset.scale = scale;
  feed.dataset.density = density;
  feed.toggleAttribute("data-week", Boolean(week));
  timelineWindow.rows.begin(`${scale}|${timelineFilter}|${timelineRenders.asked?.text || ""}`, feed);
  feed.replaceChildren();
  newTimelineWindow(density);

  timelineRowElement.markDays(rows);
  // Buckets in the order the rows are in, so the grouping is one pass and the
  // feed's order is the array's order: the two cannot drift.
  const buckets = [];
  let current = null;
  for (const row of rows) {
    const key = timelineBucketKey(row.when, scale);
    if (!current || current.key !== key) {
      current = { key, rows: [] };
      buckets.push(current);
    }
    current.rows.push(row);
  }

  const unit = scale;
  //: "Items", not "notes": the feed holds documents, boards and reminders
  //: since Phase 4, and a count line that calls a reminder a note is the same
  //: small lie the response's `notes` key was telling until today.
  timelineCountLine.show(timelineRows.length, timelineUnitText(buckets.length, unit), rows);

  const fragment = document.createDocumentFragment();
  //: **Today's own day, whether or not anything is in it** (TIMELINE_PLAN
  //: Phase 4, WORLD_CLASS_PLAN D6). A journal whose today is missing until you
  //: have written something is a journal you have to go elsewhere to start, and
  //: the feed's newest header being a date three days ago is the reading that
  //: makes the tab feel out of date rather than empty. On every scale (L-timeline-16):
  //: an empty "this week" was not drawn, so the feed began at last week.
  //: The calendar's list begins at the picked day instead, drawn though it is empty, then the days that hold something.
  const todayKey = picked || timelineBucketKey(new Date(), "day");
  const showsToday = !timelineFilter && !$("timeline-search").value.trim() && timelineRangeHoldsToday();
  let newer = null;
  const ahead = picked || showsToday ? timelineAheadBuckets(buckets, todayKey, scale) : buckets;
  const inside = week ? week.map((key) => buckets.find((b) => b.key === key) || { key, rows: [] })
    : picked ? ahead.filter((b) => b.rows.length || b.key === picked).reverse() : ahead;
  for (const bucket of inside) {
    const gap = newer && !picked && timelineSpans.gapMarker(newer, bucket.key, scale);
    if (gap) fragment.appendChild(gap);
    fragment.appendChild(timelineBucketSection(bucket, scale, density, showsToday && scale === "day" && bucket.key === todayKey));
    newer = bucket.key;
  }
  feed.appendChild(fragment);
  timelineWindow.rows.end(feed, rows.map((row) => row.key));
  applyTimelineRowTabOrder();
}

//: Today's bucket and the one ahead (seven days, next week, next month) drawn
//: even when empty, newest first (INBOX 904 B72, L-timeline-16).
function timelineAheadBuckets(buckets, todayKey, scale = "day") {
  const all = [...buckets];
  const now = timelineBucketKey(new Date(`${todayKey}T00:00:00`), scale);
  const keys = [now];
  if (scale === "day") for (let n = 1; n <= 7; n += 1) keys.push(timelineDayShift(todayKey, n));
  if (scale === "week") keys.push(timelineDayShift(now, 7));
  if (scale === "month") keys.push(timelineDayShift(now, 32).slice(0, 8) + "01");
  for (const key of keys) if (!all.some((b) => b.key === key)) all.push({ key, rows: [] });
  return all.sort((a, b) => (a.key < b.key ? 1 : -1));
}



//: One bucket: its header, its rows, and, on today, the journal's own action.
function timelineBucketSection(bucket, scale, density, isToday = bucket.rows.length === 0) {
  const section = document.createElement("section");
  section.className = "timeline-bucket";
  section.dataset.bucket = bucket.key;
  //: An empty day ahead still moves the strip's window (INBOX 1316).
  if (!bucket.rows.length) {
    section.dataset.empty = "1";
    if (scale === "day") timelineWatchRow(section);
  }
  const head = document.createElement("h3");
  head.className = "timeline-bucket-head";
  const label = document.createElement("span");
  label.className = "timeline-bucket-label";
  label.textContent = timelineBucketLabel(bucket.key, scale);
  //: The heading's name is the day: its Add and Start buttons sit inside it and read as "Wed, Dec 9Add" otherwise.
  head.setAttribute("aria-label", label.textContent);
  const count = document.createElement("span");
  count.className = "muted timeline-bucket-count";
  count.textContent = `${bucket.rows.length}`;
  //: An empty bucket says so in words under its head ("Nothing written today
  //: yet."), so a lone "0" beside its button says it twice.
  if (bucket.rows.length) head.append(label, count);
  else head.append(label);
  //: **The action is on the day, and only when the day has none.** A "start
  //: today's note" button beside a today that already has one is a second way
  //: to make the same thing, and the second one would make a note whose first
  //: line is a date that is already taken.
  if (isToday && bucket.key === timelineBucketKey(new Date(), "day")) {
    const existing = timelineDailyNote(bucket.key, bucket.rows);
    head.appendChild(
      existing
        ? //: The button names the kind it found: "today's note" pointing at a
          //: document is a small lie, and the two are different things to open.
          smallButton(
            existing.kind === "document" ? "ph:calendar-dot Today's document" : "ph:calendar-dot Today's note",
            existing.kind === "document" ? "Open today's document" : "Open today's journal note",
            () => focusTimelineRow(existing.key)
          )
        : smallButton("ph:plus Start today's note", "Open a new note with today's date in the title", () =>
            startTodaysNote()
          )
    );
    //: At the head's end, where every other day shows its count (release).
    head.lastElementChild.classList.add("timeline-today-action");
  }
  const list = document.createElement("ul");
  list.className = "timeline-rows";
  section.append(head, list);
  timelineWindow.win.add(list, bucket.rows, () => timelineWindow.left-- > 0);
  //: A day ahead with nothing in it is its head and the calendar's Add.
  if (!bucket.rows.length && bucket.key > timelineBucketKey(new Date(), "day")) {
    head.appendChild(smallButton("ph:plus Add", "Add a reminder or an event on this day", () => timelineCalendarCall("timelineCalAdd", bucket.key)));
    head.lastElementChild.classList.add("timeline-today-action");
  } else if (!bucket.rows.length) {
    const empty = document.createElement("p");
    empty.className = "muted timeline-bucket-empty empty-line";
    //: Not "written": the feed files a note under the day it names, so today can be empty with notes written today.
    const today = bucket.key === timelineBucketKey(new Date(), "day");
    const which = { day: today ? "today" : "this day", week: "this week", month: "this month", year: "this year" }[scale] || "today";
    //: Pictures are off until asked for, so one kind missing is the default and not a filter.
    empty.textContent = `Nothing for ${which}${timelineKindChoice().length < TIMELINE_KINDS.length - 1 ? " in the kinds shown" : " yet"}.`;
    section.appendChild(empty);
  }
  return section;
}

//: **Any day's page, by the same rules as today's** (WORLD_CLASS_PLAN D6, the
//: calendar strip and the day pair in a daily note's head). A note first,
//: through the read-only `GET /entries/daily/{day}` (the writing half stays
//: unused here, see `startDayNote`), once `GET /entries/daily` says it is
//: there, then a document titled with the day, then
//: the composer with the day's title. The note lookup is by its heading and
//: not by where the Timeline places the row, because a note headed for a day
//: it was not written on sits on the day it was typed.
async function openDayPage(key) {
  //: Asked whether the day is written before it is read, so a day with no
  //: note is an answer and not a 404 in the console (`errors.js` counts those).
  const day = await apiJson(`/entries/daily?through=${key}&days=1`, { silent: true }).catch(() => null);
  const note = day?.days?.[0]?.written
    ? await apiJson(`/entries/daily/${key}`, { silent: true }).catch(() => null)
    : null;
  if (note?.id) {
    //: The dot comes from the server and the list from this page's last read: a note written since (on another device, or by the
    //: API) is not in it, and `flashEntry` would say "No such note." of a note that is there.
    if (!allEntries.some((entry) => entry.id === note.id)) await refreshEntries([note.id]);
    flashEntry(note.id);
    return;
  }
  const start = timelineDayShift(key, -1);
  const end = timelineDayShift(key, 1);
  const body = await apiJson(
    `/timeline?scale=day&kind=document&start=${start}T00:00:00Z&end=${end}T23:59:59Z`,
    { silent: true }
  ).catch(() => null);
  const existing = body ? timelineDailyNote(key, (body.rows || []).map(timelineRow)) : null;
  if (!existing) {
    startDayNote(key);
    return;
  }
  switchTab("documents");
  openDocument(Number(String(existing.key).split(":")[1]));
}


function startTodaysNote() {
  startDayNote(timelineBucketKey(new Date(), "day"));
}

function startDayNote(key) {
  const title = dailyNoteTitle(key);
  switchTab("notes");
  showNotesSection("capture");
  const titleBox = $("entry-title");
  const body = $("entry-content");
  //: Only into an empty box. Someone who pressed this with a half-written
  //: note in the composer wants the date, not their draft's title replaced,
  //: and the body is never touched for the same reason.
  if (titleBox && !titleBox.value.trim()) titleBox.value = title;
  //: The caret goes where the writing goes, after the section has been shown:
  //: `focus()` on a box inside a hidden panel does nothing at all.
  setTimeout(() => body?.focus(), 0);
}

//: **The calendar strip** (WORLD_CLASS_PLAN D6): the seven days ending at
//: `timelineStripEnd`, each saying whether the day has a page, one press from
//: showing it in the list; its page is the button beside the month. It is not in the dock: seven
//: buttons would have made the dock's row the seven-control ceiling's whole
//: budget, and a strip you scan is not a control you reach for. The
//: arrows walk a week at a time, past today only while something is ahead.
//:
//: Which days are written comes from `GET /entries/daily` (the notes, by their
//: heading, the endpoint written for exactly this) and from the Timeline for
//: documents titled with the day. A request that failed leaves the strip
//: drawn without dots rather than not drawn: the days are still pressable.
let timelineStripEnd = null;
const TIMELINE_STRIP_DAYS = 7;

//: Which days in `first`..`end` have a page: the notes, by their heading
//: (`GET /entries/daily`), and the documents titled with the day. One answer
//: for the strip and the month popover. Null when both requests failed, which
//: leaves the days drawn without dots rather than not drawn.
async function timelineDayPages(first, end) {
  const span = Math.round((new Date(`${end}T00:00:00`) - new Date(`${first}T00:00:00`)) / 86400000) + 1;
  const [notes, docs] = await Promise.all([
    apiJson(`/entries/daily?through=${end}&days=${span}`, { silent: true }).catch(() => null),
    apiJson(
      `/timeline?scale=day&kind=document&start=${timelineDayShift(first, -1)}T00:00:00Z&end=${timelineDayShift(end, 1)}T23:59:59Z`,
      { silent: true }
    ).catch(() => null),
  ]);
  if (!notes && !docs) return null;
  const written = new Set((notes?.days || []).filter((day) => day.written).map((day) => day.date));
  const docRows = docs ? (docs.rows || []).map(timelineRow) : [];
  return (key) => written.has(key) || !!timelineDailyNote(key, docRows);
}

//: A day's name for a screen reader and a tooltip, with whether it has a page (`null`: not known, so not said).
function timelineDayLabel(key, has) {
  const long = clockOptions.day(new Date(`${key}T00:00:00`), { weekday: "long", day: "numeric", month: "long" });
  const day = new Date(`${key}T00:00:00`);
  return {
    long,
    face: `${day.toLocaleDateString(undefined, { weekday: "short" })} ${day.getDate()}`,
    label: has === null ? long : `${long}, ${has ? "has a page" : "no page yet"}`,
  };
}

//: The run of days written, a badge beside the strip.
function timelineStreakPaint(journal) {
  const streak = $("timeline-streak");
  if (!streak) return;
  //: Hidden under two days: one day is not a run.
  const days = journal?.streak;
  const said = Number.isFinite(days) && days >= 2 ? `${nounCount(days, "day")} in a row` : "";
  //: A flame and the number are the phone's whole badge; the words stay for a reader and for the wide strip.
  streak.replaceChildren();
  if (said) {
    const flame = document.createElement("i");
    flame.className = "ph ph-flame timeline-streak-icon";
    flame.setAttribute("aria-hidden", "true");
    const count = document.createElement("b");
    count.className = "timeline-streak-n";
    count.setAttribute("aria-hidden", "true");
    count.textContent = String(days);
    const words = document.createElement("span");
    words.className = "timeline-streak-words";
    words.textContent = said;
    streak.append(flame, count, words);
  }
  streak.classList.toggle("hidden", !said);
}

//: A day to come with something on it says how much.
function timelineDayAhead(button, face, long) {
  const coming = timelineRows.filter((row) => timelineBucketKey(row.when, "day") === button.dataset.key).length;
  if (!coming) return;
  button.classList.add("is-written");
  button.setAttribute("aria-label", `${face}, ${long}, ${nounCount(coming, "thing")} ahead`);
}

//: The day pressed in the strip is marked, and its page (or today's) has the button beside the month: a press on a day
//: shows that day in the list, where it used to leave for a blank page on Notes (L-timeline-11155).
function timelineDayPicked(key) {
  timelineMonth.picked = key;
  for (const day of $("timeline-daystrip-days").children) day.setAttribute("aria-pressed", String(day.dataset.key === key));
  const today = timelineBucketKey(new Date(), "day");
  const of = key || today;
  const button = $("timeline-day-page");
  const act = timelineMonth.pages?.(of) === false ? "Start" : "Open";
  const { long, face } = timelineDayLabel(of, null);
  button.lastElementChild.textContent = of === today ? `${act} today's page` : `${act} page for ${face}`;
  button.title = `${act} the page for ${long}`;
  button.classList.toggle("is-picked", Boolean(key));
  button.onclick = () => openDayPage(of);
}

//: A day chosen, in the strip or in the month: marked, and the list goes to it.
function timelineShowDay(key) {
  timelineDayPicked(key);
  timelineCalendarCall("timelineCalendarOn", key, { feed: true });
}

async function renderTimelineDayStrip({ fresh = false } = {}) {
  const host = $("timeline-daystrip-days");
  if (!host) return;
  const today = timelineBucketKey(new Date(), "day");
  const last = timelineMonth.last();
  if (!timelineStripEnd) timelineStripEnd = today;
  if (timelineStripEnd > last) timelineStripEnd = last;
  const end = timelineStripEnd;
  const first = timelineDayShift(end, 1 - TIMELINE_STRIP_DAYS);
  if (fresh || timelineRenders.streak?.today !== today) {
    const asked = apiJson(`/entries/daily?through=${today}&days=366`, { silent: true }).catch(() => null);
    timelineRenders.streak = { today, asked };
  }
  //: The streak is asked through today over the endpoint's whole window, so a
  //: run longer than the strip's seven days is not cut to seven.
  const [hasPage, journal] = await Promise.all([
    timelineDayPages(first, end),
    timelineRenders.streak.asked,
  ]);
  if (journal === null) timelineRenders.streak = null; //: review of PR 222
  //: Stale answer: the person walked on while this was in flight.
  if (end !== timelineStripEnd) return;
  timelineStreakPaint(journal);
  const lastDay = new Date(`${end}T00:00:00`);
  const firstDay = new Date(`${first}T00:00:00`);
  const monthFormat = { month: "long", year: "numeric" };
  $("timeline-month-text").textContent =
    firstDay.getMonth() === lastDay.getMonth()
      ? lastDay.toLocaleDateString(undefined, monthFormat)
      : timelineMonthsText(firstDay, lastDay);
  $("timeline-days-later").disabled = end >= last;

  //: One Tab stop for the seven (INBOX 543): the day the focus is on, else
  //: today, else the last; the arrow keys walk them (`timelineDayKeys`).
  const inView = (key) => key && key >= first && key <= end;
  const held = host.contains(document.activeElement) ? document.activeElement.dataset.key : null;
  const stop = [timelineMonth.focus, held, today].find(inView) || end;
  host.replaceChildren();
  for (let offset = 1 - TIMELINE_STRIP_DAYS; offset <= 0; offset += 1) {
    const key = timelineDayShift(end, offset);
    const day = new Date(`${key}T00:00:00`);
    const has = hasPage ? hasPage(key) : null;
    const button = document.createElement("button");
    button.type = "button";
    button.className = "ghost small timeline-day";
    button.dataset.key = key;
    button.classList.toggle("is-written", !!has);
    button.classList.toggle("is-today", key === today);
    button.tabIndex = key === stop ? 0 : -1;
    if (key === today) button.setAttribute("aria-current", "date");
    const { long, face, label } = timelineDayLabel(key, has);
    //: The visible words ("Tue 13") open the name (WCAG 2.5.3, OPEN 1400);
    //: the long date follows for a screen reader.
    button.setAttribute("aria-label", `${face}, ${label}`);
    button.title = `Show ${long}`;
    if (key > today && !has) timelineDayAhead(button, face, long);
    const name = document.createElement("span");
    name.className = "timeline-day-name";
    //: A trailing space: the weekday and the number are read apart ("Fri 23").
    name.textContent = `${day.toLocaleDateString(undefined, { weekday: "short" })} `;
    const num = document.createElement("span");
    num.className = "timeline-day-num";
    num.textContent = String(day.getDate());
    const dot = document.createElement("span");
    dot.className = "timeline-day-dot";
    dot.setAttribute("aria-hidden", "true");
    button.append(name, num, dot);
    button.addEventListener("click", () => timelineShowDay(key));
    host.appendChild(button);
  }
  //: Known for the days in view only: past them the page is opened, which starts one that is not there.
  timelineMonth.pages = (key) => (hasPage && inView(key) ? hasPage(key) : null);
  timelineDayPicked(timelineMonth.picked);
  //: The arrow keys walked past an end: the focus stays on the day they reached.
  if (timelineMonth.focus || held) {
    host.querySelector(`[data-key="${stop}"]`)?.focus({ preventScroll: true });
    timelineMonth.focus = null;
  }
}

//: The strip's keys: left and right a day, Home and End the ends; past an end
//: the window walks a day (never past the last) and the focus stays on the edge.
function timelineDayKeys(event) {
  const current = event.target.closest?.(".timeline-day");
  const moves = { ArrowLeft: -1, ArrowRight: 1, Home: -7, End: 7 };
  if (!current || !(event.key in moves)) return;
  event.preventDefault();
  const days = [...$("timeline-daystrip-days").querySelectorAll(".timeline-day")];
  const at = days.indexOf(current);
  const to = event.key === "Home" ? 0 : event.key === "End" ? days.length - 1 : at + moves[event.key];
  if (days[to]) {
    for (const day of days) day.tabIndex = day === days[to] ? 0 : -1;
    days[to].focus();
    return;
  }
  const key = timelineDayShift(current.dataset.key, moves[event.key]);
  if (key > timelineMonth.last()) return;
  timelineStripEnd = timelineDayShift(timelineStripEnd, moves[event.key]);
  timelineMonth.focus = key;
  renderTimelineDayStrip();
}

//: **The month popover** (WORLD_CLASS_PLAN D6, "overflow into a month
//: popover"): the strip's month label opens a calendar of one month, so a day
//: past the seven is two presses away, not a week of arrows. It is the popover
//: tier (`wireHelpPopover`: lifted to the body, placed under its button with a
//: caret, closed by Escape, a press elsewhere or a second press), and what is
//: in it is its own. A day here moves the strip and the list to that day. Days after the last one with something on it are
//: not offered. The grid is a group of buttons with one Tab stop (roving), and
//: the arrow keys walk it: left and right a day, up and down a week, Home and
//: End the week's ends, Page Up and Page Down a month.
const timelineMonth = {
  shown: null,
  focus: null,
  picked: null,
  //: The last day there is: today, or the last one with something on it (L-general-4722: with six things ahead the strip
  //: stopped at today, so what is coming looked missing).
  last: () => timelineRows.reduce((last, row) => (row.when > new Date(`${last}T23:59:59`) ? timelineBucketKey(row.when, "day") : last), timelineBucketKey(new Date(), "day")),
};

function timelineMonthStart(key) {
  return `${key.slice(0, 7)}-01`;
}

function timelineMonthShift(month, delta) {
  const day = new Date(`${month}T00:00:00`);
  day.setMonth(day.getMonth() + delta, 1);
  return timelineBucketKey(day, "day");
}

//: The strip's last day, for a strip that shows `key`. The day sits a few days in from the right edge, so the days
//: around it show, unless that would pass the last one.
timelineMonth.endFor = (key) => {
  const [last, ahead] = [timelineMonth.last(), timelineDayShift(key, 3)];
  return ahead > last ? last : ahead;
};

function timelineJumpToDay(key) {
  timelineStripEnd = timelineMonth.endFor(key);
  closeHelpPopovers();
  renderTimelineDayStrip();
  timelineShowDay(key); //: it moved the strip alone, and the list stayed where it was (L-timeline-13250)
}

//: Built synchronously (the popover opens on it, so it is placed at its real
//: size); the dots arrive after, from the same endpoints the strip reads.
function renderTimelineMonthPop(month, focusKey) {
  const today = timelineBucketKey(new Date(), "day");
  timelineMonth.shown = month;
  const first = new Date(`${month}T00:00:00`);
  const dayCount = new Date(first.getFullYear(), first.getMonth() + 1, 0).getDate();
  const title = first.toLocaleDateString(undefined, { month: "long", year: "numeric" });
  $("timeline-month-title").textContent = title;
  $("timeline-month-next").disabled = timelineMonthShift(month, 1) > timelineMonth.last();
  const grid = $("timeline-month-grid");
  grid.setAttribute("aria-label", title);
  grid.replaceChildren();
  //: 2024-01-01 was a Monday: seven real weekday names in the user's language,
  //: Monday first like the Timeline's weeks.
  for (let i = 0; i < 7; i += 1) {
    const name = document.createElement("span");
    name.className = "timeline-monthpop-dow";
    name.setAttribute("aria-hidden", "true");
    name.textContent = new Date(2024, 0, 1 + i).toLocaleDateString(undefined, { weekday: "narrow" });
    grid.appendChild(name);
  }
  for (let i = (first.getDay() + 6) % 7; i > 0; i -= 1) grid.appendChild(document.createElement("span"));
  const stripEnd = timelineStripEnd || today;
  const stripFirst = timelineDayShift(stripEnd, 1 - TIMELINE_STRIP_DAYS);
  const ym = month.slice(0, 7);
  const stop = focusKey && focusKey.startsWith(ym) ? focusKey : today.startsWith(ym) ? today : `${ym}-01`;
  for (let n = 0; n < dayCount; n += 1) {
    const key = timelineDayShift(month, n);
    const button = document.createElement("button");
    button.type = "button";
    button.className = "ghost small timeline-monthday";
    button.dataset.key = key;
    button.textContent = String(n + 1);
    button.disabled = key > timelineMonth.last();
    button.classList.toggle("is-today", key === today);
    button.classList.toggle("is-in-strip", key >= stripFirst && key <= stripEnd);
    button.tabIndex = key === stop ? 0 : -1;
    button.setAttribute("aria-label", timelineDayLabel(key, false).long);
    button.addEventListener("click", () => timelineJumpToDay(key));
    grid.appendChild(button);
  }
  const lastKey = timelineDayShift(month, dayCount - 1);
  timelineDayPages(month, lastKey > today ? today : lastKey).then((hasPage) => {
    if (!hasPage || timelineMonth.shown !== month) return;
    for (const button of grid.querySelectorAll(".timeline-monthday")) {
      const has = hasPage(button.dataset.key);
      button.classList.toggle("is-written", has);
      button.setAttribute("aria-label", timelineDayLabel(button.dataset.key, has).label);
    }
  });
  const pop = $("timeline-month-pop");
  if (pop.classList.contains("help-popover")) placeHelpPopover(pop, $("timeline-month-btn"));
  if (focusKey) grid.querySelector(`[data-key="${focusKey}"]`)?.focus({ preventScroll: true });
}

function timelineMonthKeys(event) {
  const pop = $("timeline-month-pop");
  if (event.key === "Escape") {
    //: The document's own handler closes the popover; the focus goes back to
    //: the button that opened it, not to the page.
    $("timeline-month-btn").focus();
    return;
  }
  const current = document.activeElement?.closest?.(".timeline-monthday");
  if (!current || !pop.contains(current)) return;
  const key = current.dataset.key;
  const weekday = (new Date(`${key}T00:00:00`).getDay() + 6) % 7;
  const moves = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7, Home: -weekday, End: 6 - weekday };
  let target = null;
  if (event.key in moves) target = timelineDayShift(key, moves[event.key]);
  else if (event.key === "PageUp" || event.key === "PageDown") {
    const month = timelineMonthShift(timelineMonthStart(key), event.key === "PageUp" ? -1 : 1);
    const length = new Date(Number(month.slice(0, 4)), Number(month.slice(5, 7)), 0).getDate();
    target = `${month.slice(0, 8)}${String(Math.min(Number(key.slice(8)), length)).padStart(2, "0")}`;
  }
  if (!target) return;
  event.preventDefault();
  //: As far as the mouse reaches: the last day something is named, or today.
  if (target > timelineMonth.last()) target = timelineMonth.last();
  if (target.slice(0, 7) === key.slice(0, 7)) {
    for (const day of pop.querySelectorAll(".timeline-monthday")) day.tabIndex = day.dataset.key === target ? 0 : -1;
    pop.querySelector(`[data-key="${target}"]`)?.focus();
  } else renderTimelineMonthPop(timelineMonthStart(target), target);
}


// One Tab stop for the feed, kept on the row the reader was on. A repaint
// happens on every keystroke in the search box, and resetting the stop to the
// top of the feed each time takes the focus away mid-typing: the same reason
// `applyEntryListTabOrder` keeps the Notes list's stop where it was.
function applyTimelineRowTabOrder() {
  // Whichever view is showing: `.timeline-row` is the class both a feed row
  // and a table row wear, so the keyboard behaves the same in both.
  const rows = [...$("timeline-scroll").querySelectorAll(".timeline-row")];
  const current = document.activeElement;
  const keepKey = rows.find((row) => timelineRowStop(row) === current)?.dataset.key ?? null;
  for (const row of rows) {
    timelineRowStop(row).tabIndex = keepKey ? (row.dataset.key === keepKey ? 0 : -1) : -1;
  }
  if (!keepKey && rows.length) timelineRowStop(rows.find((row) => row.dataset.key === timelineRowElement.stopKey) || rows[0]).tabIndex = 0;
}

//: **A feed row is a list item holding one open button**, its title: the
//: Library's recipe (`.card-open`). As `li role=button` the list had no items
//: left and the row's own buttons sat inside a button (axe `list`, nested
//: interactive, L-ui-modernisation-498). The button is the row's Tab stop
//: and says whether the row is open; a table row is still its own stop.
function timelineRowStop(row) {
  return row?.querySelector?.(":scope > .timeline-row-main > .timeline-row-open") || row || null;
}
function timelineRowIsOpen(row) {
  return timelineRowStop(row)?.getAttribute("aria-expanded") === "true";
}
function timelineSetRowOpen(row, on) {
  timelineRowStop(row).setAttribute("aria-expanded", String(on));
  // The row's own mark, for its styles: `:has()` on every row of a feed is not free.
  if (row.tagName === "LI") row.toggleAttribute("data-open", on);
}

// A row. The order you read it in: what kind of thing this is and whether it
// is sitting on a date it only talks about, then what it is called, then the
// line under it, then the facts (category, tags) and the time.
//: **Three formatters, made once** (INBOX 400). `toLocaleTimeString` and
//: its two siblings build a new `Intl.DateTimeFormat` on every call, and a
//: row made two of them: profiled on a 300-row feed (`f2-prof.js`), 50ms of
//: the 62ms the feed took to build was this function's own time, nearly all
//: of it in those calls. A formatter made with the same locale and options
//: formats identically, so the text is unchanged.
const TIMELINE_ROW_TIME = clockOptions.formatter({ hour: "numeric", minute: "2-digit" });
const TIMELINE_ROW_DAY = clockOptions.days({ day: "numeric", month: "short" });
TIMELINE_ROW_DAY.named = clockOptions.days({ weekday: "short", day: "numeric", month: "short" });
const TIMELINE_ROW_WRITTEN = clockOptions.formatter({
  year: "numeric", month: "numeric", day: "numeric",
  hour: "numeric", minute: "numeric", second: "numeric",
});

//: What a row's date hovers as: the phrase it came from, or when it was written. `.name` keeps a long one as the description under a short title.
TIMELINE_ROW_FULL_DATE.hover = (row) =>
  row.until
    ? `“${row.phrase}” in this note meant ${TIMELINE_ROW_FULL_DATE.span(row.when, row.until)}. Written ${shortDate(row.writtenAt)}.`
    : row.placedBy === "mentioned"
      ? `“${row.phrase}” in this note meant ${TIMELINE_ROW_FULL_DATE.format(row.when)}. Written ${shortDate(row.writtenAt)}.`
      : row.placedBy === "meeting"
        ? `A meeting on ${TIMELINE_ROW_FULL_DATE.format(row.when)}. Written ${shortDate(row.writtenAt)}.`
        : `Written ${TIMELINE_ROW_WRITTEN.format(new Date(row.writtenAt))}`;

TIMELINE_ROW_FULL_DATE.name = (el, row, hover = TIMELINE_ROW_FULL_DATE.hover(row)) => {
  el.title = hover.length <= 40 ? hover : row.placedBy === "meeting" ? "Meeting date" : row.placedBy === "mentioned" || row.until ? "Date this note meant" : "When it was written";
  if (hover.length > 40) el.setAttribute("aria-description", hover);
};

//: A row's date column (`timelineRowElement.when`, `.markDays`) is in timeline-rows.js.
function timelineRowElement(row, density) {
  const li = document.createElement("li");
  li.className = "timeline-row";
  li.dataset.id = row.id;
  li.dataset.key = row.key;
  li.dataset.kind = row.kind;
  if (row.kind === "note") li.dataset.noteId = row.id;
  if (row.placedBy === "mentioned" || row.placedBy === "meeting") li.dataset.placed = row.placedBy;
  if (row.pinned) li.dataset.pinned = "1";
  //: **Reachable by keyboard, on the app's own recipe for a list.** The SVG
  //: view had 0 focusable notes; the Notes list has a *roving* tab stop
  //: (`applyEntryListTabOrder`): one row in the page's Tab order, arrows to
  //: move between rows. Forty-eight Tab stops in one feed would be the other
  //: failure, and it is not what the rest of the app does. The stop is the
  //: title, a button (`timelineRowStop`): `aria-expanded` on it says what
  //: Enter will do here.

  const mark = timelineRowElement.kindMark(row);

  const main = document.createElement("span");
  main.className = "timeline-row-main";
  const title = document.createElement("button");
  title.type = "button";
  title.className = "timeline-row-title timeline-row-open";
  title.tabIndex = -1;
  title.setAttribute("aria-expanded", "false");
  title.dir = "auto"; // L-general-479
  //: Through the app's preview cleaner, as every other list does: a title or
  //: snippet that holds a wiki link showed its raw `[[...]]` here (and a
  //: heading its `#`), the one list in the app that printed markup.
  const plainTitle = notePreviewText(row.title);
  title.textContent = plainTitle;
  // One native tooltip for the full title, because the ellipsis is the only
  // other escape hatch and the text is already plain.
  title.title = plainTitle;
  main.appendChild(title);
  if (row.snippet && (density === "full" || row.named)) {
    const snippet = document.createElement("span");
    snippet.className = "timeline-row-snippet";
    snippet.dir = "auto";
    snippet.textContent = notePreviewText(row.snippet);
    //: Cut with an ellipsis like the title beside it, so it carries the same
    //: tooltip (audit 2026-10-05, FE-19: 250 snippets truncated with none).
    snippet.title = snippet.textContent;
    main.appendChild(snippet);
  }

  const meta = document.createElement("span");
  meta.className = "timeline-row-meta";
  const clock = timelineRowElement.clock(row, density);
  if (clock) meta.append(clock);
  if (density !== "dense") {
    // The note row's own chips (`chip()`), not a second chip recipe for the
    // same facts: a tag should look the same here as in the Notes list.
    //: **Which word is the category and which are tags.** Flattened to
    //: muted text in the first de-vibecoding pass, a row's facts read as one
    //: run of words ("Uncategorised personal health"), the owner's "missing
    //: distinguishing between titles that used to be badges". They take the
    //: note meta row's grammar now, so the three surfaces agree: the
    //: category leads with its colour dot in ink, a tag reads #tag, and an
    //: unset category is left out rather than printed on every row.
    if (row.category && row.category !== "Uncategorised") {
      const cat = chip(row.category, "category");
      paintCategoryDot(cat, row.category);
      meta.appendChild(cat);
    }
    for (const tag of row.tags.slice(0, density === "full" ? 3 : 2)) {
      meta.appendChild(chip(tag, "tag hashtag"));
    }
  }
  li.append(mark, timelineRowElement.when(row, density), main, meta);

  // A row that continues another says so and goes there (decision 5's one
  // surviving thread affordance). Only where there is room to say it.
  //: A continuing row branches off the spine (L-world-class-176); the map is keyed "note:5".
  const parent = row.parentId ? timelineById.get(`note:${row.parentId}`) : null;
  if (parent) li.dataset.branch = "1";
  if (density === "full" && parent) {
    const link = document.createElement("button");
    link.type = "button";
    link.className = "ghost small timeline-row-thread";
    setLabel(link, `ph:arrow-bend-up-left ${parent.title}`);
    link.title = `Continues “${parent.title}”`;
    link.addEventListener("click", (event) => {
      event.stopPropagation();
      focusTimelineRow(parent.key);
    });
    main.appendChild(link);
  }

  li.addEventListener("click", (event) => {
    // The same "don't swallow a click meant for something else" guard the
    // Notes list's own row handler uses.
    const inner = event.target.closest("a, button, input, textarea, .chip, img");
    if (inner && inner !== title) return;
    // A text selection, not a click. Enter and Space on the title arrive as a click with no detail.
    if (event.detail && window.getSelection()?.toString()) return;
    toggleTimelineRow(li, row);
  });
  timelineWatchRow(li);
  return li;
}

// Focus, and scroll into view without walking every scrolling ancestor:
// `scrollIntoView` takes the page with it (DESIGN.md's rule for a list that
// says where you are), and the feed is a box inside a card.
function focusTimelineRow(key) {
  const row = timelineRowByKey(key);
  if (!row) return;
  const box = $("timeline-scroll");
  const offset = row.getBoundingClientRect().top - box.getBoundingClientRect().top;
  box.scrollTop += offset - box.clientHeight / 3;
  for (const other of $("timeline-scroll").querySelectorAll(".timeline-row")) timelineRowStop(other).tabIndex = -1;
  const stop = timelineRowStop(row);
  stop.tabIndex = 0;
  stop.focus();
}

//: **Open in place**, which is what replaced the popup (decision 8). The popup
//: was positioned by hand against two different offset parents, clamped
//: itself, re-placed itself on every image that loaded, and could only ever
//: show one note: the row opens underneath itself instead, stays where the
//: reader's eye already is, and keeps its place in the keyboard order.
//:
//: One at a time, the same rule the app's popovers follow, so the feed never
//: becomes a wall of open notes.
//:
//: TIMELINE_PLAN decision 8 names "the app's split panel (the same one Notes
//: uses)". There is no such panel: Notes opens a note by expanding the row it
//: is already in (`expandedRows`, `entryItem`). This is that affordance, built
//: on the same idea, and the plan's wording is the thing that is out of date.
function toggleTimelineRow(el, row, { still = false } = {}) {
  if (timelineRowIsOpen(el)) {
    closeTimelineRow(el);
    return;
  }
  if (timelineOpenKey !== null) {
    const open = $("timeline-scroll").querySelector(`.timeline-row[data-key="${CSS.escape(timelineOpenKey)}"]`);
    if (open && timelineRowIsOpen(open)) closeTimelineRow(open);
  }
  timelineOpenKey = row.key;
  timelineSetRowOpen(el, true);
  if (pageAside.timeline?.open(row)) return; // beside the feed on a wide window (timeline-aside.js)
  // A table row cannot hold a block: its detail is a row of its own with one
  // cell across every column (`openTimelineTableDetail`). Everything inside
  // that cell is what the feed builds, from the same function.
  const show = () => still || !timelineRowIsOpen(el) || timelineRowInView(el);
  if (el.tagName === "TR") {
    openTimelineTableDetail(el, row).then(show);
    return;
  }
  const detail = document.createElement("div");
  detail.className = "timeline-row-detail";
  el.appendChild(detail);
  openTimelineRowDetail(detail, row).then(show);
}

//: A row opened near the window's foot is brought up until its detail is in view, or the row stands at the top.
function timelineRowInView(el) {
  const box = $("timeline-scroll").getBoundingClientRect();
  const last = el.tagName === "TR" ? el.nextElementSibling || el : el;
  //: The window's own foot too: on a phone the box runs on under the tab bar.
  const nav = $("tab-bar").getBoundingClientRect();
  const foot = Math.min(box.bottom, nav.top > box.top ? nav.top : innerHeight);
  const head = $("timeline-feed").querySelector(".timeline-bucket-head")?.offsetHeight || 0;
  const by = Math.min(last.getBoundingClientRect().bottom + 8 - foot, el.getBoundingClientRect().top - box.top - head);
  if (by > 0) $("timeline-scroll").scrollBy({ top: by, behavior: reducedMotionWanted() ? "auto" : "smooth" });
}

function closeTimelineRow(el) {
  timelineSetRowOpen(el, false);
  if (el.tagName === "TR") {
    const next = el.nextElementSibling;
    if (next && next.classList.contains("timeline-detail-row")) next.remove();
  } else {
    el.querySelector(".timeline-row-detail")?.remove();
  }
  if (timelineOpenKey === el.dataset.key) timelineOpenKey = null;
}

//: A row's detail is a lazy file (timeline-detail.js): most reads of the
//: feed open no row, and the boot scripts are at their budget.
function openTimelineRowDetail(detail, row, beside = false) {
  //: Named in full: the frozen build's smoke reads the literal paths.
  return Promise.all([lazyScript("/js/notes-list-late.js"), lazyScript("/js/timeline-detail.js")]).then((ok) => ok.every(Boolean) && timelineRowDetail(detail, row, beside));
}


//: **Zoom the dates, not the page** (TIMELINE_PLAN section 8, Apple and
//: Google Photos): Ctrl and the wheel, or a trackpad pinch (which Chromium
//: and the desktop window report as a wheel with `ctrlKey`), steps the bucket,
//: in to a finer one and out to a coarser. One step per gesture: the deltas
//: add up to TIMELINE_ZOOM_STEP before the scale moves and the sum starts
//: again, and a pause of TIMELINE_ZOOM_GAP ends a gesture, so one notch of a
//: wheel is one step and a pinch's stream of small deltas is not four.
const TIMELINE_ZOOM_STEP = 50;
const TIMELINE_ZOOM_GAP = 350;
const timelineZoom = { sum: 0, at: 0, stepped: false };


//: One step finer (-1) or coarser (+1) from the scale on screen (Auto resolves
//: to the one it chose first). The row at the top of the list stays at the
//: top: a zoom that throws the reader to the newest day loses their place.
function timelineStepScale(delta) {
  const from = timelineResolvedScale();
  const at = TIMELINE_SCALES.indexOf(from);
  const to = TIMELINE_SCALES[Math.max(0, Math.min(TIMELINE_SCALES.length - 1, at + delta))];
  if (to === from) {
    announce(delta < 0 ? "Already grouped by day." : "Already grouped by year.");
    return false;
  }
  const box = $("timeline-scroll");
  const top = box.getBoundingClientRect().top;
  //: The row with focus when there is one (a + pressed on it), else the first
  //: row in view; it keeps its place on screen through the repaint.
  const focused = document.activeElement?.closest?.(".timeline-row");
  const anchor = focused && box.contains(focused)
    ? focused
    : timelineRowEls().find((el) => el.getBoundingClientRect().bottom > top);
  const key = anchor?.dataset.key;
  const was = anchor ? anchor.getBoundingClientRect().top : top;
  const select = $("timeline-scale");
  select.value = to;
  select.dispatchEvent(new Event("change", { bubbles: true }));
  const again = timelineRowByKey(key);
  if (again) {
    box.scrollTop += again.getBoundingClientRect().top - was;
    if (focused) timelineRowStop(again).focus({ preventScroll: true });
  }
  announce(`Grouped by ${to}.`);
  return true;
}

const TIMELINE_SCRUBBER_SLOTS = 120;
const TIMELINE_SCRUBBER_HEIGHT = 1000; // the viewBox's own units

// The range the strip spans, newest at the top, as milliseconds. Kept for
// the density it was worked out from (a new fetch replaces the object):
// every scroll frame asks for it, and parsing a date per day in the range on
// each was 24ms of a thousand-note scroll (libtl-0926).
let timelineSpanCache = { density: null, span: null };
//: Up to the newest row too (INBOX 1316): the window pinned at the strip's
//: top while the feed scrolled on into the future,
function timelineDensitySpan() {
  //: and a week past today, the empty days the feed draws ahead.
  const head = Math.max(timelineRows[0]?.when.getTime() || 0, new Date().setHours(0, 0, 0, 0) + 7 * 864e5);
  if (timelineSpanCache.density === timelineDensity && timelineSpanCache.head === head) return timelineSpanCache.span;
  const span = timelineDensitySpanOf(timelineDensity, head);
  timelineSpanCache = { density: timelineDensity, head, span };
  return span;
}


//: The timeline's gap lines and its brushed span (L-timeline-1, L-timeline-2),
//: one name in the shared scope rather than four (the global-scope ratchet).
const timelineSpans = {
  //: **A run of empty weeks says so** (L-timeline-1, ANALYSIS 1190). Two
  //: sections three weeks apart read as neighbours; the gap between them is the
  //: part of the year a reader most wants to fill in. A week or more with
  //: nothing, on the day and week scales only (a month bucket is too coarse to
  //: name a gap in). `first` is the first empty day, the page the button opens.
  gap(newerKey, olderKey, scale) {
    if (scale !== "day" && scale !== "week") return null;
    const step = scale === "week" ? 7 : 1;
    const first = timelineDayShift(olderKey, step);
    const days = Math.round((new Date(`${newerKey}T00:00:00`) - new Date(`${first}T00:00:00`)) / 86400000);
    return days >= 7 ? { days, first } : null;
  },
  //: The line between two sections, or null. Not under a filter or a search,
  //: where an empty week only means nothing matched. The button is
  //: `openDayPage`: the composer for that day, nothing saved until Save.
  gapMarker(newerKey, olderKey, scale) {
    if (timelineFilter || $("timeline-search").value.trim()) return null;
    const gap = timelineSpans.gap(newerKey, olderKey, scale);
    if (!gap || gap.first >= timelineBucketKey(new Date(), "day")) return null;
    const marker = document.createElement("div");
    marker.className = "timeline-gap";
    marker.dataset.gapFirst = gap.first;
    const line = document.createElement("span");
    line.className = "muted";
    line.textContent = gap.days < 14 ? `Nothing written for ${nounCount(gap.days, "day")}` : `Nothing written for ${nounCount(Math.floor(gap.days / 7), "week")}`;
    const long = new Date(`${gap.first}T00:00:00`).toLocaleDateString(undefined, { day: "numeric", month: "long", year: "numeric" });
    const start = smallButton("ph:question What happened here?", `Start a page for ${long}`, () => openDayPage(gap.first));
    start.tabIndex = -1; //: the arrows reach it (`timelineRowKeys`)
    marker.append(line, start);
    return marker;
  },
  //: **A brush on the strip** (L-timeline-2, ANALYSIS 1186): Shift and a drag
  //: marks a stretch of the strip, and its days are the span the sheet reads.
  //: The top of the strip is the newest day, so whichever way the drag ran the
  //: lower edge is the start. A press that hardly moved is the plain click's
  //: jump, not a span of one pixel (under 4px).
  fromBrush(y0, y1, box, span) {
    if (!span || Math.abs(y1 - y0) < 4) return null;
    const at = (y) => span.newest - Math.min(1, Math.max(0, (y - box.top) / Math.max(box.height, 1))) * span.width;
    const key = (time) => timelineBucketKey(new Date(time), "day");
    return { start: key(at(Math.max(y0, y1))), end: key(at(Math.min(y0, y1))) };
  },
  //: The brush is a mouse gesture and the strip is hidden on a phone, so
  //: Options, Review some days asks for the two days on the sheet recipe:
  //: the keyboard's and the phone's way to the same review. The last week
  //: is filled in; From after To is turned round rather than refused.
  ask() {
    const key = (offset) => timelineBucketKey(new Date(Date.now() - offset * 86400000), "day");
    openSheet({
      label: "Review some days",
      sub: "What you wrote between two days, with the notes beside it.",
      name: "timeline-span-ask",
      build: (card, close) => {
        card.classList.add("inbox-card");
        const body = document.createElement("div");
        body.className = "inbox-body";
        const field = (label, id, value) => {
          const row = document.createElement("div");
          row.className = "prop-row";
          const name = Object.assign(document.createElement("label"), { className: "prop-key muted", textContent: label, htmlFor: id });
          const input = Object.assign(document.createElement("input"), { type: "date", id, value, className: "prop-value" });
          row.append(name, input);
          body.appendChild(row);
          return input;
        };
        const from = field("From", "timeline-span-from", key(6));
        const to = field("To", "timeline-span-to", key(0));
        //: A model says the review when one runs, which takes seconds: the
        //: button waits busy (DESIGN.md's spinner recipe) and the sheet closes
        //: as the review opens.
        const go = async () => {
          if (!from.value || !to.value || review.disabled) return;
          const [start, end] = [from.value, to.value].sort();
          setBusy(review, true, "Reading…");
          await timelineSpans.open(start, end);
          setBusy(review, false);
          close();
        };
        for (const input of [from, to]) input.addEventListener("keydown", (event) => event.key === "Enter" && (event.preventDefault(), go()));
        const actions = document.createElement("div");
        actions.className = "row right space-dialog-actions";
        const cancel = smallButton("Cancel", "Close without reviewing", close, false);
        cancel.className = "ghost small";
        const review = smallButton("ph:magnifying-glass Review", "Review what you wrote in these days", () => go(), false);
        review.className = "accent small";
        actions.append(cancel, review);
        card.append(body, actions);
      },
    });
  },
  //: The brushed span on the sheet recipe: the composed review (no model,
  //: `/timeline/digest`) with the span's notes listed beside it, each one a
  //: connection row that opens the note. Nothing is written.
  async open(start, end) {
    //: The rows are connections.js's (lazy, the Connections sheet's own bundle).
    const [body] = await Promise.all([
      apiJson(`/timeline/digest?start=${start}&end=${end}`).catch(() => null),
      ensureModule("connections"),
    ]);
    if (!body) return;
    const day = (key) => new Date(`${key}T00:00:00`).toLocaleDateString(undefined, { day: "numeric", month: "long", year: "numeric" });
    openSheet({
      label: start === end ? day(start) : `${day(start)} to ${day(end)}`,
      sub: body.notes.length + (body.more || 0) === 1 ? "One note in these days." : `${nounCount(body.notes.length + (body.more || 0), "note")} in these days.`,
      name: "timeline-span",
      build: (card, close) => {
        card.classList.add("inbox-card");
        const grid = document.createElement("div");
        grid.className = "timeline-span-body";
        const said = document.createElement("div");
        said.className = "timeline-span-review";
        renderMarkdown(said, body.text);
        const notes = document.createElement("div");
        notes.className = "timeline-span-notes";
        notes.setAttribute("role", "list");
        notes.setAttribute("aria-label", "Notes in these days");
        for (const note of body.notes) {
          const row = connectionRowEl("ph:note", note.title, `Open ${note.title}`, { fact: day(note.day), category: note.category }, () => {
            close();
            flashEntry(note.id);
          });
          row.setAttribute("role", "listitem");
          notes.appendChild(row);
        }
        grid.append(said, notes);
        card.appendChild(grid);
      },
    });
  },
};

//: The Timeline tab's arrival (navigation-tabs.js), here so the tab's first press loads this file through one
//: stand-in (L-general-153). Match the saved bucket choice on arrival, not only on change: a notebook left on
//: Month that comes back on Auto is a control that lies about the feed beside it; the same for which view.
function openTimelineTab() {
  $("timeline-scale").value = timelineScaleChoice();
  syncTimelineViewSeg();
  //: **A warm visit with nothing new keeps its rows** (L-general-506: seven
  //: requests and every row rebuilt per visit). The same range, the same notes
  //: (a write here empties `shown`; one elsewhere moves the notes' stamp) and
  //: under a minute old: the feed on screen is the answer.
  const shown = timelineRenders.shown;
  const key = timelineRenders.key();
  if (shown && shown.key === key && Date.now() - shown.at < 60_000 && timelineRows.length) return;
  timelineRenders.shown = { key, at: Date.now() };
  return renderTimeline();
}
