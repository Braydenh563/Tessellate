// status-late.js: functions of status.js that only lazy files call (L-general-153: boot bytes in functions nothing runs before a gesture).
// Moved out for the boot gzip budget; listed first in every bundle (lazy-entries.js, app.js) that carries one of their callers.

//: **An insight line's two verdicts** (CHAT_PLAN decision 60): Confirm writes
//: it as a fact the person vouched for ("Golf is a hobby of yours (confirmed
//: by you, 10 October)"), said that way from the next answer on; Not right
//: keeps it, and every near-variant of it, from being shown again. **One
//: compact pair on the sentence's own row** (INBOX 782, the owner: "redesign
//: the confirm and not right buttons ... and any other similar instances"): a
//: check and a cross with their words, quiet at rest, right-aligned, drawn by
//: `insightLine` for Chat and Tidy's Patterns and by `insightVerdictItems`
//: for the dashboard's ⋯. `onDone(verdict, result)` lets the surface replace
//: the line; a confirmed insight is drawn with no pair.
function insightVerdictItems({ rule, confirmed } = {}) {
  const INSIGHT_VERDICT_ITEMS = [
    { verdict: "confirm", label: "ph:check Confirm", title: "Right: say it as a fact", description: "This is right: say it as a fact from now on" },
    { verdict: "dismiss", label: "ph:x Not right", title: "Not right: never show this again", description: "Not right: never show this or anything like it again" },
  ];
  const base = confirmed ? [] : INSIGHT_VERDICT_ITEMS;
  //: Done is for a plan line (INBOX 1412); a confirmed one keeps only it.
  const done = { verdict: "done", label: "ph:check-circle Done", title: "Finished: stop saying it is open", description: "This plan is finished: stop saying it is open" };
  return rule === "drift" ? [...base, done] : base;
}

function insightSend(insight, verdict) {
  return apiJson(`/insights/${verdict}`, { method: "POST", body: JSON.stringify(insight) });
}

const insightDone = (() => {
  //: What takes an answer to an insight back, or null for one that cannot be. Done goes back everywhere it was marked:
  //: the promise, the box in its note and the reminder (`ai/one_tick.py`).
  function insightBack(insight, verdict, result) {
    const ids = result?.correction_ids || [];
    if (verdict === "confirm" && result?.id != null) return () => apiJson(`/insights/confirmed/${result.id}`, { method: "DELETE" });
    if (verdict === "dismiss" && ids.length) return () => Promise.all(ids.map((id) => apiJson(`/learned/corrections/${id}`, { method: "DELETE" })));
    if (verdict === "done") return () => insightSend({ ...insight, note_ids: result?.note_ids || insight.note_ids, undo: true }, "done");
    return null;
  }

  //: Its button, in the verdict pair's own compact recipe, so a row keeps its height.
  function insightUndoButton(run) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "insight-verdict";
    button.title = "Take that answer back";
    setLabel(button, "ph:arrow-counter-clockwise Undo");
    button.addEventListener("click", () => {
      button.disabled = true;
      run().catch((error) => {
        button.disabled = false;
        toast(error.message, true);
      });
    });
    return button;
  }

  //: A row under an answer (Chat, Ask) once it is answered: what was said of it and its Undo, which puts the question back.
  function insightAnswered(row, insight, verdict, result) {
    const asked = [...row.childNodes];
    const words = document.createElement("span");
    words.className = "insight-text";
    words.textContent = verdict === "confirm" ? `Confirmed: ${result.line}` : verdict === "done" ? "Marked done everywhere it shows." : "Not right: it will not be shown again.";
    row.replaceChildren(words);
    const back = insightBack(insight, verdict, result);
    if (!back) return;
    const undo = row.appendChild(
      insightUndoButton(async () => {
        await back();
        row.replaceChildren(...asked);
        row.querySelector("button")?.focus();
      })
    );
    undo.focus();
  }

  return { back: insightBack, undoButton: insightUndoButton, answered: insightAnswered };
})();

