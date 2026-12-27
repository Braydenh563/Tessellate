// settings-looks.js: saved looks: look files (export, import, surprise) and your own saved themes.
// Split out of settings.js (L-world-class-914): wrapped, loaded in the `settingsControls` bundle (lazy-entries.js) before settings-controls-appearance.js, so it is here before the Settings window can be drawn.
// Shared `let`s stay in settings.js; this file reads and writes them as globals.

(() => {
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
  settingsLook.lookRules = () => {
    //: A background is a colour or a gradient; nothing that can fetch (`url(`) or
    //: reach into the page (`var(`, `attr(`, `env(`).
    const LOOK_GRADIENT = /^linear-gradient\([#0-9a-zA-Z.,()%\s-]{1,180}\)$/;
    const oneOf = (list) => (v) => (typeof v === "string" && list.includes(v) ? v : null);
    const whole = (lo, hi) => (v) => {
      if (typeof v !== "string" && typeof v !== "number") return null;
      const text = String(v);
      return /^\d{1,3}$/.test(text) && Number(text) >= lo && Number(text) <= hi ? String(Number(text)) : null;
    };
    const onOff = oneOf(["on", "off"]);
    return {
      theme: oneOf(["light", "dark", "system"]),
      palette: oneOf([...PALETTES.map((p) => p.id), "own"]),
      "palette-dark": oneOf([...PALETTES.map((p) => p.id), "own"]),
      "palette-follow": oneOf(["day", "season"]),
      "palette-own": (v) => (typeof v === "string" && /^#[0-9a-f]{6}\/(monochromatic|analogous|complementary|triadic)(\/(tinted|deep))?$/.test(v) ? v : null),
      accent: oneOf(ACCENTS.map((a) => a.name)),
      "accent-custom": (v) => (typeof v === "string" && hexRgb.six(v) ? v.toLowerCase() : null),
      //: Kept as JSON text: a tab's name to its own accent.
      "accent-tabs": (v) => {
        let tabs = null;
        try {
          tabs = Object.entries(typeof v === "string" && v.length < 2000 ? JSON.parse(v) || {} : {});
        } catch {
          return null;
        }
        return tabs.length && tabs.every(([tab, hex]) => /^[a-z][a-z-]{0,30}$/i.test(tab) && typeof hex === "string" && hexRgb.six(hex)) ? JSON.stringify(Object.fromEntries(tabs)) : null;
      },
      "page-bg": (v) => {
        if (typeof v !== "string") return null;
        if (hexRgb.six(v)) return v.toLowerCase();
        return LOOK_GRADIENT.test(v) && !/\b(url|var|attr|env|image)\s*\(/i.test(v) ? v : null;
      },
      font: oneOf(["system", "serif", "literata", "mono", "arial", "readable", "lexend", "opendyslexic"]),
      glass: onOff,
      "glass-blur": whole(0, 30),
      "glass-opacity": whole(0, 100),
      "glass-sheen": onOff,
      "glass-controls": onOff,
      "page-wash": onOff,
      "page-material": oneOf(["none", "grain", "linen", "dots", "grid", "contours"]),
      "glass-sheen-strength": whole(0, 100),
      "bg-style": oneOf(BG_ART_STYLES),
      "bg-motion": oneOf(["auto", "moving", "still"]),
      "bg-intensity": whole(20, 100), "bg-lean": onOff, "bg-hour": oneOf(["look", "now", "passing", "dawn", "day", "dusk", "night"]), "bg-pace": oneOf(["calm", "usual", "lively"]), "bg-colours": oneOf(["look", "theme"]), "bg-sky": oneOf(["any", "clear", "grey", "wet", "mist", "windy"]), "bg-year": oneOf(["now", "spring", "summer", "autumn", "winter"]), "bg-face": oneOf(["any", "hands", "dots", "words", "leaves", "day"]),
      radius: whole(0, 22),
      bgArt: onOff,
      "read-leading": oneOf(["tight", "normal", "roomy"]), "read-measure": oneOf(["narrow", "standard", "wide"]),
      "note-font": oneOf(["app", "serif", "literata", "readable", "lexend", "opendyslexic", "mono"]), "code-font": oneOf(["mono", "courier"]),
    };
  };

  //: One property of `settingsLook`, not a dozen globals: the shared scope is
  //: counted and capped (tests/test_global_scope_ratchet.py).
  settingsLook.lookFile = (() => {
    //: **A look as a file** (BACKLOG, Colours). The export is what a saved look
    //: holds (`currentLookValues`); the import takes only what it can prove, key
    //: by key, because a file is typed by hand or by someone else and a value
    //: invalid where it is used, not where it is set, breaks the page far away
    //: (a "NaN" in a custom property takes every shadow with it).
    const LOOK_FILE_KIND = "tessellate-look";

    function lookFilePayload(values, preset) {
      const out = {};
      for (const key of LOOK_KEYS) if (Object.hasOwn(values, key)) out[key] = values[key];
      return { kind: LOOK_FILE_KIND, version: 1, values: out, preset: preset || "" };
    }

    //: Up to four names, then a count: a toast is a line, not a list.
    const skippedLine = (names) => names.slice(0, 4).join(", ") + (names.length > 4 ? ` and ${names.length - 4} more` : "");

    function checkLookFile(data) {
      const out = { values: {}, preset: "", skipped: [] };
      const plain = (x) => x && typeof x === "object" && !Array.isArray(x);
      if (!plain(data) || data.kind !== LOOK_FILE_KIND || data.version !== 1 || !plain(data.values)) {
        out.error = "That file isn't a Tessellate look.";
        return out;
      }
      const rules = settingsLook.lookRules();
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
      //: Your own palette is nothing without the colour it is made from.
      for (const key of ["palette", "palette-dark"]) {
        if (out.values[key] !== "own" || out.values["palette-own"]) continue;
        delete out.values[key];
        out.skipped.push(`${key === "palette" ? "palette" : "dark mode palette"} (its colour is missing)`);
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
      //: Only what this change touched: a mode or a font picked after it stays when it is undone.
      const touched = (snap) => Object.fromEntries(Object.entries(snap).filter(([key]) => before[key] !== after[key]));
      const [was, is] = [touched(before), touched(after)];
      const action = pushUndo(label, () => restoreLook(was), () => restoreLook(is));
      toastAction(message, "Undo", () => {
        settleUndoFromToast(action);
        restoreLook(was);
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
      if (check.error) toast(check.error, "info");
      else applyCheckedLook(check, "Imported a look", "Applied the look from that file.");
    }

    function applyCheckedLook(check, label, message) {
      const theme = { name: "imported look", values: check.values, preset: check.preset };
      changeLookWithUndo(label, message, () => {
        //: A custom accent outranks a named one, so naming an accent alone means that accent; "system" is never stored.
        if (check.values.accent && !check.values["accent-custom"]) prefs.remove("accent-custom");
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
        changeWithUndo: changeLookWithUndo, exportNow: exportLook, importNow: importLook, applyChecked: applyCheckedLook,
        pick: surprisePick, surpriseNow,
      };
  })();
  settingsLook.lookText = (() => {
    const { check: checkLookFile, payload, skippedLine, applyChecked } = settingsLook.lookFile;
    //: **A look as one line**, to paste into a message: the same keys a file holds, in LOOK_KEYS order, values
    //: URI-encoded. Reading it back goes through `checkLookFile`, so it is proved exactly as a file is.
    const LOOK_TEXT = "Tessellate look:";

    function lookText(values, preset) {
      const pairs = LOOK_KEYS.filter((key) => Object.hasOwn(values, key)).map((key) => `${key}=${encodeURIComponent(values[key])}`);
      if (preset) pairs.unshift(`preset=${encodeURIComponent(preset)}`);
      return `${LOOK_TEXT} ${pairs.join(" ")}`;
    }

    function parseLookText(text) {
      const source = String(text || "").slice(0, 4000);
      const at = source.toLowerCase().indexOf(LOOK_TEXT.toLowerCase());
      const data = { kind: payload({}, "").kind, version: 1, values: Object.create(null), preset: "" };
      const broken = [];
      if (at >= 0) {
        const [rest] = /.*/.exec(source.slice(at + LOOK_TEXT.length));
        for (const word of rest.trim().split(/\s+/)) {
          const pair = /^([A-Za-z_][\w-]*)=(.*)$/.exec(word);
          //: The first word that is not a pair is the sentence after the look.
          if (!pair) break;
          try {
            const value = decodeURIComponent(pair[2]);
            if (pair[1] === "preset") data.preset = value;
            else data.values[pair[1]] = value;
          } catch {
            broken.push(`${pair[1].slice(0, 30)} (unreadable)`);
          }
        }
      }
      if (at < 0 || (!Object.keys(data.values).length && !data.preset)) {
        return { values: {}, preset: "", skipped: broken, error: "That text holds no Tessellate look." };
      }
      const check = checkLookFile(data);
      check.skipped.push(...broken);
      return check;
    }

    //: The look showing now, as its one line.
    function currentLine() {
      const { values, preset } = currentLookValues();
      return lookText(values, preset);
    }

    async function copyLook() {
      if (await copyToClipboard(currentLine())) toast(voiceLine("done", "Copied your look as one line of text"));
    }

    //: What a pasted line holds, said before it is applied.
    function lookTextSummary(check) {
      if (check.error) return check.error;
      const held = Object.entries(check.values).map(([key, value]) => `${key} ${value}`);
      if (check.preset) held.unshift(`theme ${THEME_PRESETS[check.preset].label}`);
      const skipped = check.skipped.length ? ` Skipped: ${skippedLine(check.skipped)}.` : "";
      return `Holds ${held.join(", ")}.${skipped}`;
    }

    function previewLookText() {
      const text = $("look-text").value;
      const check = parseLookText(text);
      $("look-text-note").textContent = text.trim() ? lookTextSummary(check) : "Paste a line that starts with Tessellate look:";
      $("look-text-apply").disabled = !!check.error;
    }

    async function pasteLook() {
      $("look-text-row").classList.remove("hidden");
      try {
        //: Refused (no permission, an older browser) leaves the field to paste into by hand.
        const text = await navigator.clipboard.readText();
        if (/tessellate look:/i.test(text)) $("look-text").value = text;
      } catch {
        /* the field is there */
      }
      previewLookText();
      $("look-text").focus();
    }

    function applyLookText() {
      const check = parseLookText($("look-text").value);
      if (check.error) return toast(check.error, "info");
      applyChecked(check, "Pasted a look", "Applied that look.");
      $("look-text-row").classList.add("hidden");
      $("look-text").value = "";
    }


    return { text: lookText, current: currentLine, parse: parseLookText, copy: copyLook, paste: pasteLook, preview: previewLookText, apply: applyLookText };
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
    LOOK.drawn();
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
    //: A look with a palette and no other for dark mode wears it in both.
    if (theme.values?.palette && !theme.values["palette-dark"]) prefs.remove("palette-dark");
    if (theme.values?.palette && !theme.values["palette-follow"]) prefs.remove("palette-follow");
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
      empty.textContent = "Nothing saved yet.";
      box.appendChild(empty);
      return;
    }
    for (const theme of themes) {
      box.appendChild(savedThemeCard(theme));
    }
    settingsLook.eyes?.();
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
  //: What a saved look wears: its theme's values under its own.
  const savedValues = (name) => {
    const theme = savedThemes().find((t) => t.name === name);
    return theme ? { ...THEME_PRESETS[theme.preset]?.values, ...theme.values } : null;
  };

  //: The saved look being worn, by name: everything it holds is what is set now.
  settingsLook.savedInUse = () =>
    savedThemes().find(({ preset, values = {} }) => {
      const keys = Object.keys(values).filter((key) => !DEVICE_ONLY_KEYS.includes(key));
      return keys.length && (preset || "") === activeThemePreset() && keys.every((key) => String(appearancePref(key)) === String(values[key]));
    })?.name;

  function savedThemeCard(theme) {
    const values = { ...THEME_PRESETS[theme.preset]?.values, ...theme.values };
    const card = document.createElement("div");
    card.className = "saved-look";

    const preview = document.createElement("button");
    preview.type = "button";
    preview.className = "saved-look-preview theme-card";
    preview.title = `Apply “${theme.name}”`;
    preview.setAttribute("aria-label", `Apply the saved look “${theme.name}”`);
    preview.dataset.saved = theme.name;
    //: Drawn as the app, like a theme's card. What the look does not carry is the theme's, then the page's own.
    const mini = miniPage(values.palette || activePalette(), THEME_PRESETS[theme.preset] ? theme.preset : "");
    const hex = values["accent-custom"] || ACCENTS.find((a) => a.name === values.accent && a.name !== "indigo")?.swatch;
    if (hex) mini.style.setProperty("--accent", hex);
    if (values.radius !== undefined) mini.style.setProperty("--radius", `${Number(values.radius)}px`);
    preview.appendChild(mini);
    preview.setAttribute("aria-pressed", String(settingsLook.savedInUse() === theme.name));
    preview.addEventListener("click", () =>
      settingsLook.lookFile.changeWithUndo("Saved look", `Your look “${theme.name}”.`, () => applySavedTheme(theme, false)));
    lookSheet();

    const foot = document.createElement("div");
    foot.className = "saved-look-foot";
    const name = document.createElement("span");
    name.className = "saved-look-name";
    name.textContent = theme.name;
    name.title = theme.name;
    //: The words are part of the card to a pointer; the picture is the button a keyboard finds.
    name.addEventListener("click", () => preview.click());
    const remove = smallButton("ph:trash", `Delete “${theme.name}”`, () => {
      deleteSavedTheme(theme.name).catch((e) => toast(e.message, true));
    });
    remove.classList.add("ghost", "icon-button", "quiet", "danger", "saved-look-delete");
    foot.append(name, remove);

    card.append(preview, foot);
    return card;
  }

  Object.assign(window, { renderCustomThemes, saveCurrentLook, savedValues });
})();
