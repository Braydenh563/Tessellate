// print-lists.js: the calendar, the tasks and the reminders on paper (L-general-4749). Each is drawn here as headings, lists or a
// month's grid, with nothing in it to press, and handed to the documents' print dialog, which shows the pages before any are printed.
// Lazy (lazy-entries.js `LAZY_MODULES.printLists`), loaded on the first press of a Print. What is drawn is what the view shows: its
// period or list, with its search and filters. Styles: print-lazy.css, "a month's grid".

(() => {
  //: What a list has none of.
  const WITHOUT = ["comments", "suggestions", "tasks", "links"];
  //: The written notes a month's square names before it says how many more there are: what is at a time is always all there.
  const SQUARE_NOTES = 4;

  const el = (tag, className = "", text = "") => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  };

  const pageOf = (title, ...parts) => {
    const page = el("div");
    page.append(el("h1", "doc-preview-title", title), ...parts);
    return page;
  };

  //: `start` is how this paper is best turned, for this one print and not kept for the next document (print-dialog.js).
  async function toPaper(heading, title, page, start) {
    if (!(await ensureModule("printer"))) return toast("The print dialog could not be loaded.", true, { action: ["Try again", () => toPaper(heading, title, page, start)] });
    return printDialog({ heading, without: WITHOUT, start, live: async () => page, facts: () => ({ title }) });
  }

  // --- the calendar -----------------------------------------------------------------------------------------------------------

  const spanWords = (first, last, options) => new Intl.DateTimeFormat(undefined, options).formatRange(timelineCalDate(first), timelineCalDate(last));
  const LONG = { weekday: "long", day: "numeric", month: "long", year: "numeric" };

  function* daysBetween(first, last) {
    for (let key = first; key <= last; key = timelineDayShift(key, 1)) yield key;
  }

  const rowWords = (period, row) => [period.clock(row), row.title].filter(Boolean).join(" ");

  function rowLine(period, row, tag) {
    return el(tag, row.done === true ? "print-done" : "", rowWords(period, row));
  }

  function square(period, key) {
    const cell = el("td");
    if (key < period.first || key > period.last) return cell;
    const day = period.days.get(key);
    cell.append(el("strong", "", String(Number(key.slice(8)))));
    if (period.holidays[key]) cell.append(el("div", "print-cal-quiet", period.holidays[key]));
    for (const row of day?.items || []) cell.append(rowLine(period, row, "div"));
    const notes = day?.dots || [];
    for (const row of notes.slice(0, SQUARE_NOTES)) cell.append(el("div", "print-cal-quiet", row.title));
    if (notes.length > SQUARE_NOTES) cell.append(el("div", "print-cal-quiet", `${notes.length - SQUARE_NOTES} more`));
    return cell;
  }

  function monthGrid(period) {
    const table = el("table", "print-cal");
    const head = el("thead");
    const names = el("tr");
    //: 2024-01-01 was a Monday: weekday names in the reader's language, the week starting as the calendar's does.
    for (let i = 0; i < 7; i += 1) names.append(el("th", "", new Date(2024, 0, 1 + i).toLocaleDateString(undefined, { weekday: "short" })));
    head.append(names);
    const body = el("tbody");
    let key = timelineDayShift(period.first, -((timelineCalDate(period.first).getDay() + 6) % 7));
    let weeks = 0;
    for (; key <= period.last; weeks += 1) {
      const week = el("tr");
      for (let i = 0; i < 7; i += 1, key = timelineDayShift(key, 1)) week.append(square(period, key));
      body.append(week);
    }
    table.dataset.weeks = weeks;
    table.append(head, body);
    return table;
  }

  //: A week or a day is a list, with every day in it; a year is the days that hold something.
  function dayList(period) {
    const parts = [];
    const name = new Intl.DateTimeFormat(undefined, LONG);
    for (const key of daysBetween(period.first, period.last)) {
      const day = period.days.get(key);
      const rows = [...(day?.page ? [day.page] : []), ...(day?.items || []), ...(day?.dots || [])];
      const holiday = period.holidays[key];
      if (period.span === "year" && !rows.length) continue;
      if (period.first !== period.last) parts.push(el("h2", "", name.format(timelineCalDate(key))));
      if (holiday) parts.push(el("p", "", holiday));
      if (rows.length) {
        const list = el("ul");
        for (const row of rows) list.append(rowLine(period, row, "li"));
        parts.push(list);
      } else if (!holiday) parts.push(el("p", "", "Nothing on this day."));
    }
    return parts;
  }

  async function printCalendar() {
    const period = paintTimelineCalendar.paper();
    const { span, first, last } = period;
    //: A phone draws its month as dots over a list ("agenda") for want of room, and paper has the room.
    const month = span === "month" || span === "agenda";
    const title = month ? new Intl.DateTimeFormat(undefined, { month: "long", year: "numeric" }).format(timelineCalDate(first)) : spanWords(first, last, first === last ? LONG : { day: "numeric", month: "long", year: "numeric" });
    const page = pageOf(title, ...(month ? [monthGrid(period)] : dayList(period)));
    if (period.more) page.append(el("p", "", "This period has too many notes to show them all, so some are missing."));
    return toPaper("Print the calendar", title, page, month ? { orientation: "landscape" } : undefined);
  }

  // --- the lists ---------------------------------------------------------------------------------------------------------------

  //: One line with its box, as a checklist in a document has it, so the paper draws both alike (print-pages.js `taskBoxes`).
  function boxLine(text, done, facts, children = []) {
    const item = el("li");
    const box = el("input");
    box.type = "checkbox";
    box.checked = done;
    item.append(box, facts.length ? `${text} (${facts.join(", ")})` : text);
    if (children.length) item.append(boxList(children));
    return item;
  }

  function boxList(tasks) {
    const list = el("ul");
    for (const task of tasks) list.append(boxLine(task.text, task.done, task.facts, task.children));
    return list;
  }

  //: `projects` is what the Tasks list shows, as `{ title, tasks: [{ text, done, facts, children }] }` (tasks-view.js).
  async function printTasks(title, projects) {
    if (!projects.length) return toast("There are no tasks here to print.");
    return toPaper("Print tasks", title, pageOf(title, ...projects.flatMap((project) => [el("h2", "", project.title), boxList(project.tasks)])));
  }

  async function printReminders() {
    const typed = ($("reminder-search")?.value || "").trim();
    let q;
    let rows;
    try {
      q = await loadReminders.spelled(typed, openReminders());
      const open = reminderFilter === "done" ? [] : await openReminders();
      const done = reminderFilter === "open" ? [] : await apiJson(`/reminders?only_done=true&limit=1000${q ? `&q=${encodeURIComponent(q)}` : ""}`);
      rows = [...open.filter((one) => !q || loadReminders.matches(one, q)), ...done];
    } catch {
      return toast("The reminders could not be read.", true, { action: ["Try again", printReminders] });
    }
    if (!rows.length) return toast("There are no reminders here to print.");
    const parts = [];
    for (const [name, list] of Object.entries(loadReminders.group(rows))) {
      if (!list.length) continue;
      parts.push(el("h2", "", name), boxList(list.map((one) => ({
        text: one.text,
        done: Boolean(one.done),
        facts: [reminderDueText(parseServerTime(one.due_at)), one.recurring && one.recurring !== "none" ? one.repeat_words || one.recurring : "", one.location].filter(Boolean),
      }))));
    }
    return toPaper("Print reminders", "Reminders", pageOf("Reminders", ...parts));
  }

  const PAPERS = { calendar: printCalendar, tasks: printTasks, reminders: printReminders };
  /** `printList("calendar")`, `printList("tasks", title, projects)` or `printList("reminders")`. */
  const printList = (kind, ...what) => PAPERS[kind](...what);
  Object.assign(window, { printList });
})();
