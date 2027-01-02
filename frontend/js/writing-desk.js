// writing-desk.js: the writing desk's model passes (compose, name the
// draft, save it as a note), loaded on the first press of one of its
// buttons (lazy-entries.js `LAZY_MODULES.writingDesk`). Moved out of chat-agent.js
// on 2026-10-10 when the boot scripts passed their gzip total; every
// function here is reached by a gesture and read by no caller, the shape
// `LAZY_ENTRY_POINTS` stands in for.

//: **One pass at the desk, streamed.** Measured before this: a draft against
//: a stand-in model server took 22.9 seconds to arrive and arrived in one
//: piece, because `/drafts/compose` could not answer until the model had
//: finished. `/drafts/compose/stream` speaks the same NDJSON the chat and the
//: Guide do, so this reader is the third of the same shape rather than a new
//: protocol.
//:
//: **The draft in the box is never written over until the first token of the
//: new one arrives**, and is put back if the pass fails or is stopped: a
//: half-written revision over settled writing is the one outcome this feature
//: must never produce.
(() => {
  async function composeDraft() {
    const written = $("draft-thoughts").value;
    // Only the part they've added since the last pass. If they edited earlier
    // text, the prefix no longer matches and everything is sent again, the
    // safe direction: the model repeats itself rather than losing a thought.
    const thoughts = written.startsWith(foldedThoughts)
      ? written.slice(foldedThoughts.length).trim()
      : written.trim();
    const draft = $("draft-text").value;
    if (!thoughts && !draft.trim() && !draftSources.length) {
      setDraftStatus("Write a thought first.", true);
      $("draft-thoughts").focus();
      return;
    }
    const instruction = $("draft-instruction").value.trim();
    setDraftStatus("");
    setDraftWorking(draft.trim() ? "ph:spin Revising…" : "ph:spin Drafting…");
    const thinkingHost = $("draft-thinking");
    const thinking = thinkingFoldIn(thinkingHost);
    const thinkingText = thinking.querySelector(".thinking");
    thinkingText.textContent = "";
    thinkingHost.classList.add("hidden");
    thinking.open = false;
    draftController = new AbortController();
    setDraftBusy(true);

    let streamed = "";
    let started = false;
    let thought = "";
    let done = null;
    try {
      await streamDraft(
        {
          thoughts,
          draft,
          instruction,
          kind: $("draft-kind").value,
          tone: $("draft-tone").value,
          length: $("draft-length").value,
          source_ids: draftSources.map((s) => s.id),
          guides: $("draft-guide").value ? [$("draft-guide").value] : [],
        },
        draftController.signal,
        (event) => {
          if (event.type === "thinking") {
            thought += event.text;
            thinkingHost.classList.remove("hidden");
            thinking.open = true;
            // Capped, so `thinkingPaint` keeps the newest line in view: a box
            // that always shows its first line stops saying anything.
            thinkingPaint(thinking, thought);
          } else if (event.type === "delta") {
            if (!started) {
              started = true;
              // The first token is the moment the old draft is safe to replace:
              // an undo point goes in here, not before the call.
              if (draft.trim()) pushDraftUndo();
              $("draft-text").value = "";
            }
            streamed += event.text;
            $("draft-text").value = streamed;
            updateDraftCount();
          } else if (event.type === "done") {
            done = event;
          }
        }
      );
    } catch (error) {
      $("draft-text").value = draft;
      updateDraftCount();
      if (error.name === "AbortError") {
        // Nothing was kept, so nothing is lost, say so rather than showing it
        // as a failure.
        setDraftStatus("Stopped. Your thoughts and draft are untouched.");
      } else {
        setDraftStatus(error.message, true);
      }
      draftController = null;
      setDraftBusy(false);
      return;
    }
    draftController = null;
    setDraftBusy(false);

    landDraft({ done, streamed, started, draft, thoughts, written, thought, thinking });
  }

  //: What a finished pass does to the page: the draft lands, the thinking folds, and the status says what happened.
  function landDraft({ done, streamed, started, draft, thoughts, written, thought, thinking }) {
    const finished = done && typeof done.draft === "string" ? done.draft : streamed;
    //: A composed pass (no model) has no delta to take the undo point at.
    const composed = done?.by === "composer";
    if (composed && !started && draft.trim() && finished !== draft) pushDraftUndo();
    $("draft-text").value = finished || draft;
    updateDraftCount();
    // Collapsed once it lands: the thinking is worth watching and not worth
    // keeping open over the draft it was about.
    thinking.classList.toggle("hidden", !thought);
    thinking.open = false;
    if (done && done.message) {
      setDraftStatus(done.message, true);
    } else {
      // The thoughts have been folded in, remember that, but never delete what
      // they wrote. Clearing the box was reported twice as the app eating the
      // user's text, and it is: the raw thoughts are often the only copy of an
      // idea, and the draft is a rewrite of them, not a replacement.
      if (thoughts) foldedThoughts = written;
      $("draft-instruction").value = "";
      rememberDraftVersion($("draft-text").value);
      markDraftComposed(composed);
      setDraftStatus(
        composed
          ? done.said
          : thoughts
            ? "Folded your thoughts into the draft, your notes above are untouched."
            : "Draft updated: edit it, or add more thoughts."
      );
      //: L-documents-77: a small model invents times and numbers despite the
      //: prompt; the server names those no thought, note or old draft holds.
      const unsourced = done?.unsourced || [];
      if (unsourced.length) setDraftStatus(`Check before sending, not in your thoughts or notes: ${unsourced.slice(0, 6).join(", ")}.`, true);
      //: Only when it moved: a pass that left the draft alone says why in
      //: the status line (a live region), and "updated" would contradict it.
      if ($("draft-text").value !== draft) announce("The draft has been updated.");
    }
    drawDraftDiagram();
    saveDraftLocally();
  }

  //: **A diagram pass shows its picture** (UX review 1031, L11): the box holds
  //: the ```mermaid source, which a saved note draws, so the preview is drawn
  //: here the way a document draws it (`mermaidDrawIn`, DESIGN.md's recipe).
  function drawDraftDiagram() {
    const host = $("draft-diagram");
    const source = /```mermaid\n([\s\S]*?)\n```/.exec($("draft-text").value)?.[1];
    host.replaceChildren();
    host.classList.toggle("hidden", !source);
    if (!source) return;
    const block = host.appendChild(document.createElement("div"));
    block.className = "code-block";
    const code = block.appendChild(document.createElement("pre")).appendChild(document.createElement("code"));
    code.dataset.lang = "mermaid";
    code.textContent = source;
    ensureModule("mermaid").then((ok) => (ok ? mermaidDrawIn(host) : null)).catch(() => {});
  }

  //: The chip on a pass the composer wrote with no model (INBOX 1466).
  function markDraftComposed(on) {
    const chip = $("draft-by");
    chip.textContent = draftSources.length ? "From your notes" : "From your words";
    chip.classList.toggle("hidden", !on);
  }

  //: The NDJSON reader for the writing desk. Hand-rolled rather than through
  //: `apiJson`, which cannot expose a streaming body, and deliberately small:
  //: the chat's reader carries a turn's worth of event kinds and an idle
  //: timeout for a conversation that can stall for minutes, and none of that
  //: belongs to a one-shot draft. A malformed line is skipped rather than
  //: thrown out of the loop, the same rule the chat reader keeps, so one bad
  //: frame cannot lose a draft that is already half written.
  async function streamDraft(body, signal, onEvent) {
    //: The reader's module first, so nothing can fail between the answer and its reading (ndjson-read.js).
    await ensureModule("ndjson");
    // `api.stream` (F5): the Response, with 401 and refusals already handled.
    const response = await api.stream("/drafts/compose/stream", {
      method: "POST",
      body: JSON.stringify(body),
      signal,
    });
    //: A handler that throws on one frame is logged, not allowed to end a draft that is half written.
    const safely = (event) => {
      try {
        onEvent(event);
      } catch (err) {
        recordBrowserLog("WARN", [`[Draft stream] A handler threw on a ${event?.type} line: ${err?.message}`]);
      }
    };
    await api.ndjson(response, safely, { label: "Draft stream" });
  }

  //: **Name the draft.** `POST /drafts/title` shipped with the writing room
  //: and had no caller anywhere: the model could name a finished draft and
  //: nothing ever asked it to. A note's title in this app is its leading
  //: `# Heading` (see `withTitle`), which is the one part of a long draft
  //: nobody writes, and the capture box has a title field while this panel
  //: never did.
  //:
  //: Undoable like every other pass here, for the reason `pushDraftUndo`
  //: carries at length: handing your writing to the model is never a one-way
  //: door. An existing heading is replaced rather than stacked, because
  //: pressing this twice must not leave two of them.
  async function suggestDraftTitle() {
    const box = $("draft-text");
    const button = $("draft-title");
    const draft = box.value.trim();
    if (!draft) {
      setDraftStatus("Write a draft first, then it has something to name.", true);
      return;
    }
    button.disabled = true;
    setDraftStatus("");
    setDraftWorking("ph:spin Thinking of a title…");
    try {
      const body = await apiJson("/drafts/title", {
        method: "POST",
        body: JSON.stringify({ draft }),
      });
      const title = (body.title || "").trim();
      //: The route answers `""` rather than an error when the model is not
      //: running or its answer was not a title (too long, too many words: see
      //: `drafter.suggest_title`). That is a real answer and it gets a real
      //: sentence, not a thrown error.
      //: With no model the server takes the title from the draft's own words
      //: (`by: "composer"`, owner-1026b K3), so an empty answer there means the
      //: draft has no sentence to take one from, not that a model is off.
      if (!title) {
        setDraftStatus(
          body.by === "composer"
            ? "There's no sentence here to take a title from yet. Write a little more."
            : `Couldn't think of a title for this one. ${aiNameNow()} may not be running.`,
          true
        );
        return;
      }
      pushDraftUndo();
      box.value = draftWithHeading(box.value, title);
      updateDraftCount();
      saveDraftLocally();
      setDraftStatus(
        body.by === "composer"
          ? `Titled “${title}” from the draft's own words. Undo puts it back.`
          : `Titled “${title}”. Undo puts it back.`
      );
    } catch (error) {
      setDraftStatus(error.message, true);
    } finally {
      button.disabled = false;
      setDraftWorking();
    }
  }

  //: The draft with `title` as its leading `# Heading`: replacing the one it
  //: already has, or put in front of it with the blank line markdown needs
  //: between a heading and its first paragraph.
  function draftWithHeading(draft, title) {
    const rest = draft.replace(/^\s*#\s+[^\n]*\n*/, "");
    return `# ${title}\n\n${rest.replace(/^\n+/, "")}`;
  }

  //: **The desk is kept sealed on the server** (`PUT /kept-words`, the vault key). The browser keeps it only when
  //: the server answers that nothing in it is private and there is no key to seal it with, and then exactly the
  //: text that was judged, never a later one. A draft that could not be kept says so, is tried again, and holds the
  //: page open.
  //: `id`/`rev`: the slot this window writes; `merged`: other slots brought onto this desk, let go with it.
  const slot = { id: "", rev: "", merged: [], waiting: null, timer: 0, wait: 0, lost: false, locked: false, load: null, loaded: false, queue: null };
  const DESK_ROOM = 150000; // characters: earlier versions give way before the seal's cap is near
  const DESK_UNCHECKED = "Private notes are locked, so this draft is not kept on this device until you unlock them.";
  const DESK_LOCKED = "Private notes are locked, so this draft is only on this screen. Save asks for your password.";

  //: A change is sent at most 600 ms after it is made: the wait is not restarted by the next key, so typing that
  //: never pauses is still kept.
  document.addEventListener("mm-desk", (event) => {
    slot.waiting = event.detail;
    if (!slot.timer || slot.wait > 600) keepDeskIn(600);
  });
  function keepDeskIn(ms) {
    clearTimeout(slot.timer);
    slot.wait = ms;
    slot.timer = setTimeout(keepDesk, ms);
  }
  //: One write at a time, so a window never takes its own earlier write for another window's.
  function keepDesk() {
    clearTimeout(slot.timer);
    slot.timer = 0;
    slot.queue = (slot.queue || Promise.resolve()).then(sendDesk, sendDesk);
    return slot.queue;
  }

  const blankDesk = (desk) => !(desk.thoughts + desk.draft).trim() && !desk.versions.length && !desk.sources.length && desk.noteId === null;

  function fitted(desk) {
    let versions = desk.versions;
    while (versions.length && JSON.stringify({ ...desk, versions }).length > DESK_ROOM) versions = versions.slice(1);
    if (versions.length < desk.versions.length) toast("This draft is long, so its oldest versions are not kept.");
    return { ...desk, versions };
  }

  //: What goes to the server for this desk: its words and the slot they are written to, or what to let go.
  const deskBody = (desk) => JSON.stringify(
    blankDesk(desk) ? { clear: [[slot.id, slot.rev], ...slot.merged] } : { ...fitted(desk), id: slot.id, base: slot.rev, space: inPrivate() }
  );
  const inPrivate = () => Boolean(spacesCache.find((space) => space.id === activeSpaceId())?.is_private);

  async function sendDesk() {
    if (!slot.waiting) return;
    //: The first write reads the desk again: what was held may only now have joined it.
    const first = !slot.loaded;
    await loadSealedDesk();
    const event = slot.waiting;
    const desk = first && slot.loaded ? saveDraftLocally(1) : event;
    const blank = blankDesk(desk);
    const body = deskBody(desk);
    await ensureModule("notePanels");
    const answer = await holdDraft("desk:draft", body);
    slot.locked = answer === null;
    const said = answer?.desk;
    //: No answer, or one that cannot vouch for these words: a copy this browser holds is no longer proven.
    if (!said || said.unchecked) {
      prefs.remove(DRAFT_STORE);
      if (slot.locked) return deskNotKept(DESK_LOCKED);
      return deskNotKept(said ? DESK_UNCHECKED : "Not kept: this draft is only on this screen. Save it to keep it.");
    }
    if (slot.waiting === event) slot.waiting = null;
    if (said.plain && !blank) prefs.set(DRAFT_STORE, JSON.stringify(fitted(desk)));
    else prefs.remove(DRAFT_STORE);
    if (blank) Object.assign(slot, { id: "", rev: "", merged: [] });
    else if (said.held) Object.assign(slot, { id: said.id, rev: said.rev });
    if (said.forked) toast("This draft was also changed in another window. Both are kept.");
    if (slot.lost) setDraftStatus("Draft kept.");
    slot.lost = false;
  }

  function deskNotKept(why) {
    slot.lost = true;
    setDraftStatus(why, true);
    keepDeskIn(10000);
  }
  //: A window closing sends what is waiting now, in a request that outlives it: the queue's next turn would come
  //: after an answer this page will never see. A write already on its way makes this one a second copy of the
  //: draft, never a lost one.
  window.addEventListener("pagehide", () => {
    if (!slot.waiting) return;
    if (slot.loaded && typeof holdDraft === "function") holdDraft("desk:draft", deskBody(slot.waiting));
    else keepDesk();
  }, true);
  ensureModule("notePanels");
  //: Unkept, or too large for a request that outlives the page.
  window.addEventListener("beforeunload", (event) => {
    if (slot.lost || (slot.waiting && JSON.stringify(slot.waiting).length > 60000)) event.preventDefault();
  });

  //: What is held comes onto the desk. Onto other words it joins the earlier drafts, so nothing is lost.
  function loadSealedDesk() {
    slot.load ||= apiJson("/kept-words", { silent: true, ownsAuthErrors: true }).then(
      (kept) => {
        const desks = Object.entries(kept.held || {}).filter(([key]) => key.startsWith("desk:")).map(([, text]) => JSON.parse(text));
        const found = desks.filter((desk) => !desk.space || inPrivate()); // one written in a private space shows there alone
        if (found.length) putSealedDesk(found.sort((a, b) => a.at - b.at));
        slot.loaded = true;
      },
      () => {
        slot.load = null; // could not ask: ask again next time
      }
    );
    return slot.load;
  }

  function putSealedDesk(found) {
    const held = found.pop(); // the newest is the desk; the others are earlier drafts
    Object.assign(slot, { id: held.id, rev: held.rev, merged: found.map((one) => [one.id, one.rev]) });
    const now = saveDraftLocally(1);
    const empty = !(now.thoughts + now.draft).trim();
    const texts = found.flatMap((one) => [...(one.versions || []).map((v) => v.text), one.thoughts, one.draft]);
    if (!empty) texts.push(held.thoughts, held.draft, now.draft);
    else if (found.length) texts.push(held.draft);
    const at = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", ...clockOptions() });
    const shown = empty ? held : now; // what the boxes show is no earlier version of itself
    const other = texts.filter((text) => text && text !== shown.draft && text !== shown.thoughts);
    const versions = [...(held.versions || []), ...now.versions, ...other.map((text) => ({ text, words: wordCount(text), at }))];
    const unique = versions.filter((one, i) => versions.findIndex((other) => other.text === one.text) === i);
    setDesk({ ...shown, versions: unique.slice(-MAX_DRAFT_VERSIONS), fromNote: draftFromNote || held.fromNote });
  }

  //: A copy this browser still holds (an earlier build's, or one unlocked back) goes where the desk is kept now.
  function adoptStoredDesk() {
    if (!prefs.get(DRAFT_STORE, "")) return;
    restoreDraftLocally();
    saveDraftLocally();
  }
  window.addEventListener("app-started", adoptStoredDesk);
  adoptStoredDesk();
  //: This file is warmed at the lock screen too (app.js), where the server refuses: what it asks waits for unlock.
  const whenUnlocked = (run) => (authToken() ? run() : window.addEventListener("app-started", run, { once: true }));
  //: Into a private space: a draft written there comes back, onto an empty desk alone.
  document.addEventListener("spacechange", () => {
    if (inPrivate() && blankDesk(saveDraftLocally(1))) (slot.load = null), loadSealedDesk();
  });
  onSurface("notes", () => whenUnlocked(() => loadSealedDesk().then(adoptStoredDesk)));

  //: A save refused because private notes are locked, as against words that may not go into that note.
  const refusedShut = async (error) =>
    error.status === 409 && !(await apiJson("/auth/account", { silent: true }).catch(() => ({ vault_open: true }))).vault_open;

  //: Private words cannot be saved while private notes are locked: the password first, and the draft is kept again.
  async function openForDesk() {
    if (!slot.locked) return true;
    if (!(await unlockPrivateNotes())) return false;
    slot.locked = false;
    keepDesk();
    return true;
  }

  /** The desk's words over the note they carry on. Written to since the desk took it, that note is asked about first
      (the editor's own question); null when nothing was saved. */
  async function writeBack(id, body) {
    const now = await apiJson(`/entries/${id}`);
    let base = draftNoteHash ?? now.content_hash;
    let before = now.content;
    for (;;) {
      try {
        const saved = await apiJson(`/entries/${id}`, { method: "PUT", body: JSON.stringify({ ...body, base_hash: base }) });
        pushEntryPutUndo(id, "Carried a note on from the writing desk", { content: before }, { content: body.content });
        return saved;
      } catch (error) {
        if (!isEditConflict(error)) throw error;
        const current = error.detail.current;
        const answer = await editConflictPrompt({ noun: "note", mine: body.content, theirs: current.content || "" });
        if (answer === "theirs") takeNoteText(current);
        else if (answer !== "mine") setDraftStatus("Not saved. Your words are still here.");
        if (answer !== "mine") return null;
        base = current.content_hash;
        before = current.content;
      }
    }
  }

  //: The note's own words take the draft's place; Undo on the desk brings back what was there.
  function takeNoteText(now) {
    pushDraftUndo("took the note as it is now");
    $("draft-text").value = now.content || "";
    draftNoteHash = now.content_hash;
    rememberDraftVersion($("draft-text").value);
    updateDraftCount();
    saveDraftLocally();
    setDraftStatus("The note as it is now is in the draft. Undo brings yours back.");
  }

  /** Undo of a new note made from the desk: the note is binned and its words are back on the desk, unless something
      else was started there since. Redo brings the note back and takes the words off again. */
  function offerSaveUndo(id, held, said) {
    const empty = () => !($("draft-thoughts").value + $("draft-text").value).trim();
    const undo = async () => {
      await api(`/entries/${id}`, { method: "DELETE" });
      //: Still being written on from the note that goes: the words stay, and are a new note's again.
      if (draftNoteId === id) setDesk({ ...saveDraftLocally(1), noteId: null, noteLabel: "", noteHash: null });
      if (empty()) {
        setDesk(held);
        saveDraftLocally();
        setDraftStatus("The words are back on the desk. The note is in the bin.");
      }
      await refreshEntries([id]);
    };
    const redo = async () => {
      await api(`/entries/${id}/restore`, { method: "POST" });
      if ($("draft-text").value === held.draft && $("draft-thoughts").value === held.thoughts) {
        setDesk();
        saveDraftLocally();
        setDraftStatus("Saved as a note.");
      }
      await refreshEntries([id]);
    };
    if (said) offerUndo("Saved the draft as a note", said, undo, redo);
    else pushUndo("Saved the draft as a note", undo, redo);
  }

  async function saveDraftAsNote(asDraft = false) {
    const content = $("draft-text").value.trim();
    const status = $("draft-status");
    if (!content) {
      status.classList.add("error");
      status.textContent = "There's no draft to save yet.";
      return;
    }
    if (saveDraftAsNote.busy) return; // a second press while the first is away would file it twice
    saveDraftAsNote.busy = true;
    if (!(await openForDesk())) {
      saveDraftAsNote.busy = false;
      return setDraftStatus(DESK_LOCKED, true);
    }
    status.classList.remove("error");
    setLabel(status, "ph:spin Saving…");
    const tags = $("draft-tags")
      .value.split(",")
      .map((t) => t.trim())
      .filter(Boolean);
    try {
      //: Where the words came from: the server decides from this whether what is saved is private.
      const from = { from_desk: true, from_note_id: draftFromNote, from_ids: draftSources.map((s) => Number(s.id)) };
      const back = draftNoteId === null ? {} : await fileBack(content, tags, from);
      if (back.entry === null) return;
      const { madeApart } = back;
      const wroteBack = !!back.entry;
      // **A note by default, a draft when the caret says so** (owner,
      // 2026-10-17: "the translated note I filed got filed as a draft"). The
      // press says "Save as note" and now does it: filed in the background
      // like any capture. "Save as draft" keeps the old behaviour, findable
      // in the Drafts filter (sidebar, Library) like the text-selection
      // popup's draft.
      const entry = back.entry || (await apiJson("/entries", {
        method: "POST",
        body: JSON.stringify({ content, tags, is_draft: asDraft === true, defer_filing: true, ...from }),
      }));
      foldedThoughts = "";
      $("draft-thinking").classList.add("hidden");
      markDraftComposed(false);
      // The desk is clear, so its earlier versions and the notes this one was
      // written from go too: a row of "v1 v2 v3" over an empty box offers a way
      // back to drafts of a note that has already been filed.
      const held = saveDraftLocally(1);
      //: Words typed while the save was away stay, carrying on the note just made (or written back to).
      const more = !["", content].includes($("draft-text").value.trim());
      const label = clipText(entry.title || notePreviewText(entry.content) || "a note", 40);
      setDesk(more ? { ...held, noteId: entry.id, noteLabel: label, noteHash: entry.content_hash } : {});
      saveDraftLocally();
      const kept = asDraft === true && !wroteBack;
      const where = wroteBack ? "Saved back to the note." : kept ? "Saved as a draft." : "Saved as a note.";
      status.textContent = entry.private_unchecked ? "Saved. Private notes are locked, so this was not checked against them." : where;
      if (madeApart) toast("These words are private, so they were saved as a new private note. The note you carried on is unchanged.");
      else if (wroteBack) toast("The note has been updated.");
      const said = kept ? "Saved as a draft, find it under Drafts." : "Saved as a note, Atlas is filing it.";
      if (!wroteBack) offerSaveUndo(entry.id, held, madeApart ? "" : said);
      await refreshEntries([entry.id]);
      if (!more) flashEntry(entry.id); // show them where it landed
    } catch (error) {
      if (!slot.locked && (await refusedShut(error))) {
        slot.locked = true;
        saveDraftAsNote.busy = false;
        return await saveDraftAsNote(asDraft);
      }
      status.classList.add("error");
      status.textContent = error.message;
    } finally {
      saveDraftAsNote.busy = false;
    }
  }

  //: The desk's words into the note they carry on (`entry`, null when the person was asked about a change made meanwhile
  //: and kept to the desk), or `madeApart` when they must be a note of their own.
  // Carried on from a note, so it goes back to that note. A second copy
  // of a note you asked to continue is not a save, it is a fork, and the
  // two would drift from the moment it was made. The same undo entry the
  // rest of the app records for an edited note, so this is as reversible
  // as any other change to it.
  // The tags field only ever *adds* here: sending an empty list would
  // strip the tags the note already carries, and an empty box on this
  // desk means "I did not type any", never "take that note's tags off".
  async function fileBack(content, tags, from) {
    try {
      return { entry: await writeBack(draftNoteId, tags.length ? { content, tags, ...from } : { content, ...from }) };
    } catch (error) {
      //: Private words and a readable note: that note is left as it is, and they are filed apart.
      if (error.status !== 409 || (await refusedShut(error))) throw error;
      return { madeApart: true };
    }
  }

  //: The spinner and its words while a pass runs, in the Atlas column's head
  //: (INBOX 904 B76); no argument clears it. The status line below the user's
  //: thoughts keeps what a pass said when it ended.
  function setDraftWorking(label = "") {
    setLabel($("draft-working"), label);
    $("draft-working").classList.toggle("hidden", !label);
  }

  function setDraftBusy(busy) {
    $("draft-compose").classList.toggle("hidden", busy);
    $("draft-cancel").classList.toggle("hidden", !busy);
    $("draft-undo").disabled = busy || draftUndoStack.length === 0;
    // The draft box is being written into while this runs, so editing it would
    // be editing something that is about to be overwritten by the next chunk.
    $("draft-text").readOnly = busy;
    if (!busy) setDraftWorking();
    $("draft-refine").disabled = busy;
    $("writing-room").classList.toggle("draft-writing", busy);
  }


  //: The caret half of the Save split button: one other way to save, as a draft
  //: (`kebabMenu`'s opener dressed as the split's second half, as the OCR
  //: workspace's Read does in `ocrSyncReadMenu`). Drawn when the writing room is
  //: first shown (`showNotesSection`), so the boot scripts do not carry it.
  function draftSaveMenuInit() {
    const slot = $("draft-save-menu-slot");
    if (!slot || slot.firstChild) return;
    const wrap = kebabMenu(
      [{ label: "ph:note Save as draft", title: "Keep in Drafts, unfiled", description: "Keep it in Drafts to finish later, unfiled", run: () => saveDraftAsNote(true) }],
      "More ways to save: as a draft"
    );
    const opener = wrap.querySelector(":scope > button");
    if (opener) {
      opener.id = "draft-save-menu";
      //: Filled like the half beside it (INBOX 1337: kebabMenu's opener is
      //: ghost, which left the caret grey beside an accent "Save as note").
      opener.classList.remove("icon-only", "ghost");
      opener.classList.add("split-button-caret");
      setLabel(opener, "ph:caret-down");
      opener.title = "More ways to save";
      opener.disabled = !$("draft-text").value.trim(); // `updateDraftCount` keeps it after this
      opener.setAttribute("aria-label", "More ways to save: as a draft");
    }
    slot.replaceChildren(wrap);
  }

  //: **The quick starts, and what the desk offers with no model** (INBOX 1488).
  //: The owner, on thoughts "I am japanese" that came back "I am japanese." with
  //: every chip still on offer: "if certain features are useless or not
  //: available with no ai they shouldnt be an option". With none connected the
  //: chips and menu entries that need one (`only: "model"`, `data-gate="model"`)
  //: are left off, the ones the composer does by rule (`only: "rule"`) come on,
  //: and a model connecting puts the desk back as it was. Moved here from
  //: chat-agent.js so the boot scripts carry none of it; drawn when the room is
  //: first shown (`showNotesSection`) or soon after boot (`LAZY_PRELOAD`).
  //:
  //: A chip sets what to write and, where it helps, the tone; nothing runs until
  //: Draft is pressed, so a chip is a starting point rather than a button that
  //: spends a minute of a local model's time on a guess.
  const DRAFT_QUICKSTARTS = [
    { label: "Write up my notes", icon: "ph:note", kind: "note", title: "Turn the box into one note", description: "Turn what is in the box into one organised note" },
    { label: "Carry on writing", icon: "ph:pencil-line", kind: "continue", only: "model", title: "Keep writing in the same voice", description: "Keep writing from where the draft stops, in the same voice" },
    { label: "Say it plainly", icon: "ph:chat-text", kind: "rewrite", tone: "plain", only: "model", title: "The same draft in plain words" },
    { label: "Tidy and spellcheck", icon: "ph:check-circle", kind: "tidy", only: "rule", title: "Fix spelling and punctuation only", description: "Fix spelling, capitals, apostrophes and full stops, nothing reworded" },
    { label: "Say it plainly", icon: "ph:chat-text", kind: "plain", only: "rule", title: "Plain words, shorter sentences", description: "Swap long words and phrases for plain ones and split long sentences" },
    { label: "Make it formal", icon: "ph:briefcase", kind: "formal", only: "rule", title: "Formal words, no contractions", description: "Spell out contractions and swap slang for the formal word" },
    { label: "Bullets to prose", icon: "ph:text-align-left", kind: "expand", title: "Open bullets out into paragraphs", description: "Open the bullet points out into paragraphs" },
    { label: "Prose to bullets", icon: "ph:list-bullets", kind: "bullets", title: "Close the writing up into bullets", description: "Close the writing back up into bullet points" },
    { label: "Make a diagram", icon: "ph:tree-structure", kind: "diagram", title: "Draw the box as a diagram", description: "Draw the steps, dates or points in the box as a flowchart, timeline or mind map" },
    //: The language is the last one chosen in the kind menu's "Translate into"
    //: group, Spanish until one has been; the menu shows which, and changing
    //: it there is how another language is picked.
    { label: "Translate", icon: "ph:translate", kind: "translate", only: "model", title: "Translate into the chosen language", description: "Translate what is in the box, into the language chosen in the menu" },
  ];

  function renderDraftQuickstarts() {
    const host = document.getElementById("draft-quickstarts");
    if (!host) return;
    host.replaceChildren();
    const rule = aiIsOff();
    for (const start of DRAFT_QUICKSTARTS) {
      if (start.only && (start.only === "rule") !== rule) continue;
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "library-chip";
      chip.dataset.kind = start.kind;
      chip.title = start.title;
      chip.setAttribute("aria-description", start.description);
      setLabel(chip, `${start.icon} ${start.label}`);
      chip.addEventListener("click", () => {
        $("draft-kind").value = start.kind === "translate" ? draftTranslateKind() : start.kind;
        if (start.tone) $("draft-tone").value = start.tone;
        markDraftQuickstart(start.kind);
        //: A line left by the last chip is about that chip: cleared first.
        setDraftStatus("");
        saveDraftLocally();
        $("draft-thoughts").focus();
      });
      host.appendChild(chip);
    }
    markDraftQuickstart($("draft-kind").value);
  }

  //: The chip and the select say the same thing, so picking either marks the
  //: other: two controls that disagree about what the next pass will do is the
  //: defect this feature is full of everywhere else it has been tried.
  function markDraftQuickstart(kind) {
    const host = $("draft-quickstarts");
    if (!host) return;
    for (const chip of host.children) {
      const own = chip.dataset.kind;
      const on = own === kind || (own === "translate" && String(kind).startsWith("translate-"));
      chip.classList.toggle("active", on);
      chip.setAttribute("aria-pressed", String(on));
    }
  }

  //: One select, with the entries its state allows. The options are kept as the
  //: page wrote them and put back whole, rather than hidden, because the
  //: styled menu in front of a `<select>` rebuilds from added and removed
  //: options and not from an attribute.
  const draftGate = { kept: new WeakMap(), off: null };

  function gateDraftSelect(select, off) {
    if (!select) return;
    const all = draftGate.kept.get(select) || [...select.children];
    draftGate.kept.set(select, all);
    const value = select.value;
    for (const node of all) node.hidden = false;
    select.replaceChildren(...all.filter((node) => !node.dataset.gate || (node.dataset.gate === "rule") === off));
    const stays = [...select.options].some((option) => option.value === value);
    select.value = stays ? value : select.options[0].value;
    if (!stays) select.dispatchEvent(new Event("change"));
  }

  function syncDraftGate() {
    const off = aiIsOff();
    if (off === draftGate.off) return;
    draftGate.off = off;
    for (const id of ["draft-kind", "draft-tone", "draft-length"]) gateDraftSelect(document.getElementById(id), off);
    renderDraftQuickstarts();
    document.getElementById("draft-rule-line")?.classList.toggle("hidden", !off);
    //: Guides steer the model; with none there is nothing for them to steer.
    document.getElementById("draft-guide")?.classList.toggle("hidden", off);
  }

  document.addEventListener("mm-model-gate", syncDraftGate);
  syncDraftGate();
  //: The writing guides picker fills when the notes surface opens (L-chat-842).
  onSurface("notes", () => whenUnlocked(() => { draftGate.off = null; syncDraftGate(); fillGuideSelect($("draft-guide")); }));

  //: A note the draft is written from: the adder and the Tray (INBOX 1696 n).
  //: Here, not at boot: a gesture in the open room reaches it (the stand-in loads it).
  function addDraftSource(entry) {
    const id = Number(entry.id);
    if (draftSources.some((s) => Number(s.id) === id)) return true;
    if (draftSources.length >= DRAFT_MAX_SOURCES) return setDraftStatus(`One draft can be written from up to ${DRAFT_MAX_SOURCES} notes.`, true), false;
    if (entry.is_private) draftFromNote = entry.id;
    const label = entry.is_private ? "A private note" : clipText(entry.title || notePreviewText(entry.content || "") || "Untitled note", 60);
    draftSources.push({ id, label });
    renderDraftSources();
    saveDraftLocally();
    setDraftStatus(`Writing from “${label}” too.`);
    return true;
  }
  Object.assign(window, { addDraftSource, composeDraft, draftSaveMenuInit, markDraftQuickstart, saveDraftAsNote, suggestDraftTitle });
})();
