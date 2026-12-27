// status.js: toasts, reminder notices, the notifications centre, undo and redo,
// the model manager, the status bar, extras, embeddings. Moved out of app.js on
// 2026-09-26 as one contiguous range (INBOX 426 cc,
// docs/roadmap/agent-remaining/appjs-split.md). A classic script sharing
// app.js's globals, loaded in app.js's old order; nothing in an earlier file
// calls into it while the page loads (scratchpad/appjs-map.js --check).

// --- toasts (Phase 5) ---------------------------------------------------------------

// --- reminders you actually notice (§36C) ------------------------------------------
//
// Reported: "reminders when they go off aren't really noticeable and need to be
// more evident, maybe through a browser or system/app notification?"
// **Nothing checked.** A reminder's only surface was a small badge on the
// Reminders tab, painted by `updateReminderBadge`, which only ran when
// something called `loadReminders()`: unless you reloaded or visited that tab,
// a reminder came due and the interface said nothing, forever.
//
// Three surfaces now, in increasing order of interruption:
//   · the tab badge, as before;
//   · a count in the document title, visible from another tab or a taskbar;
//   · a system notification and a toast, once per reminder.
//
// The honest limit: none of this fires while the app is closed. A local-first
// app with no background service cannot wake itself up.

//: 60s, was 30. A reminder is due to the minute, so once a minute is the
//: granularity the data has; the second poll a minute bought nothing and was
//: two of the fourteen idle requests PLAN.md P1 counts against.
const REMINDER_POLL_MS = 60_000;
//: Which reminders have already been announced, so a once-a-minute poll does not
//: re-fire the same notification twice a minute. Kept in localStorage rather
//: than memory: a reload would otherwise re-announce everything overdue, which
//: is the most annoying possible version of this feature.
const ANNOUNCED_KEY = "announcedReminders";

function announcedReminders() {
  try {
    return new Set(prefs.json(ANNOUNCED_KEY, []));
  } catch {
    return new Set();
  }
}

function rememberAnnounced(ids) {
  // Bounded, and trimmed from the front: without a cap this grows forever in a
  // notebook that has been used for years.
  const kept = [...announcedReminders(), ...ids].slice(-200);
  prefs.set(ANNOUNCED_KEY, JSON.stringify(kept));
}

// --- the notifications centre (§36E) ----------------------------------------
//
// Tessellate already *produces* all of these events (a reminder comes due, a
// background task finishes, a skill run stalls) and shows each in its own
// way: a system notification, a toast, a status pill, a step timeline. Miss
// the moment and the event is gone. This is the place they persist after it
// has passed, which is the whole of what §36E asks for. Three things it is
// deliberately *not*:
//
// - **Not a second source of truth.** A fired reminder is still a row in the
//   reminders table; this records that it was announced, and the panel folds
//   in whatever is *currently* overdue from the server when it opens. So a
//   reminder that came due while the app was closed is not lost, even though
//   nothing was running to record it, which is the one case a purely
//   event-driven log cannot cover.
// - **Not persisted to the server.** These are ephemeral by nature and there
//   can be many of them; the notebook's preferences file is not a log.
// - **Not a promise that anything fires while the app is shut.** A local-first
//   app with no background service cannot do that, and §36C says so plainly
//   rather than implying otherwise.

const NOTIFICATIONS_KEY = "notifications";
const NOTIFICATIONS_READ_KEY = "notificationsReadAt";
//: Enough to answer "what did I miss?" and not enough to become a log file.
const MAX_NOTIFICATIONS = 50;

function storedNotifications() {
  try {
    const raw = prefs.json(NOTIFICATIONS_KEY, []);
    return Array.isArray(raw) ? raw : [];
  } catch {
    return []; // hand-edited or truncated storage costs the history, not the app
  }
}

// Record something worth remembering. `key` de-duplicates: the reminder poll
// runs every thirty seconds and must not add the same fired reminder twice.
//: Returns the row's id (null when nothing was recorded), so a toast's live
//: action can be tied to its row (`keepToastAction`).
function recordNotification({ kind, title, detail = "", key = "", action = null, runId = "", reminderId = null, reminderDue = null, brief = null }) {
  if (kind !== "reminder" && notificationsMuted()) return null;
  const items = storedNotifications();
  const id = key || `${kind}:${title}:${Date.now()}`;
  if (key && items.some((n) => n.id === id)) return null;
  if (key && dismissedNotificationIds().has(id)) return null;
  //: `runId` ties a "Started:" row to its run, so the ending can replace it.
  items.push({ id, kind, title, detail, at: Date.now(), action, ...(runId ? { runId } : {}), ...(reminderId ? { reminderId, reminderDue } : {}), ...(brief ? { brief } : {}) });
  if (!prefs.set(NOTIFICATIONS_KEY, JSON.stringify(items.slice(-MAX_NOTIFICATIONS)))) {
    return null; // storage refused: the toast still shows, the row is not kept
  }
  renderNotificationBadge();
  return id;
}

function notificationsReadAt() {
  return Number(prefs.get(NOTIFICATIONS_READ_KEY, null) || 0);
}

//: **Read state is a watermark, and "mark this one unread" is not.**
//: Asked for directly: "also allow marking notifications as unread as well."
//: Opening the panel stamps `notificationsReadAt` with the current time and
//: everything older is read, which cannot express "except that one, I want to
//: come back to it": rewinding the watermark would mark everything after it
//: unread too. So a small set of ids sits alongside the watermark and
//: overrides it: only the exceptions, and "mark all read" empties it.
const NOTIFICATIONS_UNREAD_KEY = "notificationsForcedUnread";

function forcedUnreadIds() {
  try {
    const raw = prefs.json(NOTIFICATIONS_UNREAD_KEY, []);
    return new Set(Array.isArray(raw) ? raw : []);
  } catch {
    return new Set(); // a corrupt override list costs the flags, not the panel
  }
}

function setForcedUnreadIds(ids) {
  try {
    //: Pruned to what is still in the history: `MAX_NOTIFICATIONS` drops old
    //: rows, and an override for a row nobody can see any more would sit in
    //: storage forever keeping the badge count wrong.
    const live = new Set(storedNotifications().map((item) => item.id));
    const kept = [...ids].filter((id) => live.has(id));
    prefs.set(NOTIFICATIONS_UNREAD_KEY, JSON.stringify(kept));
  } catch {
    /* private mode: the flag just will not be remembered */
  }
}

//: **Marking one row read must not mark the rest read.** Reported: "when I
//: tick mark as complete on a single notification it does that for all of
//: them." The old code moved the *watermark* up to that row's timestamp,
//: and the watermark is "everything older than this is read", so ticking
//: the newest row silently read every row beneath it. A second override set,
//: the mirror of `forcedUnreadIds`, holds rows read *ahead* of the watermark;
//: the watermark itself only ever moves on "mark all" / opening the panel.
const NOTIFICATIONS_READ_IDS_KEY = "notificationsForcedRead";

function forcedReadIds() {
  try {
    const raw = prefs.json(NOTIFICATIONS_READ_IDS_KEY, []);
    return new Set(Array.isArray(raw) ? raw : []);
  } catch {
    return new Set();
  }
}

function setForcedReadIds(ids) {
  try {
    const known = new Set(storedNotifications().map((n) => n.id));
    prefs.set(NOTIFICATIONS_READ_IDS_KEY, JSON.stringify([...ids].filter((id) => known.has(id))));
  } catch {
    // Storage refused: the flag is lost, the panel is not.
  }
}

//: **System-log lines never count as new** (audit 1018, item 12): a first
//: run showed 5 on the bell, all of them "Backup", "Housekeeping" and the other
//: jobs the app starts itself. They stay in the list; a failure is kind
//: "error" and still counts. Marking one unread by hand still works.
const NOTIFICATION_LOG_KINDS = new Set(["task", "job"]);

function isNotificationUnread(item, readAt = notificationsReadAt(), forced = forcedUnreadIds(), read = forcedReadIds()) {
  if (forced.has(item.id)) return true;
  if (read.has(item.id) || item.reminderDone || NOTIFICATION_LOG_KINDS.has(item.kind)) return false;
  return item.at > readAt;
}

//: **One row can be removed** (INBOX 508, the owner: "I cant delete
//: individual notifications"). Only Clear all existed. A keyed row (an
//: overdue reminder, `reminder:<id>@<due time>`) is folded back in by every open of
//: the panel while it stays overdue, so its key is remembered as dismissed,
//: or the row would come back the next time the bell is pressed. Capped:
//: keys are per reminder, a few hundred is years of them.
const NOTIFICATIONS_DISMISSED_KEY = "notificationsDismissed";

//: **A reminder's row is keyed by its due time too**, so a reminder that was
//: dismissed, snoozed and overdue again is a new row and comes back to the
//: bell (a dismissal answers "this time it was due", not "never again").
function reminderNoticeKey(reminder) {
  return `reminder:${reminder.id}@${reminder.due_at || ""}`;
}

function dismissedNotificationIds() {
  try {
    const raw = prefs.json(NOTIFICATIONS_DISMISSED_KEY, []);
    return new Set(Array.isArray(raw) ? raw : []);
  } catch {
    return new Set();
  }
}

function unreadNotifications() {
  const since = notificationsReadAt();
  const forced = forcedUnreadIds();
  return storedNotifications().filter((n) => isNotificationUnread(n, since, forced));
}

function renderNotificationBadge() {
  const button = $("notif-btn");
  if (!button) return;
  const count = unreadNotifications().length;
  button.dataset.count = count > 9 ? "9+" : String(count || "");
  button.classList.toggle("has-unread", count > 0);
  const muted = notificationsMuted();
  // The bell itself says whether anything but a reminder will actually get
  // through: asked for directly, so muting isn't a setting you have to
  // remember you turned on three screens away.
  setLabel(button, muted ? "ph:bell-slash" : "ph:bell");
  button.setAttribute(
    "aria-label",
    (count ? `Notifications: ${count} unread` : "Notifications") +
      (muted ? " (muted except reminders)" : "")
  );
}

// The mute toggle's own state, kept in sync wherever it's shown: the bell
// icon above, and this button inside the panel it opens.
function renderNotifMuteToggle() {
  const button = $("notif-mute-toggle");
  if (!button) return;
  const muted = notificationsMuted();
  //: Always the crossed bell, lit while on: an open bell here was the panel's own icon twice.
  setLabel(button, "ph:bell-slash");
  button.title = muted
    ? "Stop muting notifications"
    : "Mute notifications except reminders";
  button.setAttribute("aria-pressed", muted);
  //: Icon-only since the head lost its second row, so the tooltip is no
  //: longer backed by a visible word, the accessible name has to carry it.
  button.setAttribute("aria-label", button.title);
  button.classList.toggle("active", muted);
}

async function toggleNotificationMute() {
  const next = !notificationsMuted();
  prefsCache = await apiJson("/preferences", {
    method: "PUT",
    body: JSON.stringify({ notifications_muted_except_reminders: next }),
  });
  renderNotifMuteToggle();
  renderNotificationBadge();
}

$("notif-activity-mode")?.addEventListener("change", async (event) => {
  const value = event.currentTarget.value === "centre" ? "centre" : "toasts";
  try {
    prefsCache = await apiJson("/preferences", {
      method: "PUT",
      body: JSON.stringify({ agent_activity_notices: value }),
    });
  } catch (error) {
    toast(error.message || voiceLine("failed", "save that notification setting"), true);
  }
  renderAgentActivityMode();
});

//: **Every toast with an action is kept in the bell, with that action**
//: (INBOX 585, the owner: "all notifiactions that contain links or buttons
//: need to show and be accessible in the notifications panel"). A toast's
//: button lived for eight seconds and was gone.
//: Two halves, because a closure cannot go into localStorage. The row stores
//: plain data: the label, and `go`, a target the app can find again by id
//: after a reload (`runNotificationGo`). This session also keeps the toast's
//: own closure (`noticeLive`), so the row does what the toast did. An action
//: with no `go` (an Undo, an offer, a restart) is one-shot: pressed once it
//: reads "Done"; after a reload "Expired". An Undo is valid only while it can
//: still be undone: while its action is on the app's own stack when it has
//: one, otherwise for `NOTICE_UNDO_MS`.
const noticeLive = new Map();
const NOTICE_UNDO_MS = 5 * 60 * 1000;

