// skills.js: skills, the composer's nudges, agent tools, sharing, saving a
// file, batch operations. A classic
// script sharing app.js's globals. Lazy since L-general-153 (bundle `skills`,
// lazy-entries.js): what boot reads synchronously is in skills-boot.js.

// --- skills (§21): named, repeatable jobs over the notebook ----------------------

async function loadSkills() {
  const body = await apiJson("/skills").catch(() => null);
  loadSkills.failed = !body;
  if (!body) return skillsCache;
  skillsCache = body.skills || [];
  if (body.limits) skillsState.limits = body.limits;
  skillsState.folder = body.folder || null;
  return skillsCache;
}
//: A read that failed is said, in the list it was for, never shown as "none yet".
loadSkills.saidFailed = (list, tag, again) => {
  if (!loadSkills.failed || skillsCache.length) return false;
  const failed = document.createElement(tag);
  failed.className = "empty-state";
  list.replaceChildren(failed);
  surfaceFailed(failed, "your skills", again);
  return true;
};


//: Stand-in for the lazy skill-editor.js: `step` is edit (a skill, in its own row), add (the Add form's button) or blank (that form, emptied).
//: Settings, Skills is open by then.
function skillEditor(step, arg) {
  return lazyScript("/js/skill-editor.js").then(() => skillEditor[step](arg));
}

