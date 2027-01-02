// row-select.js: several tasks, goal lines or reminders picked together
// (L-general-4678). Ctrl or Cmd+click picks a row, Shift+click the run to it,
// Ctrl+Space the focused one, and a row's menu has "Select". The bar is the
// selection bar's recipe (`.library-contextbar.selectbar`): Done, Move,
// Delete, each one act with one Undo. Lazy, loaded by the three lists.

(() => {
  const picked = new Set();
  let scope = null;
  let anchor = "";
  let bar = null;

  const tz = () => `tz_offset_minutes=${-new Date().getTimezoneOffset()}`;
  const call = (path, method, body) => apiJson(path, { method, body: body === undefined ? undefined : JSON.stringify(body) });
  const rowsOf = (list) => [...list.querySelectorAll(scope.rows)];

  //: What differs between the three lists: the rows, a row's lasting key, and the three acts.
  const SCOPES = {
    "tasks-list": {
      rows: ".task-row",
      key: (row) => `${row.closest("[data-project]").dataset.project}:${row.dataset.line}:${row.querySelector(".task-title").textContent}`,
      noun: "task",
    },
    "goals-list": {
      rows: ".task-row",
      key: (row) => `${row.closest("[data-goal]").dataset.goal}:${row.dataset.item}`,
      noun: "line",
    },
    "reminder-groups": { rows: "li[data-id]", key: (row) => row.dataset.id, noun: "reminder" },
  };

  const listOf = (node) => node.closest?.(Object.keys(SCOPES).map((id) => `#${id}`).join(","));

  function use(list) {
    if (scope?.list === list) return;
    clear();
    scope = { ...SCOPES[list.id], id: list.id, list };
    //: The list is rebuilt after every write: the marks follow the keys, and keys with no row are dropped.
    scope.watch = new MutationObserver(() => paint(true));
    scope.watch.observe(list, { childList: true, subtree: true });
  }

  function paint(prune = false) {
    if (!scope) return;
    const here = new Set();
    for (const row of rowsOf(scope.list)) {
      const key = scope.key(row);
      here.add(key);
      row.classList.toggle("is-picked", picked.has(key));
    }
    if (prune) for (const key of picked) if (!here.has(key)) picked.delete(key);
    drawBar();
  }

  function clear() {
    picked.clear();
    paint();
    scope?.watch.disconnect();
    bar?.remove();
    bar = null;
    scope = null;
  }

  function toggle(row, range) {
    const rows = rowsOf(scope.list);
    const key = scope.key(row);
    const from = range ? rows.findIndex((one) => scope.key(one) === anchor) : -1;
    if (from >= 0) {
      const to = rows.indexOf(row);
      for (const one of rows.slice(Math.min(from, to), Math.max(from, to) + 1)) picked.add(scope.key(one));
    } else if (!picked.delete(key)) picked.add(key);
    anchor = key;
    paint();
    if (!picked.size) clear();
  }

  function button(label, run, id) {
    const made = document.createElement("button");
    made.type = "button";
    made.className = "ghost small";
    made.id = `row-select-${id}`;
    setLabel(made, label);
    made.addEventListener("click", run);
    return made;
  }

  function drawBar() {
    if (!picked.size) return bar?.classList.add("hidden");
    if (!bar) {
      bar = document.createElement("div");
      bar.className = "library-contextbar selectbar row-selectbar";
      bar.setAttribute("role", "group");
      bar.setAttribute("aria-label", `Actions for the selected ${scope.noun}s`);
      const count = document.createElement("span");
      count.className = "library-selected-count";
      count.setAttribute("aria-live", "polite");
      const all = button("ph:checks Select all", () => {
        for (const row of rowsOf(scope.list)) picked.add(scope.key(row));
        paint();
      }, "all");
      const end = document.createElement("span");
      end.className = "library-contextbar-end";
      end.append(
        button("ph:check Done", () => act("done"), "done"),
        button("ph:arrow-bend-up-right Move", (event) => move(event.currentTarget), "move"),
        button("ph:trash Delete", () => act("delete"), "delete"),
        button("Clear", clear, "clear")
      );
      bar.append(count, all, end);
      scope.list.before(bar);
    }
    bar.classList.remove("hidden");
    bar.firstChild.textContent = `${picked.size} selected`;
  }

  const chosen = () => rowsOf(scope.list).filter((row) => picked.has(scope.key(row)));

  // --- the acts: each returns nothing and leaves one entry on the undo stack --------------------------

  //: A batch of writes and their inverses, run as one act: `steps` are `[do, undo]`; a redo calls `do(true)`.
  async function batch(label, said, steps, reload) {
    const done = [];
    try {
      for (const step of steps) {
        await step[0]();
        done.push(step);
      }
    } catch (error) {
      toast(error.message, true);
    }
    if (!done.length) return reload();
    const back = async () => {
      for (const step of [...done].reverse()) await step[1]();
      await reload();
    };
    const again = async () => {
      for (const step of done) await step[0](true);
      await reload();
    };
    offerUndo(label, said, back, again);
    await reload();
  }

  const reminderStep = {
    done(one) {
      if (one.done) return null;
      if (!one.recurring || one.recurring === "none") return [(again) => call(`/reminders/${one.id}`, "PUT", { done: true, ...(again && { restore: true }) }), () => call(`/reminders/${one.id}`, "PUT", { done: false, restore: true })];
      let rolled = null;
      return [
        async () => {
          if (rolled) return call(`/reminders/${one.id}`, "PUT", { due_at: rolled.due_at, done: rolled.done, restore: true });
          rolled = await call(`/reminders/${one.id}/complete?${tz()}&expected_due_at=${encodeURIComponent(one.due_at)}`, "POST");
        },
        () => call(`/reminders/${one.id}`, "PUT", { due_at: one.due_at, done: false, restore: true }),
      ];
    },
    delete: (one) => [() => call(`/reminders/${one.id}`, "DELETE"), () => call(`/reminders/${one.id}/restore`, "POST")],
    //: A new day at the same time of day.
    move(one, day) {
      const due = new Date(`${day}T00:00:00`);
      const was = parseServerTime(one.due_at);
      due.setHours(was.getHours(), was.getMinutes());
      return [() => call(`/reminders/${one.id}`, "PUT", { due_at: due.toISOString(), restore: true }), () => call(`/reminders/${one.id}`, "PUT", { due_at: one.due_at, restore: true })];
    },
  };

  async function actReminders(kind, to) {
    const ids = new Set(chosen().map((row) => Number(row.dataset.id)));
    const all = (await apiPagedList("/reminders?include_done=true", 200)).filter((one) => ids.has(one.id));
    const steps = all.map((one) => reminderStep[kind](one, to)).filter(Boolean);
    const words = { done: "Completed", delete: "Deleted", move: "Moved" }[kind];
    const n = nounCount(steps.length, "reminder");
    clear();
    await batch(`${words} ${n}`, `${words} ${n}.`, steps, loadReminders);
  }

  const reloadGoals = () => document.dispatchEvent(new CustomEvent("goals:show"));

  async function actGoals(kind, to) {
    const goals = (await apiJson("/goals")).goals;
    const steps = [];
    for (const row of chosen()) {
      const goal = goals.find((one) => String(one.id) === row.closest("[data-goal]").dataset.goal);
      const item = goal?.items.find((one) => String(one.id) === row.dataset.item);
      if (!item) continue;
      const path = `/goals/${goal.id}/items`;
      const take = () => call(`${path}/${item.id}`, "DELETE");
      const putBack = () => call(path, "POST", { text: item.text, done: item.done, id: item.id });
      if (kind === "done" && !item.done) steps.push([() => call(`${path}/${item.id}`, "PATCH", { done: true }), () => call(`${path}/${item.id}`, "PATCH", { done: false })]);
      if (kind === "delete") steps.push([take, putBack]);
      if (kind === "move" && goal.id !== to) {
        let moved = null;
        steps.push([
          async () => {
            const known = new Set(goals.find((one) => one.id === to).items.map((one) => one.id));
            const after = await call(`/goals/${to}/items`, "POST", { text: item.text, done: item.done });
            moved = after.items.filter((one) => !known.has(one.id)).at(-1);
            goals.find((one) => one.id === to).items = after.items;
            await take();
          },
          async () => {
            await call(`/goals/${to}/items/${moved.id}`, "DELETE");
            await putBack();
          },
        ]);
      }
    }
    const words = { done: "Ticked", delete: "Removed", move: "Moved" }[kind];
    const n = nounCount(steps.length, "line");
    clear();
    await batch(`${words} ${n}`, `${words} ${n}.`, steps, async () => reloadGoals());
  }

  //: Tasks are lines of notes: written bottom up, so a line's number holds until its turn, and undone
  //: by putting each note back as it was (the reminders a write moved go with it).
  async function actTasks(kind, to) {
    const list = chosen()
      .map((row) => ({ id: Number(row.closest("[data-project]").dataset.project), line: Number(row.dataset.line), text: row.querySelector(".task-title").textContent, done: row.classList.contains("is-done") }))
      .filter((one) => (kind === "done" ? !one.done : kind !== "move" || one.id !== to))
      .sort((a, b) => a.id - b.id || b.line - a.line);
    if (!list.length) return clear();
    const notes = new Map();
    const reminders = [];
    const note = (saved, id) => notes.set(id, { id, before: { content: notes.get(id)?.before.content ?? saved.before }, after: { content: saved.content } });
    const projects = (await apiJson("/note-tasks")).projects;
    let count = 0;
    try {
      for (const one of list) {
        const task = findLine(projects.find((p) => p.entry_id === one.id)?.tasks || [], one.line);
        if (!task) continue;
        const body = { line: task.line, text: task.text };
        const path = { done: "tick", delete: "delete", move: "to-note" }[kind];
        const extra = kind === "done" ? { done: true } : kind === "move" ? { to_entry: to } : {};
        const saved = await call(`/note-tasks/${one.id}/${path}`, "POST", { ...body, ...extra });
        note(saved, one.id);
        if (saved.to) note(saved.to, saved.to.entry_id);
        reminders.push(...(saved.reminders || []));
        count += 1;
      }
    } catch (error) {
      toast(error.message, true);
    }
    const reload = async () => document.dispatchEvent(new CustomEvent("tasks:show"));
    const words = { done: "Ticked", delete: "Deleted", move: "Moved" }[kind];
    const n = nounCount(count, "task");
    clear();
    if (count) {
      const action = await pushEntriesPutUndo(`${words} ${n}`, [...notes.values()], async (key) => {
        for (const r of reminders) await call(`/reminders/${r.id}`, "PUT", { ...r[key], restore: true });
        await reload();
      });
      offerUndo.shown(action, `${words} ${n}.`);
    }
    await reload();
  }

  const findLine = (tasks, line) => {
    for (const task of tasks) {
      if (task.line === line) return task;
      const under = findLine(task.children || [], line);
      if (under) return under;
    }
    return null;
  };

  const ACTS = { "tasks-list": actTasks, "goals-list": actGoals, "reminder-groups": actReminders };
  const act = (kind, to) => ACTS[scope.id](kind, to);

  //: Where to: a day for reminders, another note for tasks, another list or goal for lines.
  async function move(opener) {
    if (scope.id === "reminder-groups") {
      const day = await promptDialog("Move to which day?", new Date().toLocaleDateString("sv"), { confirmLabel: "Move", type: "date", required: true });
      if (day) await act("move", day);
      return;
    }
    const targets = scope.id === "tasks-list"
      ? (await apiJson("/note-tasks")).projects.map((p) => [p.entry_id, p.title])
      : (await apiJson("/goals")).goals.map((g) => [g.id, g.title]);
    const box = opener.getBoundingClientRect();
    openMenuAtPoint(targets.map(([id, title]) => ({ label: title, run: () => act("move", id) })), "Move to", box.left, box.bottom);
  }

  // --- the doors ---------------------------------------------------------------------------------------

  //: A Shift+click picks rows, never the text between them.
  document.addEventListener("mousedown", (event) => {
    const list = event.shiftKey && listOf(event.target);
    if (list && event.target.closest(SCOPES[list.id].rows) && !event.target.closest("input, textarea")) event.preventDefault();
  }, true);

  document.addEventListener("click", (event) => {
    if (!(event.ctrlKey || event.metaKey || event.shiftKey)) return;
    const list = listOf(event.target);
    const row = list && event.target.closest(SCOPES[list.id].rows);
    if (!row || event.target.closest("a")) return;
    event.preventDefault();
    event.stopPropagation();
    use(list);
    toggle(row, event.shiftKey);
  }, true);

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && picked.size && !event.target.closest?.("input:not([type='checkbox']), textarea, [role='menu']")) return clear();
    if (event.key !== " " || !event.ctrlKey) return;
    const list = listOf(event.target);
    const row = list && event.target.closest(SCOPES[list.id].rows);
    if (!row) return;
    event.preventDefault();
    use(list);
    toggle(row, false);
  }, true);

  //: A list left behind (another tab or sub-tab) lets its picks go.
  window.addEventListener("hashchange", clear);

  //: A row menu's "Select": the phone's door, which has no Ctrl.
  document.addEventListener("rows:select", (event) => {
    const list = listOf(event.detail);
    if (!list) return;
    use(list);
    toggle(event.detail, false);
  });
})();
