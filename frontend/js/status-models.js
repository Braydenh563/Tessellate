// status-models.js: model status and the offline gate, out of status.js (L-world-class-914 size cap).
// Classic script, loaded right after status.js, so top-level order is unchanged.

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
    featureModelRows = modelStatus.feature_models;
    featureModelNames = (modelStatus.installed_models || []).map((m) => m.name);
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
//: one way on, Set up a model. A disabled button explains nothing to someone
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
onSurface("chat", () => { syncModelGatedControls(); renderChatActiveModelBadge(); syncFeatureModelSelects(); wireFeatureModelSelects(); });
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
    "No model connected. Ask shows the matching records below.",
    { dismissible: true, detail: "Ask answers from your notes alone until one is connected." }
  );
  //: The Ask box is on the Notes tab: its switch is drawn right when Notes is shown (`revealTab` asks too).
  if (document.body.dataset.tab === "notes") ensureModule("askCompose");
  //: The agent with no model runs acts and readings (AGENT_SKILLS_REFORM
  //: "Deepened 2026-10-10" row 1, `ai/starter_acts.py`), so the line says
  //: what a model adds rather than that nothing runs.
  renderAiOfflineNotice(
    document.getElementById("command-palette-offline"),
    "No model connected. The agent runs acts and reads your notes.",
    { dismissible: true, detail: "Reminders, notes, tags, links and the day's changes work now. Open questions and drafting need a model." }
  );
  //: The Chat tab (INBOX 266 part 1, then 725): with no model a message is
  //: answered from the notes by the composer, so the box stays open and the
  //: line says what a model would add rather than that nothing answers.
  renderAiOfflineNotice(
    document.getElementById("chat-offline"),
    "No model connected. Chat answers from your notes. Plan and Agent need a model.",
    { dismissible: true, detail: "Chat quotes your notes until one is connected. A model adds AI answers, Plan and Agent mode." }
  );
  //: And the writing desk, which is the third surface that is nothing but
  //: Atlas: with no model it cannot draft at all, and before this the only
  //: thing that said so was a title on a button that could not be pressed.
  renderAiOfflineNotice(
    document.getElementById("draft-offline"),
    "No model connected. Carry on and Translate are off; the rest writes by rule."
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
new MutationObserver((records) => {
  if (modelStatus && records.some((r) => [...r.addedNodes].some((n) => n.querySelector?.("[data-needs-model]") || n.matches?.("[data-needs-model]")))) syncModelGatedControls();
}).observe(document.body, { childList: true, subtree: true });

//: **A banner can be closed for the session** (INBOX 732: "a way to
//: temporarily hide these no ai popups, they can appear again when the user
//: starts a new app session"). Kept in `sessionStorage`, which a new app
//: session starts empty, with a plain Set beside it for a profile that
//: refuses storage. Never `localStorage`: that would be for good.
const AI_OFFLINE_DISMISSED_KEY = "aiOfflineDismissed";
const aiOfflineDismissedNow = new Set();

//: The person's own switch (Settings, Models): the banners never show.
function aiOfflineNoticeHidden() {
  return prefs.get("hideOfflineNotice", null) === "on"; // prefs.get never throws
}

function aiOfflineDismissed(id) {
  try {
    return aiOfflineDismissedNow.has(id) || JSON.parse(sessionStorage.getItem(AI_OFFLINE_DISMISSED_KEY) || "[]").includes(id);
  } catch {
    return false;
  }
}

function dismissAiOffline(id) {
  aiOfflineDismissedNow.add(id);
  try {
    sessionStorage.setItem(AI_OFFLINE_DISMISSED_KEY, JSON.stringify([...aiOfflineDismissedNow]));
  } catch { /* memory alone still lasts until the window closes */ }
}

//: One row (DESIGN.md, "A notice"): an icon, one short sentence, the button
//: that fixes it, then the close when it has one. The container carries
//: `.notice`; what a surface says beyond the sentence goes in `detail`, which
//: becomes the button's title (INBOX 767: the long sentence was the ugly part).
//: Rebuilt
//: rather than toggled because the status poll calls this every tick and a
//: stale sentence is worse than none. `dismissible` adds the close (DESIGN.md,
//: "A notice that can be closed"): a dismissed one stays hidden for the session.
function renderAiOfflineNotice(container, what, { dismissible = false, detail = "" } = {}) {
  if (!container) return;
  const show = aiIsOff() && !aiOfflineNoticeHidden() && !(dismissible && aiOfflineDismissed(container.id));
  //: Left alone when nothing changed: the poll must not close the caret's open menu.
  if (show && container._k === what + detail) return;
  container._k = show ? what + detail : "";
  container.replaceChildren();
  container.classList.toggle("hidden", !show);
  if (!show) return;
  //: The icon is the container's first child, which is where `.notice > .ph`
  //: styles it; `setLabel` on the container builds exactly that.
  setLabel(container, "ph:plugs");
  const text = document.createElement("span");
  text.className = "ai-offline-text";
  text.textContent = what;
  const link = document.createElement("button");
  link.type = "button";
  link.className = "ghost small";
  link.textContent = AI_OFFLINE_HINT;
  link.title = `Open Settings at Models, where a local or remote model is connected.${detail ? ` ${detail}` : ""}`;
  link.addEventListener("click", () => openSettingsModal("models"));
  //: **Connect a model is a split button** (INBOX 904 B05): offline-split.js wraps
  //: it and adds the caret that hides these notices.
  lazyScript("/js/offline-split.js").then((ok) => ok && aiOfflineSplit(link));
  container.append(text, link);
  if (!dismissible) return;
  const close = document.createElement("button");
  close.type = "button";
  close.className = "ghost small icon-only";
  close.dataset.dismiss = "notice";
  setLabel(close, "ph:x");
  close.title = "Hide this until you reopen the app";
  close.setAttribute("aria-label", "Hide this notice until you reopen the app");
  close.addEventListener("click", () => {
    dismissAiOffline(container.id);
    container.replaceChildren();
    container.classList.add("hidden");
  });
  container.append(close);
}

//: The popup agent no longer closes with no model (row 1 above): every
//: starter and any act the reading knows runs without one, so its field and
//: starters stay open and only say, on hover, what is answered how.
function syncAgentPaletteAvailability() {
  const input = document.getElementById("command-palette-input");
  if (input) input.title = aiIsOff() ? "No model: acts and readings from your notes" : "";
}

//: **How the last answer went, on the AI dot** (WORLD_CLASS_PLAN, Placed
//: 2026-09-09 item 99 (c)): the model, the time it took and how much of its
//: window the question filled, set by the chat when a turn ends.
let lastAnswerFacts = null;

//: **A broken search engine is said where the person is, once** (owner,
//: An error without its closing full stops, so `${error}. Next` never reads ".." (X18).
function withoutEndStop(text) {
  return String(text || "").trim().replace(/[.\s]+$/, "");
}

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
