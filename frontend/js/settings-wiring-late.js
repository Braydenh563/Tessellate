// settings-wiring-late.js: functions of settings-wiring.js that only lazy files call (L-general-153: boot bytes in functions nothing runs before a gesture).
// Moved out for the boot gzip budget; listed first in every bundle (lazy-entries.js, app.js) that carries one of their callers.

//: **Ctrl+S saves what is in front of you** (INBOX 74): Settings (the visible section's Save, or a ring on its nav button),
//: Documents (the document), Notes (the note). Called from `runShortcut`, so the `save` binding stays the one place
//: Ctrl+S is decided and rebinding works (`scratchpad/ui-sweeps/ctrlss4.js`).
function saveWhatIsInFront() {
  //: Settings: the Save on screen (by id suffix, else any button reading "Save"; a hidden section's buttons have no layout), else the ring goes on the section's nav button because it saves as you change it.
  if (settingsModalOpen()) {
    const buttons = [...document.querySelectorAll("#settings-modal button")].filter((el) => el.offsetParent && !el.disabled);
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
  capture.offsetParent && flashSaved(capture);
}
