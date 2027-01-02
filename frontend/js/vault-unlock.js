// vault-unlock.js: "Unlock private notes" and the guard that asks for it.
// Moved out of app.js on 2026-10-05 (the boot-script gzip budget): both run
// only after a person's click on a private note's chip or a private-note menu
// item, and `askPasswordPrompt` (lock-prompt.js), `settleLockPrompt` and the
// `lockPrompt` state they borrow load at boot, where the lock screen needs
// them. `LAZY_MODULES.vault` (lazy-entries.js) stands in for both until this loads;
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
    document.dispatchEvent(new CustomEvent("private-notes-open")); // a hidden answer in the open chat (chat-list.js)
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
  const SEARCH_ONLY_IDS = ["command-palette-input", "finder-input", "global-find-input", "note-picker-search"];

  const EDIT_DRAFT = "note-edit-draft";
  //: Every kept copy of typed text this browser holds: each goes into the seal and off the
  //: device at a lock (L-documents-125: `doc-edit-drafts` stayed readable after Lock). A new
  //: kept-text key joins this list (tests/test_lock_seals_doc_drafts.py reads every prefs key).
  const KEPT_TEXT_KEYS = [EDIT_DRAFT, "doc-edit-drafts", "quickNoteDraft", "captureCardDraft", "diagram-drafts", "reminder-draft", "reminder-edits", "writingRoomDraft", "captureWindowDraft"];
  //: The two that can outgrow the seal (MAX_CHARS) on their own.
  const LARGE_KEYS = ["doc-edit-drafts", "diagram-drafts"];
  //: This tab's own storage outlives the lock and the load after it, so whatever holds words goes
  //: (L-general-3830: the tray's note titles, the notes filter, the last question asked). Named here
  //: is what may stay, a setting or a mark with no words in it: a new key goes until it is listed.
  const TAB_KEEPS = ["design-new", 
    "locked-by-hand", "mm-session-started", "screensaver-now", "aiOfflineDismissed", "embeddingToastShown",
    "shelvesOfferDismissed", "update-ask-hidden", "doc-focus", "doc-focus-tools", "doc-focus-sidebar", "sealed-typed",
    "wb-outbox", // sealed board changes of a page from before (whiteboard-instances.js `fromTab`)
    "chat-open", // the open chat's number, never a private one's
    "meeting-tab", // a random mark, by which this tab finds its own unsent meeting again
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
  //: What only goes along with words, and is none itself: where the desk's came from, and that the Capture box was private.
  //: `@space`: the server's word that a lock in a private space sealed them (routes_kept_words.py).
  //: `@in`: the private space they were typed in, which is the only one they come back in.
  const BESIDE = ["@desk-from", "@shut", "@space", "@in"];
  const SHUT_EDITS = "@shut-edits"; // the edits of a private space's reminders: they come back by themselves
  const asksFor = (id) => id !== SHUT_EDITS && !BESIDE.includes(id);
  function fieldWords(found) {
    const fields = Object.fromEntries(found.map((el) => [el.id, el.value]));
    //: The desk's words came from a private note: that goes into the seal with them, never into the browser.
    if (typeof draftFromNote !== "undefined" && draftFromNote && (fields["draft-thoughts"] || fields["draft-text"])) {
      fields["@desk-from"] = JSON.stringify({ from: draftFromNote, note: draftNoteId, label: draftNoteLabel, hash: draftNoteHash });
    }
    if (fields["entry-content"] && globalThis.noteBoxPrivate?.($("entry-private"), "captureDraftPrivate")) fields["@shut"] = "1";
    return fields;
  }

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
    locks += 1;
    await settleOpenEdits();
    if (!(await sealMemory())) return false; // the page goes after this, and they with it
    const found = typedFields();
    const fields = fieldWords(found);
    //: A private note being edited keeps its text in this browser too (`note-edit-draft`, the
    //: edit form's copy), and so does an unsaved document (`doc-edit-drafts`): both go into the
    //: same seal and off the device (INBOX 1747, row 26; L-documents-125).
    let kept = KEPT_TEXT_KEYS.filter((key) => prefs.get(key, ""));
    for (const key of kept) fields[`@${key}`] = prefs.get(key, "");
    const held = sealedTabKeys();
    for (const key of held) fields[`@${key}`] = tabStore((store) => store.getItem(key));
    const boards = (await window.wbInstances?.outbox.settled()) ?? true; // a board change in this window alone: no fresh page
    if (!found.length && !kept.length && !held.length) return boards;
    if (inPrivate()) fields["@in"] = activeSpaceId();
    const seal = () => apiJson("/kept-words", { method: "PUT", body: JSON.stringify({ fields, add: true }), silent: true, ownsAuthErrors: true });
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
    return boards;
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
  // **What cannot:** an answer still coming in chat, a private chat, and a picture put on a board in the last
  // moment (no server to take them, and none of it is typed words). **With no key** (an address that is not a secure
  // one, a tab open for under three seconds, a file only this window has) nothing can be sealed: the words stay in
  // this window's memory, out of every box, the page is not loaded afresh, and the lock screen says not to close it.
  //
  // **A seal goes only when every word in it is back**, in its box or its store. One lock, one seal: each of the two
  // stores is a list, so a lock never writes over the seal of an earlier one. Words whose box holds others stay sealed,
  // are said, and wait in "Where you left off", which adds them to the box.
  const HERE = "sealed-typed"; // this tab's
  const SHARED = "sealedKept"; // every tab's
  const MAPS = ["doc-edit-drafts", "diagram-drafts", "reminder-edits"]; // one copy per document, diagram or reminder: joined, never one set for the other
  let aways = null; // words given to seal from other files: a lock and a restore wait for them
  let waiting = []; // `[{ at, sealed, words }]` not back yet; one with no `at` could not be sealed and is here alone

  const sealsAt = (at) => [].concat(JSON.parse((at === HERE ? tabStore((s) => s.getItem(HERE)) : prefs.get(SHARED, "")) || "[]"));
  //: False when the store is full or blocked: what it held is then there still.
  function setSeals(at, list) {
    if (at === SHARED) return list.length ? prefs.setJSON(SHARED, list) !== false : (prefs.remove(SHARED), true);
    return Boolean(tabStore((s) => (list.length ? s.setItem(HERE, JSON.stringify(list)) : s.removeItem(HERE), true)));
  }

  //: Words sealed into a store, in the place of the seal they came from (`old`) if it had one. Null when they cannot be.
  async function stow(words, at, seal, old) {
    const sealed = seal && (await seal(JSON.stringify(words)).catch(() => null));
    if (!sealed) return null;
    const list = sealsAt(at);
    const place = old ? list.findIndex((one) => one.box === old.box) : -1;
    place < 0 ? list.push(sealed) : (list[place] = sealed);
    return setSeals(at, list) ? sealed : null;
  }

  //: Words that wait in memory alone, sealed as soon as there is a key, under the lock of the space they were typed in.
  async function sealMemory(seal) {
    await aways;
    for (const set of waiting) {
      if (set.at) continue;
      set.sealed = await stow(set.words, HERE, seal || window.heldFilesKeep?.sealer?.(set.scope));
      if (set.sealed) set.at = HERE;
    }
    return waiting.every((set) => set.at);
  }

  //: What putting a set back left over: its seal goes, or is made again of what still waits. With no key to make it, the
  //: old one stays whole: words that come twice, not words that never do.
  async function settle(set, left) {
    const same = Object.keys(left).length === Object.keys(set.words).length;
    set.words = left;
    if (same && set.at) return;
    if (!Object.keys(left).length) {
      if (set.at) setSeals(set.at, sealsAt(set.at).filter((one) => one.box !== set.sealed.box));
      return;
    }
    if (!set.at) return void (await sealMemory());
    set.sealed = (await stow(left, set.at, window.heldFilesKeep?.sealer?.(set.sealed.scope), set.sealed)) || set.sealed;
  }

  //: The box being typed in that no list knows: a board card, a comment, a setting. Never a password.
  function looseWords() {
    const box = document.activeElement;
    if (!box?.closest || TYPED_IDS.includes(box.id) || SEARCH_ONLY_IDS.includes(box.id) || box.type === "password") return "";
    if (box.closest("#lock-overlay, .cm-editor, #doc-title, .note-edit-box, .note-edit-title")) return ""; // each has a copy of its own
    const words = box.isContentEditable ? box.innerText : box.matches("textarea, input:not([type]), input[type=text]") ? box.value : "";
    return words.trim() ? words : "";
  }

  //: Counted at every lock and before the page goes: words on their way back (`bringBack`) stop there and stay sealed.
  //: They went into the boxes behind the lock screen, and their seal was deleted with the page about to be loaded afresh.
  let locks = 0;
  let leaving = null; // the sealing under way: an unlock in the middle of it waits, or it would find no seal to open
  const leaveTyped = () => (leaving = sealTyped());

  // --- what is typed in a private space stays there ----------------------------------
  //
  // A question or a draft typed in one stood in the same box of the next space, and a lock there sealed it with that
  // space's words and gave it back to it (the security read of 2026-12-27). On the way out, and when the private spaces
  // shut, each box typed in since the space was entered is sealed under their own lock and emptied. It is given back in a
  // private space alone. What was brought in from an ordinary space, and not typed on, stays in its box.
  const inPrivate = () => Boolean(spacesCache.find((space) => space.id === activeSpaceId())?.is_private);
  //: Whether a set may come back, or be shown, in the space open now.
  //: One lock is every private space's, so the words say which is theirs; of one that is gone, any of the others.
  function mayShow({ sealed, scope, words = {} }) {
    if (!inPrivate()) return (sealed?.scope || scope) !== "space" && !words["@space"];
    const theirs = words["@in"];
    return !theirs || theirs === activeSpaceId() || !spacesCache.some((space) => space.id === theirs && space.is_private);
  }
  //: These keep their own words by space: the note boxes and the chat's (kept-words.js, chat-list.js).
  const BY_SPACE = ["entry-content", "entry-title", "entry-tags", "quick-note-text", "chat-input"];
  const DESK = ["draft-thoughts", "draft-text", "draft-tags"]; // one draft with its sources and versions
  const desk = () => (document.getElementById("draft-text") ? JSON.stringify(saveDraftLocally(1)) : "");
  const deskSays = (text) => wordsIn(text || "{}").length > 0 || /"(sources|versions)":\[\{/.test(text);
  const typedHere = () => [...typedFields(), ...fieldsOf(SEARCH_ONLY_IDS)].filter((el) => !BY_SPACE.includes(el.id) && !DESK.includes(el.id));
  let brought = { desk: "", boxes: {} };
  const bring = () => (brought = { desk: desk(), boxes: Object.fromEntries(typedHere().map((el) => [el.id, el.value])) });

  async function leaveSpace() {
    const from = activeSpaceId();
    const found = typedHere().filter((el) => el.value !== brought.boxes[el.id]);
    const words = Object.fromEntries(found.filter((el) => TYPED_IDS.includes(el.id)).map((el) => [el.id, el.value]));
    const drafted = desk();
    if (drafted !== brought.desk && deskSays(drafted)) words["@desk"] = drafted;
    locks += 1; // words on their way back into these boxes stop there
    for (const el of found) {
      el.value = "";
      el.dispatchEvent(new Event("input", { bubbles: true })); // a list filtered by it is whole again
    }
    if (words["@desk"]) setDesk();
    bring();
    if (!Object.keys(words).length) return;
    words["@in"] = from;
    const sealed = await keepAway(words);
    if (sealed && words["@desk"] && !deskSays(desk())) saveDraftLocally(); // the copy the server held of it goes
  }
  //: Sealed for the private spaces; with no key they are in this window's memory, out of every box, until there is one.
  async function keepAway(words) {
    const keep = window.heldFilesKeep;
    const seal = keep?.sealer?.("space") || (keep && ((text) => keep.seal(text, "space")));
    if (await stow(words, SHARED, seal)) return true;
    waiting.push({ words, scope: "space" });
    toast("What you typed in a private space could not be kept on this device. It is in this window only: keep it open.");
    return false;
  }
  //: Only now and then is there anything to do, and `leaving` holds an unlock's restore back until it is sealed.
  const leaveIfPrivate = () => inPrivate() && (leaving = Promise.allSettled([leaving, leaveSpace()]));
  document.addEventListener("spaceleave", leaveIfPrivate);
  document.addEventListener("private-spaces-closed", leaveIfPrivate, true); // first: the key goes at this too (held-files.js)
  document.addEventListener("spacechange", () => {
    if (inPrivate()) bring();
    const cut = restoring; // what it asked for in the last space is refused (`api.epoch`): asked again
    if (cut) (locks += 1), (restoring = null);
    if (cut || waiting.length || sealsAt(HERE).length || sealsAt(SHARED).length) restoreTypedWords();
  });

  //: Called before the cover is up, and done with the page's boxes by the time it first waits: the cover empties them.
  async function sealTyped() {
    locks += 1;
    const seal = window.heldFilesKeep?.sealer?.(), scope = window.heldFilesKeep?.here?.();
    const loose = looseWords();
    //: Drafts the server would have held (`holdDraft`) come here instead.
    const held = (api.heldAway = {});
    document.dispatchEvent(new CustomEvent("typed-words-keep"));
    window.keepDocEditLocally?.();
    window.sealOpenNoteEdit?.();
    const found = typedFields();
    const fields = fieldWords(found);
    if (loose) fields["@loose"] = loose;
    for (const key of sealedTabKeys()) fields[`@${key}`] = tabStore((store) => store.getItem(key));
    const shared = Object.fromEntries(KEPT_TEXT_KEYS.filter((key) => prefs.get(key, "")).map((key) => [`@${key}`, prefs.get(key, "")]));
    for (const [key, text] of Object.entries(held)) if (text) shared[`@held:${key}`] = text;
    for (const el of [...found, ...fieldsOf(SEARCH_ONLY_IDS)]) el.value = "";
    if (typeof noteFormDraft !== "undefined") noteFormDraft = null;
    dropHistories();

    //: The words are in one of the two stores or in memory before their readable copy goes. One that will not fit
    //: waits in memory like one that cannot be sealed. Of what waited already, the sealed is let go here.
    waiting = waiting.filter((set) => !set.at);
    const from = inPrivate() && { "@in": activeSpaceId() };
    for (const [at, words] of [[HERE, fields], [SHARED, shared]].filter(([, words]) => Object.keys(words).length)) {
      if (!(await stow(Object.assign(words, from), at, seal))) waiting.push({ words, scope });
    }
    for (const key of KEPT_TEXT_KEYS) if (shared[`@${key}`]) prefs.remove(key);
    return (await sealMemory()) && !window.heldFilesKeep?.onlyHere?.() && ((await window.wbInstances?.outbox.settled()) ?? true);
  }

  //: What this browser sealed itself, opened, and still where it was. One whose lock is still shut (a private space's) stays.
  //: `late`: some did not open because there is no key yet, not because it is another lock's.
  async function takeSealed() {
    api.heldAway = null;
    const sets = waiting.filter((set) => !set.at && mayShow(set));
    if (sealsAt(HERE).length || sealsAt(SHARED).length) await ensureModule("heldFiles");
    for (const at of [HERE, SHARED]) {
      for (const sealed of sealsAt(at)) {
        if (!mayShow({ sealed })) continue; // a private space's, for when one is open
        const words = JSON.parse((await window.heldFilesKeep?.unseal?.(sealed).catch(() => null)) || "null");
        if (words && !mayShow({ sealed, words })) continue; // another private space's
        if (words) sets.push({ at, sealed, words });
        else if (sealed.scope !== "space" && !window.heldFilesKeep?.sealer?.("vault")) sets.late = true;
      }
    }
    //: The stores first: a box refilled writes its own kept copy, and would be in the way of the one coming back.
    const boxes = (set) => Object.keys(set.words).some((id) => !id.startsWith("@"));
    return sets.sort((a, b) => boxes(a) - boxes(b));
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
    if (deskFree) ({ from: draftFromNote, note: draftNoteId, label: draftNoteLabel, hash: draftNoteHash = null } = desk);
    else draftFromNote ||= desk.from;
    renderDraftTarget();
    saveDraftLocally(); // with a private source set, this removes any copy already stored
  }

  //: After an unlock: hand the sealed words back to fields that are still empty (never over
  //: something typed since), tell the fields, and offer the way to pick them up.
  //: This tab's own first: another tab's set may be for the same box.
  //: One at a time: the lock card and a page that opened by itself (kept-words.js) may both ask.
  //: One from before a lock ends first, with nothing moved, and the words are then brought back by the next.
  let restoring = null;
  function restoreTypedWords() {
    if (restoring?.at === locks) return restoring.done;
    const mine = { at: locks };
    mine.done = Promise.allSettled([leaving, aways, restoring?.done]).then(() => bringBack(mine.at)).finally(() => {
      if (restoring === mine) restoring = null;
    });
    return (restoring = mine).done;
  }

  //: The key or the server did not answer (busy, or starting): asked again, at longer and longer waits, then said.
  const ASKS = 6;
  let asked = 0;
  function askLater(turn) {
    if (asked >= ASKS) return void ((asked = 0), toast("What you typed before the lock is still sealed: its key did not come. Reload the page to try again.", "info"));
    setTimeout(() => turn === locks && restoreTypedWords(), 2000 * 2 ** asked++);
  }

  async function bringBack(turn) {
    let back = 0;
    const sets = await takeSealed();
    let late = sets.late;
    const kept = await apiJson("/kept-words", { silent: true }).catch((error) => {
      late ||= !(error?.status < 500);
      return null;
    });
    if (turn !== locks) return; // locked again meanwhile: every seal is where it was
    const one = async (words) => {
      const done = await putBack(words, kept?.held, turn).catch(() => ({ back: 0, left: words }));
      back += done.back;
      return done.left;
    };
    for (const set of sets) {
      const rest = await one(set.words);
      if (turn !== locks) return;
      await settle(set, rest);
    }
    const theirs = [kept?.fields, ...(kept?.more || [])].filter((words) => words && Object.keys(words).length);
    const left = [];
    for (const words of theirs) left.push(mayShow({ words }) ? await one(words) : words);
    if (turn !== locks) return; // the server has them all still
    if (theirs.length) sets.push(...(await takeServers(left.filter((words) => Object.keys(words).length))));
    if (turn !== locks) return;
    waiting = [...waiting.filter((set) => !mayShow(set)), ...sets.filter((set) => Object.keys(set.words).length)];
    late ? askLater(turn) : (asked = 0);
    //: The document open at the lock opens again, now its kept copy is back to be offered (L-documents-146).
    document.dispatchEvent(new CustomEvent("typed-words-back"));
    if (prefs.has(DROPPED_NOTE)) {
      prefs.remove(DROPPED_NOTE);
      toast("Some unsaved document changes were too large to keep through the lock and were discarded.");
    }
    if (waiting.some((set) => mayShow(set) && Object.keys(set.words).some(asksFor))) toast("Some typed words still wait, because their box holds others. They stay sealed until you pick them up.", "info", {
      action: ["Where you left off", openLeftOff],
    });
    if (back) toast(`Your typed words are back. ${back === 1 ? "One box" : `${back} boxes`} to finish.`, false, { action: ["Where you left off", openLeftOff] });
  }

  //: The server's sets are every tab's: words whose box is in use (they may be another tab's) wait in this browser's
  //: seal, or there still when nothing can be sealed.
  async function takeServers(left) {
    if (left.length) {
      await ensureModule("heldFiles");
      await window.heldFilesKeep?.scope?.(); // its keys, not asked for yet if nothing else was sealed
    }
    const taken = [], there = [];
    for (const words of left) {
      const sealed = await stow(words, SHARED, window.heldFilesKeep?.sealer?.(words["@space"] ? "space" : "vault"));
      sealed ? taken.push({ at: SHARED, sealed, words }) : there.push(words);
    }
    const [fields, ...more] = there;
    await api("/kept-words", fields ? { method: "PUT", body: JSON.stringify({ fields, more }), silent: true } : { method: "DELETE", silent: true }).catch(() => {});
    return taken;
  }

  //: The words in a kept copy: its texts, or those of the parts a person writes.
  const WRITTEN = ["title", "body", "items", "content", "text", "thoughts", "draft", "instruction", "tags"];
  function wordsIn(text) {
    const all = (value) => (typeof value === "string" ? [value] : Object.values(value || {}).flatMap(all));
    let kept = text;
    try {
      kept = JSON.parse(text);
    } catch {
      /* plain words */
    }
    if (!kept || typeof kept !== "object") return [text];
    return (Array.isArray(kept) ? all(kept) : WRITTEN.flatMap((key) => all(kept[key]))).filter((words) => words.trim());
  }
  //: Whether a kept copy says nothing the store or a box of the page does not hold already.
  function heldAlready(key, text) {
    const here = [...wordsIn(prefs.get(key, "")), ...typedFields().map((el) => el.value)];
    return wordsIn(text).every((words) => here.includes(words));
  }

  //: Into the Capture box, under whatever it holds, and private: what they were part of may have been.
  function intoCapture(words) {
    const box = $("entry-content");
    if (!box) return false;
    shutCapture();
    box.value = [box.value, words].filter(Boolean).join("\n\n");
    box.dispatchEvent(new Event("input", { bubbles: true }));
    return true;
  }
  function shutCapture() {
    prefs.set("captureDraftPrivate", true);
    createNoteSafely.lock?.sync($("entry-private"), true);
  }

  //: One kept copy into its store again. False when the store holds other words, which are never written over.
  function putStore(key, value) {
    if (MAPS.includes(key)) return prefs.set(key, joinMaps(prefs.get(key, ""), value)), true;
    if (TAB_SEALS.includes(key)) {
      const free = !sealedTabKeys().includes(key);
      if (free) tabStore((store) => store.setItem(key, value));
      document.dispatchEvent(new CustomEvent("tab-words-changed"));
      return free || tabStore((store) => store.getItem(key)) === value;
    }
    //: A document's copy is offered when that document opens (documents-kept.js `offerKeptDocEdit`), a note's edit
    //: beside its note (note-edit-panels.js).
    const back = !prefs.has(key) || heldAlready(key, value);
    if (!prefs.has(key)) prefs.set(key, value);
    if (key === EDIT_DRAFT && typeof offerKeptNoteEdit === "function") offerKeptNoteEdit();
    return back;
  }

  //: A private space's writing desk, onto an empty one.
  function putDesk(text) {
    if (!$("draft-text") || (deskSays(desk()) && desk() !== text)) return false;
    setDesk(JSON.parse(text));
    saveDraftLocally();
    return true;
  }

  //: What no box of its own takes: a draft the server held (a newer one there is not written over), a kept copy, and
  //: words whose box went with the page.
  function putKept(id, value, held) {
    if (id.startsWith("@held:")) {
      const key = id.slice(6);
      if ((JSON.parse(held[key] || "{}").at || 0) > (JSON.parse(value).at || 0)) return false;
      return holdAgain(key, value).then(() => true, () => false);
    }
    if (id === "@desk") return putDesk(value);
    //: In memory alone, for the form (reminder-edit.js): sealed still until that file is in.
    if (id === SHUT_EDITS) return Boolean(api.shutEdits && Object.assign(api.shutEdits, JSON.parse(value)));
    if (id !== "@loose") return putStore(id.slice(1), value);
    const put = intoCapture(value);
    if (put) toast("What you were typing when the notebook locked is in the Capture box, marked private.", false, { action: ["Where you left off", openLeftOff] });
    return put;
  }

  //: One set of words into its boxes and stores: how many boxes were filled, and what is `left` because its box or store
  //: holds other words.
  async function putBack(fields, held = {}, turn = locks) {
    const left = {};
    //: Only onto a desk still empty: what it says belongs to the words coming back, not to newer ones.
    const deskFree = !fieldsOf(["draft-thoughts", "draft-text"]).length;
    let back = 0;
    takeDeskSource(fields, deskFree);
    for (const [id, value] of Object.entries(fields)) {
      if (BESIDE.includes(id)) continue;
      if (id.startsWith("@")) {
        //: Waited for only where the server is asked: in a pause the desk, just refilled, would write its own copy first.
        const done = putKept(id, value, held);
        if (!(done.then ? await done : done)) left[id] = value;
        if (turn !== locks) break; // locked meanwhile: no box behind the lock screen is filled
        continue;
      }
      const el = TYPED_IDS.includes(id) ? $(id) : null; // `$` builds a page not opened yet
      if (el?.value.includes(value)) continue;
      if (!el || el.value) {
        left[id] = value;
        continue;
      }
      if (id === "entry-content" && fields["@shut"]) shutCapture();
      el.value = value;
      el.dispatchEvent(new Event("input", { bubbles: true }));
      back += 1;
    }
    if (Object.keys(left).length) for (const id of BESIDE) if (fields[id]) left[id] = fields[id];
    return { back, left };
  }

  //: Waiting words picked in "Where you left off": into their box under what it holds; a kept copy, or words whose box is
  //: not on a page, into the Capture box. Only then do they leave the seal.
  async function pickUp(set, id) {
    const { [id]: value, ...rest } = set.words;
    if (!value) return; // pressed twice
    const box = TYPED_IDS.includes(id) ? document.getElementById(id) : null;
    const el = box?.closest(".tab-page") ? box : $("entry-content");
    if (el === box) {
      if (id.startsWith("draft-") && rest["@desk-from"]) draftFromNote ||= JSON.parse(rest["@desk-from"]).from;
      if (id === "entry-content" && rest["@shut"]) shutCapture();
      el.value = [el.value, value].filter(Boolean).join(el.matches("textarea") ? "\n\n" : " ");
      el.dispatchEvent(new Event("input", { bubbles: true }));
    } else if (!intoCapture(wordsIn(value).join("\n\n"))) return;
    await settle(set, Object.keys(rest).every((key) => BESIDE.includes(key)) ? {} : rest);
    await jumpToTyped(el, el.closest(".tab-page").id.replace("tab-", ""));
  }

  //: "Where you left off": a menu of every page box that holds typed words, newest surface
  //: first as the tabs run, each row a jump to its box. Reached from the unlock toast, the
  //: palette and the Guide; the same list at any time, not only after a lock.
  function openLeftOff() {
    const rows = typedFields().filter((el) => el.closest(".tab-page") && !el.closest("[hidden], dialog:not([open])"));
    const nameOf = (el) => el?.getAttribute("aria-label") || el?.placeholder || el?.id || "a draft";
    const short = (text) => {
      const words = text.replace(/\s+/g, " ").trim();
      return words.length > 48 ? `${words.slice(0, 48)}…` : words;
    };
    const pageOf = (el) => el.closest(".tab-page").id.replace("tab-", "");
    const items = rows.map((el) => ({ label: `ph:pencil-simple ${nameOf(el)}: ${short(el.value)}`, run: () => jumpToTyped(el, pageOf(el)) }));
    for (const set of waiting.filter(mayShow)) {
      for (const [id, value] of Object.entries(set.words)) {
        if (!asksFor(id) || TAB_SEALS.includes(id.slice(1))) continue; // the tray's own come back when it is empty
        const name = nameOf(TYPED_IDS.includes(id) ? document.getElementById(id) : null);
        items.push({ label: `ph:clock-counter-clockwise Waiting, ${name}: ${short(wordsIn(value).join(" "))}`, run: () => pickUp(set, id) });
      }
    }
    if (!items.length) items.push({ label: "ph:check Nothing typed and unsaved right now.", run: () => {} });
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
    locks += 1; // an unlock sent just before finds the page going: its words come back on the new one
    $("lock-password").readOnly = true; // typed here, it would go with the page
    sessionStorage.setItem("locked-by-hand", "1");
    location.reload();
  }

  //: Everything was deleted (settings-controls-data.js): so is every copy of its words this browser waits to bring back.
  //: What a window holds in memory goes at `notebook-erased`; the others hear of it by the mark (spaces-find.js) and,
  //: emptied too, load afresh: each still showed, and would have kept or sent, what was deleted.
  async function eraseKept() {
    locks += 1; // words on their way back stop
    waiting = [];
    document.dispatchEvent(new CustomEvent("notebook-erased"));
    for (const key of [...KEPT_TEXT_KEYS, SHARED, "sealedWords", "noteOutbox", "captureDraft"]) prefs.remove(key);
    dropTabWords();
    tabStore((store) => store.removeItem(HERE));
    dropHistories();
    if ("indexedDB" in window) indexedDB.deleteDatabase("noteOutboxFiles"); // the outbox's pictures and files (quick-note-files.js)
    await window.wbInstances?.outbox.empty();
    if (await ensureModule("heldFiles")) await heldFilesKeep.erase();
  }

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  //: `typedWords` is the one door to the typed-words trio (one name in the shared scope, ranked row 37a).
  const typedWords = (action, words) => ({ keep: keepTypedWords, restore: restoreTypedWords, open: openLeftOff, afresh: loadAfresh,
    erase: () => eraseKept().then(() => (words ? location.reload() : prefs.set("notebookErased", String(Date.now())))),
    typed: typedFields, drop: dropTabWords, leave: leaveTyped,
    away: () => (aways = Promise.allSettled([aways, keepAway(words)])) })[action]();
  Object.assign(window, { unlockPrivateNotes, ensureVaultOpen, typedWords });
})();
