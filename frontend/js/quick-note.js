// quick-note.js: Quick note, and the outbox every note box shares (INBOX 434,
// the owner: "make the note filing and how the user can make notes the
// fastest, most reliable and easiest thing to use the user has ever seen").
//
// A lazy piece (lazy-entries.js `LAZY_MODULES.quickNote`), fetched a few seconds after
// boot rather than on first use, and that timing is load-bearing: the outbox
// is for the moment the server has gone away, which is exactly when a script
// can no longer be fetched. Boot code reaches it through
// `LAZY_ENTRY_POINTS`, so a call made before it arrives loads it.
//
// Two things live here:
//
// 1. **The outbox.** A note saved while the server is not answering (the
//    fetch itself threw) is kept in this browser's storage and sent again on
//    `noteServerUp` (status.js), every fifteen seconds while any waits, and
//    when this file loads. Before: the composer said "Failed to fetch" and
//    nothing ever sent it. Each note carries a `client_key`, so a resend of a
//    save whose answer was lost is answered with the first note
//    (routes_entries.py `_already_delivered`), not a second copy.
// 2. **Quick note.** Alt+N (or the palette) opens a small dialog that saves
//    without leaving the page. Ctrl+Enter saves, `#word` tags, Escape closes
//    and keeps the words, "Open in Capture" carries them to the full
//    composer. A plain textarea, not the live editor: that arrives with the
//    Library bundle (1.7 MB), and a popup whose point is speed must not wait.

