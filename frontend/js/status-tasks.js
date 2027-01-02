// status-tasks.js: a background job starting and finishing, said out loud (`noticeTaskTransitions`,
// called by status.js's task poll). Moved out of status.js (LEDGER L698) to come out of the boot gzip
// budget: lazy, the `statusTasks` bundle with a stand-in in lazy-entries.js.

//: **Housekeeping is listed, not announced** (INBOX 432). Warming the filing
//: model at launch opened the Agent activity panel over the notes and then
//: flew "Finished: Warming up the filing model" past the corner, two signals
//: for work nobody asked for and nothing waits on; filing a note already has
//: its own line under the composer. They still get a row in the run list and
//: still say so when they fail.
//: Start-up upkeep and Settings downloads too (INBOX 653).
const QUIET_TASK_KINDS = new Set([
  "job-warm-filing", "job-file-entry", "filing-late",
  "embeddings", "embedding-model", "reindex", "searxng-start", "searxng",
  "job-caption", "caption", "page-read", "ocr-range", "pull", "extra",
  "job-warm", "maintenance", "job-maintenance", "redate", "job-redate", "job-names", "backup",
]);

//: "Finished: X, took 4 s", "Failed: X" with the reason, "Stopped: X".
//: Where its row goes (L-general-10603): the report it left (an import's), or the one thing it worked on.
const TASK_THINGS = { note: "entry", board: "board", document: "doc", chat: "conversation", recording: "recording" };
function taskEndingGoes(ended) {
  const about = ended?.about || [];
  const report = about.find(([kind]) => kind === "report");
  if (report) return { open: "report", id: report[1], label: "See the report" };
  return about.length === 1 && TASK_THINGS[about[0][0]] ? { open: TASK_THINGS[about[0][0]], id: about[0][1] } : null;
}

function taskEndingWords(ended, label) {
  const took = ended ? jobDurationWords(ended.duration_ms) : "";
  const name = ended?.label || label;
  const rest = { detail: ended?.detail || "", action: taskEndingGoes(ended) };
  if (ended?.outcome === "failed") return { kind: "error", title: `Failed: ${name}`, ...rest };
  if (ended?.outcome === "cancelled") return { kind: "task", title: `Stopped: ${name}`, ...rest };
  return { kind: "task", title: `Finished: ${name}${took ? `, took ${took}` : ""}`, ...rest };
}

// --- a background job starting and finishing, said out loud --------------------
//
// Half of this existed and half did not, which is why it read as broken rather
// than as missing: `noticeTaskTransitions.recordEndings` records every *finish* into the
// notifications centre, but a **start** was recorded nowhere, and neither end
// was ever said out loud. So kicking off a re-index or an extras install and
// then going back to writing gave you no sign anything was happening and no
// sign when it stopped, the only trace was a screen inside Settings and a
// centre you had to open.
//
// What this adds is the transitions: a job appearing in `GET /tasks` and a job
// disappearing from it.
//
// The rule that keeps it from becoming noise: **a toast only for a job whose
// start this session actually saw.** These jobs run for minutes and the app
// may well have been opened halfway through one; announcing the end of
// something you were never told had begun is a notification about nothing.
// The centre still records both ends either way, because that is a record
// rather than an interruption.

//: The jobs seen running on the previous poll, keyed the way `taskKey` keys
//: them. A Map rather than a Set so a finish can name the job that ended
//: without needing the poll it vanished from to still carry it.
const seenRunningTasks = new Map();

//: The activity panel's row for each of those jobs, keyed the same way. Kept
//: beside `seenRunningTasks` rather than inside it because the two answer
//: different questions: that map is "did this session see it start", which is
//: what decides whether its end is announced, and this one is "which row on
//: screen is it".
const backgroundRunRows = new Map();

