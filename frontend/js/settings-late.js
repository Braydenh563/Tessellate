// settings-late.js: functions of settings.js that only lazy files call (L-general-153: boot bytes in functions nothing runs before a gesture).
// Moved out for the boot gzip budget; listed first in every bundle (lazy-entries.js, app.js) that carries one of their callers.

// Applying a theme only records WHICH theme. Because every read goes through
// appearancePref, that is enough to change everything the theme covers while
// leaving your manual choices sitting on top of it, untouched.
function applyThemePreset(name, chosenByUser = false) {
  // Picking a theme has to *win*. `appearancePref` reads the manual layer
  // first, so a single earlier tweak, one accent, one corner radius, sat on
  // top of every theme picked afterwards and silently cancelled that part of
  // it. With several tweaks stored, a theme could change nothing visible at
  // all, which is what "the themes don't work half the time" was.
  //
  // Only the keys *this* theme has an opinion about are dropped: choosing
  // Lagoon should not also throw away a font size it says nothing about.
  if (chosenByUser && THEME_PRESETS[name]) {
    for (const key of Object.keys(THEME_PRESETS[name].values)) {
      prefs.remove(key);
    }
    // The accent and page background are painted from stored values rather
    // than read through `appearancePref`, so they need clearing by hand or a
    // custom accent outlives the palette it was picked against.
    if (THEME_PRESETS[name].values.palette) {
      prefs.remove("accent");
      prefs.remove("accent-custom");
      prefs.remove("page-bg");
      prefs.remove("page-bg-dark");
      applyCustomAccent(null);
      applyPageBackground(null);
    }
  }
  if (THEME_PRESETS[name]) prefs.set("themePreset", name);
  else prefs.remove("themePreset");
  applyAppearance();
  // `false` on both: re-applying what the theme says must not record it as a
  // manual choice, or merely picking a theme would pin its values as
  // overrides and the next theme couldn't change them.
  applyThemeChoice(appearancePref("theme"), false);
  applyPalette(appearancePref("palette"), false);
  renderBrandLogo();
  if (bgArtOn()) startBgArt();
}

async function downloadSupportBundle() {
  const button = $("logs-bundle");
  setBusy(button, true, "Collecting…");
  try {
    const response = await api("/support-bundle").catch(() => {
      throw new Error("Couldn't build the support bundle. Try again.");
    });
    await saveFile("tessellate-support-bundle.zip", await response.blob());
    toast("Support bundle saved. Have a look inside before you send it.");
  } catch (error) {
    toast(error.message || voiceLine("failed", "build the support bundle"), true);
  } finally {
    setBusy(button, false);
  }
}

// The four colours a theme tile shows as overlapping dots (INBOX 1478): the
// page, its card, the accent and the ink. Read from the palette itself so a
// palette tweak can never leave the tiles advertising a colour the app no
// longer uses; the ink is the one neutral a palette does not carry.
function themeSwatch(preset) {
  const palette = PALETTES.find((p) => p.id === preset.values.palette) || PALETTES[0];
  const isDark = document.documentElement.dataset.mode === "dark";
  const set = isDark ? palette.dark : palette.light;
  return [set.page, set.card, set.accent, isDark ? "#ecebe8" : "#1c1c1a"];
}

// Why it is on, for the hint under the setting: the person's own choice
// needs no explanation; an automatic one does.
function perfModeReason() {
  if (appearancePref("perf") !== "auto" || !perfModeOn()) return "";
  if (lessTransparencyWanted()) return "On: your system asks for less transparency.";
  return "On for this machine: 2 cores or 4 GB of memory or fewer.";
}

//: The backend address follows the provider: the built-in model has none to type (L-chat-873); Settings and the status panel both call it.
function backendUrlFollows(provider, placeholder) {
  const url = $("llm-base-url");
  if (!url) return;
  const builtin = provider === "builtin";
  url.disabled = builtin;
  if (builtin) url.value = "";
  url.placeholder = builtin ? "Runs inside the app" : placeholder;
}
