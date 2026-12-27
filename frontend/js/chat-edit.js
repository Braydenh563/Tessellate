// chat-edit.js: two rare paths moved out of chat.js on 2026-10-10 for the
// boot scripts' gzip ratchet (tests/test_static_compression.py): a question
// edited in place (the Edit button on your own message) and the copy
// fallback's dialog. Each caller fetches this file first (`lazyScript`, in
// chat-agent.js and `copyToClipboard`) and then calls it; not a
// `LAZY_MODULES` bundle, because app.js is at its own cap.

// Put a question back in the input so it can be tweaked and re-sent.
// Edit a question in place, the way you'd expect a chat to work.
//
// The old version just copied the text into the input box: the original
// question and its answer stayed put, and re-sending appended a second
// exchange below them. So a small correction left the thread showing the typo,
// the answer to the typo, and then the fix, which is the opposite of editing.
//
// Now the bubble itself becomes a textarea. Saving rewrites that question,
// drops every exchange after it (they were answers to the old wording), and
// asks again from that point.
function editAndResend(bubble, text) {
  if (chatQueue.busy()) return toast("Wait for the current answer to finish.");
  if (bubble.querySelector(".msg-edit")) return; // already editing
  const body = bubble.querySelector(".msg-body");
  const actions = bubble.querySelector(".msg-actions");
  const more = bubble.querySelector(":scope > .entry-more"); // a long question's Show more (addBubble)
  const original = text;

  const editor = document.createElement("div");
  editor.className = "msg-edit";
  const box = document.createElement("textarea");
  box.className = "autogrow"; // as tall as its words wrap: on a phone a long question was edited through two lines
  box.value = original;
  box.rows = Math.min(8, Math.max(2, original.split("\n").length + 1));
  box.setAttribute("aria-label", "Edit your question");

  const hint = document.createElement("p");
  hint.className = "muted msg-edit-hint";
  hint.textContent =
    "Saving replaces this question and clears the replies that came after it. Ctrl+Enter saves.";

  const row = document.createElement("div");
  row.className = "row msg-edit-actions";
  const save = document.createElement("button");
  save.className = "small";
  save.textContent = "Save & resend";
  const cancel = document.createElement("button");
  cancel.className = "ghost small";
  cancel.textContent = "Cancel";
  row.append(save, cancel);
  //: **Keep the earlier version** (audit 1028 E48): a saved chat whose edit would cut more than
  //: this one answer offers to keep the whole thread as a copy first. A copy, not a branch (the
  //: fork route says why); a private or unsaved chat has nothing to copy from.
  let keep = null;
  if (chatConv.id !== null && !chatConv.private && chatConv.turns.length - Number(bubble.dataset.turn) > 1) {
    keep = Object.assign(document.createElement("input"), { type: "checkbox", checked: true });
    const keepRow = document.createElement("label");
    keepRow.className = "check-row";
    keepRow.append(keep, Object.assign(document.createElement("span"), { textContent: "Keep the earlier version as a copy" }));
    editor.append(box, hint, keepRow, row);
  } else {
    editor.append(box, hint, row);
  }

  const close = () => {
    editor.remove();
    body.classList.remove("hidden");
    actions?.classList.remove("hidden");
    more?.classList.remove("hidden");
  };
  //: Cancel and Esc give the keyboard back to the button that opened the editor (AI14).
  const cancelEdit = () => {
    close();
    actions?.querySelector('button[title="Edit this question"]')?.focus();
  };
  cancel.addEventListener("click", cancelEdit);
  box.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      event.preventDefault();
      cancelEdit();
    } else if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
      event.preventDefault();
      save.click();
    }
  });
  box.addEventListener("input", () => autoGrow(box));
  save.addEventListener("click", async () => {
    const edited = box.value.trim();
    if (!edited) return;
    if (edited === original) return close();
    //: A message sent while this was open is being answered: the cut would take it out from under its own save.
    if (chatQueue.busy()) return toast("Wait for the current answer to finish.");
    //: Over the limit is refused before the cut (W1 A4).
    if (edited.length > prefs.limits.question_max) return chatTooLong(edited, false);

    const bubbles = [...$("chat-messages").querySelectorAll(".msg")];
    //: The turn rides on the bubble (addBubble), not on its place in the DOM: an offer
    //: card or a skipped bubble after a failed turn would shift a position count.
    const turnIndex = Number(bubble.dataset.turn);
    //: This turn's answer re-runs with the new wording; if it changed notes,
    //: ask first (confirmRerun, chat.js).
    if (!(await confirmRerun(bubbles[bubbles.indexOf(bubble) + 1]))) return;

    // Server first: if this fails, nothing on screen has been thrown away yet.
    const wasId = chatConv.id;
    let cut = null;
    if (chatConv.id !== null) {
      try {
        //: The copy is made before the cut, so a failed copy stops the edit (nothing is lost).
        if (keep?.checked) {
          await apiJson(`/conversations/${chatConv.id}/fork`, { method: "POST", body: JSON.stringify({ suffix: "before the edit" }) });
          toast(voiceLine("done", "Kept the earlier version as a copy in your chats"));
        }
        const result = await apiJson(`/conversations/${chatConv.id}/truncate`, {
          method: "POST",
          body: JSON.stringify({ from_turn: turnIndex, question: chatConv.turns[turnIndex]?.question }),
        });
        cut = result;
        if (result.conversation_deleted) chatConv.id = null;
      } catch (error) {
        toast(voiceLine("failed", "edit that", error.message), true);
        return;
      }
    }
    const answered = bubbles[bubbles.indexOf(bubble) + 1];
    const priorVersions = answered?.classList.contains("assistant") ? assistantMessageActions.versionsOf(answered) : [];
    // Drop this bubble and everything after it, then ask again.
    for (const later of bubbles.slice(bubbles.indexOf(bubble))) dropChatBubble(later);
    chatConv.turns = chatConv.turns.slice(0, turnIndex);
    close();
    loadConversationList();
    const [words, carried] = questionForBubble.again(questionForBubble.carried(bubble), bubble.dataset.sent, edited);
    await sendChatMessage(words, { priorVersions, again: true, ...carried });
    //: Once the new answer is in, so the step knows the chat it landed in.
    if (cut) chatWriteRecord("chatEditUndo", wasId, cut.from_turn ?? turnIndex, cut, chatConv.id);
    //: Another window had changed the chat: the edit found its question where it now stands, and the rest is read again.
    if (cut?.from_turn != null && cut.from_turn !== turnIndex) openConversation(chatConv.id);
  });

  body.classList.add("hidden");
  actions?.classList.add("hidden");
  more?.classList.add("hidden");
  bubble.appendChild(editor);
  autoGrow(box);
  box.focus();
  box.setSelectionRange(box.value.length, box.value.length);
}

