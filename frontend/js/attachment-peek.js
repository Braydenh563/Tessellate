// A notebook card's preview in Chat (INBOX 1460), loaded on the first press
// (LAZY_MODULES.attachmentPeek in app.js), off the boot scripts' budget.
//: **The citation peek, for what a message was given.** A note, a document, a
//: mind map or a library file previews in the one panel a numbered source mark
//: opens (`openCitationPeek`, capture-ask.js), so the shell, the placing, the
//: Escape and the way back to the card are already its own. The card passes
//: its own door as `open`, which the panel's Open button and a press on the
//: preview both take. What the panel reads is fetched here: a document's
//: opening words, a map's topics in outline order, a file's extracted text;
//: when the fetch fails the panel carries the card's facts line instead.
//:
//: `item` is the card's `{kind, id, name, entry, facts}`, `door` the button
//: that was pressed (the panel points at it and hands focus back to it), and
//: `keyboard` is true when Enter or Space pressed it, so focus moves into the
//: panel as it does for a mark (capture-ask.js).
(() => {
  const THINGS = ["goal", "reminder", "bookmark", "recording", "contact"];

  function wordFor(kind) {
    return THINGS.includes(kind) ? thingKind(kind).one : { note: "note", document: "document", map: "mind map", file: "file" }[kind] || "item";
  }

  //: Its kind's tile, as a reply link's peek has (citation-peek.js `KIND_PEEK`).
  function glyphFor(kind) {
    if (THINGS.includes(kind)) return thingIcon.glyph(kind);
    const kinds = openCitationPeek.kinds;
    return (kinds[kind] || kinds[{ quiz: "document", deck: "document" }[kind]] || kinds.note)[0];
  }

  //: What its row in the pickers says, and a goal's steps; nothing for a row with no words.
  async function thingRow(item) {
    await ensureModule("libraryPick");
    const source = LIBRARY_PICK_SOURCES.find((one) => one.kind === (item.kind === "bookmark" ? "link" : item.kind));
    const rows = await (source.read ? source.read() : apiPagedList(source.path, 200, { silent: true })).catch(() => []);
    const row = rows.find((one) => one.id === item.id);
    const lines = (row ? [source.about ? source.about(row) : row.note || row.url, ...(row.items || []).map((step) => `${step.done ? "✓" : "○"} ${step.text}`)] : []).filter(Boolean);
    return lines.length ? { content: lines.join("\n"), category: thingKind(item.kind).one.replace(/^./, (c) => c.toUpperCase()) } : null;
  }

  async function attachmentPeek(item, door, open, keyboard) {
    let entry = item.entry;
    if (["document", "diagram", "quiz", "deck"].includes(item.kind)) {
      const doc = await apiJson(`/documents/${item.id}`).catch(() => null);
      entry = { content: doc?.content || "", category: "Document", created_at: doc?.created_at, edited_at: doc?.updated_at };
    }
    if (item.kind === "map") {
      const tree = await apiJson(`/whiteboard/boards/${item.id}/tree`).catch(() => null);
      const topics = [];
      const walk = (nodes) => nodes.forEach((n) => (n.text && topics.push(n.text), walk(n.children || [])));
      walk(tree?.roots || []);
      if (topics.length) entry = { content: topics.join(" · "), category: "Mind map" };
    }
    if (item.kind === "file" && Number.isInteger(item.id) && !item.store) {
      const file = await apiJson(`/files/${item.id}/text`).catch(() => null);
      if (file?.text) entry = { content: file.text.slice(0, 1200), category: "File" };
    }
    //: A goal, a reminder, a bookmark, a recording or a contact: its row as the pickers read it, and a goal's steps.
    if (THINGS.includes(item.kind)) entry = (await thingRow(item)) || entry;
    const what = wordFor(item.kind);
    closeCitationPeek();
    openCitationPeek(door, { noteId: item.id, number: "", glyph: glyphFor(item.kind), entry, title: item.name, label: item.facts || item.name, what, open }, { pinned: true });
    const panel = citationPeekState.panel;
    panel?.setAttribute("aria-label", `Preview of ${item.name}`);
    if (keyboard) panel?.querySelector(".citation-peek-preview")?.focus({ preventScroll: true });
  }

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  Object.assign(window, { attachmentPeek });
})();
