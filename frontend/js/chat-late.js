// chat-late.js: functions of chat.js that only lazy files call (L-general-153: boot bytes in functions nothing runs before a gesture).
// Moved out for the boot gzip budget; listed first in every bundle (lazy-entries.js, app.js) that carries one of their callers.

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

function webReaderIsOpen() {
  return !$("web-reader").classList.contains("hidden");
}
