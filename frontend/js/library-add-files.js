// library-add-files.js: the one way a file goes into the Library (L-general-3342, 3344). Its Upload button, Create,
// the command palette, a drop anywhere and a paste on the page all come here, so each takes the same kinds and each
// says where the file went. A picture lands under Images, a PDF or a video under Files; anything else that holds
// words becomes a document.

(() => {
  //: What `/media/upload` answers for: the kinds it stores, and the pictures it refuses with its own words (a phone's
  //: HEIC, a scanner's TIFF), which would otherwise be read as a document's text.
  const NOT_PICTURE = /\.(pdf|mp4|webm)$/i;
  const isKept = (file) => isPictureName(file.name) || NOT_PICTURE.test(file.name);
  const NAMES = { images: "Images", files: "Files" };

  const landsIn = (file) => (NOT_PICTURE.test(file.name) ? "files" : "images");
  const subtab = (where) => document.getElementById(`library-subtab-${where}`);
  const onScreen = () => !document.getElementById("tab-library")?.classList.contains("hidden");
  const showing = (where) => onScreen() && subtab(where)?.getAttribute("aria-selected") === "true";

  async function show(where) {
    await switchTab("library");
    subtab(where)?.click();
  }

  //: "Added “lease.pdf” to your Library, under Files." or "Added 3 files to your Library: 2 under Images, 1 under Files."
  function words(landed) {
    const places = Object.keys(NAMES).filter((where) => landed[where].length);
    const all = places.flatMap((where) => landed[where]);
    const what = all.length === 1 ? `“${all[0]}”` : `${all.length} files`;
    const under = places.length === 1 ? `, under ${NAMES[places[0]]}` : `: ${places.map((where) => `${landed[where].length} under ${NAMES[where]}`).join(", ")}`;
    return `Added ${what} to your Library${under}.`;
  }

  function say(landed, open) {
    const places = Object.keys(NAMES).filter((where) => landed[where].length);
    //: The place not on screen is the one to be taken to.
    const where = places.find((one) => !showing(one));
    if (!where || open) return toast(words(landed));
    toastAction(words(landed), "Show", () => show(where), { go: { tab: "library", media: where } });
  }

  //: Both lists it can be in, once the Library has been opened.
  async function redraw() {
    if (!onScreen() || !(await ensureModule("libraryList"))) return;
    renderLibraryImagesGallery();
    await loadLibrary();
  }

  //: `open` goes to the tab that holds the file once it is there, for a file picked with no list on screen.
  async function addLibraryFiles(files, { open = false } = {}) {
    const landed = { images: [], files: [] };
    const made = [];
    for (const file of files.filter(isKept)) {
      const form = new FormData();
      form.append("file", file);
      //: The upload is the commit: nothing is staged, so its text and description are read from now on
      //: (routes_files.py, `upload_media`).
      form.append("direct", "true");
      try {
        //: `api.upload` sends the space being worked in, which the new row takes; a refusal throws the server's sentence.
        made.push(await (await heldFilesKeep("uploads", file, () => api.upload("/media/upload", form))).json().catch(() => null));
        landed[landsIn(file)].push(file.name);
      } catch (error) {
        //: Refused, it would be again; not reached, the file is held (held-files.js) and one press sends it.
        if (error.status && error.status < 500) toast(`${file.name}: ${error.message}`, "info");
        else toastAction(`${file.name}: ${error.message}`, "Try again", () => addLibraryFiles([file], { open }), { sticky: true });
      }
    }
    const all = [...landed.images, ...landed.files];
    pushUploadUndo(`Added ${all.length === 1 ? `“${all[0]}”` : `${all.length} files`}`, "/media", made, redraw);
    const where = landed.images.length ? "images" : landed.files.length ? "files" : "";
    if (where) {
      if (open) await show(where);
      say(landed, open);
      redraw();
    }
    const written = files.filter((one) => !isKept(one));
    if (written.length) {
      await ensureModule("libraryList");
      await importLibraryDocuments(written);
    }
  }

  //: The file picker, from a page that has no list of files on it (Create, the palette).
  addLibraryFiles.pick = () => {
    const input = document.createElement("input");
    input.type = "file";
    input.multiple = true;
    input.addEventListener("change", () => addLibraryFiles([...input.files], { open: true }));
    input.click();
  };

  //: **A picture pasted on the Library is added to it** (L-general-3344: it did nothing and said nothing). Only what
  //: nothing else took: a box, a dialog and the page reader each have a paste of their own, and words on the clipboard
  //: beside a picture (a copied table) are not a picture to add.
  document.addEventListener("paste", (event) => {
    if (event.defaultPrevented || !onScreen() || event.clipboardData?.getData("text/plain")) return;
    if (document.querySelector("#lock-overlay:not(.hidden), #ocr-workspace:not(.hidden), .lightbox, dialog[open]")) return;
    if (event.target.closest?.("input, textarea, select, [contenteditable='true'], .cm-editor, [role='dialog']")) return;
    const files = [...(event.clipboardData?.files || [])];
    if (!files.length) return;
    event.preventDefault();
    addLibraryFiles(files);
  });

  Object.assign(window, { addLibraryFiles });
})();