//: **A watched run that outlived its page** (L514): a transcription (or any
//: run its own surface watches) still running on the first poll after a
//: reload has no page watching it any more, so its ending is announced like
//: any other job's rather than passing in silence. Its start is not news.
//: (`polled` is a property, not a global: tests/test_global_scope_ratchet.py.)
function noticeTaskTransitions(running, history) {
  //: `name` distinguishes two downloads running at once; `kind` alone would
  //: merge them into one job that appears to start twice and finish once.
  //: Local, not a global (test_global_scope_ratchet).
  const taskKey = (task) => `${task.kind || "job"}:${task.name || ""}`;
  //: A bar only for a job that reports a real fraction.
  const fraction = (task) => (typeof task.progress === "number" ? task.progress : null);
  //: No run when the run list's surface never arrived (the server went away first).
  const keepRunRow = (key, run, task) => {
    if (!run) return;
    run.progress = fraction(task);
    renderAgentRunSummary(run);
    backgroundRunRows.set(key, run);
  };
  const now = new Map(running.map((task) => [taskKey(task), task]));
  const firstPoll = !noticeTaskTransitions.polled;
  noticeTaskTransitions.polled = true;

  //: A running job's row keeps its fraction and its own status line up to
  //: date. It is the same run list the chat's skill runs land in, an
  //: autonomous pass rewriting tags in the background is exactly the "agent
  //: model activity" the report was about, and reading it off `/tasks` is how
  //: it gets a progress bar the chat runs cannot have.
  for (const [key, task] of now) {
    const run = backgroundRunRows.get(key);
    if (!run) continue;
    run.progress = fraction(task);
    run.detail = task.detail || "";
    renderAgentRunSummary(run);
  }

  for (const [key, task] of now) {
    if (seenRunningTasks.has(key)) continue;
    seenRunningTasks.set(key, task);
    if (task.watched && firstPoll) task.orphaned = true;
    //: A chat answer, a transcription: the person is watching it where they
    //: started it. The status bar and Running jobs list it; nothing announces it.
    //: Nor is a download or an install agent activity: it was counted twice, "2 running" beside "2 running".
    if (task.watched || /^(pull|extra|embedding-model)$/.test(task.kind)) continue;
    const run = addAgentRun({
      kind: "job",
      name: task.label,
      icon: "ph:gear",
      detail: task.detail || "",
      //: Upkeep nobody asked for is listed in Activity and not counted on the chip (L-general-4729).
      quiet: QUIET_TASK_KINDS.has(task.kind),
      //: Stop is the same cancel the Running tab's Stop sends, for a job that can stop part way.
      stop: task.cancellable ? () => ensureModule("activity").then(() => ActivityKit.stopJob(`task:${task.kind}:${task.name || ""}`, task.kind)) : null,
    });
    keepRunRow(key, run, task);
    //: Upkeep the app starts itself is not news for the bell: only its
    //: failure is, which agentActivityNotice records below (audit 1030 Y7).
    if (!QUIET_TASK_KINDS.has(task.kind)) task.noticeId = recordNotification({
      kind: "task",
      title: `Started: ${task.label}`,
      detail: task.detail || "",
      runId: task.run_id || "",
      // Keyed per *start*, not per job. It used to be `task-start:${key}`,
      // which deduped against localStorage, so the second time the
      // autonomous pass (or any recurring job) ran, its start recorded
      // nothing at all, forever, because an entry with that exact id was
      // already stored from the first run days earlier. The poll-repeat this
      // was defending against is already handled by `seenRunningTasks` two
      // lines up, which `continue`s before reaching here.
      key: `task-start:${key}:${Date.now()}`,
    });
  }

  for (const [key, task] of [...seenRunningTasks]) {
    if (now.has(key)) continue;
    seenRunningTasks.delete(key);
    const row = backgroundRunRows.get(key);
    backgroundRunRows.delete(key);
    if (task.watched && !task.orphaned) continue;
    // The outcome comes from the server's own history, on this same payload, 
    // "it stopped appearing in the running list" is true of a job that died as
    // much as one that succeeded, and a cheerful toast over a failure is how
    // people learn to ignore toasts. Newest first, so `find` takes the ending
    // that just happened rather than a previous run of the same job.
    const ended =
      history.find((item) => task.run_id && item.run_id === task.run_id) ||
      history.find((item) => (item.kind || "job") === (task.kind || "job"));
    //: Its "Started:" row now says how it ended (INBOX 811 item 4).
    if (task.noticeId) {
      const endKey = ended ? `task:${ended.kind || ended.label}:${ended.at}` : `${task.noticeId}:end`;
      settleNotification(task.noticeId, { key: endKey, ...taskEndingWords(ended, task.label) });
    }
    if (ended?.outcome === "failed") {
      endAgentRun(row, { state: "failed", detail: ended.detail || "" });
      agentActivityNotice(`Failed: ${ended.label || task.label}`, { isError: true });
    } else if (ended?.outcome === "cancelled") {
      endAgentRun(row, { state: "stalled" });
      // Not an error and not an achievement, the user stopped it and already
      // knows. Recorded in the centre by recordEndings; no toast.
      continue;
    } else {
      endAgentRun(row, { state: "done" });
      if (!QUIET_TASK_KINDS.has(task.kind)) agentActivityNotice(`Finished: ${ended?.label || task.label}`);
    }
  }
  noticeTaskTransitions.recordEndings(history);
}

