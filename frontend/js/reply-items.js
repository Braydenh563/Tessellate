// reply-items.js: the tables, pictures, files, figures and checklists an answer
// cites, as cards under its words (the owner, 2026-12-13: "provide a card link to
// them?? can they be shown as cards in chat responses"). The stream's `panel`
// event `items` (`ai/composer_items.panel`), the same with a model or none
// (CHAT_PLAN decision 75). Lazy, in the replyKit bundle after reply-kit.js,
// with reply-items-lazy.css: registered on `ReplyKit.panels`.
//
// Every word is set as text, never as markup; a picture's or a file's address
// is used only when it is the notebook's own (`/media/...`, `/files/...`).
(() => {
  const Kit = window.ReplyKit;
  if (!Kit) return;

  const ICON = { table: "ph:table", image: thingIcon("image"), file: thingIcon("file"), figure: "ph:flow-arrow", checklist: "ph:check-square" };
  //: The server's own-store rule (`composer_items._OWN`), read again here: a card never loads a remote address.
  const OWN = /^\/(?:media|files)\/[^\s"'<>()\\]{1,500}$/;

  function el(tag, cls, text) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text != null) node.textContent = String(text);
    return node;
  }

  function itemsTable(item) {
    const table = el("table", "reply-item-table");
    const head = el("thead");
    const row = el("tr");
    for (const cell of item.head || []) row.appendChild(el("th", "", cell));
    head.appendChild(row);
    const body = el("tbody");
    for (const cells of item.rows || []) {
      const tr = el("tr");
      for (const cell of cells) tr.appendChild(el("td", "", cell));
      body.appendChild(tr);
    }
    table.append(head, body);
    const box = el("div", "reply-item-scroll");
    box.appendChild(table);
    return box;
  }

  function itemsPicture(item) {
    if (!OWN.test(String(item.src || ""))) return el("div", "reply-item-blank", "No preview");
    const img = el("img", "reply-item-thumb");
    img.alt = item.title || item.label || "Picture";
    img.loading = "lazy";
    img.decoding = "async";
    img.src = mediaSrc(item.src);
    return img;
  }

  function itemsFile(item) {
    const box = el("div", "reply-item-file");
    const mark = el("span", "reply-item-file-icon");
    setLabel(mark, "ph:file-text");
    box.append(mark, el("span", "reply-item-file-name", item.title || "File"));
    return box;
  }

  function itemsChecks(item) {
    const list = el("ul", "reply-item-checks");
    for (const check of item.checks || []) {
      const li = el("li", check.done ? "is-done" : "");
      setLabel(li, `${check.done ? "ph:check-square" : "ph:square"} ${check.text}`);
      list.appendChild(li);
    }
    return list;
  }

  const BODY = {
    table: itemsTable,
    image: itemsPicture,
    file: itemsFile,
    figure: (item) => el("pre", "reply-item-figure", (item.lines || []).join("\n")),
    checklist: itemsChecks,
  };

  //: The rows or ticks a card leaves out, said under it ("4 rows", "2 of 5 done").
  function itemsMore(item) {
    if (item.kind === "table" && item.row_count) return `${item.row_count} ${item.row_count === 1 ? "row" : "rows"}`;
    if (item.kind === "checklist" && item.total) return `${item.done || 0} of ${item.total} done`;
    return "";
  }

  function itemsOpen(item) {
    //: In the app's own viewer, which reads PDFs and documents: a new window has no unlock, so it said
    //: "The app is locked" (the owner, 2026-12-13), and the desktop app hands it to the system browser.
    if (item.kind === "file" && OWN.test(String(item.src || ""))) {
      openLightbox([{ filename: item.title || item.passage || "File", getUrl: () => mediaSrc(item.src) }], 0);
      return;
    }
    //: A found picture (L-chat-655) has no note: it opens on its Library card, as the Open button it replaces did.
    if (Number.isInteger(item.library_id)) return ensureModule("libraryList").catch(() => {}).then(() => flashLibraryItem("file", item.library_id));
    //: Both live in capture-ask-more.js (lazy); a picture or a figure has no words to mark, so its note is flashed.
    return ensureModule("captureAskMore").then(() => (item.passage ? openNoteAtPassage(item.note_id, item.passage) : flashEntry(item.note_id)));
  }

  function itemsCard(item) {
    const card = el("article", `reply-item reply-item-${item.kind}`);
    card.dataset.itemAnchor = `${item.note_id ?? "library"}:${item.anchor}`;
    const body = (BODY[item.kind] || itemsFile)(item);
    const foot = el("div", "reply-item-foot");
    const kind = el("span", "reply-item-kind");
    setLabel(kind, `${ICON[item.kind] || "ph:file"} ${item.label || "Item"}`);
    foot.appendChild(kind);
    if (item.title && item.kind !== "file") foot.appendChild(el("span", "reply-item-title", item.title));
    const more = itemsMore(item);
    if (more) foot.appendChild(el("span", "reply-item-more muted", more));
    const open = el("button", "ghost small reply-item-open");
    open.type = "button";
    const found = Number.isInteger(item.library_id);
    open.title = item.kind === "file" ? "Open the file" : found ? "Open the picture in the Library" : `Open ${item.note || "the note"} at this ${String(item.label || "item").toLowerCase()}`;
    setLabel(open, `ph:arrow-square-out ${item.kind === "file" ? "Open file" : found ? "Open picture" : `In ${item.note || "the note"}`}`);
    open.addEventListener("click", () => itemsOpen(item));
    foot.appendChild(open);
    card.append(body, foot);
    return card;
  }

  function replyItemsPanel(event) {
    const items = (event.items || []).filter((item) => item && (Number.isInteger(item.note_id) || Number.isInteger(item.library_id)));
    if (!items.length) return null;
    const { panel } = Kit.replyPanelShell("reply-items-panel", "From your notes", "ph:squares-four");
    //: One card sits inline at its own width; several make a grid.
    const grid = el("div", items.length === 1 ? "reply-items is-single" : "reply-items");
    for (const item of items) grid.appendChild(itemsCard(item));
    panel.appendChild(grid);
    return panel;
  }

  Kit.panels = { ...(Kit.panels || {}), items: replyItemsPanel };

  // --- the documents a reply names, carded beside its notes ------------------------

  //: A document a reply names (`#/docs/N`) is carded beside its notes (the owner,
  //: 2026-12-13: "notes with a table" carded the note, never "Lecture notes").
  function replyDocId(link) {
    const id = Number(/^#\/docs\/(\d+)$/.exec(link.getAttribute("href") || "")?.[1]);
    return Number.isInteger(id) && id > 0 ? id : 0;
  }

  //: What the cards are, counted: never "The note" over a document.
  function replyCardsHead(notes, docs) {
    if (!docs) return notes === 1 ? "The note" : `${notes} notes`;
    if (!notes) return docs === 1 ? "The document" : `${docs} documents`;
    return `${nounCount(notes, "note")} and ${nounCount(docs, "document")}`;
  }

  //: The document's card: drawn at once from the link's words, then filled from
  //: the document itself (its words after the title, when it was edited).
  function replyDocCard(id, name) {
    const draw = (doc) => {
      const body = String(doc?.content || "").replace(/^\s*#\s+[^\n]*\n/, "");
      const words = body ? wordCount(plainText(body)) : 0;
      return Kit.replyCard({
        glyph: "ph-file-text", tip: "Open this document", title: doc?.title || name || "Untitled", opening: body ? plainText(body) : "",
        open: () => openDocumentFromNote(id),
        facts: ["Document", doc?.updated_at ? `edited ${relativeTime(doc.updated_at)}` : "", words ? nounCount(words, "word") : ""],
      });
    };
    const card = draw(null);
    apiJson(`/documents/${id}`).then((doc) => card.isConnected && doc && card.replaceWith(draw(doc)), () => {});
    return card;
  }

  Object.assign(Kit, { replyCardsHead, replyDocCard, replyDocId });
})();
