// settings-controls-appearance.js: the appearance, log and sampling listeners.
// Split out of settings-controls.js (L-world-class-914): wrapped, sharing `window.SettingsControlsKit` (`SC`) with its siblings, loaded after it in the `settingsControls` bundle (lazy-entries.js), in the order that list gives.

(() => {
  const SC = window.SettingsControlsKit;
  const { pickJsonFile, wire } = SC;
  // ---- from settings.js, settings-wiring.js and settings-panes.js (INBOX 1501) ----
  // The statements below sat in the boot files and asked for controls inside the
  // body at load, which would have built the 2,700-node body at every boot. They
  // run here, with the first open, after the body exists, in the order they ran.

  wire("health-integrity-check").addEventListener("click", async () => {
    const button = $("health-integrity-check");
    setLabel(button, "ph:spin Checking");
    try {
      paintIntegrity(await apiJson("/debug/health/integrity", { method: "POST" }));
    } catch (e) {
      toast(`The integrity check could not run: ${e.message}`, true, { action: ["Try again", () => button.click()] });
    }
    setLabel(button, "Check now");
  });

  //: The one switch for every box's suggestions (Brief 86, CHAT_PLAN decision
  //: 69), kept on this device: absent reads as on.
  wire("pref-search-suggest").addEventListener("change", (event) => {
    prefs.set("searchSuggest", event.target.checked ? "on" : "off");
    toast(event.target.checked ? "Search and chat boxes suggest as you type." : "Search and chat boxes no longer suggest.");
  });
  wire("pref-name-offer").addEventListener("change", (event) => {
    prefs.set("nameOffer", event.target.checked ? "on" : "off");
    toast(event.target.checked ? "A contact's name you type offers its link." : "Names you type no longer offer a link.");
  });
  wire("bg-art-toggle").addEventListener("change", (e) => {
    toggleBgArt(e.target.checked);
    renderAppearance(); // enable/disable the style + intensity rows
  });
  wire("contrast-toggle").addEventListener("change", (e) => applyContrast(e.target.checked));

  // Wave O: expanded appearance controls.
  onSurface("settings-appearance", () => {
    for (const b of document.querySelectorAll("#theme-seg button")) {
      b.addEventListener("click", () => {
        applyThemeChoice(b.dataset.themeChoice);
        renderAppearance();
      });
    }
    for (const b of document.querySelectorAll("#fontsize-seg button")) {
      b.addEventListener("click", () => {
        prefs.set("fontsize", b.dataset.fontsize);
        applyAppearance();
        renderAppearance();
      });
    }
  });
  wire("font-seg").addEventListener("change", (e) => {
    prefs.set("font", e.target.value);
    applyAppearance();
    renderAppearance();
  });
  wire("density-seg").addEventListener("change", (e) => {
    //: Auto is no choice at all: the window's height decides.
    if (e.target.value === "auto") prefs.remove("density");
    else prefs.set("density", e.target.value);
    applyAppearance();
    renderAppearance();
  });
  for (const key of ["read-leading", "read-measure", "note-font", "code-font"]) {
    wire(key).addEventListener("change", (e) => {
      prefs.set(key, e.target.value);
      applyAppearance();
      renderAppearance();
    });
  }
  wire("perf-mode").addEventListener("change", (e) => {
    prefs.set("perf", e.target.value);
    applyAppearance();
    renderAppearance();
  });

  //: **A look slider paints at the pace the machine keeps**: one step restyles the whole window, 65 to 120 ms of it here
  //: and up to 750 on the owner's (the log of 2026-12-23), and that long frame held the thumb too. A step that came
  //: cheap is painted at once; after a dear one the next waits until the thumb rests, and its number still moves.
  const DEAR_FRAME_MS = 50, THUMB_REST_MS = 70;
  function paced(apply) {
    let due = 0, cost = 0;
    const run = () => {
      due = 0;
      const from = performance.now();
      apply();
      afterFrames(() => setTimeout(() => (cost = performance.now() - from)), 1);
    };
    return () => {
      clearTimeout(due);
      if (cost < DEAR_FRAME_MS) run();
      else due = setTimeout(run, THUMB_REST_MS);
    };
  }
  const paintLook = paced(() => applyAppearance());

  wire("glass-toggle").addEventListener("change", (e) => {
    const turningOn = e.target.checked && appearancePref("glass") !== "on";
    prefs.set("glass", e.target.checked ? "on" : "off");
    // Asked for directly: switching glassmorphism on from off also turns the
    // sheen on, so the full look shows up in one action; the Shine dial at 0
    // turns it back off afterward without touching this.
    if (turningOn) prefs.set("glass-sheen", "on");
    applyAppearance();
    renderAppearance();
  });
  wire("page-wash-toggle").addEventListener("change", (e) => {
    prefs.set("page-wash", e.target.checked ? "on" : "off");
    applyAppearance();
  });
  //: Using a glass setting while the glass is off turns the glass on: a dimmed row is a hint, not a wall
  //: (`renderGlassRows`, settings-appearance.js). Repaints the rows only when it woke it.
  function glassWake() {
    if (appearancePref("glass") === "on") return;
    prefs.set("glass", "on");
    renderAppearance();
  }
  wire("glass-controls-toggle").addEventListener("change", (e) => {
    prefs.set("glass-controls", e.target.checked ? "on" : "off");
    if (e.target.checked) glassWake();
    applyAppearance();
  });
  wire("glass-sheen-strength").addEventListener("input", (e) => {
    const none = Number(e.target.value) === 0;
    //: 0 is the shine off, which is where it starts, so the strength behind it goes back to its own default too.
    if (none) prefs.remove("glass-sheen-strength");
    else prefs.set("glass-sheen-strength", e.target.value);
    prefs.set("glass-sheen", none ? "off" : "on");
    if (!none) glassWake();
    paintLook();
    renderGlassRows();
  });
  //: A ready-made glass sets its two dials, and a clear one a background strong enough to see. It asks nothing back,
  //: but a mix of the person's own, or a background it raised, comes with an Undo.
  function glassLookSet(name) {
    const { ground = 0, ...dials } = renderGlassRows.looks[name];
    const next = { ...dials, glass: "on" };
    if (bgArtOn() && Number(appearancePref("bg-intensity")) < ground) next["bg-intensity"] = String(ground);
    const keys = Object.keys(next);
    const was = Object.fromEntries(keys.map((key) => [key, prefs.get(key, null)]));
    const own = appearancePref("glass") === "on" && !renderGlassRows.look();
    const put = (values) => {
      for (const key of keys) values[key] === null ? prefs.remove(key) : prefs.set(key, values[key]);
      applyAppearance();
      renderAppearance();
    };
    put(next);
    if (own || "bg-intensity" in next) offerUndo("Kind of glass", "Glass changed.", () => put(was), () => put(next));
  }
  //: **A setting stays where it was pressed** (the owner, 2026-12-23: after a change of zoom or text size "I dont have to
  //: scroll back to the section"). Its height on screen is read before the change lands and the page is scrolled by what
  //: it moved: on the next frame, and once more when a new font has come in, unless the person has scrolled by then.
  function holdPlace(event) {
    if (!event.isTrusted) return; // a control moved by another: the press itself is already held
    const el = event.target.closest?.(":is(.setting-row, .setting-check, .theme-grid)");
    if (!el) return;
    const pane = nearestScrollParent(el);
    const was = el.getBoundingClientRect().top;
    let left = pane.scrollTop;
    const settle = () => {
      if (!el.isConnected || pane.scrollTop !== left) return;
      const moved = el.getBoundingClientRect().top - was;
      if (Math.abs(moved) >= 1) pane.scrollTop += moved;
      left = pane.scrollTop;
    };
    afterFrames(settle, 1);
    clearTimeout(holdPlace.late);
    holdPlace.late = setTimeout(settle, 400);
  }
  //: On the page, not on a pane: the Appearance panel takes the same rows out of the Settings window.
  for (const type of ["click", "input", "change"]) document.addEventListener(type, holdPlace, true);
  onSurface("settings-appearance", () => {
    $("glass-looks").addEventListener("click", (event) => {
      const name = event.target.closest("button")?.dataset.glassLook;
      if (name) glassLookSet(name);
    });
    $("glass-perf-off").addEventListener("click", () => {
      $("perf-mode").value = "off";
      $("perf-mode").dispatchEvent(new Event("change", { bubbles: true }));
      $("glass-toggle").focus();
    });
  });
  //: The background's own strength, beside the glass it shows through: the same setting as Animated background's
  //: Intensity, so it is that control that is moved and everything it does happens once.
  for (const type of ["input", "change"]) {
    wire("glass-bg").addEventListener(type, (e) => {
      $("bg-intensity").value = e.target.value;
      $("bg-intensity").dispatchEvent(new Event(type, { bubbles: true }));
    });
  }
  onSurface("settings-appearance", () => {
    for (const btn of document.querySelectorAll("#motion-seg button")) {
      btn.addEventListener("click", () => {
        const off = btn.dataset.motionChoice === "off";
        prefs.set("motion", btn.dataset.motionChoice);
        // The background-art picker has its own "Moving" override (see
        // startBgArt()'s comment). Choosing Off here is a direct, explicit ask
        // for stillness, and "Moving" silently surviving it read as the two
        // settings being unrelated: Off selects "Still"; leaving Off only clears
        // that if we set it, so an independent "Moving" choice isn't clobbered.
        if (off) {
          prefs.set("bg-motion", "still");
        } else if (appearancePref("bg-motion") === "still") {
          prefs.set("bg-motion", "auto");
        }
        if ($("bg-motion")) $("bg-motion").value = appearancePref("bg-motion");
        applyAppearance();
        renderAppearance();
        if (reducedMotionWanted()) stopBgArt(); // a still UI shouldn't keep the art running
        else if (bgArtOn()) startBgArt();
        renderBrandLogo(); // start/stop the emblem's rotation to match
      });
    }
  });

  wire("ui-motion-toggle").addEventListener("change", (e) => {
    prefs.set("ui-motion", e.target.checked ? "on" : "off");
    applyAppearance();
  });
  wire("bg-intensity").addEventListener("input", (e) => {
    prefs.set("bg-intensity", e.target.value);
    // Using it while the art is off turns the art on (`.dependent-off`, settings.js).
    if (!bgArtOn()) {
      toggleBgArt(true);
      renderAppearance();
    }
    paintLook(); // the picture's opacity follows the thumb; its density waits for the release
    renderGlassRows(); // its number here and beside the glass
  });
  //: Density is how many things are drawn, which only a rebuild changes: once, on release, not on every step of a drag.
  wire("bg-intensity").addEventListener("change", () => {
    startBgArt.drawn = null;
    startBgArt();
  });
  // Corner rounding + glass blur: live sliders over CSS custom properties.
  wire("radius-slider").addEventListener("input", (e) => {
    prefs.set("radius", e.target.value);
    $("radius-value").textContent = `${e.target.value}px`;
    paintLook();
  });
  wire("glass-blur").addEventListener("input", (e) => {
    prefs.set("glass-blur", e.target.value);
    glassWake();
    paintLook();
    renderGlassRows();
  });
  wire("glass-opacity").addEventListener("input", (e) => {
    prefs.set("glass-opacity", e.target.value);
    glassWake();
    paintLook();
    renderGlassRows();
  });
  // All four routes go through app.js's setZoom, so the slider, the buttons, the
  // Ctrl+/- shortcut and the command palette cannot disagree about the range,
  // the step, or where the value is stored.
  wire("zoom-slider").addEventListener("input", (e) => setZoom(Number(e.target.value)));
  wire("zoom-in").addEventListener("click", () => nudgeZoom(1));
  wire("zoom-out").addEventListener("click", () => nudgeZoom(-1));
  wire("zoom-reset").addEventListener("click", () => setZoom(100));
  onSurface("settings-appearance", () => {
    for (const btn of document.querySelectorAll("#border-style-seg button")) {
      btn.addEventListener("click", () => {
        prefs.set("border-style", btn.dataset.borderChoice);
        applyAppearance();
        renderAppearance();
      });
    }
  });
  wire("shadow-intensity").addEventListener("input", (e) => {
    prefs.set("shadow-intensity", e.target.value);
    $("shadow-intensity-value").textContent = `${e.target.value}%`;
    paintLook();
  });
  // Custom accent + page background.
  // A pick whose button words would read under 4.5:1 in the mode showing is
  // refused, not quietly altered: the row says the ratio and offers the
  // nearest shade that reads, one press to take it (Brief 95).
  function setCustomAccent(hex) {
    $("accent-offer").classList.add("hidden");
    prefs.set("accent-custom", hex);
    applyEffectiveAccent();
    renderAppearance();
    if (bgArtOn()) startBgArt();
    renderBrandLogo();
  }
  wire("accent-custom").addEventListener("input", (e) => {
    const pick = e.target.value;
    const dark = resolvedTheme() === "dark";
    const tone = accentTone(pick, dark);
    if (tone === pick) return setCustomAccent(pick);
    const ratio = hexRatio(pick, accentInk(dark)).toFixed(1);
    $("accent-offer-text").textContent =
      `Words on ${pick} read at ${ratio}:1 in ${dark ? "dark" : "light"} mode, under the 4.5:1 they need.`;
    $("accent-offer-dot").style.setProperty("--swatch", tone);
    $("accent-offer-label").textContent = `Use ${tone} (${hexRatio(tone, accentInk(dark)).toFixed(1)}:1)`;
    $("accent-offer-use").dataset.tone = tone;
    $("accent-offer").classList.remove("hidden");
  });
  wire("accent-offer-use").addEventListener("click", (e) => {
    const tone = e.currentTarget.dataset.tone;
    if (!tone) return;
    $("accent-custom").value = tone;
    setCustomAccent(tone);
  });
  wire("accent-custom-clear").addEventListener("click", () => {
    $("accent-offer").classList.add("hidden");
    prefs.remove("accent-custom");
    applyEffectiveAccent();
    renderAppearance();
    if (bgArtOn()) startBgArt();
    renderBrandLogo();
  });
  //: **Accent per tab** (L-ui-modernisation-508): one colour input and a Clear for each tab, stored as `accent-tabs`.
  function renderAccentTabs() {
    const holder = $("accent-tabs");
    if (!holder) return;
    const chosen = prefs.json("accent-tabs", {});
    const save = (tab, hex) => {
      const next = { ...prefs.json("accent-tabs", {}) };
      if (hex) next[tab] = hex;
      else delete next[tab];
      if (Object.keys(next).length) prefs.set("accent-tabs", JSON.stringify(next));
      else prefs.remove("accent-tabs");
      applyEffectiveAccent();
      if (bgArtOn()) startBgArt();
      renderBrandLogo();
    };
    holder.replaceChildren(...tabBarOrder.names().map((tab) => {
      const label = document.querySelector(`#tab-bar [data-tab="${tab}"] .tab-label`).textContent.trim();
      const row = document.createElement("div");
      row.className = "row setting-control";
      const input = document.createElement("input");
      input.type = "color";
      //: A tab with no colour of its own wears the app's accent, so that is what its well shows.
      const own = () => { const hex = currentAccentHex(); return hexRgb.six(hex) ? hex : "#4664f0"; };
      input.value = chosen[tab] || own();
      input.setAttribute("aria-label", `${label} accent colour`);
      const name = document.createElement("span");
      name.textContent = label;
      const clear = document.createElement("button");
      clear.type = "button";
      clear.className = "ghost small quiet";
      clear.textContent = "Clear";
      clear.setAttribute("aria-label", `Clear the ${label} accent`);
      clear.hidden = !chosen[tab];
      input.addEventListener("input", () => { clear.hidden = false; save(tab, input.value); });
      clear.addEventListener("click", () => { clear.hidden = true; save(tab, null); input.value = own(); });
      row.append(input, name, clear);
      return row;
    }));
  }
  document.addEventListener("appearance-rendered", renderAccentTabs);
  renderAccentTabs();
  wire("page-bg-custom").addEventListener("input", (e) => {
    prefs.set("page-bg", e.target.value);
    applyPageBackground(e.target.value);
  });
  wire("page-bg-clear").addEventListener("click", () => {
    prefs.remove("page-bg");
    prefs.remove("page-bg-dark");
    applyPageBackground(null);
    renderAppearance();
  });
  // Background art style.
  onSurface("settings-appearance", () => $("bg-art-style").closest("details")?.addEventListener("toggle", renderBgStyleGrid));
  wire("avatar-follow").addEventListener("change", (e) => {
    const value = e.target.checked ? "on" : "off";
    prefs.set("avatar-follow", value);
    document.documentElement.dataset.avatarFollow = value;
  });
  wire("avatar-buddy").addEventListener("change", (e) => {
    prefs.set("avatar-buddy", e.target.value);
    mountBuddyCustom();
    syncNameMarkBuddy();
    nameMarkBuddySizeSelect();
  });
  wire("avatar-buddy-size").addEventListener("change", (e) => nameMarkBuddySetSize(Number(e.target.value)));
  wire("avatar-buddy-motion").addEventListener("change", (e) => {
    try {
      prefs.set("avatar-buddy-motion", e.target.value);
    } catch (err) {
      // For this visit only.
    }
    nameMarkBuddyMotionApply();
  });
  //: Motion at rest (atlas-life.js, `atlasTailCalm.rest.holds`): read once a second, so the choice is taken up within a second.
  wire("avatar-buddy-rest").addEventListener("change", (e) => {
    try {
      prefs.set("avatar-buddy-rest", e.target.value);
    } catch (err) {
      // For this visit only.
    }
  });
  wire("avatar-buddy-actions").addEventListener("change", (e) => {
    try {
      prefs.set("avatar-buddy-actions", e.target.value);
    } catch (err) {
      // This visit only.
    }
  });
  //: Again each time Appearance opens: a preset, the menu or chat may have changed it since.
  function fillBuddyBehaviour() {
    const behaviour = $("avatar-buddy-actions");
    if (!behaviour) return;
    const saved = nameMarkBuddyActions();
    behaviour.querySelector('[value="fewer"]').hidden = saved !== "fewer";
    behaviour.value = saved;
  }
  onSurface("settings-appearance", () => afterCharacters(fillBuddyBehaviour));
  document.addEventListener("appearance-rendered", () => afterCharacters(fillBuddyBehaviour));
  wire("avatar-buddy-recall").addEventListener("click", () => nameMarkBuddyCallBack());
  wire("atlas-style").addEventListener("change", (e) => {
    prefs.set("atlas-style", e.target.value);
    atlasRepaint();
  });
  wire("assistant-avatar").addEventListener("change", (e) => {
    prefs.set("assistant-avatar", e.target.value);
    repaintAssistantAvatars();
  });
  wire("atlas-look").addEventListener("change", (e) => {
    prefs.set("atlas-look", e.target.value);
    atlasRepaint();
  });
  wire("face-look").addEventListener("change", (e) => {
    prefs.set("face-look", e.target.value);
    nameMarkRepaintAll();
    //: An Atlas on Auto takes its look from here (`atlasLook`).
    atlasRepaint();
  });
  wire("dash-mark").addEventListener("change", (e) => {
    prefs.set("dash-mark", e.target.value);
    paintDashEmblem();
  });
  wire("avatar-motion").addEventListener("change", (e) => {
    prefs.set("avatar-motion", e.target.value);
    document.documentElement.dataset.avatarMotion = e.target.value;
  });
  wire("progress-motion").addEventListener("change", (e) => {
    prefs.set("progress-motion", e.target.value);
    document.documentElement.dataset.progressMotion = e.target.value;
    document.documentElement.toggleAttribute("data-progress-chosen", e.target.value === "always");
    renderProgressMotionHint();
  });
  wire("pref-show-thinking-words").addEventListener("change", (e) => {
    prefs.set("show-thinking-words", e.target.checked ? "on" : "off");
  });
  wire("bg-motion").addEventListener("change", (e) => {
    prefs.set("bg-motion", e.target.value);
    // Still vs moving is decided in setup, so the sketch has to be rebuilt.
    if (bgArtOn()) startBgArt();
  });
  // Custom CSS (advanced).
  wire("custom-css-apply").addEventListener("click", () => {
    const css = $("custom-css").value;
    prefs.set("custom-css", css);
    applyCustomCss(css);
    $("custom-css-status").textContent = "Applied.";
  });
  wire("custom-css-clear").addEventListener("click", () => {
    prefs.remove("custom-css");
    $("custom-css").value = "";
    applyCustomCss("");
    $("custom-css-status").textContent = "Cleared.";
  });
  wire("appearance-reset").addEventListener("click", resetAppearance);
  wire("theme-reset").addEventListener("click", resetThemeOnly);

  wire("theme-clear-overrides").addEventListener("click", clearManualOverrides);

  wire("harmony-apply").addEventListener("click", applyHarmony);
  wire("custom-theme-save").addEventListener("click", () => {
    saveCurrentLook().catch((error) => toast(error.message, true));
  });
  wire("custom-theme-name").addEventListener("keydown", (e) => {
    if (e.key === "Enter") $("custom-theme-save").click();
  });
  wire("look-surprise").addEventListener("click", () => settingsLook.lookFile.surpriseNow());
  wire("look-export").addEventListener("click", () => settingsLook.lookFile.exportNow());
  wire("look-import").addEventListener("click", () => pickJsonFile("look-import-file", (data) => settingsLook.lookFile.importNow(data)));

  wire("log-source").addEventListener("change", renderActiveLogView);
  wire("log-level").addEventListener("change", renderActiveLogView);
  wire("log-requests").addEventListener("change", renderActiveLogView);

  wire("log-filter").addEventListener("input", (event) => {
    if (event.isTrusted) settingsLook.logFilterFromRun = false;
    clearTimeout(logFilterDebounceTimeout);
    logFilterDebounceTimeout = setTimeout(renderActiveLogView, 150);
  });
  wire("logs-copy").addEventListener("click", copyLogs);
  wire("logs-clear").addEventListener("click", clearLogs);
  wire("logs-bundle").addEventListener("click", downloadSupportBundle);
  wire("log-live-toggle").addEventListener("click", () => renderLogs.toggleLive());
  wire("logs-email-bundle").addEventListener("click", () => emailSupportReport(""));

  wire("log-follow").addEventListener("change", (event) => {
    logFollowPinned = event.target.checked;
    if (event.target.checked) scrollLogToBottom();
  });

  // Scrolling up is how you say "stop moving, I am reading this", so it pauses
  // the follow rather than fighting you for the scroll position. Scrolling back
  // to the bottom resumes it, which is the same gesture every terminal uses.
  // Both containers get the listener, only one is ever visible at a time, but
  // whichever it is has to pause Follow the same way.
  //: Live records draw together, at most four times a second, not once each: every request is a
  //: log line, and each draw rebuilt up to 500 rows and laid them out (190ms of forced layout at
  //: 4x across the draws on opening Logs, INBOX 1111). `toBottom` is the browser's own errors.
  //: Nothing is drawn while nobody can see it: with Settings minimised, or the app's window hidden, the
  //: console went on drawing behind every other page (owner, 2026-12-23: up to a second of each second).
  //: The next draw also waits ten times as long as the last one took, because a slow draw writes a lag
  //: line of its own, and that line is a record to draw.
  const logShows = () => !document.hidden && $("settings-logs").checkVisibility({ visibilityProperty: true });
  renderActiveLogView.soon = (toBottom) => {
    if ($("log-live").dataset.state === "paused") return;
    renderActiveLogView.bottom ||= toBottom;
    renderActiveLogView.owed = !logShows();
    if (renderActiveLogView.owed) return;
    renderActiveLogView.frame ||= setTimeout(() => {
      renderActiveLogView.frame = 0;
      renderActiveLogView.owed = !logShows();
      if (renderActiveLogView.owed) return;
      const from = performance.now();
      renderActiveLogView();
      if (renderActiveLogView.bottom) scrollLogToBottom();
      renderActiveLogView.bottom = false;
      renderActiveLogView.took = performance.now() - from;
    }, Math.min(5000, Math.max(250, 10 * (renderActiveLogView.took || 0))));
  };
  //: What arrived meanwhile is drawn once, when the console shows again.
  const logCatchUp = () => {
    if (renderActiveLogView.owed && logScreenOpen) renderActiveLogView.soon();
  };
  document.addEventListener("visibilitychange", logCatchUp);
  window.addEventListener("panel-restored", logCatchUp);
  //: Only drawn with the Logs section open, which is after this file is in (settings.js: renderLogs).

  //: The read waits for a timer past the frame (the stream appends rows between scrolls, and
  //: reading `scrollHeight` right after laid the whole list out: 120ms in the handler at 4x).
  for (const id of ["log-list", "log-terminal"]) {
    let queued = false;
    wire(id).addEventListener("scroll", () => {
      if (queued || !$("log-follow").checked) return;
      queued = true;
      afterFrames(() => setTimeout(() => {
        queued = false;
        logFollowPinned = nearLogBottom();
        $("log-follow-label").classList.toggle("is-paused", !logFollowPinned);
      }), 1);
    }, { passive: true });
  }

  //: Reading up draws the next window of older records at once (INBOX 1608); they are held in
  //: memory for the session, so the list never has to ask for them twice.
  wire("log-list").addEventListener("scroll", (event) => {
    const list = event.currentTarget;
    if (list.scrollTop < 80) list.querySelector(":scope > li:first-child > button")?.click();
  });
  //: Re-reads the server's records now: for when Follow is off, or the stream is reconnecting.
  wire("logs-refresh").addEventListener("click", async () => {
    const button = $("logs-refresh");
    setBusy(button, true);
    await renderLogs();
    setBusy(button, false);
    toast("Log refreshed.");
  });

  onSurface("settings-logs", () => {
    for (const button of document.querySelectorAll("#log-view-toggle button")) {
      button.addEventListener("click", () => {
        logView = button.dataset.view;
        prefs.set("logView", logView);
        for (const b of document.querySelectorAll("#log-view-toggle button")) {
          b.classList.toggle("active", b === button);
        }
        $("log-list").classList.toggle("hidden", logView !== "list");
        $("log-terminal").classList.toggle("hidden", logView !== "terminal");
        $("log-terminal-hint").classList.toggle("hidden", logView !== "terminal");
        renderActiveLogView();
        scrollLogToBottom();
      });
      // The markup hardcodes "List" as the active button; a returning visitor
      // whose last choice (localStorage) was "terminal" needs that reflected
      // here too, not just in which container renders.
      button.classList.toggle("active", button.dataset.view === logView);
    }
    $("log-list").classList.toggle("hidden", logView !== "list");
    $("log-terminal").classList.toggle("hidden", logView !== "terminal");
    $("log-terminal-hint").classList.toggle("hidden", logView !== "terminal");
  });

  wire("sampling-reset").addEventListener("click", async () => {
    const was = { ...(samplingState?.overrides || {}) };
    try {
      await apiJson("/models/sampling", {
        method: "PUT",
        body: JSON.stringify({ overrides: {} }),
      });
      if (Object.keys(was).length) pushRequestUndo("Reset the sampling settings", "/models/sampling", "PUT", { overrides: was }, { overrides: {} }, loadSamplingSettings);
      toast("Back to what each model recommends.");
    } catch {
      toast(voiceLine("failed", "reset those settings"), true, { action: ["Reload them", loadSamplingSettings] });
    }
    await loadSamplingSettings();
  });

  //: The persona hint's "(Atlas)" follows the name too.
  onSurface("settings-personas", () => {
    $("persona-placeholder-hint").textContent = `Write {ai_name} where the name should go and it is replaced with ${AI_NAME}. Optional.`;
  });

  wire("atlas-open").addEventListener("click", () => openHelpChat());

  //: Moved here from the boot files (W27): only this file calls them.
  function applyHarmony() {
    const base = $("harmony-base").value;
    const kind = $("harmony-kind").value;
    const scheme = harmonyScheme(base, kind, resolvedTheme() === "dark");
    const note = $("harmony-note");
    if (!scheme) {
      note.textContent = "That colour didn't parse: try picking it again.";
      return;
    }
    prefs.set("accent-custom", scheme.accent);
    // A scheme's background is worked out *for a mode*, the same accent wants a
    // near-white page in light and a near-black one in dark. Storing only the one
    // for whichever mode happened to be on is what made the light/dark toggle
    // "stop working on the background": the stored value is written inline on
    // <html>, and an inline custom property outranks every `[data-mode="dark"]`
    // rule in the stylesheet, so the page stayed put while the rest of the UI
    // changed around it. Both are computed and stored; `currentPageBackground`
    // picks the right one whenever the mode changes.
    const dark = harmonyScheme(base, kind, true);
    const light = harmonyScheme(base, kind, false);
    prefs.set("page-bg", light ? light.page : scheme.page);
    prefs.set("page-bg-dark", dark ? dark.page : scheme.page);
    applyCustomAccent(scheme.accent);
    applyPageBackground(currentPageBackground());
    renderAppearance();
    note.textContent =
      `Accent ${scheme.accent}, background ${scheme.page}. ` +
      "Both have their own Clear buttons above if you'd rather start again.";
  }

  async function copyLogs() {
    const shown = logRecords.filter(logMatchesFilters);
    if (!shown.length) {
      toast("Nothing to copy: the filters above are hiding every record.", "info");
      return;
    }
    const text = shown.map(logRecordText).join("\n");
    if (await copyToClipboard(text)) {
      toast(`Copied ${nounCount(shown.length, "record")}.`);
    }
  }

  // Drop the manual layer, keeping the chosen theme, the counterpart to
  // "reset the theme" below.
  function clearManualOverrides() {
    for (const key of manualOverrides()) prefs.remove(key);
    applyCustomAccent(null);
    applyPageBackground(null);
    applyThemePreset(activeThemePreset());
    renderAppearance();
    toast("Your manual changes are cleared, the theme is showing on its own.");
  }

  function applyContrast(on) {
    if (on) document.documentElement.dataset.contrast = "on";
    else delete document.documentElement.dataset.contrast;
    prefs.set("contrast", on ? "on" : "off");
  }

  // Drop the theme, keeping every manual change, so "reset the theme to
  // default because I want my own colours instead" does exactly that, rather
  // than wiping the colours too (user request).
  function resetThemeOnly() {
    prefs.remove("themePreset");
    applyThemePreset("");
    renderAppearance();
    toast("Theme reset to the app default. Your own changes are still applied.");
  }

  function nearLogBottom() {
    const list = activeLogContainer();
    // 40px of slack: "close enough to the bottom that you meant to be there".
    return list.scrollHeight - list.scrollTop - list.clientHeight < 40;
  }
})();