// The last resort: show the text, already selected, and say what to press.
// Reached when the browser refuses both copy mechanisms, usually a hardened
// or embedded webview. The text is still on screen and still selectable, so
// the answer to "how do I get this error out" is never "you can't".
function showCopyFallback(text) {
  const existing = $("copy-fallback");
  if (existing) existing.remove();

  const overlay = document.createElement("div");
  overlay.id = "copy-fallback";
  overlay.className = "modal-overlay";
  overlay.setAttribute("role", "dialog");
  overlay.setAttribute("aria-label", "Copy this text");

  const card = document.createElement("div");
  card.className = "modal-card copy-fallback-card";

  const heading = document.createElement("h3");
  heading.textContent = "Copy this";

  const note = document.createElement("p");
  note.className = "muted";
  note.textContent =
    "This browser wouldn't let the app write to the clipboard. The text is already " +
    "selected below, so press Ctrl+C (⌘C on a Mac).";

  const box = document.createElement("textarea");
  box.className = "copy-fallback-text";
  box.value = text;
  box.setAttribute("readonly", "");
  box.rows = 12;

  const close = document.createElement("button");
  close.className = "small";
  close.textContent = "Done";
  const dismiss = () => overlay.remove();
  close.addEventListener("click", dismiss);
  wireBackdropClose(overlay, () => dismiss());
  overlay.addEventListener("keydown", (event) => {
    if (event.key === "Escape") dismiss();
  });

  card.append(heading, note, box, close);
  overlay.appendChild(card);
  document.body.appendChild(overlay);
  box.focus();
  box.select();
}

