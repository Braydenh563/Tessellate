// chat-web.js: the web panel's boot-read state (the page open in the reader, the request in flight, the engine's last state, the page Markdown and the attached page). A classic script sharing the page globals, split out of chat.js (L-world-class-770); loaded right after it. The panel itself is lazy web-panel.js (LAZY_MODULES.webClip).


let webReaderPage = null; // the page currently open in the reader
//: The request in flight, a search or a page, so Stop can cancel it and a
//: second search supersedes the first rather than racing it. Without this a
//: slow first answer could land after a fast second one and replace it.
let webRequest = null;

function webReaderIsOpen() {
  return !$("web-reader").classList.contains("hidden");
}

//: **The engine's last known state, so the menu is not empty while Docker
//: answers** (the owner, 2026-10-10: "the start searxng button doesnt appear
//: for a while"; driven with the status call held 4000 ms: the control came
//: at 4017 ms). A fresh page has no answer yet and the call can take seconds,
//: so the settled one is kept under `webEngine` and drawn first; the call
//: still has the last word.
let webEngineInfo = prefs.json("webEngine");

//: The reader's blocks as plain Markdown, shared by Save as note and Cite in
//: chat so the two cannot disagree about what the page says.
function webPageMarkdown(page) {
  return (page.blocks || [])
    .map((b) =>
      b.type === "heading"
        ? `\n${"#".repeat(Math.min(6, (b.level || 2) + 1))} ${b.text}`
        : b.type === "li"
          ? `- ${b.text}`
          : b.text
    )
    .join("\n")
    .trim();
}

let attachedWebPage = null;
//: The page the last answer cited, for a follow-up about it (`webFollowUp`).
//: A field rather than a top-level `let` (the global-scope ratchet): it was
//: taken out as "never read" while chat-attach.js still read it, so every
//: Chat send threw a ReferenceError (found by Brief 67's sweep).
const chatWeb = { lastUrl: null };

