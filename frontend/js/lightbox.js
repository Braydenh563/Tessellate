// lightbox.js: re-evaluate, attachments, the lightbox, the
// selection popup's state. Moved out of app.js on 2026-09-26 as one contiguous
// range (INBOX 426 cc, docs/roadmap/agent-remaining/appjs-split.md). A classic
// script sharing app.js's globals, loaded in app.js's old order; nothing in an
// earlier file calls into it while the page loads (scratchpad/appjs-map.js
// --check).



// Thumbnails need the auth header, which <img src> can't send: fetch
// the bytes once per attachment and cache an object URL (Wave M).
const thumbUrlCache = new Map();

async function attachmentObjectUrl(attachment) {
  if (thumbUrlCache.has(attachment.id)) return thumbUrlCache.get(attachment.id);
  const response = await api(`/files/${attachment.id}`);
  const url = URL.createObjectURL(await response.blob());
  thumbUrlCache.set(attachment.id, url);
  return url;
}

//: **Who wrote a caption, in words** (the owner, 2026-09-24). `caption_model` names the
//: author of a caption: a vision or utility model, or `APP_CAPTION_AUTHOR`
//: when the app wrote it itself (a board export's "Part of the mind map ...,
//: exported from Tessellate", stored with `source: "app"` by routes_files.py).
//: That one is "Written by", not "Described by": nothing looked at the
//: picture. The lightbox byline and the Library card both read this, so the
//: same picture says the same thing in both places. `short` is the Library
//: card's own shortener for a long model name.
//: The sentinel is stored, so it keeps the name it was stored under; the
//: credit shows the product's current name (rebrand-1011).
const APP_CAPTION_AUTHOR = "MemoryMap"; // brand: keep
function captionCredit(model, short = (name) => name) {
  return model === APP_CAPTION_AUTHOR
    ? "Written by Tessellate"
    : `Described by ${short(model)}`;
}

// `openLightbox`, the viewer itself, is in lightbox-view.js and loads on the
// first open (app.js, `LAZY_MODULES.lightbox`); see that file's header.

// A small kebab (⋯) near whatever the user just selected, anywhere in the
// app's actual content: a document, the graph, a web search result, a chat
// message, a note. Asked for directly: "if the user highlights an output or
// piece of text... the user can save it as a note, search the notebook for
// similar phrases or meaning/topics, ask the ai about it".
//
// **It used to be three flat buttons, and the shape was the problem.** Asked
// for directly, second time round: "a kebab 3-dot button which when clicked on
// shows the Popup buttons within the application window". Three things go
// wrong with a bar that is always open, and all three are fixed by a kebab:
//
//   1. **It ran off the screen.** The old clamp was
//      `Math.min(Math.max(margin, left), innerWidth - width - margin)`. When
//      the bar is wider than the viewport the upper bound is *smaller* than
//      the lower bound, so `Math.min` wins and `left` goes negative. The bar
//      could not wrap (`white-space: nowrap`, no `flex-wrap`) and its three
//      labels ran to ~50 characters, comfortably wider than a 360px phone.
//      The clamp below is written the other way round, so a box too wide to
//      fit pins to the margin instead of hanging off the left edge.
//   2. **It covered the thing you had just selected.** A 28px dot does not.
//   3. **Three actions was the ceiling.** The app's richest capture surface
//      offered less than a note card's own ⋯ menu. A menu has room, so this
//      is now where a selection can become a note, a draft, an addition to an
//      existing note, several linked notes, a reminder, or a question.
//
// Denylist rather than an allowlist of containers: excluding form fields
// (which already have their own selection/context-menu behaviour a popup
// stealing focus would fight) and the popup's own text is simpler than
// naming every readable surface in the app and it can't silently miss one
// that gets added later.
//: Overlays are out too: the Finder, the palette and a dialog are about the
//: thing they show, and a popup offering to turn their text into a note
//: would sit over the controls a person is using.
//: The sketch pad is a drawing surface: a stroke that strays into its labels
//: selected them and drew the text kebab over the ink (INBOX 1303).
const SELECTION_POPUP_EXCLUDED =
  "input, textarea, [contenteditable], .selection-popup, .lock-overlay, .modal-overlay, .command-palette, #sketch-overlay";

let selectionPopupEl = null;
let selectionPopupText = "";
let selectionPopupSource = null;

//: A locked PDF asks once (L-world-class-133): `unlockUrl` keeps the password
//: in memory for this run; the PDF's info on success, null on Not now.
async function askPdfPassword(unlockUrl) {
  //: A locked PDF asks once a visit (L-world-class-133), whichever surface
  //: opened it; once it opens, the server keeps the password in memory.
  if (askPdfPassword.asked.has(unlockUrl)) return null;
  askPdfPassword.asked.add(unlockUrl);
  let info = null;
  const opened = await askPasswordPrompt({
    title: "This PDF has a password",
    message: "Enter it to see the pages. It is kept until the app closes, never saved.",
    submitLabel: "Open",
    submit: async (password) => {
      info = await apiJson(unlockUrl, { method: "POST", body: JSON.stringify({ password }) });
    },
  });
  return opened ? info : null;
}
askPdfPassword.asked = new Set();

//: **A file a background job is reading or captioning right now** (L-general-736).
//: One chip with the shared working ring, on its Library tile and in the open
//: lightbox, read off the same `/tasks` rows the status bar shows
//: (`backgroundTasks`), so it needs no route of its own and ends with the job.
//: A host is a polite live region that stays in the page; the chip comes and
//: goes inside it, so a screen reader hears "Reading" and not a new node.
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
