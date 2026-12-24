// media.js: the sketch pad, image annotation, voice capture, meeting notes,
// read-aloud. Moved out of app.js on 2026-09-26 as one contiguous range (INBOX
// 426 cc, docs/roadmap/agent-remaining/appjs-split.md). A classic script
// sharing app.js's globals, loaded in app.js's old order; nothing in an earlier
// file calls into it while the page loads (scratchpad/appjs-map.js --check).

// --- Wave F: whiteboard-lite --------------------------------------------------------

// **One highlighter, two renderers** (WHITEBOARD_PLAN decision 7, the half
// decided 2026-09-20). This pad paints into a `<canvas>` and the whiteboard
// paints SVG paths; two rendering models is a reason for two *painters*, not
// for two answers to "what is a highlighter". Every number here used to be
// two numbers: the board was 0.4 with a multiply blend and a 12 to 24 clamp,
// the pad 0.35 with no blend and no clamp, so one tool covered the paper on
// one surface and tinted it on the other (measured: one pass read 176.0 on a
// 255.0 paper here, which is the ink's own luminance, against 229.6 on a
// 252.9 board).
//
// It lives in app.js rather than whiteboard.js because whiteboard.js is
// lazily loaded (the module map near the foot of this file): whiteboard.js
// can read app.js, never the other way round.
const HIGHLIGHTER_STYLE = {
  // The plan's figure. Reported at 0.05 before Phase 3, where a stroke needed
  // roughly twenty overlapping passes to show at all and read as the tool
  // doing nothing.
  alpha: 0.4,
  // A nib, not a scaled pen: both width sliders reach 24 and four times that
  // is a wall, so the product is clamped to the range a real marker has.
  widthMultiplier: 4,
  minWidth: 12,
  maxWidth: 24,
  // A flat end is what a marker leaves; a round join is what keeps a
  // scribbled corner from reading as chipped.
  lineCap: "square",
  lineJoin: "round",
  // Multiply is worth 20 luminance units a pass over a light backdrop and 3
  // over a dark one (measured, WHITEBOARD_PLAN decision 7), so over a dark
  // one the highlighter screens instead: the same "two passes of one pen"
  // signal, in the direction that surface can actually move.
  blendOnLight: "multiply",
  blendOnDark: "screen",
};

// The one width both renderers ask for. Takes the pen width rather than
// reading one: the board's `WB_STROKE_WIDTH` is a `let` inside
// `initWhiteboard`, and a module-level function that read it threw on the
// first stroke.
function highlighterWidth(penWidth) {
  return Math.min(
    HIGHLIGHTER_STYLE.maxWidth,
    Math.max(HIGHLIGHTER_STYLE.minWidth, (penWidth || 3) * HIGHLIGHTER_STYLE.widthMultiplier),
  );
}


// --- Quick sketch: its door ------------------------------------------------------------
//
// The pad is the `sketchPad` bundle (lazy-entries.js), fetched on the first open: a self-contained paint pad (INBOX 1352)
// that asks the app for everything through the host object sketch-host.js builds, so it also runs on a page of its own
// (tools/sketch-standalone/).

//: `options.image` (a Blob) goes under the ink and `options.caption` into the caption: "Draw on this picture"
//: (attachment-actions.js). `options.host` replaces parts of the app's host: the capture card draws a picture for the
//: note it is writing (capture-card-more.js).
async function openSketch(options = {}) {
  overlayReturnFocus = document.activeElement;
  if (!(await ensureModule("sketchPad"))) {
    toast(voiceLine("failed", "open the sketch pad"), true, { action: ["Try again", () => openSketch(options)] });
    return;
  }
  $("sketch-overlay").classList.remove("hidden");
  window.SketchPad.open($("sketch-card"), window.SketchParts.host(options.host), options);
}

//: Asks the pad first: a drawing not yet saved is confirmed before it goes.
async function closeSketch() {
  if (window.SketchPad?.isOpen()) {
    await window.SketchPad.requestClose();
    return;
  }
  hideSketchOverlay();
}

function hideSketchOverlay() {
  $("sketch-overlay").classList.add("hidden");
  overlayReturnFocus?.focus?.();
  overlayReturnFocus = null;
}

