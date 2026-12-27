// meetings-page.js: a meeting as a page (L-general-8509): the agenda with its times, the notes of each point, what was
// decided and who does what. Classic script, wrapped; loads after meetings-page-model.js. The note stays ordinary
// markdown (`entry/meeting_page.py` reads and writes it).
(() => {
  const kit = window.MeetingsKit;
  const el = (tag, className = "", text = "") => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  };

  // --- the pieces of the page -----------------------------------------------------------------------------------
  //: Words that turn into a field when pressed; Enter or leaving keeps them, Escape puts them back.
  function editInPlace(s, button, value, label, keep) {
    const input = el("input", "mp-edit");
    input.value = value;
    input.setAttribute("aria-label", label);
    let done = false;
    const end = (save) => {
      if (done) return;
      done = true;
      s.editing = s.editDirty = null;
      const said = input.value.trim();
      input.replaceWith(button);
      if (save && said !== value) keep(said);
      else if (!save) button.focus();
    };
    input.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" || event.isComposing) return;
      event.preventDefault();
      end(true);
      button.focus();
    });
    input.addEventListener("blur", () => end(true));
    s.editing = (save = false) => end(save);
    s.editDirty = () => input.value.trim() !== value;
    button.replaceWith(input);
    input.focus();
    input.select();
  }

  Object.assign(kit.page, { el, editInPlace });
})();

  //: A first Escape in an add box with words adds them and stays. On the window, ahead of the sheet's own listener.
  window.addEventListener("keydown", (event) => {
    const input = event.target;
    if (event.key !== "Escape" || event.isComposing || !input.commit || !input.value.trim()) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    input.commit();
  }, true);

(() => {
  const kit = window.MeetingsKit;
  const { el } = kit.page;
  //: A field that adds a line on Enter; several pasted lines are one each. **Words left in it are meant** (L-general-12002:
  //: Finish dropped them): leaving the field, or the page, adds them, and until then `draft` keeps them over a reload.
  function addField(label, placeholder, add, draft = { get: () => "", set() {} }) {
    const input = el("input", "mp-add");
    input.type = "text";
    input.maxLength = 300;
    input.enterKeyHint = "enter";
    input.autocomplete = "off";
    input.placeholder = placeholder;
    input.setAttribute("aria-label", label);
    input.value = draft.get();
    let queue = Promise.resolve();
    let later = 0;
    const put = (text) => (queue = queue.then(() => add(text)).then(() => draft.set(input.value), () => (input.value ||= text)));
    input.commit = () => {
      clearTimeout(later);
      const said = input.value.trim();
      input.value = "";
      return said ? put(said) : queue;
    };
    input.addEventListener("input", () => draft.set(input.value));
    input.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" || event.isComposing) return;
      event.preventDefault();
      input.commit();
    });
    input.addEventListener("blur", (event) => {
      //: Not when the window itself lost the focus. A press on something else lands before the rows are drawn again.
      if (document.activeElement === input) return;
      if (event.relatedTarget) later = setTimeout(input.commit, 250);
      else input.commit();
    });
    input.addEventListener("paste", (event) => {
      //: A pasted bullet, number or task box is not part of the point.
      const words = (line) => mdList.task(line)?.[2] ?? line.replace(/^\s*(?:[-*+]|\d{1,3}[.)])\s+/, "");
      const pasted = event.clipboardData?.getData("text/plain") || "";
      const lines = pasted.split(/\r?\n/).map((line) => words(line).trim()).filter(Boolean);
      if (lines.length < 2 || input.value) return;
      event.preventDefault();
      lines.forEach(put);
    });
    return input;
  }

  const iconButton = (icon, label, run) => {
    const button = smallButton(icon, label, run);
    button.classList.add("icon-only", "mp-remove");
    button.setAttribute("aria-label", label);
    return button;
  };

  //: `! ` at the start of a line is a decision and `[] ` an action; on Enter the line leaves the notes.
  function typedMark(line) {
    const found = /^[ \t]*(!|\[ ?\])[ \t]+(.*\S)[ \t]*$/.exec(line);
    return found ? { part: found[1] === "!" ? "decisions" : "actions", text: found[2] } : null;
  }

  //: The app's drawn check (list-kit.js), `at` naming it for the caret after a redraw.
  function tickBox(item, at, run) {
    const tick = listCheck(Boolean(item.done), `Done: ${item.text}`, (box) => run(box.checked));
    tick.firstChild.dataset.at = at;
    return tick;
  }
  Object.assign(kit.page, { addField, iconButton, typedMark, tickBox });
})();

