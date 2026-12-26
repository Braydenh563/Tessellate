// status-bar.js: status bar, tasks, chat mode, model status and the offline gate, out of status.js (L-world-class-914 size cap).
// Classic script, loaded right after status.js, so top-level order is unchanged.

//: The running background jobs, straight from GET /tasks. Not reassembled from
//: `modelStatus`, routes_tasks.py exists precisely because the frontend used
//: to build this list out of the two jobs that happened to be in the status
//: payload, and everything else (the embedding warm-up, the SearXNG install)
//: was invisible.
let backgroundTasks = [];


// One item: an icon, a number, and a word. The number is bold and tabular so
// the row does not twitch sideways as counts change, a status bar that moves
// while you are reading it is the thing the header was rebuilt to stop doing.
function paintStatusItem(id, { icon, value, label, title, tone = "", shortcut = "", rest = "" }) {
  const button = $(id);
  if (!button) return;
  //: `shortcut` is a `DEFAULT_SHORTCUTS` action: its current binding goes on
  //: the tooltip (INBOX 701), and only when there is a tooltip to put it on.
  if (title && shortcut) title = shortcutTitle(title, shortcut);
  //: A gesture named after the chord ("right-click for the last 3").
  if (title && rest) title = `${title}: ${rest}`;
  //: The same words again change nothing: the Undo and Redo pair repaints on every document keystroke, and rebuilding the buttons cost
  //: style and layout work a bare editor does not pay (L323: UpdateLayoutTree 7.7 ms a key at 4x, 2.3 bare). The last paint is kept on the
  //: button (`paintSig`), not a new global, and dropped if the button's children were replaced from outside.
  const sig = [icon, value, label, title, tone].join("\u0001");
  if (button.paintSig === sig && button.firstChild) return;
  button.paintSig = sig;
  button.replaceChildren();
  if (icon) {
    const glyph = document.createElement("span");
    setLabel(glyph, icon);
    glyph.setAttribute("aria-hidden", "true");
    button.appendChild(glyph);
  }
  if (value != null) {
    const strong = document.createElement("b");
    strong.textContent = String(value);
    button.appendChild(strong);
  }
  if (label) {
    //: A space between the number and its word, not drawn (a flex row drops
    //: it) but read: "29notes" is what a tool takes the visible text to be.
    if (value != null) button.append(" ");
    const text = document.createElement("span");
    text.textContent = label;
    button.appendChild(text);
  }
  button.title = title || "";
  // The title doubles as the accessible name, exactly as `smallButton` already
  // does: without this the three icon-only status buttons (Undo, Redo,
  // Commands) announce as a bare "button" to a screen reader. The ones that
  // also paint a `value`/`label` have real text and do not need it, but
  // setting it uniformly keeps the two from drifting apart.
  //: WCAG 2.5.3, the visible words are part of the name ("29 notes: Your
  //: notebook..."), which axe's label-content-name-mismatch found on the
  //: notes and reminders counts.
  const shown = [value, label].filter((part) => part != null && part !== "").join(" ");
  if (title) button.setAttribute("aria-label", shown ? `${shown}: ${title}` : title);
  else button.removeAttribute("aria-label");
  button.classList.toggle("status-due", tone === "due");
}

//: The notebook's own total (`/entries/count`, `count_notes`: archived in), with the list's
//: later adds and bins applied, so the bar and the dashboard say one number: five totals
//: were on screen at once (L-general-470). The list's own count until it answers. On
//: `noteEngine` (notes-list.js), not new globals (test_global_scope_ratchet).
(() => {
  let counted = null;
  noteEngine.refreshTotal = () => {
    const base = noteCountExcludingDrafts();
    apiJson("/entries/count").then((got) => { counted = { server: Number(got?.count) || 0, base }; renderStatusBar(); }).catch(() => {});
  };
  noteEngine.notebookTotal = () => {
    //: A meaning search makes the list its answer; the notebook is still its own size.
    if (counted && noteSemanticLoaded()) return counted.server;
    const now = noteCountExcludingDrafts();
    return counted ? Math.max(0, counted.server + now - counted.base) : now;
  };
  //: What a dashboard total says: the notebook count once known, else the stats route's own.
  noteEngine.shownTotal = (fallback) => (counted ? noteEngine.notebookTotal() : fallback);
})();

