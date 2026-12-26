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

// --- Compress this chat, the button's half (its callers fetch this file on the press; the review stays in chat.js)

// How many turns to leave alone at the end. Compressing the exchange you are
// still in the middle of is how a summary loses the thing you are talking
// about right now.

async function compressChatContext() {
  const KEEP_RECENT_TURNS = 2;
  const conv = chatConv;
  const covered = conv.turns.length - KEEP_RECENT_TURNS;
  if (covered < 2) {
    // A reply to the person's own click, so muted notifications do not hide it (L-chat-706).
    toast(`Compress needs ${KEEP_RECENT_TURNS + 2} exchanges or more. This chat has ${chatConv.turns.length}.`, false, { exempt: true });
    return;
  }
  // The review opens at once and says it is working: the summary can take a minute.
  const panel = $("chat-compress-panel");
  const apply = $("chat-compress-apply");
  $("chat-compress-text").value = "";
  $("chat-compress-stats").textContent = "Reading the earlier messages.";
  panel.classList.remove("hidden");
  const mine = (panel.run = {});
  panel.conv = conv;
  // Not wanted any more once it is cancelled, asked for again, or its chat is left: another chat has its own history.
  const wanted = () => panel.run === mine && chatConv === conv && !panel.classList.contains("hidden");
  setBusy(apply, true, "Summarising…");
  try {
    const result = await apiJson("/chat/compress", {
      method: "POST",
      body: JSON.stringify({ history: conv.turns.slice(0, covered) }),
    });
    if (wanted()) showCompressReview(result, covered);
  } catch (error) {
    if (wanted()) panel.classList.add("hidden");
    const said = error?.message || voiceLine("failed", "summarise this conversation");
    // The model being off is not a fault to report: say so and lead to the model picker.
    if (error?.status === 503) toastAction(said, "Open Settings, Models", () => openSettingsModal("models"));
    else toast(said);
  } finally {
    if (panel.run === mine) setBusy(apply, false);
  }
}

// The summary, before it is used, editable, because a summary you cannot
// correct is one you have to trust blindly, and this one is about to be the
// model's only memory of the first half of the conversation.
function showCompressReview(result, covered) {
  const panel = $("chat-compress-panel");
  const box = $("chat-compress-text");
  box.value = result.summary;
  $("chat-compress-stats").textContent =
    `${covered} messages → ${compressSizeText(result.chars_after)} ` +
    `(was ${compressSizeText(result.chars_before)}). Edit it if it missed something.`;
  panel.classList.remove("hidden");
  panel.dataset.covered = String(covered);
  panel.conv = chatConv;
  box.focus();
}

function compressSizeText(n) {
  return n < 1000 ? `${Math.round(n)} characters` : `${Math.round(n / 10) / 100}k characters`;
}