// --- Wave H: voice capture (local Whisper) ------------------------------------------

//: Cached /voice/status; meetings.js reads it too. Dictation itself
//: (`toggleDictation`) is in the lazy gesture-kit.js: only a mic click reaches it.
let voiceStatus = null;


// --- Wave H: read-aloud (the browser's local voices) --------------------------------

//: `button` shows a stop icon and `aria-pressed` while it speaks (INBOX 1423).
function speakText(text, button = null) {
  //: The natural voice, once chosen in Settings, Read aloud and installed (studio.js, lazy: a stand-in fetches it on the first press).
  //: The caller follows the returned object's onstart and onend, as it does an utterance.
  if (text.trim() && prefs.get("read-aloud-voice", "browser") === "natural") {
    const handle = { onstart: null, onend: null, onerror: null };
    speakNatural(text, button, handle);
    return handle;
  }
  if (!("speechSynthesis" in window)) {
    toast("This browser has no text-to-speech voices.", "info");
    return;
  }
  if (speechSynthesis.speaking) {
    speechSynthesis.cancel(); // acting as a stop button
    return;
  }
  if (!text.trim()) return;
  const utterance = new SpeechSynthesisUtterance(text);
  //: Kept on this device (Settings, Read aloud); anything else reads at normal speed (E71).
  utterance.rate = prefs.number("read-aloud-rate", 1, { min: 0.75, max: 1.5 });
  //: The voice named in Settings, Read aloud (L333), when this browser still has it.
  utterance.voice = speechSynthesis.getVoices().find((v) => v.name === prefs.get("read-aloud-voice-name", "")) || null;
  if (button) {
    const rest = button.innerHTML;
    const paint = (on) => {
      button.setAttribute("aria-pressed", on);
      if (on) setLabel(button, "ph:stop");
      else button.innerHTML = rest;
    };
    utterance.addEventListener("start", () => paint(true));
    for (const type of ["end", "error"]) utterance.addEventListener(type, () => paint(false));
  }
  //: Read aloud is sound this app makes, so the companion can hear it.
  if (typeof nameMarkBuddySound === "function") {
    utterance.addEventListener("start", () => nameMarkBuddySound("speech", true));
    for (const type of ["end", "error"]) utterance.addEventListener(type, () => nameMarkBuddySound("speech", false));
  }
  speechSynthesis.speak(utterance);
  return utterance; // the caller may follow it (a message's Read aloud turns to Stop reading)
}