function renderStatusBar() {
  if (!$("status-bar")) return;

  // The notebook's size, from the list the app has already loaded rather
  // than from /insights/stats: costs nothing, and is exact once loadEntries
  // finishes. GET /entries pages for a large notebook now (ENTRIES_PAGE_SIZE
  // above), so for the first moment after unlocking a several-thousand-note
  // notebook this can undercount while later pages are still landing in the
  // background: self-corrects within a render or two, and is still a more
  // honest number than showing nothing while it catches up. Before the first
  // load it says nothing rather than "0 notes", which would be a lie for the
  // second it is up.
  paintStatusItem("status-notes", {
    icon: "ph:note",
    //: Drafts left out, as the Notes list and its sidebar count leave them
    //: out: three places saying three numbers was the owner's "do I have
    //: 29, 30, or 31 notes?".
    value: entriesEverLoaded ? noteEngine.notebookTotal() : "–",
    label: noteEngine.notebookTotal() === 1 && entriesEverLoaded ? "note" : "notes",
    title: "Your notebook, archived notes included",
  });

  // Due, or open. The same choice the dashboard's tile makes, and it has to
  // stay the same choice: two counters visible at once that count differently
  // is worse than either alone.
  const { open, due } = reminderCounts;
  paintStatusItem("status-reminders", {
    icon: due ? "ph:alarm" : "ph:check-circle",
    value: due || open,
    label: due ? "due" : "open",
    title: due
      ? `${nounCount(due, "reminder")} due now`
      : nounCount(open, "open reminder"),
    tone: due ? "due" : "",
  });
  //: None open and none due is not a state (L-ui-modernisation-295): the Reminders tab is the way in.
  $("status-reminders").classList.toggle("hidden", !due && !open);

  // The job slot appears only while there is one. Where several run at once it
  // shows the first, /tasks orders them newest-concern-first, and says how
  // many are behind it, because a bar is one line and a queue is not.
  const task = backgroundTasks[0];
  const slot = $("status-task");
  slot.classList.toggle("hidden", !task);
  if (task) {
    //: "2 running: Answering 'what is a mouse'" (INBOX 805): how many, and
    //: the newest concern by name. The ring is the shared working mark
    //: (`ph:spin`), which only breathes under reduced motion.
    const count = backgroundTasks.length;
    paintStatusItem("status-task", {
      icon: "ph:spin",
      value: count,
      label: `running: ${task.label}`,
      //: The first task's name is already the label, and the label is part
      //: of the accessible name, so the title carries only what it adds
      //: (HR10: "running: X: X"): its detail, then the ones behind it.
      title: [[task.detail, ...backgroundTasks.slice(1).map((t) => `${t.label}${t.detail ? `, ${t.detail}` : ""}`)].filter(Boolean).join("\n"),
        "Press to open Activity"].filter(Boolean).join("\n\n"),
    });
  }

  // Commands, the popup agent, Find and the Guide work from every tab and had
  // nothing on screen saying so. Icon-only at every width (INBOX 618): the word is clipped
  // by CSS, and names the button so a screen reader and voice control keep it.
  // The word is the scope (UX-07: "Ask" is Notes' and Chat's); who answers is in
  // the tooltip, because the Guide can be renamed in Settings.
  const door = (button, icon, name, title) => {
    const glyph = document.createElement("i");
    glyph.className = `ph ${icon}`;
    glyph.setAttribute("aria-hidden", "true");
    const word = document.createElement("span");
    word.textContent = name;
    button.replaceChildren(glyph, word);
    button.setAttribute("aria-label", name);
    button.title = title;
  };
  door($("status-command"), "ph-command", "Commands", shortcutTitle("Search everything and jump anywhere", "palette"));
  const asks = $("status-agent").dataset.live === "waiting";
  door($("status-agent"), "ph-strategy", "Agent", shortcutTitle(asks ? "The agent is waiting for your answer" : "Ask the agent anything, from any tab", "askAgent"));
  door($("status-find"), "ph-magnifying-glass", "Find", shortcutTitle("Search your notes and the app", "findAnything"));
  const guideName = typeof GUIDE_NAME === "string" ? GUIDE_NAME : "Atlas";
  door($("status-guide"), "ph-compass", "Guide", shortcutTitle(`Ask ${guideName} about this app`, "askAtlas"));
}

// Hover is handled in CSS. This is the click half, needed for touch, where
// there is no hover, and for keyboards, where there is no pointer.
function toggleAiStatusPopup(force) {
  const button = $("ai-status");
  const popup = $("ai-status-popup");
  if (!button || !popup) return;
  const open = force !== undefined ? force : !button.classList.contains("pinned");
  button.classList.toggle("pinned", open);
  button.setAttribute("aria-expanded", open);
  // Visibility, not the `hidden` attribute: `hidden` is display:none, which
  // the CSS hover rule would then have to fight. The stylesheet owns whether
  // the popup is shown; this only records that it has been pinned open.
  popup.classList.toggle("pinned", open);
}

// What to call the backend on screen. The whole UI was written when there was
// only Ollama, and the word is in a dozen strings; this is the one place that
// decides, so the rest read from it (§6).
// The Chat / Agent pair. The hidden checkbox stays the single source of truth
//, every other reader in the app already consults it, and a second store for
// the same fact is how two of them end up disagreeing. These buttons just show
// it and set it.
//: Whether Agent mode can run right now: a model that can answer
//: (`model_ready`: a reachable server is not enough, INBOX 778), or the Needle
//: extra on disk (decision 22). No status yet or a failed poll counts as
//: neither. One reader, so the segment, the "Ask about this" switch and the Web
//: toggle's title cannot disagree.
function agentModeAvailable() {
  return modelStatus?.model_ready === true || !!modelStatus?.tools_engine;
}