function keepToastAction(message, label, run, { go = null, record = true, kind = "" } = {}) {
  const once = !go;
  const undo = once && /\b(undo|put it back)\b/i.test(label);
  //: An Undo pressed after a space switch goes back to its own space first, as the stack's
  //: entries do (`spaceEnterFor`); the bell's row runs the same function.
  if (undo) {
    const [space, inner] = [activeSpaceId(), run];
    run = async function backThenRun() {
      if (await spaceEnterFor({ space })) return inner();
      //: The space may have been deleted since: a situation, not a fault.
      toast(voiceLine("failed", "go back to the space it was made in"), "info", { retry: backThenRun });
    };
  }
  if (!record) return () => run();
  const id = recordNotification({
    kind: kind || (undo ? "undo" : "done"),
    title: message,
    action: { label, ...(go || {}), ...(once ? { once: true } : {}) },
  });
  //: The app's stack entry this Undo stands for: callers push it just before
  //: the toast (`pushUndo` then `toastAction`), so it is the top one, now.
  const top = undoStack.at(-1);
  const stacked = undo && top && Date.now() - top.at < 2000 ? top : null;
  const live = { run, once, used: false, until: undo && !stacked ? Date.now() + NOTICE_UNDO_MS : 0, stacked };
  if (id) noticeLive.set(id, live);
  return async () => {
    live.used = once;
    await run();
  };
}

function closeNotifications() {
  const panel = $("notif-panel");
  if (panel.classList.contains("hidden")) return;
  const hadFocus = panel.contains(document.activeElement);
  panel.classList.add("hidden");
  //: Focus goes back to the bell when it was inside the panel (SH2).
  if (hadFocus || !document.activeElement || document.activeElement === document.body) focusBackTo($("notif-btn"));
  // Closing the panel is reading it: everything shown is now old news,
  // except rows deliberately kept unread (the override set survives).
  prefs.set(NOTIFICATIONS_READ_KEY, String(Date.now()));
  renderNotificationBadge();
}

// Asked when a reminder is SET, not on first load. A permission prompt with no
// context is refused by default, and a refusal is close to permanent, the
// browser will not ask again, and most people never find the site settings.
//: The reminders list and Settings say when the system notification is off or
//: blocked, rather than every due reminder quietly falling back to a toast. The
//: words, buttons and steps are reminder-notify.js's (lazy: the boot gzip
//: ratchet), fetched only while a line has something to say or is showing.
function syncNotifBlocked() {
  const line = document.querySelector(".notif-blocked");
  if (line && (window.Notification?.permission !== "granted" || !line.classList.contains("hidden")))
    lazyScript("/js/reminder-notify.js").then((ok) => ok && announceReminders.notice());
}

//: Both lines are built lazily, so each surface syncs when it is built; the Reminders
//: one stayed hidden until the next poll before (L914).
onSurface("settings-general", syncNotifBlocked);
onSurface("reminders", syncNotifBlocked);

function askNotificationPermission() {
  if ("Notification" in window && Notification.permission === "default") {
    Notification.requestPermission().then(syncNotifBlocked, syncNotifBlocked);
  }
}

// A reminder's chime: a third channel beside the toast and the OS
// notification ("half the time when reminders go off I don't actually
// notice"), audible in a background tab, needing no permission. Made just
// after the first gesture, when the browser is idle (the performance pass,
// 2026-10-03: `new AudioContext()` cost 44 to 56 ms inside the unlock click);
// every gesture resumes a suspended context, which is WebKit's unlock, and
// the listeners leave once it runs.
//: Built only when an alert is near (`nextAt`) or a chime is wanted
//: (`after`): the device opens on the main thread (INBOX 1446).
const reminderAudio = { ctx: null, building: false, nextAt: Infinity, after: null };
function primeReminderAudio() {
  if (reminderAudio.ctx) {
    if (reminderAudio.ctx.state === "running") {
      document.removeEventListener("pointerdown", primeReminderAudio);
      document.removeEventListener("keydown", primeReminderAudio);
    } else {
      reminderAudio.ctx.resume().catch(() => {});
    }
    return;
  }
  if (reminderAudio.building || (!reminderAudio.after && reminderAudio.nextAt - Date.now() > 3e5)) return;
  reminderAudio.building = true;
  const build = () => {
    try {
      reminderAudio.ctx = new (window.AudioContext || window.webkitAudioContext)();
    } catch {
      // No Web Audio support, reminders still show as a toast/notification.
    }
    if (reminderAudio.ctx) reminderAudio.after?.();
    reminderAudio.after = null;
  };
  if (window.requestIdleCallback) window.requestIdleCallback(build, { timeout: 1500 });
  else setTimeout(build, 300);
}
document.addEventListener("pointerdown", primeReminderAudio, { passive: true });
document.addEventListener("keydown", primeReminderAudio, { passive: true });

function playReminderChime() {
  if (!reminderAudio.ctx) {
    reminderAudio.after = playReminderChime;
    primeReminderAudio();
    return;
  }
  reminderAudio.ctx.resume().catch(() => {});
  const now = reminderAudio.ctx.currentTime;
  // Two short notes, rising, reads as "an alert" rather than a UI click,
  // without being long or harsh enough to be reached for on a repeat.
  for (const [i, freq] of [523.25, 659.25].entries()) {
    const osc = reminderAudio.ctx.createOscillator();
    const gain = reminderAudio.ctx.createGain();
    osc.type = "sine";
    osc.frequency.value = freq;
    const start = now + i * 0.14;
    gain.gain.setValueAtTime(0, start);
    gain.gain.linearRampToValueAtTime(0.18, start + 0.02);
    gain.gain.exponentialRampToValueAtTime(0.001, start + 0.32);
    osc.connect(gain).connect(reminderAudio.ctx.destination);
    osc.start(start);
    osc.stop(start + 0.34);
  }
}

//: How long a system notification stays up before this app closes it itself.
//: Reported as notifications that "never auto close and stay open until the
//: user closes them", which is exactly what a `Notification` does when
//: nobody calls `close()` on it: the banner's own fade is the *shell's*
//: behaviour, and the notification object outlives it, sitting in the OS
//: notification centre (and, in the desktop WebView, sometimes on screen)
//: until dismissed by hand. The web platform has no `timeout` option, so the
//: only way to auto-close one is to close it.
//:
//: Longer than a toast's 6 s because a system notification is for the case
//: where the app is not the window you are looking at.
const NOTIFICATION_AUTOCLOSE_MS = 12000;

function notify(title, body) {
  if ("Notification" in window && Notification.permission === "granted") {
    try {
      const shown = new Notification(title, {
        body,
        icon: "/favicon.svg",
        tag: "memorymap",
      });
      setTimeout(() => {
        try {
          shown.close();
        } catch {
          // A notification the OS already disposed of. Closing twice is not
          // an error worth a line in the console.
        }
      }, NOTIFICATION_AUTOCLOSE_MS);
      return true;
    } catch {
      // Some embedded shells expose the constructor and then throw. Falling
      // through to the toast is the point of returning a boolean.
    }
  }
  return false;
}

// The count in the title bar, the one surface that works while the app is in
// a background tab, which is where it usually is when a reminder comes due.
const BASE_TITLE = "Tessellate";
//: `count` is the number before it; `view` is the view and the open thing
//: (router.js, WORLD_CLASS_PLAN 22.1 item 1): "Half marathon, week 4 · Notes",
//: before the app's name, after the count.
const pageTitle = { count: 0, view: "" };

function paintTitle() {
  //: The lock screen shows nothing of the notebook, the title bar included: no count, no open view (L-ui-modernisation-433).
  if (document.body.classList.contains("notebook-locked")) return void (document.title = BASE_TITLE);
  const base = pageTitle.view ? `${pageTitle.view} · ${BASE_TITLE}` : BASE_TITLE;
  document.title = pageTitle.count > 0 ? `(${pageTitle.count}) ${base}` : base;
}

function setTitleCount(count) {
  pageTitle.count = count;
  paintTitle();
}

function setTitleView(view) {
  pageTitle.view = String(view || "").trim();
  paintTitle();
}

//: A whole day is 00:00 to 23:59 of the last one (ai/event_times.py `whole_day`).
reminderDueText.whole = (from, to) => {
  if (!to || from.getHours() || from.getMinutes() || to <= from) return false;
  const end = to.getHours() * 60 + to.getMinutes();
  return end === 0 || end === 1439;
};
//: An event's times in words: "Wed 23 Dec, 9:00 AM to 12:00 PM", "Fri 25 Dec, all day", and both days of a longer one.
reminderDueText.span = (start, end) => {
  const [from, to] = [start, end].map((at) => (at instanceof Date ? at : parseServerTime(at)));
  if (!to) return reminderDueText(from);
  const day = (at) => clockOptions.day(at, { weekday: "short", day: "numeric", month: "short" });
  const clock = (at) => at.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit", ...clockOptions() });
  if (reminderDueText.whole(from, to)) {
    const [first, last] = [day(from), day(new Date(to - 60000))]; // midnight ends the day before
    return `${first === last ? first : `${first} to ${last}`}, all day`;
  }
  return to - from < 864e5 ? `${day(from)}, ${clock(from)} to ${clock(to)}` : `${reminderDueText(from)} to ${reminderDueText(to)}`;
};
reminderDueText.over = (r) => new Date((r.kind === "event" && r.end_at) || r.due_at);
//: When it rings: its time, or nine in the morning for a whole day (core/reminder_notifier.py `_times`).
reminderDueText.rings = (r) => {
  const at = new Date(r.due_at);
  return r.end_at && reminderDueText.whole(at, new Date(r.end_at)) ? at.getTime() + 9 * 36e5 : at.getTime();
};

//: **On time, not up to a minute late** (TIMELINE_PLAN 11 row 5): one
//: timeout set to the soonest open reminder's due time, re-set by every
//: check and every list load, so a reminder fires within a second of its
//: minute. The minute poll stays as the backstop: a hidden tab's timeout is
//: throttled, and a reminder made on another device is not in this list.
//: A one-shot timeout, not a second interval: it wakes the page once per
//: due reminder and never at rest.
//: `stop` is the minute tick's stopper (off while hidden), kept here with the other timer.
const reminderDueTimer = { id: 0, stop: null };
function armReminderTimer(list) {
  clearTimeout(reminderDueTimer.id);
  const now = Date.now();
  //: An early alert is a time of its own ("1 day before").
  const times = (list || []).filter((r) => !r.done).flatMap((r) => {
    const due = reminderDueText.rings(r);
    return r.alert_minutes ? [due, due - r.alert_minutes * 60000] : [due];
  });
  //: What quiet hours hold rings when they end.
  const quiet = presetDate.quietEnd()?.getTime();
  if (quiet && times.some((t) => t <= now)) times.push(quiet);
  const next = Math.min(...times.filter((t) => t > now));
  reminderAudio.nextAt = next;
  if (!Number.isFinite(next)) return;
  //: Past the browser's 24.8-day ceiling a timeout fires at once; the poll
  //: re-arms long before such a reminder comes due.
  if (next - now > 2 ** 31 - 1) return;
  reminderDueTimer.id = setTimeout(checkDueReminders, next - now + 250);
}