function noteSkillRun(name) {
  // **Refuse a nameless run rather than storing it.** This guard exists
  // because the absence of it cost the whole dashboard, and the failure is
  // worth recording in full because nothing about it is visible at this line.
  //
  // §88.0 fixed a call site that read `startSkill(skill.name)` where an object
  // was expected. While that bug was live, `skill` was a *string*, so
  // `skill.name` was `undefined`, and this function was called with it. That
  // alone would have been harmless, but `JSON.stringify` converts `undefined`
  // inside an array to **`null`**, so what landed in localStorage was a real
  // `null` element, not a missing one. Fixing the call site stopped new poison
  // and did nothing about the `null` already written, which persists across
  // every reload, forever, in any profile that ran a skill during that window.
  //
  // The damage then surfaced nowhere near here: `recentSkillLinks` (dashboard.js)
  // reads that array on every dashboard render, and `withoutLeadingEmoji`
  // calls `.replace()` on the `null`. That throw propagated out of
  // the quick links -> `renderDashboard` -> `refreshActiveTab`, i.e. it
  // escaped *before* `grid.replaceChildren()` and the widget loop had run, so
  // the reported symptoms were "the dashboard widgets are completely broken"
  // and a toast reading "Couldn't load this tab: Cannot read properties of
  // null (reading 'replace')", two reports, one cause, neither of them
  // pointing at the skills feature that actually caused it.
  //
  // The shape CLAUDE.md names: a value that is invalid where it is *used*,
  // not where it is *set*, does its damage nowhere near the code at fault.
  if (typeof name !== "string" || !name) return;
  let recent = [];
  try {
    recent = prefs.json(RECENT_SKILLS_KEY, []);
  } catch {
    recent = [];
  }
  recent = [name, ...recent.filter((n) => n !== name)].slice(0, 8);
  prefs.set(RECENT_SKILLS_KEY, JSON.stringify(recent));
  // The time goes in beside it, pruned to the names still on the list so the
  // map cannot grow forever in a profile that tries a lot of skills.
  const times = skillRunTimes();
  times[name] = new Date().toISOString();
  for (const key of Object.keys(times)) {
    if (!recent.includes(key)) delete times[key];
  }
  prefs.set(SKILL_RUN_TIMES_KEY, JSON.stringify(times));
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
runSkill.why = SKILL_NEEDS_MODEL;

//: Here since L-ui-modernisation-8501 (only a skill's start calls it); the keys it writes are the dashboard's.
function noteSkillRun(name) {
  // **Refuse a nameless run rather than storing it.** This guard exists
  // because the absence of it cost the whole dashboard, and the failure is
  // worth recording in full because nothing about it is visible at this line.
  //
  // §88.0 fixed a call site that read `startSkill(skill.name)` where an object
  // was expected. While that bug was live, `skill` was a *string*, so
  // `skill.name` was `undefined`, and this function was called with it. That
  // alone would have been harmless, but `JSON.stringify` converts `undefined`
  // inside an array to **`null`**, so what landed in localStorage was a real
  // `null` element, not a missing one. Fixing the call site stopped new poison
  // and did nothing about the `null` already written, which persists across
  // every reload, forever, in any profile that ran a skill during that window.
  //
  // The damage then surfaced nowhere near here: `recentSkillLinks` below
  // reads that array on every dashboard render, and `withoutLeadingEmoji`
  // calls `.replace()` on the `null`. That throw propagated out of
  // the quick links -> `renderDashboard` -> `refreshActiveTab`, i.e. it
  // escaped *before* `grid.replaceChildren()` and the widget loop had run, so
  // the reported symptoms were "the dashboard widgets are completely broken"
  // and a toast reading "Couldn't load this tab: Cannot read properties of
  // null (reading 'replace')", two reports, one cause, neither of them
  // pointing at the skills feature that actually caused it.
  //
  // The shape CLAUDE.md names: a value that is invalid where it is *used*,
  // not where it is *set*, does its damage nowhere near the code at fault.
  if (typeof name !== "string" || !name) return;
  let recent = [];
  try {
    recent = prefs.json(RECENT_SKILLS_KEY, []);
  } catch {
    recent = [];
  }
  recent = [name, ...recent.filter((n) => n !== name)].slice(0, 8);
  prefs.set(RECENT_SKILLS_KEY, JSON.stringify(recent));
  // The time goes in beside it, pruned to the names still on the list so the
  // map cannot grow forever in a profile that tries a lot of skills.
  const times = skillRunTimes();
  times[name] = new Date().toISOString();
  for (const key of Object.keys(times)) {
    if (!recent.includes(key)) delete times[key];
  }
  prefs.set(SKILL_RUN_TIMES_KEY, JSON.stringify(times));
}

async function startSkill(skill, values) {
  // Both entry points land here, the Skill dropdown and a run the agent started
  // itself (§33): so the dashboard's recent-skill buttons cover both.
  noteSkillRun(skill.name);
  // **So does the dashboard's Skill chip.** Reported: *"when I click on the suggested skills in the dashboard, it runs
  // the skill but doesn't navigate me to it."* A skill is a message in the conversation, so starting one goes there;
  // from the Skill dropdown, already here, this is a no-op.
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

//: The dropdown's two dismissal listeners on `document`, dropped with the
//: build they belong to: `loadChatSkills` runs at boot and again after every
//: skill saved in Settings, and each run left its pair behind, holding the
//: dropdown it was built for (listenerrounds.js: +35 listeners a rebuild).

async function loadChatSkills() {
  await loadSkills();
  const box = $("chat-skills");
  box.replaceChildren();

  const list = document.createElement("div");
  list.id = "chat-skill-list";
  list.className = "chat-skill-list";
  list.setAttribute("role", "group");
  list.setAttribute("aria-label", "Skills");
  fillSkillList(list);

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
  trigger.title = "Skills: saved jobs";
  trigger.setAttribute("aria-description", "Skills: saved jobs you can run over your notes");
  setLabel(trigger, "ph:lightning Skills");
  //: B8: a skill file dropped into the skills folder is in the list the next
  //: time the menu opens, without a restart, so opening it asks again.
  trigger.addEventListener("click", () => {
    // Runs before the toggle below, so "true" here means it is closing.
    if (trigger.getAttribute("aria-expanded") === "true") return;
    //: Filled from the cache first, so the list and its "Greyed skills" note
    //: are right as the menu opens; the fetch then refills it (the owner,
    //: 2026-11-12: the note took a second to appear).
    fillSkillList(list);
    loadSkills().then(() => fillSkillList(list));
  });
  buildSkillsPanel(box, list, trigger);
}

//: A row for each of `allSkills()`, its name over what it does; a press runs it. Yours come first, and "edits notes" is
//: a heading, not a suffix: a suffix wrapped long names onto two lines. Run again each time the Skills menu opens (B8).
function fillSkillList(list) {
  const groups = {};
  for (const skill of allSkills()) (groups[`${skill.builtin ? "Built-in" : "Yours"}, ${skill.changes ? "edits notes" : "read only"}`] ||= []).push(skill);
  let blocked = 0;
  const parts = Object.entries(groups).sort().sort((a, b) => b[0].startsWith("Yours") - a[0].startsWith("Yours")).map(([key, skills]) => {
    const group = document.createElement("div");
    group.className = "chat-skill-group";
    const head = document.createElement("p");
    head.className = "eyebrow";
    head.textContent = key;
    group.append(head, ...skills.map((skill) => {
      const row = document.createElement("button");
      row.type = "button";
      row.className = "chat-skill";
      row.dataset.skill = skill.name;
      const name = document.createElement("span");
      name.textContent = skill.name;
      const does = document.createElement("span");
      does.className = "muted";
      does.textContent = skill.description || skill.prompt || "";
      row.title = skillSummary(skill);
      //: Phase E, decision 2: measured below the bar on a small model, so shown with why rather than offered and hoped.
      //: O7 (B69): with no model, a skill the composer cannot read off the notes says so; the ones it runs stay open.
      const why = aiIsOff() && !skill.composer ? runSkill.why : skill.needs_larger_model;
      if (why) {
        does.textContent = aiIsOff() ? "Needs a model" : "Needs a larger model";
        row.title = why;
        row.setAttribute("aria-disabled", "true");
        blocked += 1;
      }
      row.append(name, does);
      row.addEventListener("click", () => (why ? toast(why, "info") : list.dispatchEvent(new CustomEvent("skillrun", { detail: skill }))));
      return row;
    }));
    return group;
  });
  list.replaceChildren(...parts);
  list._listFilter?.refresh();
  //: Each open refills the list, so the note under it follows (INBOX 1780).
  list.closest(".chat-skills-panel")?.querySelector(".chat-skills-note")?.classList.toggle("hidden", !(blocked && aiIsOff()));
}

//: The Skills menu around the list: built once per `loadChatSkills`.
function buildSkillsPanel(box, list, trigger) {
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

  const paceRow = document.createElement("div");
  paceRow.className = "chat-skills-row";
  const paceLabel = document.createElement("span");
  paceLabel.className = "muted";
  paceLabel.textContent = "Pace";
  paceRow.append(paceLabel, skillPacePill(signal));

  const manage = smallButton("ph:pencil-simple Add or edit skills", "Open Settings, Skills", () => {
    close();
    openSettingsModal("skills");
  });
  manage.className = "ghost small quiet";
  paceRow.append(manage);

  const note = document.createElement("p");
  note.className = "muted small chat-skills-note hidden";
  note.textContent = "Greyed skills need a model.";

  panel.append(list, note, paceRow);
  const filter = listFilter(list, { label: "Find a skill", rows: ".chat-skill" });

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
    if (open) return;
    //: A finger's keyboard would cover the list, so there the first row takes the focus.
    const field = !filter.field.classList.contains("hidden") && !matchMedia("(pointer: coarse)").matches;
    (field ? filter.input : list.querySelector(".chat-skill"))?.focus();
  });
  document.addEventListener("click", (event) => {
    if (!box.contains(event.target)) close();
  }, { signal });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") close(true);
  }, { signal });
  //: Up and Down walk the rows, Up from the first is the field again; Enter in the field runs the first row left.
  panel.addEventListener("keydown", (event) => {
    if (event.target !== filter.input && !event.target.matches(".chat-skill")) return;
    const rows = [...list.querySelectorAll(".chat-skill:not([hidden])")];
    const at = rows.indexOf(event.target);
    if (event.key === "Enter" && at < 0) rows[0]?.click();
    else if (event.key === "ArrowDown") rows[Math.min(at + 1, rows.length - 1)]?.focus();
    else if (event.key === "ArrowUp") (at > 0 ? rows[at - 1] : filter.input).focus();
    else return;
    event.preventDefault();
  });
  // Running one is the end of the interaction, so the menu gets out of the way.
  list.addEventListener("skillrun", (event) => {
    close(true);
    runSkill(event.detail);
  });

  box.append(trigger, panel);
  box.classList.remove("hidden");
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
  //: What a press does, not how: the steps and tools (a dozen lines) are in Settings, Skills, where they are edited.
  const lines = [skill.description || skill.name];
  if (skill.changes) lines.push("Changes your notes; a delete still asks first.");
  if ((skill.inputs || []).length) lines.push(`Asks you for: ${skill.inputs.map((i) => i.name).join(", ")}.`);
  return lines.join("\n");
}

