// lock-prompt.js: the lock screen's card in its prompt mode, asking the password for one action.
// Moved out of app.js for the boot-script gzip cap (L624, test_static_compression): every caller
// runs after a click, so it is lazy (`LAZY_MODULES.lockPrompt`, a stand-in in lazy-entries.js) and off the boot page. The
// `lockPrompt` state it sets stays in app.js, where the lock screen needs it at boot.

//: The lock screen's card asking for the password for one action, over
//: whatever is open, with a way out. `submit(password)` throws to show its
//: message under the field. `data-mode="prompt"` is set before the overlay
//: is shown: the document editor's lock watcher (documents.js) reads it, and
//: a prompt is not a lock.
function askPasswordPrompt({ title, message, submitLabel, submit }) {
  settleLockPrompt(false);
  const overlay = $("lock-overlay");
  return new Promise((resolve) => {
    const settle = (done) => {
      lockPrompt = null;
      overlay.classList.remove("lock-prompt");
      $("lock-cancel").classList.add("hidden");
      $("lock-error").textContent = "";
      $("lock-password").value = "";
      if (overlay.dataset.mode === "prompt") {
        overlay.classList.add("hidden");
        overlay.dataset.mode = "unlock";
      }
      resolve(done);
    };
    lockPrompt = { submit, settle };
    overlay.dataset.mode = "prompt";
    overlay.classList.add("lock-prompt");
    $("lock-title").textContent = title;
    $("lock-message").textContent = message;
    $("lock-setup-note")?.classList.add("hidden");
    $("lock-submit").textContent = submitLabel;
    $("lock-cancel").classList.remove("hidden");
    $("lock-error").textContent = "";
    $("lock-password").value = "";
    $("lock-password").setAttribute("type", "password");
    $("lock-password").setAttribute("aria-label", "Password");
    $("lock-password").placeholder = "Password"; // a prompt never takes the PIN
    $("lock-password").autocomplete = "current-password";
    overlay.classList.remove("hidden");
  });
}
