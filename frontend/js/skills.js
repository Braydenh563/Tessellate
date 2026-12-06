// skills.js: skills, the composer's nudges, agent tools, sharing, saving a
// file, batch operations. Moved out of app.js on 2026-09-26 as one contiguous
// range (INBOX 426 cc, docs/roadmap/agent-remaining/appjs-split.md). A classic
// script sharing app.js's globals, loaded in app.js's old order; nothing in an
// earlier file calls into it while the page loads (scratchpad/appjs-map.js
// --check).

// --- skills (§21): named, repeatable jobs over the notebook ----------------------

// A skill used to be {name, prompt} and clicking one dropped its prompt into
// the chat box. It is now a job: what to do, the steps to do it in, the tools
// it may use, and the values it asks for first. The built-in ones used to be
// a list right here, which meant the server could not resolve a skill the
// user clicked; they are served from GET /skills now, alongside the user's own.
let skillsCache = [];
//: The user skills folder (B8): its path and the files there that did not load.
const skillsState = { folder: null, limits: { steps: 10, tools: 12, inputs: 5 }, dismissChat: null };

async function loadSkills() {
  const body = await apiJson("/skills").catch(() => null);
  if (!body) return skillsCache;
  skillsCache = body.skills || [];
  if (body.limits) skillsState.limits = body.limits;
  skillsState.folder = body.folder || null;
  return skillsCache;
}

function allSkills() {
  return skillsCache;
}

//: The skills saved in Settings, which are what `saveSkillList` writes back.
//: Not the folder's: those are the person's own files, and copying one into
//: the preferences would leave a second copy behind when the file is deleted.
function customSkills() {
  return skillsCache.filter((skill) => !skill.builtin && !skill.folder);
}

// Which custom skill (by name) the editor is currently editing, if any.
// Tracking it lets Edit rename a skill instead of leaving a duplicate.
let editingSkillName = null;

//: Stand-in: the skill form's fill, reset, tool pickers and verify row live in the lazy skill-editor.js.
//: `step` is start, stop, tools, verify or sync; the form is only drawn once Settings, Skills is open.
function skillEditor(step, arg) {
  return lazyScript("/js/skill-editor.js").then(() => skillEditor[step](arg));
}

// Run a skill. The server owns what a skill is, so this sends its name and
// the values it asked for, not a prompt assembled here. The mode a skill runs
// in is settled in `startSkill`, which both entry points go through.
function runSkill(skill) {
  //: The menu greys these rows, but the dashboard chip, the Library card and a
  //: nudge reach here too (L-chat-184), so the gate is on the run itself.
  if (aiIsOff() && !skill.composer) return toast(runSkill.why, "info");
  if ((skill.inputs || []).length) {
    //: The inputs dialog is in the chat turn's bundle (chat-turn.js): only a press reaches it.
    ensureModule("chatTurn").then(() => askSkillInputs(skill, (values) => startSkill(skill, values)));
    return;
  }
  startSkill(skill, {});
}
runSkill.why = "Unavailable while no model is connected: this skill writes in its own words. Connect one in Settings, Models.";

async function startSkill(skill, values) {
  // Both entry points land here, the Skill dropdown and a run the agent started
  // itself (§33): so the dashboard's recent-skill buttons cover both.
  noteSkillRun(skill.name);
  // **And so does the dashboard's Skill chip, which is why this is here.**
  // Reported: *"when I click on the suggested skills in the dashboard, it runs
  // the skill but doesn't navigate me to it."* Exactly right: the run started,
  // the answer streamed into a tab nobody was looking at, and the dashboard sat
  // there as though the button had done nothing. A skill *is* a message in the
  // conversation, so starting one has to take you to the conversation. From
  // the Skill dropdown, where you are already here, this is a no-op.
  switchTab("chat");
  //: **A skill runs in Agent mode, and says so** (INBOX 39, the owner's
  //: decision).
  //:
  //: The rule until now was the opposite: an *action* skill carried its own
  //: permission, so the backend turned tools on for that one call
  //: (`skill["acts"]` in routes_chat.py) and the toggle was deliberately left
  //: alone. As a contract that is tidy; read as a person it is not. The
  //: segment said "Ask" while the run was creating and tagging notes, a
  //: non-acting skill quietly got a different toolbox depending on a control
  //: nobody had touched, and the mode a run actually used was invisible until
  //: the meta line under the answer.
  //:
  //: So the mode moves, once, before the run starts, and stays moved: a
  //: setting that flips back on its own is a worse surprise than one that
  //: does not. Announced in a line, the way Plan mode already announces the
  //: same switch, because a mode that changed under you and said so beats
  //: "why can it suddenly do that?".
  //:
  //: Awaited, not fired off: `sendChatMessage` reads `#tools-toggle` to decide
  //: what this turn sends and what the saved turn records, so the checkbox has
  //: to be true before the message leaves.
  if (!$("tools-toggle").checked) {
    await setChatMode("agent");
    toast(voiceLine("done", "Switched to Agent for this skill"));
  }
  const given = Object.values(values).filter(Boolean).join(", ");
  sendChatMessage(`${skill.name}${given ? `, ${given}` : ""}`, {
    skill: skill.name,
    skillInputs: values,
    // A skill is its own instruction. Wrapping it in "plan this first" would
    // plan a thing that already has steps.
    skipPlanMode: true,
  });
}

