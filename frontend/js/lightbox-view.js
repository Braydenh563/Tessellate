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
//: lightbox at the reading". On a tall document the info panel is below the
//: fold, so a plain open lands the reader on a page and leaves them to find
//: the text they asked for.
//: The viewer's '?' popover: the gestures and keys no button shows.
(() => {
  //: The parts the sibling files add (lightbox-film.js and the rest) hang off
  //: `openLightbox` itself, as `readingDelete` does, so the kit costs no global name.
  const LightboxParts = {};

  const LIGHTBOX_HELP = [
    "Scroll to zoom where the pointer is, drag to move a zoomed picture, and double-click to switch between fit and actual size.",
    "Keys: Left and Right move between files, plus and minus zoom, 0 fits, 1 shows actual size, R rotates, I shows or hides the details, Ctrl+C copies the picture, Escape closes.",
    "On a touch screen, swipe sideways to move between files and pinch to zoom.",
    "The bars fade when the mouse rests on the picture and come back when it moves.",
  ];

  //: How far one wheel event zooms. In proportion to the travel, so a wheel's
  //: one notch of 100 is one even step (x1.22); a line or a page of travel
  //: (`deltaMode` 1, 2) counts as 40px. A trackpad pinch (a Ctrl wheel of small
  //: pixel deltas) moves at the diagram view's rate, 0.01 a pixel: at the
  //: notch's 0.002 it was "very slow or minimal" (the owner, INBOX 1694).
  function lightboxZoomFactor(e) {
    if (e.ctrlKey && e.deltaMode === 0 && Math.abs(e.deltaY) < 50) return Math.exp(-e.deltaY * 0.01);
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
  lb.syncReadingDeletes = syncReadingDeletes;
  lb.renderAltReading = renderAltReading;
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
    lb.overlay.setAttribute("aria-label", "Image viewer");
    lb.overlay.setAttribute("role", "dialog");
    lb.overlay.setAttribute("aria-label", "Image preview");

    //: **The viewer's chrome** (INBOX 1300 C30, the owner: "Can the lightbox
    //: controls and elements have a new redesign and upgrade in ui and ux
    //: usability??"). Measured before (scratchpad/ui-sweeps/lightbox1300.js):
    //: every control in one wrapping row under the picture, the name and
    //: "N of M" in a line of grey text, a lone round X in the corner, no
    //: keys but the arrows and Escape, no swipe or pinch, and a picture 7% of
    //: a phone's screen. Now two `.dock`s on the panel ground, floating over
    //: the scrim: the top bar says what this is and acts on the file (copy,
    //: download, open, details, help, the ⋯, close), the foot holds the view
    //: (zoom, fit, actual size, rotate, the page stepper) with a filmstrip
    //: above it when there is more than one file. Both fade on an idle mouse
    //: and come back on any movement, never for keys or reduced motion.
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
    lb.topActions = document.createElement("div");
    lb.topActions.className = "dock-actions lightbox-top-actions";
    topbar.append(topIdentity, lb.topActions);
    topbar.addEventListener("click", (e) => e.stopPropagation());
    lb.syncTitle = (item) => {
      title.textContent = item?.filename || "Untitled file";
      title.title = item?.filename || ""; MediaBusy.sync(lb.busyHost, item?.busy);
      position.textContent = lb.items.length > 1 ? `${lb.index + 1} of ${lb.items.length}` : "";
    };

    lb.closeBtn = document.createElement("button");
    lb.closeBtn.type = "button";
    lb.closeBtn.className = "ghost small icon-only lightbox-close";
    lb.closeBtn.setAttribute("aria-label", "Close");
    lb.closeBtn.title = "Close (Esc)";
    // A raw "×" character, not an icon-font glyph, reported live as still
    // off-centre even inside the `display:grid;place-items:center` box that
    // fixed every *padding*-driven case of this: `place-items` centres the
    // line box, not necessarily where a font renders that specific character's
    // ink within it, and that varies by system font. Every other close button
    // in the app already uses the ph:x icon glyph for exactly this reason, 
    // matching it here fixes the centring and the inconsistency together.
    setLabel(lb.closeBtn, "ph:x");

    lb.img = document.createElement("img");
    lb.broken = document.createElement("p");
    lb.broken.className = "lightbox-broken hidden";

    // What the app knows *about* the picture, shown with the picture. Asked for
    // directly: "if clicking on an image to view expand it in the lightbox…can
    // the captions and ocr accompany it somehow??", before this, the caption a
    // vision model wrote and the text it read off the page existed only on the
    // Library tile, which is the one view too small to read them in. Optional
    // per item (`caption`, `text`, and their bylines): every other caller
    // passes only `{filename, getUrl}` and gets exactly what it got before.
    // Mirrors `syncCaptionBadge` on the Library tile (library.js) exactly, so
    // the same picture says the same thing in both places: which model wrote
    // the description, and whether a person has since changed it.
    lb.captionBylineFor = (row) => {
      if (!row || !row.caption) return "";
      const parts = [];
      if (row.caption_model) parts.push(captionCredit(row.caption_model));
      if (row.caption_edited) parts.push(row.caption_model ? "edited" : "typed by hand");
      return parts.join(" · ");
    };

    lb.info = document.createElement("div");
    lb.info.className = "lightbox-info hidden";
    lb.infoCaption = document.createElement("p");
    lb.infoCaption.className = "lightbox-caption";
    // Who wrote the caption. Reported directly: "there is also no 'text read
    // by' line in the lightbox for the image captions, only the ocr", the
    // Library tile has carried a caption byline (`captionBadge`, library.js)
    // since captions could be edited by hand, and only the lightbox was
    // missing its half, so the same picture named its transcriber but not its
    // describer.
    lb.infoCaptionByline = document.createElement("p");
    lb.infoCaptionByline.className = "lightbox-byline";
    lb.infoText = document.createElement("p");
    lb.infoText.className = "lightbox-text";
    lb.infoByline = document.createElement("p");
    lb.infoByline.className = "lightbox-byline";
    //: The second reader's answer to the same question, under the first one's,
    //: in the same two elements the first one uses: see `lightboxReadingsFor`
    //: for why it is here at all and why it is not a toggle. Both are hidden
    //: together, so a picture with one reading looks exactly as it did.
    const infoAltText = document.createElement("p");
    infoAltText.className = "lightbox-text lightbox-alt-text";
    const infoAltByline = document.createElement("p");
    infoAltByline.className = "lightbox-byline";
    //: **Each reading can be deleted where it is shown** (INBOX 421 e, the
    //: owner: "I cant delete the ocr entry in ... the lightbox"). The OCR
    //: workspace had a Delete reading and this panel, the other place a reading
    //: is read, had none, so a wrong one (a model's "Test, Test, Test" loop)
    //: could only be removed by opening the workspace. One trash button at the
    //: end of each reading's byline, clearing that reading's own field
    //: (`textSource`/`altSource` from `lightboxReadingsFor`), confirmed first,
    //: the workspace's own wording. Only for a picture with a media row: a url
    //: with nothing behind it has nothing to delete.
    const readingDelete = (which) => {
      return openLightbox.readingDelete(which, {
        current: () => lb.lightboxInfoItem || lb.items[lb.index],
        mediaId: lightboxMediaId,
        redraw: (item) => {
          if (lb.overlay.isConnected) lb.renderInfo(item, true);
        },
      });
    };
    const infoTextDelete = readingDelete("text");
    const infoAltDelete = readingDelete("alt");
    const bylineRow = (byline, remove) => {
      const row = document.createElement("div");
      row.className = "lightbox-byline-row";
      row.append(byline, remove);
      return row;
    };
    // Dimensions, when it was added, the filename, the "other info about it"
    // half of the request. First, because it is the line that says *which*
    // picture this is; the readings below it are about what is in it.
    lb.infoFacts = document.createElement("p");
    lb.infoFacts.className = "lightbox-facts";
    //: **What only a document has** (UI_MODERNISATION_PLAN Phase 7.1). Reported:
    //: "the lightbox needs improving for file and pdf previews, no sections or
    //: info are below it really compared to the images." An image already got
    //: facts, caption, reading and bylines under it; a PDF got the pages and
    //: nothing else: and the three things a *document* can say that a
    //: photograph cannot (how many pages it has, which of them have been read,
    //: and which one you are looking at) had nowhere to be said.
    //:
    //: One row of `.chip`s, one per page, in the panel that already exists, 
    //: not a second info block. A chip is a page: it says whether that page has
    //: a stored reading, and clicking it scrolls the pages column to it, which
    //: is also what makes "open the reader at *this* page" a meaningful offer.
    lb.infoPages = document.createElement("div");
    lb.infoPages.className = "row lightbox-pages hidden";
    lb.info.append(
      lb.infoFacts,
      lb.infoPages,
      lb.infoCaption,
      lb.infoCaptionByline,
      lb.infoText,
      bylineRow(lb.infoByline, infoTextDelete),
      infoAltText,
      bylineRow(infoAltByline, infoAltDelete)
    );
    //: The media row a reading can be deleted from: the Library's own items
    //: carry it as `id` (and a document as `kind`, which has no such row); a
    //: picture opened from a note or a chat learns it from `/media/meta`.
    function lightboxMediaId(item) {
      if (!item || item.kind) return null;
      return item.id || item.metaId || null;
    }
    //: Shown only beside a reading that is on screen and deletable. Not on a
    //: document's page: that text is the page's own `PageRead`, deleted from
    //: the workspace, not a field of the file.
    function syncReadingDeletes(item, { text = "", alt = "", perPage = false } = {}) {
      const id = lightboxMediaId(item);
      infoTextDelete.classList.toggle("hidden", perPage || !id || !text || !item?.textSource);
      infoAltDelete.classList.toggle("hidden", perPage || !id || !alt || !item?.altSource);
    }

    //: Drawn from one place, because both `show()` and `renderInfo` paint this
    //: panel and a second reading left behind by the previous picture is worse
    //: than never showing one at all.
    function renderAltReading(text, byline) {
      const alt = (text || "").trim();
      infoAltText.textContent = alt;
      infoAltText.classList.toggle("hidden", !alt);
      infoAltByline.textContent = alt ? byline || "" : "";
      infoAltByline.classList.toggle("hidden", !alt || !byline);
    }
    // Clicking the panel must not dismiss the dialog, someone selecting a line
    // of transcribed text to copy is the whole reason it is here.
    lb.info.addEventListener("click", (e) => e.stopPropagation());

    lb.prevBtn = document.createElement("button");
    lb.prevBtn.type = "button";
    lb.prevBtn.className = "lightbox-nav lightbox-prev";
    lb.prevBtn.setAttribute("aria-label", "Previous image");
    setLabel(lb.prevBtn, "ph:caret-left");

    lb.nextBtn = document.createElement("button");
    lb.nextBtn.type = "button";
    lb.nextBtn.className = "lightbox-nav lightbox-next";
    lb.nextBtn.setAttribute("aria-label", "Next image");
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
    const dockNextZone = dockZone("next");
    const bottom = document.createElement("div");
    bottom.className = "lightbox-bottom";
  LightboxParts.film(lb);

    // **The arrows are centred by the layout now, not by a measurement.**
    //
    // They used to be `position: fixed` at `top: 50%`, which is the viewport's
    // centre and not the image's; a previous fix measured the image's rendered
    // box on every `show()` and wrote a `top` back. That worked while the
    // lightbox was one centred stack, and stopped working the moment it grew a
    // scrollable info panel: reported with a screenshot of both arrows sitting
    // level with the top edge of the picture.
    //
    // The fix is structural: the image and the two arrows share a positioned
    // wrapper, so `top: 50%; translateY(-50%)` is the middle of the *image*, at
    // every size, at every scroll offset, with no JS and nothing to keep in
    // sync. `positionNav`, its `resize` listener and its two callers are gone.
    lb.stage = document.createElement("div");
    lb.stage.className = "lightbox-stage";

    // **The actions bar.** Asked for directly: "improve on and expand the
    // capabilities and features at the bottom of the lightbox". Until now the
    // lightbox was purely an *information* surface, filename, dimensions,
    // caption, OCR text: with no action on it at all, which meant the one
    // place you are actually looking at a picture was the one place you could
    // not do anything to it.
    //
    // Everything here works from what `openLightbox` already receives, so it
    // lights up for **every** caller (notes, chat, graph, dashboard, library)
    // rather than only the Library's richer items. Actions that need a media
    // id, describe with AI, re-run OCR, rename, delete, are deliberately
    // not here: no caller passes one today, and inventing a half-working row
    // that only the Library populates is the "two buttons guaranteed to fail"
    // shape this project has already rejected once on the whiteboard menu.
    lb.actions = document.createElement("div");
    lb.actions.className = "lightbox-actions";
    lb.actions.addEventListener("click", (e) => e.stopPropagation());
  LightboxParts.zoom(lb);

    lb.dockPrevBtn = lb.actionBtn("ph:caret-left", "Previous (Left arrow)", () => lb.show(lb.index - 1), dockPrevZone);
    const zoomOutBtn = lb.actionBtn("ph:magnifying-glass-minus", "Zoom out (-)", () => lb.zoomBy(1 / 1.5), dockZoomZone);
    dockZoomZone.appendChild(lb.zoomLabel);
    const zoomInBtn = lb.actionBtn("ph:magnifying-glass-plus", "Zoom in (+)", () => lb.zoomBy(1.5), dockZoomZone);
    const resetBtn = lb.actionBtn("ph:arrows-in", "Back to fit (0)", lb.fitView, dockViewZone);
    lb.fitBtn = resetBtn;
    lb.actualBtn = lb.actionBtn("1:1", "Actual size (1)", lb.actualSize, dockViewZone);
    lb.actualBtn.setAttribute("aria-label", "Actual size");
    const rotateBtn = lb.actionBtn("ph:arrow-clockwise", "Rotate (R)", lb.turn, dockViewZone);
    lb.dockNextBtn = lb.actionBtn("ph:caret-right", "Next (Right arrow)", () => lb.show(lb.index + 1), dockNextZone);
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
    const zoomControls = [zoomOutBtn, lb.zoomLabel, zoomInBtn, resetBtn];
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

    // Copy the text the app read out of the picture. Hidden unless this item
    // actually has some: an enabled button that copies "" is a lie.
    // Goes through the app's own `copyToClipboard` helper rather than the raw
    // browser clipboard call: caught by
    // test_every_copy_path_goes_through_the_fallback (whose naive string scan
    // would otherwise flag even *this comment* if it spelled the call out
    // literally, which is why it doesn't). The helper already covers what a
    // hand-rolled version here did not: a non-secure context, permission
    // refused, and a last-resort "here's the text, already selected" UI when
    // both fail, instead of this button just going silent.
    //: What the info panel is currently showing, which for a document is *one
    //: page's* reading rather than the file's joined one (see `renderInfo`).
    //: Copy has to hand over what is on screen: copying every page while the
    //: panel shows page 4 is the app disagreeing with itself about "this text".
    lb.lightboxShownText = "";
    lb.copyBtn = lb.actionBtn("ph:text-aa", "Copy the text read from this image", async (b) => {
      const value = (lb.lightboxShownText || lb.items[lb.index].text || "").trim();
      if (!value) return;
      await copyToClipboard(value, b);
    }, lb.topActions);

    //: The picture itself (INBOX 1775); Ctrl+C does the same while a picture is shown.
    lb.copyPictureNow = () => {
      const item = lb.items[lb.index];
      if (lb.img.classList.contains("hidden") || item.kind) return;
      attachmentAction("copy-image", { src: lb.img.currentSrc || lb.img.src, name: item.filename });
    };
    lb.copyPictureBtn = lb.actionBtn("ph:copy", "Copy image (Ctrl+C)", lb.copyPictureNow, lb.topActions);

    // Save the original file. `download` needs a same-origin href to name the
    // file, which `mediaSrc()` gives us: it is this app's own /media route.
    const saveFileNow = async () => {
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
    };
    lb.actionBtn("ph:download-simple", "Download this file", saveFileNow, lb.topActions);
    //: "Open in": the browser's own viewer, in a tab of its own, for a file
    //: with a url (a native document has none: its url is a download).
    lb.openTabBtn = lb.actionBtn("ph:arrow-square-out", "Open in a new tab", async () => {
      const item = lb.items[lb.index];
      let href = item.openUrl || (await Promise.resolve(item.getUrl()).catch(() => ""));
      if (!href) return;
      //: The desktop window opens a tab in the system browser, which has no
      //: media cookie ("The app is locked", the owner, 2026-10-27): a two-minute
      //: link to this one file goes instead (`/auth/media-link`).
      const path = new URL(href, location.href);
      if (path.origin === location.origin && /^\/(media|files)\//.test(path.pathname) && (await desktopShell())) {
        const link = await apiJson("/auth/media-link", { method: "POST", body: JSON.stringify({ path: path.pathname }) }).catch((error) => {
          toast(error.message, true, { action: ["Try again", () => lb.openTabBtn.click()] });
          return null;
        });
        if (!link) return;
        href = link.url + path.search.replace(/^\?/, "&");
      }
      window.open(href, "_blank", "noopener");
    }, lb.topActions);
    lb.openTabBtn.classList.add("lightbox-open-tab");
    //: The details under the picture (facts, caption, reading) can be put
    //: away for a clear view, and stay put away for the next picture.
    let infoWanted = prefs.get("lightboxInfo", "on") !== "off";
    lb.infoBtn = lb.actionBtn("ph:info", "Details (I)", () => {
      infoWanted = !infoWanted;
      prefs.set("lightboxInfo", infoWanted ? "on" : "off");
      lb.syncInfoWanted();
    }, lb.topActions);
    lb.syncInfoWanted = () => {
      lb.info.classList.toggle("lightbox-info-off", !infoWanted);
      lb.infoBtn.setAttribute("aria-pressed", String(infoWanted));
      lb.infoBtn.classList.toggle("hidden", lb.info.classList.contains("hidden"));
    };
    //: The '?' (the `data-help-for` recipe): what the pointer, the keys and a
    //: finger do here, none of which a button can show.
    const helpBtn = lb.actionBtn("ph:question", "About the viewer", () => {}, lb.topActions);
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
    lb.topActions.append(helpBody, lb.closeBtn);
    wireHelpPopover(helpBtn, helpBody);
  LightboxParts.read(lb);
  LightboxParts.menu(lb);
  LightboxParts.docs(lb);

    // Which suffixes this viewer renders as a *picture*. Everything else that
    // reaches the lightbox is offered to the document reader instead.
    lb.IMAGE_SUFFIXES = /\.(png|jpe?g|gif|webp|avif|bmp|ico|svg)$/i;

    // Reassigned on every `showDocument` call: see `readWithAiBtn` above,
    // which is the only caller. A closure rather than a stored url string so
    // the "Read with AI" button always re-derives from whichever item and
    // text-endpoint are current, the same way `show(i)` already recomputes
    // everything else per item rather than caching it.
    lb.lightboxLoadExtractedText = null;
  LightboxParts.show(lb);
  LightboxParts.keys(lb);

    lb.stage.append(lb.img, lb.broken);
    // **The arrows must not live inside the stage.** The stage scrolls now
    // (zoom needs it to, so a magnified picture can be panned to its edges),
    // and an absolutely-positioned child of a scrolling box scrolls with its
    // content: so the arrows drifted off-centre and away from the edges the
    // moment anything overflowed. Reported live: "completely off, different
    // distances from the edge of the screen, at different heights, and not
    // even aligned."
    //
    // A non-scrolling wrapper holds both: the stage scrolls inside it, the
    // arrows are positioned against it, and because the wrapper is exactly
    // the stage's box, `top: 50%` is still the middle of the picture, which
    // is the property the note on `.lightbox-nav` says two earlier attempts
    // lost.
    lb.stageWrap = document.createElement("div");
    lb.stageWrap.className = "lightbox-stage-wrap";
    lb.stageWrap.appendChild(lb.stage);
    //: `lightbox-paged` narrows the stage by the arrows' room, so the picture
    //: never goes under one (02-chat-graph.css).
    if (lb.items.length > 1) {
      lb.stageWrap.append(lb.prevBtn, lb.nextBtn);
      lb.stageWrap.classList.add("lightbox-paged");
    }
    const column = document.createElement("div");
    column.className = "lightbox-column";
    column.append(lb.stageWrap, lb.actions, lb.info);
    bottom.append(lb.film, lb.dock);
    lb.overlay.classList.add("lightbox-framed");
    lb.overlay.append(topbar, column, bottom);
    document.body.appendChild(lb.overlay);
    setFullscreenSurface("lightbox", true);
    lb.closeBtn.focus();
    //: `.then`, not `await`: `openLightbox` is not async and its nine callers
    //: do not expect it to be. The dialog is already on screen and interactive
    //: by the time this resolves; all that is left is where to point the reader.
    Promise.resolve(lb.show(startIndex)).then(() => {
      if (!opts.focusReading) return;
      //: Start on the first page that actually has a reading. Page 1 of a scan
      //: is often a cover, and "open the reading" landing on a page with none is
      //: the same disappointment as not opening it at all.
      if (lb.docPageCount && lb.docPagesRead.size) {
        lb.setDocPage(Math.min(...lb.docPagesRead));
      }
      //: `block: "end"` because the panel sits *under* the file: bringing its
      //: bottom into view is what puts the reading on screen, where "nearest"
      //: would decide it is already close enough and do nothing.
      lb.info.scrollIntoView({ block: "end" });
      //: Focus follows the eye. `-1` so it is a destination rather than another
      //: stop on the way through the dialog's own controls.
      lb.infoText.tabIndex = -1;
      lb.infoText.focus();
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