(() => {
  const kit = window.MeetingsKit;
  const { el, editInPlace, tickBox, clockRead, clockWrite, clockMove, act, edit, removeItem, movePoint, tickPoint } = kit.page;
  const renameTo = (s, { text: was }, text) => text && act(s, "Renamed a point", edit("agenda", was, { text }), edit("agenda", text, { text: was }));

  //: "took 12 min" once timed, else what was planned, else a place to say it.
  function minutesSaid(point) {
    if (point.took !== null && point.took !== undefined) return `took ${point.took} min`;
    return point.minutes !== null && point.minutes !== undefined ? `${point.minutes} min` : "add time";
  }

  function pointRow(s, point, at, clock) {
    const li = el("li", "mp-point");
    li.draggable = true;
    li.classList.toggle("is-done", Boolean(point.done));
    li.classList.toggle("is-current", clock?.at === at);
    if (s.sel === at) li.setAttribute("aria-current", "true");
    const tick = tickBox(point, `tick-${at}`, (done) => tickPoint(s, at, done));
    const words = el("button", "mp-words", point.text);
    words.type = "button";
    words.dataset.at = `point-${at}`;
    const rename = () => editInPlace(s, words, point.text, "Point", (text) => renameTo(s, point, text));
    //: The first press chooses the point, a second edits its words (as F2 does).
    words.addEventListener("click", () => {
      if (s.sel === at) return rename();
      choose(s, at);
    });
    words.addEventListener("keydown", (event) => {
      if (event.key === "F2") rename();
      else if (event.altKey && (event.key === "ArrowUp" || event.key === "ArrowDown")) {
        event.preventDefault();
        const to = at + (event.key === "ArrowUp" ? -1 : 1);
        movePoint(s, at, to).then(() => s.draw?.focus(`point-${to}`));
      }
    });
    const minutes = el("button", "mp-minutes muted", minutesSaid(point));
    minutes.type = "button";
    minutes.classList.toggle("mp-unset", point.minutes === null && !point.took);
    minutes.setAttribute("aria-label", `Minutes for ${point.text}`);
    minutes.addEventListener("click", () => editInPlace(s, minutes, String(point.minutes ?? ""), "Minutes", (said) => {
      const value = /^\d{1,4}/.test(said) ? parseInt(said, 10) : null;
      return act(s, "Changed a time", edit("agenda", point.text, { minutes: value }), edit("agenda", point.text, { minutes: point.minutes }));
    }));
    const menu = kebabMenu([
      { label: "ph:pencil-simple Rename", title: "Edit the words of this point", run: rename },
      { label: "ph:arrow-up Move up", title: "Earlier in the meeting (Alt and Up)", run: () => movePoint(s, at, at - 1) },
      { label: "ph:arrow-down Move down", title: "Later in the meeting (Alt and Down)", run: () => movePoint(s, at, at + 1) },
      { label: "ph:trash Remove", title: "Remove the point, keep its notes", run: () => removeItem(s, "agenda", point, "point") },
    ], `Point actions: ${point.text}`);
    li.addEventListener("dragstart", (event) => {
      s.dragged = at;
      event.dataTransfer.setData("text/plain", point.text);
    });
    li.addEventListener("dragover", (event) => s.dragged !== undefined && event.preventDefault());
    li.addEventListener("drop", (event) => {
      event.preventDefault();
      if (s.dragged !== undefined) movePoint(s, s.dragged, at);
    });
    li.addEventListener("dragend", () => (s.dragged = undefined));
    li.append(tick, words, minutes, menu);
    return li;
  }

  function choose(s, at) {
    s.sel = at;
    const clock = clockRead(s.id);
    if (clock && at >= 0 && !s.model.agenda[at].done) clockWrite(s.id, clockMove(clock, at));
    s.draw.all();
    s.draw.focus(`point-${at}`);
    //: In one column the notes are under the list, out of sight past a few points.
    if (matchMedia("(max-width: 599.98px)").matches) s.draw.notes();
  }
  Object.assign(kit.page, { pointRow, choose });
})();