// Skills as a dropdown rather than a row of chips. Ten built-ins plus up to
// thirty of your own is a wrapping wall of buttons that pushes the message box
// off the screen, and every one of them is a click you can make by accident
// while reaching for the text area. A select is one line, groups "yours" apart
// from the built-ins, and, the part that matters, leaves room to say what a
// skill DOES next to its name instead of hiding it in a hover.
// The skills group in the chat dock: everything about running a saved job,
// in one place.
//
// It was a lightning mark, a select, a Run button and a bare "＋" that opened
// Settings: with the "run skills step-by-step" preference stranded three
// controls away inside the gear popup, where nobody found it. Asked for
// directly: fold the "+" into the combobox as an option, put the step-by-step
// choice next to the skill it applies to as a two-option pill, and keep Run.
//
// The pill and the hidden checkbox is the same pattern the Ask/Agent pair
// already uses in this strip: the checkbox stays as the thing the rest of the
// app reads and stores (`sendChatMessage` reads `#skill-manual-toggle`), and
// the pill is what a person operates. Two named options rather than a tickbox,
// because a tickbox states one mode and leaves the other implied, "not
// step-by-step" had no name and no description.
const SKILL_MANAGE_VALUE = "__manage__";

//: The dropdown's two dismissal listeners on `document`, dropped with the
//: build they belong to: `loadChatSkills` runs at boot and again after every
//: skill saved in Settings, and each run left its pair behind, holding the
//: dropdown it was built for (listenerrounds.js: +35 listeners a rebuild).

async function loadChatSkills() {
  await loadSkills();
  const box = $("chat-skills");
  box.replaceChildren();

  const label = document.createElement("span");
  label.className = "muted chat-skill-mark";
  setLabel(label, "ph:lightning");
  label.title = "Skills: saved jobs you can run over your notes";

  const select = document.createElement("select");
  select.className = "small-select chat-skill-select";
  select.id = "chat-skill-select";
  select.setAttribute("aria-label", "Activate a skill");
  fillSkillSelect(select);

  // Chosen, then run: rather than running on change. A dropdown that fires an
  // action the instant it changes cannot be browsed, and these actions edit
  // the notebook. "Add or edit skills…" is the exception: it opens a settings
  // pane, which is safe and is the whole reason to pick it.
  const run = smallButton("ph:play Run", "Run the selected skill", () => {
    const chosen = allSkills().find((s) => s.name === select.value);
    if (chosen) runSkill(chosen);
  });
  run.disabled = true;
  select.addEventListener("change", () => {
    if (select.value === SKILL_MANAGE_VALUE) {
      select.value = "";
      run.disabled = true;
      openSettingsModal("skills");
      return;
    }
    run.disabled = !select.value;
    // What the skill does lives in the select's own tooltip rather than a line
    // of prose beside it, it was the widest thing in the dock and clipped at
    // 120 characters anyway.
    const chosen = allSkills().find((s) => s.name === select.value);
    select.title = chosen ? skillSummary(chosen) : "Run one of your saved skills";
  });

  // **One "Skills" dropdown, not four controls loose in the strip.** Asked for
  // directly, twice: the selector, the Auto|Manual pill and Run belong inside
  // a Skills menu, not spread across the dock competing with Ask/Agent/Web/
  // Plan for width. Running a skill is one job; it should occupy one control
  // until you are actually doing it.
  //
  // Built on the same trigger-plus-panel shape as the gear popup two groups
  // along (.chat-dock-more), because a second popup pattern in one strip is
  // how a toolbar starts looking assembled rather than designed.
  const trigger = document.createElement("button");
  trigger.type = "button";
  trigger.id = "chat-skills-btn";
  trigger.className = "ghost small";
  trigger.setAttribute("aria-haspopup", "dialog");
  trigger.setAttribute("aria-expanded", "false");
  trigger.setAttribute("aria-controls", "chat-skills-panel");
  trigger.title = "Skills: saved jobs you can run over your notes";
  setLabel(trigger, "ph:lightning Skills");
  //: B8: a skill file dropped into the skills folder is in the list the next
  //: time the menu opens, without a restart, so opening it asks again.
  trigger.addEventListener("click", () => {
    // Runs before the toggle below, so "true" here means it is closing.
    if (trigger.getAttribute("aria-expanded") === "true") return;
    //: Filled from the cache first, so the list and its "Greyed skills" note
    //: are right as the menu opens; the fetch then refills it (the owner,
    //: 2026-11-12: the note took a second to appear).
    fillSkillSelect(select);
    loadSkills().then(() => fillSkillSelect(select));
  });
  buildSkillsPanel(box, label, select, run, trigger);
}

