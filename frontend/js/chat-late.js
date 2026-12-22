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

// --- Compress this chat, the button's half (wiring.js fetches this file on the press; the review stays in chat.js)

// How many turns to leave alone at the end. Compressing the exchange you are
// still in the middle of is how a summary loses the thing you are talking
// about right now.
const KEEP_RECENT_TURNS = 2;

async function compressChatContext() {
  const conv = chatConv;
  const covered = conv.turns.length - KEEP_RECENT_TURNS;
  if (covered < 2) {
    // A reply to the person's own click, so muted notifications do not hide it (L-chat-706).
    toast(`Compress needs ${KEEP_RECENT_TURNS + 2} exchanges or more. This chat has ${chatConv.turns.length}.`, false, { exempt: true });
    return;
  }
  const button = $("chat-compress");
  setBusy(button, true, "Summarising…");
  try {
    const result = await apiJson("/chat/compress", {
      method: "POST",
      body: JSON.stringify({ history: chatConv.turns.slice(0, covered) }),
    });
    if (chatConv === conv) showCompressReview(result, covered); // another chat opened meanwhile has its own history
  } catch (error) {
    const said = error?.message || voiceLine("failed", "summarise this conversation");
    // The model being off is not a fault to report: say so and lead to the model picker.
    if (error?.status === 503) toastAction(said, "Open Settings, Models", () => openSettingsModal("models"));
    else toast(said);
  } finally {
    setBusy(button, false);
  }
}
