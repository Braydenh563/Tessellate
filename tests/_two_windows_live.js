// Driver for tests/test_two_windows_live.py: two windows of one browser on one notebook. One makes a space private, or
// deletes everything, through the app's own dialogs, while the other holds an open reminder edit and a board change that
// waits for the server.
const { spawn } = require("child_process");
const { playwright, quietFirstRun, fillLock, PW } = require(process.env.SWEEPS + "/lib.js");
const { BASE, PYTHON, PORT, ROOT } = process.env;
let server = null;
async function start() {
  server = spawn(PYTHON, ["-m", "uvicorn", "tessellate.api.app:create_app", "--factory", "--port", PORT], { cwd: ROOT, stdio: "ignore" });
  for (let i = 0; i < 240; i++) {
    if (await fetch(BASE + "/health").then(() => true, () => false)) return;
    await new Promise((r) => setTimeout(r, 250));
  }
  throw new Error("the server did not come up");
}

(async () => {
  const out = { errors: [] };
  await start();
  const browser = await playwright.chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  await quietFirstRun(ctx);
  const inside = async (page) => {
    await page.waitForSelector("#lock-password", { state: "visible", timeout: 8000 }).catch(() => {});
    if (await page.isVisible("#lock-password")) await fillLock(page);
    await page.waitForSelector("#lock-overlay", { state: "hidden", timeout: 30000 });
    await page.waitForFunction(() => spacesCache.length > 0, null, { timeout: 30000 });
    await page.evaluate(() => document.getElementById("onboarding-overlay")?.remove());
  };
  const window_ = async () => {
    const page = await ctx.newPage();
    page.on("pageerror", (e) => out.errors.push(e.message));
    //: Asked after a space is made private, once the day's own backup is there.
    const older = page.locator(".confirm-overlay", { hasText: "Replace older backups?" });
    await page.addLocatorHandler(older, () => older.getByRole("button", { name: "Cancel" }).click());
    await page.goto(BASE, { waitUntil: "domcontentloaded" });
    await inside(page);
    return page;
  };
  const call = (page, path, body = null, space = "default") => page.evaluate(([p, b, s]) => apiJson(p, {
    method: b ? "POST" : "GET", ...(b && { body: JSON.stringify(b) }), headers: { "X-Workspace-ID": s },
  }), [path, body, space]);
  const readable = (page, word) => page.evaluate((w) => [localStorage, sessionStorage].flatMap((store) =>
    Object.keys(store).filter((key) => String(store.getItem(key)).includes(w))), word);
  const type = async (page, id, words) => {
    await page.click('[data-tab="reminders"]');
    await page.evaluate(() => loadReminders());
    const row = `#reminder-groups li[data-id="${id}"]`;
    await page.dblclick(`${row} .reminder-text`);
    await page.fill(`${row} .reminder-edit input >> nth=0`, words);
  };
  const edits = (page, word) => page.evaluate((w) => [...document.querySelectorAll("#reminder-groups input, #reminder-groups textarea")].filter((b) => b.value.includes(w)).length, word);
  const makePrivate = async (page, space) => {
    await page.evaluate((s) => privateSpaces("edit", s), space.id);
    await page.check("#space-edit-private", { force: true });
    await page.click("#space-edit-submit");
    await page.getByRole("button", { name: "Make it private" }).click();
    //: The first private space needs no unlock; with one there, shut, the app asks for the password here.
    await page.waitForFunction((id) => spacesCache.find((s) => s.id === id)?.is_private || document.getElementById("lock-password").checkVisibility(), space.id);
    out.asked = await page.isVisible("#lock-password");
    if (out.asked) {
      await page.fill("#lock-password", PW);
      await page.click("#lock-submit");
    }
    await page.waitForFunction((id) => spacesCache.find((s) => s.id === id)?.is_private, space.id, { timeout: 15000 });
  };

  const one = await window_();
  const spaces = [];
  for (const name of ["Shed", "Attic"]) spaces.push(await call(one, "/spaces", { name }));
  const due_at = "2031-05-01T09:00:00";
  const reminders = [];
  for (const space of spaces) reminders.push(await call(one, "/reminders", { text: "Feed the birds", due_at }, space.id));
  await one.evaluate(() => loadSpaces());

  //: Another window makes the space private while an edit is open in this one.
  await one.evaluate((id) => setActiveSpace(id), spaces[0].id);
  await type(one, reminders[0].id, "OSPREYZQ at the gate");
  out.typed = await edits(one, "OSPREYZQ");
  const two = await window_();
  await makePrivate(two, spaces[0]);
  await one.waitForFunction((id) => spacesCache.find((s) => s.id === id)?.is_private, spaces[0].id, { timeout: 10000 }).then(() => (out.told = true), () => (out.told = false));
  await one.reload({ waitUntil: "domcontentloaded" });
  out.madePrivateElsewhere = await readable(one, "OSPREYZQ");
  await inside(one);
  await one.waitForTimeout(1500);
  out.madePrivateElsewhereAfter = await readable(one, "OSPREYZQ");

  //: The same in one window, a readable copy of the edit already kept.
  await two.evaluate((id) => setActiveSpace(id), spaces[1].id);
  await type(two, reminders[1].id, "KESTRELZQ at the gate");
  await two.evaluate(() => window.dispatchEvent(new Event("pagehide")));
  out.ordinaryKept = await readable(two, "KESTRELZQ");
  await makePrivate(two, spaces[1]);
  await two.waitForTimeout(500);
  out.madePrivateHere = await readable(two, "KESTRELZQ");
  await two.reload({ waitUntil: "domcontentloaded" });
  out.madePrivateHereAfter = await readable(two, "KESTRELZQ");
  await inside(two);

  //: Delete everything in one window, with an edit open in both and a board change of the other waiting.
  for (const page of [one, two]) await page.evaluate(() => setActiveSpace("default"));
  const last = await call(one, "/reminders", { text: "Water the plants", due_at });
  await type(one, last.id, "HERONZQ by the pond");
  await type(two, last.id, "HERONZQ by the lake");
  const box = await call(one, "/whiteboard/objects", { kind: "text", data: { content: "before" }, x: 40, y: 40, width: 160, height: 60 });
  await one.evaluate(() => Promise.all([ensureModule("heldFiles"), ensureModule("boards")]).then(() => initWhiteboard()));
  await one.route("**/whiteboard/objects**", (route) => (route.request().method() === "GET" ? route.continue() : route.abort()));
  await one.evaluate(async (id) => {
    await fetchWhiteboardState();
    const item = wbState.objects.find((o) => o.id === id);
    item.data.content = "EGRETZQ changed";
    await wbSaveObject(item);
    await wbCreateObject("text", { content: "EGRETZQ made" }, 300, 40, 160, 60);
  }, box.id);
  await one.waitForTimeout(800);
  const rows = (page) => page.evaluate(async () => (await ensureModule("heldFiles")) && (await heldFilesKeep.rows.read("board")).length);
  out.waiting = await rows(one);
  const erased = two.waitForResponse((r) => r.url().endsWith("/notebook/erase"), { timeout: 60000 });
  await two.evaluate(() => openSettingsModal("data")); // Import & export
  await two.waitForSelector("#erase-submit", { state: "attached" });
  await two.evaluate((pw) => {
    document.getElementById("erase-word").value = "DELETE";
    document.getElementById("erase-password").value = pw;
    document.getElementById("erase-submit").click();
  }, PW);
  out.erase = (await erased).status();
  await one.unroute("**/whiteboard/objects**");
  await two.waitForTimeout(6000);
  await inside(one);
  await one.evaluate(() => window.wbInstances?.outbox.flush?.());
  await one.waitForTimeout(3000);
  out.board = (await call(two, "/whiteboard/")).objects.length;
  out.rowsAfter = [await rows(one), await rows(two)];
  for (const page of [one, two]) {
    await page.reload({ waitUntil: "domcontentloaded" });
    await inside(page);
  }
  out.heron = [await readable(one, "HERONZQ"), await readable(two, "HERONZQ")];
  console.log(JSON.stringify(out));
  await browser.close();
})().then(() => server.kill("SIGKILL"), (e) => {
  console.error(e);
  server?.kill("SIGKILL");
  process.exit(1);
});
