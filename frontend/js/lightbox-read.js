// lightbox-view.js, part 5: a document's own tools (edit, save, preview), reading and exporting its text, and the ⋯ menu. Functions of the open lightbox's state object; shares LightboxParts with lightbox-view.js.
(() => {
  const LightboxParts = window.openLightbox.parts;

  function lightboxRead(lb) {
  lb.setLightboxEditing = setLightboxEditing;
  lb.clearDocPreview = clearDocPreview;


    //: **Which PDF the OCR workspace should open, or null.** Set by
    //: `showDocument`'s PDF branch, where the file's identity is actually
    //: known; cleared wherever the lightbox resets for a new file.
    lb.lightboxOcrTarget = null;

    //: **One reader, not two**: the page reader (the OCR workspace: page rail, region boxes, per-page reads) at the page
    //: on screen, not the first. Falls back to the inline text beside the pages when it cannot be addressed (no id
    //: resolved): a flat reading beats a button that does nothing.
    lb.readWithAi = () => {
      if (lb.lightboxOcrTarget && typeof window.openOcrWorkspace === "function") {
        //: **The lightbox goes before the workspace arrives**: it sits a layer above, so the workspace opened behind it.
        //: The target and the page are read first, because `close()` empties the viewer's own state.
        const target = lb.lightboxOcrTarget;
        const atPage = lb.docPageCount ? lb.docPage : 0;
        lb.close();
        window.openOcrWorkspace(target, [], atPage);
        return;
      }
      lb.lightboxLoadExtractedText?.();
    };

    //: The picture's door into the workspace (the ⋯ row and the button by its text): where a line came from is asked
    //: while looking at the page. Only for a type the reader can open, told by the file's own address too: a picture in
    //: a note is named by its words, which end in no `.jpg`.
    lb.canOpenBeside = (item) => Boolean(lb.mediaId(item) || item.attachmentId) && /\.(png|jpe?g|gif|webp|bmp)$/im.test(`${item.ownName || item.filename || ""}\n${String(item.getUrl?.() || "").split("?")[0]}`);
    //: The viewer closes first: two stacked overlays leave the page behind unreachable.
    lb.openBeside = () => {
      if (lb.docPageCount) return lb.readWithAi();
      const item = lb.items[lb.index];
      lb.close();
      //: `_src`, not `url`: `getUrl` has run it through `mediaSrc` already (a staged picture is a blob).
      return window.openOcrWorkspace?.({
        id: lb.mediaId(item) || item.attachmentId, _isAttachment: !lb.mediaId(item), _isImage: true, _src: item.attachmentId ? mediaSrc(`/files/${item.attachmentId}`) : item.getUrl(), original_name: item.ownName || item.filename,
      }, []);
    };

    //: **Edit / Save / Cancel for a text file**, §R7.1 item 2. Set by
    //: `showDocument` for whichever file is open; null while the lightbox is
    //: showing a picture or a PDF's pages, which is what keeps these three
    //: buttons from acting on the file that happened to be open before.
    lb.lightboxEditTarget = null;

    function setLightboxEditing(on) {
      lb.docEdit.classList.toggle("hidden", !on);
      lb.docBody.classList.toggle("hidden", on);
      //: Find-in-document searches the *rendered* body, so it has nothing to
      //: work on while the source is showing, or when the file gave no text.
      lb.findWell.classList.toggle("hidden", on || !lb.lightboxExtractedText);
      lb.findCount.classList.add("hidden");
      lb.editFileBtn.classList.toggle("hidden", on);
      saveFileBtn.classList.toggle("hidden", !on);
      cancelEditBtn.classList.toggle("hidden", !on);
      if (!on) return;
      openedDraft();
      lb.docEdit.oninput = () => (saveFileBtn.disabled = !editDirty());
      lb.docEdit.focus();
    }
    //: The draft as the box holds it when the edit opens (a textarea rewrites line endings), so Save wakes
    //: and the leaving question is asked only for a change the person made.
    let opened = "";
    function openedDraft() {
      opened = lb.docEdit.value;
      saveFileBtn.disabled = true;
    }
    lb.editing = () => lb.docEdit.isConnected && !lb.docEdit.classList.contains("hidden");
    const editDirty = () => lb.editing() && lb.docEdit.value !== opened;

    //: **One guard for every way off an edit** (the X, Escape, a click beside the file, the arrows and the strip all
    //: dropped the draft unasked): a changed draft asks first, in the graph's note card's words. Clean, `go` runs at once.
    let asking = false;
    async function leaveEdit(go) {
      if (!editDirty()) return go();
      if (asking) return;
      asking = true;
      const leave = await confirmDialog("Discard your changes to this file?", { confirmLabel: "Discard changes", cancelLabel: "Keep editing" }).finally(() => (asking = false));
      if (leave) go();
      else lb.docEdit.focus({ preventScroll: true });
    }
    lb.leave = () => leaveEdit(lb.close);
    lb.go = (i) => leaveEdit(() => lb.show(i));
    lb.cancelEdit = () => leaveEdit(() => (setLightboxEditing(false), lb.editFileBtn.focus({ preventScroll: true })));

    lb.editFileBtn = lb.actionBtn("ph:pencil-simple Edit", "Edit this file's text", () => {
      if (!lb.lightboxEditTarget) return;
      lb.docEdit.value = lb.lightboxEditTarget.text;
      setLightboxEditing(true);
    });
    lb.editFileBtn.classList.add("hidden");

    //: Escape in a file being edited is its Cancel; the next one closes.
    lb.escape = () => (lb.editing() ? lb.cancelEdit() : lb.close());
    const cancelEditBtn = lb.actionBtn("ph:x Cancel", "Leave the file as it was", () => lb.cancelEdit());
    cancelEditBtn.classList.add("hidden");

    const saveFileBtn = lb.actionBtn("ph:check Save changes", "Save this text back over the file", async (button) => {
      if (!lb.lightboxEditTarget) return;
      button.disabled = true;
      try {
        const wasText = lb.lightboxEditTarget.text;
        //: `base_hash`: the text this edit opened on, so a save over a file another window changed meanwhile is
        //: asked about (keep mine, take theirs), not silently written over it (WORLD_CLASS_PLAN 22.1 item 5).
        let saved = null;
        while (!saved) {
          try {
            saved = await apiJson(lb.lightboxEditTarget.url, {
              method: "PUT",
              body: JSON.stringify({ text: lb.docEdit.value, base_hash: lb.lightboxEditTarget.hash }),
            });
          } catch (error) {
            if (!isEditConflict(error)) throw error;
            const current = error.detail.current;
            const answer = await editConflictPrompt({ noun: "file", mine: lb.docEdit.value, theirs: current.content || "" });
            if (answer === "mine") lb.lightboxEditTarget.hash = current.content_hash;
            else {
              if (answer === "theirs") {
                lb.lightboxEditTarget.text = current.content || "";
                lb.lightboxEditTarget.hash = current.content_hash;
                lb.docEdit.value = lb.lightboxEditTarget.text;
                openedDraft();
              }
              return;
            }
          }
        }
        lb.lightboxEditTarget.hash = saved.content_hash || null;
        pushRequestUndo("Edited a file's text", lb.lightboxEditTarget.url, "PUT", { text: wasText }, { text: saved.text ?? lb.docEdit.value }, () => lb.lightboxLoadExtractedText?.());
        //: Re-rendered from what the server wrote back, not from what was
        //: typed. They are the same today; if they ever differ, a normalised
        //: line ending, a file the OS rewrote, the reader should be looking at
        //: the file, not at the draft of it.
        lb.lightboxEditTarget.text = saved.text || "";
        setLightboxEditing(false);
        lb.editFileBtn.focus({ preventScroll: true });
        lb.lightboxLoadExtractedText?.();
        toast(voiceLine("done", "Saved"));
      } catch (error) {
        //: A 409 is the server declining to overwrite (`docview.editability`),
        //: and its `detail` is written to be read by a person, so it is shown
        //: rather than replaced with a generic failure.
        toast(error.message || voiceLine("failed", "save that file"), true);
      } finally {
        button.disabled = !editDirty();
      }
    });
    saveFileBtn.classList.remove("ghost");
    saveFileBtn.classList.add("hidden");

    //: **Exporting the *text*, which is a different thing from Save** (§R7.1
    //: item 5, "export, per-format, from the same place the file is viewed").
    //: Save hands back the file as it is on disk, the .pdf, the .docx. This
    //: hands back what the viewer is showing, which for a scanned PDF or a Word
    //: file is the only readable form of it the app has. A row of the ⋯.
    //:
    //: The extension follows `kind`, not the source file's: markdown text saved
    //: as `report.pdf.md` is honest about being neither a PDF nor a plain
    //: transcript, and opens in the right thing.
    lb.lightboxExtractedText = null;
    lb.exportText = async () => {
      try {
        const { name, kind, text } = lb.lightboxExtractedText;
        const stem = (name || "document").replace(/\.[^./\\]+$/, "") || "document";
        const extension = kind === "markdown" ? "md" : "txt";
        await saveFile(`${stem}.${extension}`, new Blob([text], { type: "text/plain" }));
      } catch (error) {
        toast(error.message || voiceLine("failed", "export that text"), true);
      }
    };

    //: Whether the preview frame is currently showing something.
    let docPreviewOn = false;

    function clearDocPreview() {
      docPreviewOn = false;
      //: Removed, not blanked: a kept frame shows the last file's page while the next loads (L-general-476).
      lb.docFrame?.remove();
      lb.docFrame = null;
      lb.previewHtmlBtn.setAttribute("aria-pressed", "false");
      setLabel(lb.previewHtmlBtn, "ph:browser Preview");
    }

    lb.previewHtmlBtn = lb.actionBtn("ph:browser Preview", "Show this page as it looks, scripts off", () => {
      if (docPreviewOn) {
        clearDocPreview();
        lb.docBody.classList.remove("hidden");
        lb.findWell.classList.remove("hidden");
        return;
      }
      if (!lb.lightboxPreviewSource) return;
      //: **A server URL, not a `blob:` from the text we already have.** The
      //: first version did the obvious thing and built a Blob, and a `blob:`
      //: document inherits its creator's CSP, so this app's `style-src 'self'`
      //: applied to the framed page and refused the page's *own* `<style>`
      //: block. Measured: "Refused to apply inline style", and a page setting
      //: `background:#eef` rendered transparent. `/files/{id}/html-preview`
      //: carries its own policy (`HTML_PREVIEW_CSP`, routes_files.py): 
      //: sandboxed, scriptless, and allowed to style itself.
      const frame = lb.makeDocFrame();
      frame.src = mediaSrc(lb.lightboxPreviewSource);
      docPreviewOn = true;
      frame.classList.remove("hidden");
      lb.docBody.classList.add("hidden");
      //: Find-in-document reads the rendered *source* listing; the frame is a
      //: separate document this page deliberately cannot reach into.
      lb.findWell.classList.add("hidden");
      lb.findCount.classList.add("hidden");
      lb.previewHtmlBtn.setAttribute("aria-pressed", "true");
      setLabel(lb.previewHtmlBtn, "ph:code Show source");
    });
    lb.previewHtmlBtn.classList.add("hidden");
    lb.previewHtmlBtn.setAttribute("aria-pressed", "false");

    //: The URL the preview frame would load, set by `showDocument` only for a
    //: file that is actually HTML *and* is a real attachment (a `/media/`
    //: upload is never HTML, `MEDIA_SUFFIXES` is images and PDF, and a native
    //: document has no file behind it at all). Null the rest of the time, which
    //: is what keeps the button from framing the file viewed before this one.
    lb.lightboxPreviewSource = null;
  }
  LightboxParts.read = lightboxRead;

  //: A picture private to its chat (L-chat-680) is read by nothing and listed nowhere, so its menu has the one row that
  //: files it (L-chat-1108); Undo makes it private again.
  function lightboxPrivateMenu(item) {
    const put = (on) => apiJson(`/media/${item.id}/library`, { method: on ? "POST" : "DELETE" }).then(() => (item.private = !on));
    const add = () => put(true).then(
      () => offerUndo("Added a picture to the Library", "Added to your Library. Its caption is written in the background.", () => put(false), () => put(true)),
      () => toast("The picture could not be added to the Library.", "info")
    );
    return [{ label: "ph:images Add to the image library", title: "Keep this picture in your Library", group: "read", run: add }];
  }

  //: **What the file on screen can hand over**: the picture, its text, a tab of its own. No row that would do nothing.
  function fileRows(lb, item) {
    const rows = [];
    const picture = !lb.img.classList.contains("hidden") && !item.kind;
    if (picture) rows.push({ label: "ph:image Copy image", title: "Copy this picture (Ctrl+C)", group: "file", run: lb.copyPictureNow });
    if (lb.shownText()) rows.push({ label: "ph:text-aa Copy text", title: lb.docPageCount ? `Copy the text read from page ${lb.docPage + 1}` : "Copy the text of this file", group: "file", run: () => lb.copyText() });
    if (lb.lightboxExtractedText) rows.push({ label: "ph:export Export text", title: "Save the extracted text as a file", group: "file", run: lb.exportText });
    //: A picture in a note a person can write in (image-layout.js `draw`).
    if (item.draw) rows.push({ label: "ph:pencil-simple Draw on this picture", title: "In Quick sketch, its marks kept", group: "file", run: () => (lb.close(), item.draw()) });
    if (!item.kind) rows.push(lb.openTabRow);
    return rows;
  }

  //: **The jobs that read or describe a picture**, by its media row's id (a picture opened from a note learns it from
  //: `/media/meta`, lightbox-info.js), at the endpoints the gallery's own ⋯ uses. A job outlives the window that started
  //: it: its progress is a toast outside the viewer, the panel is redrawn only if it is still there, and the Library
  //: behind is refreshed either way.
  function lightboxJobs(lb, item) {
    const id = lb.mediaId(item);
    const run = (label, busyText, endpoint, applyTo) => async () => {
      const name = item.filename || "this file";
      const progress = toastProgress(`${busyText} ${name}`);
      try {
        //: Registered with the OCR workspace's own in-flight map, so a read started here is findable after this closes.
        //: `force: true`, always: a press *is* the request to do it again; the server's "keep what exists" guard is for
        //: the automatic pass on upload.
        const updated = await (window.trackOcrRead || ((_i, _l, p) => p))(
          item.id ? item : { ...item, id },
          `${busyText} ${name}`,
          apiJson(`/media/${id}${endpoint}`, { method: "POST", body: JSON.stringify({ force: true }) })
        );
        applyTo(updated);
        if (lb.overlay.isConnected && lb.items[lb.index] === item) lb.renderInfo(item, true);
        if (typeof loadLibrary === "function") loadLibrary();
        progress.done(`Finished reading ${name}.`, {
          actionLabel: "Show it",
          onAction: () => {
            switchTab("library");
            if (typeof renderLibrary === "function") renderLibrary();
          },
          go: { tab: "library" },
        });
      } catch (err) {
        progress.done(err.message || `Couldn't ${label.toLowerCase()}.`, { isError: true });
      }
    };
    //: The response carries both readings, so both are taken from it: a model's read used to drop the stored Tesseract
    //: one, and Tesseract's to promote itself over the model's.
    const readings = (row) => {
      Object.assign(item, lightboxReadingsFor(row), { sure: null });
      lb.askSure(item, "upload", id);
    };
    return {
      describe: run("describe", "Describing…", "/caption", (row) => {
        item.caption = row.caption || "";
        item.captionByline = lb.captionBylineFor(row);
      }),
      vision: run("read text", "Reading…", "/vision-ocr", readings),
      ocr: run("read text", "Reading…", "/ocr", readings),
    };
  }

  function readRows(lb, item) {
    if (lb.docPageCount) return [{ label: "ph:sparkle Read text with AI", title: "Open the page reader at this page", group: "read", run: lb.readWithAi }];
    const beside = lb.canOpenBeside(item)
      ? [{ label: "ph:selection-all See text on the page", title: "Open the file beside its text", description: "Open this file beside the text read from it", group: "read", run: lb.openBeside }]
      : [];
    if (!lb.mediaId(item) || lb.img.classList.contains("hidden")) return beside;
    const jobs = lb.jobs(item);
    const rows = [
      { label: "ph:sparkle Describe with AI", title: "Write a caption for this image", group: "read", run: jobs.describe },
      { label: "ph:sparkle Read text with AI", title: "Read the text with a vision model", description: "Read the text in this image with a vision model", group: "read", run: jobs.vision },
    ];
    //: Named for the method (Tesseract), and left out, not greyed, on a machine without it: this app never installs the
    //: binary, so a disabled row could never become enabled.
    if (!modelStatus || modelStatus.tesseract_available !== false) {
      rows.push({
        label: "ph:scan Read text (Tesseract OCR)",
        title: "Read the text with Tesseract",
        description: "Read the text in this image with Tesseract, a fast local tool, no AI model involved",
        group: "read",
        run: jobs.ocr,
      });
    }
    return [...rows, ...beside];
  }

  //: Rename and delete are the Library's to offer (`item.id`): taken from a note's picture, a delete would leave a hole
  //: in the note being read.
  function manageRows(lb, item) {
    //: The gallery behind the viewer, drawn again after a rename or a delete in it, and after their undo.
    const repaint = () => (typeof renderLibraryImagesGallery === "function" ? renderLibraryImagesGallery() : null);
    const rename = async () => {
      const was = item.filename || "";
      const next = await promptDialog("Rename this file", was, { confirmLabel: "Rename", required: true });
      if (!next || next === was) return;
      try {
        const updated = await apiJson(`/media/${item.id}`, { method: "PUT", body: JSON.stringify({ original_name: next }) });
        pushRequestUndo("Renamed an image", `/media/${item.id}`, "PUT", { original_name: was }, { original_name: updated.original_name }, repaint);
        repaint();
        item.filename = updated.original_name;
        if (lb.overlay.isConnected) lb.renderInfo(lb.items[lb.index], true);
      } catch (err) {
        toast(err.message || voiceLine("failed", "rename that image"), true);
      }
    };
    const remove = async () => {
      if (!(await confirmDialog(`Delete "${item.filename || "this image"}"?\n\n${GO_TO_BIN.promise()}`))) return;
      try {
        const gone = await apiJson(`/media/${item.id}`, { method: "DELETE" });
        pushTokenUndo(`Deleted “${item.filename || "an image"}”`, [{ del: [`/media/${item.id}`, "DELETE"], restore: "/media/restore", token: gone.undo_token }], repaint,
          `Moved “${item.filename || "an image"}” to the bin.`, { also: GO_TO_BIN });
        repaint();
        const at = lb.items.indexOf(item);
        if (at >= 0) lb.items.splice(at, 1);
        if (!lb.items.length) lb.close();
        else if (lb.overlay.isConnected) lb.show(Math.min(lb.index, lb.items.length - 1));
      } catch (err) {
        toast(err.message || voiceLine("failed", "delete that image"), true);
      }
    };
    return [
      { label: "ph:pencil-simple Rename", title: "Rename this file", group: "manage", run: rename },
      { label: "ph:trash Delete", title: "Delete this file", group: "delete", danger: true, run: remove },
    ];
  }

  //: The ⋯, on every file: what the bar has no room for, in the order of handing over, reading, managing. Built again
  //: as the file's facts arrive, never under an open menu.
  function lightboxMoreMenu(lb) {
    lb.jobs = (item) => lightboxJobs(lb, item);
    let moreMenu = null;
    lb.syncMoreMenu = (item) => {
      if (moreMenu?.querySelector('.kebab-opener[aria-expanded="true"]')) return;
      const own = item.id && !item.kind;
      const rows = [
        ...fileRows(lb, item),
        ...(item.private ? lightboxPrivateMenu(item) : readRows(lb, item)),
        ...(own && !item.private ? manageRows(lb, item) : []),
      ];
      const had = moreMenu?.contains(document.activeElement);
      moreMenu?.remove();
      moreMenu = null;
      if (!rows.length) return;
      const menu = kebabMenu(rows, "More actions for this file");
      moreMenu = menu;
      lb.topActions.insertBefore(menu, lb.closeBtn);
      if (had) menu.querySelector("button").focus({ preventScroll: true });
    };
  }
  LightboxParts.menu = lightboxMoreMenu;
})();
