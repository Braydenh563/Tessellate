// status-banners.js: the Local chip (once status-privacy.js, folded in to keep the boot page under
// BOOT_ELEMENTS_CAP), the server-down banner with its retry loop, and the "Connect a model" banner with its
// session-long dismissal, out of status.js and status-bar.js (L624 size caps). Classic script, loaded right
// after status.js: `api()` (app.js) reads `serverUnreachable` and calls `noteServerDown`, `noteServerUp`,
// `retryServerNow` and `showServerDownBanner` at request time; the status poll and the Ask and composer
// notices call `renderAiOfflineNotice` only after load.
// The Local chip: status.js calls `startPrivacyChip` and `refreshPrivacyChip` at run time only (startReminderWatch).

// --- The Local chip (row 1641, WORLD_CLASS_PLAN 22.1 item 9) -----------------
//: The privacy receipt's verdict for this launch (`GET /privacy/verdict`, the
//: receipt's own answer without its lists), as one word in the top bar and a
//: row of the phone's header menu. It asks again every five minutes, and
//: whenever Settings, Privacy has just read the full record.
(() => {
  const PRIVACY_CHIP_WORDS = {
    stayed_on_this_computer: ["shield-check", "Local", "Nothing left this computer since the app started."],
    local_network: ["wifi-high", "Local network", "Only devices on your own network were contacted since the app started."],
    internet: ["globe-hemisphere-west", "Online", "This app connected to the internet since it started."],
  };
  const PRIVACY_CHIP_MS = 5 * 60 * 1000;

  function paintPrivacyChip(verdictKey) {
    const chip = $("privacy-chip");
    if (!chip) return;
    const [icon, word, sentence] = PRIVACY_CHIP_WORDS[verdictKey] || PRIVACY_CHIP_WORDS.stayed_on_this_computer;
    chip.classList.remove("hidden");
    chip.classList.toggle("is-online", verdictKey === "internet");
    chip.querySelector("i").className = `ph ph-${icon} ph-lead`;
    chip.querySelector(".privacy-chip-word").textContent = word;
    chip.title = `${word}: open the privacy record`;
    chip.setAttribute("aria-label", `${word}: ${sentence} Open the privacy record`);
    //: The phone's header row reads these (phone-shell.js, `live` rows).
    chip.dataset.menuLabel = `ph:${icon} ${word}: privacy record`;
  }

  async function refreshPrivacyChip() {
    try {
      const body = await apiJson("/privacy/verdict", { silent: true });
      paintPrivacyChip(body?.verdict);
    } catch {
      //: No answer is no claim: the chip stays as it was (hidden before the
      //: first answer), never "Local" on a guess.
    }
  }

  function startPrivacyChip() {
    const chip = $("privacy-chip");
    if (!chip) return;
    refreshPrivacyChip();
    if (chip.dataset.wired) return;
    chip.dataset.wired = "1";
    chip.addEventListener("click", () => openSettingsModal("privacy"));
  }
  Object.assign(window, { PRIVACY_CHIP_MS, refreshPrivacyChip, startPrivacyChip });
})();

// --- the server-down banner (WORLD_CLASS_PLAN 22.1 item 6) ------------------
//
// Reported gap: "the server can go away. Only the log view says
// 'reconnecting'... everywhere else a stopped backend shows as buttons that
// do nothing." `api()` (app.js) already tells a real network failure (the
// backend is not there to answer) apart from every other kind of error, it
// used to just log one and rethrow; now it calls `noteServerDown` there and
// `noteServerUp` on its next success, so this file never polls a fetch of
// its own except while there is a failure to recover from.
//
// This reuses the toast recipe rather than inventing a banner: same node,
// same `.toast`/`.toast-action` classes and close button, the one thing
// different is that it never starts the usual timeout, because the message
// it carries stays true until the retry says otherwise. `noteServerDown`
// is idempotent (a second failed request while the banner is already up is
// a no-op, no stacked banners, no restarted backoff), and there is exactly
// one retry loop, cancelled and restarted from one place
// (`scheduleServerDownRetry`) so a manual Retry press and the poll it
// interrupts can never both be running at once.
let serverUnreachable = false;
let serverDownNote = null; // the persistent toast's own node, or null
let serverDownRetryTimer = null;
const SERVER_DOWN_RETRY_MIN_MS = 3000;
//: The server is on this computer and `/health` costs nothing: a longer wait only keeps the banner up after it is back.
const SERVER_DOWN_RETRY_MAX_MS = 5000;
let serverDownRetryDelay = SERVER_DOWN_RETRY_MIN_MS;

