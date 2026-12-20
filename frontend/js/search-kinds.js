// search-kinds.js: the Find anything helpers for the kinds beyond notes (L-general-177 to 179): a picture's
// thumbnail, the kind chip's word, and the chat opener, read through `finderState.kinds`. Split out of search.js (the 800-line bar, LEDGER L624);
// the `search` bundle loads it after search.js, which calls these at run time.

(() => {
  //: A picture shows itself (L-general-178): the route sends `thumb` for images only.
  function thumb(hit) {
    const thumb = document.createElement("img");
    thumb.className = "finder-row-thumb";
    thumb.src = mediaSrc(hit.thumb);
    thumb.alt = "";
    thumb.loading = "lazy";
    thumb.addEventListener("error", async () => (await keptAsLockedPicture(thumb)) || thumb.remove());
    return thumb;
  }

  //: The kind chip's word: the row's own ("Spreadsheet", "PDF", "Python") when the route sent one,
  //: else the kind's, capitalised; "" for a kind the box does not know.
  function kindWord(hit, names) {
    const kind = names[hit.kind];
    if (!kind) return "";
    return hit.type || kind.one.charAt(0).toUpperCase() + kind.one.slice(1);
  }

  //: The chat opener: an Ask turn where a live answer renders, the Ask section of Notes (`viewAskHistoryTurn`,
  //: ask-history.js); a chat in Chat.
  function openChat(hit) {
    if (hit.source === "ask_turns") {
      switchTab("notes");
      showNotesSection("ask");
      viewAskHistoryTurn(hit.id);
    } else {
      //: L562: the index holds one row per chat, so the hit cannot say which turn matched. The chat opens, then
      //: the first bubble holding a typed word is rung and scrolled to (`flashRevealed`), as a note hit marks its words.
      switchTab("chat");
      openConversation(hit.id).then(() => {
        const terms = finderState.terms().map((term) => term.toLowerCase());
        const bubbles = [...(document.getElementById("chat-messages")?.children || [])];
        const turn = terms.length && bubbles.find((bubble) => terms.some((term) => (bubble.textContent || "").toLowerCase().includes(term)));
        if (turn) flashRevealed(turn);
      });
    }
  }
  //: A saved snippet opens on the snippet (L-general-184): its name, language and code in a dialog, read from the
  //: snippets list by id, not only the Library tab. A snippet binned since falls back to the Library.
  async function openSnippet(hit) {
    let item = null;
    try {
      item = (await apiJson("/code-snippets?limit=2000", { silent: true })).items.find((row) => row.id === hit.id);
    } catch { /* the Library is the fallback */ }
    if (!item) return switchTab("library");
    await ensureModule("libraryList");
    return showDetailDialog(`${item.name} (${item.payload?.language || "txt"})`, item.payload?.code || "");
  }

  //: A saved search runs in Find anything again; a saved filter narrows the Notes list, as its chip there does (L-general-183).
  function openView(hit) {
    if (hit.source === "saved_finds") return openFinder(hit.snippet, { kind: "" });
    switchTab("notes");
    showNotesSection("browse");
    $("note-search").value = hit.snippet;
    noteSearch = hit.snippet;
    renderEntries();
    return refreshNoteSearchWhy();
  }

  //: The empty-results offer to drop the kind chip and search every kind (moved from search.js, the line bar).
  function kindOffer() {
    if (!finderKind) return null;
    return {
      label: "ph:funnel-simple Search every kind",
      run: () => {
        finderKind = "";
        finderSearch();
      },
    };
  }

  //: **What a row drags as** (the owner 2026-12-13, "why can I drag files in the find anything but nothing else"): the
  //: `kind:id` a drop target knows (`OBJ_KINDS`, obj-ref.js), so every kind the app can take a drop of carries the one
  //: handle the Library's cards do. A code file, a study set and a meeting are a document and a note; a snippet, a chat,
  //: an action, a saved search and the rest have no drop, so they carry nothing.
  const DRAG_AS = { note: "note", document: "document", diagram: "diagram", board: "board", map: "map", image: "image", file: "file", code: "document", study: "document", meeting: "note" };
  //: A picture or a file drags as the table its id is in (L-general-552), as it opens (L-general-551): an attachment and an
  //: upload can share id 1, and an upload that is no picture has no card to drop.
  const DRAG_SOURCE = { attachments: "file", attachment_images: "file", media_images: "image", media: null };
  function dragKey(hit) {
    let kind = hit.source === "snippets" ? null : DRAG_AS[hit.kind];
    if ((kind === "image" || kind === "file") && Object.hasOwn(DRAG_SOURCE, hit.source)) kind = DRAG_SOURCE[hit.source];
    return kind && hit.id != null ? `${kind}:${hit.id}` : null;
  }

  //: **A file or a picture opens its own item** (L-general-551): an attachment and an upload can both be id 1, so the
  //: hit's index source picks the table (router.js `routeHashFor`), read as a reply's link is (citation-peek.js
  //: `kindLibraryItem`). An upload that is no picture has no card, so the Library opens; a row with no source (a turn
  //: saved before rows named one) keeps the card flash.
  function openUpload(hit) {
    const address = routeHashFor(hit.kind, hit.id, hit.source);
    if (!address) return hit.source ? switchTab("library") : flashLibraryItem(hit.kind, hit.id);
    return ensureModule("replyKit").then(() => openCitationPeek.openAddress(address));
  }

  //: The row's two-line preview, or null when it has nothing beyond the title. Opens without the row's own title,
  //: printed twice otherwise (L-chat-959). Moved here whole from `finderRender` (search.js), which calls it.
  function snippetLine(hit) {
    let own = hit.snippet || "";
    while (hit.title && own.startsWith(hit.title)) own = own.slice(hit.title.length).replace(/^[\s.:\-\u2013\u2014]+/, "");
    if (!own || hit.snippet === hit.title) return null;
    const snippet = document.createElement("span");
    snippet.className = "finder-row-snippet muted";
    //: **Rendered, not printed** (reported: "in the universal search, inline md isnt rendered or handled"): `textContent`
    //: on a note's text prints its asterisks. `compact`, as this is a two-line preview; wiki links are unwrapped first
    //: because `renderInlineMarkdown` is inline-only. Block markers go too (a heading's `##` lands mid-line in a snippet).
    renderInlineMarkdown(
      snippet,
      own
        .slice(0, 200)
        .replace(/\[\[([^[\]]{1,120})\]\]/g, "$1")
        .replace(/(^|\s)#{1,6}\s+/g, "$1")
        .replace(/(^|\s)>\s+/g, "$1"),
      null,
      true
    );
    return snippet;
  }

  finderState.kinds = { snippetLine, thumb, kindWord, openChat, openSnippet, openView, kindOffer, dragKey, openUpload };
})();
