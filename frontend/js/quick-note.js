// quick-note.js: Quick note, and the outbox every note box shares (INBOX 434,
// the owner: "make the note filing and how the user can make notes the
// fastest, most reliable and easiest thing to use the user has ever seen").
//
// A lazy piece (app.js `LAZY_MODULES.quickNote`), fetched a few seconds after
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
      return (Array.isArray(list) ? list : []).map((item) => (item.sealed ? { ...item, ...(outboxOpen.get(item.client_key) || { shut: true }) } : item));
    } catch {
      return [];
    }
  }

  //: One held row, sealed first when its note is private. Null when it has to be and cannot be.
  async function outboxRow({ client_key, edit_id, queued_at, ...body }, shut) {
    if (!shut) return { ...body, client_key, edit_id, queued_at };
    const sealed = (await ensureModule("heldFiles")) ? await heldFilesKeep.seal(JSON.stringify(body)).catch(() => null) : null;
    if (!sealed) return null;
    outboxOpen.set(client_key, body);
    return { client_key, edit_id, queued_at, sealed };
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
    const rows = list.map(({ client_key, edit_id, queued_at, sealed, ...body }) => (sealed ? { client_key, edit_id, queued_at, sealed } : { ...body, client_key, edit_id, queued_at }));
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

  //: The server is gone, rather than answering no: `fetch` itself threw.
  function noteServerGone(error) {
    return error instanceof TypeError;
  }

  //: The bytes staged pictures and files are, sealed in IndexedDB: quick-note-files.js.
  //: A staged picture is `![name](staged:key)`; with its bytes gone it is only its name.
  const stripStagedUrls = (text) => String(text || "").replace(/!\[([^[\]\n]*)\]\(staged:[^()\n]*\)/g, "[$1]");

  const spaceIsPrivate = (id) => Boolean(spacesCache.find((space) => space.id === id)?.is_private);
  const noteIsPrivate = (body) => (body.private ?? Boolean(prefsCache?.new_notes_private)) || spaceIsPrivate(body.held_space ?? activeSpaceId());

  //: Hold a note for later. Answers whether it is held; with `held` ({images, files}) a promise of that.
  function noteOutboxAdd(body, held) {
    const key = body.client_key || newNoteClientKey();
    //: `held_space`: it goes into the space it was written in, wherever the person is when the server answers.
    const push = async (extra) => {
      const row = await outboxRow({ ...body, ...extra, held_space: activeSpaceId(), client_key: key, queued_at: Date.now() }, noteIsPrivate(body));
      const written = Boolean(row) && writeNoteOutbox([...noteOutbox(), row]);
      scheduleNoteOutboxFlush();
      return written;
    };
    if (!held || !(held.images.length || held.files.length)) return push({});
    return quickNoteFiles.put(key, held).then(async (stored) => {
      if (stored && (await push({ blobs: true }))) return true;
      stored && quickNoteFiles.drop(key);
      return false;
    });
  }

  //: **An edit is held like a new note** (audit 1031 N47): the same list, the
  //: same retry, the same notice. One held edit per note: the newest words go
  //: out with the `base_hash` of the text the form first opened on, so a change
  //: made elsewhere meanwhile is still refused, not overwritten.
  async function noteEditOutboxAdd(id, body, shut = false) {
    const earlier = noteOutbox().find((item) => item.edit_id === id);
    //: The one that waits is sealed and not open here: its `base_hash` is not to be had, so the form keeps the words.
    if (earlier?.shut) return false;
    const held = { ...body, edit_id: id, client_key: earlier?.client_key || `e-${newNoteClientKey()}`, queued_at: Date.now() };
    if (earlier) held.base_hash = earlier.base_hash;
    const row = await outboxRow(held, shut || Boolean(earlier?.sealed));
    const written = Boolean(row) && writeNoteOutbox([...noteOutbox().filter((item) => item.client_key !== held.client_key), row]);
    scheduleNoteOutboxFlush();
    return written;
  }

  //: Save a note, or hold it when the server is gone. Answers `{ saved }` or
  //: `{ queued: true }`; a refusal (a 4xx, a 5xx) is thrown as it would be.
  //: `heldReminder` (L497): the quick note's reminder chip, kept with a held
  //: note and set once the note is in and has an id; never sent as the note.
  //: `held` ({images, files}): the pictures the words name by a staged address, sent first, and the files that wait
  //: for the note's id; kept with the note when the server is gone.
  async function createNoteSafely(body, { online = false, heldReminder = null, held = null } = {}) {
    const payload = { defer_filing: true, inline_tags: true, ...body };
    payload.client_key = payload.client_key || newNoteClientKey();
    try {
      const urls = held?.images.length ? await quickNoteFiles.upload(held.images, noteIsPrivate(payload)) : {};
      return { saved: await apiJson("/entries", { method: "POST", body: JSON.stringify({ ...payload, content: rewriteStagedUrls(payload.content, urls) }) }) };
    } catch (error) {
      //: `online`: the caller needs the new note's id (files to attach), so it is never held for later.
      if (online || !noteServerGone(error) || !(await noteOutboxAdd(heldReminder ? { ...payload, held_reminder: heldReminder } : payload, held))) throw error;
      return { queued: true };
    }
  }

  let noteOutboxTimer = 0;
  let noteOutboxFlushing = null;

  function scheduleNoteOutboxFlush() {
    clearTimeout(noteOutboxTimer);
    if (noteOutbox().length) noteOutboxTimer = setTimeout(flushNoteOutbox, NOTE_OUTBOX_RETRY_MS);
  }

  //: Send every held note, oldest first. Stops at the first sign the server is
  //: still gone (or the notebook is locked) and tries again later; one at a
  //: time, so a resend can never race itself.
  function flushNoteOutbox() {
    if (noteOutboxFlushing) return noteOutboxFlushing;
    if (!noteOutbox().length || !authToken()) return Promise.resolve(0);
    noteOutboxFlushing = (async () => {
      let sent = 0;
      await openNoteOutbox();
      for (const item of noteOutbox()) {
        const { queued_at: _queuedAt, edit_id: editId, blobs: hasFiles, held_reminder: heldReminder, held_space: space, sealed: _sealed, shut, ...payload } = item;
        //: Sealed, and its lock is shut; or a private space's, which only goes in from there.
        if (shut || (space !== undefined && space !== activeSpaceId() && spaceIsPrivate(space))) continue;
        const headers = space === undefined || hasFiles || heldReminder ? {} : { "X-Workspace-ID": space };
        let files = [];
        let bytes = null;
        try {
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
            const urls = await quickNoteFiles.upload(bytes.images, noteIsPrivate(payload));
            payload.content = stripStagedUrls(rewriteStagedUrls(payload.content, urls));
          }
          const saved = await apiJson("/entries", { method: "POST", body: JSON.stringify(payload), silent: true, headers });
          writeNoteOutbox(noteOutbox().filter((held) => held.client_key !== item.client_key));
          hasFiles && (await quickNoteFiles.drop(item.client_key));
          if (files.length) await uploadStagedFiles(saved.id, files); // `/files`, each offered again if it fails
          sent += 1;
          pushEntryCreateUndo(saved, "Saved a note kept on this device");
          if (heldReminder) {
            const said = await quickNoteReminder(saved.id, { ...heldReminder, due: new Date(heldReminder.due) });
            if (said) toast(said.trim());
          }
          if (saved.filing_state === "pending") watchFiling(saved, { quiet: true });
        } catch (error) {
          if (noteServerGone(error) || error.isLockout || !error.status || error.status >= 500 || error.status === 429) break;
          if (error.status === 423) continue; // its private space is shut
          //: Answered and refused (a note over the size cap, say): resending
          //: would be refused forever, so the words go back where they can be
          //: fixed, Capture's box, after anything already in it.
          writeNoteOutbox(noteOutbox().filter((held) => held.client_key !== item.client_key));
          hasFiles && quickNoteFiles.drop(item.client_key);
          returnNoteToCapture(bytes ? item.content : stripStagedUrls(payload.content), error.message, Boolean(item.sealed));
          if (bytes) quickNoteFiles.toCaptureAgain(bytes);
        }
      }
      if (sent) {
        toast(sent === 1 ? "What was kept on this device is in your notebook now." : `The ${sent} things kept on this device are in your notebook now.`);
        loadEntries().catch(() => {});
      }
      return sent;
    })().finally(() => {
      noteOutboxFlushing = null;
      scheduleNoteOutboxFlush();
    });
    return noteOutboxFlushing;
  }

  function returnNoteToCapture(content, reason, shut) {
    const box = $("entry-content");
    if (!box || !content) return;
    if (shut) { // a private note's words stay one's
      prefs.set("captureDraftPrivate", true);
      createNoteSafely.lock.sync($("entry-private"), true);
    }
    box.value = box.value.trim() ? `${box.value}\n\n${content}` : content;
    box.dispatchEvent(new Event("input", { bubbles: true }));
    toastAction(`A note kept on this device was refused (${reason}). It is back in Capture.`, "Open Capture", () => startNewNote(), { go: { open: "capture" } });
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
    const notes = count - edits;
    const parts = [notes && (notes === 1 ? "1 note" : `${notes} notes`), edits && (edits === 1 ? "1 edit" : `${edits} edits`)].filter(Boolean);
    setLabel(text, `ph:cloud-slash ${parts.join(" and ")} ${count === 1 ? "is" : "are"} kept on this device until the server answers.`);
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
    const held = filtered ? [] : noteOutbox().filter((item) => !item.edit_id);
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
      waiting.title = "Kept here until the server answers";
      waiting.setAttribute("aria-description", "Kept on this device until the server answers. It is sent on its own.");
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
    if (!unsaid || reminded) toastAction((unsaid ? "Saved." : said) + reminded, "Open", () => flashEntry(saved.id), { go: { open: "entry", id: saved.id } });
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
      const heldReminder = slots?.due ? { title: slots.title, due: slots.due.toISOString(), recurring: slots.recurring || "none" } : null;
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
        toast(`Saved on this device. It goes into your notebook as soon as the server answers.${heldReminder ? " Its reminder is set then too." : ""}`);
        return;
      }
      const saved = result.saved;
      if (staged.held.files.length) uploadStagedFiles(saved.id, staged.held.files);
      announceSavedNote(saved, slots?.due ? await quickNoteReminder(saved.id, slots) : slots?.ask ? ` No reminder was set. ${slots.ask}` : "");
    } catch (error) {
      //: Refused or failed and not held: the words stay in the box and in storage, the reason under them.
      quickNoteStatus(error.message, true);
    } finally {
      quickNoteSaving = false;
      button.disabled = false;
    }
  }

  //: The reminder the note's chips said, on the note itself: answers the words the toast adds.
  async function quickNoteReminder(entryId, slots) {
    try {
      const text = (slots.title.split("\n")[0] || "Quick note").slice(0, 100);
      const reminder = await apiJson("/reminders", {
        method: "POST",
        body: JSON.stringify({ text, due_at: slots.due.toISOString(), entry_id: entryId, priority: "normal", recurring: slots.recurring || "none" }),
      });
      loadReminders();
      reminderMadeUndo(reminder);
      return ` Reminder set: ${relativeWhen(reminder.due_at)}.`;
    } catch (error) {
      return ` The reminder was not set: ${error.message}`;
    }
  }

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
        actionLabel: "Open",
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
  });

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
    //: Its draft, opened after the dialog was: into the box if that is still empty.
    document.addEventListener("words-back", ({ detail }) => {
      if (detail.key !== QUICK_NOTE_DRAFT_KEY || !document.getElementById("quick-note")?.open || quickNoteBox().value) return;
      quickNoteBox().value = detail.text;
      if (detail.scope === "vault") createNoteSafely.lock.sync($("quick-note-private"), true);
    });
    //: A modal dialog is drawn in the top layer, above the lock screen, so a
    //: lock closes Quick note (its words wait in storage, as Capture's draft
    //: does) rather than leaving them readable over it; an unlock sends
    //: whatever was held while the notebook was locked.
    const lock = $("lock-overlay");
    if (lock) {
      new MutationObserver(() => {
        if (lock.classList.contains("hidden")) return void flushNoteOutbox();
        outboxOpen.clear();
        $("quick-note").close();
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
    if (result.queued) return toast(voiceLine("done", "Saved here; it is sent when the app's server is back"));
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

  //: Moved from chat.js on 2026-10-07 (boot gzip budget): a press's work,
  //: loaded on first use (`LAZY_ENTRY_POINTS.quickNote`).

  // One-click capture from a chat answer. The text-selection popup's "Save as
  // draft note" already reaches chat bubbles, but only for whatever's
  // highlighted: this needs no selection at all, so the whole answer is one
  // press away instead of a select-then-click.
  //: **A conversation, kept as a document.**
  //:
  //: The transcript already exports as a file (the menu's Export row); this keeps it
  //: *inside* the notebook, where it is searchable, linkable and editable like
  //: everything else. Titled after the conversation so the Documents list reads
  //: as a list of conversations rather than of dated blobs.
  async function saveChatAsDocument() {
    const text = chatTranscriptText();
    if (!text) return toast("There is nothing to save yet.");
    const title = ($("chat-title")?.textContent || "Chat").trim();
    try {
      const doc = await apiJson("/documents", {
        method: "POST",
        body: JSON.stringify({
          title: `${title}: chat`,
          content: `# ${title}\n\n${text}\n`,
        }),
      });
      chatWriteRecord("chatDocumentUndo", doc);
      toastAction("Saved to your documents.", "Open it", () => {
        switchTab("documents");
        openDocument(doc.id);
      }, { go: { open: "doc", id: doc.id } });
    } catch (error) {
      toast(error.message || voiceLine("failed", "save that document"), true);
    }
  }

  //: **Chat's Make a mind map** (`chatKeep("map", text, name)`; "doc" is Save this chat as a document) (MINDMAP_PLAN.md §12.3 item 3): an answer, or
  //: the whole conversation, outlined as a map by the same build a note's
  //: Make a mind map uses (`/whiteboard/maps/from-text`), so no model is
  //: needed. Lives here, not in chat.js, to stay out of the boot budget.
  async function chatKeep(kind, text, name) {
    if (kind === "doc") return saveChatAsDocument();
    const body = (text || "").trim();
    if (!body) return toast("There is nothing to map yet.");
    try {
      const board = await apiJson("/whiteboard/maps/from-text", {
        method: "POST",
        body: JSON.stringify({ name: name || "", text: body }),
      });
      pushBinPairUndo("Made a mind map from a chat", `/entries/${board.id}`, `/entries/${board.id}/restore`, true, () => refreshEntries([board.id]));
      //: Opened in the map editor as a proposal (MINDMAP_PLAN 12.3 item 3):
      //: the topics are the map's own, and the bar over them keeps or
      //: discards the whole proposal (discard is the bin, so Undo still has it).
      await openWhiteboardBoard(board.id);
      chatProposalBar(board);
    } catch (error) {
      toast(error.message || voiceLine("failed", "make a mind map from this chat"), true);
    }
  }

  function chatProposalBar(board) {
    document.querySelector(".wb-map-proposal")?.remove();
    const host = document.getElementById("whiteboard-container");
    if (!host) return;
    const bar = document.createElement("div");
    bar.className = "wb-map-proposal dock";
    bar.setAttribute("role", "group");
    bar.setAttribute("aria-label", "A proposed map");
    const words = document.createElement("span");
    words.textContent = `A proposed map: ${board.title}`;
    const keep = document.createElement("button");
    keep.type = "button";
    keep.className = "btn btn-primary btn-sm";
    keep.textContent = "Keep the map";
    keep.addEventListener("click", () => {
      bar.remove();
      toast(voiceLine("done", `Kept \u201c${board.title}\u201d`));
    });
    const drop = document.createElement("button");
    drop.type = "button";
    drop.className = "btn btn-ghost btn-sm";
    drop.textContent = "Discard it";
    drop.addEventListener("click", async () => {
      try {
        await apiJson(`/entries/${board.id}`, { method: "DELETE" });
        bar.remove();
        await refreshEntries([board.id]);
        switchTab("chat");
        offerUndo(
          "Discarded a proposed map",
          "Discarded the proposed map.",
          () => apiJson(`/entries/${board.id}/restore`, { method: "POST" }).then(() => refreshEntries([board.id])),
          () => apiJson(`/entries/${board.id}`, { method: "DELETE" }).then(() => refreshEntries([board.id])),
        );
      } catch (error) {
        toast(error.message || "The proposed map could not be discarded.", true);
      }
    });
    bar.append(words, keep, drop);
    host.append(bar);
    keep.focus({ preventScroll: true });
  }

  async function saveChatAnswerAsNote(question, answer) {
    try {
      const content = question ? `${question}\n\n${answer}` : answer;
      const made = await apiJson("/entries", {
        method: "POST",
        body: JSON.stringify({ content, tags: ["chat"], is_draft: true, defer_filing: true }),
      });
      pushEntryCreateUndo(made, "Saved a chat answer as a note");
      toast(voiceLine("done", "Saved as a draft note"));
      // Unconditional, not gated on the Notes tab being the one currently
      // open. Reported: a note saved from Chat "didn't show up in the
      // drafts" - it *was* saved, but `entries` (the in-memory list Notes
      // renders from) was never refetched, since switchTab("notes") doesn't
      // reload it either. The stale list only caught up whenever something
      // else happened to call loadEntries() next. refreshAfterToolChanges()
      // already calls this with no such guard, for the same reason.
      refreshEntries([made.id]);
    } catch (error) {
      toast(error.message || voiceLine("failed", "save that note"), true);
    }
  }

  // Same one-click idea for reminders. No AI parse and no due-date prompt, 
  // either would need a round trip or a decision before anything is saved,
  // which is exactly what "one click" was asked to avoid, so this picks a
  // plain default (tomorrow, 9am) and creates the reminder right away; the
  // toast's "Edit" action jumps straight to it in the Reminders tab for
  // anyone who wants a different time.
  async function reminderFromChatAnswer(answer) {
    const text = answer.length > 100 ? answer.slice(0, 97).trim() + "…" : answer;
    const due = new Date();
    due.setDate(due.getDate() + 1);
    due.setHours(9, 0, 0, 0);
    try {
      const reminder = await apiJson("/reminders", {
        method: "POST",
        body: JSON.stringify({
          text: `Follow up: ${text}`,
          due_at: due.toISOString(),
          priority: "normal",
          recurring: "none",
        }),
      });
      askNotificationPermission();
      loadReminders();
      reminderMadeUndo(reminder);
      toastAction("Reminder set for tomorrow, 9am.", "Edit", () => {
        editingReminderId = reminder.id;
        return flashReminder(reminder.id);
      }, { go: { open: "reminder", id: reminder.id } });
    } catch (error) {
      toast(error.message || voiceLine("failed", "set a reminder"), true);
    }
  }

  //: A note saved in a stand-alone window (capture.html, clip.html) lands on this
  //: window's Undo stack and Redo list (INBOX 898); the reply tells that window
  //: it need not offer an Undo of its own (standalone-undo.js).
  try {
    const standaloneNotes = new BroadcastChannel("memorymap-undo");
    standaloneNotes.onmessage = (event) => {
      if (event.data?.type !== "note-made" || event.data.id == null) return;
      pushEntryCreateUndo({ id: event.data.id }, event.data.label || "Saved a note");
      refreshEntries([event.data.id]).catch(() => {});
      standaloneNotes.postMessage({ type: "note-made-ack", id: event.data.id });
    };
  } catch {
    // No BroadcastChannel: the stand-alone window offers its own Undo.
  }

  Object.assign(window, { announceSavedNote, chatKeep, clipPastedLink, createNoteSafely, flushNoteOutbox, noteEditOutboxAdd, noteOutbox, noteOutboxAdd, openQuickNote, pasteClipboardAsNote, quickNoteReminder, reminderFromChatAnswer, renderPendingNoteRows, saveChatAnswerAsNote });
})();