//: **One poll for every tab, and none while hidden** (audit 1031 BK12). Each
//: tab used to ask `/reminders` once a minute, hidden or not: ten tabs, ten
//: asks. Now whichever visible tab ticks first asks (a Web Lock makes the
//: claim atomic; a shared timestamp says another tab asked in the last 45 s),
//: and hands the list to the others over a BroadcastChannel so their badge,
//: title count and due timer are the same without asking. Announcing stays
//: with the tab that asked, after the announced ids are written. A hidden
//: tab's minute tick is off, its due-time timer still fires (`armReminderTimer`),
//: and coming back asks at once unless a tab has asked since.
const reminderChannel = window.BroadcastChannel ? new BroadcastChannel("memorymap-reminders") : null;
if (reminderChannel) reminderChannel.onmessage = (event) => authToken() && paintReminderList(event.data);

function pollReminders() {
  const ask = (lock) => lock && Date.now() - prefs.get("reminderPolledAt", 0) > 45e3 && checkDueReminders();
  return navigator.locks ? navigator.locks.request("memorymap-reminders", { ifAvailable: true }, ask) : ask(1);
}

//: What every tab does with a fresh list, the one that asked and the ones told.
function paintReminderList(all) {
  const due = all.filter((r) => !r.done && reminderDueText.rings(r) <= Date.now());
  armReminderTimer(all);
  updateReminderBadge(all);
  setTitleCount(due.length);
  return due;
}

//: **Ask small first** (audit 1028 K32). `/reminders/due` answers a stamp over the open list in about a
//: hundred bytes; the list is fetched only when the stamp moved, so an idle notebook no longer pulls a page
//: of rows a minute. A reminder coming due in a cached list is worked out here from `due_at`, as it always
//: was; a stamp that cannot be had falls back to asking for the list.
const openReminderList = (() => {
  let cache = { stamp: "", all: null };
  return async () => {
    const look = await apiJson("/reminders/due", { silent: true }).catch(() => null);
    if (look?.stamp && cache.all && look.stamp === cache.stamp) return { all: cache.all, fetched: false, open: look?.open };
    const month = Date.now() + 31 * 86400000; // the longest early alert is 43200 minutes; later ones are not announced yet
    const all = cache.all
      ? await apiJson("/reminders?include_done=false&due_within_days=31", { silent: true }).catch(() => null)
      : await openReminders().then((rows) => rows.filter((r) => r.due_at && Date.parse(r.due_at) <= month), () => null); // first look: the open-reminders slice (store.js) the dashboard and bell join, one boot GET (L-world-class-879)
    if (!all) return null;
    //: The stamp was read first, so a change in between leaves the cache looking
    //: older than the list, and the next look fetches again: the safe side.
    cache = { stamp: look?.stamp || "", all };
    return { all, fetched: true, open: look?.open };
  };
})();

// Overdue reminders are at the front of the list only because it is ordered by due_at ascending.
// Reading the first page is correct only while that ordering holds.
async function checkDueReminders() {
  // Before the unlock there is no token, and asking anyway is a guaranteed 401
  // on every load: visible in the browser's network log, and in the server's
  // own log, where it looks like an auth failure worth investigating.
  if (!authToken()) return;
  syncNotifBlocked();
  prefs.set("reminderPolledAt", Date.now());
  //: Open ones only. The route orders by `due_at` ascending with ticked-off
  //: rows included by default, so this poll's one page was the *oldest*
  //: reminders, done or not: a notebook whose oldest two hundred were done
  //: never heard about the one due now. Without the done rows the page is
  //: the soonest open reminders, which is exactly what "is anything due"
  //: asks, and it is smaller.
  const looked = await openReminderList();
  if (!looked) return; // server asleep or locked, say nothing rather than guess
  const all = looked.all;
  const due = paintReminderList(all);
  //: The list is a month's window; the status bar's open count is the whole notebook's.
  if (Number.isInteger(looked.open) && reminderCounts.open !== looked.open) {
    reminderCounts = { ...reminderCounts, open: looked.open };
    renderStatusBar();
  }
  //: Painting only: announcing stays with the tab that asked. An unchanged
  //: list was already sent when it was fetched.
  if (looked.fetched) reminderChannel?.postMessage(all);
  const now = Date.now();
  const already = announcedReminders();
  //: An early alert (TIMELINE_PLAN 11 row 8) is announced once, under its
  //: own key, with how long is left; the due time is announced as before.
  const early = all
    .filter((r) => {
      const at = reminderDueText.rings(r);
      return !r.done && r.alert_minutes && at > now && at - r.alert_minutes * 60000 <= now && !already.has(`e${r.id}`);
    })
    .map((r) => ({ ...r, id: `e${r.id}`, early: true, text: `${r.text}, ${relativeWhen(r.due_at)}` }));
  //: Quiet hours hold all but an alarm: not marked announced, so each rings when they end.
  const quiet = presetDate.quietEnd();
  const fresh = [...due.filter((r) => !already.has(r.id)), ...early].filter((r) => !quiet || r.kind === "alarm" || r.text === "Alarm").map((r) => ({ ...r, ...r.notice }));
  if (!fresh.length) return;
  rememberAnnounced(fresh.map((r) => r.id));
  playReminderChime();
  //: The companion holds up a small bell (avatars.js).
  if (typeof nameMarkBuddyCue === "function") nameMarkBuddyCue("bell");

  //: The meeting-prep brief (L-general-11): a due reminder that names a
  //: person or topic the notebook knows brings its newest notes, looked up
  //: now, at fire time. Three lookups at most; a private one asks nothing.
  const briefs = await Promise.all(fresh.map((r, i) => (r.early || r.notice || i >= 3
    ? null
    : apiJson(`/reminders/${r.id}/brief`, { silent: true }).then((b) => (b?.notes?.length ? { subjects: b.names, notes: b.notes.map(({ id, title }) => ({ id, title })) } : null)).catch(() => null))));
  fresh.forEach((r, i) => { if (briefs[i]) r.brief = briefs[i]; });

  // Into the centre as well as onto the screen (§36E). A toast and a system
  // notification are both moments; this is the record that outlives them, and
  // it is the difference between "I think something was due" and knowing what.
  for (const reminder of fresh) {
    recordNotification({
      kind: "reminder",
      title: reminder.text,
      detail: `${reminder.early ? "Coming up" : "Came due"}${reminder.target_title ? `, about ${toastName(reminder.target_title)}` : ""}`,
      key: reminderNoticeKey(reminder),
      action: { open: "reminder", id: reminder.id },
      //: Done from the bell (an early alert is not due yet, so it has none).
      reminderId: reminder.early ? null : reminder.id,
      reminderDue: reminder.due_at,
      brief: reminder.brief || null,
    });
  }

  //: The system notification and its toast (TIMELINE_PLAN 11 row 4):
  //: reminder-notify.js, lazy, so a hidden tab's notification goes through
  //: the service worker with Done and Snooze on it.
  lazyScript("/js/reminder-notify.js").then((ok) => ok && announceReminders(fresh));
  loadReminders().catch(() => {});
}

//: **Once per page, however many unlocks** (audit 2026-10-05, FE-08). Every
//: unlock runs `startApp()` again, and so does any 401 that routes through
//: the lock screen, so this added another one-minute poll and two more
//: listeners each time: after four lock and unlock cycles an idle minute
//: asked `/reminders` five times. The first call wires everything; a later
//: one only checks now, which is what an unlock wants.
//: The status bar's Other devices panel (INBOX 896) from the shortcut, the
//: palette and a notice's Review: lan-watch.js draws it.
function openLanPanel() {
  lazyScript("/js/lan-watch.js").then((ok) => {
    if (ok && typeof lanOpenPanel === "function") lanOpenPanel();
  });
}

//: Windows High Contrast gets its own small sheet (audit 1028 S15); everyone
//: else never downloads it.
if (window.matchMedia("(forced-colors: active)").matches) lazyScript("/css/forced-colors-lazy.css");

let reminderWatchStarted = false;
function startReminderWatch() {
  checkDueReminders();
  //: Other devices asking to sign in, and a network nobody allowed (INBOX
  //: 867): lan-watch.js, lazy, starts itself once; it also paints the status
  //: bar's Other devices icon (INBOX 896), and stops only on another device.
  lazyScript("/js/lan-watch.js");
  //: The Local chip (row 1641) asks again at each unlock too, and rides the
  //: reminder tick below; it starts here so the boot sequence in app.js (capped
  //: by test_static_compression) carries no extra step.
  startPrivacyChip();
  if (reminderWatchStarted) return;
  reminderWatchStarted = true;
  //: One minute tick for both: the reminders, and the Local chip every
  //: fifth (PRIVACY_CHIP_MS), rather than a second interval waking the page.
  //: On the shared minute tick (startMinuteTicker), off while the tab is
  //: hidden. Its first paint is the check this function has just made, which
  //: stamped the shared timestamp, so that one asks nothing.
  let ticks = 0;
  const tick = () => {
    pollReminders();
    if (++ticks % (PRIVACY_CHIP_MS / REMINDER_POLL_MS) === 0) refreshPrivacyChip();
  };
  reminderDueTimer.stop = document.hidden ? null : startMinuteTicker(tick);
  // A machine that was asleep wakes up with reminders long past due, and the
  // interval will not have run. Checking on focus catches that immediately
  // rather than up to a minute later.
  window.addEventListener("focus", pollReminders);
  document.addEventListener("visibilitychange", () => {
    reminderDueTimer.stop?.();
    reminderDueTimer.stop = document.hidden ? null : startMinuteTicker(tick);
  });
}

// Asked directly: "an option to mute notifications except for reminders".
// A reminder toast passes `exempt: true` so it still gets through; an error
// always does too: silencing a real failure would hide the thing muting is
// least meant to hide. Everything else (background jobs, agent runs, general
// activity) is what the toggle actually quiets.
function notificationsMuted() {
  return Boolean(prefsCache?.notifications_muted_except_reminders);
}

//: **Where the AI's own activity is announced.**
//:
//: Asked for directly: *"make an option for agent activity notifications to be
//: hidden and not show up as toast notifications but somewhere else."* The
//: somewhere else already existed, the notifications centre records every one
//: of these: so this is only about whether a toast also flies past the corner
//: of the screen while you are reading something.
//:
//: Deliberately not the existing mute: that one suppresses the *record* as
//: well, so a muted app forgets what it did. This keeps the history and drops
//: the interruption, which is what was actually asked for.
function agentActivityQuiet() {
  return prefsCache?.agent_activity_notices === "centre";
}

//: One call for "the AI did something worth mentioning". Always recorded,
//: shown as a toast only when the reader wants them. Every background-job and
//: run notice goes through this rather than `toast` directly: a rule that
//: only some of them followed would be a setting that half works.
function agentActivityNotice(message, { isError = false, kind = "task", detail = "", action = null, onOpen = null } = {}) {
  recordNotification({ kind: isError ? "error" : kind, title: message, detail, action });
  //: **Both switches bind here, errors included.** Reported twice: "the agent
  //: activity straight up ignores muted notifications even when on panel only"
  //: and "notifications for the background agent appeared when I had them
  //: muted??".
  //:
  //: `toast()` lets an error through whatever the mute says, and that is right
  //: for a *failure the user caused and is waiting on*, a save that did not
  //: save. It is wrong here: a background pass failing to tag a note is
  //: precisely the unattended chatter these two settings exist to quiet, and
  //: the notifications centre above has already recorded it, so nothing is
  //: lost by not flying it past the corner of the screen.
  if (agentActivityQuiet() || notificationsMuted()) return;
  //: A notice with somewhere to go carries the way there on the toast as
  //: well as on its row in the bell, so the reader who sees it fly past does
  //: not have to open the bell to act on it.
  if (onOpen) toastAction(message, "Open it", onOpen, { record: false });
  else toast(message, isError);
}


function renderAgentActivityMode() {
  const select = $("notif-activity-mode");
  if (!select) return;
  select.value = agentActivityQuiet() ? "centre" : "toasts";
}

