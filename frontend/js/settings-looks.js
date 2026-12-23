// settings-looks.js: saved looks: the harmony scheme, look files (export, import, surprise) and your own saved themes.
// Split out of settings.js (L-world-class-914): wrapped, loaded in the `settingsControls` bundle (lazy-entries.js) before settings-controls-appearance.js, so it is here before the Settings window can be drawn.
// Shared `let`s stay in settings.js; this file reads and writes them as globals.

(() => {
  // How far to rotate the background's hue away from the accent's. The names are
  // the standard colour-wheel relationships; the numbers are what those names
  // mean in degrees.
  const HARMONY_ROTATIONS = {
    monochromatic: 0,
    analogous: -30,
    complementary: 180,
    triadic: 120,
  };

  function harmonyScheme(baseHex, kind, dark) {
    const hsl = hexToHsl(baseHex);
    if (!hsl) return null;
    const [h, s] = hsl;
    const rotation = HARMONY_ROTATIONS[kind] ?? 0;
    // A page background carrying the accent's full saturation is exhausting to
    // read against, so it keeps only a trace of it, enough to feel related, far
    // too little to compete with the text.
    const bgSaturation = Math.max(3, s * 0.14);
    const bgLightness = dark ? 12 : 96;
    return {
      accent: baseHex,
      page: hslToHex(h + rotation, bgSaturation, bgLightness),
    };
  }

  // `resolvedTheme` rather than the raw preference: under "System" there is no
  // stored light/dark to read, and generating a light background for someone
  // looking at a dark page is the one way this feature can be obviously wrong.

  // --- your own saved themes ---------------------------------------------------
  //
  // A saved theme is a snapshot of the same localStorage keys every appearance
  // control already writes, so it is not a second system that could drift from
  // them: the same idea as the built-in presets, which are also just bundles of
  // those values.
  //
  // Stored server-side with the rest of the preferences rather than in the
  // browser. The look itself lives in localStorage because it has to be applied
  // before first paint, but a *saved* look is something you would be upset to
  // lose to a cleared cache, and in preferences it also rides along in the
  // daily backup and is there in the desktop window as well as the browser tab.

  const MAX_CUSTOM_THEMES = 20;

  //: Everything a saved look captures: every manual override, plus the
  //: background-art switch. `bgArt` is deliberately NOT in OVERRIDABLE_KEYS, 
  //: that list also drives "clear my manual changes", and turning someone's
  //: background off is not what clearing a colour override should do. But a
  //: look that remembers *which* art and how intense, and not whether it is on,
  //: can never turn it on when applied. Which is exactly what was reported
  //: (§35J): the generative background had to be switched on by hand, separately
  //: from the saved theme it belongs to.
  //
  // LOOK_KEYS itself lives in app.js, not here, see the comment there. It is
  // read across the file boundary below, which is safe: currentLookValues()
  // only ever runs from saveCurrentLook(), itself only ever run from a click,
  // long after every script (app.js included) has loaded.

  function currentLookValues() {
    const values = {};
    for (const key of LOOK_KEYS) {
      const value = prefs.get(key, null);
      if (value !== null) values[key] = value;
    }
    // The chosen preset is part of the look: without it, saving while "Manuscript"
    // is active and then applying the save would drop back to whatever preset
    // happened to be selected at the time.
    const preset = prefs.get("themePreset", null);
    return { values, preset: preset || "" };
  }

  // LOOK FILE BEGIN
  //: One property of `settingsLook`, not a dozen globals: the shared scope is
  //: counted and capped (tests/test_global_scope_ratchet.py).
  settingsLook.lookFile = (() => {
    //: **A look as a file** (BACKLOG, Colours). The export is what a saved look
    //: holds (`currentLookValues`); the import takes only what it can prove, key
    //: by key, because a file is typed by hand or by someone else and a value
    //: invalid where it is used, not where it is set, breaks the page far away
    //: (a "NaN" in a custom property takes every shadow with it).
    const LOOK_FILE_KIND = "tessellate-look";
    const LOOK_HEX = /^#[0-9a-f]{6}$/i;
    //: A background is a colour or a gradient; nothing that can fetch (`url(`) or
    //: reach into the page (`var(`, `attr(`, `env(`).
    const LOOK_GRADIENT = /^linear-gradient\([#0-9a-zA-Z.,()%\s-]{1,180}\)$/;

    function lookRules() {
      const oneOf = (list) => (v) => (typeof v === "string" && list.includes(v) ? v : null);
      const whole = (lo, hi) => (v) => {
        if (typeof v !== "string" && typeof v !== "number") return null;
        const text = String(v);
        return /^\d{1,3}$/.test(text) && Number(text) >= lo && Number(text) <= hi ? String(Number(text)) : null;
      };
      const onOff = oneOf(["on", "off"]);
      return {
        theme: oneOf(["light", "dark", "system"]),
        palette: oneOf(PALETTES.map((p) => p.id)),
        accent: oneOf(ACCENTS.map((a) => a.name)),
        "accent-custom": (v) => (typeof v === "string" && LOOK_HEX.test(v) ? v.toLowerCase() : null),
        "page-bg": (v) => {
          if (typeof v !== "string") return null;
          if (LOOK_HEX.test(v)) return v.toLowerCase();
          return LOOK_GRADIENT.test(v) && !/\b(url|var|attr|env|image)\s*\(/i.test(v) ? v : null;
        },
        font: oneOf(["system", "serif", "literata", "mono", "arial", "readable", "lexend", "opendyslexic"]),
        glass: onOff,
        "glass-blur": whole(0, 30),
        "glass-opacity": whole(0, 100),
        "glass-sheen": onOff,
        "glass-controls": onOff,
        "page-wash": onOff,
        "glass-sheen-strength": whole(0, 100),
        "bg-style": oneOf(BG_ART_STYLES),
        "bg-motion": oneOf(["auto", "moving", "still"]),
        "bg-intensity": whole(20, 100), "bg-hour": oneOf(["look", "now", "passing", "dawn", "day", "dusk", "night"]), "bg-pace": oneOf(["calm", "usual", "lively"]), "bg-colours": oneOf(["look", "theme"]), "bg-sky": oneOf(["any", "clear", "grey", "wet", "mist", "windy"]), "bg-year": oneOf(["now", "spring", "summer", "autumn", "winter"]), "bg-face": oneOf(["any", "hands", "dots", "words", "leaves", "day"]),
        radius: whole(0, 22),
        bgArt: onOff,
        "read-leading": oneOf(["tight", "normal", "roomy"]), "read-measure": oneOf(["narrow", "standard", "wide"]),
        "note-font": oneOf(["app", "serif", "literata", "readable", "lexend", "opendyslexic", "mono"]), "code-font": oneOf(["mono", "courier"]),
      };
    }

    function lookFilePayload(values, preset) {
      const out = {};
      for (const key of LOOK_KEYS) if (Object.hasOwn(values, key)) out[key] = values[key];
      return { kind: LOOK_FILE_KIND, version: 1, values: out, preset: preset || "" };
    }

    //: Up to four names, then a count: a toast is a line, not a list.
    function skippedLine(names) {
      const shown = names.slice(0, 4).join(", ");
      return names.length > 4 ? `${shown} and ${names.length - 4} more` : shown;
    }

    function checkLookFile(data) {
      const out = { values: {}, preset: "", skipped: [] };
      const plain = (x) => x && typeof x === "object" && !Array.isArray(x);
      if (!plain(data) || data.kind !== LOOK_FILE_KIND || data.version !== 1 || !plain(data.values)) {
        out.error = "That file isn't a Tessellate look.";
        return out;
      }
      const rules = lookRules();
      for (const [key, value] of Object.entries(data.values)) {
        const name = String(key).slice(0, 30);
        if (!LOOK_KEYS.includes(key)) {
          out.skipped.push(`${name} (not part of a look)`);
          continue;
        }
        const clean = rules[key](value);
        if (clean === null) out.skipped.push(`${name} (value out of range)`);
        else out.values[key] = clean;
      }
      if (data.preset) {
        if (typeof data.preset === "string" && Object.hasOwn(THEME_PRESETS, data.preset)) out.preset = data.preset;
        else out.skipped.push("preset (unknown theme)");
      }
      if (!Object.keys(out.values).length && !out.preset) {
        out.error = `Nothing in that file could be applied. Skipped: ${skippedLine(out.skipped)}.`;
      }
      return out;
    }

    //: **Surprise mix**: a palette, an accent and a density from the sets the
    //: pickers already offer, each different from what is showing. Seeded
    //: (mulberry32), so the same number is the same mix and a test can hold it.
    function surprisePick(seed, current) {
      let state = seed >>> 0;
      const next = () => {
        state = (state + 0x6d2b79f5) >>> 0;
        let t = state;
        t = Math.imul(t ^ (t >>> 15), t | 1);
        t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
        return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
      };
      const choose = (list, now) => {
        const rest = list.filter((x) => x !== now);
        return rest[Math.floor(next() * rest.length)];
      };
      return {
        palette: choose(PALETTES.map((p) => p.id), current.palette),
        accent: choose(ACCENTS.map((a) => a.name), current.accent),
        density: choose(["comfortable", "compact", "spacious"], current.density),
      };
    }

    //: Everything a look can change, read before and put back after, so Undo is
    //: exact: a key the person had not set is removed, not set to a default.
    function lookSnapshot() {
      const snap = {};
      for (const key of [...LOOK_KEYS, "density", "themePreset", "page-bg-dark"]) snap[key] = prefs.get(key, null);
      return snap;
    }

    function restoreLook(snap) {
      settingsLook.quiet = Date.now() + 5000;
      for (const [key, value] of Object.entries(snap)) {
        if (value === null) prefs.remove(key);
        else prefs.set(key, value);
      }
      repaintLook();
    }

    //: The tail every way of applying a look shares (saved, imported, restored).
    function repaintLook() {
      applyThemeChoice(effectiveTheme(), false);
      applyAppearance();
      // The art is a running p5 sketch, not a CSS variable, so applyAppearance
      // marking the root "on" is not enough to start or stop one.
      if (bgArtOn()) startBgArt();
      else stopBgArt();
      renderAppearance();
    }

    //: Runs `change`, then offers Undo (the toast's button and Ctrl+Z).
    function changeLookWithUndo(label, message, change) {
      //: The look reaches the notebook a moment later as a preference change, whose own
      //: generic toast ("Palette: default to default and 1 more") would stack on this one.
      settingsLook.quiet = Date.now() + 5000;
      settingsLook.quietWords = label;
      const before = lookSnapshot();
      change();
      const after = lookSnapshot();
      const action = pushUndo(label, () => restoreLook(before), () => restoreLook(after));
      toastAction(message, "Undo", () => {
        settleUndoFromToast(action);
        restoreLook(before);
        toast(voiceLine("done", "Put your look back"));
      });
    }

    function surpriseNow() {
      const seed = Date.now() % 100000;
      const pick = surprisePick(seed, { palette: activePalette(), accent: appearancePref("accent"), density: effectiveDensity() });
      const names = `${PALETTES.find((p) => p.id === pick.palette).name} palette, ${ACCENTS.find((a) => a.name === pick.accent).label.toLowerCase()} accent, ${pick.density} density`;
      changeLookWithUndo("Mixed a look", `Mixed a look: ${names}.`, () => {
        // As choosing a palette does (`applyThemePreset`): its colours must not sit under a custom accent or page.
        for (const key of ["accent-custom", "page-bg", "page-bg-dark"]) prefs.remove(key);
        prefs.set("density", pick.density);
        applySavedTheme({ values: { palette: pick.palette, accent: pick.accent }, preset: prefs.get("themePreset", null) || "" }, false);
      });
    }

    function exportLook() {
      const { values, preset } = currentLookValues();
      downloadJson("tessellate-look.json", lookFilePayload(values, preset));
    }

    function importLook(data) {
      const check = checkLookFile(data);
      if (check.error) return toast(check.error, "info");
      const theme = { name: "imported look", values: check.values, preset: check.preset };
      changeLookWithUndo("Imported a look", "Applied the look from that file.", () => {
        // A custom accent outranks a named one: a file naming an accent alone means that accent.
        if (check.values.accent && !check.values["accent-custom"]) prefs.remove("accent-custom");
        // "System" is the absence of a choice (`applyThemeChoice`), never a stored one.
        if (check.values.theme === "system") {
          delete check.values.theme;
          prefs.remove("theme");
        }
        applySavedTheme(theme, false);
      });
      if (check.skipped.length) toast(`Skipped ${skippedLine(check.skipped)}.`, "info");
    }

      return {
        check: checkLookFile, payload: lookFilePayload, skippedLine,
        snapshot: lookSnapshot, restore: restoreLook, repaint: repaintLook,
        changeWithUndo: changeLookWithUndo, exportNow: exportLook, importNow: importLook,
        pick: surprisePick, surpriseNow,
      };
  })();
  // LOOK FILE END

  function savedThemes() {
    const saved = prefsCache && prefsCache.custom_themes;
    return Array.isArray(saved) ? saved : [];
  }

  async function saveCurrentLook() {
    const input = $("custom-theme-name");
    const name = input.value.trim().slice(0, 30);
    if (!name) {
      toast("Give the look a name first.", "info");
      input.focus();
      return;
    }
    const existing = savedThemes();
    if (existing.length >= MAX_CUSTOM_THEMES && !existing.some((t) => t.name === name)) {
      toast(`You can keep ${MAX_CUSTOM_THEMES} saved looks: delete one first.`, "info");
      return;
    }
    const snapshot = { name, ...currentLookValues() };
    // Saving under an existing name replaces it, which is what "save" means when
    // you have just tweaked a look you already saved.
    const next = [...existing.filter((t) => t.name !== name), snapshot];
    await apiJson("/preferences", {
      method: "PUT",
      body: JSON.stringify({ custom_themes: next }),
    });
    if (prefsCache) prefsCache.custom_themes = next;
    input.value = "";
    renderCustomThemes();
    toast(voiceLine("done", `Saved “${name}”`));
  }

  function applySavedTheme(theme, announce = true) {
    // Everything the snapshot named is restored; everything it didn't is left
    // alone rather than reset, so applying a saved look never silently changes a
    // setting the snapshot had nothing to say about.
    for (const [key, value] of Object.entries(theme.values || {})) {
      // A look saved before sizes became the device's own may still carry them.
      if (DEVICE_ONLY_KEYS.includes(key)) continue;
      prefs.set(key, value);
    }
    if (theme.preset) prefs.set("themePreset", theme.preset);
    else prefs.remove("themePreset");
    // The same functions startup uses, so a restored look is applied by exactly
    // the path that would have applied it on a fresh load.
    settingsLook.lookFile.repaint();
    if (announce) toast(voiceLine("done", `Applied “${theme.name}”`));
  }

  async function deleteSavedTheme(name) {
    const next = savedThemes().filter((t) => t.name !== name);
    await apiJson("/preferences", {
      method: "PUT",
      body: JSON.stringify({ custom_themes: next }),
    });
    if (prefsCache) prefsCache.custom_themes = next;
    renderCustomThemes();
    toast(voiceLine("done", `Deleted “${name}”`));
  }

  function renderCustomThemes() {
    const box = $("custom-themes");
    if (!box) return;
    const themes = savedThemes();
    box.replaceChildren();
    // The container is a grid of `minmax(104px, 1fr)` swatch columns, so a
    // paragraph dropped straight into it becomes a grid ITEM in a 104px track
    // and wraps to roughly one word per line. Screenshotted looking exactly like
    // that. The empty state turns the grid off for as long as it is the only
    // thing in there.
    box.classList.toggle("theme-presets-empty", !themes.length);
    if (!themes.length) {
      const empty = document.createElement("p");
      empty.className = "muted empty-line";
      empty.textContent = "Nothing saved yet: set the app up how you like it, then save it here.";
      box.appendChild(empty);
      return;
    }
    for (const theme of themes) {
      box.appendChild(savedThemeCard(theme));
    }
  }

  //: One saved look, shown as the look rather than as its name.
  //:
  //: It was a text pill and a ✕, which told you a look called "Sea of
  //: Prosperity" existed but nothing about what it was, so picking between five
  //: of them meant applying each in turn and undoing it. A saved *look* is a set
  //: of colours; showing the colours is the whole job of this control.
  //:
  //: The values are already stored (`currentLookValues`), so the preview is the
  //: real thing, not an illustration: the same accent, page and card colours the
  //: look will apply. A theme saved before a given key existed simply falls back
  //: to the current value for that swatch, which is also what applying it does.
  function savedThemeCard(theme) {
    const values = theme.values || {};
    // Built from the keys a look actually stores (OVERRIDABLE_KEYS in app.js),
    // not from invented ones: the accent is either a custom hex or the name of a
    // preset whose swatch ACCENTS already holds, and light/dark is what decides
    // every neutral around it. Anything the saved look does not carry falls back
    // to the live theme, which is also what applying it would do.
    const named = (ACCENTS || []).find((a) => a.name === values.accent);
    const accent = values["accent-custom"] || named?.swatch || getComputedStyle(document.documentElement).getPropertyValue("--accent").trim();
    const dark = (values.theme || document.documentElement.dataset.theme || "dark") !== "light";
    const page = dark ? "#12141c" : "#f5f6f9";
    const surface = dark ? "#1b1f2b" : "#ffffff";
    const ink = dark ? "#e7e9ee" : "#1f2430";

    const card = document.createElement("div");
    card.className = "saved-look";

    const preview = document.createElement("button");
    preview.type = "button";
    preview.className = "saved-look-preview";
    preview.title = `Apply “${theme.name}”`;
    preview.setAttribute("aria-label", `Apply the saved look “${theme.name}”`);
    preview.style.background = page;
    // A miniature of the thing itself: a card on the page colour, a line of ink
    // on it, and the accent as the one saturated element, which is how the real
    // interface is composed.
    const mini = document.createElement("span");
    mini.className = "saved-look-mini";
    mini.style.background = surface;
    const line = document.createElement("span");
    line.className = "saved-look-line";
    line.style.background = ink;
    const dot = document.createElement("span");
    dot.className = "saved-look-dot";
    dot.style.background = accent;
    mini.append(line, dot);
    preview.appendChild(mini);
    preview.addEventListener("click", () => applySavedTheme(theme));

    const foot = document.createElement("div");
    foot.className = "saved-look-foot";
    const name = document.createElement("span");
    name.className = "saved-look-name";
    name.textContent = theme.name;
    name.title = theme.name;
    const remove = smallButton("ph:trash", `Delete “${theme.name}”`, () => {
      deleteSavedTheme(theme.name).catch((e) => toast(e.message, true));
    });
    remove.classList.add("ghost", "icon-button", "quiet", "danger", "saved-look-delete");
    foot.append(name, remove);

    card.append(preview, foot);
    return card;
  }

  Object.assign(window, { harmonyScheme, renderCustomThemes, saveCurrentLook });
})();
