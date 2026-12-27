// Everything visual is applied before first paint, so the app never
// flashes the default look and then corrects itself.
//
// The lookup order matches appearancePref() in app.js exactly:
//     your manual change  →  the selected theme  →  the app default
// It is duplicated here rather than imported because app.js loads at the
// end of the body, which is far too late to prevent the flash. The theme
// VALUES are the only thing repeated; keep them in step with
// THEME_PRESETS, or a themed reload will flicker.
//: **The one reading of "should it move"** (INBOX 1506). The Motion setting
//: has three choices, "follow" (the system's reduced-motion request, the
//: default), "on" (animate whatever the system asks) and "off"; the stored
//: words before this were "auto" and "reduced", read as follow and off.
//: `MOTION.apply` resolves choice, Performance mode and the system's request
//: to `data-motion` on the root, "reduced" or "full", and the stylesheets
//: and scripts read only that (`reducedMotionWanted`). This file is the only
//: place the raw `prefers-reduced-motion` query is written
//: (`tests/test_motion_resolved.py`). `cause` says why it is reduced
//: ("off", "os", "perf") for the companion's hint; "on" beats Performance
//: mode, because "Always on" is the person's own word.
const MOTION = {
  query: window.matchMedia("(prefers-reduced-motion: reduce)"),
  choice(raw) {
    return raw === "on" || raw === "off" ? raw : raw === "reduced" ? "off" : "follow";
  },
  state: { choice: "follow", perf: false },
  cause: "",
  apply(choice, perf) {
    const s = MOTION.state;
    if (choice !== undefined) s.choice = MOTION.choice(choice);
    if (perf !== undefined) s.perf = Boolean(perf);
    MOTION.cause =
      s.choice === "on" ? "" : s.choice === "off" ? "off" : MOTION.query.matches ? "os" : s.perf ? "perf" : "";
    const root = document.documentElement;
    root.dataset.motion = MOTION.cause ? "reduced" : "full";
    //: The blankets are a sheet that matches only while one switch is on (motion-still.css).
    const sheet = document.getElementById("motion-still-sheet");
    if (sheet) sheet.media = MOTION.cause || root.dataset.uiMotion === "off" ? "all" : "not all";
    return root.dataset.motion;
  },
};
//: Every script asks this, never `matchMedia`; false until a page has booted.
function reducedMotionWanted() {
  return document.documentElement.dataset.motion === "reduced";
}
//: **A script-run interface animation takes the CSS motion tokens** (DESIGN.md, Motion; the owner, 2026-12-21:
//: "every animation done right ... consistent"): `uiTiming("base")` is `{ duration, easing }` for an arrival or a
//: move (`--motion-base`, `--ease-out`), `uiTiming("exit")` for a leaving (`--motion-fast`, `--ease-in`). The
//: duration is 0 with Interface animations off, as `--ui-*` is, and where less motion is asked for. The scale is read from the root once and kept (it
//: never changes while a page is open), so a call never settles style mid-batch.
function uiTiming(which = "base") {
  if (!uiTiming.scale) {
    const cs = getComputedStyle(document.documentElement);
    const read = (k) => parseFloat(cs.getPropertyValue(`--motion-${k}`)) * 1000;
    const scale = { fast: read("fast"), base: read("base"), slow: read("slow"), out: cs.getPropertyValue("--ease-out").trim(), in: cs.getPropertyValue("--ease-in").trim() };
    if (!(scale.base > 0) || !scale.out) return { duration: 0, easing: "linear" };
    uiTiming.scale = { ...scale, exit: scale.fast };
  }
  const off = document.documentElement.dataset.uiMotion === "off" || reducedMotionWanted();
  return { duration: off ? 0 : uiTiming.scale[which], easing: which === "exit" ? uiTiming.scale.in : uiTiming.scale.out };
}
uiTiming.scale = null;
//: The system's request can change while the page is open; `motionchange` lets
//: settings.js repaint what reads it (the companion, the hints).
MOTION.query.addEventListener?.("change", () => {
  MOTION.apply();
  document.dispatchEvent(new Event("motionchange"));
});