(() => {
  const NOTE_OUTBOX_KEY = "noteOutbox";
  const QUICK_NOTE_DRAFT_KEY = "quickNoteDraft";
  const NOTE_OUTBOX_RETRY_MS = 15000;

  //: **A private note waits sealed** (L-general-3172): its row is `{ client_key, sealed }` and what it says is held
  //: here, by `client_key`, while the notebook is open; a lock lets it go. One not opened yet is `shut`.
  const outboxOpen = new Map();

  function noteOutbox() {
    try {
      const list = prefs.json(NOTE_OUTBOX_KEY, []);
      //: A sealed row's `chat` is the newer: it is written outside the seal once the chat is made.
      return (Array.isArray(list) ? list : []).map((item) => (item.sealed ? { ...item, ...(outboxOpen.get(item.client_key) || { shut: true }), ...(item.chat && { chat: item.chat }) } : item));
    } catch {
      return [];
    }
  }

  //: One held row, sealed first when its note is private. Null when it has to be and cannot be.
  async function outboxRow({ client_key, edit_id, queued_at, ...body }, shut) {
    if (!shut) return { ...body, client_key, edit_id, queued_at };
    const words = JSON.stringify(body);
    //: Under the lock of the note's own space, or not at all: never whichever key the space on screen used.
    const lock = lockFor(body.held_space ?? activeSpaceId());
    let sealed = (await ensureModule("heldFiles")) ? await heldFilesKeep.seal(words, lock).catch(() => null) : null;
    //: A phone on the plain address has only the seal a lock uses. An answer may use it too: its connection goes most.
    if (!sealed && body.turn) sealed = await heldFilesKeep.sealer?.(lock)?.(words);
    if (!sealed) return null;
    outboxOpen.set(client_key, body);
    return { client_key, edit_id, queued_at, sealed, began: body.began, chat: body.chat };
  }

  //: What waits sealed, opened after a load or an unlock; a private one an older version left readable is sealed.
  async function openNoteOutbox() {
    for (const item of prefs.json(NOTE_OUTBOX_KEY, [])) {
      if (item.sealed ? outboxOpen.has(item.client_key) : !noteIsPrivate(item)) continue;
      if (!(await ensureModule("heldFiles"))) return;
      const words = item.sealed && (await heldFilesKeep.unseal(item.sealed));
      const row = item.sealed ? null : await outboxRow(item, true);
      if (words) outboxOpen.set(item.client_key, JSON.parse(words));
      if (row) writeNoteOutbox(noteOutbox().map((one) => (one.client_key === item.client_key ? row : one)));
    }
    renderPendingNoteRows();
  }

  //: Answers whether the list was written: a full or blocked storage is the
  //: one case the outbox cannot help, and the caller then keeps the words on
  //: screen instead of clearing them.
  function writeNoteOutbox(list) {
    const rows = list.map(({ client_key, edit_id, queued_at, sealed, ...body }) => (sealed ? { client_key, edit_id, queued_at, sealed, began: body.began, chat: body.chat } : { ...body, client_key, edit_id, queued_at }));
    if (rows.length) {
      if (!prefs.set(NOTE_OUTBOX_KEY, JSON.stringify(rows))) return false;
    } else prefs.remove(NOTE_OUTBOX_KEY);
    renderNoteOutbox();
    renderPendingNoteRows();
    return true;
  }

  function newNoteClientKey() {
    return `n-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
  }

  //: The bytes staged pictures and files are, sealed in IndexedDB: quick-note-files.js.
  //: A staged picture is `![name](staged:key)`; with its bytes gone it is only its name.
  const stripStagedUrls = (text) => String(text || "").replace(/!\[([^[\]\n]*)\]\(staged:[^()\n]*\)/g, "[$1]");

  const spaceIsPrivate = (id) => Boolean(spacesCache.find((space) => space.id === id)?.is_private);
  //: A held note of a private space goes in from there alone; while the spaces are not known yet, any space may be one.
  const waitsForItsSpace = (id) => id !== undefined && id !== activeSpaceId() && (!spacesCache.length || spaceIsPrivate(id));
  const heldFor = (id) => (id === undefined ? {} : { "X-Workspace-ID": id });
  //: While the spaces are not known, any but the default may be private.
  const mayBePrivate = (id) => (spacesCache.length ? spaceIsPrivate(id) : Boolean(id) && id !== "default");
  const noteIsPrivate = (body) => (body.private ?? Boolean(prefsCache?.new_notes_private)) || mayBePrivate(body.held_space ?? activeSpaceId());
  const lockFor = (space) => (mayBePrivate(space) ? "space" : "vault");
  //: A held row's own space, never "all": what All makes goes into the default one (deps.py), so it says so.
  const ownSpace = (space) => (space === "all" || space === undefined ? "default" : space);

  let waitsFor = "the app answers"; // as the last failure had it, for the notice and the rows

  //: Hold a note for later, `error` being why it did not land. Answers whether it is held; with `held` ({images,
  //: files}) a promise of that.
  function noteOutboxAdd(body, held, error, from = activeSpaceId()) {
    const space = ownSpace(from);
    waitsFor = heldUntil(error) || waitsFor;
    const key = body.client_key || newNoteClientKey();
    //: `held_space`: it goes into the space it was written in (`space`, taken as the request left), wherever the person is now.
    const push = async (extra) => {
      const note = { ...body, ...extra, held_space: space, client_key: key, queued_at: Date.now() };
      const row = await outboxRow(note, noteIsPrivate({ ...body, held_space: space }));
      const written = Boolean(row) && writeNoteOutbox([...noteOutbox(), row]);
      scheduleNoteOutboxFlush();
      return written;
    };
    if (!held || !(held.images.length || held.files.length)) return push({});
    return quickNoteFiles.put(key, held, lockFor(space)).then(async (stored) => {
      if (stored && (await push({ blobs: true }))) return true;
      stored && quickNoteFiles.drop(key);
      return false;
    });
  }

  //: **An edit is held like a new note** (audit 1031 N47): the same list, the
  //: same retry, the same notice. One held edit per note: the newest words go
  //: out with the `base_hash` of the text the form first opened on, so a change
  //: made elsewhere meanwhile is still refused, not overwritten.
  async function noteEditOutboxAdd(id, body, shut, error, from = activeSpaceId()) {
    const space = ownSpace(from);
    waitsFor = heldUntil(error) || waitsFor;
    const earlier = noteOutbox().find((item) => item.edit_id === id);
    //: The one that waits is sealed and not open here: its `base_hash` is not to be had, so the form keeps the words.
    if (earlier?.shut) return false;
    //: `held_space` as a new note's: from another space the server has no such note, and the words went into Capture's box there.
    const held = { ...body, edit_id: id, held_space: space, client_key: earlier?.client_key || `e-${newNoteClientKey()}`, queued_at: Date.now() };
    if (earlier) held.base_hash = earlier.base_hash;
    const row = await outboxRow(held, shut || Boolean(earlier?.sealed));
    const written = Boolean(row) && writeNoteOutbox([...noteOutbox().filter((item) => item.client_key !== held.client_key), row]);
    scheduleNoteOutboxFlush();
    return written;
  }

  //: Save a note, or hold it when it cannot land yet (`heldUntil`). Answers `{ saved }` or
  //: `{ queued }`, what it waits for; a refusal is thrown as it would be.
  //: `heldReminder` (L497): the quick note's reminder chip, kept with a held
  //: note and set once the note is in and has an id; never sent as the note.
  //: `held` ({images, files}): the pictures the words name by a staged address, sent first, and the files that wait
  //: for the note's id; kept with the note when the server is gone.
  async function createNoteSafely(body, { online = false, heldReminder = null, held = null } = {}) {
    const payload = { defer_filing: true, inline_tags: true, ...body };
    payload.client_key = payload.client_key || newNoteClientKey();
    const space = globalThis.activeSpaceId?.();
    try {
      const urls = held?.images.length ? await quickNoteFiles.upload(held.images, noteIsPrivate(payload)) : {};
      return { saved: await apiJson("/entries", { method: "POST", body: JSON.stringify({ ...payload, content: rewriteStagedUrls(payload.content, urls) }) }) };
    } catch (error) {
      //: `online`: the caller needs the new note's id (files to attach), so it is never held for later.
      const later = heldReminder ? { ...payload, held_reminder: heldReminder } : payload;
      if (online || !heldUntil(error) || !(await noteOutboxAdd(later, held, error, space))) throw error;
      return { queued: heldUntil(error) };
    }
  }

  //: **A chat's answer that could not be saved waits here too** (L-general-6552), a row whose key starts `c-`: its
  //: `turn` is the saved turn's body, `chat` the chat's id, `began` the first held turn of a chat with none yet.
  //: Always sealed: an answer may quote a private note, and only the app can tell (`private_answers.py`).
  //: Answers null when there is no room, else what the page keeps of it: `landed` once it is in, `drop()` to let it go.
  const heldTurns = new Map(); // key -> { conv, landed, row }, while this page is open
  const isTurn = (item) => item.client_key.startsWith("c-");
  createNoteSafely.turn = async (turn, { conv, replaces = false, space, landed }) => {
    const key = `c-${turn.turn_key}`;
    if (conv.id === null) conv.began ||= key;
    const row = { turn, chat: conv.id, began: conv.began, replaces, held_space: ownSpace(conv.space ?? space ?? activeSpaceId()), client_key: key, queued_at: Date.now() };
    const kept = await outboxRow(row, true);
    const drop = () => (heldTurns.delete(key), writeNoteOutbox(noteOutbox().filter((item) => item.client_key !== key)));
    if (!kept || !writeNoteOutbox([...noteOutbox().filter((item) => item.client_key !== key), kept])) return null;
    const held = { drop, landed: false };
    heldTurns.set(key, { conv, row, landed: (...told) => ((held.landed = true), landed(...told)) });
    scheduleNoteOutboxFlush();
    return held;
  };
  //: As a question goes out, while the app still answers: the keys its answer would be sealed with.
  createNoteSafely.ready = async () => (await ensureModule("heldFiles")) && heldFilesKeep.scope().catch(() => null);

  //: The chat a first answer makes is written on the others that began with it, so a reload makes no second one.
  async function sendHeldTurn({ turn, chat, began, replaces, client_key: key, queued_at: at }, headers) {
    const id = chat ?? heldTurns.get(key)?.conv.id ?? null;
    const [method, path] = id === null ? ["POST", "/conversations"] : replaces ? ["PUT", `/conversations/${id}/turns/last`] : ["POST", `/conversations/${id}/turns`];
    const saved = await apiJson(path, { method, body: JSON.stringify({ ...turn, waited_ms: Math.max(0, Date.now() - at) }), silent: true, headers });
    if (id === null) writeNoteOutbox(noteOutbox().map((row) => (isTurn(row) && row.began === began ? { ...row, chat: saved.id } : row)));
    const live = heldTurns.get(key);
    heldTurns.delete(key);
    if (!live) return;
    live.conv.id ??= saved.id;
    live.landed(saved, id === null);
  }

  //: Said as a resend, and how long it waited: a 404 for one is never read as gone while a private space is shut, and one
  //: older than a "Delete everything" is refused (app_guards.py).
  const asHeld = (row) => ({ ...heldFor(row.held_space), "X-Held-For": String(Math.max(0, Date.now() - row.queued_at)) });

  //: Another tab may have sent this page's answer: sent again (saved once), so this chat learns where it went.
  async function sendHeldElsewhere() {
    for (const [key, { row }] of heldTurns) {
      if (waitsForItsSpace(row.held_space) || noteOutbox().some((item) => item.client_key === key)) continue;
      await sendHeldTurn(row, asHeld(row)).catch((error) => api.later(error) || heldTurns.delete(key));
    }
  }

  let noteOutboxTimer = 0;
  let noteOutboxFlushing = null;

  function scheduleNoteOutboxFlush() {
    clearTimeout(noteOutboxTimer);
    if (noteOutbox().length || heldTurns.size) noteOutboxTimer = setTimeout(flushNoteOutbox, NOTE_OUTBOX_RETRY_MS);
  }

  async function remindHeld(saved, reminder, headers) {
    const said = reminder && (await quickNoteReminder(saved.id, { ...reminder, due: new Date(reminder.due) }, headers));
    if (said) toast(said.trim());
  }

  //: Send every held note, oldest first. Stops at the first sign the server is
  //: still gone (or the notebook is locked) and tries again later; one at a
  //: time, so a resend can never race itself.
  function flushNoteOutbox() {
    if (noteOutboxFlushing) return noteOutboxFlushing;
    if ((!noteOutbox().length && !heldTurns.size) || !authToken()) return Promise.resolve(0);
    noteOutboxFlushing = (async () => {
      let sent = 0;
      await openNoteOutbox();
      for (const { client_key: next } of noteOutbox()) {
        //: Read afresh: another tab may have sent it, or the first answer of its chat has named the chat since.
        const item = noteOutbox().find((row) => row.client_key === next);
        if (!item) continue;
        const { queued_at: _queuedAt, edit_id: editId, blobs: hasFiles, held_reminder: heldReminder, held_space: space, sealed: _sealed, shut, ...payload } = item;
        //: Sealed, and its lock is shut; or a private space's, which only goes in from there.
        if (shut || waitsForItsSpace(space)) continue;
        const headers = asHeld(item);
        let files = [];
        let bytes = null;
        try {
          if (isTurn(item)) {
            await sendHeldTurn(item, headers);
            writeNoteOutbox(noteOutbox().filter((held) => held.client_key !== item.client_key));
            sent += 1;
            continue;
          }
          if (editId) {
            const { client_key: _key, ...edit } = payload;
            await apiJson(`/entries/${editId}`, { method: "PUT", body: JSON.stringify(edit), silent: true, headers });
            writeNoteOutbox(noteOutbox().filter((held) => held.client_key !== item.client_key));
            sent += 1;
            refreshEntries([editId]).catch(() => {});
            continue;
          }
          if (hasFiles) {
            //: Pictures first, for their real urls; the files attach once the note has an id.
            bytes = await quickNoteFiles.get(item.client_key);
            if (!bytes) break; // sealed, and the key is not here yet
            files = bytes.files;
            const urls = await quickNoteFiles.upload(bytes.images, noteIsPrivate({ ...payload, held_space: space }), headers);
            payload.content = stripStagedUrls(rewriteStagedUrls(payload.content, urls));
          }
          const saved = await apiJson("/entries", { method: "POST", body: JSON.stringify(payload), silent: true, headers });
          writeNoteOutbox(noteOutbox().filter((held) => held.client_key !== item.client_key));
          hasFiles && (await quickNoteFiles.drop(item.client_key));
          if (files.length) await uploadStagedFiles(saved.id, files, headers); // `/files`, each offered again if it fails
          sent += 1;
          pushEntryCreateUndo(saved, "Saved a note kept on this device");
          await remindHeld(saved, heldReminder, headers);
          if (saved.filing_state === "pending") watchFiling(saved, { quiet: true });
        } catch (error) {
          if (api.later(error)) {
            waitsFor = heldUntil(error) || waitsFor;
            break;
          }
          if (error.status === 423) continue; // its private space is shut
          giveBack(item, bytes, payload, error);
        }
      }
      await sendHeldElsewhere();
      if (sent) {
        toast(sent === 1 ? "What was kept on this device is in your notebook now." : `The ${sent} things kept on this device are in your notebook now.`);
        loadEntries().catch(() => {});
      }
      return sent;
    })().finally(() => {
      noteOutboxFlushing = null;
      renderNoteOutbox();
      scheduleNoteOutboxFlush();
    });
    return noteOutboxFlushing;
  }

  //: Answered and refused (a note over the size cap, say): resending would be
  //: refused forever, so the words go back where they can be fixed, Capture's
  //: box, after anything already in it. The row goes only once they are there.
  function giveBack(item, bytes, payload, error) {
    const words = isTurn(item) ? `${item.turn.question}\n\n${item.turn.answer}` : bytes ? item.content : stripStagedUrls(payload.content);
    if (!returnNoteToCapture(words, error.message, Boolean(item.sealed), isTurn(item) ? "An answer" : "A note")) return;
    heldTurns.delete(item.client_key);
    writeNoteOutbox(noteOutbox().filter((held) => held.client_key !== item.client_key));
    if (item.blobs) quickNoteFiles.drop(item.client_key);
    if (bytes) quickNoteFiles.toCaptureAgain(bytes);
  }

  function returnNoteToCapture(content, reason, shut, what) {
    const box = $("entry-content");
    if (!box) return false;
    if (shut) { // a private note's words stay one's
      prefs.set("captureDraftPrivate", true);
      createNoteSafely.lock.sync($("entry-private"), true);
    }
    if (content) box.value = box.value.trim() ? `${box.value}\n\n${content}` : content;
    box.dispatchEvent(new Event("input", { bubbles: true }));
    toastAction(`${what} kept on this device was refused (${reason}). It is back in Capture.`, "Open Capture", () => startNewNote(), { go: { open: "capture" } });
    return true;
  }

  //: One notice above the Capture box while anything is held, with a way to
  //: try now rather than wait out the timer.
  function renderNoteOutbox() {
    const notice = document.getElementById("note-outbox-notice");
    if (!notice) return;
    const held = noteOutbox();
    const count = held.length;
    notice.classList.toggle("hidden", !count);
    if (!count) return;
    const text = notice.querySelector(".note-outbox-text");
    const edits = held.filter((item) => item.edit_id).length;
    const turns = held.filter(isTurn).length;
    const parts = [[count - edits - turns, "note"], [edits, "edit"], [turns, "chat answer"]].filter(([n]) => n).map(([n, what]) => nounCount(n, what));
    setLabel(text, `ph:cloud-slash ${parts.join(", ").replace(/, ([^,]*)$/, " and $1")} ${count === 1 ? "is" : "are"} kept on this device until ${waitsFor}.`);
  }

  //: A held note is a pending row at the top of `#entry-list`, in the note
  //: card's shape, with no actions (each needs a server). Redrawn by every
  //: outbox write and by `renderEntries`; not under a filter or search (it has
  //: no category yet). Inserted, not appended: this may run after the list
  //: painted, when the script had to be fetched first.
  function renderPendingNoteRows() {
    const list = $("entry-list");
    if (!list) return;
    for (const old of list.querySelectorAll(":scope > li.pending-note")) old.remove();
    const filtered = noteSearch || activeCategory || draftsOnly || favouritesOnly;
    //: This space's alone; in All, none of a private space's, opened or not.
    const here = activeSpaceId();
    const shown = (item) => (here === "all" ? !mayBePrivate(item.held_space) : (item.held_space ?? here) === here);
    const held = filtered ? [] : noteOutbox().filter((item) => !item.edit_id && !isTurn(item) && !item.shut && shown(item));
    if (!held.length) return;
    const rows = document.createDocumentFragment();
    //: Newest first, as the list is.
    for (const item of held.slice().reverse()) {
      if (item.shut) item.content = "Private note";
      const li = document.createElement("li");
      li.className = "pending-note";
      li.dataset.pendingKey = item.client_key;
      //: Capture folds its title in as a leading `# Heading` (`withTitle`); the
      //: saved card shows that line as the title, so the held row does too.
      const [, heading, body] = /^# ([^\n]+)\n*([\s\S]*)$/.exec(item.content || "") || [null, "", item.content || ""];
      if (heading) {
        const title = document.createElement("p");
        title.className = "entry-title";
        title.textContent = heading;
        li.appendChild(title);
      }
      const content = document.createElement("p");
      content.className = "entry-content";
      renderNoteText(content, stripStagedUrls(body), []);
      li.appendChild(content);
      const meta = document.createElement("div");
      meta.className = "entry-meta note-meta";
      const waiting = chip("ph:cloud-slash Waiting to save", "item-label");
      waiting.title = `Kept here until ${waitsFor}`;
      waiting.setAttribute("aria-description", `Kept on this device until ${waitsFor}. It is sent on its own.`);
      meta.appendChild(waiting);
      if (item.blobs) meta.appendChild(chip("ph:paperclip Files kept with it", "item-label"));
      for (const tag of item.tags || []) meta.appendChild(chip(tag, "tag hashtag"));
      li.appendChild(meta);
      rows.appendChild(li);
    }
    list.insertBefore(rows, list.firstChild);
    noteWindow.masonry?.changed();
    $("empty-message")?.classList.add("hidden");
    $("browse")?.classList.remove("is-notebook-empty");
  }

  // --- Quick note --------------------------------------------------------------

  //: **The lock on a new note** (INBOX 1695 a): one Private toggle on the quick note, the capture
  //: card and the Capture page, all through `createNoteSafely.lock` (this file is the one copy). It
  //: starts as Settings' "New notes start private" says, or as the draft key says; pressing it makes
  //: this one note private (or readable). `ask` sends `private` only when the toggle differs from the
  //: setting, so null still follows Settings. `flip` keeps the choice under `key` (a draft).
  createNoteSafely.lock = {
    sync(button, on = Boolean(prefsCache?.new_notes_private)) {
      button.classList.add("lock-toggle");
      button.setAttribute("aria-pressed", String(on));
      button.querySelector("i").className = `ph ${on ? "ph-lock" : "ph-lock-open"} ph-lead`;
      let label = button.querySelector(".lock-toggle-label");
      if (!label) (label = document.createElement("span")).className = "lock-toggle-label", button.append(label);
      label.textContent = on ? "Private on" : "Private";
      button.title = on
        ? "Private: press to keep it readable"
        : "Press to make this note private";
    },
    ask(button = $("entry-private")) {
      if (!button) return {};
      const on = button.getAttribute("aria-pressed") === "true";
      return on === Boolean(prefsCache?.new_notes_private) ? {} : { private: on };
    },
    reset() {
      prefs.remove("captureDraftPrivate");
      this.sync($("entry-private"));
    },
    flip(button, key) {
      const on = button.getAttribute("aria-pressed") !== "true";
      this.sync(button, on);
      if (key) prefs.set(key, on);
      button.dispatchEvent(new Event("lock-toggled")); // its draft goes into the seal, or out of it
    },
  };

  function quickNoteBox() {
    return $("quick-note-text");
  }

  function quickNoteStatus(text, error = false) {
    const status = $("quick-note-status");
    status.textContent = text;
    status.classList.toggle("error", error);
  }

  function openQuickNote() {
    surfaceBuild("quickNote");
    const dialog = $("quick-note");
    if (!dialog) return;
    const box = quickNoteBox();
    if (!dialog.open) {
      let draft = "";
      try {
        draft = window.keepWords?.read?.(QUICK_NOTE_DRAFT_KEY) || prefs.get(QUICK_NOTE_DRAFT_KEY, null) || "";
      } catch {
        draft = "";
      }
      if (!box.value) box.value = draft;
      const held = noteOutbox().length;
      quickNoteStatus(
        held
          ? `${held === 1 ? "1 note is" : `${held} notes are`} waiting for the server on this device.`
          : draft
            ? "Your unsaved words are back."
            : "",
      );
      createNoteSafely.lock.sync($("quick-note-private"), Boolean(window.keepWords?.read?.(QUICK_NOTE_DRAFT_KEY)) || undefined);
      dialog.showModal();
    }
    //: The chips under the box (quickadd.js): a #tag is saved as a tag; a day
    //: or time is an offer of a reminder on the note, off until pressed,
    //: unless the words begin as a reminder does.
    quickAddAttach(box, "note", { offKinds: ["date", "time", "datetime", "duration", "recurrence"] });
    box.focus();
    box.setSelectionRange(box.value.length, box.value.length);
  }

  function keepQuickNoteDraft() {
    try {
      prefs.words(QUICK_NOTE_DRAFT_KEY, quickNoteBox().value, noteBoxPrivate($("quick-note-private")));
    } catch {
      // Storage blocked: the words are still in the box while it is open.
    }
  }

  //: `left` is what was typed while a save was away: it stays, as the next note.
  function clearQuickNote(left = "") {
    const box = quickNoteBox();
    box.value = left;
    quickAddClear(box);
    keepQuickNoteDraft();
    if (left) box.dispatchEvent(new Event("input", { bubbles: true })); // its own chips
  }

  //: What follows a note that reached the server, for every "saved to your notebook" path (the quick note,
  //: the capture card, a sketch, a web page, a picture's text): the toast with its way to the note (Open),
  //: the list refreshed, filing watched, the undo entry, and focus back where the
  //: person was. `opts`: `message` (the sentence, when the filing line does not
  //: fit), `undoLabel`, `opener` (the element to hand focus back to).
  function announceSavedNote(saved, reminded = "", opts = {}) {
    const pending = saved.filing_state === "pending";
    const said = opts.message || (pending ? "Saved. Filing it now." : `Filed under “${saved.category}”.`);
    //: With no model the filing's own answer is moments away: one message, not two (L-general-4656).
    const unsaid = pending && !opts.message && aiIsOff();
    if (!unsaid || reminded) toastAction((unsaid ? "Saved." : said) + reminded, "Open it", () => flashEntry(saved.id), { go: { open: "entry", id: saved.id } });
    //: In the list now, not when filing settles: measured, 2 to 4 s later
    //: on every tab but the dashboard when this waited on the watch.
    refreshEntries([saved.id]).then(() => flashSavedRow(saved.id)).catch(() => {});
    if (pending) watchFiling(saved);
    pushEntryCreateUndo(saved, opts.undoLabel || "Created a note");
    //: After this tick: a pad or dialog closes on the save's return.
    setTimeout(() => focusOpener(opts.opener), 0);
  }

  //: **Where the note went** (audit 1031 N10): the new row lights for a moment
  //: where the list is on screen, and is brought into view only if it is not,
  //: so a note filed below the favourites is still seen arriving. The Notes
  //: tab, its filters and the person's place are left alone; the toast's Open
  //: is the full jump.
  function flashSavedRow(id) {
    const card = noteRowFor(id);
    if (!card || card.getClientRects().length === 0) return;
    card.scrollIntoView({ block: "nearest", behavior: "auto" });
    card.classList.remove("flash");
    void card.offsetWidth;
    card.classList.add("flash");
    setTimeout(() => card.classList.remove("flash"), 2700);
  }

  //: A pad or dialog that closed on a save hands focus back to what opened it; when that is gone or hidden
  //: (a menu row, the palette), to the current tab's button rather than `body`, the top of the page.
  function focusOpener(opener) {
    if (document.activeElement && document.activeElement !== document.body) return;
    const shown = (el) => el?.isConnected && el !== document.body && el.getClientRects().length > 0;
    const target = shown(opener) ? opener : document.querySelector('[role="tab"][aria-selected="true"]');
    target?.focus({ preventScroll: true });
  }

  let quickNoteSaving = false;

  async function saveQuickNote() {
    if (quickNoteSaving) return;
    const sent = quickNoteBox().value;
    const staged = quickNoteFiles.sending();
    const content = [sent.trim(), staged.lines].filter(Boolean).join("\n\n") || staged.names; // a note of files alone is named by them
    if (!content) {
      quickNoteStatus("Write something first, then save.", true);
      return;
    }
    quickNoteSaving = true;
    const button = $("quick-note-save");
    button.disabled = true;
    quickNoteStatus("Saving…");
    try {
      const slots = await quickAddSlots(quickNoteBox());
      const repeat = { recurring: slots?.recurring || "none" };
      const heldReminder = slots?.due ? { title: slots.title, due: slots.due.toISOString(), ...repeat, ...quickNoteReminder.detail(slots) } : null;
      const result = await createNoteSafely({ content, tags: slots?.tags || [], ...createNoteSafely.lock.ask($("quick-note-private")) }, { heldReminder, held: staged.held });
      quickNoteFiles.remove(staged.items);
      const now = quickNoteBox().value;
      const left = now.startsWith(sent) ? now.slice(sent.length).trimStart() : now;
      clearQuickNote(left);
      if (left.trim()) quickNoteStatus("Saved. What you typed since is still here.");
      else $("quick-note").close();
      if (result.queued) {
        //: The reminder chip needs the saved note's id, which a held note does
        //: not have yet: it is held with the note and set when the note goes in.
        toast(`Saved on this device. It goes into your notebook as soon as ${result.queued}.${heldReminder ? " Its reminder is set then too." : ""}`);
        return;
      }
      const saved = result.saved;
      if (staged.held.files.length) uploadStagedFiles(saved.id, staged.held.files);
      announceSavedNote(saved, slots?.due ? await quickNoteReminder(saved.id, slots) : slots?.ask ? ` No reminder was set. ${slots.ask}` : "");
    } catch (error) {
      //: Refused or failed and not held: the words stay in the box and in storage, the reason under them.
      //: The password prompt (a private note, private notes locked) closed the box to be seen: "Not now" brings it back.
      if (!$("quick-note").open) openQuickNote();
      quickNoteStatus(error.message, true);
    } finally {
      quickNoteSaving = false;
      button.disabled = false;
    }
  }

  //: The reminder the note's chips said, on the note itself: answers the words the toast adds.
  async function quickNoteReminder(entryId, slots, headers = {}) {
    try {
      const text = (slots.title.split("\n")[0] || "Quick note").slice(0, 100);
      const said = { priority: "normal", recurring: slots.recurring || "none", ...quickNoteReminder.detail(slots) };
      const reminder = await apiJson("/reminders", {
        method: "POST",
        headers,
        body: JSON.stringify({ text, due_at: slots.due.toISOString(), entry_id: entryId, ...said }),
      });
      loadReminders();
      reminderMadeUndo(reminder);
      return ` Reminder set: ${relativeWhen(reminder.due_at)}.`;
    } catch (error) {
      return ` The reminder was not set: ${error.message}`;
    }
  }
  //: The reading cuts who and where out of the title ("Dinner with Sam at Nonna's on Friday" is "Dinner"), so the
  //: reminder is given them: its row said only "Dinner". A note held offline carries them the same way.
  quickNoteReminder.detail = (slots) => {
    const { location = slots.location, people = slots.people } = slots.reading?.slots || {};
    return { ...(location ? { location } : {}), ...(people?.length ? { people } : {}) };
  };

  //: The full composer: the words move (after anything Capture already holds) and the popup's copy is cleared.
  function quickNoteToCapture() {
    const text = quickNoteBox().value;
    $("quick-note").close();
    startNewNote();
    const box = $("entry-content");
    if (text.trim()) {
      box.value = box.value.trim() ? `${box.value}\n\n${text}` : text;
      box.dispatchEvent(new Event("input", { bubbles: true }));
      clearQuickNote();
    }
    box.setSelectionRange(box.value.length, box.value.length);
    quickNoteFiles.toCapture();
  }

  // --- A pasted link, offered as the page -------------------------------------
  //
  // A bare http(s) address pasted into Capture or Quick note stays as typed. When
  // the web is allowed (Settings, Web search; off by default, and this app goes
  // online for nothing else here) a toast offers to save the page itself as a
  // note, its title, its text and its address, through the web clipper
  // (`POST /links/clip`, core/webclip.py), which had no door in the interface at
  // all. The fetch is made only on that press. With the web off nothing is
  // offered, so the toast never promises what the app will then refuse.
  const PASTED_LINK = /^https?:\/\/\S+$/i;

  async function clipPastedLink(url) {
    const progress = toastProgress("Reading the page…");
    try {
      const note = await apiJson("/links/clip", { method: "POST", body: JSON.stringify({ url }) });
      pushEntryCreateUndo(note, "Clipped a page as a note");
      progress.done(`Saved “${note.source_title || url}” as a note, filing it now.`, {
        actionLabel: "Open it",
        onAction: () => flashEntry(note.id),
        go: { open: "entry", id: note.id },
      });
      refreshEntries([note.id]).catch(() => {});
      if (note.filing_state === "pending") watchFiling(note, { quiet: true });
    } catch (error) {
      progress.done(error.message || "Couldn't read that page.", { isError: true });
    }
  }

  document.addEventListener("paste", (event) => {
    if (!event.target.closest?.("#quick-note, #capture")) return;
    if (!(prefsCache && prefsCache.web_search_enabled)) return;
    const text = (event.clipboardData?.getData("text/plain") || "").trim();
    if (text.length > 2000 || !PASTED_LINK.test(text)) return;
    toastAction("That is a link. Save the page it points to as a note of its own?", "Clip the page", () => clipPastedLink(text));
  });

  //: The dialog's own wiring waits for its template (`onSurface`): a `$` here at load would build it at boot.
  onSurface("quickNote", () => {
    const box = quickNoteBox();
    box.addEventListener("input", () => {
      keepQuickNoteDraft();
      if ($("quick-note-status").classList.contains("error")) quickNoteStatus("");
    });
    //: **Rich paste, as the document and the capture box have it** (L-world-class-50). The
    //: converter is documents.js's own (`docHtmlToMarkdown`, in the Library bundle), so the
    //: paste is taken, the bundle fetched, and the words typed in with `insertText` (the
    //: box's undo keeps them). Ctrl+Shift+V pastes plain, as everywhere.
    let plainPaste = false;
    box.addEventListener("keydown", (event) => {
      plainPaste = (event.ctrlKey || event.metaKey) && event.shiftKey && event.key.toLowerCase() === "v";
      if (event.key === "Enter" && (event.ctrlKey || event.metaKey) && !event.isComposing) {
        event.preventDefault();
        saveQuickNote();
      }
    });
    box.addEventListener("paste", (event) => {
      const html = event.clipboardData?.getData("text/html") || "";
      const plain = event.clipboardData?.getData("text/plain") || "";
      const asPlain = plainPaste;
      plainPaste = false;
      if (!html || asPlain || event.clipboardData.files.length) return;
      event.preventDefault();
      ensureModule("library").then((ok) => {
        let text = ok && docHtmlIsRich(html) ? docHtmlToMarkdown(html) : "";
        const { value, selectionStart: from, selectionEnd: to } = box;
        //: A block starts its own line, as in the document (`docRichPasteEvent.fit`).
        if (text) text = docRichPasteEvent.fit(text, value.slice(value.lastIndexOf("\n", from - 1) + 1, from), value.slice(to, (value.indexOf("\n", to) + 1 || value.length + 1) - 1));
        text ||= plain;
        box.focus();
        if (!document.execCommand("insertText", false, text)) box.setRangeText(text, from, to, "end");
        box.dispatchEvent(new Event("input", { bubbles: true }));
      });
    });
    $("quick-note-save").addEventListener("click", saveQuickNote);
    $("quick-note-more").addEventListener("click", quickNoteToCapture);
    $("quick-note-private").addEventListener("click", (event) => createNoteSafely.lock.flip(event.currentTarget));
    $("quick-note-private").addEventListener("lock-toggled", keepQuickNoteDraft);
    $("quick-note-close").addEventListener("click", () => $("quick-note").close());
    //: Its draft, opened after the dialog was: into the box if that is still empty.
    document.addEventListener("words-back", (event) => {
      const { detail } = event;
      if (detail.key !== QUICK_NOTE_DRAFT_KEY || quickNoteBox().value === detail.text) return;
      if (quickNoteBox().value.trim()) return event.preventDefault(); // other words are in it: the draft waits
      if (!$("quick-note").open) return;
      quickNoteBox().value = detail.text;
      if (detail.scope === "vault") createNoteSafely.lock.sync($("quick-note-private"), true);
    });
    document.addEventListener("words-away", ({ detail }) => {
      if (detail.key === QUICK_NOTE_DRAFT_KEY && quickNoteBox().value === detail.text) quickNoteBox().value = "";
    });
  });

  //: A note saved in a stand-alone window (capture.html, clip.html) lands on this
  //: window's Undo stack and Redo list (INBOX 898); the reply tells that window
  //: it need not offer an Undo of its own (standalone-undo.js). This file is loaded
  //: in the quick capture window too, for its save alone: only the app's window
  //: answers, and only it sends what that window held.
  let appChannel = null;
  if (!document.getElementById("capture-text")) {
    try {
      appChannel = new BroadcastChannel("memorymap-undo");
      appChannel.onmessage = (event) => {
        if (event.data?.type !== "note-made" || event.data.id == null) return;
        pushEntryCreateUndo({ id: event.data.id }, event.data.label || "Saved a note");
        refreshEntries([event.data.id]).catch(() => {});
        appChannel.postMessage({ type: "note-made-ack", id: event.data.id });
      };
    } catch {
      // No BroadcastChannel: the stand-alone window offers its own Undo.
    }
    window.addEventListener("storage", ({ key }) => {
      if (key !== NOTE_OUTBOX_KEY) return;
      renderNoteOutbox();
      renderPendingNoteRows();
      scheduleNoteOutboxFlush();
    });
  }

  (() => {
    //: The Capture page's button (capture-ask.js sends its ask): wired here, not at boot. Its state is
    //: the draft's (`captureDraftPrivate`), put back on load; until then (3 s) the button is the setting's.
    onSurface("notes", () => {
      const capturePrivate = $("entry-private");
      capturePrivate.addEventListener("click", () => createNoteSafely.lock.flip(capturePrivate, "captureDraftPrivate"));
      if (prefs.has("captureDraftPrivate")) createNoteSafely.lock.sync(capturePrivate, prefs.get("captureDraftPrivate") === "true");
    });
    onSurface("notes", () => { $("note-outbox-retry")?.addEventListener("click", () => flushNoteOutbox()); renderNoteOutbox(); });
    //: Back on the network the browser knows about (a laptop's wifi), as well
    //: as the server answering again.
    window.addEventListener("online", () => flushNoteOutbox());
    document.addEventListener("spacechange", () => flushNoteOutbox()); // a private space's go in from there
    document.addEventListener("notebook-erased", () => (outboxOpen.clear(), heldTurns.clear())); // vault-unlock.js
    //: A modal dialog is drawn in the top layer, above the lock screen, so a
    //: lock closes Quick note (its words wait in storage, as Capture's draft
    //: does) rather than leaving them readable over it; an unlock sends
    //: whatever was held while the notebook was locked.
    const lock = $("lock-overlay");
    if (lock) {
      new MutationObserver(() => {
        if (lock.classList.contains("hidden")) return void flushNoteOutbox();
        $("quick-note").close();
        if (lock.dataset.mode === "prompt") return; // a question over an open notebook, not a lock
        outboxOpen.clear();
        heldTurns.clear();
        appChannel?.postMessage({ type: "locked" }); // the quick capture window empties too (capture.js)
      }).observe(lock, { attributes: true, attributeFilter: ["class"] });
    }
    renderNoteOutbox();
    flushNoteOutbox();
  })();

  //: The clipboard's text as a new note, filed by Atlas like any capture
  //: (`createNoteSafely`, the quick note's path, so a note pasted while the
  //: server is gone waits in the outbox rather than being lost). Undo bins it.
  //: Here, not settings-wiring.js, since 2026-10-06: a chord's work, loaded on
  //: first use (`LAZY_ENTRY_POINTS.quickNote`), beside the function it calls.
  async function pasteClipboardAsNote() {
    let text = "";
    try {
      text = ((await navigator.clipboard.readText()) || "").trim();
    } catch {
      toast(voiceLine("failed", "read the clipboard here", "paste into Capture instead"), "info");
      return;
    }
    if (!text) return toast("There is no text on the clipboard to save.", "info");
    const result = await createNoteSafely({ content: text }).catch((error) => {
      toast(error.message, true);
      return null;
    });
    if (!result) return;
    if (result.queued) return toast(voiceLine("done", `Saved on this device. It goes into your notebook as soon as ${result.queued}`));
    const id = result.saved.id;
    refreshEntries([id]);
    const bin = async () => {
      await apiJson(`/entries/${id}`, { method: "DELETE" });
      refreshEntries([id]);
    };
    const back = async () => {
      await apiJson(`/entries/${id}/restore`, { method: "POST" });
      refreshEntries([id]);
    };
    const action = pushUndo("Pasted a note", bin, back);
    toastAction("Saved what you copied as a new note.", "Undo", async () => {
      settleUndoFromToast(action);
      await bin();
    });
  }

  Object.assign(window, { announceSavedNote, clipPastedLink, createNoteSafely, flushNoteOutbox, noteEditOutboxAdd, noteOutbox, noteOutboxAdd, openQuickNote, pasteClipboardAsNote, quickNoteReminder, renderPendingNoteRows });
})();