//: The select's options from `allSkills()`, keeping what was chosen when it is
//: still there; run again each time the Skills menu opens (B8).
function fillSkillSelect(select) {
  const chosen = select.value;
  select.replaceChildren();
  const placeholder = document.createElement("option");
  placeholder.value = "";
  placeholder.textContent = "Activate a skill…";
  select.appendChild(placeholder);

  //: "Edits notes" is a group, not a suffix: a suffix wrapped long names onto two lines.
  const groups = {};
  let blocked = 0;
  for (const skill of allSkills()) (groups[`${skill.builtin ? "Built-in" : "Yours"}, ${skill.changes ? "edits notes" : "read only"}`] ||= []).push(skill);
  for (const [key, list] of Object.entries(groups).sort()) {
    const group = document.createElement("optgroup");
    group.label = key;
    for (const skill of list) {
      const option = document.createElement("option");
      option.value = option.textContent = skill.name;
      option.title = skillSummary(skill);
      //: Phase E, decision 2: measured below the bar on a small model, so
      //: shown with why rather than offered and hoped.
      //: O7 (B69): with no model, a skill the composer cannot read off the
      //: notes says so and waits; the ones it runs stay open.
      if (aiIsOff() && !skill.composer) {
        option.textContent += "  (needs a model)";
        option.title = runSkill.why;
        option.disabled = true;
        blocked += 1;
      } else if (skill.needs_larger_model) {
        option.textContent += "  (needs a larger model)";
        option.title = skill.needs_larger_model;
        option.disabled = true;
      }
      group.appendChild(option);
    }
    select.appendChild(group);
  }

  // Managing skills is one of the things you come to this control to do, so it
  // is in the list rather than beside it as an unlabelled "＋". Its own group,
  // at the bottom, so it never sits among the runnable options.
  const manageGroup = document.createElement("optgroup");
  manageGroup.label = "Manage";
  const manage = document.createElement("option");
  manage.value = SKILL_MANAGE_VALUE;
  manage.textContent = "Add or edit skills…";
  manageGroup.appendChild(manage);
  select.appendChild(manageGroup);

  if ([...select.options].some((option) => option.value === chosen)) select.value = chosen;
  //: Each open refills the list, so the note under it follows (INBOX 1780).
  select.closest(".chat-skills-panel")?.querySelector(".chat-skills-note")?.classList.toggle("hidden", !blocked);
}

