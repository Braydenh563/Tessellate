// lightbox-view.js, part 6: the document panel with its find box, and showing a file, its details and chrome. Functions of the open lightbox's state object; shares LightboxParts with lightbox-view.js.
(() => {
  const LightboxParts = window.openLightbox.parts;

  //: Two fingers zoom the pages about their midpoint, as they do a picture and the OCR page: left to the browser,
  //: a pinch enlarged the whole app and left the pages at 100%. One finger still scrolls them.
  function lightboxPdfPinch(lb) {
    const pinch = { from: 0, zoom: 1 };
    const spread = ([a, b]) => Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY);
    lb.pdfPages.addEventListener("touchstart", ({ touches }) => {
      pinch.from = touches.length === 2 ? spread(touches) : 0;
      pinch.zoom = lb.zoom;
    }, { passive: true });
    lb.pdfPages.addEventListener("touchmove", (event) => {
      const [a, b] = event.touches;
      if (!pinch.from || !b) return;
      event.preventDefault();
      lb.setZoom(pinch.zoom * (spread(event.touches) / pinch.from), [(a.clientX + b.clientX) / 2, (a.clientY + b.clientY) / 2]);
    }, { passive: false });
  }

  function lightboxDocumentPanel(lb) {

    // **The document half of the viewer**: a file's text or pages, on a sheet, read and not edited (`/media/text` returns
    // *extracted* text, so there is nothing coherent to write back; `core/docview.py`).
    lb.doc = document.createElement("div");
    lb.doc.className = "lightbox-doc hidden";
    lb.docBody = document.createElement("div");
    lb.docBody.className = "lightbox-doc-body";
    lb.docNote = document.createElement("p");
    lb.docNote.className = "muted lightbox-doc-note hidden";
    lb.docNoteActions = document.createElement("div");
    lb.docNoteActions.className = "empty-actions lightbox-doc-note-actions hidden";
    // A PDF's actual pages, rasterised server-side, direct instruction, after
    // the AI-extraction path alone left a scanned PDF stuck on "Reading…"
    // forever: "pdfs and documents should be viewable, accessible and
    // manageable without the ai, even if the ai cant read them." Plain
    // <img>s, one per page, in their own scrolling column so a PDF scrolls
    // like a PDF: no script, no PDF renderer, no AI in this path at all.
    lb.pdfPages = document.createElement("div");
    lb.pdfPages.className = "lightbox-pdf-pages hidden";
    lb.bindPan(lb.pdfPages);
    lightboxPdfPinch(lb);
    //: Both boxes, because which one scrolls depends on the layout (see `pageScroller`); a no-op when there are no pages.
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
    lb.docNote.after(lb.docNoteActions);
    lb.doc.addEventListener("click", (e) => e.stopPropagation());
    lb.stage.appendChild(lb.doc);

    // Find within the document. Deliberately a filter over the rendered text
    // rather than the browser's own Ctrl+F: this panel scrolls inside a
    // dialog, and the native find has no idea the rest of the page is inert.
    lb.find = document.createElement("input");
    lb.find.type = "search";
    lb.find.className = "search-field-input";
    lb.find.placeholder = "Find in document";
    lb.find.setAttribute("aria-label", "Find in document");
    //: The app's one search well (DESIGN.md): the lens, and the field inside it. The well is what is shown and hidden.
    lb.findWell = document.createElement("div");
    lb.findWell.className = "search-field lightbox-find hidden";
    const lens = document.createElement("i");
    lens.className = "ph ph-magnifying-glass search-field-icon";
    lens.setAttribute("aria-hidden", "true");
    lb.findWell.append(lens, lb.find);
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
    lb.actions.prepend(lb.findWell, lb.findCount);
  }
  LightboxParts.docs = lightboxDocumentPanel;

  //: A picture that would not decode says so, and while the vault is shut a sealed one
  //: says that instead of "deleted" (L-general-790, locked-picture.js).
  function lightboxPictureBroken(lb, item) {
    lb.broken.textContent = `Couldn't load “${lb.nameOf(item)}”. The file may have been deleted.`;
    if (vaultOpen === true) return;
    lazyScript("/js/locked-picture.js").then((loaded) => loaded && lockedPictureLightbox(lb, lb.img.getAttribute("src")));
  }

  //: **A recording plays here too**: the browser's own player (keys, speed and captions come with it), as a note's card
  //: has. Made for the file and dropped with it, so nothing plays on behind the next one.
  function lightboxPlayer(lb, item, url) {
    const video = /\.(mp4|webm|mov|m4v)$/i.test(item.filename || url.split("?")[0]);
    lb.player = document.createElement(video ? "video" : "audio");
    lb.player.className = "lightbox-player";
    lb.player.controls = true;
    lb.player.preload = "metadata";
    lb.player.setAttribute("aria-label", lb.nameOf(item));
    lb.player.addEventListener("click", (e) => e.stopPropagation());
    lb.player.addEventListener("error", () => {
      if (!lb.player) return;
      lb.dropPlayer();
      lb.broken.textContent = "This recording can't be played here. Download it to open it in another app.";
      lb.broken.classList.remove("hidden");
    });
    lb.player.src = url;
    lb.stage.append(lb.player);
  }
  const PLAYED = /\.(mp4|webm|mov|m4v|mp3|m4a|wav|ogg|oga|opus|flac)$/i;

  function lightboxShow(lb) {
    lb.show = show;
    lb.dropPlayer = () => {
      const old = lb.player;
      lb.player = null;
      old?.pause();
      old?.remove();
    };

    //: What every kind of file clears from the one before it, so nothing on screen acts on a file that has gone.
    //: The last picture stays up until the next one is decoded, so paging never flashes an empty stage.
    function resetFile(toPicture) {
      lb.dropPlayer();
      if (!toPicture) lb.img.classList.add("hidden");
      lb.broken.classList.add("hidden");
      lb.doc.classList.add("hidden");
      //: The page column too: left showing inside the hidden document, it was still `zoomTarget()`, so a picture paged
      //: to from a PDF zoomed the PDF.
      lb.pdfPages.classList.add("hidden");
      lb.rotation = 0;
      lb.lightboxEditTarget = null;
      lb.lightboxPreviewSource = null;
      lb.lightboxExtractedText = null;
      lb.lightboxOcrTarget = null;
      lb.docEdit.value = "";
      lb.setLightboxEditing(false);
      lb.clearFind();
      lb.clearDocPreview();
      //: A photograph never inherits the last file's page count and chips.
      lb.resetDocPages();
      for (const b of [lb.editFileBtn, lb.previewHtmlBtn, lb.openDocBtn]) b.classList.add("hidden");
      lb.showZoomControls(false);
    }
    //: An empty sheet, ready for a document's text or pages.
    function resetDocumentView() {
      lb.doc.classList.remove("hidden", "lightbox-doc-split");
      lb.docBody.replaceChildren();
      lb.docBody.classList.remove("hidden");
      lb.pdfPages.replaceChildren();
      lb.docNote.classList.add("hidden");
      lb.docNoteActions.classList.add("hidden");
      lb.doc.querySelector(".extra-notice")?.remove();
      lb.setZoom(1);
    }

    //: A native document already has its text, set by the Documents list's "Preview": nothing to fetch.
    function documentText(item, textUrl) {
      if (item.kind && item.text != null) return { kind: item.kind, text: item.text, source: item.source || "file" };
      return apiJson(textUrl).catch(() => null);
    }

    //: **Nothing to read here, said once**: one sentence, the one package that would open it as the filled button (the
    //: owner, 2026-10-10: "it should have given me a link to nav to install"; Settings at its row, as the OCR engine
    //: line does), and the way out that always works beside it.
    function emptyStage(sentence, extra) {
      lb.docNote.textContent = sentence;
      const install = () => (lb.close(), revealFeature("extra-row", extra));
      lb.docNoteActions.replaceChildren(
        ...(extra ? [smallButton("ph:download-simple Install", "Open Settings, Packages at this package", install, false)] : []),
        smallButton("ph:download-simple Download", "Download this file", lb.saveFile)
      );
      lb.docNote.classList.remove("hidden");
      lb.docNoteActions.classList.remove("hidden");
    }

    async function showDocument(item, name, attachmentId) {
      resetDocumentView();
      const { showing } = lb;
      let noPages = false; // a PDF whose pages can't be drawn: the package is missing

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
        lb.showZoomControls(hasPages);
        if (!hasPages) lb.setZoom(1);
        setLabel(lb.docBody, "ph:spin Reading…");
        const payload = await documentText(item, textUrl);
        if (showing !== lb.showing) return;
        if (!payload) {
          lb.docBody.textContent = "";
          emptyStage("This file can't be previewed here. Download it to open it in another app.");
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
          lb.findWell.classList.remove("hidden");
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
          if (noPages) emptyStage("Opening this PDF here needs the “Read scanned PDFs” package.", "pdfpages");
          else emptyStage(payload.message || "There's no readable text in this file.", payload.extra);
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
        notes.push(...editNotes, ...[item.note].filter(Boolean));
        lb.docNote.textContent = notes.join(" · ");
        lb.docNote.classList.toggle("hidden", !notes.length);
      }
      lb.lightboxLoadExtractedText = async () => {
        await loadExtractedText();
        //: Its rows for the text (copy, export) are known now.
        lb.syncMoreMenu(item);
      };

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
        if (showing !== lb.showing) return;
        //: A locked PDF asks for its password once a visit (L-world-class-133);
        //: once it opens, the server keeps it in memory and never asks again.
        if (info?.locked) info = await askPdfPassword(infoUrl.replace("/pdf-info", "/pdf-unlock"));
        if (showing !== lb.showing) return;
        if (info && info.available && info.pages > 0) {
          lb.docBody.classList.add("hidden");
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
          lb.renderInfo(item, true);
          lb.loadDocPageReads(attachmentId, name, item).catch(() => {});
          return;
        }
        noPages = info?.available === false;
        // pdfpages isn't installed, or this particular file can't be opened: 
        // `info.message` already says which. Fall through to the AI-text path
        // below, which gives the same honest message (docview.py's own
        // "couldn't be opened" vs. "probably a scan" split) rather than a
        // second, differently-worded dead end.
      }
      await loadExtractedText();
      //: Its text shows without the package, so the pages are offered above it; with no text the empty stage already asks.
      if (noPages && lb.lightboxExtractedText && showing === lb.showing) extraNoticeMount(lb.doc, "pdfpages");
    }

    async function show(i) {
      lb.index = (i + lb.items.length) % lb.items.length;
      const item = lb.items[lb.index];
      //: Each showing is its own: one overtaken draws nothing more, also when the arrows came back to the same file,
      //: whose pages were then drawn twice.
      const showing = (lb.showing = {});
      // `getUrl` may answer with a string or a promise: wrapped first, so `.catch` is there either way.
      const rawUrl = await Promise.resolve(item.getUrl()).catch(() => "");
      if (showing !== lb.showing) return;
      const name = (/\/media\/([^/?#]+)/.exec(rawUrl || "") || [])[1] || "";
      const looksLikeImage =
        lb.IMAGE_SUFFIXES.test(item.filename || "") || lb.IMAGE_SUFFIXES.test(name);
      // A note's own attached file (the `Attachment` model, `/files/{id}`) has its own text route. Not for a picture on
      // one: that is a plain zoomable image like any other.
      const attachmentId = name || looksLikeImage
        ? ""
        : (/\/files\/(\d+)(?:[/?#]|$)/.exec(rawUrl || "") || [])[1] || "";
      syncChrome(item);
      const played = !item.kind && PLAYED.test(item.filename || name);
      const isDocument = !played && Boolean(item.kind || attachmentId || (name && !looksLikeImage));
      resetFile(!played && !isDocument);
      if (played) {
        lightboxPlayer(lb, item, rawUrl);
      } else if (isDocument) {
        // A native document (item.kind already set) has no url to sniff: it says itself that it is one.
        lb.openDocBtn.classList.toggle("hidden", !item.documentId);
        await showDocument(item, name, attachmentId);
      } else if (!(await showPicture(item, rawUrl))) {
        return;
      }
      if (showing !== lb.showing) return;
      lb.renderInfo(item, true);
      syncDock();
      lb.hydrate(item, true);
    }

    //: False when another file was asked for while this one was decoding: the answer is no longer about the screen.
    async function showPicture(item, rawUrl) {
      const { showing } = lb;
      lb.showZoomControls(true);
      lb.img.alt = lb.nameOf(item);
      lb.img.src = rawUrl;
      const ok = await lb.img.decode().then(
        () => true,
        () => false
      );
      if (showing !== lb.showing) return false;
      lb.img.classList.toggle("hidden", !ok);
      lb.broken.classList.toggle("hidden", ok);
      if (!ok) {
        lb.showZoomControls(false);
        lightboxPictureBroken(lb, item);
      }
      // Paging to another picture starts it at fit, the same way opening one does.
      lb.setZoom(1);
      return true;
    }

    //: Per file: the title and count, the filmstrip's current tile, what the
    //: top bar can offer for this kind of file.
    function syncChrome(item) {
      lb.overlay.setAttribute("aria-label", lb.nameOf(item));
      lb.syncTitle(item);
      lb.syncFilmstrip();
      lb.stageWrap.classList.toggle("lightbox-paged", lb.items.length > 1);
      for (const b of [lb.dockPrevBtn, lb.dockNextBtn]) b.classList.toggle("hidden", lb.items.length < 2);
    }
    //: The foot goes when nothing in it applies: one text file, with no zoom, no pages and no other file.
    function syncDock() {
      lb.bottom.classList.toggle("hidden", !lb.dock.querySelector(".dock-group > :not(.hidden, .help-body, .visually-hidden)"));
      lb.centreFilm();
    }
  }
  LightboxParts.show = lightboxShow;
})();
