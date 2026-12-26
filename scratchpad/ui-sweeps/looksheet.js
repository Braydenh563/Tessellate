// One picture of every look, light beside dark, for a person to judge. The picture goes where you say, never in the repo.
// usage: BASE=http://127.0.0.1:8781 node looksheet.js <out.png> [notes|dashboard] [fjord,cocoa,...]   (default: Notes, every look)
const lib = require("./lib.js");
const [out, tab = "notes", only] = process.argv.slice(2);
(async () => {
  if (!out) throw new Error("say where the picture goes");
  const { browser, page, ctx } = await lib.boot({ viewport: { width: 1440, height: 900 }, reducedMotion: "reduce" });
  await page.waitForFunction(() => typeof prefsCache !== "undefined" && Boolean(prefsCache), null, { timeout: 30000 });
  await page.evaluate(() => ensureModule("settingsControls"));
  const looks = (await page.evaluate(() => PALETTES.map((p) => [p.id, p.label || p.name || p.id]))).filter(([id]) => !only || only.split(",").includes(id));
  const cells = [];
  for (const mode of ["light", "dark"]) {
    for (const [id, label] of looks) {
      await page.evaluate(({ id, mode, tab }) => {
        settingsLook.quiet = Date.now() + 60000;
        for (const key of LOOK_KEYS) prefs.remove(key);
        applyThemeChoice(mode);
        const theme = Object.keys(THEME_PRESETS).find((name) => THEME_PRESETS[name].values.palette === id);
        applyThemePreset(theme || "default", true);
        if (!theme) applyPalette(id);
        applyAppearance();
        switchTab(tab);
      }, { id, mode, tab });
      await page.waitForTimeout(900);
      await page.evaluate(() => document.querySelectorAll(".toast").forEach((t) => t.remove()));
      const worn = await page.evaluate(() => document.documentElement.dataset.palette || "default");
      if (worn !== id) console.log("NOT WORN", id, mode, worn);
      cells.push({ id, mode, label, shot: (await page.screenshot({ type: "jpeg", quality: 85 })).toString("base64") });
    }
  }
  await page.evaluate(() => { for (const key of LOOK_KEYS) prefs.remove(key); prefs.remove("themePreset"); });
  await page.waitForTimeout(2500);
  const sheet = await ctx.newPage();
  await sheet.setViewportSize({ width: 1500, height: 900 });
  const cell = (id, mode) => { const c = cells.find((x) => x.id === id && x.mode === mode); return `<figure><figcaption>${c.label}, ${mode}</figcaption><img src="data:image/jpeg;base64,${c.shot}"></figure>`; };
  await sheet.setContent(`<style>body{margin:12px;font:600 16px sans-serif;display:grid;grid-template-columns:1fr 1fr;gap:12px}figure{margin:0}img{width:100%}</style>${looks.map(([id]) => cell(id, "light") + cell(id, "dark")).join("")}`);
  await sheet.waitForTimeout(800);
  await sheet.screenshot({ path: out, fullPage: true });
  console.log(`${looks.length} looks in ${out}`);
  await browser.close();
})().catch((error) => { console.error(error.message); process.exit(1); });
