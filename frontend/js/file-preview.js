// file-preview.js: the file pointed at, shown beside the Library's Files list in a wide window (DESIGN.md, "A wide list
// of things to look into"): its first page, its words, where it is used. A press on a row still opens the reader, as the
// owner asked; the pane follows the row that has the keyboard, or that the pointer rests on. Everything it says is on
// the row's own record (`libraryImagesCache`); only the page picture is asked for. Lazy (`LAZY_MODULES.filePreview`).

(() => {
  const grid = $("library-images-grid");
  if (!grid) return;
  const REST_MS = 250;
  const { act, part, line } = sidePane;
  let files = [];

  function headOf(image, open) {
    const head = document.createElement("div");
    head.className = "file-pane-head";
    const name = document.createElement("h3");
    name.textContent = pictureName(image);
    const acts = document.createElement("div");
    acts.className = "file-pane-acts";
    acts.append(act("ph:arrow-square-out Open", "Open this file in the reader", open));
    const words = mediaReading(image);
    if (words) {
      acts.append(act("ph:copy Copy text", "Copy the words read from this file", async () => {
        if (await copyToClipboard(words)) toast(voiceLine("done", "Copied"));
      }));
    }
    head.append(name, fileMetaLine(image, image.created_at ? `Added ${relativeTime(image.created_at)}` : ""), acts);
    return head;
  }

  function pageOf(image, open) {
    if (!image.has_pages) return null;
    const page = act("", "Open this file in the reader", open);
    page.classList.add("file-pane-page");
    const picture = document.createElement("img");
    picture.alt = `First page of ${pictureName(image)}`;
    picture.addEventListener("error", () => page.remove(), { once: true });
    const stored = encodeURIComponent((image.url || "").split("/").pop());
    picture.src = mediaSrc(image._isAttachment ? `/files/${image.id}/pdf-page/0` : `/media/pdf-page/${stored}/0`);
    page.replaceChildren(picture);
    return page;
  }

  function wordsOf(image) {
    const box = document.createElement("div");
    box.className = "file-pane-words";
    if (image.caption) box.append(part("About it", line(image.caption, "")));
    const uses = Array.isArray(image.used_by) ? image.used_by : [];
    const { icon, open: goTo } = filterLibraryImagesGallery.use;
    box.append(
      uses.length
        ? part("Used in", ...uses.map((use) => act(`${icon(use)} ${use.label}`, `Open the ${use.kind} this file is used in`, () => goTo(use))))
        : part("Used in", line(image.usage_incomplete ? "A locked note could not be checked." : "Nothing yet."))
    );
    //: The text comes last: it can be any length.
    const words = mediaReading(image);
    box.append(
      words
        ? part("Text", line(words, "file-pane-text"))
        : part("Text", line("Not read yet.")) //: the row offers the read, once (L-ui-modernisation-3255)
    );
    return box;
  }

  const refOf = (image) => `${image._isAttachment ? "file" : "upload"}:${image.id}`;
  const pane = sidePane({
    after: grid,
    rows: grid,
    id: "library-file-pane",
    label: "Preview of the file",
    wide: "(min-width: 1100px) and (hover: hover)",
    refOf,
    refAt: (node) => node.closest(".library-image-tile")?.dataset.obj,
    rowOf: (ref) => grid.querySelector(`:scope > [data-obj="${ref}"]`),
    sig: (image) => [image.original_name, image.caption, mediaReading(image), image.used_by],
    draw: (image) => {
      const open = () => openOcrWorkspace(image, files);
      const body = document.createElement("div");
      body.className = "file-pane-body";
      body.append(...[pageOf(image, open), wordsOf(image)].filter(Boolean));
      return [headOf(image, open), body];
    },
  });

  function drawn(images) {
    files = images;
    applyLibraryMediaView.pane.drawn = true;
    applyLibraryMediaView.pane(grid, true); // its outline goes
    pane.drawn(images, libraryMediaKind === "files");
  }

  function point(target) {
    const image = pane.isOpen() && pane.find(target.closest?.(".library-image-tile")?.dataset.obj);
    if (image) pane.show(image);
  }

  let resting = 0;
  grid.addEventListener("pointerover", (event) => {
    clearTimeout(resting);
    resting = setTimeout(() => point(event.target), REST_MS);
  });
  grid.addEventListener("pointerleave", () => clearTimeout(resting));
  grid.addEventListener("focusin", () => clearTimeout(resting));

  filterLibraryImagesGallery.drawn = drawn;
  if (filterLibraryImagesGallery.listed) drawn(filterLibraryImagesGallery.listed);
})();
