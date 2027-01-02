// typing-boxes.js: the keys of `textarea.sentence` and the drag on the chat composer's corner. Nobody needs either before
// the first key or press, so they come with field-clear.js (`LAZY_MODULES.fieldClear`), out of the boot-script budget
// (tests/test_boot_budget.py).

//: **A field for a sentence** (the owner, 2026-12-27: "what if they need to be multiline or larger amounts of text are
//: entered?"). `textarea.sentence` is one line beside its neighbours and grows with its words (01-forms-settings.css);
//: to the keyboard it is the one-line field it was: Enter does what the field does. With `data-lines` Shift+Enter is a
//: new line; without it (a name, a rule, a description) the words stay one line, a pasted line break a space.
window.addEventListener("keydown", (event) => {
  if (event.key !== "Enter" || !event.shiftKey || !event.target.matches?.("textarea.sentence")) return;
  event.stopImmediatePropagation();
  if (!("lines" in event.target.dataset)) event.preventDefault();
}, true);
window.addEventListener("keydown", (event) => {
  if (event.key !== "Enter" || event.isComposing || event.defaultPrevented || !event.target.matches?.("textarea.sentence")) return;
  event.preventDefault();
  const form = event.target.form;
  if (form && !event.repeat && !form.querySelector("[type=submit]:disabled")) form.requestSubmit();
});
document.addEventListener("beforeinput", (event) => {
  const said = event.data ?? event.dataTransfer?.getData("text/plain");
  if (!said?.includes("\n") || !event.target.matches?.("textarea.sentence:not([data-lines])")) return;
  event.preventDefault();
  document.execCommand("insertText", false, said.trim().replace(/\s*\n\s*/g, " "));
});

// The chat composer can be dragged taller, and remembers it.
//
// Asked for directly: *"there should be a max height that the chat text bar
// can grow to before it gets a scrollbar. the height should also be manually
// adjustable."* Both halves: the cap above, and this.
//
// The native resize grabber does the dragging; all this has to do is notice
// the result and stop `autoGrow` from immediately undoing it on the next
// keystroke. A drag is told from a grow by comparing against the height
// autoGrow last set: anything else was a hand on the corner.
function initComposerResize() {
  const box = document.getElementById("chat-input");
  if (!box || box.dataset.resizeReady) return;
  box.dataset.resizeReady = "1";

  //: A saved drag is no longer applied on load: the box starts at its
  //: automatic size and a drag is remembered only until the box is emptied
  //: (see autoGrow). The key is still cleared here for profiles that have
  //: one from before.
  try { prefs.remove(COMPOSER_HEIGHT_KEY); } catch { /* storage may be unavailable */ }

  //: **Double-tap the grabber to put it back.** Asked for directly: "allow
  //: double tapping the bottom expansion corner of the chat text box to reset
  //: it to the regular height." A dragged height is sticky by design (it
  //: survives reloads, see above), so without this the only way back to the
  //: automatic height was to drag it to *exactly* the right size by hand, 
  //: which is not a thing anyone can do.
  //:
  //: Scoped to the corner rather than the whole box: a double-click in the
  //: text is how you select a word, and stealing that would trade one small
  //: annoyance for a much larger one. The grabber is ~16px square at the
  //: bottom-right, and a little slack around it costs nothing because the
  //: only thing in that corner *is* the grabber.
  const GRABBER = 22;
  box.addEventListener("dblclick", (event) => {
    const rect = box.getBoundingClientRect();
    const inCorner =
      event.clientX >= rect.right - GRABBER && event.clientY >= rect.bottom - GRABBER;
    if (!inCorner) return;
    event.preventDefault();
    delete box.dataset.maxPx;
    try {
      prefs.remove(COMPOSER_HEIGHT_KEY);
    } catch {
      /* private mode: there was nothing stored to remove */
    }
    // The inline height a drag left behind has to go too, or `autoGrow`'s own
    // reset measures against it and the box never shrinks back.
    box.style.height = "auto";
    autoGrow(box);
    toast("Composer height reset.");
  });

  // The observer used to re-run autoGrow on every size change, including
  // the ones the grabber drag itself was making: autoGrow reset the height,
  // the drag set it again, the observer fired again (reported: "it just
  // spasms and fails"). While the pointer is down on the grabber nothing
  // fights the drag; the final height is recorded once on release. The
  // delayed frame stays: a synchronous autoGrow inside the callback is
  // the "ResizeObserver loop" console error.
  //: `pressed` is a pointer down on the box. Only a pointer resizes a textarea
  //: by hand, so a size change without one (the app's Ctrl +/- zoom, the
  //: window, autoGrow) is never a height the person chose: it was recorded as
  //: one, and its measure was a forced layout of 75 to 118 ms a zoom step at
  //: 4x CPU (INBOX 1508).
  const held = { pressed: false };
  let dragging = false;
  const record = () => {
    const height = Math.round(box.getBoundingClientRect().height);
    const automatic = Number(box.dataset.autoHeight || 0);
    if (!height || Math.abs(height - automatic) <= 2) return;
    box.dataset.maxPx = String(height);
    try { prefs.set(COMPOSER_HEIGHT_KEY, String(height)); } catch { /* private mode */ }
    requestAnimationFrame(() => autoGrow(box));
  };
  box.addEventListener("pointerdown", (event) => {
    held.pressed = true;
    const rect = box.getBoundingClientRect();
    dragging = event.clientX >= rect.right - GRABBER && event.clientY >= rect.bottom - GRABBER;
    if (dragging) box.dataset.resizing = "1";
  });
  const release = () => {
    held.pressed = false;
    if (!dragging) return;
    dragging = false;
    delete box.dataset.resizing;
    record();
  };
  window.addEventListener("pointerup", release);
  window.addEventListener("pointercancel", release);
  const observer = new ResizeObserver(() => {
    if (dragging || !held.pressed) return;
    record();
  });
  observer.observe(box);
}
initComposerResize();
