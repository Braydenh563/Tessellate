// settings-appearance.js: the Appearance pane's drawing: theme presets, glass rows, the pane render, the palette grid and the reset.
// Split out of settings.js (L-world-class-914): wrapped, loaded in the `settingsControls` bundle (lazy-entries.js) before settings-controls-appearance.js, so it is here before the Settings window can be drawn.
// Shared `let`s stay in settings.js; this file reads and writes them as globals.

(() => {
  function _segActive(groupId, attr, value) {
    for (const b of document.querySelectorAll(`#${groupId} button`)) {
      b.classList.toggle("active", b.dataset[attr] === value);
    }
  }

  function renderThemePresets() {
    const holder = $("theme-presets");
    if (!holder) return;
    holder.replaceChildren();
    const active = activeThemePreset();
    for (const [name, preset] of Object.entries(THEME_PRESETS)) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "theme-card";
      button.dataset.preset = name;
      button.title = `Apply the ${preset.label} theme`;
      button.setAttribute("aria-pressed", String(name === active));
      const swatch = document.createElement("span");
      swatch.className = "theme-swatch";
      // Four overlapping dots: page, card, accent, ink.
      for (const colour of themeSwatch(preset)) {
        const dot = document.createElement("i");
        dot.className = "theme-dot";
        dot.style.background = colour;
        swatch.appendChild(dot);
      }
      const caption = document.createElement("span");
      caption.className = "theme-card-name";
      caption.textContent = preset.label;
      button.append(swatch, caption);
      button.addEventListener("click", () => {
        // Clicking the active theme turns it off, so the control is a toggle
        // rather than a one-way door.
        // `true`: this is the user asking for the theme, so it clears the
        // manual tweaks that would otherwise cancel parts of it.
        applyThemePreset(name === active ? "" : name, true);
        renderAppearance();
      });
      holder.appendChild(button);
    }

    // Say plainly which manual settings are covering the theme, so a theme that
    // "isn't working" has a visible cause and a one-click fix beside it.
    const overrides = manualOverrides();
    const note = $("theme-override-note");
    if (!active && !overrides.length) {
      note.textContent = "No theme selected: the app's default look.";
    } else if (!overrides.length) {
      note.textContent = `${THEME_PRESETS[active].label} is showing exactly as designed.`;
    } else {
      note.textContent =
        `${nounCount(overrides.length, "setting")} you changed ` +
        `(${overrides.join(", ")}) ${overrides.length === 1 ? "is" : "are"} on top of ` +
        (active ? `the ${THEME_PRESETS[active].label} theme.` : "the default look.");
    }
    $("theme-clear-overrides").disabled = overrides.length === 0;
    $("theme-reset").disabled = !active;
  }

  //: The accent the theme wears with no accent chosen: read with the choice
  //: (the data-accent rule, an inline custom colour) lifted for one
  //: synchronous style read, so nothing paints in between.
  //: Kept for as long as the palette, mode, theme and custom CSS stand: lifting the choice and putting it back is two
  //: whole-page style recalculations, once per Appearance open (the lag log).
  function themeDefaultAccent() {
    const root = document.documentElement;
    //: Only what a rule sets `--accent` from: the palette, the mode and the theme. Any other
    //: attribute (`data-motion`, density, font) made a new key, and so a lift, a read and a
    //: restore: 31ms of a motion choice at 4x (INBOX 1534).
    const key = ["data-palette", "data-mode", "data-theme"].map((n) => root.getAttribute(n)).join("|") + prefs.get("custom-css", "");
    if (themeDefaultAccent.kept?.key === key) return themeDefaultAccent.kept.value;
    const chosen = root.dataset.accent;
    const inline = root.style.getPropertyValue("--accent");
    const priority = root.style.getPropertyPriority("--accent");
    delete root.dataset.accent;
    root.style.removeProperty("--accent");
    const value = getComputedStyle(root).getPropertyValue("--accent").trim();
    if (chosen !== undefined) root.dataset.accent = chosen;
    if (inline) root.style.setProperty("--accent", inline, priority);
    themeDefaultAccent.kept = { key, value };
    return value;
  }

  //: **A setting that needs another one on is dimmed, never dead** (the owner,
  //: 2026-11-01: "why are the glass controls disabled, i wanna use them").
  //: `.dependent-off` stays usable, and using it turns its parent on
  //: (`glassWake`, settings-controls.js). Only Performance mode, which says
  //: why, still holds the glass rows down (`.disabled-row`).
  function renderGlassRows() {
    const perf = perfModeOn();
    const glassOff = appearancePref("glass") !== "on";
    $("glass-row").classList.toggle("disabled-row", perf);
    for (const id of ["glass-sheen-row", "glass-controls-row", "glass-blur-row", "glass-opacity-row"]) {
      $(id).classList.toggle("disabled-row", perf);
      $(id).classList.toggle("dependent-off", glassOff && !perf);
    }
    const sheenOff = glassOff || appearancePref("glass-sheen") !== "on";
    $("glass-sheen-strength-row").classList.toggle("disabled-row", perf);
    $("glass-sheen-strength-row").classList.toggle("dependent-off", sheenOff && !perf);
  }

  function renderAppearance() {
    renderThemePresets();
    const holder = $("accent-swatches");
    holder.replaceChildren();
    for (const accent of ACCENTS) {
      const button = document.createElement("button");
      button.className = "accent-swatch";
      //: Default is no accent at all, the palette's own: the swatch shows
      //: that, not a fixed hex (owner, 2026-10-12: "the selected one should
      //: match the default colour").
      //: The default swatch's colour is a page-wide style read with the accent
      //: lifted; inside the first show it settled the style of the pane the
      //: press had just shown (90 of 250 ms at 4x CPU, L-world-class-355). So
      //: the last colour read (or the stock one) now, the theme's own a frame on.
      button.style.background = accent.swatch;
      if (accent.name === "indigo") {
        button.style.background = themeDefaultAccent.kept?.value || accent.swatch;
        afterFrames(() => setTimeout(() => (button.style.background = themeDefaultAccent() || accent.swatch)), 1);
      }
      button.title = accent.label;
      button.setAttribute("aria-label", `${accent.label} accent`);
      // A custom colour wins, so no preset shows as active while it's set.
      const customSet = Boolean(prefs.get("accent-custom", null));
      button.classList.toggle("active", !customSet && accent.name === activeAccent());
      button.addEventListener("click", () => {
        prefs.remove("accent-custom"); // presets clear a custom colour
        applyAccent(accent.name); // re-derives the inline colour from scratch
        renderAppearance();
      });
      holder.appendChild(button);
    }
    renderCustomThemes();
    // Seed the harmony picker from whatever accent is showing, so "Apply" on an
    // untouched picker keeps the colour you already have rather than jumping to
    // an arbitrary default.
    //: Seeded a timer past the frame: the read settles the style of a page the
    //: press has just rewritten, and was the press's largest cost (the lag
    //: log: 295ms of a 376ms press, forced).
    afterFrames(() => setTimeout(() => {
      const showing = getComputedStyle(document.documentElement).getPropertyValue("--accent").trim();
      if (/^#[0-9a-f]{6}$/i.test(showing)) $("harmony-base").value = showing;
    }), 1);
    $("contrast-toggle").checked = prefs.get("contrast", null) === "on";
    _segActive("motion-seg", "motionChoice", MOTION.choice(appearancePref("motion")));
    for (const b of document.querySelectorAll("#motion-seg button")) b.setAttribute("aria-pressed", String(b.classList.contains("active")));
    $("ui-motion-toggle").checked = appearancePref("ui-motion") !== "off";
    $("bg-art-toggle").checked = bgArtOn();
    $("bg-intensity-row").classList.toggle("hidden", !bgArtOn());
    $("progress-motion").value = appearancePref("progress-motion");
    $("pref-show-thinking-words").checked = appearancePref("show-thinking-words") !== "off";
    $("avatar-motion").value = appearancePref("avatar-motion");
    $("avatar-follow").checked = appearancePref("avatar-follow") === "on";
    $("avatar-buddy").value = appearancePref("avatar-buddy");
    mountBuddyCustom();
    mountBuddyActivities();
    //: The menu's file reaches into the faces at load, so it waits for them.
    afterCharacters(mountBuddyPresets);
    try {
      $("avatar-buddy-motion").value = prefs.get("avatar-buddy-motion", null) || "follow";
    } catch (e) {
      $("avatar-buddy-motion").value = "follow";
    }
    $("avatar-buddy-rest").value = prefs.get("avatar-buddy-rest", null) || "mains";
    nameMarkBuddyMotionApply();
    nameMarkBuddySizeSelect();
    $("atlas-style").value = appearancePref("atlas-style");
    $("assistant-avatar").value = appearancePref("assistant-avatar");
    $("atlas-look").value = appearancePref("atlas-look");
    $("face-look").value = appearancePref("face-look");
    $("dash-mark").value = appearancePref("dash-mark");
    renderProgressMotionHint();
    $("bg-motion").value = appearancePref("bg-motion");
    $("bg-motion-row").classList.toggle("hidden", !bgArtOn());
    renderBgMotionHint();
    $("perf-mode").value = appearancePref("perf");
    const perfWhy = perfModeReason();
    $("perf-mode-hint").textContent = perfWhy;
    $("perf-mode-hint").classList.toggle("hidden", !perfWhy);
    $("glass-toggle").checked = appearancePref("glass") === "on";
    $("glass-sheen-toggle").checked = appearancePref("glass-sheen") === "on";
    $("glass-controls-toggle").checked = appearancePref("glass-controls") === "on";
    if ($("page-wash-toggle")) $("page-wash-toggle").checked = appearancePref("page-wash") === "on";
    $("glass-sheen-strength").value = appearancePref("glass-sheen-strength");
    $("glass-sheen-strength-value").textContent = `${appearancePref("glass-sheen-strength")}%`;
    renderGlassRows();
    $("bg-intensity").value = appearancePref("bg-intensity");
    $("bg-intensity-value").textContent = `${appearancePref("bg-intensity")}%`;
    renderBgStyleGrid();
    renderBgStyleHint();
    $("radius-slider").value = appearancePref("radius");
    $("radius-value").textContent = `${appearancePref("radius")}px`;
    $("glass-blur").value = appearancePref("glass-blur");
    $("glass-blur-value").textContent = `${appearancePref("glass-blur")}px`;
    $("glass-opacity").value = appearancePref("glass-opacity");
    $("glass-opacity-value").textContent = `${appearancePref("glass-opacity")}%`;
    $("zoom-slider").value = appearancePref("zoom");
    $("zoom-value").textContent = `${appearancePref("zoom")}%`;
    _segActive("border-style-seg", "borderChoice", appearancePref("border-style", "solid"));
    $("shadow-intensity").value = appearancePref("shadow-intensity", "5");
    $("shadow-intensity-value").textContent = `${appearancePref("shadow-intensity", "5")}%`;
    window.valueField?.refresh();
    $("accent-custom").value = prefs.get("accent-custom", null) || "#4664f0";
    $("page-bg-custom").value = prefs.get("page-bg", null) || "#f5f7fb";
    $("custom-css").value = prefs.get("custom-css", null) || "";
    // Intensity only matters while the background art is on; using it turns the art on.
    $("bg-intensity-row").classList.toggle("dependent-off", !bgArtOn());
    renderPaletteGrid();
    _segActive("theme-seg", "themeChoice", effectiveTheme());
    _segActive("fontsize-seg", "fontsize", appearancePref("fontsize"));
    //: Two lists, not wells (INBOX 670): a value no option carries (a font a
    //: saved look set that the list does not offer) leaves the list on its
    //: first row rather than on a blank.
    $("font-seg").value = appearancePref("font");
    $("density-seg").value = prefs.get("density", null) || "auto";
    $("read-leading").value = appearancePref("read-leading");
    $("read-measure").value = appearancePref("read-measure");
    settingsReadouts.auto?.();
  }

  // A frozen background with no explanation reads as a broken app, which is
  // how it was reported. Say which setting is holding it still, and that
  // "Moving" will override it.
  //: The one case where this setting is *not* in charge, said where the choice
  //: is made rather than left to be discovered. "Always move" overrides this
  //: app's own Motion choice, Off; it deliberately does not override the operating
  //: system's, which can be on for a medical reason. `typingDots` still steps

  function renderPaletteGrid() {
    const grid = $("palette-grid");
    if (!grid) return;
    const current = activePalette();
    const dark = resolvedTheme() === "dark";
    grid.replaceChildren();
    for (const palette of PALETTES) {
      const swatch = dark ? palette.dark : palette.light;
      const card = document.createElement("button");
      card.type = "button";
      card.className = "theme-card";
      card.setAttribute("aria-pressed", String(palette.id === current));
      card.title = palette.note;

      const preview = document.createElement("span");
      preview.className = "theme-preview";
      // The preview must show *its own* palette, so these are inline.
      preview.style.background = swatch.page;
      preview.style.setProperty("--sw-card", swatch.card);
      preview.style.setProperty("--sw-accent", swatch.accent);
      preview.style.setProperty("--sw-border", swatch.border);

      const name = document.createElement("span");
      name.className = "theme-name";
      name.textContent = palette.name;
      const note = document.createElement("span");
      note.className = "theme-note";
      note.textContent = palette.note;

      card.append(preview, name, note);
      card.addEventListener("click", () => {
        // A palette brings its own accent, and an accent chosen earlier sits at
        // higher specificity: leaving it would make every palette come out the
        // same colour, which reads as the picker not working. The accent row
        // below is still there to deviate from the palette afterwards.
        const hadAccent =
          activeAccent() !== "indigo" || prefs.get("accent-custom", null);
        prefs.remove("accent-custom");
        applyCustomAccent(null);
        applyAccent("indigo");
        applyPalette(palette.id);
        renderAppearance();
        toast(
          hadAccent
            ? `Palette: ${palette.name}. Its own accent is back, pick another below if you'd rather.`
            : `Palette: ${palette.name}.`
        );
      });
      grid.appendChild(card);
    }
  }

  function resetAppearance() {
    for (const key of [
      "fontsize", "font", "density", "glass", "perf", "motion", "ui-motion", "reply-motion", "progress-motion", "avatar-motion", "avatar-follow", "avatar-buddy", "avatar-buddy-size", "avatar-buddy-actions", "atlas-style", "assistant-avatar", "atlas-look", "face-look", "dash-mark", "avatar-buddy-motion", "avatar-buddy-rest", "avatar-buddy-entrances", "bg-intensity", "accent",
      "contrast", "bgArt", "theme", "radius", "glass-blur", "glass-opacity",
      "glass-sheen", "glass-sheen-strength", "glass-controls", "page-wash", "bg-style", "bg-motion", "palette", "themePreset",
      "accent-custom", "page-bg", "custom-css", "zoom",
    ]) {
      prefs.remove(key);
    }
    delete document.documentElement.dataset.accent;
    delete document.documentElement.dataset.contrast;
    delete document.documentElement.dataset.theme;
    applyCustomAccent(null);
    applyPageBackground(null);
    applyCustomCss("");
    stopBgArt();
    applyAppearance();
    renderBrandLogo();
    renderAppearance();
    toast("Appearance reset to defaults.");
  }

  Object.assign(window, { renderAppearance, renderGlassRows, renderThemePresets, resetAppearance });
})();
