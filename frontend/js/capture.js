// capture.js: the quick capture window (capture.html), a note over any other app (WORLD_CLASS_PLAN H9; L-general-711).
//
// Two ways in, one page. The desktop app opens it as a small window of its own, always on top, from the tray and the
// system-wide shortcut (core/capture_window.py, `?window=1`): made once, shown and hidden, told by a `captureshown` event.
// `tessellate --capture` opens it in the browser. Either way it saves through the Quick note's own `createNoteSafely`:
// filed, tagged, private or not, and held on this device while the server is gone.
//
// What is typed and not saved is kept as every note box's is (`prefs.words`): sealed when the note is a private one,
// sealed by the app's window at a lock otherwise (vault-unlock.js), and back in the box the next time it opens.

(() => {
  const DRAFT = "captureWindowDraft";
  const HINT = "Enter saves it, Shift+Enter starts a new line, Escape closes and keeps your words.";
  const LOCKED = "Tessellate is locked, or you are not signed in here. Open it, then save again.";
  const box = $("capture-text");
  const lock = $("capture-private");
  const native = new URLSearchParams(location.search).has("window");
  let locked = false;
  let saving = false;
  let closing = 0;

  const pressed = () => lock.getAttribute("aria-pressed") === "true";
  //: The words wait sealed: a private note's, a private space's, and any while the spaces are not known.
  const shut = () => pressed() || !spacesCache.length || Boolean(spacesCache.find((space) => space.id === activeSpaceId())?.is_private);
  const keep = () => {
    if (!locked) prefs.words(DRAFT, box.value, shut());
  };
  const isKept = () => !box.value.trim() || prefs.get(DRAFT, "") === box.value || keepWords.read(DRAFT) === box.value;

  function setLocked(now) {
    const was = document.body.dataset.locked === "1";
    locked = now;
    document.body.dataset.locked = now ? "1" : "0";
    $("capture-open").classList.toggle("hidden", !now);
    if (was !== now) document.dispatchEvent(new Event("lockscreen")); // the key to a sealed draft goes, or its words come back
  }

  //: Whether the notebook is open, and the two settings a save reads. A server that is gone answers nothing: what was
  //: known stands, and the save holds the note.
  async function probe() {
    try {
      const [settings, spaces] = await Promise.all([apiJson("/preferences"), apiJson("/spaces")]);
      window.prefsCache = { new_notes_private: settings.new_notes_private };
      window.spacesCache = spaces;
      setLocked(false);
    } catch (error) {
      if (!(error instanceof TypeError)) setLocked(true);
    }
    return !locked;
  }

  //: A kept draft goes before what is already typed: the keys may be quicker than the answer.
  function restore(text, isPrivate) {
    if (!text || box.value === text) return;
    box.value = box.value.trim() ? `${text}\n${box.value}` : text;
    if (isPrivate) createNoteSafely.lock.sync(lock, true);
    captureStatus("Your unsaved words are back.");
  }

  async function shown() {
    clearTimeout(closing);
    $("capture-undo").replaceChildren();
    captureStatus(HINT);
    if (!box.value.trim()) createNoteSafely.lock.sync(lock);
    restore(prefs.get(DRAFT, ""), false);
    box.focus();
    const empty = !box.value.trim();
    if (!(await probe())) return captureStatus(LOCKED, true);
    if (empty && !box.value.trim()) createNoteSafely.lock.sync(lock); // as Settings has it now
    restore(keepWords.read(DRAFT), true);
    box.setSelectionRange(box.value.length, box.value.length);
  }

  //: Put away, never lost: the words are kept first, and leave the box only once they are.
  async function close() {
    clearTimeout(closing);
    keep();
    if (native) window.pywebview?.api?.close();
    await keepWords.settled();
    if (native && !locked && isKept()) box.value = "";
    if (!native) window.close();
  }

  const closeSoon = (after) => {
    closing = setTimeout(() => !box.value.trim() && close(), after);
  };

  async function save() {
    const sent = box.value;
    if (saving) return;
    if (!sent.trim()) return captureStatus("Write something first, then save.", true);
    saving = true;
    $("capture-save").disabled = true;
    captureStatus("Saving…");
    try {
      //: `online` while the spaces are not known: a private one's note is never held in the clear.
      const made = await createNoteSafely({ content: sent.trim(), ...createNoteSafely.lock.ask(lock) }, { online: !spacesCache.length });
      setLocked(false);
      box.value = box.value.startsWith(sent) ? box.value.slice(sent.length).trimStart() : box.value;
      prefs.words(DRAFT, box.value, shut());
      if (made.queued) {
        captureStatus("Saved on this device. It goes into your notebook as soon as the app answers.");
        return closeSoon(2500);
      }
      captureStatus("Saved.");
      //: The app's window, when open, keeps the note on its Undo stack; with none open this one offers the Undo.
      const taken = await standaloneUndo.announce(made.saved, "Captured a note");
      if (!taken) standaloneUndo.offer({ id: made.saved.id, send: captureCall, status: captureStatus, row: $("capture-undo") });
      if (taken || native) closeSoon(taken ? 700 : 4000);
    } catch (error) {
      const refused = error.status === 401;
      if (refused) setLocked(true);
      //: The app is open and only its private notes are locked: it has the password box this window has not.
      else if (error.code === "private_locked") $("capture-open").classList.remove("hidden");
      captureStatus(refused ? LOCKED : error instanceof TypeError ? "Tessellate is not answering. Your words stay here." : error.message, true);
    } finally {
      saving = false;
      $("capture-save").disabled = false;
    }
  }

  box.addEventListener("input", () => {
    clearTimeout(closing);
    keep();
    if ($("capture-status").classList.contains("error")) captureStatus(HINT);
  });
  box.addEventListener("keydown", (event) => {
    if (event.key !== "Enter" || event.shiftKey || event.isComposing) return;
    event.preventDefault();
    save();
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !event.isComposing) close();
  });
  lock.addEventListener("click", () => createNoteSafely.lock.flip(lock));
  lock.addEventListener("lock-toggled", keep);
  $("capture-save").addEventListener("click", save);
  $("capture-close").addEventListener("click", close);
  $("capture-open").addEventListener("click", (event) => {
    if (!native || !window.pywebview?.api) return;
    event.preventDefault();
    window.pywebview.api.open_app();
  });

  //: A sealed draft opened after an unlock, or on coming back to its space.
  document.addEventListener("words-back", (event) => {
    if (event.detail.key !== DRAFT || box.value === event.detail.text) return;
    if (box.value.trim()) return event.preventDefault(); // other words are in it: the draft waits
    restore(event.detail.text, event.detail.scope === "vault");
  });
  document.addEventListener("words-away", ({ detail }) => {
    if (detail.key === DRAFT && box.value === detail.text) box.value = "";
  });
  //: The app locked (quick-note.js says so): no words stay readable over the lock screen.
  try {
    new BroadcastChannel("memorymap-undo").addEventListener("message", ({ data }) => {
      if (data?.type !== "locked") return;
      setLocked(true);
      box.value = "";
      captureStatus(LOCKED, true);
    });
  } catch {
    // No BroadcastChannel: the next opening asks.
  }

  document.addEventListener("captureshown", shown);
  shown();
})();
