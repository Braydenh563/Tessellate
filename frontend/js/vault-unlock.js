// vault-unlock.js: "Unlock private notes" and the guard that asks for it.
// Moved out of app.js on 2026-10-05 (the boot-script gzip budget): both run
// only after a person's click on a private note's chip or a private-note menu
// item, and `askPasswordPrompt` (lock-prompt.js), `settleLockPrompt` and the
// `lockPrompt` state they borrow load at boot, where the lock screen needs
// them. `LAZY_MODULES.vault` (app.js) stands in for both until this loads;
// `ensureVaultOpen`'s answer reaches its caller through the stand-in.

//: "Unlock private notes": the vault's key, for a session that started
//: without the password. The token is kept; only the key is loaded.
(() => {
  async function unlockPrivateNotes() {
    const opened = await askPasswordPrompt({
      title: "Unlock private notes",
      message: "Enter your password to read your private notes.",
      submitLabel: "Unlock",
      submit: (password) =>
        apiJson("/auth/unlock-vault", {
          method: "POST",
          body: JSON.stringify({ password }),
          // 401 here is "wrong password", said beside the field.
          ownsAuthErrors: true,
        }),
    });
    if (!opened) return false;
    vaultOpen = true;
    toast("Private notes unlocked.");
    await loadEntries().catch(() => {});
    return true;
  }

  //: True when the vault's key is loaded, asking for the password if not.
  async function ensureVaultOpen() {
    if (vaultOpen === true) return true;
    const info = await apiJson("/auth/account").catch(() => null);
    if (info && info.vault_open) {
      vaultOpen = true;
      return true;
    }
    return unlockPrivateNotes();
  }


  //: **The words typed and not yet saved** (INBOX 1747, row 22, owner 2026-11-11): on a
  //: lock they are sealed on the server (`PUT /kept-words`, the vault key), the fields are
  //: emptied, and the next unlock puts them back. Enumerated like `LOCK_PURGE_IDS`: a privacy
  //: boundary a reviewer reads. Settings and sign-in fields are not here (the app refills them).
  const TYPED_IDS = [
    "entry-title", "entry-content", "entry-tags", "draft-thoughts", "draft-text", "draft-instruction", "draft-tags",
    "question", "capture-bar-input", "quick-note-text", "chat-input", "chat-compress-text", "reminder-magic",
    "reminder-text", "meeting-title", "meeting-transcript", "graph-new-note-title", "graph-new-content",
    "graph-new-tags", "graph-popup-content", "graph-popup-tags", "doc-assist-question", "doc-ai-instruction",
    "doc-ai-result", "doc-replace-find", "doc-replace-with", "ocr-edit-box", "wb-import-text", "help-chat-input",
    "bookmark-url-input", "bookmark-title-input", "bookmark-group-input", "bookmark-note-input", "memory-new",
    "note-search", "ask-history-search", "chat-sidebar-search", "timeline-search", "library-search",
    "library-docs-search", "library-images-search", "bookmark-search", "web-query", "graph-search",
  ];
  //: Typed into a dialog that closes with the lock: emptied, never kept (nothing to come back to).
  const SEARCH_ONLY_IDS = ["command-palette-input", "finder-input", "palette-input", "global-find-input", "note-picker-search"];

  const EDIT_DRAFT = "note-edit-draft";
  //: Every kept copy of typed text this browser holds: each goes into the seal and off the
  //: device at a lock (L-documents-125: `doc-edit-drafts` stayed readable after Lock). A new
  //: kept-text key joins this list (tests/test_lock_seals_doc_drafts.py reads every prefs key).
  const KEPT_TEXT_KEYS = [EDIT_DRAFT, "doc-edit-drafts", "quickNoteDraft", "captureCardDraft", "diagram-drafts", "reminder-draft", "writingRoomDraft", "captureWindowDraft"];
  //: The two that can outgrow the seal (MAX_CHARS) on their own.
  const LARGE_KEYS = ["doc-edit-drafts", "diagram-drafts"];
  //: This tab's own storage outlives the lock and the load after it, so whatever holds words goes
  //: (L-general-3830: the tray's note titles, the notes filter, the last question asked). Named here
  //: is what may stay, a setting or a mark with no words in it: a new key goes until it is listed.
  const TAB_KEEPS = [
    "locked-by-hand", "mm-session-started", "screensaver-now", "aiOfflineDismissed", "embeddingToastShown",
    "shelvesOfferDismissed", "doc-focus", "doc-focus-tools", "doc-focus-sidebar",
  ];
  //: Things gathered by hand, sealed with the typed words and handed back.
  const TAB_SEALS = ["obj-tray"];
  function tabStore(work) {
    try {
      return work(sessionStorage);
    } catch {
      return undefined; // storage blocked: nothing is held there
    }
  }
  const sealedTabKeys = () => TAB_SEALS.filter((key) => (tabStore((store) => store.getItem(key)) || "[]") !== "[]");
  function dropTabWords() {
    tabStore((store) => Object.keys(store).filter((key) => !TAB_KEEPS.includes(key)).forEach((key) => store.removeItem(key)));
    document.dispatchEvent(new CustomEvent("tab-words-changed"));
  }
  const fieldsOf = (ids) => ids.map((id) => document.getElementById(id)).filter((el) => el && el.value);
  const typedFields = () => fieldsOf(TYPED_IDS);

  //: A private document's copy never stays readable behind the lock: one that could not be sealed
  //: goes, as does one whose privacy is not known (made before the flag, or not yet saved). The
  //: unlock says so (`DROPPED_NOTE`); the copies of documents that are not private stay.
  const DROPPED_NOTE = "doc-drafts-discarded";
  function dropPrivateDocDrafts() {
    let all = {};
    try {
      all = JSON.parse(prefs.get("doc-edit-drafts", "{}")) || {};
    } catch {
      all = {};
    }
    const open = Object.fromEntries(Object.entries(all).filter(([, kept]) => kept?.private === false || kept?.sealed));
    const left = Object.keys(open).length;
    if (left && left === Object.keys(all).length) return;
    if (left) prefs.set("doc-edit-drafts", JSON.stringify(open));
    else prefs.remove("doc-edit-drafts");
    prefs.set(DROPPED_NOTE, "1");
  }

  //: What is typed in an open editor joins its own kept copy or is saved, before the lock takes the session.
  async function settleOpenEdits() {
    document.dispatchEvent(new CustomEvent("typed-words-keep")); // a diagram's last keystrokes join its draft (diagram-embed.js)
    //: A board card being typed in saves on blur, and a move waits on a timer: both go up while the session can take them.
    if (document.activeElement?.closest?.("#library-view-whiteboard")) document.activeElement.blur();
    await window.wbFlushNudge?.()?.catch(() => {});
    //: Stored undo histories hold document text: they go at every lock, also when no editor loaded
    //: this session (the editor's own purge runs only with it open; L-documents-125). With the
    //: bundle in, the open document's unsaved words first join its kept copy: the purge empties the editor.
    if (typeof undoStoreClear === "function") {
      if ((await window.keepDocEditLocally?.()) === false) prefs.set(DROPPED_NOTE, "1");
      undoStoreClear();
    } else if ("indexedDB" in window) indexedDB.deleteDatabase("memorymap-undo");
    //: Kept diagram pictures hold their words as well (mermaid-draw.js, L-documents-130).
    if ("indexedDB" in window) indexedDB.deleteDatabase("memorymap-mermaid");
    await window.sealOpenNoteEdit?.();
  }

  //: Seal what is typed, then empty it. A refusal (sign-in off: nothing is private) or a failed
  //: request leaves the words where they are: losing a draft is worse than a cover that is not.
  async function keepTypedWords() {
    await settleOpenEdits();
    const found = typedFields();
    const fields = Object.fromEntries(found.map((el) => [el.id, el.value]));
    //: A private note being edited keeps its text in this browser too (`note-edit-draft`, the
    //: edit form's copy), and so does an unsaved document (`doc-edit-drafts`): both go into the
    //: same seal and off the device (INBOX 1747, row 26; L-documents-125).
    let kept = KEPT_TEXT_KEYS.filter((key) => prefs.get(key, ""));
    for (const key of kept) fields[`@${key}`] = prefs.get(key, "");
    //: The desk's words came from a private note: that goes into the seal with them, never into the browser.
    if (typeof draftFromNote !== "undefined" && draftFromNote && (fields["draft-thoughts"] || fields["draft-text"])) {
      fields["@desk-from"] = JSON.stringify({ from: draftFromNote, note: draftNoteId, label: draftNoteLabel });
    }
    const held = sealedTabKeys();
    for (const key of held) fields[`@${key}`] = tabStore((store) => store.getItem(key));
    if (!found.length && !kept.length && !held.length) return true;
    const seal = () => apiJson("/kept-words", { method: "PUT", body: JSON.stringify({ fields }), silent: true, ownsAuthErrors: true });
    try {
      await seal();
    } catch (error) {
      //: Over the seal's size cap (MAX_CHARS, a total, so parts would not fit either) with the
      //: document or diagram copies: the boxes are still sealed without them; a private document's
      //: copy is discarded (L-documents-179), the others stay where they were.
      if (error?.status !== 413 || !kept.some((key) => LARGE_KEYS.includes(key))) return false;
      if (fields["@doc-edit-drafts"]) dropPrivateDocDrafts();
      for (const key of LARGE_KEYS) delete fields[`@${key}`];
      kept = kept.filter((key) => !LARGE_KEYS.includes(key));
      if (!found.length && !kept.length && !held.length) return false;
      try {
        await seal();
      } catch {
        return false;
      }
    }
    for (const el of [...found, ...fieldsOf(SEARCH_ONLY_IDS)]) el.value = "";
    for (const key of kept) prefs.remove(key);
    if (typeof noteFormDraft !== "undefined") noteFormDraft = null;
    return true;
  }

  //: Where the desk's words came from is set before any box is refilled: a refill fires `input`, whose listener
  //: stores the desk in this browser unless it knows the words are a private note's.
  function takeDeskSource(fields, deskFree) {
    if (!fields["@desk-from"]) return;
    const refills = ["draft-thoughts", "draft-text"].some((id) => fields[id] && !document.getElementById(id)?.value);
    if (!deskFree && !refills) return;
    const desk = JSON.parse(fields["@desk-from"]);
    if (deskFree) ({ from: draftFromNote, note: draftNoteId, label: draftNoteLabel } = desk);
    else draftFromNote ||= desk.from;
    renderDraftTarget();
    saveDraftLocally(); // with a private source set, this removes any copy already stored
  }

  //: After an unlock: hand the sealed words back to fields that are still empty (never over
  //: something typed since), tell the fields, and offer the way to pick them up.
  async function restoreTypedWords() {
    const kept = await apiJson("/kept-words", { silent: true }).catch(() => null);
    const entries = Object.entries(kept?.fields || {});
    //: Only onto a desk still empty: what it says belongs to the words coming back, not to newer ones.
    const deskFree = !fieldsOf(["draft-thoughts", "draft-text"]).length;
    let back = 0;
    takeDeskSource(kept?.fields || {}, deskFree);
    for (const [id, value] of entries) {
      if (id === `@${EDIT_DRAFT}`) {
        //: Back in this browser's store; the edit form offers it beside its note (note-edit-panels.js).
        if (!prefs.has(EDIT_DRAFT)) prefs.set(EDIT_DRAFT, value);
        if (typeof offerKeptNoteEdit === "function") offerKeptNoteEdit();
        continue;
      }
      if (id.startsWith("@") && KEPT_TEXT_KEYS.includes(id.slice(1))) {
        //: A document's kept copy: back in the store, offered when that document opens
        //: (documents-kept.js `offerKeptDocEdit`); one kept since the lock is never overwritten.
        if (!prefs.has(id.slice(1))) prefs.set(id.slice(1), value);
        continue;
      }
      if (id.startsWith("@") && TAB_SEALS.includes(id.slice(1))) {
        if (!sealedTabKeys().includes(id.slice(1))) tabStore((store) => store.setItem(id.slice(1), value));
        document.dispatchEvent(new CustomEvent("tab-words-changed"));
        continue;
      }
      const el = TYPED_IDS.includes(id) ? document.getElementById(id) : null;
      if (!el || el.value) continue;
      el.value = value;
      el.dispatchEvent(new Event("input", { bubbles: true }));
      back += 1;
    }
    if (entries.length) await api("/kept-words", { method: "DELETE", silent: true }).catch(() => {});
    //: The document open at the lock opens again, now its kept copy is back to be offered (L-documents-146).
    document.dispatchEvent(new CustomEvent("typed-words-back"));
    if (prefs.has(DROPPED_NOTE)) {
      prefs.remove(DROPPED_NOTE);
      toast("Some unsaved document changes were too large to keep through the lock and were discarded.");
    }
    if (back) toast(`Your typed words are back. ${back === 1 ? "One box" : `${back} boxes`} to finish.`, false, { action: ["Where you left off", openLeftOff] });
  }

  //: "Where you left off": a menu of every page box that holds typed words, newest surface
  //: first as the tabs run, each row a jump to its box. Reached from the unlock toast, the
  //: palette and the Guide; the same list at any time, not only after a lock.
  function openLeftOff() {
    const rows = typedFields().filter((el) => el.closest(".tab-page") && !el.closest("[hidden], dialog:not([open])"));
    const items = rows.length
      ? rows.map((el) => {
          const page = el.closest(".tab-page").id.replace("tab-", "");
          const label = el.getAttribute("aria-label") || el.placeholder || el.id;
          const words = el.value.replace(/\s+/g, " ").trim();
          return { label: `ph:pencil-simple ${label}: ${words.length > 48 ? `${words.slice(0, 48)}…` : words}`, run: () => jumpToTyped(el, page) };
        })
      : [{ label: "ph:check Nothing typed and unsaved right now.", run: () => {} }];
    openMenuAtPoint(items, "Where you left off", Math.round(window.innerWidth / 2) - 120, 96);
  }

  async function jumpToTyped(el, page) {
    await switchTab(page);
    //: A box inside a sub-tab (Notes: Capture, Writing room, Ask): show that panel first.
    for (let panel = el.parentElement?.closest('[role="tabpanel"]'); panel; panel = panel.parentElement?.closest('[role="tabpanel"]')) {
      if (panel.classList.contains("hidden") && panel.getAttribute("aria-labelledby")) document.getElementById(panel.getAttribute("aria-labelledby"))?.click();
    }
    el.focus();
  }

  //: **Then the page itself goes.** Emptied lists left the words in the panels no list named (a3: seven, and an open
  //: board) and in memory (c1: 207 notes in `allEntries`; two dozen caches more). A new page holds nothing, and the
  //: address brings the same place back after the password. `locked-by-hand` tells that load to ask.
  function loadAfresh() {
    $("lock-password").readOnly = true; // typed here, it would go with the page
    sessionStorage.setItem("locked-by-hand", "1");
    location.reload();
  }

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  //: `typedWords` is the one door to the typed-words trio (one name in the shared scope, ranked row 37a).
  const typedWords = (action) => ({ keep: keepTypedWords, restore: restoreTypedWords, open: openLeftOff, afresh: loadAfresh, typed: typedFields, drop: dropTabWords })[action]();
  Object.assign(window, { unlockPrivateNotes, ensureVaultOpen, typedWords });
})();
