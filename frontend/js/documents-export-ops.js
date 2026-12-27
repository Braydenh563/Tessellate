// documents-export-ops.js: export to .md, .html, .docx, .pdf and a bundle, and the delete, rename, archive and restore operations with their Undo.
// Moved out of documents.js whole (L-documents-117) and wrapped: only what other files call goes on `window`.
(() => {
  //: One file name for every export: the server's rule (`_safe_filename`)
  //: written once more for the formats the browser builds itself, so a
  //: document is "Sleep-essay" as .md, .zip, .docx and .html alike.
  function docExportName(title, ext) {
    //: A code file's title is its file name ("app.py"): the dot stays, so the
    //: download is "app.py.html" and not "apppy.html".
    const cleaned = String(title || "").replace(/[^\p{L}\p{N}_\s.-]/gu, "").replace(/\.{2,}/g, ".").replace(/^\.+/, "").trim() || "document";
    return `${cleaned.replace(/[\s_]+/g, "-").slice(0, 60)}.${ext}`;
  }

  //: **One download, four routes to it.** The markdown, the bundle and the Word
  //: file are the same three steps (ask the server, read the filename off the
  //: header, save the blob) and differed only in the path, which is how the
  //: second one grows a subtly different error path from the first. The message
  //: on a refusal is the server's own `detail` where there is one: "this install
  //: has no Word exporter" is worth reading, and "Export failed (501)" is not.
  async function downloadDocumentExport(path, fallbackName) {
    if (!currentDoc) return;
    //: Fetched rather than navigated to. A plain link carries no X-Auth-Token,
    //: so the server answers 401 and the browser renders that error *in place of
    //: the app*: it navigates away instead of downloading.
    try {
      //: An added citation style is run by the page, so its wording goes with the request, for the saved text.
      const added = await window.docCite?.wording();
      if (added && docDirty) await saveDocument({ silent: true });
      // `api()` (F5) throws the server's own sentence on a refusal.
      const request = added ? { method: "POST", body: JSON.stringify(added), readOnly: true } : {};
      const response = await saveFromApi(`/documents/${currentDoc.id}/${path}`, fallbackName, request);
      const assets = Number(response.headers.get("X-Assets") || 0);
      const note = response.headers.get("X-Reimport"); // why this zip would be turned away here (`document_bundle`)
      if (note) toast(`Saved. ${note}`);
      else if (assets > 0) toast(`Saved with ${nounCount(assets, "image")} beside it`);
    } catch (error) {
      $("doc-status").classList.add("error");
      $("doc-status").textContent = error.message;
    }
  }

  //: A code file: no rendered form, and not the plain text or CSV a Word file or
  //: an image bundle still makes sense for. Its Download as .py is the file.
  function docIsCodeFile() {
    const type = docFileType();
    return !type.previewable && !["txt", "csv"].includes(type.ext);
  }

  //: The prose exports (images bundle, Word) turn markdown into something; a
  //: code file has no markdown, so they say so rather than saving a mangled file
  //: (the palette reaches these through a button the menu has hidden).
  function docCodeExportRefused(what) {
    if (!docIsCodeFile()) return false;
    toast(`${what} is for writing. A code file downloads as itself: use Download as .${docFileType().ext}.`, "info");
    return true;
  }

  function exportDocumentBundle() {
    if (docCodeExportRefused("The image bundle")) return;
    if (docFileType().ext !== "md") return toast(`The image bundle is for markdown documents. Use Download as .${docFileType().ext}.`, "info");
    return downloadDocumentExport("export.zip", "document.zip");
  }

  //: Replace in every document: the dialog's code is documents-replace.js,
  //: fetched on the first press (audit 1031 DC13).
  async function openDocReplace(carry = null) {
    if (!(await lazyScript("/js/documents-replace.js"))) return toast("Replace in every document could not be loaded.", true, { action: ["Try again", () => openDocReplace(carry)] });
    return docReplaceOpen(carry);
  }

  //: The same fetch, name and save as the zip and the Word file (audit FE-16:
  //: this was a second copy of `downloadDocumentExport`). One click, no dialog:
  //: the print dialog (L-documents-316) can still choose Markdown, but the
  //: Export submenu's own row is a direct download.
  function exportDocumentMarkdown() {
    return downloadDocumentExport("export.md", "document.md");
  }


  //: What comes out of the app and what does not. Everything in this list is
  //: something that works only inside a running Tessellate: a button with a
  //: listener that no longer exists, an icon whose font is not in the file, a
  //: link to `/documents/12`. Shipped as-is they would be an empty square, a
  //: dead control and a 404; dropped, the page reads.
  //: **One list of the renderer's chrome for the page, the file and the paper**
  //: (audit 1102 DX8, DX9): a code or table bar ("JS", "Copy", "Save"), a
  //: remote picture's "not loaded" note and a footnote's "Back" link are
  //: controls for the screen. The HTML export, the Word export
  //: (documents-word.js adds `button`) and paper
  //: (`docExportClean.paper`) all drop these three, and
  //: `tests/test_docs_1102_dx.py` pins that the lists agree.
  const DOC_EXPORT_STRIP = ".code-bar, .entry-image-note, a.md-fn-back, .code-actions, select, textarea, script, iframe, object, embed, i.ph, .ph-lead";

  //: What a table of notes and a diagram carry only while the app runs them.
  const DOC_EXPORT_LIVE = ".db-choose, .db-views, .db-body .menu-wrap, .md-mermaid-hit, .md-mermaid-as";

  //: **A control goes; the words it was wrapped around stay.** A `[[wikilink]]`
  //: renders as a `button.wiki-link` here, because in the app it opens the thing
  //: it names. Removing it with the other controls took the name out of the
  //: sentence: an exported page read "A link into the app: ." Measured, and it
  //: is the reason this is two rules rather than one selector.
  function docExportUnwrapControls(root) {
    //: An embedded board or document is one card that is all button: the card stays, as a card with nothing to press.
    for (const card of root.querySelectorAll("button.board-embed-open, button.embed-card")) {
      const still = Object.assign(document.createElement("div"), { className: card.className });
      still.append(...card.childNodes);
      card.replaceWith(still);
    }
    for (const node of [...root.querySelectorAll("button")]) {
      const words = (node.textContent || "").trim();
      //: A table of notes names each row by a button (`db-open`); the words are the row, so they stay as text like a wiki link does.
      if (!words || !node.matches(".wiki-link, .db-open")) {
        node.remove();
        continue;
      }
      const span = document.createElement("span");
      span.className = "doc-export-link";
      span.textContent = words;
      node.replaceWith(span);
    }
  }

  //: **The rendered pane's headings start at `h3`**, because the app's page
  //: already has an `h1` and an `h2` above the document and a pane that shouted
  //: over them would be wrong on screen. A file on its own has no such page: its
  //: first heading is the top of the only document there is. So the levels shift
  //: by two on the way out, which is the same hierarchy with its top where a
  //: standalone page expects it. The map is written out rather than computed so
  //: that `h6`, which has nowhere lower to go, is a decision rather than an
  //: arithmetic accident.
  const DOC_EXPORT_HEADINGS = { H3: "h1", H4: "h2", H5: "h3", H6: "h4" };

  function docExportPromoteHeadings(root) {
    //: The list is taken before anything is replaced: promoting in place while
    //: iterating a live list would walk into the `h1`s it has just made.
    for (const node of [...root.querySelectorAll("h3, h4, h5, h6")]) {
      const tag = DOC_EXPORT_HEADINGS[node.tagName];
      if (!tag) continue;
      const swap = document.createElement(tag);
      //: Not `style`: CSP refuses the attribute being written, and the clean below takes it out anyway.
      for (const attribute of [...node.attributes]) if (attribute.name !== "style") swap.setAttribute(attribute.name, attribute.value);
      while (node.firstChild) swap.appendChild(node.firstChild);
      node.replaceWith(swap);
    }
  }

  //: A plotted graph and a table of notes carry controls for the screen (zoom, sliders, refresh, the edit pencil). A file has none of
  //: them; the key's swatch is a coloured box whose colour is a style, which the clean-up below drops, so it becomes a drawn bar first.
  //: A property of `docExportClean`, not a name of its own: the shared scope's name count has no slack.
  function docExportClean(root) {
    for (const node of root.querySelectorAll(DOC_EXPORT_STRIP)) node.remove();
    docExportClean.figures(root);
    return docExportClean.rest(root);
  }

  docExportClean.figures = (root) => {
    //: A video is a player on screen and a line of text in a file or on paper: no poster, only its name.
    for (const box of [...root.querySelectorAll(".doc-video")]) {
      const note = document.createElement("p");
      note.className = "doc-export-missing";
      note.textContent = box.querySelector(".doc-video-name")?.textContent || "Video";
      box.replaceWith(note);
    }
    for (const swatch of [...root.querySelectorAll(".dg-swatch")]) {
      const bar = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      bar.setAttribute("class", "dg-swatch");
      bar.setAttribute("width", "16");
      bar.setAttribute("height", "4");
      const fill = document.createElementNS("http://www.w3.org/2000/svg", "rect");
      fill.setAttribute("width", "16");
      fill.setAttribute("height", "4");
      fill.setAttribute("fill", swatch.style.background || "currentColor");
      bar.append(fill);
      swatch.replaceWith(bar);
    }
    for (const node of root.querySelectorAll(".dg-tools, .dg-params, .dg-edit, .db-edit, .db-bar button")) node.remove();
  };

  //: The same for paper (documents-print.js), where the app's own stylesheet still applies: the controls go and the styles stay.
  //: The icon font is there too, so a callout's badge and an icon written in the text are drawn.
  docExportClean.paper = (root) => {
    for (const node of root.querySelectorAll(`${DOC_EXPORT_STRIP}, ${DOC_EXPORT_LIVE}`)) if (!node.matches(".callout-icon > i, .md-inline-icon")) node.remove();
    docExportClean.figures(root);
    docExportUnwrapControls(root);
    docExportPromoteHeadings(root);
    for (const node of root.querySelectorAll("[aria-level]")) node.removeAttribute("aria-level");
    return root;
  };

  docExportClean.rest = (root) => {
    //: A board's small picture is drawn by the app's own stylesheet, which a file does not have; its kind, name and count stay.
    for (const node of root.querySelectorAll(".board-embed-picture")) node.remove();
    docExportUnwrapControls(root);
    docExportPromoteHeadings(root);
    for (const box of root.querySelectorAll('input:not([type="checkbox"])')) box.remove();
    //: A task box stays, because an unticked box in a list is part of what the
    //: document says. Disabled, because ticking it in an exported file would
    //: change nothing anywhere and a control that does nothing is a lie.
    for (const box of root.querySelectorAll('input[type="checkbox"]')) {
      //: The file is written from the markup, where only the attribute says a box is ticked.
      box.toggleAttribute("checked", box.checked);
      box.setAttribute("disabled", "disabled");
      box.removeAttribute("onclick");
    }
    for (const link of root.querySelectorAll("a[href]")) {
      const href = link.getAttribute("href") || "";
      const external = /^(https?:|mailto:|#)/i.test(href);
      if (!external) link.removeAttribute("href");
    }
    //: Every `data-` attribute in the preview is a handle for this app's own
    //: listeners (a finding's index, a block id, a note id). None of them mean
    //: anything in a file, and one of them, a note id, is data about somebody's
    //: notebook travelling inside a document they meant to share.
    for (const node of root.querySelectorAll("*")) {
      for (const attribute of [...node.attributes]) {
        if (attribute.name.startsWith("data-") || attribute.name.startsWith("on")) {
          node.removeAttribute(attribute.name);
        }
        //: The CSP refuses an inline style in this app's own page and an
        //: exported file has no CSP at all, which is exactly why they are
        //: stripped rather than kept: a style attribute here would be the app's
        //: own token vocabulary (`var(--accent-soft)`) resolving to nothing.
        if (attribute.name === "style") node.removeAttribute("style");
        //: The preview's demoted heading level (navigation.js) is wrong in a file: an h1 read as level 3 (L-documents-194).
        if (attribute.name === "aria-level") node.removeAttribute("aria-level");
      }
    }
    //: A saved file has no script (L-documents-98, measured in Chromium): a board card dragged there dropped nowhere, and the
    //: view switch and the Group by and Date in pickers were empty shells (a bare "Group by" label), so none of it goes in.
    for (const node of root.querySelectorAll(DOC_EXPORT_LIVE)) node.remove();
    for (const card of root.querySelectorAll(".db-card[draggable]")) card.removeAttribute("draggable");
    return root;
  };

  //: The HTML, deck and PDF exports live in documents-export.js, fetched on the first press (audit 1031 DC13).
  async function exportDocumentSlides() {
    if (!(await lazyScript("/js/documents-export.js"))) return toast("The export could not be loaded.", true, { action: ["Try again", exportDocumentSlides] });
    return docExportHtmlRun(true);
  }

  //: Word in one press, as .md and .txt are; the dialog of Print or export makes the same file with a page of its own.
  async function exportDocumentWord() {
    if (!(await lazyScript("/js/documents-export.js"))) return toast("The export could not be loaded.", true, { action: ["Try again", exportDocumentWord] });
    await docExportHtmlRun.word();
    document.dispatchEvent(new Event("doc-menu-done"));
  }

  async function exportDocumentPdf() {
    await docExportVia("pdf");
    document.dispatchEvent(new Event("doc-menu-done"));
  }

  //: The print and export dialog, with the format the row asked for chosen (L-documents-316); its code is fetched on the first press.
  async function docExportVia(format) {
    if (!(await lazyScript("/js/documents-export.js"))) return toast("The export could not be loaded.", true, { action: ["Try again", () => docExportVia(format)] });
    return docExportHtmlRun.dialog(format);
  }


  //: **A deleted document goes to the recycle bin** (WORLD_CLASS_PLAN 5 item
  //: 10), as a note does: `DELETE /documents/{id}` bins it, and Undo is
  //: `POST /documents/{id}/restore`, the same document with its id, its history,
  //: its attached notes and its reminders. Before the bin, Undo re-created the
  //: text as a new document and everything that pointed at the old id was lost.
  //: `pushUndo` puts it on the app-wide stack (Ctrl+Z, the status bar's Undo)
  //: and `toastAction` offers it at once, which is when people notice.
  //: `documents-undone`: the Library lists documents and diagrams too and redraws only on its own actions, so an undo or redo of one (toast, Ctrl+Z, status bar) left a row gone or old until the tab was re-entered (dgmlive2 1108); library.js listens.
  //: The document on screen has gone (binned, archived): the editor lets go of it and the next `loadDocuments` opens
  //: another. Its last open counts as settled, or the loader took it for a request still under way, opened nothing, and
  //: typing into the text left on screen made a second document of it.
  function docLetGo(id) {
    if (currentDoc?.id !== id) return;
    clearTimeout(docSaveTimer);
    docDirty = false;
    currentDoc = null;
    docLoadSeen.seq = docOpenSeq;
  }
  //: Words typed inside the autosave pause go to the server before the document leaves it, or Undo brings back the text from before them (L-documents-273).
  async function docFlushBeforeLeaving(id) {
    if (currentDoc?.id !== id || !docDirty) return;
    clearTimeout(docSaveTimer);
    await saveDocument({ silent: true });
  }
  //: The open document was binned from somewhere else (the Library, another window): left on screen, every word typed
  //: into it was refused with "This document is in the bin". Words not saved yet keep it there, to be copied out.
  async function docLeaveIfGone() {
    const id = currentDoc?.id;
    if (!id || docDirty || docs.some((doc) => doc.id === id)) return;
    const seq = docOpenSeq;
    const gone = await apiJson(`/documents/${id}`, { silent: true }).then(() => false, (error) => error.status === 404);
    if (!gone || seq !== docOpenSeq || docDirty) return;
    docLetGo(id);
    await loadDocuments();
  }
  document.addEventListener("docs-landed", docLeaveIfGone);
  async function deleteDocumentWithUndo(doc) {
    const bin = async () => {
      await docFlushBeforeLeaving(doc.id);
      await apiJson(`/documents/${doc.id}`, { method: "DELETE" });
      docLetGo(doc.id);
    };
    await bin();
    const title = doc.title || "Untitled";
    const action = pushUndo(
      `Moved “${title}” to the bin`,
      async () => {
        await apiJson(`/documents/${doc.id}/restore`, { method: "POST" });
        await loadDocuments(doc.id);
        document.dispatchEvent(new Event("documents-undone"));
      },
      async () => {
        await bin();
        await loadDocuments(currentDoc?.id);
        document.dispatchEvent(new Event("documents-undone"));
      }
    );
    toastAction(`Moved ${toastName(title, "the document")} to the bin.`, "Undo", async () => {
      await action.undo();
      //: `settleUndoFromToast`, not a bare stack pop: the toast's Undo and the
      //: status bar's Undo are the same action, and without this a later Ctrl+Z
      //: would run the same restore a second time.
      settleUndoFromToast(action);
      toast(`Restored ${toastName(title, "the document")}.`);
    }, { also: GO_TO_BIN });
  }

  //: **Every act on a document is one undo step** (DOCUMENTS 24 row 1, rule
  //: 1.8). Each goes through `offerUndo`: the step on the app's stack (Ctrl+Z,
  //: the status bar, its history menu) and the toast's Undo are one entry, and
  //: each undo is the server's own inverse (unarchive, re-attach, the old title
  //: put back), so nothing is re-created under a new id. Measured with
  //: `undo.js` and `docacts76.js`: 2 of 11 acts undid before this, 11 of 11 after.
  function docPutFields(id, fields) {
    return apiJson(`/documents/${id}`, { method: "PUT", body: JSON.stringify(fields) });
  }

  async function renameDocumentWithUndo(doc, next) {
    const before = doc.title || "Untitled";
    //: **A write's answer is the row** (audit 1031 DC7, second half): the PUT
    //: returns the document, so the list takes it in place, and the open
    //: document's title box and record follow, where a read of the whole list
    //: (two pages at 230 documents) and a reopen of the open one used to.
    const settle = async (saved, title) => {
      if (currentDoc?.id === saved.id) {
        $("doc-title").value = title;
        currentDoc = { ...currentDoc, title: saved.title, updated_at: saved.updated_at };
      }
      if (!docs.some((d) => d.id === saved.id)) return loadDocuments(currentDoc?.id);
      docs = docs.map((d) => (d.id === saved.id ? { ...d, ...saved } : d));
      renderDocList();
    };
    //: `put` stays one expression so the PUT sits in this function, beside the
    //: `offerUndo` that carries it: tests/test_undo_coverage.py reads a block body
    //: as a function of its own and then finds a write with no undo near it.
    const undone = () => document.dispatchEvent(new Event("documents-undone"));
    const put = async (title) => settle(await docPutFields(doc.id, { title }), title).then(undone);
    const saved = await docPutFields(doc.id, { title: next });
    offerUndo(`Renamed “${clipText(before, 40)}”`, `Renamed to “${clipText(next, 40)}”.`, () => put(before), () => put(next));
    await settle(saved, next);
    offerWikiRename(null, { renamed_from: before }, `/documents/${doc.id}`);
  }

  async function archiveDocumentWithUndo(doc) {
    const archive = async () => {
      await docFlushBeforeLeaving(doc.id);
      await apiJson(`/documents/${doc.id}/archive`, { method: "PUT" });
      docLetGo(doc.id);
      await loadDocuments(currentDoc?.id);
    };
    await archive();
    offerUndo(
      `Archived “${clipText(doc.title || "Untitled", 40)}”`,
      "Archived. It is in the Library, under Archived.",
      async () => {
        await apiJson(`/documents/${doc.id}/unarchive`, { method: "PUT" });
        await loadDocuments(doc.id);
        document.dispatchEvent(new Event("documents-undone"));
      },
      async () => {
        await archive();
        document.dispatchEvent(new Event("documents-undone"));
      }
    );
  }

  //: Creating is an act too: its undo bins the new document (the recycle bin
  //: keeps its id), its redo brings the same one back. On the stack with no
  //: toast: the new page opening is the answer, and a toast on every page made
  //: would be noise.
  function offerCreateUndo(doc) {
    pushUndo(
      `Created “${clipText(doc.title || "Untitled", 40)}”`,
      async () => {
        await apiJson(`/documents/${doc.id}`, { method: "DELETE" });
        docLetGo(doc.id);
        await loadDocuments(currentDoc?.id);
      },
      async () => {
        await apiJson(`/documents/${doc.id}/restore`, { method: "POST" });
        await loadDocuments(doc.id);
      }
    );
  }

  //: Several documents made by one act (an import): one step that bins them all
  //: and, on redo, brings the same ones back.
  function offerCreatedDocsUndo(docs) {
    if (docs.length === 1) return offerCreateUndo(docs[0]);
    const each = (verb) => async () => {
      for (const doc of docs) {
        if (verb === "bin") await apiJson(`/documents/${doc.id}`, { method: "DELETE" });
        else await apiJson(`/documents/${doc.id}/restore`, { method: "POST" });
      }
      await loadDocuments(currentDoc?.id);
    };
    return pushUndo(`Imported ${nounCount(docs.length, "document")}`, each("bin"), each("restore"));
  }

  //: A note's link to this document, either way round. The server answers with
  //: the whole document, which is what the panel draws from.
  async function docSetNoteLink(docId, noteId, linked) {
    const full = linked
      ? await apiJson(`/documents/${docId}/notes`, { method: "POST", body: JSON.stringify({ entry_id: noteId }) })
      : await apiJson(`/documents/${docId}/notes/${noteId}`, { method: "DELETE" });
    if (currentDoc?.id === docId) currentDoc = full;
    renderDocNotes();
    //: Detaching can move a note *into* the backlinks list: it may still
    //: mention this document by [[title]], and that connection only becomes
    //: visible once it is no longer filed under it.
    renderDocBacklinks();
    refreshEntries([noteId]);
  }

  async function unlinkDocNoteWithUndo(note) {
    const docId = currentDoc.id;
    await docSetNoteLink(docId, note.id, false);
    offerUndo("Detached a note", "Note detached. The note itself is kept.", () => docSetNoteLink(docId, note.id, true), () => docSetNoteLink(docId, note.id, false));
  }

  async function docSetBookmark(docId, bookmarkId, attached) {
    await (attached
      ? apiJson(`/documents/${docId}/bookmarks`, { method: "POST", body: JSON.stringify({ bookmark_id: bookmarkId }) })
      : apiJson(`/documents/${docId}/bookmarks/${bookmarkId}`, { method: "DELETE" }));
    if (currentDoc?.id === docId) renderDocBookmarks();
  }

  async function docBookmarkWithUndo(bookmarkId, attached) {
    const docId = currentDoc.id;
    await docSetBookmark(docId, bookmarkId, attached);
    offerUndo(
      attached ? "Attached a link" : "Removed a link",
      attached ? "Link attached." : "Link removed.",
      () => docSetBookmark(docId, bookmarkId, !attached),
      () => docSetBookmark(docId, bookmarkId, attached)
    );
  }

  //: A server-made change to the open text. `keep` makes it a step of the editor's
  //: history too (a restore, a replace across documents, an agent's edit): written
  //: outside it, the typing it wrote over could never be taken back (L-documents-3253).
  //: The act's own Undo and Redo then arrive here with the text that step's undo or
  //: redo gives, so the history is walked rather than written over.
  function docWriteOutsideHistory(text, keep = false) {
    const CM = window.CM6;
    if (!docCmView || !CM) {
      docSurface().text = text;
      return;
    }
    const current = docStr(docCmView.state.doc);
    if (current === text) return;
    //: A replay is tried on the state first, and sent only if it lands on this text.
    for (const replay of keep ? [CM.commands.redo] : [CM.commands.redo, CM.commands.undo]) {
      let step = null;
      replay({ state: docCmView.state, dispatch: (tr) => (step = tr) });
      if (step && docStr(step.state.doc) === text) {
        docCmView.dispatch(step);
        return;
      }
    }
    const [from, to, insert] = docUndoDiffRange(current, text);
    const annotations = [CM.state.Transaction.addToHistory.of(keep)];
    if (keep) annotations.push(CM.commands.isolateHistory.of("full"));
    docCmView.dispatch({ changes: { from, to, insert }, annotations });
  }

  function docShowSaved(saved, keep = false) {
    docs = docs.map((d) => (d.id === saved.id ? { ...d, ...saved } : d));
    if (currentDoc?.id !== saved.id) {
      renderDocList();
      return;
    }
    currentDoc = saved;
    docWriteOutsideHistory(saved.content || "", keep);
    $("doc-title").value = saved.title || "";
    renderDocPreview();
    docDirty = false;
    //: The write above reads as an edit and starts the autosave; the text is the server's own,
    //: and a save of it after an Undo had changed it again was a false 409 (L-documents-41).
    clearTimeout(docSaveTimer);
    $("doc-saved").textContent = "Saved"; docStampSaved();
    renderDocList();
  }

  //: **A restore is one step, not a confirm** (DOCUMENTS 24 row 4, the rule
  //: note-history.js's `restoreTo` already follows): it happens at once and
  //: Ctrl+Z puts back, byte for byte, the text and title that were on screen.
  async function restoreDocVersionWithUndo(entry) {
    const docId = currentDoc.id;
    await docFlushBeforeLeaving(docId); //: or the version the restore keeps misses the words typed last.
    const before = { content: docText(), title: $("doc-title").value.trim() || undefined, revision_source: "restore" };
    const restore = async () =>
      docShowSaved(await apiJson(`/documents/${docId}/revisions/${entry.id}/restore`, { method: "POST" }), true);
    await restore();
    offerUndo(
      `Restored the version from ${whenText(entry.created_at)}`,
      "Restored. Undo puts back the version you had.",
      async () => docShowSaved(await docPutFields(docId, before)),
      restore
    );
  }

  async function deleteCurrentDocument() {
    if (!currentDoc) return;
    //: No question first, as the list's own Move to bin asks none: the bin keeps it and the toast's Undo puts it back.
    await deleteDocumentWithUndo(currentDoc);
    await loadDocuments(currentDoc?.id);
    document.dispatchEvent(new Event("doc-menu-done"));
  }

  //: A document that did not open: a 404 ("gone") is not here to try again.
  function docOpenFailed(doc, id) {
    if (doc === "gone") return toastAction("That document is not here. It may be in the bin.", GO_TO_BIN.label, GO_TO_BIN.run);
    toast(voiceLine("failed", "open that document", "the one on screen is unchanged"), true, { action: ["Try again", () => openDocument(id)] });
  }

  //: The file's surface: what other files call (L-documents-117).
  Object.assign(window, { docExportName, downloadDocumentExport, docIsCodeFile, openDocReplace, DOC_EXPORT_STRIP, docExportClean, deleteDocumentWithUndo, renameDocumentWithUndo, archiveDocumentWithUndo, offerCreateUndo, offerCreatedDocsUndo, unlinkDocNoteWithUndo, docBookmarkWithUndo, docShowSaved, restoreDocVersionWithUndo, docOpenFailed });

  $("doc-connections").addEventListener("click", () => {
    if (!currentDoc) return;
    // Closes the ⋯ disclosure first: it is a `<details>`, so it stays open
    // behind the dialog otherwise, and it is the same width as the dialog's
    // own left edge.
    $("doc-dock-menu")?.removeAttribute("open");
    ensureModule("connections").then(() => openConnections("documents", currentDoc.id, currentDoc.title || "This document"));
  });

  $("doc-copy-link").addEventListener("click", () => {
    $("doc-dock-menu")?.removeAttribute("open");
    if (currentDoc) copyObjectAddress("document", currentDoc.id);
  });

  $("doc-export-md").addEventListener("click", exportDocumentMarkdown);
  $("doc-export-txt").addEventListener("click", () => downloadDocumentExport("export.txt", "document.txt"));


  $("doc-export-word").addEventListener("click", exportDocumentWord);
  $("doc-export-slides").addEventListener("click", exportDocumentSlides);

  //: A diagram's picture from the open page (R10): the editor's own text, so an unsaved change is in it.
  for (const [id, how] of [["doc-export-svg", "svg"], ["doc-export-picture", "png"], ["doc-copy-picture", "picture"]]) {
    $(id).addEventListener("click", async () => {
      $("doc-dock-menu")?.removeAttribute("open");
      if (await ensureModule("diagramEmbed")) diagramModel.embed.out(how, docText(), currentDoc?.title);
    });
  }

  $("doc-export-zip").addEventListener("click", exportDocumentBundle);


  $("doc-export-pdf").addEventListener("click", exportDocumentPdf);

  $("doc-delete").addEventListener("click", deleteCurrentDocument);

  $("doc-attach-bookmark").addEventListener("click", attachBookmarkToDocument);

  //: **A document's headings as a new mind map** (MINDMAP_PLAN decision 35):
  //: the map side does the work (`wbMapFromDocument`, whiteboard-map.js), from
  //: the text as it stands in the editor, saved or not.
  $("doc-map-headings")?.addEventListener("click", () => {
    if (currentDoc) wbMapFromDocument(currentDoc, docText());
  });
})();
