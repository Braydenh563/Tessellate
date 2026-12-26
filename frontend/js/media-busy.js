// media-busy.js: the chip on a file a job is reading or captioning. Lazy: the Library list and the image viewer
// load it (lazy-entries.js LAZY_MODULES); it left lightbox.js, a boot script, for the boot gzip cap.

//: **A file a background job is reading or captioning right now** (L-general-736).
//: One chip with the shared working ring, on its Library tile and in the open
//: lightbox, read off the same `/tasks` rows the status bar shows
//: (`backgroundTasks`), so it needs no route of its own and ends with the job.
//: A host is a polite live region that stays in the page; the chip comes and
//: goes inside it, so a screen reader hears "Reading" and not a new node.
(() => {
  const MediaBusy = {
    words: {
      caption: "Captioning", "job-caption": "Captioning", "file-describe": "Captioning",
      "job-ocr": "Reading", "job-vision": "Reading", "job-vision-pdf": "Reading", "job-document": "Reading",
      "file-ocr": "Reading", "file-vision": "Reading",
    },
    //: A media row is named by its upload id (a running caption) or its stored file name (the pool's and the readings' rows).
    keyOf(row) {
      const name = row?._isAttachment ? row.filename : String(row?.url || "").split("/").pop();
      return { name: name || "", id: row?._isAttachment || row?.id == null ? "" : String(row.id) };
    },
    wordFor({ name, id }) {
      const found = new Set();
      for (const task of typeof backgroundTasks === "undefined" ? [] : backgroundTasks) {
        const word = MediaBusy.words[task.kind];
        const mine = task.kind === "caption" ? id && task.name === id : name && task.name === name;
        if (word && mine) found.add(word);
      }
      return found.size > 1 ? "Reading and captioning" : [...found][0] || "";
    },
    host(key) {
      const host = document.createElement("span");
      host.className = "media-busy-host";
      host.setAttribute("aria-live", "polite");
      host.dataset.busyName = key.name;
      host.dataset.busyId = key.id;
      MediaBusy.paint(host);
      return host;
    },
    //: The lightbox's one host follows whichever file is open.
    sync(host, key) {
      host.dataset.busyName = key?.name || "";
      host.dataset.busyId = key?.id || "";
      MediaBusy.paint(host);
    },
    paint(host) {
      const word = MediaBusy.wordFor({ name: host.dataset.busyName || "", id: host.dataset.busyId || "" });
      const chip = host.firstElementChild;
      if (!word) {
        chip?.remove();
        return;
      }
      if (chip?.dataset.word === word) return;
      const next = document.createElement("span");
      next.className = "chip chip-busy media-busy-chip";
      next.dataset.word = word;
      setLabel(next, `ph:spin ${word}…`);
      host.replaceChildren(next);
    },
  };
  document.addEventListener("mm-tasks", () => {
    for (const host of document.querySelectorAll(".media-busy-host")) MediaBusy.paint(host);
  });
  window.MediaBusy = MediaBusy;
})();
