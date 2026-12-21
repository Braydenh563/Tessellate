// Tasks view measure (owner 2026-12-21): checkbox size, row height, add-flow keystrokes,
// header, at 1280 and 360. THEME=dark for dark. Shots to $SCRATCH/shots.
//   node scratchpad/ui-sweeps/tasksux.js
const { boot } = require("./lib.js");
const SHOTS = (process.env.SCRATCH || ".") + "/shots";
(async () => {
  for (const [W, H] of [[1280, 800], [360, 740]]) {
    const { page, browser } = await boot({ viewport: { width: W, height: H } });
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.evaluate(async () => {
      const headers = { "X-Auth-Token": localStorage.getItem("token") || "", "Content-Type": "application/json" };
      const have = await (await fetch("/note-tasks", { headers })).json();
      if (!have.projects.length) await fetch("/entries", { method: "POST", headers, body: JSON.stringify({ content: "# test proj\n\n- [ ] test\n- [ ] second thing\n- [x] done thing", defer_filing: true }) });
      await switchTab("notes"); showNotesSection("tasks");
    });
    await page.waitForSelector(".task-row", { timeout: 8000 });
    await page.waitForTimeout(500);
    const m = await page.evaluate(() => {
      const r = (el) => el && (({ width, height }) => ({ w: Math.round(width), h: Math.round(height) }))(el.getBoundingClientRect());
      const cs = (el, p) => el && getComputedStyle(el)[p];
      const row = document.querySelector(".task-row"), box = row.querySelector("input[type=checkbox]");
      return { box: r(box), boxBg: cs(box, "backgroundColor"), row: r(row), bar: r(document.querySelector(".goal-bar")), title: r(document.querySelector(".goal-title")),
        titleDeco: cs(document.querySelector(".task-project-open"), "textDecorationLine"), add: r(document.querySelector(".goal-add input, .task-add input")),
        kebabOpacity: cs(row.querySelector(".kebab, [aria-label^='Menu']"), "opacity"), newTask: !!document.querySelector("#tasks-new-task") };
    });
    console.log(W, JSON.stringify(m), "errors", errors.length);
    await page.screenshot({ path: `${SHOTS}/tasks-${W}-${process.env.THEME || "light"}.png` });
    await browser.close();
  }
})();
