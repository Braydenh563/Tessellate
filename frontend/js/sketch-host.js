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
    toast: (message, isError = false) => toast(message, isError),
    toastAction: (message, label, run) => toastAction(message, label, run),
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
    singleKeys: () => singleKeysOn(),
    close: hideSketchOverlay,
  };

  //: The app's host, or the app's host with a caller's own parts over it. One object for one caller: the pad builds
  //: itself again when the host it is given changes.
  const made = new WeakMap();
  parts.host = function sketchHost(own) {
    if (!own) return APP;
    if (!made.has(own)) made.set(own, { ...APP, ...own });
    return made.get(own);
  };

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
    const stamp = new Date().toISOString().slice(0, 19).replace(/[:T]/g, "-");
    const form = new FormData();
    form.append("file", blob, `sketch-${stamp}.png`);
    const uploaded = await apiJson("/media/upload", {
      method: "POST",
      headers: authHeaders(),
      body: form,
    });
    // The caption stays the note's own first line, it is what the person
    // typed and what the note is called. The image follows it.
    const entry = await apiJson("/entries", {
      method: "POST",
      body: JSON.stringify({
        content: `${caption}\n\n![${caption}](${uploaded.url})`,
        category: "Sketches",
      }),
    });
    if (!entry?.id) throw new Error("Couldn't save the sketch note.");
    // The pad closes right after this returns (`overlayReturnFocus` is still its opener); `focusOpener` waits for that.
    announceSavedNote(entry, "", { message: "Sketch saved to your notebook.", undoLabel: "Saved a sketch", opener: overlayReturnFocus });
    loadEntries().catch(() => {});
  }
})();