(() => {
  const kit = window.MeetingsKit;
  const { el, editInPlace, iconButton, tickBox, act, edit, removeItem, flush } = kit.page;
  function decisionRow(s, item) {
    const li = el("li", "mp-item");
    if (item.fixed) {
      li.append(el("span", "mp-words", item.text));
      return li;
    }
    const words = el("button", "mp-words", item.text);
    words.type = "button";
    const keep = (text) => {
      if (!text) return removeItem(s, "decisions", item, "decision");
      return act(s, "Edited a decision", edit("decisions", item.text, { text }), edit("decisions", text, { text: item.text }));
    };
    words.addEventListener("click", () => editInPlace(s, words, item.text, "Decision", keep));
    li.append(words, iconButton("ph:x", `Remove decision: ${item.text}`, () => removeItem(s, "decisions", item, "decision")));
    return li;
  }

  //: "You, by Monday": the name in the line, else it is the writer's own; nobody while the server has not read it yet.
  const whoSaid = (item) => [item.owner === undefined ? "" : item.owner || "You", item.due].filter(Boolean).join(", ");

  function actionRow(s, item, at) {
    const li = el("li", "mp-item mp-action");
    li.classList.toggle("is-done", Boolean(item.done));
    const tick = tickBox(item, `action-${at}`, (done) => {
      act(s, done ? "Ticked an action" : "Unticked an action", edit("actions", item.text, { done }), edit("actions", item.text, { done: !done }));
    });
    tick.firstChild.disabled = Boolean(item.fixed);
    const main = el("span", "mp-action-main");
    const words = el(item.fixed ? "span" : "button", "mp-words", item.what || item.text);
    if (!item.fixed) {
      words.type = "button";
      const keep = (text) => {
        if (!text) return removeItem(s, "actions", item, "action");
        return act(s, "Edited an action", edit("actions", item.text, { text, what: text }), edit("actions", text, { text: item.text }));
      };
      words.addEventListener("click", () => editInPlace(s, words, item.text, "Action, with @name and by when", keep));
    }
    const facts = [whoSaid(item)];
    if (item.reminder_due) {
      const due = parseServerTime(item.reminder_due) || new Date(item.reminder_due);
      const shape = { weekday: "short", day: "numeric", month: "short", hour: "numeric", minute: "2-digit", ...clockOptions() };
      facts.push(`reminder ${clockOptions.day(due, shape)}`);
    }
    main.append(words, el("span", "mp-facts muted", facts.filter(Boolean).join(" · ")));
    const tools = el("span", "mp-action-act");
    if (item.reminder_id) tools.append(iconButton("ph:alarm", `Show the reminder for ${item.text}`, () => flashReminder(item.reminder_id)));
    else if (!item.done && item.line !== null && item.line !== undefined) {
      const remind = iconButton("ph:bell-ringing", "Remind me", () => remindAbout(s, item, remind));
      remind.title = "Remind me: when it says, or when you say";
      remind.classList.add("meeting-remind");
      tools.append(remind);
    }
    if (!item.fixed) tools.append(iconButton("ph:x", `Remove action: ${item.text}`, () => removeItem(s, "actions", item, "action")));
    li.append(tick, main, tools);
    return li;
  }

  async function remindAbout(s, item, button) {
    await flush(s);
    //: The save renumbers lines, so the item is found again by its words.
    const now = s.model.actions.find((other) => other.text === item.text) || item;
    await kit.meetingRemind(s.id, now, button, () => s.draw?.reload());
  }

  Object.assign(kit.page, { decisionRow, actionRow });
})();

