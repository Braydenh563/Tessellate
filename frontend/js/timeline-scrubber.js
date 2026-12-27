// timeline-scrubber.js: timeline scrubber and window drawing, out of timeline.js (L-world-class-914 size cap).
// Classic script, loaded right after timeline.js, so top-level order is unchanged. Wrapped whole: only the functions other files call go on window.
(() => {

  //: The strip itself is drawn by the lazy labels file (`drawTimelineStrip`,
  //: timeline-ticks.js), which the strip always needed anyway.
  function drawTimelineScrubber() {
    lazyScript("/js/timeline-ticks.js").then((ok) => ok && drawTimelineStrip());
  }

  //: Where the reader is, as a band on the strip. Taken from the rows actually
  //: on screen rather than from `scrollTop / scrollHeight`, because the feed is
  //: linear in *rows* and the strip is linear in *time*: a fortnight of daily
  //: writing and a quiet year take the same scroll distance per note, and a
  //: marker computed from the scroll would drift further from the truth the more
  //: uneven the notebook is, which is exactly the notebook this strip is for.
  //: The rows that intersect the scroll box, kept by an observer rather than
  //: found by hit tests (`drawTimelineWindow`). Watched as each row is built,
  //: forgotten when a repaint throws the rows away.
  const timelineOnScreen = new Set();
  let timelineRowObserver = null;
  function timelineWatchRow(el) {
    timelineRowObserver ||= new IntersectionObserver((entries) => {
      for (const entry of entries) {
        if (entry.isIntersecting && entry.target.isConnected) timelineOnScreen.add(entry.target);
        else timelineOnScreen.delete(entry.target);
      }
      drawTimelineWindow();
    }, { root: $("timeline-scroll") });
    timelineRowObserver.observe(el);
  }
  function timelineForgetRows() {
    timelineRowObserver?.disconnect();
    timelineOnScreen.clear();
  }

  function drawTimelineWindow() {
    const strip = $("timeline-scrubber");
    if (strip.classList.contains("hidden")) return;
    const span = timelineDensitySpan();
    if (!span) return;
    //: **The rows on screen, from what the browser already knows** (libtl-0926). Up to sixteen `elementFromPoint`
    //: probes a frame (a sticky header or the gap between two density columns hides a row from one probe) each laid
    //: the page out after a scroll: 35 layouts a second on a thousand-note feed. An observer is told which rows cross
    //: the box's edges after the browser's own layout; the newest and oldest are the window's two ends.
    let top = null;
    let bottom = null;
    for (const el of timelineOnScreen) {
      if (!el.isConnected) {
        timelineOnScreen.delete(el);
        continue;
      }
      const at = el.dataset.empty ? new Date(`${el.dataset.bucket}T00:00:00`) : timelineById.get(el.dataset.key)?.when;
      if (!at) continue;
      const t = at.getTime();
      if (top === null || t > top) top = t;
      if (bottom === null || t < bottom) bottom = t;
    }
    top ??= span.newest;
    bottom ??= top;
    const y = (moment) =>
      Math.min(1, Math.max(0, (span.newest - moment) / span.width)) * TIMELINE_SCRUBBER_HEIGHT;
    const from = y(top);
    const to = y(bottom);
    const window_ = $("timeline-scrubber-window");
    // A floor of 6 units, or a window over one busy day is a hairline nobody can see or aim at. Written only when it
    // moves by half a unit or more; a scroll inside one bucket does not move it at all (libtl-0926).
    const yNew = Math.round(Math.min(from, to) * 2) / 2;
    const hNew = Math.round(Math.max(6, Math.abs(to - from)) * 2) / 2;
    const place = `translateY(${yNew / 10}%) scaleY(${hNew / TIMELINE_SCRUBBER_HEIGHT})`;
    if (window_.dataset.y !== String(yNew) || window_.style.transform !== place) {
      window_.dataset.y = String(yNew);
      window_.style.transform = place;
    }
  }

  //: Click or drag to go there. The strip is linear in time, so a position on it
  //: is a moment; the row to land on is the first one at or before that moment,
  //: which is a binary search over the array (it is sorted newest first and can
  //: hold thousands of rows).
  function timelineScrubTo(clientY) {
    const span = timelineDensitySpan();
    if (!span) return;
    const box = $("timeline-scrubber").getBoundingClientRect();
    const fraction = Math.min(1, Math.max(0, (clientY - box.top) / Math.max(box.height, 1)));
    const target = span.newest - fraction * span.width;
    const rows = timelineVisibleRows();
    if (!rows.length) return;
    let low = 0;
    let high = rows.length - 1;
    while (low < high) {
      const mid = Math.floor((low + high) / 2);
      if (rows[mid].when.getTime() <= target) high = mid;
      else low = mid + 1;
    }
    const row = rows[low];
    // Past the end of what is loaded: go to the end and ask for the next page,
    // which is what a reader dragging into the older half is asking for.
    if (row.when.getTime() > target && timelineNextCursor) {
      const box2 = $("timeline-scroll");
      box2.scrollTop = box2.scrollHeight;
      timelineLoadMore();
      return;
    }
    focusTimelineRow(row.key);
    drawTimelineWindow();
  }

  //: **The table** (TIMELINE_PLAN Phase 2, decision 6). The same rows the feed
  //: draws, in the shape you want when the question is "which of these" rather
  //: than "what happened then": every column at once, sortable, and several rows
  //: at a time. It is a real `<table>`, so the columns are a header row a screen
  //: reader announces, the sort lives on the header cells where a person looks
  //: for it, and `aria-sort` says which way round it is.
  //:
  //: Switching views is a repaint of the array, never a fetch: the two views
  //: cannot disagree about what a search matched, because they read the same
  //: `timelineVisibleRows()`.
  function timelineViewMode() {
    const stored = prefs.get("timeline-view", null);
    if (stored === "table" || stored === "feed" || stored === "calendar") return stored;
    //: **A phone opens the timeline as the table** (UI_MODERNISATION_PLAN
    //: Phase 11 item 8): the feed's two-column ribbon is a desktop's shape,
    //: and the table is one row per event at any width. A choice made on
    //: either surface still wins.
    //: The blend's feed is one line a day at any width, so it opens as that.
    return document.documentElement.dataset.design !== "blend" && window.matchMedia("(max-width: 599.98px)").matches ? "table" : "feed";
  }

  // The columns, in the order decision 6 sets them out, with how each one sorts.
  // `kind` and the counts are the reason this is a table at all: they are facts
  // about a note that a feed row has no room for.
  const TIMELINE_COLUMNS = [
    { key: "when", label: "Date", type: "time" },
    { key: "title", label: "Title", type: "text" },
    { key: "kind", label: "Kind", type: "text" },
    { key: "category", label: "Category", type: "text" },
    { key: "space", label: "Space", type: "text" },
    { key: "tags", label: "Tags", type: "text" },
    { key: "words", label: "Words", type: "number" },
    { key: "links", label: "Links", type: "number" },
  ];

  // Newest first is the timeline's own order, so it is the table's default too.
  let timelineSort = { key: "when", dir: "desc" };

  function timelineSortValue(row, key) {
    if (key === "when") return row.when.getTime();
    if (key === "tags") return row.tags.join(", ");
    //: The same word the cell shows, or the column sorts by one string and
    //: displays another: a document sorted as "Note" and shown as "Document" is
    //: a column that looks broken (`timelinetable.js` caught exactly that).
    if (key === "kind") return timelineKindName(row);
    if (key === "words" || key === "links") return row[key];
    return row[key] || "";
  }

  function timelineSortedRows(rows) {
    const { key, dir } = timelineSort;
    const column = TIMELINE_COLUMNS.find((c) => c.key === key) || TIMELINE_COLUMNS[0];
    const sign = dir === "asc" ? 1 : -1;
    return [...rows].sort((a, b) => {
      const left = timelineSortValue(a, key);
      const right = timelineSortValue(b, key);
      // A column the endpoint has not filled in yet (`words` and `links` are
      // null on an old payload) sorts last in both directions rather than
      // pretending to be zero, which would put every unknown note at one end and
      // read as a fact.
      if (left === null || left === undefined) return 1;
      if (right === null || right === undefined) return -1;
      if (column.type === "text") return sign * String(left).localeCompare(String(right));
      return sign * (left - right);
    });
  }

  function paintTimelineTable(rows) {
    const body = $("timeline-table-body");
    body.replaceChildren();
    const column = TIMELINE_COLUMNS.find((c) => c.key === timelineSort.key);
    timelineCountLine.show(timelineRows.length, `by ${(column ? column.label : "date").toLowerCase()}`, rows);
    const sorted = timelineSortedRows(rows);
    const win = newTimelineWindow("table");
    win.add(body, sorted, (row, i) => i < TIMELINE_ROWS_BUILT_FIRST);
    //: No other year on the page: the Date column can be narrow (06-timeline-dialogs.css).
    $("timeline-table").classList.toggle("timeline-one-space", new Set(sorted.map((row) => row.space || "")).size < 2);
    $("timeline-table").classList.toggle("timeline-this-year", sorted.every((row) => row.when.getFullYear() === new Date().getFullYear()));

    // The head says what it is sorted by, to the eye and to a screen reader.
    for (const button of $("timeline-table-head").querySelectorAll(".timeline-sort")) {
      const on = button.dataset.sort === timelineSort.key;
      button.classList.toggle("is-on", on);
      button.closest("th").setAttribute(
        "aria-sort",
        on ? (timelineSort.dir === "asc" ? "ascending" : "descending") : "none"
      );
    }
    for (const cell of document.querySelectorAll(".timeline-col-select")) {
      cell.classList.toggle("hidden", !selectMode);
    }
    syncTimelineDetailSpans();
    applyTimelineRowTabOrder();
  }

  //: **How many columns the table is actually drawing.** The tick column is
  //: `.hidden` unless the selection mode is on (`timelineTableRow` below), so the
  //: count is not `TIMELINE_COLUMNS.length + 1`: it is that, less the column that
  //: is not there.
  function timelineTableColumnCount() {
    //: The columns drawn, not the columns there are: a narrow window hides up to
    //: four and one space hides its own, and a span past the last drawn column is
    //: the same phantom share as below.
    return [...$("timeline-table-head").querySelectorAll("th")].filter((th) => th.offsetWidth).length || TIMELINE_COLUMNS.length;
  }

  //: **And the open detail row spans exactly that many, never one more.**
  //:
  //: Reported as "the timeline table view shrinks horizontally when opening a
  //: note row" (INBOX 279). The detail was already a row of the table rather than
  //: a sibling pane, so nothing was reflowing the card: what shrank was the one
  //: column that has no width of its own. `table-layout: fixed` gives every
  //: auto-width column an equal share of what the sized columns leave, and a
  //: `colSpan` one past the last real column invents a tenth, auto-width column
  //: for the share to be split with. Measured at three widths with the second row
  //: opened, the Title column went 1032 to 516 at 1930, 702 to 351 at 1600 and
  //: 542 to 271 at 1440: exactly half, every time, with the other half drawn as
  //: empty space past the last header.
  //:
  //: Called from the paint (which is also where the tick column is shown and
  //: hidden) as well as from the opener, so turning the selection mode on under
  //: an open row re-spans it rather than leaving it a column short.
  function syncTimelineDetailSpans() {
    //: Counting reads the layout of rows just built: owed only while a row is open.
    const cells = document.querySelectorAll(".timeline-detail-row > td");
    const span = cells.length ? timelineTableColumnCount() : 0;
    for (const cell of cells) {
      if (cell.colSpan !== span) cell.colSpan = span;
    }
  }

  //: **The kind's marker, one builder for the feed rail and the table** (LEDGER
  //: L485: the table said "Note" for a meeting until it wore the feed's mark).
  //: A property of the row builder, not a global of its own (the scope ratchet).
  timelineRowElement.kindMark = function timelineKindMark(row) {
    const mark = document.createElement("span");
    mark.className = "timeline-row-mark";
    mark.setAttribute("aria-hidden", "true");
    const glyph = document.createElement("i");
    //: The kind is carried by the glyph, and the *placement* by the clock: a
    //: note plotted on a Friday it mentions is a different fact from one
    //: plotted on the day it was typed, and the old view said so only in a
    //: tooltip. Colour is deliberately not the signal here (decision 10 asks
    //: for category tokens, and this app has none: the Library's chips are
    //: accent-and-surface, not one hue per category), so the marker takes its
    //: colour from `--accent` or `--ink-soft` and the icon does the work.
    //: One glyph per kind (TIMELINE_PLAN Phase 4), with the two placement cases
    //: keeping theirs: a note plotted on a Friday it mentions and a reminder due
    //: on that Friday are both "here for what it is about", and the clock is
    //: what says so. A document and a board are always plotted where they were
    //: made, so their own glyph is free to say what they are.
    glyph.className = `ph ${TIMELINE_KIND_GLYPHS[row.kind] || "ph-note"}`;
    if (row.kind === "note" && row.placedBy === "mentioned") glyph.className = "ph ph-clock-countdown";
    //: A meeting sits at its own `date:` (INBOX 644), and says it is a meeting.
    if (row.kind === "note" && row.placedBy === "meeting") glyph.className = "ph ph-users-three";
    //: The day's page carries the calendar whichever store holds it
    //: (DOCUMENTS_PLAN section 14); `timelineIsDailyNote` is what knows the set.
    if (timelineIsDailyNote(row)) glyph.className = "ph ph-calendar-dot";
    //: A plain note is the commonest row and says nothing by its icon: only what differs is drawn.
    if (row.kind !== "note" || glyph.className !== `ph ${TIMELINE_KIND_GLYPHS.note || "ph-note"}`) mark.appendChild(glyph);
    return mark;
  };

  function timelineKindName(row) {
    return row.kind === "note" && row.placedBy === "meeting" ? "Meeting" : TIMELINE_KIND_NAMES[row.kind] || "Note";
  }

  function timelineTableRow(row) {
    const tr = document.createElement("tr");
    tr.className = "timeline-row timeline-trow";
    tr.dataset.id = row.id;
    tr.dataset.key = row.key;
    tr.dataset.kind = row.kind;
    if (row.placedBy === "mentioned" || row.placedBy === "meeting") tr.dataset.placed = row.placedBy;
    tr.tabIndex = -1;
    tr.setAttribute("aria-expanded", "false");

    // The tick box only exists while the mode is on, the way the Notes list's
    // does: a column of empty boxes down a table nobody is selecting in is a
    // column of noise.
    const select = document.createElement("td");
    select.className = `timeline-col-select${selectMode ? "" : " hidden"}`;
    //: **Only a row that is a note can be selected.** The selection bar is the
    //: Notes list's (`#select-btn`'s code path, TIMELINE_PLAN decision 6), and
    //: every action on it, delete, tag, move, is an action on an `Entry`. A
    //: reminder ticked into that bar would be an id handed to the wrong table,
    //: which is the shape of bug that deletes the wrong thing. A board is an
    //: Entry and can be selected; a document and a reminder cannot.
    const selectable = row.kind === "note" || row.kind === "board";
    if (selectMode && selectable) {
      const check = document.createElement("input");
      check.type = "checkbox";
      check.className = "select-check";
      check.checked = selectedIds.has(row.id);
      check.setAttribute("aria-label", `Select ${row.title}`);
      check.addEventListener("change", () => {
        setTimelineRowSelected(tr, row, check.checked);
      });
      select.appendChild(check);
    }
    tr.appendChild(select);

    const when = document.createElement("td");
    const time = document.createElement("time");
    time.dateTime = row.whenIso;
    //: The year only when it is not this one; the hover below keeps the whole date either way.
    time.textContent = row.until ? TIMELINE_ROW_FULL_DATE.span(row.when, row.until) : (row.when.getFullYear() === new Date().getFullYear() ? TIMELINE_ROW_FULL_DATE.thisYear : TIMELINE_ROW_FULL_DATE).format(row.when);
    TIMELINE_ROW_FULL_DATE.name(time, row);
    when.appendChild(time);
    tr.appendChild(when);

    const title = document.createElement("td");
    title.className = "timeline-col-title";
    //: The Kind column is hidden on a phone, so the mark rides with the title and
    //: names the kind for a screen reader (a meeting is not a Note).
    const mark = timelineRowElement.kindMark(row);
    mark.removeAttribute("aria-hidden");
    mark.setAttribute("role", "img");
    mark.setAttribute("aria-label", timelineKindName(row));
    title.append(mark, row.title);
    title.title = row.title;
    if (row.named) {
      const why = document.createElement("span");
      why.className = "timeline-row-snippet";
      why.textContent = row.snippet;
      title.append(why);
      title.title += `\n${row.snippet}`;
    }
    tr.appendChild(title);

    const kind = document.createElement("td");
    kind.className = "timeline-col-wide";
    kind.textContent = timelineKindName(row);
    tr.appendChild(kind);

    const category = document.createElement("td");
    category.className = "timeline-col-wide";
    category.textContent = row.category || "";
    if (row.category) paintCategoryDot(category, row.category);
    tr.appendChild(category);

    const space = document.createElement("td");
    //: Its own class as well as the wide one: the tablet band hides this column
    //: and the two number columns (`06-timeline-dialogs.css`), and the head cell
    //: carries the same pair.
    space.className = "timeline-col-wide timeline-col-space";
    space.textContent = row.space || "";
    tr.appendChild(space);

    const tags = document.createElement("td");
    tags.className = "timeline-col-wide timeline-col-tags";
    tags.textContent = row.tags.join(", ");
    tags.title = row.tags.join(", ");
    tr.appendChild(tags);

    for (const key of ["words", "links"]) {
      const cell = document.createElement("td");
      cell.className = "timeline-col-wide timeline-col-number";
      // An em dash is not allowed and a 0 would be a claim: a blank cell with a
      // title is what "the endpoint did not say" looks like. No links is blank too:
      // a column of zeros is noise around the few rows that have one.
      cell.textContent = row[key] ? String(row[key]) : "";
      if (row[key] === null || row[key] === undefined) cell.title = "Not known for this note";
      tr.appendChild(cell);
    }

    tr.addEventListener("click", (event) => {
      if (event.target.closest("a, button, input, textarea, .chip, img")) return;
      if (window.getSelection()?.toString()) return;
      if (selectMode) {
        setTimelineRowSelected(tr, row, !selectedIds.has(row.id));
        return;
      }
      toggleTimelineRow(tr, row);
    });
    if (selectedIds.has(row.id)) tr.setAttribute("aria-selected", "true");
    timelineWatchRow(tr);
    return tr;
  }

  function setTimelineRowSelected(tr, row, on) {
    if (on) selectedIds.add(row.id);
    else selectedIds.delete(row.id);
    tr.setAttribute("aria-selected", on ? "true" : "false");
    const check = tr.querySelector(".select-check");
    if (check) check.checked = on;
    updateBatchCount();
  }

  // Opening a row in a table is a row of its own: a `<td>` spanning every
  // column, under the row it belongs to, which is the table's version of the
  // feed's detail box and uses the same builder.
  function openTimelineTableDetail(tr, row) {
    const holder = document.createElement("tr");
    holder.className = "timeline-detail-row";
    const cell = document.createElement("td");
    cell.colSpan = timelineTableColumnCount();
    const detail = document.createElement("div");
    detail.className = "timeline-row-detail";
    cell.appendChild(detail);
    holder.appendChild(cell);
    tr.after(holder);
    return openTimelineRowDetail(detail, row);
  }

  //: The Select mode, in the Options menu because the row is at its
  //: seven-control ceiling. It is the app's one selection mode, not a second
  //: one: `enterSelectMode` clears the set, fills both bars and repaints both
  //: surfaces.
  function syncTimelineSelectUi() {
    const table = timelineViewMode() === "table";
    $("timeline-batch-bar").classList.toggle("hidden", !(selectMode && table));
    $("timeline-select-btn").classList.toggle("is-on", selectMode);
    $("timeline-select-btn").setAttribute("aria-pressed", String(selectMode));
  }

  //: Notes written while the Timeline is on screen (a bulk delete, its Undo) left the old rows up: it asks again and stays
  //: where the reader is. Not under an open row, which may hold words being typed.
  appState.subscribe("notes", (notes) => {
    if (timelineRenders.shown || $("tab-timeline").classList.contains("hidden")) return;
    if (timelineOpenKey && notes.some((note) => note.id === timelineById.get(timelineOpenKey)?.id)) return;
    const box = $("timeline-scroll");
    const top = box.scrollTop;
    timelineRenders.shown = { key: timelineRenders.key(), at: Date.now() };
    timelineRenders.quiet = true;
    renderTimeline().then(() => (box.scrollTop = top));
  });

  //: **The calendar is a lazy file** (TIMELINE_PLAN section 9): the boot
  //: scripts are at their budget, so its code arrives the first time it is
  //: chosen, and every call into it goes through here.
  function timelineCalendarCall(name, ...args) {
    return lazyScript("/js/timeline-calendar.js").then((ok) => ok && window[name](...args));
  }

  function syncTimelineViewSeg() {
    const mode = timelineViewMode();
    for (const button of $("timeline-view-seg").querySelectorAll("[data-timeline-view]")) {
      const on = button.dataset.timelineView === mode;
      button.classList.toggle("active", on);
      button.setAttribute("aria-pressed", String(on));
    }
  }

  //: Grouping decides what the band filter offers, so it rebuilds the options
  //: and repaints. It does not refetch either: every row already carries its
  //: category, its tags and the note it continues.
  //:
  //: **Remembered, as the scale is** (libtl-0926): the scale, the view and the
  //: kinds all came back after a reload and the grouping went back to
  //: Category, so a person who reads by tag set it again each visit. The band
  //: filter is not remembered: it hides rows, and a remembered filter shows a
  //: timeline with most of the notebook missing and no obvious reason why.
  const TIMELINE_GROUP_KEY = "timeline-group";

  function onTimelineViewPress(event) {
    const button = event.target.closest("[data-timeline-view]");
    if (!button) return;
    const mode = button.dataset.timelineView;
    if (mode === timelineViewMode()) return;
    prefs.set("timeline-view", mode);
    syncTimelineViewSeg();
    //: Feed, table and calendar are places Back and Forward walk (L-ui-modernisation-321).
    recordTabVisit("timeline", `view:${mode}`);
    // A repaint, not a reload: `timelineRows` is already in memory and both
    // views render from it. A feed painted from the table or the calendar has
    // scrollTop 0, which is the days ahead, not Today (INBOX 1733).
    //: In the task after the next frame: a year of rows takes longer to build than the pressed segment to draw, and
    //: one task for both held the press back (measured 264 to 656 ms at 4x CPU). The last press is the one painted.
    afterFrames(() => setTimeout(() => {
      if (mode !== timelineViewMode()) return;
      paintTimeline();
      if (mode === "feed" || mode === "table") timelineScrollToToday();
    }), 1);
  }

  //: Today's section at the top of the feed's window, the days ahead above it
  //: (INBOX 904 B72); a fresh read and the dock's Today both land here.
  function timelineScrollToToday() {
    //: The calendar lands by itself. A phone's has the feed's rows under its month, and this threw the month out of sight.
    if (timelineViewMode() === "calendar") return null;
    //: A table sorted by another column has no place for Today.
    if (timelineViewMode() === "table") return timelineSort.key === "when" ? timelineRowElement.tableToToday(timelineSortedRows(timelineVisibleRows()), timelineSort.dir) : null;
    const feed = $("timeline-feed");
    const today = timelineBucketKey(new Date(), feed.dataset.scale || "day");
    const section = feed.querySelector(`.timeline-bucket[data-bucket="${today}"]`) || feed.firstElementChild;
    timelineLandOn(section);
    return section;
  }

  //: Today, or a day picked, at the top of the feed's window.
  function timelineLandOn(section) {
    const [feed, box] = [$("timeline-feed"), $("timeline-scroll")];
    //: Today is the top row on open, the days ahead above it (INBOX 1300 C39). A feed shorter than its window
    //: cannot scroll that far, so the missing distance is space under the feed; rows below Today change height
    //: as they are scrolled past, hence the second read.
    //: A row lands under its section's heading, which sticks to the top and covered it (L-timeline-13250).
    const head = section?.matches(".timeline-bucket") ? null : section?.closest(".timeline-bucket")?.querySelector(".timeline-bucket-head");
    const gap = () => section.getBoundingClientRect().top - box.getBoundingClientRect().top - (head?.offsetHeight || 0);
    if (section) {
      //: One layout, not two (L705): room for Today to reach the top goes under the feed first (`innerHeight`
      //: needs no layout), so the one read after it is the only layout; a scroll invalidates none.
      const room = window.innerHeight;
      feed.style.paddingBottom = `${room}px`;
      box.scrollTop += gap();
      box.scrollTop += gap();
      feed.style.paddingBottom = `${Math.max(0, Math.min(room, box.scrollTop + box.clientHeight - (box.scrollHeight - room)))}px`;
    }
  }

  //: **Search filters, it does not dim** (decision 2). Dimming left every row in
  //: place: the same scroll distance, the same Ctrl+F hits, 48 rows to read past
  //: to find the two that matched. 150ms is the debounce the Notes, Library and
  //: Graph boxes use, and a repaint costs no request.

  //: While the feed scrolls the row hover fade and the breathing marks hold: they restyled every frame (L-general-160).
  //: The marks move again once the wheel rests; the hover waits for the pointer to move (a resting pointer's row faded in: 12 repaints a scroll).
  function timelineHoldWhileScrolling() {
    let still = 0;
    const marks = (on) => { for (const art of document.querySelectorAll(".emblem-art")) art.classList.toggle("is-held", on); };
    const hold = (on) => { $("timeline-scroll").toggleAttribute("data-feed-scrolling", on); marks(on); };
    const moved = () => { if (!still) hold(false); };
    $("timeline-scroll").addEventListener("scroll", () => {
      if (!still) hold(true); else clearTimeout(still);
      still = setTimeout(() => { still = 0; marks(false); $("timeline-scroll").addEventListener("pointermove", moved, { once: true, passive: true }); }, 150);
    }, { passive: true });
  }

  function timelineRowInsideKey(event, row) {
    //: From inside an open row, Escape closes it and gives the focus back to its title; a box being typed in keeps its own.
    const typing = event.target.closest("textarea, input:not([type=checkbox]), [contenteditable=true]");
    if (event.key !== "Escape" || event.defaultPrevented || typing || !timelineRowIsOpen(row)) return;
    event.preventDefault();
    closeTimelineRow(row);
    timelineRowStop(row).focus();
  }

  //: The feed and table rows' keys: arrows move between rows, Enter and Space open one, Escape closes it.
  function timelineRowKeys(event) {
    const gap = event.target.closest?.(".timeline-gap");
    const detail = event.target.closest?.(".timeline-detail-row");
    const row = gap || detail?.previousElementSibling || event.target.closest?.(".timeline-row");
    if (!row) return;
    if (!gap && event.target !== timelineRowStop(row)) return timelineRowInsideKey(event, row);
    //: A gap's button is a stop of the walk, not of Tab: from a row, Tab went to a gap three months down (L-timeline-11158).
    const rows = [...$("timeline-scroll").querySelectorAll(".timeline-row, .row-shell, .timeline-gap")];
    const at = rows.indexOf(row);
    const go = (index) => {
      const next = rows[Math.max(0, Math.min(rows.length - 1, index))];
      if (!next) return;
      event.preventDefault();
      if (next.dataset.key) focusTimelineRow(next.dataset.key);
      else next.querySelector("button").focus();
    };
    if (event.key === "ArrowDown") return go(at + 1);
    if (event.key === "ArrowUp") return go(at - 1);
    if (event.key === "Home") return go(0);
    if (event.key === "End") return go(rows.length - 1);
    if (!gap) timelineRowOwnKey(event, row);
  }

  //: What a key does to the row it is pressed on: Space ticks it, Enter opens it, Escape closes it.
  function timelineRowOwnKey(event, row) {
    if (event.key === " " && selectMode && row.tagName === "TR") {
      event.preventDefault();
      const model = timelineById.get(row.dataset.key);
      //: Space selects, and only where a tick box exists: see `timelineTableRow`.
      if (model && (model.kind === "note" || model.kind === "board")) {
        setTimelineRowSelected(row, model, !selectedIds.has(model.id));
      }
      return;
    }
    //: A feed row's stop is a real button: Enter and Space reach it as its own click.
    if ((event.key === "Enter" || event.key === " ") && row.tagName === "TR") {
      event.preventDefault();
      const model = timelineById.get(row.dataset.key);
      if (model) toggleTimelineRow(row, model);
      return;
    }
    if (event.key === "Escape" && timelineRowIsOpen(row)) {
      event.preventDefault();
      closeTimelineRow(row);
      return;
    }
    //: + and - are the keyboard's way to the same steps as Ctrl and the wheel.
    if ((event.key === "+" || event.key === "=" || event.key === "-") && timelineViewMode() === "feed") {
      event.preventDefault();
      timelineStepScale(event.key === "-" ? 1 : -1);
    }
  }

  //: The server's reading of a text's days: null when it names none, undefined when the app could not be reached.
  async function timelineWhenSaid(text) {
    const asks = new URLSearchParams({ q: text.slice(0, 400), tz: -new Date().getTimezoneOffset(), locale: navigator.language || "" });
    const read = await apiJson(`/timeline/when?${asks}`, { silent: true }).catch(() => undefined);
    return read === undefined ? read : read?.when ? read : null;
  }

  //: **What the search box says** (L-timeline-11150): a range in words ("March 2026", "queued last week") is the range,
  //: its chip on, and the rest is looked for in it. The range is the server's reading (`/timeline/when`, the search's own),
  //: so the box agrees with Find. A range with none of the words in it looks for the text as typed; the chip's press takes the days out.
  async function timelineSearch({ literal = false } = {}) {
    const box = $("timeline-search");
    const text = box.value.trim();
    const was = timelineRenders.asked;
    if (was?.text === text && !literal) return;
    const said = text && !literal ? await timelineWhenSaid(text) : null;
    if (box.value.trim() !== text) return; //: typed on since: that text's own answer is coming
    if (said === undefined) return timelineSearchAway();
    surfaceRecovered($("timeline-empty"));
    timelineBodyEmpty(false);
    timelineRenders.asked = text ? { text, words: text, when: "", ...said } : null;
    syncTimelineWhenChip();
    if (said || was?.when) {
      await renderTimeline();
      await timelineReadAll();
      const none = said?.words && timelineRenders.asked?.text === text && !timelineVisibleRows().length;
      if (none && timelineViewMode() !== "calendar") return timelineSearch({ literal: true });
      return;
    }
    paintTimeline();
    //: What is found is read from its first match, and an emptied box goes back to today: the list kept the place it
    //: stood at, so on a notebook with days ahead the newest matches were above the edge.
    if (timelineViewMode() !== "calendar") text ? ($("timeline-scroll").scrollTop = 0) : timelineScrollToToday();
    timelineReadAll();
  }

  //: A search that cannot reach the app says so: the rows on screen are not its answer, and "No notes match" would be a lie.
  function timelineSearchAway() {
    timelineRenders.asked = null;
    syncTimelineWhenChip();
    for (const id of ["timeline-feed", "timeline-calendar", "timeline-table-body"]) $(id).replaceChildren();
    if (window.timelineCal) timelineCal.url = "";
    $("timeline-no-match").classList.add("hidden");
    $("timeline-count").textContent = "";
    surfaceFailed($("timeline-empty"), "your search", timelineSearch);
    $("timeline-empty").querySelector(".empty-title + p").textContent = "The app could not be reached, so this search has not run.";
    timelineBodyEmpty(true);
  }

  //: A range that ends before today has no today in it: Today puts back the range it came from (L-timeline-13100).
  function timelineLeavePast() {
    $("timeline-days").value = timelineRecall.before || "365";
    $("timeline-days").dispatchEvent(new Event("change", { bubbles: true }));
    if (timelineViewMode() === "calendar") timelineCalendarCall("timelineCalendarToday");
  }

  //: The range said in words, above the list, and the way out of it.
  function syncTimelineWhenChip() {
    const said = timelineRenders.asked?.when ? timelineRenders.asked : null;
    const chip = $("timeline-when-clear");
    chip.classList.toggle("hidden", !said);
    if (!said) return;
    const day = (key) => TIMELINE_ROW_FULL_DATE.format(new Date(`${key}T00:00:00`));
    const days = !said.since ? `Until ${day(said.until)}` : !said.until ? `From ${day(said.since)}`
      : said.since === said.until ? day(said.since) : `${day(said.since)} to ${day(said.until)}`;
    setLabel(chip, `ph:x ${days}`);
    chip.title = "Show every day again";
  }

  onSurface("timeline", () => {
    //: **The next page is asked for by a sentinel, not by a scroll read** (L-general-160): the
    //: callback that read three scroll metrics on every scroll frame paid
    //: a forced layout each time (173 ms of a 15-tick scroll at 4x, 2,000 notes). The observer is told
    //: after the browser's own layout when the box's last edge comes within 600px, and asks again
    //: once the page has landed, in case it did not move the edge out of range.
    const more = $("timeline-more");
    const sentinel = new IntersectionObserver(async (entries) => {
      if (!entries.some((entry) => entry.isIntersecting)) return;
      await timelineLoadMore();
      sentinel.unobserve(more);
      sentinel.observe(more);
    }, { root: $("timeline-scroll"), rootMargin: "0px 0px 600px 0px" });
    sentinel.observe(more);
    timelineHoldWhileScrolling();
    //: The popover is wired once and its trigger is static markup. The grid is
    //: built by the shell's `_beforeOpen`, so it is placed at its real size; a
    //: listener on the button never ran, because the shared capture listener in
    //: menus.js stops the press first (the owner 2026-11-22: an empty month).
    (() => {
      const button = $("timeline-month-btn");
      const pop = $("timeline-month-pop");
      if (!button || !pop) return;
      wireHelpPopover(button, pop);
      pop._beforeOpen = () => renderTimelineMonthPop(timelineMonthStart(timelineStripEnd || timelineBucketKey(new Date(), "day")), null);
      pop._afterOpen = () => pop.querySelector('.timeline-monthday[tabindex="0"]')?.focus({ preventScroll: true });
      pop.addEventListener("keydown", timelineMonthKeys);
      $("timeline-month-prev").addEventListener("click", () => renderTimelineMonthPop(timelineMonthShift(timelineMonth.shown, -1), null));
      $("timeline-month-next").addEventListener("click", () => renderTimelineMonthPop(timelineMonthShift(timelineMonth.shown, 1), null));
      const walk = (delta) => {
        timelineStripEnd = timelineDayShift(timelineStripEnd, delta * TIMELINE_STRIP_DAYS);
        renderTimelineDayStrip();
      };
      $("timeline-daystrip-days").addEventListener("keydown", timelineDayKeys);
      $("timeline-days-earlier").addEventListener("click", () => walk(-1));
      $("timeline-days-later").addEventListener("click", () => walk(1));
    })();
    $("timeline-scroll").addEventListener("keydown", timelineRowKeys);
    $("timeline-scroll").addEventListener(
      "wheel",
      (event) => {
        //: The feed only: the table has no date groups to change, and there the
        //: gesture stays the browser's.
        if (!event.ctrlKey || timelineViewMode() !== "feed") return;
        //: The browser's own page zoom would otherwise take the gesture.
        event.preventDefault();
        const now = performance.now();
        //: Fields, not a new object: `timelineZoom` is a const, and assigning it
        //: threw on the first gesture after a pause.
        if (now - timelineZoom.at > TIMELINE_ZOOM_GAP) Object.assign(timelineZoom, { sum: 0, stepped: false });
        timelineZoom.at = now;
        if (timelineZoom.stepped) return;
        timelineZoom.sum += event.deltaY;
        if (Math.abs(timelineZoom.sum) < TIMELINE_ZOOM_STEP) return;
        timelineZoom.stepped = true;
        timelineStepScale(timelineZoom.sum < 0 ? -1 : 1);
      },
      { passive: false },
    );
    //: Shift and a drag brushes a span (L-timeline-2) instead of jumping; the
    //: brush is drawn on its own rect and read on release.
    let brushFrom = null;
    const brushRect = $("timeline-scrubber-brush");
    const drawBrush = (y) => {
      const box = $("timeline-scrubber").getBoundingClientRect();
      const unit = (v) => (Math.min(Math.max(v - box.top, 0), box.height) / Math.max(box.height, 1)) * 1000;
      const top = unit(Math.min(brushFrom, y));
      brushRect.setAttribute("y", String(top));
      brushRect.setAttribute("height", String(unit(Math.max(brushFrom, y)) - top));
    };
    $("timeline-scrubber").addEventListener("pointerdown", (event) => {
      // Pointer capture, so a drag that leaves the 40px strip keeps scrubbing
      // instead of stopping the moment the pointer wanders into the feed.
      $("timeline-scrubber").setPointerCapture(event.pointerId);
      if (event.shiftKey) {
        brushFrom = event.clientY;
        drawBrush(event.clientY);
        brushRect.classList.remove("hidden");
        return;
      }
      timelineScrubTo(event.clientY);
    });
    $("timeline-scrubber").addEventListener("pointermove", (event) => {
      if (!event.buttons) return;
      if (brushFrom !== null) drawBrush(event.clientY);
      else timelineScrubTo(event.clientY);
    });
    const endBrush = (event, read) => {
      if (brushFrom === null) return;
      const span = read && timelineSpans.fromBrush(brushFrom, event.clientY, $("timeline-scrubber").getBoundingClientRect(), timelineDensitySpan());
      brushFrom = null;
      brushRect.classList.add("hidden");
      if (span) timelineSpans.open(span.start, span.end);
    };
    $("timeline-scrubber").addEventListener("pointerup", (event) => endBrush(event, true));
    $("timeline-scrubber").addEventListener("pointercancel", (event) => endBrush(event, false));
    $("timeline-span-btn").addEventListener("click", () => {
      $("timeline-options-menu").open = false;
      timelineSpans.ask();
    });
    $("timeline-print").addEventListener("click", () => {
      $("timeline-options-menu").open = false;
      printList("calendar");
    });
    $("timeline-select-btn").addEventListener("click", () => {
      if (selectMode) exitSelectMode();
      else Promise.resolve(enterSelectMode()).then(() => $("timeline-batch-select-all").focus()); //: its menu closes
    });
    $("timeline-batch-tag").addEventListener("click", batchTag);
    $("timeline-batch-delete").addEventListener("click", batchDelete);
    $("timeline-batch-done").addEventListener("click", exitSelectMode);
    //: Sorting is a click on the column head, and clicking the column you are
    //: already sorted by turns it around. Time starts newest first and text starts
    //: A to Z, because those are the two orders a person means by "sort by this".
    $("timeline-table-head").addEventListener("click", (event) => {
      const button = event.target.closest(".timeline-sort");
      if (!button) return;
      const key = button.dataset.sort;
      const column = TIMELINE_COLUMNS.find((c) => c.key === key);
      if (!column) return;
      timelineSort =
        timelineSort.key === key
          ? { key, dir: timelineSort.dir === "asc" ? "desc" : "asc" }
          : { key, dir: column.type === "text" ? "asc" : "desc" };
      paintTimeline();
      //: A new order is read from its start (it kept the old place, so A to Z opened at B); by date, from today.
      if (key === "when") timelineScrollToToday();
      else $("timeline-scroll").scrollTop = 0;
    });
    $("timeline-view-seg").addEventListener("click", onTimelineViewPress);
    //: Scale is a repaint, not a request (see `timelineBucketKey`), and it is
    //: remembered the way the graph's layout is: which bucket suits a notebook is
    //: a property of the notebook rather than of one visit. "Auto" is stored like
    //: any other choice, so a notebook that grows past the day threshold re-cuts
    //: its own headers without anyone touching the control.
    $("timeline-scale").addEventListener("change", (event) => {
      prefs.set("timeline-scale", event.target.value);
      paintTimeline();
      //: A re-cut feed is empty for a frame, so its scroll is 0; stepScale's own
      //: anchoring runs after this and wins.
      if (timelineViewMode() === "feed") timelineScrollToToday();
    });
    (() => {
      const select = $("timeline-group");
      let stored = null;
      try { stored = prefs.get(TIMELINE_GROUP_KEY, null); } catch { /* a private window */ }
      if (stored && [...select.options].some((o) => o.value === stored)) select.value = stored;
    })();
    $("timeline-group").addEventListener("change", (event) => {
      try { prefs.set(TIMELINE_GROUP_KEY, event.target.value); } catch { /* a private window */ }
      timelineFilter = null;
      fillTimelineBandOptions();
      paintTimeline();
    });
    //: **The bands are a filter now, not lanes** (TIMELINE_PLAN decision 5). As
    //: lanes they were mostly empty: eight rows of whitespace with a handful of
    //: dots in each. The same choice is worth more as "show me only this", which
    //: is what the rest of the app does with a category.
    $("timeline-band").addEventListener("change", (event) => timelineShowOnly(event.target.value));
    //: One delegated handler on the list, not one per row: the rows are rebuilt
    //: after every fetch, and a listener bound per row would accumulate with them
    //: (`tests/test_frontend_handlers.py` exists because of exactly that shape).
    //:
    //: `change`, not `click`, since INBOX 214: the control is a checkbox inside
    //: its own `<label>`, so a press on the words fires a click on the label and a
    //: second one on the input it labels, and a click handler would toggle the
    //: kind twice and land back where it started.
    $("timeline-kinds")?.addEventListener("change", (event) => {
      const box = event.target.closest("[data-timeline-kind]");
      if (!box || box.disabled) return;
      toggleTimelineKind(box.dataset.timelineKind);
    });
    $("timeline-filter-clear").addEventListener("click", () => timelineShowOnly(null));
    $("timeline-start-date")?.addEventListener("change", () => {
      if ($("timeline-end-date").value) renderTimeline();
    });
    $("timeline-end-date")?.addEventListener("change", () => {
      if ($("timeline-start-date").value) renderTimeline();
    });
    //: Today is under the days ahead in a newest-first feed, so this is a scroll
    //: rather than a search. It still looks the bucket up by key rather than assuming the
    //: first section is today's: a notebook with nothing written today should land
    //: on the newest day it has, not claim that day is today.
    //: The Options menu's switches are wired by the lazy ticks file (C36).
    $("timeline-options-menu").addEventListener("toggle", () => lazyScript("/js/timeline-ticks.js"), { once: true });
    $("timeline-jump-today")?.addEventListener("click", () => {
      if (!timelineRangeHoldsToday() && !timelineRenders.asked) return timelineLeavePast();
      if (timelineViewMode() === "calendar") return void timelineCalendarCall("timelineCalendarToday");
      if (timelineRecall.leave?.()) return; //: On this day leaves today out: its days come back first, and land on today
      //: Home for the strip too, when it was walked back to an earlier week.
      timelineMonth.picked = null;
      if (timelineStripEnd) {
        timelineStripEnd = null;
        renderTimelineDayStrip();
      }
      //: A date question: a table sorted by another column goes back to the date.
      if (timelineViewMode() === "table" && timelineSort.key !== "when") {
        timelineSort = { key: "when", dir: "desc" };
        paintTimeline();
      }
      timelineFocusFirstIn(timelineScrollToToday());
    });
    $("timeline-add").addEventListener("click", () => timelineCalendarCall("timelineCalAdd"));
    //: A paste and a key held down ask once.
    $("timeline-search").addEventListener("input", debounced(() => timelineSearch()));
    $("timeline-when-clear").addEventListener("click", () => {
      //: Out of the box as well: the words "last week" left in it found nothing, under a press that says remove.
      $("timeline-search").value = timelineRenders.asked?.words || "";
      timelineSearch();
      $("timeline-search").focus();
    });
    $("timeline-clear-search")?.addEventListener("click", () => {
      $("timeline-search").value = "";
      timelineSearch();
      $("timeline-search").focus();
    });
    //: The count line is its own tooltip: under 1100 the chip ellipsises ("11 items
    //: (6 notes, 2 maps, 3 documents) · 1 day" is 275px, which a 720px dock cannot
    //: spare), and a cut word should still be readable (INBOX 1717). Written when the
    //: pointer arrives, so the four places that write the line need not know.
    {
      const chip = $("timeline-count");
      chip?.addEventListener("pointerenter", () => { chip.title = chip.textContent + (chip.dataset.kinds ? ` (${chip.dataset.kinds})` : ""); });
    }
    const timelineDays = $("timeline-days");
    if (timelineDays) {
      timelineDays.addEventListener("change", () => {
        const isCustom = timelineDays.value === "custom";
        const customRangeEl = $("timeline-custom-range");
        if (customRangeEl) {
          customRangeEl.classList.toggle("hidden", !isCustom);
        }
        // A range is the one control that has to go back to the server.
        if (!isCustom || ($("timeline-start-date").value && $("timeline-end-date").value)) {
          renderTimeline();
        }
      });
    }
  });

  Object.assign(window, { drawTimelineScrubber, drawTimelineWindow, timelineLandOn, openTimelineTableDetail, paintTimelineTable, syncTimelineSelectUi, syncTimelineViewSeg, timelineCalendarCall, timelineForgetRows, timelineScrollToToday, timelineTableRow, timelineViewMode, timelineWatchRow });
})();
