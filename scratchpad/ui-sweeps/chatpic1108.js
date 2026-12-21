// L-chat-1108: a chat picture is private until filed; the lightbox menu files it (and Undo).
//   BASE=http://127.0.0.1:8791 SCRATCH=/tmp/mm-c1108 PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers node scratchpad/ui-sweeps/chatpic1108.js
const { boot } = require("./lib.js");
const PNG = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==";
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1300, height: 800 } });
  const out = {};
  await page.waitForTimeout(1500);
  out.listedBefore = await page.evaluate(async (b64) => {
    const bin = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
    const form = new FormData();
    form.append("file", new File([bin], "chatpic.png", { type: "image/png" }));
    form.append("pasted", "true");
    const up = await apiJson("/media/upload", { method: "POST", headers: authHeaders(), body: form });
    window.__up = up;
    const list = JSON.stringify(await apiJson("/media"));
    return { id: up.id, boardOnly: up.board_only, inLibrary: list.includes(up.filename || up.url.split("/").pop()) };
  }, PNG);
  await page.evaluate(() => openLightbox([{ id: __up.id, private: true, filename: "chatpic.png", getUrl: () => mediaSrc(__up.url), caption: "", text: "" }], 0));
  await page.waitForSelector(".lightbox", { timeout: 5000 });
  await page.waitForTimeout(400);
  const opener = page.locator('.lightbox button[aria-label="More actions for this image"]').first();
  out.openerCount = await opener.count();
  await opener.click();
  await page.waitForTimeout(200);
  const rows = await page.locator('.kebab-menu [role="menuitem"], .lightbox [role="menuitem"]').allInnerTexts();
  out.rows = rows.map((r) => r.trim());
  await page.getByText("Add to the image library").first().click();
  await page.waitForTimeout(800);
  out.listedAfter = await page.evaluate(async () => JSON.stringify(await apiJson("/media")).includes(__up.url.split("/").pop()));
  out.toast = await page.evaluate(() => document.body.innerText.includes("Added a picture to the Library") || document.body.innerText.includes("Added to your Library"));
  console.log(JSON.stringify(out, null, 1));
  await browser.close();
})();