// Asked for directly: "allow popup notifications to be manually closable
// with an x button if the user wants them gone faster". A toast that has
// already been read is just something left to wait out otherwise, the
// timer clears when this fires, so a stray late setTimeout can't reach for
// a note the click already removed.
//: **One stack in the corner** (the owner 2026-10-11), held by
//: tests/test_notification_actions.py and ui-sweeps/toaststack.js:
//: - the same words, kind and action within `TOAST_MERGE_MS` are one card
//:   with a count ("×3"); an Undo merges only with the same Undo;
//: - the newest is nearest the corner, `--space-2` apart;
//: - positions are played back by `translate` (FLIP), an arrival riding the
//:   same distance and curve, so two cards never cross;
//: - three show; the rest fold into "+N more", written to the bell;
//: - reduced motion fades, never slides.
const TOAST_MERGE_MS = 4000;
const TOAST_VISIBLE = 3;
let toastBorn = 0;

function toastAtTop(box) {
  return box.getBoundingClientRect().top < window.innerHeight / 2;
}

function toastLive(box) {
  return [...box.children]
    //: Only cards `toastMark` stamped: the server-down banner and the
    //: semantic notice stay up whatever arrives after them.
    .filter((t) => t.toastBorn && !t.classList.contains("is-leaving"))
    .sort((a, b) => (b.toastBorn || 0) - (a.toastBorn || 0));
}

//: Folds all but the newest `TOAST_VISIBLE`; the newest card says how many ("+N more").
function toastLayout(box) {
  const live = toastLive(box);
  const folded = live.slice(TOAST_VISIBLE);
  for (const t of live) t.classList.toggle("is-folded", folded.includes(t));
  //: **One card at rest** (INBOX 1300 C33, the owner: "stacking
  //: notifications need to be cleaned up and not as intrusive and
  //: obscuring"): the newest shows and counts the rest,
  //: and a pointer or the keyboard on the stack opens it to three.
  const behind = live.slice(1, TOAST_VISIBLE);
  for (const t of live) t.classList.toggle("is-behind", behind.includes(t));
  for (const t of folded) {
    if (t.toastKept || t.toastFiled) continue;
    t.toastFiled = true;
    recordNotification({ kind: t.classList.contains("error") ? "error" : "done", title: t.toastText || t.textContent.trim() });
  }
  let open = box.querySelector(".toast-more-open");
  if (!folded.length && !behind.length) return open?.remove();
  if (!open) {
    open = Object.assign(document.createElement("button"), { type: "button", className: "ghost small toast-more-open" });
    open.addEventListener("click", () => $("notif-btn")?.click());
  }
  const rest = folded.length + behind.length;
  //: Open, it counts what is still folded, or names the panel (a card that
  //: went away under the pointer would close the stack again).
  const count = (cls, text) => Object.assign(document.createElement("span"), { className: cls, textContent: text });
  open.replaceChildren(count("toast-more-rest", `+${rest} more`), count("toast-more-folded", folded.length ? `+${folded.length} more` : "All notifications"));
  open.title = "Open the notifications";
  open.setAttribute("aria-label", `${nounCount(rest, "more notification", "more notifications")}. Open the notifications`);
  //: On the newest card's own row of buttons, so the stack at rest is one card and covers one card's room.
  (live[0].querySelector(":scope > .toast-actions") || live[0].appendChild(toastActions())).append(open);
}

//: The same notice again: the card it is already on counts it and starts its
//: time again. Returns whether it merged.
function toastMerge(box, key, act = null) {
  const now = Date.now();
  const same = [...box.children].find((t) => t.toastKey === key && t.toastAct === act && !t.classList.contains("is-leaving") && now - t.toastAt < TOAST_MERGE_MS);
  if (!same) return false;
  same.toastAt = now;
  same.toastCount = (same.toastCount || 1) + 1;
  const msg = same.querySelector(":scope > .toast-msg");
  let badge = msg?.querySelector(":scope > .toast-count");
  if (msg && !badge) {
    badge = document.createElement("span");
    badge.className = "toast-count";
    msg.append(badge);
  }
  if (badge) {
    badge.textContent = `×${same.toastCount}`;
    badge.setAttribute("aria-label", `${same.toastCount} times`);
  }
  if (same.toastLife) {
    clearTimeout(same.toastTimer);
    same.toastTimer = setTimeout(() => dismissToast(same), same.toastLife);
  }
  return true;
}

//: **An informational toast lives with the surface that raised it** (L-ui-modernisation-341): a new one
//: replaces the last (consecutive commands gave "+1 more"), and a tab change takes them down ("Voice
//: notes need an add-on" outlived Trim, Rename and Delete on another screen). Errors and actions stay.
function infoOff() {
  for (const t of $("toast-box").children) if (t.info) dismissToast(t);
}

//: Stamps a card for the stack: when it was born, what merges with it, how
//: long it lives.
function toastMark(note, key, { act = null, life = 0, text = "" } = {}) {
  note.toastBorn = ++toastBorn;
  note.toastKey = key;
  note.toastAct = act;
  note.toastAt = Date.now();
  note.toastLife = life;
  note.toastText = text;
}

//: Reduced motion (`data-motion="reduced"`: the system's request under Follow the system, or Appearance's Motion, Off) keeps the
//: fades, which are the polish set's and follow Interface animations, but
//: never slides the stack (the owner 2026-10-11).
function toastReduced() {
  return reducedMotionWanted();
}

//: The stack is settled in the frame that shows it, once for all the cards of one press: read here, its place laid out the
//: page the press was still changing (80 to 90ms at 4x for a note duplicated, L-general-3212).
function toastStack(box, change) {
  if (!box) return change();
  if (box.toastSettling) return change();
  box.toastSettling = true;
  const shown = (t) => t.getClientRects().length;
  //: Where each card last settled, kept on it: asked here, a second notice laid the page out too (103 of a 325ms step at 4x).
  const was = new Map([...box.children].filter((t) => t.toastTop != null).map((t) => [t, t.toastTop]));
  const before = new Set(box.children);
  change();
  afterFrames(() => {
    box.toastSettling = false;
    const top = toastAtTop(box);
    //: Newest nearest the corner: a card the caller appended goes first when
    //: the stack hangs from the top.
    for (const t of [...box.children]) if (!before.has(t) && top) box.prepend(t);
    toastLayout(box);
    if (box.id === "toast-box") toastYield();
    if (box.id === "toast-box") toastLift();
    if (box.id === "toast-box") toastClear();
    const cs = getComputedStyle(box);
    for (const t of box.children) t.toastTop = shown(t) ? t.getBoundingClientRect().top : null;
    const { duration: ms, easing: ease } = uiTiming("base");
    if (!ms || toastReduced()) return;
    let shift = 0;
    for (const [t, at] of was) {
      if (!t.isConnected || t.toastTop === null) continue;
      const dy = at - t.toastTop;
      if (!dy) continue;
      shift = dy;
      t.animate([{ translate: `0 ${dy}px` }, { translate: "0 0" }], { duration: ms, easing: ease });
    }
    const rem = prefs.rootPx();
    const step = (parseFloat(cs.getPropertyValue("--space-4")) || 1) * rem * (top ? -1 : 1);
    for (const t of box.children) {
      if (was.has(t) || t.toastTop === null) continue;
      t.animate([{ translate: `0 ${shift || step}px` }, { translate: "0 0" }], { duration: ms, easing: ease });
    }
  }, 1);
}

//: **A toast leaves in place** (INBOX 399 (4)): it fades and shrinks on the
//: exit curve (`.toast.is-leaving`, 01-forms-settings.css) without moving,
//: so it never crosses a neighbour, and the stack then closes the gap.
//: Removed on `animationend`, with a timer behind it for the case where no
//: animation runs at all.
function dismissToast(note) {
  if (!note.isConnected || note.classList.contains("is-leaving")) return;
  note.classList.add("is-leaving");
  const done = () => {
    if (!note.isConnected) return;
    //: A press on Undo or Dismiss held the focus here; it goes to the page's list, not to the page's body.
    const held = note.contains(document.activeElement);
    toastStack(note.parentElement, () => note.remove());
    if (held) focusPageList({ preventScroll: true });
  };
  note.addEventListener("animationend", done, { once: true });
  setTimeout(done, 400);
}

//: A toast holds while pointed at or focused, then gets its whole life again
//: (audit 1028 S19, WCAG 2.2.1). A held one keeps its timer id: unset is sticky.
function toastHold(event, on) {
  const note = event.target.closest?.(".toast");
  if (!note?.toastTimer || note.classList.contains("is-leaving")) return;
  if (!on && note.contains(event.relatedTarget)) return;
  clearTimeout(note.toastTimer);
  if (!on && !note.matches(":hover, :focus-within")) note.toastTimer = setTimeout(() => dismissToast(note), note.toastLife || TOAST_LIFE_MS);
}
for (const [kind, on] of [["pointerover", true], ["pointerout", false], ["focusin", true], ["focusout", false]]) {
  document.addEventListener(kind, (event) => toastHold(event, on));
}

function toastCloseButton(note, timer) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "toast-close";
  setLabel(button, "ph:x");
  button.title = "Dismiss";
  button.setAttribute("aria-label", "Dismiss this notification");
  button.setAttribute("aria-live", "off");
  button.addEventListener("click", () => {
    clearTimeout(timer);
    dismissToast(note);
  });
  return button;
}

//: The last toast's text and when it landed, so a click that somehow fires
//: two handlers for one gesture (CM6's own event dispatch does not always
//: agree with a plain DOM `stopPropagation` about which handler runs) shows
//: one notice, not two stacked identical ones. Reported on a wiki-link
//: click: `[[Act I, Scene I]]` toasted the same "not found" message twice.
//: A real repeat within the window is rare enough (nobody clicks a broken
//: link twice inside 400ms on purpose) that this costs nothing anyone would
//: notice, and it is the whole message plus severity that must match, not
//: just the timing, so two different toasts arriving close together both
//: still show.
//: Where a support bundle goes; the same string as `tessellate.SUPPORT_EMAIL`
//: (tests/test_support_email.py keeps them equal).
const SUPPORT_EMAIL = "brayden.hoyle@outlook.com";


//: **The lock's field takes the typing** (the owner, 2026-10-19: on first
//: load the password box was not selected). `showLock` focuses it, but the
//: desktop window is often not focused yet then; so the field is focused
//: again when the window gains focus, and a printable key pressed while
//: nothing editable has focus lands in it (focus moved in keydown takes the
//: character in Chromium).
function lockFieldWants(e) {
  const field = $("lock-password");
  if (!field || $("lock-overlay")?.classList.contains("hidden")) return null;
  const at = document.activeElement;
  if (at && at !== document.body && (at.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(at.tagName))) return null;
  return !e || (e.key?.length === 1 && !e.ctrlKey && !e.metaKey && !e.altKey) ? field : null;
}
window.addEventListener("focus", () => lockFieldWants()?.focus());
document.addEventListener("keydown", (e) => lockFieldWants(e)?.focus(), true);