//: The Skills menu around the select: built once per `loadChatSkills`.
function buildSkillsPanel(box, label, select, run, trigger) {
  const panel = document.createElement("div");
  panel.id = "chat-skills-panel";
  panel.className = "chat-skills-panel hidden";
  panel.setAttribute("role", "dialog");
  panel.setAttribute("aria-label", "Run a skill");

  //: Every listener this build puts on something that outlives it (document,
  //: the Settings checkbox the pace pill mirrors) goes with the build.
  skillsState.dismissChat?.abort();
  skillsState.dismissChat = new AbortController();
  const { signal } = skillsState.dismissChat;

  const pickRow = document.createElement("label");
  pickRow.className = "chat-skills-row";
  const pickLabel = document.createElement("span");
  pickLabel.className = "muted";
  pickLabel.textContent = "Skill";
  pickRow.append(pickLabel, select);

  const paceRow = document.createElement("div");
  paceRow.className = "chat-skills-row";
  const paceLabel = document.createElement("span");
  paceLabel.className = "muted";
  paceLabel.textContent = "Pace";
  paceRow.append(paceLabel, skillPacePill(signal));

  const runRow = document.createElement("div");
  runRow.className = "chat-skills-run";
  runRow.appendChild(run);

  const note = document.createElement("p");
  note.className = "muted small chat-skills-note hidden";
  note.textContent = "Greyed skills need a model.";

  panel.append(pickRow, note, paceRow, runRow);

  //: `refocus`: Escape or Run, with the focus inside, hands it back to the
  //: trigger; hidden with the focus in it, it fell to the page (WCAG 2.4.3).
  const close = (refocus) => {
    const had = refocus === true && panel.contains(document.activeElement);
    panel.classList.add("hidden");
    trigger.setAttribute("aria-expanded", "false");
    if (had) trigger.focus();
  };
  trigger.addEventListener("click", (event) => {
    event.stopPropagation();
    const open = trigger.getAttribute("aria-expanded") === "true";
    trigger.setAttribute("aria-expanded", !open);
    panel.classList.toggle("hidden", open);
    //: See `focusSelect`: a bare `select.focus()` here left the skills panel
    //: open with nothing focused, so the first Tab went to the top of the page.
    if (!open) focusSelect(select);
  });
  document.addEventListener("click", (event) => {
    if (!box.contains(event.target)) close();
  }, { signal });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") close(true);
  }, { signal });
  // Running one is the end of the interaction, so the menu gets out of the way.
  run.addEventListener("click", () => close(true));

  // The trigger says which skill is armed, so the dock still answers "what is
  // this about to do?" without being opened.
  select.addEventListener("change", () => {
    setLabel(
      trigger,
      select.value && select.value !== SKILL_MANAGE_VALUE
        ? `ph:lightning ${select.selectedOptions[0].textContent}`
        : "ph:lightning Skills"
    );
  });

  box.append(trigger, panel);
  box.classList.remove("hidden");
  void label; // the group's mark is the trigger's own icon now
}

// Auto | Manual, over the hidden #skill-manual-toggle checkbox that the rest of
// the app reads. Kept in sync both ways: Settings can still flip the checkbox,
// and the pill follows.
//: `signal`: the pill mirrors `#skill-manual-toggle`, a checkbox in Settings
//: that outlives every pill built on it, and the `change` listener it puts
//: there held each old pill, and through it the whole dropdown (listenerrounds.js).
function skillPacePill(signal) {
  const seg = document.createElement("div");
  seg.className = "seg seg-compact chat-skill-pace";
  seg.setAttribute("role", "group");
  seg.setAttribute("aria-label", "How a skill runs");

  const toggle = $("skill-manual-toggle");
  const options = [
    ["auto", "Auto", "Run every step straight through without stopping."],
    ["manual", "Manual", "Pause after each step so you can add something before it continues."],
  ];
  const buttons = [];
  for (const [value, text, title] of options) {
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.pace = value;
    button.textContent = text;
    button.title = title;
    button.addEventListener("click", () => {
      if (toggle) {
        toggle.checked = value === "manual";
        // `change`, so anything else listening to the stored preference, the
        // Settings row, a future autosave, hears it. Setting .checked in JS
        // does not fire one on its own, which is the classic way a pill and
        // the thing it controls drift apart.
        toggle.dispatchEvent(new Event("change", { bubbles: true }));
      }
      paint();
    });
    buttons.push(button);
    seg.appendChild(button);
  }

  function paint() {
    const manual = Boolean(toggle?.checked);
    for (const button of buttons) {
      const on = (button.dataset.pace === "manual") === manual;
      button.classList.toggle("active", on);
      button.setAttribute("aria-pressed", on);
    }
  }
  toggle?.addEventListener("change", paint, { signal });
  paint();
  return seg;
}

