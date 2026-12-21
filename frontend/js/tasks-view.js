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
  const tasksView = { show: "open", ready: false, seq: 0 };

  const EMPTY = {
    open: ["ph-check-square", "No open tasks", "A task is a line written as “- [ ] something” in a note. Add a project here, or write one in any note."],
    someday: ["ph-hourglass", "Nothing parked for someday", "Park a task from its menu to keep it out of the open list until you want it."],
    done: ["ph-flag-checkered", "Nothing ticked yet", "A task you tick is kept here, in its note."],
  };

  //: One line of the note written, with its Undo: the note's text before and after are the two bodies.
  async function send(project, path, body, label) {
    const saved = await apiJson(`/note-tasks/${project.entry_id}${path}`, { method: "POST", body: JSON.stringify(body) });
    pushEntriesPutUndo(label, [{ id: project.entry_id, before: { content: saved.before }, after: { content: saved.content } }], loadTasks);
    return saved;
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

  function inView(task, parked) {
    if (tasksView.show === "done") return task.done;
    const someday = parked || task.someday;
    return !task.done && (tasksView.show === "someday" ? someday : !someday);
  }

  function shown(task, parked) {
    return inView(task, parked) || task.children.some((child) => shown(child, parked));
  }

  async function remind(project, task) {
    const said = await promptDialog("When is it due?", "", { confirmLabel: "Set", type: "datetime-local", required: true });
    const due = said ? new Date(said) : null;
    if (!due || Number.isNaN(due.getTime())) return;
    await change(async () => {
      const made = await apiJson("/reminders", { method: "POST", body: JSON.stringify({ text: task.text, due_at: due.toISOString(), entry_id: project.entry_id, priority: "normal", recurring: "none" }) });
      pushBinPairUndo("Set a reminder", `/reminders/${made.id}`, `/reminders/${made.id}/restore`, false, loadTasks);
      toast(`The reminder is set for ${reminderDueText(due)}.`);
    }, "set that reminder");
  }

  async function addUnder(project, task) {
    const text = await promptDialog(`A sub-task of “${task.text}”`, "", { confirmLabel: "Add", required: true });
    if (!text || !text.trim()) return;
    await change(() => send(project, "/add", { text: text.trim(), under_line: task.line, under_text: task.text }, "Added a sub-task"), "add that");
  }

  function taskMenu(project, task) {
    const named = { line: task.line, text: task.text };
    return kebabMenu(
      [
        { label: "ph:plus Add a sub-task", run: () => addUnder(project, task) },
        ...(task.done || task.due_at ? [] : [{ label: "ph:bell Remind me", run: () => remind(project, task) }]),
        ...(task.done ? [] : [task.someday
          ? { label: "ph:arrow-u-up-left Bring back", title: "Back to the open list", run: () => change(() => send(project, "/someday", { ...named, someday: false }, "Brought a task back"), "bring that back") }
          : { label: "ph:hourglass Someday", title: "Park it out of the open list", run: () => change(() => send(project, "/someday", { ...named, someday: true }, "Parked a task"), "park that") }]),
        { label: "ph:note Open the note", run: () => flashEntry(project.entry_id) },
      ],
      `Menu for ${task.text}`
    );
  }

  function taskRow(project, task) {
    const li = document.createElement("li");
    li.className = "task-row";
    li.dataset.line = task.line;
    const line = evidenceSpan("goal-item", "", "div");
    const label = document.createElement("label");
    const box = document.createElement("input");
    box.type = "checkbox";
    box.checked = task.done;
    box.addEventListener("change", () => change(() => send(project, "/tick", { line: task.line, text: task.text, done: box.checked }, box.checked ? "Ticked a task" : "Unticked a task"), "tick that"));
    label.append(box, evidenceSpan("goal-item-text", task.text || "Untitled task"));
    line.append(label);
    if (task.due_at) line.append(evidenceSpan("task-due muted", `Due ${reminderDueText(task.due_at)}`));
    line.append(taskMenu(project, task));
    li.append(line);
    const kids = task.children.filter((child) => shown(child, project.someday));
    if (kids.length) {
      const list = document.createElement("ul");
      list.className = "goal-items task-children";
      list.append(...kids.map((child) => taskRow(project, child)));
      li.append(list);
    }
    return li;
  }

  function addLine(project) {
    const form = document.createElement("form");
    form.className = "goal-add";
    const field = document.createElement("input");
    field.type = "text";
    field.maxLength = 300;
    field.placeholder = "Add a task";
    field.setAttribute("aria-label", `Add a task to ${project.title}`);
    form.append(field);
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      const text = field.value.trim();
      if (!text) return;
      field.value = "";
      change(() => send(project, "/add", { text }, "Added a task"), "add that");
    });
    return form;
  }

  function projectCard(project) {
    const li = document.createElement("li");
    li.className = "goal-card task-project";
    li.dataset.project = project.entry_id;
    const head = evidenceSpan("goal-head", "", "div");
    const title = evidenceSpan("goal-title", "", "h3");
    const open = document.createElement("button");
    open.type = "button";
    open.className = "linklike task-project-open";
    open.title = "Open this note";
    open.textContent = project.title;
    open.addEventListener("click", () => flashEntry(project.entry_id));
    title.append(open);
    head.append(title);
    const counts = project.counts;
    const total = counts.open + counts.done + counts.someday;
    const facts = [`${counts.done} of ${total} done`, counts.someday ? `${counts.someday} for someday` : "", project.someday ? "tagged someday" : ""].filter(Boolean).join(", ");
    const bar = document.createElement("progress");
    bar.className = "goal-bar";
    bar.max = total || 1;
    bar.value = counts.done;
    bar.setAttribute("aria-label", `${project.title}: ${counts.done} of ${total} done`);
    const list = document.createElement("ul");
    list.className = "goal-items";
    list.append(...project.tasks.filter((task) => shown(task, project.someday)).map((task) => taskRow(project, task)));
    li.append(head, evidenceSpan("goal-facts muted", facts, "p"), bar, list, ...(tasksView.show === "open" ? [addLine(project)] : []));
    return li;
  }

  function emptyState() {
    const [glyph, heading, sentence] = EMPTY[tasksView.show];
    const li = document.createElement("li");
    li.className = "empty-state goals-empty";
    const icon = evidenceSpan("empty-icon");
    icon.setAttribute("aria-hidden", "true");
    const mark = document.createElement("i");
    mark.className = `ph ${glyph} ph-lead`;
    icon.appendChild(mark);
    li.append(icon, evidenceSpan("empty-title", heading, "p"), evidenceSpan("", sentence, "p"));
    return li;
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
    //: The list is rebuilt, so the control the person was on is found again by its project and line and refocused.
    const held = document.activeElement;
    const spot = held && list.contains(held) ? { project: held.closest("[data-project]")?.dataset.project, line: held.closest("[data-line]")?.dataset.line, add: !!held.closest(".goal-add") } : null;
    const projects = reply.projects.filter((project) => project.tasks.some((task) => shown(task, project.someday)));
    list.replaceChildren(...projects.map(projectCard));
    if (spot) {
      const card = list.querySelector(`[data-project="${spot.project}"]`);
      (spot.add ? card?.querySelector(".goal-add input") : card?.querySelector(`[data-line="${spot.line}"] input`))?.focus();
    }
    if (!projects.length) list.appendChild(emptyState());
    for (const option of $("tasks-show").options) {
      const count = reply.counts[option.value] || 0;
      const text = count ? `${option.dataset.label} (${count})` : option.dataset.label;
      if (option.textContent !== text) option.textContent = text;
    }
  }

  //: A project is a note: its name is the first line and its first task the first box.
  async function newProject() {
    const name = await promptDialog("Name the project", "", { confirmLabel: "Next", required: true });
    if (!name || !name.trim()) return;
    const first = await promptDialog("Its first task", "", { confirmLabel: "Add", required: true });
    if (!first || !first.trim()) return;
    await change(async () => {
      const made = await apiJson("/entries", { method: "POST", body: JSON.stringify({ content: `# ${name.trim()}\n\n- [ ] ${first.trim().replace(/\s+/g, " ")}`, defer_filing: true }) });
      pushEntryCreateUndo(made, "Added a project");
      toast(`The project “${name.trim()}” is a new note.`);
    }, "add that project");
    $("tasks-list").querySelector(".task-project .goal-add input")?.focus();
  }

  function initTasksView() {
    if (tasksView.ready || !$("tasks")) return;
    tasksView.ready = true;
    const show = $("tasks-show");
    show.addEventListener("change", () => {
      tasksView.show = show.value;
      loadTasks();
    });
    $("tasks-new-project").addEventListener("click", () => newProject());
  }

  //: No global at all: `showNotesSection` loads this module (`ensureModule`) and then fires `tasks:show`, each time the sub-tab is shown.
  document.addEventListener("tasks:show", () => {
    initTasksView();
    loadTasks();
  });
})();
