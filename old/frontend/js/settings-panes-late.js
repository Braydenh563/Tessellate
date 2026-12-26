// settings-panes-late.js: functions of settings-panes.js that only lazy files call (L-general-153: boot bytes in functions nothing runs before a gesture).
// Moved out for the boot gzip budget; listed first in every bundle (lazy-entries.js, app.js) that carries one of their callers.

function markPrefsDirty() {
  clearTimeout(prefsAutoSaveTimer);
  prefsAutoSaveTimer = setTimeout(() => savePrefs({ quiet: true }), 700);
  if (prefsDirty) return;
  prefsDirty = true;
  const button = $("prefs-save");
  if (button) {
    button.classList.add("primary");
    button.textContent = "Save preferences";
  }
  const note = $("prefs-unsaved");
  if (note) note.classList.remove("hidden");
  const status = $("prefs-status");
  if (status) status.textContent = "";
}
