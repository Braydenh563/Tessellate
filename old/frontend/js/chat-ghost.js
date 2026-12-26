// chat-ghost.js: grey ghost text in the chat box, the capture bar, the capture card's body and
// the quick note (decision 69, L-chat-141, L-chat-156), preloaded with the quickNote bundle. No model, nothing fetched: tags, titles and recent
// searches; Tab or Right takes it, typing or Escape drops it ("Suggest as you type").
(() => {
  const CHAT_GHOST_MIN = 3;
  const chatGhost = { input: null, el: null, rest: "", measure: null, offered: 0, taken: 0 };

  //: The first candidate that continues the last word wins: tags, titles, searches.
  function chatGhostPool() {
    const entries = typeof allEntries !== "undefined" && Array.isArray(allEntries) ? allEntries : [];
    const tags = new Set();
    const titles = new Set();
    for (const entry of entries) {
      if (!entry || entry.is_private || entry.deleted_at || entry.archived_at) continue;
      for (const tag of entry.tags || []) tags.add(String(tag));
      if (entry.title) titles.add(String(entry.title).trim());
    }
    const recent = typeof searchRecent !== "undefined" ? searchRecent.load("notes") : [];
    return [...tags, ...titles, ...recent].filter(Boolean);
  }

  //: The rest of the word (or of the title) the draft ends in, "" when none. Only
  //: a one-line draft that ends in a letter is completed; a code fence or a
  //: password-shaped line never is.
  function chatGhostRest(text, pool) {
    if (!text || /\n/.test(text) || /`/.test(text) || !/[\p{L}\p{N}]$/u.test(text)) return "";
    const lower = text.toLowerCase();
    const word = /([\p{L}\p{N}'-]+)$/u.exec(lower)?.[1] || "";
    if (word.length < CHAT_GHOST_MIN) return "";
    //: The tails of the draft that start at a word, longest first, so a title of
    //: two words is continued from its first word.
    const tails = [...lower.matchAll(/(?<=^|\s)\S/g)].map((m) => lower.slice(m.index));
    for (const tail of tails) {
      const hit = pool.find((label) => label.length > tail.length && label.toLowerCase().startsWith(tail));
      if (hit) return hit.slice(tail.length);
    }
    return "";
  }

  //: The boxes that complete. The ghost sits inside a dialog or the capture card when the box is in
  //: one: a modal's top layer hides a span appended to the body (measured, L-chat-156).
  const CHAT_GHOST_BOXES = "#chat-input, #quick-note-text, #capture-card-body, .capture-bar-input";

  function chatGhostHide() {
    chatGhost.rest = "";
    //: Only when it is shown: a keystroke that offers nothing writes nothing (L-chat-534).
    if (chatGhost.el && !chatGhost.el.classList.contains("hidden")) chatGhost.el.classList.add("hidden");
  }

  function chatGhostPlace() {
    const { input, el } = chatGhost;
    if (!input || !el) return;
    const typed = input.value;
    const atEnd = input.selectionStart === typed.length && input.selectionEnd === typed.length;
    const enabled = prefs.get("searchSuggest", "on") !== "off";
    chatGhost.rest = enabled && atEnd && document.activeElement === input ? chatGhostRest(typed, chatGhostPool()) : "";
    if (!chatGhost.rest) return chatGhostHide();
    const style = getComputedStyle(input);
    chatGhost.measure = chatGhost.measure || document.createElement("canvas").getContext("2d");
    chatGhost.measure.font = `${style.fontStyle} ${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
    const rect = input.getBoundingClientRect();
    const left = rect.left + parseFloat(style.borderLeftWidth) + parseFloat(style.paddingLeft) + chatGhost.measure.measureText(typed).width - input.scrollLeft;
    const right = rect.right - parseFloat(style.borderRightWidth) - parseFloat(style.paddingRight);
    //: A draft that already wrapped has no single line to continue.
    if (left >= right - 4 || input.scrollHeight > input.clientHeight + 2) return chatGhostHide();
    el.textContent = chatGhost.rest;
    el.style.font = style.font;
    el.style.letterSpacing = style.letterSpacing;
    el.style.left = `${left}px`;
    el.style.top = `${rect.top + parseFloat(style.borderTopWidth) + parseFloat(style.paddingTop)}px`;
    el.style.maxWidth = `${right - left}px`;
    el.classList.remove("hidden");
    chatGhost.offered += 1;
  }

  function chatGhostAccept(event) {
    if (!chatGhost.rest) return;
    event.preventDefault();
    const input = chatGhost.input;
    input.value += chatGhost.rest;
    input.dispatchEvent(new Event("input", { bubbles: true }));
    chatGhost.taken += 1;
    //: The accept rate is kept on this device only (decision 69's measure).
    prefs.set("chatGhostTally", JSON.stringify({ offered: chatGhost.offered, taken: chatGhost.taken }));
    chatGhostHide();
  }

  function openChatGhost(input) {
    if (chatGhost.input === input) return chatGhostPlace();
    chatGhost.el?.remove();
    chatGhost.input = input;
    chatGhost.el = document.createElement("span");
    chatGhost.el.className = "search-suggest-ghost chat-ghost hidden";
    chatGhost.el.setAttribute("aria-hidden", "true");
    (input.closest("dialog, .capture-card") || document.body).append(chatGhost.el);
    if (input.dataset.ghostWired) return chatGhostPlace();
    input.dataset.ghostWired = "1";
    //: A box that is not the open one has no ghost to place, so its listeners ignore it.
    const mine = (fn) => (event) => chatGhost.input === input && fn(event);
    input.addEventListener("input", mine(chatGhostPlace));
    input.addEventListener("click", mine(chatGhostPlace));
    input.addEventListener("blur", mine(chatGhostHide));
    input.addEventListener("keydown", mine((event) => {
      //: Enter sends and the box empties without an `input` event, so the word stood over an empty box until the next blur.
      if (event.key === "Enter") return chatGhostHide();
      if (event.shiftKey || event.ctrlKey || event.metaKey || event.altKey) return;
      if (event.key === "Tab" || event.key === "ArrowRight") chatGhostAccept(event);
      else if (event.key === "Escape" && chatGhost.rest) {
        event.stopPropagation();
        chatGhostHide();
      }
    }), true);
    chatGhostPlace();
  }

  //: No exports: the module opens itself on the box's focus (preloaded with the quickNote bundle, app.js).
  document.addEventListener("focusin", (event) => {
    if (event.target.matches?.(CHAT_GHOST_BOXES)) openChatGhost(event.target);
  });
  if (document.activeElement?.matches?.(CHAT_GHOST_BOXES)) openChatGhost(document.activeElement);
  //: The stepped panel for a bare /made, /edited or /list (L-chat-1110) rides this bundle's load, so app.js's capped list stays as it was.
  window.lazyScript?.("/js/chat-steps.js")?.catch(() => {});
  if (typeof window.__chatGhostTest === "object") window.__chatGhostTest.rest = chatGhostRest;
})();
