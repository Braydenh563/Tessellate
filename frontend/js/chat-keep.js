// chat-keep.js: what a press under a chat answer keeps: the chat as a document or a map, an answer as a draft note or
// a reminder. Out of quick-note.js (its size), in the same lazy bundle.
(() => {
  //: Moved from chat.js on 2026-10-07 (boot gzip budget): a press's work,
  //: loaded on first use (`LAZY_ENTRY_POINTS.quickNote`).

  // One-click capture from a chat answer. The text-selection popup's "Save as
  // draft note" already reaches chat bubbles, but only for whatever's
  // highlighted: this needs no selection at all, so the whole answer is one
  // press away instead of a select-then-click.
  //: **A conversation, kept as a document.**
  //:
  //: The transcript already exports as a file (the menu's Export row); this keeps it
  //: *inside* the notebook, where it is searchable, linkable and editable like
  //: everything else. Titled after the conversation so the Documents list reads
  //: as a list of conversations rather than of dated blobs.
  async function saveChatAsDocument() {
    const text = chatTranscriptText();
    if (!text) return toast("There is nothing to save yet.");
    const title = ($("chat-title")?.textContent || "Chat").trim();
    try {
      const doc = await apiJson("/documents", {
        method: "POST",
        body: JSON.stringify({
          title: `${title}: chat`,
          content: `# ${title}\n\n${text}\n`,
        }),
      });
      chatWriteRecord("chatDocumentUndo", doc);
      toastAction("Saved to your documents.", "Open it", () => {
        switchTab("documents");
        openDocument(doc.id);
      }, { go: { open: "doc", id: doc.id } });
    } catch (error) {
      toast(error.message || voiceLine("failed", "save that document"), true);
    }
  }

  //: **Chat's Make a mind map** (`chatKeep("map", text, name)`; "doc" is Save this chat as a document) (MINDMAP_PLAN.md §12.3 item 3): an answer, or
  //: the whole conversation, outlined as a map by the same build a note's
  //: Make a mind map uses (`/whiteboard/maps/from-text`), so no model is
  //: needed. Lives here, not in chat.js, to stay out of the boot budget.
  async function chatKeep(kind, text, name) {
    if (kind === "doc") return saveChatAsDocument();
    const body = (text || "").trim();
    if (!body) return toast("There is nothing to map yet.");
    try {
      const board = await apiJson("/whiteboard/maps/from-text", {
        method: "POST",
        body: JSON.stringify({ name: name || "", text: body }),
      });
      pushBinPairUndo("Made a mind map from a chat", `/entries/${board.id}`, `/entries/${board.id}/restore`, true, () => refreshEntries([board.id]));
      //: Opened in the map editor as a proposal (MINDMAP_PLAN 12.3 item 3):
      //: the topics are the map's own, and the bar over them keeps or
      //: discards the whole proposal (discard is the bin, so Undo still has it).
      await openWhiteboardBoard(board.id);
      chatProposalBar(board);
    } catch (error) {
      toast(error.message || voiceLine("failed", "make a mind map from this chat"), true);
    }
  }

  function chatProposalBar(board) {
    document.querySelector(".wb-map-proposal")?.remove();
    const host = document.getElementById("whiteboard-container");
    if (!host) return;
    const bar = document.createElement("div");
    bar.className = "wb-map-proposal dock";
    bar.setAttribute("role", "group");
    bar.setAttribute("aria-label", "A proposed map");
    const words = document.createElement("span");
    words.textContent = `A proposed map: ${board.title}`;
    const keep = document.createElement("button");
    keep.type = "button";
    keep.className = "btn btn-primary btn-sm";
    keep.textContent = "Keep the map";
    keep.addEventListener("click", () => {
      bar.remove();
      toast(voiceLine("done", `Kept \u201c${board.title}\u201d`));
    });
    const drop = document.createElement("button");
    drop.type = "button";
    drop.className = "btn btn-ghost btn-sm";
    drop.textContent = "Discard it";
    drop.addEventListener("click", async () => {
      try {
        await apiJson(`/entries/${board.id}`, { method: "DELETE" });
        bar.remove();
        await refreshEntries([board.id]);
        switchTab("chat");
        offerUndo(
          "Discarded a proposed map",
          "Discarded the proposed map.",
          () => apiJson(`/entries/${board.id}/restore`, { method: "POST" }).then(() => refreshEntries([board.id])),
          () => apiJson(`/entries/${board.id}`, { method: "DELETE" }).then(() => refreshEntries([board.id])),
        );
      } catch (error) {
        toast(error.message || "The proposed map could not be discarded.", true);
      }
    });
    bar.append(words, keep, drop);
    host.append(bar);
    keep.focus({ preventScroll: true });
  }

  async function saveChatAnswerAsNote(question, answer) {
    try {
      const content = question ? `${question}\n\n${answer}` : answer;
      const made = await apiJson("/entries", {
        method: "POST",
        body: JSON.stringify({ content, tags: ["chat"], is_draft: true, defer_filing: true }),
      });
      pushEntryCreateUndo(made, "Saved a chat answer as a note");
      toastAction(voiceLine("done", "Saved as a draft note"), "Open it", () => flashEntry(made.id), { go: { open: "entry", id: made.id } });
      // Unconditional, not gated on the Notes tab being the one currently
      // open. Reported: a note saved from Chat "didn't show up in the
      // drafts" - it *was* saved, but `entries` (the in-memory list Notes
      // renders from) was never refetched, since switchTab("notes") doesn't
      // reload it either. The stale list only caught up whenever something
      // else happened to call loadEntries() next. refreshAfterToolChanges()
      // already calls this with no such guard, for the same reason.
      refreshEntries([made.id]);
    } catch (error) {
      toast(error.message || voiceLine("failed", "save that note"), true);
    }
  }

  // Same one-click idea for reminders. No AI parse and no due-date prompt, 
  // either would need a round trip or a decision before anything is saved,
  // which is exactly what "one click" was asked to avoid, so this picks a
  // plain default (tomorrow, at the usual time) and creates the reminder right away; the
  // toast's "Edit" action jumps straight to it in the Reminders tab for
  // anyone who wants a different time.
  async function reminderFromChatAnswer(answer) {
    const text = answer.length > 100 ? answer.slice(0, 97).trim() + "…" : answer;
    const due = presetDate("tomorrow");
    try {
      const reminder = await apiJson("/reminders", {
        method: "POST",
        body: JSON.stringify({
          text: `Follow up: ${text}`,
          due_at: due.toISOString(),
          priority: "normal",
          recurring: "none",
        }),
      });
      askNotificationPermission();
      loadReminders();
      reminderMadeUndo(reminder);
      toastAction(`Reminder set for tomorrow, ${presetDate.says()}.`, "Edit", () => {
        editingReminderId = reminder.id;
        return flashReminder(reminder.id);
      }, { go: { open: "reminder", id: reminder.id } });
    } catch (error) {
      toast(error.message || voiceLine("failed", "set a reminder"), true);
    }
  }

  Object.assign(window, { chatKeep, reminderFromChatAnswer, saveChatAnswerAsNote });
})();