//: Regenerate from a given answer (chat.js `regenerateFromBubble` loads this file).
//: `opts.persona` answers it once in another persona (audit 1028 E60), the picker unchanged.
async function regenerateFrom(bubble, opts = {}) {
  if (chatQueue.busy()) return toast("Wait for the current answer to finish."), false;
  const asked = questionForBubble(bubble);
  if (!asked) return toast("There is no question above this answer to re-ask.");
  if (!(await confirmRerun(bubble))) return;
  const host = $("chat-messages");
  const kept = [...host.children];
  const from = kept.indexOf(asked.bubble);
  //: Which turn this answer is, counted before anything is removed.
  const answers = [...host.querySelectorAll(".msg.assistant")];
  const turnIndex = answers.filter((n) => n === bubble || !n.dataset.unsaved).indexOf(bubble);
  const unsaved = Boolean(bubble.dataset.unsaved);
  const later = kept.slice(from + 1).some((n) => n !== bubble && n.classList.contains("assistant"));
  //: The saved chat is cut the same way the screen is (edit-and-resend does
  //: this too): `replaceLast` overwrites the last saved turn, so without the
  //: cut a regenerate from turn 1 of 3 wrote its answer over turn 3.
  if (later && chatConv && chatConv.id !== null && turnIndex >= 0) {
    try {
      await apiJson(`/conversations/${chatConv.id}/truncate`, {
        method: "POST",
        body: JSON.stringify({ from_turn: turnIndex + (unsaved ? 0 : 1), ...(unsaved ? {} : { turn: turnIndex, question: chatConv.turns[turnIndex]?.question }) }),
      });
      chatConv.turns = chatConv.turns.slice(0, turnIndex + (unsaved ? 0 : 1));
    } catch (error) {
      return toast(voiceLine("failed", "regenerate that", error.message), true);
    }
  }
  const versions = assistantMessageActions.versionsOf(bubble);
  //: The question stays; everything after it goes, including this answer.
  for (const node of kept.slice(from + 1)) dropChatBubble(node);
  //: How many times this question has been asked again, kept on its bubble:
  //: the server words the answer anew and, from the first retry, reads more
  //: notes (audit 1028 E62; `attempt`, as `regenerateLast` sends it).
  //: Continue asks it no more often: the stopped answer grows, and comes back if nothing more is said.
  const { continueFrom } = opts;
  const [words, carried] = questionForBubble.again(asked.sent, asked.text);
  if (continueFrom) return sendChatMessage(words, { ...carried, skipUserBubble: true, replaceLast: !unsaved, again: true, restore: bubble, continueFrom, useTools: false });
  const attempt = (Number(asked.bubble.dataset.attempt) || 0) + 1;
  asked.bubble.dataset.attempt = String(attempt);
  sendChatMessage(words, { ...carried, restore: bubble, skipUserBubble: true, replaceLast: !unsaved, again: true, attempt, priorVersions: versions, ...(opts.persona ? { persona: opts.persona } : {}), ...(opts.oneModel ? { oneModel: opts.oneModel } : {}) });
}

//: **An answer that changed the notebook is not re-run silently.** A composer
//: act ("note to self buy stamps") or an agent write ran when the answer was
//: made, and Regenerate or Edit asks the whole question again, so the same
//: note or reminder would be made twice. `dataset.wrote` is set on the
//: bubble by the stream (chat-attach.js); the person decides.
async function confirmRerun(answerBubble) {
  if (!answerBubble || !answerBubble.dataset || !answerBubble.dataset.wrote) return true;
  return confirmDialog("This answer changed your notes. Running it again may make the same change twice.", {
    confirmLabel: "Run again",
    danger: false,
  });
}

//: **A message over the character limit** (`ChatRequest.question`). It
//: used to go out, come back as a 422 the screen blamed on the model, and clear
//: the box. Now it stays in the box, the sentence names the limit, and the
//: one way forward that needs no cutting is offered: the text saved as a note
//: and the note asked about.
function chatTooLong(text, fromBox) {
  const box = $("chat-input");
  toastAction(
    `That message is ${text.length.toLocaleString()} characters and the limit is ${prefs.limits.question_max.toLocaleString()}.`,
    "Save as a note and ask about it",
    async () => {
      try {
        const note = await apiJson("/entries", { method: "POST", body: JSON.stringify({ content: text, tags: [], defer_filing: true }) });
        if (fromBox && box.value.trim() === text) {
          box.value = "";
          box.dispatchEvent(new Event("input"));
        }
        sendChatMessage("Summarise this note.", { noteIds: [note.id] });
      } catch (error) {
        toast(error.message || voiceLine("failed", "save that as a note"), true);
      }
    },
  );
}

