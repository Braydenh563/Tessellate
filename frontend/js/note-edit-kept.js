// note-edit-kept.js: an unsaved note edit, kept until Save or Cancel and offered back. Moved out of
// note-edit-panels.js (its size cap), in the same lazy bundle (`notePanels`), before it.
(() => {
  //: **An edit survives a reload** (INBOX 648, the owner: "unsaved edits
  //: survive tab switch, reload and a server restart"; found by the e2e flow
  //: pass, tests-e2e/specs/notes.spec.js). The Capture box kept its draft on
  //: this device and the edit form did not: the browser asked before a reload,
  //: and a Leave (or the desktop window closed, which asks nothing) lost the
  //: edit for good. Each change is kept here until Save or Cancel, and the
  //: next start offers it back, once, beside the note it belongs to.
  const NOTE_EDIT_KEPT = "note-edit-draft";

  //: **A private note's words never rest here** (audit 1222, a2: two seconds into an edit, localStorage held the
  //: whole text of a note that is sealed on disk). Only its id stays, and the server seals the words under the vault
  //: key (`held`, /kept-words), at a pause in the typing, or at once (`now`) when the page goes or the app locks.
  //: Answers null when the server refuses for want of the key: private words, and private notes locked.
  //: `row`: words kept here before, handed over now. The server takes them only over older ones (`again`), and what was
  //: typed since goes instead of them; refused or unanswered, the row stays as it is, under the lock it has.
  async function holdDraft(key, text, { lock = lockForDraft(key), row } = {}) {
    //: The session is gone and this tab with it: vault-unlock.js seals what lands here (`leaveTyped`).
    if (api.heldAway) return !row && { held: (api.heldAway[key] = text) !== null };
    const began = row?.when ?? Date.now(), body = JSON.stringify({ held: { [key]: text }, again: Boolean(row) });
    //: `keepalive` outlives the page, for a body under the browser's 64 KB.
    const init = { method: "PUT", body, silent: true, readOnly: true, ownsAuthErrors: true, keepalive: new Blob([body]).size < 6e4 };
    //: Asked from outside its space: the page going away shuts the private ones, and a request from inside one was refused (423).
    if (!key.endsWith(":new")) init.headers = { "X-Workspace-ID": SPACE_ALL };
    const turn = row ? turns[key] : (turns[key] = (turns[key] || 0) + 1);
    try {
      const response = await api("/kept-words", init);
      if (response.ok && turns[key] === turn) await dropHere(key, began);
      return response.ok && (await response.json());
    } catch (error) {
      const no = error.status === 409 ? null : false;
      return error.status || row || key.startsWith("desk:") ? no : holdHere(key, text, lock, turn); // the desk says it itself
    }
  }

  //: **With the server gone, sealed here** (L-whiteboard-10100): the words went nowhere, and only the marker said they
  //: were kept. Under the vault's key, or a private space's own, in the store the board's changes wait in (held-files.js:
  //: `localStorage` reaches the disk seconds late, and a crash lost them). Without that key they are in the page's memory
  //: alone, and the person is told. The server takes them over once it is back.
  const HELD_HERE_MS = 14 * 864e5; // as long as a document's kept words (documents-kept.js)
  const turns = {}; // the newest asking of each key: an older one's failure is not kept over it
  let toldOnlyHere = false;
  let anyHere = true; // until it is known that there is none
  const rowOf = (key) => `draft:${key}`;
  const heldRows = async () => {
    if (!(await ensureModule("heldFiles"))) return [];
    const all = await heldFilesKeep.rows.read("draft");
    const old = all.filter((row) => row.when < Date.now() - HELD_HERE_MS).map((row) => row.id);
    if (old.length) await heldFilesKeep.rows.write([], old);
    anyHere = all.length > old.length;
    return all.filter((row) => !old.includes(row.id));
  };
  //: The row of `key`, unless another window wrote it after `until`.
  async function dropHere(key, until = Infinity) {
    const old = (all) => all.some((row) => row.key === key && row.when <= until) && heldFilesKeep.rows.write([], [rowOf(key)]);
    if (anyHere) await heldRows().then(old).catch(() => {});
  }
  //: The space the note or document is in, asked as it is typed: by the time it is sealed another may be on screen. Of
  //: one that cannot be named here, the stricter key, while there is a private space or that is not known.
  function lockForDraft(key) {
    const [kind, id] = key.split(/[:~]/);
    const item = kind === "note" ? allEntries.find((one) => String(one.id) === id) : String(window.currentDoc?.id) === id && window.currentDoc;
    const space = spacesCache.find((one) => one.id === (item?.workspace_id || activeSpaceId()));
    return (space ? space.is_private : !spacesCache.length || spacesCache.some((one) => one.is_private)) ? "space" : "vault";
  }

  async function holdHere(key, text, lock, turn) {
    if (!text) return dropHere(key).then(() => false);
    const sealed = (await ensureModule("heldFiles")) ? await heldFilesKeep.seal(text, lock).catch(() => null) : null;
    if (turns[key] !== turn) return false;
    const row = { id: rowOf(key), slot: "draft", key, when: Date.now(), sealed };
    if (sealed?.scope && (await heldFilesKeep.rows.write([row]).then(() => true, () => false))) {
      toldOnlyHere = false;
      return (anyHere = true) && { here: true };
    }
    const why = "Tessellate can't be reached, and these private words can't be kept encrypted here.";
    if (!toldOnlyHere) toast(`${why} They are in this window only: don't close or reload yet.`, "info");
    toldOnlyHere = true;
    return false;
  }

  //: The words of one row; undefined while its key is not to be had.
  const openRow = async (row) => {
    const text = await heldFilesKeep.unseal(row.sealed).catch(() => null);
    return text ? JSON.parse(text) : undefined;
  };
  //: What this browser holds of `key`: null when nothing.
  async function openHere(key) {
    const row = (await heldRows().catch(() => [])).find((one) => one.key === key);
    return row ? openRow(row) : null;
  }

  //: The marker that has it offered again is in `localStorage`, and may not have outlived the crash the words did.
  function markAgain(key, { at }) {
    const [kind, place] = key.split(":"), id = Number(place.split("~")[0]) || place;
    if (kind === "note" && !prefs.has(NOTE_EDIT_KEPT)) prefs.setJSON(NOTE_EDIT_KEPT, { id, sealed: true });
    const docs = prefs.json("doc-edit-drafts", {}) || {};
    if (kind === "document" && !docs[place]) prefs.setJSON("doc-edit-drafts", { ...docs, [place]: { id, at, private: true, sealed: true } });
  }

  async function sendHeldHere() {
    const before = { ...turns }, rows = await heldRows().catch(() => []);
    const kept = rows.length ? await apiJson("/kept-words", { silent: true, ownsAuthErrors: true }).catch(() => null) : null;
    if (!kept) return;
    for (const row of rows) {
      const mine = await openRow(row);
      if (!mine) continue;
      const theirs = kept.held?.[row.key] && JSON.parse(kept.held[row.key]);
      if (turns[row.key] !== before[row.key]) continue; // typed on meanwhile, and on its own way
      if (theirs?.at > mine.at) await dropHere(row.key, row.when); // written since, from another window or device
      else {
        markAgain(row.key, mine);
        await holdDraft(row.key, JSON.stringify(mine), { row });
      }
    }
    if (rows.some((row) => row.key.startsWith("note:"))) offerKeptNoteEdit();
  }
  for (const sign of ["server-back", "private-spaces-open"]) document.addEventListener(sign, sendHeldHere);
  window.addEventListener("app-started", sendHeldHere);

  //: The held draft: null when there is none, undefined when it could not be asked for.
  async function heldDraft(key) {
    const mine = await openHere(key); // first: a row handed over in between is then with the server
    const kept = await apiJson("/kept-words", { silent: true, ownsAuthErrors: true }).catch(() => null);
    if (!kept) return mine || undefined;
    const theirs = kept.held?.[key] ? JSON.parse(kept.held[key]) : null;
    return mine === undefined ? theirs || undefined : mine && !(theirs?.at > mine.at) ? mine : theirs;
  }

  function keepNoteEditLocally(draft, now = false) {
    clearTimeout(keptEdit.timer);
    keptEdit.timer = 0;
    const kept = { ...draft, at: Date.now() };
    if (!draft.private) return prefs.setJSON(NOTE_EDIT_KEPT, kept);
    prefs.setJSON(NOTE_EDIT_KEPT, { id: draft.id, sealed: true });
    const key = `note:${draft.id}`, lock = lockForDraft(key);
    const hold = () => ((keptEdit.timer = 0), holdDraft(key, JSON.stringify(kept), { lock }));
    if (now) return hold();
    keptEdit.timer = setTimeout(hold, 800);
  }
  window.addEventListener("pagehide", () => keptEdit.timer && noteFormDraft && keepNoteEditLocally(noteFormDraft, true), true);

  function forgetNoteEditLocally() {
    clearTimeout(keptEdit.timer);
    keptEdit.timer = 0;
    const kept = prefs.json(NOTE_EDIT_KEPT, {});
    if (kept.sealed) holdDraft(`note:${kept.id}`, "");
    prefs.remove(NOTE_EDIT_KEPT);
  }

  //: Run once, when this file arrives (preloaded three seconds after start); a kept edit equal to the note goes quietly.
  //: **Only a note that is gone, or already equal, lets the copy go.** A server that restarted answers the first
  //: requests with 401 until sign-in, and this runs three seconds after start: that failed read once counted as
  //: "no such note" and threw the kept edit away (tests-e2e/specs/draft-recovery.spec.js). A locked or unreachable
  //: server keeps the copy; a lock waits for the unlock, which runs `startApp` again.
  const keptEdit = { awaitsUnlock: false, timer: 0 };
  //: `startApp` (dashboard-activity.js, its one owner) says `app-started` when it ends, so no second override of it is needed here.
  window.addEventListener("app-started", () => {
    if (keptEdit.awaitsUnlock) {
      keptEdit.awaitsUnlock = false;
      offerKeptNoteEdit();
    }
    sendKeptDocuments();
  });
  document.addEventListener("server-back", () => sendKeptDocuments());

  //: Out of the bin, undoably: the edit form's refused save and a kept edit both use it.
  keepNoteEditLocally.restore = async (id) => {
    const restore = () => api(`/entries/${id}/restore`, { method: "POST" });
    await restore();
    pushUndo("Restored a note", () => api(`/entries/${id}`, { method: "DELETE" }), restore);
  };

  //: The note a kept edit belongs to may be binned since (restored first, or its form cannot open), or gone for
  //: good (the words become a new note). Answers whether there is a note to open.
  async function bringBackKept(kept, note, binned) {
    if (!note) {
      const words = { content: withTitle(kept.content, kept.title), is_private: Boolean(kept.private) };
      const saved = await apiJson("/entries", { method: "POST", body: JSON.stringify({ ...words, defer_filing: true }) });
      forgetNoteEditLocally();
      pushEntryCreateUndo(saved, "Saved your kept words");
      await refreshEntries([saved.id]);
      flashEntry(saved.id);
      return false;
    }
    if (binned) {
      await keepNoteEditLocally.restore(kept.id);
      await refreshEntries([kept.id]);
    }
    return true;
  }

  const keptName = (kept, note) => (kept.private ? "a private note" : kept.title || noteNamePlain(note?.content || "", 40) || "a note");
  const keptLabel = (note, binned) => (!note ? "Save as a new note" : binned ? "Restore and open" : "Open them");

  async function offerKeptNoteEdit() {
    let kept = prefs.json(NOTE_EDIT_KEPT, {});
    if (!Number.isInteger(kept.id) || appState.get("note") !== null) return;
    let note = null;
    let binned = false;
    try {
      note = await apiJson(`/entries/${kept.id}`, { silent: true });
    } catch (error) {
      if (error.isLockout) keptEdit.awaitsUnlock = true;
      if (error.isLockout || error.status !== 404) return;
      try {
        note = await apiJson(`/entries/${kept.id}?deleted=true`, { silent: true });
        binned = true;
      } catch (gone) {
        //: Only a plain "not there" says the note is gone for good; any other failure asks again later.
        if (gone.status !== 404) return;
      }
    }
    if (kept.sealed) {
      const held = await heldDraft(`note:${kept.id}`);
      if (held === null) forgetNoteEditLocally();
      if (!held) return;
      kept = held;
    } else if (note?.is_private && (await holdDraft(`note:${kept.id}`, JSON.stringify({ ...kept, private: true })))) {
      //: A plain copy from before the seal.
      kept.private = true;
      prefs.setJSON(NOTE_EDIT_KEPT, { id: kept.id, sealed: true });
    }
    const keptText = withTitle(String(kept.content || "").trim(), kept.title);
    //: The form holds a typed note's block aside, so a kept body is the note's
    //: text after its block.
    const saved = note && (keptText === note.content || (note.content.startsWith("---") && note.content.endsWith(`\n${keptText}`)));
    if (saved || (!note && !keptText)) {
      forgetNoteEditLocally();
      return;
    }
    const name = keptName(kept, note);
    const label = keptLabel(note, binned);
    toastAction(`Your unsaved changes to “${name}” were kept.`, label, async () => {
      if (!(await bringBackKept(kept, note, binned))) return;
      await switchTab("notes");
      showNotesSection("browse");
      if (!(await openNoteEditor(kept.id))) return;
      //: After the open, which clears any draft for a different note.
      noteFormDraft = { id: kept.id, title: kept.title, content: kept.content, tags: kept.tags, category: kept.category, base: kept.base, private: kept.private };
      keepNoteEditLocally(noteFormDraft);
      entryItem.live = null; // the one redraw that must build the form again, from the draft
      renderEntries();
    });
  }
  offerKeptNoteEdit();

  //: **A document's kept words go in by themselves too** (documents-kept.js holds them). Typed while the server was
  //: away, they came back only when that document was next opened, nothing said so, and after two weeks they were
  //: dropped. Sent over the text they were typed on (`base`): one changed since is refused, and then offered.
  async function sendKeptDocuments() {
    if (sendKeptDocuments.busy) return;
    sendKeptDocuments.busy = true;
    try {
      await globalThis.routerRestore?.done; // the document the page was opened on puts its own back (router.js)
      for (const kept of Object.values(prefs.json("doc-edit-drafts", {}) || {})) {
        if (!Number.isInteger(kept?.id) || kept.sealed || kept.private || !kept.base) continue;
        if (typeof currentDoc !== "undefined" && currentDoc?.id === kept.id) continue; // on screen: its own autosave has it
        if (!(await sendKeptDocument(kept))) break;
      }
    } finally {
      sendKeptDocuments.busy = false;
    }
  }

  //: Whether the next one is worth trying: not when the server is gone or locked.
  async function sendKeptDocument(kept) {
    const name = clipText(kept.title || "Untitled", 40);
    const content = kept.content.replace(/\n/g, kept.eol || "\n");
    const headers = { "X-Workspace-ID": SPACE_ALL };
    let was = null, base = kept.base;
    //: The words in, and either text back in for Undo and Redo, each over the text the last one left.
    const back = async (title, text) => {
      const body = JSON.stringify({ title: title || undefined, content: text, base_hash: base });
      base = (await apiJson(`/documents/${kept.id}`, { method: "PUT", body, silent: true, headers })).content_hash;
      if (typeof currentDoc !== "undefined" && currentDoc?.id === kept.id) await openDocument(kept.id); // on screen: drawn again
    };
    try {
      was = await apiJson(`/documents/${kept.id}`, { silent: true, headers });
      await back(kept.title, content);
    } catch (error) {
      if (!error.status || error.isLockout || error.status >= 500) return false;
      if (error.status !== 404) toastAction(`Your unsaved changes to “${name}” were kept.`, "Open them", async () => {
        await switchTab("documents");
        openDocument(kept.id);
      });
      return true;
    }
    const all = prefs.json("doc-edit-drafts", {}) || {};
    //: Typed on in another window meanwhile: that newer copy stays.
    for (const place of Object.keys(all)) if (all[place].id === kept.id && all[place].at === kept.at) delete all[place];
    if (Object.keys(all).length) prefs.setJSON("doc-edit-drafts", all);
    else prefs.remove("doc-edit-drafts");
    offerUndo(`Saved kept changes to “${name}”`, `Your unsaved changes to “${name}” are in your notebook now.`, () => back(was.title, was.content), () => back(kept.title, content));
    return true;
  }
  sendKeptDocuments();

  //: A kept edit comes back when its note's form opens (L-general-461); only Save, Cancel or Discard drop it.
  function restoreKeptNoteEdit(entry, discard) {
    if (noteFormDraft && noteFormDraft.id === entry.id) return noteFormDraft;
    const kept = prefs.json(NOTE_EDIT_KEPT, {});
    if (kept.sealed && kept.id === entry.id) return void restoreHeldNoteEdit(entry, discard);
    const text = withTitle(String(kept.content || "").trim(), kept.title);
    if (kept.id !== entry.id || text === entry.content || (entry.content.startsWith("---") && entry.content.endsWith(`\n${text}`))) return null;
    noteFormDraft = { id: kept.id, title: kept.title, content: kept.content, tags: kept.tags, category: kept.category, base: kept.base, private: entry.is_private };
    toastAction("Your unsaved changes to this note were restored.", "Discard them", discard);
    return noteFormDraft;
  }

  //: A private note's kept words come from the server: the form is up with the saved text meanwhile, and is drawn
  //: again from the draft unless something was typed first.
  async function restoreHeldNoteEdit(entry, discard) {
    const kept = await heldDraft(`note:${entry.id}`);
    if (!kept || noteFormDirty || noteFormDraft || appState.get("note") !== entry.id) return;
    noteFormDraft = { id: kept.id, title: kept.title, content: kept.content, tags: kept.tags, category: kept.category, base: kept.base, private: true };
    entryItem.live = null; // drawn again from the draft
    renderEntries();
    toastAction("Your unsaved changes to this note were restored.", "Discard them", discard);
  }

  //: The lock's: what was typed in a private note's form since the last pause goes to its sealed draft.
  async function sealOpenNoteEdit() {
    if (noteFormDraft?.private && noteFormDirty) await keepNoteEditLocally(noteFormDraft, true);
  }

  Object.assign(window, { sealOpenNoteEdit, holdDraft, heldDraft, keepNoteEditLocally, forgetNoteEditLocally, offerKeptNoteEdit, restoreKeptNoteEdit });
})();
