// settings-wiring-late.js: functions of settings-wiring.js that only lazy files call (L-general-153: boot bytes in functions nothing runs before a gesture).
// Moved out for the boot gzip budget; listed first in every bundle (lazy-entries.js, app.js) that carries one of their callers.

//: **Ctrl+S saves what is in front of you** (INBOX 74): Settings (the visible section's Save, or a ring on its nav button),
//: Documents (the document), Notes (the note). Called from `runShortcut`, so the `save` binding stays the one place
//: Ctrl+S is decided and rebinding works (`scratchpad/ui-sweeps/ctrlss4.js`).
function saveWhatIsInFront() {
  //: Settings: the Save on screen (by id suffix, else any button reading "Save"; a hidden section's buttons have no layout), else the ring goes on the section's nav button because it saves as you change it.
  if (settingsModalOpen()) {
    const buttons = [...document.querySelectorAll("#settings-modal button")].filter((el) => el.checkVisibility() && !el.disabled);
    const save = buttons.find((el) => el.matches('[id$="-save"]')) || buttons.find((el) => /^save\b/i.test(el.textContent.trim()));
    save?.click();
    flashSaved(save || document.querySelector("#settings-nav button.active"));
    return save || toast("Nothing to save here. It saves as you go.");
  }
  if (!$("tab-documents")?.classList.contains("hidden") && typeof saveDocument === "function") return saveDocument();
  //: Notes only; it asks whether anything is written, not whether the collapsed button is laid out.
  const capture = $("tab-notes")?.classList.contains("hidden") ? null : $("save-btn");
  if (!capture || capture.disabled) return toast("Nothing to save here. It saves as you go.");
  if (!($("entry-content")?.value.trim() || $("entry-title")?.value.trim())) return toast("Nothing to save yet. Write a note first.");
  capture.click();
  capture.checkVisibility() && flashSaved(capture);
}

//: `flashSaved` and `saveWhatIsInFront` live here, at module scope, rather
//: than inside the keydown listener below where they were written.
//: `runShortcut` is the only caller of the second one now and is a top-level
//: function, so a declaration nested in that listener's callback would not be
//: in its scope at all.
  //: A short, non-blocking mark on the control a shortcut just pressed, so a
//: keyboard save is visibly a save rather than a key that did nothing. The
//: class is removed on the animation's own end rather than on a timer, so
//: two presses in a row both show, and at once under
//: reduced motion (the rule carries no animation there).
function flashSaved(el) {
  if (!el) return;
  el.classList.remove("just-saved");
  //: **The ring is added to the control's shadow, not swapped for it.**
  //: `box-shadow` is one property holding a list, so an animation on it
  //: replaces whatever the control already had. Measured on `#prefs-save`,
  //: whose resting shadow is `rgba(70,100,240,0.25) 0 2px 10px`: the ring
  //: dropped that glow for its whole duration and snapped it back at the end,
  //: which reads as the button flickering rather than acknowledging. The
  //: resting value is handed to the keyframes as a custom property and they
  //: draw it underneath the ring (07-whiteboard-misc.css). Read before the class
  //: goes on, or it is the animation's own first frame that comes back.
  const resting = getComputedStyle(el).boxShadow;
  el.style.setProperty("--just-saved-rest", resting && resting !== "none" ? resting : "0 0 #0000");
  // Reading a layout property between the remove and the add is what restarts
  // a CSS animation on an element that already has the class; without it a
  // second press inside the animation's own duration shows nothing.
  void el.offsetWidth;
  el.classList.add("just-saved");
  //: **Finished whether or not the ring ran.** Under the system's reduced
  //: motion `.just-saved` is `animation: none`, and an animation that never
  //: starts never ends: the class and the shadow stayed on the button, and
  //: every Ctrl+S left one more `animationend` listener that would never run
  //: (the review, 2026-09-27; `tests/test_motion_endings.py`). So it is
  //: finished at once when no ring is running, and otherwise when this
  //: ring's own `finished` settles, which a cancel (the control hidden
  //: mid-ring) settles too. The ring's promise rather than the element's
  //: events: a second press cancels the first ring, and that ring's cancel
  //: event, dispatched a frame later, would reach the second ring's
  //: listener. The token keeps a late first ring off the second one.
  const token = {};
  el._justSaved = token;
  const finish = () => {
    if (el._justSaved !== token) return;
    el._justSaved = null;
    el.classList.remove("just-saved");
    el.style.removeProperty("--just-saved-rest");
  };
  const ring = el.getAnimations().find((a) => a.animationName === "just-saved-ring");
  if (!ring) {
    finish();
    return;
  }
  ring.finished.then(finish, finish);
}
