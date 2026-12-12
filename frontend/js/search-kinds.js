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
    thumb.addEventListener("error", () => thumb.remove());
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
  finderState.kinds = { thumb, kindWord, openChat };
})();
