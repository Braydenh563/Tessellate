// skills-boot.js: what boot and the eager files read synchronously from skills.js (L-general-153):
// the skills list, the desktop and other-device answers (asked at load), and the notes selection.
// skills.js itself is lazy (bundle `skills`, lazy-entries.js); its doors are stand-ins there.

// A skill used to be {name, prompt} and clicking one dropped its prompt into
// the chat box. It is now a job: what to do, the steps to do it in, the tools
// it may use, and the values it asks for first. The built-in ones used to be
// a list right here, which meant the server could not resolve a skill the
// user clicked; they are served from GET /skills now, alongside the user's own.
let skillsCache = [];
//: The user skills folder (B8): its path and the files there that did not load.
const skillsState = { folder: null, limits: { steps: 10, tools: 12, inputs: 5 }, dismissChat: null };

function allSkills() {
  return skillsCache;
}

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

//: A schema update that did not finish at start (L-general-2203): said once a session, not left in the log alone.
async function noteUpdateFailed() {
  if ((await healthFacts())?.update_failed) toast("Your notebook did not finish updating. Your notes are safe; restart Tessellate, and if this stays, open Settings, Logs.", true);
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


let selectMode = false;
const selectedIds = new Set();

function batchSelection() {
  const ids = [...selectedIds];
  if (!ids.length) toast("Tick some notes first.", "info");
  return ids;
}

// Which custom skill (by name) the editor is currently editing, if any.
// Tracking it lets Edit rename a skill instead of leaving a duplicate.
let editingSkillName = null;

//: The skills saved in Settings, which are what `saveSkillList` writes back.
//: Not the folder's: those are the person's own files, and copying one into
//: the preferences would leave a second copy behind when the file is deleted.
function customSkills() {
  return skillsCache.filter((skill) => !skill.builtin && !skill.folder);
}

function batchNoun(ids) {
  return nounCount(ids.length, "note");
}

//: Why a skill that writes in its own words cannot run with no model; the Library's skill cards read it before skills.js is in.
const SKILL_NEEDS_MODEL = "Unavailable while no model is connected: this skill writes in its own words. Connect one in Settings, Models.";

//: The name a response gives its file: the UTF-8 `filename*` when there is one (the ASCII `filename=`
//: has lost every accented or non-Latin letter), else `filename=`, else "".
function dispositionName(disposition) {
  const star = /filename\*\s*=\s*UTF-8''([^;]+)/i.exec(disposition || "");
  if (star) {
    try {
      return decodeURIComponent(star[1].trim());
    } catch {
      /* a broken escape: fall back to the plain name */
    }
  }
  return /filename="([^"]+)"/i.exec(disposition || "")?.[1] || "";
}