(() => {
  const kit = window.MeetingsKit;
  const { el, addField, clockRead, flush, addPoint, addLine, choose, touch, keepSoon } = kit.page;
  //: The words of one adder, kept with the meeting's other unsaved words.
  const draftOf = (s, name) => ({
    get: () => s.fields[name] || "",
    set: (words) => {
      s.fields[name] = words;
      keepSoon(s);
    },
  });

  //: The head: back, the name over when and who, then Record, the one main button and the ⋯.
  function head(s, ui, on) {
    const bar = el("header", "mp-head");
    ui.back = smallButton("ph:arrow-left", "Back", () => on.close());
    ui.back.classList.add("icon-only", "mp-back");
    ui.back.setAttribute("aria-label", "Back");
    const names = el("div", "mp-names");
    ui.heading = el("h2", "mp-title", s.data.title || "Meeting");
    ui.sub = el("p", "mp-sub muted");
    names.append(ui.heading, ui.sub);
    const tools = el("div", "mp-tools");
    bar.append(ui.back, names, tools);
    ui.status = el("p", "status mp-status");
    ui.status.setAttribute("role", "status");
    ui.card.append(bar, ui.status);
    return tools;
  }

  function actions(s, ui, on, tools) {
    const record = smallButton("ph:microphone Record", "Record and transcribe into the notes", () => on.leave(() => kit.meetingRecordInto(s.id)));
    ui.main = smallButton("Start meeting", "Start the clock on the first point", () => (clockRead(s.id) ? on.finish() : on.start()), false);
    ui.main.classList.add("mp-main-button");
    //: By its id: the page's list may not hold it (a meeting opened from the Dashboard, a list still loading).
    const properties = () => refreshEntries([s.id]).then(() => openNotePropertiesSheet({ id: s.id }));
    const print = () => flush(s).then(() => ensureModule("skills")).then(() => downloadBlob.print([s.id]));
    const more = kebabMenu([
      { label: "ph:users Date and people", title: "Change when it was and who was there", run: () => on.leave(properties) },
      { label: "ph:sparkle Summarise", title: "Find decisions and actions in your notes", run: () => on.summarise() },
      { label: "ph:pencil-simple Edit as text", title: "Edit the note itself", run: () => on.leave(() => flashEntry(s.id).then(() => openNoteEditor(s.id))) },
      { label: "ph:printer Print", title: "Print this meeting, or save it as a PDF", run: print },
      { label: "ph:calendar-plus Next meeting", title: "A meeting with the same name and people", run: () => on.showWrap("") },
    ], "Meeting actions");
    tools.append(record, ui.main, more);
  }

  function left(s, ui, on) {
    const column = el("div", "mp-left");
    const points = el("section", "mp-points");
    ui.total = el("p", "mp-total muted");
    ui.list = el("ol", "mp-list");
    ui.adder = addField("Add a point to talk about", "Add a point, like Cabinet 10 min", (words) => addPoint(s, words), draftOf(s, "points"));
    ui.other = smallButton("Other notes", "Notes that belong to no point", () => choose(s, -1));
    ui.other.classList.add("mp-other");
    points.append(el("h3", "", "To talk about"), ui.total, ui.list, ui.adder, ui.other);
    //: How the last one ended and what is open with who is coming (meetings-before.js), beside the points until the clock runs.
    const before = kit.meetingBefore(s.id, { open: on.open, add: (text) => addPoint(s, text), has: (text) => s.model.agenda.some((p) => p.text === text) });
    before.classList.add("mp-last");
    column.append(points, before);
    return column;
  }

  function middle(ui) {
    ui.middle = el("section", "mp-main");
    ui.on = el("h3", "mp-on");
    ui.time = el("p", "mp-time muted");
    ui.notes = el("textarea", "mp-notes");
    ui.notes.placeholder = "Type as people talk. Start a line with ! for a decision, [] for a job.";
    ui.extra = el("div", "mp-extra");
    ui.middle.append(ui.on, ui.time, ui.notes, ui.extra);
    return ui.middle;
  }

  function side(s, ui) {
    const column = el("div", "mp-side");
    ui.wrap = el("div", "mp-wrap");
    ui.proposal = el("div", "meeting-proposal hidden");
    ui.proposal.setAttribute("aria-live", "polite");
    ui.decided = el("ul", "mp-plain mp-decisions");
    ui.jobs = el("ul", "mp-plain mp-actions");
    ui.decide = addField("Add a decision", "Add a decision", (text) => addLine(s, "decisions", text), draftOf(s, "decisions"));
    ui.job = addField("Add an action", "Send the deck @Sam by Friday", (text) => addLine(s, "actions", text), draftOf(s, "actions"));
    column.append(ui.wrap, ui.proposal, el("h3", "", "Decided"), ui.decided, ui.decide, el("h3", "", "Who does what"), ui.jobs, ui.job);
    return column;
  }

  function shell(s, card, on) {
    const ui = { card };
    card.classList.add("meeting-page");
    const tools = head(s, ui, on);
    actions(s, ui, on, tools);
    const grid = el("div", "mp-grid");
    grid.append(left(s, ui, on), middle(ui), side(s, ui));
    card.append(grid);
    return ui;
  }

  //: The notes field writes to the point chosen, else to the notes of no point; `! ` and `[] ` lines leave it on Enter.
  function wireNotes(s, ui) {
    const { notes } = ui;
    //: The line the caret is on, as a decision or a job when it is marked as one: taken out of the notes and put there.
    const takeMark = (wait = 0) => {
      const from = notes.value.lastIndexOf("\n", notes.selectionStart - 1) + 1;
      const to = notes.value.indexOf("\n", notes.selectionStart);
      const end = to < 0 ? notes.value.length : to;
      const mark = kit.page.typedMark(notes.value.slice(from, end));
      if (!mark) return false;
      notes.setRangeText("", from, Math.min(end + 1, notes.value.length), "end");
      notes.dispatchEvent(new Event("input"));
      const add = () => addLine(s, mark.part, mark.text);
      //: A press on a point is still on its way: the rows are drawn again only once it has landed.
      s.marking = wait ? new Promise((done) => setTimeout(() => done(add()), wait)) : add();
      return true;
    };
    notes.addEventListener("blur", (event) => {
      //: Left without Enter it is meant all the same; not when the window itself lost the focus, mid-word.
      if (document.activeElement !== notes) takeMark(ui.list.contains(event.relatedTarget) ? 300 : 0);
      s.typing = null;
    });
    notes.addEventListener("input", () => {
      const point = s.model.agenda[s.sel];
      if (!s.typing) s.fresh = s.typing = { point: point?.text ?? null, before: point ? point.notes || "" : s.model.notes };
      s.typing.after = notes.value;
      if (point) point.notes = notes.value;
      else s.model.notes = notes.value;
      touch(s, point ? "agenda" : "notes");
    });
    notes.addEventListener("beforeinput", (event) => {
      if (!/^insert(LineBreak|Paragraph)$/.test(event.inputType) || notes.selectionStart !== notes.selectionEnd) return;
      if (takeMark()) event.preventDefault();
    });
  }

  Object.assign(kit.page, { shell, wireNotes });
})();

