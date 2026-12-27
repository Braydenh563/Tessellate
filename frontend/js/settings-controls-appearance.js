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
  wire("technical-names-toggle").addEventListener("change", (e) => {
    prefs.set(appName.KEY, e.target.checked ? "on" : "off");
    appName.refresh();
  });

  //: After the frame: a pane's Reset sets several rows in one go, and they are all kept before the page goes.
  wire("design-toggle").addEventListener("change", (e) => {
    prefs.set("design", e.target.checked ? "blend" : "now");
    afterFrames(() => prefs.design(e.target.checked ? "blend" : "now"), 1);
  });

  //: **The press is answered, then the page is restyled** (L-general-8555): every size is in rem, so these
  //: restyle all of it (about a second at 4x CPU, 2,000 notes), and the choice just made waited behind that.
  //: A task after the frame, not the next frame's callback: a restyle forced inside one cost 1.7 times as much.
  function applyAfterPress() {
    afterFrames(() => setTimeout(() => {
      applyAppearance();
      renderAppearance();
    }), 1);
  }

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
        for (const other of b.parentElement.querySelectorAll("button")) setActiveChoice(other, other === b);
        applyAfterPress();
      });
    }
  });
  wire("font-seg").addEventListener("change", (e) => {
    prefs.set("font", e.target.value);
    applyAfterPress();
  });
  wire("density-seg").addEventListener("change", (e) => {
    //: Auto is no choice at all: the window's height decides.
    if (e.target.value === "auto") prefs.remove("density");
    else prefs.set("density", e.target.value);
    applyAfterPress();
  });
  for (const key of ["read-leading", "read-measure", "note-font", "code-font"]) {
    wire(key).addEventListener("change", (e) => {
      prefs.set(key, e.target.value);
      applyAfterPress();
    });
  }
  wire("perf-mode").addEventListener("change", (e) => {
    prefs.set("perf", e.target.value);
    applyAppearance();
    renderAppearance();
  });

  //: **A look slider keeps the thumb's sixty frames, and stores its number once, on release.** A step on the page's own root
  //: restyles all that is on screen, 20 to 45 ms at best and 750 ms on the owner's (the log of 2026-12-23). So a step is
  //: drawn at once where it costs nothing: its number, the Glass sample and the background's opacity (`look.live`). The rest
  //: of the page follows in the same frame while that is cheap, and once the thumb rests while it is not.
  const CHEAP_FRAME_MS = 6, THUMB_REST_MS = 70;
  function paced(apply) {
    let asked = false, timer = 0, cost = 0, last = 0;
    const run = () => {
      clearTimeout(timer);
      asked = false;
      timer = 0;
      const start = performance.now();
      apply();
      setTimeout(() => (cost = performance.now() - start)); // the task after this frame: its style, layout and paint are in
    };
    const step = () => {
      const gap = Math.min(performance.now() - last, 400); // a slow screen's steps come slowly too: rest is two of them missed
      last = performance.now();
      if (cost < CHEAP_FRAME_MS) {
        if (!asked) afterFrames(() => asked && run(), 1);
        asked = true;
      } else {
        clearTimeout(timer);
        timer = setTimeout(run, gap < 400 ? Math.max(THUMB_REST_MS, gap * 2) : THUMB_REST_MS);
      }
    };
    return Object.assign(step, { now: run });
  }
  const paintLook = paced(() => applyAppearance());
  //: `appearancePref` reads what is held first, so everything drawn meanwhile is the value under the thumb.
  const { held } = settingsLook;
  //: What the sample draws from a root number: the tokens resolve on the root, so the sample gets their text with the number changed.
  const DRAWN_FROM = {
    "glass-blur": ["--glass-blur", ["--glass-filter", "--glass-filter-float"], (v) => `${v}px`, (v) => `blur(${v})`],
    "glass-opacity": ["--glass-opacity", ["--card"], (v) => String(v / 100), (v) => `calc(${v} * 100%)`],
    "glass-sheen-strength": ["--glass-sheen-strength", ["--glass-catch"], (v) => String(v / 100), (v) => `calc(${v} * 100%)`],
  };
  const look = {
    root: null,
    live(id, value) {
      const sample = $("glass-sample");
      if (id === "bg-intensity") {
        for (const drawn of [sample, ...document.querySelectorAll(".bg-art-canvas")]) drawn.style.setProperty("--bg-art-opacity", value / 100);
      }
      const [name, tokens, text, used] = DRAWN_FROM[id] || [];
      if (!name) return;
      //: Read once a drag, before anything is written: a later read would settle the page's style again.
      if (!look.root) {
        const now = getComputedStyle(document.documentElement);
        look.root = Object.fromEntries([name, ...tokens].map((token) => [token, now.getPropertyValue(token).trim()]));
      }
      for (const token of tokens) sample.style.setProperty(token, look.root[token].replaceAll(used(look.root[name]), used(text(value))));
    },
    done() {
      look.root = null;
      $("glass-sample").removeAttribute("style");
      for (const canvas of document.querySelectorAll(".bg-art-canvas")) canvas.style.removeProperty("--bg-art-opacity");
    },
  };
  function lookSlider(id, step) {
    wire(id).addEventListener("input", (e) => {
      step(e.target.value);
      look.live(id, Number(e.target.value));
      paintLook();
    });
    wire(id).addEventListener("change", () => {
      for (const [key, value] of Object.entries(held)) {
        delete held[key];
        if (value === null) prefs.remove(key);
        else prefs.set(key, value);
      }
      look.done();
      paintLook.now();
    });
  }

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
  wire("page-material").addEventListener("change", (e) => {
    prefs.set("page-material", e.target.value);
    applyAppearance();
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
  lookSlider("glass-sheen-strength", (value) => {
    const none = Number(value) === 0;
    //: 0 is the shine off, which is where it starts, so the strength behind it goes back to its own default too.
    held["glass-sheen-strength"] = none ? null : value;
    held["glass-sheen"] = none ? "off" : "on";
    if (!none) glassWake();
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
    const el = event.target.closest?.(":is(.setting-row, .setting-check, .theme-grid)");
    if (!el) return;
    //: What the page under the window holds off screen is not styled again for it (`windowRows.lead`).
    windowRows.lead?.rest();
    if (!event.isTrusted) return; // a control moved by another: the press itself is already held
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
  //: A look no `/preferences` answer reports (this device's own, or one that is not a theme's): compared around each
  //: press on a row, for the same toast and Undo every other look has.
  function noteOwnLooks(event) {
    if (!event.target.closest?.(":is(.setting-row, .setting-check)")) return;
    //: The rows' file is fetched after the window shows: a press before it is in is compared on the names below alone.
    const rows = (globalThis.paintSettingRow?.looks || []).map((row) => row.key).filter((key) => !LOOK_KEYS.includes(key));
    const keys = [...new Set([...rows, "zoom", "avatar-buddy-size", "avatar-buddy-motion", "avatar-buddy-rest", "avatar-buddy-actions"])];
    const before = keys.map((key) => prefs.get(key, null));
    const look = Object.fromEntries(LOOK_KEYS.map((key) => [key, prefs.get(key, null)]));
    setTimeout(() => {
      const changes = keys.map((key, at) => ({ key, old: before[at], new: prefs.get(key, null) })).filter((c) => c.old !== c.new);
      //: What the same press moved in a theme's look too (Motion off stills the background) goes in the one Undo.
      if (changes.length) LOOK_KEYS.forEach((key) => prefs.get(key, null) !== look[key] && changes.push({ key, old: look[key], new: prefs.get(key, null) }));
      if (changes.length) ensureModule("settingsData").then(() => settingsPrefsSeen.onDevice(changes));
    });
  }
  //: On the page, not on a pane: the Appearance panel takes the same rows out of the Settings window.
  for (const type of ["click", "input", "change"]) {
    document.addEventListener(type, holdPlace, true);
    document.addEventListener(type, noteOwnLooks, true);
  }
  onSurface("settings-appearance", () => {
    $("glass-looks").addEventListener("click", (event) => {
      const name = event.target.closest("button")?.dataset.glassLook;
      if (name) glassLookSet(name);
    });
    //: The sample's two tabs only shows how a chosen one looks.
    $("glass-sample-tabs").addEventListener("click", (event) => {
      const pressed = event.target.closest("button");
      if (!pressed) return;
      for (const button of event.currentTarget.children) button.classList.toggle("active", button === pressed);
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
  lookSlider("bg-intensity", (value) => { // the picture's opacity follows the thumb; its density waits for the release
    held["bg-intensity"] = value;
    // Using it while the art is off turns the art on (`.dependent-off`, settings.js).
    if (!bgArtOn()) {
      toggleBgArt(true);
      renderAppearance();
    }
    renderGlassRows(); // its number here and beside the glass
  });
  //: Density is how many things are drawn, which only a rebuild changes: once, on release, not on every step of a drag.
  wire("bg-intensity").addEventListener("change", () => {
    startBgArt.drawn = null;
    startBgArt();
  });
  // Corner rounding + glass blur: live sliders over CSS custom properties.
  lookSlider("radius-slider", (value) => {
    held.radius = value;
    $("radius-value").textContent = `${value}px`;
  });
  for (const key of ["glass-blur", "glass-opacity"]) {
    lookSlider(key, (value) => {
      held[key] = value;
      glassWake();
      renderGlassRows();
    });
  }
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
  lookSlider("shadow-intensity", (value) => {
    held["shadow-intensity"] = value;
    $("shadow-intensity-value").textContent = `${value}%`;
  });
  // Custom accent + page background.
  // A pick whose button words would read under 4.5:1 is shown toned (`accentTone`), and the colour popover says the
  // ratio and offers the nearest shade that reads (`colourJudge`, Brief 95).
  function setCustomAccent(hex) {
    if (hex) prefs.set("accent-custom", hex);
    else prefs.remove("accent-custom");
    applyEffectiveAccent();
    renderAppearance();
    if (bgArtOn()) startBgArt();
    renderBrandLogo();
  }
  //: What Escape in the popover puts back: the stored choice, none included.
  const storedColour = (key, show) => () => {
    const before = prefs.get(key, null);
    return () => {
      if (before === null) prefs.remove(key);
      else prefs.set(key, before);
      show(before);
    };
  };
  //: Words sit on the accent: the ink of the mode showing (it is toned for each mode on its own).
  const accentJudge = { kind: "words", on: { light: accentInk(false), dark: accentInk(true) } };
  //: The value, snapshot and judge are the element's own: `wire` is a listener stub, so these wait for the pane.
  onSurface("settings-appearance", () => {
    const accent = $("accent-custom");
    accent.addEventListener("input", () => applyCustomAccent(accent.value));
    accent.addEventListener("change", () => setCustomAccent(accent.value));
    accent.colourSnapshot = storedColour("accent-custom", setCustomAccent);
    accent.colourJudge = accentJudge;
  });
  wire("accent-custom-clear").addEventListener("click", () => setCustomAccent(null));
  //: **Accent per tab** (L-ui-modernisation-508): one colour input and a Clear for each tab, stored as `accent-tabs`.
  function renderAccentTabs() {
    const holder = $("accent-tabs");
    if (!holder) return;
    const chosen = prefs.json("accent-tabs", {});
    //: Built again only when a tab, a pick or the accent beneath them has changed, not on every press in the page.
    const names = tabBarOrder.names();
    const key = JSON.stringify([names, chosen, currentAccentHex()]);
    if (renderAccentTabs.drawn === key && holder.childElementCount) return;
    renderAccentTabs.drawn = key;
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
    holder.replaceChildren(...names.map((tab) => {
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
      //: Previewed while the popover is dragged, written when it settles.
      input.addEventListener("input", () => { if (prefs.get("activeTab", null) === tab) applyCustomAccent(input.value); });
      input.addEventListener("change", () => { clear.hidden = false; save(tab, input.value); });
      input.colourJudge = accentJudge;
      input.colourSnapshot = () => {
        const before = prefs.json("accent-tabs", {})[tab];
        return () => {
          clear.hidden = !before;
          save(tab, before);
        };
      };
      clear.addEventListener("click", () => { clear.hidden = true; save(tab, null); input.value = own(); });
      row.append(input, name, clear);
      return row;
    }));
  }
  document.addEventListener("appearance-rendered", renderAccentTabs);
  renderAccentTabs();
  onSurface("settings-appearance", () => {
    const pageBg = $("page-bg-custom");
    pageBg.addEventListener("input", () => applyPageBackground(pageBg.value));
    pageBg.addEventListener("change", () => {
      prefs.set("page-bg", pageBg.value);
      applyPageBackground(pageBg.value);
    });
    pageBg.colourSnapshot = storedColour("page-bg", applyPageBackground);
    //: One colour for both themes, with the words of each written on it.
    pageBg.colourJudge = { kind: "page", mode: "both" };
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
  //: A random name for the field beside each (name-maker.js); a companion's suits its kind and is none of the saved ones'.
  for (const id of ["pref-display-name-random", "avatar-buddy-name-random", "avatar-buddy-preset-random", "persona-name-random"]) {
    wire(id).addEventListener("click", async (e) => {
      const button = e.currentTarget;
      await ensureModule("nameMaker");
      const own = button.dataset.nameKind === "companion";
      if (own) await ensureModule("characters");
      SURFACES.nameMaker.fill(button, own ? { about: nameMarkBuddyCustom().style.kind, avoid: prefs.json("avatar-buddy-presets", []).map((p) => p.name) } : { saves: button.dataset.nameKind === "person" });
    });
  }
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
  //: Nothing is drawn anew: the picture comes level, or leans at the next move.
  wire("bg-lean").addEventListener("change", (e) => {
    prefs.set("bg-lean", e.target.checked ? "on" : "off");
    window.BgArtKit?.parallax?.level();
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

  //: Your own palette's row: its maker is lazy, and only Settings or wearing it fetches it.
  ensureModule("ownPalette").then((ok) => ok && LOOK.own.wire());
  //: Its file did not come: the first press on a button of the row tries again, then does what was pressed.
  wire("own-row").addEventListener("click", async (e) => {
    const button = e.target.closest("#harmony-apply, #own-picture");
    if (!button || $("own-row").dataset.wired) return;
    if (!(await ensureModule("ownPalette"))) return toast("Your own palette could not load.", true, { action: ["Try again", () => button.click()] });
    LOOK.own.wire();
    button.click();
  });
  wire("custom-theme-save").addEventListener("click", () => {
    saveCurrentLook().catch((error) => toast(error.message, true));
  });
  wire("custom-theme-name").addEventListener("keydown", (e) => {
    if (e.key === "Enter") $("custom-theme-save").click();
  });
  wire("look-surprise").addEventListener("click", () => settingsLook.lookFile.surpriseNow());
  wire("look-export").addEventListener("click", () => settingsLook.lookFile.exportNow());
  const lookPicture = async () => (await lazyScript("/js/look-picture.js")) && settingsLook.picture;
  wire("look-picture").addEventListener("click", async () => (await lookPicture())?.save());
  //: One press takes either: a look file, or a picture of one. The input is opened inside the press.
  wire("look-import").addEventListener("click", () => {
    const input = $("look-import-file");
    input.onchange = async () => {
      const file = input.files[0];
      input.value = "";
      if (!file) return;
      if (file.type.startsWith("image/")) return (await lookPicture())?.importPicture(file);
      try {
        settingsLook.lookFile.importNow(JSON.parse(await file.text()));
      } catch {
        toast("That file isn't a Tessellate look.", "info");
      }
    };
    input.click();
  });
  wire("look-copy").addEventListener("click", () => settingsLook.lookText.copy());
  wire("look-paste").addEventListener("click", () => settingsLook.lookText.paste());
  wire("look-text").addEventListener("input", () => settingsLook.lookText.preview());
  wire("look-text").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !$("look-text-apply").disabled) settingsLook.lookText.apply();
  });
  wire("look-text-apply").addEventListener("click", () => settingsLook.lookText.apply());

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

  async function resetSampling() {
    const was = { ...samplingState?.overrides };
    const items = (samplingState?.knobs || [])
      .filter((knob) => knob.name in was)
      .map((knob) => ({ key: knob.name, label: knob.label, detail: `You set ${was[knob.name]}` }));
    const picked = await askReset("Reset the sampling settings", items, { same: "These are already what each model recommends." });
    if (!picked) return;
    const next = Object.fromEntries(Object.entries(was).filter(([name]) => !picked.includes(name)));
    try {
      await apiJson("/models/sampling", { method: "PUT", body: JSON.stringify({ overrides: next }) });
      offerUndo(
        "Reset the sampling settings",
        "Back to what each model recommends.",
        async () => {
          await apiJson("/models/sampling", { method: "PUT", body: JSON.stringify({ overrides: was }) });
          await loadSamplingSettings();
        },
        async () => {
          await apiJson("/models/sampling", { method: "PUT", body: JSON.stringify({ overrides: next }) });
          await loadSamplingSettings();
        },
      );
    } catch {
      toast(voiceLine("failed", "reset those settings"), true, { action: ["Reload them", loadSamplingSettings] });
    }
    await loadSamplingSettings();
  }
  wire("sampling-reset").addEventListener("click", resetSampling);

  //: The persona hint's "(Atlas)" follows the name too.
  onSurface("settings-personas", () => {
    $("persona-placeholder-hint").textContent = `Write {ai_name} where the name should go and it is replaced with ${AI_NAME}. Optional.`;
  });

  wire("atlas-open").addEventListener("click", () => openHelpChat());

  //: Moved here from the boot files (W27): only this file calls them.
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
  //: By section, as Reset appearance asks: only the changes of the reader's that sit on top of the theme.
  async function clearManualOverrides() {
    const mine = manualOverrides();
    const own = (section) => resetAppearance.keys(section).filter((key) => mine.includes(key));
    const sections = await askReset("Clear my changes", resetAppearance.items((section) => own(section).length), {
      go: "Clear",
      same: "There are no changes of yours on top of the theme.",
    });
    if (!sections) return;
    const was = sections.flatMap(own).map((key) => [key, prefs.get(key, "")]);
    const repaint = () => {
      applyCustomAccent(prefs.get("accent-custom", null));
      applyPageBackground(prefs.get("page-bg", null));
      applyThemePreset(activeThemePreset());
      renderAppearance();
    };
    const quiet = () => Object.assign(settingsLook, { quiet: Date.now() + 5000, quietWords: "Clear my changes" });
    quiet();
    for (const [key] of was) prefs.remove(key);
    repaint();
    const undo = () => {
      quiet();
      for (const [key, value] of was) prefs.set(key, value);
      repaint();
    };
    toast("Cleared. The theme shows through there now.", false, { action: ["Undo", undo] });
  }

  function applyContrast(on) {
    //: In one step, as light and dark change: every colour fading by itself redrew the whole window ten times over.
    repaintThemeAtOnce(() => {
      if (on) document.documentElement.dataset.contrast = "on";
      else delete document.documentElement.dataset.contrast;
    });
    prefs.set("contrast", on ? "on" : "off");
  }

  // Drop the theme, keeping every manual change, so "reset the theme to
  // default because I want my own colours instead" does exactly that, rather
  // than wiping the colours too (user request).
  function resetThemeOnly() {
    const was = activeThemePreset();
    const put = (name) => {
      applyThemePreset(name);
      renderAppearance();
    };
    put("");
    toast("Theme reset to the app default. Your own changes are still applied.", false, { action: ["Undo", () => put(was)] });
  }

  function nearLogBottom() {
    const list = activeLogContainer();
    // 40px of slack: "close enough to the bottom that you meant to be there".
    return list.scrollHeight - list.scrollTop - list.clientHeight < 40;
  }
})();