// Try again on the last answer: lazy, reached only from its button. `from` is the bubble the button is in.
async function regenerateLast(from = null) {
  if (chatQueue.busy()) return toast("Wait for the current answer to finish.");
  const lastAssistant = [...$("chat-messages").querySelectorAll(".msg.assistant")].at(-1);
  //: Further up the thread it asks its own question again, at the end: the last question is another one.
  if (from && from !== lastAssistant) {
    const asked = questionForBubble(from);
    if (!asked) return;
    if (from.dataset.unsaved) for (const node of [asked.bubble, from]) dropChatBubble(node);
    const [words, carried] = questionForBubble.again(asked.sent, asked.text);
    return sendChatMessage(words, { ...carried, again: true });
  }
  if (!lastChatQuestion) return;
  if (lastAssistant?.dataset.wrote && !(await confirmRerun(lastAssistant))) return;
  regenerateLastAnswer.retries = (regenerateLastAnswer.retries || 0) + 1;
  //: Put back by `sendChatMessage` if no new answer comes (audit 1029 H7).
  const versions = assistantMessageActions.versionsOf(lastAssistant);
  const [words, carried] = questionForBubble.again(questionForBubble(lastAssistant)?.sent, lastChatQuestion);
  if (lastAssistant) lastAssistant.remove();
  sendChatMessage(words, {
    priorVersions: versions,
    skipUserBubble: true,
    //: A failed exchange was never saved, so there is no turn of its own to write over.
    replaceLast: !lastAssistant?.dataset.unsaved,
    again: true, // the composer's own draft files stay for the next message
    restore: lastAssistant,
    ...carried, // files and maps ride along on a retry too (INBOX 1687)
    attempt: regenerateLastAnswer.retries,
  });
}

//: **The question a bubble is the answer to.** Walks back through the
//: transcript rather than trusting an index: bubbles are deleted, edited and
//: re-ordered, and any stored position goes stale the first time somebody uses
//: the ⋯ on a message in the middle.
function questionForBubble(bubble) {
  let node = bubble;
  while (node) {
    node = node.previousElementSibling;
    if (node && node.classList.contains("msg") && node.classList.contains("user")) {
      return { bubble: node, sent: questionForBubble.carried(node), text: (node.dataset.sent ?? node.querySelector(".msg-body")?.textContent ?? "").trim() };
    }
  }
  return null;
}

//: The words and options a question is asked again with. The same words go as they went, with their skill and all that
//: the model read; new words keep what was attached and the block added to them, never an old skill run.
questionForBubble.again = (sent, text, words = text) => {
  const { rerun, ...carried } = sent || {};
  return words === text ? [rerun?.modelText || text, { ...carried, ...rerun }] : [words, carried];
};

//: What a question carried, read off the cards on its bubble, as the send takes it: asked again or edited, it went out
//: without its notes, pictures and files, and the saved question lost them too. An upload is told from an attachment
//: by its store (routes_conversations.py `_upload_cards`).
questionForBubble.carried = (bubble) => {
  if (bubble?.sent) return bubble.sent;
  const cards = bubble?.attachments || [];
  const ids = (test) => cards.filter(test).map((c) => c.id);
  const THINGS = ["goal", "reminder", "bookmark", "recording", "contact"];
  return {
    noteIds: ids((c) => c.kind === "note"),
    imageMediaIds: ids((c) => c.kind === "image"),
    documentIds: ids((c) => !["note", "image", "file", "map", ...THINGS].includes(c.kind)),
    fileIds: ids((c) => c.kind === "file" && c.store !== "media"),
    mediaFileIds: ids((c) => c.kind === "file" && c.store === "media"),
    boardIds: [...ids((c) => c.kind === "map"), ...cards.filter((c) => THINGS.includes(c.kind)).map((c) => `${c.kind}:${c.id}`)],
    attachmentCards: cards,
  };
};

//: Rename this conversation (wiring.js `renameCurrentConversation` fetches this file first). A pending title is kept for
//: a chat not yet saved and wins over the AI's own retitle.
async function renameConversationNow() {
  if (!chatConv) return;
  const current = $("chat-title").textContent;
  const next = await promptTitle("Rename this conversation", current);
  if (!next || next === current) return;
  if (chatConv.id === null) {
    chatPendingTitle = next;
    $("chat-title").textContent = next;
    toast(voiceLine("done", "Named. It is saved with your first message"));
    return;
  }
  try {
    await apiJson(`/conversations/${chatConv.id}`, {
      method: "PUT",
      body: JSON.stringify({ title: next }),
    });
    $("chat-title").textContent = next;
    chatWriteRecord("chatTitleUndo", chatConv.id, current, next);
    loadConversationList();
  } catch (error) {
    toast(error.message || voiceLine("failed", "rename this conversation"), true);
  }
}
