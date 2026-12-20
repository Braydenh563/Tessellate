// image-layout.js: a picture's width and alignment, drawn, edited and saved
// the same way on every surface that shows a note's image (INBOX 1465: "why
// cant I have the image alignment or resizing in the notes and boards and
// the timeline and documents editor").
//
// **The stored form is the picture's alt text**, `![A river|300|center](url)`
// (DOCUMENTS_PLAN decision 8): a width in pixels, left, center or right, and
// the rest is the caption. It is the form that travels, so the markdown
// export, the Read view, a print and another app all see the same file. Every
// surface reads it through `imageOptionsFromAlt` and draws it through
// `imageApplyOptions`; every surface writes it through `imageWireEdit`'s grip
// and align menu, so an image centred in one place is centred in all.
//
// Who calls what. The Live editor (documents.js `docImageLive`: the note form,
// the graph popup, the board card editor, the document editor) hands
// `imageWireEdit` a `write` that rewrites the alt in the editor's own text. A
// read-only draw of a note (`notePicture` in notes-list.js, which is every
// `renderMarkdown`) calls `imageLayout`; on a note card and in the timeline's
// note view the first hover over a picture adds the same grip and menu, and
// `imageSaveNote` writes the alt back into the note. Saving changes the
// note's text only: the picture's own bytes are never touched, and the
// background readers do not run again (media_process.py `_due`).
//
// Loaded with the Library bundle (app.js `LAZY_MODULES.library`) before
// documents.js. A picture drawn before this file arrives is plain; the sweep
// at the bottom lays out what is already on the page.

