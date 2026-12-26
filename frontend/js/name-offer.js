// name-offer.js: a known contact's name typed without "@" offers the link (L-general-6354). Fetched by the first
// typing in a box that draws links (editor.js); who is meant is mention.js's reading (`mentionNamed`). Nothing
// moves the caret or changes a word until the offer is taken: its own shortcut reaches it (Tab is the box's, for
// indenting), Escape puts it away.
(() => {
  //: A pause, so nothing is read while words are still coming.
  const SETTLE_MS = 300;
  let timer = 0;
  let offer = null;
  //: Names put away in a box are not offered there again.
  const passed = new WeakMap();

  function close() {
    if (!offer) return;
    const { bar, surface } = offer;
    //: The keyboard goes back to the box, or a board's text would be left open with nothing to end it.
    const held = bar.contains(document.activeElement);
    offer = null;
    if (held) surface.focus();
    bar.remove();
  }

  const boxOf = (surface) => surface.el;

  function back(surface) {
    close();
    surface.focus();
  }

  function dismiss() {
    const { surface, found } = offer;
    passed.set(boxOf(surface), (passed.get(boxOf(surface)) || new Set()).add(found.name));
    back(surface);
  }

  function take() {
    const { surface, found, caret } = offer;
    //: The words may have moved or gone since they were read.
    if (surface.value.slice(found.start, found.end) !== found.words) return back(surface);
    const tail = caret - found.end;
    close();
    linkIn(surface, found, tail);
  }

  //: Its own undo step: one Ctrl+Z takes the link away and leaves the words. A textarea forgets its history when
  //: `value` is assigned (editorSplice), so there the browser's own insert does it.
  function linkIn(surface, found, tail) {
    const caret = found.link.length + tail;
    if (surface.kind === "codemirror") window.docUndoBreak?.();
    else {
      surface.focus();
      surface.setSelectionRange(found.start, found.end);
      editorSplice.writing = true;
      let done = false;
      try {
        done = document.execCommand("insertText", false, found.link);
      } finally {
        editorSplice.writing = false;
      }
      if (done) return surface.setSelectionRange(found.start + caret, found.start + caret);
    }
    editorSplice(surface, found.start, found.end, found.link, { from: caret, to: caret });
  }

  function stop() {
    const { surface } = offer;
    prefs.set("nameOffer", "off");
    back(surface);
    toastAction("Names you type no longer offer a link. Settings, Search and index turns it on again.", "Undo", () => prefs.set("nameOffer", "on"), { record: false });
  }

  function place(bar, surface) {
    const at = editorCaretPoint(surface);
    if (at.offscreen) return false;
    const size = bar.getBoundingClientRect();
    const below = at.top + at.lineHeight + 4;
    const y = below + size.height > window.innerHeight - 8 ? at.top - size.height - 4 : below;
    bar.style.top = `${Math.round(Math.max(8, y))}px`;
    bar.style.left = `${Math.round(Math.max(8, Math.min(at.left, window.innerWidth - size.width - 8)))}px`;
    return true;
  }

  function button(words, run) {
    const made = document.createElement("button");
    made.type = "button";
    made.className = "ghost small";
    made.textContent = words;
    //: The box keeps its caret while the button is pressed.
    made.addEventListener("mousedown", (event) => event.preventDefault());
    made.addEventListener("click", run);
    return made;
  }

  function show(surface, found, caret) {
    close();
    const bar = document.createElement("div");
    bar.className = "name-offer";
    bar.setAttribute("role", "group");
    bar.setAttribute("aria-label", `Link ${found.name}?`);
    bar.append(button(`Link ${found.name}`, take), button("Stop offering", stop));
    const keys = shortcutHint("takeOffer");
    if (keys) {
      const key = document.createElement("kbd");
      key.textContent = keys;
      bar.append(key);
    }
    //: In the open dialog the box sits in, or a modal would cover it.
    (boxOf(surface).closest?.("dialog[open]") || document.body).appendChild(bar);
    offer = { bar, surface, found, caret };
    if (!place(bar, surface)) return close();
    announce(`Link ${found.name}?${keys ? ` Press ${keys} to choose.` : ""}`, { once: true });
  }

  async function read(surface) {
    const box = boxOf(surface);
    if (!box?.isConnected || document.activeElement !== box && !box.contains(document.activeElement)) return;
    if (editorMenuState.open || surface.selectionStart !== surface.selectionEnd) return;
    //: A code file is code all the way down: nothing in it is drawn as a link.
    if (surface.id === "doc-content" && docFileType().ext !== "md") return;
    const caret = surface.selectionStart;
    const value = surface.value;
    //: Mid-word is still being typed.
    if (/^[\p{L}\p{N}_]/u.test(value.slice(caret, caret + 2))) return;
    const found = await mentionNamed(value.slice(0, caret));
    if (!found || passed.get(box)?.has(found.name)) return;
    if (surface.selectionStart === caret && surface.value === value) show(surface, found, caret);
  }

  function nameOfferTyped(surface) {
    close();
    clearTimeout(timer);
    timer = setTimeout(() => read(surface), SETTLE_MS);
  }

  document.addEventListener("keydown", (event) => {
    if (!offer) return;
    const inside = offer.bar.contains(event.target);
    const box = boxOf(offer.surface);
    if (!inside && event.target !== box && !box.contains(event.target)) return close();
    const claim = () => (event.preventDefault(), event.stopImmediatePropagation());
    if (event.key === "Escape") return claim(), dismiss();
    //: Pressed here, or a map reads Enter as "new topic" and the button never hears it.
    if (inside && (event.key === "Enter" || event.key === " ")) return claim(), event.target.click();
    const reached = matchesShortcut(event, shortcuts.takeOffer.keys);
    if (reached || (inside && event.key === "Tab")) {
      const buttons = [...offer.bar.querySelectorAll("button")];
      const next = inside ? (reached ? -1 : buttons.indexOf(event.target) + (event.shiftKey ? -1 : 1)) : 0;
      claim();
      return buttons[next] ? buttons[next].focus() : offer.surface.focus();
    }
    //: Any other key in the box goes on writing; a moved caret takes the offer with it.
    if (!inside && !["Shift", "Control", "Alt", "Meta"].includes(event.key)) close();
  }, true);
  //: On the window, ahead of everyone: a press on the offer is not a press outside the panel its box is in, which
  //: would close that panel and take the box with it (a board comment's did).
  window.addEventListener("pointerdown", (event) => offer && (offer.bar.contains(event.target) ? event.stopPropagation() : close()), true);
  document.addEventListener("scroll", () => offer && !place(offer.bar, offer.surface) && close(), { capture: true, passive: true });
  document.addEventListener("focusin", (event) => {
    if (offer && !offer.bar.contains(event.target) && event.target !== boxOf(offer.surface) && !boxOf(offer.surface).contains(event.target)) close();
  });

  //: On editor.js's own function, so the shared scope gains no name.
  editorHandleInput.offerName = nameOfferTyped;
})();