// --- a finished job's row in the notifications centre ---
//: Recording is the poll's work and drawing the Tasks pane is not: while both lived in `renderTaskHistory`
//: (the settingsPanes bundle, 33 KB) every boot fetched that bundle only to write the bell's rows.

//: Upkeep the app runs by itself (warming a model, re-indexing) is listed in
//: Settings, Tasks; the bell hears only when it fails (blind test 2026-10-31:
//: "Warming up: the search model" ten times over). `QUIET_TASK_KINDS` is
//: status.js's, keyed `job-<kind>` for the pool's jobs.
function taskEndingIsUpkeep(item) {
  const kind = item.kind || "";
  return item.outcome !== "failed" && (QUIET_TASK_KINDS.has(kind) || QUIET_TASK_KINDS.has(`job-${kind}`));
}

//: The rest of the app's own jobs (model info, resurfacing, a picture read
//: after a save): a finished one is listed in Settings, Tasks, and the bell
//: hears it only when it failed or a person started it (audit 1031 Z4).
function taskEndingIsAppsOwn(item) {
  return item.outcome !== "failed" && item.origin !== "you";
}

//: The history's half of the same rule: a finished run whose "Started:" row
//: is still stored (the page reloaded mid-run, so the poll never saw it end)
//: is settled by its run id.
function settleStartedNotification(item, key) {
  if (storedNotifications().some((n) => n.id === key)) return true;
  const started = item.run_id && storedNotifications().find((n) => n.runId === item.run_id);
  return Boolean(started) && settleNotification(started.id, { key, ...taskEndingWords(item, item.label) });
}

//: A finished background job goes into the notifications centre whether or not Settings is open, which is the
//: point of the centre (§36E): an install or a re-index finishes minutes after you stopped watching it.
//: A property, not a global: tests/test_global_scope_ratchet.py.
noticeTaskTransitions.recordEndings = function (history) {
  for (const item of history) {
    //: A turn the person watched in its own surface (a chat answer) is in
    //: Settings, Tasks, not announced: one notification per question asked
    //: would bury the ones that matter.
    if (item.origin === "you" && item.lane === "user") continue;
    if (taskEndingIsUpkeep(item)) continue;
    const key = `task:${item.kind || item.label}:${item.at}`;
    //: Its "Started:" row becomes the ending (INBOX 811 item 4): one row
    //: per run, never a stale "Started" left behind.
    if (settleStartedNotification(item, key)) continue;
    if (taskEndingIsAppsOwn(item)) continue;
    recordNotification({
      ...taskEndingWords(item, item.label), // the words its "Started:" row would have ended in
      // Keyed on the job and when it stopped, so the three-second re-render
      // does not add the same finished job over and over.
      key,
    });
  }
};
