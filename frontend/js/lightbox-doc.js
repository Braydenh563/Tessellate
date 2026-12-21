// lightbox-view.js, part 6: the document panel with its find box, and showing a file, its details and chrome. Functions of the open lightbox's state object; shares LightboxParts with lightbox-view.js.
(() => {
  const LightboxParts = window.openLightbox.parts;

  function lightboxDocumentPanel(lb) {


    // **The document half of the showcase.** Asked for directly: the lightbox
    // should be "a sort of document preview… for viewing pdfs, word documents,
    // spreadsheets, text files, code files etc but in a presentable way that
    // isn't editable".
    //
    // Read-only is not a shortcut here, `/media/text` returns *extracted*
    // text, so what is on screen has already stopped being a .docx and there
    // is nothing coherent to write back into. `core/docview.py`'s own module
    // docstring makes the same point.
    lb.doc = document.createElement("div");
    lb.doc.className = "lightbox-doc hidden";
    lb.docBody = document.createElement("div");
    lb.docBody.className = "lightbox-doc-body";
    lb.docNote = document.createElement("p");
    lb.docNote.className = "muted lightbox-doc-note hidden";
    // A PDF's actual pages, rasterised server-side, direct instruction, after
    // the AI-extraction path alone left a scanned PDF stuck on "Reading…"
    // forever: "pdfs and documents should be viewable, accessible and
    // manageable without the ai, even if the ai cant read them." Plain
    // <img>s, one per page, in their own scrolling column so a PDF scrolls
    // like a PDF: no script, no PDF renderer, no AI in this path at all.
    lb.pdfPages = document.createElement("div");
    lb.pdfPages.className = "lightbox-pdf-pages hidden";
    lb.bindPan(lb.pdfPages);
    //: Bound here rather than beside `noteDocPage` itself, and for the same
    //: reason `bindPan` exists: `doc` and `pdfPages` are created further down
    //: this function, so touching either from the block that defines the page
    //: stepper is a temporal-dead-zone ReferenceError the instant the lightbox
    //: opens. Bound once each, never rebound per document, a listener added on
    //: every `showDocument` is the unbounded accumulation
    //: `test_frontend_handlers.py` exists to catch.
    //:
    //: Both boxes, because which one scrolls depends on the layout (see
    //: `pageScroller`), and `noteDocPage` is a no-op when there are no pages.
    lb.doc.addEventListener("scroll", lb.noteDocPage, { passive: true });
    lb.pdfPages.addEventListener("scroll", lb.noteDocPage, { passive: true });
    lb.trackScrolledAway(lb.doc);
    //: **Editing a file in place** (REDESIGN.md §R7.1 item 2, and the request:
    //: *"all the files should be managable, viewable and editable in the
    //: library and document/file/text editor"*). A plain textarea over the
    //: file's own text, and only ever for the files where that text *is* the
    //: file: `docview.editability` decides, server-side, and the route
    //: re-checks rather than trusting the flag it sent.
    lb.docEdit = document.createElement("textarea");
    lb.docEdit.className = "lightbox-doc-edit hidden";
    lb.docEdit.spellcheck = false;
    lb.docEdit.setAttribute("aria-label", "Edit this file's text");
    //: **The HTML preview pane** (§R7.1 item 4, from the odysseus comparison:
    //: *"viewing html and other code"*). An .html file is the one type where
    //: the source and the thing it describes are both worth looking at, and
    //: showing only the source is showing half the file.
    //:
    //: `sandbox` with **no** `allow-` tokens, and that is the whole security
    //: story: no scripts, no forms, no same-origin, no top-level navigation.
    //: The page renders as layout and can do nothing else, which is what makes
    //: it safe to point at a file nobody in this notebook wrote. `core/security`
    //: allows `frame-src blob:` for this; the sandbox is what bounds it.
    //: **Made when a preview is asked for, never before** (L-general-476): a
    //: sandboxed frame that sits in the page empty logs "Blocked script
    //: execution in 'about:blank'" for every script the browser or a tool
    //: runs in it, four on each .txt opened. The sandbox stays token-free.
    lb.docFrame = null;
    lb.makeDocFrame = () => {
      const frame = document.createElement("iframe");
      frame.className = "lightbox-doc-frame hidden";
      frame.setAttribute("sandbox", "");
      frame.setAttribute("title", "Preview of this HTML file");
      lb.doc.insertBefore(frame, lb.pdfPages);
      lb.docFrame = frame;
      return frame;
    };
    lb.doc.append(lb.docNote, lb.docBody, lb.docEdit, lb.pdfPages);
    lb.doc.addEventListener("click", (e) => e.stopPropagation());
    lb.stage.appendChild(lb.doc);

    // Find within the document. Deliberately a filter over the rendered text
    // rather than the browser's own Ctrl+F: this panel scrolls inside a
    // dialog, and the native find has no idea the rest of the page is inert.
    lb.find = document.createElement("input");
    lb.find.type = "search";
    lb.find.className = "lightbox-find hidden";
    lb.find.placeholder = "Find in document";
    lb.find.setAttribute("aria-label", "Find in document");
    lb.findCount = document.createElement("span");
    lb.findCount.className = "muted lightbox-find-count hidden";
    lb.clearFind = () => {
      lb.find.value = "";
      lb.findCount.textContent = "";
      lb.docBody.querySelectorAll("mark.lightbox-hit").forEach((m) => {
        m.replaceWith(document.createTextNode(m.textContent));
      });
      lb.docBody.normalize();
    };
    lb.find.addEventListener("input", () => {
      // Unwrap previous hits before re-scanning, or each keystroke would
      // search text already split across <mark> boundaries.
      lb.docBody.querySelectorAll("mark.lightbox-hit").forEach((m) => {
        m.replaceWith(document.createTextNode(m.textContent));
      });
      lb.docBody.normalize();
      const needle = lb.find.value.trim();
      if (!needle) {
        lb.findCount.textContent = "";
        lb.findCount.classList.add("hidden");
        return;
      }
      // Walk text nodes and wrap matches. Text-node surgery rather than an
      // innerHTML replace, which would corrupt the rendered markup and is the
      // classic way this feature introduces an injection bug.
      const lower = needle.toLowerCase();
      const walker = document.createTreeWalker(lb.docBody, NodeFilter.SHOW_TEXT);
      const targets = [];
      let node;
      while ((node = walker.nextNode())) {
        if (node.nodeValue.toLowerCase().includes(lower)) targets.push(node);
      }
      let hits = 0;
      for (const textNode of targets) {
        const parts = textNode.nodeValue.split(new RegExp(`(${escapeForFind(needle)})`, "gi"));
        if (parts.length < 2) continue;
        const frag = document.createDocumentFragment();
        for (const part of parts) {
          if (part.toLowerCase() === lower) {
            const mark = document.createElement("mark");
            mark.className = "lightbox-hit";
            mark.textContent = part;
            frag.appendChild(mark);
            hits += 1;
          } else if (part) {
            frag.appendChild(document.createTextNode(part));
          }
        }
        textNode.replaceWith(frag);
      }
      lb.findCount.textContent = hits ? `${hits} match${hits === 1 ? "" : "es"}` : "No matches";
      lb.findCount.classList.remove("hidden");
      lb.docBody.querySelector("mark.lightbox-hit")?.scrollIntoView({ block: "center" });
    });
    lb.actions.append(lb.find, lb.findCount);
  }
  LightboxParts.docs = lightboxDocumentPanel;

  //: A picture that would not decode says so, and while the vault is shut a sealed one
  //: says that instead of "deleted" (L-general-790, locked-picture.js).
  function lightboxPictureBroken(lb, item) {
    lb.broken.textContent = `Couldn't load "${item.filename || "this image"}", the file may have been deleted.`;
    if (vaultOpen === true) return;
    lazyScript("/js/locked-picture.js").then((loaded) => loaded && lockedPictureLightbox(lb, lb.img.getAttribute("src")));
  }

  function lightboxShow(lb) {
  lb.show = show;
  lb.renderInfo = renderInfo;


    //: What a new file clears from the viewer before it is read; split from `showDocument`.
    function resetDocumentView() {
      lb.img.classList.add("hidden");
      lb.broken.classList.add("hidden");
      lb.doc.classList.remove("hidden");
      lb.docBody.replaceChildren();
      lb.pdfPages.replaceChildren();
      lb.pdfPages.classList.add("hidden");
      lb.docNote.classList.add("hidden");
      lb.readWithAiBtn.classList.add("hidden");
      //: A new file, so any half-finished edit of the previous one goes with
      //: it. Cleared *before* the fetch rather than after: the two buttons are
      //: on screen the whole time it is in flight, and Save on a stale target
      //: would write one file's text over another's.
      lb.lightboxEditTarget = null;
      lb.docEdit.value = "";
      lb.setLightboxEditing(false);
      lb.editFileBtn.classList.add("hidden");
      lb.lightboxPreviewSource = null;
      lb.lightboxExtractedText = null;
      lb.lightboxOcrTarget = null;
      //: A new file, so the previous one's page count, stepper and read-chips go
      //: with it: the PDF branch below re-establishes them when there are pages.
      lb.resetDocPages();
      lb.exportTextBtn.classList.add("hidden");
      lb.clearDocPreview();
      lb.previewHtmlBtn.classList.add("hidden");
      lb.clearFind();
      lb.find.classList.remove("hidden");
    }

    async function showDocument(item, name, attachmentId) {
      resetDocumentView();

      // A native Tessellate document (the Documents list) or a real Attachment
      // row each has its own text/info endpoint; a `/media/` upload has a
      // third. All three converge on the same `AttachedFileTextOut` shape, so
      // everything past this point reads one variable rather than branching
      // three ways again and again.
      const textUrl = attachmentId
        ? `/files/${attachmentId}/text`
        : `/media/text/${encodeURIComponent(name)}`;
      const isPdf = /\.pdf$/i.test(item.filename || name || "");

      async function loadExtractedText() {
        // **The pages stay.** Reported directly: "when I select to read the
        // text from the document in a pdf, the pdf view disappears entirely. I
        // want the pdf view to be on one side, and the live extracted document
        // text and visuals on the right." Reading a scan *against* its pages is
        // the entire point: the text is a machine's reading of an image, and
        // hiding the image removes the only way to check it. So for a file
        // that has rendered pages, this becomes a split: pages left, text
        // right, both scrolling on their own. Anything without pages (a .docx,
        // a .txt) still gets the full width, because there is nothing to put
        // beside it.
        const hasPages = lb.pdfPages.childElementCount > 0;
        lb.doc.classList.toggle("lightbox-doc-split", hasPages);
        lb.pdfPages.classList.toggle("hidden", !hasPages);
        lb.docBody.classList.remove("hidden");
        lb.find.classList.remove("hidden");
        lb.showZoomControls(hasPages);
        if (!hasPages) lb.setZoom(1);
        setLabel(lb.docBody, "ph:spin Reading…");
        let payload = null;
        // See the doc-viewer comment block above `doc`'s own creation: a
        // native document already has its text, set by the Documents list's
        // "Preview" action: nothing to fetch.
        if (item.kind && item.text != null) {
          payload = { kind: item.kind, text: item.text, source: item.source || "file" };
        } else {
          try {
            payload = await apiJson(textUrl);
          } catch {
            payload = null;
          }
        }
        if (!payload) {
          lb.docBody.textContent = "";
          lb.docNote.textContent =
            "This file can't be previewed here. Use Save to open it in another app.";
          lb.docNote.classList.remove("hidden");
          lb.find.classList.add("hidden");
          return;
        }
        lb.docBody.replaceChildren();
        const body = payload.text || "";
        //: **Decided before the empty-body return below, not after it.** A
        //: .docx on an install without markitdown extracts to nothing, so that
        //: return fires: and the read-only reason, which is exactly what such
        //: a file needs to say, used to be computed past it and never shown.
        //: Measured: the note read only "Importing documents needs the optional
        //: markitdown package", with no word about editing at all.
        //:
        //: **Preview is offered only for HTML**, and keyed off the *filename*
        //: rather than the extracted kind: docview reports `.html` as "code",
        //: which is right for how the source renders and says nothing about
        //: whether the file is a page. A .py is code too and has nothing to
        //: preview.
        if (body.trim()) {
          lb.lightboxExtractedText = {
            name: item.filename || name || "document",
            kind: payload.kind,
            text: body,
          };
          lb.exportTextBtn.classList.remove("hidden");
        }
        if (attachmentId && /\.html?$/i.test(item.filename || name || "") && body.trim()) {
          lb.lightboxPreviewSource = `/files/${attachmentId}/html-preview`;
          lb.previewHtmlBtn.classList.remove("hidden");
        }
        const editNotes = [];
        if (item.kind && item.text != null) {
          lb.editFileBtn.classList.add("hidden");
        } else if (payload.editable) {
          lb.lightboxEditTarget = { url: textUrl, text: body, hash: payload.content_hash || null };
          lb.editFileBtn.classList.remove("hidden");
        } else {
          lb.editFileBtn.classList.add("hidden");
          if (payload.edit_message) editNotes.push(`Read-only: ${payload.edit_message}`);
        }
        if (!body.trim()) {
          lb.docNote.textContent = [
            payload.message || "There's no readable text in this file.",
            ...editNotes,
          ].join(" · ");
          //: **The way to fix it, beside the reason** (the owner, 2026-10-10: "it
          //: failed to let me view the pdf doc I had as the package wasn't
          //: installed, it should have given me a link to nav to install or an
          //: install button directly"): one Install, opening Settings at that
          //: package's row, as the OCR engine line does (DESIGN.md).
          if (payload.extra) {
            const install = smallButton("ph:download-simple Install", "Open Settings, Packages at this package", () => {
              lb.close();
              revealFeature("extra-row", payload.extra);
            }, false);
            lb.docNote.append(" ", install);
          }
          lb.docNote.classList.remove("hidden");
          return;
        }
        if (payload.kind === "markdown") {
          // The same renderer documents and chat use, so a previewed .md
          // looks like the same app rather than a second idea of markdown.
          renderMarkdown(lb.docBody, body);
        } else {
          // Code and plain text keep their own whitespace, which is most of
          // what makes them readable.
          const pre = document.createElement("pre");
          pre.className = "lightbox-doc-pre";
          const code = document.createElement("code");
          if (payload.kind === "code") {
            //: §R7.1 item 3. `highlightCodeInto` (editor.js) picks the language
            //: off the filename and builds spans with `textContent`, so a file
            //: cannot inject markup by being written to look like markup.
            LightboxParts.highlightCodeInto(code, body, item.filename || name || "");
          } else {
            code.textContent = body;
          }
          pre.appendChild(code);
          lb.docBody.appendChild(pre);
        }
        // `source` is shown, not just logged: text a vision model
        // transcribed off a scanned page is a *reading* of the file, and
        // presenting it identically to text read out of a .txt would state a
        // guess as fact.
        const notes = [];
        if (payload.source === "vision-ocr") notes.push("Text read off the page by a vision model");
        else if (payload.source === "converted") notes.push("Converted for preview");
        if (payload.truncated) notes.push("Long file: showing the beginning only");
        if (payload.message) notes.push(payload.message);
        //: **The reason a file cannot be edited, shown where it is read.** §R7.1
        //: item 2 asked for the honest reason in the UI rather than a control
        //: that quietly does nothing. Computed above, beside the button it
        //: belongs to; pushed here so it reads as one line with the rest.
        notes.push(...editNotes);
        lb.docNote.textContent = notes.join(" · ");
        lb.docNote.classList.toggle("hidden", !notes.length);
      }
      lb.lightboxLoadExtractedText = loadExtractedText;

      // A native document is markdown from the database, there is no PDF
      // underneath it to rasterise, so it always takes the text path above.
      if (isPdf && !item.kind) {
        const infoUrl = attachmentId ? `/files/${attachmentId}/pdf-info` : `/media/pdf-info/${encodeURIComponent(name)}`;
        const pageUrl = (i) =>
          attachmentId ? `/files/${attachmentId}/pdf-page/${i}` : `/media/pdf-page/${encodeURIComponent(name)}/${i}`;
        let info = null;
        try {
          info = await apiJson(infoUrl);
        } catch {
          info = null;
        }
        //: A locked PDF asks for its password once a visit (L-world-class-133);
        //: once it opens, the server keeps it in memory and never asks again.
        if (info?.locked) info = await askPdfPassword(infoUrl.replace("/pdf-info", "/pdf-unlock"));
        if (info && info.available && info.pages > 0) {
          lb.docBody.classList.add("hidden");
          lb.find.classList.add("hidden"); // nothing here is text to search yet
          //: The identity the OCR workspace needs, built here because this is
          //: the one place that knows whether the open file is an attachment or
          //: a media upload. `original_name` rather than the stored name: the
          //: workspace's own `ocrIsPdf` tests the extension of exactly that.
          //: `url` matters as much as `id` for an upload: the workspace renders a
          //: page through `/media/pdf-page/{stored name}/{n}`, not by id, so a
          //: target without it asked for `/media/pdf-page//0` and got a 404, the
          //: workspace opened on an empty stage. Measured against the running app
          //: while wiring the "open at this page" route in; the attachment side
          //: has an id-addressed page endpoint and never hit it.
          lb.lightboxOcrTarget = attachmentId
            ? { id: attachmentId, _isAttachment: true, original_name: item.filename || name }
            : item.id
            ? {
                id: item.id,
                _isAttachment: false,
                original_name: item.filename || name,
                url: `/media/${name}`,
              }
            : null;
          lb.readWithAiBtn.classList.remove("hidden");
          lb.pdfPages.classList.remove("hidden");
          // Zoom, same as the image view, reported live once pages actually
          // rendered: "or zoom. a lot of controls are missing." `setZoom(1)`
          // resets any leftover magnification from a previously viewed item;
          // `zoomTarget()`/`applyZoom` (above) already know to scale
          // `pdfPages` rather than `img` while this view is the one showing.
          lb.showZoomControls(true);
          lb.setZoom(1);
          for (let i = 0; i < info.pages; i++) {
            const pageImg = document.createElement("img");
            pageImg.className = "lightbox-pdf-page";
            pageImg.loading = "lazy";
            pageImg.alt = `Page ${i + 1} of ${info.pages}`;
            pageImg.src = mediaSrc(pageUrl(i));
            lb.pdfPages.appendChild(pageImg);
          }
          //: **The document block** (Phase 7.1). The page count is known right
          //: here and nowhere else, so this is where the stepper, the chips and
          //: the facts line are told about it. The chips render immediately as
          //: "not read yet" and the stored readings fill them in when they
          //: arrive: a panel that waits for a request before showing the page
          //: count would leave the viewer blank for the one fact it already has.
          lb.docPageCount = info.pages;
          lb.docPage = 0;
          lb.showPageControls(info.pages > 1);
          lb.renderDocPages();
          //: `renderInfo`, not the inline copy in `show()`'s image path: a
          //: document reaches the early return below, so nothing else would ever
          //: draw the facts line for it. Reported as part of the same item, 
          //: "no sections or info are below it really compared to the images."
          renderInfo(item, true);
          lb.loadDocPageReads(attachmentId, name, item).catch(() => {});
          return;
        }
        if (info && info.available === false) extraNoticeMount(lb.doc, "pdfpages");
        // pdfpages isn't installed, or this particular file can't be opened: 
        // `info.message` already says which. Fall through to the AI-text path
        // below, which gives the same honest message (docview.py's own
        // "couldn't be opened" vs. "probably a scan" split) rather than a
        // second, differently-worded dead end.
      }
      await loadExtractedText();
    }

    async function show(i) {
      lb.index = (i + lb.items.length) % lb.items.length;
      const item = lb.items[lb.index];
      // **`Promise.resolve()`, not a bare `.catch()` on the call.** Found live,
      // not by reading: this crashed the entire lightbox, not just the new
      // document detection: for the Library's own gallery, whose `getUrl` is
      // `() => mediaSrc(i.url)`, a plain synchronous string return, not a
      // Promise. `.catch` does not exist on a string, so this threw
      // synchronously and no code past it in `show()` ever ran, including the
      // metadata panel that predates this change entirely. `await` on a
      // non-Promise already resolves fine (`show()`'s other two `getUrl()`
      // call sites never hit this); wrapping in `Promise.resolve()` first is
      // what makes `.catch()` safe to chain regardless of which shape a
      // caller returns.
      const rawUrl = await Promise.resolve(item.getUrl()).catch(() => "");
      const name = (/\/media\/([^/?#]+)/.exec(rawUrl || "") || [])[1] || "";
      // A note's own attached file (the `Attachment` model, `/files/{id}`), 
      // distinct from a `/media/{name}` upload, and until now the only file
      // shape the lightbox's document viewer could not read at all: it went
      // straight to a download instead. Same token-gated url shape `mediaSrc`
      // already handles; `showDocument` below is what learned to use it.
      const looksLikeImage =
        lb.IMAGE_SUFFIXES.test(item.filename || "") || lb.IMAGE_SUFFIXES.test(name);
      // A note's own attached file (the `Attachment` model, `/files/{id}`), 
      // distinct from a `/media/{name}` upload, and until now the only file
      // shape the lightbox's document viewer could not read at all: it went
      // straight to a download instead. Same token-gated url shape `mediaSrc`
      // already handles; `showDocument` below is what learned to use it.
      //
      // Gated on `!looksLikeImage`, matching the `name` case just below it, 
      // the comment here used to claim this was "only ever set for a
      // non-image /files/{id}", true only because nothing had ever opened an
      // *image* attachment through this lightbox yet. The Library gallery's
      // own Attachment rows (`renderLibraryImagesGallery`, library.js) changed
      // that: a photo attached to a note now reaches this same code path, and
      // without this guard it fell into the document viewer below, no PDF
      // pages, no image to show, `isPdf` false, straight to `loadExtractedText`
      // asking `/files/{id}/text` for a picture, "no readable text in this
      // file" for what should have been a plain zoomable image.
      const attachmentId = name || looksLikeImage
        ? ""
        : (/\/files\/(\d+)(?:[/?#]|$)/.exec(rawUrl || "") || [])[1] || "";
      // A native document (item.kind already set: see showDocument) has no
      // `/media/...` url to sniff at all; a caller that already declares
      // itself a document skips the filename guess entirely.
      if (item.kind || attachmentId || (name && !looksLikeImage)) {
        lb.overlay.setAttribute("aria-label", item.filename || "Document preview");
        syncChrome(item);
        lb.actions.classList.remove("hidden");
        lb.rotation = 0;
        lb.setZoom(1);
        lb.showZoomControls(false);
        lb.openDocBtn.classList.toggle("hidden", !item.documentId);
        lb.syncMoreMenu(item);
        await showDocument(item, name, attachmentId);
        syncDock();
        hydrate(lb.index, item, true);
        return;
      }
      lb.doc.classList.add("hidden");
      //: The page column too: left showing inside the hidden document, it was
      //: still `zoomTarget()`, so a picture paged to from a PDF zoomed the PDF.
      lb.pdfPages.classList.add("hidden");
      lb.rotation = 0;
      syncChrome(item);
      //: A picture is never a document, so paging from a previewed document to
      //: an image must take this away with the rest of the text controls.
      lb.openDocBtn.classList.add("hidden");
      //: A picture has no text to edit, and leaving Edit/Save on the bar after
      //: paging from a .md to a .png would offer to write the note's markdown
      //: over an image. Cleared with the target, not just hidden.
      lb.lightboxEditTarget = null;
      lb.setLightboxEditing(false);
      lb.editFileBtn.classList.add("hidden");
      lb.lightboxPreviewSource = null;
      lb.lightboxExtractedText = null;
      lb.lightboxOcrTarget = null;
      //: A picture has no pages. Paging from a PDF to an image must take the
      //: stepper and the page chips with it, or the panel keeps offering "page 4
      //: of 9" for a photograph.
      lb.resetDocPages();
      lb.exportTextBtn.classList.add("hidden");
      lb.clearDocPreview();
      lb.previewHtmlBtn.classList.add("hidden");
      lb.find.classList.add("hidden");
      lb.findCount.classList.add("hidden");
      lb.showZoomControls(true);
      lb.img.alt = item.filename || "";
      lb.img.src = rawUrl;
      // A failed decode used to be swallowed here, leaving a blank box with no
      // explanation: reported live as "the second page doesn't load" (an
      // image whose underlying file was gone, paged to from a gallery that
      // itself hides broken tiles, so the lightbox was the only place the
      // failure was ever visible, and it said nothing). Now it says so.
      const ok = await lb.img.decode().then(
        () => true,
        () => false
      );
      lb.img.classList.toggle("hidden", !ok);
      lb.broken.classList.toggle("hidden", ok);
      if (!ok) lightboxPictureBroken(lb, item);
      lb.overlay.setAttribute("aria-label", item.filename || "Image preview");
      lb.syncTitle(item);
      const caption = (item.caption || "").trim();
      const text = (item.text || "").trim();
      lb.infoCaption.textContent = caption;
      lb.infoCaption.classList.toggle("hidden", !caption);
      lb.infoCaptionByline.textContent = caption ? item.captionByline || "" : "";
      lb.infoCaptionByline.classList.toggle("hidden", !caption || !item.captionByline);
      lb.infoText.textContent = text;
      lb.infoText.classList.toggle("hidden", !text);
      lb.infoByline.textContent = item.byline || "";
      lb.infoByline.classList.toggle("hidden", !item.byline);
      lb.renderAltReading(item.altText, item.altByline);
      lb.syncReadingDeletes(item, { text, alt: (item.altText || "").trim() });
      lb.info.classList.toggle("hidden", !caption && !text && !item.filename);
      // The picture's own facts, which the app knew and never showed. Asked
      // for: "maybe it can have the image information and other info about it
      // below the image with the caption and ocr text??" Dimensions come from
      // the decoded image rather than from the server, it is the one fact the
      // browser already has and the API does not carry.
      const facts = [];
      if (ok && lb.img.naturalWidth) facts.push(`${lb.img.naturalWidth} × ${lb.img.naturalHeight}`);
      if (item.addedAt) {
        const when = new Date(item.addedAt);
        if (!Number.isNaN(when.valueOf())) facts.push(`Added ${when.toLocaleDateString()}`);
      }
      facts.push(...window.openLightbox.photoFacts(item), ...(item.filename ? [item.filename] : []));
      lb.infoFacts.textContent = facts.join("  ·  ");
      lb.infoFacts.classList.toggle("hidden", !facts.length);
      // Paging to another picture starts it at fit, the same way opening one
      // does: carrying a 400% zoom onto the next image lands you somewhere
      // arbitrary in a picture you have not seen yet.
      lb.setZoom(1);
      lb.copyBtn.classList.toggle("hidden", !text);
      // Nothing to act on when the file itself failed to load.
      lb.actions.classList.toggle("hidden", !ok);
      lb.syncMoreMenu(item);
      lb.syncInfoWanted();
      syncDock();

      // **Fill in whatever the caller did not know.** Reported directly: the
      // caption, OCR text and facts appeared in the Image Gallery and nowhere
      // else. The lightbox was never the problem, this metadata arrived as
      // *arguments*, and of nine callers only the gallery holds a full media
      // row to pass. Everywhere else (a note attachment, a chat image, a graph
      // or dashboard thumbnail, a whiteboard object) has a url and a name, so
      // the panel below the picture stayed empty on the same picture that
      // showed a full description one tab over.
      //
      // Asking the server closes that gap in one place instead of nine, and
      // covers callers added later without them having to know to pass
      // anything. Only ever *fills*: a caller that did pass a caption keeps
      // the one it passed, so the gallery's own (possibly just-edited,
      // not-yet-saved) values still win.
      hydrate(lb.index, item, ok);
    }

    // Looked up once per filename per lightbox, then remembered: paging back
    // and forth across a gallery would otherwise refetch the same rows.
    const metaCache = new Map();
    async function hydrate(forIndex, item, ok) {
      if (item.caption && item.text && item.addedAt) return;
      let url;
      try {
        url = await item.getUrl();
      } catch {
        return;
      }
      // `/media/<stored name>`, possibly with a query string (an address
      // saved before 2026-09-24 can still carry one), which is not part of the
      // name.
      const match = /\/media\/([^/?#]+)/.exec(url || "");
      if (!match) return;
      const name = match[1];
      if (!metaCache.has(name)) {
        metaCache.set(
          name,
          apiJson(`/media/meta/${encodeURIComponent(name)}`).catch(() => null)
        );
      }
      const row = await metaCache.get(name);
      // Not an error worth surfacing: plenty of images in this app are not
      // `MediaUpload` rows at all (a sketch rendered straight to a data url,
      // a file whose row was deleted out from under a note that still links
      // it). No metadata simply means no panel, exactly as before.
      if (!row) return;
      // The picture may have been paged away from while this was in flight.
      if (forIndex !== lb.index) return;

      //: The two stored readings come from `GET /files/readings` (F10), so the
      //: panel and the search index agree; the row is the fallback if it fails.
      const stored = row.id ? await apiJson(`/files/readings?source=upload&id=${row.id}`).catch(() => null) : null;
      if (forIndex !== lb.index) return;
      const of = (kind) => (Array.isArray(stored) ? stored : []).find((r) => r.kind === kind && !r.page);
      const readings = lightboxReadingsFor(stored ? { vision_ocr_text: of("vision")?.text, vision_ocr_model: of("vision")?.model, ocr_text: of("ocr")?.text } : row);
      if (!item.caption && row.caption) item.caption = row.caption;
      if (row.id && !item.metaId) item.metaId = row.id;
      if (!item.text) {
        item.text = readings.text;
        item.textSource = readings.textSource;
      }
      if (!item.addedAt && row.created_at) item.addedAt = row.created_at; window.openLightbox.photoFacts.take(item, row);
      if (!item.byline) item.byline = readings.byline;
      //: The alternate is filled whenever the row has one, rather than only when
      //: the item arrived without it: a caller that passed a reading but knew
      //: nothing of the second one (every caller with a bare url) would otherwise
      //: keep the panel one reading short for the whole visit.
      if (!item.altText) {
        item.altText = readings.altText;
        item.altByline = readings.altByline;
        item.altSource = readings.altSource;
      }
      if (!item.captionByline) item.captionByline = lb.captionBylineFor(row);
      // The gallery passes `original_name`; a bare url caller passes the
      // stored name or nothing, and the human-readable one is better.
      if (row.original_name && (!item.filename || item.filename === name)) {
        item.filename = row.original_name;
      }
      renderInfo(item, ok);
    }

    // The half of `show()` that draws the panel, split out so `hydrate` can
    // redraw it once the answer arrives without re-running the image load.
    //: Which item the info panel was last drawn for, so a page change can redraw
    //: it without `show()` having to hand the item down through the stepper.
    lb.lightboxInfoItem = null;

    function renderInfo(item, ok) {
      lb.lightboxInfoItem = item;
      //: **For a document, the panel is about the page on screen** (Phase 7.3).
      //: The file-level values are one caption for a whole PDF, which describes
      //: none of its pages, and the *joined* reading of every page, which is
      //: not what you are looking at when page 4 is up. `docPageRows` has both,
      //: per page, from the `PageRead` store; a page with neither falls back to
      //: the file's own values so nothing that used to show now disappears.
      const row = lb.docPageCount ? lb.docPageRows.get(lb.docPage) : null;
      const perPage = Boolean(row && (row.text || row.caption));
      const caption = perPage ? row.caption : (item.caption || "").trim();
      const text = perPage ? row.text : (item.text || "").trim();
      const captionByline = perPage
        ? row.caption_model
          ? `Figures on page ${lb.docPage + 1}, described by ${shortModelName(row.caption_model)}`
          : ""
        : item.captionByline || "";
      const byline = perPage
        ? row.model
          ? `Page ${lb.docPage + 1}, read by ${shortModelName(row.model)}`
          : row.text
            ? `Page ${lb.docPage + 1}`
            : ""
        : item.byline || "";
      //: What Copy hands over has to be what is on screen: copying every page's
      //: reading while the panel shows one page's is the app disagreeing with
      //: itself about what "this text" means.
      lb.lightboxShownText = text;
      lb.infoCaption.textContent = caption;
      lb.infoCaption.classList.toggle("hidden", !caption);
      lb.infoCaptionByline.textContent = caption ? captionByline : "";
      lb.infoCaptionByline.classList.toggle("hidden", !caption || !captionByline);
      lb.infoText.textContent = text;
      lb.infoText.classList.toggle("hidden", !text);
      lb.infoByline.textContent = byline;
      lb.infoByline.classList.toggle("hidden", !byline);
      //: Not on a page of a document: `docPageRows` holds one reading per page
      //: (`PageRead`), so there is no second reader to footnote there, and the
      //: file-level alternate would be a claim about the whole PDF sitting under
      //: page 4's own text.
      lb.renderAltReading(perPage ? "" : item.altText, item.altByline);
      lb.syncReadingDeletes(item, { text, alt: perPage ? "" : (item.altText || "").trim(), perPage });
      lb.info.classList.toggle("hidden", !caption && !text && !item.filename);
      lb.syncTitle(item);
      lb.syncInfoWanted();
      const facts = [];
      //: A document's dimensions are its *pages*, and the picture's pixel size
      //: is meaningless for one, `docPageCount` is 0 for anything that is not a
      //: rendered PDF, so an image is unaffected.
      if (lb.docPageCount) {
        facts.push(nounCount(lb.docPageCount, "page"));
        facts.push(
          lb.docPagesRead.size
            ? `${lb.docPagesRead.size} read`
            : "none read yet"
        );
      } else if (ok && lb.img.naturalWidth) {
        facts.push(`${lb.img.naturalWidth} × ${lb.img.naturalHeight}`);
      }
      if (item.addedAt) {
        const when = new Date(item.addedAt);
        if (!Number.isNaN(when.valueOf())) facts.push(`Added ${when.toLocaleDateString()}`);
      }
      facts.push(...window.openLightbox.photoFacts(item), ...(item.filename ? [item.filename] : []));
      lb.infoFacts.textContent = facts.join("  ·  ");
      lb.infoFacts.classList.toggle("hidden", !facts.length);
      lb.copyBtn.classList.toggle("hidden", !text);
      lb.copyBtn.title = perPage
        ? `Copy the text read from page ${lb.docPage + 1}`
        : "Copy the text read from this image";
      //: No reader at all (no Tesseract, no RapidOCR, no vision model): the one
      //: optional-package notice, since "Read text" is left out of the menu then.
      if (ok && !lb.docPageCount && modelStatus && modelStatus.tesseract_available === false && !modelStatus.vision_model_resolved) {
        extraNoticeMount(lb.info, "rapidocr");
      }
    }

    //: Per file: the title and count, the filmstrip's current tile, what the
    //: top bar can offer for this kind of file.
    function syncChrome(item) {
      lb.syncTitle(item);
      lb.syncFilmstrip();
      lb.openTabBtn.classList.toggle("hidden", Boolean(item.kind));
      lb.copyPictureBtn.classList.toggle("hidden", Boolean(item.kind));
      for (const b of [lb.dockPrevBtn, lb.dockNextBtn]) b.classList.toggle("hidden", lb.items.length < 2);
    }
    //: The dock goes when nothing in it applies (a text file has no zoom and
    //: no pages, and the phone's arrows are only for more than one file).
    function syncDock() {
      const phone = window.matchMedia("(max-width: 599.98px)").matches;
      const live = [...lb.dock.querySelectorAll("button")].some(
        (b) => !b.classList.contains("hidden") && (phone || !b.classList.contains("lightbox-dock-nav"))
      );
      lb.dock.classList.toggle("hidden", !live);
    }
  }
  LightboxParts.show = lightboxShow;

  //: The camera's own date and position (EXIF, read on upload; L-general-727).
  //: The date is wall time with no zone, so it is shown as written, not converted.
  openLightbox.photoFacts = (item) => {
    const out = [];
    const day = /^(\d{4})-(\d{2})-(\d{2})/.exec(item.takenAt || "");
    if (day) out.push(`Taken ${new Date(+day[1], +day[2] - 1, +day[3]).toLocaleDateString()}`);
    if (Number.isFinite(item.lat) && Number.isFinite(item.lon)) out.push(`${item.lat.toFixed(4)}, ${item.lon.toFixed(4)}`);
    return out;
  };
  openLightbox.photoFacts.take = (item, row) => {
    if (!item.takenAt && row.date_taken) Object.assign(item, { takenAt: row.date_taken, lat: row.gps_lat, lon: row.gps_lon });
  };
})();
