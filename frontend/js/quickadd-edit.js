// quickadd-edit.js: a quick-add chip can be set by hand (L-ui-modernisation-642).
//
// quickadd.js draws what the reading found as chips and lets one be switched
// off. This file makes the same chip the place a wrong reading is put right:
// a day, a time or a repeat chip carries a pencil that swaps its words for
// the platform's own control, and the reminders box also offers a chip for
// each field the words left out (day, time, repeat, priority). One chip per
// field, so nothing is shown twice. A value set by hand is kept while the
// words still read the same and is what the save carries.
//
// Lazy with quickadd.js (lazy-entries.js `LAZY_MODULES.quickAdd`), after it: it hangs
// off `quickAddAttach.edit`, a property, not a name in the shared scope.

(() => {
  //: The field a chip's kind stands for; a day with its time, or a time from
  //: now, is both the day and the time.
  const QA_EDIT_FIELDS = { date: ["date"], time: ["time"], datetime: ["date", "time"], duration: ["date", "time"], recurrence: ["recurring"] };
  const QA_EDIT_NAMES = { date: "day", time: "time", recurring: "repeat", priority: "priority" };
  const QA_EDIT_ICONS = { date: "calendar-blank", time: "clock", recurring: "repeat", priority: "flag" };
  const QA_EDIT_REPEATS = [["", "Once"], ["daily", "Daily"], ["weekly", "Weekly"], ["monthly", "Monthly"]];
  const QA_EDIT_PRIORITIES = [["normal", "Normal"], ["low", "Low priority"], ["high", "High priority"]];

  function qaEditRead(state) {
    //: `opts.priority`: a box whose own mark in the words ("!high") sets it.
    const priority = state.opts.priority?.(state.text) || state.reading?.slots?.priority;
    return QA_EDIT_PRIORITIES.some(([value]) => value === priority) ? priority : "normal";
  }

  //: The hand-set values over the reading's, on the slots a save carries. An
  //: edit remembers what the reading said when it was made (`was`): once the
  //: words read differently the words win again and the edit is forgotten.
  function qaEditApply(state, slots) {
    const edits = state.edits || {};
    const read = { date: slots.date, time: slots.time, recurring: slots.recurring, priority: qaEditRead(state) };
    slots.priority = read.priority;
    for (const field of Object.keys(edits)) {
      if (edits[field].was !== (read[field] ?? null)) {
        delete edits[field];
        continue;
      }
      slots[field] = edits[field].value || null;
      //: A day or a time set by hand replaces "in 30 minutes".
      if (field === "date" || field === "time") slots.seconds = null;
    }
    slots.priority ||= "normal";
    slots.ask = qaEditAsk(state);
    slots.both = (slots.ask && state.reading.slots?.both) || null;
    //: "On the 15th of every month" says a repeat and no time: the time is asked on its first day.
    slots.first = slots.recurring && !slots.time ? /^\d{4}-\d{2}-\d{2}/.exec(state.reading.slots?.due_at || "")?.[0] : null;
  }

  //: **Two days or two clocks in the words are asked about, never picked**: the
  //: reading then gives a question and no `due_at`, though its chips could
  //: still make one ("friday or saturday at 3pm" is two days). A chip switched
  //: off or a value set by hand is the answer.
  function qaEditAsk(state) {
    const { slots: own, question } = state.reading;
    if (!question || !own || own.due_at !== null || state.off.size || state.edits?.date) return "";
    const clocks = state.reading.spans.filter((span) => !span.rank && ["time", "datetime"].includes(span.kind));
    return state.edits?.time && clocks.length > 1 ? "" : question;
  }

  function qaEditWords(field, value) {
    if (field === "date") return new Date(`${value}T00:00:00`).toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });
    if (field === "time") return new Date(`2000-01-01T${value}:00`).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit", ...clockOptions() });
    const options = field === "recurring" ? QA_EDIT_REPEATS : QA_EDIT_PRIORITIES;
    return options.find(([key]) => key === value)?.[1] || "Custom repeat";
  }

  //: The platform's control for a set of fields, holding what the chips say now.
  function qaEditControl(fields, slots) {
    if (fields[0] === "recurring" || fields[0] === "priority") {
      const select = document.createElement("select");
      const options = fields[0] === "recurring" ? [...QA_EDIT_REPEATS] : QA_EDIT_PRIORITIES;
      const now = slots[fields[0]] || "";
      //: A rule the list does not hold ("every 2 weeks") stays choosable.
      if (!options.some(([value]) => value === now)) options.push([now, "Custom repeat"]);
      for (const [value, words] of options) select.add(new Option(words, value));
      select.value = now;
      return select;
    }
    const input = document.createElement("input");
    input.type = fields.length > 1 ? "datetime-local" : fields[0];
    const due = slots.due || new Date();
    const pad = (n) => String(n).padStart(2, "0");
    const date = slots.date || `${due.getFullYear()}-${pad(due.getMonth() + 1)}-${pad(due.getDate())}`;
    const time = slots.time || `${pad(due.getHours())}:${pad(due.getMinutes())}`;
    input.value = fields.length > 1 ? `${date}T${time}` : fields[0] === "date" ? slots.date || "" : slots.time || "";
    return input;
  }

  //: Swap a chip for its control, which the app dresses as its own picker
  //: (sheets-selects.js) and which opens at once. A choice is kept as it is
  //: made; leaving the control draws the chip again, and Escape on the closed
  //: control puts back what the chip said before.
  function qaEditOpen(state, anchor, fields, kit, span) {
    const control = qaEditControl(fields, kit.slotsOf(state));
    const name = fields.length > 1 ? "day and time" : QA_EDIT_NAMES[fields[0]];
    const mark = fields.join(" ");
    const before = { ...state.edits };
    control.className = "qa-chip-input";
    control.setAttribute("aria-label", `Set the ${name}`);
    let done = false;
    const close = (refocus, toWords) => {
      if (done) return;
      done = true;
      kit.draw(state);
      //: Only when the keys closed it: a press elsewhere keeps the focus it took. An add line's pick goes back to its
      //: words, so the next Enter adds rather than opening the picker again.
      if (refocus) (toWords ? state.field : state.row.querySelector(`[data-edit="${mark}"]`))?.focus();
    };
    const keep = () => {
      const value = control.value;
      if (!value && fields[0] !== "recurring") {
        //: Clear on an add line, where the chip holds what was read: the words stay words.
        if (!state.opts.short) return;
        for (const field of fields) delete state.edits?.[field];
        if (span) {
          state.on.delete(kit.key(span));
          state.off.add(kit.key(span));
        }
        close(true, true);
        return;
      }
      //: What the words alone say, so the edit knows when they change.
      const read = kit.slotsOf({ ...state, edits: null });
      const parts = fields.length > 1 ? value.split("T") : [value];
      state.edits ||= {};
      fields.forEach((field, i) => {
        state.edits[field] = { value: parts[i] || "", was: read[field] ?? null };
      });
      if (span) {
        state.off.delete(kit.key(span));
        state.on.add(kit.key(span));
      }
      //: A day and time is two choices in one panel: it stays until it is left.
      if (fields.length === 1) close(true, state.opts.short);
      else state.opts.onSlots?.(kit.slotsOf(state));
    };
    control.addEventListener("change", keep);
    //: The picker closed with nothing more to choose (menus-help.js): the chip comes back, holding what was kept.
    const back = () => setTimeout(() => close(host.contains(document.activeElement)), 0);
    for (const old of state.row.querySelectorAll(`[data-edit="${mark}"], [data-edits="${mark}"]`)) old.classList.add("hidden");
    const host = document.createElement("span");
    host.className = "qa-chip-host";
    host.addEventListener("help:close", back);
    host.append(control);
    anchor.after(host);
    host.addEventListener("keydown", (event) => {
      const open = host.querySelector('[aria-expanded="true"]');
      if (event.key !== "Escape" || open) return;
      event.preventDefault();
      event.stopPropagation();
      state.edits = before;
      close(true);
    });
    //: Leaving is the focus or a press landing outside the control and its
    //: open panel (the panel is drawn on the page, not inside the control).
    const leave = (event) => setTimeout(() => {
      if (done) return document.removeEventListener("pointerdown", leave, true);
      const at = event.type === "pointerdown" ? event.target : document.activeElement;
      if (host.contains(at) || host.querySelector('[aria-expanded="true"]') || at.closest?.(".timeline-monthpop, .select-menu")) return;
      close(false);
    }, 0);
    host.addEventListener("focusout", leave);
    document.addEventListener("pointerdown", leave, true);
    //: The picker's shell is put on by an observer, a turn after the control lands.
    setTimeout(() => {
      const opener = host.querySelector(".select-opener");
      if (!opener) return control.focus();
      opener.click();
    }, 0);
  }

  //: Called at the end of every draw of a field's chips (quickadd.js `qaDraw`).
  function qaEditDraw(state, spans, draw, slotsOf) {
    const row = state.row;
    for (const old of row.querySelectorAll(".qa-chip-edit, .qa-chip-add, .qa-chip-host")) old.remove();
    if (!state.reading) return;
    const kit = { draw, slotsOf, key: (span) => `${span.kind}:${span.start}:${span.end}` };
    const slots = slotsOf(state);
    const edits = state.edits || {};
    const shown = new Set();
    const chips = [...row.querySelectorAll(".qa-chip")];
    const held = {};
    spans.forEach((span, i) => {
      const fields = QA_EDIT_FIELDS[span.kind];
      const el = chips[i];
      if (!fields || !el) return;
      //: An add line shows a read day or time filled in its own Day and Time chip, never a second chip beside it.
      if (state.opts.short && span.kind !== "duration" && span.kind !== "recurrence") {
        for (const field of fields) held[field] = span;
        return el.remove();
      }
      fields.forEach((field) => shown.add(field));
      el.dataset.edits = fields.join(" ");
      if (fields.some((field) => edits[field])) {
        const words = fields.map((field) => qaEditWords(field, slots[field] || "")).join(" ");
        const label = el.querySelector(".ph-text");
        if (label) label.textContent = words;
        el.dataset.value = fields.map((field) => slots[field] || "").join(" ").trim();
        el.classList.remove("is-off");
        el.classList.add("is-set");
        if (el.hasAttribute("aria-pressed")) el.setAttribute("aria-pressed", "true");
        el.title = "Set by hand. Press for what was read.";
        //: Before the chip's own toggle: a press undoes the edit, it does not switch the reading off.
        el.addEventListener("click", (event) => {
          event.stopImmediatePropagation();
          fields.forEach((field) => delete edits[field]);
          draw(state);
        }, true);
      }
      const name = fields.length > 1 ? "day and time" : QA_EDIT_NAMES[fields[0]];
      const pencil = chip("ph:pencil-simple", "tag qa-chip-edit", () => qaEditOpen(state, pencil, fields, kit, span));
      pencil.dataset.edit = fields.join(" ");
      pencil.setAttribute("aria-label", `Change the ${name}`);
      pencil.title = `Change the ${name}`;
      el.after(pencil);
    });
    //: The reminders box saves all four fields, so it offers the ones the
    //: words left out; "in 30 minutes" is already a day and a time.
    if (state.surface !== "reminder") return;
    //: `opts.adds`: a box that keeps fewer of the four says which.
    for (const field of state.opts.adds || ["date", "time", "recurring", "priority"]) {
      if (shown.has(field) || ((field === "date" || field === "time") && slots.seconds)) continue;
      const value = slots[field];
      const set = field === "priority" ? value !== "normal" : !!value;
      const name = QA_EDIT_NAMES[field];
      const words = set ? qaEditWords(field, value) : state.opts.short ? name[0].toUpperCase() + name.slice(1) : `Add a ${name}`;
      const add = chip(`ph:${QA_EDIT_ICONS[field]} ${words}`, `tag qa-chip-add${set ? " is-set" : ""}`, () => qaEditOpen(state, add, [field], kit, held[field] || null));
      add.dataset.edit = field;
      add.dataset.kind = field;
      add.dataset.value = value || "";
      add.title = set ? `Change the ${QA_EDIT_NAMES[field]}` : `Set a ${QA_EDIT_NAMES[field]} by hand`;
      row.insertBefore(add, state.ask);
    }
  }

  //: **The reminders form's time is prefilled** (a few minutes from now), so
  //: it answers a day, a repeat or a doubt in the words only once it was set
  //: by hand: "dentist tomorrow" and Add asks the time, never saves today. Words with no time in them at all are no
  //: doubt: the form's own time stands beside them, so Add takes it (it asked, and saved nothing).
  const QA_NOTHING_SAID = "Remind you when?"; // ai/reading.py DATED_SURFACES["reminder"]
  function qaFormAsks(slots) {
    if (!slots) return false;
    const doubt = slots.ask && slots.ask !== QA_NOTHING_SAID;
    return !!slots.due || (!$("reminder-compose").dataset.dueByHand && !!(doubt || slots.date || slots.recurring));
  }

  //: **The form's Add for two reminders in one line**, once it has named them: both are made, and the form's
  //: priority and details go on each. An event is one thing with a start and an end, so it is added by itself.
  async function qaFormAddBoth(text, done, refuse) {
    if ($("reminder-is-event").checked) return refuse("Add one event at a time.", "reminder-text");
    try {
      await lazyScript("/js/reminder-edit.js");
      const priority = $("reminder-priority").value;
      //: What the form was given, and no more: an empty field must not clear what the words said.
      const given = ([, value]) => value.length && value !== "normal";
      const fields = Object.fromEntries(Object.entries({ ...snoozeReminderTo.event.detail(), priority }).filter(given));
      const made = await reminderMadeUndo.make(text, null, true);
      reminderMadeUndo(made);
      done(); // both exist from here: a detail that fails is said, and a second Add never makes four
      loadReminders();
      toast(`Two reminders set. ${reminderMadeUndo.says(made)}.`);
      if (!Object.keys(fields).length) return null;
      for (const one of [made, made.also].filter(Boolean)) await apiJson(`/reminders/${one.id}`, { method: "PUT", body: JSON.stringify(fields) });
      loadReminders();
    } catch (error) {
      refuse(error.message, "reminder-text");
    }
    return null;
  }

  //: **When shows what Add will save** (L-timeline-3163): a time or a day read from the Reminder field's words
  //: is shown in the date and time fields, unless those were set by hand.
  function reminderDueFromWords(slots) {
    const form = $("reminder-compose");
    if (form.dataset.dueByHand) return;
    const due = slots?.due ? toLocalInputValue(slots.due.toISOString()) : slots?.date ? `${slots.date}T${presetDate.time()}` : "";
    if (due) form.dataset.dueFromWords = "1";
    else if (!form.dataset.dueFromWords) return;
    else delete form.dataset.dueFromWords;
    setDue(due || defaultDueValue());
  }

  onSurface("reminders", () => {
    const form = $("reminder-compose");
    for (const type of ["input", "change", "click"]) {
      form.addEventListener(type, (event) => {
        const by = type === "click" ? "#reminder-presets button, .stepper-btn" : "#reminder-date, #reminder-time";
        if (event.target.closest(by)) form.dataset.dueByHand = "1";
      });
    }
    //: One entry at a time: More options hides the sentence box, so its words go into the
    //: Reminder field, and back when it closes. Words already there are never overwritten.
    $("reminder-more").addEventListener("toggle", (event) => {
      const boxes = [$("reminder-magic"), $("reminder-text")];
      const [from, to] = event.target.open ? boxes : boxes.reverse();
      setLabel($("reminder-magic-status"), "");
      if (!from.value.trim() || to.value.trim()) return;
      to.value = from.value.replace(/\s+/g, " ").trim();
      from.value = "";
      for (const box of [from, to]) box.dispatchEvent(new Event("input", { bubbles: true }));
    });
  });

  quickAddAttach.edit = { apply: qaEditApply, draw: qaEditDraw, formAsks: qaFormAsks, addBoth: qaFormAddBoth, nothingSaid: QA_NOTHING_SAID, dueFromWords: reminderDueFromWords };
})();
