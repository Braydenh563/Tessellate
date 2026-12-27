// goals-view.js: Notes, Goals (Brief 98), the goals and lists over `/goals`:
// a card each with its progress, its items ticked off in place, an add line
// and a menu (rename, target day, finish, delete with Undo).
//
// Lazy (lazy-entries.js `LAZY_MODULES.goalsView`, with goals-lazy.css), like the
// Questions view: nothing here runs until the Goals sub-tab is shown, which
// hears `goals:show`, which `showNotesSection` fires after `ensureModule("goalsView")`. The agent's `edit_goals` tool writes the same rows.

(() => {
  const goalsView = { kind: "", state: "open", term: "", history: new Map(), ready: false, seq: 0, added: null };
  const TERMS = [["short", "Short term"], ["medium", "Medium term"], ["long", "Long term"], ["someday", "Someday"]];
  const REPEATS = [["daily", "Every day"], ["weekly", "Every week"], ["monthly", "Every month"]];

  const EMPTY = {
    "": ["ph-target", "No goals or lists yet", "A goal has steps you tick off and a progress bar; a list is for shopping, packing or anything you cross off."],
    goal: ["ph-target", "No goals yet", "Add one, then break it into steps."],
    list: ["ph-list-checks", "No lists yet", "Add one, then add its lines."],
    finished: ["ph-flag-checkered", "Nothing open", "What you finished is kept: choose it in the list of what to show."],
    done: ["ph-flag-checkered", "Nothing finished yet", "A goal you finish is kept here."],
  };

  async function send(path, method, body) {
    return apiJson(`/goals${path}`, { method, body: body === undefined ? undefined : JSON.stringify(body) });
  }

  function targetWords(iso) {
    const when = iso ? new Date(`${iso}T00:00:00`) : null;
    return when && !Number.isNaN(when.getTime()) ? when.toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" }) : "";
  }

  //: Every change reloads the list: the server owns progress, and a tick elsewhere (Chat) shows here too.
  async function change(run, failed) {
    try {
      await run();
    } catch (error) {
      toast(error.message || voiceLine("failed", failed), true);
    }
    return loadGoals();
  }

  //: A fixed set of choices for a goal's term or a list's repeat (L-chat-304, L-chat-303, L-ui-modernisation-316): a
  //: submenu of radio rows in the card's own menu, the current one checked, "none" after a rule, one press sets and closes
  //: (it was a modal of five filled buttons that overflowed its card and hid the current term).
  function settingMenu(goal, field, label, title, set, noneLabel) {
    const now = goal[field] || "";
    const pick = (value) => () => (value === now ? undefined : change(() => send(`/${goal.id}`, "PATCH", { [field]: value }), `set that ${field}`));
    return {
      label,
      title,
      items: [
        ...set.map(([value, text]) => ({ label: text, radio: true, current: value === now, group: "set", run: pick(value) })),
        { label: noneLabel, radio: true, current: !now, group: "none", run: pick("") },
      ],
    };
  }

  //: Out of a private space it is sealed no more, so what happened is said, and Undo puts it back.
  async function takeOut(goal) {
    const out = () => send(`/${goal.id}`, "PATCH", { space: "" }).then(loadGoals);
    const back = () => apiJson(`/spaces/${encodeURIComponent(goal.space)}/move`, { method: "POST", body: JSON.stringify({ kind: "goal", ids: [goal.id] }) }).then(loadGoals);
    const from = spacesCache.find((space) => space.id === goal.space);
    try {
      await out();
    } catch (error) {
      return toast(error.message || voiceLine("failed", "take it out"), true);
    }
    offerUndo(`Took a ${goal.kind} out of its space`, `Out of ${from?.name || "its space"}: it shows in every space now${from?.is_private ? ", and is no longer private" : ""}.`, back, out);
  }

  //: A goal may be in a space or in none (L-general-8440): one in none shows in every space.
  function spaceLines(goal) {
    return [
      { label: "ph:stack Move to space…", title: `Move this ${goal.kind} to one space`, run: () => moveThingsToSpace("goal", [goal.id], loadGoals) },
      ...(goal.space ? [{ label: "ph:circle-dashed Take out of its space", title: "It then shows in every space", run: () => takeOut(goal) }] : []),
      ...(goal.is_private ? [{ label: "ph:lock-open Make ordinary", title: "No longer private of its own", run: () => change(() => send(`/${goal.id}`, "PATCH", { private: false }), "make it ordinary") }] : []),
    ];
  }

  //: A repeating list's past periods (`/goals/<id>/history`), shown under its card and hidden by the same menu line.
  async function toggleHistory(goal) {
    if (goalsView.history.has(goal.id)) goalsView.history.delete(goal.id);
    else {
      const body = await send(`/${goal.id}/history`, "GET").catch(() => null);
      if (!body) return toast(voiceLine("failed", "load that history"), true, { action: ["Try again", () => toggleHistory(goal)] });
      goalsView.history.set(goal.id, body.periods);
    }
    return loadGoals();
  }

  function historyBlock(periods) {
    const box = evidenceSpan("goal-history", "", "div");
    if (!periods.length) box.append(evidenceSpan("muted", "Nothing kept yet. A period is kept when the list rolls over.", "p"));
    for (const past of periods) {
      const list = document.createElement("ul");
      list.className = "goal-history-items";
      for (const line of past.items) list.append(evidenceSpan(line.done ? "" : "muted", `${line.done ? "Done" : "Left"}: ${line.text}`, "li"));
      box.append(evidenceSpan("goal-history-head", `${targetWords(past.start)}: ${past.done} of ${past.total} done`, "p"), list);
    }
    return box;
  }

  function goalMenu(goal) {
    const pct = goal.progress;
    return kebabMenu(
      [
        { label: "ph:pencil-simple Rename", run: async () => {
          const title = await promptDialog("Rename it", goal.title, { required: true, mention: true });
          if (title && title.trim() && title !== goal.title) await change(() => send(`/${goal.id}`, "PATCH", { title }), "rename that");
        } },
        ...(goal.kind === "goal" ? [{ label: "ph:calendar-blank Target day", title: "Pick a day or type one, like next Friday", run: async () => {
          const target = await promptDialog("Target day", goal.target_date, { type: "date", leave: null });
          if (target !== null && target !== undefined) await change(() => send(`/${goal.id}`, "PATCH", { target_date: target.trim() }), "set that day");
        } }] : []),
        ...(goal.kind === "goal" ? [settingMenu(goal, "term", "ph:flag Term", "Short, medium, long or someday", TERMS, "No term")] : []),
        ...(goal.kind === "list" ? [settingMenu(goal, "repeat", "ph:repeat Repeat", "Ticks clear at each period and every line stays", REPEATS, "Do not repeat")] : []),
        ...(goal.repeat ? [{ label: `ph:clock-counter-clockwise ${goalsView.history.has(goal.id) ? "Hide history" : "History"}`, title: `${goal.periods} past ${goal.periods === 1 ? "period" : "periods"}`, run: () => toggleHistory(goal) }] : []),
        goal.done_at
          ? { label: "ph:arrow-counter-clockwise Reopen", run: () => setDone(goal, false) }
          : { label: "ph:flag-checkered Finish", title: pct.total && pct.done < pct.total ? `${pct.total - pct.done} left` : "", run: () => setDone(goal, true) },
        ...spaceLines(goal),
        { label: "ph:link Link to…", title: "A note, a document or anything you keep", run: () => linkThing(goal) },
        { label: "ph:arrow-u-up-left Referenced by", title: `What points at this ${goal.kind}`, run: () => referencedBy("goal", goal.id, goal.title) },
        { label: "ph:copy Use again", title: "A new copy with every step unticked", run: () => useAgain(goal) },
        { label: `ph:trash Delete ${goal.kind}`, danger: true, run: () => removeGoal(goal) },
      ],
      `Menu for ${goal.title}`
    );
  }

  //: **Finish and Reopen take Undo** (the owner, 2026-12-06: "I pressed finish on a goal and it
  //: dissappeared but I cant undo or ctrl z it"). A finished goal leaves the Open view for Finished,
  //: so the toast says where it went, and Undo (the toast or Ctrl+Z) sets it back.
  async function setDone(goal, done) {
    const flip = (to) => send(`/${goal.id}`, "PATCH", { done: to }).then(loadGoals).then(() => focusCard(goal.id));
    const ok = await send(`/${goal.id}`, "PATCH", { done }).catch((error) => {
      toast(error.message || voiceLine("failed", done ? "finish that" : "reopen that"), true);
      return null;
    });
    if (!ok) return loadGoals();
    const quiet = done && goal.items?.some((item) => !item.done && item.reminder_id);
    const where = done ? ` It is under Show, Finished.${quiet ? " Reminders for its open steps are off." : ""}` : "";
    offerUndo(done ? `Finished a ${goal.kind}` : `Reopened a ${goal.kind}`, `${done ? "Finished" : "Reopened"} “${goal.title}”.${where}`, () => flip(!done), () => flip(done));
    return loadGoals();
  }

  //: **Use again** (the owner, 2026-12-06: "can I ... reuse them or copy them or have them as like a goals
  //: template"): a new open copy with the same steps, term and repeat, every step unticked and no target day
  //: (an old day would be past). Undo deletes the copy.
  async function useAgain(goal) {
    const make = () => send("", "POST", { title: `${goal.title} (again)`.slice(0, 200), kind: goal.kind, items: (goal.items || []).map((item) => ({ text: item.text })), term: goal.term || "", repeat: goal.repeat || "", space: goal.space, is_private: goal.is_private });
    const copy = await make().catch((error) => {
      toast(error.message || voiceLine("failed", "copy that"), true);
      return null;
    });
    if (!copy) return;
    //: Undo deletes the copy; Redo takes it out of the bin.
    offerUndo(`Copied a ${goal.kind}`, `Made “${copy.title}”, every step unticked.`, () => send(`/${copy.id}`, "DELETE").then(loadGoals), () => apiJson(`/bin/goal/${copy.id}/restore`, { method: "POST" }).then(loadGoals));
    showKind(goal.kind, goal.term);
    await loadGoals();
  }

  //: What was just made is open, so a Finished view, a Goals or Lists filter of the other kind or another term would hide it:
  //: the filter in the way goes back to All (there is no "open" option: `value = "open"` left Show blank, measured 2026-12-06).
  function showKind(kind, term = "") {
    if (goalsView.state === "done" || (goalsView.kind && goalsView.kind !== kind)) {
      $("goals-show").value = goalsView.kind = "";
      goalsView.state = "open";
    }
    if (goalsView.term && goalsView.term !== (term || "none")) $("goals-term").value = goalsView.term = "";
  }

  async function removeGoal(goal) {
    const gone = await send(`/${goal.id}`, "DELETE").catch((error) => {
      toast(error.message || voiceLine("failed", "delete that"), true);
      return null;
    });
    if (!gone) return;
    //: Out of the bin whole, in its place: its steps, its history and its notes (L-general-3330).
    const back = () => apiJson(`/bin/goal/${goal.id}/restore`, { method: "POST" }).then(loadGoals).then(() => focusCard(goal.id));
    const redo = () => send(`/${goal.id}`, "DELETE").then(loadGoals);
    const along = gone.reminders ? ` and its ${gone.reminders === 1 ? "reminder" : `${gone.reminders} reminders`}` : "";
    const said = `Moved ${toastName(gone.title, `the ${gone.kind}`)}${along} to the bin.`;
    offerUndo(`Deleted a ${gone.kind}`, said, back, redo, { also: GO_TO_BIN });
    await loadGoals();
  }

  //: One press takes a step out, so it takes one to put it back: the same step, in its place (its id is given back).
  async function removeItem(goal, item) {
    const path = `/${goal.id}/items`;
    await change(async () => {
      const gone = await send(`${path}/${item.id}`, "DELETE");
      const step = { text: gone.text, done: gone.done, id: gone.id, links: gone.links, reminder_id: gone.reminder_id };
      const shown = () => $("goals-list").querySelector(`[data-goal="${goal.id}"] [data-item="${gone.id}"] input`);
      const back = () => send(path, "POST", step).then(loadGoals).then(() => listRefocus(shown()));
      offerUndo(`Removed a ${goal.kind === "goal" ? "step" : "line"}`, `Removed “${gone.text}”${gone.reminder_id ? " and its reminder" : ""}.`, back, () => send(`${path}/${gone.id}`, "DELETE").then(loadGoals));
    }, "remove that");
  }

  //: **What a goal or a step is about** (L-chat-279, L-general-5404): anything kept here, chosen in the one picker, each a chip that
  //: opens it. The picker's names for a kind, where they are not the thing's own.
  const LINK_KINDS = { link: "bookmark", meeting: "note", upload: "image" };

  async function linkThing(goal, item = null) {
    const on = item ? item.text : goal.title;
    const chosen = await pickLibraryItemDialog(`Link “${clipText(on, 40)}” to…`, { all: true });
    if (!chosen) return;
    const link = { kind: LINK_KINDS[chosen.kind] || chosen.kind, id: Number(chosen.id), title: chosen.label, item_id: item?.id ?? null };
    await change(async () => {
      const { linked } = await joinThing(goal, link);
      if (linked) offerUndo("Linked to a goal", `Linked to ${toastName(link.title, "it")}.`, () => partThing(goal, link).then(loadGoals), () => joinThing(goal, link).then(loadGoals));
      else toast("That is linked already.");
    }, "link that");
  }

  const joinThing = (goal, { kind, id, item_id }) => send(`/${goal.id}/links`, "POST", { kind, id, item_id });
  const partThing = (goal, { kind, id, item_id }) => send(`/${goal.id}/links/${kind}/${id}${item_id == null ? "" : `?item_id=${item_id}`}`, "DELETE");

  function linkedRow(goal, item = null) {
    const links = (goal.linked || []).filter((link) => link.item_id === (item?.id ?? null));
    if (!links.length) return [];
    const row = evidenceSpan("goal-links", "", "div");
    for (const link of links) {
      const name = link.title || "Untitled";
      const linked = chip(`${thingIcon(link.kind)} ${clipText(name, 36)}`, "link", () => openThing(link.kind, link.id));
      linked.title = `Open the ${thingKind(link.kind).one} “${name}”`;
      const off = evidenceSpan("unlink");
      setLabel(off, "ph:x");
      off.title = "Unlink it";
      off.setAttribute("aria-label", `Unlink ${name}`);
      off.addEventListener("click", (event) => {
        event.stopPropagation();
        change(async () => {
          await partThing(goal, link);
          offerUndo("Unlinked from a goal", `Unlinked ${toastName(name, "it")}.`, () => joinThing(goal, link).then(loadGoals), () => partThing(goal, link).then(loadGoals));
        }, "unlink that");
      });
      makeUnlinkAccessible(off);
      linked.append(off);
      row.append(linked);
    }
    return [row];
  }

  const focusCard = (id) => listRefocus($("goals-list").querySelector(`[data-goal="${id}"] button`));

  //: A step is the Tasks row (list-kit.js's drawn check, `.task-row`), its words a label for the box, its remove in the row's hover actions.
  //: **A day the words name is offered, never taken** (L-general-4705): one press makes it the target or the reminder.
  function dayOffer(iso, verb, run) {
    const day = clockOptions.day(new Date(`${iso}T00:00:00`), { day: "numeric", month: "short" });
    const chip = smallButton(`ph:calendar-plus ${day}`, `${verb} on ${day}`, run);
    chip.classList.add("goal-day-offer");
    return chip;
  }

  //: A step's reminder is a task's due time: the same chip, moved and cleared the same way (tasks-acts.js).
  const due = taskActs.due({ change, loadTasks: loadGoals, part: (tag, className, text = "") => evidenceSpan(className, text, tag) });

  //: `at` is given by a day the words name, at nine that day as Remind me on a task offers it; without it, it is asked.
  const askWhen = (item, shown, options) =>
    promptDialog(`When to remind you of “${clipText(item.text, 40)}”?`, shown, { confirmLabel: "Set", type: "datetime-local", ...options });

  async function remindStep(goal, item, at = null) {
    const offered = item.day ? `${item.day}T${presetDate.time()}` : "";
    const when = at || new Date((await askWhen(item, offered, { required: true })) || NaN);
    if (Number.isNaN(when.getTime())) return;
    await change(async () => {
      const { id } = await send(`/${goal.id}/items/${item.id}/remind`, "POST", { due_at: when.toISOString() });
      const action = await pushBinPairUndo("Set a reminder", `/reminders/${id}`, `/reminders/${id}/restore`, true, loadGoals);
      offerUndo.shown(action, `The reminder is set for ${reminderDueText(when)}.`);
    }, "set that reminder");
  }

  //: The chip opens its time; emptied, the reminder is taken off.
  async function changeDue(item) {
    const said = await askWhen(item, toLocalInputValue(parseServerTime(item.due_at)), { leave: null, note: "Clear it to take the reminder off." });
    if (said === null) return;
    const when = new Date(said || NaN);
    if (Number.isNaN(when.getTime())) await due.clearDue(item);
    else await due.moveDue(item, when);
  }

  function stepDue(goal, item) {
    if (item.day) return [dayOffer(item.day, "Remind me", () => remindStep(goal, item, new Date(`${item.day}T${presetDate.time()}`)))];
    if (!item.due_at) return [];
    const chip = due.dueChip(item);
    const button = evidenceSpan(`${chip.className} goal-step-due`, "", "button");
    button.type = "button";
    button.title = "Change or clear this reminder";
    button.setAttribute("aria-label", `Reminder of “${item.text}”: ${chip.textContent}`);
    button.append(...chip.childNodes);
    button.addEventListener("click", () => changeDue(item));
    return [button];
  }

  async function takeTarget(goal) {
    const put = (target_date) => send(`/${goal.id}`, "PATCH", { target_date });
    await change(async () => {
      await put(goal.title_day);
      const action = await pushUndo("Set a target day", () => put("").then(loadGoals), () => put(goal.title_day).then(loadGoals));
      offerUndo.shown(action, `The target day is ${targetWords(goal.title_day)}.`);
    }, "set that day");
  }

  function itemRow(goal, item) {
    const li = document.createElement("li");
    li.className = `task-row${item.done ? " is-done" : ""}`;
    li.dataset.item = item.id;
    const line = evidenceSpan("task-line", "", "div");
    const id = `goal-step-${goal.id}-${item.id}`;
    const check = listCheck(item.done, `Done: ${item.text}`, (box) => change(() => send(`/${goal.id}/items/${item.id}`, "PATCH", { done: box.checked }), "tick that"), id);
    //: The words edit in place; only the box ticks (L-general-4681, -4682).
    const text = evidenceSpan("task-title", wikiLinks.words(item.text), "button");
    text.type = "button";
    text.title = "Edit this line";
    text.addEventListener("click", () => renameItem(goal, item, text));
    const drop = smallButton("ph:x", `Remove “${item.text}”`, () => removeItem(goal, item));
    drop.classList.add("quiet");
    const actions = evidenceSpan("task-actions");
    const rings = goal.kind === "goal" && !goal.done_at && !item.done && !item.due_at;
    const menu = kebabMenu(
      [
        ...(rings ? [{ label: "ph:alarm Remind me", title: "Pick a day and a time", run: () => remindStep(goal, item) }] : []),
        { label: "ph:link Link to…", title: "A note, a document or anything you keep", run: () => linkThing(goal, item) },
        { label: "ph:pencil-simple Edit words", title: "Or press the words", run: () => renameItem(goal, item, text) },
      ],
      `Menu for “${item.text}”`
    );
    actions.append(menu, drop);
    line.append(check, text, ...stepDue(goal, item), actions);
    li.append(line, ...linkedRow(goal, item));
    return li;
  }

  //: Enter or leaving the field saves, Escape keeps the old words; an emptied field keeps them too (the cross removes).
  function renameItem(goal, item, words) {
    const field = document.createElement("input");
    field.type = "text";
    field.className = "task-title task-rename";
    field.maxLength = 300;
    field.value = item.text;
    field.dataset.mention = "";
    field.setAttribute("aria-label", `Words of “${item.text}”`);
    let done = false;
    const finish = async (keep, refocus) => {
      if (done) return;
      done = true;
      const next = field.value.trim();
      if (!keep || !next || next === item.text) {
        field.replaceWith(words);
        if (refocus) words.focus();
        return;
      }
      const put = (text) => () => send(`/${goal.id}/items/${item.id}`, "PATCH", { text }).then(loadGoals);
      await change(async () => {
        await send(`/${goal.id}/items/${item.id}`, "PATCH", { text: next });
        offerUndo(`Renamed a ${goal.kind === "goal" ? "step" : "line"}`, `Renamed to “${next}”.`, put(item.text), put(next));
      }, "rename that");
      if (refocus) listRefocus($("goals-list").querySelector(`[data-goal="${goal.id}"] [data-item="${item.id}"] .task-title`));
    };
    field.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" && event.key !== "Escape") return;
      event.preventDefault();
      event.stopPropagation();
      finish(event.key === "Enter", true);
    });
    field.addEventListener("blur", () => finish(true, false));
    words.replaceWith(field);
    field.focus();
    field.select();
  }

  //: One item per pasted line, one Undo for the lot (L-general-4676).
  async function addLines(goal, lines) {
    const path = `/${goal.id}/items`;
    await change(async () => {
      const known = new Set(goal.items.map((item) => item.id));
      let made = [];
      for (const text of lines) {
        const after = await send(path, "POST", { text });
        made = (after.items || []).filter((item) => !known.has(item.id));
      }
      const back = async () => {
        for (const item of made) await send(`${path}/${item.id}`, "DELETE");
        await loadGoals();
      };
      const again = async () => {
        for (const item of made) await send(path, "POST", { text: item.text, id: item.id });
        await loadGoals();
      };
      const said = `Added ${nounCount(lines.length, goal.kind === "goal" ? "step" : "line")}`;
      offerUndo(said, `${said}.`, back, again);
    }, "add those");
  }


  function addLine(goal) {
    const label = goal.kind === "goal" ? "Add a step" : "Add a line";
    return listAddLine({
      label,
      ariaLabel: `Add to ${goal.title}`,
      key: `goal-${goal.id}`,
      onLines: (lines) => addLines(goal, lines),
      onSubmit: (field) => {
        const text = field.value.trim();
        if (!text) return;
        field.value = "";
        goalsView.added = goal.id;
        field.keepDraft("");
        change(() => send(`/${goal.id}/items`, "POST", { text }).catch((error) => {
          field.keepDraft(text);
          throw error;
        }), "add that");
      },
    });
  }

  //: Said under All spaces only, as a note's card says it: inside one space it is that one, or none.
  function spaceName(goal) {
    return goal.space && activeSpaceId() === SPACE_ALL && spacesCache.find((space) => space.id === goal.space)?.name;
  }

  //: The space a new goal starts in: the one you are in, or none under All spaces.
  function fillSpaces() {
    const select = $("goal-new-space");
    const inside = activeSpaceId() === SPACE_ALL ? "" : activeSpaceId();
    select.replaceChildren(new Option("No space (shows in all)", ""), ...spacesCache.map((space) => new Option(space.is_private ? `${space.name} (private)` : space.name, space.id)));
    select.value = inside;
  }

  function goalCard(goal) {
    const li = document.createElement("li");
    li.className = "goal-card";
    li.dataset.goal = goal.id;
    const icon = document.createElement("i");
    icon.className = `ph ${goal.kind === "goal" ? "ph-target" : "ph-list-checks"}`;
    icon.setAttribute("aria-hidden", "true");
    const { total, done, percent } = goal.progress;
    //: A day already gone on an open goal is said, not just shown as a date.
    const late = goal.target_date && !goal.done_at && goal.target_date < new Date().toLocaleDateString("sv");
    const day = goal.target_date && evidenceSpan(late ? "goal-late" : "", late ? `Was due ${targetWords(goal.target_date)}` : `By ${targetWords(goal.target_date)}`);
    const facts = [total ? `${done} of ${total} done` : "Nothing in it yet", day, goal.term && (goal.term === "someday" ? "Someday" : TERMS.find(([value]) => value === goal.term)[1]), goal.repeat && `Repeats ${goal.repeat}`, goal.done_at && "Finished", spaceName(goal)].filter(Boolean);
    const bar = total ? [100, percent, `${goal.title}: ${done} of ${total} done`] : null;
    const head = listHead({ lead: icon, title: wikiLinks.words(goal.title), facts, bar, menu: goalMenu(goal) });
    const list = document.createElement("ul");
    list.className = "goal-items task-items";
    for (const item of goal.items) list.appendChild(itemRow(goal, item));
    li.append(head, ...(goal.title_day ? [dayOffer(goal.title_day, "Set the target day", () => takeTarget(goal))] : []), ...linkedRow(goal), list, addLine(goal), ...(goalsView.history.has(goal.id) ? [historyBlock(goalsView.history.get(goal.id))] : []));
    return li;
  }

  //: No button: both creators are in the dock over it (DESIGN.md, "At rest": a thing is said once).
  function emptyState(key) {
    return listEmpty(...(EMPTY[key] || EMPTY[""]));
  }

  function refocus(list, spot) {
    const card = list.querySelector(`[data-goal="${spot.goal}"]`);
    if (!card) return;
    if (spot.add) return listAddOpen(card.querySelector(".list-add"));
    //: A step taken out leaves the focus on the last one, else on the add line, never nowhere.
    (card.querySelector(`[data-item="${spot.item}"] input`) || [...card.querySelectorAll("[data-item] input")].at(-1) || card.querySelector(".list-add-open"))?.focus();
  }

  //: The step just added from a card's line is the card's last item.
  function revealNewItem(list) {
    if (!goalsView.added) return;
    nearestScrollParent.revealAdded([...list.querySelectorAll(`[data-goal="${goalsView.added}"] [data-item]`)].at(-1));
    goalsView.added = null;
  }

  async function loadGoals() {
    const list = $("goals-list");
    if (!list) return;
    const seq = ++goalsView.seq;
    const finished = goalsView.state === "done";
    let reply;
    const asked = apiJson(`/goals?state=${goalsView.state}${goalsView.kind ? `&kind=${goalsView.kind}` : ""}${goalsView.term ? `&term=${goalsView.term}` : ""}`, { silent: true });
    showSkeletons(list, 3, "li", asked);
    try {
      reply = await asked;
    } catch {
      surfaceFailed(list, "your goals", () => loadGoals());
      return;
    }
    if (seq !== goalsView.seq) return;
    //: The list is rebuilt, so the control the person was on (a tick box, an add line) is found again by its goal and item and refocused.
    const held = document.activeElement;
    const spot = held && list.contains(held) ? { goal: held.closest("[data-goal]")?.dataset.goal, item: held.closest("[data-item]")?.dataset.item, add: !!held.closest(".list-add-form") } : null;
    list.replaceChildren(...reply.goals.map(goalCard));
    if (spot) refocus(list, spot);
    revealNewItem(list);
    if (!reply.goals.length) list.appendChild(emptyState(finished ? "done" : goalsView.kind || (reply.finished ? "finished" : "")));
    const counts = reply.counts || {};
    for (const option of $("goals-show").options) {
      const count = option.value === "goal" || option.value === "list" ? counts[option.value] : option.value === "" ? (counts.goal || 0) + (counts.list || 0) : 0;
      const text = count ? `${option.dataset.label} (${count})` : option.dataset.label;
      if (option.textContent !== text) option.textContent = text;
    }
  }

  async function makeOne(kind) {
    if (kind === "goal") return newGoalDialog();
    const title = await promptDialog("Name the list", "", { confirmLabel: "Add", mention: true });
    if (!title || !title.trim()) return;
    showKind(kind);
    await change(() => send("", "POST", { title: title.trim(), kind }), `add that ${kind}`);
    listAddOpen($("goals-list").querySelector(".goal-card .list-add"));
  }

  //: A goal's first steps are rows of one text field and a remove button; Enter on a filled step adds the next row, on an empty one it creates the goal.
  function addStepRow(text = "") {
    const row = document.createElement("div");
    row.className = "goal-new-step";
    const input = document.createElement("input");
    input.type = "text";
    input.maxLength = 300;
    input.value = text;
    input.autocomplete = "off";
    input.dataset.mention = "";
    input.setAttribute("aria-label", `Step ${$("goal-new-steps").children.length + 1}`);
    input.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" || !input.value.trim()) return;
      event.preventDefault();
      addStepRow();
    });
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "icon-only ghost small";
    remove.title = "Remove step";
    remove.setAttribute("aria-label", "Remove step");
    remove.innerHTML = '<i class="ph ph-x" aria-hidden="true"></i>';
    remove.addEventListener("click", () => {
      row.remove();
      [...$("goal-new-steps").children].forEach((r, i) => r.querySelector("input").setAttribute("aria-label", `Step ${i + 1}`));
      $("goal-new-add-step").focus();
    });
    row.append(input, remove);
    $("goal-new-steps").appendChild(row);
    nearestScrollParent.revealAdded(row, input);
  }

  //: New goal (the owner, 2026-12-13): a sheet with the name, an optional term and target day and first steps. Repeat is a list's, so it is not here.
  function newGoalDialog() {
    surfaceBuild("goalNew");
    const dialog = $("goal-new-dialog");
    const form = $("goal-new-form");
    if (!form.dataset.wired) {
      form.dataset.wired = "1";
      $("goal-new-add-step").addEventListener("click", () => addStepRow());
      form.addEventListener("submit", async (event) => {
        event.preventDefault();
        const title = $("goal-new-name").value.trim();
        if (!title) {
          $("goal-new-error").textContent = "Type a name first";
          $("goal-new-name").focus();
          return;
        }
        const items = [...$("goal-new-steps").querySelectorAll("input")].map((i) => i.value.trim()).filter(Boolean).map((text) => ({ text }));
        //: Closed only once it is kept: a save that failed threw the name and its steps away with the dialog.
        if (form.dataset.saving) return;
        form.dataset.saving = "1";
        const made = await send("", "POST", { title, kind: "goal", term: $("goal-new-term").value, target_date: $("goal-new-date").value, space: $("goal-new-space").value, items }).catch((error) => {
          $("goal-new-error").textContent = error.message || voiceLine("failed", "add that goal");
        });
        delete form.dataset.saving;
        if (!made) return;
        dialog.close();
        showKind("goal", made.term);
        await loadGoals();
        listAddOpen($("goals-list").querySelector(".goal-card .list-add"));
      });
    }
    form.reset();
    fillSpaces();
    $("goal-new-steps").replaceChildren();
    $("goal-new-error").textContent = "";
    dialog.showModal();
    $("goal-new-name").focus();
  }

  function initGoalsView() {
    if (goalsView.ready || !$("goals")) return;
    goalsView.ready = true;
    //: The page is called what its tab is called, read from the tab (L-ui-modernisation-6962).
    $("goals-heading").textContent = document.querySelector('#notes-subtabs [data-section="goals"]').textContent;
    const show = $("goals-show");
    show.addEventListener("change", () => {
      goalsView.state = show.value === "done" ? "done" : "open";
      goalsView.kind = show.value === "goal" || show.value === "list" ? show.value : "";
      loadGoals();
    });
    $("goals-term").addEventListener("change", () => {
      goalsView.term = $("goals-term").value;
      loadGoals();
    });
    $("goals-new-goal").addEventListener("click", () => makeOne("goal"));
    $("goals-new-list").addEventListener("click", () => makeOne("list"));
  }

  //: No global at all: `showNotesSection` loads this module (`ensureModule`) and then fires `goals:show`, each time the sub-tab is shown.
  document.addEventListener("goals:show", (event) => {
    initGoalsView();
    event.drawn = loadGoals();
  });
})();