//: A toast steps aside for the focused control it covers (WCAG 2.4.11,
//: measured at 200% and 400% zoom: a lasting "3 reminders are due" hid the
//: Tab stop under it on six tabs). Fades and lets clicks through until focus
//: moves off it; focus inside the toast itself never counts, nor the body
//: (the first-Tab reset focuses it, and its box covers every toast).
//: A lasting toast (no timer: a question kept up until answered) also steps
//: aside for the buttons of the form or dialog being worked in (E2E first-run
//: 2026-10-27, import 2026-11-01: it sat on Save and on the preview's Import).
//: Checked again when a toast arrives over a focused control.
function toastYield(target = document.activeElement) {
  const box = $("toast-box");
  const bare = (el) => !el || el === document.body;
  //: Nothing focused: the open sheet is still where the work is. On CI the focus never reached the import preview, so the box was never measured (E2E import, 2026-11-02: no class at all).
  if (bare(target)) target = [...document.querySelectorAll("[data-sheet][role=dialog]")].pop() || target;
  if (bare(target)) target = [...document.querySelectorAll(".modal-overlay[role=dialog][aria-modal=true]:not(#settings-modal)")].pop() || target;
  //: Focus on a row of an open menu stands for the whole menu: the first row takes the focus, and a note's Undo toast sat on the menu's last row, Move to bin (E2E notes, 2026-12-20).
  target = target?.closest?.(".action-menu:not(.hidden), .note-picker-panel:not(.hidden)") || target;
  //: The button of an open panel stands for the panel: the gear keeps the focus, and a toast lay on the choices it opened.
  const panelOf = (el) => {
    const panel = el?.getAttribute?.("aria-expanded") === "true" && $(el.getAttribute("aria-controls"));
    return panel && panel.matches("[role=dialog]:not(.hidden)") ? panel : el;
  };
  target = panelOf(target);
  //: Focus in the toast (a press on its button) leaves it where it is: dropping `is-above` moved it from under the finger.
  const inToast = () => box?.contains(target);
  //: Nor is `is-yielding` on touch, where it holds the toast at the top: the first press on Undo there was lost.
  if (inToast()) return matchMedia("(hover: none)").matches || box.classList.remove("is-yielding");
  if (!box?.children.length || bare(target)) return box?.classList.remove("is-yielding", "is-above");
  const meets = (b, r) => r.width > 0 && b.left < r.right && b.right > r.left && b.top < r.bottom && b.bottom > r.top;
  const focused = target.getBoundingClientRect();
  //: A target that fills the window (the sketch's drawing area) hides nothing a toast could cover, and it ghosted every toast there (audit 1029 N16).
  //: Nor does a row or a landing place the app focused after a tap (binning a note focuses the next one), nor a button beside
  //: the one pressed ("Not a guess" gave the focus to the next row's menu): their Undo could not be pressed on a phone.
  const movedTo = (el) => {
    const pressed = toastYield.pressed;
    const place = el.matches?.('li, [tabindex="-1"]:not([role], button, a, input)');
    return (place || (pressed && el.matches?.("button") && !el.contains(pressed))) && !el.matches(":focus-visible");
  };
  const wide = movedTo(target) || (focused.width > innerWidth / 2 && focused.height > innerHeight / 2);
  //: Skipped content-visibility buttons are not drawn; measuring one lays it out alone (INBOX 1415).
  //: The dialog before the section inside it: the Guide's own section holds only its topics, so a toast sat on its composer at 390.
  const area = ["[role=dialog]", "form, section"].map((s) => target.closest(s)).find(Boolean);
  //: Nor Settings' panes (bt-compcomp-1109 24): custom-theme-save held the question at 0.12, inert, while Settings was open.
  //: Not the panel's resize grip (INBOX 1548): it is a button in the dialog's bottom-right corner, where every toast lands, so each one was drawn at 0.12 over Settings as if it were hiding a control.
  //: A modal dialog's selects and fields count with its buttons: a toast sat over the map look dialog's Thickness and Arrowhead rows (L-whiteboard-1587); Settings has its own rule above.
  const work = [...(area?.querySelectorAll("button:not(.panel-grip, #settings-modal *)") || []), ...(area?.matches?.(".modal-overlay[aria-modal=true]:not(#settings-modal)") ? area.querySelectorAll("select, input, textarea") : [])].map((el) => el.checkVisibility({ contentVisibilityAuto: true }) && el.getBoundingClientRect())
  //: In a dialog a timed toast steps aside too: the pointer resting on it
  //: holds its timer, so the last import's Undo sat on the next preview's
  //: Import for as long as the press was tried (E2E import, 2026-11-01).
  //: And the guided tour's lit control (L-general-14): focus is on the step
  //: card's Next, so the control the step points at was not counted, and at
  //: 1440 a toast sat on Chat's mode switch and gear for their whole steps.
  //: A phone's sheet with room above it: the toast is read there, on the page behind, not ghosted over the sheet's rows.
  const roomAbove = () => {
    const sheet = innerWidth < 600 && area?.querySelector(":scope.sheet-overlay .sheet-card");
    return Boolean(sheet) && sheet.getBoundingClientRect().top >= box.offsetHeight + 24;
  };
  box.classList.toggle("is-above", roomAbove());
  //: Measured where it would sit: a phone's error is read at the top while it yields (01-forms-settings.css, L-ui-modernisation-2931).
  box.classList.remove("is-yielding");
  const spot = $("tour-spot");
  const lit = spot && !spot.classList.contains("hidden") ? spot.getBoundingClientRect() : null;
  //: An Undo in a phone's sheet goes to the top of the window instead of fading (status-late.js).
  box.classList.toggle("is-yielding", [...box.children].some((el) => {
    const b = el.getBoundingClientRect();
    return (!wide && meets(b, focused)) || (lit && meets(b, lit)) || ((area?.role == "dialog" || !el.toastTimer) && work.some((r) => meets(b, r)));
  }) && !globalThis.toastLifts?.(box, area));
}
document.addEventListener("focusin", (e) => toastYield(e.target));
document.addEventListener("pointerdown", (e) => (toastYield.pressed = e.target), true);
//: A frame after the press, never inside it: the reads settled the page the press had just changed, so with any notice
//: up every press anywhere paid a whole layout (160 of a 196 ms press at 4x CPU, ra.js; the owner's log, 2026-12-23).
document.addEventListener("click", () => {
  if (toastYield.due || !$("toast-box")?.children.length) return;
  toastYield.due = true;
  afterFrames(() => {
    toastYield.due = false;
    toastYield();
  }, 1);
});
//: L-general-1767: hover or Alt draws a dimmed toast whole; its buttons work, clicks beside them pass through.
{
  const peek = (on) => $("toast-box")?.classList.toggle("is-peek", on);
  //: No toast, no read: the box's rect forced a layout on every move of every drag (L-mindmap-49, 8 to 10ms of a 4x pick-up).
  document.addEventListener("pointermove", ({ clientX: x, clientY: y }) => {
    if (!$("toast-box")?.childElementCount) return $("toast-box")?.classList.contains("is-peek") && peek(false);
    const r = $("toast-box").getBoundingClientRect();
    peek(r && x >= r.left && x <= r.right && y >= r.top && y <= r.bottom);
  });
  for (const k of ["keydown", "keyup"]) document.addEventListener(k, (e) => e.key === "Alt" && peek(k === "keydown"));
}

//: **A toast never sits over a Settings switch on a phone** (L-general-94, owner 2026-12-01): at 390 the
//: toast stands on the bottom of the window, where Settings' last switches scroll to, and a tap on its
//: words dismisses it instead of reaching the switch. Settings' scroller gets bottom padding equal to the
//: toast's reach from the window's foot, so every row can scroll clear of it (written inline, from
//: `toastStack`: a new custom property would break the token budget). A toast held at the top (the Chat
//: tab, wide windows) clears nothing.
function toastClear() {
  const box = $("toast-box"), pane = document.querySelector("#settings-modal .modal-content");
  const r = box?.children.length ? box.getBoundingClientRect() : null;
  const pad = r && innerWidth < 600 && r.top > innerHeight / 2 ? `calc(var(--space-7) + ${Math.ceil(innerHeight - r.top)}px)` : "";
  pane?.style.setProperty("padding-bottom", pad);
  pane?.style.setProperty("scroll-padding-bottom", pad);
}

//: **A toast never sits over Capture's Save on a phone** (L-ui-modernisation-314): the page rules place the
//: box by tab (above the tab bar, above the floating +), and none knew the capture foot, so at 390 a
//: Settings history Undo toast (683 to 796) stood over Save (736 to 772) for its 10 s and took the click.
//: On a phone the box is lifted until its foot is one step above the commit row (inline `bottom`, taken
//: off again before each measure); a toast clear of it, or held at the top, keeps its place. Run when a
//: toast comes or goes, a tab changes, and a Notes section shows.
//: `arriving` (a tab press, `revealTab`): a surface's lift is its own observer's, which reports as its page shows or
//: hides; the graph's rect read here laid the arriving page out inside the click (the owner's log, 2026-12-13:
//: `#tab-btn-graph.onclick` 29 to 36ms forced at 4x).
function toastLift(arriving = false) {
  const box = $("toast-box"), foot = document.querySelector("#capture .capture-commit-row");
  //: A surface's own lift (the graph's, L-graph-34) is placed here, after the reset that undid it.
  if (!arriving || !box?._keepClear) {
    box?.style.removeProperty("bottom");
    box?._keepClear?.();
  }
  //: Clear of the focused field, Send and the surface's title, at any width (toast-place.js, lazy).
  if (box?.children.length) globalThis.lazyScript?.("/js/toast-place.js").then((ok) => ok && toastPlace());
  //: The width test first: it needs no layout, and the rect read forced one on every tab switch (L-ui-modernisation-421).
  if (innerWidth >= 600 || !box?.children.length || !foot?.getClientRects().length) return;
  const r = box.getBoundingClientRect(), f = foot.getBoundingClientRect();
  if (r.top > innerHeight / 2 && r.bottom > f.top && r.top < f.bottom) box.style.setProperty("bottom", `calc(${Math.ceil(innerHeight - f.top)}px + var(--space-2))`);
}

//: **Where a toast goes** (INBOX 470): inside the open modal dialog while
//: there is one, because a modal makes everything outside it inert and draws
//: over it, so a page toast's Undo could be neither seen nor pressed; the
//: page's box otherwise. The host is fixed to the window like the box.
function toastHost() {
  const dialog = document.querySelector("dialog:modal");
  if (!dialog) return $("toast-box");
  let host = dialog.querySelector(":scope > .toast-host");
  if (!host) {
    host = document.createElement("div");
    host.className = "toast-host";
    host.setAttribute("aria-live", "polite");
    dialog.appendChild(host);
  }
  return host;
}

// What a person is told when a request fails (INBOX 472, "official, not a
// demo"). Every error toast in the app prints `error.message`, and that
// message was whatever the server's `detail` held: FastAPI's validation
// answer is a list, so a toast read `[{"type":"missing","loc":["body",...`
// (and `[object Object]` where a caller concatenated it); a server fault was
// the bare word "Internal error"; a missing route was "Not Found". A detail
// the app's own code wrote as a sentence ("Entry not found") is kept exactly,
// because a few callers read it. Only the shapes no person should see are
// replaced; `api()` still logs the raw text to Settings, Logs, where
// someone diagnosing it wants it.
//
// `fallback` is for a caller that knows what it was doing ("Upload failed.")
// and would rather say that than a generic line when the server gave nothing
// a person can read.
//
// It lives here, not in app.js: app.js is at its gzip cap
// (tests/test_static_compression.py) and this is only called at run time.
const GENERIC_HTTP_DETAIL = /^(not found|method not allowed|internal error|internal server error|bad request|unprocessable entity|forbidden|bad gateway|service unavailable|gateway timeout)\.?$/i;
//: Field names the screen words differently (mirrors LABELS in core/validation_copy.py).
const FIELD_LABELS = { due_at: "due time", remind_at: "reminder time", starts_at: "start time", ends_at: "end time", entry_id: "note id", content: "text", category: "name", q: "search", up_to: "turn to stop at", models: "model list" };
function plainHttpError(status, detail, fallback = "") {
  if (typeof detail === "string" && detail.trim() && !GENERIC_HTTP_DETAIL.test(detail.trim())) return detail;
  if (typeof detail?.message === "string" && detail.message.trim()) return detail.message;
  if (Array.isArray(detail) && detail.length) {
    const first = detail[0] || {};
    const loc = Array.isArray(first.loc) ? first.loc.filter((part) => part !== "body" && part !== "query" && typeof part !== "number") : [];
    const raw = loc.length ? String(loc.at(-1)) : "";
    const field = FIELD_LABELS[raw] || raw.replace(/_/g, " ");
    return field ? `Check the ${field} and try again.` : "That was not accepted. Check what you entered and try again.";
  }
  if (fallback) return fallback;
  if (status === 404) return "That could not be found. It may have been deleted.";
  if (status === 400 || status === 405 || status === 422) return "That was not accepted. Try again.";
  if (status === 403) return "That is not allowed.";
  if (status >= 500) return "Tessellate hit an error of its own. Try again. If it keeps happening, Settings, Logs has the details.";
  return "That did not work. Try again.";
}