function renderChatModeSeg() {
  //: **Agent mode needs something that can call tools** (INBOX 725, the
  //: owner: "maybe agent mode should be disabled though unless needle is used
  //: to call tools without an ai"). With no model and no Needle it is greyed
  //: with its reason and Ask shows as the mode in use, without touching the
  //: saved choice, which comes back with the model. With Needle ready it runs
  //: there, and says so.
  const engine = modelStatus?.tools_engine || null;
  const gated = !agentModeAvailable();
  const agentButton = document.querySelector('#chat-mode-seg [data-chat-mode="agent"]');
  if (agentButton) {
    if (agentButton.dataset.enabledTitle === undefined) agentButton.dataset.enabledTitle = agentButton.title;
    //: aria-disabled, not disabled (E61): the button stays a Tab stop and a press opens the
    //: same "Needs a model" popover Plan does (`openModelOffer`), so the reason is not hover-only.
    agentButton.setAttribute("aria-disabled", gated);
    agentButton.classList.toggle("ai-unavailable", gated);
    agentButton.title = gated
      ? "Needs a model or the Needle package"
      : engine
        ? "Agent: the app's own tools only"
        : agentButton.dataset.enabledTitle;
  }
  renderWebSearchToggle();
  const agent = document.getElementById("tools-toggle")?.checked && !gated;
  if (!(agent && modelStatus?.model_ready !== true)) showAgentNoModelHint(false);
  // Two `addEventListener` calls for Quit and Clear-history used to sit here,
  // spliced into the middle of this function by an editing accident. It parsed,
  // so nothing complained: but this function runs on every chat-mode change,
  // so each call bound *another* listener to both buttons. Clicking Quit after
  // switching modes a few times opened that many confirm dialogs and fired
  // that many shutdown requests. The correctly-placed copies of both are
  // registered once, at the bottom of this file, where every other handler is.
  for (const button of document.querySelectorAll("#chat-mode-seg button")) {
    const active = button.dataset.chatMode === (agent ? "agent" : "chat");
    button.classList.toggle("active", active);
    button.setAttribute("aria-pressed", active);
  }
  const seg = document.getElementById("chat-mode-seg");
  if (seg) seg.dataset.lineMode = agent ? (modelStatus?.model_ready === true ? "agent" : "appTools") : "chat";
  syncChatModeLine();
}

//: Agent with no model (INBOX 840, CHAT_PLAN 22a): the first choice of it says
//: so under the composer; the segment's title always does.
function showAgentNoModelHint(on) {
  const line = document.getElementById("chat-agent-hint");
  if (line) line.classList.toggle("hidden", !on);
}

async function setChatMode(mode) {
  const agent = mode === "agent";
  $("tools-toggle").checked = agent;
  if (agent && agentModeAvailable() && modelStatus?.model_ready !== true && !prefs.has("agentNoModelHint")) {
    prefs.set("agentNoModelHint", "1");
    showAgentNoModelHint(true);
  }
  renderChatModeSeg();
  // Remembered, because it is a way of working rather than a per-message
  // choice: the same preference the checkbox always wrote.
  await apiJson("/preferences", {
    method: "PUT",
    noToast: true, // the pressed button shows it; the settings toast sat on it
    body: JSON.stringify({ tools_enabled: agent }),
  }).catch(() => {});
}

// True while the user is mid-edit, so a status poll doesn't overwrite the
// address they are halfway through typing. The polling that keeps this screen
// live is the reason: without it, a five-second refresh eats every third
// keystroke.
let backendFieldsDirty = false;

// GET /tasks, once per status poll, feeding everything that wants to know what
// is running: the status bar's job slot, the Background tasks panel when it is
// open, and the notifications centre.
//
// That last one was a real gap rather than a tidy-up. `noticeTaskTransitions.recordEndings`
// records a finished job into the centre "whether or not this screen is open, 
// which is the point of the centre", but the only thing that called it was
// `renderTasks`, and the only thing that called *that* was the panel being on
// screen. So a re-index that finished while you were anywhere else, which is
// most of them, since these jobs run for minutes, was recorded nowhere. It is
// polled from here now, so the record does not depend on being watched.
//: Debounced, because committing a note with four images is four writes and
//: one job list. 600ms rather than immediately: the thread is started after
//: the response is written, so a poll racing it by a millisecond sees the
//: state from just before the job existed, the exact miss this fixes.
let jobPollKick = null;
function kickBackgroundTaskPoll() {
  //: A write that starts a job is the clearest "something just changed"
  //: there is, so the status poll's idle backoff (see `resetStatusCadence`)
  //: starts again from 30s rather than the job's progress being reported on
  //: a two-minute delay. Reached only from `api()` on a non-GET, which
  //: cannot happen before this file has finished evaluating, so the `const`
  //: that function reads is always past its temporal dead zone by then.
  resetStatusCadence();
  clearTimeout(jobPollKick);
  jobPollKick = setTimeout(() => {
    refreshBackgroundTasks().catch(() => {
      // A poll is best-effort, it runs again on the status loop regardless.
    });
  }, 600);
}

const TASKS_RUNNING_MS = 1500;
const tasksState = { beat: null };

