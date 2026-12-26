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
    "shelvesOfferDismissed", "doc-focus", "doc-focus-tools", "doc-focus-sidebar", "sealed-typed",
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

  function dropHistories() {
    if (typeof undoStoreClear === "function") undoStoreClear();
    else if ("indexedDB" in window) indexedDB.deleteDatabase("memorymap-undo");
    //: Kept diagram pictures hold their words as well (mermaid-draw.js, L-documents-130).
    if ("indexedDB" in window) indexedDB.deleteDatabase("memorymap-mermaid");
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
    if ((await window.keepDocEditLocally?.()) === false) prefs.set(DROPPED_NOTE, "1");
    dropHistories();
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

  // --- a tab whose session went away under it (L-general-3171) ---------------------
  //
  // Lock pressed in another tab, or a 401: the server takes nothing from this tab any more, so its words are sealed
  // here, with the key held-files.js holds in memory (made from the vault's, `/kept-words/file-key`), and the page is
  // loaded afresh as after a Lock pressed here. The boxes of this tab wait in its own `sessionStorage`; the kept
  // copies every tab shares wait in `localStorage`, so a closed tab does not take them with it.
  //
  // **What can be kept:** every box in `TYPED_IDS`, the kept copies in `KEPT_TEXT_KEYS`, the tray, an open private
  // note's or document's edit, and the one box being typed in that no list names (`@loose`, put in the Capture box).
  // **What cannot:** an answer still coming in chat, a private chat, and an object moved on a board in the last
  // moment (no server to take them, and none of it is typed words). **With no key** (an address that is not a secure
  // one, a tab open for under three seconds, a file only this window has) nothing can be sealed: the words stay in
  // this window's memory, out of every box, the page is not loaded afresh, and the lock screen says not to close it.
  const HERE = "sealed-typed"; // this tab's
  const SHARED = "sealedKept"; // every tab's, a list
  const MAPS = ["doc-edit-drafts", "diagram-drafts"]; // one copy per document or diagram: joined, never one set for the other
  let inMemory = null; // `[fields, ...]` that could not be sealed

  //: The box being typed in that no list knows: a board card, a comment, a setting. Never a password.
  function looseWords() {
    const box = document.activeElement;
    if (!box?.closest || TYPED_IDS.includes(box.id) || SEARCH_ONLY_IDS.includes(box.id) || box.type === "password") return "";
    if (box.closest("#lock-overlay, .cm-editor, #doc-title, .note-edit-box, .note-edit-title")) return ""; // each has a copy of its own
    const words = box.isContentEditable ? box.innerText : box.matches("textarea, input:not([type]), input[type=text]") ? box.value : "";
    return words.trim() ? words : "";
  }

  //: Called before the cover is up, and done with the page's boxes by the time it first waits: the cover empties them.
  async function leaveTyped() {
    const seal = window.heldFilesKeep?.sealer?.();
    const loose = looseWords();
    //: Drafts the server would have held (`holdDraft`) come here instead.
    const held = (api.heldAway = {});
    document.dispatchEvent(new CustomEvent("typed-words-keep"));
    window.keepDocEditLocally?.();
    window.sealOpenNoteEdit?.();
    const found = typedFields();
    const fields = Object.fromEntries(found.map((el) => [el.id, el.value]));
    if (loose) fields["@loose"] = loose;
    if (typeof draftFromNote !== "undefined" && draftFromNote && (fields["draft-thoughts"] || fields["draft-text"])) {
      fields["@desk-from"] = JSON.stringify({ from: draftFromNote, note: draftNoteId, label: draftNoteLabel });
    }
    for (const key of sealedTabKeys()) fields[`@${key}`] = tabStore((store) => store.getItem(key));
    const shared = Object.fromEntries(KEPT_TEXT_KEYS.filter((key) => prefs.get(key, "")).map((key) => [`@${key}`, prefs.get(key, "")]));
    for (const [key, text] of Object.entries(held)) if (text) shared[`@held:${key}`] = text;
    for (const el of [...found, ...fieldsOf(SEARCH_ONLY_IDS)]) el.value = "";
    if (typeof noteFormDraft !== "undefined") noteFormDraft = null;
    dropHistories();

    //: The words are in one of the two stores or in memory before their readable copy goes. One that will not fit
    //: (`false`) waits in memory like one that cannot be sealed.
    const store = async (words, put) => {
      if (!Object.keys(words).length) return true;
      const sealed = seal && (await seal(JSON.stringify(words)).catch(() => null));
      return Boolean(sealed && put(sealed));
    };
    const mine = await store(fields, (sealed) => tabStore((s) => (s.setItem(HERE, JSON.stringify(sealed)), true)));
    const all = await store(shared, (sealed) => prefs.setJSON(SHARED, [...prefs.json(SHARED, []), sealed]) !== false);
    inMemory = [...(mine ? [] : [fields]), ...(all ? [] : [shared])];
    for (const key of Object.keys(shared)) if (!key.startsWith("@held:")) prefs.remove(key.slice(1));
    return !inMemory.length && !window.heldFilesKeep?.onlyHere?.();
  }

  //: What this browser sealed itself, opened: `[fields, ...]`. One whose lock is still shut (a private space's) stays.
  async function takeSealed() {
    api.heldAway = null;
    const out = inMemory || [];
    inMemory = null;
    const open = async (sealed) => JSON.parse((await window.heldFilesKeep?.unseal?.(sealed).catch(() => null)) || "null");
    if (tabStore((s) => s.getItem(HERE)) || prefs.has(SHARED)) await ensureModule("heldFiles");
    const here = JSON.parse(tabStore((s) => s.getItem(HERE)) || "null");
    const mine = here && (await open(here));
    if (mine) {
      tabStore((s) => s.removeItem(HERE));
      out.push(mine);
    }
    const opened = new Map();
    for (const sealed of prefs.json(SHARED, []) || []) {
      const words = await open(sealed);
      if (words) opened.set(sealed.box, words);
    }
    if (opened.size) {
      const left = prefs.json(SHARED, []).filter((sealed) => !opened.has(sealed.box));
      if (left.length) prefs.setJSON(SHARED, left);
      else prefs.remove(SHARED);
      out.push(...opened.values());
    }
    return out;
  }

  //: Two sets of kept copies: each document's or diagram's newest.
  function joinMaps(now, back) {
    const [one, two] = [now, back].map((text) => JSON.parse(text || "{}") || {});
    for (const [id, kept] of Object.entries(two)) if (!one[id] || (kept?.at || 0) > (one[id]?.at || 0)) one[id] = kept;
    return JSON.stringify(one);
  }

  //: A private note's or document's edit goes where it would have gone: held by the server, offered when it opens.
  async function holdAgain(key, text) {
    const body = JSON.stringify({ held: { [key]: text } });
    await api("/kept-words", { method: "PUT", body, silent: true, readOnly: true, ownsAuthErrors: true, headers: key.endsWith(":new") ? {} : { "X-Workspace-ID": SPACE_ALL } });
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
  //: This tab's own first: another tab's set may be for the same box.
  //: One at a time: the lock card and a page that opened by itself (kept-words.js) may both ask.
  let restoring = null;
  const restoreTypedWords = () => (restoring ||= bringBack().finally(() => (restoring = null)));

  async function bringBack() {
    let back = 0;
    for (const fields of await takeSealed()) back += (await putBack(fields)).back;
    const kept = await apiJson("/kept-words", { silent: true }).catch(() => null);
    const fields = kept?.fields || {};
    if (Object.keys(fields).length) {
      const { back: more, left } = await putBack(fields);
      back += more;
      //: Words whose box is in use wait for the next unlock: they may be another tab's.
      const waits = Object.keys(left).length;
      await api("/kept-words", waits ? { method: "PUT", body: JSON.stringify({ fields: left }), silent: true } : { method: "DELETE", silent: true }).catch(() => {});
    }
    //: The document open at the lock opens again, now its kept copy is back to be offered (L-documents-146).
    document.dispatchEvent(new CustomEvent("typed-words-back"));
    if (prefs.has(DROPPED_NOTE)) {
      prefs.remove(DROPPED_NOTE);
      toast("Some unsaved document changes were too large to keep through the lock and were discarded.");
    }
    if (back) toast(`Your typed words are back. ${back === 1 ? "One box" : `${back} boxes`} to finish.`, false, { action: ["Where you left off", openLeftOff] });
  }

  //: One set of words into its boxes and stores: how many boxes were filled, and what is `left` because its box holds
  //: other words.
  async function putBack(fields) {
    const entries = Object.entries(fields);
    const left = {};
    //: Only onto a desk still empty: what it says belongs to the words coming back, not to newer ones.
    const deskFree = !fieldsOf(["draft-thoughts", "draft-text"]).length;
    let back = 0;
    takeDeskSource(fields, deskFree);
    for (const [id, value] of entries) {
      if (id.startsWith("@held:")) {
        await holdAgain(id.slice(6), value).catch(() => (left[id] = value));
        continue;
      }
      if (id.startsWith("@") && MAPS.includes(id.slice(1))) {
        prefs.set(id.slice(1), joinMaps(prefs.get(id.slice(1), ""), value));
        continue;
      }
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
      if (el?.value && el.value !== value) left[id] = value;
      if (!el || el.value) continue;
      el.value = value;
      el.dispatchEvent(new Event("input", { bubbles: true }));
      back += 1;
    }
    //: Their own box is gone with the page (a card, a comment): under whatever the Capture box holds, and private,
    //: since what they were part of may have been.
    const box = fields["@loose"] && $("entry-content");
    if (box) {
      prefs.set("captureDraftPrivate", true);
      createNoteSafely.lock?.sync($("entry-private"), true);
      box.value = [box.value, fields["@loose"]].filter(Boolean).join("\n\n");
      box.dispatchEvent(new Event("input", { bubbles: true }));
      toast("What you were typing when the notebook locked is in the Capture box, marked private.", false, { action: ["Where you left off", openLeftOff] });
    }
    return { back, left };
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
  const typedWords = (action) => ({ keep: keepTypedWords, restore: restoreTypedWords, open: openLeftOff, afresh: loadAfresh, typed: typedFields,
    drop: dropTabWords, leave: leaveTyped })[action]();
  Object.assign(window, { unlockPrivateNotes, ensureVaultOpen, typedWords });
})();
