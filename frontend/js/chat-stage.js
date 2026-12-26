// chat-stage.js: a file, a document, a map or a thing staged on the message being written, from anywhere but the box itself. Out of
// chat-attach.js (the start-up budget), which keeps the lists and draws the chips; asked for by the three files that stage
// one as they load: chat-picker.js, obj-ref.js and documents-suggest.js.

//: At most four boards, matching `MAX_CHAT_DOCUMENTS`/`MAX_CHAT_FILES` and the server's own
//: `max_length=4`. An outline is capped at 3,000 characters server-side, so
//: four maps is ~12k, the same ceiling one attached file already has.
//: A goal, a reminder, a bookmark, a recording or a contact (`kind`) is held here too, its id "goal:3" as the server
//: takes it (`thing_refs`, split from the maps in `streamChatEvents.heldBody`).
function attachBoardToChat(id, name, kind = "map") {
  if (!id) return false;
  if (attachedBoards.some((b) => b.id === id)) {
    renderBoardAttachments();
    return true;
  }
  if (attachedBoards.length >= 4) return false;
  attachedBoards.push({ id, kind, name: name || (kind === "map" ? "Mind map" : thingKind(kind).one) });
  renderBoardAttachments();
  announce(`Attached “${name || thingKind(kind).one}”.`);
  return true;
}

//: **Stage one document on the message being written.**
//:
//: The composer has staged documents as removable chips since files could be
//: dropped into chat, but the only way in was that import path, so every
//: *other* surface that wanted to ask the AI about a document had to paste its
//: text into the box instead. Reported about the Documents tab's own button:
//: "the 'check with ai' button in the documents should attach a link to the
//: document or an excerpt from the document to read but in a little attached
//: badge that can be removed so the document text isnt just pasted below."
//:
//: Returns false rather than throwing when it cannot: no id (an unsaved
//: document), or the four-attachment ceiling already reached. The caller
//: decides what to do about it, `docAiReview` falls back to pasting, because
//: silently asking a question about nothing is the worse failure.
function attachDocumentToChat(id, name, kind) {
  if (!id) return false;
  if (attachedDocuments.some((d) => d.id === id)) {
    renderDocumentAttachments();
    return true; // already staged: the badge the caller wanted is on screen
  }
  if (attachedDocuments.length >= MAX_CHAT_DOCUMENTS) return false;
  attachedDocuments.push({ id, name: name || "Document", kind });
  renderDocumentAttachments();
  announce(`Attached “${name || "document"}”. ${nounCount(attachedDocuments.length, "document")} attached.`);
  return true;
}

function attachLibraryFile(id, name) {
  if (attachedFiles.some((f) => f.id === id)) return true;
  if (attachedFiles.length >= MAX_CHAT_FILES) return false;
  attachedFiles.push({ id, name: name || "File" });
  renderFileAttachments();
  announce(`Attached “${name || "file"}”. ${nounCount(attachedFiles.length, "file")} attached.`);
  return true;
}
