// lightbox.js: re-evaluate, attachments, the lightbox, the
// selection popup's state. A classic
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

// `openLightbox`, the viewer itself, is in lightbox-view.js and loads on the
// first open (lazy-entries.js, `LAZY_MODULES.lightbox`); see that file's header.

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