//: One insight sentence with its pair on the same row: the words take the
//: room, the pair sits at the end and wraps under them on a narrow screen.
function insightLine(insight, text, onDone, extraClass = "", send = insightSend) {
  const line = document.createElement("p");
  line.className = `insight-line ${extraClass}`.trim();
  const words = document.createElement("span");
  words.className = "insight-text";
  words.textContent = text;
  //: A plan confirmed in place keeps its Done, as after a reload (the
  //: surfaces replace the row's words on Confirm, which drops the pair).
  const attach = (about) =>
    line.append(
      insightVerdicts(about, (verdict, result) => {
        onDone?.(line, verdict, result);
        if (verdict === "confirm" && about.rule === "drift") attach({ ...about, confirmed: true, confirmed_id: result.id });
      }, send)
    );
  line.append(words);
  attach(insight);
  //: A pattern is a suggestion and can be paced; a cited line's check (B31) is not.
  if (insight.rule && send === insightSend) line.append(adaptPace.menu("insight", "this pattern"));
  return line;
}

//: **A run's "Started:" row becomes its ending** (INBOX 811 item 4, the
//: transparency agent's half): "Finished: Warming up the filing model, took
//: 4 s" or the failure, in the same row and place, under the history's key so
//: the finished list does not add a second row. Returns whether it settled.
function settleNotification(id, { key, kind, title, detail = "", action = null }) {
  const items = storedNotifications();
  if (items.some((n) => n.id === key)) return true;
  const row = items.find((n) => n.id === id);
  if (!row) return false;
  const report = noticeReport(action);
  if (report && items.some((n) => n !== row && noticeReport(n.action) === report)) {
    items.splice(items.indexOf(row), 1);
    forgetNotification(key);
  } else Object.assign(row, { id: key, kind, title, detail, action, at: Date.now() });
  delete row.runId;
  if (!prefs.set(NOTIFICATIONS_KEY, JSON.stringify(items))) return false;
  renderNotificationBadge();
  if (!$("notif-panel")?.classList.contains("hidden")) openNotifications({ keepWatermark: true });
  return true;
}

//: `send` is where the verdict goes: an insight's own route by default; a
//: cited line's peek (B31, B32) sends it to `/learned/verdict` instead.
function insightVerdicts(insight, onDone, send = insightSend) {
  const group = document.createElement("span");
  group.className = "insight-verdicts";
  group.setAttribute("role", "group");
  group.setAttribute("aria-label", "Is this right?");
  for (const item of insightVerdictItems(insight)) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = `insight-verdict is-${item.verdict}`;
    if (item.title) button.title = item.title;
    if (item.description) button.setAttribute("aria-description", item.description);
    setLabel(button, item.label);
    button.addEventListener("click", () =>
      send(insight, item.verdict)
        .then((result) => onDone?.(item.verdict, result))
        .catch((error) => toast(error.message, true))
    );
    group.appendChild(button);
  }
  return group;
}

//: **An answer that finished while its panel was shut** (the owner,
//: 2026-09-23: "if an AI response is started in the popup agent or the Atlas
//: guide and the user closes the panel before it finishes, post a
//: notification"). Closing either panel never stopped the run, the answer was
//: still written into a transcript nobody could see, and nothing said it had
//: arrived. Called by both panels at the end of a turn, only when that panel
//: is closed at that moment: a panel that is open is its own notice.
//:
//: The action is plain data because notifications live in localStorage: the
//: panel's name and the answer's id, which `reopenAnswerPanel` turns back
//: into "open the panel on that answer". After a reload the transcript is
//: gone and the id finds nothing, so it opens the panel and stops there.
reopenAnswerPanel.names = { agent: "Popup agent", guide: "Atlas" };

function reopenAnswerPanel({ panel, answer } = {}) {
  let list = null;
  if (panel === "agent") {
    surfaceBuild("palette");
    if (cmdPaletteOverlay.classList.contains("hidden")) toggleAgentPalette();
    list = cmdPaletteResults;
  } else if (panel === "guide") {
    openHelpChat();
    list = $("help-chat-messages");
  }
  if (!list || !answer) return;
  const row = [...list.querySelectorAll("[data-answer-id]")].find((el) => el.dataset.answerId === answer);
  if (!row) return;
  //: The list's own scrollTop, never `scrollIntoView`, which walks every
  //: scrolling ancestor and moves the page under the panel (DESIGN.md's
  //: recipe for a list that says where you are). After a frame, because the
  //: guide's sheet is built by the call above and has no size until then.
  requestAnimationFrame(() => {
    list.scrollTop += row.getBoundingClientRect().top - list.getBoundingClientRect().top;
  });
}

//: Tells the server something was seen or opened, behind the page: no toast, and no step to take back.
function tellQuietly(path, body) {
  return apiJson(path, { method: "POST", silent: true, body: JSON.stringify(body) });
}

