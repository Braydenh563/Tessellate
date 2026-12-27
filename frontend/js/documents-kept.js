// documents-kept.js: a document's unsaved words, kept until a save lands and offered back when it opens. Moved
// out of documents-surface.js (its size cap), next to it in the Library bundle.
(() => {
  //: **Words typed in the last 1.2 s survive a reload** (INBOX 648, the owner:
  //: "unsaved edits survive tab switch, reload and restart"; measured by
  //: tests-e2e/specs/documents.spec.js). Autosave waits for a pause, and a
  //: Leave inside that pause, a closed desktop window (which asks nothing), or
  //: a save the server refused ("Not saved") lost the newest words for good.
  //: The text is kept on this device at that moment, dropped by the next save
  //: that lands, and offered back the next time that document opens, the same
  //: shape as the note form's kept edit (note-edit-panels.js).
  //: One kept copy per document (audit 1028 D5), at most five, each for two weeks
  //: and 2 MB (D4); a lock seals them (vault-unlock.js, L-documents-125).
  const DOC_EDIT_KEPT = "doc-edit-drafts";
  const DOC_KEPT_MAX = 5;
  const DOC_KEPT_DAYS = 14;

  function docKeptDrafts() {
    let all = {};
    try {
      all = prefs.json(DOC_EDIT_KEPT, {}) || {};
    } catch {} // storage blocked: nothing kept
    const cutoff = Date.now() - DOC_KEPT_DAYS * 864e5;
    const stale = Object.keys(all).filter((id) => !(all[id]?.at > cutoff));
    for (const id of stale) {
      if (all[id].sealed) holdDraft(`document:${id}`, "");
      delete all[id];
    }
    //: Gone from storage too, not only from the offer.
    if (stale.length) prefs.setJSON(DOC_EDIT_KEPT, all);
    return all;
  }

  //: Which window wrote a copy: every window of the app shares this one store.
  function docThisWindow() {
    return (docKeptDrafts.window ||= Math.random().toString(36).slice(2));
  }

  //: The newest five are kept. A private document's words are sealed by the server and only a marker stays here
  //: (`holdDraft`, note-edit-kept.js; audit 1222, a2). Answers whether they were taken, for the lock to wait on.
  function docStoreDrafts(all, kept) {
    kept.by = docThisWindow();
    const taken = kept.private ? holdDraft(`document:${kept.id}`, JSON.stringify(kept)) : true;
    all[kept.id] = kept.private ? { id: kept.id, at: kept.at, by: kept.by, private: true, sealed: true } : kept;
    const newest = Object.values(all).sort((a, b) => b.at - a.at);
    for (const old of newest.splice(DOC_KEPT_MAX)) if (old.sealed) holdDraft(`document:${old.id}`, "");
    prefs.setJSON(DOC_EDIT_KEPT, Object.fromEntries(newest.map((one) => [one.id, one])));
    return taken;
  }

  //: **A document not yet made keeps its words too** (audit 1028 D3): typing into
  //: the blank page makes the row on the first key, and a refused or offline POST
  //: left the words nowhere. Kept under the id "new" with the file type the page
  //: was opened for; the first create that lands forgets it.
  function keepDocEditLocally() {
    if (!currentDoc ? false : !docDirty) return;
    //: Behind the lock the editor is emptied: a failed save kept "" over the sealed copy (L-documents-125).
    if ($("lock-overlay")?.matches(':not(.hidden):not([data-mode="prompt"])')) return;
    const content = docText();
    if (content.length > 2e6) return;
    try {
      const all = docKeptDrafts();
      if (!currentDoc) {
        if (!content.trim() && !$("doc-title").value.trim()) return;
        const inPrivate = Boolean(spacesCache.find((space) => space.id === activeSpaceId())?.is_private);
        return docStoreDrafts(all, { id: "new", title: $("doc-title").value, content, at: Date.now(), type: docTypeState.pending || null, private: inPrivate });
      }
      //: `base`: the hash of the server text this was typed over, so a later open can tell the copy is the newer (DX31).
      return docStoreDrafts(all, { id: currentDoc.id, title: $("doc-title").value, content, at: Date.now(), base: currentDoc.content_hash, eol: docEolApply("\n"), private: Boolean(currentDoc.is_private) });
    } catch {
      /* storage full or blocked: nothing more can be done at unload */
    }
  }

  //: `landed`: the text a save of this window just put on the server. A copy another window wrote with other words
  //: stays: that window's words are on no server, and it may be closed by now (a desktop window asks nothing).
  function forgetDocEditLocally(id, landed) {
    try {
      const all = docKeptDrafts();
      if (!(id in all)) return;
      if (landed !== undefined && all[id].by && all[id].by !== docThisWindow() && all[id].content !== landed) return;
      if (all[id].sealed) holdDraft(`document:${id}`, "");
      delete all[id];
      if (Object.keys(all).length) prefs.setJSON(DOC_EDIT_KEPT, all);
      else prefs.remove(DOC_EDIT_KEPT);
    } catch {
      /* nothing kept, nothing to forget */
    }
  }

  window.addEventListener("pagehide", keepDocEditLocally, true); // first: private-spaces.js shuts the spaces on the same event
  //: Lock loads the page afresh, so the open document can be back before its sealed copy is (`typed-words-back`).
  document.addEventListener("typed-words-back", () => currentDoc && !docDirty && offerKeptDocEdit(currentDoc));

  //: Called by openDocument once the document is on screen. A kept copy whose
  //: text is already the document's is dropped without a word. One typed over
  //: the text the server still holds (`base` is its `content_hash`) is the newer
  //: by construction, so it goes straight into the editor, as an edit that the
  //: ordinary autosave saves, with Undo in the toast (DX31: a fast reload showed
  //: the older text until a button was pressed). Any other is offered, not
  //: applied: the server has moved on since, and which text wins is the
  //: writer's to say.
  function adoptKeptDocEdit(id) {
    const all = docKeptDrafts();
    if (all[id]) prefs.setJSON(DOC_EDIT_KEPT, { ...all, [id]: { ...all[id], by: docThisWindow() } });
  }

  function offerKeptDocEdit(doc) {
    let kept = docKeptDrafts()[doc?.id ?? "new"];
    if (kept?.sealed && !offerKeptDocEdit.held) return offerHeldDocEdit(doc);
    if (kept?.sealed) [kept, offerKeptDocEdit.held] = [offerKeptDocEdit.held, null];
    //: No document: the unsaved new one, once per page load (`loadDocuments`). It comes back
    //: as a new page filled with its words, saved by the ordinary autosave.
    if (!doc) {
      const fresh = kept;
      if (!fresh || docSaveQueue.newOffered) return;
      docSaveQueue.newOffered = true;
      if (!fresh.content?.trim() && !fresh.title?.trim()) return forgetDocEditLocally("new");
      toastAction(`Your unsaved new document \u201c${clipText(fresh.title || "Untitled", 40)}\u201d was kept.`, "Put it back", async () => {
        adoptKeptDocEdit("new");
        await startBlankDocument(fresh.type);
        if (currentDoc) return;
        if (fresh.title) $("doc-title").value = fresh.title;
        const box = docSurface();
        if (box) docReplaceRange(box, 0, docText().length, String(fresh.content || ""));
        markDocDirty();
      });
      return;
    }
    if (!kept) return;
    if (kept.content === doc.content && (kept.title || "") === (doc.title || "")) {
      forgetDocEditLocally(doc.id);
      return;
    }
    const put = (title, content) => {
      const box = docSurface();
      if (!currentDoc || currentDoc.id !== kept.id || !box) return false;
      if (title) $("doc-title").value = title;
      docReplaceRange(box, 0, docText().length, String(content || ""));
      adoptKeptDocEdit(kept.id);
      return true;
    };
    const name = clipText(kept.title || "Untitled", 40);
    if (kept.base && kept.base === doc.content_hash) {
      if (!put(kept.title, kept.content)) return;
      markDocDirty();
      toastAction(`Restored your unsaved changes to \u201c${name}\u201d.`, "Undo", () => {
        if (!put(doc.title, doc.content)) return;
        forgetDocEditLocally(doc.id);
        clearTimeout(docSaveTimer);
        docDirty = false;
        $("doc-saved").textContent = "Saved"; docStampSaved();
      });
      return;
    }
    toastAction(`Your unsaved changes to \u201c${name}\u201d were kept.`, "Put them back", () => {
      //: The document has moved on since: what this replaces is one press away.
      const now = [$("doc-title").value, docText()];
      if (!put(kept.title, kept.content)) return;
      markDocDirty();
      toastAction(`Put your kept changes back into \u201c${name}\u201d.`, "Undo", () => put(...now) && markDocDirty());
    });
  }

  //: A private document's copy is read from the server first, then offered as any other.
  async function offerHeldDocEdit(doc) {
    const id = doc?.id ?? "new";
    if (!doc && docSaveQueue.newOffered) return;
    const held = await heldDraft(`document:${id}`);
    if (held === null) forgetDocEditLocally(id);
    if (!held || (currentDoc?.id ?? "new") !== id || docDirty) return;
    offerKeptDocEdit.held = held;
    offerKeptDocEdit(doc);
  }

  //: Plain copies of private documents from before the seal: sealed once, left as they are when that is refused.
  (async () => {
    for (const old of Object.values(docKeptDrafts())) {
      if (!old.private || old.sealed || !(await holdDraft(`document:${old.id}`, JSON.stringify(old)))) continue;
      const all = docKeptDrafts();
      if (all[old.id]?.at === old.at) prefs.setJSON(DOC_EDIT_KEPT, { ...all, [old.id]: { id: old.id, at: old.at, private: true, sealed: true } });
    }
  })();

  Object.assign(window, { keepDocEditLocally, forgetDocEditLocally, offerKeptDocEdit });
})();
