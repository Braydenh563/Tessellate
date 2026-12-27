// shell-reminders-late.js: reminder helpers of shell-reminders.js that only lazy files call (boot gzip budget); listed before their callers in every bundle that carries one.


function revealReminderMore() { const more = document.getElementById("reminder-more"); if (more) more.open = true; } // "More options" holds the manual pickers (L-ui-modernisation-603)

async function addReminder(text, dueValue, entryId = null, opts = {}) {
  if (!text || !dueValue) {
    //: Names the one that is missing (not an error: an expected condition).
    toast(!text && !dueValue ? "A reminder needs text and a due time." : !text ? "Write what to be reminded of." : "Pick a due time for this reminder.");
    return false;
  }
  //: **The time is checked before the request** (1031 SH13: a past time went
  //: to the server and came back a 422 in the console). The server's own
  //: minute of slack and its sentence; the callers already say what a thrown
  //: error says.
  if (!opts.event && new Date(dueValue).getTime() < Date.now() - 60000) {
    throw new Error("That reminder's due time is in the past. Pick a time that hasn't happened yet.");
  }
  const made = await apiJson("/reminders", {
    method: "POST",
    body: JSON.stringify({
      text,
      due_at: new Date(dueValue).toISOString(),
      entry_id: entryId,
      document_id: opts.documentId ?? null,
      priority: opts.priority || "normal",
      recurring: opts.recurring || "none", ...opts.detail, ...opts.event,
    }),
  });
  // Asked here, when a reminder actually lands, and not on first load, a
  // permission prompt with no context is refused by default, and a refusal is
  // close to permanent (§36C).
  askNotificationPermission();
  reminderMadeUndo(made);
  toast(opts.event ? "Event added." : "Reminder set.");
  //: The card's reminder chip (INBOX 309) reads a cached count, and this is
  //: the moment that count became wrong. Dropped rather than adjusted: the
  //: next render asks, and a number kept in step by hand is a number that
  //: eventually is not.
  if (entryId != null) reminderCountsCache.delete(Number(entryId));
  loadReminders();
  return made; // the alarm keeps its id (utility-tools.js)
}

//: Create's inverse is the bin, and its redo the bin's restore, so the
//: reminder that comes back is the same one, its id and target kept.
//: Two said in one sentence (`also`, from /reminders/parse) are one act, undone together.
function reminderMadeUndo(reminder) {
  if (!reminder?.id) return;
  const ids = [reminder.id, reminder.also?.id].filter(Boolean);
  const call = (path, method) => async () => {
    for (const id of ids) await apiJson(`/reminders/${id}${path}`, { method });
    loadReminders();
  };
  pushUndo(ids.length > 1 ? "Added two reminders" : "Added a reminder", call("", "DELETE"), call("/restore", "POST"));
  lazyScript("/js/reminder-notify.js").then((ok) => ok && offerStartWith());
}

//: A sentence made into its reminder, or its two, by the server's reader: this person's clock and order of a date
//: ("tomorrow evening", "3/4"), one call for a selection, an answer's offer and Quick add.
//: It is on the undo bar at once, both of two in one step; `own` is a caller that offers its own Undo.
reminderMadeUndo.make = async (text, entryId = null, own = false) => {
  const made = await apiJson("/reminders/parse", {
    method: "POST",
    body: JSON.stringify({ text, tz_offset_minutes: -new Date().getTimezoneOffset(), locale: (navigator.language || "").slice(0, 16), entry_id: entryId }),
  });
  if (!own) reminderMadeUndo(made);
  return made;
};
//: "“Call Sam”: tomorrow at 9:00, and “Email Jo”: Friday": what was made, for the line that says so.
reminderMadeUndo.says = (made) => [made, made.also].filter(Boolean)
  .map((one) => `“${one.text}”: ${relativeWhen(one.due_at)}${one.repeat_words ? `, repeats ${one.repeat_words}` : ""}`).join(", and ");

// A plain-English echo of whatever is in the datetime field. The raw
// "27/07/2026 11:20 AM" is hard to sanity-check at a glance; "in about 3
// hours: Monday 27 July, 11:20" is not (user-reported).
function updateDueReadout() {
  const readout = $("reminder-due-readout");
  if (!readout) return;
  const raw = $("reminder-due").value;
  if (!raw) {
    readout.textContent = "No time set";
    readout.classList.add("muted");
    return;
  }
  const when = new Date(raw);
  if (Number.isNaN(when.getTime())) {
    readout.textContent = "That date doesn't look right";
    return;
  }
  const minutes = Math.round((when.getTime() - Date.now()) / 60000);
  const pretty = clockOptions.day(when, {
    weekday: "short",
    day: "numeric",
    month: "short",
    hour: "numeric",
    minute: "2-digit",
    ...clockOptions(),
  });
  let relative;
  if (minutes < 0) relative = "in the past";
  else if (minutes < 1) relative = "in under a minute";
  else if (minutes < 60) relative = `in ${minutes} min`;
  else if (minutes < 60 * 24) relative = `in about ${Math.round(minutes / 60)} h`;
  else {
    const days = Math.round(minutes / (60 * 24));
    relative = `in ${nounCount(days, "day")}`;
  }
  //: The new look has the day and the time in the two fields right above it.
  setLabel(readout, `ph:alarm ${relative}${document.documentElement.dataset.design ? "" : `: ${pretty}`}`);
  readout.classList.toggle("error", minutes < 0);
}
