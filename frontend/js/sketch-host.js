// sketch-host.js: what the app does for the quick sketch (sketch-pad.js), handed to it as one object: save a sketch as a
// note, the toast and confirm dialogs, the stored settings, the menu and help recipes, the highlighter's table. The pad
// calls nothing of the app by name, so tools/sketch-standalone/ runs it without this file. Part of the `sketchPad`
// bundle (lazy-entries.js); media.js keeps only the door.

(() => {
  "use strict";
  const parts = (window.SketchParts = window.SketchParts || {});

  const APP = {
    title: "Quick sketch",
    save: saveSketch,
    download: downloadSketch,
    toast: (message, isError = false) => toast(message, isError),
    toastAction: (message, label, run) => toastAction(message, label, run),
    onResize: (job) => onViewportResize(job),
    confirm: (message, options) => confirmDialog(message, options),
    prefs: {
      get: (key, fallback) => prefs.json(`sketch-pad-${key}`, fallback),
      set: (key, value) => prefs.setJSON(`sketch-pad-${key}`, value),
    },
    highlighter: HIGHLIGHTER_STYLE,
    //: The brush's smoothing library (5 KB, in the bundle); without it the brush draws the plain way.
    getStroke: window.perfectFreehand?.getStroke,
    menu: (items, label) => kebabMenu(items, label),
    contextMenu: (items, label, x, y, returnFocus) => openMenuAtPoint(items, label, x, y, returnFocus),
    wireHelp: (button, panel) => wireHelpPopover(button, panel),
    scrollRow: (row) => edgeFadeWire(row),
    singleKeys: () => singleKeysOn(),
    more: [{ label: "Open on a board", run: openOnBoard }],
    close: hideSketchOverlay,
    //: The page while it is not saved, sealed on this device (held-files.js): a reload or a crash gives it back.
    hold: {
      keep: async (text) => (await ensureModule("heldFiles")) && heldFilesKeep.sketch.keep(text && new File([text], "Your sketch", { type: "application/json" })),
      take: async () => (await ensureModule("heldFiles")) && (await heldFilesKeep.sketch.take())?.text(),
    },
  };

  //: The app's host, or the app's host with a caller's own parts over it. One object for one caller: the pad builds
  //: itself again when the host it is given changes.
  const made = new WeakMap();
  parts.host = function sketchHost(own) {
    if (!own) return APP;
    //: A sketch for one place is kept like any other, but only the plain pad takes one back.
    if (!made.has(own)) made.set(own, { ...APP, hold: { ...APP.hold, take: null }, ...own });
    return made.get(own);
  };

  //: The picture as a form for `/media/upload`: the caller sends it, beside the step that Undo takes back.
  parts.pictureForm = (blob) => {
    const stamp = new Date().toISOString().slice(0, 19).replace(/[:T]/g, "-");
    const form = new FormData();
    form.append("file", blob, `sketch-${stamp}.png`);
    return form;
  };

  //: The host for a picture already in a note (image-layout.js `draw`): Save puts the new picture where the old one is.
  //: `put(blob)` is false when the note was left as it was.
  parts.inNote = (put) => ({
    title: "Draw on a picture",
    saveLabel: "Save to the note",
    saveTitle: "Put this picture in the note in place of the one there",
    captionHint: null,
    more: [],
    save: async (blob) => {
      if (!(await put(blob))) throw new Error("The note was not changed. Download the sketch to keep it.");
      toast(voiceLine("done", "Saved to the note. Undo puts the earlier picture back"));
    },
  });

  //: The sketch as a file: under its caption's first line when it has one, on its own paper; the picture alone when not.
  async function downloadSketch(blob, caption) {
    if (!(await ensureModule("pictureFrame"))) return toast("The part that saves files could not be loaded.", true, { action: ["Try again", () => downloadSketch(blob, caption)] });
    const title = noteNamePlain(caption || "", 100) || "";
    const { name, canvasPng } = saveFile.picture;
    return saveFile(name(title, "png", "Sketch"), title ? await canvasPng(await canvasOf(blob), { title }, 2) : blob);
  }

  async function canvasOf(blob) {
    const bitmap = await createImageBitmap(blob);
    const canvas = Object.assign(document.createElement("canvas"), { width: bitmap.width, height: bitmap.height });
    canvas.getContext("2d").drawImage(bitmap, 0, 0);
    return canvas;
  }

  //: Open on a board: each mark an item of the board's own, on a new board, to carry on there (whiteboard-boards.js
  //: `wbBoardWith`). The pad stays open with the sketch in it when that does not happen.
  async function openOnBoard(sketch) {
    if (!sketch.doc.ops.length && !sketch.doc.under) return toast("Draw something first.");
    try {
      const items = parts.ink.boardItems(sketch.doc, sketch.highlighter);
      if (!(await ensureModule("boards"))) throw new Error(voiceLine("failed", "open the boards"));
      for (const item of items.filter((i) => i.pic)) {
        const blob = await new Promise((resolve) => item.pic.toBlob(resolve, "image/png"));
        item.object.data.url = await wbInstances.outbox.upload(new File([blob], "sketch-picture.png", { type: "image/png" }));
      }
      const name = noteNamePlain(sketch.caption, 100) || `Sketch: ${new Date().toLocaleDateString()}`;
      return (await wbBoardWith(name, items)) && sketch.saved();
    } catch (error) {
      return toast(error.message || voiceLine("failed", "open the sketch on a board"), true);
    }
  }

  //: The pad hands over the finished picture (paper, picture and ink as one
  //: PNG) and the caption; a throw shows its message in the pad's status line.
  async function saveSketch(blob, caption) {
    // **Through `/media/upload`, not `/entries/{id}/files`.** A sketch used
    // to be saved as an *attachment*, which is a different table and a
    // different pipeline: attachments are files hanging off a note, and only
    // `MediaUpload` rows are captioned, OCR'd, read by a vision model, or
    // listed in the Library's gallery. So a drawing was the one image in this
    // app that none of that ever touched, reported directly: "add captioning
    // and vision and ocr for sketches the user draws and saves as well".
    //
    // Uploading first and referencing the result in the note's markdown is
    // exactly what dropping an image into the note editor already does, so
    // this is now the same path rather than a second one: the picture appears
    // inline in the note, in the gallery, and in `media_process`'s queue.
    const uploaded = await apiJson("/media/upload", { method: "POST", headers: authHeaders(), body: parts.pictureForm(blob) });
    // The first line is what the note is called, and the picture follows it;
    // whatever else was written stands below the picture (the owner,
    // 2026-12-23: "I want to write out a proper note below the sketch").
    // The picture's own words are one line, without the brackets that end them.
    const [, first, below] = caption.trim().match(/^(.*)([^]*)$/);
    const alt = first.replace(/[[\]\\]/g, "").trim().slice(0, 200);
    const entry = await apiJson("/entries", {
      method: "POST",
      body: JSON.stringify({
        content: `${first}\n\n![${alt}](${uploaded.url})${below && `\n\n${below.trim()}`}`,
        category: "Sketches",
      }),
    });
    if (!entry?.id) throw new Error("Couldn't save the sketch note.");
    // The pad closes right after this returns (`overlayReturnFocus` is still its opener); `focusOpener` waits for that.
    announceSavedNote(entry, "", { message: "Sketch saved to your notebook.", undoLabel: "Saved a sketch", opener: overlayReturnFocus });
    refreshEntries([entry.id]).catch(() => {});
  }
})();