// --- the composer's two nudges (BACKLOG: agent-mode + skill auto-detect) -----
//
// Both capabilities were reachable only by people who already knew where the
// controls were. Typing "delete the notes I tagged scratch" in Ask mode gets a
// careful description of how one might do that, because Ask genuinely cannot
// act; and a skill someone wrote last month for exactly that job sits behind a
// dropdown behind a popup. Neither is a bug, they are both "a capability with
// no control is a capability most people never meet", the same observation
// that put the Plan button in the dock.
//
// The rules this follows, because a nudge that gets any of them wrong is worse
// than no nudge at all:
//
// - **It never acts.** It offers a button. Switching modes and running a skill
//   are both things that change what happens to your notes.
// - **Dismiss means dismissed.** Per draft, per kind, clearing the box or
//   sending resets it, so it does not become a thing you dismiss every time.
// - **It stays quiet when it has nothing to add**: already in Agent mode, or
//   the text is too short to be a request at all.
//
// Matching is a heuristic here rather than a model call for the same reason
// ai/intent.py's is: it runs on every keystroke (debounced), so it has to be
// instant, and a local model call per keystroke is neither.

//: Stand-ins: the nudge's matching and drawing live in the lazy chat-nudge.js, fetched on the first draft typed.
//: A reset before it ever loaded has nothing to clear.
function renderChatNudge() {
  return lazyScript("/js/chat-nudge.js").then(() => renderChatNudge.draw());
}

function resetChatNudge() {
  if (renderChatNudge.draw) renderChatNudge.reset();
}

function skillSummary(skill) {
  const lines = [skill.description || skill.prompt];
  if (skill.changes) lines.push("(This one changes your notes, deletes still ask first.)");
  if ((skill.steps || []).length) {
    lines.push("", ...skill.steps.map((step, i) => `${i + 1}. ${step}`));
  }
  if ((skill.tools || []).length) lines.push("", `Tools: ${skill.tools.join(", ")}`);
  if ((skill.inputs || []).length) {
    lines.push("", `Asks you for: ${skill.inputs.map((i) => i.name).join(", ")}`);
  }
  return lines.join("\n");
}

async function saveSkillList(skills) {
  prefsCache = await apiJson("/preferences", {
    method: "PUT",
    body: JSON.stringify({ skills }),
  });
  await loadSkills();
  renderSkillSettings();
  loadChatSkills();
}

// --- Wave M: share skills/personas as JSON ------------------------------------------

function downloadJson(filename, payload) {
  return saveFile(
    filename,
    new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" })
  );
}

// --- saving a generated file (§35E) ----------------------------------------------
//
// Every export here used to build a Blob and click a hidden `<a download>`.
// That works in a browser tab and does nothing whatsoever in the desktop
// window: pywebview has no download handler, so the click is swallowed and
// the user gets no file and no error. Reported as "I don't think any of the
// file save features in the whole application work on the python desktop app",
// which was exactly right and true of all of them at once.
//
// So there are two paths, chosen by asking the server which shell it is
// serving rather than by sniffing the user agent, pywebview's user agent is
// not reliably distinguishable, and a wrong guess here is a silent failure in
// the direction we are trying to fix.
let isDesktopShell = null; // null = not yet asked
//: One `/health` read for both questions below (kept on the function: one global fewer).
function healthFacts() {
  healthFacts.once ||= apiJson("/health", { silent: true }).catch(() => null);
  return healthFacts.once;
}

//: `/health` answers per device: a phone on the network is never the desktop
//: shell, so it downloads its exports to itself rather than writing them onto
//: the computer's disk (the owner, 2026-10-11: "I pressed open file location
//: for the support bundle on my phone and it opened up file explorer on my
//: computer").
async function desktopShell() {
  if (isDesktopShell === null) {
    const health = await healthFacts();
    isDesktopShell = !!(health && health.desktop);
  }
  return isDesktopShell;
}

//: The desktop's one-time console question (onboarding.js, lazy), asked only where it can be: in a browser the
//: stand-in fetched the bundle, and with it the faces (554 KB), at boot just to learn this was not the app.
async function askConsoleViewIntro() {
  if (prefsCache && !prefsCache.console_view_intro_seen && (await desktopShell())) maybeShowConsoleViewIntro();
}

//: The words the server refuses with (`api/this_computer.py` REFUSAL), shown
//: before the press rather than after it. tests/test_ui_recipes.py holds them equal.
const THIS_COMPUTER_ONLY = "Not available on this device. Do it on the computer Tessellate runs on.";