//: One gesture that fires two handlers (CM6's dispatch and a DOM listener on
//: one click) shows one notice: the same words in the same task are dropped.
//: A repeat in a later task is a real repeat and merges with a count.
let lastToastKey = "";
//: **An error toast is for a fault; a situation the app expects is a plain one**
//: (the owner's end-to-end pass: Dictate without the voice add-on, Compress on
//: an empty chat, Add on an empty reminder all showed red and "Report this",
//: which reads as a broken app). Two ways in, one rule:
//: - a call site that knows the situation passes `"info"` (a check on what
//:   the person entered, nothing to do yet, a missing add-on): a plain toast,
//:   no "Report this", and it ignores "mute notifications" because it answers
//:   something the person just pressed;
//: - a call site that passes `true` for a failed request gets the same
//:   treatment when the server answered with a 4xx, which is a refusal by
//:   design (`api()` in app.js notes each 4xx message in `toast.refused`).
//: Only a 5xx, a network failure or an unexpected exception keeps the red
//: style and the report button. `tests/test_error_toasts.py` pins both.
//:
//: **An error explains and offers** (WORLD_CLASS_PLAN 28.1 rule 4): an error
//: toast always carries one action. A caller that knows the way forward passes
//: it, `{ action: ["Try again", fn] }`; one that does not gets Open the logs,
//: Settings, Logs, where the why is written (the message says what happened).
//: `tests/test_error_toasts.py` holds the literal faults to an action of their own.
//: **The app's voice for what it says itself** (CHAT_PLAN decision 55,
//: Brief 68 row 9): one register for a failure, "Couldn't open that
//: document.", never "Could not" beside "Couldn't", never an exclamation. The
//: table is the realiser's (`ai/realise.py` `VOICE`); tests/test_voice_tables.py
//: holds the two equal and counts the surfaces moved onto it (the Library,
//: the board and the map first, the three with the most toasts).
const VOICE = {
  failed: "Couldn't {what}.",
  failed_why: "Couldn't {what}: {why}",
  done: "{what}.",
};

//: **A toast names the thing** (CHAT_PLAN section 1 row 3): `“Passport
//: renewal”`, cut to a short run, so "Moved to the bin." says what moved.
//: **One shape for a date and its time** (WORLD_CLASS_PLAN: "every date and time
//: follows one setting"): the reader's locale, to the minute. The bare
//: `toLocaleString()` printed seconds on version lists, notes' hovers and run
//: logs while the Timeline and the reminders printed none, and 12 or 24 hours
//: follows the locale's own rule everywhere.
function whenText(value = new Date()) {
  const moment = value instanceof Date ? value : new Date(value);
  return Number.isNaN(moment.getTime()) ? "" : whenText.format.format(moment);
}
whenText.format = clockOptions.formatter({ dateStyle: "medium", timeStyle: "short" });

function toastName(text, fallback = "it", limit = 48) {
  const flat = wikiLinks.unpictured(String(text || "")).replace(/\s+/g, " ").trim();
  if (!flat) return fallback;
  return `“${flat.length > limit ? `${flat.slice(0, limit - 1).trimEnd()}…` : flat}”`;
}

function voiceLine(key, what = "", why = "") {
  //: `voiceLine("failed", "open that", why)`: the sentence the realiser's table says, "Couldn't open that: why".
  why = String(why || "").trim();
  return VOICE[key === "failed" && why ? "failed_why" : key].replace(/\{(\w+)\}/g, (_, name) => (name === "why" ? why : what));
}

//: Every import: says what was cut, or that the words are already held (L-general-8512).
toast.importFile = async (path, init) => {
  const made = await apiJson(path, init);
  const cut = made.truncated ? `${toastName(made.title)} cut to ${made.kept_chars?.toLocaleString("en")} characters.` : made.encoding_note;
  cut && toast(cut, "info");
  const was = made.already_here;
  was && toastAction(`Already in Documents: ${toastName(was.title)}`, "Open", () => openDocumentFromNote(made.id));
  return made;
};

//: A plain toast's life (UI_MODERNISATION decision 21: the transient channel,
//: six seconds). An error keeps 9 s; a kept toast (the server-down banner) none.
const TOAST_LIFE_MS = 6000;

function toast(message, isError = false, { exempt = false, about, retry, action = retry && ["Try again", retry] } = {}) {
  //: A read dropped by a space switch (app.js, the request helper) is nothing to report.
  if (isError && String(message).endsWith("Space changed.")) return;
  if (isError === "info" || (isError === true && [...toast.refused].some((m) => String(message).includes(m)))) {
    isError = ""; //: Not false: a notice, replaced by the next and taken down on a tab change.
    infoOff();
    exempt = true;
  }
  if (!exempt && !isError && notificationsMuted()) return;
  //: C35: a "Settings, Packages" notice gets an Open button.
  if (!action && /[,→] Packages/.test(message)) return toastAction(message, "Open packages", () => packagesNoticeOpen(message));
  const key = `${isError ? "1" : "0"}:${message}`;
  if (key === lastToastKey) return;
  lastToastKey = key;
  setTimeout(() => {
    if (lastToastKey === key) lastToastKey = "";
  }, 0);
  const box = toastHost();
  if (toastMerge(box, key, action?.[1] || null)) return;
  if (typeof nmbTickArm === "function") nmbTickArm(300); // the perch check looks at a toast soon
  //: An error makes the companion jump (avatars.js).
  if (isError && typeof nameMarkBuddyCue === "function") nameMarkBuddyCue("startle", "error");
  const note = document.createElement("div");
  note.className = isError ? "toast error" : "toast";
  const text = document.createElement("span");
  text.className = "toast-msg";
  toast.words(text, message, isError);
  note.appendChild(text);
  //: An error toast carries the way to report it (INBOX 256): one small
  //: button that saves the support bundle and opens a mail to the owner
  //: with the message already in it. Plain toasts stay plain.
  if (isError) {
    const [label, run] = action || ["Open the logs", () => openSettingsModal("logs")];
    const act = toastActionButton(note, label, () => {
      clearTimeout(timer);
      run();
    });
    const help = document.createElement("button");
    help.type = "button";
    help.className = "ghost small toast-help";
    help.textContent = "Report this";
    help.title = `Save the support bundle and email it to ${SUPPORT_EMAIL}`;
    help.addEventListener("click", () => {
      clearTimeout(timer);
      dismissToast(note);
      emailSupportReport(message);
    });
    note.appendChild(toastActions(act, help));
  } else if (action) note.appendChild(toastActions(toastActionButton(note, ...action)));
  const life = toast.life(isError, action);
  const timer = setTimeout(() => dismissToast(note), life);
  toastMark(note, key, { act: action?.[1] || null, life, text: String(message) });
  Object.assign(note, { about, info: isError === "" });
  note.toastTimer = timer;
  note.appendChild(toastCloseButton(note, timer));
  //: A tap on the words dismisses it, the way a phone's own banners go
  //: (below 1100 a toast comes down from the top, over the head of a list,
  //: and the small close button is not the only way to clear it). Its
  //: buttons keep their own jobs.
  note.addEventListener("click", (event) => {
    if (event.target.closest("button")) return;
    clearTimeout(timer);
    dismissToast(note);
  });
  toastStack(box, () => box.appendChild(note));
}
toast.refused = new Set();
//: A change the server refused that nothing caught is still said: a press that does nothing reads as done. A read is not: nobody asked.
window.addEventListener("unhandledrejection", ({ reason: error }) => {
  if (error?.write) toast(error.message, true);
});
//: What a notice was `about` has worked since, or is no longer so: it goes (L-general-3232).
toast.over = (about) => {
  for (const note of document.querySelectorAll(".toast")) if (note.about === about) dismissToast(note);
};
toast.life = (isError, action) => (isError ? 9000 : action ? 8000 : TOAST_LIFE_MS);
//: A fault leads with its glyph, so it is not told apart by a coloured edge alone, and is said at once as the app's
//: other failures are (load-failed.js): the nearest live region wins, so #toast-box does not say it twice (L440). Only
//: the words take the role: an alert on the card is atomic and reads its buttons too.
toast.words = (el, message, isError) => {
  if (!isError) return void (el.textContent = message);
  el.setAttribute("role", "alert");
  setLabel(el, `ph:warning-circle ${message}`);
};

// A toast with one action button, used for Undo (Wave J). The button
// stays until clicked or the toast times out (a bit longer than usual,
// since the user has to react to it).
//: **A toast that stays until the work it is announcing finishes.**
//:
//: Reported of OCR: *"if i close the lightbox as I am generating ocr, then it
//: stops and I have to restart it again. also ocr generation is slow and i
//: dont even know if it is working."* The second half is this function's job.
//: Every other toast in the app is a six-second notice about something that
//: already happened; a job that takes thirty seconds needs the opposite, a
//: notice that persists *while* it happens and then reports what it found.
//:
//: Returns a handle rather than a node: the caller finishes the job, and
//: finishing it is one call rather than a DOM edit at each of its exits.
function toastProgress(message) {
  const box = toastHost();
  const note = document.createElement("div");
  note.className = "toast";
  const text = document.createElement("span");
  text.className = "toast-msg";
  setLabel(text, `ph:spin ${message}`);
  note.append(text);
  toastMark(note, null, { text: String(message) });
  toastStack(box, () => box.appendChild(note));
  return {
    say(next) {
      setLabel(text, `ph:spin ${next}`);
    },
    //: What it was waiting for is on the screen, and says so itself.
    drop: () => dismissToast(note),
    //: `done` swaps the spinner for the outcome and starts the ordinary
    //: six-second life every other toast has, so a finished job does not
    //: leave a permanent line on screen.
    //: Its action is the toast recipe's button and is kept in the bell like
    //: any other (INBOX 584: a bare link here read "this file.Show it").
    done(finalMessage, { isError = false, actionLabel = null, onAction = null, go = null, record = true } = {}) {
      //: A new element for a failure: an alert is heard on arrival, not when added later.
      const words = isError ? text.cloneNode() : text;
      toast.words(words, finalMessage, isError);
      text.replaceWith(words);
      note.classList.toggle("error", Boolean(isError));
      if (actionLabel && onAction) {
        note.appendChild(toastActions(toastActionButton(note, actionLabel, keepToastAction(finalMessage, actionLabel, onAction, { go, record }))));
      }
      note.toastLife = toast.life(isError, onAction);
      note.toastTimer = setTimeout(() => dismissToast(note), note.toastLife);
      note.appendChild(toastCloseButton(note, note.toastTimer));
    },
  };
}

//: **A notification's actions are their own row** (INBOX 847: "notification
//: buttons are still in line with the x close button ... it looks weird"): the
//: message and the close button are the first row, the actions sit under the
//: message, left-aligned with its words (`.toast-actions`, 02-chat-graph.css),
//: so the close X is alone in its corner.
function toastActions(...buttons) {
  const row = document.createElement("div");
  row.className = "toast-actions";
  //: Off inside the polite region, so a button's label is not announced as the notice's words.
  row.setAttribute("aria-live", "off");
  row.append(...buttons);
  return row;
}

//: One action on a toast (INBOX 584): a small button after the message,
//: spaced by the toast's own gap, never a bare link glued to the words.
function toastActionButton(note, label, run, title = "", category = "") {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "small toast-action";
  button.textContent = label;
  if (category) paintCategoryDot(button, category);
  if (title) button.title = title;
  button.addEventListener("click", async () => {
    clearTimeout(note.toastTimer);
    dismissToast(note);
    await run();
  });
  return button;
}

