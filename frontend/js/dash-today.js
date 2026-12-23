// dash-today.js: the dashboard's Today widget (L-general-4727): what is overdue and what today holds, in time order,
// from the lists the Reminders page and Notes, Tasks read (`openReminders`, `/note-tasks`). Each row has its own tick.
(() => {
  const ROWS = 8;

  const time = (at) => at.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit", ...clockOptions() });

  const flat = (tasks) => tasks.flatMap((task) => [task, ...flat(task.children || [])]);

  //: A task with a due time is its reminder's row, so only one with a day in its words is a row of its own.
  function taskRows(projects, today) {
    return projects.filter((project) => !project.someday).flatMap((project) =>
      flat(project.tasks)
        .filter((task) => !task.done && !task.someday && !task.reminder_id && task.due_day && task.due_day <= today)
        .map((task) => ({ task, project, title: task.text, late: task.due_day < today, at: new Date(`${task.due_day}T00:00:00`), hint: "Open this task’s note", open: () => flashEntry(project.entry_id) })));
  }

  //: The day a task was due when it has passed; its project otherwise, since it has no time.
  const taskWhen = (row) => (row.late ? `Due ${row.at.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" })}` : row.project.title);

  function reminderRow(reminder, now) {
    const at = parseServerTime(reminder.due_at);
    const here = at.toDateString() === now.toDateString();
    const whole = reminder.end_at && reminderDueText.whole(at, parseServerTime(reminder.end_at));
    return { reminder, title: reminder.text, at, late: parseServerTime(reminder.end_at || reminder.due_at) < now, meta: here ? (whole ? "All day" : time(at)) : dashDueWords(reminder.due_at, now, reminder.end_at), hint: "Open this reminder", open: () => flashReminder(reminder.id) };
  }

  //: Overdue first, then the day's own order: a thing with no time stands before the first that has one.
  async function rowsOf(now) {
    const today = now.toLocaleDateString("sv");
    const end = new Date(now).setHours(24, 0, 0, 0);
    const [reminders, tasks] = await Promise.all([openReminders(), apiJson("/note-tasks", { silent: true }).catch(() => ({ projects: [] }))]);
    const due = reminders.filter((r) => !r.done && r.due_at && parseServerTime(r.due_at) < end).map((r) => reminderRow(r, now));
    const rows = [...due, ...taskRows(tasks.projects, today)];
    for (const row of rows) if (row.task) row.meta = taskWhen(row);
    return rows.sort((a, b) => Number(b.late) - Number(a.late) || a.at - b.at);
  }

  function draw(ul, row) {
    dashActionRow(ul, { title: row.title, meta: row.meta, hint: row.hint, onOpen: row.open });
    const li = ul.lastElementChild;
    renderInlineMarkdown(li.querySelector(".dash-list-title"), row.title, [], true);
    li.classList.toggle("overdue", row.late);
    renderRemindersWidget.check(li, row.reminder || row.task, row.task && ((box) => ensureModule("tasksView").then(() => loadReminders.tickTask(row.project, row.task, box.checked))));
  }

  renderRemindersWidget.today = async function renderTodayWidget(body) {
    const now = new Date();
    const [rows, born] = await Promise.all([rowsOf(now), lazyScript("/js/birthdays.js").then((ok) => (ok ? birthdays.soon(0) : []))]);
    if (!rows.length && !born.length) {
      dashEmpty(body, "Nothing is due today.", { label: "ph:plus Add a reminder", run: "reminder", tab: "reminders" });
      return;
    }
    const ul = document.createElement("ul");
    ul.className = "dash-list";
    for (const b of born) dashActionRow(ul, { title: birthdays.who(b), meta: birthdays.when(b.day), hint: "Open this contact", onOpen: () => openContact(b.contact_id) });
    for (const row of rows.slice(0, ROWS)) draw(ul, row);
    body.append(ul);
    if (rows.length > ROWS) body.append(smallButton(`${rows.length - ROWS} more`, "Open Reminders", () => switchTab("reminders")));
  };
})();