(() => {
  const kit = window.MeetingsKit;
  const { el, clockRead, usedMs, timeSaid, pointRow, decisionRow, actionRow } = kit.page;

  function drawClock(s, ui) {
    const clock = clockRead(s.id);
    ui.card.classList.toggle("is-on", Boolean(clock));
    const over = Boolean(s.data.finished);
    setLabel(ui.main, clock ? "ph:check Finish" : over ? "ph:play Start again" : "ph:play Start meeting");
    ui.main.title = clock ? "End the meeting and tidy the note" : `Start the clock on the first point${over ? " left" : ""}`;
    const point = s.model.agenda[s.sel];
    const running = Boolean(clock && point && clock.at === s.sel);
    let said = point?.minutes ? `${point.minutes} min planned` : "";
    if (running) said = timeSaid(usedMs(clock, s.sel), point.minutes);
    else if (clock && !s.model.agenda.length) said = timeSaid(Date.now() - clock.started, null);
    else if (point?.took) said = `Took ${point.took} min`;
    ui.time.textContent = said;
    ui.time.classList.toggle("mp-over", running && point.minutes !== null && usedMs(clock, s.sel) >= (point.minutes + 1) * 60000);
  }

  //: "25 min, ends 14:25", from when the clock started, else when the meeting is.
  function drawTotal(s, ui) {
    const minutes = s.model.agenda.reduce((sum, p) => sum + (p.minutes || 0), 0);
    ui.total.classList.toggle("hidden", !minutes);
    if (!minutes) return;
    const held = /\d:\d\d$/.test(s.data.date) ? new Date(s.data.date.replace(" ", "T")) : null;
    const from = clockRead(s.id)?.started || held || Date.now();
    const ends = new Date(new Date(from).getTime() + minutes * 60000);
    ui.total.textContent = `${minutes} min, ends ${ends.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit", ...clockOptions() })}`;
  }

  function drawMiddle(s, ui) {
    const point = s.model.agenda[s.sel];
    const { notes } = ui;
    ui.on.textContent = point ? point.text : "Notes";
    notes.setAttribute("aria-label", point ? `Notes for ${point.text}` : "Notes");
    //: Never the words under the caret.
    if (document.activeElement !== notes || notes.dataset.for !== String(s.sel)) notes.value = point ? point.notes || "" : s.model.notes;
    notes.dataset.for = String(s.sel);
    ui.extra.replaceChildren();
    if (point) return;
    for (const block of s.data.extra || []) ui.extra.append(el("h4", "", block.name), el("p", "", block.text));
  }

  function makeDraw(s, ui, on) {
    const draw = {
      focus: (at) => ui.card.querySelector(`[data-at="${at}"]`)?.focus(),
      notes: () => ui.middle.scrollIntoView({ block: "nearest" }),
      lists() {
        if (s.editing) return;
        const held = ui.card.contains(document.activeElement) ? document.activeElement.dataset?.at : "";
        const clock = clockRead(s.id);
        ui.list.replaceChildren(...s.model.agenda.map((p, at) => pointRow(s, p, at, clock)));
        ui.decided.replaceChildren(...s.model.decisions.map((d) => decisionRow(s, d)));
        ui.jobs.replaceChildren(...s.model.actions.map((a, at) => actionRow(s, a, at)));
        if (held) draw.focus(held);
      },
      head() {
        const data = s.data;
        ui.heading.textContent = data.title || "Meeting";
        const when = data.date ? kit.meetingWhenText(data.date) : "No date yet";
        ui.sub.replaceChildren(`${when} · `, ...(data.attendees.length ? thingKind.people(data.attendees) : ["nobody named yet"]));
        if (data.finished && !clockRead(s.id)) ui.sub.append(` · finished ${kit.meetingWhenText(data.finished)}`);
        if (data.private) ui.sub.append(" · private");
      },
      clock: () => drawClock(s, ui),
      all() {
        if (s.sel >= s.model.agenda.length || (s.sel === -1 && s.model.agenda.length && s.chose === undefined)) s.sel = s.model.agenda.length ? 0 : -1;
        s.chose = s.sel;
        ui.other.classList.toggle("hidden", !s.model.agenda.length);
        ui.other.classList.toggle("is-chosen", s.sel < 0);
        draw.head();
        draw.lists();
        drawMiddle(s, ui);
        drawClock(s, ui);
        drawTotal(s, ui);
      },
      saved() {
        ui.status.textContent = "";
        ui.status.classList.remove("error");
        draw.all();
      },
      failed(said) {
        ui.status.classList.add("error");
        ui.status.replaceChildren(`${said} `, smallButton("Try again", "Save again", () => kit.page.flush(s)));
      },
      reload: () => kit.page.load(s.id).then(() => draw.all()),
    };
    return draw;
  }

  Object.assign(kit.page, { makeDraw });
})();

