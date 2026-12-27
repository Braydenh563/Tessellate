// The chat's undo helpers (CHAT_PLAN 8 row 5, decision 53), loaded by
// `chatUndo` in chat-attach.js on the first chat write.
//: **Every chat write is on the undo bar** (CHAT_PLAN 8 row 5, decision 53):
//: a rename, a pin, an archive, a fork, a saved document and a deleted
//: message each name their own inverse, and the list repaints both ways.
function chatRepaint(step) {
  return async () => {
    await step();
    loadConversationList();
  };
}

function chatPut(path, body, verb = "PUT") {
  return apiJson(`/conversations/${path}`, { method: verb, ...(body ? { body: JSON.stringify(body) } : {}) });
}

//: Rename, pin and archive toast with Undo, as delete does (A32); `said` replaces the default sentence.
function chatTitleUndo(id, before, after, said) {
  const name = (title) => async () => {
    await chatPut(id, { title });
    if (chatConv?.id === id) $("chat-title").textContent = title;
  };
  offerUndo(`Renamed the chat to “${after}”`, said || `Renamed to “${after}”.`, chatRepaint(name(before)), chatRepaint(name(after)));
}

function chatPinUndo(id, pinned) {
  const pin = (to) => chatRepaint(() => chatPut(`${id}/pin`, { pinned: to }));
  offerUndo(pinned ? "Pinned a chat" : "Unpinned a chat", pinned ? "Pinned." : "Unpinned.", pin(!pinned), pin(pinned));
}

//: Filing a chat in a folder, or out of one (`folder` "" is no folder).
function chatFolderUndo(id, before, after) {
  const file = (folder) => chatRepaint(() => chatPut(`${id}/folder`, { folder }));
  offerUndo(after ? `Moved a chat to “${after}”` : "Took a chat out of its folder", after ? `Moved to “${after}”.` : "Out of its folder.", file(before), file(after));
}

function chatArchiveUndo(id, title) {
  offerUndo(`Archived “${title}”`, "Archived. Find it in Library, Archived.", chatRepaint(() => chatPut(`${id}/unarchive`)), chatRepaint(() => chatPut(`${id}/archive`)));
}

//: A fork is a new chat, so its undo deletes it and keeps the row the DELETE
//: answers with, which is what its redo sends back.
function chatForkUndo(fork) {
  let row = null;
  pushUndo(
    `Forked to “${fork.title}”`,
    chatRepaint(async () => {
      row = (await apiJson(`/conversations/${fork.id}`, { method: "DELETE" })).restore;
      if (chatConv?.id === fork.id) newChatConversation();
    }),
    chatRepaint(() => apiJson("/conversations/restore", { method: "POST", body: JSON.stringify(row) }))
  );
}

// Delete the conversation open in the main pane, saved or not.
//
// Saved chats already had a delete (sidebar kebab menu) and deleting a
// conversation's last turn deletes the conversation with it (deleteChatTurn
// above). What was missing was the chat you're actually looking at: a
// brand-new, never-sent pane had no affordance but "+ New", which resets it
// without saying so. So: nothing saved yet (no id, no turns) just resets
// silently, there is nothing to lose and nothing to confirm, and anything
// that made it to the server asks first, the same confirm the sidebar uses.
async function deleteCurrentChat() {
  if (chatConv.private || (chatConv.id === null && !chatConv.turns.length)) {
    newChatConversation();
    return;
  }
  if (!(await confirmDialog("Delete this chat?"))) return;
  let gone = null;
  if (chatConv.id !== null) {
    try {
      gone = await apiJson(`/conversations/${chatConv.id}`, { method: "DELETE" });
    } catch {
      toast(voiceLine("failed", "delete this chat"), true, { action: ["Try again", deleteCurrentChat] });
      return;
    }
  }
  // Document delete already confirms this way; chat delete silently reset
  // the pane instead, the same success-feedback gap in miniature.
  if (gone) chatDeleteUndo(gone);
  newChatConversation();
  loadConversationList();
}

function chatDeletedUndo(row, wasOpen, after) {
  offerUndo(
    `Deleted the chat “${row.title}”`,
    "Chat deleted.",
    async () => {
      await apiJson("/conversations/restore", { method: "POST", body: JSON.stringify(row) });
      loadConversationList();
      after();
      //: The chat that was on screen comes back to it, unless another was started or opened since, or the page was left.
      const blank = chatConv.id === null && !chatConv.turns.length && !chatConv.private;
      if (wasOpen && blank && document.body.dataset.tab === "chat") await openConversation(row.id);
    },
    async () => {
      await apiJson(`/conversations/${row.id}`, { method: "DELETE" });
      if (chatConv.id === row.id) newChatConversation();
      loadConversationList();
      after();
    }
  );
}

