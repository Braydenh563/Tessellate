// kept-words.js: a private note's words while they wait in this browser, sealed (L-general-3722, L-general-3172).
// The Capture box, Quick note and the capture card each keep a draft so a reload loses nothing, and a note saved with
// the server gone waits in the outbox. Both were plain text in this browser's storage, for a note that is sealed on
// disk. A private one's words are sealed here with the key held-files.js already holds for files (AES-GCM, made from
// the vault's, in memory only, gone at a lock); an ordinary note's stay as they were, so no draft of those ever waits
// on a key.
//
// **Sealed, or not written.** With no key (locked, or the server gone before it gave one) the words stay in their box
// and the person is told once. What is stored is `{"captureDraft|vault": "<sealed>"}`: a private space's drafts are
// sealed with its own key and come back only there, so they are never put into an ordinary space's box.

(() => {
  const KEY = "sealedWords";
  const live = new Map(); // a draft's key to its text, here in memory while the notebook is open
  const own = new Map(); // a draft's key to the scopes this window wrote or opened: only those are ever removed
  const told = new Set();
  let turn = Promise.resolve();

  const locked = () => !document.getElementById("lock-overlay")?.classList.contains("hidden");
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
      const scopes = own.get(key);
      own.delete(key);
      if (scopes) store((all) => scopes.forEach((scope) => delete all[`${key}|${scope}`]));
      return turn;
    }
    if (live.get(key) === text && own.has(key)) return turn;
    live.set(key, text);
    return (turn = turn.then(() => write(key, text), () => write(key, text)));
  }

  async function write(key, text) {
    if (live.get(key) !== text) return true; // typed on since: a later turn writes that
    const sealed = await heldFilesKeep.seal(text).catch(() => null);
    if (live.get(key) !== text) return true; // saved, or locked, while it was sealed
    const kept = sealed && store((all) => {
      for (const scope of own.get(key) || []) delete all[`${key}|${scope}`];
      all[`${key}|${sealed.scope}`] = sealed;
    });
    if (kept) {
      own.set(key, new Set([sealed.scope]));
      told.delete(key);
      return true;
    }
    if (!told.has(key)) toast("Your private draft is only in this window for now. Save before you close or reload.", "info");
    told.add(key);
    return false;
  }

  //: The drafts of the last page, or from before a lock, opened into memory; the boxes hear `words-back` and take
  //: theirs if they are empty. One that will not open (its lock is shut) stays where it is.
  async function back() {
    if (locked()) return;
    const use = await heldFilesKeep.scope();
    const inside = (slot) => slot.endsWith("|space");
    //: A private space's draft comes back in a private space alone, and before another of the same box.
    const slots = Object.entries(stored()).filter(([slot]) => !inside(slot) || use === "space");
    for (const [slot, sealed] of slots.sort(([a], [b]) => inside(b) - inside(a))) {
      const [key, scope] = slot.split("|");
      if (live.has(key)) continue;
      const text = await heldFilesKeep.unseal(sealed);
      if (text === null || locked() || live.has(key)) continue;
      live.set(key, text);
      own.set(key, new Set([scope]));
      document.dispatchEvent(new CustomEvent("words-back", { detail: { key, text, scope } }));
    }
    document.dispatchEvent(new CustomEvent("words-open"));
  }

  document.addEventListener("lockscreen", () => {
    if (!locked()) return void back();
    live.clear();
    own.clear();
  });
  document.addEventListener("spacechange", () => back());

  //: `read`: a private draft's words, or undefined.
  Object.assign(keepWords, { read: (key) => live.get(key), back });
  window.keepWords = keepWords;
  back();
})();
