// kept-words.js: a private note's words while they wait in this browser, sealed (L-general-3722, L-general-3172).
// The Capture box, Quick note and the capture card each keep a draft so a reload loses nothing, and a note saved with
// the server gone waits in the outbox. Both were plain text in this browser's storage, for a note that is sealed on
// disk. A private one's words are sealed here with the key held-files.js already holds for files (AES-GCM, made from
// the vault's, in memory only, gone at a lock); an ordinary note's stay as they were, so no draft of those ever waits
// on a key.
//
// **Sealed, or not written.** With no key (locked, or the server gone before it gave one) the words stay in their box
// and the person is told once. What is stored is `{"captureDraft|vault": "<sealed>"}`: a private space's drafts are
// sealed with its own key and come back only there. The box is one on the page, so on the way out of a private space
// what was typed in it is taken out of the box (`words-away`), never carried into another space's.
//
// **A draft is never written over unseen.** One this window has not opened (typed over before it was back, or the box
// was in use) is set beside as `captureDraft|vault|1`, and comes back the next time that box is empty.

(() => {
  const KEY = "sealedWords";
  const live = new Map(); // a draft's key to its `{ text, scope }`, here in memory while the notebook is open
  const own = new Map(); // a draft's key to the seal this window wrote or opened: only that is ever removed, not what another window typed on
  const away = new Map(); // the same as `live`, of a private space that was left before its words could be sealed
  const told = new Set();
  let turn = Promise.resolve();

  const locked = () => heldFilesKeep.locked();
  const isPrivate = (id) => Boolean(spacesCache.find((space) => space.id === id)?.is_private);
  //: The lock of the space open now; null while the spaces are not known yet, and the server's answer says.
  const scopeHere = () => (spacesCache.length ? (isPrivate(activeSpaceId()) ? "space" : "vault") : null);
  const stored = () => prefs.json(KEY, {});
  function store(change) {
    const all = stored();
    change(all);
    if (Object.keys(all).length) return prefs.setJSON(KEY, all) !== false;
    prefs.remove(KEY);
    return true;
  }

  //: Called at every pause in the typing, and with `shut` false (or no words) whenever the draft is over or no longer
  //: private. Answers a promise of whether the words are kept.
  function keepWords(key, text = "", shut = false) {
    if (locked()) return turn;
    if (!shut || !text.trim()) {
      live.delete(key);
      told.delete(key);
      const mine = own.get(key);
      own.delete(key);
      if (mine) store((all) => drop(all, key, mine));
      return turn;
    }
    if (live.get(key)?.sealed && live.get(key).text === text) return turn;
    //: `plain`: the readable copy from when the words were an ordinary note's. It goes once these are sealed (`write`);
    //: brought into a private space and not typed on, it stays as it is, that other space's.
    const words = { text, scope: scopeHere(), at: activeSpaceId(), plain: prefs.get(key, null) };
    if (words.scope === "space" && words.plain === text) return turn;
    live.set(key, words);
    const go = () => write(key, words);
    return (turn = turn.then(go, go));
  }

  const slotsOf = (all, key) => Object.keys(all).filter((slot) => slot.startsWith(`${key}|`));
  function drop(all, key, mine) {
    for (const slot of slotsOf(all, key)) if (JSON.stringify(all[slot]) === mine) delete all[slot];
  }

  //: One lock is every private space's, so inside the seal the draft says which is its own: an id is made of the name.
  const marked = ({ text, scope, at }) => (scope === "space" ? `\u0001${at}\u0001${text}` : text);
  function unmarked(sealed) {
    const [, at = "", text = sealed] = /^\u0001([^\u0001]*)\u0001([^]*)$/.exec(sealed || "") || [];
    return { at, text };
  }
  //: Whether a draft of that private space may be in the boxes of the one open now: in another, only if its own is gone.
  const ownHere = (at) => !at || at === activeSpaceId() || !isPrivate(at);

  async function write(key, words) {
    const wanted = () => live.get(key) === words || away.get(key) === words;
    if (!wanted()) return true; // typed on since: a later turn writes that
    const sealed = await heldFilesKeep.seal(marked(words), words.scope).catch(() => null);
    if (!wanted()) return true; // saved, or locked, while it was sealed
    const slot = sealed && `${key}|${sealed.scope}`;
    const kept = sealed && store((all) => {
      drop(all, key, words.mine || own.get(key));
      if (all[slot]) all[beside(all, slot)] = all[slot];
      all[slot] = sealed;
    });
    if (kept && JSON.stringify(stored()[slot]) === JSON.stringify(sealed)) {
      if (words.plain !== null && prefs.get(key, null) === words.plain) prefs.remove(key); // not one typed since, in the next space
      words.scope = sealed.scope;
      words.sealed = true;
      if (!away.delete(key)) own.set(key, JSON.stringify(sealed));
      told.delete(key);
      return true;
    }
    if (!told.has(key)) toast("Your private draft is only in this window for now. Save before you close or reload.", "info");
    told.add(key);
    return false;
  }

  function beside(all, slot) {
    let number = 1;
    while (all[`${slot}|${number}`]) number += 1;
    return `${slot}|${number}`;
  }

  //: The box of this draft is told, and answers (`preventDefault`) that it holds other words: then the draft waits.
  const offered = (key, text, scope) => document.dispatchEvent(new CustomEvent("words-back", { cancelable: true, detail: { key, text, scope } }));

  //: The drafts of the last page, or from before a lock, opened into memory; the boxes hear `words-back` and take
  //: theirs if they are empty. One that will not open (its lock is shut) stays where it is.
  async function back() {
    if (locked()) return;
    const use = await heldFilesKeep.scope();
    if (use === "space" && scopeHere() !== "vault") { // left again while the answer was on its way
      for (const [key, words] of away) {
        if (live.has(key) || (prefs.has(key) && prefs.get(key) !== words.plain) || !ownHere(words.at) || !offered(key, words.text, "space")) continue;
        away.delete(key);
        if (words.mine) own.set(key, words.mine);
        keepWords(key, words.text, true);
      }
    }
    //: A private space's draft comes back in a private space alone, and before another of the same box; one that was
    //: set beside another comes last.
    const parts = (slot) => slot.split("|");
    const rank = (slot) => (parts(slot)[2] ? 2 : 0) + (parts(slot)[1] === "space" ? 0 : 1);
    const slots = Object.entries(stored()).filter(([slot]) => parts(slot)[1] !== "space" || use === "space");
    for (const [slot, sealed] of slots.sort(([a], [b]) => rank(a) - rank(b))) {
      const [key, scope] = parts(slot);
      if (live.has(key) || prefs.has(key)) continue; // or an ordinary draft of the same box is waiting
      const { at, text } = unmarked(await heldFilesKeep.unseal(sealed));
      if (!text || !ownHere(at) || locked() || live.has(key) || (scope === "space" && scopeHere() === "vault")) continue;
      if (!offered(key, text, scope)) continue;
      live.set(key, { text, scope, at, sealed: true });
      own.set(key, JSON.stringify(sealed));
    }
    document.dispatchEvent(new CustomEvent("words-open"));
  }

  //: Out of a private space: its drafts leave the boxes and the memory, and stay where they are sealed.
  function left() {
    for (const [key, words] of [...live]) {
      if (words.scope !== "space") continue;
      if (!words.sealed) away.set(key, Object.assign(words, { mine: own.get(key) }));
      live.delete(key);
      own.delete(key);
      document.dispatchEvent(new CustomEvent("words-away", { detail: { key, text: words.text } }));
    }
  }

  document.addEventListener("lockscreen", () => {
    if (!locked()) return void back();
    for (const map of [live, own, away]) map.clear();
  });
  document.addEventListener("spacechange", ({ detail }) => {
    if (isPrivate(detail?.from) && detail.from !== detail.id) left();
    back();
  });

  const noteBoxes = () => globalThis.noteBoxPrivate || { draft: [] }; // the desk's window has the card alone
  //: The Capture box's own part of it; Quick note (quick-note.js) and the capture card (capture-card.js) hear the same.
  //: The sealed draft of the last page opened: into its box if that is empty, the lock on with it.
  document.addEventListener("words-back", (event) => {
    const { detail } = event;
    const [id] = noteBoxes().draft.find((one) => one[1] === detail.key) || [];
    if (!id || $(id).value === detail.text) return;
    if ($(id).value.trim()) return event.preventDefault(); // other words are in it: the draft waits
    if (detail.scope === "vault") {
      prefs.set("captureDraftPrivate", true);
      createNoteSafely.lock?.sync($("entry-private"), true);
    }
    $(id).value = detail.text;
    $(id).dispatchEvent(new Event("input", { bubbles: true }));
    if (id === "entry-content") $("save-status").textContent = "Restored your unsaved draft.";
  });
  //: Its private space was left: the words stay there, not in the box of the next space.
  document.addEventListener("words-away", ({ detail }) => {
    const [id] = noteBoxes().draft.find((one) => one[1] === detail.key) || [];
    if (!id || $(id).value !== detail.text) return;
    $(id).value = "";
    if (id === "entry-content") clearTimeout($(id).draftTimer);
    if (id === "entry-content") $("entry-count").textContent = captureCountText("");
    renderEntryAttachmentChips();
    autoGrow($("entry-content"));
  });
  //: A private draft an older version left readable goes into the seal once there is a key. Words brought along from
  //: an ordinary space stay its own until they are typed on here.
  const sealOld = () => {
    if (!locked() && !isPrivate(activeSpaceId()) && noteBoxPrivate($("entry-private"), "captureDraftPrivate")) noteBoxPrivate.keep();
  };
  if (globalThis.noteBoxPrivate) onSurface("notes", () => (sealOld(), document.addEventListener("words-open", sealOld)));

  //: A draft of this box that is not open here: it may name a picture nothing else does.
  function waiting(key) {
    const all = stored();
    return away.has(key) || slotsOf(all, key).some((slot) => JSON.stringify(all[slot]) !== own.get(key));
  }

  //: `read`: a private draft's words, or undefined. `settled`: everything typed so far is sealed (space-swap.js).
  Object.assign(keepWords, { read: (key) => live.get(key)?.text, back, settled: () => turn, waiting });
  window.keepWords = keepWords;
  back();
  //: What this tab sealed when its session went (vault-unlock.js, `leaveTyped`), for a page that opened with no password
  //: typed here: another tab was unlocked first. After an unlock here the lock card asks as well; the first one takes it.
  const typedBack = () => !locked() && (prefs.has("sealedKept") || globalThis.sessionStorage?.getItem("sealed-typed")) && window.typedWords?.("restore");
  typedBack();
  //: Words a Lock pressed in a private space sealed are the server's, which gives them out only while one is open.
  document.addEventListener("private-spaces-open", () => !locked() && window.typedWords?.("restore"));
})();
