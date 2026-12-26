// What the 2026-12-26 speed pass must not lose: a hovered row eases at rest and shows at once in a scroll; Back to top
// hides under an open status panel; a document's download, Find count, callout hint and spelling menu still work.
//   BASE=http://127.0.0.1:8791 node scratchpad/ui-sweeps/speedkeeps.js
const { boot } = require("./lib.js");
(async () => {
  const { page, browser } = await boot({ width: 1366, height: 768 });
  const say = (name, ok, more = "") => { console.log(`${ok ? "ok  " : "FAIL"} ${name} ${more}`); if (!ok) process.exitCode = 1; };
  const LIST = "#entry-list > li, .library-card, .doc-list-item";
  await page.evaluate((sel) => { window.__ran = []; document.addEventListener("transitionrun", (e) => { if (e.target.matches?.(sel)) __ran.push(e.target.getAnimations().filter((a) => a instanceof CSSTransition && a.playState !== "finished").length); }); }, LIST);
  //: A note card has no look of its own under the pointer; a Library card has.
  await page.click("#tab-btn-library"); await page.waitForTimeout(2500);
  const card = page.locator(".library-card, .doc-list-item").filter({ visible: true }).first();
  const box = await card.boundingBox();
  await page.evaluate(() => __ran.splice(0));
  await page.mouse.move(box.x + 20, box.y + 20); await page.waitForTimeout(400);
  const rest = await page.evaluate(() => __ran.splice(0));
  say("hover eases at rest", rest.some((n) => n > 0), JSON.stringify(rest));
  for (let i = 0; i < 12; i++) { await page.mouse.wheel(0, 120); await page.waitForTimeout(40); }
  const moving = await page.evaluate(() => __ran.splice(0));
  say("rows passed by a scroll do not", moving.length > 0 && moving.every((n) => n === 0), JSON.stringify(moving));
  await page.evaluate(() => switchTab("notes"));
  await page.waitForSelector("#entry-list > li:nth-child(6)");
  await page.mouse.move(600, 400); for (let i = 0; i < 12; i++) { await page.mouse.wheel(0, 120); await page.waitForTimeout(40); }
  await page.waitForTimeout(500);
  const top = () => page.evaluate(() => { const b = document.querySelector(".scroll-home > .scroll-top"); return b && getComputedStyle(b).visibility; });
  const before = await top();
  const press = () => page.evaluate(() => { const all = [...document.querySelectorAll("#status-bar [aria-expanded]")]; const b = all.find((x) => x.getAttribute("aria-expanded") === "true") || all.find((x) => x.checkVisibility()); b.click(); return b.id || b.className; });
  const which = await press();
  await page.waitForTimeout(400);
  const open = await top();
  await press(); await page.waitForTimeout(400);
  say("Back to top hides under a status panel", before === "visible" && open === "hidden" && (await top()) === "visible", `${before} ${open} ${await top()} ${which}`);
  const id = await page.evaluate(async () => { const d = await apiJson("/documents", { method: "POST", body: JSON.stringify({ title: "Speed keeps", content: "The cat sat. A cat and a cat.\n\n> [!note]\n> \n\nAn orchrad is here.\n" }) }); switchTab("documents"); openDocument(d.id); return d.id; });
  await page.waitForSelector("#doc-editor .cm-content"); await page.waitForTimeout(2500);
  await page.click("#doc-editor .cm-content"); await page.keyboard.press("Control+f"); await page.keyboard.type("cat"); await page.waitForTimeout(400);
  const count = () => page.evaluate(() => [...document.querySelectorAll(".cm-search [role=status], .cm-search .cm-search-count, .cm-search output")].map((e) => e.textContent).join());
  const first = await count(); await page.keyboard.press("Enter"); await page.waitForTimeout(200); const second = await count();
  say("Find counts and moves", /of 3|3 match/.test(first) && /of 3/.test(second) && first !== second, `${first} | ${second}`);
  await page.keyboard.press("Escape");
  say("an empty callout says what goes in it", await page.evaluate(() => /Write the note/.test(document.querySelector("#doc-editor .cm-content").textContent)));
  const guess = await page.evaluate(() => (typeof docSpellGuesses === "function" ? docSpellGuesses("orchrad") : null));
  if (guess) say("spelling guesses", guess[0] === "orchard", JSON.stringify(guess));
  const [saved] = await Promise.all([page.waitForEvent("download", { timeout: 8000 }).catch(() => null), page.evaluate(() => downloadFromApi(`/documents/${currentDoc.id}/export.md`, "x.md"))]);
  say("a download keeps the server's name", saved?.suggestedFilename() === "Speed-keeps.md" || /speed.keeps/i.test(saved?.suggestedFilename() || ""), saved?.suggestedFilename());
  const [own] = await Promise.all([page.waitForEvent("download", { timeout: 8000 }).catch(() => null), page.evaluate(() => typeof docExportVia === "function" ? docExportVia("md") : downloadDocumentExport?.("export.md", "document.md"))]).catch((e) => [String(e)]);
  console.log("     document export:", own?.suggestedFilename?.() || own);
  await page.evaluate((d) => api(`/documents/${d}`, { method: "DELETE" }), id);
  await browser.close();
})();