(() => {
  const kit = window.MeetingsKit;
  const { clockRead, clockWrite, usedMs, flush, act, edit } = kit.page;
  //: The clock is said in whole minutes, so this is often enough.
  const TICK_MS = 5000;

  //: One timer at most, and none while the page is hidden or closed.
  function ticker(s) {
    let timer = 0;
    const stop = () => clearTimeout(timer);
    const run = () => {
      stop();
      if (!clockRead(s.id) || document.hidden) return;
      timer = setTimeout(() => {
        s.draw?.clock();
        run();
      }, TICK_MS);
    };
    return { run, stop };
  }

  function start(s, ui, clockRun) {
    const first = s.model.agenda.findIndex((p) => !p.done);
    const now = Date.now();
    clockWrite(s.id, { at: first, since: now, started: now, spent: {} });
    if (first >= 0) s.sel = first;
    s.draw.all();
    clockRun.run();
    ui.notes.focus();
  }

  //: Every word left in an adder, entered; done once the rows are in the model.
  const enterAll = (ui) => Promise.all([ui.adder, ui.decide, ui.job].map((field) => field.commit()));

  function showWrap(s, ui, said) {
    ui.wrap.replaceChildren(kit.meetingFinishPanel(s.id, s.data, said, ui.status, () => s.draw?.reload()));
    ui.wrap.firstElementChild.scrollIntoView({ block: "nearest" });
    ui.wrap.querySelector("input")?.focus({ preventScroll: true });
  }

  async function finish(s, ui, clockRun) {
    await enterAll(ui);
    await s.marking;
    const clock = clockRead(s.id);
    const at = clock?.at ?? -1;
    const point = s.model.agenda[at];
    //: The point being talked about when Finish is pressed was talked about.
    if (point && !point.done && usedMs(clock, at) >= 60000) {
      const was = { done: point.done, took: point.took };
      const now = { done: true, took: Math.round(usedMs(clock, at) / 60000) };
      await act(s, "Finished the meeting", edit("agenda", point.text, now), edit("agenda", point.text, was), "Meeting finished.");
    }
    clockWrite(s.id, null);
    clockRun.stop();
    await flush(s, { tidy: true });
    s.draw?.all();
    const made = [
      nounCount(s.model.agenda.filter((p) => p.done).length, "point done", "points done"),
      nounCount(s.model.decisions.length, "decision"),
      nounCount(s.model.actions.length, "action item"),
    ].filter((said) => !said.startsWith("0 "));
    showWrap(s, ui, made.length ? `Finished: ${made.join(", ")}.` : "Finished. Nothing was written down.");
  }

  //: Saved and the timer stopped when the tab is hidden; and, before the sheet's own Escape, a field being edited in
  //: place takes the first one. Returns what takes the listeners away again.
  function listen(s, clockRun) {
    const seen = () => {
      if (document.hidden) {
        clockRun.stop();
        flush(s, { keepalive: true });
      } else {
        clockRun.run();
        s.draw?.clock();
      }
    };
    const escape = (event) => {
      if (event.key !== "Escape" || !s.editing) return;
      event.stopImmediatePropagation();
      event.preventDefault();
      s.editing();
    };
    document.addEventListener("visibilitychange", seen);
    window.addEventListener("keydown", escape, true);
    return () => {
      clockRun.stop();
      document.removeEventListener("visibilitychange", seen);
      window.removeEventListener("keydown", escape, true);
    };
  }

  Object.assign(kit.page, { ticker, start, showWrap, finish, listen, enterAll });
})();