//: DESIGN.md, "A control that acts on the computer Tessellate runs on": on
//: another device, each `[data-this-computer]` block gets one note line and
//: dimmed controls, `="hide"` is hidden, and a press toasts the note instead
//: of asking the server for a 403. Help toggles inside still work.
async function markOtherDevice() {
  const health = await healthFacts();
  if (!health || health.this_computer !== false) return;
  document.documentElement.dataset.otherDevice = "1";
  for (const block of document.querySelectorAll("[data-this-computer]:not([data-this-computer='hide'])")) {
    const note = document.createElement("p");
    note.className = "muted small this-computer-note";
    note.textContent = THIS_COMPUTER_ONLY;
    if (block.tagName === "SECTION") block.prepend(note);
    else block.before(note);
  }
  document.addEventListener("click", refuseOnOtherDevice, true);
  document.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") refuseOnOtherDevice(event);
  }, true);
}

function onOtherDevice() {
  return document.documentElement.dataset.otherDevice === "1";
}

//: At load, not from `startApp`: `/health` is open before the unlock, and the
//: settings markup is already parsed (app.js is held to its gzip ratchet).
markOtherDevice().catch(() => {});

function refuseOnOtherDevice(event) {
  const target = event.target instanceof Element ? event.target : null;
  const control = target?.closest("button, input, select, textarea, label, a");
  if (!control?.closest("[data-this-computer]")) return;
  if (control.closest("[data-help-for], .help-body, summary")) return;
  event.preventDefault();
  event.stopImmediatePropagation();
  toast(THIS_COMPUTER_ONLY, "info");
}

function blobToBase64(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    // readAsDataURL gives "data:<type>;base64,<payload>", take the payload.
    reader.onload = () => resolve(String(reader.result).split(",", 2)[1] || "");
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });
}

//: A download from a locked route. `window.open(path)` is a navigation and
//: sends no `X-Auth-Token` (only `fetch` can), so on any notebook with a
//: password it opened a tab reading "Locked: unlock first" instead of the
//: file (tests/test_locked_downloads.py). The server's own
//: `Content-Disposition` names the file when it sends one, since it knows the
//: real extension; `fallbackName` covers a route that does not.
async function downloadFromApi(path, fallbackName, unlocked = false) {
  try {
    const response = await api(path);
    const disposition = response.headers.get("Content-Disposition") || "";
    const named = /filename="([^"]+)"/i.exec(disposition);
    await saveFile(named ? named[1] : fallbackName, await response.blob());
  } catch (error) {
    //: A locked private note answers 409 "Unlock first." (INBOX 1437): ask for
    //: the password through the usual prompt, then download once.
    if (!unlocked && error?.detail === "Unlock first." && (await ensureVaultOpen())) {
      return downloadFromApi(path, fallbackName, true);
    }
    if (!error?.isLockout && error?.detail !== "Unlock first.") toast(error.message || voiceLine("failed", "download that"), true);
  }
}

//: The browser's own download of a Blob: the one copy of the hidden-anchor
//: click (audit FE-16 found it written out in four files). `saveFile` is the
//: caller to use for an export, since it also covers the desktop window,
//: which swallows this click; this is for a file that is already in the
//: desktop's exports folder (the Settings list) or a browser-only path.
function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  // In the document, not detached: some engines ignore a click on an anchor
  // that was never in the DOM.
  a.style.display = "none";
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// Save a Blob under `filename`. Resolves once the file is somewhere the user
// can find it, and says where when that isn't the browser's own downloads.
async function saveFile(filename, blob) {
  if (await desktopShell()) {
    try {
      const saved = await apiJson("/files/save", {
        method: "POST",
        body: JSON.stringify({
          filename,
          content_base64: await blobToBase64(blob),
        }),
      });
      // Where it went matters more here than in a browser: there is no
      // downloads shelf to look at, so an unannounced file is a lost one.
      // An action button on the toast itself, not just a path in the text,
      // is what makes that true rather than aspirational, asked for
      // directly after "I have to dig in the app data files to find them".
      toastAction(`Saved to ${saved.path}`, "Open folder", () => {
        apiJson("/files/open-exports-folder", { method: "POST" }).catch((error) => {
          toast(error.message || voiceLine("failed", "open the exports folder"), true);
        });
      }, { record: false });
      renderExportsList();
      //: **A saved file is a notification, not only a toast.** Asked for
      //: (INBOX 159): "exported or downloaded files and images etc should
      //: appear in the notifications to be accessible". A toast is gone in
      //: seconds and the path in it was the only record of where the file
      //: went; the notification stays, and opening it opens the folder.
      recordNotification({
        kind: "export",
        title: `Saved ${saved.filename}`,
        detail: saved.path,
        key: `export:${saved.path}`,
        action: { exports: true },
      });
      return saved;
    } catch (error) {
      toast(voiceLine("failed", `save ${filename}`, error.message), true);
      return null;
    }
  }
  downloadBlob(blob, filename);
  //: UX-11: a download said nothing; Settings' list is the desktop's folder.
  toast(voiceLine("done", `Downloaded ${filename} to your browser's downloads`));
  //: The browser's own downloads shelf has the file; this is the record of
  //: it inside the app, so the notifications list says the same thing on a
  //: browser tab as it does on the desktop (INBOX 159).
  recordNotification({
    kind: "export",
    title: `Downloaded ${filename}`,
    detail: "In your browser's downloads folder",
    key: `download:${filename}:${Date.now()}`,
    action: { exports: true },
  });
  return { filename };
}