async function saveSkillList(skills) {
  //: The built-ins are always in the list, so an empty one was never read: saving over it would drop the person's own.
  if (!skillsCache.length && !(await loadSkills()).length) throw new Error(voiceLine("failed", "read your skills, so nothing was changed"));
  prefsCache = await apiJson("/preferences", {
    method: "PUT",
    body: JSON.stringify({ skills }),
  });
  await saveSkillList.shown();
}
//: Every list of skills, drawn from what is saved now: after a save, and after its Undo (settings-data.js), which left the
//: Library's cards and `skillsCache` as they were, for the next save to write back.
saveSkillList.shown = async () => {
  await loadSkills();
  loadChatSkills();
  await renderSkillSettings();
  if ($("skills-dashboard-list")?.checkVisibility?.()) window.renderSkillsDashboard?.();
};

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
    await saveFile(dispositionName(disposition) || fallbackName, await response.blob());
  } catch (error) {
    //: A locked private note answers 409 "Unlock first." (INBOX 1437): ask for
    //: the password through the usual prompt, then download once.
    if (!unlocked && error?.detail === "Unlock first." && (await ensureVaultOpen())) {
      return downloadFromApi(path, fallbackName, true);
    }
    if (!error?.isLockout && error?.detail !== "Unlock first.") toast(error.message || voiceLine("failed", "download that"), true);
  }
}

