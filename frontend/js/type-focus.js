// type-focus.js: a printable key with nothing editable focused goes to the Chat or Ask box. Out of chat-attach.js (the
// boot-script gzip budget, tests/test_static_compression.py); `LAZY_MODULES.typeFocus` fetches it when Chat or Ask is first built.
function chatTypeTarget(event, pageId = "tab-chat", boxId = "chat-input") {
  if (event.defaultPrevented || event.ctrlKey || event.altKey || event.metaKey || event.isComposing || event.keyCode === 229) return null;
  if (!event.key || [...event.key].length !== 1 || event.key === "/" || event.key === "?") return null;
  const page = document.getElementById(pageId);
  const box = document.getElementById(boxId);
  if (!page || !box || page.classList.contains("hidden") || box.disabled || box.readOnly || box.closest(".hidden")) return null;
  const el = document.activeElement;
  if (el?.tagName === "SELECT" || inEditable(el) || inEditable(event.target) || mapEditorShown()) return null;
  if (notebookLocked() || tabJumpArmedAt) return null;
  //: Space presses a focused control; and a Space before any text is a scroll key, not a message.
  if (event.key === " " && (!box.value || el?.closest("button, a[href], summary, [role='button'], [role='menuitem'], [role='switch'], [role='tab'], [role='option'], input"))) return null;
  if (activeOverlay() || document.querySelector("dialog[open], .modal-overlay:not(.hidden), .sheet-overlay:not(.hidden), .action-menu:not(.hidden), details[open].dock-menu, details[open].menu-wrap, .help-popover:not(.hidden), button[aria-haspopup][aria-expanded='true'], summary[aria-expanded='true']")) return null;
  //: A menu or list is hidden by a parent's class as often as by its own, so these are asked whether they are drawn.
  for (const menu of document.querySelectorAll("[role='menu'], [role='listbox']")) if (menu.checkVisibility?.()) return null;
  try {
    if (document.querySelector(":popover-open")) return null;
  } catch {
    /* an engine without :popover-open has no popover to find */
  }
  return box;
}

//: **"t" still navigates from a box the app put you in** (owner report 2026-12-22: "on some pages where typing focuses on the
//: text box, 't' navigation doesnt work"). Chat takes the caret on arrival and both pages take the first letter typed, so the
//: chord never got its "t". The letter is typed as it always was, so no message loses one, and it is a chord as well when the
//: box was empty and nobody pressed into it: a second key no word goes on with ("tn", "tg") jumps at once, and after a pause
//: the guide opens and any of its keys jumps, taking the "t" back out. Anything else typed is just the next letter.
chatTypeTarget.chord = {
  PAUSE_MS: 500,
  AT_ONCE: "ncdgkqf",
  held: null,
  //: Drop the wait and the guide; `clear` takes the letter back out of the box.
  end(box, clear) {
    const held = this.held;
    this.held = null;
    clearTimeout(held?.timer);
    if (held?.shown) {
      tabJumpArmedAt = 0;
      hideChordGuide();
    }
    if (clear && held && box.value === held.key) {
      box.value = "";
      box.dispatchEvent(new Event("input", { bubbles: true }));
    }
  },
  press(event, box) {
    const plain = !event.ctrlKey && !event.metaKey && !event.altKey && !event.isComposing;
    const held = this.held;
    if (held) {
      if (event.repeat || event.key === "Shift") return;
      const live = plain && box.value === held.key && (held.shown || this.AT_ONCE.includes(event.key));
      const closes = held.shown && /^(t|m|Escape)$/.test(event.key);
      const jumps = live && (TAB_JUMP_KEYS[event.key] || CHORD_ACTIONS[event.key]);
      this.end(box, closes || jumps);
      if (!closes && !jumps) return;
      event.preventDefault();
      event.stopPropagation();
      if (!closes) typingBurst.jump(event.key);
      return;
    }
    if (!plain || event.repeat || !/^[tm]$/.test(event.key) || box.value || box.dataset.pressed || !singleKeysOn()) return;
    const next = (this.held = { key: event.key, shown: false });
    next.timer = setTimeout(() => {
      if (this.held !== next || box.value !== next.key || document.activeElement !== box) return this.end(box);
      next.shown = true;
      tabJumpArmedAt = performance.now();
      showTabJumpHint();
    }, this.PAUSE_MS);
  },
  wire(boxId) {
    const box = document.getElementById(boxId);
    if (!box) return;
    box.addEventListener("keydown", (event) => this.press(event, box));
    //: A press into the box is a person about to write in it, until they leave.
    box.addEventListener("pointerdown", () => {
      box.dataset.pressed = "1";
      this.end(box);
    });
    box.addEventListener("blur", () => {
      delete box.dataset.pressed;
      this.end(box, this.held?.shown);
    });
  },
};

//: **Typing on Chat goes to the message box** (owner report 2026-12-13: "if I start typing on the chat tab I want it to
//: automatically select and start writing in the chat bar unless I'm selected in a text box or something already").
//: A printable key with no Ctrl, Alt or Meta, pressed on the Chat tab while focus is not in a field, a select, an editable host
//: or anything open over the page (dialog, sheet, menu, popover, palette, the shortcuts list), moves focus to `#chat-input`
//: inside the keydown, so the same key's text lands in it (nothing is inserted by hand, so the first character is kept and an
//: IME that starts after the key composes there). Left alone: Space on a button, link or switch (it presses that); a Space
//: with nothing typed yet; "/" and "?", which are shortcuts (settings-wiring.js); a key while the "m" or "t" chord waits for
//: its second key; a key already used (`defaultPrevented`); a key during composition. This listener runs in the capture phase, before
//: settings-wiring.js's, so once the box has the focus that handler sees a person typing and leaves the key (the "m" and "t"
//: chord keys are then `chatTypeTarget.chord`'s, below). Bound once Chat's template is built: before
//: that there is no box to type into, and a capture listener still runs ahead of settings-wiring.js's bubble one.
onSurface("chat", () => {
  chatTypeTarget.chord.wire("chat-input");
  document.addEventListener("keydown", (event) => {
    const box = chatTypeTarget(event);
    if (!box) return;
    box.focus({ preventScroll: true });
    //: The caret goes after what is there, where the next character belongs (a focus by script keeps no caret).
    if (box.selectionStart === 0 && box.selectionEnd === 0 && box.value) box.setSelectionRange(box.value.length, box.value.length);
    chatTypeTarget.chord.press(event, box);
  }, true);
});

//: The same on the Ask page (owner report 2026-12-21): a printable key with nothing editable focused goes to `#question`. When Ask
//: is not the visible subtab the box sits under a hidden parent, which `chatTypeTarget` refuses.
onSurface("notes", () => {
  chatTypeTarget.chord.wire("question");
  document.addEventListener("keydown", (event) => {
    const box = chatTypeTarget(event, "tab-notes", "question");
    if (!box) return;
    box.focus({ preventScroll: true });
    if (box.selectionStart === 0 && box.selectionEnd === 0 && box.value) box.setSelectionRange(box.value.length, box.value.length);
    chatTypeTarget.chord.press(event, box);
  }, true);
});
