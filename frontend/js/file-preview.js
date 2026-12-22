// file-preview.js: the file pointed at, shown beside the Library's Files list in a wide window (DESIGN.md, "A wide list
// of things to look into"): its first page, its words, where it is used. A press on a row still opens the reader, as the
// owner asked; the pane follows the row that has the keyboard, or that the pointer rests on. Everything it says is on
// the row's own record (`libraryImagesCache`); only the page picture is asked for. Lazy (`LAZY_MODULES.filePreview`).

(() => {
  const grid = $("library-images-grid");
  if (!grid) return;
  const wide = matchMedia("(min-width: 1100px) and (hover: hover)");
  const REST_MS = 250;
  const pane = document.createElement("aside");
  pane.className = "file-pane hidden";
  pane.id = "library-file-pane";
  pane.setAttribute("aria-label", "Preview of the file");
  grid.after(pane);
  let shown = "";
  let files = [];

  const refOf = (image) => `${image._isAttachment ? "file" : "upload"}:${image.id}`;
  const rowOf = (ref) => grid.querySelector(`:scope > [data-obj="${ref}"]`);

  function act(label, title, run) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "ghost small";
    setLabel(button, label);
    button.title = title;
    button.addEventListener("click", run);
    return button;
  }

  function part(name, ...children) {
    const section = document.createElement("section");
    const head = document.createElement("h4");
    head.textContent = name;
    section.append(head, ...children);
    return section;
  }

  const line = (text, className = "muted") => Object.assign(document.createElement("p"), { className, textContent: text });

  function headOf(image, open) {
    const head = document.createElement("div");
    head.className = "file-pane-head";
    const name = document.createElement("h3");
    name.textContent = image.original_name || "Untitled file";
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
    picture.alt = `First page of ${image.original_name || "this file"}`;
    picture.addEventListener("error", () => page.remove(), { once: true });
    const stored = encodeURIComponent((image.url || "").split("/").pop());
    picture.src = mediaSrc(image._isAttachment ? `/files/${image.id}/pdf-page/0` : `/media/pdf-page/${stored}/0`);
    page.replaceChildren(picture);
    return page;
  }

  function wordsOf(image, open) {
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
        : part("Text", line("Not read yet."), act("ph:scan Read this", "Open the reader and transcribe it", open))
    );
    return box;
  }

  function show(image) {
    const ref = refOf(image);
    for (const row of grid.querySelectorAll(":scope > .is-shown")) row.classList.remove("is-shown");
    rowOf(ref)?.classList.add("is-shown");
    const sig = JSON.stringify([ref, image.original_name, image.caption, mediaReading(image), image.used_by]);
    if (sig === shown) return;
    shown = sig;
    const open = () => openOcrWorkspace(image, files);
    const body = document.createElement("div");
    body.className = "file-pane-body";
    body.append(...[pageOf(image, open), wordsOf(image, open)].filter(Boolean));
    pane.replaceChildren(headOf(image, open), body);
    pane.dataset.shows = ref;
    pane.scrollTop = 0;
  }

  //: The list was drawn: the pane keeps its file while that is still listed, else takes the first.
  function drawn(images) {
    files = images;
    const on = wide.matches && libraryMediaKind === "files" && images.length > 0;
    pane.classList.toggle("hidden", !on);
    if (on) queueMicrotask(() => show(images.find((image) => refOf(image) === pane.dataset.shows) || images[0]));
  }

  function point(target) {
    const row = target.closest?.(".library-image-tile");
    const image = row && files.find((one) => refOf(one) === row.dataset.obj);
    if (image && !pane.classList.contains("hidden")) show(image);
  }

  let resting = 0;
  grid.addEventListener("pointerover", (event) => {
    clearTimeout(resting);
    resting = setTimeout(() => point(event.target), REST_MS);
  });
  grid.addEventListener("pointerleave", () => clearTimeout(resting));
  grid.addEventListener("focusin", (event) => {
    clearTimeout(resting);
    point(event.target);
  });
  wide.addEventListener("change", () => drawn(files));

  filterLibraryImagesGallery.drawn = drawn;
  if (filterLibraryImagesGallery.listed) drawn(filterLibraryImagesGallery.listed);
})();
