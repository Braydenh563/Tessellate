// settings-controls-maintenance.js: the maintenance pane and the theme preview helpers.
// Split out of settings-controls.js (L-world-class-914): wrapped, sharing `window.SettingsControlsKit` (`SC`) with its siblings, loaded after it in the `settingsControls` bundle (lazy-entries.js), in the order that list gives.

(() => {
  const SC = window.SettingsControlsKit;
  const { restartMemoryMap, wire } = SC;
  // ---- Settings, About, Maintenance (core/maintenance.py, core/doctor.py) ----
  //: The owner, 2026-10-11: "Can you add like buttons in settings to run them
  //: in like the about page??", about doctor, reinstall, tools and uninstall.
  //: Every route is this computer only (api/this_computer.py): on a phone the
  //: first read is refused and the rows carry the one note of markOtherDevice.
  const MAINTENANCE_MARKS = {
    ok: ["check-circle", "Passed"],
    warn: ["warning", "Worth a look"],
    x: ["x-circle", "Needs fixing"],
  };

  function maintenanceSay(text) {
    $("maintenance-status").textContent = text;
  }

  async function renderMaintenance() {
    const buttons = [...$("maintenance-actions").querySelectorAll("button, #start-with-computer")];
    let state;
    try {
      state = await apiJson("/system/maintenance");
    } catch (error) {
      $("maintenance-reinstall-row").classList.add("hidden");
      if (window.whyHeldBack?.()) return; // the note above the rows says so already
      for (const button of buttons) button.disabled = true;
      maintenanceSay(error.message || "Couldn't read this computer's state.");
      $("maintenance-status").append(" ", smallButton("ph:arrow-clockwise Try again", "Read this computer's state again", () => renderMaintenance()));
      return;
    }
    for (const button of buttons) button.disabled = false;
    //: The installer's copy has no .venv to rebuild: no row, and the '?'
    //: says its Repair shortcut is the way.
    $("maintenance-reinstall").closest(".setting-row").classList.toggle("hidden", !state.source);
    $("maintenance-reinstall-row").classList.toggle("hidden", !(state.source && state.reinstall_pending));
    $("maintenance-uninstall").dataset.plan = JSON.stringify(state.uninstall || {});
    $("start-with-computer").checked = Boolean(state.start_with);
    maintenanceSay("");
  }

  function maintenanceDoctorRow(row) {
    const el = document.createElement("div");
    el.className = "setting-row doctor-row";
    const label = document.createElement("div");
    label.className = "setting-label";
    const name = document.createElement("span");
    const [icon, words] = MAINTENANCE_MARKS[row.status] || MAINTENANCE_MARKS.warn;
    const mark = document.createElement("i");
    mark.className = `ph ph-${icon} doctor-mark is-${row.status in MAINTENANCE_MARKS ? row.status : "warn"}`;
    mark.setAttribute("role", "img");
    mark.setAttribute("aria-label", words);
    name.append(mark, document.createTextNode(` ${row.label}`));
    label.appendChild(name);
    if (row.fix) {
      const fix = document.createElement("small");
      fix.className = "muted";
      fix.textContent = row.fix;
      label.appendChild(fix);
    }
    const value = document.createElement("span");
    value.className = "setting-control muted";
    value.textContent = row.value;
    el.append(label, value);
    const repair = row.repair && DOCTOR_REPAIRS[row.repair];
    if (repair && row.status !== "ok") {
      const fix = document.createElement("button");
      fix.type = "button";
      fix.className = "ghost small";
      fix.dataset.doctorRepair = row.repair;
      fix.textContent = repair.label;
      fix.title = repair.title;
      fix.addEventListener("click", async () => {
        fix.disabled = true;
        try {
          await repair.run();
          if (repair.again) runMaintenanceDoctor();
        } catch (error) {
          toast(error.message || "That did not work.", true);
        } finally {
          fix.disabled = false;
        }
      });
      el.appendChild(fix);
    }
    return el;
  }

  //: The button a warning row can carry (core/doctor.py `REPAIRS`, L-general-700), each the same call its own Settings pane makes.
  const DOCTOR_REPAIRS = {
    "start-searxng": { label: "Start SearXNG", title: "Start the bundled SearXNG", again: true, run: () => ensureModule("webClip").then(() => startSearxng(false, toast)) },
    "open-models": { label: "Open Models", title: "Settings, Models", again: false, run: async () => openSettingsModal("models") },
    reindex: { label: "Rebuild search index", title: "Read every note again for search", again: true, run: () => ensureModule("statusSettings").then(() => startReindex()) }, //: A call after its bundle loads: startReindex is in lazy status-settings.js, so naming it at load threw.
  };

  async function runMaintenanceDoctor() {
    const button = $("maintenance-doctor");
    const box = $("maintenance-doctor-rows");
    button.disabled = true;
    maintenanceSay("Checking…");
    try {
      const result = await apiJson("/system/doctor");
      box.replaceChildren(...result.rows.map(maintenanceDoctorRow));
      box.classList.remove("hidden");
      const time = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", ...clockOptions() });
      const worth = result.rows.filter((row) => row.status === "warn").length;
      maintenanceSay(
        result.failed
          ? `Checked at ${time}. Something below needs fixing: each cross says what to do.`
          : worth
            ? `Checked at ${time}. Nothing is broken; ${worth} worth a look.`
            : `Checked at ${time}. Everything checks out.`
      );
    } catch (error) {
      maintenanceSay(error.message || "Couldn't run the checks.");
    } finally {
      button.disabled = false;
    }
  }

  async function setMaintenanceReinstall(enabled) {
    try {
      const result = await apiJson("/system/reinstall-on-start", {
        method: "POST",
        body: JSON.stringify({ enabled }),
      });
      $("maintenance-reinstall-row").classList.toggle("hidden", !result.reinstall_pending);
      maintenanceSay(result.reinstall_pending ? "" : "Reinstall cancelled. The next start is an ordinary one.");
    } catch (error) {
      maintenanceSay(error.message || "Couldn't set the reinstall.");
    }
  }

  async function openMaintenanceFolder() {
    try {
      const result = await apiJson("/system/open-logs-folder", { method: "POST" });
      maintenanceSay(`Opened ${result.path}`);
    } catch (error) {
      maintenanceSay(error.message || "Couldn't open the launcher logs.");
    }
  }

  async function makeMaintenanceShortcut() {
    try {
      const result = await apiJson("/system/desktop-shortcut", { method: "POST" });
      maintenanceSay(`Shortcut made: ${result.desktop_copy || result.path}`);
    } catch (error) {
      maintenanceSay(error.message || "Couldn't make the shortcut.");
    }
  }

  //: The switch shows what the system's own list holds, so a refusal puts it back (core/start_with.py).
  async function setStartWithComputer(event) {
    const box = event.target;
    box.disabled = true;
    try {
      await lazyScript("/js/reminder-notify.js");
      box.checked = await offerStartWith.change(box.checked);
      maintenanceSay(box.checked ? "Tessellate starts the next time you sign in." : "Tessellate no longer starts with this computer.");
    } catch (error) {
      box.checked = !box.checked;
      maintenanceSay(error.message || "Couldn't change the start-up list.");
    } finally {
      box.disabled = false;
    }
  }

  //: **Uninstall is never one click** (the brief): a dialog with the steps,
  //: the command for this computer with Copy, and Export my notes first.
  function openUninstallSteps() {
    let plan = {};
    try {
      plan = JSON.parse($("maintenance-uninstall").dataset.plan || "{}");
    } catch {
      plan = {};
    }
    const overlay = document.createElement("div");
    overlay.className = "modal-overlay confirm-overlay";
    overlay.setAttribute("role", "dialog");
    overlay.setAttribute("aria-modal", "true");
    overlay.setAttribute("aria-label", "Uninstall");
    const card = document.createElement("div");
    card.className = "card modal-card confirm-card uninstall-card";
    const { close, open } = dialogLife(overlay);
    const blurb = document.createElement("p");
    blurb.className = "muted empty-line";
    blurb.textContent = "Nothing is removed from here. These are the steps for this computer.";
    const steps = document.createElement("ol");
    steps.className = "uninstall-steps";
    for (const step of plan.steps || []) {
      const li = document.createElement("li");
      li.textContent = step;
      steps.appendChild(li);
    }
    card.append(dialogHead("Uninstall", close), blurb, steps);
    if (plan.command) {
      const row = document.createElement("div");
      row.className = "row uninstall-command-row";
      const code = document.createElement("code");
      code.className = "uninstall-command";
      code.textContent = plan.command;
      const copy = smallButton("ph:copy Copy", "Copy the command", () => copyToClipboard(plan.command, copy));
      row.append(code, copy);
      card.appendChild(row);
    }
    const footer = document.createElement("div");
    footer.className = "row confirm-actions";
    footer.append(
      smallButton("Close", "Close", close),
      smallButton("ph:export Export my notes first", "Open Settings, Import & export", () => {
        close();
        openSettingsModal("data", "export-folder");
      }, false)
    );
    card.appendChild(footer);
    overlay.appendChild(card);
    open();
    footer.querySelector("button:last-child")?.focus();
  }

  wire("maintenance-doctor").addEventListener("click", runMaintenanceDoctor);
  wire("maintenance-reinstall").addEventListener("click", () => setMaintenanceReinstall(true));
  wire("maintenance-reinstall-cancel").addEventListener("click", () => setMaintenanceReinstall(false));
  //: One restart mechanism (`restartMemoryMap`, `#about-restart`'s).
  wire("maintenance-restart").addEventListener("click", () => restartMemoryMap());
  wire("maintenance-logs").addEventListener("click", openMaintenanceFolder);
  wire("maintenance-shortcut").addEventListener("click", makeMaintenanceShortcut);
  wire("start-with-computer").addEventListener("change", setStartWithComputer);
  wire("maintenance-uninstall").addEventListener("click", openUninstallSteps);
  //: Settings, Appearance: the eye on a look (ledger 1451, 1452; INBOX 1300 C21, the owner: "if the eye preview buttons
  //: are there on the themes then the hover preview doesn't need to be a thing ... make sure that the preview ... undoes if
  //: the user switches tabs"). It shows the card's theme, palette or saved look on the whole app and holds it under a
  //: notice with Apply and Cancel; closing Settings, another section, leaving the window or a card chosen ends it. The
  //: look is worn by `settingsLook.wear` (settings-appearance.js), read ahead of the manual layer and never stored.
  function releaseThemeHold() {
    const card = settingsControlState.themeHold;
    settingsControlState.themeHold = null;
    if (card) markEye(card, false);
    const note = settingsControlState.themeNotice;
    settingsControlState.themeNotice = null;
    //: Keyboard focus in the notice goes back to the eye it came from.
    if (note?.contains(document.activeElement)) eyeOf(card)?.focus();
    if (note) dismissToast(note);
    if (card) settingsLook.wear(null);
  }
  settingsLook.endHold = releaseThemeHold;
  const eyeOf = (card) => card?.closest(".theme-card-cell, .saved-look")?.querySelector(".theme-eye");
  //: Escape takes off the look tried on and nothing else: it closed the whole window under it.
  document.addEventListener("keydown", (event) => {
    if (!settingsControlState.themeHold) return;
    const at = event.target.closest?.(".theme-preview-notice .toast-action, .theme-preview-notice .ghost");
    //: Tab between the two buttons: the open window takes every other Tab back into itself.
    const beside = event.key === "Tab" && (event.shiftKey ? at?.previousElementSibling : at?.nextElementSibling);
    if (event.key !== "Escape" && !beside) return;
    event.preventDefault();
    event.stopPropagation();
    if (beside) beside.focus();
    else releaseThemeHold();
  }, true);
  function markEye(card, on) {
    const eye = eyeOf(card);
    eye?.setAttribute("aria-pressed", String(on));
    eye?.classList.toggle("is-on", on);
  }
  //: The held preview's notice: the toast recipe with two actions, kept up
  //: until one is pressed (unstamped, so the stack never folds it away).
  function themePreviewNotice(card, what) {
    const box = toastHost();
    const note = document.createElement("div");
    note.className = "toast theme-preview-notice";
    note.setAttribute("role", "status");
    const text = document.createElement("span");
    text.className = "toast-msg";
    text.textContent = `Previewing ${what}.`;
    const apply = document.createElement("button");
    apply.type = "button";
    apply.className = "small toast-action";
    apply.textContent = "Apply";
    apply.addEventListener("click", () => {
      releaseThemeHold();
      //: The card's own press, with its Undo; the theme in use is worn again as designed, not turned off.
      if (card.dataset.preset) settingsLook.chooseTheme(card.dataset.preset);
      else card.click();
    });
    const cancel = document.createElement("button");
    cancel.type = "button";
    cancel.className = "ghost small";
    cancel.textContent = "Cancel";
    cancel.addEventListener("click", releaseThemeHold);
    note.append(text, toastActions(apply, cancel));
    settingsControlState.themeNotice = note;
    toastStack(box, () => box.appendChild(note));
  }
  function lookEye(card) {
    const label = card.dataset.saved || card.querySelector(".theme-card-name, .theme-name")?.textContent || "";
    const what = card.dataset.saved ? `your look ${label}` : `the ${label} ${card.dataset.preset ? "theme" : "palette"}`;
    const eye = document.createElement("button");
    eye.type = "button";
    eye.className = "theme-eye icon-only ghost quiet small";
    eye.title = `Preview ${what}`;
    eye.setAttribute("aria-label", `Preview ${what}`);
    eye.setAttribute("aria-pressed", "false");
    const icon = document.createElement("i");
    icon.className = "ph ph-eye";
    icon.setAttribute("aria-hidden", "true");
    eye.appendChild(icon);
    eye.addEventListener("click", (event) => {
      event.stopPropagation();
      const wasHeld = settingsControlState.themeHold === card;
      releaseThemeHold();
      if (wasHeld) return;
      settingsControlState.themeHold = card;
      markEye(card, true);
      settingsLook.wear(card);
      themePreviewNotice(card, what);
      //: From the keyboard, on to Apply: the notice is outside the window, where Tab never came.
      if (!event.detail) settingsControlState.themeNotice.querySelector(".toast-action").focus();
    });
    return eye;
  }
  //: Every card that has none yet; `renderAppearance` and the saved looks call it after they draw.
  settingsLook.eyes = () => {
    for (const card of document.querySelectorAll("#theme-presets > .theme-card, #palette-grid > .theme-card")) {
      const cell = document.createElement("span");
      cell.className = "theme-card-cell";
      cell.classList.toggle("hidden", card.classList.contains("hidden"));
      card.before(cell);
      cell.append(card, lookEye(card));
    }
    for (const card of document.querySelectorAll("#custom-themes [data-saved]")) {
      const foot = card.parentElement.querySelector(".saved-look-foot");
      if (!foot.querySelector(".theme-eye")) foot.lastElementChild.before(lookEye(card));
    }
  };
  (() => {
    settingsLook.eyes();
    //: The ways out that are not the notice's buttons.
    const close = closeSettingsModal;
    closeSettingsModal = function closeSettingsModalEndingPreview() {
      if (settingsControlState.themeHold) releaseThemeHold();
      //: Closed, panes stay five minutes, then park (L-general-498: parked at 600 ms, a reopen rebuilt 3,180 nodes).
      clearTimeout(settingsControlState.parkTimer);
      const left = [...SETTINGS_SECTIONS]; //: one a task: all of them in one held the page 66 ms at 4x
      settingsControlState.parkTimer = setTimeout(function park() {
        if (!left.length || !$("settings-modal").classList.contains("hidden")) return;
        SURFACES.park(`settings-${left.shift()}`);
        settingsControlState.parkTimer = setTimeout(park, 50);
      }, 300000);
      return close();
    };
    const show = showSettingsSection;
    showSettingsSection = function showSettingsSectionEndingPreview(name, settle) {
      if (settingsControlState.themeHold && name !== currentSettingsSection) releaseThemeHold();
      return show(name, settle);
    };
    //: settings.js hangs helpers on the function (`showSettingsSection.loadCurrencyRates`) and calls them through the global name, which is now this wrapper: copy them over or opening Search and index throws.
    Object.assign(showSettingsSection, show);
    document.addEventListener("visibilitychange", () => {
      if (document.hidden && settingsControlState.themeHold) releaseThemeHold();
    });
    //: Capture: a card chosen ends the preview before its own click applies it.
    for (const id of ["theme-presets", "palette-grid", "custom-themes"]) wire(id).addEventListener("click", (event) => {
      if (settingsControlState.themeHold && !event.target.closest?.(".theme-eye")) releaseThemeHold();
    }, true);
  })();
  wire("theme-surprise").addEventListener("click", () => {
    const active = activeThemePreset();
    const names = offeredThemes().filter((n) => n !== active);
    const pick = names[Math.floor(Math.random() * names.length)];
    settingsLook.lookFile.changeWithUndo("Random theme", `${THEME_PRESETS[pick].label} theme. Press Random theme again for another.`, () => {
      applyThemePreset(pick, true);
      renderAppearance();
    });
    document.querySelector(`#theme-presets [data-preset="${pick}"]`)?.scrollIntoView({ block: "nearest" });
  });

  //: Logs, from a job history row and the empty log (moved out of boot code, the
  //: gzip budget): the row's button awaits this file through openSettingsModal.
  async function openTaskLog(item) {
    await openSettingsModal("logs");
    const filter = $("log-filter");
    //: The run's id, which its log lines carry in brackets (jobruns.py), so the
    //: lines shown are this run's. An older entry without one falls back to words.
    settingsLook.logFilterFromRun = !!item.run_id;
    filter.value = item.run_id ? `[${item.run_id}]` : /\(([^)]+)\)/.exec(item.label || "")?.[1] || item.name || item.label || "";
    filter.dispatchEvent(new Event("input"));
    //: The button that sent us here is in the pane just left: the keyboard goes
    //: to the filter, which is what the pane now shows (audit 1031 HR21).
    filter.focus({ preventScroll: true });
  }

  wire("logs-empty-clear").addEventListener("click", () => {
    settingsLook.logFilterFromRun = false;
    $("log-filter").value = "";
    $("log-level").value = "all";
    $("log-source").value = "all";
    renderActiveLogView();
  });
  Object.assign(window, { openTaskLog, releaseThemeHold, renderMaintenance });
})();
