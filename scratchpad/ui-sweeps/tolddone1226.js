// tolddone1226.js: "I called the vet" in Chat with no model: the offer's button ticks the job in every place, and the
// answer's own Undo opens all of it again (L-chat-7963). Box, promise, reminder and the insight's plan are read back.
//   SCRATCH=<dir> BASE=http://127.0.0.1:8781 node scratchpad/ui-sweeps/tolddone1226.js
const { boot } = require("./lib.js");
(async () => {
  const got = await boot({ viewport: { width: 1280, height: 860 } });
  const page = got.page || got;
  const bad = [];
  const say = (name, ok, detail) => { console.log(ok ? "ok  " : "FAIL", name, detail ?? ""); if (!ok) bad.push(name); };
  const made = await page.evaluate(async () => {
    const post = (path, body) => apiJson(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const tag = Date.now().toString(36).replace(/\d/g, "x");
    const box = await post("/entries", { content: `I promised Lena I'd return the ${tag} ladder.\n\n- [ ] return the ${tag} ladder to Lena` });
    const due = new Date(Date.now() + 9e8).toISOString();
    const reminder = await post("/reminders", { text: `return the ${tag} ladder to Lena`, due_at: due, entry_id: box.id });
    const plan = await post("/entries", { content: `I want to repaint the ${tag} shed this summer.` });
    return { tag, box: box.id, reminder: reminder.id, plan: plan.id };
  });
  const state = () => page.evaluate(async (m) => {
    const note = await apiJson(`/entries/${m.box}`);
    const all = JSON.stringify(await apiJson("/promises"));
    const now = await apiJson(`/reminders/now?ids=${m.reminder}`);
    return { box: /\[x\]/.test(note.content), reminder: JSON.stringify(now), promises: all.length, done: (all.match(/"state":\s*"done"/g) || []).length };
  }, made);
  await page.evaluate(() => switchTab("chat"));
  await page.waitForSelector("#chat-input");
  await page.waitForTimeout(800);
  const answers = () => page.evaluate(() => [...document.querySelectorAll("#chat-messages .msg, #chat-messages [class*=bubble]")].map((n) => n.innerText).slice(-1)[0] || document.querySelector("#tab-chat").innerText.slice(-600));
  const ask = async (words) => { await page.fill("#chat-input", words); await page.keyboard.press("Enter"); await page.waitForTimeout(3500); };
  const press = async (name) => {
    const b = page.locator("#tab-chat").locator("button:visible, [role=button]:visible", { hasText: name }).last();
    const seen = await b.waitFor({ timeout: 8000 }).then(() => true, () => false);
    if (seen) { await b.click(); await page.waitForTimeout(3000); }
    return seen;
  };
  const before = await state();
  for (const [words, read] of [[`I returned the ${made.tag} ladder to Lena`, state], [`I repainted the ${made.tag} shed`, () => page.evaluate(async (m) => JSON.stringify(await apiJson(`/entries/${m.plan}`)), made)]]) {
    const was = JSON.stringify(await read());
    await ask(words);
    say(`"${words}" offers`, /Mark it done\?/.test(await answers()), (await answers()).slice(0, 200));
    say("nothing ticked before the yes", JSON.stringify(await read()) === was);
    say("the button is there", await press("Mark it done"));
    const now = JSON.stringify(await read());
    console.log("     after the yes:", now.slice(0, 260), "|", (await answers()).slice(0, 160));
    if (process.env.SHOT) await page.screenshot({ path: `${process.env.SHOT}-${bad.length}-${words.length}.png` });
    say("Undo is there", await press("Undo"));
    say("everything is as it was", JSON.stringify(await read()) === was, JSON.stringify(await read()).slice(0, 260));
  }
  console.log(JSON.stringify(before));
  process.exit(bad.length ? 1 : 0);
})();
