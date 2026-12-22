// lightbox-view.js, part 5: the dock's reading and editing actions (read with AI, edit, save, export text, preview) and the more menu. Functions of the open lightbox's state object; shares LightboxParts with lightbox-view.js.
(() => {
  const LightboxParts = window.openLightbox.parts;

  function lightboxRead(lb) {
  lb.setLightboxEditing = setLightboxEditing;
  lb.clearDocPreview = clearDocPreview;


    // Only shown while a PDF is displayed as pages (see showDocument): swaps
    // to the AI-extracted-text view on demand, rather than automatically. A
    // PDF's *pages* render with zero AI involvement; reading its words with a
    // model is a deliberate, opt-in second step, not something a user has to
    // sit through just to look at their own document.
    //: **Which PDF the OCR workspace should open, or null.** Set by
    //: `showDocument`'s PDF branch, where the file's identity is actually
    //: known; cleared wherever the lightbox resets for a new file.
    lb.lightboxOcrTarget = null;

    lb.readWithAiBtn = lb.actionBtn("ph:sparkle Read text with AI", "Open the page reader: see each page beside what it says", () => {
      //: **One reader, not two.** Reported: *"that panel is separate from the
      //: lightbox where you can select to read the text on the document, and I
      //: feel like that button should show the other text on page panel
      //: popup."* This button used to swap the lightbox to a flat blob of
      //: extracted text, while the OCR workspace, page rail, region boxes,
      //: per-page and now per-range reads, copy, save as note, was a separate
      //: window reachable only from a file card's menu. Two answers to "what
      //: does this document say", and the worse one was on the file you were
      //: looking at.
      //:
      //: Falls back to the old inline text when the workspace cannot be
      //: addressed (no id resolved, or library.js absent on this surface):
      //: degrading to the flat reading beats a button that does nothing.
      //: **At the page you are looking at, not at page 1.** Phase 7.1 asked for
      //: "a way into the OCR Workspace at that page", and the third argument is
      //: it: a fifteen-page scan opened at its first page from page nine is a
      //: navigation the reader has to redo by hand, every time.
      if (lb.lightboxOcrTarget && typeof window.openOcrWorkspace === "function") {
        //: **The lightbox goes before the workspace arrives.** Reported: *"when
        //: I open a pdf file in the lightbox and press the read text with ai, it
        //: opens the ocr workspace but behind the lightbox so the lightbox needs
        //: to close when the workspace opens."* Measured: `.lightbox` is
        //: `z-index: 1020` (raised there to clear the CSS full-screen graph, see
        //: its own comment) and the workspace is a `.modal-overlay` at 1010, so
        //: the workspace really did open underneath and every click landed on
        //: the lightbox's zoom-out backdrop instead. The fix is the one the
        //: gallery kebab's "See text on the page" row already uses ten lines
        //: down, `close()` first: two stacked overlays leave the page behind
        //: unreachable whichever of them wins the stacking contest, so raising
        //: the workspace above the lightbox would answer the z-index and not the
        //: report. The target and the page are read into locals before the
        //: dismiss because `close()` empties the lightbox's own state.
        const target = lb.lightboxOcrTarget;
        const atPage = lb.docPageCount ? lb.docPage : 0;
        lb.close();
        window.openOcrWorkspace(target, [], atPage);
        return;
      }
      lb.lightboxLoadExtractedText?.();
    });
    lb.readWithAiBtn.classList.add("hidden");

    //: **Edit / Save / Cancel for a text file**, §R7.1 item 2. Set by
    //: `showDocument` for whichever file is open; null while the lightbox is
    //: showing a picture or a PDF's pages, which is what keeps these three
    //: buttons from acting on the file that happened to be open before.
    lb.lightboxEditTarget = null;

    function setLightboxEditing(on) {
      lb.docEdit.classList.toggle("hidden", !on);
      lb.docBody.classList.toggle("hidden", on);
      //: Find-in-document searches the *rendered* body, so it has nothing to
      //: work on while the source is showing, and leaving it up would offer a
      //: search that silently matches nothing.
      lb.find.classList.toggle("hidden", on);
      lb.findCount.classList.add("hidden");
      lb.editFileBtn.classList.toggle("hidden", on);
      saveFileBtn.classList.toggle("hidden", !on);
      cancelEditBtn.classList.toggle("hidden", !on);
      //: Export hands back what was *saved*; while a draft is open in the box
      //: the two disagree, and a file exported mid-edit would silently be the
      //: version before the changes on screen.
      if (on) lb.exportTextBtn.classList.add("hidden");
      else if (lb.lightboxExtractedText) lb.exportTextBtn.classList.remove("hidden");
      if (on) lb.docEdit.focus();
    }

    lb.editFileBtn = lb.actionBtn("ph:pencil-simple Edit", "Edit this file's text", () => {
      if (!lb.lightboxEditTarget) return;
      lb.docEdit.value = lb.lightboxEditTarget.text;
      setLightboxEditing(true);
    });
    lb.editFileBtn.classList.add("hidden");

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
        lb.lightboxLoadExtractedText?.();
        toast(voiceLine("done", "Saved"));
      } catch (error) {
        //: A 409 is the server declining to overwrite (`docview.editability`),
        //: and its `detail` is written to be read by a person, so it is shown
        //: rather than replaced with a generic failure.
        toast(error.message || voiceLine("failed", "save that file"), true);
      } finally {
        button.disabled = false;
      }
    });
    saveFileBtn.classList.add("hidden");

    const cancelEditBtn = lb.actionBtn("ph:x Cancel", "Discard these changes", () => {
      setLightboxEditing(false);
    });
    cancelEditBtn.classList.add("hidden");

    //: **Exporting the *text*, which is a different thing from Save** (§R7.1
    //: item 5, "export, per-format, from the same place the file is viewed").
    //: Save hands back the file as it is on disk, the .pdf, the .docx. This
    //: hands back what the viewer is showing, which for a scanned PDF or a Word
    //: file is the only readable form of it the app has, and until now could be
    //: reached only by selecting the whole pane and copying.
    //:
    //: The extension follows `kind`, not the source file's: markdown text saved
    //: as `report.pdf.md` is honest about being neither a PDF nor a plain
    //: transcript, and opens in the right thing.
    lb.lightboxExtractedText = null;
    lb.exportTextBtn = lb.actionBtn("ph:export Export text", "Save the extracted text as a file", async (button) => {
      if (!lb.lightboxExtractedText) return;
      button.disabled = true;
      try {
        const { name, kind, text } = lb.lightboxExtractedText;
        const stem = (name || "document").replace(/\.[^./\\]+$/, "") || "document";
        const extension = kind === "markdown" ? "md" : "txt";
        await saveFile(`${stem}.${extension}`, new Blob([text], { type: "text/plain" }));
      } catch (error) {
        toast(error.message || voiceLine("failed", "export that text"), true);
      } finally {
        button.disabled = false;
      }
    });
    lb.exportTextBtn.classList.add("hidden");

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

    lb.previewHtmlBtn = lb.actionBtn("ph:browser Preview", "Render this HTML file (scripts are not run)", () => {
      if (docPreviewOn) {
        clearDocPreview();
        lb.docBody.classList.remove("hidden");
        lb.find.classList.remove("hidden");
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
      lb.find.classList.add("hidden");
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

  //: A picture private to its chat (L-chat-680) is read by nothing and listed nowhere, so its lightbox menu is the
  //: one row that files it (L-chat-1108); Undo makes it private again.
  function lightboxPrivateMenu(item, lb) {
    const put = (on) => apiJson(`/media/${item.id}/library`, { method: on ? "POST" : "DELETE" }).then(() => (item.private = !on));
    const add = () => put(true).then(
      () => offerUndo("Added a picture to the Library", "Added to your Library. Its caption is written in the background.", () => put(false), () => put(true)),
      () => toast("The picture could not be added to the Library.", "info")
    );
    const menu = kebabMenu([{ label: "ph:images Add to the image library", title: "Keep this picture in your Library", run: add }, { label: "ph:image Copy image", title: "Put this picture on the clipboard", run: lb.copyPictureNow }], "More actions for this image");
    const opener = menu.querySelector("button");
    opener.style.minHeight = opener.style.minWidth = "max(2rem, var(--target-min))";
    return menu;
  }

  //: A picture in a note a person can write in: drawing on it is the one thing done to it there (image-layout.js `draw`).
  function lightboxNoteMenu(item, lb) {
    const draw = () => {
      lb.close();
      item.draw();
    };
    return kebabMenu([{ label: "ph:pencil-simple Draw on this picture", title: "In Quick sketch, its marks kept", run: draw }, { label: "ph:image Copy image", title: "Put this picture on the clipboard", run: lb.copyPictureNow }], "More actions for this image");
  }

  function lightboxMoreMenu(lb) {

    // **The AI/manage actions: gated on a media id, and only ever visible
    // when one is present.** Reported directly, and left for later on purpose the
    // first time this bar was built: rename, describe with AI, read text (two
    // ways) and delete all need a real `MediaUpload` row, and of nine
    // `openLightbox` callers only the Library's own gallery has one to pass.
    // Every other caller (a note attachment, a chat image, a graph or
    // dashboard thumbnail, a whiteboard object) opens the lightbox from a bare
    // url, and a menu that 404s on click is worse than no menu, the same "two
    // buttons guaranteed to fail" shape this project already rejected once on
    // the whiteboard's own context menu.
    //
    // Reuses the endpoints and request shapes the gallery kebab already
    // established (library.js) rather than inventing a second idea of what
    // "describe with AI" does.
    let moreMenu = null;
    const buildMoreMenu = (item) => {
      //: **The job outlives the window that started it.**
      //:
      //: Reported: "if i close the lightbox as I am generating ocr, then it
      //: stops and I have to restart it again." The request never actually
      //: stopped: a `POST` keeps going and writes its result to the database
      //: whatever the browser does next, but every trace of it was inside the
      //: lightbox, so closing that window meant the work became invisible and
      //: then, on reopening, appeared not to have happened.
      //:
      //: Three changes make it true as well as visible: a progress toast that
      //: lives outside the lightbox, a re-render that is guarded rather than
      //: assumed (the panel may be gone by now, and writing to it threw), and a
      //: Library refresh so the gallery behind shows the new text either way.
      const run = (label, busyText, endpoint, applyTo) => async () => {
        const name = item.original_name || "this file";
        const progress = toastProgress(`${busyText} ${name}`);
        try {
          //: Registered with the OCR workspace's own in-flight map, so a read
          //: started here is still findable after this window closes, reported:
          //: "I close the lightbox, the ocr workspace is gone… it should be
          //: openable if an active ocr reading is going on."
          const updated = await (window.trackOcrRead || ((_i, _l, p) => p))(
            item,
            `${busyText} ${name}`,
            //: `force: true`, always. Reported: "the image captioning and ocr didnt
            //: work when I didnt like the output, deleted what was there and
            //: tried to do it again." A click on Describe / Read *is* the
            //: request to do it again, the server's "keep what exists" guard is
            //: for the automatic pass on upload, not for a person pressing the
            //: button a second time.
            apiJson(`/media/${item.id}${endpoint}`, { method: "POST", body: JSON.stringify({ force: true }) })
          );
          applyTo(item, updated);
          //: Only if this lightbox is still the one on screen. `renderInfo`
          //: writes into elements this closure captured, and they are detached
          //: once the overlay closes.
          if (lb.overlay.isConnected && !lb.overlay.classList.contains("hidden")) lb.renderInfo(item, true);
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
      const items = [
        {
          label: "ph:sparkle Describe with AI",
          title: "Generate a caption for this image",
          run: run("describe", "Describing…", "/caption", (it, u) => {
            it.caption = u.caption || "";
            it.captionByline = lb.captionBylineFor(u);
          }),
        },
        {
          label: "ph:sparkle Read text with AI",
          title: "Read the text with a vision model", description: "Read the text in this image with a vision model",
          //: The response carries both readings, so the panel is rebuilt from the
          //: whole row rather than from the field this call happened to write:
          //: re-reading with a model used to drop a Tesseract reading that was
          //: still stored, and running Tesseract used to promote it over a vision
          //: reading that is still the current one.
          run: run("read text", "Reading…", "/vision-ocr", (it, u) => {
            Object.assign(it, lightboxReadingsFor(u));
          }),
        },
      ];
      // "the whole application is offline anyway with local models so that
      // title is confusing" (reported directly): renamed to name the actual
      // method (Tesseract) instead of a property ("offline") every reading
      // path in this app already shares. And: "the option should be disabled
      // or hidden if the user doesn't have pytesseract installed", `/models/
      // status`'s `tesseract_available` (routes_models.py) is a plain
      // `shutil.which` check, so this can just not offer a button that would
      // otherwise silently do nothing, matching how the model-pull panel
      // already hides itself on a backend that can't pull.
      //: And now it is *left out* rather than shown greyed, which is the
      //: second half of the same report: "make sure all the fila and document
      //: ocr worfs with ai ocr models, I dont use tesseract." A disabled row
      //: that can never become enabled (this app never installs the binary, by
      //: instruction) is a permanent piece of dead chrome in a menu that opens
      //: on every image: and it sat directly under the row that does the same
      //: job with a model, which is the one the reader wants. INSTALL.md still
      //: documents the offline reader for anyone who wants it.
      if (!modelStatus || modelStatus.tesseract_available !== false) {
        items.push({
          label: "ph:scan Read text (Tesseract OCR)",
          title: "Read the text with Tesseract", description: "Read the text in this image with Tesseract, a fast local tool, no AI model involved",
          run: run("read text", "Reading…", "/ocr", (it, u) => {
            Object.assign(it, lightboxReadingsFor(u));
          }),
        });
      }
      //: The other door into the OCR workspace (library.js). The gallery's own
      //: kebab has it too, and this is the same act from the other surface: the
      //: lightbox is where you are *looking* at the page, which is exactly when
      //: "where did that line come from" gets asked. Gated on a media id like
      //: every other row here, and on the row being an image the extractor can
      //: open: a menu row guaranteed to 415 is worse than a shorter menu.
      //: PDFs included since the workspace learned to rasterise a page
      //: (`_pdf_regions_for`, routes_files.py): reported as *"is the document
      //: ocr even working??"*, and it was not: this gate is what kept every
      //: document out of the one window built to read documents.
      if (/\.(png|jpe?g|gif|webp|bmp|pdf)$/i.test(item.filename || "")) {
        items.push({
          label: "ph:selection-all See text on the page",
          title: "Open the file beside its text", description: "Open this file beside the text read from it, page by page",
          run: async () => {
            //: `close` is this lightbox's own dismiss (defined further down in
            //: `openLightbox`, hoisted and initialised long before any menu row
            //: can run). The workspace is a modal too, and two stacked overlays
            //: leave the page behind unreachable.
            lb.close();
            //: `_src`, not `url`: the lightbox item already carries a resolved
            //: src (`getUrl` runs it through `mediaSrc`, which resolves a staged
            //: picture to its blob), so the workspace takes it as it is.
            window.openOcrWorkspace?.(
              {
                id: item.id,
                _src: item.getUrl ? item.getUrl() : "",
                original_name: item.filename,
                _isImage: !/\.pdf$/i.test(item.filename || ""),
              },
              [],
            );
          },
        });
      }
      const menu = kebabMenu(
        [
          ...items,
          { label: "ph:image Copy image", title: "Put this picture on the clipboard", run: lb.copyPictureNow },
          {
            label: "ph:pencil-simple Rename",
            title: "Rename this image",
            run: async () => {
              const next = window.prompt("New name", item.filename || "");
              if (!next || !next.trim() || next === item.filename) return;
              try {
                const updated = await apiJson(`/media/${item.id}`, {
                  method: "PUT",
                  body: JSON.stringify({ original_name: next.trim() }),
                });
                pushRequestUndo("Renamed an image", `/media/${item.id}`, "PUT", { original_name: item.filename || "" }, { original_name: updated.original_name });
                item.filename = updated.original_name;
                lb.renderInfo(item, true);
              } catch (err) {
                toast(err.message || voiceLine("failed", "rename that image"), true);
              }
            },
          },
          {
            label: "ph:trash Delete",
            title: "Delete this image",
            run: async () => {
              if (!(await confirmDialog(`Delete "${item.filename || "this image"}"?`))) return;
              try {
                const gone = await apiJson(`/media/${item.id}`, { method: "DELETE" });
                pushTokenUndo(`Deleted “${item.filename || "an image"}”`, [{ del: [`/media/${item.id}`, "DELETE"], restore: "/media/restore", token: gone.undo_token }], () => (typeof renderLibraryImagesGallery === "function" ? renderLibraryImagesGallery() : null));
                items.splice(lb.index, 1);
                if (!items.length) {
                  lb.close();
                  return;
                }
                lb.show(lb.index);
              } catch (err) {
                toast(err.message || voiceLine("failed", "delete that image"), true);
              }
            },
          },
        ],
        "More actions for this image"
      );
      //: The row's height, as Save and Find are (the owner, 2026-10-10: "These
      //: elements in the lightbox aren't the same height"; measured at 1440:
      //: this ⋯ 28px beside 32px). Inline: boot CSS is at its cap.
      const opener = menu.querySelector("button");
      opener.style.minHeight = opener.style.minWidth = "max(2rem, var(--target-min))";
      return menu;
    };
    lb.syncMoreMenu = (item) => {
      moreMenu?.remove();
      // `!item.kind` matters here, not just belt-and-braces: a native
      // document preview item (below) also carries `item.id`, but that id
      // names a *document*, not a media upload, feeding it to
      // `/media/{id}/caption` or `/media/{id}` DELETE would act on whatever
      // media row happens to share that number, or 404. This menu is media-
      // actions only; `item.kind` is how a document identifies itself.
      moreMenu = item.id && !item.kind ? (item.private ? lightboxPrivateMenu(item, lb) : buildMoreMenu(item)) : item.draw ? lightboxNoteMenu(item, lb) : null;
      if (moreMenu) lb.topActions.insertBefore(moreMenu, lb.closeBtn);
    };
  }
  LightboxParts.menu = lightboxMoreMenu;
})();
