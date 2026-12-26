// settings-appearance.js: the Appearance pane's drawing: theme presets, glass rows, the pane render, the palette grid and the reset.
// Split out of settings.js (L-world-class-914): wrapped, loaded in the `settingsControls` bundle (lazy-entries.js) before settings-controls-maintenance.js (which wraps `renderThemePresets` at load) and settings-controls-appearance.js, so it is here before the Settings window can be drawn.
// Shared `let`s stay in settings.js; this file reads and writes them as globals.

(() => {
  //: The same words again are a new text node, and so a layout of the row.
  const say = (id, text) => { if ($(id).textContent !== text) $(id).textContent = text; };
  function _segActive(groupId, attr, value) {
    for (const b of document.querySelectorAll(`#${groupId} button`)) {
      b.classList.toggle("active", b.dataset[attr] === value);
    }
  }

  //: The three rows of cards here are built once and marked after that (L-general-6454): every press in Appearance used to
  //: make all fifty again, 8 of its 11 ms, and took the focus off the card that was pressed.
  function renderThemePresets() {
    const holder = $("theme-presets");
    if (!holder) return;
    const active = activeThemePreset();
    for (const [name, preset] of holder.childElementCount ? [] : Object.entries(THEME_PRESETS)) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "theme-card";
      button.dataset.preset = name;
      button.title = `Apply the ${preset.label} theme`;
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
        applyThemePreset(name === activeThemePreset() ? "" : name, true);
        renderAppearance();
      });
      holder.appendChild(button);
    }
    for (const card of holder.querySelectorAll(".theme-card")) {
      const { preset } = card.dataset;
      card.setAttribute("aria-pressed", String(preset === active));
      //: A card shows the mode that is on, light or dark.
      const colours = themeSwatch(THEME_PRESETS[preset]);
      card.querySelectorAll(".theme-dot").forEach((dot, i) => (dot.style.background = colours[i]));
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
        `(${overrides.map((key) => (key === "theme" ? "mode" : key.replace(/-/g, " "))).join(", ")}) ${overrides.length === 1 ? "is" : "are"} on top of ` +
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
    //: Nothing chosen: what the page wears is the theme's own, and is already known.
    if (chosen === undefined && !inline) return currentAccentHex();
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
  //: `GLASS_LOOKS` are the ready-made ones: a look is an opacity and a blur, and the pressed one is whichever the two
  //: dials now say, so moving a dial off a look leaves none pressed. Clear is of no use over a faint picture, so it
  //: also raises the background to `ground` when the person has it lower (settings-controls-appearance.js). Each is a
  //: clear step in opacity from the next: Thick and Frosted were both solid, and told apart by blur alone they looked
  //: the same (the owner, 2026-12-23). Thick is the glass the app starts with.
  const GLASS_LOOKS = {
    thick: { "glass-opacity": APPEARANCE_DEFAULTS["glass-opacity"], "glass-blur": APPEARANCE_DEFAULTS["glass-blur"] },
    frosted: { "glass-opacity": "70", "glass-blur": "24", ground: 40 },
    light: { "glass-opacity": "35", "glass-blur": "8", ground: 60 },
    clear: { "glass-opacity": "5", "glass-blur": "0", ground: 100 },
  };

  //: The look the dials make, or "" for a mix of the person's own.
  function glassLookNow() {
    return Object.keys(GLASS_LOOKS).find((name) => ["glass-opacity", "glass-blur"].every((key) => Number(GLASS_LOOKS[name][key]) === Number(appearancePref(key)))) || "";
  }

  function renderGlassRows() {
    const perf = perfModeOn();
    const glassOff = appearancePref("glass") !== "on";
    $("glass-perf-hint").classList.toggle("hidden", !perf);
    $("glass-row").classList.toggle("disabled-row", perf);
    for (const id of ["glass-look-row", "glass-opacity-row", "glass-blur-row", "glass-sheen-strength-row", "glass-controls-row"]) {
      $(id).classList.toggle("disabled-row", perf);
      $(id).classList.toggle("dependent-off", glassOff && !perf);
    }
    const look = glassOff ? "" : glassLookNow();
    for (const button of $("glass-looks").children) {
      const { glassLook: name } = button.dataset;
      button.setAttribute("aria-pressed", String(name === look));
      //: Each preview is drawn from the numbers its press sets.
      button.style.setProperty("--look-pane", `${GLASS_LOOKS[name]["glass-opacity"]}%`);
      button.style.setProperty("--look-blur", `${GLASS_LOOKS[name]["glass-blur"]}px`);
    }
    //: No shine is the strength at 0, one dial where there were a switch and a dial.
    const shown = {
      "glass-opacity": [appearancePref("glass-opacity"), "%"],
      "glass-blur": [appearancePref("glass-blur"), "px"],
      "glass-sheen-strength": [appearancePref("glass-sheen") === "on" ? appearancePref("glass-sheen-strength") : "0", "%"],
      "glass-bg": [appearancePref("bg-intensity"), "%"],
      "bg-intensity": [appearancePref("bg-intensity"), "%"],
    };
    for (const [id, [value, unit]] of Object.entries(shown)) {
      if ($(id).value !== value) $(id).value = value;
      say(`${id}-value`, `${value}${unit}`);
    }
    for (const id of ["glass-bg-row", "bg-intensity-row"]) $(id).classList.toggle("dependent-off", !bgArtOn());
  }
  renderGlassRows.looks = GLASS_LOOKS;
  renderGlassRows.look = glassLookNow;

  function renderAppearance() {
    //: Through `window`: settings-controls-maintenance.js wraps the global to add the cards' preview eyes.
    window.renderThemePresets();
    document.dispatchEvent(new Event("appearance-rendered")); // the per-tab colours redraw on it (settings-controls-appearance.js)
    const holder = $("accent-swatches");
    if (!holder.childElementCount) {
      for (const accent of ACCENTS) {
        const button = document.createElement("button");
        button.className = "accent-swatch";
        button.title = accent.label;
        button.setAttribute("aria-label", `${accent.label} accent`);
        button.addEventListener("click", () => {
          prefs.remove("accent-custom"); // presets clear a custom colour
          applyAccent(accent.name); // re-derives the inline colour from scratch
          renderAppearance();
        });
        holder.appendChild(button);
      }
    }
    for (const [i, accent] of ACCENTS.entries()) {
      const button = holder.children[i];
      //: Default is no accent at all, the palette's own: the swatch shows
      //: that, not a fixed hex (owner, 2026-10-12: "the selected one should
      //: match the default colour").
      //: The default swatch's colour is a page-wide style read with the accent
      //: lifted; inside the first show it settled the style of the pane the
      //: press had just shown (90 of 250 ms at 4x CPU, L-world-class-355). So
      //: the last colour read (or the stock one) now, the theme's own a frame on.
      if (accent.name !== "indigo") button.style.background = accent.swatch;
      else {
        button.style.background = themeDefaultAccent.kept?.value || accent.swatch;
        afterFrames(() => setTimeout(() => (button.style.background = themeDefaultAccent() || accent.swatch)), 1);
      }
      // A custom colour wins, so no preset shows as active while it's set.
      const customSet = Boolean(prefs.get("accent-custom", null));
      button.classList.toggle("active", !customSet && accent.name === activeAccent());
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
      if (hexRgb.six(showing)) $("harmony-base").value = showing;
    }), 1);
    $("contrast-toggle").checked = prefs.get("contrast", null) === "on";
    $("technical-names-toggle").checked = appName.technical();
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
    $("avatar-buddy-rest").value = prefs.get("avatar-buddy-rest", null) || "still";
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
    $("bg-lean").checked = appearancePref("bg-lean") === "on";
    $("bg-lean-row").classList.toggle("hidden", !bgArtOn());
    renderBgMotionHint();
    $("perf-mode").value = appearancePref("perf");
    const perfWhy = perfModeReason();
    say("perf-mode-hint", perfWhy);
    $("perf-mode-hint").classList.toggle("hidden", !perfWhy);
    $("glass-toggle").checked = appearancePref("glass") === "on";
    $("glass-controls-toggle").checked = appearancePref("glass-controls") === "on";
    if ($("page-wash-toggle")) $("page-wash-toggle").checked = appearancePref("page-wash") === "on";
    renderGlassRows();
    renderBgStyleGrid();
    renderBgStyleHint();
    $("radius-slider").value = appearancePref("radius");
    say("radius-value", `${appearancePref("radius")}px`);
    $("zoom-slider").value = appearancePref("zoom");
    say("zoom-value", `${appearancePref("zoom")}%`);
    _segActive("border-style-seg", "borderChoice", appearancePref("border-style", "solid"));
    $("shadow-intensity").value = appearancePref("shadow-intensity", "5");
    say("shadow-intensity-value", `${appearancePref("shadow-intensity", "5")}%`);
    window.valueField?.refresh();
    $("accent-custom").value = prefs.get("accent-custom", null) || "#4664f0";
    $("page-bg-custom").value = prefs.get("page-bg", null) || "#f5f7fb";
    $("custom-css").value = prefs.get("custom-css", null) || "";
    renderPaletteGrid();
    _segActive("theme-seg", "themeChoice", effectiveTheme());
    _segActive("fontsize-seg", "fontsize", appearancePref("fontsize"));
    //: Two lists, not wells (INBOX 670): a value no option carries (a font a
    //: saved look set that the list does not offer) leaves the list on its
    //: first row rather than on a blank.
    $("font-seg").value = appearancePref("font");
    lazyScript("/css/fonts-lazy.css"); // each row of the two lists is set in its own face
    $("density-seg").value = prefs.get("density", null) || "auto";
    $("read-leading").value = appearancePref("read-leading");
    $("note-font").value = appearancePref("note-font");
    $("code-font").value = appearancePref("code-font");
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
    if (!grid.childElementCount) buildPaletteGrid(grid);
    const current = activePalette();
    const dark = resolvedTheme() === "dark";
    for (const [i, palette] of PALETTES.entries()) {
      const swatch = dark ? palette.dark : palette.light;
      const card = grid.children[i];
      card.setAttribute("aria-pressed", String(palette.id === current));
      // The preview must show *its own* palette, so these are inline.
      const { style } = card.querySelector(".theme-preview");
      style.background = swatch.page;
      style.setProperty("--sw-card", swatch.card);
      style.setProperty("--sw-accent", swatch.accent);
      style.setProperty("--sw-border", swatch.border);
    }
    if (prefs.get("palette-own", "") || grid.querySelector("[data-own]")) ensureModule("ownPalette").then((ok) => ok && LOOK.own.card(grid));
  }
  //: Also how your own palette is worn (own-palette.js).
  LOOK.choose = (id) => {
    prefs.remove("accent-custom");
    applyCustomAccent(null);
    applyAccent("indigo");
    applyPalette(id);
    renderAppearance();
  };

  function buildPaletteGrid(grid) {
    for (const palette of PALETTES) {
      const card = document.createElement("button");
      card.type = "button";
      card.className = "theme-card";
      card.title = palette.note;
      card.setAttribute("aria-description", palette.note);

      const preview = document.createElement("span");
      preview.className = "theme-preview";

      const name = document.createElement("span");
      name.className = "theme-name";
      name.textContent = palette.name;
      card.append(preview, name);
      card.addEventListener("click", () => {
        // A palette brings its own accent, and an accent chosen earlier sits at
        // higher specificity: leaving it would make every palette come out the
        // same colour, which reads as the picker not working. The accent row
        // below is still there to deviate from the palette afterwards.
        const hadAccent =
          activeAccent() !== "indigo" || prefs.get("accent-custom", null);
        LOOK.choose(palette.id);
        toast(
          hadAccent
            ? `Palette: ${palette.name}. Its own accent is back, pick another below if you'd rather.`
            : `Palette: ${palette.name}.`
        );
      });
      grid.appendChild(card);
    }
  }

  //: What each section of the page owns, by its fold's key (the page's own nav names them), so Reset can leave the ones
  //: the reader unticks. The screensaver goes through its own reset, and the bar's slots and clock are the notebook's.
  const RESET_KEYS = {
    themes: () => ["themePreset"],
    colour: () => ["palette", "palette-own", "theme", "accent", "accent-custom", "accent-tabs", "page-bg"],
    type: () => ["fontsize", "font", "note-font", "code-font", "density", "read-leading", "read-measure", "radius", "zoom"],
    glass: () => ["glass", "glass-blur", "glass-opacity", "glass-sheen", "glass-sheen-strength", "glass-controls"],
    effects: () => ["perf", "motion", "ui-motion", "reply-motion", "progress-motion", "contrast", "page-wash"],
    faces: () => [
      "avatar-motion", "avatar-follow", "avatar-buddy", "avatar-buddy-size", "avatar-buddy-actions", "atlas-style",
      "assistant-avatar", "atlas-look", "face-look", "dash-mark", "avatar-buddy-motion", "avatar-buddy-rest", "avatar-buddy-entrances",
    ],
    background: () => ["bgArt", ...BG_KEYS],
    screensaver: () => ["screensaver"],
    statusbar: () => ["status-autohide"],
    advanced: () => ["custom-css"],
  };
  const barChanged = () => Boolean(prefsCache?.status_bar_clock || prefsCache?.status_bar_hidden?.length);

  //: The page's own heading over a control, and the page's name over it, for the lists a reset asks with.
  const pageName = (el) => el?.closest(".settings-section")?.querySelector(":scope > .settings-pane-title h3, :scope > .dock h3")?.textContent.trim() || "";
  const settingSectionName = (el) =>
    el?.closest(".settings-group")?.querySelector("h3")?.textContent.trim() || pageName(el) || el?.closest("[role=dialog]")?.querySelector("h2, h3")?.textContent.trim() || "";
  //: The page's name in the sentence "Reset appearance" already set; outside a page, the section's own.
  const resetTitle = (el) => {
    const name = pageName(el) || settingSectionName(el);
    return `Reset ${name.charAt(0).toLowerCase()}${name.slice(1)}`;
  };

  //: Appearance's sections with what is changed in each, and the stored keys a reset of it removes: its own list and its rows'.
  function appearanceChanges() {
    //: Looked for in the whole document: popped out, the folds are in the panel and not in the page.
    const rows = (window.settingRowsIn?.(document.body) || []).filter((row) => row.look);
    return Object.keys(RESET_KEYS).map((key) => {
      const fold = document.querySelector(`[data-fold-key="appearance-${key}"]`);
      const own = rows.filter((row) => fold.contains($(row.id)));
      const covered = new Set(own.flatMap((row) => [row.key, row.by]));
      const extra = RESET_KEYS[key]().filter((name) => !covered.has(name));
      let count = new Set(own.filter(window.settingIsModified || (() => false)).map((row) => row.key)).size;
      count += extra.filter((name) => name !== "screensaver" && prefs.has(name) && prefs.get(name, "") !== String(themeValue(name) ?? APPEARANCE_DEFAULTS[name])).length;
      //: Kept as one record of what differs from the usual; the older one-word choice counts as one.
      if (key === "screensaver") count += screensaverChanges();
      if (key === "statusbar") count += Number(Boolean(prefsCache?.status_bar_clock)) + Number(Boolean(prefsCache?.status_bar_hidden?.length));
      return { key, name: settingSectionName(fold.firstElementChild), count, keys: [...new Set([...RESET_KEYS[key](), ...own.map((row) => row.key)])] };
    });
  }
  const screensaverChanges = () => (prefs.has("screensaver") ? Object.keys(prefs.json("screensaver", {})).length || 1 : 0);

  //: **Every reset asks what to keep** (the owner, 2026-12-24: "untick sections I dont want to reset"). `sections` are
  //: {key, name, count}; only the changed ones are listed. One change in all goes straight back, its Undo covers it.
  //: Answers the keys to reset, or null.
  function askResetSections(title, sections) {
    const changed = sections.filter((section) => section.count);
    if (changed.reduce((sum, section) => sum + section.count, 0) <= 1) return Promise.resolve(changed.map((section) => section.key));
    return new Promise((resolve) => {
      const overlay = make("div", "modal-overlay confirm-overlay");
      overlay.setAttribute("role", "dialog");
      overlay.setAttribute("aria-modal", "true");
      overlay.setAttribute("aria-labelledby", "reset-sections-name");
      const heading = make("h3", "confirm-title", title);
      heading.id = "reset-sections-name";
      const list = make("div", "reset-sections");
      const { close, open } = dialogLife(overlay, (answer) => resolve(answer || null));
      const boxes = changed.map((section) => {
        const label = make("label", "checkbox-label");
        const box = make("input");
        box.type = "checkbox";
        box.value = section.key;
        box.checked = true;
        label.append(box, make("span", "", section.name), make("small", "muted", section.count === 1 ? "1 change" : `${section.count} changes`));
        list.append(label);
        return box;
      });
      const ticked = () => boxes.filter((box) => box.checked).map((box) => box.value);
      const go = smallButton("Reset", "Reset the ticked sections", () => close(ticked()), false);
      go.classList.add("danger");
      list.addEventListener("change", () => { go.disabled = !ticked().length; });
      const row = make("div", "row confirm-actions");
      row.append(smallButton("Cancel", "Cancel", () => close(null)), go);
      const card = make("div", "card modal-card confirm-card");
      card.append(heading, make("p", "muted", "Untick anything you want to keep."), list, row);
      overlay.append(card);
      open(confirmDialog.host());
      boxes[0].focus();
    });
  }

  //: A reset button that only reaches its own section of a page: asks when it would take more than one change.
  //: `title` and `name` are for a button that takes something else than its section.
  async function confirmResetOne(el, count, { title = resetTitle(el), name = settingSectionName(el) } = {}) {
    if (count <= 1) return true;
    return Boolean((await askResetSections(title, [{ key: name, name, count }]))?.length);
  }
  function make(tag, className = "", text = "") {
    const el = document.createElement(tag);
    if (className) el.className = className;
    if (text) el.textContent = text;
    return el;
  }

  //: The page drawn again from what is stored now.
  function paintLook(background) {
    const root = document.documentElement;
    for (const key of ["accent", "contrast", "theme"]) delete root.dataset[key];
    applyCustomAccent(prefs.get("accent-custom", null));
    applyPageBackground(prefs.get("page-bg", null));
    applyCustomCss(prefs.get("custom-css", ""));
    if (background) stopBgArt();
    applyAppearance();
    syncStatusHide();
    renderBrandLogo();
  }
  //: These stored keys let go, the page drawn again, and one notice with the way back; its own, so the settings' is not
  //: raised beside it.
  function dropLook(keys, words, said) {
    const was = keys.filter((key) => prefs.has(key)).map((key) => [key, prefs.get(key, "")]);
    const quiet = () => Object.assign(settingsLook, { quiet: Date.now() + 5000, quietWords: words });
    const show = () => {
      paintLook(false);
      if (bgArtOn()) startBgArt();
      else stopBgArt();
      renderAppearance();
    };
    quiet();
    for (const [key] of was) prefs.remove(key);
    show();
    toast(said, false, { action: ["Undo", () => { quiet(); for (const [key, value] of was) prefs.set(key, value); show(); }] });
  }
  async function resetAppearance() {
    const changes = appearanceChanges();
    if (!changes.some((change) => change.count)) return toast("Appearance is already the default.");
    const sections = await askResetSections(resetTitle($("settings-appearance")), changes);
    if (!sections?.length) return;
    //: A stored value that is the look's own counts as no change, and is one as soon as the look goes: it goes with it.
    const goes = (change) => sections.includes(change.key) || (!change.count && sections.includes("themes"));
    const keys = changes.filter(goes).flatMap((change) => change.keys).filter((key) => key !== "screensaver");
    const was = keys.filter((key) => prefs.has(key)).map((key) => [key, prefs.get(key, "")]);
    for (const [key] of was) prefs.remove(key);
    resetAppearance.quiet();
    const bar = sections.includes("statusbar") && barChanged() ? [prefsCache.status_bar_hidden || [], Boolean(prefsCache.status_bar_clock)] : null;
    if (bar) resetAppearance.bar([], false);
    paintLook(sections.includes("background"));
    //: The rows read the colours the page now has. In the press that was a restyle of the whole page, and what they write
    //: a second (400ms at 4x): they follow the frame that shows the reset.
    afterFrames(resetAppearance.after);
    const saver = sections.includes("screensaver") ? await screensaverDo("reset") : null;
    resetAppearance.undo = () => {
      resetAppearance.quiet();
      for (const [key, value] of was) prefs.set(key, value);
      if (bar) resetAppearance.bar(...bar);
      if (saver) screensaverDo("set", saver);
      paintLook(sections.includes("background"));
      afterFrames(renderAppearance);
    };
  }
  //: The notebook's copy of each of these raises its own "changed" notice with an Undo of its own, which lay over the
  //: reset's: pressing it put nothing back.
  resetAppearance.quiet = () => Object.assign(settingsLook, { quiet: Date.now() + 5000, quietWords: "Reset appearance" });
  resetAppearance.bar = (hidden, clock) => {
    Object.assign(prefsCache, { status_bar_hidden: hidden, status_bar_clock: clock });
    applyStatusBarSlots();
    applyStatusClock();
    setPreference("status_bar_hidden", hidden);
    setPreference("status_bar_clock", clock);
    renderStatusBarSettings();
  };
  resetAppearance.after = () => {
    renderAppearance();
    //: Sent now, not after the 15 s hold: the removed keys are the notebook's copy too, or the next unlock or focus
    //: seeds the old theme back from it (L-documents-267).
    clearTimeout(uiStateSaveTimer);
    resetAppearance.quiet();
    flushUiState();
    //: Here, not in the press: the toast places itself with a rect read (L-general-564).
    toast("Appearance reset to defaults.", false, { action: ["Undo", () => resetAppearance.undo?.()] });
  };


  function applyAccent(name, remember = true) {
    // applyThemePreset re-applies the theme's accent without recording it as a
    // manual choice: otherwise merely picking a theme would pin its colour as
    // an override and the next theme couldn't change it.
    if (remember) prefs.set("accent", name);
    applyEffectiveAccent();
    if (bgArtOn()) startBgArt(); // repaint the background in the new accent
    refreshArtForTheme(); // its wash is painted from the accent as well
    renderBrandLogo(); // recolour the emblem too
  }

  function manualOverrides() {
    //: A stored value that is the look's own default is no change of the reader's: 100% zoom, and, with no theme on, the default accent.
    const own = { zoom: "100", accent: activeThemePreset() ? null : "indigo" };
    return OVERRIDABLE_KEYS.filter((key) => prefs.get(key, null) !== null && String(prefs.get(key, null)) !== own[key]);
  }

  // The two seeded styles say what they grew from and what grew, so the
  // name-to-ecosystem link is visible rather than a hidden rule (the species
  // are the same ones bg-art.js draws: same strains, same genome).
  function renderBgStyleHint() {
    const hint = $("bg-style-hint");
    if (!hint) return;
    if (typeof bgArtSeedText !== "function") {
      ensureModule("bgArt").then((ok) => ok && renderBgStyleHint());
      return;
    }
    const style = styleNow();
    let text = "";
    if ((style === "microbes" || style === "mycelium")) {
      const seed = bgArtSeedText();
      const { bgArtSpeciesName, bgArtStrainCount, bgArtStrains } = window.BgArtKit;
      const names = bgArtStrains(seed, bgArtStrainCount(seed)).map(bgArtSpeciesName);
      const list = names.length > 1 ? `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}` : names[0];
      text = `Grown from "${seed}": ${list}. A new display name grows a new one.`;
    }
    hint.textContent = text;
    hint.classList.toggle("hidden", !text);
  }

  //: The cards (Brief 95): a name and one line each, shown lightest first by
  //: their measured cost (`BG_ART_COST`, bg-art.js).
  const BG_ART_INFO = {
    aurora: ["Aurora", "Curtains of light"],
    constellation: ["Constellation", "Stars at three depths"],
    waves: ["Waves", "Rolling lines"],
    bubbles: ["Floating orbs", "Rising glass bubbles"],
    mesh: ["Mesh gradient", "Slow colour fields"],
    microbes: ["Microbes", "An ecosystem grown from your name"],
    mycelium: ["Mycelium", "A network grown from your name"],
    dusk: ["Dusk", "Hills, mist and the last light"],
    ripples: ["Ripples", "Rain and a strider on still water"],
    fireflies: ["Fireflies", "A meadow after dark"],
    rain: ["Rain", "Drops running down a window"],
    wander: ["Wander", "A broad pen, writing nothing"],
    drift: ["Drift", "Silk in slow air"],
    contours: ["Contour lines", "A map of hills that wander"],
    sand: ["Raked sand", "Grooves drawn around stones"],
    marble: ["Marbled paper", "Inks on water, combed and stirred"],
  };

  //: The groups the cards stand in: what a style is made of says what it costs and what can be chosen in it.
  const BG_KINDS = {
    art: ["From your colour", "Drawn in the accent colour, always a little on the move."],
    quiet: ["Nearly still", "Drawn once a minute or less, so they cost next to nothing."],
    place: ["Places", "From the screensaver. They use the most power and stay faint enough to read over."],
  };
  const placeOf = (style) => screensaverScenes.find((scene) => scene.behind && scene.id === style);
  const kindOf = (style) => (window.BgArtKit.quiet.has(style) ? "quiet" : placeOf(style) ? "place" : "art");
  //: What is up now: with "Change it" on, not always the one picked.
  const styleNow = () => (bgArtOn() && startBgArt.style) || bgArtStyle();
  const bgLabel = (style) => (BG_ART_INFO[style] || [placeOf(style).name, placeOf(style).about.replace(/\.$/, "")]);
  function bgCard(name) {
    const [label, note] = bgLabel(name);
    const tier = bgArtTier(name);
    const card = document.createElement("button");
    card.type = "button";
    card.className = "theme-card bg-style-card";
    card.dataset.bgStyle = name;
    const often = kindOf(name) === "quiet" ? "about once a minute" : `about ${BG_ART_COST[name].toFixed(1)}ms a frame`;
    card.title = `${label}: ${note.toLowerCase()}. ${tier}, ${often}.`;
    const preview = document.createElement("canvas");
    preview.className = "theme-preview bg-style-preview";
    preview.width = 160;
    preview.height = 90;
    const title = document.createElement("span");
    title.className = "theme-name";
    title.textContent = label;
    //: The cost is a facts row of its own, so a long name never pushes the
    //: label onto a second line on some cards and not others.
    const facts = document.createElement("span");
    facts.className = "bg-style-facts"; // not a `.row`: a Settings row wraps, and this line never does
    facts.append(chip(tier, `item-label${tier === "Light" ? " is-ok" : tier === "Heavy" ? " is-warn" : ""}`));
    const line = document.createElement("span");
    line.className = "theme-note";
    line.textContent = note;
    card.append(preview, title, facts, line);
    card.addEventListener("click", () => chooseBackground(name));
    return card;
  }
  function buildBgGrid(grid) {
    const order = [...BG_ART_STYLES].sort((a, b) => BG_ART_COST[a] - BG_ART_COST[b]);
    for (const [kind, [name, about]] of Object.entries(BG_KINDS)) {
      const part = Object.assign(document.createElement("div"), { className: "bg-style-kind" });
      part.setAttribute("role", "group");
      part.setAttribute("aria-label", name);
      const says = Object.assign(document.createElement("p"), { className: "muted", textContent: ` ${about}` });
      says.prepend(Object.assign(document.createElement("strong"), { textContent: name }));
      const row = Object.assign(document.createElement("div"), { className: "theme-grid bg-style-grid" });
      for (const style of order.filter((one) => kindOf(one) === kind)) {
        row.append(bgCard(style));
        const tick = document.createElement("label");
        tick.append(Object.assign(document.createElement("input"), { type: "checkbox", value: style }), bgLabel(style)[0]);
        $("bg-mix").append(tick);
      }
      part.append(says, row);
      grid.append(part);
    }
    //: A card that comes into view is drawn then.
    bgSeen = new IntersectionObserver((all) => all.some((one) => one.isIntersecting) && drawBgCards(), { rootMargin: "160px" });
    for (const card of grid.querySelectorAll(".bg-style-card")) bgSeen.observe(card);
  }

  //: Built once, then only marked; a preview is drawn when its card is on
  //: screen and again only when what it shows (mode, accent, intensity, name,
  //: hour) has changed.
  let bgSeen = null;
  let bgDrawing = false;
  function renderBgStyleGrid() {
    const grid = $("bg-art-style");
    if (!grid) return;
    if (typeof BG_ART_COST === "undefined") {
      ensureModule("bgArt").then((ok) => ok && renderBgStyleGrid());
      return;
    }
    if (!grid.childElementCount) buildBgGrid(grid);
    markBgCards(bgArtOn() ? styleNow() : "");
    renderBackground();
    drawBgCards();
  }
  function markBgCards(style) {
    for (const card of $("bg-art-style").querySelectorAll(".bg-style-card")) {
      const on = card.dataset.bgStyle === style;
      card.classList.toggle("active", on);
      card.setAttribute("aria-pressed", String(on));
    }
  }
  //: **The chosen card says it is loading while its scene is on the way** (the owner, 2026-12-24), in the place of its
  //: note; not for one that is there within a quarter of a second.
  document.addEventListener("bg-art-loading", ({ detail: style }) => {
    clearTimeout(markBgCards.wait);
    const say = () => {
      for (const card of $("bg-art-style")?.querySelectorAll(".bg-style-card") || []) {
        const busy = card.dataset.bgStyle === style;
        const line = card.querySelector(".theme-note");
        if (busy === Boolean(line.querySelector(".spinner"))) continue;
        const [name, note] = bgLabel(card.dataset.bgStyle);
        if (busy) setLabel(line, `ph:spin Loading ${name}…`);
        else line.textContent = note;
      }
    };
    if (style) markBgCards.wait = setTimeout(say, 250);
    else say();
  });
  async function drawBgCards() {
    const grid = $("bg-art-style");
    if (bgDrawing || !grid.closest("details")?.open) return;
    bgDrawing = true;
    const near = (card) => { const { top, bottom, width } = card.getBoundingClientRect(); return width > 0 && bottom > -160 && top < window.innerHeight + 160; };
    const looks = () => ({
      dark: document.documentElement.dataset.mode === "dark",
      accent: currentAccentHex(),
      density: Math.max(0.25, (Number(appearancePref("bg-intensity")) || 90) / 90),
      seedText: bgArtSeedText(),
      how: { hour: appearancePref("bg-hour"), face: appearancePref("bg-face"), colours: appearancePref("bg-colours") },
    });
    try {
      for (;;) {
        //: One preview a frame, so opening the section never holds a frame for all of them at once (a place's own picture
        //: is painted over some); after the frame, when where the cards stand is known and asking costs nothing.
        await new Promise((go) => afterFrames(() => setTimeout(go), 1));
        const o = looks();
        const key = JSON.stringify(o);
        const card = [...grid.querySelectorAll(".bg-style-card")].find((one) => one.dataset.drawn !== key && near(one));
        if (!card) return;
        card.dataset.drawn = key;
        try {
          await bgArtPreview(card.dataset.bgStyle, o, card.querySelector("canvas"));
        } catch (err) {
          console.warn("Background preview failed:", err);
        }
      }
    } finally {
      bgDrawing = false;
    }
  }

  // --- the rest of the fold --------------------------------------------------------
  const BG_OWN = { "bg-hour": "hour", "bg-sky": "sky", "bg-year": "year", "bg-face": "face", "bg-colours": "colours", "bg-pace": "moves" };
  const BG_KEYS = ["bg-style", "bg-motion", "bg-lean", "bg-intensity", "bg-turn", "bg-mix", "bg-skip", ...Object.keys(BG_OWN)];
  //: **The press marks the card, and the rest waits for that to be painted** (L-general-5608; the owner's log, 2026-12-23:
  //: 150 to 330 ms a press, nearly all of it the page's layout, settled for the swap inside it). Pressed twice, the last counts.
  let choosing = 0;
  function chooseBackground(style) {
    prefs.set("bg-style", style);
    prefs.remove("bg-turn"); // a style picked by hand stays
    markBgCards(style);
    const mine = (choosing += 1);
    afterFrames(() => setTimeout(() => {
      if (mine !== choosing) return;
      if (!bgArtOn()) toggleBgArt(true);
      else startBgArt();
      renderAppearance();
    }), 1);
  }
  renderBgStyleGrid.choose = chooseBackground;
  function renderBackground() {
    const [on, style] = [bgArtOn(), styleNow()];
    const turns = appearancePref("bg-turn") !== "never";
    const ticked = window.BgArtKit.ticked(BG_ART_STYLES);
    const live = (turns ? ticked : [style]).flatMap((one) => placeOf(one)?.own || []);
    for (const [id, own] of Object.entries(BG_OWN)) {
      $(id).value = appearancePref(id);
      $(id).closest(".setting-row").classList.toggle("hidden", !on || !live.includes(own));
    }
    $("bg-turn").value = appearancePref("bg-turn");
    $("bg-mix").classList.toggle("hidden", !on || !turns);
    for (const tick of $("bg-mix").querySelectorAll("input")) tick.checked = ticked.includes(tick.value);
    //: The two grown from the display name are the same each time, by design.
    $("bg-another").textContent = turns ? "Next background" : "Draw another";
    $("bg-another").classList.toggle("hidden", !on || (!turns && ["microbes", "mycelium"].includes(style)));
    $("bg-as-screensaver").classList.toggle("hidden", !on || !placeOf(style));
    $("bg-reset").disabled = !BG_KEYS.some((key) => prefs.has(key));
  }
  const restartBackground = () => { if (bgArtOn()) startBgArt(); renderAppearance(); };
  onSurface("settings-appearance", () => {
    //: As with a style: choosing how often turns the background on.
    $("bg-turn").addEventListener("change", (e) => {
      prefs.set("bg-turn", e.target.value);
      if (e.target.value !== "never" && !bgArtOn()) toggleBgArt(true);
      restartBackground();
    });
    for (const id of Object.keys(BG_OWN)) $(id).addEventListener("change", (e) => { prefs.set(id, e.target.value); restartBackground(); });
    //: At least one stays ticked: none would be a change to nothing.
    $("bg-mix").addEventListener("change", (e) => {
      const on = [...$("bg-mix").querySelectorAll("input:checked")].map((one) => one.value);
      if (!on.length) { e.target.checked = true; return void toast("It needs at least one background."); }
      if (on.length === BG_ART_STYLES.length) prefs.remove("bg-mix");
      else prefs.set("bg-mix", on.join(" "));
      restartBackground();
    });
    $("bg-view").addEventListener("click", () => screensaverDo("view"));
    $("bg-another").addEventListener("click", () => {
      if (appearancePref("bg-turn") !== "never") return void shuffleBackground();
      window.BgArtKit.another();
      startBgArt.drawn = null;
      startBgArt();
    });
    $("bg-as-screensaver").addEventListener("click", async () => {
      const scene = placeOf(styleNow());
      const { was } = await screensaverDo("set", { scene: scene.id });
      toast(`The screensaver shows ${scene.name} now.`, false, { action: ["Undo", () => screensaverDo("set", { scene: was.scene })] });
    });
    $("bg-reset").addEventListener("click", async () => {
      if (!(await resetAsk.one($("bg-reset"), BG_KEYS.filter((key) => prefs.has(key)).length))) return;
      const was = BG_KEYS.filter((key) => prefs.has(key)).map((key) => [key, prefs.get(key, "")]);
      //: One notice with one Undo: the settings' own ("Background style: wander to moon") would stack a second.
      Object.assign(settingsLook, { quiet: Date.now() + 5000, quietWords: "Background" });
      for (const key of BG_KEYS) prefs.remove(key);
      restartBackground();
      toast("The background is back to its defaults.", false, { action: ["Undo", () => { for (const [key, value] of was) prefs.set(key, value); restartBackground(); }] });
    });
  });

  function toggleBgArt(on) {
    prefs.set("bgArt", on ? "on" : "off");
    //: Updates data-bg-art so the cards adjust with it, and, with the art on,
    //: restarts it: `applyPalette` rebuilds the art from the accent (audit 1029
    //: X15). A second `startBgArt` here mounted it twice per switch.
    applyAppearance();
    if (!on) stopBgArt();
  }


  //: the dots through a colour there, so the indicator is never dead.
  function renderProgressMotionHint() {
    const hint = $("progress-motion-hint");
    if (!hint) return;
    const choice = appearancePref("progress-motion");
    let text = "";
    if (choice === "always" && reducedMotionWanted()) {
      text = "Moving anyway: Motion asks for less movement, and this setting overrides it. Choose Auto to follow Motion instead.";
    } else if (choice === "still") {
      text = "Held still. The dots step through a colour once a second so you can still tell work is happening.";
    }
    hint.textContent = text;
    hint.classList.toggle("hidden", !text);
  }

  function renderBgMotionHint() {
    const hint = $("bg-motion-hint");
    if (!hint) return;
    const choice = appearancePref("bg-motion");
    let text = "";
    if (choice === "auto" && reducedMotionWanted()) {
      text = MOTION.cause === "os"
        ? "Held still because your system asks for reduced motion. Choose Moving here, or set Motion to Always on."
        : "Held still because Motion is off above. Choose Moving to override it just for the background.";
    } else if (choice === "auto" && document.querySelector('.bg-art-layer[data-drawn="software"]')) {
      text = "Held still because this device draws without a graphics card. Choose Moving to have the scene move slowly anyway.";
    }
    hint.textContent = text;
    hint.classList.toggle("hidden", !text);
  }

  const resetAsk = { ask: askResetSections, changes: appearanceChanges, one: confirmResetOne, drop: dropLook, section: settingSectionName, title: resetTitle };
  Object.assign(window, { manualOverrides, renderAppearance, renderBgMotionHint, renderBgStyleGrid, renderGlassRows, renderProgressMotionHint });
  Object.assign(window, { renderThemePresets, resetAppearance, resetAsk, toggleBgArt });
})();
