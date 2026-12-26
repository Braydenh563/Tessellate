// Lazy: loaded by the first card or notice that names a reminder, or a note an act changed (answer-cite.js, ask-compose.js, shell-reminders.js).
// **Where a reminder stands is asked in one place** (owner, 2026-12-22): one marked done in Ask was still offered in the
// bell, and one undone with Ctrl+Z was still "Done" on both. Each kept its own copy; now each follows the reminder.
// The reminders slice is set after every act, undo and poll, so a set of it is the moment to ask the server again.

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

(() => {
  const followed = new Set(); // { id, el, tell, stood }
  let asked = 0;
  let soon = 0;

  //: `tell(now)` runs when the reminder's state changes from what was last told, never for the first answer when it
  //: matches `stood`, the state the caller drew itself from. Let go once its element has left the page.
  function followReminder(id, el, tell, stood) {
    for (const one of followed) if (one.el === el && one.id === id) followed.delete(one);
    followed.add({ id, el, tell, stood: stood ? stateKey(stood) : "", met: el.isConnected });
    clearTimeout(soon);
    soon = setTimeout(followReminder.look, 0); // a reopened chat's card may be out of date already
  }

  const stateKey = (now) => (now.gone ? "gone" : `${Boolean(now.done)} ${now.due_at ? new Date(now.due_at).getTime() : 0}`);

  followReminder.look = async function look() {
    for (const one of followed) {
      if (one.el.isConnected) one.met = true;
      else if (one.met) followed.delete(one);
    }
    const ids = [...new Set([...[...followed].map((one) => one.id), ...bellRows(storedNotifications()).map((row) => row.reminderId).reverse()])];
    if (!ids.length) return;
    const turn = ++asked;
    const rows = await apiJson(`/reminders/now?ids=${ids.join(",")}`, { silent: true }).catch(() => null);
    if (!rows || turn !== asked) return; // a later ask is on its way with a later answer
    const states = new Map(rows.map((row) => [row.id, row]));
    for (const one of [...followed]) {
      const now = states.get(one.id);
      if (!now || stateKey(now) === one.stood) continue;
      one.stood = stateKey(now);
      one.tell(now);
    }
    tellTheBell(states);
  };

  //: Done from a card, as the list's own tick does it: a repeating one goes on to its next time.
  followReminder.done = async function done(id) {
    try {
      const [now] = await apiJson(`/reminders/now?ids=${id}`);
      if (!now || now.gone || now.done) return void (await loadReminders());
      if (!now.recurring || now.recurring === "none") return void (await reminderPutUndoably(id, "Completed a reminder", { done: false }, { done: true }, "Reminder done."));
      await lazyScript("/js/reminder-edit.js");
      await loadReminders.roll(now, { due_at: now.due_at, done: false });
    } catch {
      toast(voiceLine("failed", "complete that reminder", "press Done to try again"), "info");
    }
  };

  const bellRows = (items) => items.filter((row) => row.kind === "reminder" && row.reminderId);

  //: What a bell row says once its reminder is settled; null while it still waits for an answer.
  function settledWords(row, now) {
    if (now.gone) return "Moved to the bin";
    if (now.done) return "Done";
    const moved = row.reminderDue && new Date(now.due_at).getTime() !== new Date(row.reminderDue).getTime();
    return moved ? `Now due ${reminderDueText(now.due_at)}` : null;
  }

  function tellTheBell(states) {
    const items = storedNotifications();
    let changed = false;
    for (const row of bellRows(items)) {
      const now = states.get(row.reminderId);
      if (!now) continue;
      const words = settledWords(row, now);
      if (Boolean(words) === Boolean(row.reminderDone)) continue;
      changed = true;
      if (words) Object.assign(row, { reminderDone: true, waiting: row.detail, detail: words });
      else {
        row.detail = row.waiting || `Due ${relativeTime(row.reminderDue)}`;
        delete row.reminderDone;
        delete row.waiting;
      }
    }
    if (!changed) return;
    prefs.set(NOTIFICATIONS_KEY, JSON.stringify(items));
    renderNotificationBadge();
    const panel = document.getElementById("notif-panel");
    if (!panel || panel.classList.contains("hidden")) return;
    //: The list is drawn again under the reader, so the row that held the keyboard gets it back.
    const held = document.activeElement?.closest("#notif-list > li")?.dataset.at;
    openNotifications({ keepWatermark: true }).then(() => {
      if (!held || panel.contains(document.activeElement)) return;
      const row = [...document.getElementById("notif-list").children].find((li) => li.dataset.at === held);
      (row?.querySelector("button") || document.getElementById("notif-close"))?.focus();
    }).catch(() => {});
  }

  // --- the same for a note a card pinned, archived or tagged (L-general-4505) ------------------------------------------

  const acts = new Set(); // { inverse, el, tell, met }
  let soonNotes = 0;

  //: Whether the notes already stand as this step of an Undo would leave them. A note the server says nothing of (locked,
  //: or gone) is no answer.
  function standsAs({ name, arguments: said }, states) {
    return (said.note_ids || [said.note_id]).every((id) => {
      const now = states.get(id);
      if (!now || now.gone) return false;
      if (name === "pin_note") return now.pinned === said.pinned;
      if (name === "archive_note") return now.archived === said.archived;
      return name === "edit_note" && !("content" in said) && String([...now.tags].sort()) === String([...said.tags].sort());
    });
  }

  //: A card in Ask (`renderActCard`) that ran `steps`. `inverse` is its Undo's own steps, and `tell()` runs once the act
  //: has been taken back somewhere else.
  followReminder.card = function followCard(steps, el, inverse, tell) {
    const act = steps?.length === 1 && steps[0].name === "complete_reminder" ? steps[0].arguments : null;
    if (act?.reminder_id) return void followReminder(act.reminder_id, el, (now) => { if (!now.gone && now.done !== (act.done !== false)) tell(); });
    if (!inverse.length || !steps?.length || !steps.every(({ name }) => ["pin_note", "archive_note", "tag_note"].includes(name))) return;
    for (const one of acts) if (one.el === el) acts.delete(one);
    acts.add({ inverse, el, tell, met: el.isConnected });
    clearTimeout(soonNotes);
    soonNotes = setTimeout(lookAtNotes, 0);
  };

  let askedNotes = 0;
  async function lookAtNotes() {
    for (const one of acts) {
      if (one.el.isConnected) one.met = true;
      else if (one.met) acts.delete(one);
    }
    const ids = [...new Set([...acts].flatMap((one) => one.inverse.flatMap((step) => step.arguments.note_ids || [step.arguments.note_id])))];
    if (!ids.length) return;
    const turn = ++askedNotes;
    const rows = await apiJson(`/entries/now?ids=${ids.join(",")}`, { silent: true }).catch(() => null);
    if (!rows || turn !== askedNotes) return;
    const states = new Map(rows.map((row) => [row.id, row]));
    for (const one of [...acts]) {
      if (!one.inverse.every((step) => standsAs(step, states))) continue;
      acts.delete(one);
      one.tell();
    }
  }

  appState.subscribe("notes", lookAtNotes);
  appState.subscribe("reminders", () => followReminder.look());
  window.followReminder = followReminder;
})();