async function refreshBackgroundTasks() {
  // Before the unlock there is no token and this is a guaranteed 401 on every
  // poll: noise in the browser's network log and in the server's, where it
  // reads as an auth failure worth investigating.
  if (!authToken()) {
    backgroundTasks = [];
    return;
  }
  const body = await apiJson("/tasks", { silent: true }).catch(() => null);
  backgroundTasks = body?.tasks || [];
  document.dispatchEvent(new Event("mm-tasks")); // the media chips (MediaBusy, lightbox.js) repaint
  //: While anything runs, the slot keeps its own beat (INBOX 805, B77): on
  //: the status loop alone it waited behind `/models/status`, which a busy
  //: runner makes slow exactly while jobs run, and it said "running" for 12 s
  //: after the job had ended (scratchpad/late805.js).
  clearTimeout(tasksState.beat);
  if (backgroundTasks.length && !document.hidden) {
    tasksState.beat = setTimeout(() => refreshBackgroundTasks().catch(() => {}), TASKS_RUNNING_MS);
  }
  noticeTaskTransitions(backgroundTasks, body?.history || []);
  renderStatusBar();
  // One fetch, not two: the panel renders from this payload rather than asking
  // again a few milliseconds later.
  //: While the panel's stream is open it paints the rows (ai-tools.js
  //: `followTaskLines`); the poll then only keeps the bar current.
  //: Recording the finished jobs is `noticeTaskTransitions.recordEndings`, called from the transitions above (status-tasks.js),
  //: so nothing here loads the settingsPanes bundle until the Tasks pane is on screen (L-world-class-844).
  if (settingsModalOpen() && currentSettingsSection === "tasks" && !taskLineStream.controller) renderTasks(body);
}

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

// --- optional extras and embedding models: Settings, Packages, is settings-packages.js (lazy, INBOX 595) ---

async function refreshModelStatus() {
  // Locked: no token, so every request is a guaranteed 401, noise in both
  // logs and a wake-up of the Python process for nothing. Re-arm cheaply and
  // let the unlock path call this itself (it does, after login).
  if (!authToken()) {
    clearTimeout(statusTimer);
    statusTimer = setTimeout(refreshModelStatus, 10000);
    return;
  }
  try {
    // silent: a poll must never trigger the lock screen (Wave O fix).
    // Fast-fail timeout: if the LLM hangs, the UI reflects offline in 8s.
    // Backend's own worst case is 2.5s (INSTALLED_REFRESH_BUDGET: the runner
    // call has its own thread and a poll serves the last answer past that),
    // so 8s leaves real headroom instead of racing it at the wire.
    const next = await apiJson("/models/status", {
      silent: true,
      cacheMs: 600,
      //: A timeout of a silent request (this poll is the only one that sets
      //: its own `AbortSignal.timeout`) is the "slow" state below, asked
      //: again on the next tick, so `api()` does not log it.
      signal: AbortSignal.timeout(8000)
    });
    //: **Nothing has answered yet is not an answer** (INBOX 1426 L1): the
    //: server's first seconds after a start, with the runner still busy. Keep
    //: what the page had, show "Checking", and ask again soon.
    if (next?.ollama_checking) {
      modelStatusProblem = "checking";
    } else {
      modelStatus = next;
      statusEverAnswered = true;
      modelStatusProblem = null;
    }
  } catch (err) {
    //: **A slow answer keeps the last good status** (OPEN ledger 1520): the
    //: Agent panel and the pill used to grey on every timeout and flicker
    //: back on the next poll. Only "slow" is flagged (`modelStatusProblem`),
    //: and Settings still says so. A fault or an unreachable server drops the
    //: status as before, so the pill shows the worst case.
    if (err?.name === "TimeoutError" || err?.name === "AbortError") modelStatusProblem = "slow";
    else {
      //: A failed poll while the server answers keeps the last known status (L70, L79): nulling it greyed the Agent
      //: panel until the next poll. Only a server that does not answer at all drops it, so the pill shows the worst case.
      const up = await fetch("/health", { signal: AbortSignal.timeout(3000) }).then((r) => r.ok).catch(() => false);
      if (!up) modelStatus = null;
      modelStatusProblem = up ? "error" : "down";
    }
  }
  //: **The feature rows ride every poll, not only Settings.** They used to be
  //: read only when Settings rendered, so until Settings had been opened once
  //: the ⋯ sheet said "Models aren't available yet" and a picker in a
  //: surface had nothing to show. The poll already carries them.
  if (modelStatus && Array.isArray(modelStatus.feature_models)) {
    featureModels.take();
  }
  syncFeatureModelSelects();
  renderAiPill();
  syncModelGatedControls();
  sayChatModelChosen(modelStatus);
  // The status bar's job slot rides this loop rather than starting one of its
  // own, so it inherits the whole cadence: one second while something is
  // running, thirty when idle, two minutes behind a hidden tab. Idle, `/tasks`
  // is asked every other tick: a job that starts from this page kicks the poll
  // itself (`kickBackgroundTaskPoll`), so an idle minute only has to notice a
  // job started somewhere else, and once a minute is soon enough for that.
  const idle = !jobsRunning() && !settingsOpen();
  if (!idle || Date.now() - backgroundTasksAskedAt >= TASKS_IDLE_MS) {
    backgroundTasksAskedAt = Date.now();
    await refreshBackgroundTasks();
  }
  if (settingsOpen()) renderSettings();

  clearTimeout(statusTimer);
    // Off while the tab is hidden; 30s when idle (the status changes in
    // minutes, and every tick wakes the model runner). **Doubling while the
    // answer is byte-identical** (INBOX 266 item 7, gate: at most 2 requests an
    // idle minute); any change, a return to the tab, Settings or a job drops it
    // back to 30s. Cost: Ollama starting is seen in up to two minutes on an idle
    // laptop.
  const fingerprint = JSON.stringify(modelStatus);
  if (fingerprint !== statusFingerprint) {
    statusFingerprint = fingerprint;
    statusIdleDelay = STATUS_IDLE_MS;
  } else if (!jobsRunning() && !settingsOpen() && !document.hidden) {
    statusIdleDelay = Math.min(statusIdleDelay * 2, STATUS_IDLE_CEILING_MS);
  }
  const delay = modelStatusProblem === "checking"
    ? 1500
    : jobsRunning()
    ? 1000
    : document.hidden
      ? 120000
      : settingsOpen()
        ? 3000
        : statusIdleDelay;
  statusTimer = setTimeout(refreshModelStatus, delay);
}