//: Moved from app.js to win back its gzip bytes (L-world-class-914): the image-error listener and its replacement card; nothing calls it while the page loads.
// **A file that is no longer there should say so, not draw a broken frame.**
//
// Reported with a screenshot of a timeline popup: "a photo i attached to a
// note ages ago but deleted still randomly shows itself as a placeholder
// empty image with the image filename". A note's body keeps the
// `![name](/media/…)` markdown it was written with, so deleting the upload
// leaves a live `<img>` pointing at a 404, and what a browser draws for that
// is its own torn-page glyph beside the alt text, which is the filename. It
// looks like the app is broken rather than like the file is gone.
//
// One delegated listener rather than an `onerror` at each of the twenty-odd
// places that build an `<img>`: `error` does not bubble, but it *does*
// capture, so a single capturing listener on the document sees every image
// failure in the app, including the ones inside rendered markdown, which no
// call site here constructs and could not have been given a handler anyway.
//
// The note's text is deliberately left alone. Rewriting a person's own words
// because a file they referenced is missing is a bigger claim than this
// evidence supports (a media route can 404 for a locked notebook or a
// half-finished restore too), and it is not reversible. This says what is
// true, there was an image here and it is not available, in the app's own
// materials, and leaves the source as the record.
function replaceMissingMedia(img) {
  const src = img.getAttribute("src") || "";
  // Only this app's own stored files. An external image that fails is a
  // different situation, and the note may well want it back when the network
  // returns.
  if (!/^\/(media|files)\//.test(src)) return;
  //: **An image the app addresses by id is hidden, never replaced.** This listener was written for the images inside rendered markdown, which are built fresh on every render and referred to by nobody: swapping one for a placeholder costs nothing. `#ocr-image` is the opposite: one long-lived element that the OCR workspace sets a new `src` on for every page of every document it opens.
  //:
  //: Measured. Opening a text file (a .md attachment) in the workspace sets `img.src` to that file's own url before the text branch of `ocrLoadPage` runs, the browser cannot decode markdown as an image, this listener fired and `img.replaceWith(gone)` deleted `#ocr-image` from the document. After that the stage held `SPAN.media-missing` and no `<img>` at all, for the rest of the session: every later open threw "Cannot set properties of null (setting 'src')" at `ocrLoadPage`, so clicking the next file's name opened a workspace that never showed the page. CLAUDE.md's own shape: the damage lands nowhere near the code that caused it.
  //:
  //: Hidden rather than replaced, so nothing draws a torn-page glyph and the element the app is holding on to is still there. The surfaces that own such an image say what happened in their own words (`#ocr-message`), and they unhide it themselves the moment a page really loads.
  //: The lightbox's one image is such an element too (L-general-790): swapped for a span it was gone for every later open, and a sealed picture could not come back when the vault opened.
  if (img.id || img.closest(".lightbox")) {
    img.classList.add("hidden");
    return;
  }
  //: **A thumbnail is hidden too.** A picture beside a row's own words (the
  //: dashboard's recent notes, the Contents index, a chat source, a
  //: timeline row: every class here ending in `-thumb`) is a hint, and the
  //: words beside it already name the thing. The placeholder, a 170px dashed
  //: box of "Image no longer in this notebook", was drawn into a 2.5rem slot
  //: and pushed the row's title off its column (measured on the dashboard's
  //: Recently added and the Contents index). An attachment's own thumbnail is
  //: the exception: it is the attachment, so saying it is gone is the point.
  if (/-thumb\b/.test(img.className) && !img.classList.contains("attachment-thumb")) {
    img.classList.add("hidden");
    return;
  }
  if (img.dataset.mediaMissing) return;
  img.dataset.mediaMissing = "1";
  img.replaceWith(replaceMissingMedia.tile((img.getAttribute("alt") || "").trim()));
}

//: The "no longer in this notebook" box, also for a picture known to be gone before it is asked for.
replaceMissingMedia.tile = (name) => {
  const gone = document.createElement("span");
  gone.className = "media-missing";
  setLabel(gone, `ph:image-broken ${name || "Image"}`);
  const note = document.createElement("span");
  note.className = "media-missing-note";
  note.textContent = "no longer in this notebook";
  gone.append(note);
  gone.title = `${name || "This image"} was removed`;
  return gone;
};

//: **A sealed picture is not a missing one** (L-general-790). A picture a private note shares with a readable one
//: is refused (423) while the vault is locked, and fails like a deleted file. locked-picture.js (lazy) asks the
//: server and swaps in its "Locked picture" tile; true here means it has the picture and the caller leaves it
//: be, so "deleted", the hidden thumbnail and the Notes list's placeholder all wait for its answer.
async function keptAsLockedPicture(img) {
  if (typeof vaultOpen === "undefined" || vaultOpen === true || img.closest(".lightbox")) return false;
  if (!(img.getAttribute("src") || "").startsWith("/media/")) return false;
  return (await lazyScript("/js/locked-picture.js")) && lockedPictureHolds(img);
}

//: **After the image's own handler, never before it.** A capturing listener
//: on the document runs ahead of every listener on the image itself, so an
//: image that had its own answer to a failure (a Library file tile's first
//: page, which removes itself and leaves the file glyph underneath) was
//: already swapped for "Image no longer in this notebook" by the time its
//: own handler ran, and that handler then removed a detached element.
//: Measured on the Files sub-tab: the placeholder drawn inside all three PDF
//: tiles, under the tick. A task later, an image its owner removed (or whose
//: tile its owner removed) is no longer connected, and is left alone.
document.addEventListener(
  "error",
  (event) => {
    const img = event.target;
    if (!(img instanceof HTMLImageElement)) return;
    setTimeout(async () => {
      if (img.isConnected && !(await keptAsLockedPicture(img)) && img.isConnected) replaceMissingMedia(img);
    }, 0);
  },
  true,
);
