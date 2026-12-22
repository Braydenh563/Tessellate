// quick-note-files.js: the pictures and files of a Quick note, and the bytes of a note the outbox holds.
// Before quick-note.js in its bundle (`LAZY_MODULES.quickNote`), which calls it as `quickNoteFiles`.
//
// A picture pasted into Quick note used to go to the Library the moment it was pasted, saved note or not, and with
// the server gone it was nowhere at all (L-general-3340). It waits under the box as a chip now, as on the capture
// card, goes up with the note, and held-files.js keeps it through a reload.

(() => {
  let list = []; // [{ key, file, url }], `url` an object URL for a picture's thumbnail

  // --- the outbox's bytes ---------------------------------------------------------

  //: **Staged pictures and files are held in IndexedDB** (L-world-class-115), keyed by the item's
  //: `client_key` (localStorage cannot hold bytes). Answers `{value}`, or null when the browser refuses.
  function run(act) {
    return new Promise((resolve) => {
      try {
        const open = indexedDB.open("noteOutboxFiles", 1);
        open.onupgradeneeded = () => open.result.createObjectStore("held");
        open.onerror = () => resolve(null);
        open.onsuccess = () => {
          const db = open.result;
          const tx = db.transaction("held", "readwrite");
          const request = act(tx.objectStore("held"));
          tx.oncomplete = () => { db.close(); resolve({ value: request.result }); };
          tx.onerror = tx.onabort = () => resolve(null);
        };
      } catch { resolve(null); }
    });
  }

  //: Sealed like every file this browser holds (held-files.js `pack`); null when they cannot be, and nothing is kept.
  async function put(key, held) {
    const packed = (await ensureModule("heldFiles")) && (await heldFilesKeep.pack(held).catch(() => null));
    return packed ? run((store) => store.put(packed, key)) : null;
  }

  //: `{images: [{key, file}], files}`; null while their key is not here, so the note waits rather than go without them.
  async function get(key) {
    const row = await run((store) => store.get(key));
    return row && (await ensureModule("heldFiles")) ? heldFilesKeep.unpack(row.value) : null;
  }

  const drop = (key) => run((store) => store.delete(key));

  function form(file, isPrivate = false) {
    const data = new FormData();
    data.append("file", file);
    if (isPrivate) data.append("private", "true"); // sealed as it lands
    return data;
  }

  //: Pictures first, for the addresses the note names: `{key: url}`. One already sent (a save refused after it, pressed
  //: again) is not sent twice, unless it has to be sealed now and was not.
  async function upload(images, isPrivate) {
    const urls = {};
    for (const image of images) {
      if (!image.uploaded || (isPrivate && !image.sealed)) image.uploaded = (await apiJson("/media/upload", { method: "POST", headers: authHeaders(), body: form(image.file, isPrivate), silent: true })).url;
      image.sealed ||= isPrivate;
      urls[image.key] = image.uploaded;
    }
    return urls;
  }

  //: A held note the server refused goes back to Capture with its bytes, not only its words.
  function toCaptureAgain({ images, files }) {
    captureStagedImages.push(...images.map(({ key, file }) => ({ key, file, objectUrl: URL.createObjectURL(file), name: file.name })));
    captureStagedFiles.push(...files);
    renderCaptureFiles();
  }

  // --- the box's files --------------------------------------------------------------

  const images = () => list.filter((item) => item.url);
  const others = () => list.filter((item) => !item.url);

  function add(files) {
    for (const file of files) {
      const picture = isImageFile(file);
      list.push({ key: `img-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`, file, url: picture ? URL.createObjectURL(file) : "" });
    }
    draw();
  }

  function remove(gone) {
    for (const item of gone) if (item.url) URL.revokeObjectURL(item.url);
    list = list.filter((item) => !gone.includes(item));
    draw();
  }

  function draw() {
    heldFilesKeep("quick", list);
    const box = $("quick-note-text");
    let row = document.getElementById("quick-note-files");
    if (!row) {
      row = Object.assign(document.createElement("div"), { id: "quick-note-files" });
      row.setAttribute("role", "group");
      row.setAttribute("aria-label", "Files for this note");
      box.after(row);
    }
    row.className = `chat-attachments${list.length ? "" : " hidden"}`;
    row.replaceChildren(...list.map((item) => attachmentChip({
      name: item.file.name, size: item.file.size, thumb: item.url || undefined, removeTitle: `Remove “${item.file.name}”`, onRemove: () => remove([item]),
    })));
    window.fieldClearSyncAll?.();
  }

  //: What a save sends of them: the lines its pictures are, the names when there is nothing else, and both lists for
  //: `createNoteSafely` and the outbox.
  function sending() {
    const pictures = images();
    const files = others();
    return {
      items: [...pictures, ...files],
      lines: pictures.map((item) => `![${item.file.name.replace(/[[\]\n]/g, "")}](${stagedImageUrl(item.key)})`).join("\n\n"),
      names: files.map((item) => item.file.name).join(", "),
      held: { images: pictures, files: files.map((item) => item.file) },
    };
  }

  //: Out of the box and into Capture's, which stages them its own way.
  function toCapture() {
    const files = list.map((item) => item.file);
    remove(list);
    if (files.length) handleFileUpload($("entry-content"), files);
  }

  onSurface("quickNote", () => ensureModule("heldFiles").then((ok) => ok && heldFilesKeep.back("quick", (rows) => {
    list.push(...rows.map(({ key, file }) => ({ key, file, url: isImageFile(file) ? URL.createObjectURL(file) : "" })));
    draw();
  })));

  window.quickNoteFiles = { toCaptureAgain, put, get, drop, form, upload, add, remove, sending, toCapture, take: () => { const was = list; list = []; draw(); return was; }, back: (was) => { list = [...was, ...list]; draw(); }, get count() { return list.length; } };
})();
