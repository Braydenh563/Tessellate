// status-bar-late.js: functions of status-bar.js that only lazy files call (L-general-153: boot bytes in functions nothing runs before a gesture).
// Moved out for the boot gzip budget; listed first in every bundle (lazy-entries.js, app.js) that carries one of their callers.

//: **A broken search engine is said where the person is, once** (owner,
//: An error without its closing full stops, so `${error}. Next` never reads ".." (X18).
function withoutEndStop(text) {
  return String(text || "").trim().replace(/[.\s]+$/, "");
}

//: L-chat-839: after two failed tool requests, one tap makes Chat mode the saved way of working.
//: Built for renderToolsUnsupportedNotice (reply-kit.js).
function toolsOffButton() {
  const off = smallButton("ph:chat-text Chat without tools", "Switch to Chat mode: answers without calling tools", async () => {
    await setChatMode("chat");
    off.remove();
    toast("Chat mode is on. Switch back to Agent any time.");
  });
  off.classList.add("quiet");
  return off;
}
