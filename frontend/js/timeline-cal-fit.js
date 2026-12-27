// timeline-cal-fit.js: "To fit in", beside the calendar's Day view: what is waiting with no time of its own (a reminder that
// went by, an open task from a note), each put on the day by its + (the next free half hour) or by dragging it onto an hour.
// Loaded by timeline-calendar.js with a day's paint; what it writes is a reminder, as Remind me on a task writes.

(() => {
  const ROWS = 8;
  //: Over a phone's day, until "Show more": the day's own rows are under it.
  const FEW = 3;
  const SLOT = 30;
  //: Nothing is offered later than this by itself; an hour under it takes a drop all the same.
  const LAST = 23 * 60;
  const MARK = "fit:";
  const state = { waiting: [], reminders: [], projects: [], day: "", at: -1, clear: "", all: false, unfold: false, busy: false };

  const today = () => timelineBucketKey(new Date(), "day");
  const minutesOf = (moment) => moment.getHours() * 60 + moment.getMinutes();
  const flat = (tasks) => tasks.flatMap((task) => [task, ...flat(task.children || [])]);
  const dayWords = (at) => clockOptions.day(at, { weekday: "short", day: "numeric", month: "short" });

  //: A repeating reminder stays in its own list: moved, every later one would move with it. An event that went by is over.
  function lateReminders(now) {
    return state.reminders
      .filter((r) => !r.done && r.due_at && !r.end_at && (r.recurring || "none") === "none" && parseServerTime(r.due_at) < now)
      .map((r) => ({
        key: `${MARK}reminder:${r.id}`, reminder: r, text: r.text, late: true,
        from: `Was due ${reminderDueText(r.due_at)}`, open: () => flashReminder(r.id),
      }));
  }

  //: Late, then due by this day, then important, then as Notes, Tasks lists them.
  function openTasks(projects, day) {
    //: The same words in several notes (a review's carried-over line) are one thing to do, and none once a reminder says them.
    const said = new Set(state.reminders.filter((r) => !r.done).map((r) => r.text.trim().toLowerCase()));
    const rows = projects.filter((project) => !project.someday).flatMap((project) =>
      flat(project.tasks)
        .filter((task) => !task.done && !task.someday && !task.reminder_id && !(task.due_day > day))
        .map((task) => ({
          key: `${MARK}task:${project.entry_id}:${task.line}`, task, project, text: task.text, late: Boolean(task.due_day) && task.due_day < today(),
          rank: task.due_day ? 0 : task.priority === "high" ? 1 : 2,
          from: task.due_day ? `Due ${dayWords(new Date(`${task.due_day}T00:00:00`))}` : project.title, open: () => flashEntry(project.entry_id),
        })));
    return rows.sort((a, b) => Number(b.late) - Number(a.late) || a.rank - b.rank).filter((item) => {
      const words = item.text.trim().toLowerCase();
      return !said.has(words) && said.add(words);
    });
  }

  //: Read with the day's own rows, so the column is there when the day is drawn and nothing moves over.
  async function load() {
    const [reminders, tasks] = await Promise.all([
      openReminders().catch(() => []),
      apiJson("/note-tasks", { silent: true }).catch(() => ({ projects: [] })),
    ]);
    state.reminders = reminders || [];
    state.projects = tasks.projects;
  }

  //: A note edited, ticked or made private elsewhere changes no row of the day's own, so the list looks for itself.
  async function renew() {
    const drawn = () => JSON.stringify([state.reminders, state.projects]);
    const before = drawn();
    await load();
    if (drawn() !== before && ["day", "agenda"].includes(paintTimelineCalendar.sweep.timelineCalSpan())) timelineBlocks.refresh();
  }

  const moment = (day, minutes) => {
    const at = timelineCalDate(day);
    at.setHours(0, minutes, 0, 0);
    return at;
  };

  //: What has a time, as moments, so one begun the night before still counts: the open reminders of any day, and what the
  //: calendar has read (meetings, later repeats).
  function taken() {
    const rows = [
      ...state.reminders.filter((r) => !r.done && r.due_at).map((r) => [parseServerTime(r.due_at), r.end_at && parseServerTime(r.end_at)]),
      ...timelineCal.rows.filter((row) => !row.done && timelineCal.parts.clock(row)).map((row) => [row.when, row.end]),
    ];
    return rows.map(([from, end]) => [+from, Math.max(+from + SLOT * 60000, +(end || 0))]);
  }

  function firstFree(day, from, until) {
    const busy = taken();
    for (let at = Math.ceil(from / SLOT) * SLOT; at + SLOT <= until; at += SLOT) {
      const [start, stop] = [+moment(day, at), +moment(day, at + SLOT)];
      if (!busy.some(([begins, ends]) => begins < stop && ends > start)) return at;
    }
    return null;
  }

  //: The next free half hour from now, or from the usual hour on a day to come; past eleven, or full, it is the day after.
  function nextFree(day = state.day) {
    const [hour, minute] = presetDate.time().split(":").map(Number);
    if (day < today()) day = today(); // a day left open past midnight
    for (let i = 0; i < 14; i += 1, day = timelineDayShift(day, 1)) {
      const from = day === today() ? minutesOf(new Date()) + 1 : hour * 60 + minute;
      const free = firstFree(day, from, LAST);
      if (free !== null) return moment(day, free);
    }
    return null;
  }

  function whenWords(at) {
    const day = timelineBucketKey(at, "day");
    const clock = TIMELINE_CAL_TIME.format(at);
    if (day === state.day) return clock;
    return day === timelineDayShift(today(), 1) ? `${clock} tomorrow` : `${clock} on ${dayWords(at)}`;
  }

  //: One at a time: a second press before the answer made a second reminder, or gave two things the same half hour.
  async function put(item, at) {
    if (state.busy) return;
    state.busy = true;
    try {
      await give(item, at);
    } finally {
      state.busy = false;
    }
  }

  async function give(item, at) {
    if (item.reminder) {
      const { id, text, due_at } = item.reminder;
      const when = parseServerTime(due_at);
      return timelineCal.parts.reschedule({ id, title: text, when, whenIso: when.toISOString() }, at);
    }
    const { task, project } = item;
    //: Read again first: its note may have been edited, binned or made private since the list was drawn.
    await load();
    const still = state.projects.find((one) => one.entry_id === project.entry_id);
    if (!still || !flat(still.tasks).some((one) => one.text === task.text && !one.done && !one.reminder_id)) {
      timelineBlocks.refresh();
      return void toast("That task is no longer open in its note.", "info");
    }
    try {
      //: The server's longest reminder; the note it opens has the whole line.
      const body = { text: task.text.slice(0, 500), due_at: at.toISOString(), entry_id: project.entry_id, priority: task.priority, recurring: "none" };
      const made = await apiJson("/reminders", { method: "POST", body: JSON.stringify(body) });
      state.reminders.push(made); // its half hour is taken before the day is read again
      const [path, label] = [`/reminders/${made.id}`, `Put “${task.text}” at ${whenWords(at)}`];
      const act = await pushBinPairUndo(label, path, `${path}/restore`, true, timelineBlocks.refresh);
      timelineBlocks.reveal(made);
      toastAction(`“${task.text}” is at ${whenWords(at)}, with a reminder.`, "Undo", async () => {
        settleUndoFromToast(act);
        await act.undo().catch((error) => toast(error.message, true));
      });
    } catch (error) {
      return void toast(voiceLine("failed", "put that on the day", error.message), true);
    }
    timelineBlocks.refresh();
  }

  //: Dropped on an hour: its first free half, or its start (in this hour, the next minute) when none is left. On the all-day row: the next free time.
  function drop(key, day, hour) {
    const item = state.waiting.find((one) => one.key === key);
    if (!item) return;
    if (hour === null) {
      const free = nextFree(day);
      return free && put(item, free);
    }
    const now = new Date();
    const from = day === today() && hour === now.getHours() ? minutesOf(now) + 1 : hour * 60;
    const at = moment(day, firstFree(day, from, (hour + 1) * 60) ?? from);
    if (at <= now) return toast("That hour has gone by. Drop it on one still ahead.", "info");
    return put(item, at);
  }

  async function tick(item, box) {
    if (item.reminder) return loadReminders.tick(item.reminder, box);
    try {
      await ensureModule("tasksView");
      await loadReminders.tickTask(item.project, item.task, true);
    } catch (error) {
      box.checked = false;
      return void toast(voiceLine("failed", "tick that", error.message), true);
    }
    timelineBlocks.refresh();
  }

  function row(item, at, i) {
    const li = document.createElement("li");
    li.className = "timeline-cal-fitrow";
    const box = document.createElement("input");
    box.type = "checkbox";
    box.className = "dash-check";
    box.title = "Mark done";
    box.setAttribute("aria-label", `Mark done: ${item.text}`);
    box.addEventListener("change", () => {
      state.at = i;
      return tick(item, box);
    });
    const words = document.createElement("button");
    words.type = "button";
    words.className = "ghost small place-link timeline-cal-fitwords";
    words.title = item.reminder ? "Open this reminder" : "Open this task’s note";
    const name = document.createElement("span");
    name.className = "timeline-cal-fitname";
    name.dir = "auto";
    name.textContent = notePreviewText(item.text);
    const from = document.createElement("span");
    from.className = "timeline-cal-fitfrom";
    from.classList.toggle("is-late", item.late);
    from.textContent = notePreviewText(item.from);
    words.append(name, from);
    words.addEventListener("click", item.open);
    li.append(box, words);
    if (at) {
      const said = `Put “${item.text}” at ${whenWords(at)}`;
      const add = smallButton("ph:plus", said, () => {
        state.at = i;
        return put(item, nextFree()); // read again: the clock has moved on since this was drawn
      });
      add.classList.add("timeline-cal-fitadd");
      add.setAttribute("aria-label", said);
      li.append(add);
    }
    //: Dragged by any part of it but its buttons' own press; the calendar's own drag reads the key.
    li.draggable = true;
    li.dataset.calKey = item.key;
    return li;
  }

  //: The column, or null when nothing waits: the day keeps the whole width then.
  function column(day, rows = ROWS) {
    state.day = day;
    state.waiting = day < today() ? [] : [...lateReminders(new Date()), ...openTasks(state.projects, day)];
    //: The last one placed or ticked: the list says it is empty, where the focus was, and nothing beside it moves.
    if (state.waiting.length) state.clear = "";
    else if (state.at >= 0) state.clear = day;
    if (!state.waiting.length && state.clear !== day) return null;
    const box = document.createElement("section");
    box.className = "timeline-cal-fit";
    const title = document.createElement("h3");
    title.className = "timeline-cal-fittitle";
    title.id = "timeline-cal-fittitle";
    title.textContent = "To fit in";
    const count = document.createElement("span");
    count.className = "muted";
    count.textContent = String(state.waiting.length || "");
    title.append(" ", count);
    box.setAttribute("aria-labelledby", title.id);
    const at = state.waiting.length ? nextFree(day) : null;
    const how = document.createElement("p");
    how.className = "timeline-cal-fithow";
    how.textContent = at ? `Press + for ${whenWords(at)}, the next free time, or drag one onto an hour.` : "Drag one onto an hour.";
    if (!state.waiting.length) {
      how.textContent = "Nothing left to fit in.";
      how.tabIndex = -1;
      box.append(title, how);
      return box;
    }
    const list = document.createElement("ul");
    list.className = "dash-list timeline-cal-fitlist"; // the Today widget's rows and their drawn tick
    list.append(...state.waiting.slice(0, rows).map((item, i) => row(item, at, i)));
    box.append(title, how, list);
    const rest = state.waiting.length - ROWS;
    if (rows < ROWS && state.waiting.length > rows) {
      box.append(smallButton(`Show ${state.waiting.length - rows} more`, "Show the rest of the list", () => {
        state.all = true;
        state.at = rows;
        timelineBlocks.refresh();
      }));
    } else if (rest > 0) {
      box.append(smallButton(`${rest} more in Tasks`, "Open Notes, Tasks", () => {
        switchTab("notes");
        showNotesSection("tasks");
      }));
    }
    return box;
  }

  //: A phone has no hours to drop on: the same list, in a fold over the day's rows, its first few until the rest is asked for.
  function fold(day) {
    const box = column(day, state.all ? ROWS : FEW);
    if (!box) return null;
    const at = state.waiting.length ? nextFree(day) : null;
    if (at) box.querySelector(".timeline-cal-fithow").textContent = `Press + for ${whenWords(at)}, the next free time.`;
    for (const li of box.querySelectorAll("li")) li.draggable = false;
    const details = document.createElement("details");
    details.className = "timeline-cal-fitfold";
    const summary = document.createElement("summary");
    const title = box.querySelector(".timeline-cal-fittitle");
    summary.className = "fold-summary";
    summary.append(...title.childNodes);
    title.remove();
    box.removeAttribute("aria-labelledby");
    //: Closed until it is asked for ("Plan today" opens it): open, it put the picked day's own rows under the fold.
    details.open = state.unfold;
    details.addEventListener("toggle", () => { state.unfold = details.open; });
    details.append(summary, box);
    return details;
  }

  //: After a press the row is gone: the focus goes to the one that took its place, through every redraw (a write is
  //: followed by the reminders' own read) until the reader goes somewhere else.
  function refocus(box) {
    if (state.at < 0 || (document.activeElement && document.activeElement !== document.body)) return;
    const adds = box.querySelectorAll(".timeline-cal-fitadd");
    const next = adds[Math.min(state.at, adds.length - 1)] || box.querySelector(".timeline-cal-fithow");
    next?.focus({ preventScroll: true });
  }

  document.addEventListener("focusin", ({ target }) => {
    if (!target.closest(".timeline-cal-fit")) state.at = -1;
  });
  document.addEventListener("pointerdown", () => { state.at = -1; }, { capture: true, passive: true });

  appState.subscribe("notes", () => {
    if (document.querySelector(".timeline-cal-fit")?.offsetParent) renew(); // out of sight: read when it is shown again
  });

  window.timelineFit = { load, renew, column, fold, drop, refocus, unfold: () => { state.unfold = true; } };
})();
