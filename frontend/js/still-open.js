// still-open.js: Reminders, Still open (L-general-8507): every loose end in the notebook in one list, over
// `GET /still-open`: the unticked tasks, the promises, the questions nobody has answered and the reminders whose time
// has gone. Nothing is kept here: an act on a row goes to the route its kind has always had, through `KINDS` below.
//
// Lazy (`LAZY_MODULES.stillOpen`, with list-kit.js and the drawn check): the Still open tab, the dashboard's widget and
// the address `#/reminders/still-open` bring it.

(() => {
  const PAGE = 50; // of each group; "Show more" adds another
  const MOST = 500; // what one request may ask for
  const view = { kind: "", shown: PAGE, seq: 0, reply: null, ready: false, later: false };

  //: The three groups: its heading, and what it says with nothing in it.
  const GROUPS = [
    ["mine", "ph-user", "Yours to do", "Nothing is waiting on you."],
    ["theirs", "ph-hourglass", "Waiting on somebody", "Nobody owes you anything."],
    ["asked", "ph-question", "Not answered yet", "Every question has an answer."],
  ];

  const part = (tag, className, text = "") => evidenceSpan(className, text, tag);
  const glyph = (name) => {
    const icon = part("i", `ph ${name} ph-lead`);
    icon.setAttribute("aria-hidden", "true");
    return icon;
  };
  const post = (path, body) => apiJson(path, { method: "POST", ...(body ? { body: JSON.stringify(body) } : {}) });
  const zone = () => `?tz_offset_minutes=${-new Date().getTimezoneOffset()}`;
  const putReminder = (id, body) => apiJson(`/reminders/${id}`, { method: "PUT", body: JSON.stringify({ ...body, restore: true }) });
  const keyOf = (row) => `${row.kind}:${row.id}`;

  //: A task's own line, written in its note; the Notes list holds a copy of that note, so it is told.
  const writeTask = async (row, path, more) => {
    const saved = await post(`/note-tasks/${row.entry_id}${path}`, { line: row.line, text: row.what, ...more });
    refreshEntries([row.entry_id]).catch(() => {});
    return saved;
  };
  const word = (path, state) => (row) => post(`${path}/${row.id}`, { state });

  //: **What a tick, and "this no longer matters", do to each kind, and what takes each back** (`undone`, `kept`). The
  //: one place that knows a kind's routes: L-general-8403's one call for "done" replaces these rows when it lands.
  //: A task's tick completes its own reminder on the server; `act` sees to the reminder of every other kind.
  const KINDS = {
    task: {
      done: (row) => writeTask(row, `/tick${zone()}`, { done: true }), undone: (row) => writeTask(row, "/tick", { done: false }),
      drop: (row) => writeTask(row, "/someday", { someday: true }), kept: (row) => writeTask(row, "/someday", { someday: false }),
      dropLabel: "ph:archive-box Move to Someday", dropTitle: "Not now: Tasks keeps it under Someday", dropSaid: (name) => `Moved ${name} to Someday.`,
    },
    promise: {
      done: word("/promises", "done"), undone: word("/promises", "open"),
      //: One written as a task is parked with it, or it would only come back as the task.
      drop: async (row) => (await word("/promises", "dropped")(row), row.box && writeTask(row.box, "/someday", { someday: true })),
      kept: async (row) => (row.box && await writeTask(row.box, "/someday", { someday: false }), word("/promises", "open")(row)),
      dropLabel: "ph:minus-circle Set aside", dropTitle: "Not a promise, or no longer one", dropSaid: (name) => `Set ${name} aside.`,
    },
    question: {
      done: word("/questions", "answered"), undone: word("/questions", "open"), drop: word("/questions", "dropped"), kept: word("/questions", "open"),
      dropLabel: "ph:minus-circle Drop it", dropTitle: "It no longer needs an answer", dropSaid: (name) => `Dropped ${name}.`,
    },
    //: A reminder on its own is the reminder `act` completes or bins.
    reminder: {
      dropLabel: "ph:trash Move to bin", dropTitle: "Restore it from the bin", dropSaid: (name) => `Moved ${name} to the bin.`,
    },
  };

  //: The reminder a row has goes with it: completed by the tick (a repeating one rolls on), binned with a row dropped.
  async function takeReminder(row, verb, saved) {
    if (!row.reminder_id || (row.kind === "task" && verb === "done")) return saved;
    if (verb === "drop") return api(`/reminders/${row.reminder_id}`, { method: "DELETE" });
    return post(`/reminders/${row.reminder_id}/complete${zone()}`);
  }

  async function giveReminderBack(row, verb, saved) {
    if (row.kind === "task" && verb === "done") {
      for (const moved of saved?.reminders || []) await putReminder(moved.id, moved.before);
    } else if (row.reminder_id) {
      await (verb === "drop" ? post(`/reminders/${row.reminder_id}/restore`) : putReminder(row.reminder_id, { due_at: row.due_at, done: false }));
    }
  }

  //: The day a repeating thing is next due, when the tick rolled it on instead of ending it.
  const nextOf = (row, saved) => saved?.next_due || (row.kind !== "task" && saved?.done === false && saved.due_at) || "";

  //: A row done with (`verb` "done") or dropped ("drop"), said in a notice that takes it back.
  async function act(row, verb) {
    const kind = KINDS[row.kind];
    let saved;
    const go = async () => {
      saved = await kind[verb]?.(row);
      saved = await takeReminder(row, verb, saved);
    };
    const back = async () => {
      await kind[verb === "done" ? "undone" : "kept"]?.(row);
      await giveReminderBack(row, verb, saved);
    };
    await go();
    const name = toastName(row.what, `the ${row.kind}`);
    const next = verb === "done" && nextOf(row, saved);
    const said = verb === "drop" ? kind.dropSaid(name) : next ? `Done: ${name}. Next on ${reminderDueText(next)}.` : `Done: ${name}.`;
    offerBack(row, verb === "done" ? "Marked it done" : "Let it go", said, back, go);
  }

  //: Put off is a reminder under the row's own words (`remind_as`): the row waits under Later until its time.
  async function putOff(row, when) {
    const due_at = when.toISOString();
    if (row.reminder_id) {
      await putReminder(row.reminder_id, { due_at });
      offerBack(row, "Put it off", `Put off until ${reminderDueText(when)}.`, () => putReminder(row.reminder_id, { due_at: row.due_at }), () => putReminder(row.reminder_id, { due_at }));
      return;
    }
    const made = await post("/reminders", { text: row.remind_as, due_at, entry_id: row.entry_id, priority: "normal", recurring: "none" });
    offerBack(
      row, "Put it off", `Put off until ${reminderDueText(when)}.`,
      () => api(`/reminders/${made.id}`, { method: "DELETE" }), () => post(`/reminders/${made.id}/restore`),
    );
  }

  async function bringBack(row) {
    const bin = () => api(`/reminders/${row.reminder_id}`, { method: "DELETE" });
    await bin();
    offerBack(row, "Brought it back", "It is back in the list, without its reminder.", () => post(`/reminders/${row.reminder_id}/restore`), bin);
  }

  //: The notice and the undo stack's entry are one act; the row comes back with the focus on it.
  function offerBack(row, label, said, back, again) {
    offerUndo(label, said, () => back().then(() => told(keyOf(row))), () => again().then(() => told()));
  }

  //: Every place that shows what changed: this list, the reminders beside it and the dashboard.
  async function told(back = "") {
    if (view.reply && !$("still-open").classList.contains("hidden")) await load();
    loadReminders();
    renderRemindersWidget.redraw?.();
    if (back) listRefocus(rowNode(back)?.querySelector("input"));
  }

  const nodes = () => [...$("still-open-groups").querySelectorAll(".open-row")];
  const rowNode = (key) => nodes().find((node) => node.dataset.id === key);

  //: One act on one row, from the list: the row leaves at once, the next one has the focus, and a refusal puts it back.
  async function run(row, doing) {
    const at = nodes().findIndex((node) => node.dataset.id === keyOf(row));
    nodes()[at]?.classList.add("is-going");
    try {
      await doing();
    } catch (error) {
      toast(error.message || voiceLine("failed", "change that"), true);
      return load();
    }
    await told();
    const left = nodes();
    (left[Math.min(Math.max(at, 0), left.length - 1)]?.querySelector("input") || $("still-open-tab")).focus({ preventScroll: true });
  }

  async function pickDay(row) {
    const start = presetDate("tomorrow");
    const said = await promptDialog("When should this come back?", toLocalInputValue(start), { confirmLabel: "Put off", type: "datetime-local", required: true });
    const when = said ? new Date(said) : null;
    if (when && !Number.isNaN(when.getTime())) run(row, () => putOff(row, when));
  }

  function openRow(row) {
    if (row.kind === "reminder") return flashReminder(row.id);
    return openNoteAtPassage(row.entry_id, row.quote || row.what);
  }

  async function chooseAnswer(row) {
    const note = await pickEntryDialog("Which note answers it?");
    if (!note) return;
    const send = (state, entry_id = null) => post(`/questions/${row.id}`, { state, entry_id });
    const go = async () => {
      await send("answered", note.id);
      await takeReminder(row, "done");
    };
    run(row, async () => {
      await go();
      offerBack(row, "Marked a question answered", "Marked the question answered.", () => send("open").then(() => giveReminderBack(row, "done")), go);
    });
  }

  function menuFor(row) {
    const off = (label, preset) => ({ label, title: `Comes back ${reminderDueText(presetDate(preset))}`, group: "off", run: () => run(row, () => putOff(row, presetDate(preset))) });
    const items = [
      off("ph:arrow-right Put off to tomorrow", "tomorrow"),
      off("ph:couch Put off to the weekend", "weekend"),
      off("ph:calendar-blank Put off to next week", "nextweek"),
      { label: "ph:calendar-plus Put off to a day", title: "Choose the day and the time", group: "off", run: () => pickDay(row) },
    ];
    if (row.group === "later") items.unshift({ label: "ph:arrow-u-up-left Bring back now", title: "Removes its reminder", group: "back", run: () => run(row, () => bringBack(row)) });
    if (row.kind === "question") items.push({ label: "ph:note Choose the note that answers it", title: "Links the two notes", group: "open", run: () => chooseAnswer(row) });
    items.push({ label: `ph:arrow-square-out ${row.kind === "reminder" ? "Open the reminder" : "Open the note"}`, title: "Go to where it comes from", group: "open", run: () => openRow(row) });
    const kind = KINDS[row.kind];
    items.push({ label: kind.dropLabel, title: kind.dropTitle, group: "drop", danger: row.kind === "reminder", run: () => run(row, () => act(row, "drop")) });
    return items;
  }

  const dayWords = (at) => {
    const year = at.getFullYear() === new Date().getFullYear() ? {} : { year: "numeric" };
    return at.toLocaleDateString(undefined, { day: "numeric", month: "short", ...year });
  };

  //: When: the time that has gone or is coming, else the day in its words, else when a question was asked.
  function whenWords(row) {
    if (row.group === "later") return `Back ${reminderDueText(row.due_at)}`;
    if (row.due_at) return `Was due ${reminderDueText(row.due_at)}`;
    if (row.due) return `${row.late ? "Was due" : "Due"} ${dayWords(new Date(`${row.due}T00:00:00`))}`;
    return row.kind === "question" && row.at ? `Asked ${dayWords(parseServerTime(row.at))}` : "";
  }

  //: The one quiet line under the words: who, when, and the note it stands in.
  function factsOf(row) {
    const line = part("p", "open-facts muted");
    const who = row.person?.replace(/^The /, "the ");
    if (who) line.append(part("span", "", row.side === "theirs" ? `Waiting on ${who}` : `Promised to ${who}`));
    const when = whenWords(row);
    if (when) line.append(part("span", row.late && row.group !== "later" ? "is-late" : "", when));
    if (!when && !row.person && row.kind === "reminder") line.append(part("span", "", "Reminder"));
    if (row.note_title && row.note_title !== row.what) line.append(part("span", "open-note", row.note_title));
    return line;
  }

  function rowOf(row) {
    const li = part("li", "open-row");
    li.dataset.id = keyOf(row);
    li.dataset.swipeRight = "Done";
    const check = listCheck(false, `${row.kind === "question" ? "Answered" : "Done"}: ${row.what}`, () => run(row, () => act(row, "done")));
    check.title = row.kind === "question" ? "Mark it answered" : "Mark it done";
    const words = part("button", "open-what");
    words.type = "button";
    words.title = row.kind === "reminder" ? "Open the reminder" : "Open the note";
    const said = part("span", "");
    renderInlineMarkdown(said, row.what, [], true);
    words.append(said);
    words.addEventListener("click", () => openRow(row));
    const body = part("div", "open-body");
    body.append(words, factsOf(row));
    li.append(check, body);
    if (row.group !== "later") {
      const quick = smallButton("ph:arrow-right", "Put off to tomorrow", () => run(row, () => putOff(row, presetDate("tomorrow"))));
      quick.classList.add("row-quick", "icon-only");
      li.append(quick);
    }
    li.append(kebabMenu(menuFor(row), `Actions for ${row.what}`));
    return li;
  }

  function listOf(rows) {
    const list = part("ul", "open-list");
    list.append(...rows.map(rowOf));
    return list;
  }

  function headOf(id, icon, heading, total) {
    const head = part("h3", "open-head");
    head.id = id;
    head.append(glyph(icon), heading);
    if (total) head.append(part("span", "open-count muted", String(total)));
    return head;
  }

  function groupOf([name, icon, heading, nothing]) {
    const { groups, totals } = view.reply;
    const section = part("section", "open-group");
    const head = headOf(`still-open-${name}`, icon, heading, totals[name]);
    section.setAttribute("aria-labelledby", head.id);
    section.append(head, groups[name].length ? listOf(groups[name]) : part("p", "muted open-nothing", nothing));
    if (name === "mine" && (!view.kind || view.kind === "task")) section.append(addLine());
    if (name === "asked" && groups.asked.length) section.append(lookLine());
    return section;
  }

  //: What is put off stands folded under the three, so a thing sent away is one press from being seen.
  function laterOf() {
    const { groups, totals } = view.reply;
    const fold = part("details", "open-later");
    fold.open = view.later;
    fold.addEventListener("toggle", () => { view.later = fold.open; });
    const summary = part("summary", "fold-summary");
    summary.append("Later", part("span", "open-count muted", String(totals.later)));
    fold.append(summary, listOf(groups.later));
    return fold;
  }

  //: A thing to do that has no note goes where Tasks puts one: under the note headed "Inbox", made with the first.
  async function addTask(field) {
    const text = field.value.trim();
    if (!text) return;
    field.value = "";
    field.dispatchEvent(new Event("input"));
    try {
      const { projects } = await apiJson("/note-tasks", { silent: true });
      const inbox = projects.find((project) => project.title.trim().toLowerCase() === "inbox");
      if (inbox) {
        const saved = await post(`/note-tasks/${inbox.entry_id}/add`, { text });
        pushEntriesPutUndo("Added a task", [{ id: inbox.entry_id, before: { content: saved.before }, after: { content: saved.content } }], () => told());
        refreshEntries([inbox.entry_id]).catch(() => {});
      } else {
        pushEntryCreateUndo(await post("/entries", { content: `# Inbox\n\n- [ ] ${text}`, defer_filing: true }), "Added a task");
      }
    } catch (error) {
      field.value = text;
      field.keepDraft(text);
      return toast(error.message || voiceLine("failed", "add that"), true);
    }
    await told();
    const line = $("still-open-groups").querySelector(".list-add");
    listAddOpen(line);
    line?.scrollIntoView({ block: "nearest" });
  }

  const addLine = () => listAddLine({ label: "Add something to do", ariaLabel: "Something to do", key: "still-open", onSubmit: addTask });

  //: The reading the Questions page runs, for the answers a later note may already hold.
  function lookLine() {
    const button = smallButton("ph:magnifying-glass Look for answers in my notes", "Reads your notes for anything that answers these", async () => {
      const before = view.reply.totals.asked;
      setBusy(button, true, "Reading\u2026");
      const reply = await post("/night/run", { budget: 20000 }).catch((error) => {
        toast(voiceLine("failed", "read for answers", error.message), true);
        return null;
      });
      setBusy(button, false);
      if (!reply) return;
      await load();
      const found = before - view.reply.totals.asked;
      if (reply.paused) toast("Reading is paused in Settings, What it knows about you.", "info");
      else toast(found > 0 ? `Found an answer to ${nounCount(found, "question")}.` : "No new answers in your notes.", "info");
    });
    button.classList.add("open-look");
    return button;
  }

  function nothingAtAll() {
    const list = part("ul", "open-none");
    const empty = listEmpty("ph-check-circle", "Nothing is open", "Tasks, promises, questions and late reminders come here from your notes by themselves.");
    list.append(empty);
    return list;
  }

  function showMore() {
    const button = smallButton("ph:caret-down Show more", "Show the next of each", async () => {
      const had = new Set(nodes().map((node) => node.dataset.id));
      view.shown = Math.min(view.shown + PAGE, MOST);
      await load();
      nodes().find((node) => !had.has(node.dataset.id))?.querySelector("input")?.focus();
    });
    button.classList.add("open-more");
    return button;
  }

  const openCount = ({ kinds }) => Object.values(kinds).reduce((sum, n) => sum + n, 0);

  //: The filter's own words with how many there are of each, and the one line beside the heading.
  function drawHead(reply = view.reply) {
    const { kinds, late } = reply;
    const all = openCount(reply);
    for (const option of $("still-open-kind").options) {
      const count = option.value ? kinds[option.value] : all;
      option.textContent = count ? `${option.dataset.label} (${count})` : option.dataset.label;
    }
    $("still-open-late").textContent = late ? `${late} late` : "";
    const tab = $("still-open-tab");
    tab.querySelector(".seg-count")?.remove();
    if (all) tab.append(part("span", "seg-count", String(all)));
  }

  function draw() {
    const { totals } = view.reply;
    drawHead();
    const root = $("still-open-groups");
    //: With one kind chosen, a group that kind never stands in is not drawn to say it is empty.
    const shown = GROUPS.filter(([name]) => !view.kind || totals[name]);
    const none = !shown.some(([name]) => totals[name]);
    root.classList.toggle("is-one", none || shown.length === 1);
    root.replaceChildren(...(none ? [nothingAtAll(), addLine()] : shown.map(groupOf)));
    if (Math.max(...shown.map(([name]) => totals[name]), 0) > view.shown && view.shown < MOST) root.append(showMore());
    if (totals.later) root.append(laterOf());
  }

  const read = (kind = "", limit = PAGE) => apiJson(`/still-open?limit=${limit}${kind ? `&kind=${kind}` : ""}`, { silent: true });

  async function load() {
    const seq = (view.seq += 1);
    let reply;
    try {
      reply = await read(view.kind, view.shown);
      //: The last of the chosen kind went: everything, not an empty page.
      if (view.kind && !Object.values(reply.totals).some(Boolean)) {
        view.kind = "";
        $("still-open-kind").value = "";
        reply = await read("", view.shown);
      }
    } catch {
      if (seq === view.seq) surfaceFailed($("still-open-groups"), "what is still open", () => load());
      return;
    }
    if (seq !== view.seq) return;
    view.reply = reply;
    draw();
  }

  function init() {
    if (view.ready) return;
    view.ready = true;
    $("still-open-kind").addEventListener("change", (event) => {
      view.kind = event.target.value;
      view.shown = PAGE;
      load();
    });
    //: Up and Down go from row to row, on the control they were pressed on.
    $("still-open-groups").addEventListener("keydown", (event) => {
      if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
      const control = event.target.matches(".open-row input") ? "input" : event.target.matches(".open-what") ? ".open-what" : "";
      if (!control) return;
      const all = nodes().filter((node) => node.offsetParent);
      const next = all[all.indexOf(event.target.closest(".open-row")) + (event.key === "ArrowDown" ? 1 : -1)];
      if (!next) return;
      event.preventDefault();
      next.querySelector(control).focus();
    });
    ensureModule("phoneGestures").then((ok) => ok && initRowSwipe($("still-open-groups"), { right: (li) => li.querySelector("input")?.click() }));
  }

  //: How much waits, on the tab while the reminders stand under it.
  async function count() {
    drawHead(await read("", 1));
  }

  function show() {
    init();
    return load();
  }

  window.stillOpen = { act, count, factsOf, openRow, read, show };
})();