(() => {
  const kit = window.MeetingsKit;
  const { el, flush, clockRead, shell, wireNotes, makeDraw, ticker, start, showWrap, finish, listen, enterAll } = kit.page;
  // --- the page of one meeting, built --------------------------------------------------------------------------
  function build(s, card, close, fresh, goingOn) {
    const clockRun = ticker(s);
    //: Saved, the page closed, then on to wherever the press leads.
    const leave = async (then) => {
      await flush(s);
      goingOn();
      close();
      then();
    };
    if (s.data.locked) {
      card.classList.add("meeting-page");
      const back = smallButton("ph:arrow-left Back", "Back", close);
      card.append(back, el("p", "mp-locked", "This meeting is private. Unlock to read it."));
      return () => {};
    }
    let ui = null;
    const on = {
      close,
      leave,
      open: (other) => leave(() => kit.openMeetingSheet(other)),
      start: () => start(s, ui, clockRun),
      finish: () => finish(s, ui, clockRun),
      showWrap: (said) => showWrap(s, ui, said),
      //: **Summarise** (decision 3): only lines whose source words are in the note, shown with them, added when asked.
      summarise: () => flush(s).then(() => kit.meetingSummarise(s.id, ui.proposal, ui.status, () => s.draw?.reload())),
    };
    ui = shell(s, card, on);
    s.draw = makeDraw(s, ui, on);
    wireNotes(s, ui);
    const unlisten = listen(s, clockRun);
    s.chose = undefined;
    s.typing = null;
    s.sel = clockRead(s.id)?.at ?? -1;
    s.draw.all();
    clockRun.run();
    //: What a reload or a server that was away left behind is sent now.
    if (s.dirty.size) flush(s);
    //: A meeting just made starts where the writing does.
    if (fresh) setTimeout(() => (s.model.agenda.length ? ui.notes : ui.adder).focus(), 80);
    //: Else on the way back: the sheet's own choice is the first field, which here is under the last point.
    else afterFrames(() => ui.back.focus({ preventScroll: true }));
    return () => {
      unlisten();
      //: Back, Escape or another page: an edit under way and the words in the adders are kept, not dropped.
      s.editing?.(true);
      enterAll(ui);
      s.draw = null;
      flush(s);
    };
  }

  kit.page.build = build;
})();

