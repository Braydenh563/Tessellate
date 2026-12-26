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
//: One `/health` read for both questions below (kept on the function: one global fewer). One that failed, as at the
//: lock screen, is not kept: every later question would be told no for as long as the page is open.
function healthFacts() {
  healthFacts.once ||= apiJson("/health", { silent: true }).catch(() => (healthFacts.once = null));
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

//: Another device's page, and Docker's, hold back the controls that are not theirs (held-back.js); the computer's own never fetches it.
async function markOtherDevice() {
  const health = await healthFacts();
  const from = health?.this_computer === false ? "1" : health?.container_host ? "docker" : "";
  if (!from) return;
  document.documentElement.dataset.otherDevice = from;
  if (await ensureModule("heldBack")) markHeldBack(document);
}

//: At load, not from `startApp`: `/health` is open before the unlock, and the
//: settings markup is already parsed (app.js is held to its gzip ratchet).
markOtherDevice().catch(() => {});

let selectMode = false;
const selectedIds = new Set();

function batchSelection() {
  const ids = [...selectedIds];
  if (!ids.length) toast("Tick some notes first.", "info");
  return ids;
}

//: The skills saved in Settings, which are what `saveSkillList` writes back.
//: Not the folder's: those are the person's own files, and copying one into
//: the preferences would leave a second copy behind when the file is deleted.
function customSkills() {
  return skillsCache.filter((skill) => !skill.builtin && !skill.folder);
}

function batchNoun(ids) {
  return nounCount(ids.length, "note");
}

//: Why a skill the composer does not run cannot run with no model; the Library's skill cards read it before skills.js is in.
const SKILL_NEEDS_MODEL = "Unavailable while no model is connected: this skill needs one. Connect one in Settings, Models.";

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
