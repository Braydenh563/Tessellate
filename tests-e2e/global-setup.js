// Runs once before the suite, for each of the two servers the config starts:
//
//   1. make the account through the real lock screen (a brand-new data dir
//      answers the first submit by creating it), skip the welcome, answer the
//      updates question "Don't check" (no network either way), and save the
//      cookies and localStorage so every spec starts past the lock screen;
//   2. for the "notebook" server only, seed `fixtures/notebook.json` through
//      the API: 75 notes filed in seven categories, 87 links, three
//      documents. Through the API rather than the UI because the seed is the
//      setting, not the thing under test; the capture specs then write their
//      own notes through the real composer on top of it.
//
// Doing the sign-in once here rather than in each spec's beforeEach is the
// same reason a login flow is usually factored out of an E2E suite: the lock
// screen has its own spec (first-run.spec.js), and the rest would otherwise
// re-prove it working N times.
const { chromium } = require("@playwright/test");
const path = require("path");
const config = require("./playwright.config.js");
const notebook = require("./fixtures/notebook.json");

async function signIn(baseURL, statePath) {
  const browser = await chromium.launch();
  const page = await browser.newPage();
  await page.goto(baseURL, { waitUntil: "domcontentloaded" });
  await page.waitForSelector("#lock-password", { timeout: 20_000 });

  const stillLocked = () =>
    page.evaluate(() => !document.getElementById("lock-overlay")?.classList.contains("hidden"));

  await page.fill("#lock-password", config.E2E_PASSWORD);
  // First run asks for the password twice (L-general-137): the confirm box is filled whenever it shows.
  if (await page.isVisible("#lock-password-confirm").catch(() => false)) await page.fill("#lock-password-confirm", config.E2E_PASSWORD);
  await page.click("#lock-submit");
  // The same submit is "create the account" on a new data dir and "unlock"
  // on a returning one (app.js's setupMode branch). Checked through the
  // `.hidden` class rather than Playwright's visibility wait: the overlay is
  // mid-transition right after a submit.
  await page.waitForFunction(() => !!localStorage.getItem("token"), null, { timeout: 20_000 });
  // Unlocked, or asked once more (a new account then signs in): whichever
  // comes, waited for rather than guessed at. A slow runner took over 5 s to
  // open the app after the token was stored, and the second press then waited
  // for a button that was on its way out until the test timed out: the press
  // is bounded, and what is judged is the overlay gone.
  const unlocked = (timeout) =>
    page.waitForFunction(() => document.getElementById("lock-overlay")?.classList.contains("hidden"), null, { timeout });
  if (!(await unlocked(5_000).then(() => true, () => false)) && (await stillLocked())) {
    const field = page.locator("#lock-password");
    if (await field.isVisible().catch(() => false)) {
      await field.fill(config.E2E_PASSWORD, { timeout: 2_000 }).catch(() => {});
      await page.click("#lock-submit", { timeout: 2_000 }).catch(() => {});
    }
    await unlocked(20_000);
  }

  // A new account is offered a recovery key first (INBOX 663), in a modal
  // that leaves everything under it inert until it closes; closed here the
  // way a person choosing "not now" does.
  const keyOffer = page.locator("#recovery-key-dialog[open]");
  await keyOffer.waitFor({ state: "visible", timeout: 3_000 }).catch(() => {});
  if (await keyOffer.isVisible().catch(() => false)) {
    await page.click('#recovery-key-dialog [data-close-dialog="recovery-key-dialog"]');
    await keyOffer.waitFor({ state: "hidden", timeout: 5_000 }).catch(() => {});
  }

  const onboarding = page.locator("#onboarding-overlay");
  if (await onboarding.isVisible().catch(() => false)) {
    const skip = page.locator("#onboarding-skip");
    if (await skip.isVisible().catch(() => false)) await skip.click();
    else await page.keyboard.press("Escape");
    await onboarding.waitFor({ state: "hidden", timeout: 5_000 }).catch(() => {});
  }
  // A first start asks once whether to check for updates; "Don't check"
  // touches no network.
  const dontCheck = page.locator(".confirm-overlay button", { hasText: "Don't check" });
  if (await dontCheck.isVisible().catch(() => false)) {
    await dontCheck.click();
    await dontCheck.waitFor({ state: "hidden", timeout: 5_000 }).catch(() => {});
  }
  // The guided tour's offer and the companion's one-time hint are toasts
  // that would sit over clicks; marked seen the way a returning user has.
  await page.evaluate(() => {
    localStorage.setItem("onboardingDone", "1");
    localStorage.setItem("tourDone", "1");
    localStorage.setItem("nm-buddy-hint", "done");
  });
  const token = await page.evaluate(() => localStorage.getItem("token"));
  //: The update question waits its turn behind the welcome, the tour and
  //: the recovery key (`firstRunTurn`), so it can open after the click
  //: above looked for it and sit over every later spec's first click (CI,
  //: 2026-10-11: every E2E run hit its 15-minute limit). Answered on the
  //: server as well, the same "Don't check", so it never opens again.
  await call(baseURL, token, "POST", "/update/choice", { check: false });
  await page.context().storageState({ path: statePath });
  await browser.close();
  return token;
}

async function call(baseURL, token, method, route, body) {
  const response = await fetch(baseURL + route, {
    method,
    headers: { "X-Auth-Token": token, "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const text = await response.text();
  if (!response.ok) throw new Error(`${method} ${route}: ${response.status} ${text.slice(0, 300)}`);
  return text ? JSON.parse(text) : {};
}

async function seed(baseURL, token) {
  const ids = {};
  for (const note of notebook.notes) {
    const made = await call(baseURL, token, "POST", "/entries", {
      content: note.content,
      tags: note.tags,
      category: note.category,
    });
    ids[note.key] = made.id;
  }
  for (const link of notebook.links) {
    const body = { target_id: ids[link.to] };
    if (link.reason) body.reason = link.reason;
    await call(baseURL, token, "POST", `/entries/${ids[link.from]}/links`, body);
  }
  for (const doc of notebook.documents) {
    await call(baseURL, token, "POST", "/documents", doc);
  }
}

module.exports = async () => {
  const token = await signIn(config.BASE_URL, path.join(__dirname, ".auth-state.json"));
  await seed(config.BASE_URL, token);
  await signIn(config.FRESH_URL, path.join(__dirname, ".auth-fresh.json"));
};
//: The draft-recovery spec signs in to a server of its own the same way.
module.exports.signIn = signIn;
