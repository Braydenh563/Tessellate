// timeline-cal-blocks.js: the calendar's day and week as blocks, and the card a press on one opens
// (L-general-4711, 4713, 4714, 4716, 4717). Loaded by timeline-calendar.js with its first paint.
//
// An hour row used to hold two one-line chips, and a three-hour meeting was the same chip again in each hour under it.
// A day's timed rows are now one layer over its hours: one block a row, as tall as it is long, side by side where two
// overlap. The hour cells under it stay what a double click adds on and a drag drops on.
//
// One name, `timelineBlocks`; what it needs of the calendar comes on `timelineCal.parts`.

(() => {
  //: Side by side at most, in a week's narrow column (three left a title 6 to 27px) and in the day's wide one; the last lane says "+n more".
  const LANES = { week: 2, day: 8 };
  const HOUR = clockOptions.formatter({ hour: "numeric" });
  const QUARTER = 15;
  const MINUTE = 60000;
  //: A row with no end, or a short one, still takes the room its one line needs.
  const LEAST = 25;
  let seen = remindersDone.token; // the last `loadReminders` this view has drawn
  const minutesOf = (moment) => moment.getHours() * 60 + moment.getMinutes();

  //: A day's timed rows as `{ row, from, to, lane, lanes }`, minutes since its midnight. Rows that overlap, one with the
  //: next, are a group and share its width.
  function lay(rows, tails = []) {
    const at = [
      ...tails.map((row) => ({ row, from: 0, to: Math.max(LEAST, minutesOf(row.end)) })),
      ...rows.map((row) => {
        const from = minutesOf(row.when);
        const long = row.event && row.end ? (row.end - row.when) / MINUTE : 0;
        return { row, from, to: Math.min(1440, from + Math.max(LEAST, long)) };
      }),
    ].sort((a, b) => a.from - b.from || b.to - a.to);
    let group = [];
    let until = -1;
    const close = () => { for (const one of group) one.lanes = Math.max(...group.map((other) => other.lane)) + 1; };
    for (const one of at) {
      if (one.from >= until) {
        close();
        group = [];
      }
      const taken = new Set(group.filter((other) => other.to > one.from).map((other) => other.lane));
      one.lane = 0;
      while (taken.has(one.lane)) one.lane += 1;
      group.push(one);
      until = Math.max(until, one.to);
    }
    close();
    return at;
  }

  function place(el, { from, to, lane, lanes }) {
    el.style.setProperty("--at", (from / 60).toFixed(3));
    el.style.setProperty("--long", ((to - from) / 60).toFixed(3));
    el.style.setProperty("--lane", String(lane));
    el.style.setProperty("--lanes", String(lanes));
  }

  function block(one, stop) {
    const { row } = one;
    const item = timelineCal.parts.item(row, stop);
    item.classList.add("timeline-cal-block");
    item.classList.toggle("is-short", one.to - one.from < 45);
    item.classList.toggle("is-beside", one.lanes > 1);
    const name = document.createElement("span");
    name.className = "timeline-cal-blockname";
    setLabel(name, `${timelineCal.parts.glyph(row)} ${row.title}`);
    const when = document.createElement("span");
    when.className = "timeline-cal-blockwhen";
    when.textContent = timelineCal.parts.clock(row);
    item.replaceChildren(name, when);
    //: The foot of an event is its end: dragged, it is longer or shorter (Alt+Shift and an arrow does the same).
    if (row.event && row.end && !row.repeat && !row.also && one.to < 1440) {
      const foot = document.createElement("span");
      foot.className = "timeline-cal-foot";
      foot.title = "Drag to change when it ends";
      foot.addEventListener("pointerdown", (event) => stretch(event, item, one));
      item.append(foot);
    }
    place(item, one);
    return item;
  }

  //: One day's layer, over its column of hours.
  function layer(key, day, stop, span, column) {
    const box = document.createElement("div");
    box.className = "timeline-cal-layer";
    box.dataset.calLayer = key;
    box.style.setProperty("--column", String(column));
    const most = LANES[span] || LANES.week;
    const hidden = new Map();
    for (const one of lay((day?.items || []).filter((row) => !row.allDay), day?.tails)) {
      //: Too many at once for the column: the last lane counts the rest, at the first one's hour.
      if (one.lanes > most) {
        one.lanes = most;
        if (one.lane >= most - 1) {
          const hour = Math.floor(one.from / 60);
          hidden.set(hour, [...(hidden.get(hour) || []), one]);
          continue;
        }
      }
      box.append(block(one, stop));
    }
    if (key === timelineBucketKey(new Date(), "day")) box.prepend(nowLine(key)); // under the blocks: across one it read as struck out
    for (const rest of hidden.values()) {
      const more = timelineCal.parts.more(key, rest.length, stop);
      more.classList.add("timeline-cal-block", "is-short");
      place(more, { from: rest[0].from, to: rest[0].from + LEAST, lane: most - 1, lanes: most });
      box.append(more);
    }
    return box;
  }

  // --- Now ---------------------------------------------------------------------

  //: Where the day has got to: a line over today's hours, moved on at each minute while it is on the page. For the eye
  //: only; the clock is in the bar and today's heading is marked.
  function nowLine(key) {
    const line = document.createElement("div");
    line.className = "timeline-cal-now";
    line.setAttribute("aria-hidden", "true");
    const move = () => line.style.setProperty("--at", (minutesOf(new Date()) / 60).toFixed(3));
    const next = () => setTimeout(() => {
      if (!line.isConnected) return;
      if (timelineBucketKey(new Date(), "day") !== key) return line.remove(); // past midnight it is another day's
      move();
      next();
    }, MINUTE - (Date.now() % MINUTE) + 50);
    move();
    next();
    return line;
  }

  //: Hours open where the day is: on the working day's first hour or an earlier thing in it, and down to now, half way up the
  //: pane, once that is past. They opened at eight all day long, so an evening's two reminders stood under the fold.
  function openAt(pane, first) {
    const blocks = [...pane.querySelectorAll(".timeline-cal-block")].map((el) => Number(el.style.getPropertyValue("--at")));
    const row = pane.querySelector('[data-cal-hour="1"]').offsetTop - pane.querySelector('[data-cal-hour="0"]').offsetTop;
    const now = pane.querySelector(".timeline-cal-now");
    const start = Math.floor(Math.min(first, ...blocks)) * row;
    pane.scrollTop = Math.max(start, now ? Number(now.style.getPropertyValue("--at")) * row - pane.clientHeight / 2 : 0);
  }

  // --- The hours, and the phone's list ------------------------------------------

  //: The week and the day: a head per day and an all-day row that stay put,
  //: then 24 hour rows in their own pane under them, as a calendar's are.
  function weekGrid(first, last, days, span) {
    const wrap = document.createElement("div");
    wrap.className = `timeline-cal-weekwrap is-${span}`;
    wrap.setAttribute("role", "group");
    wrap.setAttribute("aria-label", span === "day" ? TIMELINE_CAL_LONG.format(timelineCalDate(first)) : `Week of ${TIMELINE_CAL_LONG.format(timelineCalDate(first))}`);
    const keys = [];
    for (let key = first; key <= last; key = timelineDayShift(key, 1)) keys.push(key);
    const focus = timelineCal.parts.stop(first, last);
    const top = document.createElement("div");
    top.className = "timeline-cal-week timeline-cal-weektop";
    //: A day's date is the heading over the pane, so only a week names its columns.
    if (span !== "day") {
      const corner = document.createElement("span");
      corner.className = "timeline-cal-corner";
      top.append(corner, ...keys.map((key) => weekHead(key, days.get(key))));
    }
    const allDay = document.createElement("span");
    allDay.className = "timeline-cal-hourlabel timeline-cal-allday";
    allDay.textContent = "All day";
    top.appendChild(allDay);
    for (const key of keys) top.appendChild(timelineCal.parts.cell(key, days.get(key), key === focus, "allday"));
    const hours = document.createElement("div");
    hours.className = "timeline-cal-week timeline-cal-hours";
    for (let hour = 0; hour < 24; hour += 1) {
      const label = document.createElement("span");
      label.className = "timeline-cal-hourlabel";
      label.dataset.calHour = String(hour);
      label.textContent = HOUR.format(new Date(2024, 0, 1, hour));
      hours.appendChild(label);
      for (const key of keys) hours.appendChild(timelineCal.parts.cell(key, days.get(key), key === focus, hour));
    }
    keys.forEach((key, i) => hours.appendChild(layer(key, days.get(key), key === focus, span, i + 2)));
    const fit = span === "day" ? window.timelineFit?.column(first) : null;
    wrap.classList.toggle("has-fit", Boolean(fit));
    wrap.append(top, hours, ...[fit].filter(Boolean));
    return wrap;
  }

  //: A week's day head opens that day.
  function weekHead(key, day) {
    const date = timelineCalDate(key);
    const label = `${date.toLocaleDateString(undefined, { weekday: "short" })} ${date.getDate()}`;
    const head = smallButton(label, `${timelineCal.parts.label(key, day)}: show this day`, () => {
      timelineCal.focus = key;
      timelineCal.stepped = false;
      timelineCal.parts.span("day");
    });
    head.classList.add("timeline-cal-dayhead");
    head.classList.toggle("is-today", key === timelineBucketKey(new Date(), "day"));
    head.tabIndex = -1;
    return head;
  }

  //: **A phone's calendar** (TIMELINE_PLAN decision 34): the month with a dot under each day that holds something, then the
  //: day picked in it and what follows, in the order they come and an event on each of its days. The page stays where it
  //: stood while the month does.
  function agenda(box, all, days, same) {
    const picked = timelineCal.focus;
    const on = (row) => timelineBucketKey(row.when, "day");
    //: With the rows a later day shows of a note that starts elsewhere: an event running on, a written range, a day named.
    const also = [...days.values()].flatMap((day) => day.rows.filter((row) => row.also));
    const rows = [...all, ...also].sort((a, b) => a.when - b.when);
    const counts = new Map();
    for (const row of rows) counts.set(on(row), (counts.get(on(row)) || 0) + 1);
    box.append(phoneMonth(picked, counts), ...[window.timelineHolidays?.list(picked), window.timelineFit?.fold(picked)].filter(Boolean));
    const ahead = rows.filter((row) => on(row) >= picked);
    paintTimelineFeed(ahead, picked);
    //: With nothing from here on, the empty day says where the month's count is (L-timeline-13105).
    const earlier = ahead.length ? 0 : rows.filter((row) => on(row).slice(0, 7) === picked.slice(0, 7)).length;
    const line = earlier && $("timeline-feed").querySelector(".timeline-bucket-empty");
    if (line) line.textContent += ` ${nounCount(earlier, "item")} earlier this month.`;
    const pane = $("timeline-scroll");
    if (timelineCal.keep !== undefined) pane.scrollTop = timelineCal.keep;
    else if (!same) pane.scrollTop = 0;
  }

  //: **A phone's week** (L-timeline-11156): its seven days one under another, the empty ones a heading alone.
  function weekList(box, all, days, first, same) {
    const last = timelineDayShift(first, 6);
    const also = [...days.values()].flatMap((day) => day.rows.filter((row) => row.also));
    const rows = [...all, ...also].filter((row) => {
      const key = timelineBucketKey(row.when, "day");
      return key >= first && key <= last;
    });
    box.append(...[window.timelineHolidays?.list(first, last)].filter(Boolean));
    paintTimelineFeed(rows.sort((a, b) => a.when - b.when), first, Array.from({ length: 7 }, (_, n) => timelineDayShift(first, n)));
    const pane = $("timeline-scroll");
    if (timelineCal.keep !== undefined) pane.scrollTop = timelineCal.keep;
    else if (!same) {
      pane.scrollTop = 0;
      //: Opened on the day it was asked for (today, most often: 2,600px down on a Sunday); stepped to, on its Monday.
      timelineCal.toDay = !timelineCal.stepped && timelineCal.focus !== first;
    }
  }

  //: The app's one month grid (date-field.js), its days 44px for a finger; the head above it holds the steps and the name.
  function phoneMonth(picked, counts) {
    const go = (key) => {
      timelineCal.focus = key;
      timelineCal.stepped = false;
      $("timeline-calendar").dataset.refocus = "1";
      paintTimelineCalendar();
    };
    const [, grid] = dateFieldWire.month(`${picked.slice(0, 7)}-01`, {
      picked,
      onDay: go,
      mark: (day, key) => {
        day.classList.add("timeline-cal-stop");
        day.dataset.calDay = key;
        const n = counts.get(key);
        day.classList.toggle("is-written", Boolean(n));
        //: One dot, two from two items, three from five: a full day reads apart from a day with one thing on it.
        if (n > 1) day.dataset.dots = n < 5 ? "2" : "3";
        day.setAttribute("aria-label", timelineCal.parts.label(key) + (n ? `, ${nounCount(n, "item")}` : ""));
      },
    });
    grid.classList.add("timeline-cal-phone");
    grid.addEventListener("keydown", (event) => {
      //: The arrows walk the month; the calendar's own keys (T, N) still reach it.
      dateFieldWire.keydown(event, grid, null, false, (month, key) => go(key));
      if (event.defaultPrevented) event.stopPropagation();
    });
    return grid;
  }

  // --- How long it is ----------------------------------------------------------

  async function setEnd(row, end) {
    if (end.getTime() === row.end.getTime()) return;
    const put = (at) => async () => {
      await apiJson(`/reminders/${row.id}`, { method: "PUT", body: JSON.stringify({ end_at: at.toISOString(), restore: true }) });
      refresh();
    };
    try {
      await put(end)();
    } catch (error) {
      toast(error.message, true);
      return refresh();
    }
    const said = `“${row.title}” now ends at ${TIMELINE_CAL_TIME.format(end)}`;
    pushUndo(said, put(row.end), put(end));
    toast(`${said}.`);
  }

  //: Whole quarters of an hour, never shorter than one and never past the day's midnight.
  function endAt(row, minutes) {
    const from = minutesOf(row.when);
    const to = Math.min(1439, Math.max(from + QUARTER, Math.round(minutes / QUARTER) * QUARTER));
    const end = new Date(row.when);
    end.setHours(0, to, 0, 0);
    return end;
  }

  function stretch(event, item, one) {
    if (event.button) return;
    event.preventDefault();
    event.stopPropagation();
    const { row } = one;
    const foot = event.currentTarget;
    const hour = item.offsetHeight / Math.max(0.25, (one.to - one.from) / 60);
    const first = event.clientY;
    let end = row.end;
    //: The block is draggable: the browser would lift it instead.
    item.draggable = false;
    foot.setPointerCapture(event.pointerId);
    const move = (at) => {
      end = endAt(row, minutesOf(row.end) + ((at.clientY - first) / hour) * 60);
      item.style.setProperty("--long", ((end - row.when) / 3600000).toFixed(3));
      item.querySelector(".timeline-cal-blockwhen").textContent = timelineCal.parts.clock({ ...row, end });
    };
    const done = (at) => {
      foot.removeEventListener("pointermove", move);
      foot.removeEventListener("pointerup", done);
      foot.removeEventListener("pointercancel", done);
      item.draggable = true;
      //: The press that ends a stretch is not a press on the block.
      item.addEventListener("click", (click) => click.stopImmediatePropagation(), { capture: true, once: true });
      if (at.type === "pointerup") setEnd(row, end);
      else refresh();
    };
    foot.addEventListener("pointermove", move);
    foot.addEventListener("pointerup", done);
    foot.addEventListener("pointercancel", done);
  }

  //: The foot's keyboard twin (WCAG 2.2, 2.5.7): Alt+Shift and up or down, a quarter of an hour at a time.
  function keyLength(row, step) {
    if (!row.event || !row.end || row.repeat || row.allDay || timelineBucketKey(row.end, "day") !== timelineBucketKey(row.when, "day")) {
      return toast("Only an event with an end on the same day can be made longer or shorter here. Edit has the others.", "info");
    }
    return setEnd(row, endAt(row, minutesOf(row.end) + step * QUARTER));
  }

  // --- The card ------------------------------------------------------------------

  //: **A press on a reminder or an event says what it is, here** (L-general-4713): it used to leave the calendar for the
  //: Reminders list. The popover every other "what is this" uses; its acts are the list's own, so each has the list's Undo.
  async function card(row, opener) {
    if (opener.dataset.card) return; // a second press while the first one reads
    opener.dataset.card = "1";
    const [reminder] = await Promise.all([apiJson(`/reminders/${row.id}`).catch((error) => void toast(error.message, true)), ensureModule("statusPanels")]);
    if (!reminder) delete opener.dataset.card;
    if (!reminder || !opener.isConnected) return;
    const panel = document.createElement("div");
    panel.className = "help-popover timeline-cal-card hidden";
    panel.setAttribute("role", "dialog");
    panel.setAttribute("aria-label", reminder.text);
    const line = (words) => words && Object.assign(document.createElement("p"), { textContent: words });
    const early = Number(reminder.alert_minutes) > 0 ? reminder.alert_words || `${nounCount(reminder.alert_minutes, "minute")} before` : "";
    const facts = [
      row.event ? reminderDueText.span(row.from || row.when, row.end) : reminderDueText(row.when),
      row.repeat ? "A later repeat. What you change here is its next one and every one after." : "",
      reminder.recurring !== "none" && `Repeats ${reminder.repeat_words || reminder.recurring}`,
      early && `Alert ${early}`,
      reminder.location && `At ${reminder.location}`,
      reminder.description,
    ].map(line).filter(Boolean);
    const act = (label, title, run) => smallButton(label, title, () => {
      closeHelpPopovers();
      return run();
    });
    const acts = document.createElement("div");
    acts.className = "row timeline-row-actions";
    const late = () => lazyScript("/js/reminder-edit.js");
    acts.append(
      act("ph:pencil-simple Edit", "Change its words, times and place", () => edit(reminder, opener)),
      act(reminder.done ? "ph:arrow-counter-clockwise Reopen" : "ph:check Done", reminder.done ? "Mark it not done" : "Mark it done", async () => {
        await late();
        await loadReminders.tick(reminder, Object.assign(document.createElement("input"), { type: "checkbox", checked: !reminder.done }));
      }),
      act("ph:trash Move to bin", "Move it to the bin", async () => {
        await late();
        await loadReminders.binOne(reminder);
      }),
      act("ph:alarm Open in Reminders", "Show it in the Reminders list", () => flashReminder(row.id)),
    );
    panel.append(popoverHead(reminder.text, [], panel), ...facts, ...(row.people.length ? [timelineEvent.people(row.people)] : []), acts);
    timelineEvent.meet(row, acts);
    opener.after(panel);
    panel._afterOpen = () => acts.firstElementChild.focus({ preventScroll: true });
    //: Wired as the block's own popover, so this press and every later one opens and shuts it.
    wireHelpPopover(opener, panel);
    opener.click();
  }

  //: The Reminders list's own form, in a sheet over the calendar.
  async function edit(reminder, opener) {
    await lazyScript("/js/reminder-edit.js");
    const what = reminder.kind === "event" ? "event" : "reminder";
    $("timeline-calendar").dataset.refocusKey = opener.dataset.calKey || "";
    openSheet({
      label: `Edit the ${what}`,
      name: "timeline-cal-edit",
      returnFocus: opener,
      build(body, close) {
        body.append(reminderEditForm(reminder, close));
      },
    });
  }

  // --- Drawn again -----------------------------------------------------------------

  function refresh() {
    timelineCal.url = "";
    timelineCal.keep = $("timeline-scroll").scrollTop;
    if (timelineViewMode() === "calendar") paintTimeline();
    else renderTimeline().then(() => shown($("timeline-calendar")));
    loadReminders();
    seen = remindersDone.token; // drawn above already
  }

  //: What was just added is scrolled to once it is drawn, and only if it is not in sight already (L-general-4717).
  function reveal(made) {
    if (!made?.id) return;
    timelineCal.reveal = `reminder:${made.id}`;
    //: Put on a day the calendar is not showing: it turns there.
    const day = made.due_at && timelineBucketKey(parseServerTime(made.due_at), "day");
    const span = paintTimelineCalendar.sweep.timelineCalSpan();
    const { first, last } = paintTimelineCalendar.paper(span.replace("agenda", "month").replace("weeklist", "week"));
    if (day && (day < (span === "agenda" ? timelineCal.focus : first) || day > last)) Object.assign(timelineCal, { focus: day, stepped: false });
  }

  function shown(box) {
    const key = timelineCal.reveal;
    timelineCal.reveal = null;
    const found = key && (box.querySelector(`[data-cal-key="${key}"]`) || $("timeline-feed").querySelector(`[data-key="${key}"]`));
    if (!found) return;
    //: To the middle: at the nearest edge it stood under the day's own heading, which stays at the top.
    const [pane, at] = [$("timeline-scroll").getBoundingClientRect(), found.getBoundingClientRect()];
    if (at.top < pane.top + at.height || at.bottom > pane.bottom) found.scrollIntoView({ block: "center" });
  }

  //: The period's name opens the app's date picker: a month grid, and words ("march 2027", "next friday") (L-general-4716).
  async function jump(button) {
    if (!(await ensureModule("dateField"))) return;
    const input = Object.assign(document.createElement("input"), { type: "date", value: timelineCal.focus, hidden: true, required: true });
    input.dataset.dateField = "1"; // the value only: the title is its button, so it is not dressed as a field
    const panel = document.createElement("div");
    panel.className = "timeline-monthpop hidden";
    panel.setAttribute("role", "dialog");
    panel.setAttribute("aria-label", "Go to a day");
    button.after(input, panel);
    dateFieldWire(input, button, panel, "Go to a day", false);
    input.addEventListener("change", () => {
      if (!input.value) return;
      timelineCal.focus = input.value;
      timelineCal.stepped = false;
      $("timeline-calendar").dataset.refocus = "1";
      paintTimelineCalendar();
    });
    button.click();
  }

  //: A reminder ticked, moved, binned or undone from anywhere (the card, the undo bar, the chat) is drawn here too. Every
  //: such write ends in `loadReminders`, which counts itself; the minute's own reads do not.
  appState.subscribe("reminders", () => {
    if (remindersDone.token === seen) return;
    seen = remindersDone.token;
    timelineCal.url = "";
    if (timelineViewMode() === "calendar" && $("timeline-calendar").offsetParent) paintTimelineCalendar();
  });

  Object.assign(window, { timelineBlocks: { lay, openAt, weekGrid, weekList, agenda, card, keyLength, refresh, reveal, shown, jump } });
})();