// Refresh immediately when the user returns to the tab, so a status that went
// stale while hidden snaps up to date instead of waiting out the long delay.
document.addEventListener("visibilitychange", () => {
  if (!document.hidden) {
    resetStatusCadence();
    refreshModelStatus();
  }
});

// Controls that only work with a chat model running are disabled with the
// reason, before the effort, not failed after it. **The list lives in the
// markup** (INBOX 203): `data-needs-model="<why>"` on the control, so a
// control added later cannot be forgotten here; `tests/test_frontend_ids.py`
// holds the inventory. Never marked: Save, Ask, search, tags, categories, the
// graph, reminders, documents, the meeting Save and "Map from notes"
// (`WORKS_WITHOUT_A_MODEL`): they work without a model and must not look
// diminished by its absence.

//: **The one sentence a disabled AI control says** (CHAT_PLAN.md decision 11:
//: "every AI control is visible, disabled, with a tooltip 'Connect a model in
//: Settings' and a one-click link"). It named Ollama before,
//: which is one of the three providers this app supports and tells somebody
//: running llama.cpp or an OpenAI-compatible server to start the wrong thing. Settings is where all three are set up, so Settings is what a
//: control points at.
const AI_OFFLINE_HINT = "Connect a model in Settings";

//: Unknown status (locked, still loading) is available: better to let a click
//: fail than to grey out a working button on a slow start.
//:
//: **Off means no model can answer, not only no server** (ledger 1521;
//: INBOX 778: a reachable server with no chat model installed answers
//: nothing). The server folds the clauses (runner down, `model_ready`, the
//: Needle `tools_engine` exemption) into one `ai_off` field (L643).
//: `strict` (L128): no model can write a reply, the Needle engine not holding it open, for a control only a model can
//: serve (Tag with Atlas, the merge assist, the nudge): `ollama_running` alone is true for a server with nothing installed.
function aiIsOff(strict = false, status = modelStatus) {
  //: The server's one verdict (`ai_off`, routes_models.py); before the first poll, not off.
  if (!status) return false;
  if (strict) return status.ollama_running === false || status.model_ready === false;
  return status.ai_off === true;
}

//: **Why this restores rather than enables.** The status poll runs this every
//: tick, one second while a job is going, and some of the gated controls have a
//: busy state of their own: Save notes is disabled until the extract has notes
//: to save and again while it saves, the guide's Ask is disabled for the length
//: of a question. A plain `disabled = off` would hand all of those back mid-run
//: on the next tick. So the gate records that it was the one that closed a
//: control and reopens only what it closed.
//: **A gated control that answers when pressed** (DOCUMENTS 24 row 3, the
//: CHAT_PLAN gating pattern). One marked `data-model-offer` is not disabled
//: with no model: it is `aria-disabled`, still a Tab stop, and a press opens a
//: popover saying why, what still works here (the attribute's own line) and
//: one way on, Connect a model. A disabled button explains nothing to someone
//: who presses it: the no-model sweep counted the documents' two as dead.
function closeModelGate(control) {
  if (control.dataset.modelOffer !== undefined) {
    control.setAttribute("aria-disabled", "true");
    return;
  }
  if (control.disabled) return;
  control.dataset.modelGated = "1";
  control.disabled = true;
}

function openModelGate(control) {
  if (control.dataset.modelOffer !== undefined) control.removeAttribute("aria-disabled");
  if (!control.dataset.modelGated) return;
  control.disabled = false;
  delete control.dataset.modelGated;
}

//: Capture, so the control's own handler (which would start the AI act)
//: never sees a press made while the gate is shut.
document.addEventListener(
  "click",
  (event) => {
    const control = event.target.closest?.('[data-model-offer][aria-disabled="true"]');
    if (!control) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    openModelOffer(control);
  },
  true
);

