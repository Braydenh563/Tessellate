// chat-attach.js: extract notes, attaching notes and images, the attach button,
// suggested-question chips (`.followups`), the answer timer. Moved out of app.js on 2026-09-26 as one
// contiguous range (INBOX 426 cc, docs/roadmap/agent-remaining/appjs-split.md).
// A classic script sharing app.js's globals, loaded in app.js's old order;
// nothing in an earlier file calls into it while the page loads
// (scratchpad/appjs-map.js --check).

// --- extract notes (BACKLOG.md §62) ---------------------------------------------
// Select a block of writing, the Writing Room's draft, a Document's body, or
// several notes' content selected on the whiteboard, and split it into one
// or more AI-drafted notes, auto-linked with real reasons. Always a preview
// first, matching Draft AI edit's own "read it, then accept" shape: nothing
// is saved until "Save notes" is pressed, since this can silently multiply
// one piece of writing into several permanent notes.

// The last preview response, kept so commit can look up each kept note's
// server-decided category and each kept link's server-generated reason: 
// the DOM only holds what the user is allowed to edit (title, content, tags,
// keep/drop), not those.
let extractProposal = null;

async function openExtractPreview(text, { sourceEntryIds = [], sourceDocumentId = null, from_desk } = {}) {
  const trimmed = (text || "").trim();
  if (!trimmed) {
    toast("Select some text to extract notes from first.");
    return;
  }
  extractProposal = { source_document_id: sourceDocumentId, source_entry_ids: sourceEntryIds };
  const panel = $("extract-panel");
  panel.classList.remove("hidden");
  //: A dialog takes focus as it opens: from the document's menu it fell to `<body>` (L-documents-195).
  $("extract-close").focus();
  $("extract-notes-list").innerHTML = "";
  $("extract-links-list").innerHTML = "";
  $("extract-commit").disabled = true;
  const status = $("extract-status");
  status.classList.remove("error");
  setLabel(status, "ph:spin Reading it over…");
  try {
    const body = await apiJson("/entries/extract/preview", {
      method: "POST",
      body: JSON.stringify({ text: trimmed, source_entry_ids: sourceEntryIds, from_desk }),
    });
    extractProposal = { ...body, source_document_id: sourceDocumentId, source_entry_ids: sourceEntryIds, from_desk };
    await lazyScript("/js/extract-preview.js");
    renderExtractPreview(body);
  } catch (error) {
    status.classList.add("error");
    status.textContent = error.message;
  }
}

// What a link's `kind` (from `ai.extractor`) reads as in the preview.
//: The proposal's cards (`renderExtractPreview`) are extract-preview.js, fetched
//: with the first proposal: only an extraction reaches them.
function closeExtractPreview() {
  $("extract-panel").classList.add("hidden");
  extractProposal = null;
}

// --- attaching notes to a chat message ------------------------------------------
// "Use this note, specifically" is a stronger signal than any similarity
// score, so attached notes are sent to the model ahead of whatever retrieval
// finds. The picker searches the notes already loaded in memory, no request
// per keystroke, and it works the moment it's opened.

let attachedNoteIds = [];

// --- attaching images to a chat message (vision-capable models) ----------------
// Same shape as note attachments just above, uploaded through the existing
// /media/upload (the note/document editors' own drag-and-drop endpoint) so
// there is one upload path in the app, not two. `attachedImages` holds
// {id, url}: the id is what the server needs, the url is what renders the
// thumbnail without a second round trip.
let attachedImages = [];


