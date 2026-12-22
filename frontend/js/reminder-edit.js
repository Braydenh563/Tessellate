//: The reminder edit form, split out of shell-reminders.js (the boot-script
//: gzip budget): only the one row being edited needs it. `reminderItem`
//: loads this file with `lazyScript` and swaps the form in; the Save and
//: Cancel handlers use the always-loaded `editingReminderId`, `reminderPutUndoably`
//: and `loadReminders`.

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

  function reminderEditForm(reminder) {
    const wrap = document.createElement("div");
    wrap.className = "inline-action";
    const textInput = document.createElement("input");
    textInput.type = "text";
    textInput.maxLength = 500;
    textInput.value = reminder.text;
    textInput.dataset.autocorrect = "";
    textInput.setAttribute("aria-label", "Reminder text"); // L-ui-modernisation-424
    const dueInput = document.createElement("input");
    dueInput.type = "datetime-local";
    dueInput.value = toLocalInputValue(reminder.due_at);
    dueInput.setAttribute("aria-label", "Due");
    const prioritySelect = buildSelect(
      [
        ["normal", "Normal"],
        ["low", "Low priority"],
        ["high", "High priority"],
      ],
      reminder.priority || "normal"
    );
    prioritySelect.title = "Priority";
    const recurringSelect = buildSelect(
      [
        ["none", "Once"],
        ["daily", "Daily"],
        ["weekly", "Weekly"],
        ["monthly", "Monthly"],
        //: A rule the menu has no word for (every weekday) is kept, not
        //: dropped to Once by a Save that only changed the text.
        ...(["none", "daily", "weekly", "monthly"].includes(reminder.recurring || "none") ? [] : [[reminder.recurring, reminder.repeat_words || reminder.recurring]]),
      ],
      reminder.recurring || "none"
    );
    recurringSelect.title = "Repeat";
    //: The early alert was only ever settable when a reminder was made (the
    //: quick add reads "1 day before"); the edit form had no way to change or
    //: clear it. 0 is the API's word for "no alert".
    const alertPresets = [[0, "No alert"], [10, "10 minutes before"], [30, "30 minutes before"], [60, "1 hour before"], [1440, "1 day before"], [10080, "1 week before"]];
    const alertNow = Number(reminder.alert_minutes) || 0;
    if (!alertPresets.some(([minutes]) => minutes === alertNow)) alertPresets.push([alertNow, reminder.alert_words || `${alertNow} minutes before`]);
    const alertSelect = buildSelect(alertPresets.map(([minutes, label]) => [String(minutes), label]), String(alertNow));
    alertSelect.title = "Alert";
    alertSelect.setAttribute("aria-label", "Alert");
    //: Details, place, people and importance (L-general-1565): sent whole on Save, an empty one clears.
    const descriptionInput = document.createElement("textarea");
    descriptionInput.rows = 2;
    descriptionInput.maxLength = 2000;
    descriptionInput.value = reminder.description || "";
    descriptionInput.placeholder = "Details";
    descriptionInput.dataset.autocorrect = "";
    descriptionInput.setAttribute("aria-label", "Reminder details");
    const placeInput = document.createElement("input");
    placeInput.type = "text";
    placeInput.maxLength = 200;
    placeInput.value = reminder.location || "";
    placeInput.placeholder = "Place";
    placeInput.setAttribute("aria-label", "Place");
    const peopleInput = document.createElement("input");
    peopleInput.type = "text";
    peopleInput.maxLength = 500;
    peopleInput.value = (reminder.people || []).join(", ");
    peopleInput.placeholder = "People, separated by commas";
    peopleInput.setAttribute("aria-label", "People");
    const importanceSelect = buildSelect([["normal", "Normal importance"], ["important", "Important"], ["critical", "Critical"]], reminder.importance || "normal");
    importanceSelect.title = "Importance";
    importanceSelect.setAttribute("aria-label", "Importance");
    const peopleOf = (text) => text.split(",").map((name) => name.trim()).filter(Boolean);
    const row = document.createElement("div");
    row.className = "row";
    //: One gap under the fields (INBOX 1468: Save sat flush under them, 0px).
    row.style.marginTop = "var(--space-2)";
    row.appendChild(
      smallButton("Save", "", async () => {
        const text = textInput.value.trim();
        if (!text || !dueInput.value) {
          toast("A reminder needs text and a time.", "info");
          return;
        }
        //: **The time goes only when it changed** (INBOX 1468). An overdue
        //: reminder's own past time was sent back on every Save and refused as a
        //: past date, so no overdue or repeating-overdue reminder could be edited.
        const timeChanged = dueInput.value !== toLocalInputValue(reminder.due_at);
        const before = { text: reminder.text, priority: reminder.priority || "normal", recurring: reminder.recurring || "none", alert_minutes: alertNow, description: reminder.description || "", location: reminder.location || "", people: reminder.people || [], importance: reminder.importance || "normal" };
        const after = { text, priority: prioritySelect.value, recurring: recurringSelect.value, alert_minutes: Number(alertSelect.value), description: descriptionInput.value.trim(), location: placeInput.value.trim(), people: peopleOf(peopleInput.value), importance: importanceSelect.value };
        if (timeChanged) {
          before.due_at = reminder.due_at;
          after.due_at = new Date(dueInput.value).toISOString();
        }
        editingReminderId = null;
        try {
          const action = await reminderPutUndoably(reminder.id, "Edited a reminder", before, after);
          //: The same Undo toast delete and snooze give (it was Ctrl+Z only).
          toastAction(`Saved ${toastName(text, "the reminder")}.`, "Undo", async () => {
            settleUndoFromToast(action);
            await action.undo().catch((e) => toast(e.message, true));
            toast(`Put back ${toastName(reminder.text, "the reminder")}.`);
          });
        } catch (error) {
          //: A refusal (a new time already gone) says why and keeps the form.
          editingReminderId = reminder.id;
          if (error.isLockout) return;
          toast(error.message || voiceLine("failed", "save that reminder"), true);
          dueInput.setAttribute("aria-invalid", "true");
          dueInput.focus();
        }
      }, false)
    );
    row.appendChild(
      smallButton("Cancel", "", () => {
        editingReminderId = null;
        loadReminders();
      })
    );
    const fields = document.createElement("div");
    fields.className = "row";
    fields.style.flexWrap = "wrap";
    for (const field of [dueInput, prioritySelect, recurringSelect, alertSelect, importanceSelect]) {
      //: The buttons beside them take the touch band's 44px floor below 820px;
      //: the fields take it too, or the due field sat 12px short (L193).
      field.style.height = "max(var(--control-h), var(--target-min))";
      fields.append(field);
    }
    wrap.append(textInput, fields, descriptionInput, placeInput, peopleInput, row);
    //: Enter saves and Escape cancels, from any field in the form: the two
    //: keys every inline editor answers. Only the buttons did before.
    wrap.addEventListener("keydown", (event) => {
      if (event.isComposing) return;
      if (event.key === "Escape") {
        event.preventDefault();
        event.stopPropagation();
        row.querySelectorAll("button")[1]?.click();
      } else if ((event.key === "Enter" && event.target.tagName === "INPUT") || (event.key.toLowerCase() === "s" && (event.ctrlKey || event.metaKey))) {
        //: Ctrl+S saves the form too (L-world-class-102), before the global chord says "nothing here".
        event.preventDefault();
        event.stopPropagation();
        row.querySelector("button")?.click();
      }
    });
    setTimeout(() => textInput.focus(), 0);
    return wrap;
  }

  //: Ticking a reminder asks how it went and appends that to its note
  //: (L-general-10), with the hash it read, so a meanwhile edit is a 409.
  async function askReminderOutcome(reminder) {
    if (!reminder.entry_id || (reminder.target_kind || "note") !== "note") return;
    const said = await promptDialog("How did it go? One line, or skip", "", { confirmLabel: "Add to note" });
    const line = String(said || "").replace(/\s+/g, " ").trim().slice(0, 300);
    if (!line) return;
    const write = async () => {
      try {
        const note = await apiJson(`/entries/${reminder.entry_id}`);
        if (typeof note.content !== "string") throw new Error("locked");
        const day = new Date().toLocaleDateString("en-CA");
        const content = `${note.content.replace(/\s+$/, "")}\n\nOutcome (${day}): ${line}`;
        const put = (text) => async () => { await apiJson(`/entries/${reminder.entry_id}`, { method: "PUT", body: JSON.stringify({ content: text }) }); };
        await apiJson(`/entries/${reminder.entry_id}`, { method: "PUT", body: JSON.stringify({ content, base_hash: note.content_hash }) });
        const action = pushUndo("Added an outcome to a note", put(note.content), put(content));
        toastAction("Added the outcome to its note.", "Undo", async () => {
          settleUndoFromToast(action);
          await put(note.content)();
        });
      } catch (e) {
        toast(voiceLine("failed", "add the outcome to its note", e.message), true, { action: ["Try again", write] });
      }
    };
    await write();
  }

  //: L-general-12: the overdue ones, one decision each (Still matters leaves it
  //: as it is, Drop moves it to the bin, Reschedule takes tomorrow 9am), or one
  //: decision for all of them. Applied together, with one Undo.
  function openOverdueTriage(items) {
    const choice = new Map(items.map((r) => [r.id, "keep"]));
    openSheet({
      label: "Overdue reminders",
      sub: "Decide each one, or apply one choice to all.",
      name: "reminder-triage",
      build: (card, close) => {
        const list = document.createElement("ul");
        list.className = "entry-list";
        const options = [["keep", "Still matters"], ["drop", "Drop"], ["move", "Reschedule"]];
        const paint = () => {
          for (const pick of list.querySelectorAll("select")) pick.value = choice.get(Number(pick.dataset.id));
        };
        for (const reminder of items) {
          const li = document.createElement("li");
          li.dataset.id = reminder.id;
          const text = document.createElement("span");
          text.className = "reminder-text";
          text.textContent = `${reminder.text} · ${relativeWhen(reminder.due_at)}`;
          const pick = buildSelect(options, "keep");
          pick.setAttribute("aria-label", `Decide: ${reminder.text}`);
          pick.dataset.id = reminder.id;
          pick.addEventListener("change", () => choice.set(reminder.id, pick.value));
          li.append(text, pick);
          list.appendChild(li);
        }
        const bulk = document.createElement("div");
        bulk.className = "row";
        const all = document.createElement("span");
        all.className = "muted";
        all.textContent = "Apply to all:";
        bulk.appendChild(all);
        for (const [value, label] of options) {
          bulk.appendChild(smallButton(label, `${label} for every overdue reminder`, () => {
            for (const r of items) choice.set(r.id, value);
            paint();
          }));
        }
        const apply = document.createElement("button");
        apply.type = "button";
        apply.textContent = "Apply";
        apply.addEventListener("click", async () => {
          const drops = items.filter((r) => choice.get(r.id) === "drop");
          const moves = items.filter((r) => choice.get(r.id) === "move");
          close();
          if (!drops.length && !moves.length) return;
          const when = presetDate("tomorrow").toISOString();
          const put = (r, body) => apiJson(`/reminders/${r.id}`, { method: "PUT", body: JSON.stringify({ ...body, restore: true }) });
          const forward = async () => {
            await Promise.all([...drops.map((r) => api(`/reminders/${r.id}`, { method: "DELETE" })), ...moves.map((r) => put(r, { due_at: when }))]);
            loadReminders();
          };
          const back = async () => {
            await Promise.all([...drops.map((r) => api(`/reminders/${r.id}/restore`, { method: "POST" })), ...moves.map((r) => put(r, { due_at: r.due_at }))]);
            loadReminders();
          };
          await forward().catch((e) => { toast(e.message, true); loadReminders(); });
          const action = pushUndo("Sorted overdue reminders", back, forward);
          toastAction(`Dropped ${drops.length}, rescheduled ${moves.length}.`, "Undo", async () => {
            settleUndoFromToast(action);
            await back();
          });
        });
        card.append(list, bulk, apply);
        paint();
      },
    });
  }

  async function snoozeReminderTo(reminder, when) {
    const before = { due_at: reminder.due_at, done: Boolean(reminder.done) };
    const put = (body) =>
      apiJson(`/reminders/${reminder.id}?tz_offset_minutes=${-new Date().getTimezoneOffset()}`, { method: "PUT", body: JSON.stringify({ ...body, restore: true }) });
    //: `snoozed`: only the snooze itself teaches the suggested times, not its undo or redo (L-chat-2238).
    await put({ due_at: when.toISOString(), done: false, snoozed: true });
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

  //: A reminder to the bin, and its Undo restores rather than recreating (row 30).
  loadReminders.binOne = async function (reminder) {
    await apiJson(`/reminders/${reminder.id}`, { method: "DELETE" });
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
    });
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
    const keep = ["entry_id", "document_id", "priority", "recurring", "alert_minutes", "description", "location", "people", "importance", "kind"];
    const body = { text: reminder.text, due_at: new Date(due).toISOString(), end_at: end };
    for (const key of keep) if (reminder[key] != null) body[key] = reminder[key];
    try {
      const made = await apiJson("/reminders", { method: "POST", body: JSON.stringify(body) });
      await loadReminders();
      reminderMadeUndo(made);
      toast(`Duplicated ${toastName(reminder.text, "the reminder")}.`);
    } catch (e) {
      toast(e.message, true);
    }
  };

  //: The new-reminder form as a sheet below 1100 (wiring.js `openReminderCompose` fetches this file first).
  function reminderComposeOpen() {
    const form = $("reminder-compose");
    if (!form) return;
    // The sentence box: its times need no model (UX-01).
    const field = () => $("reminder-magic") || $("reminder-text");
    if (!window.matchMedia(REMINDER_SHEET).matches) {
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
    build(startValue, { endDate = "", endTime = "", place = "", people = "" }) {
      const [day, clock] = startValue.split("T");
      const endClock = endTime || (clock && endDate ? clock : "");
      const end = endClock ? new Date(`${endDate || day}T${endClock}`) : null;
      if (end && end < new Date(startValue)) throw new Error("The event ends before it starts.");
      const names = people.split(",").map((name) => name.trim()).filter(Boolean);
      return { kind: "event", end_at: end ? end.toISOString() : null, location: place.trim(), people: names };
    },
    //: The detail any reminder carries (L-general-1565): details, place, people, importance; an empty field is not sent.
    detail() {
      const names = $("reminder-people").value.split(",").map((name) => name.trim()).filter(Boolean);
      return { description: $("reminder-description").value.trim(), location: $("reminder-location").value.trim(), people: names, importance: $("reminder-importance").value };
    },
    fields(startValue) {
      return { ...eventFold.detail(), ...eventFold.build(startValue, { endDate: $("reminder-end-date").value, endTime: $("reminder-end-time").value, place: $("reminder-location").value, people: $("reminder-people").value }) };
    },
    reset() {
      for (const id of DETAIL_IDS) $(id).value = "";
      $("reminder-importance").value = "normal";
      $("reminder-is-event").checked = false;
      for (const id of EVENT_IDS) $(id).value = "";
      eventFold.toggle();
    },
  };

  //: The hours reminders are usually acted on, offered under the fixed Quick set times (Adapt to me, L-chat-2238).
  async function usualTimes() {
    if (!$("reminder-presets-menu").open) return;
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

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  //: The outcome prompt and the triage sheet ride on `snoozeReminderTo`, which is
  //: already global: two more names would break the shared-scope cap.
  Object.assign(snoozeReminderTo, { askOutcome: askReminderOutcome, triage: openOverdueTriage, event: eventFold, usualTimes });
  Object.assign(window, { reminderEditForm, snoozeReminderTo, reminderComposeOpen });
})();
