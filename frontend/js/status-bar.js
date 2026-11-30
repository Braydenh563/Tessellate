// status-bar.js: status bar, tasks and chat mode, out of status.js (L-world-class-914 size cap).
// Classic script, loaded right after status.js, so top-level order is unchanged.

//: The running background jobs, straight from GET /tasks. Not reassembled from
//: `modelStatus`, routes_tasks.py exists precisely because the frontend used
//: to build this list out of the two jobs that happened to be in the status
//: payload, and everything else (the embedding warm-up, the SearXNG install)
//: was invisible.
let backgroundTasks = [];

//: ⌘ on a Mac, Ctrl everywhere else. `userAgentData` where it exists because
//: `navigator.platform` is deprecated and lies inside some embedded shells;
//: the fallback is what the desktop window still answers.
const STATUS_META_KEY = SHORTCUT_MAC ? "⌘K" : "Ctrl K";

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
    icon: "ph:note-pencil",
    //: Drafts left out, as the Notes list and its sidebar count leave them
    //: out: three places saying three numbers was the owner's "do I have
    //: 29, 30, or 31 notes?".
    value: entriesEverLoaded ? noteCountExcludingDrafts() : "–",
    label: noteCountExcludingDrafts() === 1 && entriesEverLoaded ? "note" : "notes",
    title: "Your notebook: click to browse it",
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
      : `${open} open reminder${open === 1 ? "" : "s"}`,
    tone: due ? "due" : "",
  });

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
      title: [[task.detail, ...backgroundTasks.slice(1).map((t) => `${t.label}${t.detail ? `, ${t.detail}` : ""}`)].filter(Boolean).join("\n"), "Click to open Activity, where each run shows its lines and can stop."].filter(Boolean).join("\n\n"),
    });
  }

  // The palette already exists and is already on Ctrl/⌘-K; what it did not
  // have was anywhere on screen saying so. A shortcut nobody can see is a
  // shortcut only the person who wrote it uses.
  const command = $("status-command");
  command.replaceChildren();
  const key = document.createElement("span");
  key.className = "status-key";
  key.textContent = shortcutHint("palette") || STATUS_META_KEY;
  const word = document.createElement("span");
  word.textContent = "Commands";
  command.append(key, word);
  command.title = shortcutTitle("Search everything and jump anywhere", "palette");

  // Same reasoning one control along: the popup agent works from every tab
  // and had nothing on screen saying it exists. Reported as exactly that, 
  // it needed to be reachable from the tools popup, the palette, Settings
  // "and maybe even the bottom status bar".
  const agent = $("status-agent");
  if (agent) {
    agent.replaceChildren();
    const glyph = document.createElement("i");
    glyph.className = "ph ph-strategy";
    glyph.setAttribute("aria-hidden", "true");
    const word = document.createElement("span");
    //: UX-07: the name of the dialog it opens; "Ask" is Notes' and Chat's.
    word.textContent = "Agent";
    agent.append(glyph, word);
    //: Icon-only at every width (INBOX 618): the word is clipped by CSS, and
    //: names the button here so a screen reader and voice control keep it.
    agent.setAttribute("aria-label", "Agent");
    //: The chord comes from the table (`shortcutTitle`), not from a modifier
    //: guessed here: `STATUS_META_KEY` is the whole "Ctrl K"/"⌘K" hint, and
    //: appending to it once produced "Ctrl K+Shift+A", no shortcut at all.
    agent.title = shortcutTitle("Ask the agent anything, from any tab", "askAgent");
  }

  //: The Guide, built the same way one control along (INBOX 207): it left the
  //: header cluster with the agent's button, and the pair belongs together, one does
  //: things to your notes and the other explains the app. A compass rather
  //: than the header's '?', because a '?' beside a labelled word reads as
  //: help about the word.
  //: Find anything, one along again. A magnifying glass rather than a word
  //: alone, because the bar's other two are glyph-plus-word and a lone word
  //: here would read as a label for the Guide beside it.
  const find = $("status-find");
  if (find) {
    find.replaceChildren();
    const glyph = document.createElement("i");
    glyph.className = "ph ph-magnifying-glass";
    glyph.setAttribute("aria-hidden", "true");
    const word = document.createElement("span");
    word.textContent = "Find";
    find.append(glyph, word);
    //: Icon-only at every width (INBOX 618): the word is clipped by CSS, and
    //: names the button here so a screen reader and voice control keep it.
    find.setAttribute("aria-label", "Find");
    //: Built the same way the agent's hint two controls up is.
    find.title = shortcutTitle("Search everything you keep, and the app itself", "findAnything");
  }

  const guide = $("status-guide");
  if (guide) {
    guide.replaceChildren();
    const glyph = document.createElement("i");
    glyph.className = "ph ph-compass";
    glyph.setAttribute("aria-hidden", "true");
    const word = document.createElement("span");
    //: **The dock says the scope, the tooltip says who answers.** This read
    //: `GUIDE_NAME` ("Atlas") and sat next to "Ask", so the bar offered two
    //: buttons that both mean "talk to the AI" and neither said which one
    //: knows about your notes and which one knows about the app. A name is
    //: also the one label here that a setting can invalidate: the persona is
    //: renameable, so a button spelling it either goes stale or stops reading
    //: as help. The word is the scope; the name is on hover, where the panel
    //: it opens introduces Atlas anyway.
    word.textContent = "Guide";
    const guideName = typeof GUIDE_NAME === "string" ? GUIDE_NAME : "Atlas";
    guide.append(glyph, word);
    guide.setAttribute("aria-label", "Guide");
    guide.title = shortcutTitle(`Ask ${guideName} how this app works, from any tab`, "askAtlas");
  }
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
    ? "Browse the web here. With no model, answers come from your notes only."
    : on && !$("tools-toggle").checked
      ? "Atlas searches in Agent mode, not Ask."
      : button.dataset.enabledTitle;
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
      ? `Agent mode needs a model, or the Needle extra, to call tools. ${AI_OFFLINE_HINT}.`
      : engine
        ? "Agent, app tools only. With no model, Agent answers with the app's own tools: the time, sums, counts, notes on a topic and acts. Needle picks a tool for the rest. A model does more."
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
    button.setAttribute("aria-pressed", active ? "true" : "false");
  }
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
  "job-caption", "caption", "page-read", "pull", "extra",
  "job-warm", "maintenance", "job-maintenance", "redate", "job-redate", "backup",
]);

// --- optional extras and embedding models: Settings, Packages, is settings-packages.js (lazy, INBOX 595) ---