(() => {
  const kit = window.MeetingsKit;
  const { load, build } = kit.page;
  let current = null;
  //: True while the page closes for somewhere else: its step in the history stays, for Back.
  let onward = false;

  async function openMeetingSheet(entryId, { fresh = false } = {}) {
    let s = null;
    try {
      //: The note's own form, open behind, is saved and closed first: it would save older words over these.
      if (!(await kit.meetingNoteFormDone(entryId))) throw new Error("This note is open with changes that could not be saved. Save or cancel them first.");
      s = await load(entryId);
      await ensureModule("quickNote"); // overlayClosed
    } catch (error) {
      toast(error.message || voiceLine("failed", "open that meeting"), true, { retry: () => openMeetingSheet(entryId) });
      return;
    }
    const data = s.data;
    //: Only a meeting has a page; any other note is told so (L-general-636).
    if (data.is_meeting === false) {
      toast("That note isn't a meeting, so it has no meeting page.", false);
      return;
    }
    //: Under what was just closed, and read again: something may have been added to it from there.
    if (current?.id === entryId) return s.draw?.all();
    onward = Boolean(current);
    current?.close();
    //: A place of its own, over the tab it was opened from (router-overlays.js): a reload and Forward come back to it.
    recordTabVisit("Meeting", `meeting:${entryId}`, noteNamePlain(data.title || "") || "Meeting");
    onward = false;
    let closed = () => {};
    openSheet({
      label: data.title || "Meeting",
      name: "meeting",
      headless: true,
      variant: "page",
      onClose: () => {
        current = null;
        closed();
        overlayClosed("Meeting", { stay: onward });
        onward = false;
      },
      build: (card, close) => {
        current = { id: entryId, close };
        closed = build(s, card, close, fresh, () => (onward = true));
      },
    });
  }

  //: For a move to another page: closed with its history step kept, so Back comes back to it (L-general-12000).
  document.addEventListener("tab-leave", () => {
    if (!current) return;
    onward = true;
    current.close();
  });
  //: Another space has no such note: left open, the page saved into it and said so again and again.
  document.addEventListener("spaceleave", () => current?.close());
  Object.assign(kit, { openMeetingSheet, closeMeeting: () => current?.close() });
  Object.assign(window, { openMeetingSheet });
})();