//: The body's own controls are gated when it is built (settings-body.js), not before.
onSurface("settings", () => syncModelGatedControls());
//: The chat badge and the feature model selects are hooked in ai-tools.js, where they are defined: onSurface runs
//: its hook at once when the surface is already built, and from here that called into a later script (phoneshare).
onSurface("chat", () => syncModelGatedControls());
onSurface("notes", syncModelGatedControls);
onSurface("palette", () => { syncModelGatedControls(); syncAgentPaletteAvailability(); });
function syncModelGatedControls(status = modelStatus) {
  const off = aiIsOff(true, status);
  for (const control of document.querySelectorAll("[data-needs-model]")) {
    const reason = control.dataset.needsModel;
    if (off) {
      closeModelGate(control);
      //: `=== undefined`, not a truthiness test, and the saved copy is dropped
      //: once it has been put back. A control whose own title is empty saves
      //: "" here, and `!""` is true, so on the next tick of the poll (one
      //: second while a job runs) the gated sentence was saved over the empty
      //: original and then restored as if it were the original: nine of the
      //: fifteen kept "Connect a model in Settings" as their tooltip after the
      //: model came back. Measured: 9 of 15 wrong, now 0.
      if (control.dataset.enabledTitle === undefined) {
        control.dataset.enabledTitle = control.title || "";
      }
      control.title = `${reason}. ${AI_OFFLINE_HINT}.`;
    } else {
      openModelGate(control);
      if (control.dataset.enabledTitle !== undefined) {
        control.title = control.dataset.enabledTitle;
        delete control.dataset.enabledTitle;
      }
    }
    control.classList.toggle("ai-unavailable", off);
  }
  //: With no model server answering, the per-feature models and the sampling
  //: settings have nothing to act on (owner, 2026-10-12): hidden, unless a
  //: feature already has an override of its own, which must stay visible so it
  //: can be cleared (WORLD_CLASS_PLAN 20).
  const holdsOverride = Number(status?.feature_models_overridden || 0) > 0;
  document.getElementById("feature-models-config")?.classList.toggle("hidden", off && !holdsOverride);
  const sampling = document.getElementById("sampling-box");
  (sampling?.parentElement?.classList.contains("fold-help-wrap") ? sampling.parentElement : sampling)?.classList.toggle("hidden", off);
  //: The badge is a span, not a button, so `disabled` does nothing to it
  //: (see its own comment in `renderTimelineEntry`). Explicitly hidden here so
  //: a badge drawn while the model was online doesn't sit on screen as a
  //: broken promise once it drops.
  for (const badge of document.querySelectorAll(".untagged-ai")) {
    badge.style.display = off ? "none" : "";
  }
  //: The link half of decision 11. A tooltip on a disabled control is read by
  //: somebody who already suspects the answer; a person who does not know why
  //: half the app went quiet needs a sentence they can act on, in the place
  //: they are looking. Two surfaces, because those are the two that are
  //: nothing but AI: Ask keeps working (it falls back to the search results
  //: beside it) and says so, the popup agent cannot and says that.
  renderAiOfflineNotice(
    document.getElementById("ask-offline"),
    "No model needed: Ask answers from your notes. Connect one for AI answers.",
    { dismissible: true, detail: "Ask answers from your notes alone until one is connected." }
  );
  //: The Ask box is on the Notes tab: its switch is drawn right when Notes is shown (`revealTab` asks too).
  if (document.body.dataset.tab === "notes") ensureModule("askCompose");
  //: The agent with no model runs acts and readings (AGENT_SKILLS_REFORM
  //: "Deepened 2026-10-10" row 1, `ai/starter_acts.py`), so the line says
  //: what a model adds rather than that nothing runs.
  renderAiOfflineNotice(
    document.getElementById("command-palette-offline"),
    "No model needed: the agent runs acts and reads your notes. Connect one to draft.",
    { dismissible: true, detail: "Reminders, notes, tags, links and the day's changes work now. Open questions and drafting need a model." }
  );
  //: The Chat tab (INBOX 266 part 1, then 725): with no model a message is
  //: answered from the notes by the composer, so the box stays open and the
  //: line says what a model would add rather than that nothing answers.
  renderAiOfflineNotice(
    document.getElementById("chat-offline"),
    "No model needed: Chat answers from your notes. Connect one for Plan and Agent.",
    { dismissible: true, detail: "Chat quotes your notes until one is connected. A model adds AI answers, Plan and Agent mode." }
  );
  //: And the writing desk, which is the third surface that is nothing but
  //: Atlas: with no model it cannot draft at all, and before this the only
  //: thing that said so was a title on a button that could not be pressed.
  renderAiOfflineNotice(
    document.getElementById("draft-offline"),
    "No model needed: the rest writes by rule. Connect one for Carry on and Translate."
  );
  //: UX-12: any other AI-only widget names its own line.
  for (const line of document.querySelectorAll("[data-offline-line]")) renderAiOfflineNotice(line, line.dataset.offlineLine);
  //: A field that still works with no model says what it does then.
  for (const field of document.querySelectorAll("[data-offline-placeholder]")) {
    if (field.dataset.onlinePlaceholder === undefined) field.dataset.onlinePlaceholder = field.placeholder;
    field.placeholder = off ? field.dataset.offlinePlaceholder : field.dataset.onlinePlaceholder;
  }
  //: Surfaces built in script (the inline AI bar) follow the change live.
  if (syncModelGatedControls.off !== off) {
    syncModelGatedControls.off = off;
    document.dispatchEvent(new CustomEvent("mm-model-gate", { detail: { off } }));
  }
  syncAgentPaletteAvailability();
  renderChatModeSeg();
}

