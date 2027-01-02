// settings-controls.js: the click, change and input listeners of every control inside the Settings window. They were top-level `addEventListener`
// statements spread over skills.js, settings-panes.js, ai-tools.js,
// phone-shell.js, wiring.js, settings-wiring.js and spaces-find.js, and moved
// here on 2026-10-05 (the boot-script gzip budget, tests/test_static_compression.py):
// a control inside the window cannot be pressed before it opens.
//
// **Why this is safe.** The window opens in exactly one place,
// `openSettingsModal` (settings.js), and its first line awaits
// `ensureModule("settingsControls")` before the window is unhidden, so no
// control is on screen without its listener. Each statement is moved whole,
// with its comment, in the order the files loaded, so two listeners on one
// element (`pref-export-dir` has two) run in the order they did. No other
// file adds a listener to these elements, and nothing in the boot files
// clicks or dispatches on them.
//
// Only element listeners are here. The handlers they call (`savePrefs`,
// `applyBackendChoice`, ...) stay in the boot files, because other code calls
// them too, as do document-level listeners (Ctrl+S on Preferences, the
// `storage` event), which run with the window closed.
//
// Split on 2026-11-30 (L-world-class-914): seven wrapped siblings share `window.SettingsControlsKit` (`SC`)
// and load after this file in the `settingsControls` bundle (lazy-entries.js).
(() => {
  window.SettingsControlsKit ||= {};
  const SC = window.SettingsControlsKit;
  //: Built here if nothing asked for a control first (settings-body.js; INBOX 1501), so every `$` finds its element.
  surfaceBuild("settings");
  //: The panes are surfaces of their own (L675): a control's listener waits for its pane to be built.
  const wire = (id) => ({ addEventListener: (...args) => SURFACES.wire(id, ...args) });
  //: **A press is never lost to a file still arriving.** A control marked `data-late` is wired by a file fetched after
  //: the window shows (`settingsUi`, settings-rows.js): seen on Windows, Export settings pressed in the first second did
  //: nothing and said nothing. Such a press waits for those files here and is made again (tests/test_settings_late_press.py).
  const settingsWindow = $("settings-modal");
  const lateFiles = async () => (await ensureModule("settingsUi")) && lazyScript("/js/settings-rows.js");
  const holdLatePress = (event) => {
    const control = event.target.closest?.("[data-late]");
    if (!control) return;
    event.stopPropagation();
    lateFiles().then((ok) => {
      settingsWindow.removeEventListener("click", holdLatePress, true);
      if (ok) control.click();
    });
  };
  settingsWindow.addEventListener("click", holdLatePress, true);
  //: Moving an ask-once question's switch here is its answer, said as one (L-world-class-943).
  const firstRunAnswered = (question) => {
    if (prefsCache?.[`${question}_choice_made`] !== false) return;
    apiJson("/preferences", { method: "PUT", body: JSON.stringify({ answered: question }) })
      .then((saved) => Object.assign(prefsCache, saved))
      .catch((error) => toast(error.message || voiceLine("failed", "save that answer"), true));
  };

  // ---- from skills.js ----

  wire("small-model-mode").addEventListener("change", async () => {
    const select = $("small-model-mode");
    const status = $("small-model-mode-status");
    if (status) setLabel(status, "ph:spin Saving…");
    try {
      prefsCache = await apiJson("/preferences", {
        method: "PUT",
        body: JSON.stringify({ small_model_mode: select.value }),
      });
    } catch (error) {
      if (status) {
        status.classList.add("error");
        status.textContent = error.message;
      }
      return;
    }
    if (!status) return;
    status.classList.remove("error");
    status.textContent =
      select.value === "on"
        ? "Every skill step is offered only the tool it names."
        : select.value === "off"
          ? "Every step is offered the skill's whole toolbox."
          : "Decided per run from the chat model's name.";
  });

  wire("run-budget-tokens").addEventListener("change", saveRunBudget);

  wire("run-budget-seconds").addEventListener("change", saveRunBudget);

  // ---- from settings-panes.js ----

  wire("account-allow-lan").addEventListener("change", async (event) => {
    const box = event.target;
    const wanted = box.checked;
    box.checked = !wanted; // the server's answer decides what it shows
    const state = await lanSwitch(wanted);
    if (state) renderLanState(state);
  });

  //: **The switch, in one place** (INBOX 896): Settings and the status bar's
  //: Other devices panel (lan-watch.js) both call this. On asks for the
  //: password, off asks nothing; the answer is the new state, or null. Since
  //: INBOX 900 the launcher's supervisor opens or closes the LAN port while
  //: the app runs and the route waits for it, so `restart_required` is true
  //: only for a server started without it (a `TESSELLATE_BIND` run).
  async function lanSwitch(wanted) {
    try {
      if (!wanted) {
        const off = await apiJson("/auth/lan-access", {
          method: "POST",
          body: JSON.stringify({ enabled: false }),
        });
        if (off.restart_required) {
          toastAction("Restart to close the app to other devices now.", "Restart now", () =>
            restartMemoryMap({ confirm: false })
          );
        } else {
          toast("Only this computer can open the app now.");
        }
        return off;
      }
      let reply = null;
      const done = await askPasswordPrompt({
        title: "Allow other devices",
        message: "Enter your password to let devices on this network open the app. They will need it too.",
        submitLabel: "Allow",
        submit: async (password) => {
          reply = await apiJson("/auth/lan-access", {
            method: "POST",
            body: JSON.stringify({ enabled: true, current_password: password }),
            ownsAuthErrors: true,
          });
          return reply;
        },
      });
      if (!done || !reply) return null;
      if (reply.restart_required) {
        toastAction("Other devices can open the app after a restart.", "Restart now", () =>
          restartMemoryMap({ confirm: false })
        );
      } else if (reply.other_devices) {
        toast("Other devices on this network can open the app now, with your password.");
      } else {
        toast("On, and closed on this network until you trust it.");
      }
      return reply;
    } catch (error) {
      toast(error.message, true);
      return null;
    }
  }

  wire("account-lan-restart").addEventListener("click", () => restartMemoryMap({ confirm: false }));

  wire("account-lan-download").addEventListener("click", () => {
    window.location.assign("/auth/lan-certificate.pem");
  });

  wire("account-lan-regenerate").addEventListener("click", async () => {
    const ok = await confirmDialog(
      "Regenerate the certificate?\n\nEvery device that opened the app before warns once more, " +
        "with the new fingerprint to compare.",
      { confirmLabel: "Regenerate", danger: false }
    );
    if (!ok) return;
    try {
      renderLanState(await apiJson("/auth/lan-certificate", { method: "POST" }));
      toast("New certificate made. Compare its fingerprint on the other device.");
    } catch (error) {
      toast(error.message || voiceLine("failed", "make a new certificate"), true);
    }
  });

  wire("privacy-offline-lock").addEventListener("change", (e) => setPreference("offline_lock", e.target.checked));
  wire("privacy-refresh").addEventListener("click", () => renderPrivacyReceipt().catch(() => {}));

  wire("backup-retention").addEventListener("change", async (e) => {
    const status = $("backup-retention-status");
    const keep = Number(e.target.value);
    if (!numberFieldFine(e.target, status, "Keep")) return renderBackupRetention();
    try {
      const result = await apiJson("/backups/retention", {
        method: "PUT",
        body: JSON.stringify({ keep }),
      });
      let removed = result.removed;
      if (result.would_remove) {
        //: Deleting is its own yes (L-general-644); the number stays saved, and the next backup tidies the rest.
        const ask = `Delete ${nounCount(result.would_remove, "older backup")} now?\n\nThey cannot be brought back.`;
        if (await confirmDialog(ask, { confirmLabel: "Delete" })) {
          removed = (await apiJson("/backups/retention", { method: "PUT", body: JSON.stringify({ keep, confirm: true }) })).removed;
        }
      }
      status.textContent = removed ? `Saved: removed ${nounCount(removed, "old backup")}.` : result.would_remove ? `Saved. ${nounCount(result.would_remove, "older backup")} stay until the next backup.` : "Saved.";
      //: The number is a setting, so Ctrl+Z puts it back (L694); backups already removed stay removed.
      const was = Number(e.target.dataset.keep);
      e.target.dataset.keep = String(keep);
      if (was && was !== keep) {
        pushRequestUndo("Backups to keep", "/backups/retention", "PUT", { keep: was }, { keep }, () => {
          renderBackups();
          return renderBackupRetention();
        });
      }
      renderBackups();
    } catch (error) {
      status.textContent = error.message;
      renderBackupRetention(); // put the field back to what's actually saved
    }
  });

  // ---- from ai-tools.js ----

  wire("embedding-error-fix").addEventListener("click", runEmbeddingFallback);

  // ---- from phone-shell.js ----

  wire("account-change").addEventListener("click", changePassword);
  // Enter anywhere in the change-password form submits it.
  for (const id of ["account-current", "account-new", "account-confirm"]) {
    wire(id).addEventListener("keydown", (e) => {
      if (e.key === "Enter") changePassword();
    });
  }

  //: Here, not in the boot settings-panes.js (the gzip ratchet): Settings is its
  //: only door, and its fields are drawn before this file loads.
  async function changePassword() {
    const status = $("account-status");
    const current = $("account-current").value;
    const next = $("account-new").value;
    const confirmed = $("account-confirm").value;
    status.classList.remove("error");

    // Checked here as well as on the server, so a typo costs a moment rather
    // than a password you didn't mean to set.
    if (!current || !next) {
      status.classList.add("error");
      status.textContent = "Fill in your current and new password.";
      return;
    }
    if (next !== confirmed) {
      status.classList.add("error");
      status.textContent = "The two new passwords don't match.";
      return;
    }
    if (next.length < prefs.limits.password_min) {
      status.classList.add("error");
      status.textContent = `A new password needs at least ${prefs.limits.password_min} characters.`;
      return;
    }

    status.textContent = "Changing…";
    try {
      const result = await apiJson("/auth/change-password", {
        method: "POST",
        body: JSON.stringify({ current_password: current, new_password: next }),
        // A 401 here means "wrong current password", not "your session died".
        ownsAuthErrors: true,
      });
      // Changing the password invalidates every token, including this tab's.
      // The server hands back a fresh one so the change doesn't log you out of
      // the screen you just used to make it. Key must match authToken().
      prefs.set("token", result.token);
      $("account-current").value = "";
      $("account-new").value = "";
      $("account-confirm").value = "";
      status.textContent = result.warning || "Password changed.";
      if (result.pin_cleared) status.textContent += " Your PIN was removed; set it up again if you want one.";
      if (result.hello_cleared) status.textContent += " Windows Hello was turned off; turn it on again if you want it.";
      toast(
        result.other_sessions_ended
          ? `Password changed. Signed out ${nounCount(result.other_sessions_ended, "other session")}.`
          : "Password changed."
      );
      renderAccount().catch(() => {});
    } catch (error) {
      status.classList.add("error");
      status.textContent = error.message;
    }
  }

  //: "Set up a PIN for this computer" / "Change PIN": the PIN typed twice
  //: here, then the password on the lock card in prompt mode, like the
  //: recovery key. The server checks the digits again and keeps the PIN in the
  //: OS store (core/pinstore.py).
  wire("account-pin-set").addEventListener("click", async () => {
    const status = $("account-pin-status");
    status.classList.remove("error");
    const pin = $("account-pin-new").value;
    const fail = (text) => {
      status.classList.add("error");
      status.textContent = text;
    };
    if (!/^[0-9]{4,12}$/.test(pin)) return fail("A PIN is 4 to 12 digits.");
    if (pin !== $("account-pin-confirm").value) return fail("The two PINs don't match.");
    status.textContent = "";
    const done = await askPasswordPrompt({
      title: "Set up a PIN",
      message: "Enter your password to let a PIN unlock this computer.",
      submitLabel: "Set PIN",
      submit: (password) =>
        apiJson("/auth/pin", {
          method: "POST",
          body: JSON.stringify({ current_password: password, pin }),
          ownsAuthErrors: true,
        }),
    });
    if (!done) return;
    $("account-pin-new").value = "";
    $("account-pin-confirm").value = "";
    status.textContent = "PIN set for this computer.";
    renderAccount().catch(() => {});
  });

  //: "Forget PIN": the password too (removing it is a change to how this
  //: computer opens the notebook).
  wire("account-pin-forget").addEventListener("click", async () => {
    const status = $("account-pin-status");
    status.classList.remove("error");
    status.textContent = "";
    const done = await askPasswordPrompt({
      title: "Forget PIN",
      message: "Enter your password to remove the PIN from this computer.",
      submitLabel: "Forget PIN",
      submit: (password) =>
        apiJson("/auth/pin/forget", {
          method: "POST",
          body: JSON.stringify({ current_password: password }),
          ownsAuthErrors: true,
        }),
    });
    if (!done) return;
    status.textContent = "PIN removed. The lock screen asks for your password.";
    renderAccount().catch(() => {});
  });

  //: Re-encrypt private notes (WORLD_CLASS_PLAN, Placed 2026-09-09, 261's
  //: vault re-key, `POST /auth/rotate-vault-key`): a new key for every private
  //: note. Like Change password it ends every other session and hands this tab
  //: a fresh token, kept under the key `authToken()` reads.
  //: The password is asked on the lock card in prompt mode (DESIGN.md's recipe
  //: for one action's password; tests/test_lock_boundary.py), which carries the
  //: throttle, the error line under the field and the purge.
  wire("account-rekey").addEventListener("click", async () => {
    const status = $("account-rekey-status");
    status.classList.remove("error");
    status.textContent = "";
    if (!(await confirmDialog("Give every private note a new key? Other open sessions are signed out.", { confirmLabel: "Re-encrypt" }))) return;
    let result = null;
    const done = await askPasswordPrompt({
      title: "Re-encrypt private notes",
      message: "Enter your current password to give every private note a new key.",
      submitLabel: "Re-encrypt",
      submit: async (password) => {
        // 401 here is "wrong password", said beside the field.
        result = await apiJson("/auth/rotate-vault-key", {
          method: "POST",
          body: JSON.stringify({ current_password: password }),
          ownsAuthErrors: true,
        });
        return result;
      },
    });
    if (!done || !result) return;
    prefs.set("token", result.token);
    const n = result.notes_reencrypted;
    status.textContent = `Done: ${n} private note${n === 1 ? "" : "s"} on a new key.`;
    //: Sealed by a reset without the recovery key: left as they were (INBOX 663).
    if (result.notes_sealed) status.textContent += ` ${result.notes_sealed} sealed by a password reset stay as they were.`;
    //: The old recovery key wrapped the old key, so it is dead; a notebook
    //: that had one is handed its successor, shown once (INBOX 663).
    if (result.recovery_key) {
      renderAccount().catch(() => {});
      showRecoveryKey(result.recovery_key, {
        title: "Your new recovery key",
        lead: "Re-encrypting replaced your recovery key: the old one no longer works. Save this one away from this computer. It is shown only this once.",
      });
    }
  });

  //: Settings, Account and security: "Make a recovery key" / "Replace it" (INBOX 663).
  wire("account-recovery-make").addEventListener("click", () => makeRecoveryKey());

  //: "Ask for a password when the app opens". Off needs the current password,
  //: asked through the lock screen's card; on needs nothing.
  wire("account-password-on-open").addEventListener("change", async (e) => {
    const box = e.target;
    const wanted = box.checked;
    box.checked = !wanted; // the server's answer decides what it shows
    try {
      if (wanted) {
        await apiJson("/auth/password-on-open", {
          method: "POST",
          body: JSON.stringify({ enabled: true }),
        });
        autoSessionOffered = false;
        box.checked = true;
        toast("The app asks for your password when it opens.");
      } else {
        const done = await askPasswordPrompt({
          title: "Stop asking for a password",
          message: "Enter your password to open the app on this computer without it.",
          submitLabel: "Turn off",
          submit: (password) =>
            apiJson("/auth/password-on-open", {
              method: "POST",
              body: JSON.stringify({ enabled: false, current_password: password }),
              ownsAuthErrors: true,
            }),
        });
        if (done) {
          box.checked = false;
          toast("This computer opens the app without a password. Private notes still ask.");
        }
      }
    } catch (error) {
      toast(error.message, true);
    }
    renderAccount().catch(() => {});
  });

  wire("account-idle-ttl").addEventListener("change", (e) => {
    setPreference("session_idle_ttl_minutes", Number(e.target.value));
  });
  wire("account-private-idle").addEventListener("change", (e) => {
    setPreference("private_space_idle_minutes", Number(e.target.value));
  });

  wire("account-lock-all").addEventListener("click", async () => {
    //: With "Ask for a password when the app opens" off, this computer gets
    //: back in without one (only other devices and private notes need it).
    const back = autoSessionOffered
      ? "Other devices will need your password to get back in, and private notes will lock."
      : "You'll need your password to get back in.";
    if (!(await confirmDialog(`End every session, including this one? ${back}`))) return;
    try {
      await apiJson("/auth/lock-all", { method: "POST" });
    } catch (error) {
      //: Said, and the page stays: locking only this one looked like every session had ended.
      return toast(error.message || voiceLine("failed", "end the other sessions"), true);
    }
    prefs.remove("token");
    location.reload();
  });

  wire("local-only-ai").addEventListener("change", async (e) => {
    const on = e.target.checked;
    try {
      await apiJson("/preferences", { method: "PUT", body: JSON.stringify({ local_only_ai: on }) });
    } catch (error) {
      //: Not saved, so the switch goes back and nothing claims the lock is on.
      e.target.checked = !on;
      return toast(error.message, true);
    }
    // Say it plainly on the way out of the safe state. Turning the lock ON is
    // unremarkable; turning it OFF is the moment worth naming, because the app's
    // central promise stops being enforced at exactly that click.
    toast(
      on
        ? "Atlas is locked to this computer."
        : "Off: Tessellate will now let you point Atlas at a server on the internet."
    );
    refreshModelStatus();
  });

  wire("task-history-clear").addEventListener("click", async () => {
    await apiJson("/tasks/history/clear", { method: "POST" }).catch((e) =>
      toast(e.message, true)
    );
    renderTasks();
  });

  wire("app-quit").addEventListener("click", quitApp);

  // Web search saves on change rather than behind a Save button: there are two
  // controls, and a checkbox that needs a second click elsewhere to take effect
  // is the shape of "this control does nothing" that keeps getting reported.
  wire("pref-web-search").addEventListener("change", saveWebSearchSettings);

  wire("pref-searxng").addEventListener("change", saveWebSearchSettings);

  wire("pref-web-store").addEventListener("change", (e) => setPreference("web_store_enabled", e.target.checked));
  for (const [item, source] of Power.switches) {
    wire(`pref-power-${item}-${source}`).addEventListener("change", (e) => setPreference(`power_${item}_${source}`, e.target.checked).then(() => Power.apply()));
  }
  wire("pref-web-browser-reads").addEventListener("change", (e) => setPreference("web_browser_reads", e.target.checked));
  wire("pref-web-expand").addEventListener("change", (e) => setPreference("web_search_expand", e.target.checked));
  wire("web-store-clear").addEventListener("click", async () => {
    let done;
    try {
      done = await apiJson("/websearch/stored", { method: "DELETE" });
    } catch (error) {
      return toast(voiceLine("failed", "clear the kept pages", error.message), "info");
    }
    toast(`Cleared ${done.cleared} kept page${done.cleared === 1 ? "" : "s"}.`, "info");
  });

  wire("pref-update-check").addEventListener("change", (e) => {
    setPreference("update_check_enabled", e.target.checked).then(() => firstRunAnswered("update"));
  });

  wire("update-check-now").addEventListener("click", () => checkForUpdate());

  wire("update-apply-now").addEventListener("click", async () => {
    const button = $("update-apply-now");
    const status = $("update-check-status");
    button.disabled = true;
    const ok = await applyUpdateNow((state) => {
      if (status) {
        status.textContent = state.total_bytes
          ? `${state.step} (${Math.round((state.done_bytes / state.total_bytes) * 100)}%)`
          : state.step;
      }
    }, checkForUpdate.last?.apply_tag);
    if (!ok) {
      // Failed (offline, GitHub unreachable, no asset), never leave the
      // button stuck disabled over a real network error someone can just
      // retry once they're back online.
      button.disabled = false;
      toast((status && status.textContent) || voiceLine("failed", "apply the update"), true, { action: ["Try again", () => button.click()] });
    }
  });

  wire("pref-update-bar").addEventListener("change", (e) => {
    if (!e.target.checked) document.querySelector(".update-bar")?.remove();
    return setPreference("show_update_bar", e.target.checked);
  });

  wire("pref-auto-update").addEventListener("change", (e) => {
    setPreference("auto_update_enabled", e.target.checked).then(() => firstRunAnswered("update"));
  });

  wire("pref-update-channel-main").addEventListener("change", (e) =>
    setPreference("update_channel", e.target.checked ? "main" : "stable")
  );

  wire("pref-update-beta").addEventListener("change", (e) =>
    setPreference("update_beta", e.target.checked)
  );

  // "Choose a specific version…" fetches the release list only on demand, 
  // not on every Settings open, so leaving this tab open doesn't mean
  // repeated GitHub calls, same restraint as the rest of this app's opt-in
  // network features.
  wire("update-show-versions").addEventListener("click", async () => {
    const select = $("update-version-select");
    const installBtn = $("update-install-version");
    const status = $("update-version-status");
    setLabel(status, "ph:spin Loading releases…");
    const result = await apiJson("/update/releases", { silent: true }).catch(() => null);
    if (!result || !result.available) {
      select.classList.add("hidden");
      installBtn.classList.add("hidden");
      status.textContent =
        result?.reason === "channel_unavailable"
          ? "Not available while tracking the main branch."
          : result?.reason === "not_supported"
            ? "Only available for the packaged Windows app."
            : result?.reason === "disabled"
              ? "Turn on “Check GitHub for a newer version” first."
              : "Couldn't reach GitHub to list releases.";
      return;
    }
    select.innerHTML = "";
    select.dataset.current = result.current;
    for (const release of result.releases) {
      const option = document.createElement("option");
      option.value = release.tag;
      option.dataset.older = release.older ? "1" : "";
      option.dataset.cannotOpen = release.cannot_open;
      const mark = release.older ? (release.cannot_open ? " (older, cannot open this notebook)" : " (older)") : release.version === result.current ? " (current)" : "";
      //: The tag first: it is what installs, and a release's name can say anything.
      option.textContent = `${release.tag}${release.name === release.tag ? "" : `, ${release.name}`}${mark}`;
      select.appendChild(option);
    }
    select.classList.toggle("hidden", result.releases.length === 0);
    installBtn.classList.toggle("hidden", result.releases.length === 0);
    status.textContent = result.releases.length ? "" : "No installable releases found.";
  });

  wire("update-install-version").addEventListener("click", async () => {
    const select = $("update-version-select");
    const button = $("update-install-version");
    const status = $("update-version-status");
    const tag = select.value;
    if (!tag) return;
    const { cannotOpen } = select.selectedOptions[0].dataset;
    const older = Boolean(select.selectedOptions[0].dataset.older);
    //: Not newer, the running version again included: only this press may ask for it.
    const notNewer = older || tag === `v${select.dataset.current}`;
    if (notNewer && cannotOpen) {
      status.textContent = cannotOpen;
      return;
    }
    if (
      !(await confirmDialog(
        older
          ? `Install the older ${tag}?\n\nYou have ${select.dataset.current}. Your notes stay, and features added since then will be missing. ` +
              "Tessellate will close once the installer starts."
          : `Download and install ${tag} now? Tessellate will close once the installer starts.`,
        { confirmLabel: older ? "Install older version" : "Install" }
      ))
    ) {
      return;
    }
    button.disabled = true;
    select.disabled = true;
    const ok = await applyUpdateNow((state) => {
      status.textContent = state.total_bytes
        ? `${state.step} (${Math.round((state.done_bytes / state.total_bytes) * 100)}%)`
        : state.step;
    }, tag, notNewer);
    if (!ok) {
      button.disabled = false;
      select.disabled = false;
      toast(status.textContent || voiceLine("failed", "install that version"), true, { action: ["Try again", () => button.click()] });
    }
  });

  // Not a plain setPreference: switching Dev view/User view is meant to take
  // effect live, not just on the next launch (asked for directly: togglable
  // from Settings as well as the tray). /system/console-mode saves the same
  // preference and, in the desktop app on Windows, restarts the whole
  // process into the new console mode right after responding.
  wire("pref-show-console").addEventListener("change", async (e) => {
    const checked = e.target.checked;
    try {
      const result = await apiJson("/system/console-mode", {
        method: "POST",
        body: JSON.stringify({ show_console_on_startup: checked }),
      });
      if (prefsCache) prefsCache.show_console_on_startup = result.show_console_on_startup;
      toast(
        result.restarting
          ? `Switching to ${checked ? "Dev" : "User"} view: restarting…`
          : `Will switch to ${checked ? "Dev" : "User"} view next launch.`
      );
    } catch (error) {
      e.target.checked = !checked; // the change didn't take: don't leave the switch lying
      toast(error.message || voiceLine("failed", "switch view"), true);
    }
  });

  //: Settings, Data: the same clearing with a word first, and a beat so the toast
  //: is read before the page goes.
  wire("clear-app-cache").addEventListener("click", async (event) => {
    event.currentTarget.disabled = true;
    await clearAppCache();
    toast("The app has fresh files. Reloading.");
    setTimeout(() => location.reload(), 900);
  });

  wire("about-force-reload").addEventListener("click", forceReloadApp);

  //: `restartMemoryMap` (settings-panes.js): one restart mechanism shared with
  //: the LAN switch's own "Restart now" toast action, rather than two copies
  //: of "ask, restart, or say why not" drifting apart.
  wire("about-restart").addEventListener("click", () => restartMemoryMap());

  // Takes effect on the next close, not on a restart, the handler reads the
  // preference each time the window is closed rather than at launch, precisely
  // so this switch is not a "restart to apply" one.
  //: Read by the launcher on the next launch, before any window opens, so this
  //: is not a "restart to apply" switch either: it decides what the *next*
  //: double-click does.
  wire("pref-new-window-on-launch").addEventListener("change", (e) => {
    const checked = e.target.checked;
    setPreference("new_window_on_launch", checked);
    toast(
      checked
        ? "Launching again will open another window onto this notebook."
        : "Launching again will bring this window forward."
    );
  });

  wire("pref-close-to-tray").addEventListener("change", (e) => {
    const checked = e.target.checked;
    setPreference("close_to_tray", checked);
    toast(
      checked
        ? "Closing the window will keep Tessellate in the tray."
        : "Closing the window will quit Tessellate."
    );
  });

  wire("pref-desktop-companion").addEventListener("change", (e) => {
    const checked = e.target.checked;
    setPreference("desktop_companion", checked);
    toast(checked ? "Your companion will sit in the corner while the window is minimised or in the tray." : "The desktop companion is off.");
  });

  wire("exports-refresh").addEventListener("click", renderExportsList);

  wire("open-exports-folder").addEventListener("click", async () => {
    if (await ensureModule("notifications")) openNotifications.exportsFolder();
  });

  wire("pref-export-dir").addEventListener("blur", saveExportSaveDir);

  wire("pref-export-dir").addEventListener("keydown", (event) => {
    if (event.key === "Enter") $("pref-export-dir").blur();
  });

  wire("pref-export-dir-reset").addEventListener("click", () => {
    $("pref-export-dir").value = "";
    saveExportSaveDir();
  });

  // Each of these saves only its own key via `setPreference`, never
  // `savePrefs`, which rebuilds and re-sends every field on the Preferences
  // section's own form. That form may never have been rendered this session
  // (a fresh page load landing straight on Background tasks, say), and its
  // stale/default DOM values would silently overwrite whatever was really
  // saved the moment any one of these checkboxes changed.
  wire("pref-autonomous-tasks").addEventListener("change", (e) => {
    toggleAutonomousPanel();
    setPreference("autonomous_tasks_enabled", e.target.checked);
  });

  wire("pref-background-filing").addEventListener("change", (e) =>
    setPreference("background_filing", e.target.checked)
  );

  wire("pref-semantic-auto-install").addEventListener("change", (e) => {
    setPreference("semantic_auto_install", e.target.checked).then(() => firstRunAnswered("semantic"));
  });
  wire("pref-search-rerank").addEventListener("change", (e) => setPreference("search_rerank_enabled", e.target.checked));
  wire("pref-warm-search-model").addEventListener("change", (e) =>
    setPreference("warm_search_model_at_launch", e.target.checked)
  );
  wire("pref-writing-style").addEventListener("change", (e) => setPreference("writing_style", e.target.value));
  wire("pref-week-start").addEventListener("change", (e) => setPreference("week_start", e.target.value));
  for (const [id, key] of [["pref-briefing-frequency", "briefing_frequency"], ["pref-briefing-time", "briefing_time"]]) wire(id).addEventListener("change", (e) => e.target.value && setPreference(key, e.target.value));
  wire("pref-date-order").addEventListener("change", (e) => setPreference("date_order", e.target.value));
  //: The lists already on screen are drawn again in the new form (L-general-4738).
  wire("pref-time-format").addEventListener("change", (e) =>
    setPreference("time_format", e.target.value).then(() => {
      loadReminders();
      window.paintTimeline?.();
    }));
  //: When reminders ring (L-general-4740).
  const keepRing = (key, value) => value !== prefsCache[key] && setPreference(key, value).then(renderPrefs.ringChanged);
  //: 9:00 is the unset one, which follows the hour Adapt learned.
  wire("pref-reminder-time").addEventListener("change", (e) => e.target.value && keepRing("reminder_time", e.target.value === "09:00" ? "" : e.target.value));
  wire("pref-snooze-minutes").addEventListener("change", (e) => keepRing("snooze_minutes", Number(e.target.value)));
  for (const id of ["pref-quiet-hours", "pref-quiet-from", "pref-quiet-until"]) wire(id).addEventListener("change", async () => {
    const on = $("pref-quiet-hours").checked;
    await keepRing("quiet_hours", on ? `${$("pref-quiet-from").value || "22:00"}-${$("pref-quiet-until").value || "07:00"}` : "");
    //: Alarms set before they were marked as alarms are marked now, so they ring through it.
    if (on && (await ensureModule("utilities"))) utilityOps.alarm.read().catch(() => {});
  });
  wire("pref-before-includes-day").addEventListener("change", (e) => setPreference("before_includes_day", e.target.checked));
  wire("pref-birthday").addEventListener("change", (e) => setPreference("birthday", e.target.value));
  wire("pref-season-hemisphere").addEventListener("change", (e) => setPreference("season_hemisphere", e.target.value));
  //: The voice's live sample (CHAT_PLAN decision 72): the same three lines
  //: `composer_digest.sample` writes, kept equal by tests/test_answer_voice.py.
  const VOICE_SAMPLES = {
    natural: "You have four notes about uni. Nothing yet on assessments or due dates. Remind you to ask the tutor on Thursday?",
    professional: "Your notebook holds four notes on uni. The notes do not yet cover assessments or due dates. Set a reminder to ask the tutor on Thursday?",
    playful: "Found four notes about uni. No word yet on assessments or due dates. Want a nudge to ask the tutor on Thursday?",
    plain: "Four notes about uni. Not in your notes: assessments or due dates. Remind you to ask the tutor on Thursday?",
  };
  function showVoiceSample(voice) {
    $("pref-voice-sample").textContent = VOICE_SAMPLES[voice] || VOICE_SAMPLES.natural;
  }
  wire("pref-voice").addEventListener("change", (e) => {
    setPreference("composer_voice", e.target.value);
    showVoiceSample(e.target.value);
  });
  onSurface("settings-personas", () => showVoiceSample($("pref-voice").value));
  //: Decision 73: what an answer volunteers past itself.
  wire("pref-insight").addEventListener("change", (e) => setPreference("insight_level", e.target.value));

  //: Clamped here as the backend clamps it (5 to 60), so a typed 100 saves
  //: as 60 rather than being refused by the preferences schema.
  wire("pref-filing-wait").addEventListener("change", (e) => {
    const seconds = Math.max(5, Math.min(60, Math.round(Number(e.target.value) || 15)));
    e.target.value = seconds;
    setPreference("filing_wait_seconds", seconds);
  });

  wire("pref-filing-wait-reset").addEventListener("click", () => {
    $("pref-filing-wait").value = 15;
    setPreference("filing_wait_seconds", 15);
  });

  //: Section 17 row 3: the filing style reaches the filing prompt.
  wire("pref-filing-style").addEventListener("change", (e) => setPreference("filing_style", e.target.value));

  wire("pref-ai-first-filing").addEventListener("change", (e) =>
    setPreference("ai_first_filing", e.target.checked)
  );

  //: WORLD_CLASS 23, decision 6: sensitive notes file by their words only when on.
  wire("pref-auto-file-sensitive").addEventListener("change", (e) =>
    setPreference("auto_file_sensitive", e.target.checked)
  );

  wire("pref-ask-when-unsure").addEventListener("change", (e) =>
    setPreference("ask_when_unsure", e.target.checked)
  );

  //: INBOX 1695 (Q30): a new note is sealed from its first write; off by default.
  wire("pref-new-notes-private").addEventListener("change", (e) =>
    setPreference("new_notes_private", e.target.checked).then(() => {
      //: The Capture page's Private follows the setting until it is pressed (its draft key).
      if (!prefs.has("captureDraftPrivate")) createNoteSafely.lock?.sync($("entry-private"));
    })
  );

  //: INBOX 1695 (d): seal every ordinary note. The confirm says what private costs.
  wire("account-make-all-private").addEventListener("click", async () => {
    const status = $("account-make-all-status");
    status.classList.remove("error");
    status.textContent = "";
    const ask = "Make every note private? Private notes are locked with your password and left out of Ask, chat, filing and meaning search. You can make one readable again from its menu.";
    if (!(await confirmDialog(ask, { confirmLabel: "Make all private", danger: false }))) return;
    //: Signed in without a password, the key is not loaded: asked for before the line says it has begun.
    if (!(await ensureVaultOpen())) return;
    //: Two thousand notes take the better part of a minute: the line says it is under way, and a second press waits.
    status.textContent = "Making every note private. Many notes can take a minute.";
    $("account-make-all-private").disabled = true;
    try {
      const result = await apiJson("/entries/make-all-private", { method: "POST", body: JSON.stringify({ confirm: true }) });
      status.textContent = `Done: ${nounCount(result.sealed, "note")} made private.`;
      refreshEntries(result.ids).catch(() => {});
      //: Undo opens the same notes again; Redo seals them again.
      const setAll = async (on) => {
        await apiJson("/entries/privacy-many", { method: "POST", body: JSON.stringify({ ids: result.ids, private: on }) });
        refreshEntries(result.ids).catch(() => {});
      };
      if (result.ids?.length) offerUndo("Make all notes private", `${nounCount(result.sealed, "note")} made private.`, () => setAll(false), () => setAll(true));
      if (result.ids?.length) offerFreshBackup();
    } catch (err) {
      status.classList.add("error");
      status.textContent = err.message || "Couldn't make the notes private.";
    } finally {
      $("account-make-all-private").disabled = false;
    }
  });

  wire("pref-auto-caption-images").addEventListener("change", (e) =>
    setPreference("auto_caption_images", e.target.checked)
  );

  wire("pref-auto-read-image-text").addEventListener("change", (e) => setPreference("auto_read_image_text", e.target.checked));
  wire("pref-file-pasted-pictures").addEventListener("change", (e) => setPreference("file_pasted_pictures", e.target.checked));

  wire("pref-category-icons").addEventListener("change", (e) => setPreference("category_icons_auto", e.target.checked).then(loadCategories));

  wire("pref-auto-tag").addEventListener("change", (e) =>
    setPreference("auto_tag_enabled", e.target.checked)
  );

  wire("pref-auto-link").addEventListener("change", (e) =>
    setPreference("auto_link_enabled", e.target.checked)
  );

  wire("pref-auto-dedupe").addEventListener("change", (e) =>
    setPreference("auto_dedupe_enabled", e.target.checked)
  );

  wire("pref-learned-audit").addEventListener("change", (e) =>
    setPreference("learned_audit_enabled", e.target.checked)
  );

  wire("pref-auto-stale-review").addEventListener("change", (e) =>
    setPreference("auto_stale_review_enabled", e.target.checked)
  );

  wire("pref-mcp-writes").addEventListener("change", (e) =>
    setPreference("mcp_writes_enabled", e.target.checked)
  );

  wire("pref-auto-capture").addEventListener("change", (e) =>
    setPreference("auto_capture_enabled", e.target.checked)
  );

  wire("pref-battery-mode").addEventListener("change", (e) => {
    setPreference("battery_efficient_mode", e.target.checked);
    $("power-saver-indicator")?.classList.toggle("hidden", !e.target.checked);
    //: `prefsCache` is what `batteryModeOn` reads, and `setPreference` writes
    //: the server before the cache, so the two pictures are restarted from
    //: here with the new value already in hand. Without this the setting took
    //: effect on the next load, which for a setting about power is the wrong
    //: half of "immediately".
    if (prefsCache) prefsCache.battery_efficient_mode = e.target.checked;
    startBgArt();
    renderDashboard();
  });

  wire("pref-autonomous-interval").addEventListener("change", (e) =>
    setPreference("autonomous_tasks_interval_hours", Number(e.target.value) || 6)
  );

  wire("pref-autonomous-model").addEventListener("change", (e) =>
    setPreference("autonomous_tasks_model", e.target.value.trim())
  );

  //: The switch changes which model background jobs run on, so the line under
  //: the utility picker (INBOX 277) is re-read once the preference has landed
  //: rather than left describing the old state until the next poll.
  wire("pref-smart-model-routing").addEventListener("change", async (e) => {
    await setPreference("smart_model_routing_enabled", e.target.checked);
    refreshModelStatus();
  });

  wire("pref-pick-model-by-task").addEventListener("change", (e) =>
    setPreference("pick_model_by_task", e.target.checked)
  );

  wire("memory-add").addEventListener("click", addMemoryByHand);

  wire("memory-new").addEventListener("keydown", (e) => {
    // Enter saves. Typing a one-line rule and having to reach for the mouse is
    // the kind of small friction that stops people using a feature at all.
    if (e.key === "Enter") { e.preventDefault(); addMemoryByHand(); }
  });

  wire("autonomous-review-clear").addEventListener("click", async () => {
    const ok = await api("/tasks/autonomous/last/clear", { method: "POST" }).then(() => true, () => false);
    if (!ok) toast("The last review was not cleared. Try again.", true, { action: ["Try again", () => $("autonomous-review-clear")?.click()] });
    renderAutonomousReview();
  });

  //: Discard the whole pass (L-ui-modernisation-73): every row's own Undo, last change
  //: first, so an edit made twice goes back through its middle state.
  wire("autonomous-review-undo-all").addEventListener("click", async () => {
    const undos = [...document.querySelectorAll("#autonomous-review-list [data-change-undo]")].reverse();
    if (!undos.length) return toast("Nothing left to undo from the last run.");
    if (!(await confirmDialog(`Undo all ${nounCount(undos.length, "change")} the last run made?`, { confirmLabel: "Undo all" }))) return;
    for (const button of undos) {
      button.click();
      //: Each Undo is a request; the next waits for this one to settle (the row drops its button).
      for (let i = 0; i < 50 && button.isConnected; i++) await new Promise((r) => setTimeout(r, 100));
    }
  });

  wire("autonomous-trigger").addEventListener("click", () => {
    api("/tasks/trigger-autonomous", { method: "POST" })
      .then(async (response) => {
        const body = await response.json().catch(() => ({}));
        toast(
          body.started === false
            ? "A pass is already running. Its results will appear below."
            : "Tidying started. Its changes will be listed below when it finishes."
        );
        // The pass runs on a worker thread, so there is nothing to await. Look
        // again shortly rather than leaving the panel showing the previous run.
        setTimeout(renderAutonomousReview, 4000);
      })
      .catch((err) => toast(err.message, true));
  });

  //: The dictation size select is wired in settings-packages.js (voiceModelsWire), which paints it.
  wire("voice-skip-silence").addEventListener("change", (e) =>
    setPreference("voice_skip_silence", e.target.checked)
  );
  //: Read aloud's speed (E71), kept on this device; `speakText` reads it each time.
  onSurface("settings-general", () => ($("pref-read-aloud-voice").value = prefs.get("read-aloud-voice", "browser")));
  //: The natural voice (studio.js) is chosen only where it is installed; otherwise the way to it is named.
  wire("pref-read-aloud-voice").addEventListener("change", async (e) => {
    const ready = e.target.value !== "natural" || (await apiJson("/voice/status", { silent: true }).catch(() => null))?.speak?.available;
    if (!ready) {
      e.target.value = "browser";
      return toastAction("The natural voice isn't installed.", "Open packages", () => openSettingsModal("extras"));
    }
    prefs.set("read-aloud-voice", e.target.value);
  });
  //: The browser voice (L333): this computer's own voices, filled when the browser has listed them (it
  //: lists late, so again on `voiceschanged`). Kept on this device by name; `speakText` and the document's
  //: read aloud look it up each time and fall back to Automatic when the voice is gone.
  onSurface("settings-general", () => {
    const voiceName = $("pref-read-aloud-voice-name");
    const fillVoices = () => {
      const voices = ("speechSynthesis" in window ? speechSynthesis.getVoices() : []).filter((v) => v.localService !== false);
      voiceName.replaceChildren(new Option("Automatic", ""), ...voices.map((v) => new Option(`${v.name} (${v.lang})`, v.name)));
      voiceName.value = prefs.get("read-aloud-voice-name", "");
    };
    fillVoices();
    if ("speechSynthesis" in window) speechSynthesis.addEventListener("voiceschanged", fillVoices);
    voiceName.addEventListener("change", (e) => prefs.set("read-aloud-voice-name", e.target.value));
    $("pref-read-aloud-rate").value = prefs.get("read-aloud-rate", "1");
  });
  wire("pref-read-aloud-rate").addEventListener("change", (e) => prefs.set("read-aloud-rate", e.target.value));
  wire("voice-language-select").addEventListener("change", (e) =>
    setPreference("voice_language", e.target.value)
  );
  //: On change, not on input: one save when the field is left, not one a key.
  wire("voice-vocabulary").addEventListener("change", (e) =>
    setPreference("voice_vocabulary", e.target.value.trim())
  );

  // ---- from wiring.js ----

  wire("dashboard-persona-select").addEventListener("change", async () => {
    const persona = $("dashboard-persona-select").value;
    await ensureModule("dashHero");
    if (!(await refreshAiGreeting.setVoice(persona))) return;
    toast(persona ? `Dashboard greeting now speaks as ${persona}.` : "Dashboard greeting back to matching Chat.");
  });

  wire("dashboard-greeting-regenerate").addEventListener("click", async () => {
    const btn = $("dashboard-greeting-regenerate");
    const status = $("dashboard-greeting-status");
    btn.disabled = true;
    //: The persona actually asked, not always Atlas (the owner: "I set the
    //: dashboard greeting to another persona, but when I hit regenerate, it
    //: said asking Atlas").
    const who = dashboardGreetingPersona();
    if (status) status.textContent = `Asking ${who}…`;
    const ok = await refreshAiGreeting(true).catch(() => false);
    btn.disabled = false;
    if (status) status.textContent = ok ? "New greeting set." : `Couldn't reach ${who}, kept the current one.`;
    setTimeout(() => { if (status) status.textContent = ""; }, 3000);
  });

  wire("settings-manage-categories").addEventListener("click", () => openManageCategories());

  wire("settings-manage-tags").addEventListener("click", () => openTagsSheet());

  wire("skill-export").addEventListener("click", () =>
    downloadJson("tessellate-skills.json", {
      skills: (prefsCache && prefsCache.skills) || [],
    })
  );

  wire("skill-import").addEventListener("click", () =>
    SC.pickJsonFile("skill-import-file", async (data) => {
      const merged = SC.mergeNamedPrompts((prefsCache && prefsCache.skills) || [], data.skills);
      if (!merged) return toast("No skills found in that file.", "info");
      try {
        await saveSkillList(merged);
      } catch (error) {
        // The server validates imports the same way it validates the editor, 
        // a skill naming a tool that no longer exists is refused by name.
        return toast(error.message, true);
      }
      toast("Skills imported.");
    })
  );

  wire("persona-export").addEventListener("click", () =>
    downloadJson("tessellate-personas.json", {
      personas: (prefsCache && prefsCache.personas) || [],
    })
  );

  wire("persona-import").addEventListener("click", () =>
    SC.pickJsonFile("persona-import-file", async (data) => {
      const merged = SC.mergeNamedPrompts(
        (prefsCache && prefsCache.personas) || [],
        data.personas
      );
      if (!merged) return toast("No personas found in that file.", "info");
      await savePersonaList(merged);
      toast("Personas imported.");
    })
  );

  // Start the user's own engine with the app. See the markup for why this is the
  // answer to "web search keeps disabling itself", it was the container going
  // away, not the setting.
  wire("searxng-autostart").addEventListener("change", async (event) => {
    const on = event.target.checked;
    prefsCache = await apiJson("/preferences", {
      method: "PUT",
      body: JSON.stringify({ searxng_autostart: on }),
    }).catch((error) => {
      toast(error.message, true);
      return prefsCache;
    });
    toast(
      on
        ? "SearXNG will start with Tessellate from now on."
        : "SearXNG will only start when you press Start."
    );
  });

  // ---- from settings-wiring.js ----

  wire("find-duplicates").addEventListener("click", findDuplicates);

  wire("duplicate-threshold").addEventListener("input", (e) => {
    $("duplicate-threshold-value").textContent = `${e.target.value}%`;
  });

  // From Help, go to the Settings section rather than swapping one dialog for
  // another: "how do I change a shortcut?" should end somewhere you can find
  // again, not in an overlay with no address.
  wire("about-shortcuts").addEventListener("click", () => showSettingsSection("shortcuts"));

  wire("shortcuts-reset-settings").addEventListener("click", resetShortcuts);

  wire("prefs-save").addEventListener("click", () => savePrefs());

  async function resetSearchRelevance() {
    const rows = [["pref-search-min-sim", "Minimum similarity", "0.25"], ["pref-search-z-margin", "Above-average margin", "0.5"]];
    const items = rows
      .filter(([id, , usual]) => Number($(id).value) !== Number(usual))
      .map(([id, label, usual]) => ({ key: id, label, detail: `${$(id).value || "Empty"}, back to ${usual}` }));
    const picked = await askReset("Reset the search settings", items, { same: "Both are already on their defaults." });
    if (!picked) return;
    const was = picked.map((id) => [id, $(id).value]);
    const put = (values) => {
      for (const [id, value] of values) $(id).value = value;
      savePrefs();
    };
    put(rows.filter(([id]) => picked.includes(id)).map(([id, , usual]) => [id, usual]));
    toast("Search settings reset.", false, { action: ["Undo", () => put(was)] });
  }
  wire("pref-search-reset").addEventListener("click", resetSearchRelevance);

  wire("searxng-reinstall").addEventListener("click", async () => {
    if (
      !(await confirmDialog(
        "Delete the SearXNG install and set it up again from scratch?\n\n" +
          "Your settings file is kept, only the downloaded copy and its " +
          "Python files are removed. Reinstalling takes a few minutes."
      ))
    )
      return;
    const status = $("searxng-host-status");
    status.classList.remove("error");
    setLabel(status, "ph:spin Removing the old install…");
    try {
      await apiJson("/websearch/searxng/reinstall", { method: "POST" });
      status.textContent = "Reinstalling: this takes a few minutes.";
      toast("Reinstalling SearXNG.");
    } catch (error) {
      status.classList.add("error");
      status.textContent = error.message;
    }
    refreshSearxngHost();
  });

  wire("searxng-start").addEventListener("click", async () => {
    const status = $("searxng-host-status");
    status.classList.remove("error");
    //: "Give it a minute" only before the first run (the owner, 2026-10-10:
    //: "the notification said it takes a while to pull the first image for
    //: searxng but ive already used multiple times").
    $("searxng-start").disabled = true;
    try {
      await ensureModule("webClip");
      const body = await startSearxng($("searxng-host-state").textContent === "Not installed", (text) => { status.textContent = text; });
      $("pref-searxng").value = body.url;
      status.textContent = `Running at ${body.url}: web search now uses it.`;
      toast("SearXNG is running.");
    } catch (error) {
      status.classList.add("error");
      status.textContent = error.message;
    }
    refreshSearxngHost();
  });

  wire("searxng-stop").addEventListener("click", async () => {
    const status = $("searxng-host-status");
    status.classList.remove("error");
    status.textContent = "Stopping…";
    try {
      await apiJson("/websearch/searxng/stop", { method: "POST" });
      $("pref-searxng").value = "";
      prefsCache = await apiJson("/preferences").catch(() => prefsCache);
      status.textContent = "Stopped: web search is back on DuckDuckGo.";
    } catch (error) {
      status.classList.add("error");
      status.textContent = error.message;
    }
    refreshSearxngHost();
  });

  // Find a running SearXNG so the user never has to work out the wiring.
  wire("searxng-detect").addEventListener("click", async () => {
    const status = $("searxng-status");
    const typed = $("pref-searxng").value.trim();
    status.classList.remove("error");
    status.textContent = typed ? "Testing that URL…" : "Looking for a local SearXNG…";
    const query = typed ? `?url=${encodeURIComponent(typed)}` : "";
    const body = await apiJson(`/websearch/detect-searxng${query}`, {
      method: "POST",
    }).catch((error) => ({ found: false, detail: error.message }));
    if (body.found) {
      $("pref-searxng").value = body.url;
      prefsCache = await apiJson("/preferences").catch(() => prefsCache);
      status.textContent = `Connected to ${body.url}`;
    } else {
      status.classList.add("error");
      status.textContent = body.detail || "No SearXNG found.";
    }
  });

  wire("export-json").addEventListener("click", () => downloadExport("json"));

  wire("export-csv").addEventListener("click", () => downloadExport("csv"));

  wire("chat-model-apply").addEventListener("click", applyChatModel);

  //: Stop the model (WORLD_CLASS_PLAN 28.1 rule 5): the server stops every
  //: answer, then asks the backend to unload it, and says what it did.
  wire("chat-model-stop").addEventListener("click", async () => {
    const result = await apiJson("/activity/model/stop", { method: "POST" }).catch((e) => ({ detail: e.message }));
    $("chat-model-note").textContent = result.detail || "";
  });

  //: `change`, not `input`: a number box fires `change` when the value is
  //: committed (Enter, or focus leaving), which is the moment somebody means it.
  //: `input` would PUT once per keystroke while they type 16384.
  wire("model-context-window").addEventListener("change", saveModelContextWindow);

  wire("llm-provider-apply").addEventListener("click", () => applyBackendChoice());

  // Mark the fields dirty on any edit so the five-second status poll stops
  // rewriting them underneath the person typing an address into them.
  wire("llm-base-url").addEventListener("input", () => (backendFieldsDirty = true));

  wire("llm-provider-select").addEventListener("change", () => {
    backendFieldsDirty = true;
    // Switching the dropdown should re-suggest that backend's usual address
    // rather than leave the other one's sitting there looking authoritative.
    renderBackendPicker({ ...modelStatus, provider: $("llm-provider-select").value, base_url: "" }, true);
  });

  wire("utility-model-apply").addEventListener("click", applyUtilityModel);

  wire("feature-models-reset").addEventListener("click", resetAllFeatureModels);

  wire("vision-model-apply").addEventListener("click", applyVisionModel);

  wire("ocr-model-apply").addEventListener("click", applyOcrModel);

  wire("utility-model-select").addEventListener(
    "change",
    () => ($("utility-model-select").dataset.userChosen = "1")
  );

  wire("vision-model-select").addEventListener(
    "change",
    () => ($("vision-model-select").dataset.userChosen = "1")
  );

  wire("settings-nav-back").addEventListener("click", () => stepTabHistory(-1));

  wire("settings-nav-forward").addEventListener("click", () => stepTabHistory(1));

  // Two buttons, two behaviours, each the one its own words name. Settings →
  // Help has "Replay the welcome" and Settings, About has "Take tour again";
  // only the first was ever wired, so the About one was a button that did
  // nothing at all (found by listing every id in index.html that no JS file and
  // no stylesheet mentions), and wiring both to the same call then made the
  // About one say "tour" and open the welcome card instead. They are not the
  // same thing: the card is five slides about what Tessellate is, the tour is
  // anchored cards on the real controls. So the welcome button opens the
  // welcome and the tour button opens the tour.
  wire("show-guide-btn").addEventListener("click", () => {
    closeSettingsModal();
    openOnboarding();
  });

  //: The owner, 2026-10-26: "if I hide this getting started button, is there a
  //: way to get it to show again in settings?" Customise and the palette could;
  //: Settings now can too.
  wire("show-get-started-btn").addEventListener("click", () => {
    closeSettingsModal();
    lazyScript("/js/first-run.js").then(() => getStartedShow());
  });

  wire("about-take-tour").addEventListener("click", () => {
    if (typeof TOUR_ENABLED !== "undefined" && !TOUR_ENABLED) return;
    closeSettingsModal();
    // A frame later, for the same reason tour.js's own replay strip waits: the
    // first step's rectangle is measured against the page the modal was
    // covering, and a step measured while the modal is still up is dropped for
    // having nothing on screen to point at.
    requestAnimationFrame(() => {
      openTour("basics");
    });
  });

  wire("export-md").addEventListener("click", () => downloadExport("markdown"));
  //: The whole notebook as a folder (WORLD_CLASS 25b): notes, attachments,
  //: documents and boards, which From a Tessellate folder reads back whole.
  wire("export-folder").addEventListener("click", () => downloadExport("folder"));
  wire("export-web").addEventListener("click", () => saveWebCopy());

  //: One step (INBOX 464 (18)): the button opens its picker and choosing
  //: starts the import. The folder picker posts through the same function,
  //: the only difference is which input it reads, so `importMarkdown` takes
  //: the id rather than growing a second copy of the upload/report sequence.
  wire("import-md").addEventListener("click", () => $("import-md-files").click());

  wire("import-md-files").addEventListener("change", () => importMarkdown());

  wire("import-md-folder-btn").addEventListener("click", () => $("import-md-folder").click());

  wire("import-md-folder").addEventListener("change", () => importMarkdown("import-md-folder"));

  wire("import-dir").addEventListener("click", importDirectory);

  wire("export-backup-zip").addEventListener("click", () =>
    SC.exportFullBackup().catch((error) => toast(error.message || voiceLine("failed", "save the backup"), true))
  );

  wire("restore-bundle").addEventListener("click", () => $("restore-bundle-file").click());

  wire("restore-bundle-file").addEventListener("change", () => SC.restoreFullBackup());

  wire("import-document").addEventListener("click", () => $("import-document-file").click());

  wire("import-document-file").addEventListener("change", () => importDocument());

  //: A control whose backend is not installed is not drawn (WORLD_CLASS_PLAN B7, `GET /capabilities`):
  //: the document importer needs the markitdown extra, and a button that fails on its first press is
  //: worse than none. Only an explicit `installed: false` hides it; a failed read leaves it as it is.
  onSurface("settings-data", () => {
    apiJson("/capabilities", { silent: true })
      .then((caps) => {
        if (caps?.features?.office_import?.installed === false) $("import-document").closest(".setting-row")?.classList.add("hidden");
      })
      .catch(() => {});
  });

  wire("backup-now").addEventListener("click", backupNow);

  onSurface("settings-models", () => ($("pref-hide-offline-notice").checked = aiOfflineNoticeHidden()));
  wire("pref-hide-offline-notice").addEventListener("change", (event) => {
    try {
      prefs.set("hideOfflineNotice", event.target.checked ? "on" : "off");
    } catch {
      // Storage blocked: the switch holds for this session only.
    }
    syncModelGatedControls();
  });

  wire("pref-single-keys").addEventListener("change", (event) => {
    try {
      prefs.set("singleKeys", event.target.checked ? "on" : "off");
    } catch {
      // Storage blocked: the switch holds for this session only.
    }
  });

  // ---- from settings-wiring.js (search-boot-1005) ----
  //
  // `refreshSearxngHost` paints Settings' managed-SearXNG block and polls an
  // install; its callers are this file's own buttons and `renderWebSearch`, a
  // Settings pane's render, which runs after the window has opened and so after
  // this file is in. app.js keeps a stand-in for it (`LAZY_ENTRY_POINTS`), so
  // the pane's `refreshSearxngHost().catch(...)` is one call either way.

  // Managed SearXNG: show what's there, and start/stop it on request.
  async function refreshSearxngHost(tries = 0) {
    const badge = $("searxng-host-state");
    const start = $("searxng-start");
    const stop = $("searxng-stop");
    const info = await apiJson("/websearch/searxng/status", { silent: true }).catch(() => null);
    if (!info) {
      //: The first look at Docker can outlast the route's 0.25 s budget, which answers 503 "still
      //: checking" (routes_websearch.py STATUS_BUDGET): it is asked again while the pane is open
      //: rather than left at "Unknown" for good.
      const asking = tries < 4 && badge.isConnected && badge.checkVisibility?.() !== false;
      badge.textContent = asking ? "Checking" : "Unknown";
      if (asking) setTimeout(() => refreshSearxngHost(tries + 1).catch(() => {}), 1000);
      //: Both buttons are off in the markup until the first answer says whether Start means
      //: Install. With no answer to come they are given back, so neither is stuck off.
      else start.disabled = stop.disabled = false;
      return;
    }
    // No usable backend: nothing we can drive, so say so plainly. "Docker is
    // installed but not started" is a different problem from "Docker isn't
    // installed", and the detail from the server distinguishes them.
    if (!info.backend) {
      badge.textContent = info.docker_installed ? "Docker not started" : "Not available";
      badge.title = info.detail || "";
      start.disabled = true;
      stop.disabled = true;
      $("searxng-host-status").classList.remove("error");
      $("searxng-host-status").textContent = info.detail || "";
      return;
    }
    // An install is minutes long and runs in the background, poll it so the
    // step text keeps moving instead of the screen looking stuck.
    const bar = $("searxng-install-progress");
    if (info.installing) {
      const stage = info.install_stage || 1;
      const stages = info.install_stages || 5;
      badge.textContent = `Installing… ${stage}/${stages}`;
      badge.className = "chip item-label";
      start.classList.remove("ghost");
      stop.classList.add("ghost");
      start.disabled = true;
      stop.disabled = true;
      $("searxng-host-status").classList.remove("error");
      $("searxng-host-status").textContent =
        info.install_step || "Setting SearXNG up…";
      // Reported: "the searxng reinstall doesn't have a progress bar so idk if
      // it has frozen or is working". The bar moves through the five stages;
      // the line under it is what pip is printing right now, which is what
      // actually distinguishes slow from stuck.
      bar.classList.remove("hidden");
      if (typeof info.install_progress === "number") {
        bar.removeAttribute("data-indeterminate");
        bar.value = info.install_progress;
      } else {
        bar.setAttribute("data-indeterminate", "1");
        bar.removeAttribute("value");
      }
      const said = (info.install_log || []).at(-1);
      $("searxng-install-line").textContent = said || "";
      clearTimeout(refreshSearxngHost.timer);
      refreshSearxngHost.timer = setTimeout(refreshSearxngHost, 2000);
      return;
    }
    bar.classList.add("hidden");
    $("searxng-install-line").textContent = "";
    const view = refreshSearxngHost.view(info);
    const note = $("searxng-host-status");
    note.classList.toggle("error", Boolean(info.install_error));
    note.textContent = view.status;
    $("searxng-backend").textContent = view.backend;
    const running = view.running;
    badge.textContent = view.badge;
    badge.className = `chip item-label${view.running ? " is-ok is-live" : ""}`;
    start.disabled = running;
    stop.disabled = info.state === "absent";
    // The primary action is the one that fits: Stop while it runs, Start when not.
    start.classList.toggle("ghost", running);
    stop.classList.toggle("ghost", !running);
    setLabel(start, info.state === "absent" ? "ph:play Install & start" : "ph:play Start SearXNG");
    // Keep polling while it's starting, so "Starting…" can't stick forever with
    // no way to tell whether anything is still happening.
    if (info.state === "running" && !info.responding) {
      clearTimeout(refreshSearxngHost.timer);
      refreshSearxngHost.timer = setTimeout(refreshSearxngHost, 3000);
    }
    // What this session's run printed, and when (L-general-115); not while it runs happily (noise).
    const fold = $("searxng-output-fold");
    const said = (info.output || "").trim();
    fold.classList.toggle("hidden", !said || running);
    if (said) $("searxng-output").textContent = said;
    fold.querySelector("summary").textContent = info.output_at ? `What SearXNG reported at ${new Date(info.output_at).toLocaleTimeString([], { hour: "numeric", minute: "2-digit", ...clockOptions() })}` : "What SearXNG reported";

    const portLine = $("searxng-port");
    portLine.textContent = view.port;
    portLine.classList.toggle("error", view.portError);
  }

  // What the card says for one status payload (INBOX 1734). While our own
  // instance answers, the setup lines (how it will run, who held the default
  // port before it moved) are stale and read like a failure: a running card is
  // one calm line. A property of its caller, not a global.
  refreshSearxngHost.view = (info) => {
    const running = info.state === "running" && Boolean(info.responding);
    const badges = { running: "Starting…", stopped: "Stopped" };
    const view = { running, badge: running ? "Running" : badges[info.state] || "Not installed", backend: "", port: "", portError: false, status: "" };
    if (running) {
      const port = new URL(info.url).port;
      view.status = `Running${port ? ` on port ${port}` : ""}, ${info.backend === "docker" ? "in Docker" : "from its own Python setup"}.`;
      return view;
    }
    //: The server's own detail already says how it will run; this line only stands in for it (2026-12-22).
    const docker = "Docker is installed, so it runs as a container.";
    const missing = info.docker_installed ? "isn't running" : "isn't installed";
    view.backend = info.detail ? "" : info.backend === "docker" ? docker : `Docker ${missing}, so it runs from its own Python setup instead. ` +
      `The first start takes a few minutes to download and install.`;
    const port = info.port;
    view.port = port ? port.detail : "";
    view.portError = Boolean(port && !port.free && !port.held_by_searxng);
    view.status = info.install_error || info.detail || (info.state === "stopped" ? "Installed and ready: press Start SearXNG." : "");
    return view;
  };

  // ---- from status.js (search-boot-1005): applyBackendChoice ----
  // Moved whole. Every use is in this file, so it is not needed before this file loads.

  //: A backend switch is a step (L-ui-modernisation-320): Undo sets the
  //: provider and address before it, Redo this one; the form follows both.
  //: `to` is that undo or redo, which is not a step of its own.
  //: What Connect found, as a labelled line. Built-in has no address, so its line is the server's own reason.
  function backendAnswer(body) {
    if (body.reachable) {
      const where = body.provider === "builtin" ? "the built-in model" : `${body.base_url}: ${nounCount(body.installed_models.length, "model")} available`;
      return `ph:plugs-connected Connected to ${where}.`;
    }
    if (body.provider === "builtin") return `ph:plugs Saved. ${body.unreachable_hint}`;
    return `ph:plugs Saved, but nothing is answering at ${body.base_url} yet. Start the model server, then press Connect.`;
  }

  //: The undo line, in the picker's own words rather than the setting's stored value.
  function backendChanged(provider, baseUrl) {
    const name = $("llm-provider-select").querySelector(`option[value="${provider}"]`).textContent.split(" (")[0];
    const where = provider === "builtin" ? "" : ` at ${baseUrl || "its default address"}`;
    return `The model server is now ${name}${where}.`;
  }

  async function applyBackendChoice(to = null) {
    if (to) [$("llm-provider-select").value, $("llm-base-url").value] = [to.provider, to.base_url];
    const provider = $("llm-provider-select").value, baseUrl = $("llm-base-url").value.trim();
    const was = modelStatus, defaults = was?.provider_default_base_urls || {};
    const before = { provider: was?.provider || "ollama", base_url: was?.base_url && was.base_url !== defaults[was?.provider] ? was.base_url : "" };
    const note = $("llm-provider-status");
    setLabel(note, "ph:spin Connecting…");
    try {
      const body = await apiJson("/models/provider", {
        method: "POST",
        body: JSON.stringify({ provider, base_url: baseUrl }),
      });
      backendFieldsDirty = false;
      // The setting is saved either way, you set the address, then you start
      // the server: so this reports what was found rather than treating an
      // unreachable server as a rejected setting.
      setLabel(note, backendAnswer(body));
      // This app's headline promise is that notes stay on the machine. A backend
      // somewhere else is allowed, someone may want it, but never quietly, so
      // the warning is loud and stays until the address changes.
      const privacy = $("llm-privacy-warning");
      privacy.textContent = body.privacy_note || "";
      privacy.classList.toggle("hidden", !body.privacy_note);
      await refreshModelStatus();
    } catch (err) {
      note.textContent = err.message;
      return;
    }
    if (to || !was || (before.provider === provider && before.base_url === baseUrl)) return;
    const now = { provider, base_url: baseUrl };
    offerUndo("Changed the model server", backendChanged(provider, baseUrl), () => applyBackendChoice(before), () => applyBackendChoice(now));
  }

  // ---- from chat.js (search-boot-1005): saveModelContextWindow ----
  // Moved whole. Every use is in this file, so it is not needed before this file loads.

  async function saveModelContextWindow() {
    const box = $("model-context-window");
    if (!box || !modelContextModel) return;
    const raw = box.value.trim();
    const parsed = Number.parseInt(raw, 10);
    //: Anything that is not a positive number is auto, including the empty box
    //: this control is cleared with. `null` rather than deleting the key, so the
    //: PUT says "this model is on auto" rather than saying nothing about it: the
    //: whole map is replaced on save, and an omitted model would be indistinct
    //: from one that was never set, which is the same thing here but would stop
    //: being so the moment anything else wrote to the map.
    const value = raw === "" || !Number.isFinite(parsed) || parsed <= 0 ? null : parsed;
    const windows = { ...((prefsCache && prefsCache.model_context_windows) || {}) };
    windows[modelContextModel] = value;
    try {
      await apiJson("/preferences", {
        method: "PUT",
        body: JSON.stringify({ model_context_windows: windows }),
      });
      if (prefsCache) prefsCache.model_context_windows = windows;
      //: Re-read the spec rather than trusting the number just typed: the
      //: backend floors a window below its own minimum, so a 40 typed here comes
      //: back as 4,096, and the note has to say what will actually run.
      renderModelSpec(modelContextModel);
      toast(value ? `${modelContextModel} will run at ${value.toLocaleString()} tokens.` : `${modelContextModel} is back on auto.`);
    } catch (e) {
      toast(e.message || voiceLine("failed", "save that window"), true);
    }
  }

  // ---- from ai-tools.js (search-boot-1005): runEmbeddingFallback, resetAllFeatureModels, applyChatModel, applyOcrModel, applyUtilityModel, applyVisionModel ----
  // Moved whole. Every use is in this file, so it is not needed before this file loads.

  // One click for the sentence #embedding-error already prints: download
  // nomic-embed-text (skipped if it's already installed), then switch the
  // search engine to it and re-index. Self-contained polling rather than
  // riding the shared `modelStatus` refresh loop: that loop backs off to a
  // slow cadence when nothing else is running, which would make a fresh
  // download look stalled for up to 20s at a time; this polls every second
  // for exactly as long as this one operation is in flight.
  async function runEmbeddingFallback() {
    if (embeddingFallbackRunning) return;
    embeddingFallbackRunning = true;
    const button = $("embedding-error-fix");
    const status = $("embedding-error-fix-status");
    button.disabled = true;
    const setStatus = (text) => {
      status.textContent = text;
    };
    try {
      const already = (modelStatus?.installed_models || []).some(
        (m) => m.name === EMBEDDING_FALLBACK_MODEL || m.name.split(":")[0] === EMBEDDING_FALLBACK_MODEL
      );
      if (!already) {
        setStatus(`Downloading ${EMBEDDING_FALLBACK_MODEL}…`);
        try {
          await api("/models/pull", {
            method: "POST",
            body: JSON.stringify({ name: EMBEDDING_FALLBACK_MODEL }),
          });
        } catch (error) {
          // 409 "Already downloading" means someone else (or a previous
          // click) already started this exact pull, fall through to the
          // same wait loop rather than treating it as a failure.
          if (!/already downloading/i.test(error.message || "")) throw error;
        }
        // Poll until the pull leaves "running", succeeded (it drops out of
        // `pulls` once installed) or failed (status "error").
        for (;;) {
          await new Promise((resolve) => setTimeout(resolve, 1000));
          const poll = await apiJson("/models/status", { silent: true }).catch(() => null);
          if (!poll) continue; // a transient miss mid-download isn't a failure
          const pull = (poll.pulls || {})[EMBEDDING_FALLBACK_MODEL];
          if (pull && pull.status === "error") {
            throw new Error(pull.error || `Couldn't download ${EMBEDDING_FALLBACK_MODEL}.`);
          }
          const nowInstalled = (poll.installed_models || []).some(
            (m) => m.name === EMBEDDING_FALLBACK_MODEL || m.name.split(":")[0] === EMBEDDING_FALLBACK_MODEL
          );
          if (nowInstalled || !pull) break;
          setStatus(
            pull.total
              ? `Downloading ${EMBEDDING_FALLBACK_MODEL}… ${Math.round((pull.done / pull.total) * 100)}%`
              : `Downloading ${EMBEDDING_FALLBACK_MODEL}…`
          );
        }
      }
      setStatus("Switching search engine and reading your notes again…");
      await api("/models/embedding-backend", {
        method: "POST",
        body: JSON.stringify({ backend: "ollama", model: EMBEDDING_FALLBACK_MODEL }),
      });
      toast(voiceLine("done", `Switched to ${EMBEDDING_FALLBACK_MODEL}: reading your notes again now`));
      setStatus("");
    } catch (error) {
      toast(error.message || voiceLine("failed", `switch to ${EMBEDDING_FALLBACK_MODEL}`), true);
      setStatus("");
    } finally {
      embeddingFallbackRunning = false;
      button.disabled = false;
      refreshModelStatus();
    }
  }

  async function resetAllFeatureModels() {
    const overridden = featureModelRows.filter((row) => row.override_kind);
    const items = overridden.map((row) => ({ key: row.key, label: row.label, detail: `Now ${featureModelChoiceLabel(featureModels.chosen(row))}` }));
    const picked = await askReset("Reset the feature models", items, { same: "Every feature is already on its default model." });
    if (!picked) return;
    try {
      //: Undo sets each reset row's choice back (L-ui-modernisation-320).
      const was = overridden.filter((row) => picked.includes(row.key)).map((row) => [row.key, featureModels.chosen(row)]);
      //: All of them at once by the route made for it; a part of them one row at a time.
      const reset = async () => {
        if (picked.length === items.length) await apiJson("/models/feature-models/reset", { method: "POST" });
        else for (const feature of picked) await api("/models/feature-model", { method: "POST", body: JSON.stringify({ feature, name: "" }) });
        refreshModelStatus();
      };
      const back = async () => {
        for (const [feature, name] of was) await api("/models/feature-model", { method: "POST", body: JSON.stringify({ feature, name }) });
        refreshModelStatus();
      };
      await reset();
      const line = was.length === 1 ? "One feature is back on its default model." : `${was.length} features are back on their default models.`;
      offerUndo("Reset the feature models", line, back, reset);
    } catch (error) {
      toast(error.message || voiceLine("failed", "reset those models"), true);
    }
  }

  //: **A model pick is a step** (L-ui-modernisation-320: "everything should be
  //: undo or redoable"): Undo puts back the model the last status said ran,
  //: Redo picks again. `kind` names the route and the select; `said` words the
  //: pick. The chat model has no "none", so an unknown earlier one is no step.
  async function applyModelPick(kind, said, show = toast) {
    const select = $(`${kind}-model-select`);
    const before = modelStatus?.[`${kind}_model`] ?? (kind === "chat" ? null : "");
    const pick = (name) => async () => {
      await api(`/models/${kind}-model`, { method: "POST", body: JSON.stringify({ name }) });
      select.value = name;
      delete select.dataset.userChosen; // applied: polling may reflect it now
      refreshModelStatus();
    };
    const name = select.value;
    await pick(name)();
    const line = said(name);
    //: One toast: the pick's own words carry the Undo.
    if (before === null || before === name || show !== toast) show(line);
    if (before !== null && before !== name) offerUndo("Changed a model", line, pick(before), pick(name));
  }

  async function applyChatModel() {
    const note = $("chat-model-note");
    await applyModelPick("chat", (name) => `${aiNameNow()}, running ${name}: switched instantly.`, (line) => (note.textContent = line))
      .catch((error) => (note.textContent = error.message));
  }

  async function applyOcrModel() {
    await applyModelPick("ocr", (name) => (name ? `Text will be read with ${name}.` : "Reading text is automatic again.")).catch((error) => toast(error.message || voiceLine("failed", "set that model"), true));
  }

  async function applyUtilityModel() {
    await applyModelPick("utility", (name) => (name ? `Background jobs now use ${name}.` : "Background jobs now use the chat model.")).catch((error) => toast(error.message, true));
  }

  async function applyVisionModel() {
    await applyModelPick("vision", (name) => (name ? `Images now go to ${name}.` : "Images now use auto-detect.")).catch((error) => toast(error.message, true));
  }

  // ---- from skills.js (search-boot-1005): saveRunBudget ----
  // Moved whole. Every use is in this file, so it is not needed before this file loads.

  async function saveRunBudget() {
    const tokens = $("run-budget-tokens");
    const seconds = $("run-budget-seconds");
    const status = $("run-budget-status");
    if (!tokens || !seconds) return;
    //: Clamped here as well as by the server: a negative number in a number
    //: input is one keystroke away, and the failure it causes (a budget that is
    //: exceeded before the first round) would look like the feature being
    //: broken rather than like a typo.
    const body = {
      run_budget_tokens: Math.max(0, Math.round(Number(tokens.value) || 0)),
      run_budget_seconds: Math.max(0, Math.round(Number(seconds.value) || 0)),
    };
    if (status) setLabel(status, "ph:spin Saving…");
    try {
      prefsCache = await apiJson("/preferences", {
        method: "PUT",
        body: JSON.stringify(body),
      });
    } catch (error) {
      if (status) {
        status.classList.add("error");
        status.textContent = error.message;
      }
      return;
    }
    if (!status) return;
    status.classList.remove("error");
    const parts = [];
    parts.push(body.run_budget_tokens ? `${body.run_budget_tokens} tokens` : "no token limit");
    parts.push(body.run_budget_seconds ? `${body.run_budget_seconds}s` : "no time limit");
    status.textContent = `A run may spend ${parts.join(" and ")}.`;
  }

  // ---- from settings-panes.js (search-boot-1005): saveWebSearchSettings, restartMemoryMap ----
  // Moved whole. Every use is in this file, so it is not needed before this file loads.

  async function saveWebSearchSettings() {
    const status = $("search-provider-status");
    try {
      prefsCache = await apiJson("/preferences", {
        method: "PUT",
        body: JSON.stringify({
          web_search_enabled: $("pref-web-search").checked,
          searxng_url: $("pref-searxng").value.trim(),
        }),
      });
      // Reported: "the web search button is visibly disabled in the chat
      // dock instead of inactive when I have web search enabled in the
      // settings", the chat dock's own click handler keeps this Settings
      // checkbox in sync going the other way, but this save handler never
      // synced the chat dock button back, so it stayed on whatever look it
      // had at page load until clicked directly or the page reloaded.
      renderWebSearchToggle();
      status.classList.remove("error");
      status.textContent = "Saved.";
    } catch (error) {
      status.classList.add("error");
      status.textContent = error.message;
    }
  }

  //: **Shared with the About panel's own "Restart Tessellate" button**
  //: (`#about-restart`, phone-shell.js): one restart mechanism, `/system/restart`
  //: (Windows desktop only; everywhere else it answers `restarting: false` and
  //: this says so), so the LAN switch's own restart offer below reuses it
  //: rather than re-implementing "ask, restart, or say why not" a second time.
  //: `confirm` is skipped for a `toastAction` call: the person already made an
  //: explicit choice by pressing that button's own label, the same reasoning
  //: every other `toastAction` in the app (Undo, and the rest) already follows.
  async function restartMemoryMap({ confirm = true } = {}) {
    if (
      confirm &&
      !(await confirmDialog(
        "Restart Tessellate?\n\nThe app closes and reopens. Your notes are already saved."
      ))
    ) {
      return;
    }
    try {
      const result = await apiJson("/system/restart", { method: "POST" });
      if (result.restarting) {
        toast("Restarting…");
        waitForRestart();
      } else {
        toast("Restart isn't available in this version. Close and reopen Tessellate yourself.", "info");
      }
    } catch (error) {
      toast(error.message || voiceLine("failed", "restart"), true);
    }
  }

  //: The page waits out a restart and reloads onto the new copy (INBOX 872):
  //: in a browser tab nothing else would, and the old page sat on a dead
  //: server. It must see the server go away first, so a refused restart
  //: (the old copy still answering after 20 s) is said rather than reloaded.
  async function waitForRestart() {
    const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
    const started = Date.now();
    let wentAway = false;
    while (Date.now() - started < 90000) {
      await pause(600);
      try {
        await apiJson("/auth/status", { silent: true });
        if (wentAway) {
          window.location.reload();
          return;
        }
        if (Date.now() - started > 20000) break;
      } catch {
        wentAway = true;
      }
    }
    toast(wentAway ? "The app hasn't come back yet. Start it again by hand." : "The app didn't restart. Close and reopen it by hand.", true, { action: ["Try again", () => restartMemoryMap({ confirm: false })] });
  }

  // ---- from wiring.js (search-boot-1005): findDuplicates ----
  // Moved whole. Every use is in this file, so it is not needed before this file loads.

  async function findDuplicates() {
    const status = $("duplicate-status");
    const box = $("duplicate-groups");
    const threshold = Number($("duplicate-threshold").value) / 100;
    status.classList.remove("error");
    status.textContent = "Comparing your notes…";
    box.replaceChildren();
    try {
      const body = await apiJson(`/duplicates?threshold=${threshold}`);
      SC.renderDuplicateGroups(body.groups);
      status.textContent = body.groups.length
        ? `${nounCount(body.groups.length, "group")} of similar notes.`
        : "No duplicates found. Lower How alike and try again.";
    } catch (error) {
      status.classList.add("error");
      status.textContent = error.message;
    }
  }

  // ---- from phone-shell.js (search-boot-1005): saveExportSaveDir, addMemoryByHand ----
  // Moved whole. Every use is in this file, so it is not needed before this file loads.

  // Saved on blur/Enter, not on every keystroke, a half-typed path is not a
  // preference worth validating server-side yet. Reverts the field on a
  // rejected value rather than leaving a bad path sitting there looking saved.
  async function saveExportSaveDir() {
    const input = $("pref-export-dir");
    const value = input.value.trim();
    if (value === (prefsCache?.export_save_dir || "")) return; // nothing changed
    try {
      prefsCache = await apiJson("/preferences", {
        method: "PUT",
        body: JSON.stringify({ export_save_dir: value }),
      });
      input.value = prefsCache.export_save_dir;
      toast(value ? `Exports will now be saved to ${prefsCache.export_save_dir}` : "Exports will save to the default location.");
    } catch (error) {
      input.value = prefsCache?.export_save_dir || "";
      toast(error.message || voiceLine("failed", "save that folder"), true);
    }
  }

  async function addMemoryByHand() {
    const input = $("memory-new");
    const status = $("memory-status");
    const text = (input?.value || "").trim();
    status.classList.add("hidden");
    status.classList.remove("error");
    if (!text) return;
    try {
      const made = await apiJson("/memory", { method: "POST", body: JSON.stringify({ content: text }) });
      if (made?.id != null) {
        let liveId = made.id;
        pushUndo(
          "Added a memory",
          async () => {
            await api(`/memory/${liveId}`, { method: "DELETE" });
            renderMemorySettings();
          },
          async () => {
            const again = await apiJson("/memory", { method: "POST", body: JSON.stringify({ content: text }) });
            liveId = again?.id ?? liveId;
            renderMemorySettings();
          }
        );
      }
      input.value = "";
      renderMemorySettings();
    } catch (error) {
      status.textContent = error.message || "Couldn't save that memory.";
      status.classList.remove("hidden");
      status.classList.add("error");
    }
  }

  Object.assign(SC, { restartMemoryMap, wire });
  Object.assign(window, { lanSwitch, refreshSearxngHost });
})();
