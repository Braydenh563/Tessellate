// tasks-view.js: Notes, Tasks (L-general-992), every checklist line of the
// notes as one list over `/note-tasks`: a card per project (the note that holds
// the boxes), sub-tasks under their task, Someday for what is parked, and a
// task's due time from the reminder that says its words.
//
// Lazy (app.js `LAZY_MODULES.tasksView`, with goals-lazy.css for the card and
// the nesting), like the Goals view: nothing here runs
// until the Tasks sub-tab is shown, which fires `tasks:show` after
// `ensureModule("tasksView")`. The note's text is the record, so every write
// here is an edit of the note (a revision, in its History).

(() => {
  const tasksView = { show: "open", ready: false, seq: 0, folded: new Set(), kept: new Set(), projects: [], compose: false, added: null };

  const EMPTY = {
    open: ["ph-check-square", "No open tasks", "A task is a line written as “- [ ] something” in a note. Add one here, or write one in any note. Shopping and packing lists are under Goals and lists."],
    today: ["ph-calendar-check", "Nothing due today", "A task is due on the day of its reminder, or the day its words name."],
    week: ["ph-calendar-check", "Nothing due in the next 7 days", "A task is due on the day of its reminder, or the day its words name."],
    overdue: ["ph-calendar-check", "Nothing overdue", "A task whose day has gone by is listed here."],
    someday: ["ph-hourglass", "Nothing parked for someday", "Park a task from its menu to keep it out of the open list until you want it."],
    done: ["ph-flag-checkered", "Nothing ticked yet", "A task you tick is kept here, in its note."],
  };

  //: One line of the note written, with its Undo: the note's text before and after are the two bodies.
  async function send(project, path, body, label, undoable = false) {
    const saved = await apiJson(`/note-tasks/${project.entry_id}${path}`, { method: "POST", body: JSON.stringify(body) });
    //: The reminders the write took with it (a tick completes one, a rename renames it, a move moves it) go back with the
    //: note, and after it, so the server finds the task already as it was.
    const settle = async (key) => {
      for (const r of saved.reminders || []) await apiJson(`/reminders/${r.id}`, { method: "PUT", body: JSON.stringify({ ...r[key], restore: true }) });
      await loadTasks();
      if (key === "before") listRefocus($("tasks-list")?.querySelector(`[data-project="${project.entry_id}"] [data-line="${body.line}"] ${path === "/tick" ? ".task-check input" : ".task-title"}`));
    };
    const notes = [{ entry_id: project.entry_id, before: saved.before, content: saved.content }, ...(saved.to ? [saved.to] : [])];
    //: The Notes list holds a copy of each note written here: told now, not at its next look for changes.
    refreshEntries(notes.map((n) => n.entry_id)).catch(() => {});
    //: Awaited: until undo-kit.js has loaded the name answers a promise, and the first tick's toast Undo threw on it.
    if (saved.next_due) label = `Done, next on ${dayOf(saved.next_due)}`;
    const action = await pushEntriesPutUndo(label, notes.map((n) => ({ id: n.entry_id, before: { content: n.before }, after: { content: n.content } })), settle);
    //: A tick and a delete are one press with no dialog, so each says what happened and offers its Undo; the stack's own Undo is the same act.
    if (undoable) {
      toastAction(`${label}.`, "Undo", async () => {
        settleUndoFromToast(action);
        await action.undo().catch((error) => toast(error.message, true));
      });
    }
    return saved;
  }

  const zone = () => `?tz_offset_minutes=${-new Date().getTimezoneOffset()}`;
  const dayOf = (at) => parseServerTime(at).toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });

  //: A tick, from a row or the sheet. A repeating task is not finished by it: the server rolls its reminder on and
  //: says when, and the box stays open.
  async function tickTask(project, task, done) {
    const words = `${done ? "Ticked" : "Unticked"} “${task.text}”`;
    await change(() => send(project, `/tick${zone()}`, { ...named(task), done }, words, done), "tick that");
  }

  //: Every change reloads the list: the server reads the note again, so a line edited elsewhere shows here too.
  async function change(run, failed) {
    try {
      await run();
    } catch (error) {
      toast(error.message || voiceLine("failed", failed), true);
    }
    return loadTasks();
  }

  //: The three views by day: one list across the projects, soonest first.
  const BY_DAY = new Set(["today", "week", "overdue"]);
  const dayKey = (date) => date.toLocaleDateString("sv");
  function isDue(task, show) {
    const day = task.due_at ? dayKey(parseServerTime(task.due_at)) : task.due_day;
    if (!day) return false;
    const today = dayKey(new Date());
    if (show === "today") return day === today;
    if (show === "overdue") return day < today || (!!task.due_at && parseServerTime(task.due_at) < new Date());
    const end = new Date();
    end.setDate(end.getDate() + 6);
    return day >= today && day <= dayKey(end);
  }

  function inView(task, parked, show = tasksView.show) {
    if (BY_DAY.has(show)) return !task.done && !(parked || task.someday) && isDue(task, show);
    if (tasksView.show === "done") return task.done;
    //: A task ticked just now stays in the open list, struck through, until the tab is left, so it can be unticked in place.
    if (tasksView.show === "open" && task.done && tasksView.kept.has(task.text)) return !(parked || task.someday);
    const someday = parked || task.someday;
    return !task.done && (tasksView.show === "someday" ? someday : !someday);
  }

  //: The box's words against the task's own (L-general-4679); a parent of a match is kept by `shown`.
  const found = (task) => !tasksView.find || task.text.toLowerCase().includes(tasksView.find);

  //: "As written" is the note's order. A due time, else the day in the words; no day goes last.
  const RANK = { high: 0, normal: 1, low: 2 };
  const SORTS = { due: (task) => task.due_at || task.due_day || "9999", priority: (task) => RANK[task.priority] ?? 1 };
  function sorted(tasks) {
    const key = SORTS[prefs.get("tasks-sort", "note")];
    return key ? [...tasks].sort((a, b) => (key(a) > key(b) ? 1 : key(a) < key(b) ? -1 : 0)) : tasks;
  }

  function shown(task, parked) {
    return (inView(task, parked) && found(task)) || task.children.some((child) => shown(child, parked));
  }

  //: The order the cards were put in (Move up and down); a project not in it keeps the server's newest first.
  const order = () => {
    try {
      return JSON.parse(prefs.get("tasks-order", "[]")) || [];
    } catch {
      return [];
    }
  };
  function inOrder(projects) {
    const at = order();
    return [...projects].sort((a, b) => at.indexOf(a.entry_id) - at.indexOf(b.entry_id));
  }

  const part = (tag, className, text = "") => evidenceSpan(className, text, tag);

  //: The Inbox is the note a task with no project goes to: the note headed "Inbox", or none yet (made with its first task).
  const INBOX = "Inbox";
  const isInbox = (project) => project.title.trim().toLowerCase() === INBOX.toLowerCase();

  //: A project with no note behind it yet: the first task made in it makes the note.
  async function ensureNote(project, first) {
    if (project.entry_id) return false;
    const made = await apiJson("/entries", { method: "POST", body: JSON.stringify({ content: `# ${INBOX}\n\n- [ ] ${first}`, defer_filing: true }) });
    pushEntryCreateUndo(made, "Added a task");
    project.entry_id = made.id;
    return true;
  }

  //: "!high" and "!low" are the priority marks written on the line, so they show before Enter as a chip.
  const MARK = /(?:^|\s)!(high|low)\b/i;

  async function remind(project, task) {
    //: A day already in its words is offered, at nine.
    const said = await promptDialog("When is it due?", task.due_day ? `${task.due_day}T09:00` : "", { confirmLabel: "Set", type: "datetime-local", required: true });
    const due = said ? new Date(said) : null;
    if (!due || Number.isNaN(due.getTime())) return;
    await setDue(project, task, due);
  }

  //: A reminder whose words are the task's is its due time; one press makes it and Undo bins it.
  async function createDue(project, text, due, recurring = "none", priority = "normal") {
    const made = await apiJson("/reminders", { method: "POST", body: JSON.stringify({ text, due_at: due.toISOString(), entry_id: project.entry_id, priority, recurring }) });
    pushBinPairUndo("Set a reminder", `/reminders/${made.id}`, `/reminders/${made.id}/restore`, false, loadTasks);
    return made;
  }

  async function setDue(project, task, due) {
    await change(async () => {
      const made = await createDue(project, task.text, due, "none", task.priority);
      //: The open details sheet changes this same reminder next (its day, then its time), never a second one.
      Object.assign(task, { reminder_id: made.id, due_at: made.due_at });
      toast(`The reminder is set for ${reminderDueText(due)}.`);
    }, "set that reminder");
  }

  //: Clear in the Due field: the reminder goes to the bin, and Undo brings it back.
  async function clearDue(task) {
    const id = task.reminder_id;
    await change(async () => {
      await api(`/reminders/${id}`, { method: "DELETE" });
      Object.assign(task, { reminder_id: null, due_at: null });
      await pushBinPairUndo("Cleared a due time", `/reminders/${id}`, `/reminders/${id}/restore`, false, loadTasks);
      toast("The due time is cleared.");
    }, "clear that due time");
  }

  //: A due time moved, with its Undo (the reminder's old time is the way back).
  async function moveDue(task, when) {
    const put = (at) => apiJson(`/reminders/${task.reminder_id}`, { method: "PUT", body: JSON.stringify({ due_at: at.toISOString(), restore: true }) });
    const before = parseServerTime(task.due_at);
    await change(async () => {
      await put(when);
      task.due_at = when.toISOString();
      pushUndo("Moved a due time", () => put(before).then(loadTasks), () => put(when).then(loadTasks));
    }, "set that reminder");
  }

  async function addUnder(project, task) {
    const text = await promptDialog(`A sub-task of “${task.text}”`, "", { confirmLabel: "Add", required: true });
    if (!text || !text.trim()) return;
    await change(() => send(project, "/add", { text: text.trim(), under_line: task.line, under_text: task.text }, "Added a sub-task"), "add that");
  }

  function* flatTasks(tasks) {
    for (const task of tasks) {
      yield task;
      yield* flatTasks(task.children);
    }
  }

  function prioritySelect() {
    const level = document.createElement("select");
    for (const [value, label] of [["normal", "Normal"], ["high", "High"], ["low", "Low"]]) level.append(new Option(label, value));
    return level;
  }

  const named = (task) => ({ line: task.line, text: task.text });

  function removeTask(project, task) {
    return change(() => send(project, "/delete", named(task), "Deleted a task", true), "delete that");
  }

  //: How many tasks share this one's list: the project's own, or its parent's sub-tasks.
  function siblingCount(project, task) {
    const under = [project, ...flatTasks(project.tasks)].find((one) => (one.tasks || one.children || []).some((kid) => kid.line === task.line));
    return under ? (under.tasks || under.children).length : 0;
  }

  function taskMenu(project, task, li) {
    //: The same move without a drag, for a hand that cannot hold one (WCAG 2.5.7).
    const move = (down) => ({ label: down ? "ph:arrow-down Move down" : "ph:arrow-up Move up", group: "order", title: down ? "Alt+Down on the task" : "Alt+Up on the task", run: () => moveByKey(li, down) });
    return kebabMenu(
      [
        { label: "ph:pencil-simple Details", run: () => openDetails(project, task), group: "task" },
        { label: "ph:plus Add a sub-task", run: () => addUnder(project, task), group: "task" },
        ...(otherProjects(project).length ? [{ label: "ph:arrow-bend-up-right Move to…", title: "Into another project", run: () => pickProject(project, task), group: "order" }] : []),
        { label: "ph:check-square-offset Select", title: "Pick several (Ctrl+click)", run: () => document.dispatchEvent(new CustomEvent("rows:select", { detail: li })), group: "order" },
        ...(task.done || task.due_at ? [] : [{ label: "ph:bell Remind me", run: () => remind(project, task), group: "task" }]),
        ...(task.done ? [] : [task.someday
          ? { label: "ph:arrow-u-up-left Bring back", title: "Back to the open list", run: () => change(() => send(project, "/someday", { ...named(task), someday: false }, "Brought a task back"), "bring that back"), group: "task" }
          : { label: "ph:hourglass Someday", title: "Park it out of the open list", run: () => change(() => send(project, "/someday", { ...named(task), someday: true }, "Parked a task"), "park that"), group: "task" }]),
        ...(!BY_DAY.has(tasksView.show) && siblingCount(project, task) > 1 ? [move(false), move(true)] : []),
        { label: "ph:note Open the note", group: "note", run: () => flashEntry(project.entry_id) },
        { label: "ph:trash Delete", title: "Take it out of the note", danger: true, group: "note", run: () => removeTask(project, task) },
      ],
      `Menu for ${task.text}`
    );
  }

  //: The cards a task can go into: every other project, and the Inbox even before it has a note.
  function otherProjects(project) {
    const all = tasksView.projects.some(isInbox) ? tasksView.projects : [{ entry_id: null, title: INBOX, tasks: [] }, ...tasksView.projects];
    return all.filter((other) => other.entry_id !== project.entry_id);
  }

  //: One write on the server: the sub-tasks, the marks and the due time go with the task.
  async function moveInto(project, task, target) {
    await change(async () => {
      if (!target.entry_id) {
        const made = await apiJson("/entries", { method: "POST", body: JSON.stringify({ content: `# ${INBOX}`, defer_filing: true }) });
        target = { ...target, entry_id: made.id };
      }
      await send(project, "/to-note", { ...named(task), to_entry: target.entry_id }, `Moved “${task.text}” to ${target.title || "Untitled"}`, true);
    }, "move that");
  }

  async function pickProject(project, task) {
    const shell = pickerDialog({ title: `Move “${task.text}” to`, placeholder: "Search your projects…", searchLabel: "Search your projects" });
    const box = pickerListbox(shell, "Your projects");
    const paint = () => {
      const term = shell.search.value.trim();
      const items = otherProjects(project)
        .filter((other) => other.title.toLowerCase().includes(term.toLowerCase()))
        .map((other) => ({ icon: "ph:check-square", label: other.title || "Untitled", value: other }));
      box.fill(items, term, pickerEmpty("projects", term, "ph:check-square", "A project is a note with tasks in it."));
    };
    shell.search.addEventListener("input", paint);
    const target = await new Promise((resolve) => {
      shell.open(resolve);
      paint();
    });
    if (target) await moveInto(project, task, target);
  }

  function dueField(project, cur) {
    const due = document.createElement("input");
    due.type = "datetime-local";
    const at = cur.due_at ? parseServerTime(cur.due_at) : null;
    if (at) due.value = new Date(at.getTime() - at.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
    due.addEventListener("change", async () => {
      const when = due.value ? new Date(due.value) : null;
      if (!when && cur.reminder_id) return clearDue(cur);
      if (!when || Number.isNaN(when.getTime())) return;
      if (cur.reminder_id) await moveDue(cur, when);
      else await setDue(project, cur, when);
    });
    return due;
  }

  function subTaskFields(project, cur) {
    //: The sub-tasks are the list's own rows: ticked here, or added at the foot.
    const subs = part("ul", "goal-items task-sub-list");
    const subRow = (kid) => {
      const li = part("li", `task-row${kid.done ? " is-done" : ""}`);
      const line = part("div", "task-line");
      line.append(
        listCheck(kid.done, `Done: ${kid.text}`, (box) => {
          li.classList.toggle("is-done", box.checked);
          tickTask(project, kid, box.checked);
        }),
        part("span", "task-title", wikiLinks.words(kid.text))
      );
      li.append(line);
      return li;
    };
    subs.append(...(cur.children || []).map(subRow));
    const sub = document.createElement("input");
    sub.type = "text";
    sub.maxLength = 300;
    sub.dataset.mention = "";
    sub.placeholder = "Add a sub-task";
    sub.setAttribute("aria-label", "Add a sub-task");
    sub.addEventListener("keydown", async (event) => {
      if (event.key !== "Enter" || !sub.value.trim()) return;
      event.preventDefault();
      const text = sub.value.trim();
      sub.value = "";
      await change(() => send(project, "/add", { text, under_line: cur.line, under_text: cur.text }, "Added a sub-task"), "add that");
      //: Its line number is the note's, so the row comes from the list just reloaded.
      const kids = [...flatTasks(tasksView.projects.find((one) => one.entry_id === project.entry_id)?.tasks || [])].find((one) => one.line === cur.line)?.children || [];
      subs.replaceChildren(...kids.map(subRow));
      nearestScrollParent.revealAdded(subs.lastElementChild);
    });
    return [subs, sub];
  }

  //: The details sheet: every field saves as it is left, each one an edit of the note with its Undo.
  function openDetails(project, task, projects = tasksView.projects || []) {
    const cur = { ...task };
    openSheet({
      label: `Task: ${task.text}`,
      name: "task-details",
      //: The row it opened from was rebuilt by every change made here, so its title is found again.
      onClose: () => rowTitle($("tasks-list"), project.entry_id, cur.line)?.focus(),
      build: (card, close) => {
        card.classList.add("task-details");
        const field = (label, control) => {
          const row = part("label", "task-field");
          row.append(part("span", "task-field-label muted", label), control);
          return row;
        };
        const title = document.createElement("input");
        title.type = "text";
        title.maxLength = 300;
        title.dataset.mention = "";
        title.value = cur.text;
        title.setAttribute("aria-label", "Task");
        title.addEventListener("change", async () => {
          const next = title.value.trim();
          if (!next || next === cur.text) { title.value = cur.text; return; }
          //: What the server made of the words is the task's name from here on; a rename that failed keeps the old one.
          await change(async () => {
            const saved = await send(project, "/rename", { ...named(cur), new_text: next }, "Renamed a task");
            const now = [...flatTasks(saved.tasks)].find((one) => one.line === cur.line);
            if (now) Object.assign(cur, { text: now.text, priority: now.priority });
          }, "rename that");
          title.value = cur.text;
          level.value = cur.priority || "normal";
        });
        const due = dueField(project, cur);
        const level = prioritySelect();
        level.value = cur.priority || "normal";
        level.addEventListener("change", () => change(() => send(project, "/priority", { ...named(cur), priority: level.value }, "Set a priority"), "set that priority"));
        const where = document.createElement("select");
        for (const other of projects) where.append(new Option(other.title || "Untitled", String(other.entry_id)));
        where.value = String(project.entry_id);
        where.addEventListener("change", async () => {
          const target = projects.find((other) => String(other.entry_id) === where.value);
          if (!target || target.entry_id === project.entry_id) return;
          close();
          await moveInto(project, cur, target);
        });
        const notes = document.createElement("textarea");
        notes.rows = 4;
        notes.maxLength = 4000;
        notes.value = cur.notes || "";
        notes.setAttribute("aria-label", "Notes");
        notes.addEventListener("change", async () => {
          await change(() => send(project, "/notes", { ...named(cur), notes: notes.value }, "Changed a task's notes"), "save those notes");
          cur.notes = notes.value;
        });
        const open = smallButton("ph:note Open the note", "Show the note this task is written in", () => { close(); flashEntry(project.entry_id); });
        const drop = smallButton("ph:trash Delete", "Take it out of the note", async () => { close(); await removeTask(project, cur); });
        drop.classList.add("danger");
        const [subs, sub] = subTaskFields(project, cur);
        const group = part("div", "task-field");
        group.append(part("span", "task-field-label muted", "Sub-tasks"), subs, sub);
        const pair = part("div", "task-field-pair");
        pair.append(field("Priority", level), field("Project", where));
        const actions = part("div", "task-details-actions");
        actions.append(open, drop);
        card.append(field("Task", title), field("Due", due), pair, field("Notes", notes), group, actions);
        title.focus();
      },
    });
  }

  function dueChip(task) {
    const when = parseServerTime(task.due_at);
    const late = when && when.getTime() < Date.now() && !task.done;
    const chip = part("span", `task-chip task-due${late ? " is-late" : ""}`);
    const glyph = document.createElement("i");
    glyph.className = "ph ph-bell ph-lead";
    glyph.setAttribute("aria-hidden", "true");
    chip.append(glyph, document.createTextNode(reminderDueText(task.due_at)));
    return chip;
  }

  //: A day the task's own words name, with no reminder on it yet (Remind me makes one).
  function dayChip(task) {
    const [y, m, d] = task.due_day.split("-").map(Number);
    const day = new Date(y, m - 1, d);
    const late = !task.done && day.getTime() < new Date().setHours(0, 0, 0, 0);
    const chip = part("span", `task-chip task-due${late ? " is-late" : ""}`);
    const glyph = document.createElement("i");
    glyph.className = "ph ph-calendar-blank ph-lead";
    glyph.setAttribute("aria-hidden", "true");
    chip.append(glyph, document.createTextNode(day.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" })));
    return chip;
  }

  //: A task put before or after another of its own list: the note's lines move, sub-tasks and notes with them.
  function moveTask(project, task, target, after) {
    tasksView.moved = { project: project.entry_id, text: task.text };
    return change(() => send(project, "/move", { ...named(task), target_line: target.line, target_text: target.text, after }, "Moved a task", true), "move that");
  }

  const findTask = (project, line) => [...flatTasks(project.tasks)].find((one) => String(one.line) === line);
  const siblings = (row) => [...row.parentElement.children].filter((one) => one.classList.contains("task-row"));

  //: The grip: pointer events, not the browser's drag, so a finger moves a row as a mouse does. Escape or a cancelled pointer moves nothing.
  function taskGrip(project, task, row) {
    const grip = document.createElement("button");
    grip.type = "button";
    grip.className = "ghost small icon-only task-grip";
    grip.setAttribute("aria-label", `Move ${task.text} (drag, or Alt+Up and Alt+Down)`);
    const dots = document.createElement("i");
    dots.className = "ph ph-dots-six-vertical";
    dots.setAttribute("aria-hidden", "true");
    grip.append(dots);
    grip.addEventListener("pointerdown", (down) => {
      if (down.button !== 0) return;
      down.preventDefault();
      grip.focus();
      grip.setPointerCapture(down.pointerId);
      let drop = null;
      const mark = (next) => {
        drop?.row?.classList.remove("is-drop-before", "is-drop-after");
        drop?.card?.classList.remove("is-drop-into");
        drop = next;
        drop?.row?.classList.add(drop.after ? "is-drop-after" : "is-drop-before");
        drop?.card?.classList.add("is-drop-into");
      };
      const over = (event) => {
        //: Over another project's card the task goes into it.
        const card = document.elementFromPoint(event.clientX, event.clientY)?.closest(".task-project");
        if (card && card !== row.closest(".task-project")) return mark({ card });
        const rows = siblings(row);
        const at = rows.find((one) => event.clientY < one.getBoundingClientRect().bottom) || rows.at(-1);
        if (at === row) return mark(null);
        const box = at.getBoundingClientRect();
        mark({ row: at, after: event.clientY > box.top + box.height / 2 });
      };
      const end = (event) => {
        const to = event.type === "pointerup" ? drop : null;
        mark(null);
        row.classList.remove("is-dragging");
        grip.removeEventListener("pointermove", over);
        grip.removeEventListener("pointerup", end);
        grip.removeEventListener("pointercancel", end);
        grip.removeEventListener("keydown", escape);
        const into = to?.card && otherProjects(project).find((other) => String(other.entry_id) === to.card.dataset.project);
        if (into) return moveInto(project, task, into);
        const target = to?.row && findTask(project, to.row.dataset.line);
        if (target) moveTask(project, task, target, to.after);
      };
      const escape = (event) => {
        if (event.key !== "Escape") return;
        event.stopPropagation();
        end(event);
      };
      row.classList.add("is-dragging");
      grip.addEventListener("pointermove", over);
      grip.addEventListener("pointerup", end);
      grip.addEventListener("pointercancel", end);
      grip.addEventListener("keydown", escape);
    });
    return grip;
  }

  function taskRow(project, task) {
    const li = document.createElement("li");
    li.className = `task-row${task.done ? " is-done" : ""}`;
    li.dataset.line = task.line;
    const line = part("div", "task-line");
    const label = listCheck(task.done, `Done: ${task.text}`, (box) => {
      if (box.checked) tasksView.kept.add(task.text);
      else tasksView.kept.delete(task.text);
      tickTask(project, task, box.checked);
    });
    //: The title is the row's one door to the details: a button, so Enter and the arrow keys reach it.
    const title = document.createElement("button");
    title.type = "button";
    title.className = "task-title";
    title.textContent = wikiLinks.words(task.text) || "Untitled task";
    title.addEventListener("click", () => openDetails(project, task));
    //: The grip stands after the words, not before the check, so the checks keep the card's one left edge.
    const byDay = BY_DAY.has(tasksView.show);
    line.append(label, title);
    if (!byDay) line.append(taskGrip(project, task, li));
    const meta = part("span", "task-meta");
    //: In the views by day the row stands outside its card, so it says which project it is from.
    if (byDay) {
      li.dataset.project = project.entry_id;
      meta.append(part("span", "task-chip", project.title));
    }
    if (task.priority && task.priority !== "normal") meta.append(part("span", `task-chip task-priority is-${task.priority}`, task.priority === "high" ? "High" : "Low"));
    if (task.due_at) meta.append(dueChip(task));
    else if (task.due_day) meta.append(dayChip(task));
    if (task.children.length) meta.append(part("span", "task-chip", `${task.children.filter((kid) => kid.done).length}/${task.children.length}`));
    if (task.notes) meta.append(part("span", "task-chip", "Notes"));
    if (meta.children.length) line.append(meta);
    const actions = part("span", "task-actions");
    actions.append(taskMenu(project, task, li));
    line.append(actions);
    //: Anywhere else on the row opens the details too; the box, the menu and the title keep their own jobs.
    line.addEventListener("click", (event) => { if (event.target === line || event.target === meta || meta.contains(event.target)) openDetails(project, task); });
    li.append(line);
    li.dataset.key = `${project.entry_id}:${task.line}`;
    const kids = task.children.filter((child) => shown(child, project.someday));
    if (kids.length) {
      const list = document.createElement("ul");
      list.className = "goal-items task-children";
      list.append(...sorted(kids).map((child) => taskRow(project, child)));
      li.append(list);
    }
    return li;
  }

  //: The day and due time a reading gives a task: `due` is null with no day, or one that is no date.
  function dueOf(slots) {
    //: "every friday" says a repeat and no day of its own: `first` is the day it starts, so the repeat is kept (L-general-2907).
    let day = slots?.date || slots?.first;
    //: A time with no day (the Time chip alone) is today's, or tomorrow's once it has gone by.
    const alone = !day && !!slots?.time;
    if (alone) day = new Date().toLocaleDateString("sv");
    if (!day) return { day, due: null };
    const when = new Date(`${day}T${slots.time || "09:00"}`);
    //: "today" with no hour, typed after nine: an hour from now, not a time gone by (the server refused it and the task had no due time).
    if (!slots.time && when < Date.now() && when.toDateString() === new Date().toDateString()) when.setTime(Math.min(Date.now() + 3600000, new Date(when).setHours(23, 59)));
    if (alone && when < Date.now()) when.setDate(when.getDate() + 1);
    return { day, due: Number.isNaN(when.getTime()) ? null : when };
  }

  //: The words typed, read for the box's date and time by the app's own quick-add reading, and for the priority mark.
  async function readTask(field) {
    let text = field.value.trim();
    const slots = await quickAddSlots(field).catch(() => null);
    const { day, due } = dueOf(slots);
    if (day && slots.title) text = slots.title.trim() || text;
    const level = slots?.priority || MARK.exec(text)?.[1]?.toLowerCase() || "normal";
    text = text.replace(MARK, " ").replace(/\s+/g, " ").trim();
    //: The reader asks "when?" of any words with no day, and a task needs none: only words that name a day are asked about.
    return { text, due, level, recurring: slots?.recurring || "none", ask: day ? slots.ask || "" : "" };
  }

  async function submitTask(project, field) {
    if (!field.value.trim()) return;
    const { text, due, level, recurring, ask } = await readTask(field);
    if (!text || (ask && quickAddAsk(field))) return;
    const typed = field.value;
    //: The chips chosen were this task's: the next one starts with none.
    quickAddClear(field);
    field.value = "";
    field.dispatchEvent(new Event("input"));
    const words = level === "normal" ? text : `${text} !${level}`;
    tasksView.added = { project: project.entry_id, text };
    await change(async () => {
      try {
        //: A note made here has the task in it; only the due time is left to write.
        if (!(await ensureNote(project, words))) await send(project, "/add", { text: words }, "Added a task");
      } catch (error) {
        field.keepDraft(typed);
        throw error;
      }
      if (due) await createDue(project, text, due, recurring, level);
    }, "add that");
  }

  //: One task per pasted line, one Undo for the lot (L-general-4676): the note as it was, and as it is after.
  async function addLines(project, lines) {
    await change(async () => {
      let rest = lines;
      let before = null;
      if (await ensureNote(project, rest[0])) rest = rest.slice(1);
      let saved = null;
      for (const text of rest) {
        saved = await apiJson(`/note-tasks/${project.entry_id}/add`, { method: "POST", body: JSON.stringify({ text }) });
        before ??= saved.before;
      }
      if (!saved) return;
      const said = `Added ${nounCount(lines.length, "task")}`;
      const action = await pushEntriesPutUndo(said, [{ id: project.entry_id, before: { content: before }, after: { content: saved.content } }], loadTasks);
      offerUndo.shown(action, `${said}.`);
    }, "add those");
  }

  //: The add line is the shared one (list-kit.js) with the app's quick-add chips in it: day, time and priority, read from the words or chosen, and a repeat as the words say it. The Inbox's field stands at rest.
  function addLine(project) {
    return listAddLine({
      label: "Add a task",
      ariaLabel: `Add a task to ${project.title}`,
      key: `task-${project.entry_id}`,
      always: isInbox(project),
      onLines: (lines) => addLines(project, lines),
      onSubmit: (field) => submitTask(project, field),
      decorate: (form, field) => {
        //: Escape empties the words, and the chips chosen for them with them.
        form.addEventListener("keydown", (event) => {
          if (event.key !== "Escape") return;
          quickAddClear(field);
          field.dispatchEvent(new Event("input"));
        });
        const priority = (words) => MARK.exec(words)?.[1]?.toLowerCase();
        quickAddAttach(field, "reminder", { after: field, adds: ["date", "time", "priority"], always: true, short: true, priority });
      },
    });
  }

  async function renameProject(project) {
    const name = await promptDialog("Rename the project", project.title, { confirmLabel: "Rename", required: true });
    if (!name?.trim() || name.trim() === project.title) return;
    await change(() => send(project, "/name", { name: name.trim() }, "Renamed a project", true), "rename that");
  }

  function moveProject(project, step) {
    const ids = [...$("tasks-list").querySelectorAll(".task-project:not(.is-inbox)")].map((card) => Number(card.dataset.project));
    const at = ids.indexOf(project.entry_id);
    const to = at + step;
    if (at < 0 || to < 0 || to >= ids.length) return;
    const before = order();
    [ids[at], ids[to]] = [ids[to], ids[at]];
    const put = async (list) => {
      prefs.setJSON("tasks-order", list);
      await loadTasks();
    };
    pushUndo("Moved a project", () => put(before), () => put(ids));
    put(ids);
  }

  async function deleteProject(project) {
    const path = `/entries/${project.entry_id}`;
    await change(async () => {
      await api(path, { method: "DELETE" });
      await refreshEntries([project.entry_id]);
      const again = () => refreshEntries([project.entry_id]).then(loadTasks);
      const action = await pushBinPairUndo(`Moved “${project.title}” to the bin`, path, `${path}/restore`, false, again);
      offerUndo.shown(action, `Moved “${project.title}” to the bin.`);
    }, "delete that project");
  }

  //: The card as a list in plain words, as it stands on screen.
  const asList = (tasks, depth = 0) => tasks.flatMap((task) => [`${"  ".repeat(depth)}- [${task.done ? "x" : " "}] ${task.text}`, ...asList(task.children, depth + 1)]);

  function projectMenu(project) {
    const inbox = isInbox(project);
    return kebabMenu([
      { label: "ph:plus Add a task", group: "task", run: () => document.querySelector(`[data-project="${project.entry_id}"] .list-add-open`)?.click() },
      ...(project.counts.open ? [{ label: "ph:checks Mark all done", group: "task", run: () => change(() => send(project, `/all-done${zone()}`, {}, `Finished the tasks in ${project.title}`, true), "tick those") }] : []),
      //: The Inbox is found by its name and stays first, so it is not renamed or moved.
      ...(inbox ? [] : [
        { label: "ph:pencil-simple Rename", group: "order", run: () => renameProject(project) },
        { label: "ph:arrow-up Move up", group: "order", run: () => moveProject(project, -1) },
        { label: "ph:arrow-down Move down", group: "order", run: () => moveProject(project, 1) },
      ]),
      { label: "ph:copy Copy as a list", group: "note", run: () => copyToClipboard([project.title, ...asList(project.tasks)].join("\n")) },
      { label: "ph:printer Print", group: "note", run: () => printList("tasks", project.title, [{ title: project.title, tasks: paperTasks(project, project.tasks) }]) },
      { label: "ph:note Open the note", group: "note", run: () => flashEntry(project.entry_id) },
      { label: "ph:trash Delete", title: "The note goes to the bin", danger: true, group: "note", run: () => deleteProject(project) },
    ], `Menu for ${project.title}`);
  }

  function projectCard(project) {
    const li = document.createElement("li");
    const folded = tasksView.folded.has(String(project.entry_id));
    li.className = `goal-card task-project${folded ? " is-folded" : ""}`;
    li.dataset.project = project.entry_id;
    const fold = document.createElement("button");
    fold.type = "button";
    fold.className = "ghost small icon-only task-fold";
    fold.setAttribute("aria-expanded", String(!folded));
    fold.setAttribute("aria-label", `${folded ? "Show" : "Hide"} the tasks in ${project.title}`);
    const chevron = document.createElement("i");
    chevron.className = `ph ph-caret-${folded ? "right" : "down"}`;
    chevron.setAttribute("aria-hidden", "true");
    fold.append(chevron);
    fold.addEventListener("click", () => {
      const key = String(project.entry_id);
      if (tasksView.folded.has(key)) tasksView.folded.delete(key);
      else tasksView.folded.add(key);
      loadTasks();
    });
    const counts = project.counts;
    const total = counts.open + counts.done + counts.someday;
    const facts = total ? [`${counts.done} of ${total} done`, counts.someday ? `${counts.someday} for someday` : "", project.someday ? "Tagged someday" : ""].filter(Boolean) : [];
    const head = listHead({
      lead: fold,
      title: project.title,
      facts,
      bar: total ? [total, counts.done, `${project.title}: ${counts.done} of ${total} done`] : null,
      menu: project.entry_id ? projectMenu(project) : null,
    });
    //: The Inbox is where a task is written down: across the list, its count beside its name, and empty it says what it is for.
    const inbox = isInbox(project);
    li.classList.toggle("is-inbox", inbox);
    if (inbox) head.querySelector("h3").append(part("span", "task-inbox-count", ` ${counts.open}`));
    li.append(head);
    if (!folded) {
      const list = document.createElement("ul");
      list.className = "goal-items task-items";
      list.append(...sorted(project.tasks).filter((task) => shown(task, project.someday)).map((task) => taskRow(project, task)));
      li.append(list);
      if (inbox && !list.children.length) li.append(part("p", "muted task-inbox-hint", "Tasks with no project land here."));
      if (tasksView.show === "open") li.append(addLine(project));
    }
    return li;
  }

  function emptyState() {
    const [glyph, heading, sentence] = tasksView.find ? ["ph-magnifying-glass", "No tasks match", "Clear the search, or change which tasks show."] : EMPTY[tasksView.show];
    const li = listEmpty(glyph, heading, sentence);
    if (tasksView.show === "open" && !tasksView.find) {
      const first = smallButton("ph:plus New task", "Write your first task", () => { tasksView.compose = true; loadTasks(); });
      const bring = smallButton("ph:file-arrow-up Bring in a list", "From Todoist, or a CSV with a name, a date and a project", () => revealFeature("set-import-tasks"));
      const row = part("div", "row");
      row.append(first, bring);
      li.append(row);
    }
    return li;
  }

  //: The list is rebuilt, so the control the person was on is found again by its project and line and refocused.
  function focusSpot(list) {
    const held = document.activeElement;
    if (!held || !list.contains(held)) return null;
    return { project: held.closest("[data-project]")?.dataset.project, line: held.closest("[data-line]")?.dataset.line, add: !!held.closest(".list-add-form"), fold: held.classList.contains("task-fold"), title: held.classList.contains("task-title"), grip: held.classList.contains("task-grip") };
  }

  //: The cards to draw: those with a task in this view. The Inbox leads the open list, a real note when one is headed so, else a card that becomes the note with its first task.
  function arrange(all) {
    const atRest = tasksView.show === "open" && !tasksView.find;
    //: A project with no task yet stands too: it was just made.
    let projects = inOrder(all.filter((project) => project.tasks.some((task) => shown(task, project.someday)) || (atRest && (isInbox(project) || !project.tasks.length))));
    if (tasksView.show !== "open" || tasksView.find) return projects;
    const inbox = projects.find(isInbox) || (tasksView.compose || projects.length ? { entry_id: null, title: INBOX, someday: false, counts: { open: 0, done: 0, someday: 0 }, tasks: [] } : null);
    if (inbox) projects = [inbox, ...projects.filter((project) => project !== inbox)];
    return projects;
  }

  //: The views by day: one card of rows from every project, soonest first.
  function dayCard(all) {
    const rows = all.flatMap((project) => [...flatTasks(project.tasks)].filter((task) => inView(task, project.someday) && found(task)).map((task) => [project, task]));
    if (!rows.length) return null;
    const when = ([, task]) => (task.due_at ? parseServerTime(task.due_at).getTime() : new Date(`${task.due_day}T23:59`).getTime());
    rows.sort((a, b) => when(a) - when(b));
    const li = part("li", "goal-card task-project task-by-day");
    const list = part("ul", "goal-items task-items");
    list.append(...rows.map(([project, task]) => taskRow(project, { ...task, children: [] })));
    li.append(list);
    return li;
  }

  const rowTitle = (list, project, line) => list.querySelector(`[data-project="${project}"] [data-line="${line}"] .task-title`);

  function refocus(list, spot) {
    if (spot && BY_DAY.has(tasksView.show)) {
      (list.querySelector(`.task-row[data-project="${spot.project}"][data-line="${spot.line}"] .task-title`) || list.querySelector(".task-title"))?.focus();
    } else if (spot) {
      //: The Inbox card had no note until its first task, so it is found again as the first card.
      const card = list.querySelector(`[data-project="${spot.project}"]`) || (spot.project === "null" ? list.querySelector(".task-project") : null);
      if (spot.add) listAddOpen(card?.querySelector(".list-add"));
      else if (spot.fold) card?.querySelector(".task-fold")?.focus();
      else {
        const same = card?.querySelector(`[data-line="${spot.line}"] ${spot.title ? ".task-title" : spot.grip ? ".task-grip" : ".task-check input"}`);
        //: The row has gone (deleted, or its box unticked out of the view): the last one of its card, else the first of the list.
        (same || [...(card?.querySelectorAll(".task-title") || [])].at(-1) || list.querySelector(".task-title"))?.focus();
      }
    }
    if (tasksView.compose) {
      tasksView.compose = false;
      listAddOpen(list.querySelector(".list-add"));
    }
    //: A moved task is at another line, so its title is found by its words.
    if (tasksView.moved) {
      const { project, text } = tasksView.moved;
      tasksView.moved = null;
      [...list.querySelectorAll(`[data-project="${project}"] .task-title`)].find((one) => one.textContent === text)?.focus();
    }
    if (tasksView.added) {
      const { project, text } = tasksView.added;
      tasksView.added = null;
      const rows = [...list.querySelectorAll(`[data-project="${project}"] .task-row`)].filter((row) => row.querySelector(".task-title")?.textContent === text);
      nearestScrollParent.revealAdded(rows.at(-1));
    }
  }

  async function loadTasks() {
    const list = $("tasks-list");
    if (!list) return;
    const seq = ++tasksView.seq;
    let reply;
    try {
      reply = await apiJson("/note-tasks", { silent: true });
    } catch {
      surfaceFailed(list, "your tasks", () => loadTasks());
      return;
    }
    if (seq !== tasksView.seq) return;
    const spot = focusSpot(list);
    tasksView.projects = reply.projects;
    const byDay = BY_DAY.has(tasksView.show) && dayCard(reply.projects);
    const projects = BY_DAY.has(tasksView.show) ? (byDay ? [byDay] : []) : arrange(reply.projects);
    list.replaceChildren(...(byDay ? [byDay] : projects.map(projectCard)));
    refocus(list, spot);
    if (!projects.length) list.appendChild(emptyState());
    for (const option of $("tasks-show").options) {
      const count = BY_DAY.has(option.value)
        ? reply.projects.reduce((sum, project) => sum + [...flatTasks(project.tasks)].filter((task) => inView(task, project.someday, option.value)).length, 0)
        : reply.counts[option.value] || 0;
      const text = count ? `${option.dataset.label} (${count})` : option.dataset.label;
      if (option.textContent !== text) option.textContent = text;
    }
  }

  //: A project is a note: its name is the first line, over a box waiting for the first task.
  async function newProject() {
    const name = await promptDialog("Name the project", "", { confirmLabel: "Create", required: true });
    if (!name || !name.trim()) return;
    let id = null;
    if (tasksView.show !== "open") tasksView.show = $("tasks-show").value = "open";
    await change(async () => {
      const made = await apiJson("/entries", { method: "POST", body: JSON.stringify({ content: `# ${name.trim()}\n\n- [ ] `, defer_filing: true }) });
      id = made.id;
      pushEntryCreateUndo(made, "Added a project");
      toast(`The project “${name.trim()}” is a new note.`);
    }, "add that project");
    //: The new project's own add line: the first card is the Inbox, so the next task went there.
    listAddOpen($("tasks-list").querySelector(`[data-project="${id}"] .list-add`));
  }

  function rowTask(row) {
    const project = tasksView.projects.find((one) => String(one.entry_id) === row.closest("[data-project]").dataset.project);
    const task = project && findTask(project, row.dataset.line);
    return task ? [project, task] : [];
  }

  //: Alt+arrows on a title or its grip: the task changes places with the sibling that way.
  function moveByKey(row, down) {
    const rows = siblings(row);
    const other = rows[rows.indexOf(row) + (down ? 1 : -1)];
    const [project, task] = rowTask(row);
    const target = other && project && findTask(project, other.dataset.line);
    if (task && target) moveTask(project, task, target, down);
  }

  //: Keys on a task's title: x ticks, Delete takes it out (its Undo is the toast's), arrows move between tasks.
  function taskKeys(event) {
    const arrow = event.key === "ArrowUp" || event.key === "ArrowDown";
    const held = event.target.closest?.(".task-title, .task-grip");
    if (held && event.altKey && arrow) {
      event.preventDefault();
      moveByKey(held.closest(".task-row"), event.key === "ArrowDown");
      return;
    }
    const title = event.target.closest?.(".task-title");
    if (!title || event.ctrlKey || event.metaKey || event.altKey) return;
    if (arrow) {
      event.preventDefault();
      const all = [...$("tasks-list").querySelectorAll(".task-title")];
      all[all.indexOf(title) + (event.key === "ArrowDown" ? 1 : -1)]?.focus();
    } else if (event.key === "x") {
      event.preventDefault();
      title.closest(".task-row").querySelector(".task-check input").click();
    } else if (event.key === "Delete" || event.key === "Backspace") {
      event.preventDefault();
      const [project, task] = rowTask(title.closest(".task-row"));
      if (task) removeTask(project, task);
    }
  }

  //: The list on screen for paper: the same tasks, words and facts as the rows.
  function paperTasks(project, tasks) {
    return tasks.filter((task) => shown(task, project.someday)).map((task) => ({
      text: wikiLinks.words(task.text) || "Untitled task",
      done: task.done,
      facts: [task.priority === "high" ? "High" : task.priority === "low" ? "Low" : "", task.due_at ? reminderDueText(task.due_at) : ""].filter(Boolean),
      children: paperTasks(project, task.children),
    }));
  }

  function printShown() {
    const title = { open: "Tasks", today: "Tasks due today", week: "Tasks due in the next 7 days", overdue: "Tasks overdue", someday: "Tasks for someday", done: "Tasks done" }[tasksView.show];
    const listed = BY_DAY.has(tasksView.show) ? tasksView.projects : arrange(tasksView.projects);
    const projects = listed.map((project) => ({ title: project.title, tasks: paperTasks(project, project.tasks) }));
    return printList("tasks", title, projects.filter((project) => project.tasks.length));
  }

  function initTasksView() {
    if (tasksView.ready || !$("tasks")) return;
    tasksView.ready = true;
    const show = $("tasks-show");
    $("tasks-find").addEventListener("input", (event) => {
      tasksView.find = event.target.value.trim().toLowerCase();
      loadTasks();
    });
    $("tasks-sort").value = prefs.get("tasks-sort", "note");
    $("tasks-sort").addEventListener("change", (event) => {
      prefs.set("tasks-sort", event.target.value);
      loadTasks();
    });
    show.addEventListener("change", () => {
      tasksView.show = show.value;
      tasksView.kept.clear();
      loadTasks();
    });
    $("tasks-new-project").addEventListener("click", () => newProject());
    $("tasks-print").addEventListener("click", () => {
      $("tasks-more-menu").open = false;
      printShown();
    });
    $("tasks-import").addEventListener("click", () => {
      $("tasks-more-menu").open = false;
      revealFeature("set-import-tasks");
    });
    //: New task: the Inbox's add row, whatever the list shows.
    $("tasks-new-task").addEventListener("click", () => {
      if (tasksView.show !== "open") {
        tasksView.show = show.value = "open";
      }
      tasksView.compose = true;
      loadTasks();
    });
    $("tasks-list").addEventListener("keydown", taskKeys);
    //: n anywhere on the tab (shown: `offsetParent`, since another tab hides the page, not this section), when no field has the keys, is a new task.
    document.addEventListener("keydown", (event) => {
      if (event.key !== "n" || event.ctrlKey || event.metaKey || event.altKey || !$("tasks").offsetParent) return;
      if (event.target.closest?.("input, textarea, select, [contenteditable], .modal-overlay")) return;
      event.preventDefault();
      $("tasks-new-task").click();
    });
  }

  //: No global at all: `showNotesSection` loads this module (`ensureModule`) and then fires `tasks:show`, each time the sub-tab is shown.
  document.addEventListener("tasks:show", (event) => {
    tasksView.kept.clear();
    initTasksView();
    event.drawn = loadTasks();
  });
})();