//: A dialog written in index.html (Connections, History) comes before every sheet `openSheet` appends, on the same
//: layer, so from a phone's note page it was painted under the page: nothing seemed to happen. The one just opened
//: goes to the end of the body, where it is drawn on top and Escape and Back find it first.
function liftOpenedDialogs() {
  for (const overlay of document.querySelectorAll(".modal-overlay:not([data-sheet])")) {
    const open = !overlay.classList.contains("hidden");
    if (open === "wasOpen" in overlay.dataset) continue;
    if (!open) {
      delete overlay.dataset.wasOpen;
      continue;
    }
    overlay.dataset.wasOpen = "";
    const under = [...document.querySelectorAll(".sheet-overlay[data-sheet]:not(.hidden)")].some(
      (sheet) => overlay.compareDocumentPosition(sheet) & Node.DOCUMENT_POSITION_FOLLOWING
    );
    if (!under) continue;
    const focused = document.activeElement;
    document.body.append(overlay);
    if (overlay.contains(focused)) focused.focus();
  }
}

//: Those already open before this file came in were not opened just now: a sheet over them stays on top.
for (const overlay of document.querySelectorAll(".modal-overlay:not([data-sheet]):not(.hidden)")) overlay.dataset.wasOpen = "";

//: With no pointer a faded notice is gone, and in a sheet its button still took the tap: an Undo is read at the top of
//: the window instead (after a tick on a name's page). A notice that stays stands aside as before.
function toastLifts(box, area) {
  const lift = area?.role == "dialog" && [...box.children].some((t) => t.toastUndo) && matchMedia("(hover: none)").matches;
  if (lift) box.classList.add("is-above");
  return lift;
}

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
      setLabel(text, `ph:spin ${toast.oneStop(next)}`);
    },
    //: What it was waiting for is on the screen, and says so itself.
    drop: () => dismissToast(note),
    //: `done` swaps the spinner for the outcome and starts the ordinary
    //: six-second life every other toast has, so a finished job does not
    //: leave a permanent line on screen.
    //: Its action is the toast recipe's button and is kept in the bell like
    //: any other (INBOX 584: a bare link here read "this file.Show it").
    done(finalMessage, { isError = false, actionLabel = null, onAction = null, go = null, record = true } = {}) {
      finalMessage = toast.oneStop(finalMessage);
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

//: An import the last run was closed in the middle of: said, and watched to its end (app-import.js).
async function sayLeftImports() {
  const left = await apiJson("/import/left", { silent: true }).catch(() => []);
  if (left.length && (await ensureModule("appImport"))) watchLeftImports(left);
}

//: The words of `lowDisk` (status.js): the disk has filled up, or has room again.
function sayLowDisk(on) {
  if (!on) {
    toast.over("low-disk");
    toast("There is room on this disk again. Everything saves as before.");
    return;
  }
  //: To what takes the space, each kind a link to where it is cleared (L-general-10604: it opened one 21 KB backup).
  toastAction("This disk is full. Your notes still save, in room kept for this. Pictures, files and backups wait.", "Find room", () => openSettingsModal("about", "storage-bar"), {
    go: { settings: "about", focus: "storage-bar" },
    about: "low-disk",
    sticky: true,
  });
}

//: The notebook file's check at start (`GET /backups/integrity`, WORLD_CLASS
//: 25e) in one sentence that says what to do. Shared by the boot notice and
//: Settings, Import & export, so both say the same thing.
function integrityWords() {
  return "Your notebook file failed its check at start. Restore the newest backup in Settings, Import & export.";
}

//: What the check at start found, said once; `watchBackups` (status.js) loads this to say it.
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

//: **From one design to the other.** They are two sets of files (theme-boot.js), so the page is read again, at an address
//: that names neither: `?design=` there would win over the switch.
prefs.design = (to) => {
  prefs.set("design", to);
  if (to === "blend") sessionStorage.setItem("design-new", "1"); // said once on the page it opens (blend.js)
  const url = new URL(location.href);
  url.searchParams.delete("design");
  if (url.href !== location.href) history.replaceState(history.state, "", url);
  location.reload();
};

//: What an import brings, in words: "5 notes and 1 board", "2 boards", "0 notes".
function notesAndBoards(notes, boards) {
  return [notes || !boards ? nounCount(notes, "note") : "", boards ? nounCount(boards, "board") : ""].filter(Boolean).join(" and ");
}