//: `opts`: `go`, where the action leads as plain data, so its row in the
//: bell still works after a reload; `record: false` for a notice that is
//: already in the bell (`keepToastAction`); `also: {label, run}`, a second
//: button beside the first (a bin notice's "Go to bin" next to its Undo,
//: INBOX 705). It is the toast's own and is not kept in the bell: its row
//: keeps the one action it always had. `ms` is how long it stays (8 s by
//: default; a clear that can be undone passes 10 s).
function toastAction(message, actionLabel, onAction, opts = {}) {
  const box = toastHost();
  const key = `a:${message}:${actionLabel}`;
  if (toastMerge(box, key, onAction)) return;
  const run = keepToastAction(message, actionLabel, onAction, opts);
  const note = document.createElement("div");
  note.className = "toast";
  const text = document.createElement("span");
  text.className = "toast-msg";
  text.textContent = message;
  // `sticky`: a notice that stays true until acted on (a damaged notebook
  // file) is not timed out; its close button is the way to put it away.
  note.toastTimer = opts.sticky ? null : setTimeout(() => dismissToast(note), opts.ms || 8000);
  const buttons = [toastActionButton(note, actionLabel, run)];
  //: `also` is one more button or a list of them (a waiting note's categories, L-general-614).
  for (const more of [opts.also || []].flat()) buttons.push(toastActionButton(note, more.label, more.run, more.title, more.mark));
  note.append(text, toastActions(...buttons), toastCloseButton(note, note.toastTimer));
  toastMark(note, key, { act: onAction, life: opts.sticky ? 0 : opts.ms || 8000, text: String(message) });
  Object.assign(note, { toastKept: true, toastUndo: /\b(undo|put it back)\b/i.test(actionLabel), about: opts.about });
  //: A newer Undo replaces the older card, which surfaced again when this one left and stood over the page (L-ui-modernisation-3123).
  //: The older change keeps its Undo in the bell and on Ctrl+Z. One under the pointer or the focus stays to be pressed.
  if (note.toastUndo) for (const old of [...box.children]) if (old.toastUndo && !old.matches(":hover, :focus-within")) dismissToast(old);
  toastStack(box, () => box.appendChild(note));
  return note;
}

//: The notebook file's check at start (`GET /backups/integrity`, WORLD_CLASS
//: 25e) in one sentence that says what to do. Shared by the boot notice and
//: Settings, Import & export, so both say the same thing.
function integrityWords() {
  return "Your notebook file failed its check at start. Restore the newest backup in Settings, Import & export.";
}

//: At boot and, once the start's own backup has had time to run, every six hours while the page is open.
function watchBackups(wait = 120000) {
  apiJson("/backups/integrity", { silent: true }).then(watchBackups.say).catch(() => {});
  setTimeout(watchBackups, wait, 6 * 3600 * 1000);
}

watchBackups.say = (check) => {
  //: Once for each start that mended it, not once a page: `at` names the start.
  if (check?.index_mended && prefs.get("indexMendedAt") !== check.at) {
    prefs.set("indexMendedAt", check.at);
    toast(check.index_mended);
  }
  lowDisk(check?.low_disk);
  //: `stale_backup`: the daily backup keeps failing and the last good one is old (core/daily_backup.py).
  const words = check?.ok === false ? integrityWords() : check?.stale_backup;
  if (!words || words === watchBackups.said) return; // said once a page, then only when the days move on
  watchBackups.said = words;
  toastAction(words, "Open backups", () => openSettingsModal("data", "backup-now"), {
    go: { settings: "data", focus: "backup-now" },
    sticky: true,
  });
};

//: A full disk (core/spare_room.py): `left` is what notes can still use, null once there is room again. Every change's
//: answer carries it (`X-Low-Disk`), so the notice comes with the first save it is true of and goes with the last.
function lowDisk(left) {
  const was = lowDisk.on;
  lowDisk.on = left != null;
  if (was === lowDisk.on) return;
  if (was) {
    toast.over("low-disk");
    toast("There is room on this disk again. Everything saves as before.");
    return;
  }
  if (!lowDisk.on) return;
  //: To how many backups are kept, with the list under it: fewer of them is room, and "Back up now" is refused.
  toastAction("This disk is full. Your notes still save, in room kept for this. Pictures, files and backups wait.", "Find room", () => openSettingsModal("data", "backup-retention"), {
    go: { settings: "data", focus: "backup-retention" },
    about: "low-disk",
    sticky: true,
  });
}
lowDisk.on = false;

//: The second button of every "Moved to the bin." notice: the bin is the
//: Library with "Include the bin" ticked (`library-bin` in REVEAL_TARGETS), so
//: this is the same place Settings and Ctrl+K "Open the bin" lead to.
const GO_TO_BIN = {
  label: "Go to bin",
  run: () => revealFeature("library-bin"),
  //: What a delete says before it is pressed, with the days the preference gives.
  promise: (n = 1) => `${n === 1 ? "It goes" : "They go"} to the bin and can be restored for ${nounCount(prefsCache?.recycle_bin_days ?? 30, "day")}.`,
};

// --- global undo/redo (status bar) ------------------------------------------------
//
// The app already had per-action undo scattered across it, a toast's Undo
// button on note/reminder delete, the whiteboard's own local history, a
// per-tool-call "put this back" in the agent panel. None of those help once
// the toast has timed out, or for the actions that never got one (linking
// two notes, editing a note's body, attaching an image). This is the one
// mechanism that catches all of it: any mutation that can name its own
// inverse calls `pushUndo(label, undo, redo)`, and the status bar's Undo/Redo
// buttons (plus Ctrl+Z/Ctrl+Shift+Z) work the two stacks below. Session-only
// by design: like the rest of this app's undo, it does not survive a reload,
// which is the same lifetime a browser's own Ctrl+Z already has.
const undoStack = [];
const redoStack = [];

function pushUndo(label, undo, redo) {
  //: `at`: a toast's Undo finds the entry it stands for (`keepToastAction`).
  const action = { label, undo, redo, at: Date.now(), space: activeSpaceId() };
  undoStack.push(action);
  if (undoStack.length > 50) undoStack.shift(); //: the stack keeps the last 50
  // A fresh action invalidates whatever was available to redo, the same
  // rule every text editor's undo stack already follows.
  redoStack.length = 0;
  renderUndoBar();
  return action;
}

//: Many notes to the bin, or `back` out of it, in one request: one by one, 3,000 took nine minutes, and a page closed
//: or a server lost part way left some here and some there with no Undo. Answers the ids it moved.
async function moveNotes(ids, back = false) {
  return (await apiJson("/entries/bin-many", { method: "POST", body: JSON.stringify({ ids: ids.map(Number), back }) })).moved;
}

//: **Rule 1.8's one shape** (WORLD_CLASS 1.8) for an act that reached the
//: server: an entry on the undo stack (the bar, Ctrl+Z, the history menu) and
//: a toast whose Undo is that same entry, taken off the stack when pressed so
//: Ctrl+Z cannot run it a second time. `tests/test_undo_contract.py` holds
//: every other function named for an undo to this file's contract.
function offerUndo(label, message, undo, redo, opts = {}) {
  const action = pushUndo(label, undo, redo);
  toastAction(
    message,
    "Undo",
    async () => {
      settleUndoFromToast(action);
      await Promise.resolve()
        .then(() => action.undo())
        .catch((error) => toast(error.message, true));
    },
    opts
  );
  return action;
}

//: The notice for an entry something else put on the stack (`pushEntriesPutUndo`): its Undo is that entry.
offerUndo.shown = (action, message) =>
  toastAction(message, "Undo", async () => {
    settleUndoFromToast(action);
    await action.undo().catch((error) => toast(error.message, true));
  });

// A few call sites also offer an immediate toast "Undo" button alongside the
// global stack (Wave J's pattern, from before this stack existed). If that
// button is used, the action has to come off the undo stack, otherwise a
// later Ctrl+Z would redo the exact same restore, since the closure runs
// fine either way and nothing stops it firing twice.
function settleUndoFromToast(action) {
  const idx = undoStack.indexOf(action);
  if (idx !== -1) undoStack.splice(idx, 1);
  action.undoneAt = Date.now();
  redoStack.push(action);
  renderUndoBar();
}

// A `PUT /entries/{id}` before/after snapshot: the shared inverse for every
// kind of note-content edit (a manual text correction, an image attached or
// removed from the body, a tag/category change from the edit form), since
// all of them are just this one request with a different body.
function pushEntryPutUndo(entryId, label, beforeBody, afterBody) {
  return pushEntriesPutUndo(label, [{ id: entryId, before: beforeBody, after: afterBody }]);
}

//: **Whose stack a press belongs to.** The board keeps its own history
//: (moves, resizes, deletes on the canvas), which the app's stack knows
//: nothing about, so while a board is open every door to undo has to lead
//: there: the status bar's two buttons, the Ctrl+Z chord, and the command
//: palette alike. Asked for directly: "make sure redo is handled too. the
//: undo and redo buttons in the bottom bar should work across the whole
//: application". Deciding it here rather than at each door is what stops the
//: three drifting: the buttons used to drive the app's stack while the chord
//: drove both.
//: **An open board, not the boards list**: the list's own actions (rename,
//: delete a board) are the app's, and went to an empty board history.
function boardHistoryActive() {
  const board = document.getElementById("library-view-whiteboard");
  const canvas = document.getElementById("wb-canvas-view");
  //: Showing, not merely un-hidden (INBOX 898, found by the live check): the
  //: board's view keeps no `hidden` class when another main tab covers it, so
  //: Ctrl+Z on Notes walked the last board's history and the app's own steps
  //: could not be reached.
  return Boolean(board && !board.classList.contains("hidden") && canvas && !canvas.classList.contains("hidden") && window.wbUndo && board.getClientRects().length);
}

//: **Which history a press walks** (the owner, 2026-10-05: "local undos and
//: redos ... for specific documents, whiteboards, mindmaps"). An open board or
//: map: its own (kept per board for the session). An open document: its own
//: editor history (kept per document for the session, `docResetDocument`).
//: Anywhere else: the app's stack below, for notes, tags, categories, links,
//: reminders and the rest. Inside a text field Ctrl+Z is always the field's.
//: `dir` is "redo" for the redo door: on a document the two can differ.
function surfaceHistory(dir = "undo") {
  if (boardHistoryActive()) {
    return { where: "board", undo: () => window.wbUndo(), redo: () => window.wbRedo?.(), canUndo: window.wbCanUndo, canRedo: window.wbCanRedo };
  }
  const docs = $("tab-documents");
  if (docs && !docs.classList.contains("hidden") && typeof currentDoc !== "undefined" && currentDoc && window.docCanUndo && !appStackIsNewer(dir)) {
    return { where: "document", undo: () => window.docUndo(), redo: () => window.docRedo(), canUndo: window.docCanUndo, canRedo: window.docCanRedo };
  }
  return null;
}

//: **One timeline on an open document** (DOCUMENTS 24 row 1). A document's
//: own acts (rename, archive, a version restored, a note unlinked) reach the
//: server and sit on the app's stack; its typing sits in the editor's history.
//: Ctrl+Z walks whichever of the two holds the newer step, so a rename after a
//: paragraph undoes first and the paragraph next, the order they were made.
//: Before this the document's history took every press while one was open,
//: and an act on the stack could only be undone from its toast.
function appStackIsNewer(dir) {
  if (dir === "redo") {
    const top = redoStack.at(-1);
    return Boolean(top) && (top.undoneAt || 0) >= (window.docRedoAt?.() || 0);
  }
  const top = undoStack.at(-1);
  return Boolean(top) && top.at >= (window.docUndoAt?.() || 0);
}

//: The undo or redo still running. A second chord pressed while the first's
//: server call is settling (the note is already gone, the action not yet on
//: the other stack) used to find that stack empty and do nothing: Ctrl+Z then
//: Ctrl+Shift+Z sometimes left the note deleted. It waits its turn instead.
//: `drawing`: the list redraw (`refreshEntries`) an act pushes its step after. A press during it
//: took back the act before (the timer lets that push run first).
const historyQueue = { step: Promise.resolve() };

