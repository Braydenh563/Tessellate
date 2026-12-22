// Lazy: loaded by the first card or notice that names a reminder (answer-cite.js, ask-compose.js, shell-reminders.js).
// **Where a reminder stands is asked in one place** (owner, 2026-12-22): one marked done in Ask was still offered in the
// bell, and one undone with Ctrl+Z was still "Done" on both. Each kept its own copy; now each follows the reminder.
// The reminders slice is set after every act, undo and poll, so a set of it is the moment to ask the server again.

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

  appState.subscribe("reminders", () => followReminder.look());
  window.followReminder = followReminder;
})();