//: **A control built after the last poll is gated when it arrives** (the
//: owner, 2026-10-10: "I can still activate skills ... when I have no model
//: running"). The poll applies `data-needs-model` every tick, but idle that is
//: thirty seconds, and the chat dock's Skills button is built by skills.js when
//: the dock first draws: it stayed pressable for up to half a minute after
//: boot (measured: enabled 2.5 s in, with the attribute set). Watching for added
//: nodes covers every lazily built control, including ones not written yet,
//: rather than asking each builder to remember a call. The records of one
//: task arrive together, so one gate pass however many nodes land.
//: It is also the app's one always-on watch for nodes arriving anywhere: a feature that must notice the page changed
//: under it (the tour re-placing its ring when content loads above a control) sets `bodyNodesAdded.hook`, instead of
//: opening an observer of its own (tests/test_frontend_wake_sources.py).
//: `records` takes the others (sheets-selects.js enhances selects and date fields that arrive), each given the batch.
//: `watch` takes the callbacks that also need the `class`, `open` and `data-panel-min` flips (the scroll lock, the buddy's
//: cover, a question waiting for a dialog to close), each given the whole batch: one observer where three more each queued
//: a record per mutation (L-general-523). `hook` and `records` still see node changes only.
const bodyNodesAdded = { hook: null, records: [], watch: [] };
//: A board's own layers never hold a dialog, an overlay, a select or a model-gated control, and an open adds every card
//: there: the scans below were 94 ms of a 300-item board's open at 4x CPU (L-whiteboard-180).
bodyNodesAdded.observer = new MutationObserver((all) => {
  const records = all.filter((r) => !r.target.closest?.(".wb-html-layer, .wb-svg-layer"));
  if (!records.length) return;
  const nodes = records.every((r) => r.type === "childList") ? records : records.filter((r) => r.type === "childList");
  for (const each of bodyNodesAdded.watch) each(records);
  if (!nodes.length) return;
  bodyNodesAdded.hook?.();
  for (const each of bodyNodesAdded.records) each(nodes);
  if (modelStatus && nodes.some((r) => [...r.addedNodes].some((n) => n.querySelector?.("[data-needs-model]") || n.matches?.("[data-needs-model]")))) syncModelGatedControls();
});
bodyNodesAdded.observer.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ["class", "open", "data-panel-min"] });

