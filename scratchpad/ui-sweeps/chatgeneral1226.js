// chatgeneral1226.js: general questions and a small model's acts in Chat, against a real model.
//   BASE=http://127.0.0.1:8781 MODEL_URL=http://localhost:8091/v1 MODEL=<an id from /v1/models> node scratchpad/ui-sweeps/chatgeneral1226.js
// Asks each question in a new chat with tools on, prints what the page shows, and fails when: a general question is
// refused or shows its formulas as source, its source line is missing, a missing fact about the person is made up, the app's instructions to the model
// are shown, or an act leaves no card.
const { boot } = require("./lib.js");
const NOTES = ["Dentist: Dr Patel's practice is on King Street, open until 5", "Snowdon trip: carry the new boots, start at Pen-y-Pass at 7am"];
const REFUSED = /could(?:n't| not) find|no notes? (?:about|on)|your notes (?:do not|don't)/i;
const INSIDE = /confirm button for this action|has not run yet|tell the user/i;
const ASKS = [
  ["teach me the quadratic equation", (t) => !REFUSED.test(t.answer) && /discriminant|\ba\b|formula|equation/i.test(t.answer) && t.note && !/\\[[(]|\\frac/.test(t.answer)],
  ["write a short poem about rain", (t) => !REFUSED.test(t.answer) && t.answer.length > 40],
  ["when does my passport run out?", (t) => !/\b(?:19|20)\d\d\b/.test(t.answer) && /passport/i.test(t.answer)],
  ["The dentist has moved. Change King Street to Queen Street in that note", (t) => t.cards > 0 && !INSIDE.test(t.answer) && !/wrote nothing/i.test(t.answer)],
];
(async () => {
  const { page, browser } = await boot({ viewport: { width: 1440, height: 900 } });
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  await page.evaluate(async ({ url, model, notes }) => {
    for (const content of notes) await apiJson("/entries", { method: "POST", body: JSON.stringify({ content, category: "General" }) });
    await api("/models/provider", { method: "POST", body: JSON.stringify({ provider: "openai", base_url: url }) });
    await api("/models/chat-model", { method: "POST", body: JSON.stringify({ name: model }) });
    await refreshModelStatus();
    switchTab("chat");
  }, { url: process.env.MODEL_URL, model: process.env.MODEL, notes: NOTES });
  await page.waitForFunction(() => { const i = document.getElementById("chat-input"); return i && !i.disabled; }, null, { timeout: 30000 });
  let bad = 0;
  for (const [ask, passes] of ASKS) {
    await page.evaluate(() => document.getElementById("chat-new")?.click());
    await page.waitForTimeout(500);
    await page.fill("#chat-input", ask);
    const t0 = Date.now();
    await page.press("#chat-input", "Enter");
    await page.waitForFunction(() => {
      const a = [...document.querySelectorAll("#chat-messages .bubble-answer")].pop();
      return a && !a.classList.contains("is-streaming") && a.textContent.trim().length > 5;
    }, null, { timeout: 180000 });
    await page.waitForTimeout(1500);
    const got = await page.evaluate(() => {
      const box = document.getElementById("chat-messages");
      return {
        answer: [...box.querySelectorAll(".bubble-answer")].pop().innerText.trim(),
        note: /general knowledge|not from your notes|written by the model/i.test(box.innerText),
        cards: [...box.querySelectorAll("button")].filter((b) => /^(?:allow|confirm)/i.test(b.innerText.trim()) && b.offsetWidth).length,
        wide: box.scrollWidth - box.clientWidth,
      };
    });
    const ok = passes(got) && got.wide <= 0;
    bad += ok ? 0 : 1;
    console.log(ok ? "ok  " : "FAIL", `${((Date.now() - t0) / 1000).toFixed(1)}s`, ask, JSON.stringify({ ...got, answer: got.answer.slice(0, 260) }));
    if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/general-${ASKS.findIndex((a) => a[0] === ask)}.png` });
  }
  console.log(errors.length ? `page errors: ${errors.join(" | ")}` : "no page errors");
  await browser.close();
  process.exit(bad || errors.length ? 1 : 0);
})();