function renderImageAttachments() {
  heldFilesKeep("chat", [...attachedImages, ...attachedDocuments]); // the ones not sent yet, through a reload (held-files.js)
  const box = $("chat-image-attachments");
  if (!box) return;
  box.replaceChildren();
  box.classList.toggle("hidden", attachedImages.length === 0);
  for (const image of attachedImages) {
    // A staged image has no server url yet, its bytes are local, so the
    // object URL is what draws it. `mediaSrc` is still right for one already
    // uploaded: a plain <img> never attaches X-Auth-Token.
    box.appendChild(
      attachmentChip({
        name: image.name || "Image",
        size: image.file?.size,
        thumb: image.objectUrl || mediaSrc(image.url),
        removeTitle: "Remove this image",
        onRemove: () => {
          attachedImages = attachedImages.filter((img) => img.key !== image.key);
          // An object URL is a document-lifetime reference to a Blob:
          // dropping the array entry alone leaks the bytes while the tab is open.
          if (image.objectUrl) URL.revokeObjectURL(image.objectUrl);
          renderImageAttachments();
          announce(`Removed image. ${nounCount(attachedImages.length, "image")} attached.`);
          // A staged image was never uploaded (see `attachImageFiles`), so
          // there is nothing to tell the server. One already on the server (a
          // regenerate re-using an earlier message) is left alone: the sent
          // message still references it.
        },
      }),
    );
  }
}

async function attachImageFiles(files) {
  // Small and silent per-file, deliberately: a picker with several photos
  // selected shouldn't abort the whole batch because one was too big or the
  // wrong type: the same "drop what's wrong, keep what's fine" the note
  // picker already does with unresolved wiki-links.
  const room = attachImageFiles.most - attachedImages.length;
  const over = Array.from(files).slice(Math.max(0, room)).map((file) => `“${file.name}”`);
  if (over.length) toast(`One message takes ${attachImageFiles.most} pictures. Left out: ${over.join(", ")}.`, "info");
  for (const file of Array.from(files).slice(0, Math.max(0, room))) {
    // **Staged, not uploaded.** REDESIGN.md R7.2, asked for directly: "files
    // should only be staged and not permanently saved while uploaded to a
    // note that hasnt been saved yet, or chat messages that havent been sent
    // yet."
    //
    // Attaching used to `POST /media/upload` immediately, so an image
    // attached to a message that was never sent stayed on disk and in the
    // Library gallery forever. Removing the chip cleaned up after itself, but
    // *abandoning* the draft: closing the tab, switching conversation,
    // walking away: did not, and that is the common case rather than the
    // rare one.
    //
    // The bytes stay in the browser until `commitStagedImages()` runs on
    // send. The thumbnail renders from an object URL, so the preview costs no
    // round trip and the server learns nothing about a message that may never
    // exist.
    attachedImages.push({
      key: `staged-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
      file,
      objectUrl: URL.createObjectURL(file),
      name: file.name,
    });
  }
  renderImageAttachments();
}
//: `ChatRequest.image_ids` takes the same number.
attachImageFiles.most = 4;

// --- one attach button, two destinations ---------------------------------------
//
// Asked for directly: the chat's image button should attach *any* file, 
// "images should appear in the image gallery (any image format), and the
// others should probably go in the documents subtab".
//
// The split is by what the file *is*, not by what was clicked, because the
// picker takes both at once and a person selecting four things does not expect
// to have sorted them first:
//
// - An image goes where images already went: uploaded to the gallery and
//   staged on this message, so a vision model can look at it.
// - Anything else is imported as a document (`POST /documents/import`, which
//   extracts its text via core/docview.py). It is then a real document in the
//   Documents sub-tab, which the AI can reach with its own list_documents /
//   get_document tools: rather than a file the app had nowhere to put.
//
// Failures are per-file and quiet, the same rule attachImageFiles already
// followed: a picker with four files selected must not lose three because one
// was a .mp4.
async function attachChatFiles(files) {
  const all = Array.from(files);
  const images = all.filter(isImageFile);
  const documents = all.filter((f) => !isImageFile(f));
  if (images.length) await attachImageFiles(images);
  if (documents.length) await importChatDocuments(documents);
}

//: Documents staged on the message being written. Same shape and same
//: lifecycle as `attachedImages` above: cleared on send, snapshotted for a
//: regenerate: because a person attaching a photo and a spreadsheet in one
//: go should not find the app treating them as two different kinds of act.
//:
//: A file chosen here is staged (`file` set, no `id`) until the message is
//: sent (`commitStagedDocuments`, chat-docs.js); one attached from the
//: Documents tab already exists, and removing its chip never deletes it.
let attachedDocuments = [];

//: Four, matching the ceiling the import path already enforced inline. A
//: local model's context is the scarce thing here, and four whole documents
//: is already more than most of them can hold alongside a conversation.
const MAX_CHAT_DOCUMENTS = 4;

//: **Files from the Library, staged on the message.** Asked for directly: "I
//: want to be able to attach not just existing notes to a chat for context,
//: but also already uploaded files, documents, and images."
//:
//: A third list rather than folding files into `attachedDocuments`, because
//: they are a third table: a Library file is an Attachment row, a document is
//: a Document row, and the chat request carries `file_ids` and `document_ids`
//: separately for exactly that reason (routes_chat.py). Removing one never
//: deletes the file -- it was in the Library before this message and stays
//: there after it, the same promise `attachedDocuments` makes.
let attachedFiles = [];

//: Four, matching `MAX_CHAT_DOCUMENTS` and the server's own `max_length=4`.
//: A file's text is capped at 12k characters server-side, so four of them is
//: already a large fraction of a small local model's context.
const MAX_CHAT_FILES = 4;

function attachLibraryFile(id, name) {
  if (attachedFiles.some((f) => f.id === id)) return true;
  if (attachedFiles.length >= MAX_CHAT_FILES) return false;
  attachedFiles.push({ id, name: name || "File" });
  renderFileAttachments();
  announce(`Attached “${name || "file"}”. ${nounCount(attachedFiles.length, "file")} attached.`);
  return true;
}

function renderFileAttachments() {
  const box = $("chat-file-attachments");
  if (!box) return;
  box.replaceChildren();
  box.classList.toggle("hidden", attachedFiles.length === 0);
  for (const file of attachedFiles) {
    box.appendChild(
      attachmentChip({
        name: file.name,
        removeTitle: `Don't send “${file.name}” with this message`,
        onRemove: () => {
          attachedFiles = attachedFiles.filter((f) => f.id !== file.id);
          renderFileAttachments();
          announce(`Removed attachment. ${nounCount(attachedFiles.length, "file")} attached.`);
        },
      }),
    );
  }
}