// IMAGE-LAYOUT-BEGIN
//: An image's `|`-separated options, by shape rather than by position.
//: `width` is a number of pixels, `align` is one of left/center/right, and
//: everything else is the caption (joined with a space, so a caption with a
//: pipe in it survives as the sentence it was).
(() => {
  function imageOptions(spec) {
    const parts = String(spec == null ? "" : spec).split("|");
    const name = parts.shift();
    const options = { name: (name || "").trim(), width: null, align: null, wrap: false, caption: "" };
    const caption = [];
    for (const raw of parts) {
      const part = raw.trim();
      if (!part) continue;
      if (/^\d{1,4}$/.test(part)) {
        options.width = Number(part);
        continue;
      }
      //: `x`-separated dimensions are Obsidian's too (`300x200`). The height is
      //: read and deliberately dropped: an image with both fixed is an image
      //: with a stretched aspect ratio, and nobody means that.
      const pair = /^(\d{1,4})x(\d{1,4})$/i.exec(part);
      if (pair) {
        options.width = Number(pair[1]);
        continue;
      }
      //: `wrap` lets the text of the next lines run beside a left or right picture.
      if (/^wrap$/i.test(part)) {
        options.wrap = true;
        continue;
      }
      const align = /^(left|centre|center|right)$/i.exec(part);
      if (align) {
        options.align = align[1].toLowerCase() === "centre" ? "center" : align[1].toLowerCase();
        continue;
      }
      caption.push(part);
    }
    options.caption = caption.join(" ");
    return options;
  }

  //: **An image's alt with its width or alignment changed** (DOCUMENTS_PLAN
  //: decision 8, the audit's D5): the name first, then the width, then the
  //: alignment, then the caption's words in the order they were written; an
  //: option set to null is taken out. Written back by the Live editor's grip
  //: and align menu, so the markdown stays the one place the size lives.
  function imageAltWith(alt, change) {
    const parts = String(alt == null ? "" : alt).split("|");
    const name = parts.shift();
    const now = imageOptions(alt);
    const kept = parts
      .map((part) => part.trim())
      .filter((part) => part && !/^\d{1,4}(x\d{1,4})?$/i.test(part) && !/^(left|centre|center|right|wrap)$/i.test(part));
    const width = "width" in change ? change.width : now.width;
    const align = "align" in change ? change.align : now.align;
    const wrap = "wrap" in change ? change.wrap : now.wrap;
    return [name, ...(width ? [String(Math.round(width))] : []), ...(align ? [align] : []), ...(wrap ? ["wrap"] : []), ...kept].join("|");
  }

  //: **Where the caret goes when a picture is selected and a key asks for the
  //: line above or below it** (`dir` -1 or +1; the picture is `text[at, end)`).
  //: A blank line already there takes the caret; a picture that is first or
  //: last in the document, flush against other text, or sharing its line with
  //: text gets an empty line made for it. Returns the one change to apply (or
  //: null) and the caret's offset after it, so the edit is one Undo step.
  function imageCaretPlan(text, at, end, dir) {
    const startOf = (i) => (i <= 0 ? 0 : text.lastIndexOf("\n", i - 1) + 1);
    const lineFrom = startOf(at);
    const found = text.indexOf("\n", end);
    const lineTo = found < 0 ? text.length : found;
    if (dir < 0) {
      if (at > lineFrom) return { change: { from: at, to: at, insert: "\n\n" }, caret: at + 1 };
      if (lineFrom > 0 && startOf(lineFrom - 1) === lineFrom - 1) return { change: null, caret: lineFrom - 1 };
      return { change: { from: lineFrom, to: lineFrom, insert: "\n" }, caret: lineFrom };
    }
    if (end < lineTo) return { change: { from: end, to: end, insert: "\n\n" }, caret: end + 1 };
    if (lineTo >= text.length) return { change: { from: end, to: end, insert: "\n" }, caret: end + 1 };
    const next = text.indexOf("\n", lineTo + 1);
    if ((next < 0 ? text.length : next) === lineTo + 1) return { change: null, caret: lineTo + 1 };
    return { change: { from: lineTo, to: lineTo, insert: "\n" }, caret: lineTo + 1 };
  }

  //: **The range to remove when a selected picture is deleted.** A picture alone
  //: on its line takes its line with it (and one of the blank lines around it,
  //: so the paragraphs on either side stay one blank line apart); a picture in
  //: the middle of a sentence takes only itself.
  function imageDeletePlan(text, at, end) {
    const lineFrom = at <= 0 ? 0 : text.lastIndexOf("\n", at - 1) + 1;
    const found = text.indexOf("\n", end);
    const lineTo = found < 0 ? text.length : found;
    if (at > lineFrom || end < lineTo) return { from: at, to: end };
    if (lineTo >= text.length) return { from: Math.max(0, lineFrom - 1), to: lineTo };
    const blankBefore = lineFrom === 0 || lineFrom === 1 || text[lineFrom - 2] === "\n";
    const blankAfter = text[lineTo + 1] === "\n";
    return { from: lineFrom, to: lineTo + 1 + (blankBefore && blankAfter ? 1 : 0) };
  }

  // IMAGE-LAYOUT-END

  //: **A markdown image's alt text is its caption once it carries options.**
  //: `![A river](/media/river.jpg)` is an image with alt text and stays one;
  //: `![A river|400](/media/river.jpg)` is a figure four hundred pixels wide
  //: captioned "A river", because somebody who writes an option has said this
  //: image is a figure. A wiki embed does not do this and must not: the part
  //: before the first pipe there is a file name, and captioning every embedded
  //: picture `photo.png` is worse than captioning none of them.
  function imageOptionsFromAlt(alt) {
    const text = String(alt == null ? "" : alt);
    const options = imageOptions(text);
    if (text.includes("|") && !options.caption) options.caption = options.name;
    return options;
  }

  //: The preview's half of the same thing. The renderer puts an image's options
  //: in its `alt`, because that is where they are written in the markdown
  //: (`![A river|400|center](/media/river.jpg)`), so reading them back off the
  //: alt is the same information rather than a second parse of the document.
  function imageLayoutRoot(root) {
    if (!root) return;
    for (const img of root.querySelectorAll("img")) {
      const alt = img.getAttribute("alt") || "";
      if (!alt.includes("|")) continue;
      const options = imageOptionsFromAlt(alt);
      img.setAttribute("alt", options.caption || options.name);
      imageApplyOptions(img, options);
    }
  }

  //: **An image's options, applied.** One function for both surfaces: the widget
  //: in Live and the `<img>` the preview's renderer produced, because "300 means
  //: 300 pixels wide" has to mean the same thing in the two views of one
  //: document or the width is a property of the view rather than of the image.
  //:
  //: The width is written through `style.width` rather than an attribute or an
  //: inline `style=`: this app's CSP refuses the attribute (DESIGN.md's note on
  //: a policy silently refusing the work), and the theme's own `max-width: 100%`
  //: still wins on a narrow pane, so an over-wide number cannot break the
  //: column.
  function imageApplyOptions(img, options) {
    if (!img || !options) return img;
    if (options.width) img.style.width = `${options.width}px`;
    if (!options.align && !options.caption) return img;
    const figure = document.createElement("span");
    figure.className = "cm-md-figure";
    if (options.align) figure.classList.add(`cm-md-figure-${options.align}`);
    //: Wrap only means something beside a side: a centred picture has no side for the text to run on.
    if (options.wrap && (options.align === "left" || options.align === "right")) figure.classList.add("cm-md-figure-wrap");
    if (img.parentNode) img.replaceWith(figure);
    figure.appendChild(img);
    if (options.caption) {
      const caption = document.createElement("span");
      caption.className = "cm-md-caption";
      caption.textContent = options.caption;
      figure.appendChild(caption);
    }
    return figure;
  }

  //: The picture's handles and menu (decision 8). One control for
  //: every surface: `host.write(change)` is the only thing that differs (the
  //: Live editor rewrites its own text, a note card or the timeline's note view
  //: saves the note), and `host.widest()` is the column the picture may fill.
  //: The lower right handle is a slider to a screen reader and to the keys (the
  //: arrows, 10px; with Shift, 50px) and a drag to the hand; the other three
  //: corners are the hand's alone (the same size is one key away), and every
  //: drag keeps the ratio because only the width is ever stored. A drag is held
  //: to between 40px and the column. `host.resize === false` leaves the handles
  //: off a thumbnail, which has a fixed size by design; the menu stays. Returns
  //: both controls (`{ align, grip }`, the grip null on a thumbnail), so a
  //: surface can give the keys back to the one that had them after its write
  //: redraws the picture (WCAG 2.4.3). The menu hands its button back as the
  //: focus's home, not the invisible point it opens at.
  const IMAGE_MIN = 40;
  const IMAGE_SMALL = 200;
  const IMAGE_MEDIUM = 400;

  //: **The picture's menu: one function returning its rows**, used by the
  //: button on the frame and by a right-click on the picture, so a row added
  //: here is in both. `host` is what `imageWireEdit` was given; `options` is
  //: the picture's own (`imageOptions`), so the chosen rows are marked.
  function imagePictureMenuItems(host, options) {
    const row = (label, title, change, current, group) => ({ label, title, current, group, run: () => host.write(change, "align") });
    const items = [];
    if (host.resize !== false) {
      const full = host.widest();
      items.push(
        row("ph:arrows-in Small", "200 pixels wide", { width: IMAGE_SMALL }, options.width === IMAGE_SMALL, "size"),
        row("ph:image-square Medium", "400 pixels wide", { width: IMAGE_MEDIUM }, options.width === IMAGE_MEDIUM, "size"),
        row("ph:arrows-out-line-horizontal Full width", "As wide as the column", { width: full }, options.width === full, "size"),
        row("ph:image Original size", "The size it was saved at", { width: null }, !options.width, "size")
      );
    }
    items.push(
      row("ph:text-align-left Left", "On the left, text below it", { align: "left" }, options.align === "left", "align"),
      row("ph:text-align-center Centre", "In the middle of the column", { align: "center", wrap: null }, options.align === "center", "align"),
      row("ph:text-align-right Right", "On the right", { align: "right" }, options.align === "right", "align"),
      row("ph:text-align-justify Inline", "In the line, as written", { align: null, wrap: null }, !options.align, "align"),
      row(
        "ph:text-indent Wrap text",
        "Text runs beside it instead of below it",
        options.wrap ? { wrap: null } : { align: options.align === "right" ? "right" : "left", wrap: true },
        options.wrap,
        "wrap"
      )
    );
    return items;
  }

  //: The handles on a picture's four corners. Dragging one changes the width by
  //: the pointer's horizontal travel (twice it for a centred picture, which
  //: grows from its middle, so the corner stays under the pointer); `side` is
  //: +1 for a right corner and -1 for a left one.
  function imageWireHandles(frame, options, host) {
    const shown = () => Math.round(frame.getBoundingClientRect().width);
    const drag = (handle, side) =>
      handle.addEventListener("pointerdown", (event) => {
        event.preventDefault();
        event.stopPropagation();
        handle.setPointerCapture?.(event.pointerId);
        frame.focus?.({ preventScroll: true });
        const startX = event.clientX;
        const start = shown();
        const max = host.widest();
        const factor = side * (options.align === "center" ? 2 : 1);
        let width = start;
        frame.classList.add("is-resizing");
        const move = (e) => {
          width = Math.max(IMAGE_MIN, Math.min(max, Math.round(start + factor * (e.clientX - startX))));
          frame.style.width = `${width}px`;
          frame.dataset.sized = "1";
        };
        const up = () => {
          handle.removeEventListener("pointermove", move);
          handle.removeEventListener("pointerup", up);
          handle.removeEventListener("pointercancel", up);
          frame.classList.remove("is-resizing");
          if (width !== start) host.write({ width }, "frame");
        };
        handle.addEventListener("pointermove", move);
        handle.addEventListener("pointerup", up);
        handle.addEventListener("pointercancel", up);
      });
    const grip = document.createElement("span");
    grip.className = "cm-md-image-grip";
    grip.tabIndex = 0;
    grip.setAttribute("role", "slider");
    grip.setAttribute("aria-label", "Picture width");
    grip.title = "Drag to resize the picture, or use the arrow keys. A note card shows it the same size whatever the width.";
    frame.appendChild(grip);
    drag(grip, 1);
    for (const [corner, side] of [["bl", -1], ["tr", 1], ["tl", -1]]) {
      const handle = document.createElement("span");
      handle.className = `cm-md-image-grip cm-md-image-grip-${corner}`;
      handle.setAttribute("aria-hidden", "true");
      frame.appendChild(handle);
      drag(handle, side);
    }
    const setValue = () => {
      grip.setAttribute("aria-valuemin", String(IMAGE_MIN));
      grip.setAttribute("aria-valuemax", String(host.widest()));
      grip.setAttribute("aria-valuenow", String(options.width || shown() || IMAGE_MIN));
      grip.setAttribute("aria-valuetext", `${options.width || shown()} pixels wide`);
    };
    requestAnimationFrame(setValue);
    grip.addEventListener("keydown", (event) => {
      const step = event.shiftKey ? 50 : 10;
      const now = options.width || shown();
      const keys = { ArrowRight: now + step, ArrowUp: now + step, ArrowLeft: now - step, ArrowDown: now - step, Home: IMAGE_MIN, End: host.widest(), Delete: 0, Backspace: 0 };
      if (!(event.key in keys)) return;
      event.preventDefault();
      event.stopPropagation();
      const next = keys[event.key];
      host.write({ width: next ? Math.max(IMAGE_MIN, Math.min(host.widest(), next)) : null }, "grip");
    });
    return grip;
  }

  function imageWireEdit(frame, options, host) {
    const align = document.createElement("button");
    align.type = "button";
    align.className = "ghost icon-only small cm-md-image-align";
    align.setAttribute("aria-label", "Picture size and alignment");
    align.title = "Picture size and alignment";
    const glyph = document.createElement("i");
    glyph.className = `ph ph-text-align-${options.align || "left"}`;
    glyph.setAttribute("aria-hidden", "true");
    align.appendChild(glyph);
    frame.appendChild(align);
    align.addEventListener("mousedown", (event) => event.preventDefault());
    const openAt = (x, y, home) => openMenuAtPoint(imagePictureMenuItems(host, options), "Picture size and alignment", x, y, home);
    align.addEventListener("click", (event) => {
      event.stopPropagation();
      const box = align.getBoundingClientRect();
      openAt(box.right - 8, box.bottom + 4, align);
    });
    //: A right-click on the picture, or a hold on a screen with no second button, is the same menu at the pointer (the surface asks for it: a note card keeps the browser's own).
    if (host.rightClick) {
      frame.addEventListener("contextmenu", (event) => {
        if (event.target.closest?.(".cm-md-image-grip")) return;
        event.preventDefault();
        event.stopPropagation();
        openAt(event.clientX, event.clientY, frame.tabIndex >= 0 ? frame : align);
      });
      wireLongPress(frame, (_event, point) => openAt(point.x, point.y, frame.tabIndex >= 0 ? frame : align));
    }
    if (host.resize === false) return { align, grip: null };
    return { align, grip: imageWireHandles(frame, options, host) };
  }

  //: **A note's picture, laid out**: the hook notes-list.js calls after it has
  //: put an inline picture in the page (`window.imageLayout?.(img)`, so a
  //: picture drawn before this file has loaded is plain, and the sweep at the
  //: bottom lays it out on arrival). The picture is framed where it stands: its
  //: alt text is read for a width, an alignment and a caption, and kept whole
  //: on the picture (`data-alt`) for the write back. A plain picture is framed
  //: too, so the first hover can give it the grip and menu without moving
  //: anything. A thumbnail (the card's `.thumb-wrap`, with its remove button)
  //: keeps its size, since a card is a list of glances: it takes the alignment
  //: and the caption but not the width.
  function imageLayout(img) {
    if (img.dataset.alt !== undefined) return;
    const alt = img.getAttribute("alt") || "";
    const node = img.closest(".thumb-wrap") || img;
    const parent = node.parentNode;
    if (!parent) return;
    const next = node.nextSibling;
    const options = imageOptionsFromAlt(alt);
    img.alt = options.caption || options.name;
    img.dataset.alt = alt;
    let frame = node;
    if (node === img) {
      frame = document.createElement("span");
      frame.className = "cm-md-image-frame md-picture";
      frame.appendChild(img);
      if (options.width) frame.dataset.sized = "1";
    } else {
      options.width = null;
    }
    const laid = imageApplyOptions(frame, options);
    if (laid.parentNode !== parent) parent.insertBefore(laid, next);
    //: Only a note's own view (a card, the timeline's note view) says a caption; a chat answer keeps its pictures plain. Once the card is in the page.
    if (node === img) queueMicrotask(() => imageEditTarget(img) && imageLayout.caption(frame, img.getAttribute("src")));
    //: A finger has no hover: the controls are drawn (and reachable) from the start.
    if (window.matchMedia?.("(pointer: coarse)").matches) queueMicrotask(() => imageWirePicture(img));
  }

  //: **A video in a document** (L-documents-68): `![name](/media/x.mp4)` is a player, not a picture. Methods of `imageLayout`
  //: like the caption below, since the shared scope's name count has no slack. The `<video>` asks the server for its first
  //: bytes only (`preload="metadata"`), is served from this origin (`media-src 'self'`), and seeks by Range. The name line is
  //: hidden on screen and is what a print or an export keeps in the video's place (09-editor.css, `docExportClean.figures`).
  imageLayout.isVideo = (url) => /\.(?:mp4|webm)(?:[?#]|$)/i.test(String(url || ""));
  imageLayout.video = function (url, alt) {
    const name = String(alt || "").split("|")[0].trim() || decodeURIComponent(String(url).split(/[?#]/)[0].split("/").pop());
    const box = document.createElement("span");
    box.className = "doc-video";
    const player = document.createElement("video");
    player.controls = true;
    player.preload = "metadata";
    player.src = mediaSrc(url);
    player.setAttribute("aria-label", `Video: ${name}`);
    const line = document.createElement("span");
    line.className = "doc-video-name";
    line.textContent = `Video: ${name}`;
    box.append(player, line);
    return box;
  };

  //: **A saved picture's caption as one muted line under it** (owner-1026b K18: the board's Show caption pref,
  //: `wb-show-captions`, drawn the same under a note's own pictures in a note card and in a graph popup). Methods of
  //: `imageLayout`, not globals of their own: the shared scope is counted. Only a `/media/` picture has a caption (an
  //: attachment, `/files/{id}`, has none, so it draws nothing). It is asked of `GET /media/meta/{name}` once per
  //: picture; an empty answer (not captioned yet) is forgotten so the next paint asks again. `textContent` only.
  imageLayout.captions = new Map();
  imageLayout.caption = function (frame, src) {
    const name = /\/media\/([^/?#]+)/.exec(String(src || ""))?.[1];
    const show = prefs.get("wb-show-captions", null) === "1";
    const typed = frame.closest(".cm-md-figure")?.querySelector(".cm-md-caption");
    const draw = (text) => {
      let line = frame.querySelector(":scope > .md-picture-caption");
      if (!text) {
        line?.remove();
        frame.classList.remove("has-caption");
        return;
      }
      if (!line) {
        line = document.createElement("span");
        line.className = "md-picture-caption";
        frame.append(line);
      }
      if (line.textContent !== text) line.textContent = text;
      frame.classList.add("has-caption");
    };
    if (!show || !name || typed) return draw("");
    if (!imageLayout.captions.has(name)) {
      const asked = apiJson(`/media/meta/${encodeURIComponent(name)}`, { headers: authHeaders() })
        .then((meta) => meta?.caption || "")
        .catch(() => "");
      imageLayout.captions.set(name, asked);
      asked.then((text) => text || imageLayout.captions.delete(name));
    }
    imageLayout.captions.get(name).then((text) => draw(prefs.get("wb-show-captions", null) === "1" ? text : ""));
  };
  //: Every framed picture on the page again, after the pref turns (the board's Format panel, a graph popup's menu).
  imageLayout.paintCaptions = function () {
    for (const frame of document.querySelectorAll(".cm-md-image-frame")) {
      const img = frame.querySelector(":scope > img");
      if (img && (frame.closest("#graph-popup") || imageEditTarget(img))) imageLayout.caption(frame, img.getAttribute("src"));
    }
  };

  //: Where a picture's note is, when the surface lets a picture be edited in
  //: place: a note card in the Notes list, and the timeline's note view (which
  //: marks its body). Anything else (chat, a reply, the bin's reader) is read
  //: only and gets no control.
  function imageEditTarget(img) {
    const marked = img.closest("[data-image-edit]");
    if (marked) return { id: marked.dataset.imageEdit, root: marked };
    const card = img.closest(".entry-content")?.closest("li[data-id]");
    return card ? { id: card.dataset.id, root: card } : null;
  }

  //: The note's text with this picture's markdown replaced, saved the way
  //: every other note edit is saved: one PUT, one undo step, the card drawn
  //: again. The markdown is looked up in the note's current text, not trusted
  //: from the page, so an edit made elsewhere in the meantime is not lost; a
  //: picture that has moved on says so rather than writing over it.
  async function imageSaveNote(img, id, change) {
    const src = img.getAttribute("src") || "";
    const raw = `![${img.dataset.alt}](${src})`;
    const next = `![${imageAltWith(img.dataset.alt, change)}](${src})`;
    if (next === raw) return false;
    try {
      const entry = await apiJson(`/entries/${id}`);
      if (!entry.content.includes(raw)) {
        toast("That picture has changed in the note. Open the note to change it.", "info");
        return false;
      }
      const content = entry.content.replace(raw, () => next);
      await apiJson(`/entries/${id}`, { method: "PUT", body: JSON.stringify({ content }) });
      pushEntryPutUndo(id, "Changed a picture", { content: entry.content }, { content });
      await refreshEntries([id]);
      return content;
    } catch (error) {
      toast(error.message || voiceLine("failed", "change the picture"), true);
      return false;
    }
  }

  //: **A picture's control is added once, and before the pointer arrives.** A
  //: hover (the mouse), a focus anywhere in the card (the keyboard: the Guide
  //: promises the arrow keys, and a control that exists only after a pointer has
  //: passed is out of reach of both the keys and a finger), and, on a touch
  //: screen, as soon as the picture is laid out. The timeline's note view is
  //: not a card, so it marks its body (`data-image-edit`) and hands it an
  //: `imageEditAfter` to draw itself again with the saved text.
  function imageWirePicture(img) {
    if (!img || img.dataset.editWired || img.dataset.alt === undefined) return;
    const target = imageEditTarget(img);
    const frame = img.closest(".cm-md-image-frame, .thumb-wrap");
    if (!target || !frame) return;
    img.dataset.editWired = "1";
    const options = imageOptionsFromAlt(img.dataset.alt);
    const thumb = frame.classList.contains("thumb-wrap");
    imageWireEdit(frame, options, {
      resize: !thumb,
      widest: () => Math.max(IMAGE_MIN, Math.floor((target.root.querySelector(".entry-content") || target.root).getBoundingClientRect().width - 16)),
      write: async (change, kind) => {
        //: Which picture of the note this is, and whether the keys were on its
        //: grip or its align button, read before the save redraws both.
        const at = [...target.root.querySelectorAll("img[data-alt]")].indexOf(img);
        const held = kind && frame.contains(document.activeElement) ? kind : null;
        const content = await imageSaveNote(img, target.id, change);
        if (content === false) return;
        if (target.root.imageEditAfter) target.root.imageEditAfter(content);
        if (held) imageRefocus(target.id, target.root.dataset.imageEdit !== undefined, at, held);
      },
    });
  }

  //: The control that had the keys, found again on the redrawn picture: the card
  //: or the note view is looked up afresh (the save replaced them), and a
  //: thumbnail, which has no grip, hands its align button the keys instead.
  function imageRefocus(id, marked, at, held) {
    const root = marked ? document.querySelector(`[data-image-edit="${id}"]`) : noteRowFor(id) || document.querySelector(`li[data-id="${id}"]`);
    const img = root?.querySelectorAll("img[data-alt]")[at];
    if (!img) return;
    imageWirePicture(img);
    const frame = img.closest(".cm-md-image-frame, .thumb-wrap");
    const control = (held === "grip" && frame?.querySelector(".cm-md-image-grip")) || frame?.querySelector(".cm-md-image-align");
    control?.focus({ preventScroll: true });
  }

  //: Every picture under a card or a note view, wired (the timeline calls this
  //: after it draws its body; the card's focus does through `imageFocusEdit`).
  function imageWireAll(root) {
    for (const img of root.querySelectorAll("img[data-alt]:not([data-edit-wired])")) imageWirePicture(img);
  }

  function imageHoverEdit(event) {
    imageWirePicture(event.target instanceof Element ? event.target.closest("img[data-alt]") : null);
  }

  function imageFocusEdit(event) {
    const card = event.target instanceof Element ? event.target.closest("li[data-id]") : null;
    if (card) imageWireAll(card);
  }

  document.addEventListener("pointerover", imageHoverEdit);
  document.addEventListener("focusin", imageFocusEdit);

  //: Pictures drawn before this file arrived (the first seconds of a session, a
  //: connection saving data) are plain; lay them out now.
  for (const img of document.querySelectorAll(".entry-inline-image, .attachment-thumb")) imageLayout(img);
  //: The two plans are methods, not globals: the shared scope's name count has no slack.
  imageLayout.caretPlan = imageCaretPlan;
  imageLayout.deletePlan = imageDeletePlan;
  Object.assign(window, { IMAGE_MIN, imageAltWith, imageApplyOptions, imageLayout, imageLayoutRoot, imageOptions, imageOptionsFromAlt, imageRefocus, imageWireAll, imageWireEdit });
})();
