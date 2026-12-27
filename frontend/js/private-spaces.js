// private-spaces.js: private spaces in the window (INBOX 1727). Lazy: the
// first switch into a private space, the Edit space dialog, or a move out of
// one loads it (`LAZY_MODULES.privateSpaces`, lazy-entries.js). One name in
// the shared scope, `privateSpaces(action, ...)`, since the scope is at its cap.
//
// The server holds the lock (core/spacelock.py): a locked private space is
// out of every read. This file asks for the vault password (or the PIN, on
// this computer), reports the person's own input so the idle minutes count
// only real idleness, locks on close, and asks the two-way question when
// something leaves a private space.
(() => {
  const state = { status: null, touched: 0, watching: false };

  //: Locking or unlocking changes what the whole notebook shows, so the one full re-read is here: the notes, the
  //: chats' names, the tab on screen and the Notes sub-tab last shown (its goals and tasks stood after a lock).
  async function reread() {
    paintShut();
    await loadEntries().catch(() => {});
    await Promise.allSettled([loadConversationList(), refreshActiveTab(), showLazyNotesSection.again()]);
  }

  //: **A locked space says so** (a first-time tester, 2026-12-26): it read "0 notes" and "No goals yet", as an empty
  //: one does, with no way in. Its reads are empty and its writes refused, so its page stands in for every tab.
  function paintShut() {
    const space = spacesCache.find((s) => s.id === activeSpaceId());
    const shut = Boolean(space?.is_private && state.status && !state.status.open);
    document.body.classList.toggle("space-shut", shut);
    //: What seals its typed words on the way out (vault-unlock.js, kept-words.js), here before the server can be gone.
    if (space?.is_private) for (const part of ["vault", "heldFiles"]) ensureModule(part);
    let page = $("space-shut");
    if (!page && !shut) return;
    if (!page) {
      page = document.createElement("section");
      page.id = "space-shut";
      page.className = "empty-state";
      page.setAttribute("aria-labelledby", "space-shut-title");
      page.innerHTML = '<span class="empty-icon" aria-hidden="true"><i class="ph ph-lock-simple"></i></span><h2 class="empty-title" id="space-shut-title"></h2><p>Unlock it to see what is in it.</p>';
      page.append(smallButton("ph:lock-open Unlock", "Unlock private spaces", unlock, false));
      $("app-main").prepend(page);
    }
    $("space-shut-title").textContent = `${space?.name || "This space"} is locked`;
  }
  document.addEventListener("spacechange", paintShut);

  //: Every word to the lock itself: open, still here, shut.
  function tell(path, opts = {}) {
    return apiJson(path, { method: "POST", ...opts });
  }

  async function status() {
    state.status = await apiJson("/private-spaces/status", { silent: true }).catch(() => null);
    return state.status;
  }

  //: The lock card in its prompt mode, the recipe every password prompt here uses.
  async function unlock() {
    const known = await status();
    const asked = askPasswordPrompt({
      title: "Unlock private spaces",
      message: known?.pin
        ? "Your password or your PIN opens every private space."
        : "Your password opens every private space.",
      submitLabel: "Unlock",
      submit: (secret) =>
        tell("/private-spaces/unlock", { body: JSON.stringify({ secret }), ownsAuthErrors: true }),
    });
    if (known?.pin) {
      $("lock-password").placeholder = "Password or PIN";
      $("lock-password").setAttribute("aria-label", "Password or PIN");
    }
    //: Windows Hello's button on this card while it is asking (hello-unlock.js).
    if (known?.hello) ACTIONS.hello?.("space", asked);
    if (!(await asked)) return false;
    //: `watch` reads the touch against this.
    state.status = { ...(state.status || {}), open: true };
    vaultOpen = true;
    state.touched = Date.now();
    watch();
    if (state.said) dismissToast(state.said); // "locked", with an Unlock no longer needed
    toast("Private spaces unlocked.");
    await reread();
    //: The Unlock pressed went with the locked page: the keys go to the tab that came in its place.
    if (document.activeElement === document.body) document.querySelector('#app-main > [role="tabpanel"]:not(.hidden)')?.focus({ preventScroll: true });
    document.dispatchEvent(new CustomEvent("private-spaces-open")); // words sealed under this lock come back (kept-words.js)
    return true;
  }

  //: A private document opened by any route (a link, a reload) starts the watch (L-documents-185).
  async function seen() {
    if ((await status())?.open) watch();
  }

  async function enter() {
    const known = await status();
    paintShut();
    if (known?.open) return watch() || true;
    const opened = await unlock();
    if (!opened) $("space-shut")?.querySelector("button").focus();
    return opened;
  }

  //: The person's own input keeps them open, at most one report a minute;
  //: the app's polls never do. The report's answer is how the window learns
  //: the server locked them meanwhile; `arm` asks once the idle minutes are up.
  function watch() {
    if (state.watching) return arm();
    state.watching = true;
    const report = async () => {
      if (Date.now() - state.touched < 60e3) return;
      state.touched = Date.now();
      const was = state.status?.open;
      const now = await tell("/private-spaces/touch", { silent: true }).catch(backgroundWriteFailed);
      if (!now) return;
      state.status = { ...(state.status || {}), open: now.open };
      if (was && !now.open) return closed();
      if (now.open) arm();
    };
    for (const kind of ["pointerdown", "keydown", "wheel"]) document.addEventListener(kind, report, { passive: true, capture: true });
    arm();
  }

  //: **Nobody at the keyboard is when the idle lock matters** (L-documents-185): a private
  //: document stayed on screen until the next input reported. One timeout (not a wake source)
  //: asks the status, which never touches, just after the idle minutes run out.
  function arm(wait = null) {
    clearTimeout(state.timer);
    if (!state.status?.open) return;
    const idle = (state.status.idle_minutes || 10) * 60e3;
    state.timer = setTimeout(async () => {
      const was = state.status;
      const now = await status();
      if (!now) state.status = was;
      if (now && !now.open) return closed();
      //: Still open (some other use kept it so): asked again a minute on.
      arm(60e3);
    }, wait ?? Math.max(1e3, state.touched + idle + 2e3 - Date.now()));
  }

  //: The space menu's own way to lock before stepping away; one password opens them all, so they lock together.
  async function lock() {
    if (!(await status())?.open) return toastAction("Private spaces are locked already.", "Unlock", unlock);
    await tell("/private-spaces/lock");
    return closed();
  }

  //: The one "private spaces closed" moment: every surface holding private words listens to
  //: `private-spaces-closed` (the open document goes, documents-save.js). Also from a 423.
  async function closed() {
    clearTimeout(state.timer);
    const was = state.status?.open;
    state.status = { ...(state.status || {}), open: false };
    document.dispatchEvent(new CustomEvent("private-spaces-closed"));
    if (was === false) return;
    await reread();
    state.said = toastAction("Private spaces locked.", "Unlock", unlock);
  }

  //: Two answers and a way out: "Keep it private" is the default and holds
  //: the focus (the dialog's Cancel), Escape leaves with nothing changed.
  async function askKeep(noun) {
    const answer = await confirmDialog(
      `Keep ${noun} private?\n\nOutside the private space it stays sealed unless you make it ordinary.`,
      { confirmLabel: "Make it ordinary", cancelLabel: "Keep it private", danger: false }
    );
    return answer === undefined ? null : answer === false;
  }

  async function setPrivate(space, on) {
    let body = { private: on };
    if (on) {
      const counts = await apiJson(`/spaces/${encodeURIComponent(space.id)}/counts`).catch(() => null);
      const n = (counts?.notes || 0) + (counts?.documents || 0);
      const what = !counts ? "Everything in it is" : n === 1 ? "The 1 item in it is" : `The ${n} items in it are`;
      const ok = await confirmDialog(
        `Make ${space.name} private?\n\n${what} sealed with your password, and stay out of search, the graph, Atlas and exports while it is locked.`,
        { confirmLabel: "Make it private", danger: false }
      );
      if (!ok) return false;
    } else {
      const keep = await askKeep("everything in it");
      if (keep === null) return false;
      body = { private: false, keep_private: keep };
    }
    const send = () => api(`/spaces/${encodeURIComponent(space.id)}/private`, { method: "PUT", body: JSON.stringify(body) });
    let answer = await send();
    if (answer.status === 423 && (await unlock())) answer = await send();
    if (!answer.ok) throw new Error((await answer.json().catch(() => ({})))?.detail?.detail || "Couldn't change that space.");
    toast(on ? `${space.name} is private now.` : `${space.name} is an ordinary space now.`);
    if (on) offerFreshBackup();
    return true;
  }

  //: The Edit space dialog's Save (bound in spaces-find.js, which hands over its field marker).
  async function save(fail) {
    const id = $("space-edit-id").value;
    const name = $("space-edit-name").value.trim();
    $("space-edit-error").textContent = "";
    $("space-edit-name").removeAttribute("aria-invalid");
    if (!name) return fail("Give the space a name.");
    const was = JSON.parse($("space-edit-dialog").dataset.was || "{}");
    const wantPrivate = $("space-edit-private").checked;
    try {
      const now = { name, icon: $("space-edit-icon").value };
      await apiJson(`/spaces/${encodeURIComponent(id)}`, { method: "PUT", body: JSON.stringify(now) });
      await lazyScript("/js/saved-words.js");
      if (name !== was.name) await savedWords.read(); // a saved `space:` followed the new name
      const drawn = () => Promise.all([loadSpaces(), savedWords.read()]);
      pushRequestUndo(`Renamed the space to “${name}”`, `/spaces/${encodeURIComponent(id)}`, "PUT", { name: was.name, icon: was.icon }, now, drawn);
      if (wantPrivate !== was.isPrivate) {
        if (!(await setPrivate({ id, name }, wantPrivate))) return ($("space-edit-private").checked = was.isPrivate);
        reread();
      }
      $("space-edit-dialog").close();
      await loadSpaces();
      if (wantPrivate) document.dispatchEvent(new CustomEvent("space-private")); // a board's waiting changes go under its lock
    } catch (err) {
      fail(err.message);
    }
  }

  //: The Private switch (`label.setting-check`) and the dialog head's '?'
  //: (`data-help-for`), built on the first open rather than shipped in the
  //: page (the boot document's element cap). `prefix` is the dialog's.
  function mount(prefix) {
    if (!$(`${prefix}-private`)) {
      const row = document.createElement("label");
      row.className = "setting-check space-private-row";
      row.htmlFor = `${prefix}-private`;
      const input = document.createElement("input");
      input.type = "checkbox";
      input.id = `${prefix}-private`;
      input.setAttribute("role", "switch");
      const words = document.createElement("span");
      const hint = document.createElement("small");
      hint.className = "muted";
      hint.textContent = "Sealed with your password, hidden until you unlock it.";
      words.append("Private ", hint);
      row.append(input, words);
      $(`${prefix}-error`).before(row);
      const head = $(`${prefix}-dialog`).querySelector(".dialog-head");
      const help = document.createElement("button");
      help.type = "button";
      help.className = "icon-only ghost small graph-help-toggle";
      help.setAttribute("data-help-for", `${prefix}-help`);
      help.setAttribute("aria-controls", `${prefix}-help`);
      help.setAttribute("aria-expanded", "false");
      help.title = "What a private space does";
      help.setAttribute("aria-label", help.title);
      const mark = document.createElement("i");
      mark.className = "ph ph-question";
      mark.setAttribute("aria-hidden", "true");
      help.appendChild(mark);
      head.querySelector(".dialog-head-actions").before(help);
      const body = helpCard(`${prefix}-help`, "What a private space does", "Keeps everything in this space locked with your password.", [
        ["Locked", "Notes, documents and boards. Search and Atlas cannot see them."],
        ["Open it", "With your password, or your PIN on this computer."],
        ["Locks again", "By itself after a while, and when you close the app."],
      ], "private-spaces");
      head.after(body);
      initHelpToggles(head);
    }
    if (prefix === "space-create") $("space-create-private").checked = false;
  }

  function edit(id) {
    const { name, icon, is_private: isPrivate } = spacesCache.find((space) => space.id === id);
    mount("space-edit");
    $("space-edit-id").value = id;
    $("space-edit-name").value = name;
    $("space-edit-icon").value = icon;
    $("space-edit-private").checked = Boolean(isPrivate);
    //: The default space is where a deleted space's notes land: never private.
    $("space-edit-private").disabled = id === "default";
    $("space-edit-dialog").dataset.was = JSON.stringify({ name, icon, isPrivate: Boolean(isPrivate) });
    $("space-edit-error").textContent = "";
    //: Built on first open, not shipped in index.html (the boot element cap).
    if (!$("space-edit-export")) {
      $("space-edit-dialog").querySelector(".space-dialog-actions").insertAdjacentHTML("afterbegin",
        `<button type="button" class="ghost small" id="space-edit-export" title="Download this space as a zip" aria-description="Download this space's notes, documents and boards as a zip"><i class="ph ph-export ph-lead" aria-hidden="true"></i>Export this space</button>`);
    }
    $("space-edit-export").onclick = () => exportSpace(id);
    spaceIconChoice($("space-edit-icon-picker"), $("space-edit-icon"));
    $("space-edit-dialog").showModal();
    $("space-edit-name").focus();
  }

  //: One space as a zip: its notes, documents and boards and nothing from
  //: another space (L-world-class-22); the one way a space leaves, from the
  //: space menu's row and Edit space alike (L-world-class-923). A locked private space asks to unlock first.
  async function exportSpace(id) {
    await ensureModule("skills");
    //: A locked space has nothing to count: unlock before asking about its private notes.
    const peek = await api(`/export/private?kind=folder&space=${encodeURIComponent(id)}`, { silent: true });
    if (peek.status === 423 && !(await unlock())) return;
    const asked = await askPrivateExport([], "folder", id);
    if (!asked) return;
    const send = () => api(`/spaces/${encodeURIComponent(id)}/export?leave_private=${asked.leave}`, { silent: true });
    let got = await send();
    if (got.status === 423 && (await unlock())) got = await send();
    if (!got.ok) {
      toast("That space could not be exported.");
      return;
    }
    const name = spacesCache.find((space) => space.id === id)?.name || "space";
    await saveFile(`tessellate-${name.replace(/[^\p{L}\p{M}\p{N}_-]+/gu, "-").replace(/^-+|-+$/g, "") || "space"}.zip`, await got.blob());
  }

  //: Always on close: the window going away locks them, whatever the idle clock says.
  window.addEventListener("pagehide", () => {
    api("/private-spaces/lock", { method: "POST", keepalive: true, silent: true, readOnly: true }).catch(backgroundWriteFailed);
  });

  const ACTIONS = { edit, enter, lock, unlock, askKeep, mount, save, closed, seen, export: exportSpace };
  function privateSpaces(action, ...args) {
    return ACTIONS[action]?.(...args);
  }
  //: hello-unlock.js, the next file in the bundle, adds `hello` here.
  privateSpaces.actions = ACTIONS;

  //: The file's whole surface (ranked row 37a).
  Object.assign(window, { privateSpaces });
})();
