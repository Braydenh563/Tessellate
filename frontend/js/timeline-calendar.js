// timeline-calendar.js: the Timeline's third view, the calendar (TIMELINE_PLAN
// section 9, Phase 5; WORLD_CLASS_PLAN 25, decision 47). Loaded by
// `timelineCalendarCall` in timeline.js the first time the view is chosen, so
// the boot scripts carry none of it.
//
// One calendar (decision 19): the reminders tab's Calendar button opens this
// view filtered to reminders, and the month grid that tab used to draw went.
// The rows are the feed's (decision 2): the same `/timeline` endpoint, read
// for the period on screen, mapped by `timelineRow` and filtered by
// `timelineVisibleRows`, so the feed, the table and the calendar cannot
// disagree about what a day holds or what a search matched.
//
// What sits on a day (decision 15): reminders and meetings as rows at their
// time, the day's page as the cell's head, everything else as dots, so a month
// stays readable at a thousand notes. A cell holds three rows and a "+n"
// (decision 14). Month at 1024 and up, week (hour rows) at 768 and up, below
// that a month of dots over the picked day and what follows, the feed's own rows (decision 34).

(() => {
  lazyScript("/css/timeline-calendar-lazy.css");

  //: Timed rows a month cell shows beside its dots when it is too short for
  //: note chips (`timelineCalFit`).
  const TIMELINE_CAL_ROWS = 3;
  //: Note chips built for one cell at most; the rest are the "+n".
  const TIMELINE_CAL_NOTE_CHIPS = 24;
  //: Dots drawn before the count says the rest.
  const TIMELINE_CAL_DOTS = 6;
  //: Pages of 1,000 read for one period at most: a month of 5,000 notes is
  //: five, and past ten the dots are a count of what arrived.
  const TIMELINE_CAL_PAGES = 10;
  //: A year is read further: newest first, so a short read leaves its early months blank.
  const TIMELINE_CAL_YEAR_PAGES = 40;
  //: Where the week's hour rows open: the working day, not midnight.
  const TIMELINE_CAL_FIRST_HOUR = 8;
  const TIMELINE_CAL_SPANS = ["year", "month", "week", "day"];
  const TIMELINE_CAL_SPAN_STORE = "timeline-cal-span";
  const TIMELINE_CAL_REPEAT = "This is a later repeat. Move its next one, and the rest follow.";
  const TIMELINE_CAL_DRAG = "application/x-memorymap-calendar";
  //: Long enough for a double click, short enough that one press still feels
  //: like it opened the day.
  const TIMELINE_CAL_DOUBLE_MS = 250;

  const timelineCal = {
    span: TIMELINE_CAL_SPANS.includes(prefs.get(TIMELINE_CAL_SPAN_STORE, "")) ? prefs.get(TIMELINE_CAL_SPAN_STORE, "") : "month",
    focus: timelineBucketKey(new Date(), "day"),
    url: "",
    //: The locale's public holidays of the window, by day key (L-timeline-18).
    holidays: {},
    birthdays: {},
    rows: [],
    more: false,
    readTo: "",
    //: The reminders tab's door: a filter on top of the feed's kinds, shown as
    //: a removable chip and never stored.
    only: null,
    drag: null,
    //: The period was stepped to, not a day in it chosen: see `timelineCalLand`.
    stepped: false,
    //: The day whose all-day row "+n more" opened, in the Day view.
    unfolded: "",
    //: A press on a day waits this long for a second one (a double click adds).
    pickTimer: 0,
    painted: "",
    renders: 0,
  };

  const TIMELINE_CAL_MONTH = new Intl.DateTimeFormat(undefined, { month: "long", year: "numeric" });
  const TIMELINE_CAL_LONG = new Intl.DateTimeFormat(undefined, { weekday: "long", day: "numeric", month: "long", year: "numeric" });
  const TIMELINE_CAL_SHORT = clockOptions.days({ weekday: "short", day: "numeric", month: "short" });
  const TIMELINE_CAL_TIME = clockOptions.formatter({ hour: "numeric", minute: "2-digit" });

  //: The day keys after `fromKey` through `until` (both "YYYY-MM-DD"), capped
  //: at a year like the reader (timewords `_span`).
  function timelineCalSpanKeys(fromKey, until) {
    const keys = [];
    const day = new Date(`${fromKey}T00:00:00`);
    for (let i = 0; i < 366; i++) {
      day.setDate(day.getDate() + 1);
      const key = `${day.getFullYear()}-${String(day.getMonth() + 1).padStart(2, "0")}-${String(day.getDate()).padStart(2, "0")}`;
      if (key > until) break;
      keys.push(key);
    }
    return keys;
  }

  function timelineCalDate(key) {
    return new Date(`${key}T00:00:00`);
  }

  //: The span drawn at this width (decision 14): the month needs 1024, the
  //: hour rows 768. Below that the month is dots over a list ("agenda") and the week its seven days, one under another
  //: ("weeklist", L-timeline-11156).
  //: A year is twelve small months, which fit at any width.
  function timelineCalSpan() {
    if (timelineCal.span === "year") return "year";
    if (!window.matchMedia("(min-width: 768px)").matches) return timelineCal.span === "week" ? "weeklist" : "agenda";
    if (timelineCal.span === "month" && !window.matchMedia("(min-width: 1024px)").matches) return "week";
    return timelineCal.span;
  }

  //: The first and last day of the period holding `key`. Weeks start on
  //: Monday, as the feed's week buckets do (`timelineBucketKey`).
  function timelineCalRange(span, key) {
    if (span === "day") return [key, key];
    if (span === "year") return [`${key.slice(0, 4)}-01-01`, `${key.slice(0, 4)}-12-31`];
    if (span === "week" || span === "weeklist") {
      const first = timelineBucketKey(timelineCalDate(key), "week");
      return [first, timelineDayShift(first, 6)];
    }
    const first = `${key.slice(0, 7)}-01`;
    const start = timelineCalDate(first);
    const days = new Date(start.getFullYear(), start.getMonth() + 1, 0).getDate();
    return [first, timelineDayShift(first, days - 1)];
  }

  //: The feed's own query for a window: its grouping and kinds, the range
  //: as the UTC instants of the local days' edges (rows are stored in UTC).
  function timelineCalUrl(first, last) {
    const words = timelineQuery.words();
    const kinds = timelineCal.only ? [timelineCal.only] : timelineKindChoice();
    const kind = kinds.length < TIMELINE_KINDS.length || kinds.includes("photo") ? `&kind=${kinds.join(",")}` : "";
    return `/timeline?scale=day&group=${$("timeline-group").value}${timelineSpanAsked(first, last)}`
      + `&tz=${-new Date().getTimezoneOffset()}&limit=1000&also=true${kind}${words && `&q=${encodeURIComponent(words)}`}`;
  }

  async function timelineCalFetch(url, pages) {
    await loadMapBoardIndex();
    const rows = [];
    let cursor = null;
    let more = false;
    let coming = [];
    let beside = null;
    for (let page = 0; page < pages; page += 1) {
      const body = await apiJson(cursor ? `${url}&cursor=${encodeURIComponent(cursor)}` : url);
      rows.push(...(body.rows || []).map(timelineRow));
      //: What the words found past these days, said in the head as the feed says it.
      if (!page) beside = (past) => thingKind.beside(timelineQuery.words(), body, body.everywhere - body.total + past);
      coming = [...coming, ...(body.coming || [])];
      cursor = body.next_cursor;
      more = Boolean(cursor);
      if (!cursor) break;
    }
    //: The day a read cut short stopped on: rows come newest first.
    const readTo = more && rows.length ? timelineBucketKey(rows.at(-1).when, "day") : "";
    //: A repeat's later days, and an event still on from before the window (L-general-4711): no row of the feed is either.
    const here = new Set(rows.map((row) => row.key));
    rows.push(...coming.map(timelineRow).filter((row) => !here.has(row.key)));
    return { rows, more, readTo, beside };
  }

  //: What each day holds (decision 15), by the local day the row sits on.
  //: The day a timed event runs on into, or null: one that ends at midnight does not.
  function timelineCalTail(row) {
    if (!row.event || !row.end || row.allDay || !(row.end.getHours() || row.end.getMinutes())) return null;
    const key = timelineBucketKey(row.end, "day");
    return key === timelineBucketKey(row.when, "day") ? null : key;
  }

  function timelineCalDays(rows) {
    const days = new Map();
    const dayOf = (key) => {
      if (!days.has(key)) days.set(key, { rows: [], items: [], dots: [], page: null });
      return days.get(key);
    };
    for (const row of rows) {
      const day = dayOf(timelineBucketKey(row.when, "day"));
      day.rows.push(row);
      //: A note that names a clock ("the dentist on 2026-10-20 at 3pm") sits on its hour.
      if (row.kind === "reminder" || row.placedBy === "meeting" || (row.placedBy === "mentioned" && !row.allDay)) day.items.push(row);
      else if (!day.page && timelineIsDailyNote(row)) day.page = row;
      else day.dots.push(row);
    }
    //: A written range ("3 to 7 March") sits on its first day and continues on
    //: each day through its last (decision 13): the same ghost, said as a span.
    for (const row of rows) {
      if (!row.until) continue;
      for (const key of timelineCalSpanKeys(timelineBucketKey(row.when, "day"), row.until)) {
        const day = dayOf(key);
        const ghost = { ...row, key: `${row.key}@${key}`, also: true, span: true, from: row.when, when: timelineCalDate(key), allDay: true };
        day.rows.push(ghost);
        (row.event ? day.items : day.dots).push(ghost);
      }
    }
    //: A note that names more than one day sits on the first and shows an "also
    //: on" chip on each other (decision 23): a ghost of the row, not a second row.
    for (const row of rows) {
      for (const key of row.alsoOn || []) {
        const day = dayOf(key);
        if (day.rows.some((one) => one.kind === row.kind && one.id === row.id)) continue; //: the range reached it already
        const ghost = { ...row, key: `${row.key}@${key}`, also: true, when: timelineCalDate(key), allDay: true, names: row.alsoNames?.[key] || "" };
        day.rows.push(ghost);
        day.dots.push(ghost);
      }
    }
    //: An evening that ends after midnight is a block on both its days.
    for (const row of rows) {
      const key = timelineCalTail(row);
      if (key) (dayOf(key).tails ||= []).push({ ...row, key: `${row.key}@${key}`, also: true, span: true, from: row.when, until: key });
    }
    //: A range said in the search box holds here too, whichever month is stepped to.
    for (const key of [...days.keys()]) if (!timelineSpanAsked.holds(key)) days.delete(key);
    //: An event's own reminder (the add sheet's "Remind me at the start") is
    //: the event's chip, said in its title, not a second chip saying the same.
    for (const day of days.values()) {
      const events = new Map(day.items.filter((r) => r.placedBy === "meeting").map((r) => [`${r.id}@${+r.when}`, r]));
      day.items = day.items.filter((row) => {
        const event = row.kind === "reminder" && events.get(`${row.entryId}@${+row.when}`);
        if (event) event.reminded = true;
        return !event;
      });
      day.items.sort((a, b) => a.when - b.when);
    }
    return days;
  }

  //: The view's paint, from `paintTimeline`. A period not yet read is read
  //: once, and again for other words; a filter or a change of span is a repaint
  //: of what is here. `renders` drops an answer that arrives after a later paint.
  async function paintTimelineCalendar() {
    const box = $("timeline-calendar");
    const span = timelineCalSpan();
    //: "March 2026" in the search box turns the calendar to March, once: the steps still walk away from it.
    const said = timelineRenders.asked?.when ? timelineRenders.asked : null;
    if (said && said !== timelineCal.said) Object.assign(timelineCal, { focus: said.since || said.until, stepped: said.since !== said.until });
    timelineCal.said = said;
    const [first, last] = timelineCalRange(span === "agenda" ? "month" : span, timelineCal.focus);
    //: A phone's list runs two weeks past its month, so the 30th is not followed by nothing; a day
    //: reads the next one too, so the free time offered on it (timeline-cal-fit.js) misses what is there.
    const until = span === "agenda" ? timelineDayShift(last, 14) : span === "day" ? timelineDayShift(last, 1) : last;
    const url = timelineCalUrl(first, until);
    const render = ++timelineCal.renders;
    if (url !== timelineCal.url) timelineCal.beside = null;
    const pressed = document.activeElement?.closest?.("#timeline-calendar [data-cal-act]");
    if (pressed) box.dataset.refocusAct = pressed.dataset.calAct;
    if (url !== timelineCal.url) {
      if (!(await timelineCalRead(box, span, first, last, url, render))) return;
    } else if (span === "day" || span === "agenda") window.timelineFit?.renew();
    timelineCalDraw(box, span, first, last);
  }

  //: The period's rows, holidays and drawing files; false when a later paint overtook it, or nothing came.
  async function timelineCalRead(box, span, first, last, url, render) {
    //: The same period read again (something added, moved or undone in it) keeps what is drawn until the new rows are here.
    const again = timelineCal.painted === `${span}:${first}` && (span === "agenda" || span === "weeklist" || box.querySelector(".timeline-cal-month, .timeline-cal-weekwrap, .timeline-cal-year"));
    if (!again) timelineCalMount(box, timelineCalHead(span, first));
    //: The head is already mounted, so `showSkeletons(box)` saw a non-empty
    //: box and drew nothing (owner, 2026-10-12: no loading state). The
    //: placeholder is the Timeline list's own five rows, in a holder of its own.
    const loading = document.createElement("div");
    loading.className = "timeline-cal-loading";
    loading.id = "timeline-cal-loading"; //: its shape is the grid's (`skeletonGuess`)
    if (!again) box.appendChild(loading);
    if (!again) showSkeletons(loading, 5);
    let read = null;
    try {
      const marks = lazyScript("/js/timeline-cal-holidays.js").then((ok) => (ok ? timelineHolidays.load(first, last) : {}));
      const fit = ["day", "agenda"].includes(span) && lazyScript("/js/timeline-cal-fit.js").then((ok) => ok && timelineFit.load());
      [read, timelineCal.holidays] = await Promise.all([timelineCalFetch(url, span === "year" ? TIMELINE_CAL_YEAR_PAGES : TIMELINE_CAL_PAGES), marks, lazyScript("/js/timeline-cal-blocks.js"),
        span === "agenda" && ensureModule("dateField"), span === "year" && lazyScript("/js/timeline-cal-year.js"), fit]);
    } catch {
      read = null;
    }
    if (render !== timelineCal.renders) return false;
    loading.remove();
    if (!read) {
      timelineCal.url = "";
      surfaceFailed($("timeline-empty"), "your calendar", paintTimelineCalendar);
      timelineBodyEmpty(true);
      return false;
    }
    surfaceRecovered($("timeline-empty"));
    timelineBodyEmpty(false);
    timelineCal.url = url;
    timelineCal.rows = read.rows;
    timelineCal.beside = read.beside;
    timelineCal.more = read.more;
    timelineCal.readTo = read.readTo;
    return true;
  }

  function timelineCalDraw(box, span, first, last) {
    const all = timelineVisibleRows(timelineCal.rows);
    const days = timelineCalDays(all);
    //: A row whose first day is outside the window came in for a later day it names.
    const rows = all.filter((row) => {
      const key = timelineBucketKey(row.when, "day");
      return key >= first && key <= last && timelineSpanAsked.holds(key);
    });
    const ghosts = [...days.entries()].reduce((n, [key, day]) => n + (key >= first && key <= last ? day.rows.filter((r) => r.also).length : 0), 0);
    const head = timelineCalHead(span, first);
    const feed = $("timeline-feed");
    const shown = rows.length + ghosts;
    //: Writes, then reads, then the trim (INBOX 1446): cells have fixed
    //: heights, so the trim moves nothing the reads below measure.
    feed.classList.toggle("hidden", span !== "agenda" && span !== "weeklist");
    let trim = null;
    const drawn = `${span}:${first}`;
    //: Where the hours stood: a repaint of the same days keeps it (L-general-4717: adding threw the Day view to midnight).
    const stood = timelineCal.painted === drawn ? box.querySelector(".timeline-cal-hours")?.scrollTop : undefined;
    if (span === "weeklist") {
      timelineCalMount(box, head);
      timelineBlocks.weekList(box, all.filter((row) => timelineSpanAsked.holds(timelineBucketKey(row.when, "day"))), days, first, timelineCal.painted === drawn);
    } else if (span === "agenda") {
      timelineCalMount(box, head);
      timelineBlocks.agenda(box, all.filter((row) => timelineSpanAsked.holds(timelineBucketKey(row.when, "day"))), days, timelineCal.painted === drawn);
    } else {
      feed.replaceChildren();
      const grid = span === "year" ? timelineYear.grid(first, last, days)
        : span === "month" ? timelineCalMonth(first, last, days) : timelineBlocks.weekGrid(first, last, days, span);
      timelineCalMount(box, head, grid);
      trim = timelineCalFit(grid);
    }
    //: After the drawing: a phone's month draws the feed's rows under it, and the feed's own count ("30 of 270") stood here.
    timelineCountLine.write(`${shown.toLocaleString()}${timelineCal.more ? "+" : ""} ${shown === 1 ? "item" : "items"}`);
    $("timeline-count").dataset.kinds = timelineKindsText(rows);
    //: The hour rows open on the working day the first time a week is drawn,
    //: not at midnight; a repaint keeps where the reader scrolled to.
    const pane = box.querySelector(".timeline-cal-hours");
    if (pane && stood !== undefined) pane.scrollTop = stood;
    else if (pane) timelineBlocks.openAt(pane, TIMELINE_CAL_FIRST_HOUR);
    //: A month taller than the pane opens with today's row in view, not clipped
    //: at the fold with nothing to say there is more below.
    if (span === "month" && timelineCal.painted !== drawn) timelineCalShowToday(box);
    timelineCal.painted = drawn;
    timelineCalMoreHint(box);
    if (trim) trim();
    timelineCalRefocus(box);
    timelineCal.keep = undefined;
    timelineBlocks.shown(box);
    if (timelineCal.toDay) timelineCalShowDay(box, span);
    if (span === "day" || span === "agenda") window.timelineFit?.refocus(box);
  }

  //: **A month taller than the pane says so** (dog2 item 5: at 1280x800 the last
  //: week row sat below the fold and nothing hinted at it). The pane fades its
  //: bottom edge (`.is-more-below`, timeline-calendar-lazy.css) while there is
  //: more to scroll to; the scroll and the window's size keep it true.
  function timelineCalMoreHint(box) {
    const pane = box.closest(".timeline-scroll");
    if (!pane) return;
    const more = () => pane.scrollHeight - pane.scrollTop - pane.clientHeight > 4;
    const mark = (on) => pane.classList.toggle("is-more-below", on);
    const set = () => mark(more());
    set();
    if (pane.dataset.moreHint) return;
    pane.dataset.moreHint = "1";
    pane.addEventListener("scroll", set, { passive: true });
    const stop = onViewportResize({ read: () => (pane.isConnected ? more() : stop()), write: (on) => on !== undefined && mark(on) }); // the one resize phase (prefs.js); ends with the pane
  }

  //: The day asked for, where it is out of the window: today's month in the year, the day in a phone's week.
  function timelineCalShowDay(box, span) {
    timelineCal.toDay = false;
    const year = span === "year";
    const day = year ? box.querySelector(".is-today")?.closest("section") : span === "weeklist" && $("timeline-feed").querySelector(`[data-bucket="${timelineCal.focus}"]`);
    if (!day) return;
    const [pane, at] = [$("timeline-scroll").getBoundingClientRect(), day.getBoundingClientRect()];
    if (at.top < pane.top || at.bottom > pane.bottom) day.scrollIntoView({ block: year ? "center" : "start" });
  }

  function timelineCalShowToday(box) {
    const today = box.querySelector(".timeline-cal-month .is-today");
    const pane = box.closest(".timeline-scroll");
    if (!today || !pane) return;
    const over = today.getBoundingClientRect().bottom - pane.getBoundingClientRect().bottom;
    if (over > 0) pane.scrollTop += over + 4;
  }

  //: A repaint rebuilds every button, so the focus is put back where it was:
  //: on the head's control that was pressed, or on the day.
  function timelineCalRefocus(box) {
    const act = box.dataset.refocusAct;
    const day = box.dataset.refocus;
    const moved = box.dataset.refocusKey;
    delete box.dataset.refocusAct;
    delete box.dataset.refocus;
    delete box.dataset.refocusKey;
    if (moved && box.querySelector(`[data-cal-key="${moved}"]`)) return box.querySelector(`[data-cal-key="${moved}"]`).focus({ preventScroll: true });
    //: `preventScroll`: the week has just been scrolled to its working hours.
    if (act) box.querySelector(`[data-cal-act="${act}"]`)?.focus({ preventScroll: true });
    else if (day) box.querySelector(`.timeline-cal-stop[data-cal-day="${timelineCal.focus}"]`)?.focus({ preventScroll: true });
  }

  //: The period's own row: earlier, its name, later, the reminders chip when
  //: the reminders tab sent the reader here, and the span.
  function timelineCalMount(box, head, grid) {
    for (const child of [...box.children]) if (child !== head) child.remove();
    if (box.firstChild !== head) box.prepend(head);
    if (grid) box.appendChild(grid);
  }

  function timelineCalHead(span, first) {
    //: One head for good, with its span strip never lifted out: moving an element
    //: cancels its running animation, which is the strip's glide.
    const head = timelineCal.headEl || (timelineCal.headEl = Object.assign(document.createElement("div"), { className: "timeline-cal-head" }));
    const phone = !window.matchMedia("(min-width: 768px)").matches;
    const seg = phone ? timelineCalSpanPick(span) : timelineCalSpanSeg(span);
    for (const child of [...head.children]) if (child !== seg) child.remove();
    const unit = { agenda: "month", weeklist: "week" }[span] || span;
    const step = (delta) => smallButton(
      delta < 0 ? "ph:caret-left" : "ph:caret-right",
      `${delta < 0 ? "Earlier" : "Later"} ${unit}`,
      () => timelineCalMove(delta, unit)
    );
    const back = step(-1);
    const on = step(1);
    back.classList.add("icon-only");
    on.classList.add("icon-only");
    back.setAttribute("aria-label", `Earlier ${unit}`);
    on.setAttribute("aria-label", `Later ${unit}`);
    const title = document.createElement("h3");
    title.className = "timeline-cal-title";
    title.setAttribute("role", "status");
    const [from, to] = [timelineCalDate(first), timelineCalDate(timelineCalRange(span, first)[1])];
    title.textContent = span === "year" ? first.slice(0, 4)
      : span === "day" ? TIMELINE_CAL_LONG.format(from)
      : unit === "week" && to.getMonth() !== from.getMonth()
        ? timelineMonthsText(from, to)
        : TIMELINE_CAL_MONTH.format(from);
    const name = smallButton(`${title.textContent} ph:caret-down`, "Go to another day, month or year", () => lazyScript("/js/timeline-cal-blocks.js").then((ok) => ok && timelineBlocks.jump(name)));
    name.classList.add("timeline-cal-titlebtn");
    name.dataset.calAct = "title";
    title.replaceChildren(name);
    //: The day's way to the feed, in words: "+n more" used to be one, and left the calendar unasked.
    const feed = span === "day" && smallButton("ph:list-bullets Show in feed", "This day in the feed, with what is around it", () => timelineCalOpenDay(timelineCal.focus));
    if (feed) {
      feed.classList.add("timeline-cal-tofeed");
      feed.dataset.calAct = "feed";
    }
    //: Today is the dock's own button (and T), not a second one here.
    back.dataset.calAct = "earlier";
    on.dataset.calAct = "later";
    //: Both steps before the title: after it, the later one moved with the date's length.
    //: A phone's month and a day are read past their end (`until`): what lies there is not in the count beside this.
    const past = timelineCal.rows.filter((row) => row.when >= timelineCalDate(timelineDayShift(timelineBucketKey(to, "day"), 1))).length;
    head.prepend(back, on, title, ...(feed ? [feed] : []), ...(timelineCal.beside?.(past) || []));
    //: One day on its own has its page at the head, there or not yet written: the pressed day no longer starts one by itself.
    if (span === "day" && document.documentElement.dataset.design === "blend") {
      const page = smallButton("ph:calendar-dot Day page", "Open this day's page, or start it", () => openDayPage(first));
      page.dataset.calAct = "page";
      title.after(page);
    }
    if (seg && seg.parentNode !== head) head.appendChild(seg);
    if (timelineCal.only) {
      const only = smallButton("ph:x Show: reminders", "Show every kind again", () => {
        timelineCal.only = null;
        paintTimeline();
      }, false);
      only.className = "library-chip active timeline-cal-only";
      only.dataset.calAct = "only";
      seg ? seg.before(only) : head.appendChild(only);
    }
    return head;
  }

  //: A phone's spans in one select: a strip took a row of its own. Kept between paints as the strip is, so the focus stays on it.
  function timelineCalSpanPick(span) {
    const now = { agenda: "month", weeklist: "week" }[span] || span;
    let pick = timelineCal.spanPick;
    if (!pick) {
      pick = timelineCal.spanPick = document.createElement("select");
      pick.className = "small-select";
      pick.setAttribute("aria-label", "How much the calendar shows");
      for (const name of ["week", "month", "year"]) pick.appendChild(new Option(name[0].toUpperCase() + name.slice(1), name));
      pick.addEventListener("change", () => timelineCalSetSpan(pick.value));
      timelineCal.spanPickBox = Object.assign(document.createElement("span"), { className: "timeline-cal-pick" });
      timelineCal.spanPickBox.appendChild(pick);
    }
    if (pick.value !== now) pick.value = now;
    return timelineCal.spanPickBox;
  }

  //: The strip is kept between paints and only its buttons' state changes: a
  //: strip built afresh each paint has no earlier position for `glideStrip`
  //: (shell-reminders.js) to slide from, so the choice jumped (the owner, 2026-10-11). Month is left out below 1024,
  //: so the kept strip is rebuilt when the set of options differs.
  function timelineCalSpanSeg(span) {
    const wide = window.matchMedia("(min-width: 1024px)").matches;
    const names = TIMELINE_CAL_SPANS.filter((name) => wide || name !== "month");
    let seg = timelineCal.spanSeg;
    if (!seg || seg.dataset.spans !== names.join()) {
      seg = document.createElement("div");
      seg.className = "seg seg-compact timeline-cal-span";
      seg.setAttribute("role", "group");
      seg.setAttribute("aria-label", "How much the calendar shows");
      seg.dataset.spans = names.join();
      for (const name of names) {
        const button = document.createElement("button");
        button.type = "button";
        button.dataset.calSpan = name;
        button.textContent = name[0].toUpperCase() + name.slice(1);
        seg.appendChild(button);
      }
      timelineCal.spanSeg = seg;
    }
    for (const button of seg.children) {
      const pressed = button.dataset.calSpan === span;
      button.classList.toggle("active", pressed);
      button.setAttribute("aria-pressed", String(pressed));
    }
    return seg;
  }

  //: One label a screen reader hears for a day: the date, then what it holds.
  function timelineCalDayLabel(key, day) {
    const parts = [TIMELINE_CAL_LONG.format(timelineCalDate(key))];
    if (timelineCal.holidays[key]) parts.push(`${timelineCal.holidays[key]}, a public holiday`);
    for (const b of timelineCal.birthdays[key] || []) parts.push(birthdays.who(b));
    if (day?.page) parts.push("has a day page");
    const timed = day ? day.items.filter(timelineCalTimed).length + (day.tails || []).length : 0;
    if (timed) parts.push(`${timed} at a time`);
    if (day?.items.some((row) => row.allDay)) parts.push(`${day.items.filter((row) => row.allDay).length} all day`);
    if (day?.dots.length) parts.push(`${day.dots.length} written`);
    return parts.join(", ");
  }

  function timelineCalMonth(first, last, days) {
    const grid = document.createElement("div");
    grid.className = "timeline-cal-month";
    grid.setAttribute("role", "group");
    grid.setAttribute("aria-label", TIMELINE_CAL_MONTH.format(timelineCalDate(first)));
    //: 2024-01-01 was a Monday: weekday names in the reader's language.
    for (let i = 0; i < 7; i += 1) {
      const name = document.createElement("span");
      name.className = "timeline-cal-dow";
      name.setAttribute("aria-hidden", "true");
      name.textContent = new Date(2024, 0, 1 + i).toLocaleDateString(undefined, { weekday: "short" });
      grid.appendChild(name);
    }
    for (let i = (timelineCalDate(first).getDay() + 6) % 7; i > 0; i -= 1) {
      const pad = document.createElement("span");
      pad.className = "timeline-cal-pad";
      grid.appendChild(pad);
    }
    const focus = timelineCalStop(first, last);
    for (let key = first; key <= last; key = timelineDayShift(key, 1)) {
      grid.appendChild(timelineCalCell(key, days.get(key), key === focus, "month"));
    }
    grid.dataset.weeks = Math.ceil((grid.childElementCount - 7) / 7); // they share the pane's height (the CSS)
    return grid;
  }

  //: The one day in the period that holds the tab stop: the focused day when
  //: it is on screen, else today, else the first.
  function timelineCalStop(first, last) {
    const today = timelineBucketKey(new Date(), "day");
    if (timelineCal.focus >= first && timelineCal.focus <= last) return timelineCal.focus;
    return today >= first && today <= last ? today : first;
  }

  //: One day's box. `place` is "month" (a month cell, the period's tab stop),
  //: "allday" (the week's all-day row, its tab stop) or an hour of the week.
  function timelineCalCell(key, day, stop, place) {
    const cell = document.createElement("div");
    cell.className = "timeline-cal-cell";
    cell.dataset.calDay = key;
    const today = timelineBucketKey(new Date(), "day");
    cell.classList.toggle("is-today", key === today);
    cell.classList.toggle("is-past", key < today);
    const hourly = typeof place === "number";
    if (hourly) {
      cell.dataset.calHour = String(place);
      cell.classList.add("timeline-cal-hourcell");
    } else {
      cell.classList.add("timeline-cal-stop", `timeline-cal-${place}cell`);
      cell.setAttribute("role", "group");
      cell.tabIndex = stop ? 0 : -1;
      cell.setAttribute("aria-label", `${timelineCalDayLabel(key, day)}, press Enter to open the day${timelineCalSpan() === "day" ? " in the feed" : ""}`);
      cell.appendChild(timelineCalCellHead(key, day, stop, place === "month"));
    }
    const all = day ? day.items : [];
    //: An hour is ground to add on and drop on; what is in it is the day's layer over the hours (timeline-cal-blocks.js).
    return hourly ? cell : timelineCalFill(cell, key, day, all, place, stop);
  }

  //: The rest of a day opens that day, never another view (L-timeline-10850: it left for the feed). On the day itself
  //: the all-day row grows to hold them; only more at one hour than the lanes hold is the feed's to list.
  function timelineCalMore(key, count, stop, place) {
    const here = timelineCalSpan() === "day";
    const unfold = here && place === "allday";
    const day = TIMELINE_CAL_LONG.format(timelineCalDate(key));
    const hint = unfold ? "Show all of them" : here ? `Everything on ${day}, in the feed` : `Everything on ${day}`;
    const more = smallButton(`+${count} more`, hint, () => {
      if (!unfold) return timelineCalPick(key);
      timelineCal.unfolded = key;
      $("timeline-calendar").dataset.refocus = "1";
      return paintTimelineCalendar();
    });
    more.classList.add("timeline-cal-more");
    more.tabIndex = stop ? 0 : -1;
    return more;
  }

  //: A month cell or the all-day row: the day's timed rows, then what was
  //: written as chips with titles (the owner, 2026-10-11: "items show only as
  //: dots"). How many fit is measured once the grid is in the page (`timelineCalFit`); a cell too short for a chip
  //: and a "+n" falls back to the dots of decision 15.
  function timelineCalFill(cell, key, day, items, place, stop) {
    const shown = place === "allday" ? items.filter((row) => !timelineCalTimed(row)) : items;
    const notes = day ? day.dots : [];
    for (const row of shown) cell.appendChild(timelineCalItem(row, stop));
    const open = place === "allday" && timelineCal.unfolded === key && timelineCalSpan() === "day";
    cell.classList.toggle("is-unfolded", open);
    const most = open ? notes.length : TIMELINE_CAL_NOTE_CHIPS;
    for (const row of notes.slice(0, most)) cell.appendChild(timelineCalItem(row, stop));
    const more = timelineCalMore(key, 0, stop, place);
    more.hidden = true;
    more.dataset.extra = String(Math.max(0, notes.length - most));
    cell.appendChild(more);
    cell.dataset.count = String(day ? day.rows.length : 0);
    return cell;
  }

  //: How many one-line rows a month cell or all-day row has room for, then
  //: shows that many chips; the last slot is "+n more" when some are left, and
  //: a cell with room for no chip beside its "+n" shows dots for the notes.
  //: Run once the grid is attached; returns the trim for the caller to run last.
  function timelineCalFit(root) {
    //: Three passes, not one per cell (INBOX 1446): show all, measure all,
    //: trim all. Cells have fixed heights (`--cal-month-cell`, `--cal-allday`).
    const cells = [];
    for (const cell of root.querySelectorAll(".timeline-cal-monthcell, .timeline-cal-alldaycell:not(.is-unfolded)")) {
      const chips = [...cell.querySelectorAll(":scope > .timeline-cal-item")];
      const more = cell.querySelector(":scope > .timeline-cal-more");
      const head = cell.querySelector(":scope > .timeline-cal-cellhead");
      if (!more || !head) continue;
      for (const chip of chips) chip.hidden = false;
      more.hidden = false;
      cells.push({ cell, chips, more, head });
    }
    const rooms = cells.map(({ cell, more, head }) => {
      //: A cell with no box (the calendar is not on screen) is left as drawn.
      if (!cell.clientHeight) return null;
      const style = getComputedStyle(cell);
      const gap = parseFloat(style.rowGap) || 0;
      const room = cell.clientHeight - parseFloat(style.paddingTop) - parseFloat(style.paddingBottom) - head.offsetHeight - gap;
      return Math.max(0, Math.floor((room + gap) / (more.offsetHeight + gap)));
    });
    return () => cells.forEach(({ cell, chips, more }, n) => {
      const slots = rooms[n];
      if (slots === null) {
        more.hidden = true;
        return;
      }
      const notes = chips.filter((chip) => chip.classList.contains("is-note"));
      const extra = Number(more.dataset.extra || 0);
      const total = chips.length + extra;
      //: Chips for everything when it fits; else one slot goes to "+n".
      const dots = notes.length > 0 && slots < 2;
      let keep = total <= slots ? chips.length : slots - 1;
      if (dots) keep = Math.min(chips.length - notes.length, TIMELINE_CAL_ROWS, slots - 1);
      keep = Math.max(0, keep);
      cell.classList.toggle("is-dots", dots);
      chips.forEach((chip, i) => { chip.hidden = (dots && chip.classList.contains("is-note")) || i >= keep; });
      const left = dots ? chips.length - notes.length - keep : total - keep;
      more.hidden = left <= 0 || slots < 1;
      if (!more.hidden) more.textContent = `+${left} more`;
    });
  }

  //: Whether a row has a time of its own (an event, a meeting or a mentioned day may be all day).
  function timelineCalTimed(row) {
    return !row.allDay;
  }

  //: The cell's head: the number, the day's page, the dots.
  function timelineCalCellHead(key, day, stop, numbered) {
    const head = document.createElement("div");
    head.className = "timeline-cal-cellhead";
    if (numbered) {
      const number = document.createElement("span");
      number.className = "timeline-cal-num";
      number.textContent = String(Number(key.slice(8)));
      head.appendChild(number);
    }
    if (timelineCal.holidays[key]) head.appendChild(timelineHolidays.mark(timelineCal.holidays[key]));
    for (const b of timelineCal.birthdays[key] || []) head.appendChild(birthdays.opener(b, b.name));
    if (day?.page) {
      const page = smallButton("ph:calendar-dot Day page", "Open this day's page", () => openDayPage(key));
      page.classList.add("timeline-cal-page");
      page.tabIndex = stop ? 0 : -1;
      page.draggable = true;
      page.dataset.calKey = day.page.key;
      head.appendChild(page);
    }
    if (day?.dots.length) head.appendChild(timelineCalDots(key, day.dots.length, stop));
    return head;
  }

  function timelineCalDots(key, count, stop) {
    const dots = document.createElement("button");
    dots.type = "button";
    dots.className = "timeline-cal-dots";
    dots.tabIndex = stop ? 0 : -1;
    const label = `${count} written on ${TIMELINE_CAL_SHORT.format(timelineCalDate(key))}: open the day${timelineCalSpan() === "day" ? " in the feed" : ""}`;
    dots.title = label;
    dots.setAttribute("aria-label", label);
    for (let i = 0; i < Math.min(count, TIMELINE_CAL_DOTS); i += 1) {
      const dot = document.createElement("span");
      dot.className = "timeline-cal-dot";
      dots.appendChild(dot);
    }
    if (count > TIMELINE_CAL_DOTS) {
      const more = document.createElement("span");
      more.className = "timeline-cal-dotcount";
      more.textContent = String(count);
      dots.appendChild(more);
    }
    dots.addEventListener("click", () => timelineCalPick(key));
    return dots;
  }

  //: A row's glyph: a reminder's bell, a meeting's people, else the note's own
  //: (a note that talks about the day, a document, a map, or a note).
  function timelineCalGlyph(row) {
    if (row.span) return "ph:arrows-horizontal";
    if (row.also) return "ph:arrow-bend-down-right";
    if (row.kind === "reminder") return row.event ? "ph:calendar-check" : thingIcon("reminder");
    if (row.kind === "goal") return thingIcon("goal");
    if (row.kind === "photo") return thingIcon("image");
    if (row.placedBy === "meeting") return thingIcon("meeting");
    if (row.kind === "document") return thingIcon("document");
    if (row.kind === "board") return thingIcon("map");
    return row.placedBy === "mentioned" ? "ph:clock-countdown" : "ph:note";
  }

  //: A written note's moment is when it was typed, which is not its time on the grid.
  const timelineCalClock = (row) => (row.allDay || !(row.kind === "reminder" || row.placedBy === "meeting" || row.placedBy === "mentioned") ? "" : timelineEvent.clock(row, TIMELINE_CAL_TIME));
  function timelineCalItem(row, stop) {
    const time = timelineCalClock(row);
    //: One line has room for when it starts and its name; the end is in the tooltip, the block and the card.
    const start = time && row.end ? TIMELINE_CAL_TIME.format(row.when) : time;
    const extra = row.repeat ? ", a later repeat" : row.reminded ? ", with a reminder" : "";
    const hint = row.span
      ? `Continues, ${TIMELINE_ROW_FULL_DATE.span(row.from, row.until)}: ${row.title}`
      : row.also ? [`Also on this day: ${row.title}`, timelineRow.names(row)].filter(Boolean).join(". ") : `${row.title}${time ? `, ${time}` : ""}${extra}`;
    const item = smallButton(`${timelineCalGlyph(row)} ${row.title}`, hint, () => timelineCalOpenRow(row, item));
    if (start) item.querySelector(".ph-text")?.prepend(Object.assign(document.createElement("span"), { className: "timeline-cal-start", textContent: `${start} ` }));
    item.classList.toggle("is-also", Boolean(row.also));
    const timed = row.kind === "reminder" || row.placedBy === "meeting";
    item.classList.add("timeline-cal-item", `is-${timed ? row.kind === "reminder" ? "reminder" : "meeting" : "note"}`);
    item.classList.toggle("is-done", row.done === true);
    item.dataset.calKey = row.key;
    item.tabIndex = stop ? 0 : -1;
    //: A meeting or a note drags too, so the drop can say why it stays (decision 16);
    //: an "also on" chip is not the note's row and does not.
    item.draggable = !row.also;
    if (row.repeat) item.draggable = false; // only the next time is a reminder that can move
    item.classList.toggle("is-repeat", row.repeat);
    return item;
  }

  //: Where a closer look at a period that was stepped to opens: today when it is in it, else its first day that holds
  //: something. The day number kept from the last month opened January on an empty week (L-timeline-10850).
  function timelineCalLand() {
    const from = timelineCalSpan();
    const [first, last] = timelineCalRange(from === "agenda" ? "month" : from, timelineCal.focus);
    const today = timelineBucketKey(new Date(), "day");
    if (today >= first && today <= last) return today;
    const held = [...timelineCalDays(timelineVisibleRows(timelineCal.rows)).keys()].filter((key) => key >= first && key <= last);
    return held.sort()[0] || first;
  }

  //: Each closer look is a step, so Back from a day returns to the month it was pressed in (L-timeline-11159).
  function timelineCalVisit(how) {
    const { span, focus } = timelineCal;
    recordTabVisit("timeline", `cal:${span}:${focus}`, `Calendar, ${span} of ${TIMELINE_CAL_SHORT.format(timelineCalDate(focus))}`, how);
  }

  openHistoryEntry.timeline = (section) => {
    const [, span, focus] = section.match(/^cal:(\w+):([\d-]+)$/) || [];
    if (!span) return;
    Object.assign(timelineCal, { span, focus, stepped: false });
    prefs.set("timeline-view", "calendar");
    syncTimelineViewSeg();
    paintTimeline();
  };

  function timelineCalSetSpan(span) {
    //: Only a closer look: from a week out to its month and back is the same week.
    if (timelineCal.stepped && TIMELINE_CAL_SPANS.indexOf(span) > TIMELINE_CAL_SPANS.indexOf(timelineCal.span)) timelineCal.focus = timelineCalLand();
    timelineCal.stepped = false;
    timelineCalVisit({ refine: true });
    timelineCal.span = span;
    timelineCalVisit();
    try { prefs.set(TIMELINE_CAL_SPAN_STORE, span); } catch { /* a private window */ }
    $("timeline-calendar").dataset.refocus = "1";
    paintTimelineCalendar();
  }

  //: A row opens where it lives, as the feed's row actions do.
  function timelineCalOpenRow(row, item) {
    if (row.kind === "reminder") return timelineBlocks.card(row, item);
    if (row.kind === "photo") return openLightbox([{ filename: row.title, url: row.url, getUrl: () => row.url, takenAt: row.whenIso, addedAt: row.writtenAt || "" }], 0);
    if (["goal", "document"].includes(row.kind)) return openThing(row.kind, row.id);
    if (row.kind === "board" && row.board) return openThing("board", row.board.id);
    switchTab("notes");
    showNotesSection("browse");
    return flashEntry(row.id);
  }

  //: A press or Enter or Space on a day's ground: the day in the Day view, or
  //: from the Day view the day in the feed (decision 20).
  function timelineCalPick(key) {
    timelineCal.focus = key;
    timelineCal.stepped = false;
    if (timelineCalSpan() === "day") return timelineCalOpenDay(key);
    return timelineCalSetSpan("day");
  }

  //: A day in the feed: the Day view's own button and Enter (decision 20).
  //: The feed is scrolled to the day when its range holds it; otherwise the
  //: range becomes that one day, said in the Options menu like any custom range.
  async function timelineCalOpenDay(key) {
    if (timelineViewMode() !== "feed") {
      if (timelineViewMode() === "calendar") timelineCalVisit({ refine: true });
      recordTabVisit("timeline", "view:feed");
      prefs.set("timeline-view", "feed");
      syncTimelineViewSeg();
      paintTimeline();
    }
    const feed = $("timeline-feed");
    const dayOf = (row) => timelineBucketKey(timelineById.get(row.dataset.key).when, "day");
    //: By row, not by heading: a feed told by weeks or months has the day inside one of its sections.
    const find = (on) => [...feed.querySelectorAll(".timeline-row, .row-shell")].find((row) => on(dayOf(row)));
    const show = (row) => {
      const section = row.closest(".timeline-bucket");
      timelineLandOn(section.querySelector(".timeline-row, .row-shell") === row ? section : row);
      timelineFocusFirstIn(row, { preventScroll: true });
    };
    const oldest = () => timelineBucketKey(timelineRows.at(-1).when, "day");
    const range = $("timeline-days").value;
    const that = (day) => day === key;
    //: A day of this range the feed has not reached yet is read up to; a day outside it changes the range.
    const inside = range === "custom"
      ? key >= $("timeline-start-date").value && (!$("timeline-end-date").value || key <= $("timeline-end-date").value)
      : range === "0" || (Number(range) > 0 && key >= timelineDayShift(timelineBucketKey(new Date(), "day"), -Number(range)));
    if (inside && timelineRows.length && !find(that)) await timelineReadAll(() => key <= oldest());
    const row = find(that);
    if (row) return show(row);
    //: Nothing on it: the feed stands at what came before it, and says so. Narrowing to the day left an empty page.
    const before = inside && find((day) => day < key);
    const near = before || (inside && [...feed.querySelectorAll(".timeline-row, .row-shell")].at(-1));
    if (near) {
      show(near);
      return toast(`Nothing on ${TIMELINE_CAL_LONG.format(timelineCalDate(key))}. This is what came ${before ? "before" : "after"} it.`);
    }
    if (inside) return;
    //: Outside the range: its year becomes the range, as the year menu sets it, so the day has what is around it.
    if (Number.isInteger(Number(range))) timelineRecall.before = range;
    $("timeline-days").value = "custom";
    $("timeline-custom-range").classList.remove("hidden");
    $("timeline-start-date").value = `${key.slice(0, 4)}-01-01`;
    $("timeline-end-date").value = `${key.slice(0, 4)}-12-31`;
    await renderTimeline();
    timelineRenders.placed = timelineRenders.n; // on this day, not today
    timelineStripEnd = timelineMonth.endFor(key); // the new range put the strip on its own newest day
    return timelineCalOpenDay(key);
  }

  function timelineCalMove(delta, unit) {
    const date = timelineCalDate(timelineCal.focus);
    if (unit === "month" || unit === "year") {
      const day = date.getDate();
      date.setDate(1);
      date.setMonth(date.getMonth() + delta * (unit === "year" ? 12 : 1));
      date.setDate(Math.min(day, new Date(date.getFullYear(), date.getMonth() + 1, 0).getDate()));
    } else {
      date.setDate(date.getDate() + delta * (unit === "week" ? 7 : 1));
    }
    timelineCal.focus = timelineBucketKey(date, "day");
    timelineCal.stepped = unit !== "day";
    //: A phone's month opens on today, or on its first day.
    const today = timelineBucketKey(new Date(), "day");
    if (timelineCalSpan() === "agenda") timelineCal.focus = timelineCal.focus.slice(0, 7) === today.slice(0, 7) ? today : `${timelineCal.focus.slice(0, 7)}-01`;
    paintTimelineCalendar();
  }

  function timelineCalendarToday() {
    timelineCal.stepped = false;
    timelineCal.focus = timelineBucketKey(new Date(), "day");
    $("timeline-calendar").dataset.refocus = "1";
    timelineCal.painted = ""; // the hours go back to now, also when today is the day drawn
    timelineCal.toDay = true;
    paintTimelineCalendar();
  }

  //: "Plan today" (the Reminders month card, the command list): the Day view on that day, with what waits beside it.
  function timelineCalendarPlan(key = timelineBucketKey(new Date(), "day")) {
    timelineCal.span = "day";
    return lazyScript("/js/timeline-cal-fit.js").then((ok) => {
      if (ok) timelineFit.unfold();
      timelineCalendarOn(key);
    });
  }

  //: Sent here to see a reminder: a year only shades its day, so the month opens. The stored choice is left alone.
  function timelineCalNearer() {
    if (timelineCal.span === "year") timelineCal.span = "month";
  }

  //: A note offer's "Show on calendar" (INBOX 904 B72): this view on that day,
  //: every kind shown, the span the reader last chose kept. The read is dropped:
  //: the reminder was made after it, and the month's cached rows lack it.
  function timelineCalendarOn(key, { feed = false } = {}) {
    if (feed) return timelineCalOpenDay(key); //: the day strip's press: the same day, in the feed under it
    timelineCal.url = "";
    timelineCal.only = null;
    timelineCal.focus = key;
    timelineCal.stepped = false;
    timelineCalNearer();
    $("timeline-calendar").dataset.refocus = "1";
    prefs.set("timeline-view", "calendar");
    syncTimelineViewSeg();
    paintTimeline();
  }

  //: The reminders tab's Calendar button (decision 19): this view, reminders
  //: only, on today.
  function timelineCalendarReminders() {
    timelineCal.only = "reminder";
    timelineCal.focus = timelineBucketKey(new Date(), "day");
    timelineCal.stepped = false;
    timelineCalNearer();
    prefs.set("timeline-view", "calendar");
    syncTimelineViewSeg();
    paintTimeline();
  }

  //: The keys (decision 18): T today, the arrows a day or a week, Page Up and
  //: Page Down a month, Home and End the week's ends, Enter the day in the
  //: feed, N the add sheet on the day. Only on a day, not inside a row.
  function timelineCalKeys(event) {
    if (event.altKey && timelineCalKeyMove(event)) return;
    const cell = event.target.closest?.(".timeline-cal-stop");
    if (!cell || event.target !== cell || event.ctrlKey || event.metaKey || event.altKey) return;
    const key = cell.dataset.calDay;
    const step = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 }[event.key];
    const date = timelineCalDate(key);
    let next = null;
    if (step) next = timelineDayShift(key, step);
    else if (event.key === "Home") next = timelineDayShift(key, -((date.getDay() + 6) % 7));
    else if (event.key === "End") next = timelineDayShift(key, 6 - ((date.getDay() + 6) % 7));
    else if (event.key === "PageUp" || event.key === "PageDown") {
      timelineCal.focus = key;
      $("timeline-calendar").dataset.refocus = "1";
      timelineCalMove(event.key === "PageUp" ? -1 : 1, "month");
      timelineCal.stepped = false; // the ring is on that day, so it is chosen
    } else if (event.key === "t" || event.key === "T") timelineCalendarToday();
    else if (event.key === "Enter" || event.key === " ") timelineCalPick(key);
    else if (event.key === "n" || event.key === "N") timelineCalAdd(key);
    else return;
    event.preventDefault();
    if (next) timelineCalFocus(next);
  }

  //: The drag's keyboard twin (WCAG 2.2, 2.5.7): Alt and an arrow on a
  //: reminder moves it a day left or right, and up or down a week in the
  //: month or an hour in the week and the day, through the same move and undo.
  //: With Shift, up and down move an event's end instead.
  function timelineCalKeyMove(event) {
    const item = event.target.closest?.(".timeline-cal-item.is-reminder");
    const step = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -1, ArrowDown: 1 }[event.key];
    if (!item || !step) return false;
    const row = timelineCal.rows.find((r) => r.key === item.dataset.calKey);
    if (!row) return false;
    event.preventDefault();
    if (row.repeat) return Boolean(toast(TIMELINE_CAL_REPEAT, "info")) || true;
    $("timeline-calendar").dataset.refocusKey = row.key;
    if (event.shiftKey && !["ArrowLeft", "ArrowRight"].includes(event.key)) return Boolean(timelineBlocks.keyLength(row, step)) || true;
    const day = timelineBucketKey(row.when, "day");
    const across = event.key === "ArrowLeft" || event.key === "ArrowRight";
    if (across) timelineCalMoveReminder(row, timelineDayShift(day, step), null);
    else if (timelineCalSpan() === "month") timelineCalMoveReminder(row, timelineDayShift(day, 7 * step), null);
    else timelineCalMoveReminder(row, day, Math.min(23, Math.max(0, row.when.getHours() + step)));
    return true;
  }

  function timelineCalFocus(key) {
    timelineCal.focus = key;
    timelineCal.stepped = false;
    const box = $("timeline-calendar");
    const target = box.querySelector(`.timeline-cal-stop[data-cal-day="${key}"]`);
    if (!target) {
      box.dataset.refocus = "1";
      paintTimelineCalendar();
      return;
    }
    for (const stop of box.querySelectorAll(".timeline-cal-stop")) {
      const on = stop === target;
      stop.tabIndex = on ? 0 : -1;
      for (const inner of stop.querySelectorAll("button")) inner.tabIndex = on ? 0 : -1;
    }
    for (const inner of box.querySelectorAll(".timeline-cal-layer > button")) inner.tabIndex = inner.parentNode.dataset.calLayer === key ? 0 : -1;
    target.focus();
  }

  //: N, a double click and the bar's Add (the calendar's chosen day, today from the other views): the add sheet, its own
  //: lazy file (timeline-cal-add.js), since most visits to the calendar add nothing.
  function timelineCalAdd(key = timelineViewMode() === "calendar" ? timelineCal.focus : timelineBucketKey(new Date(), "day"), hour = null) {
    //: The sheet writes through `addReminder` (shell-reminders-late.js), shows the edit form's own fields (reminder-edit.js)
    //: and shows what it made on the calendar (timeline-cal-blocks.js), so those files come first.
    return lazyScript("/js/shell-reminders-late.js").then(() => lazyScript("/js/reminder-edit.js")).then(() => lazyScript("/js/timeline-cal-blocks.js"))
      .then(() => lazyScript("/js/timeline-cal-add.js")).then((ok) => ok && timelineCalAddOpen(key, hour));
  }

  // --- Drag to reschedule (decision 16) ---------------------------------------
  //
  // A reminder dropped on a day keeps its time of day; dropped on an hour, it
  // takes the hour and keeps its minutes. A day page dropped on a day without
  // one takes that day as its title. Anything else, and a time already past,
  // is refused with the reason. Every move is on the undo bar.

  function timelineCalDropTarget(event) {
    return event.target.closest?.("#timeline-calendar [data-cal-day]") || null;
  }

  function timelineCalDragStart(event) {
    const source = event.target.closest?.("[data-cal-key]");
    if (!source) return;
    timelineCal.drag = source.dataset.calKey;
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData(TIMELINE_CAL_DRAG, timelineCal.drag);
    event.dataTransfer.setData("text/plain", source.textContent.trim());
    //: The blocks let the hours under them take the drop; set after the start, or the browser drops the drag with its source.
    setTimeout(() => { if (timelineCal.drag) $("timeline-calendar").dataset.dragging = "1"; }, 0);
  }

  function timelineCalDragOver(event) {
    const target = timelineCalDropTarget(event);
    if (!target || !timelineCal.drag) return;
    event.preventDefault();
    event.dataTransfer.dropEffect = "move";
    const box = $("timeline-calendar");
    if (box.dataset.over === `${target.dataset.calDay}:${target.dataset.calHour || ""}`) return;
    box.querySelector(".is-drop")?.classList.remove("is-drop");
    target.classList.add("is-drop");
    box.dataset.over = `${target.dataset.calDay}:${target.dataset.calHour || ""}`;
  }

  function timelineCalDragEnd() {
    const box = $("timeline-calendar");
    box.querySelector(".is-drop")?.classList.remove("is-drop");
    delete box.dataset.over;
    delete box.dataset.dragging;
    timelineCal.drag = null;
  }

  async function timelineCalDrop(event) {
    const target = timelineCalDropTarget(event);
    const key = timelineCal.drag || event.dataTransfer.getData(TIMELINE_CAL_DRAG);
    timelineCalDragEnd();
    if (!target || !key) return;
    event.preventDefault();
    const day = target.dataset.calDay;
    const hour = target.dataset.calHour === undefined ? null : Number(target.dataset.calHour);
    const row = timelineCal.rows.find((r) => r.key === key);
    if (!row) return window.timelineFit?.drop(key, day, hour); // from the list beside the day
    if (row.kind === "reminder") return timelineCalMoveReminder(row, day, hour);
    if (timelineIsDailyNote(row) && row.kind === "note") return timelineCalMovePage(row, day);
    toast("Only a reminder or a day page moves by dragging; a meeting's date is in its note.", "info");
  }

  async function timelineCalMoveReminder(row, day, hour) {
    const after = timelineCalDate(day);
    after.setHours(hour === null ? row.when.getHours() : hour, row.when.getMinutes(), 0, 0);
    if (after.getTime() === row.when.getTime()) return;
    if (after < new Date() && !row.event) {
      toast("A reminder moves only to a time still ahead: drop it on today or later.", "info");
      return;
    }
    return timelineCalReschedule(row, after);
  }

  //: A reminder at another time, with its Undo.
  async function timelineCalReschedule(row, after) {
    const before = new Date(row.whenIso);
    const put = (due, restore) => async () => {
      await apiJson(`/reminders/${row.id}`, { method: "PUT", body: JSON.stringify({ due_at: due, restore, ...timelineEvent.shift(row, due) }) });
      timelineCal.url = "";
      paintTimeline();
      loadReminders();
    };
    try {
      await put(after.toISOString(), false)();
    } catch (error) {
      return void toast(voiceLine("failed", "move that reminder", error.message), true);
    }
    const when = `${TIMELINE_CAL_SHORT.format(after)}, ${TIMELINE_CAL_TIME.format(after)}`;
    const act = await pushUndo(`Moved “${row.title}” to ${when}`, put(before.toISOString(), true), put(after.toISOString(), true));
    toastAction(voiceLine("done", `Moved “${row.title}” to ${when}`), "Undo", async () => {
      settleUndoFromToast(act);
      await act.undo().catch((error) => toast(error.message, true));
    });
  }

  //: A day page is a note titled with its day (`dailyNoteTitle`), so moving it
  //: is a new first line, refused where the day already has a page.
  async function timelineCalMovePage(row, day) {
    const from = timelineBucketKey(row.when, "day");
    if (from === day) return;
    if (timelineCalDays(timelineCal.rows).get(day)?.page) {
      toast("That day already has a page; open it to write there.", "info");
      return;
    }
    const retitle = (fromKey, toKey) => async () => {
      const entry = await apiJson(`/entries/${row.id}`);
      const content = String(entry.content || "").replace(fromKey, dailyNoteTitle(toKey));
      await apiJson(`/entries/${row.id}`, { method: "PUT", body: JSON.stringify({ content, base_hash: entry.content_hash }) });
      timelineCal.url = "";
      paintTimeline();
    };
    try {
      await retitle(from, day)();
    } catch (error) {
      return void toast(voiceLine("failed", "move that day page", error.message), true);
    }
    pushUndo(`Moved the page for ${from} to ${day}`, retitle(day, from), retitle(from, day));
    toast(`The page for ${from} is now the page for ${day}.`);
  }

  onSurface("timeline", () => {
    //: Wired once, on the view's box: the cells are rebuilt on every paint and a
    //: listener per cell would pile up with them.
    (() => {
      const box = $("timeline-calendar");
      box.addEventListener("keydown", timelineCalKeys);
      box.addEventListener("dragstart", timelineCalDragStart);
      box.addEventListener("dragover", timelineCalDragOver);
      box.addEventListener("dragend", timelineCalDragEnd);
      box.addEventListener("drop", timelineCalDrop);
      box.addEventListener("click", (event) => {
        const span = event.target.closest?.("[data-cal-span]");
        if (span) return timelineCalSetSpan(span.dataset.calSpan);
        const cell = event.target.closest?.(".timeline-cal-stop, .timeline-cal-hourcell");
        if (!cell || event.target.closest("button")) return undefined;
        clearTimeout(timelineCal.pickTimer);
        //: A double click adds on the day, or at the hour (INBOX 904 B72).
        if (event.detail >= 2) return timelineCalAdd(cell.dataset.calDay, cell.dataset.calHour === undefined ? null : Number(cell.dataset.calHour));
        //: A press on a day's own ground opens the day (the owner, 2026-10-11:
        //: "I cant click on or interact with calender dates"), held for a double
        //: click's length so the second press adds rather than landing in the Day view the first one drew.
        //: On the day itself there is no day to open: its ground stays put, and the head's button leaves for the feed.
        if (cell.classList.contains("timeline-cal-stop") && event.detail === 1 && timelineCalSpan() !== "day") {
          timelineCal.pickTimer = setTimeout(() => timelineCalPick(cell.dataset.calDay), TIMELINE_CAL_DOUBLE_MS);
        }
        return undefined;
      });
      //: Crossing 768 or 1024 changes the span drawn.
      for (const query of ["(min-width: 768px)", "(min-width: 1024px)"]) {
        window.matchMedia(query).addEventListener("change", () => {
          if (timelineViewMode() === "calendar") paintTimeline();
        });
      }
    })();
  });

  //: What the blocks over the hours are made with (timeline-cal-blocks.js).
  timelineCal.parts = { item: timelineCalItem, more: timelineCalMore, glyph: timelineCalGlyph, clock: timelineCalClock, cell: timelineCalCell, stop: timelineCalStop, label: timelineCalDayLabel, span: timelineCalSetSpan };
  timelineCal.parts.reschedule = timelineCalReschedule;

  //: Sweeps read the span drawn (scratchpad/ui-sweeps/calendar.js) through the entry point, not a new global.
  paintTimelineCalendar.sweep = { timelineCalSpan };
  //: The period on screen, as its filters leave it (print-lists.js).
  paintTimelineCalendar.paper = (span = timelineCalSpan().replace("weeklist", "week"), range = undefined) => {
    const [first, last] = range || timelineCalRange(span === "agenda" ? "month" : span, timelineCal.focus);
    const days = timelineCalDays(timelineVisibleRows(timelineCal.rows));
    return { span, first, last, days, holidays: timelineCal.holidays, more: timelineCal.more, clock: timelineCalClock };
  };

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  Object.assign(window, { TIMELINE_CAL_LONG, TIMELINE_CAL_SHORT, TIMELINE_CAL_TIME, paintTimelineCalendar, timelineCal, timelineCalAdd, timelineCalDate, timelineCalendarOn, timelineCalendarReminders, timelineCalendarToday });
  window.timelineCalendarPlan = timelineCalendarPlan;
})();