//: Answers the banner's words, which `api()` also gives a write it refuses while this is up (L-world-class-99).
function showServerDownBanner() {
  const message = "Can't reach Tessellate. Retrying…";
  if (serverDownNote && serverDownNote.isConnected) return message; // already up
  const box = $("toast-box");
  const note = document.createElement("div");
  note.className = "toast error server-down-toast";
  const text = document.createElement("span");
  text.className = "toast-msg";
  text.textContent = message;
  const button = document.createElement("button");
  button.className = "small toast-action";
  button.textContent = "Retry";
  button.addEventListener("click", () => retryServerNow());
  note.append(text, toastActions(button), toastCloseButton(note, null));
  toastStack(box, () => box.appendChild(note));
  serverDownNote = note;
  return message;
}

function noteServerDown() {
  serverUnreachable = true;
  showServerDownBanner();
  scheduleServerDownRetry();
}

//: Board changes the last page left waiting (whiteboard-instances.js `carry`): the boards' own code sends them, whatever page is open.
for (const [where, name] of [[window, "app-started"], [document, "tab-words-changed"]]) {
  where.addEventListener(name, () => !window.wbInstances && sessionStorage.getItem("wb-outbox") && ensureModule("boards"));
}

//: Cheap to call on every successful request, not just from the retry poll:
//: an ordinary request succeeding is the fastest possible sign the server is
//: back, no reason to make someone wait out the backoff for it.
function noteServerUp() {
  if (!serverUnreachable) return;
  serverUnreachable = false;
  serverDownRetryDelay = SERVER_DOWN_RETRY_MIN_MS;
  if (serverDownRetryTimer) {
    clearTimeout(serverDownRetryTimer);
    serverDownRetryTimer = null;
  }
  if (serverDownNote) {
    dismissToast(serverDownNote);
    serverDownNote = null;
  }
  flushNoteOutbox(); // notes kept on this device while it was gone
  window.wbInstances?.outbox.flush(); // board writes kept on this tab (L-whiteboard-109)
  //: The pill read "Can't reach Tessellate" until its own next poll, half a minute or more.
  refreshModelStatus();
  //: A surface that failed while the server was gone reads again on screen now, as "Try again" would (L-ui-modernisation-420).
  const formError = $("reminder-form-error");
  if (formError?.textContent.includes("Retrying")) formError.classList.add("hidden");
  for (const el of document.querySelectorAll(".is-failed")) {
    if (typeof el._failedRetry === "function" && el.offsetParent) {
      surfaceRecovered(el);
      el._failedRetry();
    }
  }
  //: Anything else that kept work while it was gone (a document's save, documents-save.js) goes now.
  document.dispatchEvent(new Event("server-back"));
}

function scheduleServerDownRetry() {
  if (serverDownRetryTimer) return; // one loop at a time
  serverDownRetryTimer = setTimeout(async () => {
    serverDownRetryTimer = null;
    await pollServerHealth();
  }, serverDownRetryDelay);
  serverDownRetryDelay = Math.min(serverDownRetryDelay * 2, SERVER_DOWN_RETRY_MAX_MS);
}

//: `/health` takes no auth and answers before the lock screen, the same
//: reason the startup probe uses it: it is the cheapest possible "is
//: anything listening" question, and does not confuse "the server is up but
//: this endpoint needs a token" with "there is no server".
async function pollServerHealth() {
  try {
    const response = await fetch("/health", { signal: AbortSignal.timeout(4000) });
    if (response.ok) {
      noteServerUp();
      return;
    }
  } catch {
    // still down; fall through to reschedule
  }
  if (serverUnreachable) scheduleServerDownRetry();
}

function retryServerNow() {
  if (serverDownRetryTimer) {
    clearTimeout(serverDownRetryTimer);
    serverDownRetryTimer = null;
  }
  pollServerHealth();
}

//: Coming back to the window, or the network returning, is asked about at once rather than at the next turn.
for (const name of ["online", "focus"]) window.addEventListener(name, () => serverUnreachable && retryServerNow());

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
  //: Left alone when nothing changed, so the poll keeps the focus where it is.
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
  const link = smallButton(AI_OFFLINE_HINT, "Open Settings, Models", () => openSettingsModal("models"));
  link.classList.add("ai-offline-connect");
  if (detail) link.setAttribute("aria-description", detail);
  //: At the notice's end, together: stop showing these (Settings, Models' own switch) and, where it can be, close this one.
  const end = document.createElement("span");
  end.className = "notice-end";
  end.append(smallButton("ph:eye-slash", "Hide these notices", () => hideAiOfflineNotices("on")));
  if (dismissible) {
    const close = smallButton("ph:x", "Hide this notice until you reopen the app", () => {
      dismissAiOffline(container.id);
      container.replaceChildren();
      container.classList.add("hidden");
    });
    close.dataset.dismiss = "notice";
    end.append(close);
  }
  container.append(text, link, end);
}

//: The notices off (or back on), with the way back offered.
function hideAiOfflineNotices(value) {
  prefs.set("hideOfflineNotice", value);
  $("pref-hide-offline-notice").checked = value === "on";
  syncModelGatedControls();
  if (value === "on") toastAction("Hid the No model connected notices.", "Show them again", () => hideAiOfflineNotices("off"));
}