function historyTurn(now) {
  const run = Promise.allSettled([historyQueue.step, historyQueue.drawing]).then(() => new Promise((r) => setTimeout(r))).then(now);
  historyQueue.step = run.catch(() => {});
  return run;
}

function performUndo() {
  return historyTurn(performUndoNow);
}

function performRedo() {
  return historyTurn(performRedoNow);
}

async function performUndoNow() {
  const surface = surfaceHistory();
  if (surface) {
    await surface.undo();
    renderUndoBar();
    return;
  }
  const action = undoStack.pop();
  if (!action) return;
  try {
    //: Made in another space: go back there first (space-swap.js).
    if (action.space && !(await spaceEnterFor(action))) throw new Error("Couldn't go back to the space it was made in.");
    await action.undo();
    action.undoneAt = Date.now();
    redoStack.push(action);
    toast(`Undone: ${action.label}`);
  } catch (error) {
    // Nothing changed: put it back rather than silently dropping it off
    // the stack, so a transient network error doesn't cost the undo itself.
    // One refused for good (the text has moved on) would block the steps under it.
    if (!error.refused) undoStack.push(action);
    toast(error.message || voiceLine("failed", `undo “${action.label}”`), true);
  }
  renderUndoBar();
}

async function performRedoNow() {
  const surface = surfaceHistory("redo");
  if (surface) {
    await surface.redo();
    renderUndoBar();
    return;
  }
  const action = redoStack.pop();
  if (!action) return;
  try {
    if (action.space && !(await spaceEnterFor(action))) throw new Error("Couldn't go back to the space it was made in.");
    await action.redo();
    undoStack.push(action);
    toast(`Redone: ${action.label}`);
  } catch (error) {
    if (!error.refused) redoStack.push(action);
    toast(error.message || voiceLine("failed", "redo that"), true);
  }
  renderUndoBar();
}

//: The pair says which history it walks, so it is repainted when that
//: changes (a tab, a board, a document, a keystroke): once a frame at most.
let undoBarFrame = 0;
function scheduleUndoBar() {
  if (undoBarFrame) return;
  undoBarFrame = requestAnimationFrame(() => {
    undoBarFrame = 0;
    renderUndoBar();
  });
}

function renderUndoBar() {
  const undoBtn = $("status-undo");
  const redoBtn = $("status-redo");
  if (!undoBtn || !redoBtn) return;
  //: A board's own stack has no labels to name in the tooltip (its entries
  //: are "move this shape back", not a sentence), so the pair falls back to
  //: the plain verbs while one is open, and takes its enabled state from the
  //: board's counts: a button that is lit when there is nothing behind it is
  //: the thing that makes people stop trusting it. Each button asks for its
  //: own history, since on a document the newer step decides (`appStackIsNewer`).
  //: Both asked before either is painted: `boardHistoryActive` reads layout,
  //: and a read after the first button's writes forced a second layout (OPEN 813).
  const surface = surfaceHistory();
  const redoSurface = surfaceHistory("redo");
  paintUndoDoor(undoBtn, "undo", surface, undoStack);
  paintUndoDoor(redoBtn, "redo", redoSurface, redoStack);
}

function paintUndoDoor(button, verb, surface, stack) {
  const redo = verb === "redo";
  const Verb = redo ? "Redo" : "Undo";
  const icon = redo ? "ph:arrow-u-up-right" : "ph:arrow-u-up-left";
  if (surface) {
    const can = redo ? surface.canRedo?.() : surface.canUndo?.();
    const where = surface.where === "board" ? "on this board" : "in this document";
    //: Written only on a change (L342): a same-value write still re-checks the bar's `:has()` rules.
    if (button.disabled === !!can) button.disabled = !can;
    paintStatusItem(button.id, {
      icon,
      title: can ? `${Verb} the last change ${where}` : `Nothing to ${verb} ${where}`,
      shortcut: can ? verb : "",
    });
    return;
  }
  const top = stack[stack.length - 1];
  if (button.disabled === !!top) button.disabled = !top;
  paintStatusItem(button.id, {
    icon,
    title: top ? `${Verb}: ${top.label}` : `Nothing to ${verb}`,
    shortcut: top ? verb : "",
    //: The right-click gesture is named here because a hidden gesture is not a
    //: feature: the same reason the nav pair's tooltips name theirs.
    rest: top && !redo ? `right-click for the last ${stack.length}` : "",
  });
}

$("status-undo").addEventListener("click", performUndo);
$("status-redo").addEventListener("click", performRedo);


$("status-undo").addEventListener("contextmenu", (event) => {
  if (!undoStack.length || surfaceHistory()) return;
  event.preventDefault();
  openUndoHistoryMenu($("status-undo"));
});
wireLongPress($("status-undo"), () => {
  if (undoStack.length && !surfaceHistory()) openUndoHistoryMenu($("status-undo"));
});

document.addEventListener("mousedown", (event) => {
  const menu = $("undo-history-menu");
  if (!menu || menu.classList.contains("hidden")) return;
  if (!menu.contains(event.target) && event.target !== $("status-undo")) {
    menu.classList.add("hidden");
  }
});

// --- model manager (Phase 3.5) ---------------------------------------------------

let modelStatus = null; // latest /models/status payload
//: The readouts settings-controls.js (a lazy bundle) draws, by name: it fills
//: them in when it loads, so a boot file calls `settingsReadouts.auto?.()`
//: rather than guarding a function that may not exist yet.
const settingsReadouts = {};

function sayChatModelChosen(s) { // the start-up choice, said once with Change (model-chosen.js, lazy; L671)
  if (s?.chat_model_chosen_why) ensureModule("modelChosen").then(() => settingsReadouts.chosen(s));
}
// Has the status endpoint ever answered? "We haven't asked yet" and "we asked
// and got nothing" are both `modelStatus === null`, but they mean opposite
// things to the user: the first is normal for the first second of every
// startup, the second is a fault. Without this the indicator flashed red on
// every single page load before settling.
let statusEverAnswered = false;
//: Why the last poll has no status, for Settings' line (INBOX 435): "slow"
//: (the 8s budget ran out, usually a model server slow to answer), "down"
//: (the app's own server did not answer `/health` either), "error" (it did,
//: but the status call failed), or null.
let modelStatusProblem = null;
let suggestedCatalog = null; // loaded once, it never changes
let statusTimer = null;
//: The idle poll's own cadence, which doubles while nothing changes and
//: snaps back the moment something does: see the comment where it is read,
//: at the bottom of `refreshModelStatus`.
const STATUS_IDLE_MS = 30000;
const STATUS_IDLE_CEILING_MS = 120000;
let statusIdleDelay = STATUS_IDLE_MS;
//: `JSON.stringify` of the last payload. A string rather than a deep
//: compare because the payload is small, already came off the wire as one,
//: and "is this the same answer as last time" is the only question asked of
//: it.
let statusFingerprint = null;

//: Anything that means "the person is here, or something just changed":
//: the ladder starts again from the bottom. Called by the visibility
//: handler and by `kickBackgroundTaskPoll`, so a job started from this page
//: is never waiting out a two-minute idle delay.
function resetStatusCadence() {
  statusIdleDelay = STATUS_IDLE_MS;
}

// The Ollama embedding model offered as a one-click fallback when the
// built-in (fastembed) engine can't load: asked for directly, after a real
// support-bundle report: the built-in engine needs fastembed, which isn't
// bundled (a packaged build excludes it on purpose, see
// packaging/windows/tessellate.spec), so a fresh install with no working Python on
// PATH for Settings -> Packages to fall back to has no way to make the
// built-in engine work at all. nomic-embed-text: small, well-known, and
// exactly what Settings -> Models' own "quick fix" sentence already named
// before this button existed.
const EMBEDDING_FALLBACK_MODEL = "nomic-embed-text";
let embeddingFallbackRunning = false;

function settingsOpen() {
  // The Models section lives inside the settings modal now (Wave A).
  return settingsModalOpen();
}

// --- every Settings change has its way back (settings-data.js, Recent changes) --
//
// The owner, 2026-10-11: "undo thing in settings??". Two choke points see every
// change, so no control has to remember: every `/preferences` answer passes the
// wrapper below (the last one kept as text, so a PUT can be diffed against it),
// and ai-tools.js reports a look key. All the rest (the diff, the list, the
// Undo) is the lazy settings-data.js, loaded on the first change: the boot scripts are at their gzip cap, and `apiJson` is
// wrapped here rather than edited at its twenty callers.
let settingsPrefsLast = null;
//: A write with `noHistory` keeps its own Undo or is a setup step. `settingsHistoryBusy` is set while an Undo or Redo writes, so its own write is
//: not noted again.
let settingsHistoryBusy = false;
{
  const apiJsonInner = apiJson;
  apiJson = async (path, options = {}) => {
    const data = await apiJsonInner(path, options);
    if (path === "/preferences") {
      const was = settingsPrefsLast;
      settingsPrefsLast = JSON.stringify(data);
      if (was && options.method === "PUT" && !settingsHistoryBusy && !options.noHistory) {
        ensureModule("settingsData").then(() => settingsPrefsSeen(JSON.parse(was), data, options.body, options.noToast));
      }
    }
    return data;
  };
}

function jobsRunning() {
  // Anything in `GET /tasks` counts, not just the two jobs `/models/status`
  // happens to carry. This used to read re-index and pulls only, so while a
  // caption, an image OCR or an autonomous pass was running the loop stayed
  // on its 10-second idle cadence, the status bar's job slot lagged by up
  // to ten seconds behind work that often does not last that long, and the
  // finish was noticed just as late. The two below are kept as their own
  // check rather than folded in: they come from a different payload, and a
  // `/tasks` call that fails leaves `backgroundTasks` empty while a pull is
  // demonstrably still running.
  if (backgroundTasks.length) return true;
  if (!modelStatus) return false;
  const reindexing = modelStatus.reindex && modelStatus.reindex.status === "running";
  const pulling = Object.values(modelStatus.pulls || {}).some(
    (job) => job.status === "running"
  );
  return reindexing || pulling;
}

// One polling loop for everything: slow when idle, fast while a
// download/re-index is running or the settings panel is open.
//: When `/tasks` was last asked, so the idle cadence below can ask it half as
//: often as `/models/status` (PLAN.md P1; MODERNISATION_AUDIT.md F2 measured
//: 14 requests in an idle minute on the Dashboard, status ×6, tasks ×6,
//: reminders ×2: against P1's gate of ≤ 4).
let backgroundTasksAskedAt = 0;
const TASKS_IDLE_MS = 60_000;

//: Moved from wiring.js (2026-11-12): `renderChatModeSeg` below calls it while the page
//: loads, before wiring.js exists (tests/test_web_search_toggle_order.py).
// In-chat web-search toggle: reflects and flips the web_search_enabled pref,
// with a clear active state (it's the same setting as Settings, Web search).
function renderWebSearchToggle() {
  const on = Boolean(prefsCache && prefsCache.web_search_enabled);
  const button = document.getElementById("web-search-toggle");
  if (!button) return;
  button.classList.toggle("active", on);
  button.setAttribute("aria-pressed", on ? "true" : "false");
  //: **Web stays pressable with no model, and says what it does then** (the
  //: owner, 2026-10-10: "Do plan and web search work with the composer??").
  //: The answer from your notes never searches the web: a search is a tool
  //: call, and tools need Agent mode. The button also opens the search panel,
  //: which works with no model at all, so greying it would take browsing away
  //: to say something a title can say.
  button.dataset.enabledTitle ??= button.title;
  button.title = !agentModeAvailable()
    ? "Browse the web (notes only, no model)"
    : on && !$("tools-toggle").checked
      ? "Atlas searches in Agent mode, not Ask."
      : button.dataset.enabledTitle;
}
