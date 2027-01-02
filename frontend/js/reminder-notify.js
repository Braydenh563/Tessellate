// A due reminder's system notification (TIMELINE_PLAN 11 row 4, WORLD_CLASS_PLAN
// decision 69). Loaded by `checkDueReminders` (status.js) the first time
// something comes due, so none of it is boot code.
//
// With no push server nothing can wake the service worker at a time, so the
// page's own timer is what fires: it runs in a hidden tab and in an installed
// app's window. What the worker adds is a notification that outlives the
// tab and carries Done and Snooze (`notificationclick`, sw.js).
// In the desktop app the launcher posts the system notification itself
// (`/health`'s `os_notify`, core/reminder_notifier.py), so the page posts
// none and keeps the toast, the chime and the centre.
//
// Also the lines about that permission (`.notif-blocked`: the Reminders tab and
// Settings, General). A site can raise the browser's prompt only while the
// permission is "default"; once "denied" it can neither prompt nor open browser
// settings (chrome:// links are refused), so the line gives this browser's own
// steps, a settings address to paste, and on this computer the system's page.

(() => {
  const reminderNotify = { launcher: null, listening: false };
  const BRIEF_WAIT_MS = 1500;

  async function launcherNotifies() {
    if (reminderNotify.launcher === null) {
      const health = await apiJson("/health", { silent: true }).catch(() => null);
      reminderNotify.launcher = Boolean(health && health.os_notify);
    }
    return reminderNotify.launcher;
  }

  //: The worker did Done or Snooze, or was asked to open the reminders; this
  //: page shows it now rather than at the next minute's poll.
  function listenToReminderWorker() {
    if (reminderNotify.listening || !navigator.serviceWorker) return;
    reminderNotify.listening = true;
    navigator.serviceWorker.addEventListener("message", (event) => {
      const kind = event.data && event.data.type;
      if (kind === "reminders-changed") loadReminders().catch(() => {});
      if (event.data?.entry_id) refreshEntries([event.data.entry_id]);
      if (kind === "reminders-open") Number.isInteger(event.data.id) ? openThing("reminder", event.data.id) : switchTab("reminders");
    });
  }

  async function showReminderNotification(title, body, reminderId) {
    if (await launcherNotifies()) return true;
    if (!("Notification" in window) || Notification.permission !== "granted") return false;
    const registration = await navigator.serviceWorker?.getRegistration?.().catch(() => null);
    if (!registration || !registration.showNotification) return notify(title, body);
    listenToReminderWorker();
    const tag = reminderId ? `reminder-${reminderId}` : "memorymap-reminders";
    //: **A token for this reminder alone, never the session's.** Whatever is in a
    //: notification's data sits in the browser's notification store, so the
    //: worker's Done and Snooze carry a token the server minted for this
    //: reminder and those two actions, good for a day (`core/reminder_token.py`).
    //: Without one (the server did not answer) the notification has no buttons.
    const scoped = reminderId
      ? await apiJson(`/reminders/${reminderId}/notification-token`, { method: "POST", silent: true }).catch((error) => {
          //: No token: the notification still shows, without Done and Snooze.
          console.warn("reminder notification without its buttons", error);
          return null;
        })
      : null;
    try {
      await registration.showNotification(title, {
        body,
        icon: "/icon-512.png",
        tag,
        //: The worker acts with this after the tab is gone: the scoped token
        //: and the person's offset, for a repeat's next day.
        data: { id: reminderId || null, token: scoped?.token || null, tz: -new Date().getTimezoneOffset() },
        actions: scoped?.token
          ? [
              { action: "done", title: "Done" },
              { action: "snooze", title: `Snooze ${presetDate.snooze()} minutes` },
            ]
          : [],
      });
    } catch {
      return notify(title, body);
    }
    //: Closed after the same 12 s as a page notification (status.js): the owner
    //: reported ones that stayed until closed by hand.
    setTimeout(() => {
      registration
        .getNotifications({ tag })
        .then((shown) => shown.forEach((n) => n.close()))
        .catch(() => {});
    }, NOTIFICATION_AUTOCLOSE_MS);
    return true;
  }

  //: One notification for one reminder, a summary for several; the toast
  //: always, because Do Not Disturb can hide the system one without the app
  //: knowing. An early alert has no Done: it is not due yet.
  let dueNote = null;
  appState.subscribe("reminders", () => {
    //: The list is open: a "9 reminders are due" still up has been answered.
    if (dueNote && !document.getElementById("tab-reminders").classList.contains("hidden")) dismissToast(dueNote), (dueNote = null);
  });

  async function announceReminders(fresh) {
    const one = fresh.length === 1 ? fresh[0] : null;
    const text = one ? one.text : `${fresh.length} reminders are due`;
    //: Why it matters, from what it is about (CHAT_PLAN section 1 row 6): a
    //: reminder made from a note or a document says so under its words.
    const about = one && one.target_title ? `\nAbout ${toastName(one.target_title)}` : "";
    await showReminderNotification(one ? "Reminder" : "Tessellate", text + about, one && !one.early ? one.id : null);
    //: A toast has no title of its own, so its words say what it is; several already do.
    const said = one ? `Reminder: ${text}` : text;
    //: `record: false` on each: every due reminder has its own row in the bell already, and a filed notice counted again.
    //: The meeting-prep brief (L-general-11): a reminder that names a person
    //: or topic offers the last notes about them, an early alert too (the
    //: time to read up). A private space's reminder (its `notice`) asks nothing.
    const brief = one && !one.notice ? await reminderBrief(String(one.id).replace(/^e/, "")) : null;
    if (brief) toastAction(said, "Brief", () => reminderBriefSheet(one, brief), { record: false, ms: 15000 });
    //: Several at once is a page just opened: the Reminders list already leads with them, so it is not said again
    //: over the list (TIMELINE_PLAN decision 32). Anywhere else the notice is the way there.
    else if (one) toastAction(said, "Show", () => flashReminder(String(one.id).replace(/^e/, ""), reminderFilter !== "done"), { record: false, ms: 12000 });
    else if (document.getElementById("tab-reminders").classList.contains("hidden")) dueNote = toastAction(text, "Show", () => switchTab("reminders"), { record: false, ms: 12000 });
  }

  //: Null when the reminder names nobody the notebook knows, or the server did
  //: not answer within BRIEF_WAIT_MS: the toast is the reminder, and a busy
  //: server (a model answering) must not hold it back (review of L-general-11).
  //: The notes and what is open are two lookups, so whichever came is shown.
  async function reminderBrief(id, wait = BRIEF_WAIT_MS) {
    const late = new Promise((done) => setTimeout(() => done(null), wait));
    const inTime = (path) => Promise.race([apiJson(path, { silent: true }).catch(() => null), late]);
    const [about, open, who] = await Promise.all([inTime(`/reminders/${id}/brief`), inTime(`/reminders/${id}/brief/promises`), inTime(`/reminders/${id}/brief/contacts`)]);
    const brief = { names: [about?.names, open?.names, who?.contacts?.map((one) => one.name)].find((names) => names?.length) || [], notes: about?.notes || [], promises: open?.promises || [], contacts: who?.contacts || [] };
    return brief.notes.length || brief.promises.length || brief.contacts.length ? brief : null;
  }

  //: The span review's recipe (timeline.js): a sheet whose `sub` names who,
  //: one Connections row per note (`connectionRowEl`, lazy), a row closes the
  //: sheet and opens its note (DESIGN recipe index, "the last notes about the
  //: people a reminder names").
  //: Above the notes, what is open between the person and whoever is named
  //: (Notes, Promises): a row opens the note at the sentence that said it.
  async function reminderBriefSheet(reminder, brief) {
    //: One contact and no more to say than their own page says: that page (L-general-8508).
    if (brief.contacts.length === 1 && !brief.names.some((name) => name !== brief.contacts[0].name)) return openContact(brief.contacts[0].id, "before");
    if (!(await ensureModule("connections"))) return lazyLoadFailed("The brief");
    return openSheet({
      label: reminder.text,
      sub: brief.notes.length ? `Last notes about ${brief.names.join(", ")}.` : `Between you and ${brief.names.join(", ")}.`,
      name: "reminder-brief",
      build: (card, close) => {
        const listOf = (label, items, rowOf) => {
          if (!items.length) return;
          const list = document.createElement("div");
          list.className = "reminder-brief-notes";
          list.setAttribute("role", "list");
          list.setAttribute("aria-label", label);
          for (const item of items) {
            const { icon, title, open, sub, go } = rowOf(item);
            const row = connectionRowEl(icon, title, `Open ${open}`, sub, () => {
              close();
              go();
            });
            row.setAttribute("role", "listitem");
            list.appendChild(row);
          }
          card.appendChild(list);
        };
        listOf("Before you meet", brief.contacts, (who) => ({ icon: "ph:address-book", title: `Before you meet ${who.name}`, open: `the page on ${who.name}`, sub: "What is open between you, and what to raise", go: () => openContact(who.id, "before") }));
        listOf("Promises", brief.promises, (promise) => {
          const said = promise.said[promise.said.length - 1];
          const mine = promise.side === "mine";
          const whose = mine ? `You owe ${promise.person.name}` : `${promise.person.name} owes you`;
          const go = () => openNoteAtPassage(said.entry_id, said.quote);
          return { icon: mine ? "ph:hand-heart" : "ph:hourglass", title: promise.what, open: said.note_title, sub: `${whose}, said ${relativeWhen(said.at)}`, go };
        });
        listOf("Last notes", brief.notes, (note) => {
          const title = note.title || "Untitled note";
          return { icon: "ph:note", title, open: title, sub: `Edited ${relativeWhen(note.updated_at)}`, go: () => flashEntry(note.id) };
        });
      },
    });
  }

  // --- the lines about the permission ----------------------------------------

  const notice = { last: null, watching: false };
  let saidHere = false;

  //: This browser's own steps, naming what to press.
  const STEPS = {
    chrome: ["Chrome", ["Click the icon left of the address.", "Turn on the Notifications switch."]],
    brave: ["Brave", ["Click the icon left of the address.", "Turn on the Notifications switch."]],
    edge: ["Edge", ["Click the lock icon left of the address.", "Set Notifications to Allow."]],
    firefox: ["Firefox", ["Click the permissions icon left of the address.", "Next to Send notifications, press the x beside Blocked.", "Reload the page, then press Allow."]],
    safari: ["Safari", ["Open Safari, Settings, then Websites.", "Choose Notifications in the list.", "Set this site to Allow."]],
    app: ["The desktop app", ["Open your system's notification settings.", "Turn on notifications for Tessellate."]],
    other: ["This browser", ["Open its settings for this site.", "Set Notifications to Allow."]],
  };
  //: The Chromium browsers whose own page for one site can be pasted in.
  const SETTINGS_SCHEMES = { chrome: "chrome", edge: "edge", brave: "brave" };

  function browserKind() {
    const agent = navigator.userAgent;
    if (/Android|iPhone|iPad|Mobile|OPR\//.test(agent)) return "other";
    if (navigator.brave) return "brave";
    if (/Edg\//.test(agent)) return "edge";
    if (/Firefox\//.test(agent)) return "firefox";
    if (/Chrome\//.test(agent)) return "chrome";
    return /Safari\//.test(agent) ? "safari" : "other";
  }

  function make(tag, text, className) {
    const node = document.createElement(tag);
    if (text) node.textContent = text;
    if (className) node.className = className;
    return node;
  }

  function stepList(kind) {
    const list = make("ol");
    for (const step of STEPS[kind][1]) list.appendChild(make("li", step));
    return list;
  }

  function actionButton(label, run) {
    const button = make("button", label, "ghost small");
    button.type = "button";
    button.addEventListener("click", () => run(button));
    return button;
  }

  function openSystemSettings() {
    apiJson("/system/open-notification-settings", { method: "POST" }).catch((error) => toast(error.message, true));
  }

  //: This browser's steps into both popups, the others folded under them.
  function fillSteps(health) {
    const kind = health.desktop ? "app" : browserKind();
    for (const slot of document.querySelectorAll(".notif-steps")) {
      if (slot.dataset.kind === kind) continue;
      slot.dataset.kind = kind;
      slot.replaceChildren(stepList(kind));
      const scheme = SETTINGS_SCHEMES[kind];
      if (scheme) {
        const address = `${scheme}://settings/content/siteDetails?site=${encodeURIComponent(location.origin)}`;
        slot.append(
          make("p", "No switch there? Copy this site's settings address, paste it in the address bar and set Notifications to Allow."),
          actionButton("Copy settings address", (button) => copyToClipboard(address, button)),
        );
      }
      if (health.notification_settings) {
        slot.append(
          make("p", "Your system can also silence a browser or app."),
          actionButton("Open notification settings", openSystemSettings),
        );
      }
      const others = make("details");
      others.appendChild(make("summary", "Other browsers"));
      for (const other of ["chrome", "edge", "firefox", "safari"]) {
        if (other !== kind) others.append(make("p", STEPS[other][0]), stepList(other));
      }
      slot.appendChild(others);
    }
  }

  //: Heard once: the permission changed in the browser's own settings, or the
  //: person is back from them. And the lines' own buttons.
  function watchPermission() {
    if (notice.watching) return;
    notice.watching = true;
    navigator.permissions?.query({ name: "notifications" }).then((status) => (status.onchange = () => syncNotice())).catch(() => {});
    window.addEventListener("focus", () => syncNotice());
    document.addEventListener("visibilitychange", () => document.hidden || syncNotice());
    document.addEventListener("click", (event) => {
      //: The prompt has to be asked from the press itself.
      if (event.target.closest(".notif-allow")) Notification.requestPermission().then(syncNotice, syncNotice);
      else if (event.target.closest(".notif-system")) openSystemSettings();
      else if (event.target.closest("#notif-x")) {
        prefs.set("notifOff", 1);
        saidHere = false;
        syncNotice();
      }
    });
  }

  //: Once: seen on screen, it is not said again after a reload. Settings, General keeps its line.
  function markSaid(line) {
    if (!line.checkVisibility()) return;
    saidHere = true;
    prefs.set("notifOff", 1);
  }

  async function syncNotice() {
    watchPermission();
    const health = (await healthFacts()) || {};
    const state = window.Notification?.permission;
    //: Where the launcher posts them, the page's permission is never used.
    const posted = Boolean(health.os_notify);
    if (!posted && notice.last && notice.last !== "granted" && state === "granted") toast("Notifications are on.");
    notice.last = state || null;
    if (state === "denied") fillSteps(health);
    for (const line of document.querySelectorAll(".notif-blocked")) {
      //: The Reminders line is the one with the x (owner, 2026-12-21).
      const mine = Boolean(line.querySelector("#notif-x"));
      //: Don't nag: the Reminders line asks only once there is a reminder to
      //: announce (the count the tab badge is drawn from, so no fetch).
      const off = state === "denied" || state === "default";
      const show = posted
        ? !mine && Boolean(health.notification_settings)
        : off && !(mine && (prefs.get("notifOff") && !saidHere || (state === "default" && !reminderCounts.open)));
      line.classList.toggle("hidden", !show);
      //: Once it is painted: asked at once, the page being opened was laid out here, half built (180 ms at 4x CPU).
      if (mine && show) afterFrames(() => setTimeout(() => markSaid(line)), 1);
      line.querySelector(".notif-say").textContent = posted
        ? "This computer posts reminder notifications itself."
        : state === "denied" ? "Notifications are blocked." : "Notifications are off.";
      line.querySelector(".notif-allow").classList.toggle("hidden", posted || state !== "default");
      line.querySelector(".notif-how").classList.toggle("hidden", posted || state !== "denied");
      line.querySelector(".notif-system")?.classList.toggle("hidden", !posted);
    }
  }

  //: Settings, About, Maintenance's switch, and the one offer of it.
  async function changeStartWith(on) {
    const set = async (want) => {
      const now = (await apiJson("/system/start-with-computer", { method: "POST", body: JSON.stringify({ on: want }) })).start_with;
      const box = $("start-with-computer");
      if (box) box.checked = now;
      return now;
    };
    const now = await set(on);
    pushUndo(on ? "Started with this computer" : "Stopped starting with this computer", () => set(!on), () => set(on));
    return now;
  }
  //: A reminder rings only while the app runs, so the first one made here says so, once (L-general-4744).
  async function offerStartWith() {
    if (prefs.get("startWithOffered") || !(await healthFacts())?.this_computer) return;
    const state = await apiJson("/system/maintenance", { silent: true }).catch(() => null);
    if (!state) return;
    prefs.set("startWithOffered", 1);
    if (state.start_with) return;
    toastAction("Reminders ring only while Tessellate is running.", "Start with this computer", () => changeStartWith(true).then(() => toast("Tessellate starts with this computer."), (error) => toast(error.message, true)), { ms: 15000 });
  }

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  announceReminders.notice = syncNotice;
  //: From the Reminders list, before it is due (shell-reminders.js).
  announceReminders.brief = async (reminder) => {
    const brief = await reminderBrief(reminder.id, 10 * BRIEF_WAIT_MS); // asked for, so it waits for a busy server
    return brief ? reminderBriefSheet(reminder, brief) : toast("Nothing to show: those notes may have been deleted.");
  };
  //: Read up before it is due, not only from the toast when it is: "2 notes about Tom Bright" opens the same sheet.
  //: Built here, not in the list's own file, which every launch loads.
  announceReminders.chip = (facts, reminder) => {
    const { names, notes } = reminder.brief;
    const who = names.length > 2 ? `${names[0]} and ${names.length - 1} more` : names.join(" and ");
    const known = chip(`ph:notebook ${nounCount(notes, "note")} about ${who}`, "link", () => announceReminders.brief(reminder));
    known.title = `Read what your notes say about ${names.join(", ")}`;
    facts.appendChild(known);
  };
  offerStartWith.change = changeStartWith;
  Object.assign(window, { announceReminders, offerStartWith });
})();
