// tasks-acts.js: Notes, Tasks' acts on a due time (the reminder that says a task's words, and its chips) and on a
// whole project (rename, order, copy, print, delete, and a task moved between two).
// Lazy (lazy-entries.js `LAZY_MODULES.tasksView`), before tasks-view.js, which hands each its doors.

const taskActs = {
  due({ change, loadTasks, part }) {
    async function remind(project, task) {
      //: A day already in its words is offered, at the usual time.
      const said = await promptDialog("When is it due?", task.due_day ? `${task.due_day}T${presetDate.time()}` : "", { confirmLabel: "Set", type: "datetime-local", required: true });
      const due = said ? new Date(said) : null;
      if (!due || Number.isNaN(due.getTime())) return;
      await setDue(project, task, due);
    }

    //: A reminder whose words are the task's is its due time; one press makes it and Undo bins it.
    async function createDue(project, text, due, recurring = "none", priority = "normal") {
      const made = await apiJson("/reminders", { method: "POST", body: JSON.stringify({ text, due_at: due.toISOString(), entry_id: project.entry_id, priority, recurring }) });
      pushBinPairUndo("Set a reminder", `/reminders/${made.id}`, `/reminders/${made.id}/restore`, true, loadTasks);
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

    function dueChip(task) {
      const when = parseServerTime(task.due_at);
      const late = when && when.getTime() < Date.now() && !task.done;
      const chip = part("span", `task-chip task-due${late ? " is-late" : ""}`);
      const glyph = document.createElement("i");
      glyph.className = "ph ph-alarm ph-lead";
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

    return { remind, createDue, setDue, clearDue, moveDue, dueChip, dayChip };
  },

  projects({ view, send, change, loadTasks, zone, order, named, paperTasks, isInbox, INBOX }) {
    //: The cards a task can go into: every other project, and the Inbox even before it has a note.
    function otherProjects(project) {
      const all = view.projects.some(isInbox) ? view.projects : [{ entry_id: null, title: INBOX, tasks: [] }, ...view.projects];
      return all.filter((other) => other.entry_id !== project.entry_id);
    }

    //: One write on the server: the sub-tasks, the marks and the due time go with the task.
    async function moveInto(project, task, target) {
      await change(async () => {
        if (!target.entry_id) {
          const made = await apiJson("/entries", { method: "POST", body: JSON.stringify({ content: `# ${INBOX}`, defer_filing: true }) });
          //: Its own step under the move's: Undo twice takes the new note away too.
          pushEntryCreateUndo(made, "Made the Inbox");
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

    return { otherProjects, moveInto, pickProject, projectMenu };
  },
};
