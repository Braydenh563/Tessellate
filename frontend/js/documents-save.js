// documents-save.js: saving a document, a conflict, and expanding a note into one.
// Moved out of documents.js whole (L335) and wrapped: only what other files call goes on `window`; nothing here runs at load.
(() => {
  //: State that moved here from documents.js (L-documents-118).
  let docSaveTimer = null;
  //: Counts edits, so a save that lands knows whether words were typed
  //: while it was in flight (those keep the document dirty).
  let docEditSeq = 0;
  function markDocDirty() {
    //: Behind a lock the editor is emptied (`docWatchLock`): nothing it holds is a change to save.
    if (docSaveQueue.purged) return;
    docEditSeq += 1;
    docSaveQueue.typed = true;
    // Read off the surface, so they are right even before the save lands: the
    // point of them is live feedback while writing. Scheduled rather than run
    // here, because each is a pass over the whole document, see
    // `scheduleDocFacts`.
    scheduleDocFacts();
    // No document yet? Typing makes one, then this save proceeds normally.
    if (!currentDoc) {
      //: A create that failed is not asked again on every key: the words are kept
      //: and one retry runs after a pause (audit 1028 D3).
      if (docSaveQueue.newRetry) return keepDocEditLocally();
      const retryMs = 8000;
      docSaveQueue.making = ensureDocumentExists().then(() => {
        forgetDocEditLocally("new", docText());
        markDocDirty();
      }, (error) => {
        $("doc-saved").textContent = "Not saved";
        $("doc-status").classList.add("error");
        //: The retry below is silent otherwise: say that one is coming.
        $("doc-status").textContent = `${String(error.message).replace(/[.\s]+$/, "")}. It will try again in ${retryMs / 1000} seconds.`;
        keepDocEditLocally();
        docSaveQueue.newRetry = setTimeout(() => {
          docSaveQueue.newRetry = null;
          if (!currentDoc && (docText().trim() || $("doc-title").value.trim())) markDocDirty();
        }, retryMs);
      });
      return;
    }
    docDirty = true;
    if (docConflictPending?.id === currentDoc.id) return;
    docSetStatusText($("doc-saved"), "Unsaved…");
    clearTimeout(docSaveTimer);
    // Autosave, but not on every keystroke, a pause is the natural moment.
    docSaveTimer = setTimeout(() => saveDocument({ silent: true }), 1200);
  }
  let docConflictOpen = false;
  //: One save at a time: a second PUT in flight carried the old base_hash (a
  //: false 409). One asked for meanwhile runs once after (audit 1028 D1).
  //: `newRetry`: the pause timer after a failed first save (`markDocDirty`); `newOffered`: the kept new document was offered.
  //: `purged`: from a lock's purge until unlock (L-documents-146): the save pending at a lock sent
  //: the emptied editor, and after unlock leaving the document wrote "" over the server copy.
  //: `making`: the first key's create and the save it arms, which an open waits for (another document opened
  //: meanwhile was taken for the new one: its text was saved as a second document and the typed words were lost).
  //: `typed`: set by every edit, cleared by an open once it has saved, so words typed while the page is on its way are seen.
  const docSaveQueue = { making: null, typed: false, inFlight: null, again: null, newRetry: null, newOffered: false, purged: false };
  async function saveDocument({ silent = false } = {}) {
    if (docConflictPending && docConflictPending.id !== currentDoc?.id) docConflictPending = null;
    if (!currentDoc || docConflictOpen || docSaveQueue.purged) return;
    //: A save asked for by hand is the answer the banner waits for: it opens the
    //: dialog. The autosave stays quiet.
    if (docConflictPending) {
      if (!silent) await docResolveConflict(docConflictPending.current, docText(), false, false);
      return;
    }
    if (docSaveQueue.inFlight) {
      docSaveQueue.again = { silent: silent && (docSaveQueue.again ? docSaveQueue.again.silent : true) };
      await docSaveQueue.inFlight;
      return;
    }
    let release;
    docSaveQueue.inFlight = new Promise((resolve) => (release = resolve));
    try {
      await docSaveOnce(silent);
    } finally {
      docSaveQueue.inFlight = null;
      const again = docSaveQueue.again;
      docSaveQueue.again = null;
      if (again) await saveDocument(again).catch(() => {});
      release();
    }
  }
  //: An emptied title keeps a name of the same kind rather than going back to a bare "Untitled".
  function docFillBlankTitle() {
    const field = $("doc-title");
    if (!currentDoc || field.value.trim()) return false;
    field.value = /^untitled document \d+$/i.test(currentDoc.title || "") ? currentDoc.title : docNextName(currentDoc.file_type || "md");
    return true;
  }
  let docSaveFailedSaid = false;
  //: A refusal (4xx, the over-limit 422 among them) would be refused again, so the toast offers no retry (L-documents-2129).
  function docSaveRetryOption(error) {
    return { about: "doc-save", ...(error.status >= 400 && error.status < 500 ? {} : { action: ["Try again", () => saveDocument({ silent: false })] }) };
  }
  async function docSaveOnce(silent) {
    clearTimeout(docSaveTimer);
    const savingId = currentDoc.id;
    const seqAtStart = docEditSeq;
    //: A title emptied while typing is not written: the autosave keeps the
    //: stored one, and leaving the field (or saving by hand) names it (D17).
    if (!silent) docFillBlankTitle();
    const title = $("doc-title").value.trim() || currentDoc.title || docNextName();
    const content = docEolApply(docText());
    try {
      //: Over the type's own limit (docMaxChars) is said here, with the same sentence the server gives, rather than sent (L-documents-291).
      if (content.length > docMaxChars()) throw Object.assign(new Error(`The text can be at most ${docMaxChars().toLocaleString("en-US")} characters.`), { status: 422 });
      const saved = await apiJson(`/documents/${currentDoc.id}`, {
        method: "PUT",
        // `file_type` every time, not only when it changed: the server treats
        // null as "leave it alone", so sending the current value is harmless,
        // and omitting it would make a type change depend on which save
        // happened to run next.
        //: `base_hash`: the hash of the text this editor last had from the
        //: server (`currentDoc` is replaced by every save's answer), so a
        //: save over text another window has since saved is refused with 409
        //: rather than overwriting it (WORLD_CLASS_PLAN 22.1 item 5).
        body: JSON.stringify({ title, content, file_type: currentDoc.file_type || "md", base_hash: currentDoc.content_hash, base_threads_hash: currentDoc.threads_hash, threads: renderDocComments.threads(), revision_source: currentDoc.kept_mine }),
      });
      //: A name another document already has is said once per document and name, on the
      //: first save under it (a new document's first autosave, or a rename), and left as
      //: typed (audit 1028 U38): a suffix added unasked would change what the person wrote.
      const alike = String(saved.title || "").trim().toLowerCase();
      const said = (docSaveOnce.said ||= new Set());
      const named = docsMadeThisSession.has(saved.id) || (currentDoc?.id === saved.id && currentDoc.title !== saved.title);
      if (named && alike && !said.has(`${saved.id}:${alike}`) && docs.some((d) => d.id !== saved.id && String(d.title || "").trim().toLowerCase() === alike)) {
        said.add(`${saved.id}:${alike}`);
        toast(`Another document is called “${saved.title.trim()}” too. Rename one if you want to tell them apart.`);
      }
      docs = docs.map((d) => (d.id === saved.id ? { ...d, ...saved } : d));
      renderDocList();
      if (currentDoc?.id !== savingId) return;
      currentDoc = saved;
      toast.over("doc-save");
      //: Typed during the request: still dirty (D2).
      if ((docDirty = docEditSeq !== seqAtStart)) {
        keepDocEditLocally();
        return docSetStatusText($("doc-saved"), "Unsaved…");
      }
      forgetDocEditLocally(saved.id, saved.content);
      docSaveFailedSaid = false;
      //: A failure's sentence ("Kept on this device until Tessellate answers.") goes when a save succeeds (L-documents-272).
      if ($("doc-status").classList.contains("error")) {
        $("doc-status").classList.remove("error");
        $("doc-status").textContent = "";
      }
      $("doc-saved").textContent = "Saved"; docStampSaved();
      if (!silent) toast("Document saved.");
      //: An open preview shows what was saved (D6).
      docRunAfterSave();
      //: A ```query block lists what matches, and the save may have changed it (documents-base.js).
      document.dispatchEvent(new CustomEvent("doc-saved"));
    } catch (error) {
      if (isEditConflict(error)) {
        await docResolveConflict(error.detail.current, content, silent);
        return;
      }
      //: A save in flight at the lock carried the real words; its refusal is no news, and the
      //: sealed copy (vault-unlock.js) holds them, not the emptied editor.
      if (docSaveQueue.purged) return;
      //: Its private space locked meanwhile: the document closes, its words stay sealed on the server (L-documents-185).
      if (error?.status === 423 && currentDoc?.is_private) return privateSpaces("closed");
      $("doc-saved").textContent = "Not saved";
      keepDocEditLocally();
      $("doc-status").classList.add("error");
      $("doc-status").textContent = error.message;
      docRetrySave(error);
      //: The server-down banner already says it cannot reach Tessellate and is retrying (audit 1212):
      //: a second toast at the same moment repeated it, so the status bar says what happens to the text.
      if (serverUnreachable) {
        $("doc-status").textContent = "Kept on this device until Tessellate answers.";
        docSaveFailedSaid = true;
      }
      //: Said once per run of failures, with a way to try again (audit 1028
      //: D34): the status bar's two words were the only sign, and autosave
      //: retrying every pause must not stack a toast each time.
      if (!docSaveFailedSaid) {
        docSaveFailedSaid = true;
        toast(voiceLine("failed", "save the document", `${String(error.message || "no answer").replace(/[.…]+$/, "")}. The text is kept on this device.`), true,
          docSaveRetryOption(error));
      }
    }
  }
  //: **A failed save is tried again** (L-documents-187): the status said "Retrying" and nothing
  //: did. No answer or a server error waits 2, 4, 8 ... 60 seconds; the server coming back
  //: (status-banners.js `server-back`) or the browser going online saves at once. A refusal
  //: (4xx) is not retried: the same request would be refused again.
  const docSaveRetry = { timer: null, wait: 0 };
  function docRetrySave(error) {
    if (error?.status === 409) lazyScript("/js/read-acts.js").then((ok) => ok && renderMarkdown.acts.recheck()); //: archived or binned elsewhere: said above the page
    if (error?.status && error.status < 500) return;
    clearTimeout(docSaveRetry.timer);
    //: The first failure of a run (none said yet) starts again from two seconds.
    docSaveRetry.wait = Math.min(60e3, (docSaveFailedSaid ? docSaveRetry.wait || 1e3 : 1e3) * 2);
    docSaveRetry.timer = setTimeout(docRetryNow, docSaveRetry.wait);
  }
  function docRetryNow() {
    clearTimeout(docSaveRetry.timer);
    if (docSaveFailedSaid && docDirty && currentDoc && !docSaveQueue.purged) saveDocument({ silent: true });
  }
  document.addEventListener("server-back", docRetryNow);
  window.addEventListener("online", docRetryNow);

  //: The answer to an edit conflict on a document. "Keep mine" saves this
  //: text from the other window's hash, so it goes through as a deliberate
  //: overwrite (and the server keeps the other window's text as a revision,
  //: as every content change does). "Take theirs" puts the other text in the
  //: editor as saved. No answer leaves the text here, unsaved, and the next
  //: edit asks again.
  //: Two windows on one list: this one only ticked, so its ticks go onto the other's words and nothing is asked
  //: (read-tasks.js `rebase`). A changed name, a remark's thread or any other word is the person's to settle.
  function docMergeTicks(current) {
    const mine = docEolApply(docText());
    const threads = (list) => JSON.stringify(list || []);
    if (mine === currentDoc.content || $("doc-title").value.trim() !== currentDoc.title || threads(renderDocComments.threads()) !== threads(currentDoc.threads)) return false;
    const merged = renderMarkdown.tasks.rebase(currentDoc.content, mine, current.content);
    if (merged === null) return false;
    docTakeTheirs(current);
    docUndoBreak();
    if (merged !== current.content) docSurface().text = merged;
    toast(voiceLine("done", "Updated from another window"));
    return true;
  }
  async function docResolveConflict(current, mine, silent, fromSave = true) {
    if (fromSave && currentDoc?.id === current.id && docMergeTicks(current)) return;
    $("doc-saved").textContent = "Not saved";
    if (silent) {
      docConflictPending = { id: current.id, current };
      keepDocEditLocally();
      const saved = $("doc-saved");
      saved.textContent = "Changed in another window. ";
      saved.append(smallButton("Resolve", "Compare the two versions, keep yours or take the other window's", () => docResolveConflict(current, docText(), false, false)));
      return;
    }
    docConflictPending = null;
    docConflictOpen = true;
    let answer = null;
    try {
      answer = await editConflictPrompt({ noun: "document", mine, theirs: current.content || "" });
    } finally {
      docConflictOpen = false;
    }
    if (!currentDoc || currentDoc.id !== current.id) return;
    if (answer === "mine") {
      currentDoc = { ...currentDoc, content_hash: current.content_hash, threads_hash: current.threads_hash, kept_mine: "conflict" }; //: their text goes to History
      //: Directly, not through saveDocument, when this runs inside the save in
      //: flight; from the banner there is none, so the queue is the way in.
      if (fromSave) await docSaveOnce(silent);
      else await saveDocument({ silent: false });
    } else if (answer === "theirs") {
      docTakeTheirs(current);
    }
  }

  //: Their text in the editor as saved (the answer "theirs", and a window
  //: that comes back to a clean document another window has since saved).
  function docTakeTheirs(current) {
    currentDoc = { ...currentDoc, ...current };
    //: Their comment threads too: the panel's copy is the one the next save sends.
    renderDocComments.reload();
    //: The title box too (audit 1028 D10): left on the old title, the next
    //: save sent it back over the one just taken.
    $("doc-title").value = current.title || "";
    docSurface().text = current.content || "";
    renderDocComments();
    renderDocPreview();
    docDirty = false;
    $("doc-saved").textContent = "Saved"; docStampSaved();
    docs = docs.map((d) => (d.id === current.id ? { ...d, ...current } : d));
    renderDocList();
  }

  //: A second window's save reaches this one when it is looked at again, not on
  //: the next edit's 409 (L-documents-164): a clean document whose server copy
  //: moved is reloaded, and said once. An unsaved edit is never replaced.
  async function docRefreshIfMoved(quiet) {
    const open = currentDoc;
    if (!open || docDirty || docSaveQueue.inFlight || docConflictOpen || docConflictPending || docSaveQueue.purged || document.hidden) return;
    const fresh = await apiJson(`/documents/${open.id}`).catch(() => null);
    if (!fresh || currentDoc?.id !== open.id || docDirty || docSaveQueue.inFlight) return;
    if (Boolean(fresh.archived_at) !== Boolean(currentDoc.archived_at)) lazyScript("/js/read-acts.js").then((ok) => ok && renderMarkdown.acts.recheck());
    if (!fresh.content_hash || fresh.content_hash === currentDoc.content_hash) return;
    docTakeTheirs(fresh);
    if (quiet !== true) toast(voiceLine("done", "Updated from another window")); // the events pass an event
  }
  document.addEventListener("visibilitychange", docRefreshIfMoved);
  window.addEventListener("focus", docRefreshIfMoved);
  document.addEventListener("links-rewritten", () => docRefreshIfMoved(true));

  //: **Private spaces closed** (private-spaces.js `closed`, L-documents-185, 186): an open
  //: private document leaves the screen, and every private document's kept copy, remembered
  //: place and undo history leave the device; the list is read again without them.
  function docPrivateSpacesClosed() {
    const open = currentDoc?.is_private ? currentDoc : null;
    const gone = new Set(docs.filter((d) => d.is_private).map((d) => String(d.id)));
    for (const [id, kept] of Object.entries(prefs.json("doc-edit-drafts", {}) || {})) if (kept?.private) gone.add(id);
    if (open) {
      gone.add(String(open.id));
      clearTimeout(docSaveTimer);
      docDirty = false;
      docHistoryOwner = null;
      showNoDocument();
    }
    for (const id of gone) {
      docHistories.delete(Number(id));
      undoStoreClear.purged("document", id); //: undo-store.js runs first in this bundle.
    }
    loadDocuments();
  }
  document.addEventListener("private-spaces-closed", docPrivateSpacesClosed);
  //: A private document on screen keeps the idle lock's watch running (`seen`), also after a reload.
  document.addEventListener("doc-shown", (event) => event.detail?.is_private && privateSpaces("seen"));

  //: The file's surface: what other files call (L335).
  Object.assign(window, { markDocDirty, docSaveQueue, saveDocument });

  //: These lets keep their bare names for the other files as window accessors, so one store answers every reader and writer (L-documents-118).
  for (const [name, get, set] of [
    ["docSaveTimer", () => docSaveTimer, (value) => { docSaveTimer = value; }],
  ]) Object.defineProperty(window, name, { get, set, configurable: true });

  $("doc-title").addEventListener("input", () => { markDocDirty(); scheduleDocPreview(); });

  $("doc-title").addEventListener("blur", () => { if (docFillBlankTitle()) markDocDirty(); });

  //: A title changed by hand: once it is saved, offer to rewrite the [[links]] that name the old one (audit 1222 b2).
  //: From focus to `change`, so an autosave mid-word never offers a half-typed name.
  let titleAtFocus = "";
  $("doc-title").addEventListener("focus", () => { titleAtFocus = currentDoc?.title || ""; });
  $("doc-title").addEventListener("change", async () => {
    const [id, old] = [currentDoc?.id, titleAtFocus.trim()];
    //: "# Trip plan" typed as a heading is the name "Trip plan".
    const field = $("doc-title");
    const bare = field.value.replace(/^\s*#{1,6}\s+/, "");
    if (bare !== field.value) { field.value = bare; markDocDirty(); }
    titleAtFocus = field.value;
    //: A name ending in a known extension sets the type, with Undo: "app.js" stayed Python and downloaded as app.js.py (L-general-4663).
    const ext = /\.([a-z0-9]+)$/i.exec(titleAtFocus.trim())?.[1].toLowerCase();
    if (id && ext && ext !== "md" && docFileTypes.some((type) => type.ext === ext)) await docTypeState.choose(ext);
    if (!id || !old) return;
    await saveDocument({ silent: true });
    offerWikiRename(null, { renamed_from: old }, `/documents/${id}`);
  });
})();
