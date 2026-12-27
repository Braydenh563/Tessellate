// timeline-cal-add.js: adding on a day from the Timeline's calendar
// (TIMELINE_PLAN section 12 row 6; INBOX 904 B72). Loaded by `timelineCalAdd`
// in timeline-calendar.js the first time a day is added to; its styles are in
// timeline-calendar-lazy.css, which that file has already loaded.
//
// A double click on a day or an hour, the head's Add and N open one sheet with
// the day filled (the owner: "double click on a date and be able to add an
// event and set a reminder"): a reminder, or an event, which is a reminder of
// kind "event" (decision 27: no events table) with an end, a place and people,
// written through `addReminder` like the compose form's. The words are quick
// add's, and a chip naming a day or a time moves the fields, so what the
// fields show is what is saved.

//: Where the fields open: an hour cell's hour, else nine, or on today once
//: nine has gone the next hour (late at night, the day's last quarter).
(() => {
  function timelineCalAddStart(key, hour, now) {
    const pad = (n) => String(n).padStart(2, "0");
    if (hour !== null && hour !== undefined) return { date: key, time: `${pad(hour)}:00` };
    const today = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
    const usual = presetDate.time();
    if (key !== today || `${pad(now.getHours())}:${pad(now.getMinutes())}` < usual) return { date: key, time: usual };
    return { date: key, time: now.getHours() < 23 ? `${pad(now.getHours() + 1)}:00` : "23:45" };
  }

  //: What the fields show once the words are read: the day or time a chip says,
  //: else what the fields held (the cell's, or what was typed into them). A
  //: time alone keeps the cell's day: the reading puts "at 3pm" on its next
  //: 3pm, which is not the day that was pressed.
  function timelineCalAddFields(slots, typed) {
    const named = slots?.reading?.spans?.some((s) => !s.rank && (s.kind === "date" || s.kind === "datetime"));
    return { date: (named && slots.date) || typed.date, time: slots?.time || typed.time };
  }

  //: An event's fields once its words are read (L-general-4710, 4712): "from 9am to 11am", "for 2 hours", "all day friday"
  //: and "30 dec to 2 jan" give the end and the tick too. Words with no day or no time leave the sheet's own standing, and
  //: the end keeps the length the words gave. `typed` is what the fields held: the cell's, or set by hand.
  function timelineCalAddEventFields(slots, typed) {
    const at = { ...typed, ...timelineCalAddFields(slots, typed) };
    const own = slots?.all ? slots.reading.slots : null;
    if (!own) return at;
    if (own.day_said && own.due_at) at.date = own.due_at.slice(0, 10);
    if (own.clock_said && own.due_at) at.time = own.due_at.slice(11, 16);
    if (own.all_day) at.allDay = true;
    const pad = (n) => String(n).padStart(2, "0");
    const long = own.length ? own.length * 60000 : own.end_at ? new Date(own.end_at) - new Date(own.due_at) : 0;
    if (!long) return at;
    const end = new Date(new Date(`${at.date}T${own.all_day ? "00:00" : at.time}`).getTime() + long);
    at.endDate = `${end.getFullYear()}-${pad(end.getMonth() + 1)}-${pad(end.getDate())}`;
    if (!own.all_day) at.endTime = `${pad(end.getHours())}:${pad(end.getMinutes())}`;
    return at;
  }

  function timelineCalAddOpen(key, hour) {
    if (document.querySelector('[data-sheet="calendar-add"]')) return;
    timelineCal.focus = key;
    timelineCal.stepped = false;
    const bar = document.activeElement?.closest?.("#timeline-add");
    openSheet({
      //: The Day field says the day, and can change it: a date up here was cut on a phone and then untrue.
      label: "Add to the calendar",
      sub: "A reminder, or an event with an end, a place and people.",
      name: "calendar-add",
      //: Back to the day cell the add came from, not BODY (L-general-658): the sheet's default is the element focused at open, which a repaint may have replaced. The bar's Add is not.
      returnFocus: { focus: () => (bar || document.querySelector(`#timeline-calendar .timeline-cal-stop[data-cal-day="${key}"]`))?.focus() },
      build: (card, close) => timelineCalAddBuild(card, close, key, timelineCalAddStart(key, hour, new Date())),
    });
  }

  function timelineCalAddRow(label, control, id) {
    const row = document.createElement("div");
    row.className = "prop-row";
    const name = document.createElement("label");
    name.className = "prop-key muted";
    name.textContent = label;
    control.id = id;
    name.htmlFor = id;
    row.append(name, control);
    return row;
  }

  function timelineCalAddBuild(card, close, key, start) {
    card.classList.add("inbox-card", "timeline-cal-adder");
    const typed = { ...start, endDate: "", endTime: "", allDay: false };
    const field = (type, value) => Object.assign(document.createElement("input"), { type, value, className: "prop-value" });
    const form = { kind: "reminder", date: field("date", start.date), time: field("time", start.time), words: {}, close };
    form.endDate = field("date", "");
    form.endTime = field("time", "");
    form.allDay = Object.assign(document.createElement("input"), { type: "checkbox" });
    form.repeat = snoozeReminderTo.repeatSelect();
    form.alert = snoozeReminderTo.alertChoice();
    //: A day or a time set by hand answers the words' own doubt ("friday or saturday"), until the words change.
    for (const name of ["date", "time", "endDate", "endTime"]) form[name].addEventListener("input", () => { typed[name] = form[name].value; form.settled = true; });
    form.allDay.addEventListener("change", () => { typed.allDay = form.allDay.checked; timelineCalAddShow(form); });
    const show = (slots) => {
      const at = form.kind === "event" ? timelineCalAddEventFields(slots, typed) : timelineCalAddFields(slots, typed);
      for (const name of ["date", "time", "endDate", "endTime"]) if (name in at) form[name].value = at[name];
      if (form.kind === "event") form.allDay.checked = at.allDay;
      timelineCalAddPick(form.repeat, slots?.recurring, slots?.reading?.spans?.find((s) => s.kind === "recurrence" && !s.rank)?.text);
      timelineCalAddPick(form.alert, slots?.alert ? String(slots.alert) : null, slots?.reading?.spans?.find((s) => s.kind === "alert" && !s.rank)?.text);
      timelineCalAddShow(form);
    };
    const body = document.createElement("div");
    body.className = "inbox-body";
    //: The kind is a tab strip under the head (DESIGN.md, "A popup that
    //: chooses a kind"), words only, one tab stop, the arrows walking it.
    form.tabs = document.createElement("div");
    form.tabs.className = "tabs-line popup-kinds timeline-cal-addkind";
    form.tabs.setAttribute("role", "tablist");
    form.tabs.setAttribute("aria-label", "Reminder or event");
    form.tabs.addEventListener("keydown", (event) => {
      const to = { ArrowRight: 1, ArrowLeft: -1, Home: -9, End: 9 }[event.key];
      if (!to) return;
      event.preventDefault();
      const kinds = Object.keys(form.words);
      const at = Math.min(kinds.length - 1, Math.max(0, Math.abs(to) === 9 ? (to < 0 ? 0 : kinds.length - 1) : kinds.indexOf(form.kind) + to));
      timelineCalAddKind(form, kinds[at], true);
    });
    for (const [kind, label, surface, hint] of [["reminder", "Reminder", "reminder", "Call the dentist at 3pm"], ["event", "Event", "event", "Lunch with Sam from 1pm to 2pm"]]) {
      const tab = Object.assign(document.createElement("button"), { type: "button", textContent: label });
      tab.title = kind === "event" ? "An event, with an end, place and people" : "A reminder at the day and time";
      tab.setAttribute("role", "tab");
      tab.dataset.addKind = kind;
      tab.id = `timeline-cal-add-tab-${kind}`;
      tab.setAttribute("aria-controls", `timeline-cal-add-panel-${kind}`);
      tab.addEventListener("click", () => timelineCalAddKind(form, kind));
      form.tabs.appendChild(tab);
      const input = Object.assign(document.createElement("input"), { type: "text", maxLength: 200, className: "prop-value", placeholder: hint });
      const holder = document.createElement("div");
      holder.id = `timeline-cal-add-panel-${kind}`;
      holder.setAttribute("role", "tabpanel");
      holder.setAttribute("aria-labelledby", tab.id);
      holder.appendChild(timelineCalAddRow("What", input, `timeline-cal-add-${kind}`));
      body.appendChild(holder);
      form.words[kind] = { input, holder };
      quickAddAttach(input, surface, { after: holder.firstChild, onSlots: show });
      input.addEventListener("input", () => { form.settled = false; });
      input.addEventListener("keydown", (event) => {
        if (event.key !== "Enter") return;
        event.preventDefault();
        timelineCalAddSave(form);
      });
    }
    form.place = Object.assign(field("text", ""), { maxLength: 200, placeholder: "Where" });
    form.people = Object.assign(field("text", ""), { maxLength: 200, placeholder: "Names, by commas" });
    form.eventRows = document.createElement("div");
    form.timeRow = timelineCalAddRow("Time", form.time, "timeline-cal-add-time");
    form.endTimeRow = timelineCalAddRow("Ends at", form.endTime, "timeline-cal-add-end-time");
    form.allDayRow = timelineCalAddRow("All day", form.allDay, "timeline-cal-add-all-day");
    form.allDayRow.classList.add("switch");
    form.eventRows.append(timelineCalAddRow("Ends on", form.endDate, "timeline-cal-add-end-date"), form.endTimeRow, timelineCalAddRow("Place", form.place, "timeline-cal-add-place"), timelineCalAddRow("People", form.people, "timeline-cal-add-people"));
    //: A repeat and an early alert, as the New reminder form's fold offers them (L-general-4718); the words set them too.
    const more = document.createElement("details");
    more.className = "timeline-cal-addmore";
    more.append(Object.assign(document.createElement("summary"), { className: "fold-summary", textContent: "More options" }), timelineCalAddRow("Repeat", form.repeat, "timeline-cal-add-repeat"), timelineCalAddRow("Alert", form.alert, "timeline-cal-add-alert"));
    body.append(timelineCalAddRow("Day", form.date, "timeline-cal-add-date"), form.allDayRow, form.timeRow, form.eventRows, more);
    form.status = Object.assign(document.createElement("p"), { className: "status" });
    form.status.setAttribute("role", "status");
    const actions = document.createElement("div");
    actions.className = "row right space-dialog-actions";
    const page = smallButton("ph:calendar-dot Day page", "Open this day's page, or start it", () => {
      close();
      openDayPage(key);
    }, false);
    page.className = "ghost small timeline-cal-addpage";
    const cancel = smallButton("Cancel", "Close without adding", close, false);
    cancel.className = "ghost small";
    form.add = smallButton("ph:plus Add", "Add it to the day", () => timelineCalAddSave(form), false);
    form.add.className = "accent small";
    actions.append(page, cancel, form.add);
    card.append(form.tabs, body, form.status, actions);
    timelineCalAddKind(form, "reminder");
  }

  //: A select set by the words' chip; the option is made for a rule the menu has no word for, and nothing said leaves it as it is
  //: unless the words set it before.
  function timelineCalAddPick(select, value, words) {
    if (!value) {
      if (select.dataset.said) select.value = select.options[0].value;
      delete select.dataset.said;
      return;
    }
    if (![...select.options].some((option) => option.value === value)) select.add(new Option(words || value, value));
    select.value = value;
    select.dataset.said = "1";
  }

  //: An all-day event has no clocks to fill.
  function timelineCalAddShow(form) {
    const whole = form.kind === "event" && form.allDay.checked;
    form.allDayRow.hidden = form.kind !== "event";
    form.timeRow.hidden = form.endTimeRow.hidden = whole;
  }

  //: The kind's own words box (each reads with its surface's chips, so a repeat
  //: is never shown on an event that would drop it); the words carry across.
  function timelineCalAddKind(form, kind, byKey = false) {
    const from = form.words[form.kind].input;
    const to = form.words[kind].input;
    if (to !== from && from.value && !to.value) {
      to.value = from.value;
      to.dispatchEvent(new Event("input"));
    }
    form.kind = kind;
    for (const [name, { holder }] of Object.entries(form.words)) holder.hidden = name !== kind;
    form.eventRows.hidden = kind !== "event";
    timelineCalAddShow(form);
    for (const tab of form.tabs.children) {
      const on = tab.dataset.addKind === kind;
      tab.classList.toggle("active", on);
      tab.setAttribute("aria-selected", String(on));
      tab.tabIndex = on ? 0 : -1;
      if (on && byKey) tab.focus();
    }
    if (!byKey) setTimeout(() => to.focus(), 0);
  }

  async function timelineCalAddSave(form) {
    const { input } = form.words[form.kind];
    form.status.classList.remove("error");
    const slots = await quickAddSlots(input);
    //: Only a real doubt in the words stops the save (two days, two clocks): words with no time in them take the fields' own.
    if (slots?.ask && !form.settled && slots.ask !== quickAddAttach.edit?.nothingSaid) {
      form.status.textContent = slots.ask;
      input.focus();
      return;
    }
    const title = (slots ? slots.title : input.value.trim()) || input.value.trim();
    if (!title) {
      form.status.textContent = form.kind === "event" ? "Name the event, like “lunch with Sam”." : "Say what to remind you of, like “call the dentist”.";
      input.focus();
      return;
    }
    const due = new Date(`${form.date.value}T${form.time.value || presetDate.time()}:00`);
    if (Number.isNaN(due.getTime())) {
      form.status.textContent = "Pick a day for it.";
      return;
    }
    form.add.disabled = true;
    try {
      const made = form.kind === "event" ? await timelineCalAddEvent(form, title, slots) : await timelineCalAddReminder(form, title, due, slots);
      form.close();
      timelineBlocks.reveal(made);
      timelineBlocks.refresh();
      if (form.kind !== "event") toast(voiceLine("done", `Added “${made.text}” on ${TIMELINE_CAL_SHORT.format(due)}, ${TIMELINE_CAL_TIME.format(due)}`));
    } catch (error) {
      form.status.classList.add("error");
      form.status.textContent = error.message;
      form.add.disabled = false;
    }
  }

  async function timelineCalAddReminder(form, title, due, slots) {
    const reminder = await apiJson("/reminders", {
      method: "POST",
      body: JSON.stringify({ text: title, due_at: due.toISOString(), priority: slots?.priority || "normal", recurring: form.repeat.value, alert_minutes: Number(form.alert.value) || null }),
    });
    reminderMadeUndo(reminder);
    return reminder;
  }

  //: An event is one `kind: "event"` reminder through `addReminder`, the compose form's writer, its fields built by `snoozeReminderTo.event.build`
  //: (the chips' people join the People field). It may start in the past; Undo is `addReminder`'s.
  async function timelineCalAddEvent(form, title, slots) {
    const allDay = form.allDay.checked;
    const start = `${form.date.value}T${allDay ? "00:00" : form.time.value || presetDate.time()}`;
    const people = [form.people.value, ...(slots?.people || [])].filter(Boolean).join(",");
    const event = snoozeReminderTo.event.build(start, { endDate: form.endDate.value, endTime: form.endTime.value, place: form.place.value, people, allDay });
    if (Number(form.alert.value)) event.alert_minutes = Number(form.alert.value);
    return addReminder(title, start, null, { event, priority: slots?.priority, recurring: form.repeat.value });
  }

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  Object.assign(window, { timelineCalAddOpen });
})();