// --- Wave M: batch operations on notes ----------------------------------------------

let selectMode = false;
const selectedIds = new Set();

function updateBatchCount() {
  const n = selectedIds.size;
  $("batch-count").textContent = `${n} selected`;
  // The Timeline's table selects into the same set through the same actions
  // (TIMELINE_PLAN decision 6), so there are two bars showing one count.
  $("timeline-batch-count").textContent = `${n} selected`;
  //: The Select all toggles say what pressing them would do.
  const label = (rows) =>
    rows.length > 0 && rows.every((row) => selectedIds.has(row.id))
      ? "ph:x-square Select none"
      : "ph:checks Select all";
  const notesAll = $("batch-select-all");
  if (notesAll) setLabel(notesAll, label(libraryVisibleRows()));
  const timelineAll = $("timeline-batch-select-all");
  if (timelineAll) setLabel(timelineAll, label(timelineSelectableRows()));
}

// **One step, not three.** This used to be a `<select>` of categories beside
// a separate "Move" button: you picked a category, which did nothing, then
// pressed Move: and pressing Move without having picked produced an error
// toast ("Pick a category to move them to"). A menu whose items *are* the
// categories removes the second control and the failure state with it:
// choosing a category is the move. It also puts the list in the app's own
// menu styling instead of the operating system's select popup.
function fillBatchCategories(hostId = "batch-category-host") {
  const host = $(hostId);
  if (!host) return;
  //: Every category, not only those with a note on the loaded page: one
  //: made empty in Manage categories was missing from this menu (INBOX 432).
  const names = [...new Set([...categoryMeta.keys(), ...allEntries.map((e) => e.category)])].filter(Boolean).sort(compareCategoryNames);
  const items = names.map((name) =>
    makeMenuItem(`ph:folder ${name}`, `Move the selected notes to ${name}`, () =>
      batchMove(name)
    )
  );
  items.push(
    makeMenuItem("ph:plus New category…", "Move them to a category you name now", async () => {
      const category = await promptDialog("New category name", "", { confirmLabel: "Move" });
      if (category) await batchMove(category);
    })
  );
  host.replaceChildren(labelledMenu("ph:folder-open Move to category", items, "Move selected notes to a category"));
}

//: **One selection, two surfaces.** The Timeline's table ticks rows into this
//: same `selectedIds` set and runs the same `batchMove`/`batchTag`/
//: `batchDelete` (TIMELINE_PLAN decision 6: "the Notes selection bar drives
//: bulk actions"), so a note moved from the table takes exactly the path a
//: note moved from the Notes list takes, including the undo. Each surface has
//: its own bar because each lives in its own tab; both read one count and one
//: set, which is what stops the two from disagreeing.
function enterSelectMode() {
  selectMode = true;
  selectedIds.clear();
  fillBatchCategories();
  fillBatchMore();
  fillBatchCategories("timeline-batch-category-host");
  fillBatchMore("timeline-batch-more-host");
  updateBatchCount();
  show("batch-bar");
  setActiveChoice($("select-btn"), true);
  syncTimelineSelectUi();
  // The table's tick column only exists while the mode is on, so entering or
  // leaving the mode is a repaint of it. Measured the other way: after a bulk
  // action the table kept a column of boxes for a mode that had ended.
  paintTimeline();
  renderEntries();
}

