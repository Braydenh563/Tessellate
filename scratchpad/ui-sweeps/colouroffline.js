// Looks when a file does not come, a tab's accent in a shared look, and a gradient page (L-ui-modernisation-8501).
// usage: BASE=http://127.0.0.1:8781 node colouroffline.js
const lib = require("./lib.js");
(async () => {
  const { browser, page, ctx } = await lib.boot({ serviceWorkers: "block" });
  const errs = [];
  page.on("pageerror", (e) => errs.push(String(e).slice(0, 160)));
  let bad = 0;
  const ok = (name, pass, more = "") => { if (!pass) bad += 1; console.log(pass ? "ok  " : "FAIL", name, more); };
  const wait = (ms) => page.waitForTimeout(ms);
  const toasts = () => page.evaluate(() => { const box = [...document.querySelectorAll("#toast-box .toast")]; const said = box.map((t) => t.textContent.slice(0, 90)).join(" | "); box.forEach((t) => t.remove()); return said; });
  const worn = () => page.evaluate(() => document.documentElement.dataset.palette);
  const choose = (name) => page.evaluate((n) => [...document.querySelectorAll("#palette-grid button")].find((b) => b.textContent.startsWith(n)).click(), name);
  //: A look an earlier run left would have loaded its file before it is blocked.
  const plain = () => page.evaluate(() => { for (const k of LOOK_KEYS) prefs.remove(k); prefs.remove("themePreset"); });
  await plain(); await wait(2500);
  await ctx.route((u) => /colour-picker|palettes-lazy|own-palette/.test(u.pathname), (r) => r.abort("failed"));
  await page.reload({ waitUntil: "domcontentloaded" }); await wait(6000);
  await page.evaluate(() => openSettingsModal("appearance"));
  await wait(2000);
  await page.evaluate(() => document.querySelectorAll("#settings-appearance details").forEach((d) => (d.open = true)));
  await toasts();
  await choose("Fjord"); await wait(1500);
  const said = await toasts();
  ok("a palette that did not load says so", said.includes("could not load"), said);
  await page.evaluate(() => $("harmony-apply").click());
  const own = await page.waitForFunction(() => document.querySelector("#toast-box")?.textContent.includes("Your own palette could not load"), null, { timeout: 8000 }).then(() => true, () => false);
  ok("so does your own", own, await toasts());
  await page.locator("#accent-custom").scrollIntoViewIfNeeded();
  await page.click("#accent-custom", { force: true }); await wait(800);
  await ctx.unrouteAll();
  await choose("Heather"); await wait(1500);
  ok("the next palette is worn once the file is there", (await worn()) === "heather", await worn());
  await page.evaluate(() => $("harmony-apply").click()); await wait(1500);
  ok("your own is applied by the same press", (await worn()) === "own", await worn());
  await page.click("#accent-custom", { force: true }); await wait(1500);
  ok("the field opens the app's picker again", await page.evaluate(() => Boolean(document.querySelector(".colour-picker:not(.hidden)"))));
  await page.evaluate(() => closeActionMenus());
  await page.evaluate(() => settingsLook.lookFile.importNow({ kind: "tessellate-look", version: 1, values: { "page-bg": "linear-gradient(135deg, #ffeedd, #ddeeff)", "accent-tabs": '{"notes":"#7a3fb0"}' } }));
  await wait(1200);
  const kept = () => page.evaluate(() => [getComputedStyle(document.documentElement).getPropertyValue("--page").trim().slice(0, 15), localStorage.getItem("page-bg")?.slice(0, 15), localStorage.getItem("accent-tabs")].join(" "));
  const now = await kept();
  await page.reload({ waitUntil: "domcontentloaded" }); await wait(6000);
  ok("a gradient page and a tab's accent stay across a reload", now === (await kept()) && now.startsWith("linear-gradient") && now.includes("notes"), now);
  //: A look whose rules are not here yet keeps the one showing until they are: never `data-palette` with no rules.
  for (const id of ["own", "fjord"]) {
    const got = await page.evaluate(async (id) => {
      applyPalette("sage", false);
      prefs.remove("lookCss");
      LOOK.text = null;
      if (id === "own") prefs.set("palette-own", "#2f6b4f/monochromatic");
      const root = document.documentElement;
      const seen = [];
      const watch = new MutationObserver(() => seen.push([root.dataset.palette, prefs.get("lookCss", "").includes(`="${root.dataset.palette}"]`)]));
      watch.observe(root, { attributes: true, attributeFilter: ["data-palette"] });
      applyPalette(id, false);
      const first = root.dataset.palette;
      for (let i = 0; i < 100 && root.dataset.palette !== id; i++) await new Promise((r) => setTimeout(r, 50));
      watch.disconnect();
      return { first, last: root.dataset.palette, bare: seen.filter(([p, ruled]) => p === id && !ruled).length };
    }, id);
    const came = got.first === "sage" && got.last === id && !got.bare;
    ok(`${id} arrives without a frame that has no rules`, came, came ? "" : JSON.stringify(got));
  }
  ok("no page errors", !errs.length, errs.join(" ; "));
  await plain(); await wait(2500);
  await browser.close();
  process.exit(bad ? 1 : 0);
})();
