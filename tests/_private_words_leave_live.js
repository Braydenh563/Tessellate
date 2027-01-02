// Driver for tests/test_private_words_leave_live.py: what was typed or asked in a private space, after a switch to an
// ordinary one with the server dead, and after the app was started and unlocked again with the private spaces shut.
const { spawn } = require("child_process");
const BASE = process.env.BASE;
//: Every box the lock knows of, from the app's own list.
const VAULT = require("fs").readFileSync(process.env.ROOT + "/frontend/js/vault-unlock.js", "utf8");
const TYPED_IDS = [.../const TYPED_IDS = \[([^\]]*)\]/.exec(VAULT)[1].matchAll(/"([\w-]+)"/g)].map((one) => one[1]);
const { boot, fillLock, PW } = require(process.env.SWEEPS + "/lib.js");

let server = null;
const start = async () => {
  server = spawn(process.env.PYTHON, ["-m", "uvicorn", "tessellate.api.app:create_app", "--factory", "--port", process.env.PORT], {
    cwd: process.env.ROOT, stdio: "ignore",
  });
  for (let i = 0; i < 120; i++) {
    try {
      await fetch(BASE + "/health");
      return;
    } catch {
      await new Promise((r) => setTimeout(r, 500));
    }
  }
  throw new Error("the server did not come up");
};
const stop = async () => {
  const gone = new Promise((r) => server.once("exit", r));
  server.kill("SIGKILL");
  await gone;
};

(async () => {
  const out = {};
  await start();
  const { page, browser } = await boot({ viewport: { width: 1440, height: 900 } });
  const wait = (ms) => page.waitForTimeout(ms);
  const shed = await page.evaluate(async (pw) => {
    const { id } = await apiJson("/spaces", { method: "POST", body: JSON.stringify({ name: "Shed", is_private: true }) });
    await Promise.all([ensureModule("heldFiles"), ensureModule("chatTurn")]);
    await loadSpaces();
    await apiJson("/private-spaces/unlock", { method: "POST", body: JSON.stringify({ secret: pw }) });
    document.dispatchEvent(new CustomEvent("private-spaces-open"));
    await setActiveSpace(id);
    return id;
  }, PW);
  //: Every page built, so each has its boxes.
  for (const tab of ["chat", "reminders", "graph", "documents", "library", "timeline", "notes", "chat"]) {
    await page.click(`[data-tab="${tab}"]`).catch(() => {});
    await wait(500);
  }
  await stop();
  await page.fill("#chat-input", "SECRETZQ asked");
  await page.press("#chat-input", "Enter");
  await page.waitForSelector("#chat-messages [data-unsaved]", { state: "attached", timeout: 30000 });
  out.typed = await page.evaluate((ids) => ids.filter((id) => {
    const box = document.getElementById(id);
    if (!box) return false;
    box.value = `SECRETZQ ${id}`;
    box.dispatchEvent(new Event("input", { bubbles: true }));
    return true;
  }), TYPED_IDS);
  await wait(700);
  const stored = () => page.evaluate(() => [localStorage, sessionStorage].flatMap((store) => Object.keys(store).filter((key) => String(store.getItem(key)).includes("SECRETZQ"))));
  out.readable = await stored();
  await page.evaluate(() => setActiveSpace("default"));
  await wait(1200);
  const shown = () => page.evaluate(() => [
    ...[...document.querySelectorAll("input, textarea")].filter((box) => box.value.includes("SECRETZQ")).map((box) => box.id || box.className),
    ...[...document.querySelectorAll("[id]")].filter((el) => !el.children.length && el.textContent.includes("SECRETZQ")).map((el) => `text ${el.id}`),
    ...(document.getElementById("chat-messages").textContent.includes("SECRETZQ") ? ["chat-messages"] : []),
  ]);
  out.left = await shown();
  out.readableAfter = await stored();
  await start();
  for (let i = 0; i < 40 && !(await page.locator("#lock-password").isVisible().catch(() => false)); i++) await wait(500);
  await fillLock(page).catch((e) => (out.lock = e.message));
  await wait(2500);
  out.space = await page.evaluate(() => activeSpaceId());
  await page.click('[data-tab="chat"]').catch(() => {});
  await wait(1200);
  out.unlocked = await shown();
  await page.evaluate(async ([pw, id]) => {
    await apiJson("/private-spaces/unlock", { method: "POST", body: JSON.stringify({ secret: pw }) });
    document.dispatchEvent(new CustomEvent("private-spaces-open"));
    await setActiveSpace(id);
  }, [PW, shed]);
  await page.waitForFunction(() => document.getElementById("question").value, null, { timeout: 15000 }).catch(() => {});
  await wait(500);
  out.back = await shown();
  out.chat = await page.evaluate(() => document.getElementById("chat-input").value);
  console.log(JSON.stringify(out));
  await browser.close();
  server.kill("SIGKILL");
})().catch((e) => {
  console.error(e.stack || e);
  server?.kill("SIGKILL");
  process.exit(1);
});
