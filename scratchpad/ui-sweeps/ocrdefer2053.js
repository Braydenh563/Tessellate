// L-ui-modernisation-2053: each OCR entry point still works on first use after the six
// library-ocr files became the `libraryOcr` bundle. One fresh page per entry point.
//   BASE=http://127.0.0.1:8781 node scratchpad/ui-sweeps/ocrdefer2053.js
const { boot } = require("./lib.js");
const NAMES = ["openOcrWorkspace", "openPageReader", "ocrLoadPage", "ocrOfferBinUndo", "ocrBinField", "ocrCleanLoops", "analyseMediaRow"];
const DEFERRED = ["regions", "pages", "workspace", "readers", "tools", "edit"];
let failures = 0;
const check = (label, ok, detail) => { if (!ok) failures += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${label}${detail ? "  " + detail : ""}`); };
const loaded = (page) => page.evaluate((d) => {
  const urls = performance.getEntriesByType("resource").map((e) => e.name);
  return d.filter((n) => urls.some((u) => u.includes(`library-ocr-${n}.js`)));
}, DEFERRED);

async function upload(page) {
  return page.evaluate(async () => {
    const c = document.createElement("canvas"); c.width = 300; c.height = 120;
    const g = c.getContext("2d"); g.fillStyle = "#fff"; g.fillRect(0, 0, 300, 120); g.fillStyle = "#000"; g.font = "28px Arial"; g.fillText("Hello reader", 20, 70);
    const blob = await new Promise((r) => c.toBlob(r, "image/png"));
    const fd = new FormData(); fd.append("file", new File([blob], "ocrdefer.png", { type: "image/png" }));
    const r = await fetch("/media/upload", { method: "POST", body: fd, headers: { "X-Auth-Token": authToken(), "X-Workspace-ID": activeSpaceId() } });
    const m = await r.json();
    return apiJson(`/media/meta/${encodeURIComponent(m.url.split("/").pop())}`);
  });
}

(async () => {
  let row;
  {
    const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
    row = await upload(page); await browser.close();
  }
  for (const name of NAMES) {
    const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.waitForTimeout(500);
    const before = await page.evaluate((n) => ({ fn: typeof window[n], standIn: String(window[n]).includes("ensureModule") }), name);
    check(`${name}: stand-in before load`, before.fn === "function" && before.standIn);
    check(`${name}: no deferred file fetched at boot`, (await loaded(page)).length === 0, JSON.stringify(await loaded(page)));
    await page.evaluate(async ({ n, row }) => {
      const r = { ...row, _isImage: true };
      const args = { openOcrWorkspace: [r, [r]], openPageReader: [], ocrLoadPage: [r, 0], ocrOfferBinUndo: [r, "x", "x", 0, async () => 0], ocrBinField: [r, "ocr"], ocrCleanLoops: [r], analyseMediaRow: [r, "caption", {}] }[n];
      try { await window[n](...args); } catch (e) { window.__err = String(e); }
    }, { n: name, row });
    await page.waitForTimeout(1500);
    const after = await page.evaluate((n) => ({ standIn: String(window[n]).includes("ensureModule"), open: !!document.querySelector("#ocr-workspace:not(.hidden)"), err: window.__err || "" }), name);
    check(`${name}: six files fetched on first use`, (await loaded(page)).length === 6, JSON.stringify(await loaded(page)));
    check(`${name}: real function replaced the stand-in`, !after.standIn);
    if (name === "openOcrWorkspace") check("openOcrWorkspace: reader is visible", after.open);
    check(`${name}: no page error`, !errors.length, errors.join(" | ") + after.err);
    await browser.close();
  }
  // The list: tile OCR controls draw from library-ocr-reads.js with no deferred file, and Read this opens the reader.
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
  const errors = []; page.on("pageerror", (e) => errors.push(e.message));
  await page.evaluate(() => { location.hash = "#/library"; });
  await page.waitForTimeout(2500);
  const tile = await page.evaluate(() => ({ tiles: document.querySelectorAll(".library-image").length, steps: typeof ocrTileSteps === "object" && typeof ocrTileSteps.ocrField === "function" && typeof ocrTileSteps.ocrWire !== "undefined" || (typeof ocrTileSteps === "object" && Object.keys(ocrTileSteps).length > 0), badge: typeof mediaReadingBadge === "function" && !!mediaReadingBadge({}).className, selection: libraryMediaSelection instanceof Map }));
  check("Library list drew a tile and the OCR tile steps are defined", tile.tiles > 0 && tile.steps && tile.badge && tile.selection, JSON.stringify(tile));
  check("Library list fetched no deferred OCR file", (await loaded(page)).length === 0, JSON.stringify(await loaded(page)));
  await page.evaluate(() => openOcrWorkspace({ ...libraryImagesCache?.[0], _isImage: true }, libraryImagesCache || []));
  await page.waitForTimeout(2000);
  check("openOcrWorkspace from the list opens the reader", await page.evaluate(() => !!document.querySelector("#ocr-workspace:not(.hidden)")) && (await loaded(page)).length === 6);
  check("Library: no page error", !errors.length, errors.join(" | "));
  await browser.close();
  console.log(failures ? `${failures} FAILED` : "all passed"); process.exit(failures ? 1 : 0);
})();
