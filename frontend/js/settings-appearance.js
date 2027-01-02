// settings-appearance.js: the Appearance pane's drawing: theme presets, glass rows, the pane render, the palette grid and the reset.
// Split out of settings.js (L-world-class-914): wrapped, loaded in the `settingsControls` bundle (lazy-entries.js) before settings-controls-maintenance.js (whose eyes sit on the cards) and settings-controls-appearance.js, so it is here before the Settings window can be drawn.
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
      const caption = document.createElement("span");
      caption.className = "theme-card-name";
      caption.textContent = preset.label;
      button.append(miniPage(preset.values.palette, name), caption, chosenMark());
      //: Clicking the active theme turns it off, so the control is a toggle rather than a one-way door.
      button.addEventListener("click", () => chooseTheme(name === activeThemePreset() ? "" : name));
      holder.appendChild(button);
    }
    for (const card of holder.querySelectorAll(".theme-card")) {
      const { preset } = card.dataset;
      card.setAttribute("aria-pressed", String(preset === active));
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
      //: As the page names them, never the stored keys ("fontsize").
      const said = { theme: "light or dark", fontsize: "text size", "bg-style": "background style", "accent-custom": "custom accent", "page-bg": "background colour" };
      note.textContent =
        `${nounCount(overrides.length, "setting")} you changed ` +
        `(${overrides.map((key) => said[key] || key.replace(/-/g, " ")).join(", ")}) ${overrides.length === 1 ? "is" : "are"} on top of ` +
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
    const key = ["data-palette", "data-mode", "data-theme"].map((n) => root.getAttribute(n)).join("|") + LOOK.turn + prefs.get("custom-css", "");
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
  //: The ready-made glasses are `appearancePref.glasses` (glass-material.js): the pressed one is whichever the two dials match, so
  //: moving a dial leaves none pressed. No key of their own, so there is nothing else to store, export or reset.

  //: The look the dials make, or "" for a mix of the person's own.
  function glassLookNow() {
    return Object.keys(appearancePref.glasses).find((name) => ["glass-opacity", "glass-blur"].every((key) => Number(appearancePref.glasses[name][key]) === Number(appearancePref(key)))) || "";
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
      button.style.setProperty("--glass-opacity", String(appearancePref.glasses[name]["glass-opacity"] / 100));
      button.style.setProperty("--glass-blur", `${appearancePref.glasses[name]["glass-blur"]}px`);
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
  renderGlassRows.looks = appearancePref.glasses;
  renderGlassRows.look = glassLookNow;

  // --- cards that show the app ---------------------------------------------------
  //: A card is a tiny page drawn by CSS from its look's own tokens. The tokens are read once from the stylesheets
  //: the app itself wears (never typed again) and written as one adopted sheet keyed on `[data-mini]`, so a change
  //: of mode repaints every card with no script at all.
  const MINI_TOKENS = ["--page", "--card", "--ink", "--muted", "--accent", "--accent-soft", "--border"];
  const miniLook = { sheet: null, built: null, text: null, tokens: {}, pending: null };

  //: The look in use is drawn with real words in every role, so its type and its quiet and accent words can be judged.
  const LARGE_PAGE = '<i class="lm-side"></i><span class="lm-card"><b>Your notes</b><span>Words look like this, <span class="lm-quiet">quieter ones like this</span>, <span class="lm-link">links like this</span>.</span><span class="lm-row">A chosen row</span><span class="lm-row lm-rest">A row at rest</span><span class="lm-press">A button</span></span>';

  function miniPage(palette, theme = "", extra = "") {
    const mini = Object.assign(document.createElement("span"), { className: `look-mini ${extra}`.trim() });
    mini.setAttribute("aria-hidden", "true");
    if (palette) mini.dataset.mini = palette;
    if (theme) mini.dataset.miniTheme = theme;
    mini.innerHTML = extra === "is-large" ? LARGE_PAGE : '<i class="lm-side"></i><span class="lm-card"><b>Aa</b><i class="lm-lines"></i></span>';
    return mini;
  }

  Object.assign(settingsLook, { miniPage, miniTokens: MINI_TOKENS });

  //: Chosen is a tick as well as a ground: never colour alone.
  function chosenMark() {
    const mark = document.createElement("i");
    mark.className = "ph ph-check-circle look-check";
    mark.setAttribute("aria-hidden", "true");
    return mark;
  }

  //: The token declarations of the `:root[data-…]` rules: `{ "palette|mode": {…} }` and `fonts`.
  //: A few milliseconds at a time: the app's every rule is read, 150 ms in one go at 4x CPU, and it fell on the press that
  //: opened Appearance.
  async function harvest(sheets) {
    const found = { "|": {}, "|dark": {} };
    const fonts = {};
    let until = performance.now() + 6;
    const walk = async (rules) => {
      for (const rule of rules) {
        if (performance.now() > until) {
          await mountWidgetBody.yield();
          until = performance.now() + 6;
        }
        if (!rule.selectorText) {
          if (rule.cssRules && !rule.media) await walk(rule.cssRules);
          continue;
        }
        for (const part of rule.selectorText.split(",")) {
          const at = part.trim().match(/^:root((?:\[data-(?:palette|mode|theme|font)="[\w-]+"\])*)$/);
          if (!at) continue;
          const on = Object.fromEntries([...at[1].matchAll(/data-(\w+)="([\w-]+)"/g)].map((m) => [m[1], m[2]]));
          const font = rule.style.getPropertyValue("--ui-font").trim();
          if (on.font && font) fonts[on.font] = font;
          if (on.font || on.theme) continue;
          const into = (found[`${on.palette || ""}|${on.mode === "dark" ? "dark" : ""}`] ||= {});
          for (const name of MINI_TOKENS) {
            const value = rule.style.getPropertyValue(name).trim();
            if (value) into[name] = value;
          }
        }
      }
    };
    for (const sheet of sheets) await walk(sheet.cssRules);
    return { found, fonts };
  }

  //: Built when first needed and again only when your own palette's seed changes.
  async function lookSheet() {
    const own = appearancePref("palette-own") || "";
    if (miniLook.built === own) return miniLook.pending;
    miniLook.built = own;
    return (miniLook.pending = buildLookSheet(own));
  }

  async function buildLookSheet(own) {
    LOOK.text ||= fetch(LAZY_MODULES.paletteSheet[0]).then((r) => (r.ok ? r.text() : "")).catch(() => "");
    const [css] = await Promise.all([LOOK.text, lazyScript("/css/fonts-lazy.css"), own ? ensureModule("ownPalette") : null]);
    const extra = new CSSStyleSheet();
    extra.replaceSync(`${css}\n${own && LOOK.own ? LOOK.own.css(own) : ""}`);
    const { found, fonts } = await harvest([...document.styleSheets, extra]);
    const out = [];
    const block = (tokens) => Object.entries(tokens).map(([k, v]) => `${k}:${v}`).join(";");
    for (const id of [...PALETTES.map((p) => p.id), "own"]) {
      //: "default" is Classic, the base tokens with no palette on top.
      const key = id === "default" ? "" : id;
      if (key && !found[`${key}|`]) continue;
      const light = { ...found["|"], ...found[`${key}|`] };
      const dark = { ...found["|"], ...found["|dark"], ...found[`${key}|`], ...found[`${key}|dark`] };
      miniLook.tokens[id] = { light, dark };
      out.push(`[data-mini="${id}"]{${block(light)}}`, `:root[data-mode="dark"] [data-mini="${id}"]{${block(dark)}}`);
    }
    //: A look's own font and corner; "initial" is the system stack the card's rule falls back to.
    for (const [name, { values }] of Object.entries(THEME_PRESETS)) {
      out.push(`[data-mini-theme="${name}"]{--ui-font:${fonts[values.font] || "initial"};--radius:${Number(values.radius ?? APPEARANCE_DEFAULTS.radius)}px}`);
    }
    miniLook.fonts = fonts;
    if (!miniLook.sheet) document.adoptedStyleSheets = [...document.adoptedStyleSheets, (miniLook.sheet = new CSSStyleSheet())];
    miniLook.sheet.replaceSync(out.join("\n"));
  }

  // --- the look in use, and six suggestions ---------------------------------------
  //: One press applies, with Undo. Everything on them is the look's own.
  const SUGGESTED_LOOKS = ["utilitarian", "paper", "fjord", "moss", "dusk", "opal"];

  function chooseTheme(name) {
    settingsLook.endHold?.();
    const label = THEME_PRESETS[name]?.label;
    settingsLook.lookFile.changeWithUndo("Theme", label ? `${label} theme.` : "Theme off: the default look.", () => {
      applyThemePreset(name, true);
      renderAppearance();
    });
  }

  settingsLook.chooseTheme = chooseTheme;

  //: Opens the row that makes a palette from words, a colour or a picture, at its first field.
  function makeALook() {
    $("own-row").closest("details").open = true;
    $("own-words").focus({ preventScroll: true });
    //: After the fold has its height: its grids are drawn as it opens, and the row was left under the edge.
    afterFrames(() => $("own-row").scrollIntoView({ block: "start" }), 3);
  }

  //: Opens the themes and brings the one in use into view.
  function showAllLooks() {
    const fold = document.querySelector('[data-fold-key="appearance-themes"]');
    if (!fold) return;
    fold.open = true;
    fold.scrollIntoView({ block: "start" });
    const card = fold.querySelector('#theme-presets [aria-pressed="true"]') || fold.querySelector("#theme-presets .theme-card");
    card?.scrollIntoView({ block: "nearest" });
    card?.focus({ preventScroll: true });
  }

  function renderLookNow() {
    const box = document.querySelector("[data-look-now]");
    if (!box) return;
    const row = box.querySelector("[data-look-suggest]");
    const all = box.querySelector("[data-look-all]");
    if (!row.childElementCount) {
      //: The large one wears no look of its own: it reads the page's live tokens, so it is the app as it is.
      box.querySelector("[data-look-stage]").prepend(miniPage("", "", "is-large"));
      all.addEventListener("click", showAllLooks);
      box.querySelector("[data-look-make]").addEventListener("click", makeALook);
      for (const name of SUGGESTED_LOOKS) {
        const card = Object.assign(document.createElement("button"), { type: "button", className: "theme-card" });
        card.dataset.suggest = name;
        const caption = Object.assign(document.createElement("span"), { className: "theme-card-name", textContent: THEME_PRESETS[name].label });
        card.append(miniPage(THEME_PRESETS[name].values.palette, name), caption, chosenMark());
        card.addEventListener("click", () => name === activeThemePreset() || chooseTheme(name));
        row.appendChild(card);
      }
    }
    all.textContent = `All ${Object.keys(THEME_PRESETS).length} looks`;
    const active = activeThemePreset();
    for (const card of row.children) card.setAttribute("aria-pressed", String(card.dataset.suggest === active));
    const saved = settingsLook.savedInUse();
    const own = !saved && manualOverrides().some((key) => key !== "theme");
    const name = saved || THEME_PRESETS[active]?.label || "Default look";
    box.querySelector("[data-look-name]").textContent = own ? `${name}, with changes of yours` : name;
    afterFrames(lookSheet);
  }

  //: Each closed group says in its own row what it is set to, read from its own controls.
  function renderFoldValues() {
    const chosen = (id) => $(id)?.selectedOptions?.[0]?.textContent.trim() || "";
    const short = (text) => text.split(":")[0];
    const pressed = (id) => ($(id)?.querySelector(".active")?.textContent || "").trim().toLowerCase();
    const accent = prefs.get("accent-custom", null) ? "your own accent" : `${(ACCENTS.find((a) => a.name === activeAccent())?.label || "default").toLowerCase()} accent`;
    const paletteName = PALETTES.find((p) => p.id === activePalette())?.name || "Yours";
    const glass = appearancePref("glass") !== "on" ? "Off" : glassLookNow() || "On";
    const values = {
      themes: `${THEME_PRESETS[activeThemePreset()]?.label || "Default look"} in use`,
      colour: `${paletteName} palette, ${accent}`,
      type: `${short(chosen("font-seg"))} font, ${pressed("fontsize-seg")} text`,
      glass: glass.charAt(0).toUpperCase() + glass.slice(1),
      effects: `Motion: ${pressed("motion-seg")}`,
      faces: `Companion: ${short(chosen("avatar-buddy")).toLowerCase()}`,
      background: bgArtOn() ? "On" : "Off",
      screensaver: short(chosen("screensaver-on")),
      advanced: prefs.get("custom-css", "") ? "Your own CSS" : "No custom CSS",
    };
    for (const [key, text] of Object.entries(values)) {
      const title = document.querySelector(`[data-fold-key="appearance-${key}"] > summary h3`);
      if (!title) continue;
      let now = title.parentElement.querySelector(":scope > .fold-now");
      if (!now) title.after((now = Object.assign(document.createElement("span"), { className: "fold-now muted" })));
      if (now.textContent !== text) now.textContent = text;
    }
  }

  // --- finding one ----------------------------------------------------------------
  //: Moods are worked out from a look's own tokens, never listed by hand.
  const LOOK_MOODS = {
    all: ["All", () => true],
    calm: ["Calm", (m) => m.chroma <= 0.1],
    warm: ["Warm", (m) => m.hue < 115 || m.hue >= 320],
    cool: ["Cool", (m) => m.hue >= 115 && m.hue < 320],
    vivid: ["Vivid", (m) => m.chroma >= 0.15],
    contrast: ["High contrast", (m) => m.contrast >= 14],
  };

  //: The hue and strength of a look's accent, and its words' contrast on its page, in both modes.
  function moodOf(tokens) {
    const hex = (value) => value?.match(/#[0-9a-f]{6}/i)?.[0];
    const { lchOf, contrast } = LOOK.own;
    const [, chroma, hue] = lchOf(hex(tokens.light["--accent"]));
    const sides = [tokens.light, tokens.dark].map((side) => contrast(hex(side["--ink"]), hex(side["--page"])));
    return { chroma, hue: ((hue * 180) / Math.PI + 360) % 360, contrast: Math.min(...sides) };
  }

  const LOOK_GRIDS = {
    "theme-presets": { cells: ":scope > *", palette: (card) => THEME_PRESETS[card.dataset.preset]?.values.palette },
    "palette-grid": { cells: ":scope > *", palette: (card) => card.dataset.palette || ("own" in card.dataset ? "own" : "") },
  };

  function renderLookFilters() {
    for (const id of Object.keys(LOOK_GRIDS)) {
      const grid = $(id);
      if (!grid || grid.previousElementSibling?.classList.contains("look-filters")) continue;
      const bar = Object.assign(document.createElement("div"), { className: "look-filters" });
      bar.setAttribute("role", "group");
      bar.setAttribute("aria-label", "Show looks by mood");
      for (const [mood, [label]] of Object.entries(LOOK_MOODS)) {
        const button = chip(label, "look-filter", () => filterLooks(id, mood));
        button.dataset.mood = mood;
        button.setAttribute("aria-pressed", String(mood === "all"));
        bar.appendChild(button);
      }
      const said = Object.assign(document.createElement("span"), { className: "muted look-said" });
      said.setAttribute("role", "status");
      bar.appendChild(said);
      grid.before(bar);
      wireLookGrid(grid);
    }
  }

  async function filterLooks(id, mood) {
    const grid = $(id);
    for (const button of grid.previousElementSibling.querySelectorAll("[data-mood]")) button.setAttribute("aria-pressed", String(button.dataset.mood === mood));
    await Promise.all([ensureModule("ownPalette"), lookSheet()]);
    const { cells, palette } = LOOK_GRIDS[id];
    let shown = 0;
    for (const cell of grid.querySelectorAll(cells)) {
      const card = cell.matches(".theme-card") ? cell : cell.querySelector(".theme-card");
      const tokens = miniLook.tokens[palette(card)];
      cell.hidden = mood !== "all" && !(tokens && LOOK_MOODS[mood][1](moodOf(tokens)));
      if (!cell.hidden && !cell.classList.contains("hidden")) shown += 1;
    }
    rove(grid);
    grid.previousElementSibling.querySelector(".look-said").textContent = mood === "all" ? "" : nounCount(shown, "look");
  }

  const lookCards = (grid) => [...grid.querySelectorAll(".theme-card")].filter((card) => !card.closest("[hidden], .hidden"));

  //: One Tab stop for a grid, at the card in use; arrows move from there. A card's eye is in the order only beside it.
  function rove(grid, to = null) {
    const cards = lookCards(grid);
    const stop = to || cards.find((card) => card.contains(document.activeElement)) || cards.find((card) => card.getAttribute("aria-pressed") === "true") || cards[0];
    for (const card of grid.querySelectorAll(".theme-card")) {
      card.tabIndex = card === stop ? 0 : -1;
      const eye = card.parentElement.querySelector(":scope > .theme-eye");
      if (eye) eye.tabIndex = card.tabIndex;
    }
  }

  function arrowLooks(grid, event) {
    const cards = lookCards(grid);
    const at = cards.indexOf(event.target.closest(".theme-card"));
    if (at < 0) return;
    const top = cards[0].getBoundingClientRect().top;
    const across = cards.filter((card) => Math.abs(card.getBoundingClientRect().top - top) < 2).length || 1;
    const next = { ArrowRight: at + 1, ArrowLeft: at - 1, ArrowDown: at + across, ArrowUp: at - across, Home: 0, End: cards.length - 1 }[event.key];
    if (next === undefined) return;
    event.preventDefault();
    const card = cards[Math.max(0, Math.min(cards.length - 1, next))];
    rove(grid, card);
    card.focus();
  }

  // --- a look tried on ------------------------------------------------------------
  //: What a card stands for, worn by the whole app and stored nowhere; `null` puts yours back. The eye on a card calls it
  //: (`lookEye`, settings-controls-maintenance.js): one way to preview, the same for a theme, a palette and a saved look.
  settingsLook.wear = (card) => {
    const { preset = "", palette, saved } = card?.dataset || {};
    const values = !card || preset ? null : saved ? savedValues(saved) : { palette: palette || "own" };
    settingsLook.themePreview = preset;
    settingsLook.held = card ? { "palette-dark": "", "palette-follow": "", ...values } : {};
    applyAppearance();
    applyThemeChoice(appearancePref("theme"), false);
    applyPalette(activePalette(), false);
    if (!values) return applyEffectiveAccent();
    //: As choosing it would: the look's own accent, not the one set on top.
    delete document.documentElement.dataset.accent;
    applyCustomAccent(values["accent-custom"] || null);
  };

  function wireLookGrid(grid) {
    rove(grid);
    grid.addEventListener("keydown", (event) => arrowLooks(grid, event));
    grid.addEventListener("focusin", (event) => {
      const card = event.target.closest(".theme-card");
      if (card) rove(grid, card);
    });
  }

  function renderAppearance() {
    renderThemePresets();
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
    $("design-toggle").checked = prefs.get("design") !== "now";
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
    $("page-material").value = appearancePref("page-material");
    $("custom-css").value = prefs.get("custom-css", null) || "";
    renderPaletteGrid();
    renderDarkPalette();
    renderFollow();
    renderLookNow();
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
    renderFoldValues();
    renderLookFilters();
    settingsLook.eyes?.();
  }

  // A frozen background with no explanation reads as a broken app, which is
  // how it was reported. Say which setting is holding it still, and that
  // "Moving" will override it.
  //: The one case where this setting is *not* in charge, said where the choice
  //: is made rather than left to be discovered. "Always move" overrides this
  //: app's own Motion choice, Off; it deliberately does not override the operating
  //: system's, which can be on for a medical reason. `typingDots` still steps

  //: Another palette for dark mode: the same names as the grid, and Yours once one is kept.
  function renderDarkPalette() {
    const select = $("palette-dark");
    const own = prefs.get("palette-own", "") ? [{ id: "own", name: "Yours" }] : [];
    const names = [{ id: "", name: "Same as light" }, ...PALETTES, ...own];
    if ([...select.options].map((o) => o.value).join() !== names.map((n) => n.id).join()) select.replaceChildren(...names.map(({ id, name }) => new Option(name, id)));
    select.value = appearancePref("palette-dark");
    select.onchange = () => {
      const name = select.selectedOptions[0].text;
      settingsLook.lookFile.changeWithUndo("Dark mode palette", select.value ? `Dark mode wears ${name}.` : "Dark mode wears the same palette.", () => {
        if (select.value) prefs.set("palette-dark", select.value);
        else prefs.remove("palette-dark");
        applyPalette(activePalette(), false);
        renderAppearance();
      });
    };
  }

  //: The next change: its palette and when, "17:00" or "1 March".
  function followNext(kind, now, south) {
    const slots = FOLLOWS[kind];
    if (!slots) return null;
    const shift = kind === "season" && south ? 6 : 0;
    const at = kind === "day" ? now.getHours() : (now.getMonth() + shift) % 12;
    const [from, id] = slots.find(([start]) => start > at) || slots[0];
    if (kind === "day") return { id, at: `${String(from).padStart(2, "0")}:00` };
    return { id, at: `1 ${new Date(2001, (from + 12 - shift) % 12, 1).toLocaleDateString("en-GB", { month: "long" })}` };
  }

  //: The clock or the season choosing the palette, and said: what is worn now and what comes next.
  function renderFollow() {
    const select = $("palette-follow");
    const kind = appearancePref("palette-follow");
    const named = (id) => PALETTES.find((p) => p.id === id).name;
    const next = followNext(kind, new Date(), LOOK.south());
    select.value = kind;
    $("palette-dark").disabled = Boolean(next);
    say("palette-follow-says", next ? `${named(activePalette())} now, ${named(next.id)} from ${next.at}.` : "The palette can follow the clock or the season.");
    select.onchange = () => {
      const what = select.selectedOptions[0].text.toLowerCase();
      settingsLook.lookFile.changeWithUndo("Changing colours", select.value ? `Colours change ${what}.` : "Colours stay as chosen.", () => {
        if (select.value) prefs.set("palette-follow", select.value);
        else prefs.remove("palette-follow");
        applyResolvedMode();
        applyPalette(activePalette(), false);
        applyEffectiveAccent();
        followTurn();
        renderAppearance();
      });
    };
  }

  function renderPaletteGrid() {
    const grid = $("palette-grid");
    if (!grid) return;
    if (!grid.childElementCount) buildPaletteGrid(grid);
    const current = activePalette();
    for (const card of grid.querySelectorAll("[data-palette]")) card.setAttribute("aria-pressed", String(card.dataset.palette === current));
    if (prefs.get("palette-own", "") || grid.querySelector("[data-own]")) {
      ensureModule("ownPalette").then((ok) => {
        if (!ok) return;
        LOOK.own.card(grid);
        const own = grid.querySelector("[data-own]");
        if (own && !own.querySelector(".look-check")) own.appendChild(chosenMark());
        settingsLook.eyes?.();
        lookSheet();
      });
    }
  }
  //: A look whose rules came after the press: the page's cards and swatches are read again.
  LOOK.drawn = () => {
    if (!$("settings-modal").classList.contains("hidden") || document.querySelector("#appearance-panel:not(.hidden)")) renderAppearance();
  };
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

      const name = document.createElement("span");
      name.className = "theme-name";
      name.textContent = palette.name;
      card.dataset.palette = palette.id;
      card.append(miniPage(palette.id, "", "theme-preview"), name, chosenMark());
      card.addEventListener("click", () => {
        // A palette brings its own accent, and an accent chosen earlier sits at
        // higher specificity: leaving it would make every palette come out the
        // same colour, which reads as the picker not working. The accent row
        // below is still there to deviate from the palette afterwards.
        const hadAccent =
          activeAccent() !== "indigo" || prefs.get("accent-custom", null);
        settingsLook.lookFile.changeWithUndo(
          "Palette",
          hadAccent
            ? `Palette: ${palette.name}. Its own accent is back, pick another below if you'd rather.`
            : `Palette: ${palette.name}.`,
          () => LOOK.choose(palette.id),
        );
      });
      grid.appendChild(card);
    }
  }

  //: What each section of the page owns, by its fold's key (the page's own nav names them), so Reset can leave the ones
  //: the reader unticks. The screensaver goes through its own reset, and the bar's slots and clock are the notebook's.
  const RESET_KEYS = {
    themes: () => ["themePreset"],
    colour: () => ["palette", "palette-dark", "palette-follow", "palette-own", "theme", "accent", "accent-custom", "accent-tabs", "page-bg", "page-material"],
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
      return { key, count, keys: [...new Set([...RESET_KEYS[key](), ...own.map((row) => row.key)])] };
    });
  }
  const screensaverChanges = () => (prefs.has("screensaver") ? Object.keys(prefs.json("screensaver", {})).length || 1 : 0);

  //: A tab's own words, without the number the popped-out panel hangs on it ("Themes15").
  const tabWords = (tab) => [...tab.childNodes].filter((node) => !node.matches?.(".pop-count")).map((node) => node.textContent).join("").trim();
  //: The sections a reset would change, named as the page's own tabs name them; `counts` is what goes in each.
  const resetSectionItems = (counts) =>
    [...document.querySelectorAll("#appearance-tabs [data-target]")].flatMap((tab) => {
      const key = tab.dataset.target.match(/appearance-([a-z]+)/)?.[1];
      const count = RESET_KEYS[key] ? counts(key) : 0;
      return count ? [{ key, label: tabWords(tab), detail: count === 1 ? "1 change" : `${count} changes` }] : [];
    });
  resetAppearance.items = resetSectionItems;
  resetAppearance.changes = appearanceChanges;
  resetAppearance.keys = (section) => RESET_KEYS[section]();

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
  async function resetAppearance() {
    const changes = appearanceChanges();
    const items = resetSectionItems((key) => changes.find((change) => change.key === key).count);
    const sections = await askReset("Reset appearance", items, { same: "Appearance is already on its defaults." });
    if (!sections) return;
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
    //: Nor is one that is just what the look says already, or a palette of your own that is kept and not worn.
    const own = { zoom: "100", accent: activeThemePreset() ? null : "indigo" };
    const worn = (key) => key !== "palette-own" || [appearancePref("palette"), appearancePref("palette-dark")].includes("own");
    //: What would show without it: a reset row left "normal" stored, and the note still counted it.
    const usual = (key) => [own[key], key in own ? themeValue(key) : themeValue(key) ?? APPEARANCE_DEFAULTS[key]];
    return OVERRIDABLE_KEYS.filter((key) => {
      const value = prefs.get(key, null);
      return value !== null && worn(key) && !usual(key).some((same) => same != null && String(same) === String(value));
    });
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
    $("bg-reset").addEventListener("click", resetBackground);
  });

  //: The background's own choices by their rows' names, and the keys each row keeps.
  const BG_ROWS = [
    ["Style", ["bg-style"]],
    ["Shuffle backgrounds", ["bg-turn", "bg-mix", "bg-skip"]],
    ["Movement", ["bg-motion"]],
    ["Lean with the mouse", ["bg-lean"]],
    ["Intensity", ["bg-intensity"]],
    ["Time of day", ["bg-hour"]],
    ["Weather", ["bg-sky"]],
    ["Season", ["bg-year"]],
    ["Clock face", ["bg-face"]],
    ["Colours", ["bg-colours"]],
    ["Pace", ["bg-pace"]],
  ];
  async function resetBackground() {
    const items = BG_ROWS.filter(([, keys]) => keys.some((key) => prefs.has(key))).map(([label]) => ({ key: label, label }));
    const picked = await askReset("Reset the background", items, { same: "The background is already on its defaults." });
    if (!picked) return;
    const keys = BG_ROWS.filter(([label]) => picked.includes(label)).flatMap(([, own]) => own);
    const was = keys.filter((key) => prefs.has(key)).map((key) => [key, prefs.get(key, "")]);
    //: One notice with one Undo: the settings' own ("Background style: wander to moon") would stack a second.
    Object.assign(settingsLook, { quiet: Date.now() + 5000, quietWords: "Background" });
    for (const [key] of was) prefs.remove(key);
    restartBackground();
    toast("The background is back to its defaults.", false, { action: ["Undo", () => { for (const [key, value] of was) prefs.set(key, value); restartBackground(); }] });
  }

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

  //: A closed group's own row says the new choice at once, whichever control changed it ("Companion: off" stood over Your own character).
  document.addEventListener("change", (event) => {
    if (event.target.closest?.('[data-fold-key^="appearance-"]')) renderFoldValues();
  });

  Object.assign(window, {
    manualOverrides, miniPage, lookSheet, renderAppearance, renderBgMotionHint, renderBgStyleGrid, renderGlassRows,
    renderProgressMotionHint, renderThemePresets, resetAppearance, toggleBgArt,
  });
})();