function exitSelectMode() {
  selectMode = false;
  //: The batch bar was where the keyboard was; the Select control (or, when it is folded away, the first row) takes it (audit 1031 N11).
  restoreFocusTo(() => ($("select-btn").offsetParent ? $("select-btn") : document.querySelector("#entry-list > li")));
  selectedIds.clear();
  hide("batch-bar");
  setActiveChoice($("select-btn"), false);
  syncTimelineSelectUi();
  paintTimeline();
  renderEntries();
}

function batchSelection() {
  const ids = [...selectedIds];
  if (!ids.length) toast("Tick some notes first.", "info");
  return ids;
}

async function batchMove(category) {
  const ids = batchSelection();
  if (!ids.length) return;
  if (!category) return;
  //: One call, with an undo that puts each note back where it was (INBOX
  //: 431 (e), `moveNotesToCategory`), where it was a PUT per note and none.
  exitSelectMode();
  await moveNotesToCategory(ids, category);
}

//: Tags for the selected notes (INBOX 447 (4)): add some, remove some, one
//: action with one Undo, in tag-manager.js (lazy). It was a prompt that
//: added one comma list a note at a time, and a second prompt to remove one
//: tag, each a PUT per note.
function batchTag() {
  const ids = batchSelection();
  if (ids.length) openBulkTags(ids);
}

//: **The rest of what one note's menu does, for many** (INBOX 432: the
//: selection bar could move, tag and delete, and nothing else). One PUT or
//: POST per note, one toast, one undo, the shape `batchTag` has.
async function batchEach(labelFor, ids, forward, backward) {
  //: A note that refuses partway is left out, not the end of the act
  //: (review 5907752577): the notes already changed keep their Undo, and
  //: the toast says how many did not change. `labelFor` names the ids done.
  const done = [];
  for (const id of ids) {
    try {
      await forward(id);
      done.push(id);
    } catch (err) {
      console.warn("batch: a note refused", id, err);
    }
  }
  exitSelectMode();
  await loadEntries();
  const missed = ids.length - done.length;
  if (!done.length) return toast(`No note changed: ${nounCount(missed, "note")} refused.`, "info");
  const label = labelFor(done);
  const each = async (step) => {
    for (const id of done) await step(id).catch((err) => console.warn("batch: a note refused", id, err));
    await loadEntries();
  };
  const undo = () => each(backward);
  const redo = () => each(forward);
  const action = pushUndo(label, undo, redo);
  toastAction(`${label}.${missed ? ` ${nounCount(missed, "note")} could not be changed.` : ""}`, "Undo", async () => {
    settleUndoFromToast(action);
    await undo();
  });
}

function batchNoun(ids) {
  return nounCount(ids.length, "note");
}

//: Stand-in: the selection bar's More menu and the actions it holds live in the lazy batch-more.js.
function fillBatchMore(hostId = "batch-more-host") {
  const host = $(hostId);
  if (!host || host.childElementCount) return;
  lazyScript("/js/batch-more.js").then(() => fillBatchMore.run(host));
}

async function batchDelete() {
  const ids = batchSelection();
  if (!ids.length) return;
  // No confirm dialog: this is a soft delete (DELETE /entries/{id} moves a
  // note to the bin, not gone) and the toastAction below already offers a
  // one-click Undo: the single-note "Move to bin" action right above this
  // function established the same pattern (Wave J). Gating an already-
  // reversible action behind an interrupting confirm *and* an undo toast is
  // redundant friction, not extra safety (Tier 3 §30e).
  for (const id of ids) await api(`/entries/${id}`, { method: "DELETE" });
  exitSelectMode();
  await loadEntries();
  const restoreAll = async () => {
    for (const id of ids) await api(`/entries/${id}/restore`, { method: "POST" });
    await loadEntries();
  };
  const binAll = async () => {
    for (const id of ids) await api(`/entries/${id}`, { method: "DELETE" });
    await loadEntries();
  };
  const action = pushUndo(`Moved ${nounCount(ids.length, "note")} to the bin`, restoreAll, binAll);
  toastAction(`Moved ${ids.length} to the bin.`, "Undo", async () => {
    settleUndoFromToast(action);
    await restoreAll();
    toast("Notes restored.");
  });
}