//: **Mind maps staged on the message** (MINDMAP_PLAN.md §5 item 11: "a map
//: can be attached to … a chat message, exactly as a file can today").
//:
//: A fourth list rather than folding maps into `attachedNotes`, even though a
//: board *is* an Entry and `note_ids` would have carried it. That is precisely
//: why it must not: a board's `content` is the single line `# My map`, so
//: attaching one as a note sends the model a heading and calls it a map. The
//: request carries `board_ids` separately (routes_chat.py) so the server can
//: send the map's *outline* instead.
let attachedBoards = [];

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

function renderBoardAttachments() {
  const box = $("chat-board-attachments");
  if (!box) return;
  box.replaceChildren();
  box.classList.toggle("hidden", attachedBoards.length === 0);
  for (const board of attachedBoards) {
    box.appendChild(
      notebookCard({ kind: board.kind, id: board.kind === "map" ? board.id : Number(board.id.split(":")[1]), name: board.name }, {
        removeTitle: `Don't send “${board.name}” with this message`,
        onRemove: () => {
          attachedBoards = attachedBoards.filter((b) => b.id !== board.id);
          renderBoardAttachments();
          announce(`Removed “${board.name}”.`);
        },
      }),
    );
  }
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

function renderDocumentAttachments() {
  heldFilesKeep("chat", [...attachedImages, ...attachedDocuments]);
  const box = $("chat-doc-attachments");
  if (!box) return;
  box.replaceChildren();
  box.classList.toggle("hidden", attachedDocuments.length === 0);
  for (const document_ of attachedDocuments) {
    const remove = {
      removeTitle: `Don't send “${document_.name}” with this message`,
      onRemove: () => {
        //: A staged file was never sent to the server (`importChatDocuments`), so dropping it here leaves nothing behind.
        attachedDocuments = attachedDocuments.filter((d) => d !== document_);
        renderDocumentAttachments();
        announce(`Removed attachment. ${nounCount(attachedDocuments.length, "document")} attached.`);
      },
    };
    box.appendChild(
      document_.file
        ? attachmentChip({ name: document_.name, size: document_.file.size, title: "Held until you send", ...remove })
        : notebookCard({ kind: document_.kind || "document", id: document_.id, name: document_.name }, remove),
    );
  }
}

//: **Writing guides on the chat** (L-chat-842): by name, at most three, kept from turn
//: to turn until removed. Only the list stays here (a send reads it); `render` and
//: `offer` live in the lazy chat-nudge.js, which loads on the first draft typed.
const chatGuides = { attached: [] };

//: **The passage the user is looking at**, carried from an editing surface to
//: the chat composer. REDESIGN.md §R7.1 item 1, and the request behind it:
//: *"able to highlight text and say something in the chat and the agent gets
//: the context of what is highlighted and cursor position."*
//:
//: One at a time, replaced rather than appended, and that is the difference
//: between this and the three attachment lists above. A selection is *where
//: you are*, not a thing you collect: selecting a second passage means you
//: changed your mind about the first, and a stack of them would send the
//: model four regions of four documents to reconcile.
let attachedSelection = null;

function clearSelectionAttachment() {
  attachedSelection = null;
  renderSelectionAttachment();
}

function renderSelectionAttachment() {
  const box = $("chat-selection-attachment");
  if (!box) return;
  box.replaceChildren();
  box.classList.toggle("hidden", !attachedSelection);
  if (!attachedSelection) return;
  //: The full passage on hover: a pill can only name where it is from, and
  //: "which selection is this?" is the one question it has to answer.
  const reading = attachedSelection.kind === "reading";
  box.appendChild(
    attachmentChip({
      name: attachedSelection.title,
      icon: reading ? "ph-scan" : "ph-text-aa",
      facts: reading ? "Reading" : `line ${attachedSelection.line}`,
      title: `${attachedSelection.title}${reading ? "" : `, line ${attachedSelection.line}`}: “${attachedSelection.text.replace(/\s+/g, " ").trim().slice(0, 300)}”`,
      removeTitle: "Don't send this with your message",
      onRemove: () => {
        clearSelectionAttachment();
        announce("Selection removed.");
      },
    }),
  );
}

function attachedNotes() {
  return attachedNoteIds
    .map((id) => allEntries.find((e) => e.id === id))
    .filter(Boolean);
}

function noteLabel(entry, length = 40) {
  if (entry.is_private) return "Private note"; //: every caller is outside its own row and editor (L-general-464)
  const text = notePreviewText(entry.content).replace(/\s+/g, " ").trim();
  return text.length > length ? `${text.slice(0, length - 1)}…` : text || "(empty note)";
}

//: **A note's own words are Markdown, and a badge is not a source view.**
//:
//: Reported (INBOX 35 and 40) with a screenshot of chat badges reading
//: `**Ice Breakers:**` and `# CAB432`. The label a badge carries is the
//: note's opening words as they are stored, markers and all: the backend
//: sends it that way on a `grounding` row and on every `touched` item, and
//: `setLabel` writes it with `textContent`, so the reader gets the syntax
//: instead of what it means. The answer directly above renders the same
//: markup properly, which is what makes it read as a bug rather than as a
//: convention.
//:
//: One block-level pass first, for both helpers below. A label is one line,
//: so a heading marker, a quote marker and a bullet have nothing to say in
//: it, and links and images are flattened to their own text: these labels
//: live inside `<button>` chips, where `renderInlineMarkdown`'s real `<a>`
//: would be invalid markup and a click that navigates away from the chat.
//: `safeHref` guards the anchors this app does want; a badge simply does not
//: want one.
function flattenNoteMarkdown(md) {
  //: Front matter is the note's settings, not its words (INBOX 1323). A table is
  //: its cells, each row's joined by " · ", and never its rule row: read before
  //: the lines are joined, "Item · Cost · --- · ---" was a card's preview (the owner, 2026-12-13).
  const words = previewBlocks(stripFrontmatter(md)).replace(/^\s{0,3}(?:#{1,6}\s+|>\s?|[-*+]\s+|\d+[.)]\s+)/gm, "");
  //: A picture or a file shown in place (`![[file]]`) says its name only when the note has no words: a titled note read "Fern Fern" and "Fern x.jpg" (2026-12-21).
  const unpictured = words.replace(/!\[(?:\[[^\]]{0,300}\]\]|[^\]]{0,300}\]\([^)]{0,500}\)?)/g, "");
  return (/\S/.test(unpictured) ? unpictured : wikiLinks.unpictured(words))
    .replace(/!?\[([^\]|]{0,300})[^\]]{0,300}\]\([^)]{0,500}\)?/g, "$1")
    .replace(/!(?=\[\[)/g, "")
    .replace(wikiLinks.shown, "$1")
    .replace(/\s+/g, " ")
    .trim();
}

//: Plain characters, for anywhere only characters land: a `title`, an
//: `aria-label`, a string handed to the model. Built on `stripMarkdownPreview`
//: because that one already handles the case a truncated label always hits, a
//: slice landing inside `**bold te`, by deleting delimiters outright rather
//: than matching pairs.
function plainText(md) {
  return stripMarkdownPreview(flattenNoteMarkdown(md)).replace(/\s+/g, " ").trim();
}

//: A toggle that is on says so to a screen reader as well as to the eye: the
//: `.active` fill and `aria-pressed` move together (uisweep-1011).
function setActiveChoice(button, on) {
  button.classList.toggle("active", on);
  button.setAttribute("aria-pressed", on);
}

//: **A note's or document's name as plain words**, the one way (INBOX 820: a
//: board's Layers row read "Note card: **Current Commit..."). Frontmatter
//: dropped, the first line that has words, its Markdown (heading, quote and
//: list marks, bold, italic, code, links, [[wiki links]]) turned into the
//: words it means. For any label, `title`, `aria-label`, toast or list row
//: that names a note; `limit` cuts at a whole word with an ellipsis. Not
//: `plainText`: that deletes every underscore and asterisk, which would turn
//: `my_file_name` into `myfilename`. `tests/test_ui_recipes.py` bars a
//: hand-rolled `.split("\n")[0]` on a note's content everywhere else.
function noteNamePlain(content, limit = 0) {
  const line = stripFrontmatter(String(content ?? "")).split("\n").map((l) => l.trim()).find(Boolean) || "";
  const name = notePreviewText(flattenNoteMarkdown(line.replace(/^(?:>\s*|[-*+]\s+\[[ xX]\]\s+)+/, ""))).replace(/^[#>\s]+/, "").trim();
  return limit ? clipText(name, limit) : name;
}

//: **What a reminder about a note says**, the one way: the note's words, never its
//: Markdown ("# Sourdough logLoaf 6"), and nothing of a private note's (a
//: reminder's text is stored unencrypted).
noteNamePlain.followUp = (entry) => {
  if (entry.is_private) return "Follow up: private note";
  return `Follow up: ${noteNamePlain(entry.title || entry.content, 60) || "a note"}`;
};

function renderAttachments() {
  const box = $("chat-attachments");
  box.replaceChildren();
  const notes = attachedNotes();
  box.classList.toggle("hidden", notes.length === 0);
  for (const entry of notes) {
    box.appendChild(
      notebookCard({ kind: "note", id: entry.id, name: entry.content }, {
        removeTitle: `Remove “${noteNamePlain(entry.content, 24) || "this note"}”`,
        onRemove: () => {
          attachedNoteIds = attachedNoteIds.filter((id) => id !== entry.id);
          renderAttachments();
          renderNotePickerList();
          announce(`Removed attachment. ${nounCount(attachedNoteIds.length, "note")} attached.`);
        },
      }),
    );
  }
}

//: **Which store the picker is showing.** Asked for directly: "I want to be
//: able to attach not just existing notes to a chat for context, but also
//: already uploaded files, documents, and images." Its first row uploads
//: something new; the rest is what the notebook holds.
let notePickerSource = "notes";

//: "In Weekly review", or "In Weekly review and 2 more": where a file or a
//: picture is used, which places it better than a generated filename does.
function notePickerUsedIn(row) {
  const used = Array.isArray(row.used_by) ? row.used_by : [];
  const first = used[0]?.label;
  if (!first) return "";
  return used.length > 1 ? `In ${first} and ${used.length - 1} more` : `In ${first}`;
}

//: One line of facts, the parts that exist joined by a middle dot.
function notePickerFacts(...parts) {
  return parts.filter(Boolean).join(" · ");
}

//: The empty state recipe (`.empty-state`): one sentence and, where there is
//: one, the one thing to do about it.
function notePickerEmpty(list, text, action) {
  const li = document.createElement("li");
  li.className = "empty-state note-picker-empty";
  const line = document.createElement("p");
  line.textContent = text;
  li.appendChild(line);
  if (action) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "ghost small";
    setLabel(button, action.label);
    button.addEventListener("click", action.run);
    li.appendChild(button);
  }
  list.appendChild(li);
}

//: The phone sheet's own close while the panel is in one (`openNotePicker`, chat-picker.js), else null.
let notePickerSheetClose = null;

function closeNotePicker() {
  if (notePickerSheetClose) {
    notePickerSheetClose();
    return;
  }
  $("note-picker-panel").classList.add("hidden");
  $("tab-chat").classList.remove("note-picker-open");
  $("attach-note").setAttribute("aria-expanded", "false");
}

function notePickerOpen() {
  return !$("note-picker-panel").classList.contains("hidden");
}

// The answer-length/persona disclosure (§37C): same open/close shape as the
// note picker above, just for a settings pair instead of a list.
function chatDockMoreOpen() {
  return !$("chat-dock-more-panel").classList.contains("hidden");
}

// **On a phone the panel is a sheet** (UI_MODERNISATION_PLAN Phase 11 item
// 12). A popover hanging above a composer at the foot of a 390px window has
// the keyboard under it and the transcript over it; the sheet recipe is the
// phone's dialog. The panel itself moves into the sheet and back on close,
// never a copy, so its selects, its persona peek and every handler on them
// are the ones the desktop uses. `dockChatTools` has already moved the persona
// pill and the tool toggles into it at that width.
let chatDockMoreSheetClose = null;

function openChatDockMore() {
  const panel = $("chat-dock-more-panel");
  const button = $("chat-dock-more-btn");
  panel.classList.remove("hidden");
  button.setAttribute("aria-expanded", "true");
  if (!window.matchMedia(PHONE_TABS).matches) {
    openNavHistoryMenu.focusFirst(button, panel);
    return;
  }
  const home = panel.parentElement;
  chatDockMoreSheetClose = openSheet({
    label: "How it answers",
    name: "chat-answers",
    returnFocus: button,
    build: (card) => {
      card.classList.add("chat-answers-card");
      card.appendChild(panel);
    },
    onClose: () => {
      chatDockMoreSheetClose = null;
      home.appendChild(panel);
      panel.classList.add("hidden");
      button.setAttribute("aria-expanded", "false");
    },
  });
}

function closeChatDockMore() {
  if (chatDockMoreSheetClose) {
    chatDockMoreSheetClose();
    return;
  }
  $("chat-dock-more-panel").classList.add("hidden");
  $("chat-dock-more-btn").setAttribute("aria-expanded", "false");
}

//: A stray key typed against the last word ("dentist\\") goes before the bubble
//: shows it, as the server already reads it (question_noise); an emoticon
//: (":\\") and a lone key stay.
function chatTidyTyped(text) {
  const m = /([\w?.!)"'])[\\|`~^]+\s*$/.exec(text);
  return m ? text.slice(0, m.index + 1) : text;
}

//: **A message sent while the answer on screen is still coming waits its
//: turn** (INBOX 1321) in the composer queue (chat.js). Stop shows exactly
//: while that answer streams.
async function sendChatMessage(preset, opts = {}) {
  const input = $("chat-input");
  //: /copy and /save act on this chat: nothing is sent.
  const copyVerb = /^\/(copy|save)$/i.exec((preset ?? input.value).trim())?.[1].toLowerCase();
  if (copyVerb) {
    if (preset == null) {
      input.value = "";
      input.dispatchEvent(new Event("input"));
    }
    return chatCopyDoor(copyVerb);
  }
  if (chatQueue.busy()) {
    chatQueue.take(chatTidyTyped((preset ?? input.value).trim()));
    if (preset == null) {
      input.value = "";
      input.dispatchEvent(new Event("input"));
    }
    return;
  }
  //: After Stop the queue is held, not sent (owner, 2026-11-11): Send from the box runs the waiting
  //: messages oldest first, what is typed going last. No turn of its own: the `finally` drains the queue.
  const resume = preset == null && chatQueue.held && chatQueue.items.length > 0;
  if (resume) {
    const typed = chatTidyTyped(input.value.trim());
    if (typed) {
      chatQueue.items.push(typed);
      input.value = "";
      input.dispatchEvent(new Event("input"));
    }
  }
  chatQueue.held = false;
  try {
    if (resume) return;
    //: The turn itself is lazy (chat-turn.js, warmed when the box takes focus).
    if (!(await ensureModule("chatTurn"))) return lazyLoadFailed();
    opts.finishing = {};
    return await chatSendTurn(preset, opts);
  } finally {
    chatQueue.finishing.delete(opts.finishing?.conv);
    chatQueue.next();
  }
}

//: Saved content may carry Plan mode's block after the words.
const followupMatches = (sent, ref) => Boolean(sent) && (sent === ref || sent.startsWith(ref));

// --- leaving a conversation while it is still answering ------------------------
// The composer is handed back to whatever is on screen while the stream keeps
// running (not an abort: the answer is saved to the thread that asked it).
//: The streaming turn: its conversation, that conversation's title when sent,
//: and the live nodes. Set once in sendChatMessage, cleared when it ends.
let chatStreaming = null;

// --- how long this answer has been coming --------------------------------------
// ("can there be an active timer on responses"): ticked by a timer so it moves
// while the model is silent, and drawn in the bubble it times, removed when
// that bubble finishes; the metadata line keeps the final duration.
let chatTimerStartedAt = 0;
//: The live counter's node, mounted inside the assistant bubble being
//: streamed. Null between turns: `paintChatTimer` is a no-op then.
let chatTimerBox = null;

function releaseChatComposer({ announce = true } = {}) {
  //: Called by every way out of a chat: the page it read is that chat's.
  chatWeb.lastUrl = null;
  releaseChatComposer.opening = null; // a new chat too is newer than one still being fetched
  chatQueue.leave?.();
  //: A file staged on the unsent message is that message's, not the next chat's (the hub, 2026-11-22:
  //: switching chats with one staged must discard it and leave no document). It was carried to the
  //: new chat and became a document on that chat's first send. It never reached the server, so
  //: dropping the chip is the whole discard.
  if (attachedDocuments.some((d) => d.file)) {
    attachedDocuments = attachedDocuments.filter((d) => !d.file);
    renderDocumentAttachments();
  }
  //: So is what a typed "yes" would answer, and what the status line says (a failure stood red under the next chat).
  if (window.chatHistoryToSend) Object.assign(chatHistoryToSend, { heldOffer: "", ran: null });
  const status = $("chat-status");
  status.textContent = "";
  status.classList.remove("error");
  if (!chatController || !chatStreaming) return;
  $("chat-messages").removeAttribute("aria-busy"); // this transcript is no longer the one streaming
  const input = $("chat-input");
  input.disabled = false;
  show("chat-send");
  hide("chat-stop");
  // The timer belongs to the composer, which has just been handed back to a
  // different conversation: leaving it ticking would time this chat's turn
  // against the next chat's empty box.
  chatTimerBox?.remove();
  chatTimerBox = null;
  $("chat-elapsed")?.classList.add("hidden"); // legacy composer slot, kept hidden
  // Once per stream, not once per switch. Reported: leaving and returning
  // repeatedly repeated the notice, and named whichever chat had just been
  // left rather than the one actually being answered. The title is the one
  // captured when the message was sent, for the same reason.
  if (announce && !chatStreaming.announced) {
    chatStreaming.announced = true;
    toast(
      `Still answering in “${chatStreaming.title}”: the reply will appear there.`
    );
  }
  //: What is on screen now is not being answered (`chatQueue.live` keeps the turn): its messages can be edited, deleted
  //: and asked again, the pill does not say "Still writing", and only coming back takes hold of that turn again.
  chatStreaming = null;
  chatController = null;
}

//: A private chat with messages asks before it is left; New chat on an empty one only crossfades (chat-private.js).
function chatLeaveHeld(retry) {
  const full = chatConv.turns.length || chatStreaming?.conv === chatConv;
  if (!chatConv.private || !(full || retry === newChatConversation)) return false;
  chatPrivateLeave(retry, full);
  return true;
}

function syncChatPrivate() {
  $("chat-private-mark").hidden = !chatConv.private;
  $("chat-private-toggle").ariaPressed = String(!!chatConv.private);
}

function newChatConversation() {
  if (chatLeaveHeld(newChatConversation)) return;
  releaseChatComposer();
  recordTabVisit("chat", "new");
  chatConv = { id: null, turns: [] };
  //: chat-list.js is lazy: a new chat from the shortcut before Chat ever opened
  //: has no list to mark (owner log, 2026-12-13: "loadConversationList.current is not a function").
  loadConversationList.current?.();
  chatPendingTitle = null;
  // A summary belongs to the conversation it summarised (§35I).
  chatSummary = null;
  renderCompressionState();
  lastChatQuestion = "";
  // A pending question belongs to the conversation that asked it, starting
  // a new one must not silently answering_agent-tag whatever gets typed first.
  chatAwaitingAgentAnswer = false;
  // batch-a.md's last item, its actual cause: `#chat-suggest` is on
  // loan to `.chat-empty` (see `openConversation`'s own long comment below)
  // whenever the pane it is leaving was itself empty with suggestions
  // already shown. A bare `replaceChildren()` throws the loaned element away
  // with the rest of `.chat-empty` rather than sending it home the way
  // `clearChatEmptyState` already knows how to; a `loadChatSuggestions()`
  // call still in flight for the *old* pane then resolves onto an id that no
  // longer exists anywhere in the document. `clearChatEmptyState` is a no-op
  // when there is no `.chat-empty` to begin with, so this costs nothing on
  // the common path (a chat that already had messages).
  clearChatEmptyState();
  $("chat-messages").replaceChildren();
  $("chat-title").textContent = "New chat";
  renderChatUsage(0);
  //: A fresh pane has no turn to measure, so the meter goes away rather than
  //: keeping the last conversation's number over an empty one.
  renderChatContextMeter(null);
  renderChatEmptyState();
  loadChatSuggestions();
  //: INBOX 34: `replaceChildren()` above fires no scroll event, so without
  //: this the jump-to-latest pill (and, before NO_SCROLL_TOP_TABS below,
  //: the reused down-arrow button) kept whatever visibility the *previous*
  //: conversation left them in, both correctly hidden on the tab's own
  //: first load but stale, and wrongly showing, the moment "+ New" was
  //: clicked from a conversation you had scrolled away in. Both controls
  //: re-check the actual (now empty) pane immediately instead of waiting
  //: for a scroll or resize that a brand-new chat may never get.
  syncChatJumpLatest();
  scrollTopUpdate?.();
  syncChatPrivate();
}

//: A deleted chat comes back with Undo (undo-1005), from all three of its
//: Deletes: the DELETE answers with the whole row (a chat is one row), and
//: `POST /conversations/restore` makes it again under its own id, pinned,
//: archived and dated as it was. `after` repaints the list it was deleted from.
function chatDeleteUndo(gone, after = () => {}) {
  if (!gone?.restore) return;
  chatQueue.end?.(gone.restore.id);
  chatWriteRecord("chatDeletedUndo", gone.restore, chatConv.id === gone.restore.id, after);
}

//: **Every chat write is on the undo bar** (CHAT_PLAN 8 row 5): the helpers
//: are chat-undo.js, fetched on the first write, out of the boot scripts.
async function promptTitle(message, initial) {
  const asked = promptDialog(message, initial);
  //: A blank title cannot be saved (the field is required, so Save says
  //: so in place), which makes "" mean one thing: Esc or Cancel, and that
  //: changes nothing, so nothing is said (AI19; it toasted "Title kept.").
  const field = document.querySelector(".prompt-card input");
  field.maxLength = 120;
  field.required = true;
  return (await asked)?.trim() || null;
}

function chatWriteRecord(name, ...args) {
  lazyScript("/js/chat-undo.js").then(() => window[name](...args));
}

//: Typing on Chat or Ask goes to the message box (type-focus.js): fetched when either page is first built.
["chat", "notes"].forEach((page) => onSurface(page, () => ensureModule("typeFocus")));
