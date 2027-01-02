//: The reminder edit form, split out of shell-reminders.js (the boot-script
//: gzip budget): only the one row being edited needs it. `reminderItem`
//: loads this file with `lazyScript` and swaps the form in; the Save and
//: Cancel handlers use the always-loaded `editingReminderId` and `loadReminders`.

// A <select> from [value, label] pairs, with one option preselected.
(() => {
  function buildSelect(options, selected) {
    const select = document.createElement("select");
    select.className = "small-select";
    for (const [value, label] of options) {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = label;
      if (value === selected) option.selected = true;
      select.appendChild(option);
    }
    return select;
  }

  //: The open forms by reminder, dropped on Save and Cancel: a list drawn again (a filter, a search, a reminder come due)
  //: or Edit pressed on another row gives the form back with the words typed in it.
  const forms = new Map();

  //: **A half-typed edit outlives a reload** (L-general-10100), as the add form's words do: written as the page goes, one
  //: entry per form with what each box held when it opened (`was`), so only what was typed is put back over a reminder
  //: another window changed. Sealed at a lock with the add form's (vault-unlock.js KEPT_TEXT_KEYS).
  const EDITS = "reminder-edits";
  const boxes = (form) => [...form.querySelectorAll("input, select, textarea")];
  const read = (form) => boxes(form).map((box) => (box.type === "checkbox" ? box.checked : box.value));
  const changed = (form) => JSON.stringify(read(form)) !== JSON.stringify(form.was);
  const KEEP_FOR = 14 * 864e5; // a reminder deleted since would keep its words for ever
  function keepEdits() {
    //: One not opened again since the last reload is kept as it was.
    const kept = Object.fromEntries(Object.entries(prefs.json(EDITS, {}) || {}).filter(([, one]) => one.at > Date.now() - KEEP_FOR));
    const moved = [];
    for (const [id, form] of forms) {
      if (!isShut(form) && changed(form)) kept[id] = { at: Date.now(), was: form.was, now: read(form), in: form.space };
      else delete kept[id];
    }
    for (const [id, one] of Object.entries(kept)) {
      if (!isPrivate(one.in)) continue;
      moved.push([id, one]); // its space was made private since, with no form open on it
      delete kept[id];
    }
    Object.keys(kept).length ? prefs.setJSON(EDITS, kept) : prefs.remove(EDITS);
    if (moved.length) sealKept(moved);
  }
  //: A private space's reminder, also one opened from All spaces, is never readable in this browser (L-general-12702):
  //: its edit is sealed at a lock, and when its space shuts (vault-unlock.js `keepAway`); a reload there drops it.
  //: Asked as it is written, not as the form opened: the space may have been made private since, in another window too.
  const isPrivate = (id) => Boolean(spacesCache.find((space) => space.id === id)?.is_private);
  const inPrivate = () => isPrivate(activeSpaceId());
  const isShut = (form) => form.shut || isPrivate(form.space);
  //: Off the screen as well: with the app away the list is not drawn again.
  const letForm = (id, form) => (forms.delete(id), form.closest?.("li")?.remove());
  const sealAway = (id, one) => window.typedWords?.("away", { "@shut-edits": JSON.stringify({ [id]: one }), "@in": one.in });
  async function sealKept(moved) {
    await Promise.all([ensureModule("vault"), ensureModule("heldFiles")]); // an ordinary space may not have needed them yet
    for (const [id, one] of moved) sealAway(id, one);
  }
  //: What came back from its seal and is not opened yet, by reminder; each says the space it is of (`in`). Never stored.
  api.shutEdits = {};
  function sealEdits() {
    for (const [id, form] of forms) {
      if (!isShut(form)) continue;
      if (changed(form)) api.shutEdits[id] = { at: Date.now(), was: form.was, now: read(form), in: form.space };
      letForm(id, form);
    }
    for (const [id, one] of Object.entries(api.shutEdits)) sealAway(id, one);
    api.shutEdits = {};
  }
  const keptEdits = () => ({ ...prefs.json(EDITS, {}), ...(inPrivate() && api.shutEdits) });
  addEventListener("pagehide", keepEdits);
  document.addEventListener("spaceleave", sealEdits); // from All spaces too
  document.addEventListener("space-private", keepEdits);
  document.addEventListener("notebook-erased", () => {
    api.shutEdits = {};
    forms.forEach((form, id) => letForm(id, form));
    editingReminderId = null;
  });
  document.addEventListener("private-spaces-closed", sealEdits, true); // before the key goes
  //: A lock seals what is kept and then loads the page afresh: written first, and not again as the page goes.
  document.addEventListener("typed-words-keep", () => (keepEdits(), sealEdits(), forms.clear()));
  //: The one that was open is open again, once this file is in (the Reminders tab): nobody would think to press Edit to look.
  const reopen = () => {
    const [id] = Object.keys(keptEdits());
    if (id && editingReminderId === null) (editingReminderId = Number(id)), loadReminders();
  };
  document.addEventListener("typed-words-back", reopen);
  setTimeout(() => (reopen(), window.typedWords?.("restore")), 0); // one sealed waits for this file

  //: What it held when it opened, then what was typed in it before a reload.
  function openedAs(form, { id, notice, workspace_id: space }) {
    form.was = read(form);
    Object.assign(form, { space: space ?? (inPrivate() ? activeSpaceId() : undefined), shut: Boolean(notice) }); // `notice`: only a private space's has one
    const kept = keptEdits()[id];
    if (!kept) return;
    forgetEdit(id);
    const all = boxes(form);
    if (kept.now.length !== all.length) return;
    //: The tick first: it moves the days and times, which then take their own.
    const order = [...all.keys()].sort((a, b) => (all[b].type === "checkbox") - (all[a].type === "checkbox"));
    for (const i of order) {
      if (kept.now[i] === kept.was[i]) continue;
      all[i][all[i].type === "checkbox" ? "checked" : "value"] = kept.now[i];
      if (all[i].type === "checkbox") all[i].dispatchEvent(new Event("change"));
    }
    toast("What you had typed here is back. Save keeps it, Cancel drops it.", "info");
  }

  function forgetEdit(id) {
    delete api.shutEdits[id];
    const { [id]: gone, ...left } = prefs.json(EDITS, {}) || {};
    if (gone) Object.keys(left).length ? prefs.setJSON(EDITS, left) : prefs.remove(EDITS);
  }

  //: A control under its name, the add form's own field.
  function editField(name, control, width = "is-half") {
    const field = document.createElement("label");
    field.className = `field ${width}`;
    const said = document.createElement("span");
    said.textContent = name;
    field.append(said, control);
    return field;
  }

  //: What it is about, and the way there: the row behind the form names it, the form hid it.
  function addAbout(wrap, reminder) {
    const target = reminderTarget(reminder);
    const about = target && (reminder.target_title || reminder.entry_preview);
    if (!about) return;
    const go = smallButton(`${target.icon} ${about}`, target.label.replace(/^ph:\S+ /, ""), target.open);
    go.className = "linklike reminder-about";
    wrap.append(editField("About", go, "is-whole"));
  }

  //: The form gone, focus is on what opened it (the ⋯ where a finger has only that), never the row's tick: Space there completes it.
  function backToEdit(id) {
    const openers = document.querySelectorAll(`#reminder-groups li[data-id="${id}"] :is([title="Edit this reminder"], .kebab-opener)`);
    [...openers].find((button) => button.checkVisibility())?.focus({ preventScroll: true });
  }

  function repeatSelect(rule = "none", words = "") {
    const known = [["none", "Once"], ["daily", "Daily"], ["weekly", "Weekly"], ["monthly", "Monthly"]];
    //: A rule the menu has no word for (every weekday) is kept, not dropped to Once by a Save that only changed the text.
    if (!known.some(([value]) => value === (rule || "none"))) known.push([rule, words || "Custom repeat"]);
    const select = buildSelect(known, rule || "none");
    select.title = "Repeat";
    return select;
  }

  //: The early alert was only ever settable when a reminder was made (the quick add reads "1 day before"); the edit form
  //: had no way to change or clear it. 0 is the API's word for "no alert".
  function alertChoice(now = 0, words = "") {
    const presets = [[0, "No alert"], [10, "10 minutes before"], [30, "30 minutes before"], [60, "1 hour before"], [1440, "1 day before"], [10080, "1 week before"]];
    if (!presets.some(([minutes]) => minutes === now)) presets.push([now, words || `${now} minutes before`]);
    const select = buildSelect(presets.map(([minutes, label]) => [String(minutes), label]), String(now));
    select.title = "Alert";
    select.setAttribute("aria-label", "Alert");
    return select;
  }

  //: **When an event is** (L-general-4715, 4723): its start, its end and whether it is all day. The form had no End, so a
  //: later start was refused as past an end nobody could see. A start moved takes the end with it, and the length stays.
  function eventTimes(reminder, dueInput) {
    const input = (type, value, name) => {
      const field = Object.assign(document.createElement("input"), { type, value });
      field.setAttribute("aria-label", name);
      return field;
    };
    const from = new Date(reminder.due_at);
    const to = reminder.end_at ? new Date(reminder.end_at) : null;
    const end = input("datetime-local", to ? toLocalInputValue(to) : "", "Ends");
    const tick = Object.assign(input("checkbox", "on", "All day"), { checked: reminderDueText.whole(from, to) });
    const last = tick.checked ? new Date(to - 60000) : to || from;
    const firstDay = input("date", toLocalInputValue(from).slice(0, 10), "First day");
    const lastDay = input("date", toLocalInputValue(last).slice(0, 10), "Last day");
    const keepLength = (start, stop) => {
      let was = start.value;
      start.addEventListener("input", () => {
        const by = new Date(start.value) - new Date(was);
        if (by && stop.value) stop.value = toLocalInputValue(new Date(new Date(stop.value).getTime() + by)).slice(0, stop.value.length);
        if (start.value) was = start.value;
      });
    };
    keepLength(dueInput, end);
    keepLength(firstDay, lastDay);
    const toggle = document.createElement("label");
    toggle.className = "row align-center checkbox-label small reminder-event-toggle";
    toggle.append(tick, Object.assign(document.createElement("span"), { textContent: "All day" }));
    const timed = [editField("When", dueInput, "is-pair"), editField("Ends", end, "is-pair")];
    const whole = [editField("First day", firstDay, "is-pair"), editField("Last day", lastDay, "is-pair")];
    const show = () => {
      for (const field of timed) field.classList.toggle("hidden", tick.checked);
      for (const field of whole) field.classList.toggle("hidden", !tick.checked);
    };
    //: The days follow the tick, so what was set before it is what the other pair opens on.
    tick.addEventListener("change", () => {
      if (tick.checked) [firstDay.value, lastDay.value] = [dueInput.value.slice(0, 10), (end.value || dueInput.value).slice(0, 10)];
      else {
        const at = presetDate.time();
        const later = at < "23" ? `${String(+at.slice(0, 2) + 1).padStart(2, "0")}${at.slice(2)}` : "23:59";
        [dueInput.value, end.value] = [`${firstDay.value}T${at}`, `${lastDay.value}T${later}`];
      }
      show();
    });
    show();
    //: As the API takes them, or an Error whose words say what is wrong.
    const read = () => {
      const [start, stop] = tick.checked ? [`${firstDay.value}T00:00`, `${lastDay.value}T23:59`] : [dueInput.value, end.value];
      if (stop && new Date(stop) < new Date(start)) throw Object.assign(new Error("The event ends before it starts."), { field: tick.checked ? lastDay : end });
      return { due_at: new Date(start).toISOString(), end_at: stop ? new Date(stop).toISOString() : null };
    };
    return { fields: [...timed, ...whole, toggle], read, was: read() };
  }

  //: **Only what was changed here is sent.** A form open since before another window saved the same
  //: reminder wrote every field back and undid that save.
  function reminderKeepChanged(before, after) {
    for (const key of Object.keys(after)) if (JSON.stringify(after[key]) === JSON.stringify(before[key])) delete after[key], delete before[key];
  }

  //: `leave`: called once the form is done with (saved or left), when it stands in a sheet and not in its own row (the calendar's card).
  function reminderEditForm(reminder, leave = null) {
    if (forms.has(reminder.id)) return Object.assign(forms.get(reminder.id), { leave });
    const wrap = Object.assign(document.createElement("div"), { leave });
    wrap.className = "reminder-edit";
    forms.set(reminder.id, wrap);
    const textInput = document.createElement("input");
    textInput.dataset.mention = "";
    textInput.type = "text";
    textInput.maxLength = 500;
    textInput.value = reminder.text;
    textInput.dataset.autocorrect = "";
    textInput.setAttribute("aria-label", "Reminder text"); // L-ui-modernisation-424
    const dueInput = document.createElement("input");
    dueInput.type = "datetime-local";
    dueInput.value = toLocalInputValue(reminder.due_at);
    dueInput.setAttribute("aria-label", "Due");
    const times = reminder.kind === "event" ? eventTimes(reminder, dueInput) : null;
    const prioritySelect = buildSelect(
      [
        ["normal", "Normal"],
        ["low", "Low"],
        ["high", "High"],
      ],
      reminder.priority || "normal"
    );
    prioritySelect.title = "Priority";
    const recurringSelect = repeatSelect(reminder.recurring, reminder.repeat_words);
    //: A repeat counted in another zone says so where it is chosen; picking another is on the person's clock.
    if (reminder.repeat_zone) recurringSelect.selectedOptions[0].textContent = reminder.repeat_words.replace(/^./, (c) => c.toUpperCase());
    const alertNow = Number(reminder.alert_minutes) || 0;
    const alertSelect = alertChoice(alertNow, reminder.alert_words);
    //: Details, place, people and importance (L-general-1565): sent whole on Save, an empty one clears.
    const descriptionInput = document.createElement("textarea");
    descriptionInput.rows = 2;
    descriptionInput.maxLength = 2000;
    descriptionInput.value = reminder.description || "";
    descriptionInput.dataset.autocorrect = "";
    descriptionInput.setAttribute("aria-label", "Reminder details");
    const placeInput = document.createElement("input");
    placeInput.type = "text";
    placeInput.maxLength = 200;
    placeInput.value = reminder.location || "";
    placeInput.setAttribute("aria-label", "Place");
    const peopleInput = document.createElement("input");
    peopleInput.type = "text";
    peopleInput.maxLength = 500;
    peopleInput.value = (reminder.people || []).join(", ");
    peopleInput.placeholder = "Names, separated by commas";
    peopleInput.setAttribute("aria-label", "People");
    const importanceSelect = buildSelect([["normal", "Normal"], ["important", "Important"], ["critical", "Critical"]], reminder.importance || "normal");
    importanceSelect.title = "Importance";
    importanceSelect.setAttribute("aria-label", "Importance");
    const peopleOf = (text) => text.split(",").map((name) => name.trim()).filter(Boolean);
    const row = document.createElement("div");
    row.className = "row";
    row.appendChild(
      smallButton("Save", "", async () => {
        const text = textInput.value.trim();
        if (!text || !(times || dueInput.value)) {
          toast("A reminder needs text and a time.", "info");
          return;
        }
        let moved = null;
        try {
          moved = times?.read();
        } catch (error) {
          //: "Invalid time value" is an emptied start; the other words are ours.
          toast(error.field ? error.message : "An event needs a start.", "info");
          return (error.field || dueInput).focus();
        }
        //: **The time goes only when it changed** (INBOX 1468). An overdue
        //: reminder's own past time was sent back on every Save and refused as a
        //: past date, so no overdue or repeating-overdue reminder could be edited.
        const timeChanged = dueInput.value !== toLocalInputValue(reminder.due_at);
        const before = { text: reminder.text, priority: reminder.priority || "normal", recurring: reminder.recurring || "none", alert_minutes: alertNow, description: reminder.description || "", location: reminder.location || "", people: reminder.people || [], importance: reminder.importance || "normal" };
        const after = { text, priority: prioritySelect.value, recurring: recurringSelect.value, alert_minutes: Number(alertSelect.value), description: descriptionInput.value.trim(), location: placeInput.value.trim(), people: peopleOf(peopleInput.value), importance: importanceSelect.value };
        reminderKeepChanged(before, after);
        if (moved) {
          if (JSON.stringify(moved) !== JSON.stringify(times.was)) Object.assign(before, times.was), Object.assign(after, moved);
        } else if (timeChanged) {
          before.due_at = reminder.due_at;
          after.due_at = new Date(dueInput.value).toISOString();
        }
        if (!Object.keys(after).length) return close(false);
        editingReminderId = null;
        try {
          const action = await reminderPutUndoably(reminder.id, "Edited a reminder", before, after);
          forms.delete(reminder.id);
          if (wrap.leave) wrap.leave(); else backToEdit(reminder.id);
          //: The same Undo toast delete and snooze give (it was Ctrl+Z only).
          toastAction(`Saved ${toastName(text, "the reminder")}.`, "Undo", async () => {
            settleUndoFromToast(action);
            await action.undo().catch((e) => toast(e.message, true));
            toast(`Put back ${toastName(reminder.text, "the reminder")}.`);
          });
        } catch (error) {
          //: A refusal (a new time already gone) says why and keeps the form.
          if (!wrap.leave) editingReminderId = reminder.id;
          if (error.isLockout) return;
          toast(error.message || voiceLine("failed", "save that reminder"), true);
          dueInput.setAttribute("aria-invalid", "true");
          dueInput.focus();
        }
      }, false)
    );
    //: Escape on a changed form keeps what was typed for the next Edit, as the meeting's wrap-up does; Cancel drops it.
    const close = async (keep) => {
      if (keep) toast(`Not saved yet. Edit ${toastName(reminder.text, "the reminder")} again to go on.`, "info");
      else forms.delete(reminder.id);
      editingReminderId = null;
      if (wrap.leave) return wrap.leave();
      await loadReminders();
      backToEdit(reminder.id);
    };
    row.appendChild(
      smallButton("Cancel", "", () => close(false))
    );
    addAbout(wrap, reminder);
    wrap.append(
      editField(times ? "Event" : "Reminder", textInput, "is-whole"),
      ...(times ? times.fields : [editField("When", dueInput, "is-pair")]),
      editField("Repeat", recurringSelect),
      editField("Alert", alertSelect),
      editField("Priority", prioritySelect),
      editField("Importance", importanceSelect),
      editField("Place", placeInput, "is-pair"),
      editField("People", peopleInput, "is-whole"),
      editField("Details", descriptionInput, "is-whole"),
      row
    );
    //: Enter saves and Escape cancels, from any field in the form: the two
    //: keys every inline editor answers. Only the buttons did before.
    wrap.addEventListener("keydown", (event) => {
      if (event.isComposing) return;
      if (event.key === "Escape") {
        event.preventDefault();
        event.stopPropagation();
        close(changed(wrap));
      } else if ((event.key === "Enter" && event.target.tagName === "INPUT") || (event.key.toLowerCase() === "s" && (event.ctrlKey || event.metaKey))) {
        //: Ctrl+S saves the form too (L-world-class-102), before the global chord says "nothing here".
        event.preventDefault();
        event.stopPropagation();
        row.querySelector("button")?.click();
      }
    });
    openedAs(wrap, reminder);
    setTimeout(() => textInput.focus(), 0);
    return wrap;
  }

  async function snoozeReminderTo(reminder, when) {
    const before = { due_at: reminder.due_at, done: Boolean(reminder.done) };
    const put = (body) =>
      apiJson(`/reminders/${reminder.id}?tz_offset_minutes=${-new Date().getTimezoneOffset()}`, { method: "PUT", body: JSON.stringify({ ...body, restore: true }) });
    //: `snoozed`: only the snooze itself teaches the suggested times, not its undo or redo (L-chat-2238).
    try {
      await put({ due_at: when.toISOString(), done: false, snoozed: true });
    } catch (error) {
      return toast(error.message, true);
    }
    loadReminders();
    //: Undo puts the old time and state back (WORLD_CLASS_PLAN row 32, from
    //: the world-class branch's 2d867a1); `restore` lets a time already past
    //: through (an overdue reminder is the one that gets snoozed).
    const back = async () => {
      await put(before);
      loadReminders();
    };
    const action = pushUndo("Snoozed a reminder", back, async () => {
      await put({ due_at: when.toISOString(), done: false });
      loadReminders();
    });
    toastAction(`Snoozed to ${reminderDueText(when)}.`, "Undo", async () => {
      settleUndoFromToast(action);
      await back();
    });
  }

  //: Completing a repeating reminder rolls it on to its next time, read by the server from
  //: the rule (every weekday, the last Friday of the month) in this person's own days; its
  //: undo puts the due time back.
  loadReminders.roll = async function (reminder, before) {
    const rolled = await apiJson(`/reminders/${reminder.id}/complete?tz_offset_minutes=${-new Date().getTimezoneOffset()}&expected_due_at=${encodeURIComponent(reminder.due_at)}`, { method: "POST" }).catch((error) => void (error.status === 409 || toast(error.message, true)));
    //: A 409 means another tab or press already rolled this occurrence: show the new time, roll nothing.
    if (!rolled) {
      //: Nothing rolled, so the box is not ticked; an unchanged row is not rebuilt by the reload.
      const box = document.querySelector(`#reminder-groups li[data-id="${reminder.id}"] input[type="checkbox"]`);
      if (box) box.checked = false;
      return loadReminders();
    }
    const put = (body) => async () => {
      await apiJson(`/reminders/${reminder.id}`, { method: "PUT", body: JSON.stringify({ ...body, restore: true }) });
      loadReminders();
    };
    pushUndo(rolled.done ? "Completed a reminder" : "Rescheduled a reminder", put(before), put({ due_at: rolled.due_at, done: rolled.done }));
    loadReminders();
    toast(rolled.done ? "Reminder done." : voiceLine("done", `Rescheduled to ${reminderDueText(rolled.due_at)}`));
    if (reminder.entry_id) loadReminders.act("outcome", reminder);
  };

  //: A reminder to the bin, and its Undo restores rather than recreating (row 30).
  loadReminders.binOne = async function (reminder) {
    try {
      await apiJson(`/reminders/${reminder.id}`, { method: "DELETE" });
    } catch (error) {
      return toast(error.message, true);
    }
    loadReminders();
    const restore = async () => {
      await apiJson(`/reminders/${reminder.id}/restore`, { method: "POST" });
      loadReminders();
    };
    const rebin = async () => {
      await apiJson(`/reminders/${reminder.id}`, { method: "DELETE" });
      loadReminders();
    };
    const action = pushUndo("Moved a reminder to the bin", restore, rebin);
    toastAction(`Moved ${toastName(reminder.text, "the reminder")} to the bin.`, "Undo", async () => {
      settleUndoFromToast(action);
      await restore().catch((e) => toast(e.message, true));
      toast(`Restored ${toastName(reminder.text, "the reminder")}.`);
    }, { also: GO_TO_BIN });
  };

  //: **Duplicate** (L-timeline-1722): the same reminder made again, every detail kept
  //: (note or document, priority, repeat, alert, place, people, an event's length).
  //: Its time is kept while it is still ahead; a past or done one's copy is due at the
  //: next whole hour, since a new reminder may not be due in the past. Undo bins the copy.
  loadReminders.duplicate = async function (reminder) {
    const now = Date.now();
    const was = new Date(reminder.due_at).getTime();
    const due = !reminder.done && was > now ? was : Math.ceil((now + 60000) / 3600000) * 3600000;
    const end = reminder.end_at ? new Date(new Date(reminder.end_at).getTime() + (due - was)).toISOString() : null;
    const keep = ["entry_id", "document_id", "priority", "recurring", "repeat_zone", "alert_minutes", "description", "location", "people", "importance", "kind"];
    //: `like`: the days a repeat leaves out and the day of the month it means are the server's to copy.
    const body = { text: reminder.text, due_at: new Date(due).toISOString(), end_at: end, like: reminder.id };
    for (const key of keep) if (reminder[key] != null) body[key] = reminder[key];
    try {
      const made = await apiJson("/reminders", { method: "POST", body: JSON.stringify(body) });
      await loadReminders();
      reminderMadeUndo(made);
      toastAction(`Duplicated ${toastName(reminder.text, "the reminder")}.`, "Show it", () => flashReminder(made.id), { go: { open: "reminder", id: made.id } });
    } catch (e) {
      toast(e.message, true);
    }
  };

  //: Opens a reminder in Google Calendar's or Outlook's add-event page, in a new
  //: tab that cannot reach back. The tab is opened on the press, before the
  //: address is fetched, or a pop-up blocker refuses it; `noopener` in the
  //: features would return no handle to point at the address, so the link back
  //: is cut by hand.
  async function calendarPage(id, provider) {
    const tab = window.open("about:blank", "_blank");
    if (tab) tab.opener = null;
    try {
      const links = await apiJson(`/reminders/${id}/calendar-links`);
      if (tab) tab.location.href = links[provider];
      else window.open(links[provider], "_blank", "noopener,noreferrer");
    } catch (error) {
      tab?.close();
      toast(error.message || voiceLine("failed", "open the calendar page"), true);
    }
  }

  //: The new-reminder form as a sheet below 1100 (wiring.js `openReminderCompose` fetches this file first).
  function reminderComposeOpen() {
    const form = $("reminder-compose");
    if (!form) return;
    loadReminders.view("list");
    // The sentence box (its times need no model, UX-01), or the Reminder field while More options is open.
    const field = () => ($("reminder-more").open ? $("reminder-text") : $("reminder-magic"));
    // The new look has no form on the page at any width.
    if (!document.documentElement.dataset.design && !window.matchMedia(REMINDER_SHEET).matches) {
      field()?.focus();
      return;
    }
    if (reminderComposeSheetClose) return;
    const home = form.parentElement;
    const next = form.nextElementSibling;
    reminderComposeSheetClose = openSheet({
      label: "New reminder",
      name: "reminder-compose",
      returnFocus: $("reminders-new"),
      build: (card) => {
        card.classList.add("reminder-compose-card");
        card.appendChild(form);
      },
      onClose: () => {
        reminderComposeSheetClose = null;
        home.insertBefore(form, next && next.parentElement === home ? next : null);
      },
    });
    field()?.focus();
  }

  //: **The event fold** of the compose form (L-timeline-22, 23): the checkbox shows an end, a place (`location`) and people (names,
  //: by commas); an event may start in the past, so the date's floor goes while it is on. Loaded on the first tick.
  const EVENT_IDS = ["reminder-end-date", "reminder-end-time"];
  const DETAIL_IDS = ["reminder-description", "reminder-location", "reminder-people"];
  const eventFold = {
    toggle() {
      const on = $("reminder-is-event").checked;
      $("reminder-event-fields").classList.toggle("hidden", !on);
      if (on) $("reminder-date").removeAttribute("min"); else $("reminder-date").min = toLocalInputValue(new Date()).slice(0, 10);
    },
    //: The one builder (the calendar add sheet's Event tab calls it too): `startValue` is a local "YYYY-MM-DDTHH:MM", `people` names by commas.
    //: `allDay` runs from the start's midnight to 23:59 of the last day (ai/event_times.py).
    build(startValue, { endDate = "", endTime = "", place = "", people = "", allDay = false }) {
      const [day, clock] = startValue.split("T");
      if (allDay) [endDate, endTime] = [endDate || day, "23:59"];
      const endClock = endTime || (clock && endDate ? clock : "");
      const end = endClock ? new Date(`${endDate || day}T${endClock}`) : null;
      if (end && end < new Date(startValue)) throw new Error("The event ends before it starts.");
      const names = people.split(",").map((name) => name.trim()).filter(Boolean);
      return { kind: "event", end_at: end ? end.toISOString() : null, location: place.trim(), people: names };
    },
    //: The detail any reminder carries (L-general-1565): details, place, people, importance; an empty field is not sent.
    detail() {
      const names = $("reminder-people").value.split(",").map((name) => name.trim()).filter(Boolean);
      return { description: $("reminder-description").value.trim(), location: $("reminder-location").value.trim(), people: names, alert_minutes: Number($("reminder-alert").value) || null, importance: $("reminder-importance").value };
    },
    fields(startValue) {
      return { ...eventFold.detail(), ...eventFold.build(startValue, { endDate: $("reminder-end-date").value, endTime: $("reminder-end-time").value, place: $("reminder-location").value, people: $("reminder-people").value }) };
    },
    reset() {
      for (const id of DETAIL_IDS) $(id).value = "";
      $("reminder-importance").value = "normal";
      $("reminder-alert").value = "0";
      $("reminder-is-event").checked = false;
      for (const id of EVENT_IDS) $(id).value = "";
      eventFold.toggle();
    },
  };

  //: The hours reminders are usually acted on, offered under the fixed Quick set times (Adapt to me, L-chat-2238).
  async function usualTimes() {
    if (!$("reminder-presets-menu").open) return;
    //: The named times as this person's clock and usual time say them: "Tomorrow 8:30am", "Tonight 19:00".
    for (const button of document.querySelectorAll("#reminder-presets [data-preset]")) button.textContent = presetDate.label(button.dataset.preset) || button.textContent;
    const { hours } = await apiJson("/adapt/reminder-hours", { silent: true }).catch(() => ({ hours: [] }));
    for (const old of document.querySelectorAll("#reminder-presets [data-usual]")) old.remove();
    for (const hour of hours) {
      const when = new Date();
      if (when.getHours() >= hour) when.setDate(when.getDate() + 1);
      when.setHours(hour, 0, 0, 0);
      const button = document.createElement("button");
      button.type = "button";
      button.className = "doc-dock-menu-item";
      button.textContent = `Usual time ${String(hour).padStart(2, "0")}:00`;
      button.dataset.usual = hour;
      button.addEventListener("click", () => {
        setDue(toLocalInputValue(when.toISOString()));
        if (!$("reminder-text").value.trim()) $("reminder-text").focus();
      });
      $("reminder-presets").append(button);
    }
  }

  //: A half-typed reminder outlives a reload, as a note's words do. Written as the page goes, so a box
  //: emptied by any path leaves nothing; sealed at a lock (vault-unlock.js KEPT_TEXT_KEYS).
  function keepComposeDraft(boxes) {
    const words = () => boxes.map((box) => box.value);
    const kept = prefs.get("reminder-draft", "");
    if (kept && !words().some(Boolean)) {
      JSON.parse(kept).forEach((value, i) => {
        boxes[i].value = value;
        boxes[i].dispatchEvent(new Event("input", { bubbles: true }));
      });
      if (boxes[1].value) $("reminder-more").open = true;
    }
    prefs.remove("reminder-draft");
    addEventListener("pagehide", () => (!inPrivate() && words().some((word) => word.trim()) ? prefs.set("reminder-draft", JSON.stringify(words())) : prefs.remove("reminder-draft")));
  }
  keepComposeDraft([$("reminder-magic"), $("reminder-text")]);

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  //: The event fold and the usual times ride on `snoozeReminderTo`, which is already
  //: global: more names would break the shared-scope cap. The outcome line and the
  //: triage sheet are `reminder-triage.js`'s.
  Object.assign(snoozeReminderTo, { event: eventFold, usualTimes, calendarPage, repeatSelect, alertChoice });
  Object.assign(window, { reminderEditForm, snoozeReminderTo, reminderComposeOpen });

  //: The next page of done reminders when the end of the list scrolls into view
  //: (a button too, for a keyboard and for a browser with no observer).
  remindersDone.watch = function (ul) {
    const mine = remindersDone.token;
    if (!remindersDone.cursor) return;
    const more = document.createElement("button");
    more.type = "button";
    more.className = "ghost small reminders-done-more";
    more.textContent = "Show more completed";
    ul.after(more);
    let busy = false;
    const observer = "IntersectionObserver" in window
      ? new IntersectionObserver((seen) => { if (seen.some((e) => e.isIntersecting)) next(); }, { rootMargin: "200px" })
      : null;
    async function next() {
      if (busy || mine !== remindersDone.token || !remindersDone.cursor) return;
      busy = true;
      try {
        const response = await api(`/reminders?only_done=true&limit=${remindersDone.page}${remindersDone.q || ""}&cursor=${encodeURIComponent(remindersDone.cursor)}`);
        const rows = await response.json();
        if (mine !== remindersDone.token) return;
        remindersDone.cursor = response.headers.get("X-Next-Cursor");
        for (const reminder of rows) ul.appendChild(reminderItem(reminder, "Done"));
      } catch {
        return;
      } finally {
        busy = false;
      }
      if (!remindersDone.cursor) {
        observer?.disconnect();
        more.remove();
      }
    }
    more.addEventListener("click", next);
    observer?.observe(more);
  };

  //: `loadReminders.tick`, once the file is in.
  loadReminders.ticked = async (reminder, checkbox) => {
    const before = { due_at: reminder.due_at, done: reminder.done };
    //: A repeating one rolls on to its next time instead (`roll`).
    if (checkbox.checked && reminder.recurring && reminder.recurring !== "none") return loadReminders.roll(reminder, before);
    if (await reminderPutUndoably(reminder.id, checkbox.checked ? "Completed a reminder" : "Reopened a reminder", before, { done: checkbox.checked }, checkbox.checked ? voiceLine("done", "Reminder done") : "").catch((e) => ((checkbox.checked = reminder.done), toast(e.message, true), false)) === false) return;
    //: A reminder ticked off: Atlas looks proud (INBOX 742).
    if (checkbox.checked) {
      atlasOn("done");
      reminder.entry_id && loadReminders.act("outcome", reminder);
    }
  };

  //: Here, loaded with the Reminders tab (lazy-entries.js), for the boot gzip budget. A window narrowed mid-sentence hid the form with the caret in it: the sheet takes it over, and widening gives it back to the page.
  matchMedia(REMINDER_SHEET).addEventListener("change", ({ matches }) => {
    if (document.documentElement.dataset.design) return;
    if (matches ? !$("reminder-compose")?.contains(document.activeElement) : !reminderComposeSheetClose) return;
    if (!matches) reminderComposeSheetClose();
    openReminderCompose();
  });
  //: Settings, Import & export offers the same import (L-general-4741): the
  //: Reminders page is built first, so its file box is wired and listening.
  const pickCalendar = () => {
    surfaceBuild("reminders");
    $("reminders-import-ics-file").click();
  };
  onSurface("settings-data", () => $("import-calendar").addEventListener("click", pickCalendar));
  //: "Add all to calendar (.ics)" in the Reminders dock's More menu: every open
  //: reminder in this space, one file. The menu closes first so the save
  //: dialog (or the desktop's saved-to toast) is not drawn under it.
  // Shift the due time by a number of minutes, from whatever is there now.
  function nudgeDue(minutes) {
    const raw = $("reminder-due").value;
    const base = raw && !Number.isNaN(new Date(raw).getTime()) ? new Date(raw) : new Date();
    base.setMinutes(base.getMinutes() + minutes);
    setDue(toLocalInputValue(base.toISOString()));
  }

  // Nudges: adjusting an existing time is far quicker than retyping one.
  //: Each nudge fades the readout in (`.stepper-fresh`), so the change is seen
  //: where it lands. Arrow keys on a focused stepper nudge too (DESIGN.md
  //: "Stepper"): up or right later, down or left earlier, by 15 minutes, and
  //: by a day with Shift. Nudges keep a running total; Reset (shown once it is non-zero) undoes exactly that. Typing or saving restarts it.
  let dueNudgeNet = 0;
  const dueNudgeReset = document.createElement("button");
  dueNudgeReset.type = "button";
  dueNudgeReset.className = "ghost small stepper-reset hidden";
  dueNudgeReset.title = "Put the time back";
  dueNudgeReset.setAttribute("aria-description", "Put the time back to where it was before the steppers");
  setLabel(dueNudgeReset, "ph:arrow-counter-clockwise Reset");

  function clearDueNudges() {
    dueNudgeNet = 0;
    dueNudgeReset.classList.add("hidden");
  }
  function nudgeDueShown(minutes) {
    nudgeDue(minutes);
    dueNudgeNet += minutes;
    dueNudgeReset.classList.toggle("hidden", dueNudgeNet === 0);
    const readout = $("reminder-due-readout");
    readout.classList.remove("stepper-fresh");
    void readout.offsetWidth;
    readout.classList.add("stepper-fresh");
  }
  //: **The page's two views** (L-general-8507): "list", the reminders and their add form, or "open", every loose end in
  //: the notebook (still-open.js). The tab itself always opens on the reminders; the other view has its own address, so
  //: Back from a note opened there returns to it.
  loadReminders.view = (name) => {
    const open = name === "open";
    const was = !$("still-open").classList.contains("hidden");
    for (const tab of $("reminders-views").children) {
      const on = tab.dataset.view === (open ? "open" : "list");
      tab.setAttribute("aria-selected", on);
      tab.tabIndex = on ? 0 : -1;
    }
    $("tab-reminders").classList.toggle("is-still-open", open);
    $("still-open").classList.toggle("hidden", !open);
    $("reminder-list-card").classList.toggle("hidden", open);
    if (open !== was) recordTabVisit("reminders", open ? "still-open" : "list"); // two sections, so one is never taken for a closer look at the other
    if (open) return ensureModule("stillOpen").then((ok) => (ok && window.stillOpen ? stillOpen.show() : lazyLoadFailed("Still open")));
    setTimeout(() => ensureModule("stillOpen").then((ok) => ok && stillOpen.count()).catch(() => {}), 600);
    return undefined;
  };
  openHistoryEntry.reminders = (section) => loadReminders.view(section === "still-open" ? "open" : "list");

  onSurface("reminders", () => {
    $("reminders-views").addEventListener("click", (event) => {
      const tab = event.target.closest("[data-view]");
      if (tab) loadReminders.view(tab.dataset.view);
    });
    dueNudgeReset.addEventListener("click", () => {
      if (dueNudgeNet) nudgeDue(-dueNudgeNet);
      dueNudgeNet = 0;
      dueNudgeReset.classList.add("hidden");
    });
    document.querySelector("#reminder-due-row .stepper-pair")?.after(dueNudgeReset);
    $("reminder-due-nudge-down").addEventListener("click", () => nudgeDueShown(-15));
    $("reminder-due-nudge-up").addEventListener("click", () => nudgeDueShown(15));
    $("reminder-due-day-down").addEventListener("click", () => nudgeDueShown(-60 * 24));
    $("reminder-due-day-up").addEventListener("click", () => nudgeDueShown(60 * 24));
    for (const stepper of document.querySelectorAll("#reminder-due-row .stepper")) {
      stepper.addEventListener("keydown", (event) => {
        const sign = { ArrowUp: 1, ArrowRight: 1, ArrowDown: -1, ArrowLeft: -1 }[event.key];
        if (!sign || event.altKey || event.ctrlKey || event.metaKey) return;
        event.preventDefault();
        nudgeDueShown(sign * (event.shiftKey ? 60 * 24 : 15));
      });
    }
    for (const id of ["reminder-date", "reminder-time"]) $(id).addEventListener("input", clearDueNudges);
    //: Adding the reminder ends the nudging (delegated: #reminder-add has its own handler).
    $("reminder-add").parentElement.addEventListener("click", (event) => {
      if (event.target.closest("#reminder-add")) clearDueNudges();
    });
    $("reminders-export-ics").addEventListener("click", () => {
      $("reminders-more-menu").removeAttribute("open");
      downloadFromApi("/reminders/export.ics", "tessellate-reminders.ics");
    });

    $("reminders-print").addEventListener("click", () => {
      $("reminders-more-menu").removeAttribute("open");
      printList("reminders");
    });

    //: "Import a calendar (.ics)" (TIMELINE_PLAN decision 17): every event a
    //: reminder can hold comes in, a bad one is named by its line and the rest
    //: kept, and Undo bins exactly the reminders it added.
    $("reminders-import-ics").addEventListener("click", () => {
      $("reminders-more-menu").removeAttribute("open");
      $("reminders-import-ics-file").click();
    });
    //: Whole sentences, and nothing said about what did not happen (L-general-8501).
    const icsImportSaid = ({ added, updated, once, skipped }) => {
      const said = [];
      if (added.length) said.push(`${nounCount(added.length, "reminder")} came in.`);
      if (updated.length) said.push(`${nounCount(updated.length, "reminder")} ${updated.length === 1 ? "was" : "were"} brought up to date.`);
      const more = (list, did) => (list.length > 1 ? ` ${list.length - 1} more ${list.length === 2 ? "was" : "were"} ${did}.` : "");
      if (once.length) said.push(`"${once[0].text.slice(0, 60)}" came in once: its repeat cannot be kept.${more(once, "brought in the same way")}`);
      if (skipped.length) {
        const { line, text, reason } = skipped[0];
        const what = text ? `"${text.slice(0, 60)}"` : `Line ${line}`;
        said.push(`${what} was left out: ${reason.replace(/^line \d+: /, "")}.${more(skipped, "left out")}`);
      }
      return said.join(" ") || "That file has no reminders in it.";
    };
    $("reminders-import-ics-file").addEventListener("change", async (event) => {
      const file = event.target.files?.[0];
      event.target.value = "";
      if (!file) return;
      const form = new FormData();
      form.append("file", file);
      form.append("tz_offset_minutes", String(-new Date().getTimezoneOffset()));
      let result;
      try {
        result = await (await api.upload("/reminders/import.ics", form)).json();
      } catch (error) {
        toast(error.message, true);
        return;
      }
      loadReminders();
      const message = icsImportSaid(result);
      const each = (path, method) => async () => {
        for (const id of result.added) await apiJson(path(id), { method });
        loadReminders();
      };
      if (!result.added.length) return void toast(message, "info");
      offerUndo("Imported reminders", message, each((id) => `/reminders/${id}`, "DELETE"), each((id) => `/reminders/${id}/restore`, "POST"));
    });
  });
  //: **Every reminder act undoes** (TIMELINE_PLAN 11 row 1): create, complete
  //: and edit join delete, snooze and clear on the app's one stack. A PUT's
  //: inverse is the PUT of the fields it changed, as they were.
  async function reminderPutUndoably(id, label, before, after, message = "") {
    const put = (body) => async () => {
      await apiJson(`/reminders/${id}`, { method: "PUT", body: JSON.stringify(body) });
      await loadReminders();
    };
    await put(after)();
    //: `restore`: the time it goes back to may be past (an overdue one edited); `message` adds a toast with Undo (L-general-659).
    if (message) { const [undo, redo] = [put({ ...before, restore: true }), put({ ...after, restore: true })]; return offerUndo(label, message, undo, redo); }
    return pushUndo(label, put({ ...before, restore: true }), put({ ...after, restore: true }));
  }
  //: One heading and keyed list per non-empty group; Done counts the server's total, not the page on screen.
  loadReminders.draw = function drawReminderGroups(groupsBox, groups, doneTotal) {
    for (const label of ["Overdue", "Today", "Tomorrow", "Next 7 days", "Later", "Done", "Done recently"]) {
      const items = groups[label] || [];
      if (!items.length) continue;
      const heading = document.createElement("h3");
      heading.className = `reminder-group-head${label === "Overdue" ? " group-overdue" : ""}`;
      const text = document.createElement("span");
      text.textContent = label;
      const count = document.createElement("span");
      count.className = "group-count";
      //: Done counts the server's total, not the page on screen.
      count.textContent = label === "Done" ? doneTotal : items.length;
      heading.append(text, ...(label === "Done recently" ? [] : [count])); // five of them is not a count of anything
      if (label === "Overdue") {
        const triage = smallButton("ph:funnel Sort out", "Keep, bin or reschedule each", () =>
          loadReminders.act("triage", items)
        );
        heading.appendChild(triage);
      }
      groupsBox.appendChild(heading);
      const ul = document.createElement("ul");
      ul.className = "entry-list";
      ul.dataset.group = label;
      //: Keyed by id (L462): an unchanged row is the node already drawn, so only a changed row is rebuilt.
      //: The signature carries what the row shows that the reminder does not: its group, its "in 5 minutes", the edit form.
      for (const reminder of items) {
        //: The row being edited is never rebuilt under the words being typed (every minute, or as it came due).
        const sig = editingReminderId === reminder.id ? "edit" : `${label}|${relativeWhen(reminder.due_at)}|${JSON.stringify(reminder)}`;
        ul.appendChild(reminderRows.row(reminder.id, sig, () => reminderItem(reminder, label)));
      }
      groupsBox.appendChild(ul);
      if (label === "Done") remindersDone.watch(ul);
    }
  };
  //: Nothing in this filter, but reminders do exist elsewhere.
  loadReminders.none = (groupsBox, q, everything) => {
    if (!everything && !q) return;
    const none = document.createElement("p");
    none.className = "muted";
    none.textContent = q ? `No reminders match “${q}”.` : reminderFilter === "done" ? "Nothing completed yet." : "All clear: nothing open.";
    groupsBox.appendChild(none);
  };
  //: A row ticked or binned from elsewhere is gone from the list when the page opens, before its own read is back.
  loadReminders.dropGone = (open) => {
    const held = new Set(open.map((r) => String(r.id)));
    for (const row of document.querySelectorAll("#reminder-groups li[data-id]")) if (!held.has(row.dataset.id)) row.remove();
  };
  window.reminderPutUndoably = reminderPutUndoably;
  setTimeout(() => ensureModule("reminderMonth"), 0);
})();