// FOLLOW BEGIN
//: **Colours by the clock or the calendar** (L-ui-modernisation-8501): for each kind, the hour or the month (from 0, in
//: the north) each palette starts at, and what that part is called. Before the first one it is still the last.
const FOLLOWS = {
  day: [[5, "sage", "morning"], [10, "default", "day"], [17, "ember", "evening"], [21, "dusk", "night"]],
  season: [[2, "blossom", "spring"], [5, "ocean", "summer"], [8, "clay", "autumn"], [11, "fjord", "winter"]],
};
function followPalette(kind, now, south) {
  const slots = FOLLOWS[kind];
  if (!slots) return "";
  const at = kind === "day" ? now.getHours() : (now.getMonth() + (south ? 6 : 0)) % 12;
  return (slots.findLast(([from]) => from <= at) || slots[slots.length - 1])[1];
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
// FOLLOW END

//: A flat palette wears `[data-flat]` (solid panes, the flat looks' chrome). The rules of the six in
//: palettes-lazy.css and of your own palette are not boot CSS: they are kept in `lookCss` and adopted here,
//: before first paint; `applyPalette` (ai-tools.js) keeps that copy current.
const LOOK = {
  sheet: null,
  text: null,
  //: Page material's rule as last worn, laid before the first paint (look-reach.js writes it, then empties this sheet).
  lay(css) {
    if (!css) return;
    (LOOK.cloth = new CSSStyleSheet()).replaceSync(css);
    document.adoptedStyleSheets = [...document.adoptedStyleSheets, LOOK.cloth];
  },
  //: The southern half: what the Calendar setting says, else the language and region, kept for the next first paint.
  south() {
    const known = typeof prefsCache === "object" && prefsCache?.locale_reads;
    if (known) {
      const chosen = prefsCache.season_hemisphere;
      const south = chosen === "south" || (chosen !== "north" && known.south);
      prefs.set("follow-south", south ? "1" : "");
    }
    return prefs.get("follow-south", null) === "1";
  },
  //: Not for the first paint, which is before prefs.js: it reads the kept answer itself.
  follow: (kind) => followPalette(kind, new Date(), kind === "season" && LOOK.south()),
  //: Every part starts on a whole hour, so the next look is taken at the next one.
  wait(turn) {
    clearTimeout(LOOK.clock);
    const now = new Date();
    LOOK.clock = setTimeout(turn, (3600 - now.getMinutes() * 60 - now.getSeconds()) * 1000 + 500);
  },
  //: The flat looks' themes, spread into the table below.
  themes: {
    fjord: { palette: "fjord", glass: "off", radius: "10" },
    moss: { palette: "moss", font: "literata", glass: "off", radius: "6", density: "spacious" },
    pine: { palette: "pine", glass: "on", radius: "16" },
    dusk: { palette: "dusk", glass: "on", radius: "14" },
    cocoa: { palette: "cocoa", font: "serif", glass: "off", radius: "12" },
    onyx: { palette: "onyx", glass: "off", radius: "3" },
    blossom: { palette: "blossom", glass: "on", radius: "18", density: "spacious" },
    heather: { palette: "heather", font: "literata", glass: "off", radius: "8" },
    clay: { palette: "clay", font: "serif", glass: "off", radius: "5", density: "spacious" },
    newsprint: { palette: "newsprint", font: "serif", glass: "off", radius: "0", density: "compact" },
    seaglass: { palette: "seaglass", font: "readable", glass: "on", radius: "20" },
    aurora: { palette: "aurora", font: "lexend", glass: "on", radius: "12" },
    //: One look per kind of glass.
    ice: { palette: "ocean", glass: "on", "glass-opacity": "70", "glass-blur": "24", "glass-controls": "on", radius: "16" },
    smoke: { palette: "carbon", glass: "on", "glass-opacity": "100", "glass-blur": "14", "glass-controls": "on", radius: "8" },
    dew: { palette: "sage", glass: "on", "glass-opacity": "5", "glass-blur": "0", "glass-controls": "on", radius: "22" },
    opal: { palette: "plum", glass: "on", "glass-opacity": "35", "glass-blur": "8", "glass-controls": "on", radius: "20" },
  },
  //: Looks whose rules are not boot CSS: the lazy sheet's, and your own.
  lazy: /^(?!(default|parchment|sage|ocean|lagoon|ember|plum|carbon|midnight|rosewood|utilitarian|paper|mono)$)/,
  wear(palette, css) {
    const flat = LOOK.lazy.test(palette) || /^(utilitarian|paper|mono)$/.test(palette);
    const root = document.documentElement.dataset;
    if (flat) root.flat = "";
    else delete root.flat;
    if (palette !== "default") root.palette = palette;
    else delete root.palette;
    if (!css || !css.includes(`="${palette}"]`)) return;
    if (!LOOK.sheet) document.adoptedStyleSheets = [...document.adoptedStyleSheets, (LOOK.sheet = new CSSStyleSheet())];
    //: `turn` is in the key of every colour kept from the page (`currentAccentHex.worn`): your own palette changes under one name.
    if (LOOK.css !== css) LOOK.sheet.replaceSync((LOOK.css = css)), (LOOK.turn = (LOOK.turn || 0) + 1);
  },
  //: The mark in a lazy look (phone-shell.js `emblemArt`): every tone is the accent's own chroma at a mid lightness
  //: near its own, since a turned hue at indigo's saturation read as neon on the greens.
  emblem(accentHex) {
    if (!LOOK.lazy.test(document.documentElement.dataset.palette || "default")) return null;
    const tone = (l, c, turnBy) => `oklch(from ${accentHex} ${l} ${c} calc(h + ${turnBy}))`;
    return {
      stops: [tone("clamp(0.54, l + 0.06, 0.68)", "c", -12), tone("clamp(0.48, l, 0.62)", "c", 0), tone("clamp(0.38, l - 0.08, 0.52)", "c", 18)],
      pearl: tone(0.9, "calc(c * 0.5)", 0),
      shadow: tone(0.22, "calc(c * 0.5)", 0),
    };
  },
  //: A look from `applyPalette`: one whose rules are not kept yet leaves the look showing until they are here
  //: (never a frame of `data-palette` with nothing behind it). Then the rules of a palette that is not boot CSS, the
  //: lazy sheet's or your own made from its seed, kept for the next first paint and worn now.
  async show(id) {
    LOOK.id = id;
    const kept = (id === "own" && LOOK.own?.css(appearancePref("palette-own"))) || prefs.get("lookCss", "");
    if (!LOOK.lazy.test(id)) return LOOK.wear(id, kept);
    if (kept.includes(`="${id}"]`)) LOOK.wear(id, kept);
    let css = "";
    if (id === "own") {
      if (await ensureModule("ownPalette")) css = LOOK.own.css(appearancePref("palette-own"));
    } else {
      LOOK.text ||= fetch(LAZY_MODULES.paletteSheet[0]).then((r) => (r.ok ? r.text() : "")).catch(() => "");
      css = await LOOK.text;
      if (!css) LOOK.text = null;
    }
    if (LOOK.id !== id) return;
    if (!css) {
      if (!kept.includes(`="${id}"]`)) toast("That palette could not load.", true, { action: ["Try again", () => LOOK.show(id)] });
      return;
    }
    if (css !== prefs.get("lookCss", "")) prefs.set("lookCss", css);
    if (css === kept) return;
    LOOK.wear(id, css);
    scheduleThemeArt(), renderBrandLogo(), LOOK.drawn?.();
  },
};

(function () {
  const _r = document.documentElement;
  //: Opened by the desktop loading window (`_handoff_url`, __main__.py): that
  //: window already showed the progress, so the app's own boot splash holds
  //: the same picture with its bar full (owner, 2026-12-13: a second loading
  //: screen "blinks a different aesthetic for a split second").
  if (/[?&]from=loading(?:&|$)/.test(location.search)) {
    _r.dataset.boot = "handoff";
    const url = new URL(location.href);
    url.searchParams.delete("from");
    history.replaceState(history.state, "", url.pathname + url.search + url.hash);
  }
  const THEMES = {
    utilitarian: { palette: "utilitarian", glass: "off", radius: "8" },
    paper: { palette: "paper", glass: "off", radius: "4" },
    mono: { palette: "mono", glass: "off", radius: "2", density: "compact" },
    default: { palette: "default", glass: "on", radius: "14" },
    manuscript: { palette: "parchment", font: "serif", glass: "off", radius: "6", density: "spacious" },
    terminal: { palette: "carbon", font: "mono", glass: "off", radius: "2", density: "compact" },
    study: { palette: "sage", font: "serif", glass: "on", radius: "16" },
    abyss: { palette: "ocean", glass: "on", "glass-blur": "26", radius: "14" },
    ember: { palette: "ember", glass: "on", radius: "12" },
    orchid: { palette: "plum", glass: "on", radius: "18" },
    blueprint: { palette: "ocean", font: "mono", glass: "off", radius: "4", density: "compact" },
    graphite: { palette: "carbon", glass: "off", radius: "4" },
    lagoon: { palette: "lagoon", glass: "on", radius: "14" },
    midnight: { palette: "midnight", glass: "on", radius: "12" },
    rosewood: { palette: "rosewood", font: "serif", glass: "on", radius: "16" },
    ...LOOK.themes,
  };
  // No look chosen means the default look, Quiet utilitarian (settings.js
  // `DEFAULT_THEME_PRESET`); an explicit choice, "default" (Classic)
  // included, is kept.
  const themePreset = localStorage.getItem("themePreset");
  const preset = THEMES[themePreset ?? "utilitarian"] || {};
  const pref = (key, fallback) =>
    localStorage.getItem(key) ?? preset[key] ?? fallback;

  // Simple mode (Settings, General; usage-ledger.js), before first paint so
  // the hidden tabs never flash in.
  if (localStorage.getItem("simpleMode") === "1") _r.dataset.simple = "on";
  const theme = pref("theme", "system");
  if (theme && theme !== "system") _r.dataset.theme = theme;
  // data-mode is the RESOLVED light/dark, which the palettes match on, 
  // under "System" there is no data-theme for CSS to hang off, so without
  // this every palette would paint its light set on a dark desktop until
  // app.js caught up.
  _r.dataset.mode =
    theme === "light" || theme === "dark"
      ? theme
      : window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";

  _r.dataset.pageWash = pref("page-wash", "on");
  const followed = () => followPalette(pref("palette-follow", ""), new Date(), pref("follow-south", "") === "1");
  const palette = () => followed() || (_r.dataset.mode === "dark" && pref("palette-dark", "")) || pref("palette", "default");
  LOOK.wear(palette(), pref("lookCss", ""));
  LOOK.lay(pref("materialCss", ""));
  const accent = pref("accent", "indigo");
  if (accent && accent !== "indigo") _r.dataset.accent = accent;
  //: The opening's hue (settings.js `applyEffectiveAccent`): a picked accent has no rule of its own to paint from yet.
  _r.style.setProperty("--opening-hue", pref("opening-hue", ""));
  if (pref("contrast", "") === "on") _r.dataset.contrast = "on";

  _r.dataset.fontsize = pref("fontsize", "normal");
  _r.dataset.font = pref("font", "system");
  //: **Height-aware density** (WORLD_CLASS_PLAN 22.1 item 2): with no
  //: density chosen, a window 700px tall or less is Compact, the laptop
  //: whose screen was mostly chrome. A choice in Appearance always wins.
  //: Mirrored by `effectiveDensity` in settings.js; keep the two in step.
  _r.dataset.density = localStorage.getItem("density")
    || (window.matchMedia("(max-height: 700px)").matches ? "compact" : pref("density", "comfortable"));
  // Performance mode, mirrored from perfModeOn() in settings.js: "on", or
  // "auto" on a small machine (2 cores or 4 GB or fewer), or the operating
  // system asking for less transparency. It takes the glass and the motion
  // off before first paint so a small laptop never draws the blurred frame
  // it is about to be spared. Keep the three readings in step.
  const perfPref = pref("perf", "auto");
  const small =
    (navigator.deviceMemory && navigator.deviceMemory <= 4) ||
    (navigator.hardwareConcurrency && navigator.hardwareConcurrency <= 2);
  const lessGlass = window.matchMedia("(prefers-reduced-transparency: reduce)").matches;
  const perf = perfPref === "on" || (perfPref === "auto" && (small || lessGlass));
  _r.dataset.perf = perf ? "on" : "off";
  _r.dataset.glass = perf ? "off" : pref("glass", "on");
  _r.dataset.uiMotion = pref("ui-motion", "on");
  MOTION.apply(pref("motion", "follow"), perf);
  _r.dataset.themePreset = themePreset || "";
  _r.style.setProperty("--radius", pref("radius", "14") + "px");
  _r.style.setProperty("--glass-blur", pref("glass-blur", "14") + "px");
  _r.style.setProperty("--bg-art-opacity", Number(pref("bg-intensity", "45")) / 100);
  const page = pref("page-bg", null);
  if (CSS.supports("background", page)) _r.style.setProperty("--page", page);
})();

//: **The app's design** (design/blend/system.md; the owner, 2026-12-27: "Make it the default"): the blended one, unless
//: "now", the one before it, was chosen in Settings, Appearance or by `?design=now`. The choice is kept.
(function () {
  //: Its files are listed on this script's own tag, where the server gives each its own stamp. The small windows (capture,
  //: clip, the companion, offline) list none.
  if (!document.currentScript.dataset.blend) return;
  const asked = /[?&]design=(blend|now)(?:&|$)/.exec(location.search)?.[1];
  //: Kept through `prefs`, which loads at the end of the body; this boot reads the address itself.
  if (asked) document.addEventListener("DOMContentLoaded", () => prefs.set("design", asked), { once: true });
  const kept = localStorage.getItem("design");
  if ((asked || kept) === "now") return;
  //: A browser that has been here before and never chose is told once (blend.js); a new one has nothing to miss.
  if (!asked && !kept && localStorage.length) sessionStorage.setItem("design-new", "1");
  document.documentElement.dataset.design = "blend";
  //: The opening's tiles, put in as each sheet lands: the first picture waits for those, so they are in it. What the
  //: page has not read by then comes when it is read.
  const tiles = () => {
    const art = document.getElementById("open-tiles-art");
    if (art && !document.getElementById("open-tiles")) document.body.prepend(art.content.cloneNode(true));
    for (const at of document.querySelectorAll("#boot-splash:not(:has(> .open-tiles)), #lock-card:not(:has(> .open-tiles))"))
      at.insertAdjacentHTML("afterbegin", '<svg class="open-tiles" aria-hidden="true"><use href="#open-tiles"></use></svg>');
  };
  document.addEventListener("readystatechange", tiles, { once: true });
  for (const src of document.currentScript.dataset.blend.split(" ")) {
    const sheet = /css/.test(src);
    //: The scripts run in this order, and neither they nor the fonts hold the page up.
    document.head.append(Object.assign(document.createElement(sheet ? "link" : "script"), sheet ? { rel: "stylesheet", blocking: "render", href: src, onload: tiles } : { src, async: false }));
  }
})();