function chatDocumentUndo(doc) {
  pushUndo(
    `Saved “${doc.title}” to your documents`,
    () => apiJson(`/documents/${doc.id}`, { method: "DELETE" }),
    () => apiJson(`/documents/${doc.id}/restore`, { method: "POST" })
  );
}

//: A deleted message comes back at its own place: the DELETE answers with the
//: pair it removed (`POST .../turns/{i}/restore`), or, when it was the chat's
//: last, with the whole row. The open chat is reread either way.
function chatTurnUndo(id, index, gone) {
  const reopen = () => (chatConv?.id === id || chatConv?.id === null ? openConversation(id) : null);
  const back = gone.conversation_deleted
    ? () => apiJson("/conversations/restore", { method: "POST", body: JSON.stringify(gone.restore) })
    : () => apiJson(`/conversations/${id}/turns/${index}/restore`, { method: "POST", body: JSON.stringify({ messages: gone.removed }) });
  //: What the chat now counts, beside what it did (L-chat-19): the figure falls with nothing else saying why.
  const left = Number(gone.tokens) || 0;
  const took = (gone.removed || []).reduce((sum, m) => sum + (Number(m.tokens) || 0), 0);
  const said = took && !gone.conversation_deleted ? ` This chat now counts ${formatTokens(left)} tokens, down from ${formatTokens(left + took)}.` : "";
  offerUndo(
    "Deleted a message",
    `Message deleted.${said}`,
    async () => { await back(); await reopen(); loadConversationList(); },
    async () => {
      await apiJson(`/conversations/${id}/turns/${index}`, { method: "DELETE", body: JSON.stringify({ question: gone.removed?.[0]?.content }) });
      if (chatConv?.id === id) await (gone.conversation_deleted ? newChatConversation() : openConversation(id));
      loadConversationList();
    }
  );
}

//: **Editing a question and resending it** (INBOX 898): the old wording and
//: its replies were cut off (`cut`, the truncate's answer) and a new tail
//: written. Undo swaps the tails back and Redo swaps them again, each side
//: kept as the server's own record of what it just removed. When the cut took
//: the whole chat, the new chat is another row and the two rows swap instead.
function chatEditUndo(id, turnIndex, cut, newId) {
  const whole = Boolean(cut.conversation_deleted);
  const post = (path, body) => apiJson(`/conversations/${path}`, { method: "POST", body: JSON.stringify(body) });
  const cutAt = async () => (await post(`${id}/truncate`, { from_turn: turnIndex })).removed_messages || [];
  const putBack = (messages) => (messages.length ? post(`${id}/truncate/restore`, { from_turn: turnIndex, messages }) : null);
  const reopen = async (open) => {
    loadConversationList();
    if (open == null) newChatConversation();
    else await openConversation(open);
  };
  let oldRow = cut.restore;
  let oldTail = cut.removed_messages || [];
  let newRow = null;
  let newTail = [];
  pushUndo(
    "Edited a question and resent it",
    async () => {
      if (whole) {
        if (newId != null) newRow = (await apiJson(`/conversations/${newId}`, { method: "DELETE" })).restore;
        await post("restore", oldRow);
        await reopen(oldRow.id);
      } else {
        newTail = await cutAt();
        await putBack(oldTail);
        await reopen(id);
      }
    },
    async () => {
      if (whole) {
        oldRow = (await apiJson(`/conversations/${oldRow.id}`, { method: "DELETE" })).restore;
        if (newRow) await post("restore", newRow);
        await reopen(newRow?.id ?? null);
      } else {
        oldTail = await cutAt();
        await putBack(newTail);
        await reopen(id);
      }
    }
  );
}

//: A bare "undo" or "redo" typed in chat (audit 1028 E13), or the line that
//: says there is nothing to take back. In a chat with a thread the typed line
//: stays, with what was taken back under it (2026-12-22 audit, b1: the line
//: vanished and a toast alone said it), saved as a turn like any other.
async function chatHistoryTyped(undo, typed = "") {
  const from = undo ? undoStack : redoStack;
  const onPage = surfaceHistory(undo ? "undo" : "redo");
  const last = from.at(-1);
  if (!onPage && !last) return void toast(undo ? "Nothing to undo." : "Nothing to redo.");
  await (undo ? performUndo : performRedo)();
  //: A failed one is back where it was, and its toast says why.
  if (onPage || !typed || chatConv.id === null || (undo ? redoStack : undoStack).at(-1) !== last) return;
  const answer = `${undo ? "Taken back" : "Done again"}: ${last.label[0].toLowerCase()}${last.label.slice(1)}.`;
  const id = chatConv.id;
  await chatPut(`${id}/turns`, { question: typed, answer }, "POST");
  if (chatConv.id === id) await openConversation(id);
  document.getElementById("chat-input")?.focus();
}
