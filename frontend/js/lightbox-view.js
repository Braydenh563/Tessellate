// The lightbox viewer, loaded on its first open (app.js, `LAZY_MODULES.lightbox`).
//
// Split out of lightbox.js on 2026-09-27 when the app's boot scripts passed
// their gzip budget (`tests/test_static_compression.py`, TOTAL_CAP): this one
// function was 1,868 of that file's 2,303 lines, every caller ignores what it
// returns, and nothing needs it until an image is opened, so it is the
// cheapest honest surface to take off the cold load. The attachment helpers
// the rest of the app calls at boot (`attachmentObjectUrl`, `attachFileTo`,
// the re-evaluate row) stay in lightbox.js. Until this file arrives,
// `openLightbox` is app.js's stand-in, which loads it and then calls the real
// one; a classic script's top-level function replaces the stand-in on load.

// Full-size image viewer: click anywhere or press Esc to close (Wave M).
// `items` is every image this click can page through, e.g. all the image
// attachments on the same note, as `{filename, getUrl}`, `getUrl` being a
// (possibly async) thunk so unopened images aren't fetched until reached.
// `startIndex` is which one was clicked; a single image is just a one-item
// list. Reported directly: click-anywhere-to-close alone isn't discoverable,
// so there's now an explicit close button too, both still work.
//: `opts.focusReading` opens the dialog *at the reading* rather than at the
//: top of the file, Phase 7.5's "an 'Open reading' action that opens the
//: lightbox at the reading": the details panel is shown whatever its toggle
//: says, scrolled to the text, with the focus on it.
//: The viewer's '?' popover: the gestures and keys no button shows.
(() => {
  //: The parts the sibling files add (lightbox-film.js and the rest) hang off
  //: `openLightbox` itself, as `readingDelete` does, so the kit costs no global name.
  const LightboxParts = {};

  const LIGHTBOX_HELP = [
    "Details shows what is known about the file, and More has what else can be done with it.",
    "Scroll to zoom where the pointer is, drag to move a zoomed picture, and double-click to switch between fit and actual size.",
    "Keys: Left and Right move between files, plus and minus zoom, 0 fits, 1 shows actual size, R rotates, I shows or hides the details, Ctrl+C copies the picture, Escape closes.",
    "On a touch screen, swipe sideways to move between files and pinch to zoom.",
    "The bars fade when the mouse rests on the picture and come back when it moves.",
  ];

  //: How far one wheel event zooms. In proportion to the travel, so a wheel's
  //: one notch of 100 is one even step (x1.22); a line or a page of travel
  //: (`deltaMode` 1, 2) counts as 40px. A trackpad pinch (a Ctrl wheel) goes by
  //: the graph's and the boards' one rule: the lightbox's own was slower, and at
  //: the notch's 0.002 "very slow or minimal" (the owner, INBOX 1694).
  function lightboxZoomFactor(e) {
    if (e.ctrlKey) return 2 ** zoomWheelDelta(e);
    const travel = Math.max(-200, Math.min(200, e.deltaY * (e.deltaMode ? 40 : 1)));
    return Math.exp(-travel * 0.002);
  }

  //: One viewer at a time (the owner, 2026-12-13: a slow first open took repeat presses, each opened a
  //: viewer over the last, the scrim darker with each, and the X closed only the top one). A newer
  //: press is the one meant, so it replaces the open viewer. Kept out of openLightbox (its size seed).
  LightboxParts.claim = (lb) => {
    if (LightboxParts.open?.overlay?.isConnected) LightboxParts.open.close?.();
    return (LightboxParts.open = lb);
  };

  function openLightbox(items, startIndex = 0, opts = {}) {
  const lb = LightboxParts.claim({});
    lb.items = items;
    lb.index = startIndex;
    //: Where the focus was, so closing hands it back instead of dropping it on the page (L593).
    lb.opener = document.activeElement;
    lb.overlay = document.createElement("div");
    lb.overlay.className = "lightbox";
    // Not decoration: this is what puts the lightbox inside `activeOverlay()`'s
    // reach (see its comment), and it is what a screen reader needs to announce
    // the thing as a dialog rather than as a stray region.
    lb.overlay.setAttribute("role", "dialog");
    lb.overlay.setAttribute("aria-modal", "true");
    lb.overlay.setAttribute("aria-label", "Image preview");
    //: The dialog itself takes the focus at open (`closeBtn` did, and wore a ring nobody asked for), so it is a target.
    lb.overlay.tabIndex = -1;
    //: Below this the details are a sheet under the picture instead of a panel beside it (lightbox-lazy.css).
    lb.narrow = window.matchMedia("(max-width: 599.98px)");

    //: **The viewer is one framed surface** (DESIGN.md, "A full-screen viewer of a file"): a bar across the top (what
    //: this is, and acting on the file), the picture or document in a stage that never moves, its details beside it (a
    //: sheet under it on a phone), and one foot: the filmstrip and the view's controls. An opaque ground, so nothing of
    //: the page behind competes with the picture, in the theme's own ink.
    const topbar = document.createElement("div");
    topbar.className = "dock lightbox-topbar";
    topbar.setAttribute("role", "toolbar");
    topbar.setAttribute("aria-label", "File");
    const topIdentity = document.createElement("div");
    topIdentity.className = "dock-identity";
    const title = document.createElement("h2");
    title.className = "lightbox-title";
    const position = document.createElement("span");
    position.className = "dock-chip lightbox-position";
    topIdentity.append(title, position, (lb.busyHost = MediaBusy.host({ name: "", id: "" })));
    lb.topActions = Object.assign(document.createElement("div"), { className: "dock-actions lightbox-top-actions" });
    topbar.append(topIdentity, lb.topActions);
    topbar.addEventListener("click", (e) => e.stopPropagation());
    //: What the Library calls it; a document's own title is its name.
    lb.nameOf = (item) => item.kind ? item.filename || "Untitled file" : pictureName({ original_name: item.filename, caption: item.caption, used_by: item.usedBy, date_taken: item.takenAt, created_at: item.addedAt });
    lb.nameCut = () => title.scrollWidth > title.clientWidth + 1;
    lb.syncTitle = (item) => {
      title.textContent = title.title = item ? lb.nameOf(item) : "Untitled file"; MediaBusy.sync(lb.busyHost, item?.busy);
      position.textContent = lb.items.length > 1 ? `${lb.index + 1} of ${lb.items.length}` : "";
    };

    lb.closeBtn = document.createElement("button");
    lb.closeBtn.type = "button";
    lb.closeBtn.className = "ghost small icon-only lightbox-close";
    lb.closeBtn.setAttribute("aria-label", "Close");
    lb.closeBtn.title = "Close (Esc)";
    setLabel(lb.closeBtn, "ph:x");

    lb.img = document.createElement("img");
    lb.broken = document.createElement("p");
    lb.broken.className = "lightbox-broken hidden";

    //: The caption's credit, as the Library's tile words it (`syncCaptionBadge`, library.js): which model wrote it, and
    //: whether a person has since changed it.
    lb.captionBylineFor = (row) => {
      if (!row || !row.caption) return "";
      const parts = [];
      if (row.caption_model) parts.push(captionCredit(row.caption_model));
      if (row.caption_edited) parts.push(row.caption_model ? "edited" : "typed by hand");
      return parts.join(" · ");
    };

    lb.prevBtn = document.createElement("button");
    lb.prevBtn.type = "button";
    lb.prevBtn.className = "lightbox-nav lightbox-prev";
    lb.prevBtn.setAttribute("aria-label", "Previous file");
    setLabel(lb.prevBtn, "ph:caret-left");

    lb.nextBtn = document.createElement("button");
    lb.nextBtn.type = "button";
    lb.nextBtn.className = "lightbox-nav lightbox-next";
    lb.nextBtn.setAttribute("aria-label", "Next file");
    setLabel(lb.nextBtn, "ph:caret-right");
    lb.prevBtn.title = "Previous (Left arrow)";
    lb.nextBtn.title = "Next (Right arrow)";

    //: The view's dock, at the foot. Its groups are the dock recipe's zones:
    //: where you are (phone only: the side arrows leave a 390px screen's
    //: picture 233px wide, so there they live here), how big, which page.
    lb.dock = document.createElement("div");
    lb.dock.className = "dock lightbox-dock";
    lb.dock.setAttribute("role", "toolbar");
    lb.dock.setAttribute("aria-label", "View");
    lb.dock.addEventListener("click", (e) => e.stopPropagation());
    const dockZone = (name) => {
      const zone = document.createElement("div");
      zone.className = `dock-group lightbox-dock-${name}`;
      lb.dock.appendChild(zone);
      return zone;
    };
    const dockPrevZone = dockZone("prev");
    const dockZoomZone = dockZone("zoom");
    const dockViewZone = dockZone("view");
    lb.dockPageZone = dockZone("page");
    const dockHelpZone = dockZone("help");
    const dockNextZone = dockZone("next");
    lb.bottom = document.createElement("div");
    lb.bottom.className = "lightbox-bottom";
  LightboxParts.film(lb);

    //: The arrows and the scrolling stage share `lb.stageWrap`, so their middle is the stage's by construction, with
    //: nothing measured (`lightbox-nav`).
    lb.stage = document.createElement("div");
    lb.stage.className = "lightbox-stage";

    //: The document's own tools (find, edit, preview), a strip on top of its sheet. A picture has none.
    lb.actions = document.createElement("div");
    lb.actions.className = "lightbox-actions";
    lb.actions.addEventListener("click", (e) => e.stopPropagation());
  LightboxParts.zoom(lb);
  LightboxParts.info(lb);

    lb.dockPrevBtn = lb.actionBtn("ph:caret-left", "Previous (Left arrow)", () => lb.go(lb.index - 1), dockPrevZone);
    const zoomOutBtn = lb.actionBtn("ph:magnifying-glass-minus", "Zoom out (-)", () => lb.zoomBy(1 / 1.5), dockZoomZone);
    dockZoomZone.appendChild(lb.zoomLabel);
    const zoomInBtn = lb.actionBtn("ph:magnifying-glass-plus", "Zoom in (+)", () => lb.zoomBy(1.5), dockZoomZone);
    const resetBtn = lb.actionBtn("ph:arrows-in", "Back to fit (0)", lb.fitView, dockViewZone);
    lb.fitBtn = resetBtn;
    lb.actualBtn = lb.actionBtn("1:1", "Actual size (1)", lb.actualSize, dockViewZone);
    lb.actualBtn.setAttribute("aria-label", "Actual size");
    const rotateBtn = lb.actionBtn("ph:arrow-clockwise", "Rotate (R)", lb.turn, dockViewZone);
    //: The '?' (the `data-help-for` recipe): what the pointer, the keys and a
    //: finger do here, none of which a button can show. Last, after what it explains.
    const helpBtn = lb.actionBtn("ph:question", "About the viewer", () => {}, dockHelpZone);
    helpBtn.setAttribute("data-help-for", "lightbox-help");
    helpBtn.setAttribute("aria-controls", "lightbox-help");
    helpBtn.setAttribute("aria-expanded", "false");
    helpBtn.classList.add("lightbox-help-btn");
    const helpBody = document.createElement("div");
    helpBody.className = "help-body hidden";
    helpBody.id = "lightbox-help";
    helpBody.setAttribute("role", "dialog");
    helpBody.setAttribute("aria-label", "About the viewer");
    for (const line of LIGHTBOX_HELP) {
      const p = document.createElement("p");
      p.textContent = line;
      helpBody.appendChild(p);
    }
    dockHelpZone.append(helpBody);
    wireHelpPopover(helpBtn, helpBody);
    lb.dockNextBtn = lb.actionBtn("ph:caret-right", "Next (Right arrow)", () => lb.go(lb.index + 1), dockNextZone);
    for (const b of [lb.dockPrevBtn, lb.dockNextBtn]) b.classList.add("lightbox-dock-nav");
  LightboxParts.pages(lb);
    //: **"Open this in the editor", from the preview.** Asked for directly: "add
    //: an edit document button to previewed documents in the lightbox." The
    //: Library's own kebab offers Preview *and* Open, but once you are in the
    //: preview and have decided you want to change something, the only route
    //: back was to close the lightbox, find the row again and pick the other
    //: menu item: three steps to answer a question the preview itself raised.
    //:
    //: Only for a *document*: the lightbox also shows attachments and uploaded
    //: files, which have their own in-place edit (`editFileBtn`) and no row in
    //: the Documents tab to open. `item.documentId` is what says which is which,
    //: set by the one caller that previews a document.
    lb.openDocBtn = lb.actionBtn("ph:pencil-simple Edit document", "Open this in the document editor", () => {
      const target = lb.items[lb.index];
      if (!target || !target.documentId) return;
      lb.close();
      switchTab("documents");
      openDocument(target.documentId);
    });
    lb.openDocBtn.classList.add("hidden");
    // Zoom is an image control. A document scrolls and reflows instead, so
    // showing a disabled-in-spirit 100% beside a page of text is three
    // controls that do nothing, the same "only show what this can do"
    // reasoning the whiteboard context menu already settled.
    //: Actual size and Rotate are a picture's: a page column has no single
    //: pixel size, and turning a document is not reading it.
    const zoomControls = [zoomOutBtn, lb.zoomLabel, zoomInBtn, resetBtn, helpBtn];
    lb.showZoomControls = (on) => {
      zoomControls.forEach((el) => el.classList.toggle("hidden", !on));
      const picture = on && lb.pdfPages.classList.contains("hidden");
      lb.actualBtn.classList.toggle("hidden", !picture);
      rotateBtn.classList.toggle("hidden", !picture);
    };

    // Wheel-to-zoom, because that is what every image viewer does and a person
    // who has zoomed once will try it. Non-passive so the page behind cannot
    // scroll out from under the picture mid-zoom.
    //
    // **Only while an image is actually showing.** Reported live, from a real
    // multi-page PDF: "it crashed when I tried to view a pdf and i couldnt
    // scroll." Not a crash: `stage` is the shared container for both the
    // picture view and `.lightbox-doc` (text, and now PDF pages), and this
    // handler used to call `preventDefault()` on every wheel event over it
    // unconditionally, regardless of which one was showing. Over a scrolling
    // multi-page PDF that blocked the browser's own scroll on every tick
    // while doing nothing visible in return, `setZoom` only ever touches the
    // single `<img>` element's transform, which isn't part of the document
    // view at all. `doc.classList.contains("hidden")` is the same check
    // `show()` already uses to know which of the two is current.
    lb.stage.addEventListener(
      "wheel",
      (e) => {
        // A browser reports a trackpad pinch gesture as a wheel event with
        // ctrlKey set: the same convention Chrome/Firefox use for
        // Maps/Docs/Figma-style pinch-to-zoom: so it still reaches zoom even
        // while the document view owns plain scroll below. Plain wheel/two-
        // finger scroll over a document (not pinch) is left alone entirely.
        if (!lb.doc.classList.contains("hidden") && !e.ctrlKey) return;
        if (!lb.doc.classList.contains("hidden") && lb.pdfPages.classList.contains("hidden")) return; // plain text: nothing to zoom
        e.preventDefault();
        lb.setZoom(lb.zoom * lightboxZoomFactor(e), [e.clientX, e.clientY]);
      },
      { passive: false }
    );
    //: Double-click zooms into the spot clicked, and back out to fit: the
    //: gesture every image viewer has, and the quickest way to "zoom in on
    //: specific parts".
    lb.stage.addEventListener("dblclick", (e) => {
      if (!lb.doc.classList.contains("hidden") && lb.pdfPages.classList.contains("hidden")) return;
      e.preventDefault();
      //: Fit and actual size, the two views a person flips between; a picture
      //: already shown at its own size (or a page column) goes to twice.
      const near = lb.zoomTarget() === lb.img ? lb.actualZoom() : 2;
      lb.glide();
      lb.setZoom(lb.zoom > 1 ? 1 : near > 1.05 ? near : 2, [e.clientX, e.clientY]);
    });
  LightboxParts.pan(lb);

    //: The picture itself (INBOX 1775); Ctrl+C does the same while a picture is shown.
    lb.copyPictureNow = () => {
      const item = lb.items[lb.index];
      if (lb.img.classList.contains("hidden") || item.kind) return;
      attachmentAction("copy-image", { src: lb.img.currentSrc || lb.img.src, name: item.filename });
    };

    // Save the original file. `download` needs a same-origin href to name the
    // file, which `mediaSrc()` gives us: it is this app's own /media route.
    const saveFileNow = (lb.saveFile = async () => {
      try {
        const current = lb.items[lb.index];
        const href = await current.getUrl();
        const a = document.createElement("a");
        a.href = href;
        // **A document leaves `download` unset, an image sets it.** A
        // non-empty `download` attribute wins over the server's own
        // `Content-Disposition: filename="..."`, for
        // `/documents/{id}/export.md`, that header already carries the
        // right extension for the file's actual type (`.py`, `.json`,
        // `.md`, whatever `filetypes.get` picked), computed server-side.
        // Setting `download` to a bare title here would have downloaded a
        // "Quarterly Report" with no extension at all, silently discarding
        // that work: an image has no such header to defer to, so it keeps
        // naming itself.
        if (!current.kind) a.download = current.filename || "image";
        document.body.appendChild(a);
        a.click();
        a.remove();
      } catch {
        toast(voiceLine("failed", "save that file"), true, { action: ["Try again", saveFileNow] });
      }
    });
    //: The bar has the two actions a person came for, with their words where there is room; the rest is in the ⋯.
    lb.actionBtn("ph:download-simple Download", "Download this file", saveFileNow, lb.topActions).setAttribute("aria-label", "Download");
    //: "Open in": the browser's own viewer, in a tab of its own, for a file
    //: with a url (a native document has none: its url is a download).
    const openTab = async () => {
      const item = lb.items[lb.index];
      let href = item.openUrl || (await Promise.resolve(item.getUrl()).catch(() => ""));
      if (!href) return;
      //: The desktop window opens a tab in the system browser, which has no
      //: media cookie ("The app is locked", the owner, 2026-10-27): a two-minute
      //: link to this one file goes instead (`/auth/media-link`).
      const path = new URL(href, location.href);
      if (path.origin === location.origin && /^\/(media|files)\//.test(path.pathname) && (await desktopShell())) {
        const link = await apiJson("/auth/media-link", { method: "POST", body: JSON.stringify({ path: path.pathname }) }).catch((error) => {
          toast(error.message, true, { action: ["Try again", openTab] });
          return null;
        });
        if (!link) return;
        href = link.url + path.search.replace(/^\?/, "&");
      }
      window.open(href, "_blank", "noopener");
    };
    lb.openTabRow = { label: "ph:arrow-square-out Open in a new tab", title: "Open this file on its own in the browser", group: "file", run: openTab };
    //: The details can be put away for a clear view, and stay put away for the next file. Until a person has said, they
    //: start open where they sit beside the picture and closed on a phone, where they take half of it.
    lb.infoWanted = prefs.get("lightboxInfo", lb.narrow.matches ? "off" : "on") !== "off";
    lb.infoBtn = lb.actionBtn("ph:info Details", "Show or hide the details (I)", () => {
      lb.infoWanted = !lb.infoWanted;
      prefs.set("lightboxInfo", lb.infoWanted ? "on" : "off");
      lb.syncInfoWanted();
      //: Where it is used is asked for only while the panel shows.
      if (lb.infoWanted && lb.lightboxInfoItem) lb.hydrate(lb.lightboxInfoItem, true);
    }, lb.topActions);
    lb.infoBtn.setAttribute("aria-label", "Details");
    lb.syncInfoWanted = () => {
      lb.info.classList.toggle("lightbox-info-off", !lb.infoWanted);
      lb.infoBtn.setAttribute("aria-pressed", String(lb.infoWanted));
      lb.infoBtn.classList.toggle("hidden", lb.info.classList.contains("hidden"));
    };
    lb.topActions.append(lb.closeBtn);
  LightboxParts.read(lb);
  LightboxParts.menu(lb);
  LightboxParts.docs(lb);

    // Which suffixes this viewer renders as a *picture*. Everything else that
    // reaches the lightbox is offered to the document reader instead.
    lb.IMAGE_SUFFIXES = /\.(png|jpe?g|gif|webp|avif|bmp|ico|svg)$/i;

    // Reassigned on every `showDocument` call, for `lb.readWithAi`: it always re-derives from the file on screen.
    lb.lightboxLoadExtractedText = null;
  LightboxParts.show(lb);
  LightboxParts.keys(lb);

    lb.stage.append(lb.img, lb.broken);
    //: The arrows are not in the stage: it scrolls (a zoomed page column), and they would scroll with it. The wrap does not.
    lb.stageWrap = document.createElement("div");
    lb.stageWrap.className = "lightbox-stage-wrap";
    lb.stageWrap.append(lb.actions, lb.stage, lb.prevBtn, lb.nextBtn);
    lb.bottom.append(lb.film, lb.dock);
    lb.overlay.append(topbar, lb.stageWrap, lb.info, lb.bottom);
    document.body.appendChild(lb.overlay);
    setFullscreenSurface("lightbox", true);
    lb.overlay.focus({ preventScroll: true });
    //: `.then`, not `await`: `openLightbox` is not async and its nine callers
    //: do not expect it to be. The dialog is already on screen and interactive
    //: by the time this resolves; all that is left is where to point the reader.
    Promise.resolve(lb.show(startIndex)).then(() => {
      if (!opts.focusReading) return;
      lb.infoWanted = true;
      lb.syncInfoWanted();
      //: Start on the first page that actually has a reading. Page 1 of a scan
      //: is often a cover, and "open the reading" landing on a page with none is
      //: the same disappointment as not opening it at all.
      if (lb.docPageCount && lb.docPagesRead.size) {
        lb.setDocPage(Math.min(...lb.docPagesRead));
      }
      //: Focus follows the eye: the text beside the file, or the file itself where it is its own text (a Word file).
      //: `-1` so it is a destination rather than another stop on the way through the dialog's own controls.
      const reading = lb.infoText.classList.contains("hidden") ? lb.doc : lb.infoText;
      reading.closest(".lightbox-part")?.scrollIntoView({ block: "start" });
      reading.tabIndex = -1;
      reading.focus();
    });
  }
  //: One reading's delete button, split from `openLightbox`; `here` gives it the open picture, its media id and a repaint.
  openLightbox.readingDelete = (which, here) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "ghost small icon-only danger lightbox-reading-delete hidden";
    button.title = "Delete this reading";
    button.setAttribute("aria-label", "Delete this reading");
    setLabel(button, "ph:trash");
    button.addEventListener("click", async (event) => {
      event.stopPropagation();
      //: Held before the first `await`: `currentTarget` is gone once the
      //: click's dispatch ends (the workspace's own Delete reading lost its
      //: button that way, 6e072b2).
      const self = event.currentTarget;
      const item = here.current();
      const source = which === "alt" ? item?.altSource : item?.textSource;
      const id = here.mediaId(item);
      if (!item || !source || !id) return;
      const whose = source === "vision" ? "the vision model's" : "Tesseract's";
      if (!(await confirmDialog(`Delete ${whose} reading of this image? You can read it again any time.`))) return;
      self.disabled = true;
      try {
        //: To the reading bin, not away (the OCR workspace's own route): Undo
        //: restores that row, Redo bins the reading again. The panel is
        //: redrawn from the fields it held, as they were and as they become.
        const bin = () => apiJson(`/media/${id}/readings/${source}`, { method: "DELETE" });
        const fields = ["text", "byline", "altText", "altByline", "textSource", "altSource"];
        const was = Object.fromEntries(fields.map((key) => [key, item[key]]));
        const now =
          source === item.textSource
            ? { text: item.altText || "", byline: item.altText ? "Text read with Tesseract OCR" : "", altText: "", altByline: "", textSource: item.altSource || "", altSource: "" }
            : { altText: "", altByline: "", altSource: "" };
        const repaint = (values) => {
          Object.assign(item, values);
          here.redraw(item);
          if (typeof loadLibrary === "function") loadLibrary();
        };
        let held = (await bin())?.binned_id;
        repaint(now);
        toast("Reading deleted.");
        pushUndo(
          "Deleted a reading",
          async () => {
            if (held) await apiJson(`/reading-bin/${held}/restore`, { method: "POST" });
            repaint(was);
          },
          async () => {
            held = (await bin())?.binned_id;
            repaint(now);
          }
        );
      } catch (err) {
        toast(err.message || voiceLine("failed", "delete that reading"), true);
      } finally {
        self.disabled = false;
      }
    });
    return button;
  };

  // ---- from editor.js (search-boot-1005): highlightCodeInto ----
  // Moved whole. Every use is in this file, so it is not needed before this file loads.

  //: Fills `target` with the highlighted source. Text nodes and `<span>`s
  //: built with `textContent`, never `innerHTML`, a file's own text is exactly
  //: the untrusted input a markup-assembling highlighter turns into an
  //: injection, and this app's CSP would not save a same-origin one.
  function highlightCodeInto(target, text, filename) {
    const scanner = codeScanner(codeFamilyFor(filename));
    scanner.lastIndex = 0;
    const source = String(text ?? "");
    let at = 0;
    let match;
    while ((match = scanner.exec(source)) !== null) {
      //: A zero-length match would loop forever. None of the patterns above can
      //: produce one, and this costs nothing to be certain of.
      if (match.index === scanner.lastIndex) {
        scanner.lastIndex++;
        continue;
      }
      if (match.index > at) target.appendChild(document.createTextNode(source.slice(at, match.index)));
      const kind = Object.keys(match.groups).find((name) => match.groups[name] !== undefined);
      const span = document.createElement("span");
      span.className = `tok-${kind}`;
      span.textContent = match[0];
      target.appendChild(span);
      at = match.index + match[0].length;
    }
    if (at < source.length) target.appendChild(document.createTextNode(source.slice(at)));
  }

  // ---- from editor.js (search-boot-1005): codeScanner ----
  // Moved whole. Every use is in this file, so it is not needed before this file loads.

  function codeScanner(family) {
    if (codeScanners.has(family)) return codeScanners.get(family);
    const lineComment =
      family === "hash" ? "#[^\\n]*" : family === "sql" ? "--[^\\n]*" : "\\/\\/[^\\n]*";
    const parts = [];
    if (family === "markup") parts.push("(?<comment><!--[\\s\\S]*?-->)");
    else parts.push(`(?<comment>\\/\\*[\\s\\S]*?\\*\\/|${lineComment})`);
    parts.push('(?<string>"(?:[^"\\\\\\n]|\\\\.)*"|\'(?:[^\'\\\\\\n]|\\\\.)*\'|`(?:[^`\\\\]|\\\\.)*`)');
    parts.push("(?<number>\\b\\d[\\d_]*(?:\\.\\d+)?(?:[eE][+-]?\\d+)?\\b)");
    const words = (CODE_KEYWORDS[family] || CODE_KEYWORDS.generic).trim().split(/\s+/);
    if (words.length && words[0]) parts.push(`(?<keyword>\\b(?:${words.join("|")})\\b)`);
    const scanner = new RegExp(parts.join("|"), "g");
    codeScanners.set(family, scanner);
    return scanner;
  }

  //: Which family a filename is in. Extension only: content sniffing guesses
  //: wrong on short files and there is nothing to gain: a file this app can
  //: view arrived with a suffix it recognised (`docview.CODE_SUFFIXES`).
  function codeFamilyFor(filename) {
    const suffix = /\.([a-z0-9]+)$/i.exec(String(filename || ""));
    return CODE_LANGUAGES[(suffix?.[1] || "").toLowerCase()] || "generic";
  }
  Object.assign(LightboxParts, { highlightCodeInto });
  openLightbox.parts = LightboxParts;
  Object.assign(window, { openLightbox });
})();