//: **The bar speaks when something changed** (L-ui-modernisation-6975): the controls that only open something are rows of
//: one ⋯ at every width, and each press is the bar's own button, as the phone's App menu does (`PHONE_STATUS_ROWS`). CSS
//: alone decides which are out: `[data-tuck]` with nothing to say is not drawn, and its owner says it (`data-live`, the
//: tray's count). A row shows while its button is not drawn, so a control is in one place; switched off in Settings it is
//: in neither.
(() => {
  const bar = $("status-bar");
  const opener = $("status-more");
  const wrap = kebabMenu.fill(opener.parentElement, [], opener.title);
  const menu = wrap.lastElementChild;

  //: The markup says which and in what group (`data-tuck`), and the shortcut a row shows (`data-tuck-keys`).
  const tucked = () => ["talk", "open"].flatMap((group) => [...bar.querySelectorAll(`[data-tuck="${group}"]`)]).filter((button) => !button.closest(".status-slot-off, .hidden") && !button.checkVisibility());
  const row = (button) => {
    const { tuck: group, tuckKeys: keys } = button.dataset;
    //: The count is the row's name ("30 notes"); its accessible name goes on to say what it counts, which the title does here.
    const name = button.querySelector("b") ? button.textContent : button.getAttribute("aria-label");
    return { label: `ph:${button.querySelector(".ph").classList[1].slice(3)} ${name}`, title: button.title, keys: keys && shortcutHint(keys), group, run: () => button.click() };
  };
  wrap.addEventListener("click", (event) => {
    if (!opener.contains(event.target) || !menu.classList.contains("hidden")) return;
    menu.replaceChildren();
    kebabMenu.rows(menu, tucked().map(row));
  }, true);

  //: A tucked button pressed by its key or its row (Alt+L, t then y): out first, since its panel is placed by its box. On
  //: the window, ahead of the popovers' own listener on the document. With no bar on screen (a phone) it opens its sheet.
  window.addEventListener("click", (event) => {
    const button = event.target.closest?.('[data-tuck][aria-haspopup="dialog"]');
    if (!button || button.checkVisibility()) return;
    button.classList.add("status-reveal");
    if (!button.checkVisibility()) button.classList.remove("status-reveal");
  }, true);

  const sync = () => {
    opener.classList.toggle("hidden", !tucked().length);
    //: Out of room (`syncEdgeFade` sheds the tray and Other devices first): the ⋯ says it for them.
    opener.classList.toggle("status-due", Boolean(bar.querySelector("[data-tuck][hidden]:is([data-live], .has-count)")));
  };
  //: **Read once the frame has laid out** (L-general-6366): `tucked` asks `checkVisibility`, which in the observer's own
  //: turn restyled the whole page a press had just changed (82 ms of a Library card's open at 4x, 2,000 notes), and the
  //: frame then did it again.
  let due = false;
  const syncSoon = () => {
    if (!due) afterFrames(() => ((due = false), sync()));
    due = true;
  };
  //: The app's one watch (above), told of two more places: the bar's own states, and a question settled in the agent's window.
  bodyNodesAdded.watch.push((records) => {
    const held = document.activeElement;
    if (records.some((r) => r.attributeName === "data-pending-act")) ActivityKit.statusItem();
    const ours = records.filter((r) => bar.contains(r.target));
    for (const { target, attributeName } of ours) {
      if (!target.matches("[data-tuck]")) continue;
      const opened = attributeName === "aria-expanded";
      if (opened) target.classList.remove("status-reveal");
      //: Gone back behind the ⋯ with the focus on it, or on nothing because its panel closed: the ⋯ takes it.
      if ((held === target || (opened && held === document.body)) && !target.checkVisibility()) opener.focus({ preventScroll: true });
    }
    if (ours.some((r) => r.attributeName === "aria-expanded")) bar.classList.toggle("has-panel", Boolean(bar.querySelector('[aria-expanded="true"]')));
    if (ours.length) syncSoon();
  });
  bodyNodesAdded.observer.observe(bar, { subtree: true, attributeFilter: ["class", "hidden", "aria-expanded", "data-live"] });
  bodyNodesAdded.observer.observe($("command-palette-overlay"), { subtree: true, attributeFilter: ["data-pending-act"] });
  sync();
})();

//: The popup agent no longer closes with no model (row 1 above): every
//: starter and any act the reading knows runs without one, so its field and
//: starters stay open and only say, on hover, what is answered how.
function syncAgentPaletteAvailability() {
  const input = document.getElementById("command-palette-input");
  if (input) input.title = aiIsOff() ? "No model: acts and readings only" : "";
}

//: **How the last answer went, on the AI dot** (WORLD_CLASS_PLAN, Placed
//: 2026-09-09 item 99 (c)): the model, the time it took and how much of its
//: window the question filled, set by the chat when a turn ends.
let lastAnswerFacts = null;

// --- the status bar (§36D) ---------------------------------------------------
//
// Five items, and the roadmap's own test for what may be here: each one is
// either a state worth knowing at a glance or a command you use constantly.
// Anything else is a permanent strip of decoration, so anything added later
// should have to displace one of these rather than sit beside them.
//
// **Nothing here polls.** Every value arrives on a loop that already existed:
// the AI state and the background job on `refreshModelStatus`, the reminder
// counts wherever the tab badge is painted, the notebook size when the notes
// are loaded. That is deliberate and it is not a micro-optimisation, a
// reminder poll running on two timers is a bug this project has already had
// and had to find in a browser, and a bar with five values is five chances to
// repeat it.

//: What the reminder poll last saw. Two numbers rather than a list: the bar
//: needs counts, and holding the reminders themselves here would be a second
//: copy of state the Reminders tab already owns.
let reminderCounts = { open: 0, due: 0 };

//: L-ui-modernisation-640. The bar hides (`:root[data-status-hide]`, 10-responsive.css) on a short wide screen
//: (under 650px tall from 600px wide) and, whatever the size, when Settings asks for it (`status-autohide`).
const statusHideShort = window.matchMedia("(min-width: 600px) and (max-height: 649.98px)");
const statusHideWide = window.matchMedia("(min-width: 600px)");
//: A phone on its side keeps the phone's shell (phone-side-lazy.css).
const PHONE_SIDE = window.matchMedia("(min-width: 600px) and (max-height: 520px) and (pointer: coarse)");
function syncStatusHide() {
  const side = document.documentElement.toggleAttribute("data-phone-side", PHONE_SIDE.matches);
  if (side) lazyScript("/css/phone-side-lazy.css");
  const on = !side && (statusHideShort.matches || (statusHideWide.matches && prefs.get("status-autohide", "off") === "on"));
  if (on) lazyScript("/css/status-hide.css");
  document.documentElement.dataset.statusHide = on ? "on" : "off";
  //: A tap on the sliver has to open the bar: a finger sets no hover, so the bar itself takes the focus.
  if (on) $("status-bar").tabIndex = -1;
  else $("status-bar")?.removeAttribute("tabindex");
}
for (const query of [statusHideShort, statusHideWide, PHONE_SIDE]) query.addEventListener("change", syncStatusHide);
syncStatusHide();
