// L-mindmap-2130: typing on a selected topic opens it in edit (no tool shortcut, no lost text).
//   BASE=http://127.0.0.1:8781 node scratchpad/ui-sweeps/mapkeytype.js
const { openBoard, checker } = require("./wb1005-lib.js");
const { check, summary } = checker();
(async () => {
  const { browser, page, board } = await openBoard({ title: "mapkeytype", type: "map" });
  await page.waitForTimeout(800);
  const type = (t) => page.keyboard.type(t, { delay: 30 });
  await page.keyboard.type("Root", { delay: 30 });
  await page.keyboard.press("Enter"); await page.waitForTimeout(500);
  await page.keyboard.press("Tab"); await page.waitForTimeout(600);
  await type("Child A");
  await page.keyboard.press("Enter"); await page.waitForTimeout(3000); // commit; selected, typeahead long gone
  const tool0 = await page.evaluate(() => window.wbTool || document.querySelector('[aria-pressed="true"][data-tool]')?.dataset.tool);
  await type("Child B");
  await page.waitForTimeout(400);
  await page.keyboard.press("Enter"); await page.waitForTimeout(800);
  const state = await page.evaluate(async (id) => (await apiJson(`/whiteboard/boards/${id}`)).objects?.map((o) => o.data?.content) , board.id).catch(() => null);
  const tool1 = await page.evaluate(() => window.wbTool || document.querySelector('[aria-pressed="true"][data-tool]')?.dataset.tool);
  const texts = await page.evaluate(() => [...document.querySelectorAll(".wb-map-text")].map((e) => e.textContent.trim()));
  console.log(JSON.stringify({ tool0, tool1, texts, state }));
  check("Child B text kept", texts.some((t) => t.includes("Child B")) || texts.some((t) => t === "Child B"), texts);
  check("tool unchanged", tool0 === tool1, [tool0, tool1]);
  await browser.close();
  process.exit(summary() ? 0 : 1);
})();