//: A backup made before a note was sealed still has its text readable: say how many are kept and offer
//: a fresh one in their place (`backupNow(names)`; the server takes it before it deletes). `since`: the note's
//: `created_at`, so copies made before the note existed are left out. `names`: only those copies (private-check.js).
async function offerFreshBackup(since = "", names = null) {
  try {
    const at = (stamp) => Date.parse(/Z|[+-]\d\d:\d\d$/.test(stamp) ? stamp : `${stamp}Z`);
    const held = (await apiJson("/backups?elsewhere=true", { silent: true })).filter((copy) => (names ? names.includes(copy.name) : !since || at(copy.created_at) >= at(since)));
    if (!held.length) return;
    const ask = `Replace older backups?\n\nKept backups made before this, with the text still readable in them: ${held.length}. A fresh backup is made first, then those are deleted, with the only copy of any note deleted since.`;
    if (!(await confirmDialog(ask, { confirmLabel: "Replace backups" }))) return;
    const done = await backupNow(held.map((copy) => copy.name));
    if (done.kept_elsewhere) toast(done.kept_elsewhere, "info");
    else toast("Older backups replaced by a fresh one.");
  } catch (error) {
    toast(error.message, true);
  }
}

//: **A private note goes out readable**, so the person says first how many and may leave them out (audit
//: 2026-12-22). Resolves null for cancel, else whether to leave them out. `ids` narrows it to those notes.
async function askPrivateExport(ids = [], kind = "markdown", space = "") {
  const { count } = await apiJson(`/export/private?${new URLSearchParams({ kind, ...(space && { space }), ...(ids.length && { ids: ids.join(",") }) })}`);
  if (!count) return { leave: false };
  const answer = await confirmDialog(`Export private notes?\n\n${nounCount(count, "private note")} will be written as readable text.`, {
    confirmLabel: "Export",
    danger: false,
    checkbox: { label: "Leave private notes out" },
  });
  if (!answer?.ok) return null;
  //: Locked, the file would hold the placeholder instead of the text.
  if (!answer.checked && !(await ensureVaultOpen())) return null;
  return { leave: Boolean(answer.checked) };
}

