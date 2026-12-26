// chat-attach-late.js: functions of chat-attach.js that only lazy files call (L-general-153: boot bytes in functions nothing runs before a gesture).
// Moved out for the boot gzip budget; listed first in every bundle (lazy-entries.js, app.js) that carries one of their callers.

//: A badge whose text is a note's own words: `label` in `setLabel`'s grammar,
//: `md` rendered rather than printed (INBOX 35/40). The chip's CSS width does
//: the cutting, between whole rendered characters; only a pathological length
//: (over `length * 4`) falls back to a plain character cut.
function setNoteLabel(el, label, md, length = 40) {
  const text = String(label ?? "");
  const match = PH_LABEL.exec(text);
  const prefix = (match ? text.slice(match[0].length) : text).trim();
  const flat = flattenNoteMarkdown(md) || "(empty note)";
  const generousBudget = length * 4;
  const plain = plainText(flat) || "(empty note)";
  const holder = document.createElement("span");
  if (plain.length > generousBudget) {
    holder.textContent = `${plain.slice(0, generousBudget - 1)}…`;
  } else {
    // `compact`, so an image becomes its alt text rather than a thumbnail
    // inside a chip; `dismissible: false` for the same reason, there is no
    // room for a remove affordance on a badge.
    renderInlineMarkdown(holder, flat, null, true, { dismissible: false });
  }
  el.replaceChildren();
  if (match) {
    const icon = document.createElement("i");
    icon.className = `ph ph-${match[1]} ph-lead`;
    icon.setAttribute("aria-hidden", "true");
    holder.className = "ph-text";
    el.append(icon);
  }
  // Its own element now, not text prepended into `holder` (chat-b.md item
  // 2): the two need to survive a chip's ellipsis differently. The ordinal
  // ("1.") has to stay fully visible always, or a truncated "5. Some not…"
  // reads as "some note starting with 5", not "note five"; `flex-shrink: 0`
  // on `.note-label-prefix` is what the CSS side of that is. `holder` keeps
  // the `.ph-text` class and stays the ellipsis target every existing
  // per-chip rule (`.answer-related-chip > .ph-text` and its siblings) is
  // already keyed on, so the prefix element is additive, not a rename.
  if (prefix) {
    const prefixEl = document.createElement("span");
    prefixEl.className = "note-label-prefix";
    prefixEl.textContent = prefix;
    el.append(prefixEl);
  }
  if (match) el.append(holder);
  else el.append(...holder.childNodes);
  return el;
}

//: Chat's and Ask's trail; `open(i)` is a press on the i-th question.
function followupTrail(questions, open) {
  const nav = document.createElement("nav");
  nav.className = "chat-trail";
  nav.setAttribute("aria-label", "This question followed on from");
  const head = document.createElement("span");
  head.className = "chat-trail-head";
  setLabel(head, "ph:arrow-bend-down-right Follow-up of");
  const list = document.createElement("ol");
  list.className = "chat-trail-list";
  questions.forEach((text, i) => {
    const item = document.createElement("li");
    const link = document.createElement("button");
    link.type = "button";
    link.className = "link-button chat-trail-link";
    link.textContent = text;
    link.title = text;
    link.addEventListener("click", () => open(i, link));
    item.appendChild(link);
    list.appendChild(item);
  });
  nav.append(head, list);
  return nav;
}

//: What `askAboutSelection` (editor.js) calls. Attaching switches to the chat
//: and puts the caret in the box, because the whole gesture is "select, ask", 
//: leaving the user on the note with a chip they cannot see would be the same
//: number of clicks as before with an extra step of confusion.
function attachSelectionContext(context) {
  attachedSelection = context;
  renderSelectionAttachment();
  switchTab("chat");
  //: **Asking about a passage turns Agent on when it can run** (the owner,
  //: 2026-10-10: "it put it in the chat but I was on "ask" mode, shouldnt it
  //: have been auto put on "agent"??"). A passage is usually something to act
  //: on (rewrite it, file it, link it), which only Agent can do. With no model
  //: and no Needle, Ask answers about the attached passage from the notes, so
  //: the mode is left alone rather than set to one that cannot run.
  const switched = agentModeAvailable() && !$("tools-toggle").checked;
  if (switched) setChatMode("agent");
  const input = $("chat-input");
  if (input) {
    input.focus();
    autoGrow(input);
  }
  announce(`${context.kind === "reading" ? "Text read from" : "Selection from"} ${context.title} attached to your next message.`);
  //: One toast, not two: a caller that says its own sentence (the OCR
  //: workspace) gets `switched` back and adds the mode to it.
  if (switched && !context.quiet) toast("Agent mode is on, so Atlas can act on what you attached.");
  return switched;
}

//: The three below stage a Library file, a map or thing, and a document on the message being written; their lists and
//: how each is drawn stay in chat-attach.js, which the composer draws from.
function attachLibraryFile(id, name) {
  if (attachedFiles.some((f) => f.id === id)) return true;
  if (attachedFiles.length >= MAX_CHAT_FILES) return false;
  attachedFiles.push({ id, name: name || "File" });
  renderFileAttachments();
  announce(`Attached “${name || "file"}”. ${nounCount(attachedFiles.length, "file")} attached.`);
  return true;
}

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
