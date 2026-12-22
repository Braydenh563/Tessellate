// Settings, Packages on what came with the app (LEDGER 2900). Boot a server with
// TESSELLATE_BUNDLED_MODELS set to a folder packaging/fetch_bundled.py filled and
// fastembed importable. The project's answer is a stand-in here (no network).
//   BASE=http://127.0.0.1:8796 node scratchpad/ui-sweeps/bundled-packages.js
const { boot } = require("./lib.js");
const { checker } = require("./wb1005-lib.js");
const { check, summary } = checker();

(async () => {
  for (const width of [1440, 390]) {
    const { browser, page } = await boot({ viewport: { width, height: 900 } });
    let asked = 0;
    let answer = { newer: "", message: "Speech detection, model (Silero VAD) is the newest version the project has published." };
    await page.route("**/extras/*/newer", (route) => {
      if (route.request().method() === "GET") asked += 1;
      route.fulfill({ json: route.request().method() === "GET" ? answer : { started: true, message: "Downloading." } });
    });
    await page.evaluate(() => openSettingsModal("extras"));
    await page.waitForSelector("#extra-row-vad-model", { timeout: 20000 });
    const row = (id) => page.evaluate((key) => {
      const li = document.getElementById(`extra-row-${key}`);
      li.scrollIntoView({ block: "center" });
      return {
        chips: [...li.querySelectorAll(".item-label")].map((c) => c.textContent.trim()),
        meta: li.querySelector(".extras-meta").textContent,
        tick: Boolean(li.querySelector(".extras-pick")),
        install: [...li.querySelectorAll("button")].some((b) => /Install/.test(b.textContent)),
        wide: li.scrollWidth - li.clientWidth,
      };
    }, id);
    for (const id of ["semantic", "vad", "vad-model"]) {
      const seen = await row(id);
      check(`${width} ${id} says it comes with the app`, seen.chips.includes("Comes with the app") && !seen.tick && !seen.install && seen.wide <= 0, seen);
      check(`${width} ${id} gives size and licence`, /version .*(MB|KB) on disk.*(MIT|Apache)/.test(seen.meta) || (id === "vad" && /version .*MIT/.test(seen.meta)), seen.meta);
    }
    check(`${width} opening the screen asks nothing`, asked === 0, asked);
    const menu = async (id, words) => {
      await page.click(`#extra-row-${id} .entry-actions button[aria-haspopup]`);
      await page.waitForTimeout(250);
      const labels = await page.evaluate(() => [...document.querySelectorAll('[role="menu"] [role="menuitem"]')].filter((m) => m.offsetParent).map((m) => m.textContent.trim()));
      if (words) await page.locator('[role="menuitem"]:visible', { hasText: words }).first().click();
      await page.waitForTimeout(500);
      return labels;
    };
    const labels = await menu("semantic", null);
    if (process.env.SHOT) await page.screenshot({ path: `${process.env.SHOT}/packages-${width}.png` });
    check(`${width} the menu`, labels.join("|") === "Turn off|Check for a newer version|Choose another model", labels);
    await page.keyboard.press("Escape");
    await menu("vad-model", "Check for a newer version");
    check(`${width} nothing newer is a notice`, /newest version/.test(await page.textContent("body")) && asked === 1, asked);
    answer = { newer: "model", message: "There is a newer Silero VAD (v6.4, 2027-01-04): 2.2 MB from raw.githubusercontent.com." };
    await menu("vad-model", "Check for a newer version");
    const dialog = await page.evaluate(() => document.querySelector(".confirm-overlay")?.textContent || "");
    check(`${width} a newer one is offered, not fetched`, /There is a newer Silero VAD/.test(dialog) && /Download/.test(dialog), dialog);
    await page.keyboard.press("Escape");
    await page.waitForTimeout(300);
    await menu("vad", "Turn off");
    await page.waitForTimeout(700);
    check(`${width} turned off`, (await row("vad")).chips.includes("Turned off"), await row("vad"));
    await menu("vad", "Turn on");
    await page.waitForTimeout(700);
    check(`${width} and on again`, (await row("vad")).chips.includes("Comes with the app"), await row("vad"));
    await browser.close();
  }
  process.exitCode = summary() ? 0 : 1;
})();
