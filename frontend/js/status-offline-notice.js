// status-offline-notice.js: the "Connect a model" banner and its session-long dismissal, out of
// status-bar.js (L624 size cap). Classic script, loaded right before status-bar.js; the status
// poll and the Ask and composer notices call `renderAiOfflineNotice` only after load.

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