//: Downloads need the auth header, so not a plain `<a href>`.
async function downloadExport(kind, ids = []) {
  const asked = await askPrivateExport(ids, kind);
  if (!asked) return;
  const query = new URLSearchParams(ids.length ? { ids: ids.join(",") } : {});
  if (asked.leave) query.set("leave_private", "true");
  const name = kind === "folder" ? "tessellate-notebook.zip" : `tessellate-export.${kind === "markdown" ? "zip" : kind}`;
  await downloadFromApi(`/export/${kind}?${query}`, name);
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

//: A note or a chat answer as a Word file (L-documents-183): the Documents writer and its library load on the first ask,
//: never on boot. A property of `downloadBlob` (one name in the shared scope); callers `ensureModule("skills")` first.
downloadBlob.asWord = async (title, markdown) => {
  if (!(await ensureModule("library")) || !(await lazyScript("/js/documents-word.js"))) return toast("The Word writer could not be loaded.", true, { action: ["Try again", () => downloadBlob.asWord(title, markdown)] });
  return docWordExport.save(title, markdown);
};

//: One note or several as one text, each under its title when the text does not already say it, a rule between them.
downloadBlob.notes = async (ids) => {
  const notes = await Promise.all(ids.map(fullEntry));
  const parts = notes.map((note) => (note.title && !(note.content || "").includes(note.title) ? `# ${note.title}\n\n` : "") + (note.content || ""));
  const title = notes.length === 1 ? notes[0].title || noteNamePlain(notes[0].content, 80) : nounCount(notes.length, "note");
  return [title, parts.join("\n\n---\n\n")];
};
//: **Print or save notes or a chat answer as PDF** (L-general-4601, L-documents-4200): the document print sheet.
//: Callers `ensureModule("skills")` first.
downloadBlob.printText = async (title, markdown) => {
  if (!(await ensureModule("library")) || !(await lazyScript("/js/documents-export.js"))) return toast("The print dialog could not be loaded.", true, { action: ["Try again", () => downloadBlob.printText(title, markdown)] });
  return docExportHtmlRun.markdown(title, markdown);
};
downloadBlob.print = async (ids) => downloadBlob.printText(...(await downloadBlob.notes(ids)));

//: One category, tag or search taken out, as files or on paper (L-general-4635).
downloadBlob.rows = (how, rows) => {
  const ids = rows.map((note) => note.id);
  if (!ids.length) return toast("There are no notes there.", "info");
  return how === "print" ? downloadBlob.print(ids) : downloadExport("markdown", ids);
};

//: A file written to the exports folder, said out loud (the print dialog's PDF too): there is no downloads shelf on the desktop, so
//: the toast opens the folder ("I have to dig in the app data files to find them"), and a notification keeps the path when the
//: toast has gone (INBOX 159). A property of `saveFile`: one name in the shared scope.
saveFile.tell = (saved) => {
  toastAction(`Saved to ${saved.path}`, "Open folder", async () => {
    if (await ensureModule("notifications")) openNotifications.exportsFolder();
  }, { record: false });
  renderExportsList();
  recordNotification({
    kind: "export",
    title: `Saved ${saved.filename}`,
    detail: saved.path,
    key: `export:${saved.path}`,
    action: { exports: true },
  });
};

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
      saveFile.tell(saved);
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
  //: The Timeline's rows exist once its tab has brought timeline.js (L-general-153); before that its bar is not shown.
  if (timelineAll && ensureModule.ready.has("timeline")) setLabel(timelineAll, label(timelineSelectableRows()));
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
  const items = names.map((name) => ({
    ...makeMenuItem(name, `Move the selected notes to ${name}`, () => batchMove(name)),
    lead: () => categoryMark(name),
  }));
  items.push(
    makeMenuItem("ph:plus New category…", "Move them to a category you name now", async () => {
      const category = await openCategoryLook();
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
  $("browse").classList.add("selecting");
  setActiveChoice($("select-btn"), true);
  // The table's tick column only exists while the mode is on, so entering or
  // leaving the mode is a repaint of it. Measured the other way: after a bulk
  // action the table kept a column of boxes for a mode that had ended.
  repaintTimelineSelect();
  renderEntries();
}

function exitSelectMode() {
  selectMode = false;
  //: The batch bar was where the keyboard was; the Select control (or, when it is folded away, the first row) takes it (audit 1031 N11), and on the Timeline its Options.
  restoreFocusTo(() => ($("select-btn").offsetParent ? $("select-btn") : [...document.querySelectorAll("#timeline-options-menu > summary, #entry-list > li")].find((el) => el.offsetParent)));
  selectedIds.clear();
  hide("batch-bar");
  $("browse").classList.remove("selecting");
  setActiveChoice($("select-btn"), false);
  repaintTimelineSelect();
  renderEntries();
}

//: Before the Timeline's first visit there is no table to repaint, so a Notes select does not fetch it (L-general-153).
function repaintTimelineSelect() {
  if (!ensureModule.ready.has("timeline")) return;
  syncTimelineSelectUi();
  paintTimeline();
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
  await refreshEntries(ids);
  const missed = ids.length - done.length;
  if (!done.length) return toast(`No note changed: ${nounCount(missed, "note")} refused.`, "info");
  const label = labelFor(done);
  const each = async (step) => {
    for (const id of done) await step(id).catch((err) => console.warn("batch: a note refused", id, err));
    await refreshEntries(ids);
  };
  const undo = () => each(backward);
  const redo = () => each(forward);
  const action = pushUndo(label, undo, redo);
  toastAction(`${label}.${missed ? ` ${nounCount(missed, "note")} could not be changed.` : ""}`, "Undo", async () => {
    settleUndoFromToast(action);
    await undo();
  });
}

//: **Join notes into one**, the first ticked keeping its place, with one Undo (the others go to the bin). The
//: selection bar and Tidy's duplicates both call it, so the two cannot drift.
batchEach.merge = async (ids, useAi = false) => {
  const keeper = await fullEntry(ids[0]).catch(() => null);
  const result = await apiJson("/duplicates/merge", { method: "POST", body: JSON.stringify({ ids, use_ai: useAi }) });
  const binned = result.binned_ids || [];
  const swap = (back) => async () => {
    if (keeper) await api(`/entries/${result.id}`, { method: "PUT", body: JSON.stringify(back ? { content: keeper.content, tags: keeper.tags } : { content: result.content }) });
    for (const id of binned) await api(back ? `/entries/${id}/restore` : `/entries/${id}`, { method: back ? "POST" : "DELETE" });
    await refreshEntries([result.id, ...binned]);
  };
  const action = pushUndo(`Merged ${nounCount(result.merged_count, "note")}`, swap(true), swap(false));
  toastAction(`Merged ${nounCount(result.merged_count, "note")}${result.used_ai ? " with Atlas" : ""}.`, "Undo", async () => {
    settleUndoFromToast(action);
    await swap(true)();
  });
  await refreshEntries([result.id, ...binned]);
};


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
  await refreshEntries(ids);
  //: The row that had focus when select mode ended may be one of the deleted: the first left takes it.
  restoreFocusTo(() => document.querySelector("#entry-list > li[data-id]") || $("note-search"));
  const restoreAll = async () => {
    for (const id of ids) await api(`/entries/${id}/restore`, { method: "POST" });
    await refreshEntries(ids);
  };
  const binAll = async () => {
    for (const id of ids) await api(`/entries/${id}`, { method: "DELETE" });
    await refreshEntries(ids);
  };
  const action = pushUndo(`Moved ${nounCount(ids.length, "note")} to the bin`, restoreAll, binAll);
  toastAction(`Moved ${ids.length} to the bin.`, "Undo", async () => {
    settleUndoFromToast(action);
    await restoreAll();
    toast("Notes restored.");
  }, { also: GO_TO_BIN });
}
